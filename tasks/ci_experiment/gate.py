import argparse
import os
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

from .branches import ExperimentBranch
from .gate_reasons import GateReason, reason_annotations
from .guard import GuardRule, GuardViolatedError, guard_workflows
from .refusals import ChangeRequiredError

REF_NAME = "GITHUB_REF_NAME"


def main(argv: Sequence[str], environ: Mapping[str, str]) -> int:
    arguments = _parser().parse_args(argv)
    try:
        branch = ExperimentBranch.parse(environ.get(REF_NAME, ""))
    except ChangeRequiredError as refusal:
        return _rejected(
            [
                (
                    GateReason(GuardRule.TRIGGERS_BEYOND_EXPERIMENT_PUSHES),
                    f"the run's branch is not an attempt branch: {refusal}",
                )
            ]
        )
    findings = guard_workflows(arguments.workflows, branch)
    if findings:
        violation = GuardViolatedError(findings)
        return _rejected(
            [(GateReason(rule), detail) for rule, detail in violation.reasons]
        )
    print(f"the gate admits {branch.name}", flush=True)
    return 0


def _rejected(reasons: Sequence[tuple[GateReason, str]]) -> int:
    for annotation in reason_annotations(reasons):
        print(annotation.workflow_command(), end="", flush=True)
    return 1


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
