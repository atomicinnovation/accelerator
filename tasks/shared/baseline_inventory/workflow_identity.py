from collections.abc import Iterator, Mapping
from typing import Final

from tasks.shared.baseline_inventory.choices import (
    LeftOutReason,
    RecordedChoices,
)
from tasks.shared.baseline_inventory.errors import ForeignWorkflowRunError
from tasks.shared.ci_timing.baseline_inventory import AttemptId
from tasks.shared.ci_timing.record import CiRunRecord

MAIN_WORKFLOW: Final = ".github/workflows/main.yml"
RUNTIME_PIN_GUARD_WORKFLOW: Final = ".github/workflows/runtime-pin-guard.yml"


def _expected_workflows(
    choices: RecordedChoices,
) -> Iterator[tuple[AttemptId, str, str]]:
    for run in choices.the_set:
        yield run, "in the_set", MAIN_WORKFLOW
    for left_out in choices.runs_left_out:
        place = f"left out as {left_out.reason}"
        if left_out.reason is LeftOutReason.SUPERSEDED_SCHEDULED_RUN:
            yield left_out.run, place, RUNTIME_PIN_GUARD_WORKFLOW
        else:
            yield left_out.run, place, MAIN_WORKFLOW
    yield (
        choices.runtime_pin_guard_run,
        "named runtime_pin_guard_run",
        RUNTIME_PIN_GUARD_WORKFLOW,
    )


def refuse_foreign_workflow_runs(
    choices: RecordedChoices, records: Mapping[AttemptId, CiRunRecord]
) -> None:
    for run, place, expected in _expected_workflows(choices):
        actual = records[run].workflow_path
        if actual != expected:
            raise ForeignWorkflowRunError(
                f"run {run}, {place}, is a run of {actual}, not of "
                f"{expected}; record in its place a run of {expected}, and "
                f"name this run only where its workflow belongs"
            )
