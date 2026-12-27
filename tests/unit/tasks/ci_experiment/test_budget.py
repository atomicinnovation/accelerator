from datetime import UTC, datetime, timedelta

import pytest

from tasks.ci_experiment.actions_state import (
    ActionsState,
    ExperimentRun,
    JobPhase,
    ListedJob,
    RealRun,
)
from tasks.ci_experiment.budget import (
    EXPERIMENT_RUNS_A_DAY,
    Budget,
    BudgetBreach,
    BudgetBreachedError,
    BudgetGate,
    BudgetLimit,
    BudgetReading,
)
from tasks.ci_experiment.refusals import TransientRefusalError
from tasks.ci_experiment.run_plan import ExperimentRunPlan, RepetitionRange

NOW = datetime(2026, 12, 20, 12, 0, tzinfo=UTC)
MIDNIGHT = datetime(2026, 12, 20, tzinfo=UTC)
LONG_AGO = NOW - timedelta(days=1)
QUIET = ActionsState(real_runs=(), experiment_runs=())


def _plan(
    *, ubuntu: int = 0, macos: int = 0, max_parallel: int = 1, timeout: int = 30
) -> ExperimentRunPlan:
    os_counts = {
        os: count
        for os, count in (("ubuntu-latest", ubuntu), ("macos-latest", macos))
        if count
    }
    return ExperimentRunPlan(
        job_id="test-unit",
        os_counts=os_counts,
        max_parallel=max_parallel,
        timeout_minutes=timeout,
        repetitions=RepetitionRange(1, max(ubuntu, macos, 1)),
    )


UBUNTU_RUN = _plan(ubuntu=1)
MACOS_RUN = _plan(macos=1)


def _job(
    phase: JobPhase,
    *,
    on_macos: bool = False,
    created_at: datetime = NOW,
) -> ListedJob:
    return ListedJob(phase=phase, on_macos=on_macos, created_at=created_at)


def _finished_macos_job(created_at: datetime) -> ListedJob:
    return _job(JobPhase.FINISHED, on_macos=True, created_at=created_at)


def _sibling(
    plan: ExperimentRunPlan | None, *jobs: ListedJob, created_at=NOW
) -> ExperimentRun:
    return ExperimentRun(
        created_at=created_at, in_flight=True, plan=plan, jobs=jobs
    )


def _finished_run(*jobs: ListedJob, created_at=NOW) -> ExperimentRun:
    return ExperimentRun(
        created_at=created_at, in_flight=False, plan=None, jobs=jobs
    )


def _real(
    *jobs: ListedJob, in_progress: bool = False, last_active=LONG_AGO
) -> RealRun:
    return RealRun(in_progress=in_progress, last_active=last_active, jobs=jobs)


def _state(
    *,
    real: tuple[RealRun, ...] = (),
    experiments: tuple[ExperimentRun, ...] = (),
) -> ActionsState:
    return ActionsState(real_runs=real, experiment_runs=experiments)


def _breaches(
    state: ActionsState, *planned: ExperimentRunPlan, now: datetime = NOW
) -> list[BudgetBreach]:
    return BudgetGate().breaches(state, planned or (UBUNTU_RUN,), now)


def _limits(breaches: list[BudgetBreach]) -> set[BudgetLimit]:
    return {breach.limit for breach in breaches}


def _only(breaches: list[BudgetBreach], limit: BudgetLimit) -> BudgetBreach:
    assert _limits(breaches) == {limit}
    return breaches[0]


def _reading(
    readings: list[BudgetReading], limit: BudgetLimit
) -> BudgetReading:
    (reading,) = (reading for reading in readings if reading.limit is limit)
    return reading


def test_a_state_within_every_limit_admits():
    assert _breaches(QUIET) == []


def test_a_peak_state_admits_one_macos_job():
    state = _state(real=(_real(last_active=NOW - timedelta(minutes=5)),))

    assert _breaches(state, MACOS_RUN) == []


def test_a_peak_state_refuses_a_second_macos_job():
    state = _state(
        real=(_real(last_active=NOW - timedelta(minutes=5)),),
        experiments=(_sibling(MACOS_RUN),),
    )

    breach = _only(_breaches(state, MACOS_RUN), BudgetLimit.MACOS_CONCURRENCY)
    assert "2 against a limit of 1" in breach.detail


@pytest.mark.parametrize(
    ("quiet_for", "admitted"),
    [
        (timedelta(minutes=30), True),
        (timedelta(minutes=30) - timedelta(seconds=1), False),
    ],
)
def test_off_peak_starts_exactly_30_minutes_after_real_runs_were_last_active(
    quiet_for, admitted
):
    state = _state(
        real=(_real(last_active=NOW - quiet_for),),
        experiments=(_sibling(MACOS_RUN),),
    )

    breaches = _breaches(state, MACOS_RUN)

    assert (breaches == []) is admitted


def test_off_peak_refuses_a_third_macos_job():
    state = _state(experiments=(_sibling(_plan(macos=2, max_parallel=2)),))

    breach = _only(_breaches(state, MACOS_RUN), BudgetLimit.MACOS_CONCURRENCY)
    assert "3 against a limit of 2" in breach.detail


def test_macos_concurrency_does_not_hold_back_an_ubuntu_run():
    state = _state(
        real=(_real(last_active=NOW),),
        experiments=(_sibling(_plan(macos=1)),),
    )

    assert _breaches(state, UBUNTU_RUN) == []


@pytest.mark.parametrize(("planned", "admitted"), [(2, True), (3, False)])
def test_at_most_five_experiment_jobs_run_at_once(planned, admitted):
    state = _state(experiments=(_sibling(_plan(ubuntu=5, max_parallel=3)),))

    breaches = _breaches(state, _plan(ubuntu=5, max_parallel=planned))

    if admitted:
        assert breaches == []
    else:
        breach = _only(breaches, BudgetLimit.EXPERIMENT_CONCURRENCY)
        assert "6 against a limit of 5" in breach.detail


QUEUED_PAIR_RUN = _plan(ubuntu=5, max_parallel=2)


def test_two_queued_ubuntu_runs_are_admitted_together():
    assert _breaches(QUIET, QUEUED_PAIR_RUN, QUEUED_PAIR_RUN) == []


def test_a_third_queued_ubuntu_run_breaches_concurrency_and_runs_in_flight():
    state = _state(
        experiments=(_sibling(QUEUED_PAIR_RUN), _sibling(QUEUED_PAIR_RUN))
    )

    assert _limits(_breaches(state, QUEUED_PAIR_RUN)) == {
        BudgetLimit.EXPERIMENT_CONCURRENCY,
        BudgetLimit.RUNS_IN_FLIGHT,
    }


def _finished_runs_created(*moments: datetime) -> tuple[ExperimentRun, ...]:
    return tuple(_finished_run(created_at=moment) for moment in moments)


@pytest.mark.parametrize(("earlier", "admitted"), [(59, True), (60, False)])
def test_at_most_60_experiment_runs_a_day_counting_the_planned_run(
    earlier, admitted
):
    today = _finished_runs_created(*[MIDNIGHT] * earlier)
    yesterday = _finished_runs_created(*[MIDNIGHT - timedelta(seconds=1)] * 10)
    state = _state(experiments=today + yesterday)

    breaches = _breaches(state)

    if admitted:
        assert breaches == []
    else:
        breach = _only(breaches, BudgetLimit.DAILY_RUNS)
        assert "61 against a limit of 60" in breach.detail


def test_the_daily_run_count_restarts_at_utc_midnight():
    state = _state(
        experiments=_finished_runs_created(*[NOW] * EXPERIMENT_RUNS_A_DAY)
    )

    assert _breaches(state, now=MIDNIGHT + timedelta(days=1)) == []


@pytest.mark.parametrize(("planned", "admitted"), [(2, True), (3, False)])
def test_every_planned_run_counts_towards_the_days_runs(planned, admitted):
    state = _state(experiments=_finished_runs_created(*[MIDNIGHT] * 58))

    readings = BudgetGate().readings(state, [UBUNTU_RUN] * planned, NOW)

    daily_runs = _reading(readings, BudgetLimit.DAILY_RUNS)
    assert daily_runs.breached is not admitted
    assert daily_runs.detail.startswith(f"{58 + planned} against a limit of 60")


def test_the_daily_run_limit_is_the_budgets_own():
    state = _state(experiments=_finished_runs_created(*[MIDNIGHT] * 30))

    breaches = BudgetGate(Budget(runs_a_day=30)).breaches(
        state, [UBUNTU_RUN], NOW
    )

    breach = _only(breaches, BudgetLimit.DAILY_RUNS)
    assert "31 against a limit of 30" in breach.detail


def test_the_daily_run_limit_states_the_default_budgets_value():
    assert BudgetLimit.DAILY_RUNS == "at most 60 experiment runs a day"


@pytest.mark.parametrize(("in_flight", "admitted"), [(1, True), (2, False)])
def test_at_most_two_experiment_runs_in_flight_queued_included(
    in_flight, admitted
):
    state = _state(experiments=(_sibling(UBUNTU_RUN),) * in_flight)

    breaches = _breaches(state)

    if admitted:
        assert breaches == []
    else:
        breach = _only(breaches, BudgetLimit.RUNS_IN_FLIGHT)
        assert "3 against a limit of 2" in breach.detail


def _a_long_macos_day() -> ActionsState:
    hourly = [MIDNIGHT + timedelta(hours=hour) for hour in range(12)]
    return _state(
        experiments=tuple(
            _finished_run(_finished_macos_job(moment), created_at=moment)
            for moment in hourly
        )
    )


def test_a_long_macos_day_does_not_hold_back_a_macos_run():
    assert _breaches(_a_long_macos_day(), MACOS_RUN) == []


def test_a_long_macos_day_still_keeps_to_one_macos_job_at_peak():
    state = _state(
        real=(_real(last_active=NOW - timedelta(minutes=5)),),
        experiments=(
            *_a_long_macos_day().experiment_runs,
            _sibling(MACOS_RUN),
        ),
    )

    breach = _only(_breaches(state, MACOS_RUN), BudgetLimit.MACOS_CONCURRENCY)
    assert "2 against a limit of 1" in breach.detail


def test_a_long_macos_day_still_yields_to_a_real_macos_job():
    real = _real(_job(JobPhase.RUNNING, on_macos=True))
    state = _state(
        real=(real,), experiments=_a_long_macos_day().experiment_runs
    )

    _only(_breaches(state, MACOS_RUN), BudgetLimit.REAL_MACOS_JOB)


@pytest.mark.parametrize(
    ("queued_for", "admitted"),
    [
        (timedelta(minutes=3), True),
        (timedelta(minutes=3, seconds=1), False),
    ],
)
def test_a_real_job_queued_over_three_minutes_pauses_experiments(
    queued_for, admitted
):
    queued = _job(JobPhase.QUEUED, created_at=NOW - queued_for)
    state = _state(real=(_real(queued),))

    breaches = _breaches(state)

    if admitted:
        assert breaches == []
    else:
        breach = _only(breaches, BudgetLimit.REAL_JOB_QUEUED)
        assert "3m01s against a limit of 3m00s" in breach.detail


@pytest.mark.parametrize("phase", [JobPhase.QUEUED, JobPhase.RUNNING])
def test_a_real_macos_job_queued_or_running_pauses_experiments(phase):
    state = _state(real=(_real(_job(phase, on_macos=True)),))

    _only(_breaches(state), BudgetLimit.REAL_MACOS_JOB)


def test_a_finished_real_macos_job_does_not_pause_experiments():
    finished = _finished_macos_job(NOW - timedelta(hours=2))
    state = _state(real=(_real(finished),))

    assert _breaches(state) == []


@pytest.mark.parametrize(("in_progress", "admitted"), [(2, True), (3, False)])
def test_three_real_runs_in_progress_pause_experiments(in_progress, admitted):
    state = _state(real=(_real(in_progress=True),) * in_progress)

    breaches = _breaches(state)

    if admitted:
        assert breaches == []
    else:
        breach = _only(breaches, BudgetLimit.BUSY_PIPELINE)
        assert "3 against a limit of 2" in breach.detail


def test_waiting_real_jobs_are_ignored():
    waiting = _job(
        JobPhase.WAITING,
        on_macos=True,
        created_at=NOW - timedelta(hours=1),
    )
    state = _state(real=(_real(waiting),))

    assert _breaches(state) == []


def test_an_unreadable_sibling_plan_counts_at_the_worst_case():
    state = _state(experiments=(_sibling(None),))

    assert _limits(_breaches(state, MACOS_RUN)) == {
        BudgetLimit.MACOS_CONCURRENCY,
        BudgetLimit.EXPERIMENT_CONCURRENCY,
    }


def test_the_daily_run_limit_clears_at_utc_midnight():
    state = _state(
        experiments=_finished_runs_created(*[NOW] * EXPERIMENT_RUNS_A_DAY)
    )

    (breach,) = _breaches(state, UBUNTU_RUN)

    assert "clears at UTC midnight, 2026-12-21T00:00Z" in breach.detail


def test_a_breached_budget_is_a_transient_refusal_naming_each_breach():
    breaches = [
        BudgetBreach(BudgetLimit.DAILY_RUNS, "61 against a limit of 60"),
        BudgetBreach(BudgetLimit.BUSY_PIPELINE, "3 against a limit of 2"),
    ]

    refusal = BudgetBreachedError(breaches)

    assert isinstance(refusal, TransientRefusalError)
    assert refusal.reasons == [
        (BudgetLimit.DAILY_RUNS, "61 against a limit of 60"),
        (BudgetLimit.BUSY_PIPELINE, "3 against a limit of 2"),
    ]
    assert str(refusal).splitlines() == [
        f"{BudgetLimit.DAILY_RUNS}: 61 against a limit of 60",
        f"{BudgetLimit.BUSY_PIPELINE}: 3 against a limit of 2",
    ]


def test_the_headroom_reads_every_limit_against_its_value():
    readings = BudgetGate().readings(QUIET, [MACOS_RUN], NOW)

    assert [reading.limit for reading in readings] == list(BudgetLimit)
    assert not any(reading.breached for reading in readings)
    assert all("against a limit of" in reading.detail for reading in readings)


def test_the_headroom_marks_exactly_the_breached_limits():
    readings = BudgetGate().readings(QUIET, [UBUNTU_RUN] * 3, NOW)

    assert {reading.limit for reading in readings if reading.breached} == {
        BudgetLimit.RUNS_IN_FLIGHT
    }
