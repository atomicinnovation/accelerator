import dataclasses
import json
import re
from collections.abc import Mapping, Sequence
from enum import StrEnum, unique
from typing import Any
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
class AttemptRun:
    id: int
    status: str
    conclusion: str | None
    state: AttemptRunState
    gate_job_id: int | None = None


@dataclasses.dataclass(frozen=True)
class GateReasons:
    reasons: tuple[tuple[GateReason, str], ...]
    omitted: int

    @property
    def are_transient(self) -> bool:
        return all(reason.is_transient for reason, _ in self.reasons)

    @property
    def described(self) -> str:
        lines = [f"{reason.title}: {detail}" for reason, detail in self.reasons]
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


class GateFailedWithoutReasonError(TransientRefusalError):
    def __init__(
        self,
        gate_job_id: int,
        landed: Mapping[Arm, int] | None = None,
        resume: str | None = None,
    ) -> None:
        super().__init__(
            f"the gate job {gate_job_id} failed without naming a reason, as "
            "when its tools fail to install or it times out"
            f"{_standing(landed, resume)}"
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
        query = urlencode(
            {
                "branch": branch.name,
                "event": PUSH_EVENT,
                "per_page": PAGE_SIZE,
                "page": 1,
            }
        )
        listed = self._read(f"repos/{self._repository}/actions/runs?{query}")
        runs = [
            run
            for run in _listed(listed, "workflow_runs")
            if run.get("path") == EXPERIMENT_WORKFLOW_PATH
            and run.get("head_branch") == branch.name
        ]
        if not runs:
            return None
        run = max(runs, key=lambda run: int(run["id"]))
        return self._classified(branch, run)

    def run_status(self, branch: ExperimentBranch, run_id: int) -> AttemptRun:
        endpoint = f"repos/{self._repository}/actions/runs/{run_id}"
        run = self._read(endpoint)
        if not isinstance(run, Mapping):
            raise GhRequestFailedError(endpoint, "its answer is not a run")
        return self._classified(branch, run)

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
            detail = str(annotation.get("message", "")).removeprefix(
                f"{reason.text}: "
            )
            if reason.member is GateFault.MORE_REASONS:
                counted = _OMITTED.search(detail)
                omitted = int(counted["count"]) if counted else 0
            else:
                reasons.append((reason, detail))
        if not reasons:
            raise GateFailedWithoutReasonError(gate_job_id)
        return GateReasons(tuple(reasons), omitted)

    def _classified(
        self, branch: ExperimentBranch, run: Mapping[str, Any]
    ) -> AttemptRun:
        run_id = int(run["id"])
        status = str(run.get("status"))
        conclusion = run.get("conclusion")
        attempt = AttemptRun(
            id=run_id,
            status=status,
            conclusion=None if conclusion is None else str(conclusion),
            state=AttemptRunState.IN_FLIGHT,
        )
        if status != COMPLETED:
            return attempt
        if conclusion == SUCCESS:
            return dataclasses.replace(
                attempt, state=AttemptRunState.GATE_PASSED
            )
        if conclusion == STARTUP_FAILURE:
            return dataclasses.replace(
                attempt, state=AttemptRunState.FAILED_TO_START
            )
        gate = self._gate_job_of(branch, run_id)
        if gate is None:
            return dataclasses.replace(
                attempt, state=AttemptRunState.FAILED_TO_START
            )
        gate_id = int(gate["id"])
        if conclusion == CANCELLED:
            state = AttemptRunState.CANCELLED
        elif gate.get("conclusion") == SUCCESS:
            state = AttemptRunState.GATE_PASSED
        elif gate.get("conclusion") == CANCELLED:
            state = AttemptRunState.CANCELLED
        else:
            state = AttemptRunState.REJECTED
        return dataclasses.replace(attempt, state=state, gate_job_id=gate_id)

    def _gate_job_of(
        self, branch: ExperimentBranch, run_id: int
    ) -> Mapping[str, Any] | None:
        name = gate_job_name(branch)
        page = 1
        while True:
            query = urlencode({"per_page": PAGE_SIZE, "page": page})
            jobs = _listed(
                self._read(
                    f"repos/{self._repository}/actions/runs/{run_id}/jobs"
                    f"?{query}"
                ),
                "jobs",
            )
            gate = next((job for job in jobs if job.get("name") == name), None)
            if gate is not None or len(jobs) < PAGE_SIZE:
                return gate
            page += 1

    def _read(self, endpoint: str) -> object:
        answer = self._run(["api", endpoint])
        try:
            return json.loads(answer)
        except json.JSONDecodeError as error:
            raise GhRequestFailedError(
                endpoint, "its answer is not JSON"
            ) from error


def _listed(answer: object, key: str) -> Sequence[Mapping[str, Any]]:
    listed = answer.get(key) if isinstance(answer, Mapping) else None
    if not isinstance(listed, list):
        return []
    return [record for record in listed if isinstance(record, Mapping)]
