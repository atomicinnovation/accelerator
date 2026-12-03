import tomllib
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]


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
