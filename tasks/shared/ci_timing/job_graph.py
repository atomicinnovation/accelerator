from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from functools import cache
from typing import Self

from tasks.shared.ci_timing.api_resources import ApiJob, RunAttempt
from tasks.shared.ci_timing.record import (
    CriticalPath,
    MainCriticalPath,
    NotReported,
    NotReportedReason,
    PullRequestCriticalPath,
    QueueSplit,
    Reading,
    Reported,
    RunCriticalPath,
    WorkflowCriticalPath,
)
from tasks.shared.ci_timing.workflow import Workflow

REQUIRED_CHECKS_GATE = "CI passed"
PRERELEASE_JOB = "prerelease"
_PULL_REQUEST = "pull_request"
_PUSH = "push"


def _seconds(start: datetime | None, end: datetime | None) -> float:
    if start is None or end is None:
        return 0.0
    return (end - start).total_seconds()


@dataclass(frozen=True, slots=True)
class _GraphJob:
    job: ApiJob
    key: str
    queue_split: QueueSplit | None

    @property
    def ran_in_attempt(self) -> bool:
        return self.job.ran and not self.job.carried_over

    @property
    def execution_seconds(self) -> float:
        if not self.ran_in_attempt:
            return 0.0
        return _seconds(self.job.started_at, self.job.completed_at)

    @property
    def lock_wait_seconds(self) -> float:
        if not self.ran_in_attempt or self.queue_split is None:
            return 0.0
        return self.queue_split.lock_wait_seconds

    @property
    def runner_queue_seconds(self) -> float:
        if not self.ran_in_attempt:
            return 0.0
        if self.queue_split is not None:
            return self.queue_split.runner_queue_seconds
        return _seconds(self.job.created_at, self.job.started_at)


@dataclass(frozen=True, slots=True)
class _Chain:
    execution_seconds: float
    jobs: tuple[_GraphJob, ...]


class JobGraph:
    def __init__(
        self,
        jobs: Sequence[_GraphJob],
        needs: Mapping[str, tuple[str, ...]],
    ) -> None:
        self._jobs = tuple(jobs)
        self._needs = needs
        self._longest_chain_to: Callable[[_GraphJob], _Chain] = cache(
            self._chain_to
        )

    @classmethod
    def from_workflow(
        cls,
        workflow: Workflow,
        jobs: Sequence[ApiJob],
        queue_splits: Mapping[int, QueueSplit],
    ) -> Self:
        workflow_order = {
            job.key: index for index, job in enumerate(workflow.jobs)
        }
        keyed = [
            _GraphJob(
                job,
                workflow.job_named(job.name).key,
                queue_splits.get(job.job_id),
            )
            for job in jobs
        ]
        return cls(
            sorted(keyed, key=lambda graph_job: workflow_order[graph_job.key]),
            {job.key: job.needs for job in workflow.jobs},
        )

    def _graph_job(self, job: ApiJob) -> _GraphJob:
        return next(
            graph_job for graph_job in self._jobs if graph_job.job == job
        )

    def _find(self, matches: Callable[[_GraphJob], bool]) -> ApiJob | None:
        return next(
            (graph_job.job for graph_job in self._jobs if matches(graph_job)),
            None,
        )

    def gate(self) -> ApiJob | None:
        return self._find(
            lambda graph_job: graph_job.job.name == REQUIRED_CHECKS_GATE
        )

    def prerelease(self) -> ApiJob | None:
        return self._find(lambda graph_job: graph_job.key == PRERELEASE_JOB)

    def last_to_complete(self) -> ApiJob | None:
        completions = [
            (completed_at, graph_job.job)
            for graph_job in reversed(self._jobs)
            if graph_job.ran_in_attempt
            and (completed_at := graph_job.job.completed_at) is not None
        ]
        return max(
            completions,
            key=lambda completion: completion[0],
            default=(None, None),
        )[1]

    def needs_of(self, job: ApiJob) -> tuple[ApiJob, ...]:
        needed = self._needs.get(self._graph_job(job).key, ())
        return tuple(
            graph_job.job for graph_job in self._jobs if graph_job.key in needed
        )

    def _chain_to(self, graph_job: _GraphJob) -> _Chain:
        longest = _Chain(0.0, ())
        for need in self.needs_of(graph_job.job):
            chain = self._longest_chain_to(self._graph_job(need))
            if chain.execution_seconds > longest.execution_seconds or (
                not longest.jobs
            ):
                longest = chain
        return _Chain(
            longest.execution_seconds + graph_job.execution_seconds,
            (*longest.jobs, graph_job),
        )

    def critical_path(self, to: ApiJob) -> CriticalPath:
        on_path = tuple(
            graph_job
            for graph_job in self._longest_chain_to(self._graph_job(to)).jobs
            if graph_job.ran_in_attempt
        )
        return CriticalPath(
            jobs=tuple(graph_job.job.name for graph_job in on_path),
            execution_seconds=sum(job.execution_seconds for job in on_path),
            runner_queue_seconds=sum(
                job.runner_queue_seconds for job in on_path
            ),
            lock_wait_seconds=sum(job.lock_wait_seconds for job in on_path),
        )


_TARGET_CARRIED_OVER = NotReported(reason=NotReportedReason.TARGET_CARRIED_OVER)


@dataclass(frozen=True, slots=True)
class _Walls:
    attempt: RunAttempt

    @property
    def start(self) -> datetime:
        if self.attempt.attempt == 1:
            return self.attempt.created_at
        return self.attempt.run_started_at

    def finished(self, job: ApiJob) -> datetime | None:
        if job.carried_over:
            return self.attempt.run_started_at
        return job.completed_at if job.ran else None

    def to(
        self, instant: datetime | None, absent: NotReported
    ) -> Reading[float]:
        if instant is None:
            return absent
        return Reported(value=(instant - self.start).total_seconds())


def _pull_request_path(
    graph: JobGraph, gate: ApiJob, walls: _Walls
) -> PullRequestCriticalPath:
    if gate.carried_over:
        return PullRequestCriticalPath(
            path=_TARGET_CARRIED_OVER,
            wall_to_ci_passed_seconds=_TARGET_CARRIED_OVER,
        )
    return PullRequestCriticalPath(
        path=Reported(value=graph.critical_path(to=gate)),
        wall_to_ci_passed_seconds=walls.to(
            walls.finished(gate),
            NotReported(reason=NotReportedReason.TARGET_DID_NOT_RUN),
        ),
    )


def _main_path(
    graph: JobGraph, prerelease: ApiJob, walls: _Walls
) -> MainCriticalPath:
    if prerelease.carried_over:
        return MainCriticalPath(
            path=_TARGET_CARRIED_OVER,
            wall_to_gate_seconds=_TARGET_CARRIED_OVER,
            wall_to_prerelease_seconds=_TARGET_CARRIED_OVER,
        )
    gate_done = max(
        (
            finished
            for need in graph.needs_of(prerelease)
            if (finished := walls.finished(need)) is not None
        ),
        default=walls.start,
    )
    published = (
        prerelease.completed_at if prerelease.conclusion == "success" else None
    )
    return MainCriticalPath(
        path=Reported(value=graph.critical_path(to=prerelease)),
        wall_to_gate_seconds=Reported(
            value=(gate_done - walls.start).total_seconds()
        ),
        wall_to_prerelease_seconds=walls.to(
            published,
            NotReported(reason=NotReportedReason.PRERELEASE_DID_NOT_SUCCEED),
        ),
    )


def critical_path_record(
    graph: JobGraph, attempt: RunAttempt
) -> RunCriticalPath:
    walls = _Walls(attempt)
    if attempt.event == _PULL_REQUEST and (gate := graph.gate()) is not None:
        return _pull_request_path(graph, gate, walls)
    if (
        attempt.event == _PUSH
        and (prerelease := graph.prerelease()) is not None
    ):
        return _main_path(graph, prerelease, walls)
    last = graph.last_to_complete()
    if last is None:
        return WorkflowCriticalPath(
            path=NotReported(reason=NotReportedReason.NO_JOB_RAN)
        )
    return WorkflowCriticalPath(
        path=Reported(value=graph.critical_path(to=last))
    )
