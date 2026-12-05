"""mise's task freshness, driven for real over `stamped_build`.

`build:frontend` is skipped or rerun by mise comparing its sources with the
stamp `stamped_build` leaves. A throwaway project with one such task shows
both halves agree, on whatever mise the suite runs under.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from tasks.shared.paths import REPO_ROOT
from tests.support.tools import require

_BUILD_SCRIPT = """
import os
import time
from pathlib import Path

from tasks.shared.build_stamp import stamped_build


def build():
    with open("runs.log", "a") as runs:
        runs.write("ran\\n")
    Path("out").mkdir(exist_ok=True)
    Path("out/index.html").write_text("built")
    if os.environ.get("SAVE_SOURCE_MID_BUILD"):
        time.sleep(0.05)
        Path("src.txt").write_text("saved mid-build")
    if os.environ.get("FAIL_BUILD"):
        raise SystemExit("build failed")


stamped_build(Path("out/.build-complete"), build)
"""


class Project:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.source = root / "src.txt"
        self.stamp = root / "out" / ".build-complete"
        (root / "global.toml").touch()
        (root / "build.py").write_text(_BUILD_SCRIPT)
        (root / "mise.toml").write_text(
            "[tasks.build]\n"
            'sources = ["src.txt"]\n'
            'outputs = ["out/.build-complete"]\n'
            f"run = '\"{sys.executable}\" build.py'\n"
        )
        self.source.write_text("original")

    def build(
        self, *, force: bool = False, **switches: str
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["mise", "run", *(["--force"] if force else []), "build"],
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


def test_a_build_with_nothing_changed_is_skipped(project):
    _succeeds(project.build())
    _succeeds(project.build())

    assert project.runs == 1


def test_a_saved_source_reruns_the_build(project):
    _succeeds(project.build())
    project.source.write_text("saved")
    _succeeds(project.build())

    assert project.runs == 2


def test_an_output_without_its_stamp_reruns_the_build(project):
    _succeeds(project.build())
    project.stamp.unlink()
    _succeeds(project.build())

    assert project.runs == 2


def test_a_failed_build_reruns_though_an_earlier_one_left_a_stamp(project):
    _succeeds(project.build())
    assert project.build(force=True, FAIL_BUILD="1").returncode != 0
    _succeeds(project.build())

    assert project.runs == 3


def test_a_source_saved_during_the_build_reruns_the_next_one(project):
    _succeeds(project.build(SAVE_SOURCE_MID_BUILD="1"))
    _succeeds(project.build())

    assert project.runs == 2
