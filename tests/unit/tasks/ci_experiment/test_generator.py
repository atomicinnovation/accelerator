import copy
import subprocess
from pathlib import Path

import pytest

from tasks.ci_experiment.branches import Arm, ExperimentBranch
from tasks.ci_experiment.design import CachePolicy, ExperimentDesign
from tasks.ci_experiment.generator import (
    PublishingJobRefusedError,
    UnsupportedCacheStepError,
    UnsupportedJobError,
    UnsupportedOsError,
    experiment_workflow,
    oses_of,
    supported_job_ids,
)
from tasks.ci_experiment.guard import GATE_JOB_ID, guard_findings
from tasks.ci_experiment.refusals import ChangeRequiredError
from tasks.ci_experiment.run_plan import RepetitionRange
from tasks.ci_experiment.workflow import (
    CHECKOUT_ACTION,
    MISE_ACTION,
    RUST_CACHE_ACTION,
    Workflow,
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
    "ci-passed": "needs",
    "assemble-runtime": "artifact",
    "smoke-runtime": "needs",
}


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
    timeout_minutes: int = 60,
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
    return experiment_workflow(
        arm or _main(), _main(), _design(job_id, **design)
    )


def _job_under_test(workflow: Workflow, job_id: str) -> dict:
    return workflow.document["jobs"][job_id]


def _cases() -> list[tuple[str, str]]:
    main = _main()
    return [
        (job_id, os)
        for job_id in sorted(SUPPORTED_JOBS)
        for os in oses_of(main.jobs[job_id])
    ]


def _without_cpu_counts(steps: list[dict], main_steps: list[dict]) -> list:
    if any(step.get("run") == CPU_COUNTS for step in main_steps):
        return steps
    return [step for step in steps if step.get("run") != CPU_COUNTS]


def _paired_steps(job_id: str) -> list[tuple[dict, dict]]:
    main_steps = _main().document["jobs"][job_id]["steps"]
    generated = _job_under_test(_generated(job_id), job_id)["steps"]
    return list(
        zip(
            _without_cpu_counts(generated, main_steps),
            main_steps,
            strict=True,
        )
    )


def _action(step: dict) -> str:
    return str(step.get("uses", "")).partition("@")[0]


def test_the_supported_jobs_are_those_with_no_upstream_or_hand_off():
    assert set(supported_job_ids(_main())) == SUPPORTED_JOBS


def test_every_main_job_is_classified():
    classified = (
        SUPPORTED_JOBS | set(PUBLISHER_REACHED) | set(STRUCTURAL_REASON)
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
        path = tmp_path / f"{job_id}-{os}.yml"
        path.write_text(_generated(job_id, oses=(os,)).dump())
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
    main_job = _main().document["jobs"][job_id]

    generated = _generated(job_id)

    job = _job_under_test(generated, job_id)
    assert set(generated.document["jobs"]) == {GATE_JOB_ID, job_id}
    assert job["runs-on"] == main_job["runs-on"]
    assert job.get("env") == main_job.get("env")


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


@pytest.mark.parametrize("job_id", sorted(SUPPORTED_JOBS))
def test_every_other_step_is_mains_in_order(job_id):
    for generated, main in _paired_steps(job_id):
        if _action(main) not in {RUST_CACHE_ACTION, MISE_ACTION, ACTIONS_CACHE}:
            assert generated == main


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


def test_generating_leaves_the_pipelines_unchanged():
    arm = _main()
    base = _main()

    experiment_workflow(arm, base, _design("test-integration"))

    assert arm.dump() == MAIN_DUMPED
    assert base.dump() == MAIN_DUMPED


def test_by_default_five_repetitions_run_from_the_first():
    job = _job_under_test(_generated("check-cli"), "check-cli")

    assert job["strategy"]["matrix"]["rep"] == [1, 2, 3, 4, 5]


def test_a_later_range_repeats_from_its_first_repetition():
    job = _job_under_test(
        _generated("check-cli", repetitions=RepetitionRange(8, 12)),
        "check-cli",
    )

    assert job["strategy"]["matrix"]["rep"] == [8, 9, 10, 11, 12]


def test_a_job_keeps_mains_timeout():
    job = _job_under_test(
        _generated("test-visual-regression", timeout_minutes=45),
        "test-visual-regression",
    )

    assert job["timeout-minutes"] == 20


def test_a_job_without_a_timeout_takes_the_designs():
    job = _job_under_test(
        _generated("check-cli", timeout_minutes=45), "check-cli"
    )

    assert job["timeout-minutes"] == 45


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


def test_the_job_under_test_waits_for_the_gate():
    job = _job_under_test(_generated("check-cli"), "check-cli")

    assert job["needs"] == GATE_JOB_ID


def test_a_job_lacking_the_cpu_counts_reports_them_after_installing_tools():
    steps = _job_under_test(_generated("check-cli"), "check-cli")["steps"]
    mise = next(
        index
        for index, step in enumerate(steps)
        if _action(step) == MISE_ACTION
    )

    assert steps[mise + 1]["run"] == CPU_COUNTS
    assert [step.get("run") for step in steps].count(CPU_COUNTS) == 1


def test_a_job_already_reporting_cpu_counts_reports_them_once():
    steps = _job_under_test(_generated("test-unit"), "test-unit")["steps"]

    assert [step.get("run") for step in steps].count(CPU_COUNTS) == 1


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


def test_the_gate_takes_its_action_pins_from_the_base():
    base = Workflow.load((FIXTURES / "pipeline.yml").read_text())

    generated = experiment_workflow(_main(), base, _design("check-cli"))

    uses = [
        step["uses"]
        for step in generated.document["jobs"][GATE_JOB_ID]["steps"]
        if "uses" in step
    ]
    assert uses == [
        f"{CHECKOUT_ACTION}@" + "1" * 40,
        f"{MISE_ACTION}@" + "2" * 40,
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
