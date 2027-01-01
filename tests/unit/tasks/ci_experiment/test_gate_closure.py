import ast
import os
import shutil
import subprocess
import sys
import sysconfig
import tomllib
from datetime import UTC, datetime
from pathlib import Path

from tasks.ci_experiment.harness import gate_closure, running_harness
from tests.unit.tasks.ci_experiment.actions_api import (
    REPOSITORY,
    FakeActionsApi,
    fake_gh_on_path,
    run_record,
)

REPO_ROOT = Path(__file__).resolve().parents[4]
PACKAGE = REPO_ROOT / "tasks/ci_experiment"
FIXTURES = REPO_ROOT / "tests/unit/tasks/fixtures/ci-experiment"
EXPECTED_CLOSURE = {
    "actions_state",
    "annotations",
    "branches",
    "budget",
    "cache_actions",
    "gate",
    "gate_job",
    "gate_reasons",
    "gh",
    "guard",
    "job_token",
    "mac_vm_label",
    "publishing",
    "refusals",
    "run_plan",
    "wall_clock",
    "workflow",
    "yaml_documents",
}
ALLOWED_THIRD_PARTY = {"yaml"}


def _absolute_imports_of(module: str) -> set[str]:
    tree = ast.parse((PACKAGE / f"{module}.py").read_text())
    absolute: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            absolute |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            absolute.add((node.module or "").split(".")[0])
    return absolute


def test_the_gate_reaches_exactly_the_expected_modules():
    assert gate_closure(running_harness()) == EXPECTED_CLOSURE


def test_the_gate_imports_only_the_standard_library_and_yaml():
    absolute = set().union(
        *map(_absolute_imports_of, gate_closure(running_harness()))
    )

    assert absolute - set(sys.stdlib_module_names) <= ALLOWED_THIRD_PARTY


def test_the_gates_only_third_party_import_is_in_the_build_group():
    project = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text())
    build = project["dependency-groups"]["build"]

    assert any(requirement.startswith("pyyaml") for requirement in build)


def _copied_gate(tmp_path: Path) -> Path:
    gate_root = tmp_path / "gate"
    gate_root.mkdir()
    shutil.copytree(
        PACKAGE,
        gate_root / "ci_experiment",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    return gate_root


def _isolated_python(
    gate_root: Path, *arguments: str, environ: dict[str, str] | None = None
):
    return subprocess.run(
        [sys.executable, "-E", "-s", *arguments],
        cwd=gate_root,
        env=environ,
        capture_output=True,
        text=True,
        check=False,
    )


def test_the_gate_runs_from_a_copy_of_its_package_alone(tmp_path):
    gate_root = _copied_gate(tmp_path)

    result = _isolated_python(gate_root, "-m", "ci_experiment.gate", "--help")

    assert result.returncode == 0, result.stderr
    assert "--workflows" in result.stdout


def test_the_copied_gate_sees_the_standard_library_and_no_user_site(
    tmp_path,
):
    gate_root = _copied_gate(tmp_path)

    result = _isolated_python(
        gate_root,
        "-c",
        "import site, types; print(types.__file__); "
        "print(site.ENABLE_USER_SITE)",
    )

    types_file, user_site = result.stdout.splitlines()
    assert Path(types_file).parent == Path(sysconfig.get_paths()["stdlib"])
    assert user_site == "False"


def _attempt_workflows(directory: Path, *experiments: tuple[str, str]):
    directory.mkdir()
    (directory / "main.yml").write_text((FIXTURES / "pipeline.yml").read_text())
    for name, text in experiments:
        (directory / name).write_text(text)
    return directory


def _copied_gate_on(
    tmp_path: Path, workflows: Path, api: FakeActionsApi
) -> subprocess.CompletedProcess[str]:
    gate_root = _copied_gate(tmp_path)
    fake_gh = fake_gh_on_path(tmp_path / "fake-gh", api)
    return _isolated_python(
        gate_root,
        "-m",
        "ci_experiment.gate",
        "--workflows",
        str(workflows),
        environ={
            "PATH": f"{fake_gh}{os.pathsep}{os.environ['PATH']}",
            "GITHUB_REF_NAME": "ci-experiment/aa-check/baseline/1",
            "GITHUB_REPOSITORY": REPOSITORY,
            "GITHUB_RUN_ID": "4242",
            "GH_TOKEN": "not-a-token",
        },
    )


def _real_runs_in_progress(count: int) -> FakeActionsApi:
    now = datetime.now(UTC)
    return FakeActionsApi(
        [run_record(number, "in_progress", now) for number in range(count)]
    )


def test_the_copied_gate_rejects_a_guard_violating_attempt(tmp_path):
    workflows = _attempt_workflows(
        tmp_path / "workflows", ("rogue.yml", "on: push\njobs: {}\n")
    )

    result = _copied_gate_on(tmp_path, workflows, _real_runs_in_progress(0))

    assert result.returncode == 1, result.stderr
    assert result.stdout.startswith("::error title=")


def _compliant_workflows(tmp_path: Path) -> Path:
    return _attempt_workflows(
        tmp_path / "workflows",
        ("ci-experiment.yml", (FIXTURES / "compliant.yml").read_text()),
    )


def test_the_copied_gate_admits_a_compliant_attempt_in_a_quiet_state(
    tmp_path,
):
    workflows = _compliant_workflows(tmp_path)

    result = _copied_gate_on(tmp_path, workflows, _real_runs_in_progress(0))

    assert result.returncode == 0, result.stdout + result.stderr


def test_the_copied_gate_rejects_a_breaching_state_naming_the_limit(
    tmp_path,
):
    workflows = _compliant_workflows(tmp_path)

    result = _copied_gate_on(tmp_path, workflows, _real_runs_in_progress(3))

    assert result.returncode == 1, result.stderr
    assert result.stdout.startswith("::error title=BUSY_PIPELINE::")


def test_the_speed_class_top_up_is_outside_the_gate():
    assert not {"speed_class_counts", "repetition_records", "top_up"} & (
        gate_closure(running_harness())
    )


def test_the_measured_lanes_are_outside_the_gate():
    assert "measured_lanes" not in gate_closure(running_harness())


def test_the_judgement_of_failed_repetitions_is_outside_the_gate():
    assert not {"failed_repetitions", "failed_repetition_records"} & (
        gate_closure(running_harness())
    )


def test_the_closure_follows_a_module_whose_imports_change():
    harness = {"gate.py": "from . import guard", "guard.py": "", "gh.py": ""}
    assert gate_closure(harness) == {"gate", "guard"}

    harness["guard.py"] = "from .gh import gh_failure"

    assert gate_closure(harness) == {"gate", "guard", "gh"}


def test_an_unchanged_module_is_parsed_once(monkeypatch):
    parsed = []
    real_parse = ast.parse
    monkeypatch.setattr(
        ast, "parse", lambda source: parsed.append(source) or real_parse(source)
    )
    harness = {"gate.py": "from . import guard  # once", "guard.py": "# once"}

    first = gate_closure(harness)

    assert gate_closure(harness) == first == {"gate", "guard"}
    assert sorted(parsed) == sorted(harness.values())
