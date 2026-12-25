import dataclasses
from collections.abc import Callable, Iterator, Sequence
from datetime import datetime, timedelta
from enum import StrEnum, unique

from .actions_state import ActionsState, JobPhase, ListedJob
from .refusals import TransientRefusalError
from .run_plan import ExperimentRunPlan
from .wall_clock import UtcDay

EXPERIMENT_RUNS_A_DAY = 60


@unique
class BudgetLimit(StrEnum):
    MACOS_CONCURRENCY = "at most 1 macOS experiment job at a time, 2 off-peak"
    EXPERIMENT_CONCURRENCY = "at most 5 concurrent experiment jobs"
    DAILY_RUNS = f"at most {EXPERIMENT_RUNS_A_DAY} experiment runs a day"
    RUNS_IN_FLIGHT = "at most 2 experiment runs in flight"
    REAL_JOB_QUEUED = "a real run has a job queued for over 3 minutes"
    REAL_MACOS_JOB = "a real run has a macOS job queued or running"
    BUSY_PIPELINE = "3 or more real runs are in progress"


@dataclasses.dataclass(frozen=True)
class BudgetBreach:
    limit: BudgetLimit
    detail: str


@dataclasses.dataclass(frozen=True)
class BudgetReading:
    limit: BudgetLimit
    detail: str
    breached: bool


class BudgetBreachedError(TransientRefusalError):
    def __init__(self, breaches: Sequence[BudgetBreach]) -> None:
        self.reasons: list[tuple[BudgetLimit, str]] = [
            (breach.limit, breach.detail) for breach in breaches
        ]
        super().__init__(
            "\n".join(f"{limit}: {detail}" for limit, detail in self.reasons)
        )


@dataclasses.dataclass(frozen=True)
class Budget:
    macos_jobs_at_peak: int = 1
    macos_jobs_off_peak: int = 2
    quiet_before_off_peak: timedelta = timedelta(minutes=30)
    experiment_jobs: int = 5
    runs_a_day: int = EXPERIMENT_RUNS_A_DAY
    runs_in_flight: int = 2
    real_job_queue_patience: timedelta = timedelta(minutes=3)
    real_runs_in_progress: int = 2


EPIC_BUDGET = Budget()

type LimitCheck = Callable[
    [ActionsState, Sequence[ExperimentRunPlan], datetime], BudgetReading
]


class BudgetGate:
    def __init__(self, budget: Budget = EPIC_BUDGET) -> None:
        self._budget = budget

    def breaches(
        self,
        state: ActionsState,
        planned: Sequence[ExperimentRunPlan],
        now: datetime,
    ) -> list[BudgetBreach]:
        return [
            BudgetBreach(reading.limit, reading.detail)
            for reading in self.readings(state, planned, now)
            if reading.breached
        ]

    def readings(
        self,
        state: ActionsState,
        planned: Sequence[ExperimentRunPlan],
        now: datetime,
    ) -> list[BudgetReading]:
        checks: tuple[LimitCheck, ...] = (
            self._macos_concurrency,
            self._experiment_concurrency,
            self._daily_runs,
            self._runs_in_flight,
            self._real_job_queued,
            self._real_macos_job,
            self._busy_pipeline,
        )
        return [check(state, planned, now) for check in checks]

    def _macos_concurrency(
        self,
        state: ActionsState,
        planned: Sequence[ExperimentRunPlan],
        now: datetime,
    ) -> BudgetReading:
        planned_jobs = sum(plan.macos_contribution for plan in planned)
        jobs = planned_jobs + sum(
            run.plan_or_worst_case.macos_contribution
            for run in state.experiment_runs_in_flight
        )
        limit = self.macos_job_limit(state, now)
        period = "off-peak" if self._is_off_peak(state, now) else "peak"
        return BudgetReading(
            BudgetLimit.MACOS_CONCURRENCY,
            f"{jobs} against a limit of {limit} macOS experiment jobs at "
            f"{period}",
            breached=bool(planned_jobs) and jobs > limit,
        )

    def macos_job_limit(self, state: ActionsState, now: datetime) -> int:
        if self._is_off_peak(state, now):
            return self._budget.macos_jobs_off_peak
        return self._budget.macos_jobs_at_peak

    def _is_off_peak(self, state: ActionsState, now: datetime) -> bool:
        return all(
            now - run.last_active >= self._budget.quiet_before_off_peak
            for run in state.real_runs
        )

    def _experiment_concurrency(
        self,
        state: ActionsState,
        planned: Sequence[ExperimentRunPlan],
        now: datetime,
    ) -> BudgetReading:
        jobs = sum(plan.contribution for plan in planned) + sum(
            run.plan_or_worst_case.contribution
            for run in state.experiment_runs_in_flight
        )
        return self._beyond(
            BudgetLimit.EXPERIMENT_CONCURRENCY,
            jobs,
            self._budget.experiment_jobs,
            "concurrent experiment jobs",
        )

    def _daily_runs(
        self,
        state: ActionsState,
        planned: Sequence[ExperimentRunPlan],
        now: datetime,
    ) -> BudgetReading:
        today = UtcDay.of(now)
        runs = len(planned) + sum(
            today.holds(run.created_at) for run in state.experiment_runs
        )
        return BudgetReading(
            BudgetLimit.DAILY_RUNS,
            f"{runs} against a limit of {self._budget.runs_a_day} experiment "
            f"runs on {today.date}; {today.clears}",
            breached=runs > self._budget.runs_a_day,
        )

    def _runs_in_flight(
        self,
        state: ActionsState,
        planned: Sequence[ExperimentRunPlan],
        now: datetime,
    ) -> BudgetReading:
        return self._beyond(
            BudgetLimit.RUNS_IN_FLIGHT,
            len(planned) + len(state.experiment_runs_in_flight),
            self._budget.runs_in_flight,
            "experiment runs in flight",
        )

    def _real_job_queued(
        self,
        state: ActionsState,
        planned: Sequence[ExperimentRunPlan],
        now: datetime,
    ) -> BudgetReading:
        waits = [now - job.created_at for job in _real_jobs_queued(state)]
        longest = max(waits, default=timedelta())
        patience = self._budget.real_job_queue_patience
        return BudgetReading(
            BudgetLimit.REAL_JOB_QUEUED,
            f"{_minutes_and_seconds(longest)} against a limit of "
            f"{_minutes_and_seconds(patience)} queued",
            breached=longest > patience,
        )

    def _real_macos_job(
        self,
        state: ActionsState,
        planned: Sequence[ExperimentRunPlan],
        now: datetime,
    ) -> BudgetReading:
        jobs = sum(
            job.on_macos and job.phase in {JobPhase.QUEUED, JobPhase.RUNNING}
            for run in state.real_runs
            for job in run.jobs
        )
        return self._beyond(
            BudgetLimit.REAL_MACOS_JOB,
            jobs,
            0,
            "real macOS jobs queued or running",
        )

    def _busy_pipeline(
        self,
        state: ActionsState,
        planned: Sequence[ExperimentRunPlan],
        now: datetime,
    ) -> BudgetReading:
        return self._beyond(
            BudgetLimit.BUSY_PIPELINE,
            sum(run.in_progress for run in state.real_runs),
            self._budget.real_runs_in_progress,
            "real runs in progress",
        )

    @staticmethod
    def _beyond(
        limit: BudgetLimit, value: int, most: int, counted: str
    ) -> BudgetReading:
        return BudgetReading(
            limit,
            f"{value} against a limit of {most} {counted}",
            breached=value > most,
        )


def _real_jobs_queued(state: ActionsState) -> Iterator[ListedJob]:
    for run in state.real_runs:
        yield from (job for job in run.jobs if job.phase is JobPhase.QUEUED)


def _minutes_and_seconds(duration: timedelta) -> str:
    seconds = int(duration.total_seconds())
    return f"{seconds // 60}m{seconds % 60:02d}s"
