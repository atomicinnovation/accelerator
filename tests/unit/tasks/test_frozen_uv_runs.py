import re
from pathlib import Path

import pytest

from tasks.shared.sources import repo_root

FROZEN_ELSEWHERE_IN_THE_COMMAND = r"(?![^\n\"'`]*\s--frozen\b)"
FROZEN_ELSEWHERE_IN_THE_LIST = r"(?![^\]]*[\"']--frozen[\"'])"
UNFROZEN_UV_COMMAND = re.compile(
    r"\buv run\b(?!\s+--frozen\b)"
    rf"|\buv sync\b{FROZEN_ELSEWHERE_IN_THE_COMMAND}"
    r"|[\"']uv[\"'],\s*[\"']run[\"'](?!,\s*[\"']--frozen[\"'])"
    rf"|[\"']uv[\"'],\s*[\"']sync[\"']{FROZEN_ELSEWHERE_IN_THE_LIST}"
)


def _unfrozen_uv_commands(text: str) -> list[int]:
    return [
        text.count("\n", 0, command.start()) + 1
        for command in UNFROZEN_UV_COMMAND.finditer(text)
    ]


def _files_that_give_uv_commands(root: Path) -> list[Path]:
    return sorted(
        {
            root / "CLAUDE.md",
            root / "mise.toml",
            *(root / ".claude").rglob("*.md"),
            *(root / ".github/workflows").glob("*.yml"),
            *(root / "tasks").rglob("*.py"),
            *(root / "tests").rglob("*.py"),
        }
        - {Path(__file__).resolve()}
    )


@pytest.mark.parametrize(
    "text",
    [
        'context.run("uv run pytest")',
        'context.run("uv run pytest --frozen")',
        'context.run("uv sync --all-groups")',
        'context.run("uv sync"); context.run("uv run --frozen x")',
        'subprocess.run(["uv", "run", "pytest"])',
        'subprocess.run([\n    "uv",\n    "run",\n    "pytest",\n])',
        'subprocess.run(["uv", "sync", "--all-groups"])',
        'postinstall = "uv sync --only-group build"',
    ],
)
def test_a_uv_command_that_may_relock_is_found(text):
    assert len(_unfrozen_uv_commands(text)) == 1


@pytest.mark.parametrize(
    "text",
    [
        'context.run("uv run --frozen pytest")',
        'context.run("uv sync --all-groups --frozen")',
        'context.run("uv sync --frozen --all-groups")',
        'subprocess.run(["uv", "run", "--frozen", "pytest"])',
        'subprocess.run(["uv", "sync", "--all-groups", "--frozen"])',
        'context.run("uv lock --check")',
    ],
)
def test_a_frozen_uv_command_is_accepted(text):
    assert _unfrozen_uv_commands(text) == []


def test_the_line_of_a_command_is_reported():
    assert _unfrozen_uv_commands('first\n["uv",\n"run", "pytest"]') == [2]


def test_nothing_runs_uv_without_freezing_the_lock():
    root = repo_root()
    unfrozen = [
        f"{path.relative_to(root)}:{line}"
        for path in _files_that_give_uv_commands(root)
        for line in _unfrozen_uv_commands(path.read_text())
    ]
    assert unfrozen == [], (
        "these commands re-lock a drifted tree; add `--frozen`: "
        + ", ".join(unfrozen)
    )
