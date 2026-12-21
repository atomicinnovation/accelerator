import json
import os
import shutil
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from tasks.ci_experiment.branches import Arm, ExperimentBranch
from tasks.ci_experiment.budget import BudgetLimit
from tasks.ci_experiment.gate import main
from tasks.ci_experiment.gate_job import (
    GATE_MISE_VERSION,
    GATE_TOOLS,
    VERIFIED_MISE_ACTION_REF,
)
from tasks.ci_experiment.gate_reasons import GateFault, GateReason
from tasks.ci_experiment.guard import GuardRule
from tasks.ci_experiment.workflow import MISE_ACTION, Step
from tests.unit.tasks.ci_experiment.actions_api import (
    REPOSITORY,
    FakeActionsApi,
    experiment_run_record,
    fake_gh_on_path,
    run_record,
)
from tests.unit.tasks.ci_experiment.canonical_gate import canonical_gate_steps

REPO_ROOT = Path(__file__).resolve().parents[4]
FIXTURES = REPO_ROOT / "tests/unit/tasks/fixtures/ci-experiment"
BRANCH = ExperimentBranch("aa-check", Arm.BASELINE, 1)
OWN_RUN = 4242
ATTEMPT_RUN = {
    "GITHUB_REF_NAME": BRANCH.name,
    "GITHUB_REPOSITORY": REPOSITORY,
    "GITHUB_RUN_ID": str(OWN_RUN),
}
NOW = datetime(2026, 12, 20, 12, 0, tzinfo=UTC)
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


def _own_run() -> dict[str, object]:
    return experiment_run_record(
        OWN_RUN, "in_progress", NOW, branch=BRANCH.name
    )


def _quiet() -> FakeActionsApi:
    return FakeActionsApi([_own_run()])


def _busy() -> FakeActionsApi:
    real = [run_record(number, "in_progress", NOW) for number in (1, 2, 3)]
    return FakeActionsApi([_own_run(), *real])


def _gate(
    workflows: Path,
    api: FakeActionsApi,
    environ: dict[str, str] = ATTEMPT_RUN,
) -> int:
    return main(
        ["--workflows", str(workflows)], environ, run=api, now=lambda: NOW
    )


def test_the_gate_admits_a_compliant_attempt_in_a_quiet_state(tmp_path, capsys):
    workflows = _workflows(tmp_path / "workflows", violating=False)

    exit_code = _gate(workflows, _quiet())

    assert exit_code == 0
    assert "::error" not in capsys.readouterr().out


def test_the_gate_rejects_a_breaching_state_naming_the_limit(tmp_path, capsys):
    workflows = _workflows(tmp_path / "workflows", violating=False)

    exit_code = _gate(workflows, _busy())

    assert exit_code == 1
    assert _error_titles(capsys.readouterr().out) == {
        BudgetLimit.BUSY_PIPELINE.name
    }


def _runs_earlier_today(count: int) -> list[dict[str, object]]:
    return [
        experiment_run_record(
            100 + number, "completed", NOW - timedelta(hours=1)
        )
        for number in range(count)
    ]


@pytest.mark.parametrize(("earlier", "admitted"), [(23, True), (24, False)])
def test_the_gate_counts_itself_once_among_the_days_runs(
    tmp_path, capsys, earlier, admitted
):
    workflows = _workflows(tmp_path / "workflows", violating=False)
    api = FakeActionsApi([*_runs_earlier_today(earlier), _own_run()])

    exit_code = _gate(workflows, api)

    assert exit_code == (0 if admitted else 1)
    expected = set() if admitted else {BudgetLimit.DAILY_RUNS.name}
    assert _error_titles(capsys.readouterr().out) == expected


def test_a_failed_read_of_github_names_the_endpoint(tmp_path, capsys):
    workflows = _workflows(tmp_path / "workflows", violating=False)
    api = FakeActionsApi([_own_run()], failing="/actions/runs")

    exit_code = _gate(workflows, api)

    assert exit_code == 1
    output = capsys.readouterr().out
    (title,) = _error_titles(output)
    assert GateReason.from_title(title) == GateReason(
        GateFault.COULD_NOT_READ_GITHUB
    )
    assert f"repos/{REPOSITORY}/actions/runs" in output


@pytest.mark.parametrize("missing", ["GITHUB_REPOSITORY", "GITHUB_RUN_ID"])
def test_a_run_that_does_not_name_itself_cannot_read_github(
    tmp_path, capsys, missing
):
    workflows = _workflows(tmp_path / "workflows", violating=False)
    environ = {
        key: value for key, value in ATTEMPT_RUN.items() if key != missing
    }

    exit_code = _gate(workflows, _quiet(), environ)

    assert exit_code == 1
    output = capsys.readouterr().out
    assert _error_titles(output) == {GateFault.COULD_NOT_READ_GITHUB.name}
    assert missing in output


def test_an_unreadable_own_plan_is_rejected_without_reading_github(
    tmp_path, capsys
):
    workflows = _workflows(tmp_path / "workflows", violating=False)
    experiment = workflows / "ci-experiment.yml"
    experiment.write_text(
        experiment.read_text().replace("      max-parallel: 2\n", "")
    )
    api = _quiet()

    exit_code = _gate(workflows, api)

    assert exit_code == 1
    assert _error_titles(capsys.readouterr().out) == {
        GuardRule.CANNOT_BE_READ.name
    }
    assert api.calls == []


def test_the_gate_rejects_a_violating_attempt_naming_each_rule(
    tmp_path, capsys
):
    workflows = _workflows(tmp_path / "workflows", violating=True)
    (workflows / "rogue.yml").write_text("on: push\njobs: {}\n")
    api = _busy()

    exit_code = _gate(workflows, api)

    assert exit_code == 1
    assert api.calls == []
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

    exit_code = _gate(workflows, _quiet(), environ)

    assert exit_code == 1
    assert _error_titles(capsys.readouterr().out) == {
        GuardRule.TRIGGERS_BEYOND_EXPERIMENT_PUSHES.name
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


def _real_runs_in_progress(count: int) -> FakeActionsApi:
    now = datetime.now(UTC)
    return FakeActionsApi(
        [run_record(number, "in_progress", now) for number in range(count)]
    )


def _run_gate_steps(
    root: Path,
    gate_environment: Path,
    api: FakeActionsApi,
    *,
    violating: bool = False,
) -> subprocess.CompletedProcess[str]:
    workspace = _checkout(root / "workspace", violating=violating)
    runner_temp = root / "runner-temp"
    runner_temp.mkdir()
    fake_gh = fake_gh_on_path(root / "fake-gh", api)
    steps = canonical_gate_steps()
    environ = {
        key: value
        for key, value in os.environ.items()
        if key not in {"VIRTUAL_ENV", "UV_PROJECT_ENVIRONMENT"}
        and not key.startswith("PYTHON")
    }
    environ |= {
        "PATH": f"{fake_gh}{os.pathsep}{environ['PATH']}",
        "GITHUB_WORKSPACE": str(workspace),
        "GITHUB_REF_NAME": BRANCH.name,
        "GITHUB_REPOSITORY": REPOSITORY,
        "GITHUB_RUN_ID": str(OWN_RUN),
        "GH_TOKEN": "not-a-token",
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
                steps["Copy the gate out of the workspace"].run_text,
                runner_temp,
            ),
        ],
        cwd=workspace,
        env=environ,
        check=True,
    )
    run_gate = steps["Run the experiment gate"]
    return subprocess.run(
        ["bash", "-e", "-c", run_gate.run_text],
        cwd=_in_runner(run_gate.definition["working-directory"], runner_temp),
        env=environ,
        capture_output=True,
        text=True,
        check=False,
    )


def _fake_gh_calls(root: Path) -> list[str]:
    log = root / "fake-gh/calls.log"
    return log.read_text().splitlines() if log.exists() else []


def test_the_gate_steps_admit_a_compliant_checkout_in_a_quiet_state(
    tmp_path, gate_environment
):
    result = _run_gate_steps(
        tmp_path, gate_environment, _real_runs_in_progress(0)
    )

    assert result.returncode == 0, result.stdout + result.stderr
    assert _fake_gh_calls(tmp_path)


def test_the_gate_steps_reject_a_breaching_state_naming_the_limit(
    tmp_path, gate_environment
):
    result = _run_gate_steps(
        tmp_path, gate_environment, _real_runs_in_progress(3)
    )

    assert result.returncode == 1, result.stdout + result.stderr
    assert _error_titles(result.stdout) == {BudgetLimit.BUSY_PIPELINE.name}


def test_the_gate_steps_reject_a_violating_checkout(tmp_path, gate_environment):
    result = _run_gate_steps(
        tmp_path,
        gate_environment,
        _real_runs_in_progress(0),
        violating=True,
    )

    assert result.returncode == 1, result.stdout + result.stderr
    assert _error_titles(result.stdout) == {
        GuardRule.TRIGGERS_BEYOND_EXPERIMENT_PUSHES.name
    }
    assert _fake_gh_calls(tmp_path) == []


MISE_TRUSTING_ONLY_WHAT_IT_IS_TOLD = {"MISE_PARANOID": "1"}
MISE_ACTION_MODELLED_AT = "e6a8b3978addb5a52f2b4cd9d91eafa7f0ab959d"


def _exported_by_the_verified_mise_action(
    step_environment: dict[str, str], workspace: Path
) -> dict[str, str]:
    assert VERIFIED_MISE_ACTION_REF == MISE_ACTION_MODELLED_AT, (
        f"{MISE_ACTION} moved to {VERIFIED_MISE_ACTION_REF}: re-read what its "
        "src/index.ts exports at that ref, then update this model and "
        "MISE_ACTION_MODELLED_AT"
    )
    exports = {"MISE_YES": "1", "MISE_TRUSTED_CONFIG_PATHS": str(workspace)}
    return {
        key: value
        for key, value in exports.items()
        if key not in step_environment
    }


def _step_environment(step: Step, runner_temp: Path) -> dict[str, str]:
    return {
        key: _in_runner(value, runner_temp)
        for key, value in step.definition.get("env", {}).items()
        if key.startswith("MISE_")
    }


def _isolated_mise(home: Path) -> dict[str, str]:
    return {
        "PATH": os.environ["PATH"],
        "HOME": str(home),
        "MISE_DATA_DIR": str(home / "data"),
        "MISE_CONFIG_DIR": str(home / "config"),
        "MISE_STATE_DIR": str(home / "state"),
        "MISE_CACHE_DIR": str(home / "cache"),
    } | MISE_TRUSTING_ONLY_WHAT_IT_IS_TOLD


@pytest.fixture
def gate_mise() -> str:
    mise = shutil.which("mise")
    if mise is None:
        pytest.skip("mise is not on PATH to resolve the gate's tools with")
    reported = subprocess.run(
        [mise, "--version"],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    version = reported[0] if reported else "an unreadable version"
    assert version == GATE_MISE_VERSION, (
        f"mise on PATH is {version} but the gate installs "
        f"{GATE_MISE_VERSION}; run this test under mise {GATE_MISE_VERSION}"
    )
    return mise


def _tools_mise_resolves(
    mise: str, directory: Path, environ: dict[str, str]
) -> dict:
    listed = subprocess.run(
        [mise, "ls", "--current", "--json"],
        cwd=directory,
        env=environ,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        check=False,
    )
    assert listed.returncode == 0, listed.stderr
    return {
        tool: {entry["requested_version"] for entry in entries}
        for tool, entries in json.loads(listed.stdout).items()
    }


def test_the_gate_tools_resolve_where_the_gate_runs(tmp_path, gate_mise):
    steps = canonical_gate_steps()
    install = steps["Install the gate's tools"]
    run_gate = steps["Run the experiment gate"]
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    runner_temp = tmp_path / "runner-temp"
    gate_directory = Path(
        _in_runner(install.inputs["working_directory"], runner_temp)
    )
    gate_directory.mkdir(parents=True)
    (gate_directory / "mise.toml").write_text(install.inputs["mise_toml"])
    install_environment = _step_environment(install, runner_temp)
    exported = _exported_by_the_verified_mise_action(
        install_environment, workspace
    )
    mise = _isolated_mise(tmp_path / "home")
    expected = {tool: {version} for tool, version in GATE_TOOLS.items()}

    installing = _tools_mise_resolves(
        gate_mise, gate_directory, mise | exported | install_environment
    )
    running = _tools_mise_resolves(
        gate_mise,
        Path(_in_runner(run_gate.definition["working-directory"], runner_temp)),
        mise | exported | _step_environment(run_gate, runner_temp),
    )

    assert installing == expected
    assert running == expected
