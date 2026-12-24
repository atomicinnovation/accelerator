import dataclasses
import hashlib
import json
import os
import shutil
import subprocess
import sys
from collections.abc import Iterator, Mapping
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from tasks.ci_experiment.branches import Arm, ExperimentBranch
from tasks.ci_experiment.budget import BudgetLimit
from tasks.ci_experiment.gate import main
from tasks.ci_experiment.gate_job import GATE_MISE_VERSION, GATE_TOOLS
from tasks.ci_experiment.gate_reasons import GateFault, GateReason
from tasks.ci_experiment.guard import GuardRule
from tasks.ci_experiment.workflow import CHECKOUT_ACTION, MISE_ACTION, Step
from tests.unit.tasks.ci_experiment.actions_api import (
    REPOSITORY,
    FakeActionsApi,
    experiment_run_record,
    fake_gh_on_path,
    run_record,
)
from tests.unit.tasks.ci_experiment.canonical_gate import (
    MISE_CONFIG_FILES,
    canonical_gate_steps,
)
from tests.unit.tasks.ci_experiment.mise_action import (
    run_of_the_verified_mise_action,
)
from tests.unit.tasks.ci_experiment.runner_expressions import (
    Runner,
    as_the_runner_hands_it,
    in_runner,
)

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


def _checkout(workspace: Path, *, violating: bool) -> Path:
    workspace.mkdir(parents=True)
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
            in_runner(
                steps["Copy the gate out of the workspace"].run_text,
                runner_temp,
                workspace,
            ),
        ],
        cwd=workspace,
        env=environ,
        check=True,
    )
    run_gate = steps["Run the experiment gate"]
    return subprocess.run(
        ["bash", "-e", "-c", run_gate.run_text],
        cwd=in_runner(
            run_gate.definition["working-directory"], runner_temp, workspace
        ),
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


GATE_STEP = "Run the experiment gate"
MISE_AS_ON_THE_RUNNER: dict[str, str] = {}
MISE_IN_PARANOID_MODE = {"MISE_PARANOID": "1"}
A_PATH_WITHOUT_MISE = os.pathsep.join(["/usr/bin", "/bin"])
NETWORK_FAILURE_SIGNS = (
    "error sending request",
    "transport error",
    "dns error",
    "rate limit",
)


class StepFailedError(AssertionError):
    def __init__(self, command: list[str], output: str) -> None:
        super().__init__(f"{command} failed:\n{output}")
        self.output = output

    @property
    def failed_on_the_network(self) -> bool:
        return any(sign in self.output for sign in NETWORK_FAILURE_SIGNS)


def _declared_mise_env(step: Step) -> dict[str, str]:
    return {
        key: value
        for key, value in step.definition.get("env", {}).items()
        if key.startswith("MISE_")
    }


def _isolated_mise(home: Path) -> dict[str, str]:
    return {
        "PATH": A_PATH_WITHOUT_MISE,
        "HOME": str(home),
        "MISE_DATA_DIR": str(home / "data"),
        "MISE_CONFIG_DIR": str(home / "config"),
        "MISE_STATE_DIR": str(home / "state"),
        "MISE_CACHE_DIR": str(home / "cache"),
    }


def _the_jobs_token() -> str:
    return os.environ.get("GITHUB_TOKEN", "")


@pytest.fixture
def gate_mise() -> str:
    mise = shutil.which("mise")
    if mise is None:
        pytest.skip("mise is not on PATH to resolve the gate's tools with")
    reported = _run([mise, "--version"], Path.cwd(), dict(os.environ))
    words = reported.stdout.split()
    version = words[0] if words else "an unreadable version"
    assert version == GATE_MISE_VERSION, (
        f"mise on PATH is {version} but the gate installs "
        f"{GATE_MISE_VERSION}; run this test under mise {GATE_MISE_VERSION}"
    )
    return str(Path(mise).resolve())


def _already_installed(tools: Mapping[str, str], mise: str, home: Path) -> None:
    home.mkdir()
    for tool, version in tools.items():
        try:
            where = _run(
                [mise, "where", f"{tool}@{version}"], home, dict(os.environ)
            )
        except StepFailedError as failure:
            raise AssertionError(
                f"install {tool}@{version} with mise so the gate's install "
                f"can find it without the network: {failure.output}"
            ) from failure
        installs = home / "data/installs" / tool
        installs.mkdir(parents=True)
        (installs / version).symlink_to(where.stdout.strip())


def _run(
    command: list[str], directory: Path, environ: Mapping[str, str]
) -> subprocess.CompletedProcess[str]:
    ran = subprocess.run(
        command,
        cwd=directory,
        env=environ,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        check=False,
    )
    if ran.returncode != 0:
        raise StepFailedError(command, ran.stdout + ran.stderr)
    return ran


def _run_the_mise_action(
    step: Step, mise: str, runner: Runner, environ: dict[str, str]
) -> None:
    declared = _declared_mise_env(step)
    action = run_of_the_verified_mise_action(
        step,
        runner.workspace,
        declared,
        Path(environ["MISE_DATA_DIR"]),
        job_token=runner.job_token,
    )
    for path, body in action.writes.items():
        path.write_text(body)
    action.installs_mise_at.parent.mkdir(parents=True, exist_ok=True)
    action.installs_mise_at.symlink_to(mise)
    environ |= action.exports
    for entry in action.adds_to_path:
        environ["PATH"] = f"{entry}{os.pathsep}{environ['PATH']}"
    if action.installs:
        _run(["mise", "install"], action.runs_mise_in, environ | declared)


def _directory_of(step: Step, runner: Runner) -> Path:
    return Path(step.definition.get("working-directory", runner.workspace))


def _steps_before_the_gate(
    mise: str,
    runner: Runner,
    mise_mode: Mapping[str, str],
    steps: Mapping[str, Step] | None = None,
) -> Iterator[tuple[Step, dict[str, str]]]:
    environ = (
        _isolated_mise(runner.home)
        | {"GITHUB_WORKSPACE": str(runner.workspace)}
        | mise_mode
    )
    github_env = runner.temp / "github-env"
    for unresolved in (steps or canonical_gate_steps()).values():
        step = as_the_runner_hands_it(unresolved, runner)
        runs_with = environ | _declared_mise_env(step)
        if step.name == GATE_STEP:
            yield step, runs_with
            return
        if step.action == CHECKOUT_ACTION:
            continue
        if step.action == MISE_ACTION:
            _run_the_mise_action(step, mise, runner, environ)
            yield step, dict(environ)
        elif step.action is None:
            github_env.write_text("")
            _run(
                ["bash", "-e", "-c", step.run_text],
                _directory_of(step, runner),
                runs_with | {"GITHUB_ENV": str(github_env)},
            )
            yield step, runs_with
            environ |= _written_to(github_env)
        else:
            raise AssertionError(f"the harness does not model {step.uses}")
    raise AssertionError(f"the gate job has no {GATE_STEP!r} step")


def _written_to(github_env: Path) -> dict[str, str]:
    return dict(
        line.split("=", 1)
        for line in github_env.read_text().splitlines()
        if "=" in line
    )


def _run_the_steps_before_the_gate(
    mise: str,
    runner: Runner,
    mise_mode: Mapping[str, str],
    steps: Mapping[str, Step] | None = None,
) -> tuple[Path, dict[str, str]]:
    *_, (gate, runs_with) = _steps_before_the_gate(
        mise, runner, mise_mode, steps
    )
    return _directory_of(gate, runner), runs_with


def _tools_mise_resolves(
    directory: Path, environ: dict[str, str]
) -> dict[str, set[str]]:
    listed = _run(["mise", "ls", "--current", "--json"], directory, environ)
    return {
        tool: {entry["requested_version"] for entry in entries}
        for tool, entries in json.loads(listed.stdout).items()
    }


def _version_the_gate_runs(
    tool: str, directory: Path, environ: dict[str, str]
) -> str:
    return _run([tool, "--version"], directory, environ).stdout.strip()


def _files_under(directory: Path) -> dict[Path, str]:
    return {
        path.relative_to(directory): hashlib.sha256(
            path.read_bytes()
        ).hexdigest()
        for path in directory.rglob("*")
        if path.is_file()
    }


@pytest.fixture
def runner(tmp_path) -> Runner:
    work = tmp_path / "work"
    workspace = _checkout(work / "accelerator/accelerator", violating=False)
    shutil.copy(REPO_ROOT / "mise.toml", workspace / "mise.toml")
    temp = work / "_temp"
    temp.mkdir()
    return Runner(
        workspace=workspace,
        temp=temp,
        home=tmp_path / "home",
        job_token=_the_jobs_token(),
    )


def _gate_tools_pinned() -> dict[str, set[str]]:
    return {tool: {version} for tool, version in GATE_TOOLS.items()}


def test_the_gate_tools_resolve_where_the_gate_runs(runner, gate_mise):
    _already_installed(GATE_TOOLS, gate_mise, runner.home)

    directory, environ = _run_the_steps_before_the_gate(
        gate_mise, runner, MISE_AS_ON_THE_RUNNER
    )

    assert _tools_mise_resolves(directory, environ) == _gate_tools_pinned()
    shims = runner.home / "data/shims"
    assert shutil.which("python", path=environ["PATH"]) == str(shims / "python")
    assert _version_the_gate_runs("python", directory, environ) == (
        f"Python {GATE_TOOLS['python']}"
    )


def test_the_gate_config_is_valid_and_trusted_by_its_path(runner, gate_mise):
    _already_installed(GATE_TOOLS, gate_mise, runner.home)

    directory, environ = _run_the_steps_before_the_gate(
        gate_mise, runner, MISE_IN_PARANOID_MODE
    )

    assert _tools_mise_resolves(directory, environ) == _gate_tools_pinned()


def test_uv_resolves_through_the_gate_shims(runner, gate_mise):
    python_only = {"python": GATE_TOOLS["python"]}
    _already_installed(python_only, gate_mise, runner.home)

    try:
        directory, environ = _run_the_steps_before_the_gate(
            gate_mise, runner, MISE_AS_ON_THE_RUNNER
        )
    except StepFailedError as failure:
        if failure.failed_on_the_network:
            pytest.skip(
                "mise could not install uv through aqua over the network "
                f"here: {failure.output.strip()[-300:]}"
            )
        raise

    shims = runner.home / "data/shims"
    assert shutil.which("uv", path=environ["PATH"]) == str(shims / "uv")
    assert _version_the_gate_runs("uv", directory, environ).startswith(
        f"uv {GATE_TOOLS['uv']} "
    )


def test_the_gate_steps_leave_the_checkout_as_it_was(runner, gate_mise):
    _already_installed(GATE_TOOLS, gate_mise, runner.home)
    checked_out = _files_under(runner.workspace)

    _run_the_steps_before_the_gate(gate_mise, runner, MISE_AS_ON_THE_RUNNER)

    assert _files_under(runner.workspace) == checked_out


def test_the_gate_runs_without_mises_copy_of_the_job_token(runner, gate_mise):
    runner = dataclasses.replace(runner, job_token="the-job-token")
    _already_installed(GATE_TOOLS, gate_mise, runner.home)

    ran_with = {
        step.name: environ
        for step, environ in _steps_before_the_gate(
            gate_mise, runner, MISE_AS_ON_THE_RUNNER
        )
    }

    assert ran_with["Install mise"]["MISE_GITHUB_TOKEN"] == "the-job-token"
    assert ran_with["Install the gate's tools"]["MISE_GITHUB_TOKEN"] == (
        "the-job-token"
    )
    assert ran_with[GATE_STEP]["MISE_GITHUB_TOKEN"] == ""


def test_mise_finds_no_config_between_the_gate_directory_and_the_root(
    runner,
):
    gate_directory = runner.gate_directory

    assert not gate_directory.is_relative_to(runner.workspace)
    assert [
        above / config
        for above in gate_directory.parents
        for config in MISE_CONFIG_FILES
        if (above / config).exists()
    ] == []


def test_the_harness_refuses_an_action_it_does_not_model(runner):
    unmodelled = Step(
        {"name": "Unmodelled", "uses": "someone/action@" + "5" * 40}
    )
    steps = {unmodelled.name: unmodelled, **canonical_gate_steps()}

    with pytest.raises(AssertionError, match="someone/action"):
        _run_the_steps_before_the_gate(
            "mise", runner, MISE_AS_ON_THE_RUNNER, steps
        )
