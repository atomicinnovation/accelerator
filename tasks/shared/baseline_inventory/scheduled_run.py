from tasks.shared.baseline_inventory.choices import (
    LeftOutReason,
    RecordedChoices,
)
from tasks.shared.baseline_inventory.copied_runs import CopiedRuns
from tasks.shared.baseline_inventory.errors import (
    SupersededRuntimePinGuardRunError,
    UnconfirmedSupersededScheduledRunError,
    UnfetchedRuntimePinGuardRunError,
)
from tasks.shared.baseline_inventory.saved_evidence import (
    RUNTIME_PIN_GUARD_RUNS,
    ListedRun,
    ListingRequest,
    SavedEvidence,
)
from tasks.shared.baseline_inventory.window import BaselineWindow
from tasks.shared.ci_timing.baseline_inventory import run_and_attempt


def _latest_before_the_baseline(
    evidence: SavedEvidence, window: BaselineWindow
) -> ListedRun | None:
    return max(
        (
            run
            for run in evidence.listed_runs().values()
            if RUNTIME_PIN_GUARD_RUNS.holds(run.workflow_path)
            and run.created_at < window.baseline_main_attempt
        ),
        key=lambda run: run.created_at,
        default=None,
    )


def refuse_superseded_runtime_pin_guard_run(
    choices: RecordedChoices,
    evidence: SavedEvidence,
    copied_runs: CopiedRuns,
    window: BaselineWindow,
) -> None:
    latest = _latest_before_the_baseline(evidence, window)
    chosen = choices.runtime_pin_guard_run
    if latest is None or latest.run_id == run_and_attempt(chosen)[0]:
        return
    attempt = latest.attempt(latest.latest_attempt)
    described = (
        f"runtime_pin_guard_run {chosen} is not the latest runtime-pin-guard"
        f".yml run created before the baseline main run's attempt at "
        f"{window.baseline_main_attempt.isoformat()}: {attempt} is"
    )
    if any(
        run_and_attempt(copy)[0] == latest.run_id for copy in evidence.copies
    ):
        raise SupersededRuntimePinGuardRunError(
            f"{described}; record runtime_pin_guard_run {attempt}, and leave "
            f"{chosen} out as superseded-scheduled-run"
        )
    raise UnfetchedRuntimePinGuardRunError(
        f"{described}, and the root holds no copy of it; fetch it with the "
        f"operator script's fetch_run, through the reopened root"
    )


def _listed_guard_runs(evidence: SavedEvidence) -> set[int]:
    return {
        run.run_id
        for listing in evidence.listings.values()
        if listing.read is not None
        and ListingRequest.parse(listing.read.request).scope
        == RUNTIME_PIN_GUARD_RUNS
        for run in listing.runs
    }


def refuse_unconfirmed_superseded_scheduled_runs(
    choices: RecordedChoices,
    evidence: SavedEvidence,
    copied_runs: CopiedRuns,
    window: BaselineWindow,
) -> None:
    listed = _listed_guard_runs(evidence)
    scheduled = run_and_attempt(choices.runtime_pin_guard_run)[0]
    for left_out in choices.runs_left_out:
        if left_out.reason is not LeftOutReason.SUPERSEDED_SCHEDULED_RUN:
            continue
        run_id = run_and_attempt(left_out.run)[0]
        if run_id == scheduled or run_id not in listed:
            raise UnconfirmedSupersededScheduledRunError(
                f"run {left_out.run} is left out as {left_out.reason}, but it "
                f"is the scheduled run or no runtime-pin-guard-runs slice "
                f"lists it; leave out as {left_out.reason} only an older "
                f"listed runtime-pin-guard.yml run"
            )
