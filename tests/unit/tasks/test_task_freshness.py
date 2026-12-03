import tomllib
from pathlib import Path, PurePosixPath

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
FRONTEND = "cli/visualiser/frontend"


def _load_mise() -> dict:
    return tomllib.loads((REPO_ROOT / "mise.toml").read_text())


@pytest.fixture
def mise() -> dict:
    return _load_mise()


def _declared_sources() -> list[tuple[str, str]]:
    return [
        (name, pattern)
        for name, task in _load_mise()["tasks"].items()
        for pattern in task.get("sources", [])
    ]


@pytest.mark.parametrize(("task", "pattern"), _declared_sources())
def test_every_task_source_pattern_matches_a_file(task, pattern) -> None:
    assert any(match.is_file() for match in REPO_ROOT.glob(pattern)), (
        f"{task} lists the source {pattern!r}, which matches no file — an "
        f"edit to the real input would leave the task's cache stale"
    )


def _task(mise: dict, name: str) -> dict:
    return mise["tasks"][name]


def _sources(mise: dict, name: str) -> list[str]:
    return _task(mise, name).get("sources", [])


def _is_source(path: str, sources: list[str]) -> bool:
    return any(PurePosixPath(path).full_match(pattern) for pattern in sources)


@pytest.mark.parametrize(
    "input_file", [f"{FRONTEND}/package.json", f"{FRONTEND}/package-lock.json"]
)
def test_the_frontend_install_reruns_when_its_inputs_change(mise, input_file):
    assert _is_source(input_file, _sources(mise, "deps:install:node"))


def test_the_frontend_install_never_counts_its_own_install_as_a_change(mise):
    assert not _is_source(
        f"{FRONTEND}/node_modules/.package-lock.json",
        _sources(mise, "deps:install:node"),
    )


def test_the_frontend_install_is_judged_by_npms_own_lockfile_copy(mise):
    assert _task(mise, "deps:install:node").get("outputs") == [
        f"{FRONTEND}/node_modules/.package-lock.json"
    ], (
        "only npm writes node_modules/.package-lock.json, and npm ci "
        "deletes it first, so a failed or deleted install counts as stale; "
        "a glob over node_modules would see tsc and Vite caches as outputs"
    )
