import dataclasses
from collections.abc import Callable, Collection, Mapping, Sequence
from datetime import datetime, timedelta
from enum import StrEnum, unique
from typing import Protocol, Self

from tasks.shared.clock import Clock

from .actions_state import ActionsState
from .branches import Arm, ExperimentBranch
from .budget import BudgetGate, BudgetLimit
from .history import RUN_LISTING_PATIENCE, ArmAttempt
from .refusals import TransientRefusalError
from .run_plan import ExperimentRunPlan
from .runs import AttemptRun, AttemptRunState, GateReasons

POLL_INTERVAL = timedelta(seconds=30)
OVERDUE_GRACE = timedelta(minutes=30)
MACOS_LIMITS = frozenset(
    {BudgetLimit.MACOS_CONCURRENCY, BudgetLimit.DAILY_MACOS_JOB_HOURS}
)


class RunNotFoundError(TransientRefusalError):
    def __init__(
        self, branches: Sequence[ExperimentBranch], resume: str
    ) -> None:
        minutes = int(RUN_LISTING_PATIENCE.total_seconds() // 60)
        super().__init__(
            f"no run appeared within {minutes} minutes of the push for "
            f"{', '.join(branch.name for branch in branches)}; the branches "
            f"stay on origin, and a re-run pushes again what has not landed: "
            f"{resume}"
        )


class RunOverdueError(TransientRefusalError):
    def __init__(
        self, run: AttemptRun, attempt: AwaitedAttempt, resume: str
    ) -> None:
        minutes = int(attempt.allowance.total_seconds() // 60)
        super().__init__(
            f"run {run.id} of {attempt.branch.name} is not complete "
            f"{minutes} minutes after its push, its plan's duration plus "
            f"{int(OVERDUE_GRACE.total_seconds() // 60)} minutes; wait for "
            f"it to finish or cancel it (gh run cancel {run.id}), then "
            f"re-run: {resume}"
        )


class RunTracking(Protocol):
    def run_for(self, branch: ExperimentBranch) -> AttemptRun | None: ...
    def run_listed_for(self, branch: ExperimentBranch) -> AttemptRun | None: ...
    def run_status(
        self, branch: ExperimentBranch, run_id: int
    ) -> AttemptRun: ...
    def gate_reasons(self, gate_job_id: int) -> GateReasons: ...


@unique
class Schedule(StrEnum):
    PAIRED = "paired attempts"
    ALTERNATING = "alternating single-repetition attempts"


def schedule_policy(
    paired: Sequence[ExperimentRunPlan], state: ActionsState, now: datetime
) -> Schedule:
    if not any(plan.macos_count for plan in paired):
        return Schedule.PAIRED
    gate = BudgetGate()
    if gate.macos_job_limit(state, now) <= 1:
        return Schedule.ALTERNATING
    pair_breaches_macos_limits = any(
        reading.breached
        for reading in gate.readings(state, paired, now)
        if reading.limit in MACOS_LIMITS
    )
    if pair_breaches_macos_limits:
        return Schedule.ALTERNATING
    return Schedule.PAIRED


def alternating_arm(
    toward_the_target: Mapping[Arm, int], lacking: Collection[Arm]
) -> Arm:
    order = tuple(Arm)
    return min(
        lacking, key=lambda arm: (toward_the_target[arm], order.index(arm))
    )


@dataclasses.dataclass(frozen=True)
class AwaitedAttempt:
    branch: ExperimentBranch
    pushed_at: datetime
    plan: ExperimentRunPlan
    run_id: int | None = None

    @classmethod
    def of(cls, attempt: ArmAttempt) -> Self:
        return cls(
            branch=attempt.pushed.branch,
            pushed_at=attempt.pushed.pushed_at,
            plan=attempt.pushed.plan,
            run_id=attempt.run.id if attempt.run else None,
        )

    @property
    def allowance(self) -> timedelta:
        return self.plan.duration + OVERDUE_GRACE


class RunWaiter:
    def __init__(
        self,
        tracker: RunTracking,
        clock: Clock,
        now: Callable[[], datetime],
    ) -> None:
        self._tracker = tracker
        self._clock = clock
        self._now = now

    def wait_until_listed(
        self,
        branches: Sequence[ExperimentBranch],
        pushed_at: datetime,
        resume: str,
    ) -> dict[ExperimentBranch, AttemptRun]:
        listed: dict[ExperimentBranch, AttemptRun] = {}
        while True:
            for branch in branches:
                if branch not in listed and (
                    run := self._tracker.run_listed_for(branch)
                ):
                    listed[branch] = run
            unlisted = [branch for branch in branches if branch not in listed]
            if not unlisted:
                return listed
            if self._now() - pushed_at >= RUN_LISTING_PATIENCE:
                raise RunNotFoundError(unlisted, resume)
            self._clock.sleep(POLL_INTERVAL.total_seconds())

    def wait_until_complete(
        self, awaited: Sequence[AwaitedAttempt], resume: str
    ) -> dict[ExperimentBranch, AttemptRun]:
        watched = list(awaited)
        completed: dict[ExperimentBranch, AttemptRun] = {}
        while len(completed) < len(watched):
            self._clock.sleep(POLL_INTERVAL.total_seconds())
            for index, attempt in enumerate(watched):
                if attempt.branch in completed:
                    continue
                run = self._current_run(attempt, resume)
                if run is None:
                    continue
                watched[index] = dataclasses.replace(attempt, run_id=run.id)
                if run.state is not AttemptRunState.IN_FLIGHT:
                    completed[attempt.branch] = run
                elif self._now() - attempt.pushed_at > attempt.allowance:
                    raise RunOverdueError(run, attempt, resume)
        return completed

    def _current_run(
        self, attempt: AwaitedAttempt, resume: str
    ) -> AttemptRun | None:
        if attempt.run_id is not None:
            return self._tracker.run_status(attempt.branch, attempt.run_id)
        run = self._tracker.run_listed_for(attempt.branch)
        if run is None and (
            self._now() - attempt.pushed_at >= RUN_LISTING_PATIENCE
        ):
            raise RunNotFoundError([attempt.branch], resume)
        return run
