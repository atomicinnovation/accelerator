import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from tasks.ci_experiment.branches import Arm, ExperimentBranch
from tasks.ci_experiment.gate import main
from tasks.ci_experiment.gate_job import canonical_gate_job
from tasks.ci_experiment.gate_reasons import GateReason
from tasks.ci_experiment.guard import GuardRule
from tasks.ci_experiment.workflow import Workflow

REPO_ROOT = Path(__file__).resolve().parents[4]
FIXTURES = REPO_ROOT / "tests/unit/tasks/fixtures/ci-experiment"
BRANCH = ExperimentBranch("aa-check", Arm.BASELINE, 1)
ATTEMPT_RUN = {"GITHUB_REF_NAME": BRANCH.name}
VIOLATION = (
    "  pull_request:\n  push:\n    branches:\n      - ci-experiment/**\n"
)


def _workflows(directory: Path, *, violating: bool) -> Path:
    directory.mkdir(parents=True)
    shutil.copy(FIXTURES / "pipeline.yml", directory / "main.yml")
    compliant = (FIXTURES / "compliant.yml").read_text()
    experiment = (
        compliant.replace(
            "  push:\n    branches:\n      - ci-experiment/**\n", VIOLATION
        )
        if violating
        else compliant
    )
    (directory / "ci-experiment.yml").write_text(experiment)
    return directory


def _error_titles(output: str) -> set[str]:
    return {
        line.removeprefix("::error title=").partition("::")[0]
        for line in output.splitlines()
        if line.startswith("::error title=")
    }


def test_the_gate_admits_a_compliant_attempt(tmp_path, capsys):
    workflows = _workflows(tmp_path / "workflows", violating=False)

    exit_code = main(["--workflows", str(workflows)], ATTEMPT_RUN)

    assert exit_code == 0
    assert "::error" not in capsys.readouterr().out


def test_the_gate_rejects_a_violating_attempt_naming_each_rule(
    tmp_path, capsys
):
    workflows = _workflows(tmp_path / "workflows", violating=True)
    (workflows / "rogue.yml").write_text("on: push\njobs: {}\n")

    exit_code = main(["--workflows", str(workflows)], ATTEMPT_RUN)

    assert exit_code == 1
    titles = _error_titles(capsys.readouterr().out)
    assert titles == {
        GuardRule.TRIGGERS_BEYOND_EXPERIMENT_PUSHES.name,
        GuardRule.BYPASSES_THE_GATE.name,
    }
    assert all(GateReason.from_title(title) for title in titles)


@pytest.mark.parametrize(
    "environ",
    [{}, {"GITHUB_REF_NAME": "main"}, {"GITHUB_REF_NAME": "ci-experiment/x"}],
)
def test_the_gate_rejects_a_run_on_anything_but_an_attempt_branch(
    tmp_path, capsys, environ
):
    workflows = _workflows(tmp_path / "workflows", violating=False)

    exit_code = main(["--workflows", str(workflows)], environ)

    assert exit_code == 1
    assert _error_titles(capsys.readouterr().out) == {
        GuardRule.TRIGGERS_BEYOND_EXPERIMENT_PUSHES.name
    }


def _gate_steps() -> dict[str, str]:
    pipeline = Workflow.load((FIXTURES / "pipeline.yml").read_text())
    return {
        step["name"]: step
        for step in canonical_gate_job(BRANCH, pipeline)["steps"]
    }


def _in_runner(text: str, runner_temp: Path) -> str:
    return text.replace("${{ runner.temp }}", str(runner_temp))


def _checkout(workspace: Path, *, violating: bool) -> Path:
    workspace.mkdir()
    shutil.copytree(
        REPO_ROOT / "tasks/ci_experiment",
        workspace / "tasks/ci_experiment",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    for name in ("pyproject.toml", "uv.lock"):
        shutil.copy(REPO_ROOT / name, workspace / name)
    _workflows(workspace / ".github/workflows", violating=violating)
    return workspace


@pytest.fixture(scope="module")
def gate_environment(tmp_path_factory) -> Path:
    return tmp_path_factory.mktemp("gate-environment") / ".venv"


def _run_gate_steps(
    root: Path, gate_environment: Path, *, violating: bool
) -> subprocess.CompletedProcess[str]:
    workspace = _checkout(root / "workspace", violating=violating)
    runner_temp = root / "runner-temp"
    runner_temp.mkdir()
    steps = _gate_steps()
    environ = {
        key: value
        for key, value in os.environ.items()
        if key not in {"VIRTUAL_ENV", "UV_PROJECT_ENVIRONMENT"}
        and not key.startswith("PYTHON")
    }
    environ |= {
        "GITHUB_WORKSPACE": str(workspace),
        "GITHUB_REF_NAME": BRANCH.name,
        "UV_OFFLINE": "1",
        "UV_PYTHON": sys.executable,
        "UV_PROJECT_ENVIRONMENT": str(gate_environment),
    }
    subprocess.run(
        [
            "bash",
            "-e",
            "-c",
            _in_runner(
                steps["Copy the gate out of the workspace"]["run"], runner_temp
            ),
        ],
        cwd=workspace,
        env=environ,
        check=True,
    )
    run_gate = steps["Run the experiment gate"]
    return subprocess.run(
        ["bash", "-e", "-c", run_gate["run"]],
        cwd=_in_runner(run_gate["working-directory"], runner_temp),
        env=environ,
        capture_output=True,
        text=True,
        check=False,
    )


def test_the_gate_steps_admit_a_compliant_checkout(tmp_path, gate_environment):
    result = _run_gate_steps(tmp_path, gate_environment, violating=False)

    assert result.returncode == 0, result.stdout + result.stderr


def test_the_gate_steps_reject_a_violating_checkout(tmp_path, gate_environment):
    result = _run_gate_steps(tmp_path, gate_environment, violating=True)

    assert result.returncode == 1, result.stdout + result.stderr
    assert _error_titles(result.stdout) == {
        GuardRule.TRIGGERS_BEYOND_EXPERIMENT_PUSHES.name
    }
