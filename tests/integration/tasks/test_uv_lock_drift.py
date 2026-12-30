import re
import shutil
import subprocess
from pathlib import Path

import pytest
from invoke import Config, Context, Exit

from tasks.lint import uv_lock
from tasks.shared.sources import repo_root

DECLARED_SEMVER = re.compile(r'"(?P<requirement>semver\s*[<>=][^"]*)"')


@pytest.fixture
def project(tmp_path, monkeypatch) -> Path:
    for name in ("pyproject.toml", "uv.lock", "README.md"):
        shutil.copy(repo_root() / name, tmp_path / name)
    monkeypatch.setattr(uv_lock, "repo_root", lambda: tmp_path)
    monkeypatch.delenv("UV_FROZEN", raising=False)
    return tmp_path


@pytest.fixture
def context() -> Context:
    return Context(Config(overrides={"run": {"in_stream": False}}))


def _exclude_an_unlocked_version_without_relocking(project: Path) -> None:
    manifest = project / "pyproject.toml"
    drifted, declarations = DECLARED_SEMVER.subn(
        r'"\g<requirement>,!=0.0.1"', manifest.read_text()
    )
    assert declarations == 1
    manifest.write_text(drifted)


def test_a_lock_that_matches_the_manifest_passes(project, context):
    uv_lock.check(context)


@pytest.mark.parametrize("frozen", [None, "1"], ids=["unset", "frozen"])
def test_a_manifest_edited_without_a_relock_fails(
    project, context, monkeypatch, capfd, frozen
):
    if frozen is not None:
        monkeypatch.setenv("UV_FROZEN", frozen)
    _exclude_an_unlocked_version_without_relocking(project)
    drifted_lock = (project / "uv.lock").read_bytes()

    with pytest.raises(Exit):
        uv_lock.check(context)

    assert "needs to be updated" in capfd.readouterr().err
    assert (project / "uv.lock").read_bytes() == drifted_lock


def test_relocking_a_drifted_project_passes(project, context):
    _exclude_an_unlocked_version_without_relocking(project)
    subprocess.run(["uv", "lock"], cwd=project, check=True)
    uv_lock.check(context)
