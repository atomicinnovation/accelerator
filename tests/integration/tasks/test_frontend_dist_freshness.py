"""mise's task freshness, driven for real over a frontend dist's publish.

`build:frontend` publishes through `FrontendDist`, whose stamp arrives in
`dist/` with the build it marks. A throwaway project with one such task
shows that mise skips and reruns it as it should, including after a publish
that failed.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from tasks.shared.paths import REPO_ROOT
from tests.support.tools import require

_PUBLISH_SCRIPT = """
import ctypes
import errno
import os
import time
from pathlib import Path

from tasks.shared.directory_exchange import DirectoryExchange
from tasks.shared.frontend_dist import FrontendDist
from tests.support.fake_frontend_build import FakeBuildError, FakeViteBuild


def refuse_with_eacces(first, second):
    ctypes.set_errno(errno.EACCES)
    return -1


def during_the_build(_out):
    if os.environ.get("SAVE_SOURCE_MID_BUILD"):
        time.sleep(0.05)
        Path("src/App.tsx").write_text("saved mid-build")
    if os.environ.get("FAIL_BUILD"):
        raise FakeBuildError("vite failed")


def build_into(out):
    with open("runs.log", "a") as runs:
        runs.write("ran\\n")
    FakeViteBuild(Path("src"), on_partial_write=during_the_build)(out)


exchange = (
    DirectoryExchange("renameat2", refuse_with_eacces)
    if os.environ.get("FAIL_EXCHANGE")
    else None
)
FrontendDist(
    live=Path("dist"),
    exchange_lock=Path(".exchange.lock"),
    publish_lock=Path(".publish.lock"),
).publish(build_into, exchange=exchange)
"""


class Project:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.sources = root / "src"
        (root / "global.toml").touch()
        (root / "publish.py").write_text(_PUBLISH_SCRIPT)
        (root / "mise.toml").write_text(
            "[tasks.build]\n"
            'sources = ["src/**/*"]\n'
            'outputs = ["dist/.build-complete"]\n'
            f"run = '\"{sys.executable}\" publish.py'\n"
        )
        self.sources.mkdir()
        self.change_sources("original")

    def change_sources(self, change: str) -> None:
        (self.sources / "App.tsx").write_text(change)

    def build(self, **switches: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["mise", "run", "build"],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=False,
            env={
                **_inherited_environment(),
                "MISE_TRUSTED_CONFIG_PATHS": str(self.root),
                "MISE_GLOBAL_CONFIG_FILE": str(self.root / "global.toml"),
                "PYTHONPATH": str(REPO_ROOT),
                **switches,
            },
        )

    @property
    def runs(self) -> int:
        log = self.root / "runs.log"
        return len(log.read_text().splitlines()) if log.exists() else 0


def _inherited_environment() -> dict[str, str]:
    return {
        name: value
        for name, value in os.environ.items()
        if not name.startswith("MISE_")
    }


@pytest.fixture
def project(tmp_path) -> Project:
    require("mise")
    return Project(tmp_path)


def _succeeds(result: subprocess.CompletedProcess[str]) -> None:
    assert result.returncode == 0, result.stdout + result.stderr


def _fails(result: subprocess.CompletedProcess[str]) -> None:
    assert result.returncode != 0, result.stdout + result.stderr


def test_a_publish_with_nothing_changed_is_skipped(project):
    _succeeds(project.build())
    _succeeds(project.build())

    assert project.runs == 1


def test_a_source_saved_during_the_build_reruns_the_next_one(project):
    _succeeds(project.build(SAVE_SOURCE_MID_BUILD="1"))
    _succeeds(project.build())

    assert project.runs == 2


def test_a_change_whose_exchange_failed_is_built_again(project):
    _succeeds(project.build())
    project.change_sources("changed")
    _fails(project.build(FAIL_EXCHANGE="1"))
    _succeeds(project.build())

    assert project.runs == 3


def test_a_change_whose_build_failed_is_built_again(project):
    _succeeds(project.build())
    project.change_sources("changed")
    _fails(project.build(FAIL_BUILD="1"))
    _succeeds(project.build())

    assert project.runs == 3
