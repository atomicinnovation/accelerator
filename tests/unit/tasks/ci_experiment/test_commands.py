from pathlib import Path

import pytest
from invoke import Exit

from tasks.ci_experiment.branches import SLUG_PATTERN
from tasks.ci_experiment.commands import generate_with
from tasks.ci_experiment.workflow import Workflow

REPO_ROOT = Path(__file__).resolve().parents[4]
MAIN = Workflow.load((REPO_ROOT / ".github/workflows/main.yml").read_text())


def _generate(**options) -> str:
    chosen = {
        "slug": "probe",
        "arm": "baseline",
        "attempt": 1,
        "job": "test-unit",
        "oses": ["ubuntu-latest"],
        "first_repetition": 1,
        "last_repetition": 5,
        "max_parallel": None,
        "timeout_minutes": 60,
    } | options
    return generate_with(MAIN, **chosen)


def test_generate_refuses_a_timeout_for_a_job_that_sets_its_own():
    with pytest.raises(Exit) as refused:
        _generate(job="test-visual-regression", timeout_minutes=45)

    assert refused.value.code == 1
    assert "timeout-minutes: 20" in str(refused.value.message)


def _strategy(text: str, job: str) -> dict:
    return Workflow.load(text).document["jobs"][job]["strategy"]


def test_generating_prints_the_workflow_for_every_os_given():
    text = _generate(oses=["ubuntu-latest", "macos-latest"])

    assert _strategy(text, "test-unit")["matrix"]["os"] == [
        "ubuntu-latest",
        "macos-latest",
    ]
    assert Workflow.load(text).document["run-name"] == (
        "probe / baseline / attempt 1"
    )


def test_generating_writes_the_repetition_range_given():
    text = _generate(first_repetition=6, last_repetition=7)

    assert _strategy(text, "test-unit")["matrix"]["rep"] == [6, 7]


@pytest.mark.parametrize(
    ("oses", "max_parallel"),
    [(["ubuntu-latest"], 2), (["ubuntu-latest", "macos-latest"], 1)],
)
def test_without_a_max_parallel_the_default_for_the_oses_applies(
    oses, max_parallel
):
    text = _generate(oses=oses)

    assert _strategy(text, "test-unit")["max-parallel"] == max_parallel


def test_a_max_parallel_given_is_used():
    text = _generate(max_parallel=4)

    assert _strategy(text, "test-unit")["max-parallel"] == 4


@pytest.mark.parametrize(
    ("options", "named"),
    [
        ({"job": "release", "oses": ["macos-latest"]}, ["release", "publish"]),
        ({"slug": "Probe"}, [SLUG_PATTERN]),
        ({"arm": "control"}, ["control"]),
        ({"attempt": 0}, ["attempt 0"]),
        ({"first_repetition": 0}, ["0"]),
        ({"oses": ["windows-latest"]}, ["windows-latest"]),
        ({"oses": []}, ["--os"]),
    ],
)
def test_a_refused_generation_exits_1_naming_the_cause(options, named):
    with pytest.raises(Exit) as refused:
        _generate(**options)

    assert refused.value.code == 1
    assert all(name in str(refused.value.message) for name in named)


def _all_refusal_classes() -> set[type]:
    import importlib
    import pkgutil

    import tasks.ci_experiment as package
    from tasks.ci_experiment.refusals import (
        ChangeRequiredError,
        ExperimentRefusedError,
        GhRequestError,
        TransientRefusalError,
    )

    for module in pkgutil.iter_modules(package.__path__):
        importlib.import_module(f"tasks.ci_experiment.{module.name}")
    found: set[type] = set()
    pending = [ExperimentRefusedError]
    while pending:
        for subclass in pending.pop().__subclasses__():
            found.add(subclass)
            pending.append(subclass)
    return found - {ChangeRequiredError, TransientRefusalError, GhRequestError}


def _refusals() -> dict[type, object]:
    import dataclasses
    from datetime import UTC, datetime, timedelta

    from tasks.ci_experiment import (
        admission,
        api_requests,
        branches,
        budget,
        cache_quota,
        calibration_runs,
        commands,
        failed_repetitions,
        failure_policy,
        generator,
        github_repository,
        guard,
        history,
        measured_lanes,
        publish_policy,
        push,
        refusals,
        repetition_records,
        run_plan,
        runs,
        schedule,
        speed_class_counts,
        top_up,
        vcs,
    )
    from tasks.ci_experiment.design import CachePolicy
    from tasks.ci_experiment.gate_reasons import GateReason
    from tasks.ci_experiment.history import ExperimentRecord
    from tasks.ci_experiment.workflow import Step
    from tasks.shared.ci_timing.record import NotReportedReason
    from tasks.shared.ci_timing.speed_classes import (
        UncalibratedClassification,
    )
    from tasks.shared.ci_timing.stratum import Stratum

    branch = branches.ExperimentBranch("s", branches.Arm.BASELINE, 1)
    attempt = vcs.AttemptCommit(
        branch, "b", "b", "", ExperimentRecord("b", "b", "c")
    )
    request = push.ExperimentRequest(slug="s")
    reasons = runs.GateReasons(
        (
            (GateReason(guard.GuardRule.RELEASES), "first reason"),
            (GateReason(budget.BudgetLimit.DAILY_RUNS), "second reason"),
        ),
        omitted=0,
    )
    unreadable = REPO_ROOT / "pyproject.toml"
    moment = datetime(2026, 12, 20, tzinfo=UTC)
    in_flight = runs.InFlightRun(7, "in_progress")
    run = runs.AttemptRun(
        7,
        "completed",
        "cancelled",
        runs.AttemptRunState.CANCELLED,
        runs.RunJobs.of(()),
    )
    plan = run_plan.ExperimentRunPlan(
        job_id="test-unit",
        os_counts={"macos-latest": 1},
        max_parallel=1,
        timeout_minutes=15,
        repetitions=run_plan.RepetitionRange(1, 1),
    )
    unmeasured = history.PushedAttempt(
        branch=branch,
        commit="0" * 40,
        plan=plan,
        record=ExperimentRecord("b", "b", "c"),
        pushed_at=moment,
        cache_policy=CachePolicy.RESTORE_ONLY,
        continues_past_a_failed_task=True,
    )
    measuring = dataclasses.replace(
        unmeasured,
        record=ExperimentRecord(
            "b",
            "b",
            "c",
            measured_lanes=measured_lanes.MeasuredLanes.of(
                ["test:integration:release-guard"]
            ),
        ),
    )
    cancelled_job = history.RepetitionJob(
        "s / baseline / macos-latest / rep 1", "cancelled"
    )
    instances = [
        admission.BaseNotOnMainError("b"),
        admission.CandidateNotOnBaseError("c", "b"),
        admission.GateTouchedError("uv.lock", attempt),
        admission.BaseLacksTheGateError("b"),
        admission.BaseCannotJudgeMeasuredLanesError("b"),
        admission.HarnessDiffersError("budget", "b"),
        budget.BudgetBreachedError(
            [
                budget.BudgetBreach(budget.BudgetLimit.DAILY_RUNS, "first"),
                budget.BudgetBreach(budget.BudgetLimit.BUSY_PIPELINE, "second"),
            ]
        ),
        api_requests.ApiRequestLimitReachedError(
            1000, 1000, datetime(2026, 12, 20, tzinfo=UTC)
        ),
        api_requests.ApiRequestRecordUnreadableError(unreadable, "bad"),
        branches.InvalidSlugError("S"),
        branches.UnknownArmError("x"),
        branches.InvalidAttemptError(0),
        branches.NotAnExperimentBranchError("main"),
        history.RepeatedAttemptError(branch),
        history.MeasuredLanesDisagreeError([unmeasured, measuring]),
        history.ReRunOutsideItsAttemptError(
            history.ReRun(6, 3, 7), run_plan.RepetitionRange(1, 5)
        ),
        failed_repetitions.UnmatchedReRunError(branch, history.ReRun(2, 1, 7)),
        failed_repetitions.RepetitionRulesOutTheSlugError(
            [
                failed_repetitions.RuledOut(
                    failed_repetitions.FailureInFlight(
                        attempt=branch,
                        repetition=1,
                        run_id=7,
                        jobs=(cancelled_job,),
                        re_run_of=None,
                    ),
                    (failed_repetitions.RuleOutReason.TIMED_OUT,),
                )
            ],
            lambda failed: "start again",
        ),
        measured_lanes.UnknownMeasuredLaneError(["test:integration:x"]),
        history.FailedRepetitionError(
            [
                history.AttemptRepetitions(
                    branch=branch,
                    run_id=7,
                    run_in_flight=False,
                    outcomes=(
                        history.ReasonedOutcome(
                            1,
                            history.RepetitionStanding.FAILED,
                            (
                                history.RepetitionJob(
                                    "s / baseline / macos-latest / rep 1",
                                    "failure",
                                ),
                            ),
                        ),
                    ),
                )
            ],
            lambda failed: "start again",
        ),
        github_repository.NotAGitHubRemoteError("x"),
        generator.PublishingJobRefusedError("release", "release"),
        generator.UnsupportedJobError("ci-passed", "needs all", ["check-cli"]),
        generator.UnsupportedOsError("check-cli", "macos", ["ubuntu"]),
        generator.MacVmRefusedError("check-cli", "accelerator-mac-vm-1-unit"),
        generator.UnsupportedCacheStepError("check-cli", Step({"uses": "x"})),
        generator.CpuCountsNotReportedError("check-cli"),
        generator.RunnerSpeedNotProbedError("check-cli"),
        generator.JobTokenNotWithdrawnError(
            "check-cli", Step({"name": "Install dependencies"})
        ),
        generator.TimeoutSetByTheJobError("test-visual-regression", 20, 45),
        guard.GuardViolatedError(
            [
                guard.GuardFinding(guard.GuardRule.RELEASES, "first"),
                guard.GuardFinding(guard.GuardRule.CANNOT_BE_READ, "second"),
            ]
        ),
        publish_policy.PublishPolicyLoosenedError("it is gone"),
        refusals.RunPlanUnreadableError("bad"),
        refusals.GhRequestFailedError("gh api x", "HTTP 502", 502),
        refusals.GhRequestRejectedError("gh api x", "HTTP 404", 404),
        vcs.RevisionUnresolvableError("x", "missing"),
        vcs.JjFailedError(["log"], "broken"),
        vcs.JjTimedOutError(["log"], timedelta(minutes=2)),
        vcs.RemoteUnreachableError(["git", "push"], "offline"),
        vcs.RemoteRefusedError(["git", "push"], "rejected"),
        vcs.PartialPushError([branch]),
        vcs.AttemptUnreadableError("b", "no record"),
        schedule.RunNotFoundError([branch], "resume"),
        schedule.RunOverdueError(
            in_flight,
            schedule.AwaitedAttempt(branch, moment, plan, in_flight.id),
            "resume",
        ),
        runs.RunCancelledError(run, branch, "resume"),
        runs.RunFailedToStartError(run, branch),
        push.SingleRepetitionsPausedError(
            push.PushedSingleRepetitions(
                attempts=(attempt,),
                awaited=(),
                landed_besides_awaited={},
                attempts_remain=True,
                start_again=lambda failed: "start again",
                policy=failure_policy.RefuseEveryFailure(),
                pending_because="the limit",
            ),
            request,
        ),
        push.RunnerShortageError(
            push.CancellationStreak(
                (
                    (
                        history.AttemptRepetitions(
                            branch=branch,
                            run_id=7,
                            run_in_flight=False,
                            outcomes=(
                                history.ReasonedOutcome(
                                    1,
                                    history.RepetitionStanding.CANCELLED,
                                    (cancelled_job,),
                                ),
                            ),
                        ),
                    ),
                )
                * 2
            ),
            request,
        ),
        run_plan.InvalidRepetitionRangeError(2, 1),
        runs.GateReachedNoVerdictError(1),
        runs.AttemptRejectedError(reasons, {}),
        runs.AttemptRejectedTransientlyError(reasons, {}),
        push.UnknownSlugError("s"),
        push.ConflictingSettingError("job", "check-cli", request),
        push.PartialPairError([branch], request),
        push.ArmPipelineUnreadableError("b", "missing"),
        push.BegunStoppingAtTheFirstFailedTaskError("s"),
        commands.WorkingCopyPipelineUnreadableError("missing"),
        calibration_runs.NotAnAaExperimentError("b", "base", "candidate"),
        calibration_runs.RunNotInExperimentError(7, "s", {8}),
        calibration_runs.RunsRequiredOfflineError(),
        push.NoRoomToSaveError(
            cache_quota.RepositoryCacheUsage(251, 250), request
        ),
        cache_quota.QuotaTrimInterruptedError(
            [], refusals.GhRequestRejectedError("gh api x", "HTTP 403", 403)
        ),
        cache_quota.QuotaTrimInterruptedTransientlyError(
            [], refusals.GhRequestFailedError("gh api x", "HTTP 502", 502)
        ),
        top_up.RepetitionsCannotBePlacedError(
            speed_class_counts.UnplaceableRepetitions(
                stratum=Stratum.of_runner_os("ubuntu-latest"),
                arm=branches.Arm.BASELINE,
                count=5,
                reason=NotReportedReason.NO_RUNNER_SPEED_LINE,
                remedy=speed_class_counts.remedy_for(
                    NotReportedReason.NO_RUNNER_SPEED_LINE,
                    UncalibratedClassification(),
                ),
            ),
            "resume",
        ),
        push.RepetitionsNotLandingError(branches.Arm.BASELINE, request),
        repetition_records.RepetitionRecordsUnreachableError(7, "HTTP 502"),
        repetition_records.RepetitionRecordsUnreadableError(7, "no copy"),
        repetition_records.SignaturesUnreadableError("bad TOML"),
        repetition_records.CalibrationUnreadableError("bad TOML"),
    ]
    return {type(instance): instance for instance in instances}


def test_every_refusal_class_is_exercised_by_the_exit_code_test():
    assert set(_refusals()) == _all_refusal_classes()


@pytest.mark.parametrize(
    "refusal",
    list(_refusals().values()),
    ids=lambda refusal: type(refusal).__name__,
)
def test_a_refused_push_exits_by_the_class_of_its_refusal(monkeypatch, refusal):
    from tasks.ci_experiment import commands
    from tasks.ci_experiment.push import ExperimentRequest
    from tasks.ci_experiment.refusals import TransientRefusalError

    def refuse(request, ports):
        raise refusal

    monkeypatch.setattr(commands, "push_experiment", refuse)

    with pytest.raises(Exit) as refused:
        commands.push_with(ExperimentRequest(slug="s"), ports=None)

    transient = isinstance(refusal, TransientRefusalError)
    assert refused.value.code == (75 if transient else 1)
    message = str(refused.value.message)
    for reason in getattr(refusal, "reasons", []):
        assert reason[1] in message
    assert message == str(refusal)


def test_every_task_value_is_an_option():
    import inspect

    from tasks.ci_experiment.commands import generate, push, quota, runs

    for task in (generate, push, quota, runs):
        parameters = inspect.signature(task.body).parameters.values()
        positional = [
            parameter.name
            for parameter in parameters
            if parameter.name != "context"
            and parameter.default is inspect.Parameter.empty
        ]
        assert positional == [], task.name


@pytest.mark.parametrize("missing", ["slug", "arm", "attempt", "job"])
def test_generating_without_a_required_option_names_it(missing):
    from invoke import Context

    from tasks.ci_experiment.commands import generate

    options = {
        "slug": "probe",
        "arm": "baseline",
        "attempt": 1,
        "job": "test-unit",
        "os_": ["ubuntu-latest"],
    }
    del options[missing]

    with pytest.raises(Exit) as refused:
        generate.body(Context(), **options)

    assert refused.value.code == 1
    assert f"--{missing}" in str(refused.value.message)


@pytest.mark.parametrize(
    "written",
    [None, b"jobs: [unclosed\n", b"- a list\n", b"\xff\xfe"],
    ids=["missing", "not YAML", "not a mapping", "not UTF-8"],
)
def test_generate_refuses_a_working_copy_pipeline_it_cannot_read(
    monkeypatch, tmp_path, written
):
    from invoke import Context

    from tasks.ci_experiment import commands

    pipeline = tmp_path / "main.yml"
    if written is not None:
        pipeline.write_bytes(written)
    monkeypatch.setattr(commands, "PIPELINE", pipeline)

    with pytest.raises(Exit) as refused:
        commands.generate.body(
            Context(),
            slug="probe",
            arm="baseline",
            attempt=1,
            job="test-unit",
            os_=["ubuntu-latest"],
        )

    assert refused.value.code == 1
    assert str(pipeline) in str(refused.value.message)


def test_every_task_parameter_has_help_text():
    import inspect

    from tasks.ci_experiment.commands import generate, push, quota, runs

    for task in (generate, push, quota, runs):
        parameters = set(inspect.signature(task.body).parameters) - {"context"}
        assert parameters == set(task.help), task.name


def _runs_world(tmp_path):
    from datetime import timedelta

    from tasks.ci_experiment.branches import Arm, ExperimentBranch
    from tasks.ci_experiment.gate_job import gate_job_name
    from tests.unit.tasks.ci_experiment.push_world import (
        NOW,
        World,
        generated_workflow,
        repetition_job,
    )

    world = World(tmp_path)
    candidate = ExperimentBranch("aa-check-cli", Arm.CANDIDATE, 1)
    candidate_jobs = [
        repetition_job(
            candidate,
            "ubuntu-latest",
            repetition,
            job_id=repetition,
            conclusion=conclusion,
        )
        for repetition, conclusion in (
            (1, "success"),
            (2, "success"),
            (3, "success"),
            (4, "cancelled"),
        )
    ]
    attempts = [
        (Arm.BASELINE, 1, (1, 5), {"conclusion": "success"}),
        (Arm.BASELINE, 2, (6, 7), {"conclusion": "failure", "gate": "failure"}),
        (
            Arm.CANDIDATE,
            1,
            (1, 5),
            {
                "conclusion": "failure",
                "gate": "success",
                "repetitions": candidate_jobs,
            },
        ),
        (
            Arm.CANDIDATE,
            2,
            (6, 7),
            {"conclusion": "failure", "gate": "failure"},
        ),
        (Arm.CANDIDATE, 3, (8, 9), None),
    ]
    for arm, number, (first, last), run in attempts:
        branch = ExperimentBranch("aa-check-cli", arm, number)
        commit = world.seed(
            branch,
            generated_workflow(branch, first, last),
            pushed_at=NOW - timedelta(minutes=1),
        )
        if run is not None:
            world.github.start_run(
                branch.name,
                commit,
                status="completed",
                conclusion=run["conclusion"],
                gate_conclusion=run.get("gate"),
                gate_name=gate_job_name(branch),
                repetition_jobs=run.get("repetitions", ()),
            )
    return world


def test_runs_lists_each_attempt_then_each_arms_landed_repetitions(tmp_path):
    from tasks.ci_experiment.budget import BudgetLimit
    from tasks.ci_experiment.commands import runs_with
    from tasks.ci_experiment.gate_reasons import GateReason

    world = _runs_world(tmp_path)
    reason = GateReason(BudgetLimit.DAILY_RUNS)
    rejected = world.github.runs[1]
    world.github.annotations[int(rejected["id"]) * 10] = [
        {
            "annotation_level": "failure",
            "title": reason.title,
            "message": f"{reason.text}: 61 against a limit of 60",
        }
    ]

    lines = runs_with(
        "aa-check-cli",
        attempt_branches=world.repository,
        run_tracker=world.ports().run_tracker,
        repetition_records=world.repetition_records,
        now=world.time.now,
    ).splitlines()

    candidate_1 = lines.pop(2)
    assert candidate_1.startswith(
        "ci-experiment/aa-check-cli/candidate/1 reps 1-5 1003 completed "
        "failure; 3 of 5 repetitions landed; not landed: "
    )
    for repetition, reason in ((4, "cancelled"), (5, "missing")):
        job = f"aa-check-cli / candidate / ubuntu-latest / rep {repetition}"
        assert f"rep {repetition} {reason} ({job})" in candidate_1
    assert lines == [
        "ci-experiment/aa-check-cli/baseline/1 reps 1-5 1001 completed success",
        "ci-experiment/aa-check-cli/baseline/2 reps 6-7 1002 completed "
        "failure DAILY_RUNS",
        "ci-experiment/aa-check-cli/candidate/2 reps 6-7 1004 completed "
        "failure NO_VERDICT",
        "ci-experiment/aa-check-cli/candidate/3 reps 8-9 no run yet",
        "baseline: 5 landed repetitions",
        "candidate: 3 landed repetitions and 2 pending",
    ]
    assert world.request_count() == 5 + 3 + 2


def test_runs_lists_a_top_up_also_named_on_git_once(
    tmp_path, monkeypatch, experiment_templates
):
    from tasks.ci_experiment.commands import runs_with
    from tests.unit.tasks.ci_experiment.jj_experiment import (
        a_top_up_also_named_on_git,
    )
    from tests.unit.tasks.shared.build_measurement.repositories import (
        isolate,
    )

    isolate(monkeypatch, tmp_path)
    topped_up = a_top_up_also_named_on_git(tmp_path, experiment_templates)
    ports = topped_up.ports()

    lines = runs_with(
        topped_up.slug,
        attempt_branches=ports.attempt_branches,
        run_tracker=ports.run_tracker,
        repetition_records=ports.repetition_records,
        now=ports.now,
    ).splitlines()

    assert topped_up.top_up_bookmarks() == (
        topped_up.top_up_named_on_origin_and_git()
    )
    assert lines == [
        "ci-experiment/aa-check/candidate/1 reps 1-5 1001 completed success",
        "ci-experiment/aa-check/candidate/2 reps 6-6 1002 completed success",
        "baseline: 0 landed repetitions",
        "candidate: 6 landed repetitions",
    ]


def test_the_push_task_passes_every_flag_on_to_the_experiment(monkeypatch):
    from invoke import Context

    from tasks.ci_experiment import commands
    from tasks.ci_experiment.branches import Arm
    from tasks.ci_experiment.push import ExperimentRequest

    requested: list[ExperimentRequest] = []

    def record(request, ports):
        requested.append(request)
        return "pushed"

    monkeypatch.setattr(commands, "_live_ports", lambda: None)
    monkeypatch.setattr(commands, "push_with", record)

    commands.push.body(
        Context(),
        slug="aa-check-cli",
        arm=["candidate"],
        repetitions=6,
        base="b",
        candidate="c",
        job="check-cli",
        os_=["ubuntu-latest"],
        timeout_minutes=30,
        save_caches=True,
        dry_run=True,
        measured_lane=[
            "test:integration:release-guard",
            "test:integration:entrypoint",
        ],
    )

    assert requested == [
        ExperimentRequest(
            slug="aa-check-cli",
            arms=(Arm.CANDIDATE,),
            repetitions=6,
            base="b",
            candidate="c",
            job="check-cli",
            oses=("ubuntu-latest",),
            timeout_minutes=30,
            save_caches=True,
            dry_run=True,
            measured_lanes=(
                "test:integration:release-guard",
                "test:integration:entrypoint",
            ),
        )
    ]


def test_push_says_measured_lanes_are_named_on_the_first_push_only():
    from tasks.ci_experiment.commands import push

    assert "first push only" in push.help["measured_lane"]


def test_push_says_a_failure_outside_every_measured_lane_may_be_re_run():
    from tasks.ci_experiment.commands import push

    assert "re-run once" in push.help["measured_lane"]
    assert "rules the slug out" in push.body.__doc__


E1_HISTORY = {
    "baseline": [
        ("success", "success", "success"),
        ("failure", "failure", "skipped"),
        *[("failure", "success", "cancelled")] * 5,
    ],
    "candidate": [
        ("failure", "failure", "skipped"),
        ("success", "success", "success"),
        *[("failure", "success", "cancelled")] * 3,
        ("success", "success", "success"),
    ],
}


def _e1_world(tmp_path):
    from datetime import timedelta

    from tasks.ci_experiment.branches import Arm, ExperimentBranch
    from tasks.ci_experiment.gate_job import gate_job_name
    from tasks.ci_experiment.repetition_job import matrix_repetition_job_name
    from tests.unit.tasks.ci_experiment.actions_api import job_record
    from tests.unit.tasks.ci_experiment.push_world import (
        NOW,
        World,
        generated_workflow,
        repetition_job,
    )

    world = World(tmp_path)
    for arm, attempts in E1_HISTORY.items():
        for number, (conclusion, gate, repetition) in enumerate(
            attempts, start=1
        ):
            branch = ExperimentBranch(
                "e1-release-guard-macos", Arm(arm), number
            )
            commit = world.seed(
                branch,
                generated_workflow(
                    branch,
                    number,
                    number,
                    job="test-unit",
                    oses=("macos-latest",),
                    max_parallel=1,
                    timeout_minutes=15,
                ),
                pushed_at=NOW - timedelta(hours=10),
            )
            job = (
                job_record(
                    "completed",
                    [],
                    NOW,
                    name=matrix_repetition_job_name(branch),
                    job_id=number,
                    conclusion=repetition,
                )
                if gate == "failure"
                else repetition_job(
                    branch,
                    "macos-latest",
                    number,
                    job_id=number,
                    conclusion=repetition,
                )
            )
            world.github.start_run(
                branch.name,
                commit,
                status="completed",
                conclusion=conclusion,
                created_at=NOW - timedelta(hours=10),
                gate_conclusion=gate,
                gate_name=gate_job_name(branch),
                repetition_jobs=[job],
            )
    return world


def _runs_of(world, slug: str) -> list[str]:
    from tasks.ci_experiment.commands import runs_with

    return runs_with(
        slug,
        attempt_branches=world.repository,
        run_tracker=world.ports().run_tracker,
        repetition_records=world.repetition_records,
        now=world.time.now,
    ).splitlines()


def test_runs_counts_only_the_repetitions_of_the_e1_experiment_that_ran(
    tmp_path,
):
    lines = _runs_of(_e1_world(tmp_path), "e1-release-guard-macos")

    assert lines[-2:] == [
        "baseline: 1 landed repetitions",
        "candidate: 2 landed repetitions",
    ]


def test_runs_reads_the_jobs_of_runs_in_flight_or_not_succeeded(tmp_path):
    from datetime import timedelta

    from tasks.ci_experiment.branches import Arm, ExperimentBranch
    from tasks.ci_experiment.gate_job import gate_job_name
    from tests.unit.tasks.ci_experiment.push_world import (
        NOW,
        World,
        generated_workflow,
    )

    world = World(tmp_path)
    attempts = [
        (Arm.BASELINE, 1, {"status": "completed", "conclusion": "success"}),
        (
            Arm.BASELINE,
            2,
            {"status": "completed", "conclusion": "failure", "gate": "failure"},
        ),
        (Arm.CANDIDATE, 1, {"status": "in_progress", "conclusion": "success"}),
        (Arm.CANDIDATE, 2, None),
    ]
    for arm, number, run in attempts:
        branch = ExperimentBranch("aa-check-cli", arm, number)
        commit = world.seed(
            branch,
            generated_workflow(branch, number, number),
            pushed_at=NOW - timedelta(minutes=1),
        )
        if run is not None:
            world.github.start_run(
                branch.name,
                commit,
                status=run["status"],
                conclusion=run["conclusion"],
                gate_conclusion=run.get("gate"),
                gate_name=gate_job_name(branch),
            )

    _runs_of(world, "aa-check-cli")

    listings, jobs_listings, gate_reasons = 4, 2, 1
    assert world.request_count() == listings + jobs_listings + gate_reasons


def _world_of_attempts(tmp_path, *attempts):
    from datetime import timedelta

    from tasks.ci_experiment.gate_job import gate_job_name
    from tests.unit.tasks.ci_experiment.push_world import (
        NOW,
        World,
        generated_workflow,
    )

    world = World(tmp_path)
    for attempt in attempts:
        branch = attempt["branch"]
        first, last = attempt["repetitions"]
        commit = world.seed(
            branch,
            generated_workflow(
                branch, first, last, **attempt.get("design", {})
            ),
            pushed_at=NOW - timedelta(hours=1),
            record=attempt.get("record"),
        )
        world.github.start_run(
            branch.name,
            commit,
            status=attempt.get("status", "completed"),
            conclusion=attempt.get("conclusion", "failure"),
            gate_conclusion="success",
            gate_name=gate_job_name(branch),
            repetition_jobs=attempt["jobs"],
        )
        for repetition, failure in attempt.get("failures", {}).items():
            world.fail(branch.arm, repetition, failure=failure)
    return world


def _runs_of_attempts(tmp_path, *attempts) -> list[str]:
    return _runs_of(_world_of_attempts(tmp_path, *attempts), "aa-check-cli")


def _repetition_jobs(branch, jobs, *, os="ubuntu-latest", **extra):
    from tests.unit.tasks.ci_experiment.push_world import repetition_job

    return [
        repetition_job(
            branch,
            os,
            repetition,
            job_id=repetition * 10 + len(os),
            status=status,
            conclusion=conclusion,
        )
        | extra
        for repetition, (status, conclusion) in jobs.items()
    ]


def _branch(arm: str, attempt: int = 1):
    from tasks.ci_experiment.branches import Arm, ExperimentBranch

    return ExperimentBranch("aa-check-cli", Arm(arm), attempt)


CANCELLED = ("completed", "cancelled")
SUCCEEDED = ("completed", "success")
FAILED = ("completed", "failure")


@pytest.mark.parametrize(
    "runner", [{}, {"runner_name": "GitHub Actions 7"}], ids=["none", "named"]
)
def test_runs_names_a_repetition_cancelled_though_its_gate_passed(
    tmp_path, runner
):
    baseline = _branch("baseline")

    lines = _runs_of_attempts(
        tmp_path,
        {
            "branch": baseline,
            "repetitions": (1, 1),
            "jobs": _repetition_jobs(baseline, {1: CANCELLED}, **runner),
        },
    )

    assert "0 of 1" in lines[0]
    assert "rep 1 cancelled" in lines[0]
    assert "aa-check-cli / baseline / ubuntu-latest / rep 1" in lines[0]
    assert "baseline: 0 landed repetitions" in lines


def test_runs_names_a_failed_repetition_and_that_the_push_refuses_the_slug(
    tmp_path,
):
    first, second = _branch("candidate", 1), _branch("candidate", 2)

    lines = _runs_of_attempts(
        tmp_path,
        {
            "branch": first,
            "repetitions": (1, 2),
            "conclusion": "success",
            "jobs": _repetition_jobs(first, {1: SUCCEEDED, 2: SUCCEEDED}),
        },
        {
            "branch": second,
            "repetitions": (3, 4),
            "jobs": _repetition_jobs(second, {3: FAILED, 4: SUCCEEDED}),
        },
    )

    (failed,) = [line for line in lines if line.startswith(second.name)]
    assert "rep 3 failed" in failed
    assert "aa-check-cli / candidate / ubuntu-latest / rep 3" in failed
    assert lines[-1] == (
        "ci-experiment:push refuses this slug: a repetition failed; fix the "
        "task, then start a new slug with the command the push's refusal "
        "ends with"
    )


def test_runs_names_only_the_failed_repetition_of_a_run_cancelled_whole(
    tmp_path,
):
    baseline = _branch("baseline")

    lines = _runs_of_attempts(
        tmp_path,
        {
            "branch": baseline,
            "repetitions": (1, 2),
            "conclusion": "cancelled",
            "jobs": _repetition_jobs(baseline, {1: CANCELLED, 2: FAILED}),
        },
    )

    assert "rep 2 failed" in lines[0]
    assert "aa-check-cli / baseline / ubuntu-latest / rep 2" in lines[0]
    assert "rep 1" not in lines[0]
    assert " of " not in lines[0]
    assert "refuses" in lines[-1]


def test_runs_names_a_repetition_skipped_or_missing_from_its_run(tmp_path):
    baseline = _branch("baseline")

    lines = _runs_of_attempts(
        tmp_path,
        {
            "branch": baseline,
            "repetitions": (1, 3),
            "jobs": _repetition_jobs(
                baseline, {1: ("completed", "skipped"), 3: SUCCEEDED}
            ),
        },
    )

    assert "1 of 3" in lines[0]
    assert "rep 1 skipped" in lines[0]
    assert "rep 2 missing" in lines[0]
    assert all("refuses" not in line for line in lines)


def test_runs_counts_the_pending_repetitions_apart_from_the_landed(tmp_path):
    baseline = _branch("baseline")

    lines = _runs_of_attempts(
        tmp_path,
        {
            "branch": baseline,
            "repetitions": (1, 4),
            "status": "in_progress",
            "jobs": _repetition_jobs(
                baseline,
                {
                    1: SUCCEEDED,
                    2: ("queued", None),
                    3: ("in_progress", None),
                    4: CANCELLED,
                },
            ),
        },
    )

    assert "; 1 of 4 repetitions landed and 2 pending; " in lines[0]
    assert lines[-2] == "baseline: 1 landed repetitions and 2 pending"
    assert "rep 4 cancelled" in lines[0]


def test_runs_shows_the_conclusion_github_gave_a_job_owed_as_cancelled(
    tmp_path,
):
    baseline = _branch("baseline")

    lines = _runs_of_attempts(
        tmp_path,
        {
            "branch": baseline,
            "repetitions": (1, 1),
            "jobs": _repetition_jobs(
                baseline, {1: ("completed", "action_required")}
            ),
        },
    )

    assert "rep 1 cancelled [action_required]" in lines[0]


def test_runs_names_the_job_of_the_os_whose_repetition_was_cancelled(
    tmp_path,
):
    baseline = _branch("baseline")

    lines = _runs_of_attempts(
        tmp_path,
        {
            "branch": baseline,
            "repetitions": (1, 1),
            "design": {
                "job": "test-unit",
                "oses": ("macos-latest", "ubuntu-latest"),
            },
            "jobs": [
                *_repetition_jobs(baseline, {1: CANCELLED}, os="macos-latest"),
                *_repetition_jobs(baseline, {1: SUCCEEDED}),
            ],
        },
    )

    assert "rep 1 cancelled" in lines[0]
    assert "aa-check-cli / baseline / macos-latest / rep 1" in lines[0]
    assert "ubuntu-latest / rep 1" not in lines[0]


def test_runs_names_each_cancelled_repetition_of_the_e1_experiment(tmp_path):
    lines = _runs_of(_e1_world(tmp_path), "e1-release-guard-macos")

    for arm, attempts in E1_HISTORY.items():
        for number, (_, gate, repetition) in enumerate(attempts, start=1):
            branch = f"ci-experiment/e1-release-guard-macos/{arm}/{number} "
            (line,) = [line for line in lines if line.startswith(branch)]
            if gate == "success" and repetition == "cancelled":
                assert f"rep {number} cancelled" in line
                assert (
                    f"e1-release-guard-macos / {arm} / macos-latest / "
                    f"rep {number}"
                ) in line
            else:
                assert ";" not in line


def test_runs_for_a_slug_naming_no_measured_lane_prints_as_today(tmp_path):
    first, second = _branch("candidate", 1), _branch("candidate", 2)
    world = _world_of_attempts(
        tmp_path,
        {
            "branch": first,
            "repetitions": (1, 2),
            "conclusion": "success",
            "jobs": _repetition_jobs(first, {1: SUCCEEDED, 2: SUCCEEDED}),
        },
        {
            "branch": second,
            "repetitions": (3, 4),
            "jobs": _repetition_jobs(second, {3: FAILED, 4: SUCCEEDED}),
        },
    )

    lines = _runs_of(world, "aa-check-cli")

    assert lines == [
        "ci-experiment/aa-check-cli/candidate/1 reps 1-2 1001 completed "
        "success",
        "ci-experiment/aa-check-cli/candidate/2 reps 3-4 1002 completed "
        "failure; 1 of 2 repetitions landed; not landed: rep 3 failed "
        "[failure] (aa-check-cli / candidate / ubuntu-latest / rep 3)",
        "baseline: 0 landed repetitions",
        "candidate: 3 landed repetitions",
        "ci-experiment:push refuses this slug: a repetition failed; fix the "
        "task, then start a new slug with the command the push's refusal "
        "ends with",
    ]
    assert world.repetition_records.fetched == []


RELEASE_GUARD = "test:integration:release-guard"
FIRST_RUN = 1001
SECOND_RUN = 1002


def _measuring(*re_runs):
    from tasks.ci_experiment.history import ExperimentRecord
    from tasks.ci_experiment.measured_lanes import MeasuredLanes

    return ExperimentRecord(
        base="base",
        baseline="base",
        candidate="candidate",
        measured_lanes=MeasuredLanes.of((RELEASE_GUARD,)),
        re_runs=re_runs,
    )


def _job_id(repetition: int) -> int:
    return repetition * 10 + len("ubuntu-latest")


def _flake():
    from tests.unit.tasks.ci_experiment.push_world import (
        FLAKE_OUTSIDE_THE_MEASURED_LANE,
    )

    return FLAKE_OUTSIDE_THE_MEASURED_LANE


def _measured_attempt(
    arm: str,
    number: int,
    repetitions: tuple[int, int],
    failed: dict | None = None,
    *,
    re_runs=(),
    jobs: dict | None = None,
    status: str = "completed",
):
    branch = _branch(arm, number)
    first, last = repetitions
    failures = failed or {}
    conclusions = jobs or (
        dict.fromkeys(range(first, last + 1), SUCCEEDED)
        | dict.fromkeys(failures, FAILED)
    )
    return {
        "branch": branch,
        "repetitions": repetitions,
        "status": status,
        "conclusion": "failure" if failures else "success",
        "record": _measuring(*re_runs),
        "jobs": _repetition_jobs(branch, conclusions),
        "failures": failures,
    }


def _re_run_of_rep_3(**changes):
    from tasks.ci_experiment.history import ReRun

    attempt = {"jobs": {6: SUCCEEDED}} | changes
    return _measured_attempt(
        "baseline", 2, (6, 6), re_runs=(ReRun(6, 3, FIRST_RUN),), **attempt
    )


def _landed_candidate(number: int = 1):
    return _measured_attempt("candidate", number, (1, 5))


def _lines_starting(lines: list[str], start: str) -> list[str]:
    return [line for line in lines if line.startswith(start)]


def test_runs_shows_a_re_run_against_the_failed_run_with_every_field(
    tmp_path,
):
    lines = _runs_of_attempts(
        tmp_path,
        _measured_attempt("baseline", 1, (1, 5), {3: _flake()}),
        _re_run_of_rep_3(),
        _landed_candidate(),
    )

    assert _lines_starting(lines, "set aside:") == [
        f"set aside: baseline rep 3, run {FIRST_RUN} job {_job_id(3)} "
        "(aa-check-cli / baseline / ubuntu-latest / rep 3): "
        "test:integration:design-automation (a click that navigates to an "
        "internal host is refused); re-run: rep 6 in run "
        f"{SECOND_RUN}"
    ]


def test_runs_counts_the_re_run_and_not_the_set_aside_job(tmp_path):
    lines = _runs_of_attempts(
        tmp_path,
        _measured_attempt("baseline", 1, (3, 3), {3: _flake()}),
        _re_run_of_rep_3(),
        _landed_candidate(),
    )

    assert f"baseline runs that count: {SECOND_RUN}" in lines
    assert f"baseline set-aside jobs: {_job_id(3)}" in lines
    assert "baseline: 1 landed repetitions" in lines


def test_runs_leaves_out_of_the_runs_that_count_a_run_holding_only_a_set_aside(
    tmp_path,
):
    lines = _runs_of_attempts(
        tmp_path,
        _measured_attempt("baseline", 1, (3, 3), {3: _flake()}),
        _re_run_of_rep_3(),
        _landed_candidate(),
    )

    runs_lines = [line for line in lines if line.startswith("baseline runs")]
    assert runs_lines == [f"baseline runs that count: {SECOND_RUN}"]


def test_runs_lists_a_run_holding_a_set_aside_apart_from_those_that_count(
    tmp_path,
):
    lines = _runs_of_attempts(
        tmp_path,
        _measured_attempt("baseline", 1, (1, 5), {3: _flake()}),
        _re_run_of_rep_3(),
        _landed_candidate(),
    )

    assert f"baseline runs that count: {SECOND_RUN}" in lines
    assert (
        "baseline runs holding a set-aside job (give each to "
        "measure:compare-ci with --set-aside for each job listed beside it; "
        f"see Failed repetitions): {FIRST_RUN} (jobs {_job_id(3)})"
    ) in lines
    assert not [line for line in lines if "not given to" in line]


@pytest.mark.parametrize(
    ("re_run", "standing"),
    [
        ((), "not yet pushed"),
        (
            ({"jobs": {6: ("in_progress", None)}, "status": "in_progress"},),
            "rep 6 pending",
        ),
        (({},), f"rep 6 in run {SECOND_RUN}"),
    ],
    ids=["not yet pushed", "pending", "landed"],
)
def test_runs_shows_each_re_run_standing(tmp_path, re_run, standing):
    lines = _runs_of_attempts(
        tmp_path,
        _measured_attempt("baseline", 1, (1, 5), {3: _flake()}),
        *(_re_run_of_rep_3(**changes) for changes in re_run),
    )

    (set_aside,) = _lines_starting(lines, "set aside:")
    assert set_aside.endswith(f"; re-run: {standing}")


@pytest.mark.parametrize(
    ("re_run", "standing"),
    [
        ({6: CANCELLED}, f"owed again (rep 6 cancelled in run {SECOND_RUN})"),
        ({6: FAILED}, f"rep 6 failed in run {SECOND_RUN}"),
    ],
    ids=["cancelled", "failed"],
)
def test_runs_shows_a_re_run_that_did_not_land_as_it_ended(
    tmp_path, re_run, standing
):
    lines = _runs_of_attempts(
        tmp_path,
        _measured_attempt("baseline", 1, (1, 5), {3: _flake()}),
        {**_re_run_of_rep_3(jobs=re_run), "conclusion": "failure"},
    )

    (set_aside,) = _lines_starting(lines, "set aside:")
    assert set_aside.endswith(f"; re-run: {standing}")


def test_runs_reports_a_held_failure(tmp_path):
    lines = _runs_of_attempts(
        tmp_path,
        _measured_attempt(
            "baseline",
            1,
            (1, 2),
            {1: _flake()},
            jobs={1: FAILED, 2: ("in_progress", None)},
            status="in_progress",
        ),
    )

    assert (
        f"held: baseline rep 1 failed in run {FIRST_RUN}, still in "
        "progress; judged once the run completes"
    ) in lines
    assert lines[-1] != PUSH_REFUSES


PUSH_REFUSES = (
    "ci-experiment:push refuses this slug: a repetition failed; fix the "
    "task, then start a new slug with the command the push's refusal ends "
    "with"
)


def test_runs_for_an_unreadable_record_says_push_refuses(tmp_path):
    world = _world_of_attempts(
        tmp_path, _measured_attempt("baseline", 1, (1, 5), {3: _flake()})
    )
    world.repetition_records.unreadable.add(FIRST_RUN)

    lines = _runs_of(world, "aa-check-cli")

    (ruled_out,) = _lines_starting(lines, "ruled out:")
    assert f"run {FIRST_RUN} repetition 3" in ruled_out
    assert "record cannot be read" in ruled_out
    assert lines[-1] == PUSH_REFUSES


@pytest.mark.parametrize("succeeded", [False, True])
def test_runs_names_a_run_re_run_on_github_as_ruling_the_slug_out(
    tmp_path, succeeded
):
    world = _world_of_attempts(
        tmp_path, _measured_attempt("baseline", 1, (1, 5), {3: _flake()})
    )
    world.github.re_run_on_github(FIRST_RUN, succeeded=succeeded)

    lines = _runs_of(world, "aa-check-cli")

    (ruled_out,) = _lines_starting(lines, "ruled out:")
    assert f"run {FIRST_RUN} (attempt 2 on GitHub)" in ruled_out
    assert _lines_starting(lines, "set aside:") == []
    assert lines[-1] == PUSH_REFUSES


def test_runs_waits_with_exit_75_for_an_unreachable_record(tmp_path):
    from tasks.ci_experiment.commands import refused
    from tasks.ci_experiment.refusals import ExperimentRefusedError

    world = _world_of_attempts(
        tmp_path, _measured_attempt("baseline", 1, (1, 5), {3: _flake()})
    )
    world.repetition_records.unreachable.add(FIRST_RUN)

    with pytest.raises(ExperimentRefusedError) as raised:
        _runs_of(world, "aa-check-cli")

    assert refused(raised.value).code == 75


def test_runs_refuses_an_unmatched_re_run_marking(tmp_path):
    from tasks.ci_experiment.commands import refused
    from tasks.ci_experiment.history import ReRun
    from tasks.ci_experiment.refusals import ExperimentRefusedError

    world = _world_of_attempts(
        tmp_path,
        _measured_attempt(
            "baseline", 1, (6, 6), re_runs=(ReRun(6, 3, FIRST_RUN),)
        ),
    )

    with pytest.raises(ExperimentRefusedError) as raised:
        _runs_of(world, "aa-check-cli")

    assert refused(raised.value).code == 1
    assert "could be re-run twice" in str(raised.value)


def test_runs_lists_a_run_with_two_set_aside_repetitions_once(tmp_path):
    lines = _runs_of_attempts(
        tmp_path,
        _measured_attempt("baseline", 1, (1, 5), {2: _flake(), 4: _flake()}),
    )

    holding = _lines_starting(lines, "baseline runs holding a set-aside job")
    assert holding == [
        "baseline runs holding a set-aside job (give each to "
        "measure:compare-ci with --set-aside for each job listed beside it; "
        f"see Failed repetitions): {FIRST_RUN} (jobs {_job_id(2)}, "
        f"{_job_id(4)})"
    ]
    assert not [line for line in lines if "not given to" in line]
    assert len(_lines_starting(lines, "set aside:")) == 2


def test_runs_lists_the_set_aside_job_ids_of_each_arm(tmp_path):
    lines = _runs_of_attempts(
        tmp_path,
        _measured_attempt("baseline", 1, (1, 5), {2: _flake(), 4: _flake()}),
        _landed_candidate(),
    )

    assert f"baseline set-aside jobs: {_job_id(2)}, {_job_id(4)}" in lines
    assert "candidate set-aside jobs: none" in lines


def test_runs_reports_two_failing_tasks_and_their_tests(tmp_path):
    from tests.unit.tasks.ci_experiment.push_world import RepetitionFailure

    two_tasks = RepetitionFailure(
        tasks=(
            ("test:integration:design-automation", "a refused click"),
            ("test:integration:entrypoint", "a missing launcher"),
        )
    )

    lines = _runs_of_attempts(
        tmp_path,
        _measured_attempt("baseline", 1, (1, 5), {3: two_tasks}),
    )

    (set_aside,) = _lines_starting(lines, "set aside:")
    assert (
        "): test:integration:design-automation (a refused click), "
        "test:integration:entrypoint (a missing launcher); re-run:"
    ) in set_aside


@pytest.mark.parametrize(
    ("candidate_failed", "refuses"),
    [(False, False), (True, True)],
    ids=["only a set-aside", "a candidate failure too"],
)
def test_runs_says_push_refuses_only_when_a_failure_rules_the_slug_out(
    tmp_path, candidate_failed, refuses
):
    candidate_failures = {2: _flake()} if candidate_failed else None

    lines = _runs_of_attempts(
        tmp_path,
        _measured_attempt("baseline", 1, (1, 5), {3: _flake()}),
        _measured_attempt("candidate", 1, (1, 5), candidate_failures),
    )

    assert (PUSH_REFUSES in lines) is refuses
    assert bool(_lines_starting(lines, "ruled out:")) is refuses


def test_nothing_to_push_counts_the_pending_repetitions_apart():
    from tasks.ci_experiment.branches import Arm
    from tasks.ci_experiment.commands import report_of
    from tasks.ci_experiment.history import RepetitionTally
    from tasks.ci_experiment.top_up import LandedStanding, NothingToPush

    report = report_of(
        NothingToPush(
            LandedStanding(
                5,
                {
                    Arm.BASELINE: RepetitionTally(landed=5, pending=0),
                    Arm.CANDIDATE: RepetitionTally(landed=3, pending=2),
                },
            ),
            "mise run ci-experiment:push -- --slug aa-check-cli "
            "--repetitions 6",
        )
    )

    assert report == (
        "every arm named meets the target of 5 repetitions landed or "
        "pending (baseline 5 landed, candidate 3 landed and 2 pending); to "
        "add more, raise --repetitions: mise run ci-experiment:push -- "
        "--slug aa-check-cli --repetitions 6"
    )


def test_the_repetitions_help_names_both_targets_and_the_cap():
    from tasks.ci_experiment.commands import push

    assert push.help["repetitions"] == (
        "Landed repetitions each arm should reach in one speed class of "
        "each stratum, pushing at most three times this per arm; for an "
        "A/A experiment, repetitions landed or pending per arm (default 5)."
    )


def test_the_push_docstring_says_every_push_waits_so_to_run_it_apart():
    from tasks.ci_experiment.commands import push

    assert "Every push waits for its pending repetitions" in " ".join(
        (push.__doc__ or "").split()
    )
    assert "run it in the background" in " ".join((push.__doc__ or "").split())
