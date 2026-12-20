import ast
import shutil
import subprocess
import sys
import sysconfig
import tomllib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
PACKAGE = REPO_ROOT / "tasks/ci_experiment"
FIXTURES = REPO_ROOT / "tests/unit/tasks/fixtures/ci-experiment"
EXPECTED_CLOSURE = {
    "annotations",
    "branches",
    "cache_actions",
    "gate",
    "gate_job",
    "gate_reasons",
    "guard",
    "publishing",
    "refusals",
    "workflow",
}
ALLOWED_THIRD_PARTY = {"yaml"}


def _imports_of(module: str) -> tuple[set[str], set[str]]:
    tree = ast.parse((PACKAGE / f"{module}.py").read_text())
    relative: set[str] = set()
    absolute: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            absolute |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0:
                absolute.add((node.module or "").split(".")[0])
            elif node.module:
                relative.add(node.module.split(".")[0])
            else:
                relative |= {alias.name for alias in node.names}
    return relative, absolute


def _gate_closure() -> tuple[set[str], set[str]]:
    closure: set[str] = set()
    absolute: set[str] = set()
    pending = ["gate"]
    while pending:
        module = pending.pop()
        if module in closure:
            continue
        closure.add(module)
        relative, imported = _imports_of(module)
        absolute |= imported
        pending.extend(relative)
    return closure, absolute


def test_the_gate_reaches_exactly_the_expected_modules():
    closure, _ = _gate_closure()

    assert closure == EXPECTED_CLOSURE


def test_the_gate_imports_only_the_standard_library_and_yaml():
    _, absolute = _gate_closure()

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


def test_the_copied_gate_rejects_a_guard_violating_attempt(tmp_path):
    gate_root = _copied_gate(tmp_path)
    workflows = tmp_path / "workflows"
    workflows.mkdir()
    (workflows / "main.yml").write_text((FIXTURES / "pipeline.yml").read_text())
    (workflows / "rogue.yml").write_text("on: push\njobs: {}\n")

    result = _isolated_python(
        gate_root,
        "-m",
        "ci_experiment.gate",
        "--workflows",
        str(workflows),
        environ={"GITHUB_REF_NAME": "ci-experiment/aa-check/baseline/1"},
    )

    assert result.returncode == 1, result.stderr
    assert result.stdout.startswith("::error title=")
