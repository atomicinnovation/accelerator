from collections.abc import Callable
from typing import Final

from tasks.shared.baseline_inventory.baseline_qualification import (
    refuse_qualifying_runs_left_out,
    refuse_unqualified_runs_in_the_set,
)
from tasks.shared.baseline_inventory.choices import RecordedChoices
from tasks.shared.baseline_inventory.copied_runs import CopiedRuns
from tasks.shared.baseline_inventory.runner_labels import (
    refuse_changed_runner_labels,
)
from tasks.shared.baseline_inventory.saved_evidence import SavedEvidence
from tasks.shared.baseline_inventory.staleness import refuse_stale_checks
from tasks.shared.baseline_inventory.window import (
    BaselineWindow,
    refuse_misrecorded_cut_off,
    refuse_runs_outside_the_window,
    refuse_superseded_opening_marker,
)

type InputsCheck = Callable[[RecordedChoices, SavedEvidence], None]
type RunsCheck = Callable[
    [RecordedChoices, SavedEvidence, CopiedRuns, BaselineWindow], None
]

_INPUTS_CHECKS: Final[tuple[InputsCheck, ...]] = (
    refuse_stale_checks,
    refuse_superseded_opening_marker,
)
_RUNS_CHECKS: Final[tuple[RunsCheck, ...]] = (
    refuse_unqualified_runs_in_the_set,
    refuse_qualifying_runs_left_out,
    refuse_runs_outside_the_window,
    refuse_misrecorded_cut_off,
    refuse_changed_runner_labels,
)


def refuse_unvouched_inputs(
    choices: RecordedChoices, evidence: SavedEvidence
) -> None:
    for check in _INPUTS_CHECKS:
        check(choices, evidence)


def refuse_unvouched_runs(
    choices: RecordedChoices,
    evidence: SavedEvidence,
    copied_runs: CopiedRuns,
    window: BaselineWindow,
) -> None:
    for check in _RUNS_CHECKS:
        check(choices, evidence, copied_runs, window)
