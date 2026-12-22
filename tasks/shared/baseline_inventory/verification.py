from collections.abc import Callable
from typing import Final

from tasks.shared.baseline_inventory.api_budget import (
    refuse_api_request_limit_breach,
)
from tasks.shared.baseline_inventory.baseline_qualification import (
    refuse_qualifying_runs_left_out,
    refuse_unqualified_runs_in_the_set,
)
from tasks.shared.baseline_inventory.choices import RecordedChoices
from tasks.shared.baseline_inventory.contending_runs import (
    refuse_unrecorded_contending_runs,
    refuse_unsaved_contending_runs,
)
from tasks.shared.baseline_inventory.copied_runs import CopiedRuns
from tasks.shared.baseline_inventory.improvement_merges import (
    refuse_misrecorded_improvement_merges,
    refuse_stale_improvement_pull_requests,
)
from tasks.shared.baseline_inventory.listing_completeness import (
    refuse_incomplete_listings,
    refuse_misrecorded_listing_time,
    refuse_stale_listings,
    refuse_uncovered_listing_ranges,
)
from tasks.shared.baseline_inventory.pull_requests import (
    refuse_improvements_named_in_pull_requests,
    refuse_unattributed_pull_request_runs,
    refuse_unverifiable_pull_request_heads,
)
from tasks.shared.baseline_inventory.read_log_audit import (
    refuse_unfounded_copy_manifest_reads,
    refuse_unlogged_evidence,
    refuse_unrecorded_api_reads,
)
from tasks.shared.baseline_inventory.run_accounting import (
    refuse_unaccounted_listed_runs,
    refuse_unfetched_listed_runs,
)
from tasks.shared.baseline_inventory.runner_labels import (
    refuse_changed_runner_labels,
)
from tasks.shared.baseline_inventory.saved_evidence import SavedEvidence
from tasks.shared.baseline_inventory.scheduled_run import (
    refuse_superseded_runtime_pin_guard_run,
    refuse_unconfirmed_superseded_scheduled_runs,
)
from tasks.shared.baseline_inventory.staleness import refuse_stale_checks
from tasks.shared.baseline_inventory.window import (
    BaselineWindow,
    refuse_earlier_opening_runs,
    refuse_misrecorded_cut_off,
    refuse_runs_outside_the_window,
    refuse_superseded_opening_marker,
)
from tasks.shared.baseline_inventory.window_rules import (
    refuse_unconfirmed_window_rules,
)

type InputsCheck = Callable[[RecordedChoices, SavedEvidence], None]
type RunsCheck = Callable[
    [RecordedChoices, SavedEvidence, CopiedRuns, BaselineWindow], None
]

INPUTS_CHECKS: Final[tuple[InputsCheck, ...]] = (
    refuse_stale_checks,
    refuse_superseded_opening_marker,
    refuse_unfounded_copy_manifest_reads,
    refuse_unlogged_evidence,
    refuse_stale_improvement_pull_requests,
    refuse_misrecorded_improvement_merges,
    refuse_incomplete_listings,
    refuse_misrecorded_listing_time,
    refuse_unrecorded_api_reads,
    refuse_api_request_limit_breach,
)
RUNS_CHECKS: Final[tuple[RunsCheck, ...]] = (
    refuse_unqualified_runs_in_the_set,
    refuse_qualifying_runs_left_out,
    refuse_runs_outside_the_window,
    refuse_misrecorded_cut_off,
    refuse_changed_runner_labels,
    refuse_uncovered_listing_ranges,
    refuse_stale_listings,
    refuse_unfetched_listed_runs,
    refuse_unaccounted_listed_runs,
    refuse_earlier_opening_runs,
    refuse_superseded_runtime_pin_guard_run,
    refuse_unconfirmed_superseded_scheduled_runs,
    refuse_unattributed_pull_request_runs,
    refuse_unverifiable_pull_request_heads,
    refuse_improvements_named_in_pull_requests,
    refuse_unsaved_contending_runs,
    refuse_unrecorded_contending_runs,
    refuse_unconfirmed_window_rules,
)


def refuse_unvouched_inputs(
    choices: RecordedChoices, evidence: SavedEvidence
) -> None:
    for check in INPUTS_CHECKS:
        check(choices, evidence)


def refuse_unvouched_runs(
    choices: RecordedChoices,
    evidence: SavedEvidence,
    copied_runs: CopiedRuns,
    window: BaselineWindow,
) -> None:
    for check in RUNS_CHECKS:
        check(choices, evidence, copied_runs, window)
