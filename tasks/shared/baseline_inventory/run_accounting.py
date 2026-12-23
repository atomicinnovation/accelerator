from collections.abc import Iterator

from tasks.shared.baseline_inventory.choices import RecordedChoices
from tasks.shared.baseline_inventory.copied_runs import CopiedRuns
from tasks.shared.baseline_inventory.errors import (
    UnaccountedListedRunError,
    UnfetchedListedRunError,
)
from tasks.shared.baseline_inventory.saved_evidence import (
    MAIN_RUNS,
    ListedRun,
    SavedEvidence,
)
from tasks.shared.baseline_inventory.window import BaselineWindow
from tasks.shared.ci_timing.baseline_inventory import AttemptId


def _required_attempts(run: ListedRun, window: BaselineWindow) -> Iterator[int]:
    latest = run.latest_attempt
    if window.contains(run.created_at):
        yield 1
    if latest > 1 and window.contains(run.run_started_at):
        yield latest
    if run.created_at <= window.cut_off and run.run_started_at >= window.start:
        yield from range(2, latest)


def required_listed_attempts(
    evidence: SavedEvidence, window: BaselineWindow
) -> Iterator[AttemptId]:
    for run in evidence.listed_runs().values():
        if MAIN_RUNS.holds(run.workflow_path):
            for attempt in sorted(set(_required_attempts(run, window))):
                yield run.attempt(attempt)


def refuse_unfetched_listed_runs(
    choices: RecordedChoices,
    evidence: SavedEvidence,
    copied_runs: CopiedRuns,
    window: BaselineWindow,
) -> None:
    for attempt in required_listed_attempts(evidence, window):
        if attempt not in evidence.copies:
            raise UnfetchedListedRunError(
                f"the listing holds Main attempt {attempt}, which the window "
                f"from {window.start.isoformat()} to the cut-off "
                f"{window.cut_off.isoformat()} requires, and the root holds "
                f"no copy of it; fetch it with the operator script's "
                f"fetch_run, through the reopened root"
            )


def refuse_unaccounted_listed_runs(
    choices: RecordedChoices,
    evidence: SavedEvidence,
    copied_runs: CopiedRuns,
    window: BaselineWindow,
) -> None:
    for attempt in required_listed_attempts(evidence, window):
        if attempt in evidence.copies and attempt not in choices.accounted_runs:
            raise UnaccountedListedRunError(
                f"Main attempt {attempt} is listed in the window and copied, "
                f"but no list holds it; record it in the_set, or in "
                f"runs_left_out with its reason"
            )
