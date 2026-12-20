import copy
import threading
from datetime import timedelta

import pytest
from invoke import Exit

from tasks.ci_experiment.api_requests import API_REQUEST_LIMIT
from tasks.ci_experiment.branches import Arm, ExperimentBranch
from tasks.ci_experiment.budget import BudgetLimit
from tasks.ci_experiment.commands import push_with
from tasks.ci_experiment.design import CachePolicy, ExperimentDesign
from tasks.ci_experiment.gate_job import GATE_JOB_ID, gate_job_name
from tasks.ci_experiment.generator import experiment_workflow
from tasks.ci_experiment.guard import GuardRule
from tasks.ci_experiment.history import ExperimentRecord
from tasks.ci_experiment.push import (
    ExperimentRequest,
    NothingToPush,
    PushedPaired,
    WouldPush,
    push_experiment,
)
from tasks.ci_experiment.run_plan import (
    EXPERIMENT_WORKFLOW_PATH,
    ExperimentRunPlan,
    RepetitionRange,
)
from tasks.ci_experiment.workflow import Workflow
from tests.unit.tasks.ci_experiment.actions_api import (
    experiment_run_record,
    job_record,
    run_record,
)
from tests.unit.tasks.ci_experiment.push_world import (
    MAIN_TEXT,
    MARKER_STEP,
    NOW,
    PUBLISH,
    PUBLISH_POLICIES,
    RecordedProgress,
    World,
    candidate_pipeline,
)

SLUG = "aa-check-cli"
FIRST_PUSH = ExperimentRequest(
    slug=SLUG,
    base="base",
    candidate="candidate",
    job="check-cli",
    oses=("ubuntu-latest",),
)


@pytest.fixture
def world(tmp_path):
    return World(tmp_path)


def _branch(arm: Arm, attempt: int = 1, slug: str = SLUG) -> ExperimentBranch:
    return ExperimentBranch(slug, arm, attempt)


def _workflow_of(world: World, branch: ExperimentBranch) -> Workflow:
    attempt = world.repository.remote[branch.name]
    return Workflow.load(
        world.repository.commits[attempt.commit].files[EXPERIMENT_WORKFLOW_PATH]
    )


def _generated(
    branch: ExperimentBranch,
    first: int,
    last: int,
    *,
    pipeline: str = MAIN_TEXT,
    job: str = "check-cli",
    oses: tuple[str, ...] = ("ubuntu-latest",),
) -> str:
    return experiment_workflow(
        Workflow.load(pipeline),
        Workflow.load(MAIN_TEXT),
        ExperimentDesign(
            branch=branch,
            job_id=job,
            oses=oses,
            repetitions=RepetitionRange(first, last),
            max_parallel=2,
            timeout_minutes=60,
            cache_policy=CachePolicy.RESTORE_ONLY,
        ),
    ).dump()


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
    world.github.workflows[f"{1:040x}"] = _generated(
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
    assert gate["steps"][0]["uses"] == main_checkout


def test_an_experiment_workflow_in_an_arms_tree_is_refused(world):
    rogue = _generated(_branch(Arm.CANDIDATE), 1, 5)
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


def _breaking(rule: GuardRule) -> str:
    branch = _branch(Arm.CANDIDATE)
    if rule is GuardRule.CANNOT_BE_READ:
        return "jobs: [unclosed\n"
    workflow = Workflow.load(_generated(branch, 1, 5))
    document = copy.deepcopy(workflow.document)
    job = document["jobs"]["check-cli"]
    if rule is GuardRule.RELEASES:
        job["permissions"] = {"contents": "write"}
    elif rule is GuardRule.DECLARES_AN_ENVIRONMENT:
        job["environment"] = "publish"
    elif rule is GuardRule.REFERENCES_A_SECRET:
        job["env"] = {"TOKEN": "${{ secrets.OTHER }}"}
    elif rule is GuardRule.CAN_WRITE_OTHER_CACHES:
        job["permissions"] = {"contents": "read", "actions": "write"}
    elif rule is GuardRule.GRANTS_UNNEEDED_WRITE:
        job["permissions"] = {"contents": "read", "pages": "write"}
    elif rule is GuardRule.SAVES_OUTSIDE_THE_PREFIX:
        job["steps"].append(
            {
                "uses": "actions/cache/save@" + "0" * 40,
                "with": {"path": "x", "key": "outside"},
            }
        )
    elif rule is GuardRule.TRIGGERS_BEYOND_EXPERIMENT_PUSHES:
        document["on"]["workflow_dispatch"] = None
    elif rule is GuardRule.BYPASSES_THE_GATE:
        del job["needs"]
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


def _real_run_lately_active(world: World) -> ExperimentRequest:
    world.github.runs.append(
        run_record(1, "completed", NOW - timedelta(minutes=5))
    )
    return MACOS_PUSH


def _unreadable_sibling(world: World) -> ExperimentRequest:
    _sibling(world, 1, "in_progress", "unreadable")
    return FIRST_PUSH


def _a_day_of_runs(world: World) -> ExperimentRequest:
    for run_id in range(1, 24):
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
        _generated(ExperimentBranch("other", Arm.BASELINE, 1), 1, 1),
    )
    return FIRST_PUSH


def _three_macos_hours_used(world: World) -> ExperimentRequest:
    started = NOW - timedelta(hours=4)
    world.github.runs.append(
        experiment_run_record(
            1,
            "completed",
            started,
            updated_at=NOW - timedelta(hours=1),
            branch="ci-experiment/old/baseline/1",
        )
    )
    world.github.jobs[1] = [
        job_record(
            "completed",
            ["macos-latest"],
            started,
            started_at=started,
            completed_at=started + timedelta(hours=3),
        )
    ]
    return MACOS_PUSH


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
    BudgetLimit.MACOS_CONCURRENCY: _real_run_lately_active,
    BudgetLimit.EXPERIMENT_CONCURRENCY: _unreadable_sibling,
    BudgetLimit.DAILY_RUNS: _a_day_of_runs,
    BudgetLimit.RUNS_IN_FLIGHT: _one_run_in_flight,
    BudgetLimit.DAILY_MACOS_JOB_HOURS: _three_macos_hours_used,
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


def _requests_a_first_push_makes(tmp_path) -> int:
    rehearsal = World(tmp_path / "rehearsal")
    push_with(FIRST_PUSH, rehearsal.ports())
    return rehearsal.request_count()


def _seed_requests(world: World, count: int) -> None:
    for _ in range(count):
        world.record.reserve()


def test_reaching_the_request_limit_exactly_pushes_and_leaves_runs_pending(
    world, tmp_path
):
    whole_push = _requests_a_first_push_makes(tmp_path)
    listing = 2
    _seed_requests(world, API_REQUEST_LIMIT - (whole_push - listing))

    report = push_with(FIRST_PUSH, world.ports())

    assert len(world.repository.pushes) == 1
    assert "pending" in report
    assert "leaves the hour at" in report
    assert _push_lock_is_free(world)


def test_one_request_past_the_limit_pushes_nothing(world, tmp_path):
    whole_push = _requests_a_first_push_makes(tmp_path)
    listing = 2
    _seed_requests(world, API_REQUEST_LIMIT - (whole_push - listing) + 1)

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
) -> str:
    pipeline = MAIN_TEXT if branch.arm is Arm.BASELINE else candidate_pipeline()
    commit = world.seed(
        branch,
        _generated(branch, first, last, pipeline=pipeline),
        pushed_at=NOW - pushed_ago,
        tree_from=tree_from,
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
            assert waiting.wait(timeout=30)

    world.time.on_sleep.append(start_once)


def test_a_second_command_waits_for_the_lock_and_sees_the_first_ones_pushes(
    world,
):
    for arm in Arm:
        world.github.unlisted_polls[_branch(arm).name] = 2
    thread, result, waiting = _second_command(world, FIRST_PUSH)
    _start_on_first_poll(world, thread, waiting)

    push_with(FIRST_PUSH, world.ports())
    thread.join(timeout=30)

    assert "waiting for the push lock of atomicinnovation/accelerator" in (
        result["progress"].lines
    )
    assert "target of 5" in result["report"]
    assert len(world.repository.pushes) == 1


def test_a_second_commands_pre_check_counts_the_first_ones_runs(world):
    for arm in Arm:
        world.github.unlisted_polls[_branch(arm).name] = 2
    thread, result, waiting = _second_command(
        world, ExperimentRequest(slug=SLUG, repetitions=7)
    )
    _start_on_first_poll(world, thread, waiting)

    push_with(FIRST_PUSH, world.ports())
    thread.join(timeout=30)

    refusal = result["refusal"]
    assert refusal.code == 75
    assert "4 against a limit of 2 experiment runs in flight" in str(
        refusal.message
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
    (timedelta(hours=2), {"conclusion": "failure", "gate": "success"}),
]


def test_landed_repetitions_follow_each_attempts_run(world):
    for attempt, (pushed_ago, run) in enumerate(LANDING_STATES, start=1):
        branch = _branch(Arm.CANDIDATE, attempt)
        commit = world.seed(
            branch,
            _generated(branch, attempt, attempt, pipeline=candidate_pipeline()),
            pushed_at=NOW - pushed_ago,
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
    ).repetitions == RepetitionRange(8, 11)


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
    assert "0h00m macOS job-hours" in report
    for limit in BudgetLimit:
        assert limit in report


def test_push_experiment_names_its_outcome(world):
    assert isinstance(push_experiment(FIRST_PUSH, world.ports()), PushedPaired)
    assert isinstance(push_experiment(FIRST_PUSH, world.ports()), NothingToPush)
    assert isinstance(
        push_experiment(
            ExperimentRequest(slug=SLUG, repetitions=6, dry_run=True),
            world.ports(),
        ),
        WouldPush,
    )
