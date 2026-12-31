import ast
import json
import os
import re
import subprocess
import sys
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from tasks.shared.paths import REPO_ROOT
from tests.unit.tasks.mac_vm.recorded import recorded, runner_environment
from tests.unit.tasks.stub_gh import StubGh

LAUNCHER = REPO_ROOT / "tasks/mac_vm_on_github.py"
OLDEST_PYTHON_OF_THE_RUNNERS = (3, 12)


def _names_imported_by(module: Path) -> Iterator[str]:
    folder = module.parent.relative_to(REPO_ROOT)
    package = ".".join(folder.parts)
    for node in ast.walk(ast.parse(module.read_text())):
        if isinstance(node, ast.ImportFrom):
            start = package if node.level else ""
            origin = ".".join(filter(None, (start, node.module)))
            yield origin
            yield from (f"{origin}.{alias.name}" for alias in node.names)
        elif isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)


def _files_of(name: str) -> Iterator[Path]:
    """Name the module and the packages that its import runs, bar `tasks`."""
    parts = name.split(".")
    for length in range(2, len(parts) + 1):
        place = REPO_ROOT.joinpath(*parts[:length])
        yield place / "__init__.py"
        yield place.with_suffix(".py")


def _run_with(launcher: Path) -> set[Path]:
    reached: set[Path] = set()
    pending = [launcher]
    while pending:
        module = pending.pop()
        if module not in reached and module.exists():
            reached.add(module)
            pending += [
                file
                for name in _names_imported_by(module)
                if name.startswith("tasks.")
                for file in _files_of(name)
            ]
    return reached


ON_GITHUB = sorted(_run_with(LAUNCHER))


def test_every_module_that_the_choice_loads_is_checked():
    loaded = subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            "import runpy, sys\n"
            f"start = runpy.run_path({str(LAUNCHER)!r})\n"
            "start['_name_this_folder_without_its_build_tooling']()\n"
            "start['main']('nothing')\n"
            "print(*(m.__file__ for name, m in sys.modules.items()"
            " if name.startswith('tasks.')), sep='\\n')",
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()

    assert {LAUNCHER, *map(Path, loaded)} == set(ON_GITHUB)


@pytest.mark.parametrize("module", ON_GITHUB, ids=lambda path: path.name)
def test_a_module_that_runs_on_github_needs_no_new_python(module):
    ast.parse(module.read_text(), feature_version=OLDEST_PYTHON_OF_THE_RUNNERS)


def test_newer_syntax_would_be_seen():
    with pytest.raises(SyntaxError):
        ast.parse(
            "try:\n    pass\nexcept OSError, ValueError:\n    pass\n",
            feature_version=OLDEST_PYTHON_OF_THE_RUNNERS,
        )


@pytest.fixture
def gh(tmp_path) -> StubGh:
    stub = StubGh.on_path_in(tmp_path / "bin")
    stub.answer("api --paginate", stdout='[{"workflow_runs": [], "jobs": []}]')
    return stub


def _launched(gh: StubGh, folder: Path, task: str, **environment: str):
    event = folder / "event.json"
    event.write_text(json.dumps(recorded("event")))
    done = subprocess.run(
        [sys.executable, "-I", "-S", LAUNCHER, task],
        env={
            **runner_environment(),
            "PATH": f"{gh.directory}{os.pathsep}{os.environ['PATH']}",
            "GITHUB_EVENT_PATH": str(event),
            "GITHUB_OUTPUT": str(folder / "output"),
            **environment,
        },
        cwd=folder,
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    return (folder / "output").read_text()


def test_the_choice_needs_no_installed_package(gh, tmp_path):
    until = datetime.now(UTC) + timedelta(hours=1)

    assert (
        _launched(
            gh,
            tmp_path,
            "choose",
            ACCELERATOR_MAC_VM_UNTIL=re.sub(r"\..*", "Z", until.isoformat()),
        )
        == "unit=mac\n"
    )


def test_the_watch_needs_no_installed_package(gh, tmp_path):
    assert _launched(gh, tmp_path, "watch") == "verdict=none\n"
