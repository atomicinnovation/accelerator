import tempfile
from collections.abc import Mapping, Sequence
from datetime import datetime
from pathlib import Path
from typing import Protocol

from .actions_state import ActionsRecords, ActionsState, actions_state_of
from .budget import BudgetBreach, BudgetBreachedError, BudgetGate, BudgetReading
from .design import ExperimentSettings
from .guard import GuardViolatedError, guard_workflows
from .harness import GATE_MODULE, gate_closure, running_harness
from .publish_policy import PublishPolicy
from .refusals import ChangeRequiredError
from .run_plan import EXPERIMENT_WORKFLOW_FILE, ExperimentRunPlan
from .vcs import HARNESS_DIRECTORY, MAIN_AT_ORIGIN, AttemptCommit, Revisions
from .workflow import Workflow

PROTECTED_DIRECTORY = f"{HARNESS_DIRECTORY}/"
PROTECTED_FILES = frozenset({"pyproject.toml", "uv.lock"})
GATE_PATH = f"{HARNESS_DIRECTORY}/{GATE_MODULE}.py"
FAILURE_JUDGEMENT_MODULE = "failed_repetitions"
FAILURE_JUDGEMENT_PATH = f"{HARNESS_DIRECTORY}/{FAILURE_JUDGEMENT_MODULE}.py"


class BaseNotOnMainError(ChangeRequiredError):
    def __init__(self, base: str) -> None:
        super().__init__(
            f"the base {base} is not on {MAIN_AT_ORIGIN}; if main moved "
            "recently, run jj git fetch first"
        )


class CandidateNotOnBaseError(ChangeRequiredError):
    def __init__(self, candidate: str, base: str) -> None:
        super().__init__(
            f"the candidate {candidate} does not descend from the base {base}"
        )


class GateTouchedError(ChangeRequiredError):
    def __init__(self, path: str, attempt: AttemptCommit) -> None:
        super().__init__(
            f"{attempt.branch.name} would carry a {path} that differs from "
            "the base's, and the gate runs from the attempt's own tree; land "
            "the change on main first, then experiment on its use"
        )


class BaseLacksTheGateError(ChangeRequiredError):
    def __init__(self, base: str) -> None:
        super().__init__(
            f"the base {base} has no {GATE_PATH}, so its runs could not gate "
            "themselves; experiment from a main commit that holds the harness"
        )


class BaseCannotJudgeMeasuredLanesError(ChangeRequiredError):
    def __init__(self, base: str) -> None:
        super().__init__(
            f"the base {base} has no {FAILURE_JUDGEMENT_PATH}, so a slug "
            "from it was not meant to set aside a failure outside its "
            "measured lanes; experiment from a main commit that holds it, or "
            "name no measured lane"
        )


class HarnessDiffersError(ChangeRequiredError):
    def __init__(self, module: str, base: str) -> None:
        super().__init__(
            f"the gate module {module} at the base {base} differs from the "
            "harness running this push, so the pre-check and the gate would "
            "apply different rules; run the push from a jj workspace at the "
            f"slug's base (jj workspace add --revision {base} <directory>), "
            "or start a new slug"
        )


class ActionsReader(Protocol):
    def records(
        self, now: datetime, own_run_id: int | None = None
    ) -> ActionsRecords: ...


def require_admissible(
    attempts: Sequence[AttemptCommit],
    settings: ExperimentSettings,
    revisions: Revisions,
) -> None:
    _require_base_on_main(revisions, settings)
    _require_candidate_on_base(revisions, settings)
    at_base = revisions.harness_at(settings.base)
    _require_the_running_gate(at_base, settings.base)
    _require_a_base_judging_its_measured_lanes(at_base, settings)
    for attempt in attempts:
        _require_the_gate_untouched(revisions, attempt)
        _require_guarded(revisions, attempt)


def admitting_state(
    publish_policy: PublishPolicy, actions: ActionsReader, moment: datetime
) -> ActionsState:
    publish_policy.require_main_only()
    return actions_state_of(actions.records(moment), moment)


def budget_readings(
    state: ActionsState,
    attempts: Sequence[AttemptCommit],
    pending: Sequence[ExperimentRunPlan],
    moment: datetime,
) -> list[BudgetReading]:
    planned = [*map(plan_of, attempts), *pending]
    return BudgetGate().readings(state, planned, moment)


def require_within_budget(readings: Sequence[BudgetReading]) -> None:
    breaches = [
        BudgetBreach(reading.limit, reading.detail)
        for reading in readings
        if reading.breached
    ]
    if breaches:
        raise BudgetBreachedError(breaches)


def plan_of(attempt: AttemptCommit) -> ExperimentRunPlan:
    return ExperimentRunPlan.of(Workflow.load(attempt.workflow))


def _require_base_on_main(
    revisions: Revisions, settings: ExperimentSettings
) -> None:
    if not revisions.is_on_main(settings.base):
        raise BaseNotOnMainError(settings.base)


def _require_candidate_on_base(
    revisions: Revisions, settings: ExperimentSettings
) -> None:
    if not revisions.descends_from(settings.candidate, settings.base):
        raise CandidateNotOnBaseError(settings.candidate, settings.base)


def _require_the_running_gate(at_base: Mapping[str, str], base: str) -> None:
    if f"{GATE_MODULE}.py" not in at_base:
        raise BaseLacksTheGateError(base)
    running = running_harness()
    for module in sorted(gate_closure(running)):
        if at_base.get(f"{module}.py") != running[f"{module}.py"]:
            raise HarnessDiffersError(module, base)


def _require_a_base_judging_its_measured_lanes(
    at_base: Mapping[str, str], settings: ExperimentSettings
) -> None:
    if (
        settings.measured_lanes
        and f"{FAILURE_JUDGEMENT_MODULE}.py" not in at_base
    ):
        raise BaseCannotJudgeMeasuredLanesError(settings.base)


def _require_the_gate_untouched(
    revisions: Revisions, attempt: AttemptCommit
) -> None:
    for path in revisions.paths_changed(attempt.base, attempt.tree_from):
        if path.startswith(PROTECTED_DIRECTORY) or path in PROTECTED_FILES:
            raise GateTouchedError(path, attempt)


def _require_guarded(revisions: Revisions, attempt: AttemptCommit) -> None:
    workflows = revisions.workflows_at(attempt.tree_from) | {
        EXPERIMENT_WORKFLOW_FILE: attempt.workflow
    }
    with tempfile.TemporaryDirectory() as directory:
        for name, text in workflows.items():
            (Path(directory) / name).write_text(text)
        findings = guard_workflows(Path(directory), attempt.branch)
    if findings:
        raise GuardViolatedError(findings)
