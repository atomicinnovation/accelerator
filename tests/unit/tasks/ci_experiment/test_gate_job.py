import subprocess
import tomllib
from pathlib import Path

import pytest

from tasks.ci_experiment.branches import Arm, ExperimentBranch
from tasks.ci_experiment.gate_job import (
    GATE_TOOLS,
    VERIFIED_CHECKOUT_ACTION_REF,
    VERIFIED_MISE_ACTION_REF,
    canonical_gate_job,
)
from tasks.ci_experiment.job_token import (
    JOB_TOKEN,
    MISE_TOKEN_VARIABLE,
    withdraws_the_exported_job_token,
)
from tasks.ci_experiment.workflow import (
    CHECKOUT_ACTION,
    MISE_ACTION,
    Step,
    Workflow,
)
from tasks.shared.ci_log_contract import LOGICAL_CPUS_LINE
from tests.unit.tasks.ci_experiment.canonical_gate import (
    MISE_CONFIG_FILES,
    canonical_gate_steps,
)
from tests.unit.tasks.ci_experiment.mise_action import (
    MiseActionRun,
    run_of_the_verified_mise_action,
)
from tests.unit.tasks.ci_experiment.runner_expressions import (
    Runner,
    as_the_runner_hands_it,
)

REPO_ROOT = Path(__file__).resolve().parents[4]
FIXTURES = REPO_ROOT / "tests/unit/tasks/fixtures/ci-experiment"
BRANCH = ExperimentBranch("aa-check", Arm.BASELINE, 1)


def test_the_gate_tools_are_the_repositorys_uv_and_python_pins():
    tools = tomllib.loads((REPO_ROOT / "mise.toml").read_text())["tools"]

    assert {"uv": tools["uv"], "python": tools["python"]} == GATE_TOOLS


def _main_steps_using(action: str) -> list[Step]:
    main = Workflow.load((REPO_ROOT / ".github/workflows/main.yml").read_text())
    return [
        step
        for job in main.jobs.values()
        for step in job.steps
        if step.action == action
    ]


def _main_refs_of(action: str) -> set[str | None]:
    return {step.ref for step in _main_steps_using(action)}


def test_the_verified_mise_action_ref_is_the_one_main_uses():
    assert _main_refs_of(MISE_ACTION) == {VERIFIED_MISE_ACTION_REF}


def test_the_verified_checkout_action_ref_is_the_one_main_uses():
    assert _main_refs_of(CHECKOUT_ACTION) == {VERIFIED_CHECKOUT_ACTION_REF}


def _mise_install() -> Step:
    return next(
        step
        for step in canonical_gate_steps().values()
        if step.action == MISE_ACTION
    )


def test_the_gate_installs_the_mise_main_uses():
    versions = {
        step.inputs.get("version") for step in _main_steps_using(MISE_ACTION)
    }

    assert versions == {_mise_install().inputs.get("version")}


MISE_RELEASE_LINUX_X64_BINARY_SHA256 = {
    "2026.10.8": (
        "c72477ae6c3a8e7d817a322f43da70e4643e75ee5c21265f1c19c894273b7428"
    ),
}


def test_the_gate_verifies_its_mise_binary_against_its_release_checksum():
    install = _mise_install()
    version = install.inputs.get("version")

    assert install.inputs.get("sha256") == (
        MISE_RELEASE_LINUX_X64_BINARY_SHA256.get(version)
    ), (
        f"record the linux-x64 binary checksum from mise {version}'s "
        "SHASUMS256.txt here and in the gate together"
    )


def test_mise_trusts_the_directory_the_gate_writes_its_tools_to():
    gate_directory = _mise_install().inputs["working_directory"]
    in_gate_directory = [
        step
        for step in canonical_gate_steps().values()
        if gate_directory
        in (
            step.inputs.get("working_directory"),
            step.definition.get("working-directory"),
        )
    ]

    assert [step.name for step in in_gate_directory] == [
        "Install mise",
        "Install the gate's tools",
        "Run the experiment gate",
    ]
    for step in in_gate_directory:
        trusted = step.definition.get("env", {}).get(
            "MISE_TRUSTED_CONFIG_PATHS"
        )
        assert trusted == gate_directory, step.name


def test_no_gate_step_in_the_checkout_names_a_mise_config_file():
    in_the_checkout = [
        step
        for step in canonical_gate_steps().values()
        if "working-directory" not in step.definition
    ]

    named = {
        (step.name, config)
        for step in in_the_checkout
        for config in MISE_CONFIG_FILES
        if config in step.run_text
    }

    assert in_the_checkout
    assert named == set()


def _gate_run_of_the_mise_action(
    install: Step, *, job_token: str = "the-job-token"
) -> MiseActionRun:
    runner = Runner(
        workspace=Path("/workspace"),
        temp=Path("/runner-temp"),
        home=Path("/home"),
        job_token=job_token,
    )
    handed = as_the_runner_hands_it(install, runner)
    return run_of_the_verified_mise_action(
        handed,
        runner.workspace,
        handed.definition.get("env", {}),
        Path("/mise"),
        job_token=job_token,
    )


def test_the_mise_action_installs_only_mise_leaving_the_tools_to_the_gate():
    action = _gate_run_of_the_mise_action(_mise_install())

    assert action.writes == {}
    assert not action.installs


def test_the_mise_action_exports_what_the_gate_step_leaves_unset():
    action = _gate_run_of_the_mise_action(_mise_install())

    assert action.exports == {
        "MISE_LOG_LEVEL": "info",
        "MISE_GITHUB_TOKEN": "the-job-token",
        "MISE_YES": "1",
    }


def test_the_mise_action_exports_no_github_token_when_the_job_has_none():
    action = _gate_run_of_the_mise_action(_mise_install(), job_token="")

    assert "MISE_GITHUB_TOKEN" not in action.exports


def test_the_mise_action_puts_mise_on_path_and_then_its_shims_before_it():
    action = _gate_run_of_the_mise_action(_mise_install())

    assert action.installs_mise_at == Path("/mise/bin/mise")
    assert action.adds_to_path == (Path("/mise/bin"), Path("/mise/shims"))


def test_the_mise_action_model_refuses_an_input_it_does_not_model():
    install = _mise_install()
    reshimming = Step(
        {**install.definition, "with": {**install.inputs, "reshim": True}}
    )

    with pytest.raises(AssertionError, match="reshim"):
        _gate_run_of_the_mise_action(reshimming)


def test_the_gate_runs_only_the_verified_actions():
    gate = canonical_gate_job(BRANCH)
    uses = [step["uses"] for step in gate["steps"] if "uses" in step]

    assert uses == [
        f"{CHECKOUT_ACTION}@{VERIFIED_CHECKOUT_ACTION_REF}",
        f"{MISE_ACTION}@{VERIFIED_MISE_ACTION_REF}",
    ]


def test_the_gate_is_named_for_the_attempt():
    branch = ExperimentBranch("warm-cache", Arm.CANDIDATE, 4)

    gate = canonical_gate_job(branch)

    assert gate["name"] == "warm-cache / candidate / gate / attempt 4"


def test_the_gate_hands_mise_the_job_token():
    assert _mise_install().inputs.get("github_token") == JOB_TOKEN


def test_the_gate_withdraws_mises_copy_straight_after_installing_mise():
    names = list(canonical_gate_steps())
    after_mise = canonical_gate_steps()[names[names.index("Install mise") + 1]]

    assert withdraws_the_exported_job_token(after_mise)


def test_the_gates_tools_install_with_their_own_job_token():
    tools = canonical_gate_steps()["Install the gate's tools"]

    assert tools.definition["env"].get(MISE_TOKEN_VARIABLE) == JOB_TOKEN


def test_the_gate_runs_on_ubuntu_with_read_only_permissions():
    gate = canonical_gate_job(BRANCH)

    assert gate["runs-on"] == "ubuntu-latest"
    assert gate["timeout-minutes"] == 10
    assert gate["permissions"] == {"contents": "read", "actions": "read"}


def test_the_compliant_fixture_holds_the_canonical_gate():
    compliant = Workflow.load((FIXTURES / "compliant.yml").read_text())

    assert compliant.document["jobs"]["experiment-gate"] == (
        canonical_gate_job(BRANCH)
    )


def test_the_gate_first_reports_its_runners_cpu_count_on_the_contract_line():
    report = canonical_gate_job(BRANCH)["steps"][0]

    printed = subprocess.run(
        [report["shell"], "-c", report["run"]],
        capture_output=True,
        text=True,
        check=True,
    ).stdout

    assert report["name"] == "Report the runner's CPU counts"
    assert LOGICAL_CPUS_LINE.fullmatch(printed.strip())
