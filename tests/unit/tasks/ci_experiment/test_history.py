import dataclasses
from datetime import UTC, datetime, timedelta

import pytest

from tasks.ci_experiment.branches import Arm, ExperimentBranch
from tasks.ci_experiment.design import CachePolicy
from tasks.ci_experiment.history import (
    RUN_LISTING_PATIENCE,
    AttemptStanding,
    ExperimentRecord,
    PushedAttempt,
    PushedAttempts,
    RepeatedAttemptError,
    standing_of,
)
from tasks.ci_experiment.run_plan import ExperimentRunPlan, RepetitionRange
from tasks.ci_experiment.runs import AttemptRun, AttemptRunState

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
