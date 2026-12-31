from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from functools import cache
from typing import Self

from tasks.shared.ci_timing.api_resources import ApiJob, RunAttempt
from tasks.shared.ci_timing.probe_step import probe_step_seconds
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
    RunEvent,
    WorkflowCriticalPath,
    api_value,
)
from tasks.shared.ci_timing.workflow import (
    REQUIRED_CHECKS_GATE_NAME,
    Workflow,
    WorkflowJob,
)
from tasks.shared.mac_vm_label import asks_for_a_mac_vm

_SUCCESS = "success"
_TARGET_CARRIED_OVER = NotReported(reason=NotReportedReason.TARGET_CARRIED_OVER)
_TARGET_DID_NOT_RUN = NotReported(reason=NotReportedReason.TARGET_DID_NOT_RUN)
_PATH_JOB_DID_NOT_SUCCEED = NotReported(
    reason=NotReportedReason.PATH_JOB_DID_NOT_SUCCEED
)
_RUNS_IN_A_MAC_VM = NotReported(reason=NotReportedReason.RUNS_IN_A_MAC_VM)


def _seconds(start: datetime | None, end: datetime | None) -> float:
    if start is None or end is None:
        return 0.0
    return (end - start).total_seconds()


@dataclass(frozen=True, slots=True)
class _GraphJob:
    job: ApiJob
    key: str
    queue_split: QueueSplit | None
    probe_seconds: float

    @classmethod
    def of(
        cls,
        job: ApiJob,
        workflow_job: WorkflowJob,
        queue_split: QueueSplit | None,
    ) -> Self:
        return cls(
            job,
            workflow_job.key,
            queue_split,
            probe_step_seconds(job, workflow_job),
        )

    @property
    def ran_in_attempt(self) -> bool:
        return self.job.ran and not self.job.carried_over

    @property
    def execution_seconds(self) -> float:
        if not self.ran_in_attempt:
            return 0.0
        return (
            _seconds(self.job.started_at, self.job.completed_at)
            - self.probe_seconds
        )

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
        workflow: Workflow,
    ) -> None:
        self._jobs = tuple(jobs)
        self._workflow = workflow
        self._needs = {job.key: job.needs for job in workflow.jobs}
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
            _GraphJob.of(
                job, workflow.job_named(job.name), queue_splits.get(job.job_id)
            )
            for job in jobs
        ]
        return cls(
            sorted(keyed, key=lambda graph_job: workflow_order[graph_job.key]),
            workflow,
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

    @property
    def ran_a_job_in_a_mac_vm(self) -> bool:
        return any(
            graph_job.job.ran and asks_for_a_mac_vm(graph_job.job.labels)
            for graph_job in self._jobs
        )

    def gate(self) -> ApiJob | None:
        return self._find(
            lambda graph_job: graph_job.job.name == REQUIRED_CHECKS_GATE_NAME
        )

    def main_run_prerelease(self, event: RunEvent) -> ApiJob | None:
        prerelease = self._workflow.main_run_prerelease(event)
        if prerelease is None:
            return None
        return self._find(lambda graph_job: graph_job.key == prerelease.key)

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

    def _on_path_to(self, to: ApiJob) -> tuple[_GraphJob, ...]:
        return tuple(
            graph_job
            for graph_job in self._longest_chain_to(self._graph_job(to)).jobs
            if graph_job.ran_in_attempt
        )

    def critical_path(self, to: ApiJob) -> CriticalPath:
        return self._path_of(self._on_path_to(to))

    def reported_path(self, to: ApiJob) -> Reading[CriticalPath]:
        if not self._graph_job(to).ran_in_attempt:
            return _TARGET_DID_NOT_RUN
        on_path = self._on_path_to(to)
        if any(job.job.conclusion != _SUCCESS for job in on_path):
            return _PATH_JOB_DID_NOT_SUCCEED
        return Reported(value=self._path_of(on_path))

    @staticmethod
    def _path_of(on_path: Sequence[_GraphJob]) -> CriticalPath:
        return CriticalPath(
            jobs=tuple(graph_job.job.name for graph_job in on_path),
            execution_seconds=sum(job.execution_seconds for job in on_path),
            runner_queue_seconds=sum(
                job.runner_queue_seconds for job in on_path
            ),
            lock_wait_seconds=sum(job.lock_wait_seconds for job in on_path),
        )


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
        path=graph.reported_path(to=gate),
        wall_to_ci_passed_seconds=walls.to(
            walls.finished(gate), _TARGET_DID_NOT_RUN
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
        default=None,
    )
    published = (
        prerelease.completed_at if prerelease.conclusion == _SUCCESS else None
    )
    return MainCriticalPath(
        path=graph.reported_path(to=prerelease),
        wall_to_gate_seconds=walls.to(
            gate_done,
            NotReported(reason=NotReportedReason.NO_GATE_JOB_FINISHED),
        ),
        wall_to_prerelease_seconds=walls.to(
            published,
            NotReported(reason=NotReportedReason.PRERELEASE_DID_NOT_SUCCEED),
        ),
    )


def _reporting_nothing(critical_path: RunCriticalPath) -> RunCriticalPath:
    match critical_path:
        case PullRequestCriticalPath():
            return PullRequestCriticalPath(
                path=_RUNS_IN_A_MAC_VM,
                wall_to_ci_passed_seconds=_RUNS_IN_A_MAC_VM,
            )
        case MainCriticalPath():
            return MainCriticalPath(
                path=_RUNS_IN_A_MAC_VM,
                wall_to_gate_seconds=_RUNS_IN_A_MAC_VM,
                wall_to_prerelease_seconds=_RUNS_IN_A_MAC_VM,
            )
        case WorkflowCriticalPath():
            return WorkflowCriticalPath(path=_RUNS_IN_A_MAC_VM)


def critical_path_record(
    graph: JobGraph, attempt: RunAttempt
) -> RunCriticalPath:
    critical_path = _critical_path(graph, attempt)
    if graph.ran_a_job_in_a_mac_vm:
        return _reporting_nothing(critical_path)
    return critical_path


def _critical_path(graph: JobGraph, attempt: RunAttempt) -> RunCriticalPath:
    walls = _Walls(attempt)
    event = api_value(RunEvent, "event", attempt.event)
    if event is RunEvent.PULL_REQUEST and (gate := graph.gate()) is not None:
        return _pull_request_path(graph, gate, walls)
    if (prerelease := graph.main_run_prerelease(event)) is not None:
        return _main_path(graph, prerelease, walls)
    last = graph.last_to_complete()
    if last is None:
        return WorkflowCriticalPath(
            path=NotReported(reason=NotReportedReason.NO_JOB_RAN)
        )
    return WorkflowCriticalPath(path=graph.reported_path(to=last))
