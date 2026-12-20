import dataclasses
from collections.abc import Callable, Iterator, Sequence
from datetime import datetime, timedelta
from enum import StrEnum, unique

from .actions_state import ActionsState, ExperimentRun, JobPhase, ListedJob
from .refusals import TransientRefusalError
from .run_plan import ExperimentRunPlan
from .wall_clock import UtcDay


@unique
class BudgetLimit(StrEnum):
    MACOS_CONCURRENCY = "at most 1 macOS experiment job at a time, 2 off-peak"
    EXPERIMENT_CONCURRENCY = "at most 5 concurrent experiment jobs"
    DAILY_RUNS = "at most 24 experiment runs a day"
    RUNS_IN_FLIGHT = "at most 2 experiment runs in flight"
    DAILY_MACOS_JOB_HOURS = "at most 4 macOS job-hours a day"
    REAL_JOB_QUEUED = "a real run has a job queued for over 3 minutes"
    REAL_MACOS_JOB = "a real run has a macOS job queued or running"
    BUSY_PIPELINE = "3 or more real runs are in progress"


@dataclasses.dataclass(frozen=True)
class BudgetBreach:
    limit: BudgetLimit
    detail: str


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
    runs_a_day: int = 24
    runs_in_flight: int = 2
    macos_job_hours_a_day: timedelta = timedelta(hours=4)
    real_job_queue_patience: timedelta = timedelta(minutes=3)
    real_runs_in_progress: int = 2


EPIC_BUDGET = Budget()

type LimitCheck = Callable[
    [ActionsState, Sequence[ExperimentRunPlan], datetime], BudgetBreach | None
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
        checks: tuple[LimitCheck, ...] = (
            self._macos_concurrency,
            self._experiment_concurrency,
            self._daily_runs,
            self._runs_in_flight,
            self._daily_macos_job_hours,
            self._real_job_queued,
            self._real_macos_job,
            self._busy_pipeline,
        )
        return [
            breach
            for check in checks
            if (breach := check(state, planned, now)) is not None
        ]

    def _macos_concurrency(
        self,
        state: ActionsState,
        planned: Sequence[ExperimentRunPlan],
        now: datetime,
    ) -> BudgetBreach | None:
        planned_jobs = sum(plan.macos_contribution for plan in planned)
        if not planned_jobs:
            return None
        jobs = planned_jobs + sum(
            run.plan_or_worst_case.macos_contribution
            for run in state.experiment_runs_in_flight
        )
        off_peak = self._is_off_peak(state, now)
        limit = (
            self._budget.macos_jobs_off_peak
            if off_peak
            else self._budget.macos_jobs_at_peak
        )
        if jobs <= limit:
            return None
        period = "off-peak" if off_peak else "peak"
        return BudgetBreach(
            BudgetLimit.MACOS_CONCURRENCY,
            f"{jobs} against a limit of {limit} macOS experiment jobs at "
            f"{period}",
        )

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
    ) -> BudgetBreach | None:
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
    ) -> BudgetBreach | None:
        today = UtcDay.of(now)
        runs = len(planned) + sum(
            today.holds(run.created_at) for run in state.experiment_runs
        )
        if runs <= self._budget.runs_a_day:
            return None
        return BudgetBreach(
            BudgetLimit.DAILY_RUNS,
            f"{runs} against a limit of {self._budget.runs_a_day} experiment "
            f"runs on {today.date}; {today.clears}",
        )

    def _runs_in_flight(
        self,
        state: ActionsState,
        planned: Sequence[ExperimentRunPlan],
        now: datetime,
    ) -> BudgetBreach | None:
        return self._beyond(
            BudgetLimit.RUNS_IN_FLIGHT,
            len(planned) + len(state.experiment_runs_in_flight),
            self._budget.runs_in_flight,
            "experiment runs in flight",
        )

    def _daily_macos_job_hours(
        self,
        state: ActionsState,
        planned: Sequence[ExperimentRunPlan],
        now: datetime,
    ) -> BudgetBreach | None:
        planned_hours = sum(
            (plan.macos_job_hours for plan in planned), timedelta()
        )
        if not planned_hours:
            return None
        today = UtcDay.of(now)
        hours = planned_hours + sum(
            (_macos_job_hours_on(today, run) for run in state.experiment_runs),
            timedelta(),
        )
        limit = self._budget.macos_job_hours_a_day
        if hours <= limit:
            return None
        return BudgetBreach(
            BudgetLimit.DAILY_MACOS_JOB_HOURS,
            f"{_hours_and_minutes(hours)} against a limit of "
            f"{_hours_and_minutes(limit)} macOS job-hours on {today.date}; "
            f"{today.clears}",
        )

    def _real_job_queued(
        self,
        state: ActionsState,
        planned: Sequence[ExperimentRunPlan],
        now: datetime,
    ) -> BudgetBreach | None:
        waits = [now - job.created_at for job in _real_jobs_queued(state)]
        longest = max(waits, default=timedelta())
        patience = self._budget.real_job_queue_patience
        if longest <= patience:
            return None
        return BudgetBreach(
            BudgetLimit.REAL_JOB_QUEUED,
            f"{_minutes_and_seconds(longest)} against a limit of "
            f"{_minutes_and_seconds(patience)} queued",
        )

    def _real_macos_job(
        self,
        state: ActionsState,
        planned: Sequence[ExperimentRunPlan],
        now: datetime,
    ) -> BudgetBreach | None:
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
    ) -> BudgetBreach | None:
        return self._beyond(
            BudgetLimit.BUSY_PIPELINE,
            sum(run.in_progress for run in state.real_runs),
            self._budget.real_runs_in_progress,
            "real runs in progress",
        )

    @staticmethod
    def _beyond(
        limit: BudgetLimit, value: int, most: int, counted: str
    ) -> BudgetBreach | None:
        if value <= most:
            return None
        return BudgetBreach(
            limit, f"{value} against a limit of {most} {counted}"
        )


def _real_jobs_queued(state: ActionsState) -> Iterator[ListedJob]:
    for run in state.real_runs:
        yield from (job for job in run.jobs if job.phase is JobPhase.QUEUED)


def _macos_job_hours_on(day: UtcDay, run: ExperimentRun) -> timedelta:
    plan = run.plan_or_worst_case
    listed = [job for job in run.jobs if job.on_macos]
    hours = sum(
        (
            _job_hours(job, plan)
            for job in listed
            if day.holds(job.started_at or day.start)
        ),
        timedelta(),
    )
    if run.in_flight:
        unlisted = max(0, plan.macos_count - len(listed))
        hours += plan.timeout * unlisted
    return hours


def _job_hours(job: ListedJob, plan: ExperimentRunPlan) -> timedelta:
    if job.is_unfinished:
        return plan.timeout
    if job.started_at is None or job.completed_at is None:
        return timedelta()
    return job.completed_at - job.started_at


def _hours_and_minutes(duration: timedelta) -> str:
    minutes = int(duration.total_seconds()) // 60
    return f"{minutes // 60}h{minutes % 60:02d}m"


def _minutes_and_seconds(duration: timedelta) -> str:
    seconds = int(duration.total_seconds())
    return f"{seconds // 60}m{seconds % 60:02d}s"
