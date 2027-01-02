import ast
import subprocess
import sys
import tarfile
from io import BytesIO
from pathlib import Path

import pytest

import tasks.mac_vm
from tasks.mac_vm.program_archive import (
    LABEL_MODULE,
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
    repository = FOLDER.parents[1]
    files[LABEL_MODULE] = (repository / LABEL_MODULE).read_bytes()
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


@pytest.mark.parametrize("step", ["make-base-image", "make-job-image"])
def test_the_vm_accounts_steps_run_from_the_archive_alone(unpacked, step):
    done = _launched(unpacked, step, "--print")

    assert done.returncode == 0, done.stderr
    assert f"/opt/ci-vm/{step} --undo" in done.stdout


def test_the_program_runs_from_the_archive_alone(unpacked):
    done = _launched(unpacked, "program/ci-vm", "nothing")

    assert done.returncode == 2
    assert "ci-vm image base" in done.stderr


def test_the_registrar_runs_from_the_archive_alone(unpacked):
    done = _launched(unpacked, "program/registrar", "start", "--hours", "13")

    assert done.returncode == 1
    assert "1 to 12 whole hours" in done.stderr


def test_the_registrar_serves_nobody_without_a_terminal(unpacked):
    text = (unpacked / "program/registrar").read_text()
    with_an_account = text.replace(
        "from mac_vm.serving",
        "import os, pwd\n"
        "pwd.getpwnam = lambda name: pwd.getpwuid(os.getuid())\n"
        "from mac_vm.serving",
    )
    (unpacked / "program/registrar").write_text(with_an_account)

    done = _launched(unpacked, "program/registrar", "start", "--hours", "1")

    assert done.returncode == 1
    assert "only a person at a terminal" in done.stderr


def test_each_step_is_one_file_in_one_folder():
    files = {
        path.stem
        for path in (FOLDER / "steps").glob("*.py")
        if "\nSTEP = Step(" in path.read_text()
    }

    assert {step.key.replace("-", "_") for step in STEPS} == files


def test_each_step_is_started_by_its_own_name():
    for step in STEPS:
        beginning = {
            "ci-vm": "/opt/ci-vm/",
            "the maintainer's account": "mise run mac-vm:",
        }[step.account]
        assert step.command == f"{beginning}{step.key}"


def test_no_step_without_a_terminal_starts_anything(unpacked):
    done = _launched(unpacked, "make-base-image")

    assert done.returncode == 1
    assert "Shall this start" not in done.stdout


def test_the_package_names_no_person_and_no_address_of_a_home():
    for module in FOLDER.rglob("*.*"):
        if module.suffix in {".py", ".toml"}:
            text = module.read_text()
            assert "/Users/" not in text.replace("/Users/ci-vm", "").replace(
                "/Users/runner", ""
            ).replace("/Users/builder", "").replace("/Users/Shared", ""), module
