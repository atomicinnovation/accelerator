import dataclasses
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
    PushedAttempt,
    PushedAttempts,
    RepeatedAttemptError,
    RepetitionStanding,
    require_no_failed_repetition,
    standing_of,
)
from tasks.ci_experiment.repetition_job import repetition_job_name
from tasks.ci_experiment.run_plan import ExperimentRunPlan, RepetitionRange
from tasks.ci_experiment.runs import (
    AttemptRun,
    AttemptRunState,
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
)


def _run(state: AttemptRunState) -> AttemptRun:
    return AttemptRun(id=1, status="completed", conclusion=None, state=state)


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


@pytest.mark.parametrize(
    ("standing", "counts"),
    [
        (AttemptStanding.LANDED, True),
        (AttemptStanding.LANDING, True),
        (AttemptStanding.PENDING, True),
        (AttemptStanding.NOT_LANDED, False),
    ],
)
def test_only_an_attempt_that_did_not_land_goes_uncounted(standing, counts):
    assert standing.counts is counts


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
START_AGAIN = "mise run ci-experiment:push -- --slug <new-slug>"
LATER = PUSHED_AT + timedelta(hours=1)
FIVE_REPETITIONS = RepetitionRange(1, 5)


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
        (attempt.branch.name, attempt.run_id, outcome.repetition, job.name)
        for attempt in history.failed_attempts
        for outcome in attempt.failed
        if (job := outcome.job) is not None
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
    assert failed.job is not None
    assert failed.job.observed == conclusion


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
    require_no_failed_repetition(history.failed_attempts, START_AGAIN)


def _refused_over(*histories: ArmHistory) -> str:
    with pytest.raises(FailedRepetitionError) as refused:
        require_no_failed_repetition(
            [
                attempt
                for history in histories
                for attempt in history.failed_attempts
            ],
            START_AGAIN,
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
    assert message.endswith(START_AGAIN)


def test_a_failed_candidate_task_rules_the_candidate_out():
    attempt = _attempt(Arm.CANDIDATE, RepetitionRange(1, 1))
    history = _history(attempt, _completed(_job(attempt, 1, "timed_out")))

    message = _refused_over(history)

    assert "rules the candidate out" in message
    assert "no valid baseline" not in message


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
