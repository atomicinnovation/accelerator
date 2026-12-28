from datetime import UTC, datetime

import pytest

from tasks.ci_experiment.branches import Arm, ExperimentBranch
from tasks.ci_experiment.budget import BudgetLimit
from tasks.ci_experiment.gate_reasons import GateFault, GateReason
from tasks.ci_experiment.guard import GuardRule
from tasks.ci_experiment.refusals import (
    ChangeRequiredError,
    TransientRefusalError,
)
from tasks.ci_experiment.runs import (
    AttemptRejectedError,
    AttemptRejectedTransientlyError,
    AttemptRunState,
    GateReachedNoVerdictError,
    GateReasons,
    InFlightRun,
    JobsNotRead,
    RunJob,
    RunJobs,
    RunTracker,
    attempt_rejected,
)
from tests.unit.tasks.ci_experiment.actions_api import (
    REPOSITORY,
    FakeActionsApi,
    experiment_run_record,
    job_record,
    run_record,
)

NOW = datetime(2026, 12, 20, 12, 0, tzinfo=UTC)
BRANCH = ExperimentBranch("aa-check", Arm.CANDIDATE, 2)
GATE_NAME = "aa-check / candidate / gate / attempt 2"
GATE_JOB = 4242


def _annotation(title: str, message: str, level: str = "failure") -> dict:
    return {
        "path": ".github",
        "blob_href": "https://github.com/o/r/blob/0/.github",
        "start_line": 12,
        "start_column": None,
        "end_line": 12,
        "end_column": None,
        "annotation_level": level,
        "title": title,
        "message": message,
        "raw_details": "",
    }


def _gate_annotation(reason: GateReason, detail: str) -> dict:
    return _annotation(reason.title, f"{reason.text}: {detail}")


def _tracker(api: FakeActionsApi) -> RunTracker:
    return RunTracker(REPOSITORY, api)


def test_the_gates_reasons_are_read_from_its_check_run_annotations():
    api = FakeActionsApi(
        annotations={
            GATE_JOB: [
                _annotation(
                    "Stale cargo cache entry", "an exact hit", "warning"
                ),
                _gate_annotation(
                    GateReason(GuardRule.BYPASSES_THE_GATE),
                    "ci-experiment.yml: has no experiment-gate",
                ),
                _gate_annotation(
                    GateReason(BudgetLimit.DAILY_RUNS),
                    "61 against a limit of 60",
                ),
                _annotation("", "Process completed with exit code 1."),
            ]
        }
    )

    reasons = _tracker(api).gate_reasons(GATE_JOB)

    assert reasons == GateReasons(
        (
            (
                GateReason(GuardRule.BYPASSES_THE_GATE),
                "ci-experiment.yml: has no experiment-gate",
            ),
            (GateReason(BudgetLimit.DAILY_RUNS), "61 against a limit of 60"),
        ),
        omitted=0,
    )
    assert api.calls == [
        [
            "api",
            f"repos/{REPOSITORY}/check-runs/{GATE_JOB}/annotations"
            "?per_page=100&page=1",
        ]
    ]


RETIRED_HOURS_TITLE = "DAILY_MACOS_JOB_HOURS"
RETIRED_HOURS_TEXT = "at most 4 macOS job-hours a day"
RETIRED_HOURS_DETAIL = (
    "4h02m against a limit of 4h00m macOS job-hours on 2026-12-20; "
    "clears at 00:00 UTC"
)


def _retired_hours_annotation() -> dict:
    return _annotation(
        RETIRED_HOURS_TITLE, f"{RETIRED_HOURS_TEXT}: {RETIRED_HOURS_DETAIL}"
    )


def test_an_old_gates_retired_macos_hours_reason_is_still_named():
    api = FakeActionsApi(annotations={GATE_JOB: [_retired_hours_annotation()]})

    reasons = _tracker(api).gate_reasons(GATE_JOB)

    ((reason, detail),) = reasons.reasons
    assert reason.title == RETIRED_HOURS_TITLE
    assert detail == RETIRED_HOURS_DETAIL
    assert reasons.are_transient
    assert isinstance(
        attempt_rejected(reasons, {Arm.BASELINE: 3, Arm.CANDIDATE: 2}),
        AttemptRejectedTransientlyError,
    )


def test_an_old_gates_retired_reason_is_named_beside_a_current_one():
    api = FakeActionsApi(
        annotations={
            GATE_JOB: [
                _gate_annotation(
                    GateReason(BudgetLimit.DAILY_RUNS),
                    "61 against a limit of 60",
                ),
                _retired_hours_annotation(),
            ]
        }
    )

    reasons = _tracker(api).gate_reasons(GATE_JOB)

    assert [reason.title for reason, _ in reasons.reasons] == [
        BudgetLimit.DAILY_RUNS.name,
        RETIRED_HOURS_TITLE,
    ]
    assert RETIRED_HOURS_TITLE in reasons.described


def test_an_old_gates_daily_run_reason_keeps_only_its_measurement():
    old_detail = "25 against a limit of 24"
    api = FakeActionsApi(
        annotations={
            GATE_JOB: [
                _annotation(
                    BudgetLimit.DAILY_RUNS.name,
                    f"at most 24 experiment runs a day: {old_detail}",
                )
            ]
        }
    )

    reasons = _tracker(api).gate_reasons(GATE_JOB)

    assert reasons.reasons == (
        (GateReason(BudgetLimit.DAILY_RUNS), old_detail),
    )
    assert reasons.are_transient


def test_a_failed_gate_with_no_recognised_annotation_reached_no_verdict():
    api = FakeActionsApi(
        annotations={
            GATE_JOB: [_annotation("", "Process completed with exit code 1.")]
        }
    )

    with pytest.raises(GateReachedNoVerdictError) as failed:
        _tracker(api).gate_reasons(GATE_JOB)

    assert isinstance(failed.value, TransientRefusalError)
    assert failed.value.reason == GateReason(GateFault.NO_VERDICT)


def test_no_verdict_says_to_read_the_gate_jobs_log_before_re_running():
    message = str(GateReachedNoVerdictError(GATE_JOB))

    assert message.startswith(
        f"{GateFault.NO_VERDICT.name}: the gate job {GATE_JOB} failed "
        "without naming a reason"
    )
    assert "harness defect" in message
    assert "read the gate job's log before re-running" in message


def test_a_gate_annotation_titled_no_verdict_still_reached_no_verdict():
    no_verdict = GateFault.NO_VERDICT
    api = FakeActionsApi(
        annotations={
            GATE_JOB: [
                _annotation(no_verdict.name, f"{no_verdict.value}: anything")
            ]
        }
    )

    with pytest.raises(GateReachedNoVerdictError):
        _tracker(api).gate_reasons(GATE_JOB)


def test_nine_guard_rules_and_more_reasons_give_the_rules_and_the_count():
    rules = list(GuardRule)[:9]
    api = FakeActionsApi(
        annotations={
            GATE_JOB: [
                *(
                    _gate_annotation(GateReason(rule), "a detail")
                    for rule in rules
                ),
                _gate_annotation(
                    GateReason(GateFault.MORE_REASONS),
                    "2 more reasons are not shown",
                ),
            ]
        }
    )

    reasons = _tracker(api).gate_reasons(GATE_JOB)

    assert [reason.member for reason, _ in reasons.reasons] == rules
    assert reasons.omitted == 2
    assert isinstance(
        attempt_rejected(reasons, {Arm.BASELINE: 3, Arm.CANDIDATE: 2}),
        AttemptRejectedError,
    )


@pytest.mark.parametrize(
    ("members", "rejection", "base"),
    [
        (
            [BudgetLimit.DAILY_RUNS, GateFault.COULD_NOT_READ_GITHUB],
            AttemptRejectedTransientlyError,
            TransientRefusalError,
        ),
        (
            [BudgetLimit.DAILY_RUNS, GuardRule.RELEASES],
            AttemptRejectedError,
            ChangeRequiredError,
        ),
    ],
)
def test_a_rejected_attempt_is_transient_only_when_every_reason_is(
    members, rejection, base
):
    reasons = GateReasons(
        tuple((GateReason(member), "a detail") for member in members),
        omitted=0,
    )

    refusal = attempt_rejected(reasons, {Arm.BASELINE: 3, Arm.CANDIDATE: 2})

    assert type(refusal) is rejection
    assert isinstance(refusal, base)
    message = str(refusal)
    assert all(member.name in message for member in members)
    assert "baseline 3" in message
    assert "candidate 2" in message


def _listing(*runs: dict) -> FakeActionsApi:
    return FakeActionsApi(runs=list(runs))


def _attempt_run(status: str, conclusion: str = "success") -> dict:
    return experiment_run_record(
        77, status, NOW, branch=BRANCH.name, conclusion=conclusion
    )


def test_an_attempt_without_a_run_has_none():
    api = _listing()

    assert _tracker(api).run_for(BRANCH) is None
    assert api.calls == [
        [
            "api",
            f"repos/{REPOSITORY}/actions/runs?branch=ci-experiment%2Faa-check"
            "%2Fcandidate%2F2&event=push&per_page=100&page=1",
        ]
    ]


def test_another_workflows_run_on_the_branch_is_not_the_attempts():
    api = _listing(run_record(5, "in_progress", NOW, branch=BRANCH.name))

    assert _tracker(api).run_for(BRANCH) is None


@pytest.mark.parametrize(
    ("conclusion", "state", "not_read"),
    [
        ("success", AttemptRunState.GATE_PASSED, JobsNotRead.RUN_SUCCEEDED),
        (
            "startup_failure",
            AttemptRunState.FAILED_TO_START,
            JobsNotRead.RUN_FAILED_TO_START,
        ),
    ],
)
def test_a_run_needing_no_jobs_listing_is_classified_from_the_run_alone(
    conclusion, state, not_read
):
    api = _listing(_attempt_run("completed", conclusion))

    run = _tracker(api).run_for(BRANCH)

    assert run is not None
    assert run.id == 77
    assert run.state is state
    assert run.jobs is not_read
    assert len(api.calls) == 1


def _gate(conclusion: str) -> dict:
    return job_record(
        "completed",
        ["ubuntu-latest"],
        NOW,
        name=GATE_NAME,
        job_id=GATE_JOB,
        conclusion=conclusion,
    )


REPETITION_NAME = "aa-check / candidate / ubuntu-latest / rep 6"


def _repetition(conclusion: str) -> dict:
    return job_record(
        "completed",
        ["ubuntu-latest"],
        NOW,
        name=REPETITION_NAME,
        job_id=GATE_JOB + 1,
        conclusion=conclusion,
    )


@pytest.mark.parametrize(
    ("conclusion", "jobs", "state"),
    [
        ("failure", [_gate("failure")], AttemptRunState.REJECTED),
        (
            "failure",
            [_gate("success"), _repetition("failure")],
            AttemptRunState.GATE_PASSED,
        ),
        (
            "cancelled",
            [_gate("success"), _repetition("cancelled")],
            AttemptRunState.CANCELLED,
        ),
        ("cancelled", [_gate("cancelled")], AttemptRunState.CANCELLED),
        ("failure", [], AttemptRunState.FAILED_TO_START),
    ],
)
def test_an_unsuccessful_run_is_classified_by_its_gate_and_carries_its_jobs(
    conclusion, jobs, state
):
    api = FakeActionsApi(
        runs=[_attempt_run("completed", conclusion)], jobs={77: jobs}
    )

    run = _tracker(api).run_for(BRANCH)

    assert run is not None
    assert run.state is state
    assert isinstance(run.jobs, RunJobs)
    assert set(run.jobs.by_name) == {job["name"] for job in jobs}
    assert len(api.calls) == 2


def test_a_completed_run_that_did_not_succeed_carries_its_jobs():
    api = FakeActionsApi(
        runs=[_attempt_run("completed", "failure")],
        jobs={77: [_gate("success"), _repetition("cancelled")]},
    )

    run = _tracker(api).run_for(BRANCH)

    assert run is not None
    assert isinstance(run.jobs, RunJobs)
    assert run.jobs.named(GATE_NAME) == RunJob(
        GATE_NAME, "completed", "success"
    )
    assert run.jobs.named(REPETITION_NAME) == RunJob(
        REPETITION_NAME, "completed", "cancelled"
    )


def _numbered_repetition(number: int) -> dict:
    return job_record(
        "completed",
        ["ubuntu-latest"],
        NOW,
        name=f"aa-check / candidate / ubuntu-latest / rep {number}",
        job_id=GATE_JOB + number,
        conclusion="success",
    )


def test_every_page_of_a_runs_jobs_is_read():
    first_page = [
        _gate("success"),
        *(_numbered_repetition(number) for number in range(1, 100)),
    ]
    api = FakeActionsApi(
        runs=[_attempt_run("completed", "failure")],
        jobs={77: [*first_page, _numbered_repetition(100)]},
    )

    run = _tracker(api).run_for(BRANCH)

    assert run is not None
    assert isinstance(run.jobs, RunJobs)
    assert run.jobs.named("aa-check / candidate / ubuntu-latest / rep 100")
    assert run.gate_job_id == GATE_JOB
    assert len(api.calls) == 3


def test_a_run_of_exactly_100_jobs_costs_two_pages():
    api = FakeActionsApi(
        runs=[_attempt_run("completed", "failure")],
        jobs={
            77: [
                _gate("success"),
                *(_numbered_repetition(number) for number in range(1, 100)),
            ]
        },
    )

    run = _tracker(api).run_for(BRANCH)

    assert run is not None
    assert isinstance(run.jobs, RunJobs)
    assert len(run.jobs.by_name) == 100
    assert len(api.calls) == 3


IN_FLIGHT_STATUSES = pytest.mark.parametrize(
    "status", ["queued", "in_progress"]
)


@IN_FLIGHT_STATUSES
@pytest.mark.parametrize("gate", ["success", "failure"])
def test_an_in_flight_run_read_for_a_history_carries_its_listed_jobs(
    gate, status
):
    api = FakeActionsApi(
        runs=[_attempt_run(status)],
        jobs={77: [_gate(gate), _repetition("cancelled")]},
    )

    run = _tracker(api).run_for(BRANCH)

    assert run is not None
    assert run.state is AttemptRunState.IN_FLIGHT
    assert run.jobs is not None
    assert run.jobs.named(REPETITION_NAME) == RunJob(
        REPETITION_NAME, "completed", "cancelled"
    )
    assert len(api.calls) == 2


@IN_FLIGHT_STATUSES
def test_every_page_of_an_in_flight_runs_jobs_is_read_for_a_history(status):
    first_page = [
        _gate("success"),
        *(_numbered_repetition(number) for number in range(1, 100)),
    ]
    api = FakeActionsApi(
        runs=[_attempt_run(status)],
        jobs={77: [*first_page, _numbered_repetition(100)]},
    )

    run = _tracker(api).run_for(BRANCH)

    assert run is not None
    assert isinstance(run.jobs, RunJobs)
    assert run.jobs.named("aa-check / candidate / ubuntu-latest / rep 100")
    assert len(api.calls) == 3


@pytest.mark.parametrize(
    "read",
    [
        lambda tracker: tracker.run_listed_for(BRANCH),
        lambda tracker: tracker.run_status(BRANCH, 77),
    ],
    ids=["listed", "polled"],
)
@IN_FLIGHT_STATUSES
def test_an_in_flight_run_listed_or_polled_reads_no_jobs(read, status):
    api = FakeActionsApi(
        runs=[_attempt_run(status)],
        jobs={77: [_gate("success"), _repetition("cancelled")]},
    )

    run = read(_tracker(api))

    assert run == InFlightRun(77, status)
    assert len(api.calls) == 1


def test_a_completed_run_listed_reads_as_it_does_for_a_history():
    api = FakeActionsApi(
        runs=[_attempt_run("completed", "failure")],
        jobs={77: [_gate("success"), _repetition("cancelled")]},
    )
    tracker = _tracker(api)

    listed = tracker.run_listed_for(BRANCH)
    calls_to_list = len(api.calls)

    assert listed == tracker.run_for(BRANCH)
    assert calls_to_list == 2


def test_a_rejected_run_names_its_gate_job():
    api = FakeActionsApi(
        runs=[_attempt_run("completed", "failure")],
        jobs={77: [_gate("failure")]},
    )

    run = _tracker(api).run_for(BRANCH)

    assert run is not None
    assert run.gate_job_id == GATE_JOB


@pytest.mark.parametrize(
    ("status", "conclusion", "jobs", "state"),
    [
        ("completed", "success", [], AttemptRunState.GATE_PASSED),
        ("completed", "failure", [_gate("failure")], AttemptRunState.REJECTED),
    ],
)
def test_a_known_runs_status_is_read_from_the_run_itself(
    status, conclusion, jobs, state
):
    api = FakeActionsApi(
        runs=[_attempt_run(status, conclusion)], jobs={77: jobs}
    )

    run = _tracker(api).run_status(BRANCH, 77)

    assert run.id == 77
    assert run.state is state
    assert api.calls[0] == ["api", f"repos/{REPOSITORY}/actions/runs/77"]


def test_a_failed_read_of_a_runs_status_names_the_endpoint():
    from tasks.ci_experiment.refusals import GhRequestError

    with pytest.raises(GhRequestError) as failed:
        _tracker(FakeActionsApi()).run_status(BRANCH, 77)

    assert "actions/runs/77" in str(failed.value)


RUNS_PATH = f"repos/{REPOSITORY}/actions/runs"


def _experiment_run_without(key: str) -> dict:
    run = _attempt_run("completed")
    del run[key]
    return run


@pytest.mark.parametrize(
    "answer",
    [
        {},
        [],
        {"workflow_runs": {}},
        {"workflow_runs": ["not a run"]},
        {"workflow_runs": [_experiment_run_without("id")]},
    ],
    ids=[
        "no runs",
        "not an object",
        "runs not a list",
        "a run not an object",
        "a run without an id",
    ],
)
def test_a_badly_shaped_runs_listing_is_a_failed_read(answer):
    from tasks.ci_experiment.refusals import GhRequestFailedError

    api = FakeActionsApi(answers={RUNS_PATH: answer})

    with pytest.raises(GhRequestFailedError) as failed:
        _tracker(api).run_for(BRANCH)

    assert RUNS_PATH in str(failed.value)


@pytest.mark.parametrize(
    "answer",
    [{}, {"jobs": "none"}, {"jobs": [{"name": GATE_NAME}]}],
    ids=["no jobs", "jobs not a list", "a gate without an id"],
)
def test_a_badly_shaped_jobs_listing_is_a_failed_read(answer):
    from tasks.ci_experiment.refusals import GhRequestFailedError

    jobs = f"{RUNS_PATH}/77/jobs"
    api = FakeActionsApi(
        runs=[_attempt_run("completed", "failure")], answers={jobs: answer}
    )

    with pytest.raises(GhRequestFailedError) as failed:
        _tracker(api).run_status(BRANCH, 77)

    assert jobs in str(failed.value)


def test_a_run_answered_without_an_id_is_a_failed_read():
    from tasks.ci_experiment.refusals import GhRequestFailedError

    run = f"{RUNS_PATH}/77"
    api = FakeActionsApi(answers={run: _experiment_run_without("id")})

    with pytest.raises(GhRequestFailedError) as failed:
        _tracker(api).run_status(BRANCH, 77)

    assert run in str(failed.value)


def _re_run_on_github(run: dict, attempt: int) -> dict:
    return {**run, "run_attempt": attempt}


@pytest.mark.parametrize(
    ("status", "conclusion"),
    [
        ("completed", "success"),
        ("completed", "failure"),
        ("in_progress", "success"),
    ],
)
def test_a_runs_attempt_on_github_is_read_from_its_listing(status, conclusion):
    api = FakeActionsApi(
        runs=[_re_run_on_github(_attempt_run(status, conclusion), 2)],
        jobs={77: [_gate("success"), _repetition("success")]},
    )

    run = _tracker(api).run_for(BRANCH)

    assert run is not None
    assert run.run_attempt == 2


def test_a_polled_run_carries_its_attempt_on_github():
    run = f"{RUNS_PATH}/77"
    api = FakeActionsApi(
        answers={run: _re_run_on_github(_attempt_run("in_progress"), 3)}
    )

    assert _tracker(api).run_status(BRANCH, 77) == InFlightRun(
        77, "in_progress", run_attempt=3
    )


@pytest.mark.parametrize("attempt", [None, 0, "2", True])
def test_a_run_without_a_readable_attempt_on_github_is_a_failed_read(attempt):
    from tasks.ci_experiment.refusals import GhRequestFailedError

    run = f"{RUNS_PATH}/77"
    answer = (
        _experiment_run_without("run_attempt")
        if attempt is None
        else _re_run_on_github(_attempt_run("completed"), attempt)
    )
    api = FakeActionsApi(answers={run: answer})

    with pytest.raises(GhRequestFailedError) as failed:
        _tracker(api).run_status(BRANCH, 77)

    assert "attempt" in str(failed.value)
