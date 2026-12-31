import copy
import dataclasses
import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest

from tasks.ci_experiment.branches import Arm, ExperimentBranch
from tasks.ci_experiment.cache_actions import CACHE_ACTIONS, is_cache_step
from tasks.ci_experiment.design import CachePolicy, ExperimentDesign
from tasks.ci_experiment.gate_job import (
    VERIFIED_CHECKOUT_ACTION_REF,
    VERIFIED_MISE_ACTION_REF,
)
from tasks.ci_experiment.generator import (
    PROBE_RUNNER_SPEED,
    CpuCountsNotReportedError,
    JobTokenNotWithdrawnError,
    MacVmRefusedError,
    PublishingJobRefusedError,
    RunnerSpeedNotProbedError,
    TimeoutSetByTheJobError,
    UnsupportedCacheStepError,
    UnsupportedJobError,
    UnsupportedOsError,
    cache_policy_of,
    continues_past_a_failed_task,
    experiment_workflow,
    oses_of,
    supported_job_ids,
)
from tasks.ci_experiment.guard import (
    GATE_JOB_ID,
    guard_findings,
    is_experiment_workflow,
)
from tasks.ci_experiment.job_token import (
    MAIN_ONLY_JOB_TOKEN,
    job_token_withdrawal,
)
from tasks.ci_experiment.refusals import ChangeRequiredError
from tasks.ci_experiment.run_plan import RepetitionRange
from tasks.ci_experiment.workflow import (
    CHECKOUT_ACTION,
    MISE_ACTION,
    RUST_CACHE_ACTION,
    Step,
    Workflow,
)
from tasks.shared.ci_log_contract import RUNNER_SPEED_COMMAND
from tasks.shared.yaml_documents import load_yaml
from tests.unit.tasks.cpu_count_report_rules import (
    REPORT_STEP_NAME,
    is_ci_experiment_workflow,
    jobs_with_the_wrong_cpu_count_form,
    jobs_without_an_early_cpu_count_report,
    reports_cpu_counts,
)
from tests.unit.tasks.runner_speed_probe_rules import (
    jobs_probing_after_another_task,
    jobs_without_a_runner_speed_probe,
    probes_straight_after_reporting_cpu_counts,
)
from tests.unit.tasks.withdrawal_sequences import (
    a_withdrawal_that_runs_on_main_before_the_report,
    set_up_the_runner_between_mise_and_the_report,
    set_up_the_runner_between_the_withdrawal_and_the_report,
    withdraw_before_the_report,
    withdraw_the_token_twice_before_the_report,
    without_withdrawals,
)

REPO_ROOT = Path(__file__).resolve().parents[4]
FIXTURES = REPO_ROOT / "tests/unit/tasks/fixtures/ci-experiment"
MAIN_TEXT = (REPO_ROOT / ".github/workflows/main.yml").read_text()
BRANCH = ExperimentBranch("probe", Arm.CANDIDATE, 3)
CPU_COUNTS = "mise run host:cpu-counts"
FIRST_FIVE = RepetitionRange(1, 5)
ACTIONS_CACHE = "actions/cache"

SUPPORTED_JOBS = {
    "test-unit",
    "test-integration",
    "test-e2e",
    "test-visual-regression",
    "check-build-system",
    "check-visualiser-server",
    "check-cli",
    "check-supply-chain",
    "check-architecture",
    "check-attribution",
    "check-visualiser-frontend",
    "check-measure-harness",
    "check-docs",
}
PUBLISHER_REACHED = {
    "prerelease": "prerelease",
    "approve-release": "prerelease",
    "release": "release",
    "build-docs": "release",
    "deploy-docs": "release",
}
STRUCTURAL_REASON = {
    "choose-mac": "outputs",
    "ci-passed": "needs",
    "assemble-runtime": "artifact",
    "smoke-runtime": "needs",
}
MAC_VM_JOBS = {"test-unit-mac-vm"}


MAIN_DOCUMENT = Workflow.load(MAIN_TEXT).document
MAIN_DUMPED = Workflow(MAIN_DOCUMENT).dump()


def _main() -> Workflow:
    return Workflow(copy.deepcopy(MAIN_DOCUMENT))


def _design(
    job_id: str,
    oses: tuple[str, ...] | None = None,
    *,
    repetitions: RepetitionRange = FIRST_FIVE,
    max_parallel: int = 2,
    timeout_minutes: int | None = None,
) -> ExperimentDesign:
    return ExperimentDesign(
        branch=BRANCH,
        job_id=job_id,
        oses=oses or oses_of(_main().jobs[job_id]),
        repetitions=repetitions,
        max_parallel=max_parallel,
        timeout_minutes=timeout_minutes,
        cache_policy=CachePolicy.RESTORE_ONLY,
    )


def _generated(job_id: str, arm: Workflow | None = None, **design) -> Workflow:
    return experiment_workflow(arm or _main(), _design(job_id, **design))


def _job_under_test(workflow: Workflow, job_id: str) -> dict:
    return workflow.document["jobs"][job_id]


def _cases() -> list[tuple[str, str]]:
    main = _main()
    return [
        (job_id, os)
        for job_id in sorted(SUPPORTED_JOBS)
        for os in oses_of(main.jobs[job_id])
    ]


def _paired_steps(job_id: str) -> list[tuple[dict, dict]]:
    main_steps = _main().document["jobs"][job_id]["steps"]
    generated = _job_under_test(_generated(job_id), job_id)["steps"]
    return list(zip(generated, main_steps, strict=True))


def _action(step: dict) -> str:
    return str(step.get("uses", "")).partition("@")[0]


def test_the_supported_jobs_are_those_with_no_upstream_or_hand_off():
    assert set(supported_job_ids(_main())) == SUPPORTED_JOBS


def test_every_main_job_is_classified():
    classified = (
        SUPPORTED_JOBS
        | set(PUBLISHER_REACHED)
        | set(STRUCTURAL_REASON)
        | MAC_VM_JOBS
    )

    assert set(_main().jobs) == classified


@pytest.mark.parametrize(("job_id", "publisher"), PUBLISHER_REACHED.items())
def test_a_publishing_job_is_refused_naming_the_publisher_it_reaches(
    job_id, publisher
):
    with pytest.raises(PublishingJobRefusedError) as refused:
        _generated(job_id, oses=("ubuntu-latest",))

    assert isinstance(refused.value, ChangeRequiredError)
    assert job_id in str(refused.value)
    assert publisher in str(refused.value)
    assert "publish" in str(refused.value)


@pytest.mark.parametrize(("job_id", "reason"), STRUCTURAL_REASON.items())
def test_a_job_that_cannot_repeat_alone_is_refused_naming_the_supported_jobs(
    job_id, reason
):
    with pytest.raises(UnsupportedJobError) as refused:
        _generated(job_id, oses=("ubuntu-latest",))

    assert isinstance(refused.value, ChangeRequiredError)
    assert job_id in str(refused.value)
    assert reason in str(refused.value)
    assert all(supported in str(refused.value) for supported in SUPPORTED_JOBS)


def test_a_job_main_does_not_define_is_refused():
    with pytest.raises(UnsupportedJobError, match="no-such-job"):
        _generated("no-such-job", oses=("ubuntu-latest",))


@pytest.mark.parametrize(("job_id", "os"), _cases())
def test_every_generated_workflow_passes_the_guard(job_id, os):
    workflow = _generated(job_id, oses=(os,))

    assert guard_findings(workflow, _main(), BRANCH) == []


def test_actionlint_reports_nothing_on_any_generated_workflow(tmp_path):
    files = []
    for job_id, os in _cases():
        for name, workflow in (
            ("restoring", _generated(job_id, oses=(os,))),
            ("saving", _saving(job_id, os, Arm.CANDIDATE)),
        ):
            path = tmp_path / f"{job_id}-{os}-{name}.yml"
            path.write_text(workflow.dump())
            files.append(str(path))

    result = subprocess.run(
        ["actionlint", "-no-color", *files],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("job_id", sorted(SUPPORTED_JOBS))
def test_the_job_under_test_keeps_its_id_runner_and_environment(job_id):
    main = _main().document
    main_job = main["jobs"][job_id]

    generated = _generated(job_id)

    job = _job_under_test(generated, job_id)
    assert set(generated.document["jobs"]) == {GATE_JOB_ID, job_id}
    assert job["runs-on"] == main_job["runs-on"]
    assert job["env"] == {**main["env"], **main_job.get("env", {})}


@pytest.mark.parametrize("job_id", sorted(SUPPORTED_JOBS))
def test_the_matrix_runs_mains_own_os_strings(job_id):
    main_oses = oses_of(_main().jobs[job_id])

    job = _job_under_test(_generated(job_id), job_id)

    assert job["strategy"]["matrix"]["os"] == list(main_oses)


@pytest.mark.parametrize("job_id", sorted(SUPPORTED_JOBS))
def test_rust_cache_restores_under_mains_key_and_never_saves(job_id):
    for generated, main in _paired_steps(job_id):
        if _action(main) != RUST_CACHE_ACTION:
            continue
        inputs = dict(generated["with"])
        assert inputs.pop("save-if") is False
        assert inputs == main["with"]
        assert "prefix-key" not in inputs
        assert "shared-key" not in inputs
        assert generated["uses"] == main["uses"]


@pytest.mark.parametrize("job_id", sorted(SUPPORTED_JOBS))
def test_mise_restores_under_mains_key_and_never_saves(job_id):
    for generated, main in _paired_steps(job_id):
        if _action(main) != MISE_ACTION:
            continue
        inputs = dict(generated["with"])
        assert inputs.pop("cache_save") is False
        assert inputs == main["with"]
        assert generated["uses"] == main["uses"]


def test_actions_cache_becomes_its_restore_action_at_the_same_commit():
    restoring = [
        (generated, main)
        for generated, main in _paired_steps("test-integration")
        if _action(main) == ACTIONS_CACHE
    ]

    assert restoring
    for generated, main in restoring:
        sha = main["uses"].partition("@")[2]
        assert generated["uses"] == f"{ACTIONS_CACHE}/restore@{sha}"
        assert generated["with"] == main["with"]


def _as_main_runs_it(step: dict) -> dict:
    if "run" not in step:
        return step
    run = str(step["run"]).replace(
        "mise run --continue-on-error ", "mise run ", 1
    )
    return {**step, "run": run}


@pytest.mark.parametrize("job_id", sorted(SUPPORTED_JOBS))
def test_every_other_step_is_mains_in_order(job_id):
    for generated, main in _paired_steps(job_id):
        if _action(main) not in {RUST_CACHE_ACTION, MISE_ACTION, ACTIONS_CACHE}:
            assert _as_main_runs_it(generated) == main


def _task_step(job: dict, name: str) -> dict:
    return next(step for step in job["steps"] if step.get("name") == name)


def test_the_repetition_job_runs_its_tasks_past_a_failed_task():
    job = _job_under_test(_generated("test-integration"), "test-integration")

    assert _task_step(job, "Run integration tests")["run"] == (
        "mise run --continue-on-error test:integration"
    )


def test_every_task_step_of_a_job_continues_past_a_failed_task():
    job = _job_under_test(
        _generated("check-architecture"), "check-architecture"
    )

    assert [
        step["run"]
        for step in job["steps"]
        if str(step.get("run", "")).startswith("mise run ")
    ] == [
        CPU_COUNTS,
        PROBE_RUNNER_SPEED,
        "mise run --continue-on-error deps:install:nightly",
        "mise run --continue-on-error pup:check",
        "mise run --continue-on-error test:integration:pup",
        "mise run --continue-on-error public-api:check",
    ]


def test_a_task_given_arguments_continues_past_a_failed_task():
    job = _job_under_test(
        _generated("check-measure-harness"), "check-measure-harness"
    )

    assert _task_step(job, "Run the measurement harness smoke check")[
        "run"
    ] == (
        "mise run --continue-on-error test:integration:measure -- --engine=git"
    )


def test_the_cpu_count_report_and_speed_probe_are_left_as_they_are():
    job = _job_under_test(_generated("check-cli"), "check-cli")

    runs = [step.get("run") for step in job["steps"]]
    assert CPU_COUNTS in runs
    assert PROBE_RUNNER_SPEED in runs


def test_a_multi_line_run_step_is_left_as_it_is():
    script = "mise run cli:check\nmise run cli:test\n"
    arm = _with_step_in("check-cli", {"name": "Two tasks", "run": script})

    job = _job_under_test(_generated("check-cli", arm), "check-cli")

    assert _task_step(job, "Two tasks")["run"] == script


def _with_step_in(
    job_id: str, step: dict, position: int | None = None
) -> Workflow:
    document = copy.deepcopy(_main().document)
    steps = document["jobs"][job_id]["steps"]
    steps.insert(len(steps) if position is None else position, step)
    return Workflow(document)


@pytest.mark.parametrize(
    "step",
    [
        {
            "name": "Cache compiler output",
            "uses": "mozilla-actions/sccache-action@" + "6" * 40,
        },
        {
            "name": "Save the vendored trees",
            "uses": "actions/cache/save@" + "7" * 40,
            "with": {"path": "vendor", "key": "vendor"},
        },
    ],
)
def test_a_cache_step_with_no_restore_only_form_is_refused_naming_it(step):
    arm = _with_step_in("check-cli", step)

    with pytest.raises(UnsupportedCacheStepError) as refused:
        _generated("check-cli", arm)

    assert isinstance(refused.value, ChangeRequiredError)
    assert step["name"] in str(refused.value)


def test_generating_leaves_the_pipeline_unchanged():
    arm = _main()

    experiment_workflow(arm, _design("test-integration"))

    assert arm.dump() == MAIN_DUMPED


def test_by_default_five_repetitions_run_from_the_first():
    job = _job_under_test(_generated("check-cli"), "check-cli")

    assert job["strategy"]["matrix"]["rep"] == [1, 2, 3, 4, 5]


def test_a_later_range_repeats_from_its_first_repetition():
    job = _job_under_test(
        _generated("check-cli", repetitions=RepetitionRange(8, 12)),
        "check-cli",
    )

    assert job["strategy"]["matrix"]["rep"] == [8, 9, 10, 11, 12]


def test_a_job_keeps_mains_timeout_when_none_is_requested():
    job = _job_under_test(
        _generated("test-visual-regression"), "test-visual-regression"
    )

    assert job["timeout-minutes"] == 20


def test_a_timeout_equal_to_the_jobs_own_is_accepted():
    job = _job_under_test(
        _generated("test-visual-regression", timeout_minutes=20),
        "test-visual-regression",
    )

    assert job["timeout-minutes"] == 20


def test_a_timeout_requested_for_a_job_that_sets_its_own_is_refused():
    with pytest.raises(TimeoutSetByTheJobError) as refused:
        _generated("test-visual-regression", timeout_minutes=45)

    assert isinstance(refused.value, ChangeRequiredError)
    message = str(refused.value)
    assert "test-visual-regression" in message
    assert "timeout-minutes: 20" in message
    assert "--timeout-minutes 45" in message


def test_a_job_without_a_timeout_takes_the_one_requested():
    job = _job_under_test(
        _generated("check-cli", timeout_minutes=45), "check-cli"
    )

    assert job["timeout-minutes"] == 45


def test_a_job_without_a_timeout_takes_an_hour_when_none_is_requested():
    job = _job_under_test(_generated("check-cli"), "check-cli")

    assert job["timeout-minutes"] == 60


def test_repetitions_never_cancel_each_other_and_run_as_designed():
    job = _job_under_test(_generated("check-cli", max_parallel=3), "check-cli")

    assert job["strategy"]["fail-fast"] is False
    assert job["strategy"]["max-parallel"] == 3


def test_each_job_is_named_for_its_attempt_and_repetition():
    generated = _generated("check-cli")

    assert _job_under_test(generated, "check-cli")["name"] == (
        "probe / candidate / ${{ matrix.os }} / rep ${{ matrix.rep }}"
    )
    assert generated.document["jobs"][GATE_JOB_ID]["name"] == (
        "probe / candidate / gate / attempt 3"
    )
    assert generated.document["run-name"] == "probe / candidate / attempt 3"


def test_the_job_under_test_runs_unconditionally_and_must_pass():
    arm = _main()
    arm.document["jobs"]["check-cli"] |= {
        "continue-on-error": True,
        "if": "github.event_name == 'pull_request'",
    }

    job = _job_under_test(_generated("check-cli", arm), "check-cli")

    assert "continue-on-error" not in job
    assert "if" not in job


def test_a_job_under_test_without_a_condition_keeps_its_other_keys():
    main_job = _main().document["jobs"]["check-cli"]

    job = _job_under_test(_generated("check-cli"), "check-cli")

    assert set(main_job) <= set(job)


def test_the_job_under_test_waits_for_the_gate():
    job = _job_under_test(_generated("check-cli"), "check-cli")

    assert job["needs"] == GATE_JOB_ID


def _cpu_count_report_index(steps: list[dict]) -> int:
    return next(
        index
        for index, step in enumerate(steps)
        if step.get("run") == CPU_COUNTS
    )


def _drop_the_report(steps: list[dict]) -> None:
    steps.pop(_cpu_count_report_index(steps))


def _make_the_report_conditional(steps: list[dict]) -> None:
    steps[_cpu_count_report_index(steps)]["if"] = "runner.os == 'Linux'"


def _let_the_report_fail(steps: list[dict]) -> None:
    steps[_cpu_count_report_index(steps)]["continue-on-error"] = True


def _report_before_installing_tools(steps: list[dict]) -> None:
    report = steps.pop(_cpu_count_report_index(steps))
    steps.insert(0, report)


def _set_up_the_runner_before_reporting(steps: list[dict]) -> None:
    set_up_the_runner_between_mise_and_the_report(steps)


@pytest.mark.parametrize(
    "unreport",
    [
        _drop_the_report,
        _make_the_report_conditional,
        _let_the_report_fail,
        _report_before_installing_tools,
        _set_up_the_runner_before_reporting,
        set_up_the_runner_between_the_withdrawal_and_the_report,
        withdraw_the_token_twice_before_the_report,
        a_withdrawal_that_runs_on_main_before_the_report,
    ],
    ids=lambda unreport: unreport.__name__,
)
def test_a_job_not_reporting_its_cpu_counts_after_its_tools_is_refused(
    unreport,
):
    document = copy.deepcopy(_main().document)
    unreport(document["jobs"]["check-cli"]["steps"])

    with pytest.raises(CpuCountsNotReportedError) as refused:
        _generated("check-cli", Workflow(document))

    assert isinstance(refused.value, ChangeRequiredError)
    assert "check-cli" in str(refused.value)
    assert CPU_COUNTS in str(refused.value)


def _step_names_from_the_install(job: dict) -> list[str]:
    names = [step.get("name") for step in job["steps"]]
    return names[names.index("Install dependencies") :]


def test_a_job_installing_withdrawing_reporting_and_probing_is_generated():
    document = copy.deepcopy(_main().document)
    withdraw_before_the_report(document["jobs"]["check-cli"]["steps"])

    job = _job_under_test(
        _generated("check-cli", Workflow(document)), "check-cli"
    )

    assert _step_names_from_the_install(job)[:4] == [
        "Install dependencies",
        "Withdraw mise's copy of the job token",
        REPORT_STEP_NAME,
        "Probe the runner's speed",
    ]


def _mise_install(steps: list[dict]) -> dict:
    return next(step for step in steps if Step(step).action == MISE_ACTION)


def test_an_arm_without_the_withdrawal_still_generates():
    document = copy.deepcopy(_main().document)
    steps = document["jobs"]["check-cli"]["steps"]
    without_withdrawals(steps)
    _mise_install(steps)["with"]["github_token"] = MAIN_ONLY_JOB_TOKEN

    job = _job_under_test(
        _generated("check-cli", Workflow(document)), "check-cli"
    )

    assert _step_names_from_the_install(job)[:3] == [
        "Install dependencies",
        REPORT_STEP_NAME,
        "Probe the runner's speed",
    ]


def test_an_arm_handing_mise_the_token_without_withdrawing_it_is_refused():
    document = copy.deepcopy(_main().document)
    without_withdrawals(document["jobs"]["check-cli"]["steps"])

    with pytest.raises(JobTokenNotWithdrawnError) as refused:
        _generated("check-cli", Workflow(document))

    assert isinstance(refused.value, ChangeRequiredError)
    message = str(refused.value)
    assert "check-cli" in message
    assert "Withdraw mise's copy of the job token" in message


def _hand_mise(given: str | None) -> Callable[[dict], None]:
    def hand(install: dict) -> None:
        inputs = install.setdefault("with", {})
        inputs.pop("github_token", None)
        if given is not None:
            inputs["github_token"] = given

    return hand


_TOKENS_MISE_EXPORTS_OFF_MAIN = [
    pytest.param(None, id="without-the-token-input"),
    pytest.param("${{ github.token }}", id="the-default-token"),
    pytest.param("${{secrets.GITHUB_TOKEN}}", id="the-job-token-unspaced"),
]


@pytest.mark.parametrize("given", _TOKENS_MISE_EXPORTS_OFF_MAIN)
def test_an_arm_leaving_mise_a_token_off_main_without_withdrawing_it_is_refused(
    given,
):
    document = copy.deepcopy(_main().document)
    steps = document["jobs"]["check-cli"]["steps"]
    without_withdrawals(steps)
    _hand_mise(given)(_mise_install(steps))

    with pytest.raises(JobTokenNotWithdrawnError) as refused:
        _generated("check-cli", Workflow(document))

    assert "Install dependencies" in str(refused.value)


@pytest.mark.parametrize("given", _TOKENS_MISE_EXPORTS_OFF_MAIN)
def test_an_arm_withdrawing_whatever_token_mise_exports_is_generated(given):
    document = copy.deepcopy(_main().document)
    steps = document["jobs"]["check-cli"]["steps"]
    _hand_mise(given)(_mise_install(steps))

    _generated("check-cli", Workflow(document))


def _a_second_install(name: str) -> dict:
    return {
        **_mise_install(_main().jobs["check-cli"].definition["steps"]),
        "name": name,
    }


def test_an_arm_ending_on_an_install_it_does_not_withdraw_is_refused():
    document = copy.deepcopy(_main().document)
    steps = document["jobs"]["check-cli"]["steps"]
    steps.append(_a_second_install("Install the last tools"))

    with pytest.raises(JobTokenNotWithdrawnError) as refused:
        _generated("check-cli", Workflow(document))

    assert "Install the last tools" in str(refused.value)


def test_an_arm_with_a_second_install_it_does_not_withdraw_is_refused():
    document = copy.deepcopy(_main().document)
    steps = document["jobs"]["check-cli"]["steps"]
    steps[-1:-1] = [
        _a_second_install("Install more tools"),
        {"name": "Use them", "run": "true"},
    ]

    with pytest.raises(JobTokenNotWithdrawnError) as refused:
        _generated("check-cli", Workflow(document))

    assert "Install more tools" in str(refused.value)


def test_an_arm_withdrawing_after_each_install_is_generated():
    document = copy.deepcopy(_main().document)
    steps = document["jobs"]["check-cli"]["steps"]
    steps.extend(
        [_a_second_install("Install the last tools"), job_token_withdrawal()]
    )

    _generated("check-cli", Workflow(document))


def _probe_index(steps: list[dict]) -> int:
    return next(
        index
        for index, step in enumerate(steps)
        if step.get("run") == PROBE_RUNNER_SPEED
    )


def _drop_the_probe(steps: list[dict]) -> None:
    steps.pop(_probe_index(steps))


def _probe_after_the_cache_key_step(steps: list[dict]) -> None:
    probe = steps.pop(_probe_index(steps))
    cache_key = next(
        index
        for index, step in enumerate(steps)
        if step.get("id") == "cache-pins"
    )
    steps.insert(cache_key + 1, probe)


def _make_the_probe_conditional(steps: list[dict]) -> None:
    steps[_probe_index(steps)]["if"] = "runner.os == 'Linux'"


def _let_the_probe_fail(steps: list[dict]) -> None:
    steps[_probe_index(steps)]["continue-on-error"] = True


def _drop_the_probes_timeout(steps: list[dict]) -> None:
    del steps[_probe_index(steps)]["timeout-minutes"]


def _lengthen_the_probes_timeout(steps: list[dict]) -> None:
    steps[_probe_index(steps)]["timeout-minutes"] = 10


def _probe_before_reporting_cpu_counts(steps: list[dict]) -> None:
    probe = steps.pop(_probe_index(steps))
    steps.insert(0, probe)


@pytest.mark.parametrize(
    "install", [without_withdrawals, withdraw_before_the_report]
)
@pytest.mark.parametrize(
    "unprobe",
    [
        _drop_the_probe,
        _probe_after_the_cache_key_step,
        _make_the_probe_conditional,
        _let_the_probe_fail,
        _drop_the_probes_timeout,
        _lengthen_the_probes_timeout,
        _probe_before_reporting_cpu_counts,
    ],
    ids=lambda unprobe: unprobe.__name__,
)
def test_a_job_not_probing_its_runner_after_its_cpu_counts_is_refused(
    install, unprobe
):
    document = copy.deepcopy(_main().document)
    install(document["jobs"]["check-cli"]["steps"])
    unprobe(document["jobs"]["check-cli"]["steps"])

    with pytest.raises(RunnerSpeedNotProbedError) as refused:
        _generated("check-cli", Workflow(document))

    assert isinstance(refused.value, ChangeRequiredError)
    message = str(refused.value)
    assert "check-cli" in message
    assert PROBE_RUNNER_SPEED in message
    assert "timeout-minutes: 2" in message
    assert "runner speed class" in message
    assert "workspace at its base" not in message


def test_a_slug_begun_before_the_probe_is_told_how_to_finish():
    refusal = RunnerSpeedNotProbedError("check-cli").begun_before_the_probe(
        "e1-check-cli"
    )

    message = str(refusal)
    assert "check-cli" in message
    assert "e1-check-cli" in message
    assert "workspace at its base" in message
    assert "new slug" in message


def test_the_generator_runs_the_probe_the_contract_names():
    assert PROBE_RUNNER_SPEED == RUNNER_SPEED_COMMAND


def _every_generated_text() -> list[tuple[str, str]]:
    return [
        (
            f"{job_id}-{os}-{arm}-{policy}",
            _of_policy(job_id, os, arm, policy).dump(),
        )
        for job_id, os in _cases()
        for arm in Arm
        for policy in CachePolicy
    ]


def _of_policy(job_id: str, os: str, arm: Arm, policy: CachePolicy) -> Workflow:
    design = dataclasses.replace(
        _design(job_id, (os,)),
        branch=ExperimentBranch("probe", arm, 3),
        cache_policy=policy,
    )
    return experiment_workflow(_main(), design)


_GENERATED_TEXTS = _every_generated_text()


@pytest.mark.parametrize(
    "text",
    [text for _, text in _GENERATED_TEXTS],
    ids=[name for name, _ in _GENERATED_TEXTS],
)
def test_every_generated_workflow_holds_to_the_cpu_count_report(text):
    document = load_yaml(text)
    reporting_steps = {
        step.get("name")
        for job in document["jobs"].values()
        for step in job["steps"]
        if reports_cpu_counts(step)
    }

    assert is_ci_experiment_workflow(document)
    assert is_experiment_workflow(Workflow.load(text), BRANCH)
    assert jobs_without_an_early_cpu_count_report(document) == []
    assert jobs_with_the_wrong_cpu_count_form(document) == []
    assert reporting_steps == {REPORT_STEP_NAME}


@pytest.mark.parametrize(
    "text",
    [text for _, text in _GENERATED_TEXTS],
    ids=[name for name, _ in _GENERATED_TEXTS],
)
def test_every_generated_workflow_probes_its_runner_after_its_cpu_counts(text):
    document = load_yaml(text)
    (job_id,) = (job for job in document["jobs"] if job != GATE_JOB_ID)

    assert jobs_without_a_runner_speed_probe(document) == []
    assert jobs_probing_after_another_task(document) == []
    assert probes_straight_after_reporting_cpu_counts(document["jobs"][job_id])


def test_permissions_are_narrowed_to_what_each_job_needs():
    generated = _generated("test-unit")

    assert generated.document["permissions"] == {}
    assert _job_under_test(generated, "test-unit")["permissions"] == {
        "contents": "read"
    }
    assert generated.document["jobs"][GATE_JOB_ID]["permissions"] == {
        "contents": "read",
        "actions": "read",
    }


def test_the_gate_runs_the_verified_actions_whatever_the_arm_pins():
    arm = Workflow.load(
        MAIN_TEXT.replace(VERIFIED_CHECKOUT_ACTION_REF, "1" * 40).replace(
            VERIFIED_MISE_ACTION_REF, "2" * 40
        )
    )

    generated = experiment_workflow(arm, _design("check-cli"))

    uses = [
        step["uses"]
        for step in generated.document["jobs"][GATE_JOB_ID]["steps"]
        if "uses" in step
    ]
    assert uses == [
        f"{CHECKOUT_ACTION}@{VERIFIED_CHECKOUT_ACTION_REF}",
        f"{MISE_ACTION}@{VERIFIED_MISE_ACTION_REF}",
    ]


def test_only_pushes_to_experiment_branches_trigger_the_workflow():
    generated = _generated("check-cli")

    assert generated.triggers == {"push": {"branches": ["ci-experiment/**"]}}


def test_an_os_the_job_does_not_run_on_is_refused_naming_its_oses():
    with pytest.raises(UnsupportedOsError) as refused:
        _generated("check-cli", oses=("macos-latest",))

    assert isinstance(refused.value, ChangeRequiredError)
    assert "check-cli" in str(refused.value)
    assert "macos-latest" in str(refused.value)
    assert "ubuntu-latest" in str(refused.value)


MAC_VM_LABEL = "accelerator-mac-vm-51554964779-unit"


@pytest.mark.parametrize("job_id", sorted(MAC_VM_JOBS))
def test_mains_own_mac_vm_job_is_refused(job_id):
    with pytest.raises(MacVmRefusedError, match=job_id):
        _generated(job_id, oses=("ubuntu-latest",))


def test_an_experiment_that_asks_for_a_mac_vm_is_refused():
    with pytest.raises(MacVmRefusedError) as refused:
        _generated("test-unit", oses=("ubuntu-latest", MAC_VM_LABEL))

    assert isinstance(refused.value, ChangeRequiredError)
    assert f"the runner {MAC_VM_LABEL}," in str(refused.value)
    assert "a VM on the maintainer's Mac" in str(refused.value)


@pytest.mark.parametrize(
    "runs_on",
    [
        "accelerator-mac-vm-${{ github.run_id }}-unit",
        ["self-hosted", MAC_VM_LABEL],
        {"group": "macs", "labels": [MAC_VM_LABEL]},
        {"labels": MAC_VM_LABEL},
    ],
)
def test_a_job_that_runs_in_a_mac_vm_is_refused_and_not_offered(runs_on):
    arm = _main()
    arm.document["jobs"]["check-cli"]["runs-on"] = runs_on

    with pytest.raises(MacVmRefusedError, match="check-cli"):
        _generated("check-cli", arm=arm, oses=("ubuntu-latest",))
    assert "check-cli" not in supported_job_ids(arm)


def test_a_job_that_hands_outputs_to_others_is_refused_and_not_offered():
    arm = _main()
    arm.document["jobs"]["check-cli"]["outputs"] = {"unit": "github"}

    with pytest.raises(UnsupportedJobError, match="check-cli hands off output"):
        _generated("check-cli", arm=arm)
    assert "check-cli" not in supported_job_ids(arm)


def test_a_job_whose_matrix_holds_a_mac_vm_is_refused_and_not_offered():
    arm = _main()
    matrix = arm.document["jobs"]["test-unit"]["strategy"]["matrix"]
    matrix["os"] = [*matrix["os"], MAC_VM_LABEL]

    with pytest.raises(MacVmRefusedError, match="test-unit"):
        _generated("test-unit", arm=arm, oses=("ubuntu-latest",))
    assert "test-unit" not in supported_job_ids(arm)


def test_the_candidate_measures_its_own_definition_of_the_job():
    document = copy.deepcopy(_main().document)
    document["jobs"]["check-cli"]["steps"][-1]["run"] = "echo changed"

    job = _job_under_test(
        _generated("check-cli", Workflow(document)), "check-cli"
    )

    assert job["steps"][-1]["run"] == "echo changed"


def test_workflow_environment_moves_onto_the_job_under_test():
    document = copy.deepcopy(_main().document)
    document["env"] = {"SHARED": "workflow", "OVERRIDDEN": "workflow"}
    document["jobs"]["check-cli"]["env"] = {"OVERRIDDEN": "job"}

    generated = _generated("check-cli", Workflow(document))

    assert "env" not in generated.document
    assert _job_under_test(generated, "check-cli")["env"] == {
        "SHARED": "workflow",
        "OVERRIDDEN": "job",
    }


def _saving(job_id: str, os: str, arm: Arm) -> Workflow:
    design = dataclasses.replace(
        _design(job_id, (os,), max_parallel=1),
        branch=ExperimentBranch("probe", arm, 3),
        cache_policy=CachePolicy.SAVE_UNDER_PREFIX,
    )
    return experiment_workflow(_main(), design)


def _cache_steps(workflow: Workflow, job_id: str) -> list[Step]:
    return [
        Step(step)
        for step in _job_under_test(workflow, job_id)["steps"]
        if is_cache_step(Step(step))
    ]


def _saved_keys(workflow: Workflow, job_id: str) -> list[str]:
    keys = []
    for step in _cache_steps(workflow, job_id):
        action = CACHE_ACTIONS[step.action or ""]
        assert action.saves_in(step), step.name
        keys.append(action.effective_key(step))
    return keys


@pytest.mark.parametrize("arm", list(Arm))
@pytest.mark.parametrize(("job_id", "os"), _cases())
def test_a_saving_experiment_saves_every_cache_step_under_its_arms_prefix(
    job_id, os, arm
):
    workflow = _saving(job_id, os, arm)

    keys = _saved_keys(workflow, job_id)

    assert len(keys) == len(_cache_steps(_main(), job_id))
    assert all(key.startswith(f"ci-experiment-probe-{arm}-") for key in keys)
    assert (
        guard_findings(workflow, _main(), ExperimentBranch("probe", arm, 3))
        == []
    )


@pytest.mark.parametrize("job_id", sorted(SUPPORTED_JOBS))
def test_baseline_and_candidate_save_under_different_prefixes(job_id):
    os = oses_of(_main().jobs[job_id])[0]

    baseline = _saved_keys(_saving(job_id, os, Arm.BASELINE), job_id)
    candidate = _saved_keys(_saving(job_id, os, Arm.CANDIDATE), job_id)

    assert not set(baseline) & set(candidate)


def _saving_pairs(job_id: str) -> list[tuple[dict, dict]]:
    main_steps = _main().document["jobs"][job_id]["steps"]
    os = oses_of(_main().jobs[job_id])[0]
    generated = _job_under_test(_saving(job_id, os, Arm.CANDIDATE), job_id)
    return list(zip(generated["steps"], main_steps, strict=True))


@pytest.mark.parametrize("job_id", sorted(SUPPORTED_JOBS))
def test_saving_rust_cache_prefixes_its_default_prefix_key(job_id):
    for generated, main in _saving_pairs(job_id):
        if _action(main) != RUST_CACHE_ACTION:
            continue
        inputs = dict(generated["with"])
        assert (
            inputs.pop("prefix-key") == "ci-experiment-probe-candidate-v0-rust"
        )
        assert inputs == main["with"]
        assert generated["uses"] == main["uses"]


@pytest.mark.parametrize("job_id", sorted(SUPPORTED_JOBS))
def test_saving_mise_prefixes_its_cache_key_prefix(job_id):
    for generated, main in _saving_pairs(job_id):
        if _action(main) != MISE_ACTION:
            continue
        inputs = dict(generated["with"])
        original = main["with"].get("cache_key_prefix", "mise-v1")
        assert inputs.pop("cache_key_prefix") == (
            f"ci-experiment-probe-candidate-{original}"
        )
        assert inputs == {
            name: value
            for name, value in main["with"].items()
            if name != "cache_key_prefix"
        }
        assert generated["uses"] == main["uses"]


def test_saving_actions_cache_prefixes_its_key_and_keeps_saving():
    saving = [
        (generated, main)
        for generated, main in _saving_pairs("test-integration")
        if _action(main) == ACTIONS_CACHE
    ]

    assert saving
    for generated, main in saving:
        assert generated["uses"] == main["uses"]
        assert generated["with"] == {
            **main["with"],
            "key": f"ci-experiment-probe-candidate-{main['with']['key']}",
        }


def test_a_mise_step_with_a_full_cache_key_saves_under_the_prefix_too():
    document = copy.deepcopy(_main().document)
    mise = next(
        step
        for step in document["jobs"]["check-cli"]["steps"]
        if _action(step) == MISE_ACTION
    )
    mise["with"]["cache_key"] = "mise-whole-key"

    generated = experiment_workflow(
        Workflow(document),
        dataclasses.replace(
            _design("check-cli"), cache_policy=CachePolicy.SAVE_UNDER_PREFIX
        ),
    )

    assert _saved_keys(generated, "check-cli") == [
        "ci-experiment-probe-candidate-mise-whole-key",
        "ci-experiment-probe-candidate-v0-rust",
    ]


@pytest.mark.parametrize("policy", list(CachePolicy))
def test_the_cache_policy_is_read_back_from_the_workflow(policy):
    generated = experiment_workflow(
        _main(),
        dataclasses.replace(_design("check-cli"), cache_policy=policy),
    )

    assert cache_policy_of(generated) is policy


def test_a_generated_workflow_is_read_back_as_continuing_past_a_failed_task():
    assert continues_past_a_failed_task(_generated("check-cli"))


def test_a_workflow_stopping_at_the_first_failed_task_is_read_back_as_such():
    stopping = Workflow.load(
        _generated("check-cli")
        .dump()
        .replace("mise run --continue-on-error ", "mise run ")
    )

    assert not continues_past_a_failed_task(stopping)
