import dataclasses
import functools
import json
import re
from collections.abc import Iterable, Mapping, Sequence
from enum import StrEnum, unique
from typing import Any, Self
from urllib.parse import urlencode

from .actions_state import COMPLETED, PAGE_SIZE, PUSH_EVENT
from .branches import Arm, ExperimentBranch
from .gate_job import gate_job_name
from .gate_reasons import GateFault, GateReason
from .gh import GhRunner
from .refusals import (
    ChangeRequiredError,
    GhRequestFailedError,
    TransientRefusalError,
)
from .run_plan import EXPERIMENT_WORKFLOW_PATH

SUCCESS = "success"
CANCELLED = "cancelled"
STARTUP_FAILURE = "startup_failure"

_OMITTED = re.compile(r"(?P<count>[0-9]+) more reasons? (?:are|is) not shown")


@unique
class AttemptRunState(StrEnum):
    IN_FLIGHT = "in flight"
    GATE_PASSED = "gate passed"
    REJECTED = "rejected by its gate"
    CANCELLED = "cancelled"
    FAILED_TO_START = "failed to start"


@dataclasses.dataclass(frozen=True)
class RunJob:
    name: str
    status: str
    conclusion: str | None


@dataclasses.dataclass(frozen=True)
class RunJobs:
    by_name: Mapping[str, RunJob]

    @classmethod
    def of(cls, jobs: Iterable[RunJob]) -> Self:
        return cls({job.name: job for job in jobs})

    def named(self, name: str) -> RunJob | None:
        return self.by_name.get(name)


@unique
class JobsNotRead(StrEnum):
    RUN_SUCCEEDED = "the run succeeded, so every job did"
    RUN_FAILED_TO_START = "the run started no job"


@dataclasses.dataclass(frozen=True)
class AttemptRun:
    id: int
    status: str
    conclusion: str | None
    state: AttemptRunState
    jobs: RunJobs | JobsNotRead
    gate_job_id: int | None = None
    run_attempt: int = 1


@dataclasses.dataclass(frozen=True)
class InFlightRun:
    id: int
    status: str
    run_attempt: int = 1

    def with_jobs(self, jobs: RunJobs) -> AttemptRun:
        return AttemptRun(
            id=self.id,
            status=self.status,
            conclusion=None,
            state=AttemptRunState.IN_FLIGHT,
            jobs=jobs,
            run_attempt=self.run_attempt,
        )


type PolledRun = InFlightRun | AttemptRun


@dataclasses.dataclass(frozen=True)
class GateReasons:
    reasons: tuple[tuple[GateReason, str], ...]
    omitted: int

    @property
    def are_transient(self) -> bool:
        return all(reason.is_transient for reason, _ in self.reasons)

    @property
    def described(self) -> str:
        lines = [reason.described(detail) for reason, detail in self.reasons]
        if self.omitted:
            lines.append(f"and {self.omitted} more reasons GitHub did not keep")
        return "\n".join(lines)


def landed_counts(landed: Mapping[Arm, int]) -> str:
    return ", ".join(f"{arm} {landed.get(arm, 0)}" for arm in Arm)


def _standing(landed: Mapping[Arm, int] | None, resume: str | None) -> str:
    lines = []
    if landed is not None:
        lines.append(f"landed repetitions: {landed_counts(landed)}")
    if resume is not None:
        lines.append(f"re-running continues the experiment: {resume}")
    return "".join(f"\n{line}" for line in lines)


class GateReachedNoVerdictError(TransientRefusalError):
    def __init__(
        self,
        gate_job_id: int,
        landed: Mapping[Arm, int] | None = None,
        resume: str | None = None,
    ) -> None:
        self.reason = GateReason(GateFault.NO_VERDICT)
        detail = (
            f"the gate job {gate_job_id} failed without naming a reason, as "
            "when its tools fail to install, it times out or the harness has "
            "a defect; read the gate job's log before re-running, since a "
            "harness defect fails every attempt the same way"
        )
        super().__init__(
            f"{self.reason.described(detail)}{_standing(landed, resume)}"
        )


def _rejection_message(
    reasons: GateReasons, landed: Mapping[Arm, int], resume: str | None
) -> str:
    return (
        f"the gate rejected the attempt:\n{reasons.described}"
        f"{_standing(landed, resume)}"
    )


class AttemptRejectedError(ChangeRequiredError):
    def __init__(
        self,
        reasons: GateReasons,
        landed: Mapping[Arm, int],
        resume: str | None = None,
    ) -> None:
        super().__init__(_rejection_message(reasons, landed, resume))


class AttemptRejectedTransientlyError(TransientRefusalError):
    def __init__(
        self,
        reasons: GateReasons,
        landed: Mapping[Arm, int],
        resume: str | None = None,
    ) -> None:
        super().__init__(_rejection_message(reasons, landed, resume))


def attempt_rejected(
    reasons: GateReasons,
    landed: Mapping[Arm, int],
    resume: str | None = None,
) -> AttemptRejectedError | AttemptRejectedTransientlyError:
    if reasons.are_transient:
        return AttemptRejectedTransientlyError(reasons, landed, resume)
    return AttemptRejectedError(reasons, landed, resume)


class RunCancelledError(ChangeRequiredError):
    def __init__(
        self, run: AttemptRun, branch: ExperimentBranch, resume: str
    ) -> None:
        super().__init__(
            f"run {run.id} of {branch.name} was cancelled, so nothing further "
            f"is pushed; once the stop is over, re-running continues the "
            f"experiment: {resume}"
        )


class RunFailedToStartError(ChangeRequiredError):
    def __init__(self, run: AttemptRun, branch: ExperimentBranch) -> None:
        super().__init__(
            f"run {run.id} of {branch.name} failed to start, as when its "
            "workflow is invalid, so nothing further is pushed"
        )


class RunTracker:
    def __init__(self, repository: str, run: GhRunner) -> None:
        self._repository = repository
        self._run = run

    def run_for(self, branch: ExperimentBranch) -> AttemptRun | None:
        run = self.run_listed_for(branch)
        if isinstance(run, InFlightRun):
            jobs, _ = self._jobs_of(branch, run.id)
            return run.with_jobs(jobs)
        return run

    def run_listed_for(self, branch: ExperimentBranch) -> PolledRun | None:
        listed = self._latest_listed_run(branch)
        if listed is None:
            return None
        run, endpoint = listed
        return self._classified(branch, run, endpoint)

    def run_status(self, branch: ExperimentBranch, run_id: int) -> PolledRun:
        endpoint = f"repos/{self._repository}/actions/runs/{run_id}"
        run = self._read(endpoint)
        if not isinstance(run, Mapping):
            raise GhRequestFailedError(endpoint, "its answer is not a run")
        return self._classified(branch, run, endpoint)

    def _latest_listed_run(
        self, branch: ExperimentBranch
    ) -> tuple[Mapping[str, Any], str] | None:
        query = urlencode(
            {
                "branch": branch.name,
                "event": PUSH_EVENT,
                "per_page": PAGE_SIZE,
                "page": 1,
            }
        )
        endpoint = f"repos/{self._repository}/actions/runs?{query}"
        runs = [
            run
            for run in _listed(self._read(endpoint), "workflow_runs", endpoint)
            if run.get("path") == EXPERIMENT_WORKFLOW_PATH
            and run.get("head_branch") == branch.name
        ]
        if not runs:
            return None
        return max(runs, key=lambda run: _id_of(run, endpoint)), endpoint

    def gate_reasons(self, gate_job_id: int) -> GateReasons:
        endpoint = (
            f"repos/{self._repository}/check-runs/{gate_job_id}/annotations"
            f"?{urlencode({'per_page': PAGE_SIZE, 'page': 1})}"
        )
        annotations = self._read(endpoint)
        if not isinstance(annotations, list):
            raise GhRequestFailedError(endpoint, "its answer is not a list")
        reasons: list[tuple[GateReason, str]] = []
        omitted = 0
        for annotation in annotations:
            reason = GateReason.from_title(str(annotation.get("title", "")))
            if reason is None:
                continue
            detail = reason.detail_in(str(annotation.get("message", "")))
            if reason.member is GateFault.MORE_REASONS:
                counted = _OMITTED.search(detail)
                omitted = int(counted["count"]) if counted else 0
            else:
                reasons.append((reason, detail))
        if not reasons:
            raise GateReachedNoVerdictError(gate_job_id)
        return GateReasons(tuple(reasons), omitted)

    def _classified(
        self, branch: ExperimentBranch, run: Mapping[str, Any], endpoint: str
    ) -> PolledRun:
        run_id = _id_of(run, endpoint)
        run_attempt = _run_attempt_of(run, endpoint)
        status = str(run.get("status"))
        if status != COMPLETED:
            return InFlightRun(run_id, status, run_attempt)
        listed_conclusion = run.get("conclusion")
        conclusion = (
            None if listed_conclusion is None else str(listed_conclusion)
        )
        completed = functools.partial(
            AttemptRun, run_id, status, conclusion, run_attempt=run_attempt
        )
        if conclusion == SUCCESS:
            return completed(
                AttemptRunState.GATE_PASSED, JobsNotRead.RUN_SUCCEEDED
            )
        if conclusion == STARTUP_FAILURE:
            return completed(
                AttemptRunState.FAILED_TO_START,
                JobsNotRead.RUN_FAILED_TO_START,
            )
        jobs, gate_id = self._jobs_of(branch, run_id)
        gate = jobs.named(gate_job_name(branch))
        if gate is None:
            return completed(AttemptRunState.FAILED_TO_START, jobs)
        if conclusion == CANCELLED:
            state = AttemptRunState.CANCELLED
        elif gate.conclusion == SUCCESS:
            state = AttemptRunState.GATE_PASSED
        elif gate.conclusion == CANCELLED:
            state = AttemptRunState.CANCELLED
        else:
            state = AttemptRunState.REJECTED
        return completed(state, jobs, gate_id)

    def _jobs_of(
        self, branch: ExperimentBranch, run_id: int
    ) -> tuple[RunJobs, int | None]:
        gate_name = gate_job_name(branch)
        listed: list[RunJob] = []
        gate_id = None
        page = 1
        while True:
            query = urlencode({"per_page": PAGE_SIZE, "page": page})
            endpoint = (
                f"repos/{self._repository}/actions/runs/{run_id}/jobs?{query}"
            )
            jobs = _listed(self._read(endpoint), "jobs", endpoint)
            for job in jobs:
                if job.get("name") == gate_name:
                    gate_id = _id_of(job, endpoint)
                listed.append(_run_job(job))
            if len(jobs) < PAGE_SIZE:
                return RunJobs.of(listed), gate_id
            page += 1

    def _read(self, endpoint: str) -> object:
        answer = self._run(["api", endpoint])
        try:
            return json.loads(answer)
        except json.JSONDecodeError as error:
            raise GhRequestFailedError(
                endpoint, "its answer is not JSON"
            ) from error


def _listed(
    answer: object, key: str, endpoint: str
) -> Sequence[Mapping[str, Any]]:
    listed = answer.get(key) if isinstance(answer, Mapping) else None
    if not isinstance(listed, list):
        raise GhRequestFailedError(endpoint, f"its answer has no {key}")
    if not all(isinstance(record, Mapping) for record in listed):
        raise GhRequestFailedError(endpoint, f"its {key} are not all objects")
    return listed


def _run_job(record: Mapping[str, Any]) -> RunJob:
    conclusion = record.get("conclusion")
    return RunJob(
        name=str(record.get("name")),
        status=str(record.get("status")),
        conclusion=None if conclusion is None else str(conclusion),
    )


def _run_attempt_of(run: Mapping[str, Any], endpoint: str) -> int:
    attempt = run.get("run_attempt")
    if not isinstance(attempt, int) or isinstance(attempt, bool) or attempt < 1:
        raise GhRequestFailedError(
            endpoint, "a run in its answer has no attempt"
        )
    return attempt


def _id_of(record: Mapping[str, Any], endpoint: str) -> int:
    found = record.get("id")
    if not isinstance(found, int) or isinstance(found, bool):
        raise GhRequestFailedError(endpoint, "a record in its answer has no id")
    return found
