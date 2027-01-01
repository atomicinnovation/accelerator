import copy
import dataclasses
import multiprocessing
import threading
from collections.abc import Callable, Sequence
from datetime import timedelta

import pytest
from invoke import Exit

from tasks.ci_experiment.admission import plan_of
from tasks.ci_experiment.api_requests import (
    API_REQUEST_LIMIT,
    RECORD_NAME,
    ApiRequestFile,
)
from tasks.ci_experiment.branches import Arm, ExperimentBranch
from tasks.ci_experiment.budget import EXPERIMENT_RUNS_A_DAY, BudgetLimit
from tasks.ci_experiment.commands import push_with
from tasks.ci_experiment.design import CachePolicy
from tasks.ci_experiment.gate_job import GATE_JOB_ID, gate_job_name
from tasks.ci_experiment.gate_reasons import GateFault, GateReason
from tasks.ci_experiment.generator import (
    PROBE_RUNNER_SPEED,
    cache_policy_of,
    continues_past_a_failed_task,
)
from tasks.ci_experiment.guard import GuardRule
from tasks.ci_experiment.history import ExperimentRecord, ReRun
from tasks.ci_experiment.measured_lanes import MeasuredLanes
from tasks.ci_experiment.push import (
    ExperimentRequest,
    PushedPaired,
    WouldPush,
    push_experiment,
)
from tasks.ci_experiment.run_plan import (
    EXPERIMENT_WORKFLOW_PATH,
    ExperimentRunPlan,
    RepetitionRange,
)
from tasks.ci_experiment.top_up import NothingToPush
from tasks.ci_experiment.vcs import HARNESS_DIRECTORY, AttemptCommit
from tasks.ci_experiment.workflow import Workflow
from tasks.shared.ci_timing.record import NotReported, NotReportedReason
from tasks.shared.ci_timing.speed_classes import (
    CalibratedClassification,
    RunnerSpeedClassification,
    UncalibratedClassification,
)
from tasks.shared.ci_timing.stratum import Stratum
from tests.unit.tasks.ci_experiment.actions_api import (
    experiment_run_record,
    job_record,
    run_record,
)
from tests.unit.tasks.ci_experiment.cache_api import FakeCaches, cache_record
from tests.unit.tasks.ci_experiment.concurrent_reservations import (
    reserve_in_file_at,
)
from tests.unit.tasks.ci_experiment.jj_experiment import (
    a_top_up_also_named_on_git,
)
from tests.unit.tasks.ci_experiment.push_world import (
    DESIGN_AUTOMATION,
    FAST_RUNNER,
    FLAKE_OUTSIDE_THE_MEASURED_LANE,
    MAIN_TEXT,
    MARKER_STEP,
    NOW,
    PIPELINE_PATH,
    PROBE_STEP,
    PUBLISH,
    PUBLISH_POLICIES,
    REFUSED_CLICK,
    REQUESTS_PER_SPEED_READ,
    SLOW_RUNNER,
    RecordedProgress,
    RepetitionFailure,
    RunScript,
    World,
    candidate_pipeline,
    experiment_candidate_files,
    generated_workflow,
    repetition_job,
    runs_listed_for,
)
from tests.unit.tasks.ci_experiment.state_home import isolated_state_home
from tests.unit.tasks.shared.build_measurement.repositories import isolate
from tests.unit.tasks.shared.ci_timing.speed_class_doubles import (
    MACOS_ON_3,
    SOURCE,
    fast_and_slow_entry,
)

SLUG = "aa-check-cli"
AA_RECORD = ExperimentRecord(base="base", baseline="base", candidate="base")
FIRST_PUSH = ExperimentRequest(
    slug=SLUG,
    base="base",
    candidate="candidate",
    job="check-cli",
    oses=("ubuntu-latest",),
)


@pytest.fixture
def world():
    return World()


def _branch(arm: Arm, attempt: int = 1, slug: str = SLUG) -> ExperimentBranch:
    return ExperimentBranch(slug, arm, attempt)


def _workflow_of(world: World, branch: ExperimentBranch) -> Workflow:
    attempt = world.repository.remote[branch.name]
    return Workflow.load(
        world.repository.commits[attempt.commit].files[EXPERIMENT_WORKFLOW_PATH]
    )


def _refusal(request: ExperimentRequest, world: World) -> Exit:
    with pytest.raises(Exit) as refused:
        push_with(request, world.ports())
    return refused.value


def test_a_first_push_pushes_one_attempt_per_arm_together(world):
    report = push_with(FIRST_PUSH, world.ports())

    (push,) = world.repository.pushes
    assert [attempt.branch for attempt in push] == [
        _branch(Arm.BASELINE),
        _branch(Arm.CANDIDATE),
    ]
    for arm in Arm:
        workflow = _workflow_of(world, _branch(arm))
        assert list(workflow.jobs) == [GATE_JOB_ID, "check-cli"]
        plan = ExperimentRunPlan.of(workflow)
        assert plan.repetitions == RepetitionRange(1, 5)
        assert plan.max_parallel == 2
    assert "ci-experiment/aa-check-cli/baseline/1" in report
    assert "ci-experiment/aa-check-cli/candidate/1" in report
    assert world.request_count() == len(world.github.calls)


def test_a_first_push_admits_both_planned_runs_in_one_pre_check(world):
    world.github.runs.append(
        experiment_run_record(
            1,
            "in_progress",
            NOW,
            branch="ci-experiment/other/baseline/1",
        )
    )
    world.github.workflows[f"{1:040x}"] = generated_workflow(
        ExperimentBranch("other", Arm.BASELINE, 1), 1, 1
    )

    refusal = _refusal(FIRST_PUSH, world)

    assert refusal.code == 75
    assert "3 against a limit of 2 experiment runs in flight" in str(
        refusal.message
    )
    assert world.repository.pushes == []


def test_each_arm_measures_its_own_definition_of_the_job(world):
    push_with(FIRST_PUSH, world.ports())

    def steps(arm: Arm) -> list:
        workflow = _workflow_of(world, _branch(arm))
        return workflow.document["jobs"]["check-cli"]["steps"]

    assert MARKER_STEP in steps(Arm.CANDIDATE)
    assert MARKER_STEP not in steps(Arm.BASELINE)
    main_checkout = Workflow.load(MAIN_TEXT).document["jobs"]["check-cli"][
        "steps"
    ][0]["uses"]
    gate = _workflow_of(world, _branch(Arm.CANDIDATE)).document["jobs"][
        GATE_JOB_ID
    ]
    gate_checkout = next(step for step in gate["steps"] if "uses" in step)
    assert gate_checkout["uses"] == main_checkout


def test_an_experiment_workflow_in_an_arms_tree_is_refused(world):
    rogue = generated_workflow(_branch(Arm.CANDIDATE), 1, 5)
    world.repository.child(
        "rogue",
        "candidate",
        {".github/workflows/rogue.yml": rogue.replace("needs:", "x:")},
    )

    refusal = _refusal(
        ExperimentRequest(
            slug=SLUG,
            base="base",
            candidate="rogue",
            job="check-cli",
            oses=("ubuntu-latest",),
        ),
        world,
    )

    assert refusal.code == 1
    assert GuardRule.BYPASSES_THE_GATE in str(refusal.message)
    assert world.repository.pushes == []


def _job_setting(key: str, value) -> Callable[[dict, dict], None]:
    def breaks(_: dict, job: dict) -> None:
        job[key] = value

    return breaks


def _job_step(step: dict) -> Callable[[dict, dict], None]:
    return lambda _, job: job["steps"].append(step)


def _dispatchable(document: dict, _: dict) -> None:
    document["on"]["workflow_dispatch"] = None


def _ungated(_: dict, job: dict) -> None:
    del job["needs"]


BREAKING_EDITS: dict[GuardRule, Callable[[dict, dict], None]] = {
    GuardRule.RELEASES: _job_setting("permissions", {"contents": "write"}),
    GuardRule.DECLARES_AN_ENVIRONMENT: _job_setting("environment", "publish"),
    GuardRule.REFERENCES_A_SECRET: _job_setting(
        "env", {"TOKEN": "${{ secrets.OTHER }}"}
    ),
    GuardRule.CAN_WRITE_OTHER_CACHES: _job_setting(
        "permissions", {"contents": "read", "actions": "write"}
    ),
    GuardRule.GRANTS_UNNEEDED_WRITE: _job_setting(
        "permissions", {"contents": "read", "pages": "write"}
    ),
    GuardRule.SAVES_OUTSIDE_THE_PREFIX: _job_step(
        {
            "uses": "actions/cache/save@" + "0" * 40,
            "with": {"path": "x", "key": "outside"},
        }
    ),
    GuardRule.TRIGGERS_BEYOND_EXPERIMENT_PUSHES: _dispatchable,
    GuardRule.BYPASSES_THE_GATE: _ungated,
    GuardRule.RUNS_CODE_IT_CANNOT_SEE: _job_step(
        {"uses": "./.github/actions/build"}
    ),
}


def _breaking(rule: GuardRule) -> str:
    if rule is GuardRule.CANNOT_BE_READ:
        return "jobs: [unclosed\n"
    workflow = Workflow.load(generated_workflow(_branch(Arm.CANDIDATE), 1, 5))
    document = copy.deepcopy(workflow.document)
    BREAKING_EDITS[rule](document, document["jobs"]["check-cli"])
    return Workflow(document).dump()


@pytest.mark.parametrize("rule", list(GuardRule))
def test_every_guard_rule_refuses_the_push_with_exit_1(world, rule):
    world.repository.child(
        "breaking",
        "candidate",
        {".github/workflows/breaking.yml": _breaking(rule)},
    )

    refusal = _refusal(
        ExperimentRequest(
            slug=SLUG,
            base="base",
            candidate="breaking",
            job="check-cli",
            oses=("ubuntu-latest",),
        ),
        world,
    )

    assert refusal.code == 1
    assert rule in str(refusal.message)
    assert world.repository.pushes == []


def _sibling(world: World, run_id: int, status: str, workflow: str) -> None:
    world.github.runs.append(
        experiment_run_record(
            run_id,
            status,
            NOW - timedelta(minutes=10),
            branch=f"ci-experiment/other/baseline/{run_id}",
        )
    )
    world.github.workflows[f"{run_id:040x}"] = workflow


MACOS_PUSH = ExperimentRequest(
    slug=SLUG,
    base="base",
    candidate="base",
    job="test-unit",
    oses=("macos-latest",),
)


def _another_macos_experiment_at_peak(world: World) -> ExperimentRequest:
    world.github.runs.append(
        run_record(1, "completed", NOW - timedelta(minutes=5))
    )
    _sibling(
        world,
        2,
        "in_progress",
        generated_workflow(
            ExperimentBranch("other", Arm.BASELINE, 1),
            1,
            1,
            job="test-unit",
            oses=("macos-latest",),
            max_parallel=1,
        ),
    )
    return MACOS_PUSH


def _unreadable_sibling(world: World) -> ExperimentRequest:
    _sibling(world, 1, "in_progress", "unreadable")
    return FIRST_PUSH


def _a_day_of_runs(world: World) -> ExperimentRequest:
    for run_id in range(1, EXPERIMENT_RUNS_A_DAY):
        world.github.runs.append(
            experiment_run_record(
                run_id,
                "completed",
                NOW - timedelta(minutes=run_id),
                branch=f"ci-experiment/old/baseline/{run_id}",
            )
        )
    return FIRST_PUSH


def _one_run_in_flight(world: World) -> ExperimentRequest:
    _sibling(
        world,
        1,
        "in_progress",
        generated_workflow(ExperimentBranch("other", Arm.BASELINE, 1), 1, 1),
    )
    return FIRST_PUSH


def _real_job_queued(world: World) -> ExperimentRequest:
    world.github.runs.append(run_record(1, "in_progress", NOW))
    world.github.jobs[1] = [
        job_record("queued", ["ubuntu-latest"], NOW - timedelta(minutes=4))
    ]
    return FIRST_PUSH


def _real_macos_job(world: World) -> ExperimentRequest:
    world.github.runs.append(run_record(1, "in_progress", NOW))
    world.github.jobs[1] = [job_record("in_progress", ["macos-15"], NOW)]
    return FIRST_PUSH


def _busy_pipeline(world: World) -> ExperimentRequest:
    for run_id in range(1, 4):
        world.github.runs.append(run_record(run_id, "in_progress", NOW))
    return FIRST_PUSH


BREACHES = {
    BudgetLimit.MACOS_CONCURRENCY: _another_macos_experiment_at_peak,
    BudgetLimit.EXPERIMENT_CONCURRENCY: _unreadable_sibling,
    BudgetLimit.DAILY_RUNS: _a_day_of_runs,
    BudgetLimit.RUNS_IN_FLIGHT: _one_run_in_flight,
    BudgetLimit.REAL_JOB_QUEUED: _real_job_queued,
    BudgetLimit.REAL_MACOS_JOB: _real_macos_job,
    BudgetLimit.BUSY_PIPELINE: _busy_pipeline,
}


@pytest.mark.parametrize("limit", list(BudgetLimit))
def test_every_budget_limit_refuses_the_push_with_exit_75(world, limit):
    request = BREACHES[limit](world)

    refusal = _refusal(request, world)

    assert refusal.code == 75
    assert limit in str(refusal.message)
    assert world.repository.pushes == []


@pytest.fixture(scope="module")
def requests_a_first_push_makes(tmp_path_factory) -> int:
    with pytest.MonkeyPatch.context() as environment:
        isolated_state_home(environment, tmp_path_factory.mktemp("state-home"))
        rehearsal = World()
        push_with(FIRST_PUSH, rehearsal.ports())
        return rehearsal.request_count()


def test_a_push_shares_the_request_file_with_another_process(
    tmp_path, requests_a_first_push_makes
):
    path = tmp_path / RECORD_NAME
    world = World(ApiRequestFile(path))
    spawn = multiprocessing.get_context("spawn")
    barrier = spawn.Barrier(2)
    reservations = 200
    other = spawn.Process(
        target=reserve_in_file_at, args=(path, NOW, barrier, reservations)
    )
    other.start()
    try:
        barrier.wait(timeout=60)
        push_with(FIRST_PUSH, world.ports())
        other.join(timeout=60)
    finally:
        other.kill()
        other.join()

    assert other.exitcode == 0
    assert len(world.repository.pushes) == 1
    assert world.request_count() == (requests_a_first_push_makes + reservations)


def test_reaching_the_request_limit_exactly_pushes_and_leaves_runs_pending(
    world, requests_a_first_push_makes
):
    whole_push = requests_a_first_push_makes
    listing = 2
    world.record_requests_made(API_REQUEST_LIMIT - (whole_push - listing))

    report = push_with(FIRST_PUSH, world.ports())

    assert len(world.repository.pushes) == 1
    assert "pending" in report
    assert "leaves the hour at" in report
    assert _push_lock_is_free(world)


def test_one_request_past_the_limit_pushes_nothing(
    world, requests_a_first_push_makes
):
    whole_push = requests_a_first_push_makes
    listing = 2
    world.record_requests_made(API_REQUEST_LIMIT - (whole_push - listing) + 1)

    refusal = _refusal(FIRST_PUSH, world)

    assert refusal.code == 75
    assert "at most 1000 GitHub API requests" in str(refusal.message)
    assert world.repository.pushes == []


def _push_lock_is_free(world: World) -> bool:
    from tasks.ci_experiment.push_lock import held_push_lock

    def held_by_another() -> None:
        raise AssertionError("the push lock is held")

    with held_push_lock(world.repository.origin(), on_wait=held_by_another):
        pass
    return True


def test_a_push_origin_never_answers_releases_the_lock_and_says_so(world):
    world.repository.origin_hangs = True

    refusal = _refusal(FIRST_PUSH, world)

    assert refusal.code == 75
    assert "no answer within 300s" in str(refusal.message)
    assert _push_lock_is_free(world)


def test_runs_never_listed_are_refused_after_five_minutes(world):
    world.start_runs_on_push = False

    refusal = _refusal(FIRST_PUSH, world)

    assert refusal.code == 75
    assert "no run" in str(refusal.message)
    assert f"--slug {SLUG}" in str(refusal.message)
    assert world.time.now() - NOW >= timedelta(minutes=5)
    assert set(world.time.sleeps) == {30}
    assert len(world.repository.remote) == 2
    assert _push_lock_is_free(world)


def _seed_attempt(
    world: World,
    branch: ExperimentBranch,
    first: int,
    last: int,
    *,
    pushed_ago: timedelta = timedelta(hours=2),
    gate: str | None = "success",
    status: str = "completed",
    conclusion: str = "success",
    tree_from: str | None = None,
    repetition_jobs: Sequence[dict] = (),
    record: ExperimentRecord | None = None,
    **design,
) -> str:
    pipeline = (
        MAIN_TEXT
        if branch.arm is Arm.BASELINE or record == AA_RECORD
        else candidate_pipeline()
    )
    commit = world.seed(
        branch,
        generated_workflow(branch, first, last, pipeline=pipeline, **design),
        pushed_at=NOW - pushed_ago,
        tree_from=tree_from,
        record=record,
    )
    if gate is not None:
        world.github.start_run(
            branch.name,
            commit,
            status=status,
            conclusion=conclusion,
            created_at=NOW - pushed_ago,
            gate_conclusion=gate,
            gate_name=gate_job_name(branch),
            repetition_jobs=repetition_jobs,
        )
    return commit


def _completed_pair(world: World) -> None:
    for arm in Arm:
        _seed_attempt(world, _branch(arm), 1, 5)


def test_a_top_up_pushes_only_what_the_arm_lacks_after_its_rejected_attempt(
    world,
):
    _completed_pair(world)
    second = _seed_attempt(
        world,
        _branch(Arm.CANDIDATE, 2),
        6,
        10,
        conclusion="failure",
        gate="failure",
        tree_from=world.repository.remote[_branch(Arm.CANDIDATE).name].commit,
    )

    push_with(
        ExperimentRequest(slug=SLUG, arms=(Arm.CANDIDATE,), repetitions=7),
        world.ports(),
    )

    (push,) = world.repository.pushes
    (attempt,) = push
    assert attempt.branch == _branch(Arm.CANDIDATE, 3)
    assert attempt.tree_from == second
    assert ExperimentRunPlan.of(
        Workflow.load(attempt.workflow)
    ).repetitions == RepetitionRange(11, 12)


def test_a_top_up_conflicting_with_the_history_is_refused(world):
    _completed_pair(world)

    refusal = _refusal(
        ExperimentRequest(
            slug=SLUG, arms=(Arm.CANDIDATE,), repetitions=7, job="check-docs"
        ),
        world,
    )

    assert refusal.code == 1
    assert "job" in str(refusal.message)
    assert "check-cli" in str(refusal.message)
    assert world.repository.pushes == []


def test_re_running_a_completed_first_push_pushes_nothing(world):
    _completed_pair(world)

    report = push_with(FIRST_PUSH, world.ports())

    assert world.repository.pushes == []
    assert "target of 5" in report
    assert "baseline 5" in report
    assert "candidate 5" in report
    assert "--repetitions" in report


def _unprobed_pipeline() -> str:
    document = copy.deepcopy(Workflow.load(candidate_pipeline()).document)
    steps = document["jobs"]["check-cli"]["steps"]
    steps[:] = [step for step in steps if step.get("run") != PROBE_RUNNER_SPEED]
    return Workflow(document).dump()


def test_a_first_push_of_arms_that_do_not_probe_is_refused(world):
    world.repository.child(
        "unprobed", "candidate", {PIPELINE_PATH: _unprobed_pipeline()}
    )

    refusal = _refusal(_first_push(candidate="unprobed"), world)

    assert refusal.code == 1
    assert PROBE_RUNNER_SPEED in str(refusal.message)
    assert "workspace at its base" not in str(refusal.message)
    assert world.repository.pushes == []


def test_topping_up_a_slug_begun_before_the_probe_says_how_to_finish_it(
    world,
):
    world.repository.child(
        "unprobed", "candidate", {PIPELINE_PATH: _unprobed_pipeline()}
    )
    _seed_attempt(world, _branch(Arm.BASELINE), 1, 5)
    _seed_attempt(world, _branch(Arm.CANDIDATE), 1, 5, tree_from="unprobed")

    refusal = _refusal(
        ExperimentRequest(slug=SLUG, arms=(Arm.CANDIDATE,), repetitions=6),
        world,
    )

    message = str(refusal.message)
    assert refusal.code == 1
    assert PROBE_RUNNER_SPEED in message
    assert SLUG in message
    assert "workspace at its base" in message
    assert "new slug" in message
    assert world.repository.pushes == []


def test_an_experiment_with_identical_arms_is_accepted(world):
    push_with(_first_push(candidate="base"), world.ports())

    (push,) = world.repository.pushes
    baseline, candidate = push
    assert baseline.tree_from == candidate.tree_from == "base"
    assert baseline.record.baseline == candidate.record.candidate == "base"
    assert _job_steps(baseline) == _job_steps(candidate)


def _job_steps(attempt) -> list:
    return Workflow.load(attempt.workflow).document["jobs"]["check-cli"][
        "steps"
    ]


def test_a_moved_base_is_a_conflict_offering_both_ways_forward(world):
    _completed_pair(world)
    world.repository.child("new-main", "base")
    world.repository.names["main@origin"] = "new-main"

    refusal = _refusal(
        ExperimentRequest(
            slug=SLUG,
            base="main@origin",
            candidate="candidate",
            job="check-cli",
            oses=("ubuntu-latest",),
            repetitions=6,
        ),
        world,
    )

    message = str(refusal.message)
    assert refusal.code == 1
    assert "base" in message
    short_form = f"mise run ci-experiment:push -- --slug {SLUG} --repetitions 6"
    assert short_form in message
    assert "new slug" in message
    report = push_with(
        ExperimentRequest(slug=SLUG, repetitions=6), world.ports()
    )
    assert "ci-experiment/aa-check-cli/baseline/2" in report


def test_the_recorded_base_named_another_way_is_accepted(world):
    _completed_pair(world)
    world.repository.names["the-base"] = "base"

    push_with(
        ExperimentRequest(
            slug=SLUG,
            base="the-base",
            candidate="candidate",
            job="check-cli",
            oses=("ubuntu-latest",),
            repetitions=6,
        ),
        world.ports(),
    )

    assert len(world.repository.pushes) == 1


def test_an_interrupted_one_arm_top_up_resumes_with_its_arm(world):
    _completed_pair(world)
    world.start_runs_on_push = False

    refusal = _refusal(
        ExperimentRequest(slug=SLUG, arms=(Arm.CANDIDATE,), repetitions=7),
        world,
    )

    assert (
        f"mise run ci-experiment:push -- --slug {SLUG} --arm candidate "
        "--repetitions 7"
    ) in str(refusal.message)


def test_a_target_for_both_arms_tops_up_both_in_one_push(world):
    _completed_pair(world)

    push_with(ExperimentRequest(slug=SLUG, repetitions=7), world.ports())

    (push,) = world.repository.pushes
    assert [attempt.branch for attempt in push] == [
        _branch(Arm.BASELINE, 2),
        _branch(Arm.CANDIDATE, 2),
    ]


def test_completing_a_partial_pair_takes_the_candidate_from_the_record(world):
    _seed_attempt(world, _branch(Arm.BASELINE), 1, 5)

    push_with(FIRST_PUSH, world.ports())

    (push,) = world.repository.pushes
    (attempt,) = push
    assert attempt.branch == _branch(Arm.CANDIDATE)
    assert attempt.tree_from == "candidate"


def test_a_short_form_for_an_unknown_slug_names_what_a_first_push_needs(
    world,
):
    refusal = _refusal(ExperimentRequest(slug="typo", repetitions=7), world)

    assert refusal.code == 1
    message = str(refusal.message)
    assert "no attempts" in message
    for option in ("--base", "--candidate", "--job", "--os"):
        assert option in message


def _first_push(**changes) -> ExperimentRequest:
    fields = {
        "slug": SLUG,
        "base": "base",
        "candidate": "candidate",
        "job": "check-cli",
        "oses": ("ubuntu-latest",),
    } | changes
    return ExperimentRequest(**fields)


@pytest.mark.parametrize(
    ("arrange", "request_", "named"),
    [
        (
            lambda repository: repository.child("off-main", "base"),
            _first_push(base="off-main", candidate="off-main"),
            ["main@origin", "jj git fetch"],
        ),
        (
            lambda repository: repository.child("elsewhere", "old-main"),
            _first_push(candidate="elsewhere"),
            ["elsewhere", "does not descend"],
        ),
        (
            lambda repository: repository.child(
                "touches-gate",
                "candidate",
                {"tasks/ci_experiment/gate.py": "changed = True\n"},
            ),
            _first_push(candidate="touches-gate"),
            ["tasks/ci_experiment/gate.py", "main first"],
        ),
        (
            lambda repository: repository.child(
                "touches-pyproject",
                "candidate",
                {"pyproject.toml": "[project]\nchanged = true\n"},
            ),
            _first_push(candidate="touches-pyproject"),
            ["pyproject.toml"],
        ),
        (
            lambda repository: repository.child(
                "touches-lock", "candidate", {"uv.lock": "changed\n"}
            ),
            _first_push(candidate="touches-lock"),
            ["uv.lock"],
        ),
        (
            lambda repository: repository.commits["old-main"].files.pop(
                "tasks/ci_experiment/gate.py"
            ),
            _first_push(base="old-main", candidate="old-main"),
            ["tasks/ci_experiment/gate.py"],
        ),
        (
            lambda repository: repository.commits["old-main"].files.update(
                {"tasks/ci_experiment/budget.py": "changed = True\n"}
            ),
            _first_push(base="old-main", candidate="old-main"),
            ["budget", "new slug", "workspace"],
        ),
        (
            lambda repository: repository.commits["old-main"].files.update(
                {"tasks/ci_experiment/publishing.py": "changed = True\n"}
            ),
            _first_push(base="old-main", candidate="old-main"),
            ["the gate module publishing", "new slug"],
        ),
        (
            lambda repository: None,
            _first_push(job="release", oses=("macos-latest",)),
            ["release", "publish"],
        ),
    ],
)
def test_a_refused_push_names_its_cause_and_fix(
    world, arrange, request_, named
):
    arrange(world.repository)

    refusal = _refusal(request_, world)

    assert refusal.code == 1
    assert all(name in str(refusal.message) for name in named)
    assert world.repository.pushes == []


def test_a_timeout_for_a_job_that_sets_its_own_refuses_the_first_push(world):
    refusal = _refusal(
        _first_push(job="test-visual-regression", timeout_minutes=45), world
    )

    assert refusal.code == 1
    assert "timeout-minutes: 20" in str(refusal.message)
    assert world.repository.pushes == []


def test_a_top_up_of_a_job_with_its_own_timeout_is_admitted(world):
    push_with(_first_push(job="test-visual-regression"), world.ports())
    for run in world.github.runs:
        run.update(status="completed", conclusion="success")

    push_with(
        ExperimentRequest(slug=SLUG, arms=(Arm.CANDIDATE,), repetitions=6),
        world.ports(),
    )

    assert len(world.repository.pushes) == 2


def test_a_candidate_changing_only_mise_toml_is_admitted(world):
    world.repository.child(
        "touches-mise", "candidate", {"mise.toml": "[tools]\nchanged = 1\n"}
    )

    push_with(_first_push(candidate="touches-mise"), world.ports())

    assert len(world.repository.pushes) == 1


def test_a_base_differing_outside_the_gate_closure_is_accepted(world):
    for commit in ("base", "candidate"):
        world.repository.commits[commit].files[
            "tasks/ci_experiment/commands.py"
        ] = "different = True\n"

    push_with(FIRST_PUSH, world.ports())

    assert len(world.repository.pushes) == 1


def test_a_top_up_restored_from_a_changed_gate_is_refused(world):
    world.repository.child(
        "gate-changed",
        "candidate",
        {"tasks/ci_experiment/gate.py": "changed = True\n"},
    )
    _seed_attempt(world, _branch(Arm.BASELINE), 1, 5)
    _seed_attempt(world, _branch(Arm.CANDIDATE), 1, 5, tree_from="gate-changed")

    refusal = _refusal(
        ExperimentRequest(slug=SLUG, arms=(Arm.CANDIDATE,), repetitions=6),
        world,
    )

    assert refusal.code == 1
    assert "tasks/ci_experiment/gate.py" in str(refusal.message)


@pytest.mark.parametrize(
    ("environment", "policies"),
    [
        (
            {
                "deployment_branch_policy": {
                    "protected_branches": True,
                    "custom_branch_policies": False,
                }
            },
            {"total_count": 0, "branch_policies": []},
        ),
        (
            {"deployment_branch_policy": None},
            {"total_count": 0, "branch_policies": []},
        ),
        (
            None,
            {
                "total_count": 2,
                "branch_policies": [
                    {"name": "main", "type": "branch"},
                    {"name": "release/*", "type": "branch"},
                ],
            },
        ),
        (None, {"total_count": 1, "branch_policies": [{"name": "*"}]}),
        ("missing", None),
    ],
)
def test_a_loosened_publish_policy_refuses_the_push(
    world, environment, policies
):
    if environment == "missing":
        del world.github.answers[PUBLISH]
        del world.github.answers[PUBLISH_POLICIES]
    if isinstance(environment, dict):
        world.github.answers[PUBLISH] = {"name": "publish", **environment}
    if policies is not None:
        world.github.answers[PUBLISH_POLICIES] = policies

    refusal = _refusal(FIRST_PUSH, world)

    assert refusal.code == 1
    assert "publish" in str(refusal.message)
    assert world.repository.pushes == []


def test_a_missing_publish_environment_is_named_as_missing(world):
    del world.github.answers[PUBLISH]

    refusal = _refusal(FIRST_PUSH, world)

    assert refusal.code == 1
    assert "the environment does not exist" in str(refusal.message)


def test_a_failed_read_of_the_publish_policy_is_transient(world):
    world.github.server_errors.add(PUBLISH_POLICIES)

    refusal = _refusal(FIRST_PUSH, world)

    assert refusal.code == 75
    assert "deployment-branch-policies" in str(refusal.message)
    assert world.repository.pushes == []


def test_a_partial_push_names_the_pushed_arm_and_how_to_complete_the_pair(
    world,
):
    world.repository.rejecting = {Arm.CANDIDATE}

    refusal = _refusal(FIRST_PUSH, world)

    message = str(refusal.message)
    assert refusal.code == 75
    assert "ci-experiment/aa-check-cli/baseline/1" in message
    assert f"mise run ci-experiment:push -- --slug {SLUG}" in message


def _second_command(
    world: World, request: ExperimentRequest
) -> tuple[threading.Thread, dict, threading.Event]:
    waiting = threading.Event()
    progress = RecordedProgress()
    progress.on_report.append(
        lambda line: waiting.set() if "push lock" in line else None
    )
    result: dict = {}

    def run() -> None:
        try:
            result["report"] = push_with(request, world.ports(progress))
        except Exit as refusal:
            result["refusal"] = refusal

    result["progress"] = progress
    return threading.Thread(target=run), result, waiting


def _start_on_first_poll(
    world: World, thread: threading.Thread, waiting: threading.Event
) -> None:
    def start_once() -> None:
        if not thread.is_alive() and not thread.ident:
            thread.start()
            assert waiting.wait(timeout=60)

    world.time.on_sleep.append(start_once)


def test_a_second_command_waits_for_the_lock_and_sees_the_first_ones_pushes(
    world,
):
    world.default_script = RunScript()
    for arm in Arm:
        world.github.unlisted_polls[_branch(arm).name] = 2
    thread, result, waiting = _second_command(world, FIRST_PUSH)
    _start_on_first_poll(world, thread, waiting)

    push_with(FIRST_PUSH, world.ports())
    thread.join(timeout=60)

    assert "waiting for the push lock of atomicinnovation/accelerator" in (
        result["progress"].lines
    )
    assert "target of 5" in result["report"]
    assert len(world.repository.pushes) == 1


def test_a_second_commands_dry_run_counts_the_first_ones_runs(world):
    for arm in Arm:
        world.github.unlisted_polls[_branch(arm).name] = 2
    thread, result, waiting = _second_command(
        world, ExperimentRequest(slug=SLUG, repetitions=7, dry_run=True)
    )
    _start_on_first_poll(world, thread, waiting)

    push_with(FIRST_PUSH, world.ports())
    thread.join(timeout=60)

    assert (
        "4 against a limit of 2 experiment runs in flight (breached)"
        in result["report"]
    )
    assert len(world.repository.pushes) == 1


def test_an_aa_request_pushes_both_arms(world):
    push_with(_first_push(candidate="base"), world.ports())

    (push,) = world.repository.pushes
    assert [attempt.tree_from for attempt in push] == ["base", "base"]
    assert push[0].record == ExperimentRecord("base", "base", "base")


LANDING_STATES = [
    (timedelta(hours=2), {"status": "in_progress"}),
    (timedelta(minutes=2), None),
    (timedelta(minutes=6), None),
    (timedelta(hours=2), {"conclusion": "failure", "gate": "failure"}),
    (timedelta(hours=2), {"conclusion": "cancelled", "gate": "success"}),
    (timedelta(hours=2), {"conclusion": "startup_failure"}),
    (
        timedelta(hours=2),
        {"conclusion": "failure", "gate": "success", "repetition": "cancelled"},
    ),
]


def test_an_aa_experiments_landed_repetitions_follow_each_attempts_run(
    world,
):
    for attempt, (pushed_ago, run) in enumerate(LANDING_STATES, start=1):
        branch = _branch(Arm.CANDIDATE, attempt)
        commit = world.seed(
            branch,
            generated_workflow(branch, attempt, attempt),
            pushed_at=NOW - pushed_ago,
            tree_from="base",
            record=AA_RECORD,
        )
        if run is not None:
            world.github.start_run(
                branch.name,
                commit,
                status=run.get("status", "completed"),
                conclusion=run.get("conclusion", "success"),
                created_at=NOW - pushed_ago,
                gate_conclusion=run.get("gate"),
                gate_name=gate_job_name(branch),
                repetition_jobs=_repetitions(
                    branch, dict.fromkeys([attempt], run["repetition"])
                )
                if "repetition" in run
                else (),
            )

    outcome = push_experiment(
        ExperimentRequest(
            slug=SLUG, arms=(Arm.CANDIDATE,), repetitions=7, dry_run=True
        ),
        world.ports(),
    )

    assert isinstance(outcome, WouldPush)
    (attempt,) = outcome.attempts
    assert attempt.branch == _branch(Arm.CANDIDATE, 8)
    assert ExperimentRunPlan.of(
        Workflow.load(attempt.workflow)
    ).repetitions == RepetitionRange(8, 12)


def test_a_top_up_also_named_on_git_is_counted_once_in_planning(
    tmp_path, monkeypatch, experiment_templates
):
    isolate(monkeypatch, tmp_path)
    topped_up = a_top_up_also_named_on_git(tmp_path, experiment_templates)

    outcome = push_experiment(
        ExperimentRequest(
            slug=topped_up.slug,
            arms=(Arm.CANDIDATE,),
            repetitions=7,
            dry_run=True,
        ),
        topped_up.ports(),
    )

    assert topped_up.top_up_bookmarks() == (
        topped_up.top_up_named_on_origin_and_git()
    )
    assert isinstance(outcome, WouldPush)
    (attempt,) = outcome.attempts
    assert attempt.branch == topped_up.branch(3)
    assert plan_of(attempt).repetitions == RepetitionRange(7, 7)


def test_a_dry_run_pushes_nothing_and_reports_attempts_and_headroom(world):
    report = push_with(
        ExperimentRequest(
            slug=SLUG,
            base="base",
            candidate="candidate",
            job="check-cli",
            oses=("ubuntu-latest",),
            dry_run=True,
        ),
        world.ports(),
    )

    assert world.repository.pushes == []
    assert "ci-experiment/aa-check-cli/baseline/1 reps 1-5" in report
    assert "ci-experiment/aa-check-cli/candidate/1 reps 1-5" in report
    assert "macOS job-hours" not in report
    for limit in BudgetLimit:
        assert limit in report


def test_push_experiment_names_its_outcome(world):
    world.default_script = RunScript()
    assert isinstance(push_experiment(FIRST_PUSH, world.ports()), PushedPaired)
    assert isinstance(push_experiment(FIRST_PUSH, world.ports()), NothingToPush)
    assert isinstance(
        push_experiment(
            ExperimentRequest(slug=SLUG, repetitions=6, dry_run=True),
            world.ports(),
        ),
        WouldPush,
    )


ALTERNATING_SLUG = "aa-test-unit"
MACOS_DESIGN = {
    "job": "test-unit",
    "oses": ("macos-latest",),
    "max_parallel": 1,
    "timeout_minutes": 15,
}


def _macos_request(**changes) -> ExperimentRequest:
    fields = {
        "slug": ALTERNATING_SLUG,
        "base": "base",
        "candidate": "candidate",
        "job": "test-unit",
        "oses": ("macos-latest",),
        "timeout_minutes": 15,
    } | changes
    return ExperimentRequest(**fields)


def _attempt(arm: Arm, attempt: int) -> ExperimentBranch:
    return _branch(arm, attempt, slug=ALTERNATING_SLUG)


def _at_peak(world: World) -> None:
    world.github.runs.append(run_record(1, "in_progress", NOW))


def _pushed(world: World) -> list[tuple[str, RepetitionRange]]:
    return [
        (attempt.branch.name, plan_of(attempt).repetitions)
        for push in world.repository.pushes
        for attempt in push
    ]


def _single_repetitions(*attempts: tuple[Arm, int, int]) -> list:
    return [
        (_attempt(arm, attempt).name, RepetitionRange(rep, rep))
        for arm, attempt, rep in attempts
    ]


def _statuses_at_each_push(world: World) -> list[list[str]]:
    statuses: list[list[str]] = []
    world.repository.on_push.insert(
        0,
        lambda attempt, commit: statuses.append(
            [str(run["status"]) for run in world.github.runs if run["id"] > 1]
        ),
    )
    return statuses


def _gate_annotation(reason: GateReason) -> dict:
    return {
        "annotation_level": "failure",
        "title": reason.title,
        "message": f"{reason.text}: as observed",
    }


def test_a_macos_experiment_at_peak_alternates_single_repetitions(world):
    _at_peak(world)
    world.default_script = RunScript()
    statuses = _statuses_at_each_push(world)
    progress = RecordedProgress()

    report = push_with(_macos_request(), world.ports(progress))

    assert _pushed(world) == _single_repetitions(
        *[(arm, rep, rep) for rep in range(1, 6) for arm in Arm]
    )
    assert all(len(push) == 1 for push in world.repository.pushes)
    assert all(
        status == "completed" for listed in statuses for status in listed
    )
    assert world.time.sleeps == [30] * 30
    assert any("alternating" in line for line in progress.lines)
    for name, _ in _pushed(world):
        assert any(name in line for line in progress.lines)
    assert "every runner (uncalibrated) baseline 5, candidate 5" in report


def test_off_peak_a_macos_pair_runs_side_by_side_one_repetition_at_a_time(
    world,
):
    world.default_script = RunScript()
    progress = RecordedProgress()

    report = push_with(_macos_request(), world.ports(progress))

    assert _pushed(world) == _single_repetitions(
        *[(arm, rep, rep) for rep in range(1, 6) for arm in Arm]
    )
    assert all(len(push) == 2 for push in world.repository.pushes)
    for push in world.repository.pushes:
        assert all(plan_of(attempt).max_parallel == 1 for attempt in push)
    assert any(
        "paired single-repetition attempts" in line for line in progress.lines
    )
    assert "every runner (uncalibrated) baseline 5, candidate 5" in report


def test_off_peak_a_long_macos_pair_is_never_one_multi_repetition_attempt(
    world,
):
    world.default_script = RunScript()

    push_with(_macos_request(timeout_minutes=None), world.ports())

    assert len(world.repository.pushes) == 5
    for push in world.repository.pushes:
        assert [
            len(plan_of(attempt).repetitions.repetitions) for attempt in (push)
        ] == [1, 1]


def test_macos_hours_used_earlier_today_do_not_hold_back_a_macos_push(world):
    earlier = NOW - timedelta(hours=6)
    world.github.runs.append(
        experiment_run_record(
            1,
            "completed",
            earlier,
            updated_at=NOW - timedelta(hours=1),
            branch="ci-experiment/old/baseline/1",
        )
    )
    world.github.jobs[1] = [
        job_record(
            "completed",
            ["macos-latest"],
            earlier + timedelta(hours=hour),
            job_id=hour + 1,
        )
        for hour in range(5)
    ]
    world.default_script = RunScript()

    push_with(_macos_request(), world.ports())

    assert _pushed(world) == _single_repetitions(
        *[(arm, rep, rep) for rep in range(1, 6) for arm in Arm]
    )
    assert all(len(push) == 2 for push in world.repository.pushes)


def test_the_gate_is_consulted_again_before_each_next_macos_attempt(world):
    world.default_script = RunScript()

    def a_real_macos_job_arrives(attempt: AttemptCommit, commit: str) -> None:
        if attempt.branch == _attempt(Arm.CANDIDATE, 1):
            world.github.runs.append(run_record(1, "in_progress", NOW))
            world.github.jobs[1] = [
                job_record("in_progress", ["macos-15"], NOW)
            ]

    world.repository.on_push.append(a_real_macos_job_arrives)

    refusal = _refusal(_macos_request(), world)

    assert refusal.code == 75
    assert BudgetLimit.REAL_MACOS_JOB in str(refusal.message)
    assert _pushed(world) == _single_repetitions(
        (Arm.BASELINE, 1, 1), (Arm.CANDIDATE, 1, 1)
    )


def test_a_request_on_macos_and_ubuntu_is_scheduled_by_the_macos_rule(world):
    _at_peak(world)
    world.default_script = RunScript()

    push_with(
        _macos_request(oses=("macos-latest", "ubuntu-latest"), repetitions=1),
        world.ports(),
    )

    assert _pushed(world) == _single_repetitions(
        (Arm.BASELINE, 1, 1), (Arm.CANDIDATE, 1, 1)
    )
    for push in world.repository.pushes:
        assert set(plan_of(push[0]).os_counts) == {
            "macos-latest",
            "ubuntu-latest",
        }


def test_a_run_absent_for_one_poll_after_its_push_is_waited_for(world):
    _at_peak(world)
    world.default_script = RunScript()
    world.github.unlisted_polls[_attempt(Arm.BASELINE, 1).name] = 1

    push_with(_macos_request(repetitions=1), world.ports())

    assert len(world.repository.pushes) == 2


def test_an_alternating_attempt_whose_run_never_appears_is_not_found(world):
    _at_peak(world)
    world.default_script = RunScript()
    world.github.unlisted_polls[_attempt(Arm.CANDIDATE, 1).name] = 10_000

    refusal = _refusal(_macos_request(), world)

    assert refusal.code == 75
    assert "no run" in str(refusal.message)
    assert len(world.repository.pushes) == 2
    assert _attempt(Arm.BASELINE, 1).name in world.repository.remote


def test_an_alternating_attempt_whose_run_overruns_is_overdue(world):
    _at_peak(world)
    world.default_script = RunScript()
    world.run_scripts[_attempt(Arm.CANDIDATE, 1).name] = RunScript(
        polls_in_progress=10_000
    )

    refusal = _refusal(_macos_request(), world)

    message = str(refusal.message)
    assert refusal.code == 75
    assert "run 1002" in message
    assert "cancel" in message
    assert f"--slug {ALTERNATING_SLUG}" in message
    assert len(world.repository.pushes) == 2
    assert _attempt(Arm.BASELINE, 1).name in world.repository.remote


@pytest.mark.parametrize(
    ("reason", "code"),
    [
        (GateReason(GuardRule.RELEASES), 1),
        (GateReason(BudgetLimit.DAILY_RUNS), 75),
        (GateReason(GateFault.COULD_NOT_READ_GITHUB), 75),
        (None, 75),
    ],
)
def test_a_rejected_alternating_attempt_stops_the_command(world, reason, code):
    _at_peak(world)
    world.default_script = RunScript()
    world.run_scripts[_attempt(Arm.CANDIDATE, 1).name] = RunScript(
        conclusion="failure",
        gate="failure",
        annotations=[] if reason is None else [_gate_annotation(reason)],
    )

    refusal = _refusal(_macos_request(), world)

    message = str(refusal.message)
    assert refusal.code == code
    assert (reason or GateReason(GateFault.NO_VERDICT)).title in message
    assert "baseline 1" in message
    assert "candidate 0" in message
    assert f"--slug {ALTERNATING_SLUG}" in message
    assert len(world.repository.pushes) == 2


def _calibrated_macos(stratum: Stratum) -> RunnerSpeedClassification:
    if stratum != MACOS_ON_3:
        return UncalibratedClassification()
    entry = dataclasses.replace(
        fast_and_slow_entry(), stratum=MACOS_ON_3, runner_label="macos-latest"
    )
    return CalibratedClassification(entry, SOURCE)


def test_re_running_after_a_rejection_alternates_by_the_larger_push(world):
    _at_peak(world)
    world.default_script = RunScript()
    world.classification = _calibrated_macos
    for arm, attempts in ((Arm.BASELINE, 3), (Arm.CANDIDATE, 2)):
        for attempt in range(1, attempts + 1):
            _seed_attempt(
                world, _attempt(arm, attempt), attempt, attempt, **MACOS_DESIGN
            )
    world.repetition_records.figures[Arm.BASELINE, 3] = SLOW_RUNNER
    _seed_attempt(
        world,
        _attempt(Arm.CANDIDATE, 3),
        3,
        3,
        conclusion="failure",
        gate="failure",
        **MACOS_DESIGN,
    )

    push_with(
        ExperimentRequest(slug=ALTERNATING_SLUG, repetitions=5), world.ports()
    )

    assert _pushed(world) == _single_repetitions(
        (Arm.BASELINE, 4, 4),
        (Arm.CANDIDATE, 4, 4),
        (Arm.BASELINE, 5, 5),
        (Arm.CANDIDATE, 5, 5),
        (Arm.BASELINE, 6, 6),
        (Arm.CANDIDATE, 6, 6),
    )


def test_polling_counts_every_request_until_the_hours_limit(world):
    _at_peak(world)
    world.run_scripts[_attempt(Arm.BASELINE, 1).name] = RunScript(
        polls_in_progress=10_000
    )
    world.record_requests_made(API_REQUEST_LIMIT - 20)

    refusal = _refusal(_macos_request(), world)

    assert refusal.code == 75
    assert "at most 1000 GitHub API requests" in str(refusal.message)
    assert len(world.repository.pushes) == 1
    assert world.time.sleeps
    assert len(world.github.calls) == 20
    assert world.request_count() == API_REQUEST_LIMIT


def test_a_cancelled_run_stops_the_command(world):
    _at_peak(world)
    world.default_script = RunScript()
    world.run_scripts[_attempt(Arm.CANDIDATE, 1).name] = RunScript(
        conclusion="cancelled"
    )

    refusal = _refusal(_macos_request(), world)

    assert refusal.code == 1
    assert "cancelled" in str(refusal.message)
    assert len(world.repository.pushes) == 2


def test_a_run_that_failed_to_start_stops_the_command(world):
    _at_peak(world)
    world.default_script = RunScript()
    world.run_scripts[_attempt(Arm.CANDIDATE, 1).name] = RunScript(
        conclusion="startup_failure"
    )

    refusal = _refusal(_macos_request(), world)

    assert refusal.code == 1
    assert "failed to start" in str(refusal.message)
    assert len(world.repository.pushes) == 2


def _seed_in_flight(
    world: World,
    branch: ExperimentBranch,
    first: int,
    last: int,
    script: RunScript,
    *,
    pushed_ago: timedelta = timedelta(minutes=2),
    repetition_jobs: Sequence[dict] = (),
    record: ExperimentRecord | None = None,
) -> None:
    pipeline = MAIN_TEXT if branch.arm is Arm.BASELINE else candidate_pipeline()
    commit = world.seed(
        branch,
        generated_workflow(
            branch, first, last, pipeline=pipeline, **MACOS_DESIGN
        ),
        pushed_at=NOW - pushed_ago,
        record=record,
    )
    run_id = world.github.start_run(
        branch.name,
        commit,
        status="in_progress",
        created_at=NOW - pushed_ago,
        repetition_jobs=repetition_jobs,
    )
    world.github.scripts[run_id] = script


def test_resuming_behind_an_attempt_in_flight_waits_for_its_run_first(world):
    _seed_in_flight(world, _attempt(Arm.BASELINE, 1), 1, 1, RunScript())
    world.default_script = RunScript()
    statuses = _statuses_at_each_push(world)

    push_experiment(_macos_request(repetitions=2), world.ports())

    assert _pushed(world) == [
        (_attempt(Arm.BASELINE, 2).name, RepetitionRange(2, 2)),
        (_attempt(Arm.CANDIDATE, 1).name, RepetitionRange(1, 1)),
        (_attempt(Arm.CANDIDATE, 2).name, RepetitionRange(2, 2)),
    ]
    assert statuses[0] == ["completed"]
    assert world.time.sleeps[:3] == [30, 30, 30]


def test_a_dry_run_behind_an_attempt_in_flight_names_it_without_waiting(
    world,
):
    _seed_in_flight(world, _attempt(Arm.BASELINE, 1), 1, 1, RunScript())

    report = push_with(
        _macos_request(repetitions=2, dry_run=True), world.ports()
    )

    assert f"would wait for {_attempt(Arm.BASELINE, 1).name}" in report
    assert world.repository.pushes == []
    assert world.time.sleeps == []


def test_resuming_behind_a_paired_attempt_allows_for_its_whole_matrix(world):
    for arm in Arm:
        _seed_in_flight(
            world,
            _attempt(arm, 1),
            1,
            5,
            RunScript(polls_in_progress=150),
            pushed_ago=timedelta(minutes=1),
        )

    report = push_with(_macos_request(), world.ports())

    assert world.repository.pushes == []
    assert world.time.now() - NOW > timedelta(minutes=10 + 15 + 30)
    assert "target of 5" in report


def test_an_awaited_run_rejected_by_its_gate_stops_the_command(world):
    _seed_in_flight(
        world,
        _attempt(Arm.BASELINE, 1),
        1,
        1,
        RunScript(
            conclusion="failure",
            gate="failure",
            annotations=[_gate_annotation(GateReason(GuardRule.RELEASES))],
        ),
    )

    refusal = _refusal(_macos_request(repetitions=2), world)

    assert refusal.code == 1
    assert GuardRule.RELEASES.name in str(refusal.message)
    assert world.repository.pushes == []


def _one_arm_top_up(world: World) -> ExperimentRequest:
    _completed_pair(world)
    return ExperimentRequest(slug=SLUG, arms=(Arm.CANDIDATE,), repetitions=7)


def _partial_pair(world: World) -> ExperimentRequest:
    _seed_attempt(world, _branch(Arm.BASELINE), 1, 5)
    return FIRST_PUSH


@pytest.mark.parametrize("arrange", [_one_arm_top_up, _partial_pair])
def test_a_paired_push_returns_once_its_runs_are_listed(world, arrange):
    world.default_script = RunScript()
    request = arrange(world)

    outcome = push_experiment(request, world.ports())

    assert isinstance(outcome, PushedPaired)
    assert world.time.sleeps == []


def test_the_push_lock_is_free_while_a_run_is_awaited(world):
    _at_peak(world)
    world.default_script = RunScript()
    world.time.on_sleep.append(lambda: _push_lock_is_free(world))

    push_with(_macos_request(repetitions=1), world.ports())

    assert world.time.sleeps


def test_a_breach_before_a_later_attempt_stops_with_earlier_ones_pushed(
    world,
):
    _at_peak(world)
    world.default_script = RunScript()

    def real_macos_job_arrives(attempt, commit) -> None:
        if 2 not in world.github.jobs:
            world.github.runs.append(run_record(2, "in_progress", NOW))
            world.github.jobs[2] = [
                job_record("in_progress", ["macos-15"], NOW)
            ]

    world.repository.on_push.append(real_macos_job_arrives)

    refusal = _refusal(_macos_request(), world)

    assert refusal.code == 75
    assert BudgetLimit.REAL_MACOS_JOB in str(refusal.message)
    assert len(world.repository.pushes) == 1
    assert _attempt(Arm.BASELINE, 1).name in world.repository.remote


def _limit_reached_on_push(world: World) -> None:
    world.repository.on_push.append(
        lambda attempt, commit: world.record_requests_made(
            API_REQUEST_LIMIT - world.request_count()
        )
    )


def test_a_listing_stopped_by_the_limit_with_attempts_left_exits_75(world):
    _at_peak(world)
    _limit_reached_on_push(world)

    refusal = _refusal(_macos_request(), world)

    message = str(refusal.message)
    assert refusal.code == 75
    assert "at most 1000 GitHub API requests" in message
    assert "leaves the hour at" in message
    assert len(world.repository.pushes) == 1
    assert _push_lock_is_free(world)


def test_a_listing_stopped_by_the_limit_after_the_last_attempt_exits_0(
    world,
):
    _at_peak(world)
    _limit_reached_on_push(world)

    report = push_with(
        _macos_request(arms=(Arm.BASELINE,), repetitions=1), world.ports()
    )

    assert "pending" in report
    assert len(world.repository.pushes) == 1


def test_a_window_opening_off_peak_runs_the_arms_side_by_side(world):
    world.github.runs.append(
        run_record(1, "completed", NOW - timedelta(minutes=29))
    )
    world.default_script = RunScript()

    push_experiment(_macos_request(repetitions=2), world.ports())

    assert _pushed(world) == [
        (_attempt(Arm.BASELINE, 1).name, RepetitionRange(1, 1)),
        (_attempt(Arm.BASELINE, 2).name, RepetitionRange(2, 2)),
        (_attempt(Arm.CANDIDATE, 1).name, RepetitionRange(1, 1)),
        (_attempt(Arm.CANDIDATE, 2).name, RepetitionRange(2, 2)),
    ]
    assert [len(push) for push in world.repository.pushes] == [1, 2, 1]


def test_a_state_with_no_room_for_a_pair_pushes_single_attempts(world):
    _sibling(
        world,
        2,
        "in_progress",
        generated_workflow(
            ExperimentBranch("other", Arm.BASELINE, 1),
            1,
            1,
            **MACOS_DESIGN,
        ),
    )
    world.default_script = RunScript()

    push_with(_macos_request(repetitions=1), world.ports())

    assert _pushed(world) == _single_repetitions(
        (Arm.BASELINE, 1, 1), (Arm.CANDIDATE, 1, 1)
    )


GB = 10**9
SAVING_PUSH = dataclasses.replace(FIRST_PUSH, save_caches=True)


def _over_the_quota(world: World) -> FakeCaches:
    world.github.caches.caches = [
        cache_record(
            cache_id,
            f"ci-experiment-old-{cache_id}-baseline-v0-rust",
            8 * GB,
            last_accessed_at=NOW - timedelta(hours=cache_id),
            created_at=NOW - timedelta(days=1),
        )
        for cache_id in range(1, 5)
    ]
    return world.github.caches


def _cache_calls(world: World) -> list[int]:
    return [
        index
        for index, call in enumerate(world.github.calls)
        if "/actions/cache" in call[1]
    ]


def _deletions(world: World) -> list[list[str]]:
    return [call for call in world.github.calls if "DELETE" in call]


def test_a_saving_push_trims_the_prefix_after_admission_and_before_pushing(
    world,
):
    caches = _over_the_quota(world)
    at_push: list[tuple[int, int]] = []
    world.repository.on_push.insert(
        0,
        lambda attempt, commit: at_push.append(
            (caches.total, len(world.github.calls))
        ),
    )

    push_with(SAVING_PUSH, world.ports())

    assert caches.deletions == [4, 3]
    (total, calls_before_push), _ = at_push
    assert total == 16 * GB
    before_push = world.github.calls[:calls_before_push]
    admission = [
        index
        for index, call in enumerate(before_push)
        if "/actions/runs?" in call[1] or PUBLISH in call[1]
    ]
    assert max(admission) < min(_cache_calls(world))
    assert max(_cache_calls(world)) < calls_before_push
    assert world.request_count() == len(world.github.calls)


def test_a_saving_push_saves_every_arm_under_its_own_prefix(world):
    push_with(SAVING_PUSH, world.ports())

    for arm in Arm:
        workflow = _workflow_of(world, _branch(arm))
        assert cache_policy_of(workflow) is CachePolicy.SAVE_UNDER_PREFIX
        assert f"ci-experiment-{SLUG}-{arm}-" in workflow.dump()
        assert ExperimentRunPlan.of(workflow).max_parallel == 1


def test_a_saving_push_refused_by_the_budget_deletes_nothing(world):
    _over_the_quota(world)
    _one_run_in_flight(world)

    refusal = _refusal(SAVING_PUSH, world)

    assert refusal.code == 75
    assert _deletions(world) == []
    assert world.repository.pushes == []


def test_a_saving_dry_run_reports_what_it_would_trim_and_deletes_nothing(
    world,
):
    caches = _over_the_quota(world)

    report = push_with(
        dataclasses.replace(SAVING_PUSH, dry_run=True), world.ports()
    )

    assert _deletions(world) == []
    assert caches.total == 32 * GB
    assert "would delete ci-experiment-old-4-baseline-v0-rust" in report
    assert "would delete ci-experiment-old-3-baseline-v0-rust" in report
    assert world.repository.pushes == []


def test_a_saving_push_waits_while_the_repository_lacks_room_for_the_quota(
    world,
):
    _over_the_quota(world)
    world.github.caches.repository_bytes = 230 * GB + 1

    refusal = _refusal(SAVING_PUSH, world)

    message = str(refusal.message)
    assert refusal.code == 75
    assert f"{230 * GB + 1} bytes" in message
    assert f"{250 * GB}-byte limit" in message
    assert f"{20 * GB} bytes of headroom" in message
    assert "evict" in message
    assert "PP-1017" in message
    assert "restore-only" in message
    assert f"--slug {SLUG}" in message
    assert _deletions(world) == []
    assert world.repository.pushes == []


@pytest.mark.parametrize(
    "used", [230 * GB - 1, 230 * GB], ids=["just under", "at"]
)
def test_a_saving_push_whose_quota_fits_the_limit_is_admitted(world, used):
    world.github.caches.repository_bytes = used

    push_with(SAVING_PUSH, world.ports())

    assert len(world.repository.pushes) == 1


@pytest.mark.parametrize(
    ("used", "verdict"),
    [
        (230 * GB, "a saving push would be admitted"),
        (230 * GB + 1, "a saving push would be refused"),
    ],
    ids=["at", "just over"],
)
def test_a_saving_dry_run_reports_whether_it_would_be_admitted(
    world, used, verdict
):
    world.github.caches.repository_bytes = used

    report = push_with(
        dataclasses.replace(SAVING_PUSH, dry_run=True), world.ports()
    )

    (usage,) = [
        line for line in report.splitlines() if "Actions caches" in line
    ]
    assert f"{used} bytes" in usage
    assert f"{250 * GB}-byte limit" in usage
    assert f"{20 * GB} bytes of headroom" in usage
    assert usage.endswith(verdict)
    assert world.repository.pushes == []


def test_a_restore_only_push_makes_no_quota_request(world):
    _over_the_quota(world)
    world.github.caches.repository_bytes = 250 * GB + 1

    push_with(FIRST_PUSH, world.ports())
    push_with(dataclasses.replace(FIRST_PUSH, dry_run=True), world.ports())

    assert _cache_calls(world) == []


def test_a_top_up_of_a_saving_experiment_keeps_saving(world):
    push_with(SAVING_PUSH, world.ports())
    for run in world.github.runs:
        run.update(status="completed", conclusion="success")
    _over_the_quota(world)

    push_with(
        ExperimentRequest(slug=SLUG, arms=(Arm.CANDIDATE,), repetitions=6),
        world.ports(),
    )

    workflow = _workflow_of(world, _branch(Arm.CANDIDATE, 2))
    assert cache_policy_of(workflow) is CachePolicy.SAVE_UNDER_PREFIX
    assert world.github.caches.deletions == [4, 3]


def test_saving_in_a_restore_only_experiment_is_a_conflict(world):
    _completed_pair(world)

    refusal = _refusal(
        ExperimentRequest(
            slug=SLUG, arms=(Arm.CANDIDATE,), repetitions=6, save_caches=True
        ),
        world,
    )

    assert refusal.code == 1
    assert "cache policy" in str(refusal.message)
    assert CachePolicy.RESTORE_ONLY in str(refusal.message)
    assert world.repository.pushes == []


def _repetitions(
    branch: ExperimentBranch,
    conclusions: dict[int, str],
    *,
    os: str = "ubuntu-latest",
    **extra,
) -> list[dict]:
    jobs = [
        repetition_job(
            branch,
            os,
            repetition,
            job_id=repetition * 10 + len(os),
            conclusion=conclusion,
        )
        for repetition, conclusion in conclusions.items()
    ]
    return [job | extra for job in jobs]


def _a_failed_repetition_3(world: World, conclusion: str) -> int:
    _seed_attempt(
        world,
        _branch(Arm.CANDIDATE, 1),
        1,
        2,
        repetition_jobs=_repetitions(
            _branch(Arm.CANDIDATE, 1), {1: "success", 2: "success"}
        ),
    )
    _seed_attempt(
        world,
        _branch(Arm.CANDIDATE, 2),
        3,
        4,
        conclusion="failure",
        repetition_jobs=_repetitions(
            _branch(Arm.CANDIDATE, 2), {3: conclusion, 4: "success"}
        ),
    )
    return runs_listed_for(world.github)[_branch(Arm.CANDIDATE, 2).name]


@pytest.mark.parametrize("dry_run", [False, True], ids=["push", "dry run"])
@pytest.mark.parametrize("conclusion", ["failure", "timed_out"])
def test_a_failed_repetition_in_the_history_refuses_the_push(
    world, conclusion, dry_run
):
    run_id = _a_failed_repetition_3(world, conclusion)

    refusal = _refusal(
        ExperimentRequest(slug=SLUG, repetitions=5, dry_run=dry_run), world
    )

    assert refusal.code == 1
    assert world.repository.pushes == []
    message = str(refusal.message)
    assert "ci-experiment/aa-check-cli/candidate/2" in message
    assert str(run_id) in message
    assert "repetition 3" in message
    assert "aa-check-cli / candidate / ubuntu-latest / rep 3" in message


def test_the_failed_repetition_refusal_shows_how_to_start_a_new_slug(world):
    _a_failed_repetition_3(world, "failure")

    refusal = _refusal(ExperimentRequest(slug=SLUG, repetitions=5), world)

    start_again = str(refusal.message).splitlines()[-1]
    assert start_again == (
        "fix the task, then start a new slug: mise run ci-experiment:push -- "
        "--slug <new-slug> --base base --candidate <fixed-candidate> "
        "--job check-cli --os ubuntu-latest --timeout-minutes 60 "
        "--repetitions 5"
    )


def _with_check_cli_timeout(pipeline: str, minutes: int) -> str:
    document = copy.deepcopy(Workflow.load(pipeline).document)
    document["jobs"]["check-cli"]["timeout-minutes"] = minutes
    return Workflow(document).dump()


def test_a_new_slug_leaves_out_a_timeout_the_job_sets_itself(world):
    for revision in ("base", "candidate"):
        files = world.repository.commits[revision].files
        files[PIPELINE_PATH] = _with_check_cli_timeout(files[PIPELINE_PATH], 20)
    branch = _branch(Arm.CANDIDATE, 1)
    _seed_attempt(
        world,
        branch,
        1,
        2,
        conclusion="failure",
        timeout_minutes=20,
        repetition_jobs=_repetitions(branch, {1: "failure", 2: "success"}),
    )

    refusal = _refusal(ExperimentRequest(slug=SLUG, repetitions=5), world)

    start_again = str(refusal.message).splitlines()[-1]
    assert "--candidate <fixed-candidate>" in start_again
    assert "--timeout-minutes" not in start_again


def test_a_cancelled_run_with_a_failed_repetition_refuses_the_push(world):
    branch = _branch(Arm.BASELINE, 1)
    _seed_attempt(
        world,
        branch,
        1,
        2,
        conclusion="cancelled",
        repetition_jobs=_repetitions(branch, {1: "cancelled", 2: "failure"}),
    )

    refusal = _refusal(ExperimentRequest(slug=SLUG, repetitions=5), world)

    assert refusal.code == 1
    message = str(refusal.message)
    assert branch.name in message
    assert "repetition 2" in message
    assert "aa-check-cli / baseline / ubuntu-latest / rep 2" in message
    assert world.repository.pushes == []


def test_a_waited_on_cancelled_run_names_its_failed_repetition(world):
    _at_peak(world)
    world.default_script = RunScript()
    world.run_scripts[_attempt(Arm.CANDIDATE, 1).name] = RunScript(
        conclusion="cancelled", repetitions={1: "failure"}
    )

    refusal = _refusal(_macos_request(), world)

    assert refusal.code == 1
    message = str(refusal.message)
    assert "repetition 1" in message
    assert "aa-test-unit / candidate / macos-latest / rep 1" in message


def test_a_failed_baseline_repetition_refuses_a_push_for_the_candidate(world):
    baseline = _branch(Arm.BASELINE, 1)
    _seed_attempt(
        world,
        baseline,
        1,
        5,
        conclusion="failure",
        repetition_jobs=_repetitions(
            baseline, {1: "failure"} | dict.fromkeys(range(2, 6), "success")
        ),
    )
    _seed_attempt(world, _branch(Arm.CANDIDATE, 1), 1, 2)

    refusal = _refusal(ExperimentRequest(slug=SLUG, repetitions=5), world)

    assert refusal.code == 1
    message = str(refusal.message)
    assert "aa-check-cli / baseline / ubuntu-latest / rep 1" in message
    assert "no valid baseline" in message
    assert "rules the candidate out" not in message
    assert "--base <fixed-base> --candidate <candidate-on-fixed-base>" in (
        message
    )
    assert world.repository.pushes == []


def test_a_repetition_failing_in_an_awaited_run_stops_the_alternation(world):
    _at_peak(world)
    world.default_script = RunScript()
    candidate = _attempt(Arm.CANDIDATE, 1)
    world.run_scripts[candidate.name] = RunScript(
        conclusion="failure", repetitions={1: "failure"}
    )
    progress = RecordedProgress()

    with pytest.raises(Exit) as refused:
        push_with(_macos_request(), world.ports(progress))

    assert refused.value.code == 1
    assert world.repository.pushed_branches == [
        _attempt(Arm.BASELINE, 1).name,
        candidate.name,
    ]
    run_id = runs_listed_for(world.github)[candidate.name]
    message = str(refused.value.message)
    assert candidate.name in message
    assert str(run_id) in message
    assert "repetition 1" in message
    assert "aa-test-unit / candidate / macos-latest / rep 1" in message
    assert not any(f"run {run_id}" in line for line in progress.lines)


def test_every_failed_repetition_is_named(world):
    run_ids = {}
    for arm, repetition in ((Arm.BASELINE, 2), (Arm.CANDIDATE, 4)):
        branch = _branch(arm, 1)
        _seed_attempt(
            world,
            branch,
            1,
            5,
            conclusion="failure",
            repetition_jobs=_repetitions(branch, {repetition: "failure"}),
        )
        run_ids[arm] = runs_listed_for(world.github)[branch.name]

    refusal = _refusal(ExperimentRequest(slug=SLUG, repetitions=5), world)

    assert refusal.code == 1
    message = str(refusal.message)
    for arm, repetition in ((Arm.BASELINE, 2), (Arm.CANDIDATE, 4)):
        assert _branch(arm, 1).name in message
        assert str(run_ids[arm]) in message
        assert f"repetition {repetition}" in message
        assert f"aa-check-cli / {arm} / ubuntu-latest / rep {repetition}" in (
            message
        )
    assert "no valid baseline" in message
    assert "rules the candidate out" in message


def test_repetitions_cancelled_or_skipped_refuse_nothing(world):
    branch = _branch(Arm.CANDIDATE, 1)
    _seed_attempt(
        world,
        branch,
        1,
        3,
        conclusion="failure",
        repetition_jobs=[
            *_repetitions(branch, {1: "cancelled"}, runner_name="mac-1"),
            *_repetitions(branch, {2: "cancelled", 3: "skipped"}),
        ],
    )

    outcome = push_experiment(
        ExperimentRequest(
            slug=SLUG, arms=(Arm.CANDIDATE,), repetitions=5, dry_run=True
        ),
        world.ports(),
    )

    assert isinstance(outcome, WouldPush)


def test_a_repetition_failed_on_one_of_two_oses_refuses_the_push(world):
    branch = _branch(Arm.BASELINE, 1)
    _seed_attempt(
        world,
        branch,
        1,
        1,
        conclusion="failure",
        job="test-unit",
        oses=("macos-latest", "ubuntu-latest"),
        repetition_jobs=[
            *_repetitions(branch, {1: "success"}, os="macos-latest"),
            *_repetitions(branch, {1: "failure"}, os="ubuntu-latest"),
        ],
    )

    refusal = _refusal(
        ExperimentRequest(slug=SLUG, repetitions=5, dry_run=True), world
    )

    assert refusal.code == 1
    message = str(refusal.message)
    assert "aa-check-cli / baseline / ubuntu-latest / rep 1" in message
    assert "macos-latest / rep 1" not in message


def _planned_repetitions(outcome: object) -> list[tuple[str, RepetitionRange]]:
    assert isinstance(outcome, WouldPush)
    return [
        (attempt.branch.name, plan_of(attempt).repetitions)
        for attempt in outcome.attempts
    ]


def _dry_run(world: World, **changes) -> object:
    fields = {"slug": SLUG, "dry_run": True} | changes
    return push_experiment(ExperimentRequest(**fields), world.ports())


def test_a_repetition_cancelled_after_a_runner_took_it_is_topped_up(world):
    branch = _branch(Arm.BASELINE, 1)
    _seed_attempt(
        world,
        branch,
        1,
        1,
        conclusion="failure",
        repetition_jobs=_repetitions(
            branch, {1: "cancelled"}, runner_name="GitHub Actions 7"
        ),
    )

    outcome = _dry_run(world, arms=(Arm.BASELINE,), repetitions=1)

    assert _planned_repetitions(outcome) == [
        (_branch(Arm.BASELINE, 2).name, RepetitionRange(2, 2))
    ]


def test_an_arm_with_one_of_five_repetitions_run_is_topped_up_by_four(world):
    branch = _branch(Arm.BASELINE, 1)
    _seed_attempt(
        world,
        branch,
        1,
        5,
        conclusion="failure",
        repetition_jobs=_repetitions(
            branch, {1: "success"} | dict.fromkeys(range(2, 6), "cancelled")
        ),
    )

    outcome = _dry_run(world, arms=(Arm.BASELINE,), repetitions=5)

    assert _planned_repetitions(outcome) == [
        (_branch(Arm.BASELINE, 2).name, RepetitionRange(6, 9))
    ]


def test_repetitions_cancelled_or_skipped_are_topped_up(world):
    branch = _branch(Arm.CANDIDATE, 1)
    _seed_attempt(
        world,
        branch,
        1,
        4,
        conclusion="failure",
        repetition_jobs=[
            *_repetitions(branch, {1: "cancelled"}, runner_name="mac-1"),
            *_repetitions(branch, {2: "cancelled", 3: "skipped"}),
            *_repetitions(branch, {4: "success"}),
        ],
    )

    outcome = _dry_run(world, arms=(Arm.CANDIDATE,), repetitions=5)

    assert _planned_repetitions(outcome) == [
        (_branch(Arm.CANDIDATE, 2).name, RepetitionRange(5, 8))
    ]


def test_a_repetition_cancelled_on_one_of_two_oses_is_topped_up(world):
    branch = _branch(Arm.BASELINE, 1)
    _seed_attempt(
        world,
        branch,
        1,
        1,
        conclusion="failure",
        job="test-unit",
        oses=("macos-latest", "ubuntu-latest"),
        repetition_jobs=[
            *_repetitions(branch, {1: "cancelled"}, os="macos-latest"),
            *_repetitions(branch, {1: "success"}, os="ubuntu-latest"),
        ],
    )

    outcome = _dry_run(world, arms=(Arm.BASELINE,), repetitions=1)

    assert _planned_repetitions(outcome) == [
        (_branch(Arm.BASELINE, 2).name, RepetitionRange(2, 2))
    ]


@pytest.mark.parametrize("dry_run", [False, True], ids=["push", "dry run"])
def test_a_repetition_failed_in_a_run_still_in_flight_refuses_the_push(
    world, dry_run
):
    branch = _attempt(Arm.BASELINE, 1)
    _seed_attempt(
        world,
        branch,
        1,
        2,
        status="in_progress",
        repetition_jobs=[
            repetition_job(
                branch, "macos-latest", 1, job_id=11, conclusion="failure"
            ),
            repetition_job(
                branch,
                "macos-latest",
                2,
                job_id=12,
                status="in_progress",
                conclusion=None,
            ),
        ],
        **MACOS_DESIGN,
    )
    run_id = runs_listed_for(world.github)[branch.name]

    refusal = _refusal(_macos_request(dry_run=dry_run), world)

    assert refusal.code == 1
    assert world.repository.pushes == []
    message = str(refusal.message)
    assert branch.name in message
    assert str(run_id) in message
    assert "repetition 1" in message
    assert "aa-test-unit / baseline / macos-latest / rep 1" in message
    assert f"gh run cancel {run_id}" in message


def _settled_lines(progress: RecordedProgress, run_id: int) -> list[str]:
    return [line for line in progress.lines if f" run {run_id} " in line]


def test_an_awaited_attempt_is_counted_once_when_its_run_completes(world):
    branch = _attempt(Arm.BASELINE, 1)
    _seed_in_flight(
        world,
        branch,
        1,
        2,
        RunScript(),
        repetition_jobs=[
            repetition_job(branch, "macos-latest", 1, job_id=11),
            repetition_job(
                branch,
                "macos-latest",
                2,
                job_id=12,
                status="in_progress",
                conclusion=None,
            ),
        ],
    )
    run_id = runs_listed_for(world.github)[branch.name]
    world.default_script = RunScript()
    progress = RecordedProgress()

    push_experiment(_macos_request(repetitions=2), world.ports(progress))

    (settled,) = _settled_lines(progress, run_id)
    assert "baseline 2," in settled


def test_a_repetition_cancelled_in_an_awaited_run_is_not_counted(world):
    _at_peak(world)
    world.default_script = RunScript()
    baseline = _attempt(Arm.BASELINE, 1)
    world.run_scripts[baseline.name] = RunScript(
        conclusion="failure", repetitions={1: "cancelled"}
    )
    progress = RecordedProgress()

    push_with(_macos_request(repetitions=1), world.ports(progress))

    run_id = runs_listed_for(world.github)[baseline.name]
    (settled,) = _settled_lines(progress, run_id)
    assert "gate passed" in settled
    assert "baseline 0," in settled
    assert _pushed(world)[1] == (
        _attempt(Arm.BASELINE, 2).name,
        RepetitionRange(2, 2),
    )


RUNNER_SHORTAGE = RunScript(conclusion="failure", other_repetitions="cancelled")


def test_a_runner_shortage_stops_the_alternation_after_two_attempts(world):
    _at_peak(world)
    world.default_script = RUNNER_SHORTAGE
    progress = RecordedProgress()

    refusal = _refusal_with(_macos_request(), world, progress)

    assert refusal.code == 75
    assert _pushed(world) == _single_repetitions(
        (Arm.BASELINE, 1, 1), (Arm.BASELINE, 2, 2)
    )
    runs = runs_listed_for(world.github)
    message = str(refusal.message)
    for number in (1, 2):
        branch = _attempt(Arm.BASELINE, number)
        assert branch.name in message
        assert str(runs[branch.name]) in message
        assert f"aa-test-unit / baseline / macos-latest / rep {number}" in (
            message
        )
    assert _macos_request().short_form in message
    assert "at most 1000 GitHub API requests" not in message
    assert _settled_lines(progress, runs[_attempt(Arm.BASELINE, 2).name])
    counted = [line for line in progress.lines if "landed repetitions:" in line]
    assert counted
    assert all("baseline 0, candidate 0" in line for line in counted)


def _refusal_with(
    request: ExperimentRequest, world: World, progress: RecordedProgress
) -> Exit:
    with pytest.raises(Exit) as refused:
        push_with(request, world.ports(progress))
    return refused.value


def _shortage_world() -> World:
    world = World()
    _at_peak(world)
    world.default_script = RUNNER_SHORTAGE
    return world


def test_a_runner_shortage_bounds_the_requests_a_push_makes():
    rehearsal = _shortage_world()
    with pytest.raises(Exit):
        push_with(_macos_request(), rehearsal.ports())
    up_to_the_stop = rehearsal.request_count()
    world = _shortage_world()
    world.record_requests_made(API_REQUEST_LIMIT - up_to_the_stop)

    refusal = _refusal(_macos_request(), world)

    assert refusal.code == 75
    assert "at most 1000 GitHub API requests" not in str(refusal.message)
    assert "runner" in str(refusal.message)
    assert world.request_count() == API_REQUEST_LIMIT


def test_a_runner_shortage_refusal_reads_as_a_summary_jobs_and_one_action(
    world,
):
    _at_peak(world)
    world.default_script = RUNNER_SHORTAGE

    refusal = _refusal(_macos_request(), world)

    summary, *cancelled, action = str(refusal.message).splitlines()
    assert summary.startswith(
        "a likely runner shortage: in 2 waits in a row, every run waited on "
        "completed with none of its repetitions landed and one or more "
        "cancelled"
    )
    assert [line.split(" run ")[0] for line in cancelled] == [
        _attempt(Arm.BASELINE, 1).name,
        _attempt(Arm.BASELINE, 2).name,
    ]
    assert action == (
        "once gh run list --status queued is clear, run: "
        f"{_macos_request().short_form} (it stops again after 2 more such "
        "waits, which can lose up to 4 attempts, each spending one of the "
        "day's experiment runs)"
    )


def test_an_off_peak_runner_shortage_can_lose_an_attempt_of_each_arm_twice(
    world,
):
    world.default_script = RUNNER_SHORTAGE

    refusal = _refusal(_macos_request(), world)

    assert refusal.code == 75
    assert _pushed(world) == _single_repetitions(
        (Arm.BASELINE, 1, 1),
        (Arm.CANDIDATE, 1, 1),
        (Arm.BASELINE, 2, 2),
        (Arm.CANDIDATE, 2, 2),
    )
    assert "which can lose up to 4 attempts" in str(refusal.message)


def test_a_runner_shortage_counts_one_wait_as_one(world):
    _at_peak(world)
    world.default_script = RUNNER_SHORTAGE
    for arm in Arm:
        _seed_in_flight(
            world, _attempt(arm, 1), 1, 1, copy.copy(RUNNER_SHORTAGE)
        )

    refusal = _refusal(_macos_request(), world)

    assert refusal.code == 75
    assert _pushed(world) == _single_repetitions((Arm.BASELINE, 2, 2))
    message = str(refusal.message)
    for branch in (
        _attempt(Arm.BASELINE, 1),
        _attempt(Arm.CANDIDATE, 1),
        _attempt(Arm.BASELINE, 2),
    ):
        assert branch.name in message


def test_a_runner_shortage_counts_only_attempts_in_a_row(world):
    _at_peak(world)
    world.default_script = RUNNER_SHORTAGE
    world.run_scripts[_attempt(Arm.BASELINE, 1).name] = RUNNER_SHORTAGE
    world.run_scripts[_attempt(Arm.BASELINE, 2).name] = RunScript()

    refusal = _refusal(_macos_request(), world)

    assert refusal.code == 75
    assert _pushed(world) == _single_repetitions(
        (Arm.BASELINE, 1, 1),
        (Arm.BASELINE, 2, 2),
        (Arm.CANDIDATE, 1, 1),
        (Arm.CANDIDATE, 2, 2),
    )
    message = str(refusal.message)
    assert _attempt(Arm.CANDIDATE, 1).name in message
    assert _attempt(Arm.CANDIDATE, 2).name in message
    assert _attempt(Arm.BASELINE, 1).name not in message


def test_the_line_after_a_run_names_each_repetition_that_did_not_land(world):
    _at_peak(world)
    world.default_script = RunScript()
    baseline = _attempt(Arm.BASELINE, 1)
    world.run_scripts[baseline.name] = RunScript(
        conclusion="failure", repetitions={1: "cancelled"}
    )
    progress = RecordedProgress()

    push_with(_macos_request(repetitions=1), world.ports(progress))

    run_id = runs_listed_for(world.github)[baseline.name]
    (settled,) = _settled_lines(progress, run_id)
    assert settled.endswith(
        "gate passed; landed repetitions: baseline 0, candidate 0; "
        "not landed: rep 1 cancelled "
        "(aa-test-unit / baseline / macos-latest / rep 1)"
    )


def test_the_line_after_a_run_whose_repetitions_all_landed_names_none(world):
    _at_peak(world)
    world.default_script = RunScript()
    progress = RecordedProgress()

    push_with(_macos_request(repetitions=1), world.ports(progress))

    settled = [line for line in progress.lines if " run " in line]
    assert settled
    assert all("not landed" not in line for line in settled)


def test_each_line_of_a_runner_shortage_names_its_cancelled_repetition(world):
    _at_peak(world)
    world.default_script = RUNNER_SHORTAGE
    progress = RecordedProgress()

    _refusal_with(_macos_request(), world, progress)

    runs = runs_listed_for(world.github)
    for number in (1, 2):
        (settled,) = _settled_lines(
            progress, runs[_attempt(Arm.BASELINE, number).name]
        )
        assert (
            f"rep {number} cancelled "
            f"(aa-test-unit / baseline / macos-latest / rep {number})"
        ) in settled


TARGET_LINE = (
    "target: 5 landed repetitions per arm in one speed class of each "
    "stratum, at most 15 per arm"
)
UBUNTU_CALIBRATION = f"ubuntu (calibration calibration.toml, sha256 {'0' * 64})"
BEYOND_EVERY_CLASS = 2.5


def _landed(
    world: World,
    arm: Arm,
    figures: Sequence[float],
    *,
    first: int = 1,
    attempt: int = 1,
) -> None:
    last = first + len(figures) - 1
    _seed_attempt(world, _branch(arm, attempt), first, last)
    for number, figure in enumerate(figures, start=first):
        world.repetition_records.figures[arm, number] = figure


def test_every_push_opens_with_its_target_line(world):
    progress = RecordedProgress()

    push_with(FIRST_PUSH, world.ports(progress))

    assert progress.lines[0] == TARGET_LINE


def test_e1s_draw_tops_up_the_slow_class_by_one_baseline_repetition(world):
    _landed(world, Arm.BASELINE, [FAST_RUNNER] * 6 + [SLOW_RUNNER] * 4)
    _landed(world, Arm.CANDIDATE, [FAST_RUNNER] * 3 + [SLOW_RUNNER] * 7)

    push_with(ExperimentRequest(slug=SLUG), world.ports())

    assert _pushed(world) == [
        (_branch(Arm.BASELINE, 2).name, RepetitionRange(11, 11))
    ]


def test_each_push_step_prints_the_class_counts_with_the_calibration(world):
    _landed(world, Arm.BASELINE, [FAST_RUNNER] * 3)
    _landed(world, Arm.CANDIDATE, [FAST_RUNNER] * 5)
    progress = RecordedProgress()

    push_with(ExperimentRequest(slug=SLUG), world.ports(progress))

    assert (
        f"speed classes in {UBUNTU_CALIBRATION}: fast baseline 3, "
        "candidate 5; slow baseline 0, candidate 0"
    ) in progress.lines


def test_a_class_holding_the_target_in_every_arm_pushes_nothing(world):
    _completed_pair(world)

    report = push_with(ExperimentRequest(slug=SLUG), world.ports())

    assert world.repository.pushes == []
    assert report.splitlines() == [
        "the target of 5 landed repetitions per arm is met in a speed class "
        "of every stratum:",
        f"{UBUNTU_CALIBRATION}: fast baseline 5, candidate 5; slow "
        "baseline 0, candidate 0",
        "to add more, raise --repetitions: mise run ci-experiment:push -- "
        "--slug aa-check-cli --repetitions 6",
    ]


def _baseline_capped(
    world: World, candidate: Sequence[float] = (FAST_RUNNER,) * 5
) -> None:
    _landed(world, Arm.BASELINE, [BEYOND_EVERY_CLASS] * 14 + [FAST_RUNNER] * 2)
    _landed(world, Arm.CANDIDATE, candidate)


def test_every_arm_short_and_capped_is_classes_too_thin(world):
    _baseline_capped(world)

    report = push_with(ExperimentRequest(slug=SLUG), world.ports())

    assert world.repository.pushes == []
    assert report.splitlines() == [
        "cap reached (15 per arm): the experiment cannot be judged at this "
        "target",
        f"{UBUNTU_CALIBRATION}: fast baseline 2, candidate 5; slow "
        "baseline 0, candidate 0",
        "record it as too few runs, or raise --repetitions, and with it the "
        "cap, with:",
        "mise run ci-experiment:push -- --slug aa-check-cli --repetitions 7",
    ]


def test_a_named_arm_at_its_cap_names_the_other_arm_that_can_push(world):
    _baseline_capped(world, [FAST_RUNNER] * 3)

    report = push_with(
        ExperimentRequest(slug=SLUG, arms=(Arm.BASELINE,)), world.ports()
    )

    assert world.repository.pushes == []
    assert (
        report == "nothing to push for baseline; the candidate arm can push "
        "2: mise run ci-experiment:push -- --slug aa-check-cli --arm "
        "candidate --repetitions 5"
    )


def test_both_arms_capped_are_too_thin_even_for_one_named_arm(world):
    _baseline_capped(world, [BEYOND_EVERY_CLASS] * 13 + [FAST_RUNNER] * 3)

    report = push_with(
        ExperimentRequest(slug=SLUG, arms=(Arm.BASELINE,)), world.ports()
    )

    assert world.repository.pushes == []
    assert report.splitlines()[0].startswith("cap reached (15 per arm)")
    assert report.splitlines()[-1] == (
        "mise run ci-experiment:push -- --slug aa-check-cli --arm baseline "
        "--repetitions 7"
    )


def test_a_repetition_not_landed_takes_no_place_and_its_run_is_not_read(
    world,
):
    _landed(world, Arm.BASELINE, [FAST_RUNNER] * 5)
    _seed_attempt(
        world,
        _branch(Arm.CANDIDATE),
        1,
        5,
        conclusion="failure",
        gate="failure",
    )

    push_with(ExperimentRequest(slug=SLUG), world.ports())

    assert _pushed(world) == [
        (_branch(Arm.CANDIDATE, 2).name, RepetitionRange(6, 10))
    ]
    assert len(world.repetition_records.fetched) == 1


THIN_TARGET_WARNING = (
    "warning: measure:compare-ci judges a speed class only with 5 runs per "
    "arm, so at a target of 4 it will call every class too thin; give "
    "--repetitions 5 or more"
)


def test_a_per_class_target_below_what_compare_ci_judges_warns(world):
    progress = RecordedProgress()

    push_with(
        dataclasses.replace(FIRST_PUSH, repetitions=4), world.ports(progress)
    )

    assert progress.lines[1] == THIN_TARGET_WARNING


def test_a_thin_per_class_target_met_says_compare_ci_will_call_it_too_thin(
    world,
):
    _landed(world, Arm.BASELINE, [FAST_RUNNER] * 4)
    _landed(world, Arm.CANDIDATE, [FAST_RUNNER] * 4)

    report = push_with(
        ExperimentRequest(slug=SLUG, repetitions=4), world.ports()
    )

    assert report.splitlines()[-1] == THIN_TARGET_WARNING


def test_a_target_compare_ci_judges_gives_no_warning(world):
    progress = RecordedProgress()

    push_with(FIRST_PUSH, world.ports(progress))

    assert not any(line.startswith("warning:") for line in progress.lines)


def test_an_aa_target_below_what_compare_ci_judges_gives_no_warning(world):
    _aa_landed(world, Arm.BASELINE, 1)
    _aa_landed(world, Arm.CANDIDATE, 3)
    progress = RecordedProgress()

    push_with(
        ExperimentRequest(slug=AA_SLUG, repetitions=3), world.ports(progress)
    )

    assert not any(line.startswith("warning:") for line in progress.lines)

    assert _pushed(world) == [
        (_branch(Arm.BASELINE, 2, slug=AA_SLUG).name, RepetitionRange(2, 3))
    ]


def test_an_arm_none_of_whose_landed_repetitions_can_be_placed_is_refused(
    world,
):
    _completed_pair(world)
    for number in range(1, 6):
        world.repetition_records.speeds[Arm.BASELINE, number] = NotReported(
            reason=NotReportedReason.RUNNER_SPEED_CHECKSUM_DIFFERS
        )

    refusal = _refusal(ExperimentRequest(slug=SLUG), world)

    assert refusal.code == 1
    message = str(refusal.message)
    assert NotReportedReason.RUNNER_SPEED_CHECKSUM_DIFFERS in message
    assert "push from a workspace whose probe matches the arms'" in message
    assert message.startswith(
        "the baseline arm's last 5 landed repetitions on ubuntu could not be "
        "placed in a speed class"
    )
    assert message.endswith(
        "; then, unless that starts a new slug, re-run: mise run "
        "ci-experiment:push -- --slug aa-check-cli --repetitions 5"
    )
    assert world.repository.pushes == []


def test_three_attempts_of_an_arm_in_a_row_that_land_nothing_stop_the_push(
    world,
):
    _at_peak(world)
    world.default_script = RunScript(
        conclusion="failure", other_repetitions="skipped"
    )

    refusal = _refusal(_macos_request(), world)

    assert refusal.code == 1
    assert "3 attempts in a row" in str(refusal.message)
    assert (
        f"mise run ci-experiment:runs -- --slug {ALTERNATING_SLUG} names why"
        in str(refusal.message)
    )
    assert _pushed(world) == _single_repetitions(
        (Arm.BASELINE, 1, 1), (Arm.BASELINE, 2, 2), (Arm.BASELINE, 3, 3)
    )


def test_attempts_that_land_nothing_do_not_stop_a_push_a_landing_interrupts(
    world,
):
    _at_peak(world)
    world.default_script = RunScript()
    skipped = RunScript(conclusion="failure", other_repetitions="skipped")
    for attempt in (1, 2, 4, 5):
        world.run_scripts[_attempt(Arm.BASELINE, attempt).name] = skipped

    push_with(_macos_request(repetitions=2), world.ports())

    assert _pushed(world) == _single_repetitions(
        (Arm.BASELINE, 1, 1),
        (Arm.BASELINE, 2, 2),
        (Arm.BASELINE, 3, 3),
        (Arm.CANDIDATE, 1, 1),
        (Arm.BASELINE, 4, 4),
        (Arm.BASELINE, 5, 5),
        (Arm.BASELINE, 6, 6),
        (Arm.CANDIDATE, 2, 2),
    )


AA_SLUG = "aa-calibration"


def _aa_landed(world: World, arm: Arm, last: int) -> None:
    _seed_attempt(
        world,
        _branch(arm, slug=AA_SLUG),
        1,
        last,
        record=AA_RECORD,
        tree_from="base",
    )
    for number in range(1, last + 1):
        world.repetition_records.figures[arm, number] = BEYOND_EVERY_CLASS


def test_an_aa_experiment_tops_up_by_landed_count_and_reads_no_speed(world):
    _aa_landed(world, Arm.BASELINE, 3)
    _aa_landed(world, Arm.CANDIDATE, 5)
    progress = RecordedProgress()

    push_with(ExperimentRequest(slug=AA_SLUG), world.ports(progress))

    assert _pushed(world) == [
        (_branch(Arm.BASELINE, 2, slug=AA_SLUG).name, RepetitionRange(4, 5))
    ]
    assert progress.lines[:2] == [
        "target: 5 landed repetitions per arm",
        "A/A experiment: counting landed repetitions, not speed classes",
    ]
    assert world.repetition_records.fetched == []


def test_an_aa_experiment_stops_at_its_repetitions(world):
    _aa_landed(world, Arm.BASELINE, 5)
    _aa_landed(world, Arm.CANDIDATE, 5)

    report = push_with(ExperimentRequest(slug=AA_SLUG), world.ports())

    assert world.repository.pushes == []
    assert report.startswith("every arm named meets the target of 5")


def _seed_ubuntu_in_flight(
    world: World, branch: ExperimentBranch, first: int, last: int, script
) -> None:
    commit = world.seed(
        branch,
        generated_workflow(branch, first, last),
        pushed_at=NOW - timedelta(minutes=2),
    )
    run_id = world.github.start_run(
        branch.name,
        commit,
        status="in_progress",
        created_at=NOW - timedelta(minutes=2),
    )
    world.github.scripts[run_id] = script


def _thirteen_settled_and_two_pending(world: World, script: RunScript) -> None:
    _landed(world, Arm.BASELINE, [BEYOND_EVERY_CLASS] * 9 + [FAST_RUNNER] * 4)
    _seed_ubuntu_in_flight(world, _branch(Arm.BASELINE, 2), 14, 15, script)
    for number in (14, 15):
        world.repetition_records.figures[Arm.BASELINE, number] = (
            BEYOND_EVERY_CLASS
        )
    _landed(world, Arm.CANDIDATE, [FAST_RUNNER] * 5)


def test_a_push_waits_for_pending_repetitions_then_counts_them_at_the_cap(
    world,
):
    _thirteen_settled_and_two_pending(world, RunScript())
    progress = RecordedProgress()

    report = push_with(ExperimentRequest(slug=SLUG), world.ports(progress))

    assert "waiting for 2 pending repetitions" in progress.lines
    assert world.repository.pushes == []
    assert report.startswith("cap reached (15 per arm)")


def test_a_pending_repetition_cancelled_leaves_room_for_one_more(world):
    _thirteen_settled_and_two_pending(
        world, RunScript(conclusion="failure", repetitions={15: "cancelled"})
    )

    push_with(ExperimentRequest(slug=SLUG), world.ports())

    assert _pushed(world) == [
        (_branch(Arm.BASELINE, 3).name, RepetitionRange(16, 16))
    ]


def test_the_request_record_counts_every_request_the_speed_reads_make(world):
    _completed_pair(world)

    push_with(ExperimentRequest(slug=SLUG), world.ports())

    assert world.request_count() == (
        len(world.github.calls) + 2 * REQUESTS_PER_SPEED_READ
    )


def test_a_step_reaching_the_limit_during_its_speed_reads_pushes_nothing(
    world,
):
    _landed(world, Arm.BASELINE, [FAST_RUNNER] * 3)
    _landed(world, Arm.CANDIDATE, [FAST_RUNNER] * 5)
    history_requests = 2
    world.record_requests_made(API_REQUEST_LIMIT - history_requests - 1)

    refusal = _refusal(ExperimentRequest(slug=SLUG), world)

    assert refusal.code == 75
    assert "at most 1000 GitHub API requests" in str(refusal.message)
    assert world.repository.pushes == []


RELEASE_GUARD = "test:integration:release-guard"
ENTRYPOINT = "test:integration:entrypoint"


def _record_measuring(*lanes: str) -> ExperimentRecord:
    return ExperimentRecord(
        base="base",
        baseline="base",
        candidate="candidate",
        measured_lanes=MeasuredLanes.of(lanes),
    )


def _completed_pair_measuring(world: World, *lanes: str) -> None:
    for arm in Arm:
        _seed_attempt(
            world, _branch(arm), 1, 5, record=_record_measuring(*lanes)
        )


def _candidate_top_up(**changes) -> ExperimentRequest:
    fields = {"slug": SLUG, "arms": (Arm.CANDIDATE,), "repetitions": 6}
    return ExperimentRequest(**(fields | changes))


def test_the_first_push_records_the_measured_lanes_on_every_attempt(world):
    push_with(
        _first_push(measured_lanes=(RELEASE_GUARD, ENTRYPOINT)), world.ports()
    )

    (push,) = world.repository.pushes
    assert [attempt.record.measured_lanes for attempt in push] == [
        MeasuredLanes.of([ENTRYPOINT, RELEASE_GUARD])
    ] * 2


def test_a_first_push_naming_no_measured_lane_records_none(world):
    push_with(FIRST_PUSH, world.ports())

    (push,) = world.repository.pushes
    assert not any(attempt.record.measured_lanes for attempt in push)


def test_an_unknown_measured_lane_refuses_the_first_push(world):
    refusal = _refusal(
        _first_push(measured_lanes=("test:integration:relase-guard",)), world
    )

    assert refusal.code == 1
    assert "test:integration:relase-guard" in str(refusal.message)
    assert world.repository.pushes == []


def test_a_later_push_naming_another_measured_lane_refuses(world):
    _completed_pair_measuring(world, RELEASE_GUARD)

    refusal = _refusal(_candidate_top_up(measured_lanes=(ENTRYPOINT,)), world)

    assert refusal.code == 1
    assert "measured lane" in str(refusal.message)
    assert RELEASE_GUARD in str(refusal.message)
    assert world.repository.pushes == []


def test_a_later_push_naming_the_same_lanes_in_another_order_is_accepted(
    world,
):
    _completed_pair_measuring(world, RELEASE_GUARD, ENTRYPOINT)

    push_with(
        _candidate_top_up(
            measured_lanes=(RELEASE_GUARD, ENTRYPOINT, RELEASE_GUARD)
        ),
        world.ports(),
    )

    (push,) = world.repository.pushes
    (attempt,) = push
    assert attempt.record.measured_lanes == MeasuredLanes.of(
        [ENTRYPOINT, RELEASE_GUARD]
    )


def test_a_later_push_naming_no_measured_lane_keeps_the_recorded_ones(world):
    _completed_pair_measuring(world, RELEASE_GUARD)

    push_with(_candidate_top_up(), world.ports())

    (push,) = world.repository.pushes
    (attempt,) = push
    assert attempt.record.measured_lanes == MeasuredLanes.of([RELEASE_GUARD])


def _main_before_failures_were_judged(world: World) -> dict[str, str]:
    judgement = f"{HARNESS_DIRECTORY}/failed_repetitions.py"
    files = {
        path: text
        for path, text in world.repository.commits["base"].files.items()
        if path != judgement
    }
    world.repository.add("unjudging-base", files, "base")
    world.repository.names["main@origin"] = "unjudging-base"
    world.repository.add(
        "unjudging-candidate",
        files | experiment_candidate_files(),
        "unjudging-base",
    )
    return {"base": "unjudging-base", "candidate": "unjudging-candidate"}


def test_measured_lanes_refuse_a_base_whose_harness_cannot_judge_them(world):
    revisions = _main_before_failures_were_judged(world)

    refusal = _refusal(
        _first_push(**revisions, measured_lanes=MEASURING_RELEASE_GUARD), world
    )

    message = str(refusal.message)
    assert refusal.code == 1
    assert "unjudging-base" in message
    assert "tasks/ci_experiment/failed_repetitions.py" in message
    assert world.repository.pushes == []


def test_a_base_whose_harness_cannot_judge_measured_lanes_may_name_none(world):
    revisions = _main_before_failures_were_judged(world)

    push_with(_first_push(**revisions), world.ports())

    assert len(world.repository.pushes) == 1


def test_attempts_recording_different_measured_lanes_refuse(world):
    _seed_attempt(
        world,
        _branch(Arm.BASELINE),
        1,
        5,
        record=_record_measuring(RELEASE_GUARD),
    )
    _seed_attempt(
        world,
        _branch(Arm.CANDIDATE),
        1,
        5,
        record=_record_measuring(ENTRYPOINT),
    )

    refusal = _refusal(_candidate_top_up(), world)

    assert refusal.code == 1
    assert "different measured lanes" in str(refusal.message)
    assert world.repository.pushes == []


def _stopping_at_the_first_failed_task(
    world: World, arms: Sequence[Arm] = tuple(Arm)
) -> None:
    for attempt in list(world.repository.remote.values()):
        if attempt.branch.arm not in arms:
            continue
        files = world.repository.commits[attempt.commit].files
        files[EXPERIMENT_WORKFLOW_PATH] = files[
            EXPERIMENT_WORKFLOW_PATH
        ].replace("mise run --continue-on-error ", "mise run ")
        world.repository.remote[attempt.branch.name] = dataclasses.replace(
            attempt, continues_past_a_failed_task=False
        )


@pytest.mark.parametrize(
    "stopping",
    [tuple(Arm), (Arm.BASELINE,), (Arm.CANDIDATE,)],
    ids=["every attempt", "only the baseline's", "only the candidate's"],
)
@pytest.mark.parametrize("dry_run", [False, True], ids=["push", "dry run"])
def test_a_slug_begun_stopping_at_the_first_failed_task_is_refused(
    world, dry_run, stopping
):
    _completed_pair(world)
    _stopping_at_the_first_failed_task(world, stopping)

    refusal = _refusal(_candidate_top_up(dry_run=dry_run), world)

    message = str(refusal.message)
    assert refusal.code == 1
    assert SLUG in message
    assert "stop at the first failed task" in message
    assert "workspace at its base" in message
    assert "new slug" in message
    assert world.repository.pushes == []


def test_a_slug_begun_stopping_with_nothing_owed_pushes_nothing(
    world,
):
    _completed_pair(world)
    _stopping_at_the_first_failed_task(world)

    report = push_with(FIRST_PUSH, world.ports())

    assert world.repository.pushes == []
    assert "target of 5" in report


def test_a_slug_begun_continuing_past_a_failed_task_is_pushed_as_it_began(
    world,
):
    _completed_pair(world)

    push_with(_candidate_top_up(), world.ports())

    (push,) = world.repository.pushes
    (attempt,) = push
    assert continues_past_a_failed_task(Workflow.load(attempt.workflow))


MEASURING_RELEASE_GUARD = (RELEASE_GUARD,)
LANE_FAILED = RepetitionFailure(tasks=((RELEASE_GUARD, "a test"),), passing=())
TIMED_OUT = RepetitionFailure(conclusion="timed_out")
IN_THE_PROBE = RepetitionFailure(step=PROBE_STEP)


def _rep_failed(
    world: World,
    failed: dict[int, RepetitionFailure],
    *,
    arm: Arm = Arm.BASELINE,
    attempt: int = 1,
    first: int = 1,
    last: int = 5,
    re_runs: tuple[ReRun, ...] = (),
    **seeding,
) -> int:
    branch = _branch(arm, attempt)
    record = dataclasses.replace(
        _record_measuring(RELEASE_GUARD), re_runs=re_runs
    )
    _seed_attempt(
        world,
        branch,
        first,
        last,
        conclusion="failure",
        record=record,
        repetition_jobs=_repetitions(
            branch,
            dict.fromkeys(range(first, last + 1), "success")
            | dict.fromkeys(failed, "failure"),
        ),
        **seeding,
    )
    for repetition, failure in failed.items():
        world.fail(arm, repetition, failure=failure)
    return runs_listed_for(world.github)[branch.name]


def _landed_arm(world: World, arm: Arm, last: int = 5) -> None:
    _seed_attempt(
        world, _branch(arm), 1, last, record=_record_measuring(RELEASE_GUARD)
    )


def _baseline_rep_3_failed(
    world: World, failure: RepetitionFailure = FLAKE_OUTSIDE_THE_MEASURED_LANE
) -> int:
    run_id = _rep_failed(world, {3: failure})
    _landed_arm(world, Arm.CANDIDATE)
    return run_id


def _lines_starting(progress: RecordedProgress, start: str) -> list[str]:
    return [line for line in progress.lines if line.startswith(start)]


def test_a_failure_outside_the_measured_lane_is_re_run_once(world):
    run_id = _baseline_rep_3_failed(world)
    progress = RecordedProgress()

    push_with(
        ExperimentRequest(slug=SLUG, repetitions=5), world.ports(progress)
    )

    (push,) = world.repository.pushes
    (attempt,) = push
    assert attempt.branch == _branch(Arm.BASELINE, 2)
    assert plan_of(attempt).repetitions == RepetitionRange(6, 6)
    assert attempt.record.re_runs == (ReRun(6, 3, run_id),)
    (set_aside,) = _lines_starting(progress, "set aside:")
    assert set_aside.startswith(f"set aside: baseline rep 3, run {run_id} job ")
    assert "(aa-check-cli / baseline / ubuntu-latest / rep 3)" in set_aside
    assert f"{DESIGN_AUTOMATION} ({REFUSED_CLICK})" in set_aside
    assert set_aside.endswith("; re-run: not yet pushed")
    assert f"re-running baseline rep 3 of run {run_id} as rep 6" in (
        progress.lines
    )


def test_a_dry_run_lists_the_re_run_and_exits_0(world):
    run_id = _baseline_rep_3_failed(world)

    report = push_with(
        ExperimentRequest(slug=SLUG, repetitions=5, dry_run=True),
        world.ports(),
    )

    assert f"would re-run baseline rep 3 of run {run_id} as rep 6" in report
    assert world.repository.pushes == []


def test_a_slug_naming_no_measured_lane_refuses_as_today_reading_no_record(
    world,
):
    _a_failed_repetition_3(world, "failure")

    refusal = _refusal(ExperimentRequest(slug=SLUG, repetitions=5), world)

    assert refusal.code == 1
    assert "the failed job stays in its history" in str(refusal.message)
    assert world.repetition_records.fetched == []


@pytest.mark.parametrize(
    ("failure", "reason"),
    [
        (LANE_FAILED, "a measured lane failed"),
        (TIMED_OUT, "the job timed out"),
        (IN_THE_PROBE, "does not show it failed in a task step"),
    ],
    ids=["measured lane", "timed out", "probe"],
)
def test_a_failure_the_rule_does_not_relax_refuses_and_pushes_nothing(
    world, failure, reason
):
    run_id = _baseline_rep_3_failed(world, failure)

    refusal = _refusal(ExperimentRequest(slug=SLUG, repetitions=5), world)

    message = str(refusal.message)
    assert refusal.code == 1
    assert reason in message
    assert f"run {run_id} repetition 3" in message
    assert world.repository.pushes == []


def test_any_candidate_failure_refuses_naming_the_changed_code_rule(world):
    _landed_arm(world, Arm.BASELINE)
    _rep_failed(world, {3: FLAKE_OUTSIDE_THE_MEASURED_LANE}, arm=Arm.CANDIDATE)

    refusal = _refusal(ExperimentRequest(slug=SLUG, repetitions=5), world)

    assert refusal.code == 1
    assert "the candidate's changed code" in str(refusal.message)
    assert world.repository.pushes == []


def test_a_run_whose_record_cannot_be_read_rules_the_slug_out(world):
    run_id = _baseline_rep_3_failed(world)
    world.repetition_records.unreadable.add(run_id)

    refusal = _refusal(ExperimentRequest(slug=SLUG, repetitions=5), world)

    assert refusal.code == 1
    assert "record cannot be read" in str(refusal.message)
    assert world.repository.pushes == []


def test_an_unreachable_record_of_a_failed_run_waits_with_exit_75(world):
    run_id = _baseline_rep_3_failed(world)
    world.repetition_records.unreachable.add(run_id)

    refusal = _refusal(ExperimentRequest(slug=SLUG, repetitions=5), world)

    assert refusal.code == 75
    assert world.repository.pushes == []


@pytest.mark.parametrize(
    "succeeded",
    [False, True],
    ids=[
        "failed again, in the measured lane for all the listing shows",
        "succeeded",
    ],
)
def test_a_run_re_run_on_github_after_its_record_was_read_rules_out(
    world, succeeded
):
    run_id = _baseline_rep_3_failed(world)
    push_with(
        ExperimentRequest(slug=SLUG, repetitions=5, dry_run=True),
        world.ports(),
    )
    world.github.re_run_on_github(run_id, succeeded=succeeded)

    refusal = _refusal(ExperimentRequest(slug=SLUG, repetitions=5), world)

    message = str(refusal.message)
    assert refusal.code == 1
    assert f"run {run_id} (attempt 2 on GitHub)" in message
    assert "re-run on GitHub" in message
    assert world.repository.pushes == []


def test_a_failed_re_run_refuses_naming_both_runs(world):
    first = _rep_failed(world, {3: FLAKE_OUTSIDE_THE_MEASURED_LANE})
    second = _rep_failed(
        world,
        {6: FLAKE_OUTSIDE_THE_MEASURED_LANE},
        attempt=2,
        first=6,
        last=6,
        re_runs=(ReRun(6, 3, first),),
    )
    _landed_arm(world, Arm.CANDIDATE)

    refusal = _refusal(ExperimentRequest(slug=SLUG, repetitions=5), world)

    message = str(refusal.message)
    assert refusal.code == 1
    assert f"run {second} repetition 6" in message
    assert "it was its repetition's one re-run" in message
    assert f"re-running repetition 3 of run {first}" in message
    assert world.repository.pushes == []


def test_a_cancelled_re_run_is_pushed_again_and_not_again_while_pending(
    world,
):
    first = _rep_failed(world, {3: FLAKE_OUTSIDE_THE_MEASURED_LANE})
    re_run = _branch(Arm.BASELINE, 2)
    _seed_attempt(
        world,
        re_run,
        6,
        6,
        conclusion="cancelled",
        record=dataclasses.replace(
            _record_measuring(RELEASE_GUARD), re_runs=(ReRun(6, 3, first),)
        ),
        repetition_jobs=_repetitions(re_run, {6: "cancelled"}),
    )
    _landed_arm(world, Arm.CANDIDATE)

    push_with(ExperimentRequest(slug=SLUG, repetitions=5), world.ports())

    (push,) = world.repository.pushes
    (attempt,) = push
    assert attempt.record.re_runs == (ReRun(7, 3, first),)
    pending = _dry_run(world, repetitions=5)
    assert isinstance(pending, WouldPush)
    assert attempt.branch in pending.awaiting
    assert pending.re_runs == ()


def test_two_owed_set_asides_mark_two_new_repetitions_in_order(world):
    run_id = _rep_failed(
        world,
        {
            4: FLAKE_OUTSIDE_THE_MEASURED_LANE,
            2: FLAKE_OUTSIDE_THE_MEASURED_LANE,
        },
    )
    _landed_arm(world, Arm.CANDIDATE)

    push_with(ExperimentRequest(slug=SLUG, repetitions=5), world.ports())

    (push,) = world.repository.pushes
    (attempt,) = push
    assert attempt.record.re_runs == (ReRun(6, 2, run_id), ReRun(7, 4, run_id))


def test_a_set_aside_beyond_the_new_range_stays_owed(world):
    run_id = _rep_failed(
        world,
        {
            2: FLAKE_OUTSIDE_THE_MEASURED_LANE,
            4: FLAKE_OUTSIDE_THE_MEASURED_LANE,
        },
    )
    _landed_arm(world, Arm.CANDIDATE, last=4)

    push_with(ExperimentRequest(slug=SLUG, repetitions=4), world.ports())

    (push,) = world.repository.pushes
    (attempt,) = push
    assert plan_of(attempt).repetitions == RepetitionRange(6, 6)
    assert attempt.record.re_runs == (ReRun(6, 2, run_id),)


def test_an_eligible_ubuntu_failure_sets_aside_the_passing_macos_job_too(
    world,
):
    branch = _branch(Arm.BASELINE)
    _seed_attempt(
        world,
        branch,
        1,
        1,
        conclusion="failure",
        job="test-unit",
        oses=("macos-latest", "ubuntu-latest"),
        record=_record_measuring(RELEASE_GUARD),
        repetition_jobs=[
            *_repetitions(branch, {1: "success"}, os="macos-latest"),
            *_repetitions(branch, {1: "failure"}, os="ubuntu-latest"),
        ],
    )
    world.fail(Arm.BASELINE, 1)
    run_id = runs_listed_for(world.github)[branch.name]

    outcome = _dry_run(world, arms=(Arm.BASELINE,), repetitions=1)

    assert isinstance(outcome, WouldPush)
    (attempt,) = outcome.attempts
    assert set(plan_of(attempt).os_counts) == {"macos-latest", "ubuntu-latest"}
    assert attempt.record.re_runs == (ReRun(2, 1, run_id),)


def test_a_fourth_eligible_failure_refuses_the_slug(world):
    _rep_failed(
        world, dict.fromkeys(range(1, 5), FLAKE_OUTSIDE_THE_MEASURED_LANE)
    )
    _landed_arm(world, Arm.CANDIDATE)

    refusal = _refusal(ExperimentRequest(slug=SLUG, repetitions=5), world)

    message = str(refusal.message)
    assert refusal.code == 1
    assert "already set aside 3 repetitions" in message
    assert "repetition 4" in message
    assert message.splitlines()[-1].endswith(
        "--measured-lane test:integration:release-guard --repetitions 5"
    )
    assert world.repository.pushes == []


def test_an_eligible_failure_in_an_arm_that_met_its_target_is_not_re_run(
    world,
):
    _rep_failed(world, {3: FLAKE_OUTSIDE_THE_MEASURED_LANE}, last=6)
    _landed_arm(world, Arm.CANDIDATE, last=4)
    progress = RecordedProgress()

    push_with(
        ExperimentRequest(slug=SLUG, repetitions=5), world.ports(progress)
    )

    (push,) = world.repository.pushes
    (attempt,) = push
    assert attempt.branch.arm is Arm.CANDIDATE
    assert attempt.record.re_runs == ()
    assert _lines_starting(progress, "set aside: baseline rep 3")


def _macos_measuring(**changes) -> ExperimentRequest:
    return _macos_request(measured_lanes=MEASURING_RELEASE_GUARD, **changes)


def _first_baseline_attempt_fails(
    world: World, failure: RepetitionFailure = FLAKE_OUTSIDE_THE_MEASURED_LANE
) -> None:
    _at_peak(world)
    world.default_script = RunScript()
    world.run_scripts[_attempt(Arm.BASELINE, 1).name] = RunScript(
        conclusion="failure"
    )
    world.fail(Arm.BASELINE, 1, os="macos-latest", failure=failure)


def test_a_push_waiting_on_the_run_re_runs_once_it_completes(world):
    _first_baseline_attempt_fails(world)
    progress = RecordedProgress()

    push_with(_macos_measuring(repetitions=2), world.ports(progress))

    failed_run = runs_listed_for(world.github)[_attempt(Arm.BASELINE, 1).name]
    markings = [
        (attempt.branch, attempt.record.re_runs)
        for push in world.repository.pushes
        for attempt in push
        if attempt.record.re_runs
    ]
    assert markings == [(_attempt(Arm.BASELINE, 2), (ReRun(2, 1, failed_run),))]
    assert len(_lines_starting(progress, "set aside: baseline rep 1")) == 1


def _re_run_fails_too(world: World) -> RepetitionFailure:
    world.run_scripts[_attempt(Arm.BASELINE, 2).name] = RunScript(
        conclusion="failure"
    )
    return world.fail(Arm.BASELINE, 2, os="macos-latest")


@pytest.mark.parametrize(
    ("failure", "failing", "reason"),
    [
        (LANE_FAILED, _attempt(Arm.BASELINE, 1), "a measured lane failed"),
        (TIMED_OUT, _attempt(Arm.BASELINE, 1), "the job timed out"),
        (None, _attempt(Arm.CANDIDATE, 1), "the candidate's changed code"),
        (
            FLAKE_OUTSIDE_THE_MEASURED_LANE,
            _attempt(Arm.BASELINE, 2),
            "it was its repetition's one re-run",
        ),
    ],
    ids=["measured lane", "timed out", "candidate", "re-run"],
)
def test_a_push_waiting_on_a_run_that_must_rule_the_slug_out_stops_with_exit_1(
    world, failure, failing, reason
):
    if failure is None:
        _at_peak(world)
        world.default_script = RunScript()
        world.run_scripts[failing.name] = RunScript(conclusion="failure")
        world.fail(Arm.CANDIDATE, 1, os="macos-latest")
    else:
        _first_baseline_attempt_fails(world, failure)
    if failing == _attempt(Arm.BASELINE, 2):
        _re_run_fails_too(world)

    refusal = _refusal(_macos_measuring(), world)

    assert refusal.code == 1
    assert reason in str(refusal.message)
    assert _pushed(world)[-1][0] == failing.name


def test_a_set_aside_is_reported_once_per_command(world):
    _first_baseline_attempt_fails(world)
    progress = RecordedProgress()

    push_with(_macos_measuring(repetitions=3), world.ports(progress))

    assert len(_pushed(world)) > 3
    assert len(_lines_starting(progress, "set aside:")) == 1


def test_set_aside_attempts_count_toward_the_landing_streak(world):
    _first_baseline_attempt_fails(world)
    world.default_script = RunScript(
        conclusion="failure", other_repetitions="skipped"
    )

    refusal = _refusal(_macos_measuring(), world)

    assert refusal.code == 1
    assert "3 attempts in a row" in str(refusal.message)
    assert _pushed(world) == _single_repetitions(
        (Arm.BASELINE, 1, 1), (Arm.BASELINE, 2, 2), (Arm.BASELINE, 3, 3)
    )


def _baseline_failed_in_flight(world: World, arm: Arm = Arm.BASELINE) -> int:
    branch = _attempt(arm, 1)
    _seed_in_flight(
        world,
        branch,
        1,
        2,
        RunScript(conclusion="failure"),
        record=_record_measuring(RELEASE_GUARD),
        repetition_jobs=[
            repetition_job(
                branch, "macos-latest", 1, job_id=11, conclusion="failure"
            ),
            repetition_job(
                branch,
                "macos-latest",
                2,
                job_id=12,
                status="in_progress",
                conclusion=None,
            ),
        ],
    )
    world.fail(arm, 1, os="macos-latest")
    return runs_listed_for(world.github)[branch.name]


def test_a_failure_in_a_run_in_flight_is_held_until_the_run_completes(world):
    run_id = _baseline_failed_in_flight(world)
    world.default_script = RunScript()
    progress = RecordedProgress()

    push_with(_macos_measuring(repetitions=2), world.ports(progress))

    held = (
        f"held: baseline rep 1 failed in run {run_id}, still in progress; "
        "judged once the run completes"
    )
    assert progress.lines.index(held) < progress.lines.index(
        next(iter(_lines_starting(progress, "set aside: baseline rep 1")))
    )
    assert any(
        attempt.record.re_runs == (ReRun(3, 1, run_id),)
        for push in world.repository.pushes
        for attempt in push
    )


def test_a_dry_run_with_a_held_failure_reports_the_hold(world):
    run_id = _baseline_failed_in_flight(world)
    progress = RecordedProgress()

    outcome = push_experiment(
        _macos_measuring(repetitions=2, dry_run=True), world.ports(progress)
    )

    assert isinstance(outcome, WouldPush)
    assert [attempt.branch.arm for attempt in outcome.attempts] == [
        Arm.CANDIDATE
    ]
    assert _attempt(Arm.BASELINE, 1) in outcome.awaiting
    assert _lines_starting(
        progress, f"held: baseline rep 1 failed in run {run_id}"
    )


def test_a_candidate_failure_in_a_run_in_flight_refuses_at_once(world):
    run_id = _baseline_failed_in_flight(world, arm=Arm.CANDIDATE)

    refusal = _refusal(_macos_measuring(repetitions=2), world)

    assert refusal.code == 1
    assert "the candidate's changed code" in str(refusal.message)
    assert f"gh run cancel {run_id}" in str(refusal.message)
    assert world.repository.pushes == []


def test_the_set_aside_repetition_takes_no_room_under_the_cap(world):
    run_id = _rep_failed(world, {15: FLAKE_OUTSIDE_THE_MEASURED_LANE}, last=15)
    for number in (*range(1, 13), 16):
        world.repetition_records.figures[Arm.BASELINE, number] = (
            BEYOND_EVERY_CLASS
        )
    _landed_arm(world, Arm.CANDIDATE)
    world.default_script = RunScript(polls_in_progress=0)

    push_with(ExperimentRequest(slug=SLUG), world.ports())
    report = push_with(ExperimentRequest(slug=SLUG), world.ports())

    (push,) = world.repository.pushes
    (attempt,) = push
    assert attempt.record.re_runs == (ReRun(16, 15, run_id),)
    assert report.startswith("cap reached (15 per arm)")
