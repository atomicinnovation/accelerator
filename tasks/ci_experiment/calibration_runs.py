import dataclasses
from collections.abc import Callable, Collection, Mapping
from datetime import datetime
from typing import Protocol

from tasks.shared.paths import REPO_ROOT

from .api_requests import ApiRequestRecord, CountedGh
from .branches import Arm
from .gh import run_gh
from .github_repository import GitHubRepository
from .history import ArmHistory, AttemptStanding, PushedAttempts
from .push import UnknownSlugError
from .refusals import ChangeRequiredError
from .runs import RunTracker
from .schedule import RunTracking
from .vcs import AttemptBranches, JjExperimentRepository
from .wall_clock import utc_now


class NotAnAaExperimentError(ChangeRequiredError):
    def __init__(self, branch: str, baseline: str, candidate: str) -> None:
        super().__init__(
            f"{branch} measures the baseline {baseline} against the "
            f"candidate {candidate}; a calibration reads an A/A experiment, "
            f"whose arms are the same commit"
        )


class RunNotInExperimentError(ChangeRequiredError):
    def __init__(
        self, run_id: int, slug: str, settled: Collection[int]
    ) -> None:
        listed = ", ".join(str(each) for each in sorted(settled)) or "none"
        super().__init__(
            f"run {run_id} is no settled run of the experiment {slug}; its "
            f"settled runs are: {listed}"
        )


class RunsRequiredOfflineError(ChangeRequiredError):
    def __init__(self) -> None:
        super().__init__(
            "offline, no run standings can be read: name the runs to read "
            "with --run"
        )


class LocalAttemptHistory(Protocol):
    def local_history(self, slug: str, arm: Arm) -> PushedAttempts: ...


@dataclasses.dataclass(frozen=True)
class CalibrationRun:
    run_id: int
    arm: Arm | None


@dataclasses.dataclass(frozen=True)
class CalibrationRuns:
    runs: tuple[CalibrationRun, ...]
    toward_the_target: Mapping[Arm, int] | None


@dataclasses.dataclass(frozen=True)
class CalibrationPorts:
    attempt_branches: AttemptBranches
    run_tracker: RunTracking
    now: Callable[[], datetime]


@dataclasses.dataclass(frozen=True)
class LiveHarness:
    repository: JjExperimentRepository
    github: GitHubRepository
    request_record: ApiRequestRecord
    gh: CountedGh


def live_harness() -> LiveHarness:
    repository = JjExperimentRepository(REPO_ROOT)
    github = repository.origin()
    record = ApiRequestRecord.of(github)
    return LiveHarness(repository, github, record, CountedGh(record, run_gh))


def live_calibration_ports() -> CalibrationPorts:
    harness = live_harness()
    return CalibrationPorts(
        attempt_branches=harness.repository,
        run_tracker=RunTracker(str(harness.github), harness.gh),
        now=utc_now,
    )


def _refuse_unless_aa(
    slug: str, histories: Mapping[Arm, PushedAttempts]
) -> None:
    attempts = [
        attempt for pushed in histories.values() for attempt in pushed.attempts
    ]
    if not attempts:
        raise UnknownSlugError(slug)
    for attempt in attempts:
        if attempt.record.baseline != attempt.record.candidate:
            raise NotAnAaExperimentError(
                attempt.branch.name,
                attempt.record.baseline,
                attempt.record.candidate,
            )


def calibration_runs(
    slug: str,
    *,
    attempt_branches: AttemptBranches,
    run_tracker: RunTracking,
    now: Callable[[], datetime],
    narrowed_to: Collection[int] = (),
) -> CalibrationRuns:
    histories = {arm: attempt_branches.history(slug, arm) for arm in Arm}
    _refuse_unless_aa(slug, histories)
    settled: list[CalibrationRun] = []
    toward_the_target: dict[Arm, int] = {}
    for arm, pushed in histories.items():
        runs = {
            attempt.branch: run_tracker.run_for(attempt.branch)
            for attempt in pushed.attempts
        }
        history = ArmHistory.of(arm, pushed, runs, now())
        toward_the_target[arm] = history.tally.toward_the_target
        settled += [
            CalibrationRun(attempt.run.id, arm)
            for attempt in history.attempts
            if attempt.standing is AttemptStanding.LANDED
            and attempt.run is not None
        ]
    settled_ids = {run.run_id for run in settled}
    for run_id in narrowed_to:
        if run_id not in settled_ids:
            raise RunNotInExperimentError(run_id, slug, settled_ids)
    return CalibrationRuns(
        runs=tuple(
            run
            for run in settled
            if not narrowed_to or run.run_id in narrowed_to
        ),
        toward_the_target=toward_the_target,
    )


def offline_calibration_runs(
    slug: str,
    attempt_branches: LocalAttemptHistory,
    *,
    run_ids: Collection[int],
) -> CalibrationRuns:
    if not run_ids:
        raise RunsRequiredOfflineError
    _refuse_unless_aa(
        slug, {arm: attempt_branches.local_history(slug, arm) for arm in Arm}
    )
    return CalibrationRuns(
        runs=tuple(CalibrationRun(run_id, None) for run_id in run_ids),
        toward_the_target=None,
    )
