import subprocess
import tomllib
from pathlib import Path

from tasks.ci_experiment.branches import Arm, ExperimentBranch
from tasks.ci_experiment.gate_job import (
    GATE_TOOLS,
    VERIFIED_MISE_ACTION_REF,
    canonical_gate_job,
)
from tasks.ci_experiment.workflow import (
    CHECKOUT_ACTION,
    MISE_ACTION,
    Step,
    Workflow,
)
from tasks.shared.ci_log_contract import LOGICAL_CPUS_LINE

REPO_ROOT = Path(__file__).resolve().parents[4]
FIXTURES = REPO_ROOT / "tests/unit/tasks/fixtures/ci-experiment"
BRANCH = ExperimentBranch("aa-check", Arm.BASELINE, 1)


def _pipeline() -> Workflow:
    return Workflow.load((FIXTURES / "pipeline.yml").read_text())


def test_the_gate_tools_are_the_repositorys_uv_and_python_pins():
    tools = tomllib.loads((REPO_ROOT / "mise.toml").read_text())["tools"]

    assert {"uv": tools["uv"], "python": tools["python"]} == GATE_TOOLS


def test_the_verified_mise_action_ref_is_the_one_main_uses():
    main = Workflow.load((REPO_ROOT / ".github/workflows/main.yml").read_text())
    refs = {
        step.ref
        for job in main.jobs.values()
        for step in job.steps
        if step.action == MISE_ACTION
    }

    assert refs == {VERIFIED_MISE_ACTION_REF}


def _main_mise_steps() -> list[Step]:
    main = Workflow.load((REPO_ROOT / ".github/workflows/main.yml").read_text())
    return [
        step
        for job in main.jobs.values()
        for step in job.steps
        if step.action == MISE_ACTION
    ]


def _gate_steps() -> list[Step]:
    return [
        Step(step) for step in canonical_gate_job(BRANCH, _pipeline())["steps"]
    ]


def _gate_tool_install() -> Step:
    return next(step for step in _gate_steps() if step.action == MISE_ACTION)


def test_the_gate_installs_its_tools_with_the_mise_main_uses():
    versions = {step.inputs.get("version") for step in _main_mise_steps()}

    assert versions == {_gate_tool_install().inputs.get("version")}


def test_mise_trusts_the_directory_the_gate_writes_its_tools_to():
    gate_directory = _gate_tool_install().inputs["working_directory"]
    in_gate_directory = [
        step
        for step in _gate_steps()
        if gate_directory
        in (
            step.inputs.get("working_directory"),
            step.definition.get("working-directory"),
        )
    ]

    assert [step.name for step in in_gate_directory] == [
        "Install the gate's tools",
        "Run the experiment gate",
    ]
    for step in in_gate_directory:
        trusted = step.definition.get("env", {}).get(
            "MISE_TRUSTED_CONFIG_PATHS"
        )
        assert trusted == gate_directory, step.name


def test_the_gate_copies_its_action_pins_from_the_pipeline():
    gate = canonical_gate_job(BRANCH, _pipeline())
    uses = [step["uses"] for step in gate["steps"] if "uses" in step]

    assert uses == [
        f"{CHECKOUT_ACTION}@1111111111111111111111111111111111111111",
        f"{MISE_ACTION}@2222222222222222222222222222222222222222",
    ]


def test_the_gate_is_named_for_the_attempt():
    branch = ExperimentBranch("warm-cache", Arm.CANDIDATE, 4)

    gate = canonical_gate_job(branch, _pipeline())

    assert gate["name"] == "warm-cache / candidate / gate / attempt 4"


def test_the_gate_runs_on_ubuntu_with_read_only_permissions():
    gate = canonical_gate_job(BRANCH, _pipeline())

    assert gate["runs-on"] == "ubuntu-latest"
    assert gate["timeout-minutes"] == 10
    assert gate["permissions"] == {"contents": "read", "actions": "read"}


def test_the_compliant_fixture_holds_the_canonical_gate():
    compliant = Workflow.load((FIXTURES / "compliant.yml").read_text())

    assert compliant.document["jobs"]["experiment-gate"] == (
        canonical_gate_job(BRANCH, _pipeline())
    )


def test_the_gate_first_reports_its_runners_cpu_count_on_the_contract_line():
    report = canonical_gate_job(BRANCH, _pipeline())["steps"][0]

    printed = subprocess.run(
        [report["shell"], "-c", report["run"]],
        capture_output=True,
        text=True,
        check=True,
    ).stdout

    assert report["name"] == "Report the runner's CPU counts"
    assert LOGICAL_CPUS_LINE.fullmatch(printed.strip())
