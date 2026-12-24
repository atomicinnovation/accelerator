from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Final, Self

from tasks.shared.baseline_inventory.choices import (
    ContractFix,
    Merged,
    RecordedChoices,
    recorded_instant,
)
from tasks.shared.baseline_inventory.copied_runs import CopiedRuns
from tasks.shared.baseline_inventory.derived_runs import attempt_time
from tasks.shared.baseline_inventory.errors import (
    EarlierOpeningRunError,
    MisrecordedCutOffError,
    RunOutsideWindowError,
    SupersededOpeningMarkerError,
    UnreadableAncestryError,
)
from tasks.shared.baseline_inventory.saved_evidence import (
    EVERY_WORKFLOW,
    MAIN_RUNS,
    RUNTIME_PIN_GUARD_RUNS,
    DateRange,
    ListedRun,
    ListingScope,
    SavedEvidence,
    utc_day,
)

MAIN_BRANCH: Final = "main"
RERUN_DAYS: Final = timedelta(days=30)
SCHEDULED_RUN_DAYS: Final = timedelta(days=2)


@dataclass(frozen=True, slots=True)
class BaselineWindow:
    start: datetime
    cut_off: datetime
    first_improvement_merge: datetime | None
    horizon_end: datetime
    baseline_main_attempt: datetime

    @classmethod
    def of(cls, choices: RecordedChoices, copied_runs: CopiedRuns) -> Self:
        opening = copied_runs.records[choices.window_opening.opening_run]
        merge = choices.first_improvement_merge
        return cls(
            start=attempt_time(opening),
            cut_off=choices.cut_off,
            first_improvement_merge=None if merge is None else merge.merged_at,
            horizon_end=copied_runs.latest_set_job_completion(),
            baseline_main_attempt=attempt_time(
                copied_runs.derived.baseline_main
            ),
        )

    def contains(self, attempt_time: datetime) -> bool:
        return self.start <= attempt_time <= self.cut_off

    def required_listing_dates(self, scope: ListingScope) -> DateRange | None:
        reruns_from = utc_day(self.start - RERUN_DAYS)
        if scope == MAIN_RUNS:
            return DateRange(reruns_from, utc_day(self.cut_off))
        if scope == EVERY_WORKFLOW:
            return DateRange(reruns_from, utc_day(self.horizon_end))
        if scope == RUNTIME_PIN_GUARD_RUNS:
            return DateRange(
                utc_day(self.start - SCHEDULED_RUN_DAYS),
                utc_day(self.baseline_main_attempt),
            )
        return None


def _refuse_set_runs_without_the_opening_marker(
    choices: RecordedChoices,
) -> None:
    marker = choices.window_opening.opening_marker
    for run in choices.the_set:
        ancestry = choices.ancestry_of(run)
        if ancestry is None:
            continue
        if not any(
            each.marker == marker and each.contained
            for each in ancestry.contains
        ):
            raise RunOutsideWindowError(
                f"run {run} in the_set does not contain the opening marker "
                f"{marker!r}, so it ran before the window opened; leave it "
                f"out as before-opening-marker"
            )


def refuse_runs_outside_the_window(
    choices: RecordedChoices,
    evidence: SavedEvidence,
    copied_runs: CopiedRuns,
    window: BaselineWindow,
) -> None:
    _refuse_set_runs_without_the_opening_marker(choices)
    opening = choices.window_opening.opening_run
    merge = window.first_improvement_merge
    for run in choices.the_set:
        started = attempt_time(copied_runs.records[run])
        if started < window.start:
            raise RunOutsideWindowError(
                f"run {run} in the_set started at {started.isoformat()}, "
                f"before the window opens at {window.start.isoformat()} "
                f"with its opening run {opening}; leave it out as "
                f"before-opening-marker, or open the window with the "
                f"earliest attempt of the set"
            )
        if merge is not None and started >= merge:
            raise RunOutsideWindowError(
                f"run {run} in the_set started at {started.isoformat()}, "
                f"not before the first improvement merged at "
                f"{merge.isoformat()}; leave it out as "
                f"after-first-improvement-merge"
            )


def refuse_misrecorded_cut_off(
    choices: RecordedChoices,
    evidence: SavedEvidence,
    copied_runs: CopiedRuns,
    window: BaselineWindow,
) -> None:
    latest = max(
        attempt_time(copied_runs.records[run]) for run in choices.the_set
    )
    if choices.cut_off != latest:
        raise MisrecordedCutOffError(
            f"the cut_off {choices.cut_off.isoformat()} is not the latest "
            f"attempt time in the_set, {latest.isoformat()}; record "
            f'"cut_off": "{recorded_instant(latest)}"'
        )


def _latest_contract_fix(
    choices: RecordedChoices, merged: dict[str, Merged]
) -> tuple[ContractFix, str, Merged] | None:
    fixes = [
        (fix, name, merge)
        for fix in choices.contract_fixes
        for name, merge in merged.items()
        if merge.commit == fix.commit
    ]
    if not fixes:
        return None
    return max(fixes, key=lambda each: each[2].merged_at)


def refuse_superseded_opening_marker(
    choices: RecordedChoices, evidence: SavedEvidence
) -> None:
    merged = {
        marker.name: marker.merge
        for marker in choices.ancestry_markers
        if isinstance(marker.merge, Merged)
    }
    latest = _latest_contract_fix(choices, merged)
    if latest is None:
        return
    fix, fix_marker, fix_merge = latest
    opening = choices.window_opening.opening_marker
    if merged[opening].commit != fix_merge.commit:
        raise SupersededOpeningMarkerError(
            f"the window is opened by marker {opening!r}, but the latest "
            f"contract fix, {fix.summary!r}, merged later as marker "
            f"{fix_marker!r} at {fix_merge.merged_at.isoformat()}; open the "
            f"window with marker {fix_marker!r} and its opening run"
        )


def _earlier_push_runs_on_main(
    evidence: SavedEvidence, opening_run_id: int, opened: datetime
) -> list[ListedRun]:
    return [
        run
        for run in evidence.listed_runs().values()
        if MAIN_RUNS.holds(run.workflow_path)
        and run.event == "push"
        and run.head_branch == MAIN_BRANCH
        and run.run_id != opening_run_id
        and run.created_at < opened
    ]


def refuse_earlier_opening_runs(
    choices: RecordedChoices,
    evidence: SavedEvidence,
    copied_runs: CopiedRuns,
    window: BaselineWindow,
) -> None:
    opening = copied_runs.records[choices.window_opening.opening_run]
    name = choices.window_opening.opening_marker
    marker = next(
        each.merge
        for each in choices.ancestry_markers
        if each.name == name and isinstance(each.merge, Merged)
    )
    port = copied_runs.ancestry
    for run in _earlier_push_runs_on_main(
        evidence, opening.run_id, opening.created_at
    ):
        for commit in (run.head_commit, marker.commit):
            if not port.has_commit(commit):
                raise UnreadableAncestryError(
                    f"commit {commit}, of listed push run {run.run_id} or of "
                    f"the opening marker {name!r}, is not in the checkout, so "
                    f"whether that earlier run contains the marker cannot be "
                    f"asked; fetch main and run the task again"
                )
        if port.is_ancestor(marker.commit, run.head_commit):
            raise EarlierOpeningRunError(
                f"listed push run {run.run_id}, created "
                f"{run.created_at.isoformat()}, before the opening run "
                f"{choices.window_opening.opening_run}, contains the opening "
                f"marker {name!r}; open the window with the earliest push run "
                f"on main that contains it"
            )
