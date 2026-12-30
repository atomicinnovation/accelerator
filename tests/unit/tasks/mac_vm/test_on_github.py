import ast
import json
import os
import re
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

import tasks.mac_vm
from tests.unit.tasks.mac_vm.recorded import recorded, runner_environment
from tests.unit.tasks.stub_gh import StubGh

PACKAGE = Path(tasks.mac_vm.__file__).parent
LAUNCHER = PACKAGE.parent / "mac_vm_on_github.py"
OLDEST_PYTHON_OF_THE_RUNNERS = (3, 12)


def _modules_reached_from(*names: str) -> set[Path]:
    reached: set[Path] = set()
    pending = [PACKAGE / f"{name}.py" for name in names]
    while pending:
        module = pending.pop()
        if module in reached:
            continue
        reached.add(module)
        for node in ast.walk(ast.parse(module.read_text())):
            if isinstance(node, ast.ImportFrom) and node.level == 1:
                named = (
                    [node.module]
                    if node.module
                    else [alias.name for alias in node.names]
                )
                pending += [PACKAGE / f"{name}.py" for name in named]
    return reached


ON_GITHUB = sorted({LAUNCHER, *_modules_reached_from("choosing", "watching")})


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
