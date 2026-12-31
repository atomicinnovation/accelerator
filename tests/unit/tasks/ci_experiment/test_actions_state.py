import base64
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from tasks.ci_experiment.actions_state import (
    ActionsRecords,
    GhActions,
    JobPhase,
    JobRecord,
    RunRecord,
    actions_state_of,
)
from tasks.ci_experiment.branches import Arm, ExperimentBranch
from tasks.ci_experiment.design import CachePolicy, ExperimentDesign
from tasks.ci_experiment.generator import experiment_workflow
from tasks.ci_experiment.refusals import GhRequestFailedError
from tasks.ci_experiment.run_plan import ExperimentRunPlan, RepetitionRange
from tasks.ci_experiment.workflow import Workflow
from tests.unit.tasks.ci_experiment.actions_api import (
    REPOSITORY,
    FakeActionsApi,
    experiment_run_record,
    job_record,
    run_record,
)

NOW = datetime(2026, 12, 20, 12, 0, tzinfo=UTC)
TODAY = datetime(2026, 12, 20, tzinfo=UTC)
OWN_RUN = 999
MAIN = Path(__file__).resolve().parents[4] / ".github/workflows/main.yml"


def _experiment_workflow(oses: tuple[str, ...] = ("macos-latest",)) -> str:
    main = Workflow.load(MAIN.read_text())
    return experiment_workflow(
        main,
        ExperimentDesign(
            branch=ExperimentBranch("aa-check", Arm.CANDIDATE, 1),
            job_id="test-unit",
            oses=oses,
            repetitions=RepetitionRange(1, 3),
            max_parallel=1,
            timeout_minutes=45,
            cache_policy=CachePolicy.RESTORE_ONLY,
        ),
    ).dump()


def _runs_created_since(day: str, page: int = 1) -> tuple[str, ...]:
    return (
        "api",
        f"repos/{REPOSITORY}/actions/runs?created=%3E%3D{day}"
        f"&per_page=100&page={page}",
    )


def _runs_with_status(status: str, page: int = 1) -> tuple[str, ...]:
    return (
        "api",
        f"repos/{REPOSITORY}/actions/runs?status={status}"
        f"&per_page=100&page={page}",
    )


def _jobs_of(run_id: int, page: int = 1) -> tuple[str, ...]:
    return (
        "api",
        f"repos/{REPOSITORY}/actions/runs/{run_id}/jobs"
        f"?per_page=100&page={page}",
    )


def _workflow_at(sha: str) -> tuple[str, ...]:
    return (
        "api",
        f"repos/{REPOSITORY}/contents/.github/workflows/ci-experiment.yml"
        f"?ref={sha}",
    )


class ExactGh:
    def __init__(self, answers: dict[tuple[str, ...], str | Exception]):
        self.answers = answers
        self.calls: list[tuple[str, ...]] = []

    def __call__(self, argv):
        self.calls.append(tuple(argv))
        answer = self.answers[tuple(argv)]
        if isinstance(answer, Exception):
            raise answer
        return answer


def _runs_page(*runs) -> str:
    return json.dumps({"workflow_runs": list(runs)})


def _jobs_page(*jobs) -> str:
    return json.dumps({"jobs": list(jobs)})


EMPTY_LISTINGS = {
    _runs_created_since("2026-12-19"): _runs_page(),
    _runs_with_status("queued"): _runs_page(),
    _runs_with_status("in_progress"): _runs_page(),
}


def test_a_listing_is_paged_until_a_short_page():
    first = [run_record(number, "completed", NOW) for number in range(1, 101)]
    second = [run_record(101, "completed", NOW)]
    gh = ExactGh(
        EMPTY_LISTINGS
        | {
            _runs_created_since("2026-12-19"): _runs_page(*first),
            _runs_created_since("2026-12-19", 2): _runs_page(*second),
        }
    )

    records = GhActions(REPOSITORY, gh).records(NOW)

    assert len(records.runs) == 101
    assert gh.calls.count(_runs_created_since("2026-12-19", 2)) == 1
    assert _runs_created_since("2026-12-19", 3) not in gh.calls


def test_jobs_are_paged_too():
    active = run_record(7, "in_progress", NOW)
    jobs = [job_record("queued", ["ubuntu-latest"], NOW)] * 100
    gh = ExactGh(
        EMPTY_LISTINGS
        | {
            _runs_with_status("in_progress"): _runs_page(active),
            _jobs_of(7): _jobs_page(*jobs),
            _jobs_of(7, 2): _jobs_page(),
        }
    )

    records = GhActions(REPOSITORY, gh).records(NOW)

    assert len(records.jobs[7]) == 100


def test_jobs_and_in_flight_siblings_workflows_are_fetched_at_their_head():
    sibling = experiment_run_record(5, "queued", NOW)
    workflow = _experiment_workflow()
    gh = ExactGh(
        EMPTY_LISTINGS
        | {
            _runs_created_since("2026-12-19"): _runs_page(sibling),
            _runs_with_status("queued"): _runs_page(sibling),
            _jobs_of(5): _jobs_page(
                job_record("in_progress", ["ubuntu-latest"], NOW)
            ),
            _workflow_at(str(sibling["head_sha"])): json.dumps(
                {
                    "content": base64.encodebytes(workflow.encode()).decode(),
                    "encoding": "base64",
                }
            ),
        }
    )

    records = GhActions(REPOSITORY, gh).records(NOW)

    assert [run.id for run in records.runs] == [5]
    assert len(records.jobs[5]) == 1
    assert records.workflows[5] == workflow


def test_an_old_real_run_still_in_progress_is_listed_with_its_jobs():
    old = run_record(3, "in_progress", NOW - timedelta(days=3))
    gh = ExactGh(
        EMPTY_LISTINGS
        | {
            _runs_with_status("in_progress"): _runs_page(old),
            _jobs_of(3): _jobs_page(
                job_record("queued", ["macos-latest"], NOW)
            ),
        }
    )

    records = GhActions(REPOSITORY, gh).records(NOW)

    assert [run.id for run in records.runs] == [3]
    assert len(records.jobs[3]) == 1


def test_a_failed_read_names_the_endpoint():
    endpoint = _runs_with_status("queued")
    gh = ExactGh(
        EMPTY_LISTINGS
        | {endpoint: GhRequestFailedError(" ".join(endpoint), "HTTP 502")}
    )

    with pytest.raises(GhRequestFailedError) as failed:
        GhActions(REPOSITORY, gh).records(NOW)

    assert endpoint[-1] in str(failed.value)


@pytest.mark.parametrize(
    "answer",
    ["not json", json.dumps({"runs": []}), _runs_page({"id": 1})],
)
def test_an_answer_that_is_not_a_listing_names_the_endpoint(answer):
    endpoint = _runs_with_status("queued")
    gh = ExactGh(EMPTY_LISTINGS | {endpoint: answer})

    with pytest.raises(GhRequestFailedError) as failed:
        GhActions(REPOSITORY, gh).records(NOW)

    assert endpoint[-1] in str(failed.value)


def test_a_full_day_takes_at_most_40_requests_and_skips_yesterdays_runs():
    finished_yesterday = experiment_run_record(
        1, "completed", TODAY - timedelta(hours=2)
    )
    experiments = [
        experiment_run_record(10 + number, "completed", TODAY)
        for number in range(22)
    ] + [
        experiment_run_record(40, "in_progress", NOW),
        experiment_run_record(41, "queued", NOW),
    ]
    real = [run_record(50 + number, "in_progress", NOW) for number in range(3)]
    api = FakeActionsApi(
        [finished_yesterday, *experiments, *real],
        workflows={
            str(run["head_sha"]): _experiment_workflow() for run in experiments
        },
    )

    records = GhActions(REPOSITORY, api.answer).records(NOW)

    assert len(records.runs) == 28
    assert len(api.calls) <= 40
    assert not any("/runs/1/jobs" in call[-1] for call in api.calls)


def test_a_finished_experiment_runs_jobs_are_not_fetched():
    finished_today = experiment_run_record(
        5, "completed", NOW - timedelta(hours=3), updated_at=NOW
    )
    api = FakeActionsApi([finished_today])

    records = GhActions(REPOSITORY, api.answer).records(NOW)

    assert [run.id for run in records.runs] == [5]
    assert not any("/jobs" in call[-1] for call in api.calls)


def test_a_waiting_run_created_yesterday_is_still_listed_with_its_jobs():
    waiting = run_record(6, "waiting", TODAY - timedelta(hours=2))
    gh = ExactGh(
        EMPTY_LISTINGS
        | {
            _runs_created_since("2026-12-19"): _runs_page(waiting),
            _jobs_of(6): _jobs_page(
                job_record("waiting", ["ubuntu-latest"], NOW)
            ),
        }
    )

    records = GhActions(REPOSITORY, gh).records(NOW)

    assert [run.id for run in records.runs] == [6]
    assert len(records.jobs[6]) == 1


@pytest.mark.parametrize("moment", ["started_at", "completed_at"])
def test_a_jobs_start_and_completion_are_not_read(moment):
    job = job_record("completed", ["macos-latest"], NOW) | {
        moment: "not a time"
    }

    assert JobRecord.from_api(job).listed().phase is JobPhase.FINISHED


def test_the_gates_own_run_is_not_read():
    own = experiment_run_record(OWN_RUN, "in_progress", NOW)
    api = FakeActionsApi([own])

    GhActions(REPOSITORY, api.answer).records(NOW, own_run_id=OWN_RUN)

    assert all(f"/runs/{OWN_RUN}/" not in call[-1] for call in api.calls)
    assert not any("contents" in call[-1] for call in api.calls)


def _records(
    *runs: dict[str, object],
    jobs: dict[int, list[dict[str, object]]] | None = None,
    workflows: dict[int, str | None] | None = None,
) -> ActionsRecords:
    return ActionsRecords(
        repository=REPOSITORY,
        own_run_id=OWN_RUN,
        runs=tuple(RunRecord.from_api(run) for run in runs),
        jobs={
            run_id: tuple(JobRecord.from_api(job) for job in listed)
            for run_id, listed in (jobs or {}).items()
        },
        workflows=workflows or {},
    )


@pytest.mark.parametrize(
    ("run", "is_experiment"),
    [
        pytest.param(
            experiment_run_record(1, "queued", NOW), True, id="attempt push"
        ),
        pytest.param(
            run_record(
                1,
                "queued",
                NOW,
                branch="ci-experiment/aa-check/baseline/1",
                path=".github/workflows/ci-experiment.yml",
                event="pull_request",
                head_repository="someone/accelerator",
            ),
            False,
            id="fork pull request",
        ),
        pytest.param(
            run_record(
                1,
                "queued",
                NOW,
                branch="ci-experiment/aa-check/baseline/1",
                head_repository="someone/accelerator",
                path=".github/workflows/ci-experiment.yml",
            ),
            False,
            id="push from another repository",
        ),
        pytest.param(
            run_record(
                1, "queued", NOW, branch="ci-experiment/aa-check/baseline/1"
            ),
            False,
            id="another workflow on an attempt branch",
        ),
        pytest.param(
            experiment_run_record(1, "queued", NOW, branch="ci-experiment/x"),
            False,
            id="not an attempt branch",
        ),
    ],
)
def test_runs_are_experiment_runs_only_when_an_attempt_push_started_them(
    run, is_experiment
):
    state = actions_state_of(_records(run), NOW)

    assert len(state.experiment_runs) == int(is_experiment)
    assert len(state.real_runs) == int(not is_experiment)


@pytest.mark.parametrize(
    ("labels", "on_macos"),
    [
        (["macos-latest"], True),
        (["macos-15-intel"], True),
        (["ubuntu-latest"], False),
        (["ubuntu-24.04-arm"], False),
        (["self-hosted", "linux"], True),
        ([], True),
    ],
)
def test_a_jobs_os_comes_from_its_runner_labels(labels, on_macos):
    records = _records(
        run_record(1, "in_progress", NOW),
        jobs={1: [job_record("queued", labels, NOW)]},
    )

    (job,) = actions_state_of(records, NOW).real_runs[0].jobs

    assert job.on_macos is on_macos


@pytest.mark.parametrize("status", ["queued", "in_progress"])
def test_a_mac_vm_job_takes_no_place_among_githubs_machines(status):
    records = _records(
        run_record(1, "in_progress", NOW),
        jobs={
            1: [
                job_record(status, ["accelerator-mac-vm-1-unit"], NOW),
                job_record("queued", ["ubuntu-latest"], NOW),
            ]
        },
    )

    (real_run,) = actions_state_of(records, NOW).real_runs

    assert [job.on_macos for job in real_run.jobs] == [False]
    assert real_run.in_progress


def test_a_run_that_waits_only_for_a_mac_vm_may_still_list_a_later_job():
    records = _records(
        run_record(1, "in_progress", NOW),
        jobs={
            1: [
                job_record("queued", ["accelerator-mac-vm-1-unit"], NOW),
                job_record("completed", ["ubuntu-latest"], NOW),
            ]
        },
    )

    (real_run,) = actions_state_of(records, NOW).real_runs

    assert real_run.in_progress
    assert real_run.last_active == NOW


def test_the_gates_own_run_is_not_a_sibling():
    records = _records(
        experiment_run_record(OWN_RUN, "in_progress", NOW),
        experiment_run_record(5, "in_progress", NOW),
    )

    state = actions_state_of(records, NOW)

    assert len(state.experiment_runs) == 1


@pytest.mark.parametrize(
    ("status", "last_active"),
    [
        ("in_progress", NOW),
        ("queued", NOW),
        ("waiting", NOW - timedelta(hours=1)),
        ("completed", NOW - timedelta(hours=1)),
    ],
)
def test_a_real_run_was_last_active_now_if_running_else_when_last_updated(
    status, last_active
):
    records = _records(
        run_record(
            1,
            status,
            NOW - timedelta(hours=2),
            updated_at=NOW - timedelta(hours=1),
        )
    )

    (run,) = actions_state_of(records, NOW).real_runs

    assert run.last_active == last_active


@pytest.mark.parametrize(
    ("status", "phase"),
    [
        ("requested", JobPhase.QUEUED),
        ("pending", JobPhase.QUEUED),
        ("queued", JobPhase.QUEUED),
        ("in_progress", JobPhase.RUNNING),
        ("waiting", JobPhase.WAITING),
        ("completed", JobPhase.FINISHED),
        ("brand_new", JobPhase.QUEUED),
    ],
)
def test_a_jobs_phase_follows_its_status_and_an_unknown_one_is_queued(
    status, phase
):
    created = NOW - timedelta(minutes=4)
    records = _records(
        run_record(1, "in_progress", NOW),
        jobs={1: [job_record(status, ["ubuntu-latest"], created)]},
    )

    (job,) = actions_state_of(records, NOW).real_runs[0].jobs

    assert job.phase is phase
    assert job.created_at == created


@pytest.mark.parametrize(
    ("status", "in_progress"),
    [
        ("in_progress", True),
        ("queued", False),
        ("waiting", False),
        ("completed", False),
        ("brand_new", True),
    ],
)
def test_a_real_run_is_in_progress_when_so_listed_or_its_status_is_unknown(
    status, in_progress
):
    (run,) = actions_state_of(
        _records(run_record(1, status, NOW)), NOW
    ).real_runs

    assert run.in_progress is in_progress


@pytest.mark.parametrize(
    ("status", "in_flight"),
    [
        ("requested", True),
        ("pending", True),
        ("queued", True),
        ("waiting", True),
        ("in_progress", True),
        ("completed", False),
        ("brand_new", True),
    ],
)
def test_an_experiment_run_is_in_flight_unless_completed(status, in_flight):
    records = _records(experiment_run_record(5, status, NOW))

    (run,) = actions_state_of(records, NOW).experiment_runs

    assert run.in_flight is in_flight


def test_an_in_flight_siblings_plan_is_read_from_its_workflow():
    records = _records(
        experiment_run_record(5, "queued", NOW),
        workflows={5: _experiment_workflow(("macos-latest", "ubuntu-latest"))},
    )

    (run,) = actions_state_of(records, NOW).experiment_runs

    assert run.plan is not None
    assert run.plan.os_counts == {"macos-latest": 3, "ubuntu-latest": 3}


@pytest.mark.parametrize(
    "workflow",
    [None, "jobs: [", "on: push\njobs: {}\n"],
    ids=["unreadable", "not yaml", "not a plan"],
)
def test_an_unreadable_sibling_plan_falls_back_to_the_worst_case(workflow):
    records = _records(
        experiment_run_record(5, "queued", NOW),
        jobs={5: [job_record("queued", ["ubuntu-latest"], NOW)]},
        workflows={5: workflow},
    )

    (run,) = actions_state_of(records, NOW).experiment_runs

    assert run.plan is None
    assert run.plan_or_worst_case == ExperimentRunPlan.worst_case(1)


def test_a_finished_experiment_run_needs_no_plan():
    created = NOW - timedelta(hours=1)
    records = _records(experiment_run_record(5, "completed", created))

    (run,) = actions_state_of(records, NOW).experiment_runs

    assert run.plan is None
    assert not run.in_flight
    assert run.created_at == created
