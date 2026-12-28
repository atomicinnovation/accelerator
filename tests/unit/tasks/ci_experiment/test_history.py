import dataclasses
from collections.abc import Callable, Collection
from datetime import UTC, datetime, timedelta

import pytest

from tasks.ci_experiment.branches import Arm, ExperimentBranch
from tasks.ci_experiment.design import CachePolicy
from tasks.ci_experiment.history import (
    RUN_LISTING_PATIENCE,
    ArmHistory,
    AttemptStanding,
    ExperimentRecord,
    FailedRepetitionError,
    MeasuredLanesDisagreeError,
    MismatchedOutcomeError,
    PushedAttempt,
    PushedAttempts,
    ReasonedOutcome,
    RepeatedAttemptError,
    RepetitionJob,
    RepetitionStanding,
    ReRun,
    ReRunOutsideItsAttemptError,
    UnreasonedOutcome,
    require_no_failed_repetition,
    settings_recorded_by,
    standing_of,
)
from tasks.ci_experiment.measured_lanes import MeasuredLanes
from tasks.ci_experiment.repetition_job import repetition_job_name
from tasks.ci_experiment.run_plan import ExperimentRunPlan, RepetitionRange
from tasks.ci_experiment.runs import (
    AttemptRun,
    AttemptRunState,
    JobsNotRead,
    RunJob,
    RunJobs,
)

PUSHED_AT = datetime(2026, 12, 20, 12, 0, tzinfo=UTC)
ATTEMPT = PushedAttempt(
    branch=ExperimentBranch("aa-check", Arm.BASELINE, 1),
    commit="0" * 40,
    plan=ExperimentRunPlan(
        job_id="check-cli",
        os_counts={"ubuntu-latest": 5},
        max_parallel=2,
        timeout_minutes=30,
        repetitions=RepetitionRange(1, 5),
    ),
    record=ExperimentRecord(base="b", baseline="b", candidate="c"),
    pushed_at=PUSHED_AT,
    cache_policy=CachePolicy.RESTORE_ONLY,
    continues_past_a_failed_task=True,
)


def _run(state: AttemptRunState) -> AttemptRun:
    return AttemptRun(
        id=1,
        status="completed",
        conclusion=None,
        state=state,
        jobs=RunJobs.of(()),
    )


RELEASE_GUARD = "test:integration:release-guard"
ENTRYPOINT = "test:integration:entrypoint"


def test_a_record_round_trips_its_measured_lanes():
    record = ExperimentRecord(
        base="b",
        baseline="b",
        candidate="c",
        measured_lanes=MeasuredLanes.of([RELEASE_GUARD, ENTRYPOINT]),
    )

    description = record.describing("CI experiment aa / baseline / attempt 1")

    assert description.endswith(
        "Experiment-Candidate: c\n"
        f"Experiment-Measured-Lane: {ENTRYPOINT}\n"
        f"Experiment-Measured-Lane: {RELEASE_GUARD}\n"
    )
    assert ExperimentRecord.from_description(description) == record


def test_a_record_without_measured_lanes_reads_as_naming_none():
    record = ExperimentRecord(base="b", baseline="b", candidate="c")

    description = record.describing("CI experiment aa / baseline / attempt 1")

    assert "Experiment-Measured-Lane" not in description
    read = ExperimentRecord.from_description(description)
    assert read == record
    assert read is not None
    assert not read.measured_lanes


def test_a_record_naming_measured_lanes_still_needs_its_three_revisions():
    assert (
        ExperimentRecord.from_description(
            f"title\n\nExperiment-Measured-Lane: {RELEASE_GUARD}\n"
        )
        is None
    )


def test_a_re_run_reads_back_from_its_trailer():
    re_run = ReRun(
        repetition=12, failed_repetition=3, failed_run_id=52134378830
    )

    assert re_run.as_trailer() == (
        "Experiment-Re-run: rep 12 re-runs rep 3 of run 52134378830"
    )
    assert ReRun.from_trailer("rep 12 re-runs rep 3 of run 52134378830") == (
        re_run
    )


def test_a_record_round_trips_its_re_runs():
    record = ExperimentRecord(
        base="b",
        baseline="b",
        candidate="c",
        measured_lanes=MeasuredLanes.of([RELEASE_GUARD]),
        re_runs=(ReRun(12, 3, 70), ReRun(13, 5, 71)),
    )

    description = record.describing("CI experiment aa / baseline / attempt 4")

    assert description.endswith(
        f"Experiment-Measured-Lane: {RELEASE_GUARD}\n"
        "Experiment-Re-run: rep 12 re-runs rep 3 of run 70\n"
        "Experiment-Re-run: rep 13 re-runs rep 5 of run 71\n"
    )
    assert ExperimentRecord.from_description(description) == record


def test_a_record_without_re_runs_marks_none():
    record = ExperimentRecord(base="b", baseline="b", candidate="c")

    read = ExperimentRecord.from_description(record.describing("title"))

    assert read is not None
    assert read.re_runs == ()


@pytest.mark.parametrize(
    "value",
    [
        "rep 12 re-runs rep 3",
        "rep twelve re-runs rep 3 of run 70",
        "rep 12 re-runs rep 3 of run 70 again",
        "",
    ],
)
def test_an_unparseable_re_run_line_makes_the_record_unreadable(value):
    description = (
        ExperimentRecord(base="b", baseline="b", candidate="c").describing(
            "title"
        )
        + f"Experiment-Re-run: {value}\n"
    )

    assert ReRun.from_trailer(value) is None
    assert ExperimentRecord.from_description(description) is None


def _marking(*re_runs: ReRun) -> PushedAttempt:
    return dataclasses.replace(
        ATTEMPT, record=dataclasses.replace(ATTEMPT.record, re_runs=re_runs)
    )


def test_a_pushed_attempt_re_running_its_own_repetitions_stands():
    attempt = _marking(ReRun(1, 7, 70), ReRun(5, 8, 70))

    assert attempt.record.re_runs == (ReRun(1, 7, 70), ReRun(5, 8, 70))


@pytest.mark.parametrize("repetition", [0, 6])
def test_a_pushed_attempt_with_a_re_run_outside_its_repetitions_is_refused(
    repetition,
):
    with pytest.raises(ReRunOutsideItsAttemptError) as refused:
        _marking(ReRun(repetition, 3, 70))

    assert f"rep {repetition} re-runs rep 3 of run 70" in str(refused.value)
    assert "repetitions 1 to 5" in str(refused.value)


def _attempt_measuring(attempt: int, *lanes: str) -> PushedAttempt:
    return dataclasses.replace(
        ATTEMPT,
        branch=ExperimentBranch("aa-check", Arm.BASELINE, attempt),
        record=dataclasses.replace(
            ATTEMPT.record, measured_lanes=MeasuredLanes.of(lanes)
        ),
    )


def test_a_pushed_attempts_settings_carry_its_measured_lanes():
    attempt = _attempt_measuring(1, RELEASE_GUARD)

    assert attempt.settings.measured_lanes == MeasuredLanes.of([RELEASE_GUARD])


def test_the_settings_recorded_by_attempts_agreeing_on_their_lanes_are_theirs():
    attempts = [
        _attempt_measuring(1, RELEASE_GUARD),
        _attempt_measuring(2, RELEASE_GUARD),
    ]

    assert settings_recorded_by(attempts) == attempts[0].settings


def test_no_attempt_records_no_settings():
    assert settings_recorded_by([]) is None


def test_attempts_recording_different_measured_lanes_are_refused():
    attempts = [
        _attempt_measuring(1, RELEASE_GUARD),
        _attempt_measuring(2, RELEASE_GUARD, ENTRYPOINT),
    ]

    with pytest.raises(MeasuredLanesDisagreeError) as refused:
        settings_recorded_by(attempts)

    message = str(refused.value)
    assert "ci-experiment/aa-check/baseline/1" in message
    assert "ci-experiment/aa-check/baseline/2" in message


def test_run_listing_patience_is_five_minutes():
    assert timedelta(minutes=5) == RUN_LISTING_PATIENCE


@pytest.mark.parametrize(
    ("since_the_push", "standing"),
    [
        (timedelta(0), AttemptStanding.PENDING),
        (
            RUN_LISTING_PATIENCE - timedelta(microseconds=1),
            AttemptStanding.PENDING,
        ),
        (RUN_LISTING_PATIENCE, AttemptStanding.NOT_LANDED),
        (timedelta(hours=1), AttemptStanding.NOT_LANDED),
    ],
    ids=[
        "just pushed",
        "a moment short of five minutes",
        "five minutes",
        "an hour",
    ],
)
def test_an_attempt_with_no_run_is_pending_for_five_minutes(
    since_the_push, standing
):
    assert standing_of(ATTEMPT, None, PUSHED_AT + since_the_push) is standing


@pytest.mark.parametrize(
    ("state", "standing"),
    [
        (AttemptRunState.IN_FLIGHT, AttemptStanding.LANDING),
        (AttemptRunState.GATE_PASSED, AttemptStanding.LANDED),
        (AttemptRunState.REJECTED, AttemptStanding.NOT_LANDED),
        (AttemptRunState.CANCELLED, AttemptStanding.NOT_LANDED),
        (AttemptRunState.FAILED_TO_START, AttemptStanding.NOT_LANDED),
    ],
    ids=str,
)
def test_an_attempt_with_a_run_stands_by_its_runs_state(state, standing):
    later = PUSHED_AT + timedelta(hours=1)

    assert standing_of(ATTEMPT, _run(state), later) is standing


def test_a_listed_run_decides_even_within_the_listing_patience():
    assert (
        standing_of(ATTEMPT, _run(AttemptRunState.REJECTED), PUSHED_AT)
        is AttemptStanding.NOT_LANDED
    )


def test_pushed_attempts_refuse_an_attempt_branch_named_twice():
    retouched = dataclasses.replace(ATTEMPT, commit="1" * 40)

    with pytest.raises(RepeatedAttemptError, match=ATTEMPT.branch.name):
        PushedAttempts((ATTEMPT, retouched))


def test_pushed_attempts_hold_each_attempt_branch_once():
    next_attempt = dataclasses.replace(
        ATTEMPT, branch=ExperimentBranch("aa-check", Arm.BASELINE, 2)
    )

    assert PushedAttempts((ATTEMPT, next_attempt)).attempts == (
        ATTEMPT,
        next_attempt,
    )


MACOS = "macos-latest"
UBUNTU = "ubuntu-latest"
RUN_ID = 51145425368
LATER = PUSHED_AT + timedelta(hours=1)
FIVE_REPETITIONS = RepetitionRange(1, 5)


def _start_again(failed: Collection[Arm]) -> str:
    return "start again after a failed " + " and ".join(
        arm for arm in Arm if arm in failed
    )


def _attempt(
    arm: Arm = Arm.BASELINE,
    repetitions: RepetitionRange = FIVE_REPETITIONS,
    oses: tuple[str, ...] = (UBUNTU,),
) -> PushedAttempt:
    return dataclasses.replace(
        ATTEMPT,
        branch=ExperimentBranch("aa-check", arm, 1),
        plan=dataclasses.replace(
            ATTEMPT.plan,
            os_counts={os: len(repetitions.repetitions) for os in oses},
            repetitions=repetitions,
        ),
    )


def _job(
    attempt: PushedAttempt,
    repetition: int,
    conclusion: str | None,
    *,
    os: str = UBUNTU,
    status: str = "completed",
) -> RunJob:
    return RunJob(
        repetition_job_name(attempt.branch, os, repetition), status, conclusion
    )


def _completed(
    *jobs: RunJob,
    conclusion: str = "failure",
    state: AttemptRunState = AttemptRunState.GATE_PASSED,
) -> AttemptRun:
    return AttemptRun(
        id=RUN_ID,
        status="completed",
        conclusion=conclusion,
        state=state,
        jobs=RunJobs.of(jobs),
    )


def _history(
    attempt: PushedAttempt, run: AttemptRun | None, now=LATER
) -> ArmHistory:
    return ArmHistory.of(
        attempt.branch.arm,
        PushedAttempts((attempt,)),
        {attempt.branch: run},
        now,
    )


def _failed(history: ArmHistory) -> list[tuple[str, int | None, int, str]]:
    return [
        (
            attempt.branch.name,
            attempt.run_id,
            outcome.repetition,
            outcome.first_job.name,
        )
        for attempt in history.failed_attempts
        for outcome in attempt.failed
    ]


@pytest.mark.parametrize("conclusion", ["failure", "timed_out"])
def test_a_failed_repetition_job_names_its_attempt_run_and_job(conclusion):
    attempt = _attempt()
    run = _completed(
        _job(attempt, 1, "success"),
        _job(attempt, 3, conclusion),
        _job(attempt, 4, "success"),
    )

    history = _history(attempt, run)

    assert _failed(history) == [
        (
            attempt.branch.name,
            RUN_ID,
            3,
            "aa-check / baseline / ubuntu-latest / rep 3",
        )
    ]
    (failed,) = history.failed_attempts[0].failed
    assert failed.standing is RepetitionStanding.FAILED
    assert failed.first_job.observed == conclusion


def test_each_failed_repetition_of_an_attempt_is_an_outcome():
    attempt = _attempt()
    run = _completed(_job(attempt, 2, "failure"), _job(attempt, 5, "failure"))

    assert [
        repetition for _, _, repetition, _ in _failed(_history(attempt, run))
    ] == [2, 5]


@pytest.mark.parametrize(
    "jobs",
    [
        lambda attempt: [_job(attempt, 1, "cancelled")],
        lambda attempt: [_job(attempt, 1, "skipped")],
        lambda attempt: [],
    ],
    ids=["cancelled", "skipped", "missing"],
)
def test_a_repetition_that_did_not_run_is_no_failure(jobs):
    attempt = _attempt(repetitions=RepetitionRange(1, 1))

    history = _history(attempt, _completed(*jobs(attempt)))

    assert history.failed_attempts == ()


@pytest.mark.parametrize("macos", [("completed", "success"), ("queued", None)])
def test_a_repetition_failed_on_any_os_failed(macos):
    attempt = _attempt(repetitions=RepetitionRange(1, 1), oses=(MACOS, UBUNTU))
    status, conclusion = macos
    run = _completed(
        _job(attempt, 1, conclusion, os=MACOS, status=status),
        _job(attempt, 1, "failure", os=UBUNTU),
    )

    assert _failed(_history(attempt, run)) == [
        (
            attempt.branch.name,
            RUN_ID,
            1,
            "aa-check / baseline / ubuntu-latest / rep 1",
        )
    ]


@pytest.mark.parametrize(
    "oses",
    [(MACOS, UBUNTU), (UBUNTU, MACOS)],
    ids=["macos first", "ubuntu first"],
)
def test_a_failed_outcome_carries_every_failed_job(oses):
    attempt = _attempt(repetitions=RepetitionRange(1, 1), oses=oses)
    run = _completed(
        _job(attempt, 1, "failure", os=MACOS),
        _job(attempt, 1, "timed_out", os=UBUNTU),
    )

    (failed,) = _history(attempt, run).failed_attempts[0].failed

    assert [(job.name, job.observed) for job in failed.jobs] == [
        (_name(attempt, 1, os), {MACOS: "failure", UBUNTU: "timed_out"}[os])
        for os in oses
    ]


def test_the_failed_repetition_refusal_still_names_the_first_failed_job():
    attempt = _attempt(repetitions=RepetitionRange(1, 1), oses=(MACOS, UBUNTU))
    run = _completed(
        _job(attempt, 1, "failure", os=MACOS),
        _job(attempt, 1, "failure", os=UBUNTU),
    )

    message = _refused_over(_history(attempt, run))

    assert f"repetition 1: {_name(attempt, 1, MACOS)}" in message
    assert _name(attempt, 1, UBUNTU) not in message


def test_a_cancelled_run_still_shows_a_repetition_that_failed_before():
    attempt = _attempt(repetitions=RepetitionRange(1, 2))
    run = _completed(
        _job(attempt, 1, "cancelled"),
        _job(attempt, 2, "failure"),
        conclusion="cancelled",
        state=AttemptRunState.CANCELLED,
    )

    assert [
        repetition for _, _, repetition, _ in _failed(_history(attempt, run))
    ] == [2]


@pytest.mark.parametrize(
    "since_the_push",
    [timedelta(minutes=1), timedelta(hours=1)],
    ids=["awaiting its listing", "never listed"],
)
def test_an_attempt_with_no_run_has_no_failed_repetition(since_the_push):
    history = _history(_attempt(), None, PUSHED_AT + since_the_push)

    assert history.failed_attempts == ()
    require_no_failed_repetition(history.failed_attempts, _start_again)


def _refused_over(*histories: ArmHistory) -> str:
    with pytest.raises(FailedRepetitionError) as refused:
        require_no_failed_repetition(
            [
                attempt
                for history in histories
                for attempt in history.failed_attempts
            ],
            _start_again,
        )
    return str(refused.value)


def test_a_failed_baseline_task_leaves_no_valid_baseline():
    attempt = _attempt(repetitions=RepetitionRange(1, 1))
    history = _history(attempt, _completed(_job(attempt, 1, "failure")))

    message = _refused_over(history)

    assert "no valid baseline" in message
    assert "rules the candidate out" not in message
    assert "can no longer be pushed" in message
    assert (
        f"{attempt.branch.name} run {RUN_ID} repetition 1: "
        "aa-check / baseline / ubuntu-latest / rep 1"
    ) in message
    assert message.endswith("start again after a failed baseline")


def test_a_failed_candidate_task_rules_the_candidate_out():
    attempt = _attempt(Arm.CANDIDATE, RepetitionRange(1, 1))
    history = _history(attempt, _completed(_job(attempt, 1, "timed_out")))

    message = _refused_over(history)

    assert "rules the candidate out" in message
    assert "no valid baseline" not in message
    assert message.endswith("start again after a failed candidate")


def test_a_failure_in_a_run_in_flight_says_how_to_stop_it():
    attempt = _attempt(repetitions=RepetitionRange(1, 2))
    run = AttemptRun(
        id=RUN_ID,
        status="in_progress",
        conclusion=None,
        state=AttemptRunState.IN_FLIGHT,
        jobs=RunJobs.of(
            [
                _job(attempt, 1, "failure"),
                _job(attempt, 2, None, status="queued"),
            ]
        ),
    )

    message = _refused_over(_history(attempt, run))

    assert "still in progress" in message
    assert f"gh run cancel {RUN_ID}" in message


def test_a_completed_run_needs_no_cancel():
    attempt = _attempt(repetitions=RepetitionRange(1, 1))
    history = _history(attempt, _completed(_job(attempt, 1, "failure")))

    assert "gh run cancel" not in _refused_over(history)


def _in_flight(*jobs: RunJob) -> AttemptRun:
    return AttemptRun(
        id=RUN_ID,
        status="in_progress",
        conclusion=None,
        state=AttemptRunState.IN_FLIGHT,
        jobs=RunJobs.of(jobs),
    )


def _succeeded() -> AttemptRun:
    return AttemptRun(
        id=RUN_ID,
        status="completed",
        conclusion="success",
        state=AttemptRunState.GATE_PASSED,
        jobs=JobsNotRead.RUN_SUCCEEDED,
    )


def _failed_to_start() -> AttemptRun:
    return AttemptRun(
        id=RUN_ID,
        status="completed",
        conclusion="startup_failure",
        state=AttemptRunState.FAILED_TO_START,
        jobs=JobsNotRead.RUN_FAILED_TO_START,
    )


def _counts(history: ArmHistory) -> tuple[int, int]:
    return history.tally.landed, history.tally.pending


def _outcomes(
    history: ArmHistory,
) -> list[tuple[int, RepetitionStanding, str | None, str | None]]:
    return [
        (
            outcome.repetition,
            outcome.standing,
            outcome.first_job.name
            if isinstance(outcome, ReasonedOutcome)
            else None,
            outcome.first_job.observed
            if isinstance(outcome, ReasonedOutcome)
            else None,
        )
        for attempt in history.attempts
        for outcome in attempt.repetitions.outcomes
    ]


def _not_landed(
    history: ArmHistory,
) -> list[tuple[int, RepetitionStanding, str | None, str | None]]:
    return [outcome for outcome in _outcomes(history) if outcome[1].reasoned]


def _name(attempt: PushedAttempt, repetition: int, os: str = UBUNTU) -> str:
    return repetition_job_name(attempt.branch, os, repetition)


def test_a_repetition_lands_only_when_its_own_job_succeeded():
    attempt = _attempt()
    run = _completed(
        _job(attempt, 1, "success"),
        *(
            _job(attempt, repetition, "cancelled")
            for repetition in (2, 3, 4, 5)
        ),
    )

    assert _counts(_history(attempt, run)) == (1, 0)


def test_a_failed_repetition_does_not_land_though_the_gate_passed():
    attempt = _attempt(repetitions=RepetitionRange(1, 1))

    history = _history(attempt, _completed(_job(attempt, 1, "failure")))

    assert _counts(history) == (0, 0)


def test_a_repetition_not_yet_listed_in_a_run_in_flight_is_pending():
    attempt = _attempt(repetitions=RepetitionRange(1, 2))

    history = _history(attempt, _in_flight(_job(attempt, 1, "success")))

    assert _counts(history) == (1, 1)
    assert [standing for _, standing, _, _ in _outcomes(history)] == [
        RepetitionStanding.LANDED,
        RepetitionStanding.PENDING,
    ]


def test_a_repetition_in_flight_is_pending_until_done_but_not_once_cancelled():
    attempt = _attempt(repetitions=RepetitionRange(1, 4))
    run = _in_flight(
        _job(attempt, 1, None, status="queued"),
        _job(attempt, 2, None, status="in_progress"),
        _job(attempt, 3, "cancelled"),
        _job(attempt, 4, "success"),
    )

    history = _history(attempt, run)

    assert _counts(history) == (1, 2)
    assert _not_landed(history) == [
        (3, RepetitionStanding.CANCELLED, _name(attempt, 3), "cancelled")
    ]


def test_a_failure_in_flight_is_failed_rather_than_pending():
    attempt = _attempt(repetitions=RepetitionRange(1, 2))
    run = _in_flight(
        _job(attempt, 1, "failure"), _job(attempt, 2, None, status="queued")
    )

    assert [
        standing for _, standing, _, _ in _outcomes(_history(attempt, run))
    ] == [RepetitionStanding.FAILED, RepetitionStanding.PENDING]


def test_an_attempt_awaiting_its_runs_listing_is_pending():
    history = _history(_attempt(), None, PUSHED_AT + timedelta(minutes=1))

    assert _counts(history) == (0, 5)


def test_an_attempt_whose_run_was_never_listed_lands_nothing():
    history = _history(_attempt(), None, LATER)

    assert _counts(history) == (0, 0)
    assert {standing for _, standing, _, _ in _outcomes(history)} == {
        RepetitionStanding.ATTEMPT_NOT_LANDED
    }


def test_a_successful_run_lands_every_repetition():
    history = _history(_attempt(), _succeeded())

    assert _counts(history) == (5, 0)


def test_a_run_that_failed_to_start_lands_nothing_and_fails_nothing():
    history = _history(_attempt(), _failed_to_start())

    assert _counts(history) == (0, 0)
    assert history.failed_attempts == ()
    assert {standing for _, standing, _, _ in _outcomes(history)} == {
        RepetitionStanding.ATTEMPT_NOT_LANDED
    }


def test_a_repetition_skipped_or_missing_from_a_completed_run_is_owed():
    attempt = _attempt(repetitions=RepetitionRange(1, 2))

    history = _history(attempt, _completed(_job(attempt, 1, "skipped")))

    assert _counts(history) == (0, 0)
    assert _not_landed(history) == [
        (1, RepetitionStanding.SKIPPED, _name(attempt, 1), "skipped"),
        (2, RepetitionStanding.MISSING, _name(attempt, 2), "missing"),
    ]


@pytest.mark.parametrize("conclusion", ["neutral", "stale", "action_required"])
def test_any_other_conclusion_is_owed_as_cancelled_keeping_what_github_showed(
    conclusion,
):
    attempt = _attempt(repetitions=RepetitionRange(1, 1))

    history = _history(attempt, _completed(_job(attempt, 1, conclusion)))

    assert _counts(history) == (0, 0)
    assert _not_landed(history) == [
        (1, RepetitionStanding.CANCELLED, _name(attempt, 1), conclusion)
    ]
    assert history.failed_attempts == ()


def test_a_job_never_finished_in_a_completed_run_is_owed_as_cancelled():
    attempt = _attempt(repetitions=RepetitionRange(1, 1))

    history = _history(
        attempt, _completed(_job(attempt, 1, None, status="queued"))
    )

    assert _counts(history) == (0, 0)
    assert _not_landed(history) == [
        (1, RepetitionStanding.CANCELLED, _name(attempt, 1), "queued")
    ]


def test_a_rejected_attempt_lands_nothing_though_a_repetition_succeeded():
    attempt = _attempt(repetitions=RepetitionRange(1, 1))
    run = _completed(
        _job(attempt, 1, "success"), state=AttemptRunState.REJECTED
    )

    history = _history(attempt, run)

    assert _counts(history) == (0, 0)
    assert _outcomes(history) == [
        (1, RepetitionStanding.ATTEMPT_NOT_LANDED, None, None)
    ]


def _two_os_attempt(*oses: str) -> PushedAttempt:
    return _attempt(repetitions=RepetitionRange(1, 1), oses=oses)


@pytest.mark.parametrize(
    ("macos", "ubuntu", "counts"),
    [
        (("completed", "success"), ("completed", "success"), (1, 0)),
        (("completed", "success"), ("queued", None), (0, 1)),
    ],
    ids=["both succeeded", "one queued"],
)
def test_a_repetition_on_two_oses_lands_only_when_both_jobs_succeeded(
    macos, ubuntu, counts
):
    attempt = _two_os_attempt(MACOS, UBUNTU)
    run = _in_flight(
        _job(attempt, 1, macos[1], os=MACOS, status=macos[0]),
        _job(attempt, 1, ubuntu[1], os=UBUNTU, status=ubuntu[0]),
    )

    assert _counts(_history(attempt, run)) == counts


def test_a_repetition_cancelled_on_one_of_two_oses_is_owed_naming_that_job():
    attempt = _two_os_attempt(MACOS, UBUNTU)
    run = _completed(
        _job(attempt, 1, "cancelled", os=MACOS),
        _job(attempt, 1, "success", os=UBUNTU),
    )

    history = _history(attempt, run)

    assert _counts(history) == (0, 0)
    assert _not_landed(history) == [
        (1, RepetitionStanding.CANCELLED, _name(attempt, 1, MACOS), "cancelled")
    ]


def test_a_repetition_missing_on_one_of_two_oses_is_missing():
    attempt = _two_os_attempt(MACOS, UBUNTU)

    history = _history(
        attempt, _completed(_job(attempt, 1, "success", os=MACOS))
    )

    assert _not_landed(history) == [
        (1, RepetitionStanding.MISSING, _name(attempt, 1, UBUNTU), "missing")
    ]


def test_the_first_os_in_the_plans_order_gives_the_reason():
    attempt = _two_os_attempt(UBUNTU, MACOS)
    run = _completed(
        _job(attempt, 1, "skipped", os=UBUNTU),
        _job(attempt, 1, "cancelled", os=MACOS),
    )

    assert _not_landed(_history(attempt, run)) == [
        (1, RepetitionStanding.SKIPPED, _name(attempt, 1, UBUNTU), "skipped")
    ]


def _all(conclusion: str) -> Callable[[PushedAttempt], AttemptRun]:
    return lambda attempt: _completed(
        _job(attempt, 1, conclusion), _job(attempt, 2, conclusion)
    )


@pytest.mark.parametrize(
    ("run", "lost"),
    [
        (_all("cancelled"), True),
        (
            lambda attempt: _completed(
                _job(attempt, 1, "cancelled"), _job(attempt, 2, "skipped")
            ),
            True,
        ),
        (_all("action_required"), True),
        (
            lambda attempt: _completed(
                _job(attempt, 1, "success"), _job(attempt, 2, "cancelled")
            ),
            False,
        ),
        (_all("skipped"), False),
        (
            lambda _: _failed_to_start(),
            False,
        ),
        (
            lambda attempt: _completed(
                _job(attempt, 1, "cancelled"),
                _job(attempt, 2, "cancelled"),
                conclusion="cancelled",
                state=AttemptRunState.CANCELLED,
            ),
            False,
        ),
        (
            lambda attempt: _in_flight(
                _job(attempt, 1, "cancelled"),
                _job(attempt, 2, None, status="queued"),
            ),
            False,
        ),
    ],
    ids=[
        "every repetition cancelled",
        "cancelled and skipped",
        "every repetition action_required",
        "one landed",
        "every repetition skipped",
        "failed to start",
        "cancelled as a whole",
        "in flight",
    ],
)
def test_an_attempt_is_lost_to_cancellation_when_its_completed_run_landed_none(
    run, lost
):
    attempt = _attempt(repetitions=RepetitionRange(1, 2))

    (judged,) = _history(attempt, run(attempt)).attempts

    assert judged.repetitions.lost_to_cancellation is lost


def test_an_attempt_describes_each_repetition_not_landed_in_order():
    attempt = _attempt(repetitions=RepetitionRange(1, 4))
    run = _completed(
        _job(attempt, 1, "success"),
        _job(attempt, 2, "action_required"),
        _job(attempt, 4, "skipped"),
    )

    (judged,) = _history(attempt, run).attempts

    assert judged.repetitions.not_landed_clause == (
        f"; not landed: rep 2 cancelled [action_required] "
        f"({_name(attempt, 2)})"
        f", rep 3 missing ({_name(attempt, 3)})"
        f", rep 4 skipped ({_name(attempt, 4)})"
    )


def test_an_attempt_whose_repetitions_all_landed_describes_none():
    attempt = _attempt(repetitions=RepetitionRange(1, 2))
    run = _in_flight(
        _job(attempt, 1, "success"), _job(attempt, 2, None, status="queued")
    )

    (judged,) = _history(attempt, run).attempts

    assert judged.repetitions.not_landed_clause == ""


def test_an_attempt_counts_its_repetitions_still_pending():
    attempt = _attempt(repetitions=RepetitionRange(1, 4))
    run = _in_flight(
        _job(attempt, 1, "success"),
        _job(attempt, 2, None, status="queued"),
        _job(attempt, 3, None, status="in_progress"),
        _job(attempt, 4, "cancelled"),
    )

    (judged,) = _history(attempt, run).attempts

    assert judged.repetitions.tally.pending == 2


def test_a_whole_attempt_not_landing_gives_its_repetitions_no_reasons():
    attempt = _attempt(repetitions=RepetitionRange(1, 1))
    run = _completed(
        _job(attempt, 1, "cancelled"), state=AttemptRunState.REJECTED
    )

    (judged,) = _history(attempt, run).attempts

    assert judged.repetitions.not_landed_with_reasons == ()
    assert judged.repetitions.not_landed_clause == ""


@pytest.mark.parametrize(
    "standing",
    [
        RepetitionStanding.CANCELLED,
        RepetitionStanding.FAILED,
        RepetitionStanding.SKIPPED,
        RepetitionStanding.MISSING,
    ],
)
def test_an_outcome_with_a_reason_cannot_stand_without_its_job(standing):
    ReasonedOutcome(1, standing, (RepetitionJob("rep 1", "x"),))

    with pytest.raises(MismatchedOutcomeError):
        UnreasonedOutcome(1, standing)


@pytest.mark.parametrize(
    "standing",
    [
        RepetitionStanding.LANDED,
        RepetitionStanding.PENDING,
        RepetitionStanding.ATTEMPT_NOT_LANDED,
    ],
)
def test_an_outcome_without_a_reason_cannot_name_a_job(standing):
    UnreasonedOutcome(1, standing)

    with pytest.raises(MismatchedOutcomeError):
        ReasonedOutcome(1, standing, (RepetitionJob("rep 1", "x"),))
