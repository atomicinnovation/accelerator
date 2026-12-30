import ast
import subprocess
import sys
import tarfile
from io import BytesIO
from pathlib import Path

import pytest

import tasks.mac_vm
from tasks.mac_vm.program_archive import (
    PACKAGE,
    ProgramSources,
    program_archive,
)
from tasks.mac_vm.setup_steps import STEPS

FOLDER = Path(tasks.mac_vm.__file__).parent
MODULES = sorted(
    path for path in FOLDER.rglob("*.py") if path.name != "commands.py"
)


def _absolute_imports_of(module: Path) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(module.read_text())):
        if isinstance(node, ast.Import):
            found |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            found.add((node.module or "").split(".")[0])
    return found


@pytest.mark.parametrize(
    "module", MODULES, ids=lambda path: str(path.relative_to(FOLDER))
)
def test_a_module_that_runs_on_the_mac_needs_only_the_standard_library(
    module,
):
    assert _absolute_imports_of(module) <= set(sys.stdlib_module_names)


@pytest.fixture
def unpacked(tmp_path):
    files = {
        f"{PACKAGE}/{path.relative_to(FOLDER)}": path.read_bytes()
        for path in FOLDER.rglob("*")
        if path.suffix in {".py", ".toml"}
    }
    archive = program_archive(ProgramSources("c" * 40, files))
    with tarfile.open(fileobj=BytesIO(archive), mode="r:gz") as opened:
        opened.extractall(tmp_path, filter="data")
    return tmp_path


def _launched(unpacked: Path, launcher: str, *arguments: str):
    text = (unpacked / launcher).read_text()
    moved = text.replace("/opt/ci-vm/program", str(unpacked / "program"))
    return subprocess.run(
        [sys.executable, "-I", "-c", moved, *arguments],
        capture_output=True,
        text=True,
        check=False,
        stdin=subprocess.DEVNULL,
    )


@pytest.mark.parametrize("step", ["u5", "u6"])
def test_the_vm_accounts_steps_run_from_the_archive_alone(unpacked, step):
    done = _launched(unpacked, step, "--print")

    assert done.returncode == 0, done.stderr
    assert f"/opt/ci-vm/{step} --undo" in done.stdout


def test_the_program_runs_from_the_archive_alone(unpacked):
    done = _launched(unpacked, "program/ci-vm", "nothing")

    assert done.returncode == 2
    assert "ci-vm image base" in done.stderr


def test_each_step_is_one_file_in_one_folder():
    named = {
        name.partition("_")[0]
        for path in (FOLDER / "steps").glob("[ux]*.py")
        for name in [path.stem]
    }

    assert named == {"u2", "u3", "u4", "u5", "u6", "u7", "u8", "x1", "x2", "x3"}
    assert len(STEPS) == len(named)


def test_no_step_without_a_terminal_starts_anything(unpacked):
    done = _launched(unpacked, "u5")

    assert done.returncode == 1
    assert "Shall this start" not in done.stdout


def test_the_package_names_no_person_and_no_address_of_a_home():
    for module in FOLDER.rglob("*.*"):
        if module.suffix in {".py", ".toml"}:
            text = module.read_text()
            assert "/Users/" not in text.replace("/Users/ci-vm", "").replace(
                "/Users/runner", ""
            ).replace("/Users/builder", "").replace("/Users/Shared", ""), module
