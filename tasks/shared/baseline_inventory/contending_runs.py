from collections.abc import Iterator
from pathlib import PurePosixPath
from typing import Final

from tasks.shared.baseline_inventory.choices import RecordedChoices, TimeSpan
from tasks.shared.baseline_inventory.copied_runs import CopiedRuns
from tasks.shared.baseline_inventory.errors import (
    UnrecordedContendingRunError,
    UnsavedContendingRunError,
)
from tasks.shared.baseline_inventory.saved_evidence import (
    ListedRun,
    SavedEvidence,
)
from tasks.shared.baseline_inventory.window import BaselineWindow
from tasks.shared.ci_timing.baseline_inventory import AttemptId

EXPERIMENT_BRANCH_PREFIX: Final = "ci-experiment/"


def is_experiment_branch(branch: str | None) -> bool:
    return branch is not None and branch.startswith(EXPERIMENT_BRANCH_PREFIX)


def _contends(run: ListedRun, choices: RecordedChoices) -> bool:
    return (
        is_experiment_branch(run.head_branch)
        or PurePosixPath(run.workflow_path).name
        in choices.listing.contending_workflows
    )


def _contending_attempts(
    choices: RecordedChoices, evidence: SavedEvidence, window: BaselineWindow
) -> Iterator[AttemptId]:
    horizon = TimeSpan(started_at=window.start, ended_at=window.horizon_end)
    for run in evidence.listed_runs().values():
        span = TimeSpan(started_at=run.created_at, ended_at=run.updated_at)
        if _contends(run, choices) and span.meets(horizon):
            yield from (run.attempt(number) for number in run.attempts())


def refuse_unsaved_contending_runs(
    choices: RecordedChoices,
    evidence: SavedEvidence,
    copied_runs: CopiedRuns,
    window: BaselineWindow,
) -> None:
    for attempt in _contending_attempts(choices, evidence, window):
        if attempt not in evidence.contending_jobs:
            raise UnsavedContendingRunError(
                f"listed contending run {attempt} ran between the window's "
                f"start and the set's latest job completion, and its jobs "
                f"page is not saved; save it with the operator script's "
                f"save_contending_jobs, through the reopened root"
            )


def refuse_unrecorded_contending_runs(
    choices: RecordedChoices,
    evidence: SavedEvidence,
    copied_runs: CopiedRuns,
    window: BaselineWindow,
) -> None:
    recorded = {contending.run for contending in choices.contending_runs}
    for attempt in _contending_attempts(choices, evidence, window):
        if attempt in evidence.contending_jobs and attempt not in recorded:
            raise UnrecordedContendingRunError(
                f"contending run {attempt} has a saved jobs page but is not in "
                f"contending_runs; record it there with its kind"
            )
