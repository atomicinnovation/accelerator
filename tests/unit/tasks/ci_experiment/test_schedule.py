from datetime import UTC, datetime, timedelta

import pytest

from tasks.ci_experiment.actions_state import (
    ActionsState,
    ExperimentRun,
    JobPhase,
    ListedJob,
    RealRun,
)
from tasks.ci_experiment.branches import Arm, ExperimentBranch
from tasks.ci_experiment.run_plan import ExperimentRunPlan, RepetitionRange
from tasks.ci_experiment.runs import (
    AttemptRun,
    AttemptRunState,
    InFlightRun,
    PolledRun,
    RunJobs,
)
from tasks.ci_experiment.schedule import (
    AwaitedAttempt,
    RunNotFoundError,
    RunOverdueError,
    RunWaiter,
    Schedule,
    alternating_arm,
    schedule_policy,
)
from tests.unit.tasks.ci_experiment.push_world import FakeTime

NOW = datetime(2026, 12, 20, 12, 0, tzinfo=UTC)
BRANCH = ExperimentBranch("aa-test-unit", Arm.BASELINE, 1)
RESUME = "mise run ci-experiment:push -- --slug aa-test-unit --repetitions 5"
OFF_PEAK = ActionsState(real_runs=(), experiment_runs=())
PEAK = ActionsState(
    real_runs=(
        RealRun(
            in_progress=False,
            last_active=NOW - timedelta(minutes=5),
            jobs=(),
        ),
    ),
    experiment_runs=(),
)


def _plan(
    *oses: str,
    repetitions: int = 5,
    timeout: int = 15,
    max_parallel: int = 1,
) -> ExperimentRunPlan:
    return ExperimentRunPlan(
        job_id="test-unit",
        os_counts=dict.fromkeys(oses, repetitions),
        max_parallel=max_parallel,
        timeout_minutes=timeout,
        repetitions=RepetitionRange(1, repetitions),
    )


def _pair(*oses: str, repetitions: int = 5, timeout: int = 15) -> list:
    return [_plan(*oses, repetitions=repetitions, timeout=timeout)] * 2


def _with_macos_hours_used(hours: int) -> ActionsState:
    hourly = [NOW - timedelta(hours=hour) for hour in range(1, hours + 1)]
    return ActionsState(
        real_runs=(),
        experiment_runs=tuple(
            ExperimentRun(
                created_at=moment,
                in_flight=False,
                plan=None,
                jobs=(
                    ListedJob(
                        phase=JobPhase.FINISHED,
                        on_macos=True,
                        created_at=moment,
                    ),
                ),
            )
            for moment in hourly
        ),
    )


def test_an_ubuntu_experiment_pairs_its_arms_at_peak():
    assert schedule_policy(_pair("ubuntu-latest"), PEAK, NOW) is (
        Schedule.PAIRED
    )


def test_a_macos_experiment_alternates_at_peak():
    assert schedule_policy(_pair("macos-latest"), PEAK, NOW) is (
        Schedule.ALTERNATING
    )


def test_off_peak_a_macos_pair_runs_side_by_side_one_repetition_at_a_time():
    assert schedule_policy(_pair("macos-latest"), OFF_PEAK, NOW) is (
        Schedule.PAIRED_SINGLE_REPETITIONS
    )


def test_off_peak_a_long_macos_pair_still_runs_one_repetition_at_a_time():
    pair = _pair("macos-latest", timeout=180)

    assert schedule_policy(pair, OFF_PEAK, NOW) is (
        Schedule.PAIRED_SINGLE_REPETITIONS
    )


def test_the_macos_hours_already_used_today_do_not_split_the_pair():
    state = _with_macos_hours_used(11)

    assert schedule_policy(_pair("macos-latest"), state, NOW) is (
        Schedule.PAIRED_SINGLE_REPETITIONS
    )


def test_a_day_of_runs_used_up_does_not_split_a_macos_pair():
    earlier = NOW - timedelta(hours=1)
    finished = ExperimentRun(
        created_at=earlier, in_flight=False, plan=None, jobs=()
    )
    state = ActionsState(real_runs=(), experiment_runs=(finished,) * 24)

    assert schedule_policy(_pair("macos-latest"), state, NOW) is (
        Schedule.PAIRED_SINGLE_REPETITIONS
    )


def test_another_macos_experiment_in_flight_off_peak_leaves_room_for_one():
    other = ExperimentRun(
        created_at=NOW,
        in_flight=True,
        plan=_plan("macos-latest", repetitions=1),
        jobs=(),
    )
    state = ActionsState(real_runs=(), experiment_runs=(other,))

    assert schedule_policy(_pair("macos-latest"), state, NOW) is (
        Schedule.ALTERNATING
    )


@pytest.mark.parametrize(
    ("state", "schedule"),
    [
        (PEAK, Schedule.ALTERNATING),
        (OFF_PEAK, Schedule.PAIRED_SINGLE_REPETITIONS),
    ],
)
def test_an_experiment_on_macos_and_ubuntu_follows_the_macos_rule(
    state, schedule
):
    pair = _pair("macos-latest", "ubuntu-latest", repetitions=2)

    assert schedule_policy(pair, state, NOW) is schedule


@pytest.mark.parametrize(
    ("pushes", "arm"),
    [
        ({Arm.BASELINE: 1, Arm.CANDIDATE: 3}, Arm.CANDIDATE),
        ({Arm.BASELINE: 2, Arm.CANDIDATE: 2}, Arm.BASELINE),
        ({Arm.BASELINE: 0, Arm.CANDIDATE: 1}, Arm.CANDIDATE),
        ({Arm.BASELINE: 4, Arm.CANDIDATE: 0}, Arm.BASELINE),
    ],
    ids=["larger push", "tie", "baseline capped", "candidate capped"],
)
def test_the_arm_with_the_larger_push_goes_first(pushes, arm):
    assert alternating_arm(pushes) is arm


class ScriptedTracker:
    def __init__(
        self,
        time: FakeTime,
        *,
        listed_after: timedelta | None = timedelta(),
        completes_after: timedelta | None = timedelta(minutes=1),
        state: AttemptRunState = AttemptRunState.GATE_PASSED,
    ) -> None:
        self._time = time
        self._listed_after = listed_after
        self._completes_after = completes_after
        self._state = state
        self.statuses_read = 0

    def _elapsed(self) -> timedelta:
        return self._time.now() - NOW

    def run_listed_for(self, branch: ExperimentBranch) -> PolledRun | None:
        if self._listed_after is None or self._elapsed() < self._listed_after:
            return None
        return self.run_status(branch, 7)

    def run_for(self, branch: ExperimentBranch) -> AttemptRun | None:
        raise AssertionError(
            f"the waiter read {branch.name}'s run as a history does"
        )

    def run_status(self, branch: ExperimentBranch, run_id: int) -> PolledRun:
        self.statuses_read += 1
        if (
            self._completes_after is not None
            and self._elapsed() >= self._completes_after
        ):
            return AttemptRun(
                run_id, "completed", "success", self._state, RunJobs.of(())
            )
        return InFlightRun(run_id, "in_progress")

    def gate_reasons(self, gate_job_id: int):
        raise NotImplementedError


def _awaited(
    plan: ExperimentRunPlan | None = None, run_id: int | None = 7
) -> AwaitedAttempt:
    return AwaitedAttempt(
        branch=BRANCH,
        pushed_at=NOW,
        plan=plan or _plan("macos-latest", repetitions=1),
        run_id=run_id,
    )


def _waiter(time: FakeTime, tracker: ScriptedTracker) -> RunWaiter:
    return RunWaiter(tracker, time.clock(), time.now)


def test_a_run_is_polled_every_thirty_seconds_until_it_completes():
    time = FakeTime()
    tracker = ScriptedTracker(time, completes_after=timedelta(seconds=90))

    runs = _waiter(time, tracker).wait_until_complete([_awaited()], RESUME)

    assert runs[BRANCH].state is AttemptRunState.GATE_PASSED
    assert time.sleeps == [30, 30, 30]
    assert tracker.statuses_read == 3


def test_an_attempt_not_yet_listed_is_waited_for_until_it_is():
    time = FakeTime()
    tracker = ScriptedTracker(
        time,
        listed_after=timedelta(minutes=2),
        completes_after=timedelta(minutes=3),
    )

    runs = _waiter(time, tracker).wait_until_complete(
        [_awaited(run_id=None)], RESUME
    )

    assert runs[BRANCH].id == 7
    assert set(time.sleeps) == {30}


def test_an_attempt_never_listed_is_not_found_after_five_minutes():
    time = FakeTime()
    tracker = ScriptedTracker(time, listed_after=None)

    with pytest.raises(RunNotFoundError) as not_found:
        _waiter(time, tracker).wait_until_complete(
            [_awaited(run_id=None)], RESUME
        )

    assert time.now() - NOW >= timedelta(minutes=5)
    assert RESUME in str(not_found.value)


TWO_OS_PLAN = _plan("macos-latest", "ubuntu-latest", repetitions=5)
TWO_OS_ALLOWANCE = timedelta(minutes=10 + 10 * 15 + 30)


def test_a_run_finishing_within_its_plans_duration_and_grace_is_not_overdue():
    time = FakeTime()
    tracker = ScriptedTracker(
        time, completes_after=TWO_OS_ALLOWANCE - timedelta(seconds=30)
    )

    runs = _waiter(time, tracker).wait_until_complete(
        [_awaited(TWO_OS_PLAN)], RESUME
    )

    assert runs[BRANCH].state is AttemptRunState.GATE_PASSED


def test_a_run_past_its_plans_duration_and_grace_is_overdue():
    time = FakeTime()
    tracker = ScriptedTracker(time, completes_after=None)

    with pytest.raises(RunOverdueError) as overdue:
        _waiter(time, tracker).wait_until_complete(
            [_awaited(TWO_OS_PLAN)], RESUME
        )

    elapsed = time.now() - NOW
    assert (
        TWO_OS_ALLOWANCE < elapsed <= TWO_OS_ALLOWANCE + timedelta(seconds=30)
    )
    message = str(overdue.value)
    assert "run 7" in message
    assert BRANCH.name in message
    assert "cancel" in message
    assert RESUME in message


def test_a_one_arm_macos_top_up_alternates_at_peak():
    assert schedule_policy([_plan("macos-latest")], PEAK, NOW) is (
        Schedule.ALTERNATING
    )
