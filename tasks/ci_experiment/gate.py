import argparse
import os
import sys
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime
from pathlib import Path

from .actions_state import GhActions, actions_state_of
from .branches import ExperimentBranch
from .budget import BudgetBreachedError, BudgetGate
from .gate_reasons import GateFault, GateReason, reason_annotations
from .gh import GhRunner, run_gh
from .guard import GuardRule, GuardViolatedError, guard_workflows
from .refusals import ChangeRequiredError, GhRequestFailedError
from .run_plan import EXPERIMENT_WORKFLOW_FILE, ExperimentRunPlan
from .wall_clock import utc_now
from .workflow import UnreadableWorkflowError, Workflow

REF_NAME = "GITHUB_REF_NAME"
REPOSITORY = "GITHUB_REPOSITORY"
RUN_ID = "GITHUB_RUN_ID"

type Reasons = list[tuple[GateReason, str]]


class GateRejectedError(Exception):
    def __init__(self, reasons: Reasons) -> None:
        super().__init__(reasons)
        self.reasons = reasons


def main(
    argv: Sequence[str],
    environ: Mapping[str, str],
    *,
    run: GhRunner = run_gh,
    now: Callable[[], datetime] = utc_now,
) -> int:
    arguments = _parser().parse_args(argv)
    try:
        branch = _attempt_branch(environ)
        own_plan = _guarded_plan(arguments.workflows, branch)
        _admit_within_budget(own_plan, environ, run, now())
    except GateRejectedError as rejection:
        for annotation in reason_annotations(rejection.reasons):
            print(annotation.workflow_command(), end="", flush=True)
        return 1
    print(f"the gate admits {branch.name}", flush=True)
    return 0


def _attempt_branch(environ: Mapping[str, str]) -> ExperimentBranch:
    try:
        return ExperimentBranch.parse(environ.get(REF_NAME, ""))
    except ChangeRequiredError as refusal:
        raise GateRejectedError(
            [
                (
                    GateReason(GuardRule.TRIGGERS_BEYOND_EXPERIMENT_PUSHES),
                    f"the run's branch is not an attempt branch: {refusal}",
                )
            ]
        ) from refusal


def _guarded_plan(
    workflows: Path, branch: ExperimentBranch
) -> ExperimentRunPlan:
    findings = guard_workflows(workflows, branch)
    if findings:
        violation = GuardViolatedError(findings)
        raise GateRejectedError(
            [(GateReason(rule), detail) for rule, detail in violation.reasons]
        )
    own_workflow = workflows / EXPERIMENT_WORKFLOW_FILE
    try:
        return ExperimentRunPlan.of(Workflow.load(own_workflow.read_text()))
    except (OSError, UnreadableWorkflowError, ChangeRequiredError) as error:
        raise GateRejectedError(
            [
                (
                    GateReason(GuardRule.CANNOT_BE_READ),
                    f"{EXPERIMENT_WORKFLOW_FILE}: {error}",
                )
            ]
        ) from error


def _admit_within_budget(
    own_plan: ExperimentRunPlan,
    environ: Mapping[str, str],
    run: GhRunner,
    now: datetime,
) -> None:
    repository, own_run_id = _own_run(environ)
    try:
        records = GhActions(repository, run).records(now, own_run_id)
    except GhRequestFailedError as failure:
        raise GateRejectedError(
            [(GateReason(GateFault.COULD_NOT_READ_GITHUB), str(failure))]
        ) from failure
    breaches = BudgetGate().breaches(
        actions_state_of(records, now), [own_plan], now
    )
    if breaches:
        breached = BudgetBreachedError(breaches)
        raise GateRejectedError(
            [(GateReason(limit), detail) for limit, detail in breached.reasons]
        )


def _own_run(environ: Mapping[str, str]) -> tuple[str, int]:
    repository = environ.get(REPOSITORY, "")
    run_id = environ.get(RUN_ID, "")
    if not repository or not run_id.isdigit():
        raise GateRejectedError(
            [
                (
                    GateReason(GateFault.COULD_NOT_READ_GITHUB),
                    f"the run does not name itself in {REPOSITORY} and "
                    f"{RUN_ID}",
                )
            ]
        )
    return repository, int(run_id)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ci_experiment.gate",
        description="Admit or reject a CI experiment attempt's run.",
    )
    parser.add_argument(
        "--workflows",
        type=Path,
        required=True,
        help="the attempt's .github/workflows directory",
    )
    return parser


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], os.environ))
