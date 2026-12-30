from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from tasks.shared.baseline_coverage.accounting import Accounting
from tasks.shared.baseline_coverage.checks import (
    CheckJudgement,
    expected_scheduled_checks,
    judge_checks,
)
from tasks.shared.baseline_coverage.commit_history import CommitHistory
from tasks.shared.baseline_coverage.experiment_ledger import ExperimentLedger
from tasks.shared.baseline_coverage.lane_counts import FallenLane, fallen_lanes
from tasks.shared.baseline_coverage.ledger_entries import MalformedLedgerEntry
from tasks.shared.baseline_coverage.named_commits import (
    NamedCommit,
    NamedCommitJudgement,
    judge_named_commits,
    named_commits_of,
)
from tasks.shared.baseline_coverage.observations import (
    ReadingNotReported,
    RunsShown,
    runs_shown,
)
from tasks.shared.baseline_coverage.references import (
    ReferenceJudgement,
    judge_references,
)
from tasks.shared.baseline_coverage.runs import RunStandings, run_standings
from tasks.shared.baseline_coverage.test_layouts import TestLayouts
from tasks.shared.ci_timing.baseline_inventory import (
    AttemptId,
    BaselineInventory,
    CheckKey,
    attempt_id_of,
)
from tasks.shared.ci_timing.errors import RepeatedRunError
from tasks.shared.ci_timing.record import CiRunRecord


@dataclass(frozen=True, slots=True)
class CoverageSources:
    inventory: Path
    ledger: Path


@dataclass(frozen=True, slots=True)
class UnreadRun:
    run: str
    error: str


@dataclass(frozen=True, slots=True)
class Coverage:
    inventory: BaselineInventory
    standings: RunStandings
    unread: tuple[UnreadRun, ...]
    malformed: tuple[MalformedLedgerEntry, ...]
    named_commits: tuple[NamedCommitJudgement, ...]
    references: tuple[ReferenceJudgement, ...]
    checks: tuple[CheckJudgement, ...]
    fallen: tuple[FallenLane, ...]
    not_reported: tuple[ReadingNotReported, ...]
    checks_not_counted: Mapping[AttemptId, tuple[CheckKey, ...]]

    @property
    def holds(self) -> bool:
        judgements = (*self.references, *self.checks)
        return not (
            self.unread
            or self.malformed
            or self.fallen
            or any(
                judgement.accounting is Accounting.MISSING
                for judgement in judgements
            )
        )


def _readings_not_reported(
    shown: RunsShown,
) -> tuple[ReadingNotReported, ...]:
    return tuple(
        dict.fromkeys(
            reading
            for by_place in (shown.counted, shown.sources)
            for runs in by_place.values()
            for shows in runs
            for reading in shows.not_reported
        )
    )


def _refuse_repeated_attempts(records: Sequence[CiRunRecord]) -> None:
    attempts = [attempt_id_of(record) for record in records]
    if repeated := sorted(
        {attempt for attempt in attempts if attempts.count(attempt) > 1}
    ):
        raise RepeatedRunError(
            f"run attempts given more than once: {', '.join(repeated)}; "
            f"name each run attempt once with --run"
        )


def judge_coverage(
    inventory: BaselineInventory,
    ledger: ExperimentLedger,
    arguments: Sequence[NamedCommit],
    records: Sequence[CiRunRecord],
    unread: Sequence[UnreadRun],
    history: CommitHistory,
    test_layouts: TestLayouts,
) -> Coverage:
    _refuse_repeated_attempts(records)
    named = named_commits_of(arguments, ledger.recorded_commits())
    gate_changes = ledger.gate_changes
    standings = run_standings(records, inventory, history)
    named_commits = judge_named_commits(
        named,
        standings,
        records,
        inventory.baseline_commit,
        history,
        test_layouts,
    )
    shown = runs_shown(
        standings, expected_scheduled_checks(inventory, gate_changes)
    )
    return Coverage(
        inventory=inventory,
        standings=standings,
        unread=tuple(unread),
        malformed=ledger.malformed,
        named_commits=named_commits,
        references=judge_references(
            inventory, gate_changes, named_commits, shown
        ),
        checks=judge_checks(inventory, gate_changes, shown),
        fallen=fallen_lanes(inventory, gate_changes, named_commits, shown),
        not_reported=_readings_not_reported(shown),
        checks_not_counted=shown.checks_not_counted,
    )
