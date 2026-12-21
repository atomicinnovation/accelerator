"""Every fetch a profile shows passes the built research guard.

A profile teaches the researcher its calls by example, so a documented
invocation the guard blocks would leave the researcher unable to follow its
own profile. The fenced commands, and for a family that searches its worked
single-quoted queries, are run through the guard as a researcher's `Bash`
call.
"""

import json
import re
import subprocess
from pathlib import Path

import pytest
from pytest_mock import MockerFixture

from tasks.shared.skill_parsing import fenced_blocks
from tests.support import artefacts
from tests.support.artefacts import research_guard
from tests.support.claimed_copies import assert_claimed_copy_of

REPO_ROOT = Path(__file__).resolve().parents[3]
WORKED_QUERY = re.compile(r"`'([^`]*)'`")
SEARCHING_FAMILIES = {"openalex", "arxiv"}
FEWEST_INVOCATIONS = {"openalex": 3, "arxiv": 3, "web": 3}


def _fenced_commands(text: str) -> list[str]:
    return [
        first_line
        for language, first_line in fenced_blocks(text)
        if language != "markdown"
    ]


def _invocations(family: str) -> list[str]:
    text = (
        REPO_ROOT / f"skills/research/profiles/{family}-profile/SKILL.md"
    ).read_text(encoding="utf-8")
    if family not in SEARCHING_FAMILIES:
        return _fenced_commands(text)
    worked = [
        f"accelerator research fetch {family} search '{query}'"
        for query in WORKED_QUERY.findall(text)
    ]
    return _fenced_commands(text) + worked


@pytest.fixture(scope="module")
def guard() -> Path:
    return research_guard()


def _judged_by(
    guard: Path, command: str, cwd: Path
) -> subprocess.CompletedProcess[str]:
    payload = {
        "agent_id": "profile-invocations",
        "agent_type": "accelerator:researcher",
        "tool_name": "Bash",
        "cwd": str(cwd),
        "tool_input": {"command": command},
    }
    return subprocess.run(
        [str(guard), "guard"],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        check=False,
    )


def test_the_guard_confines_the_researcher_here(
    guard: Path, tmp_path: Path
) -> None:
    assert _judged_by(guard, "ls", tmp_path).returncode == 2


@pytest.mark.parametrize("family", sorted(FEWEST_INVOCATIONS))
def test_every_profile_invocation_passes_the_guard(
    family: str, guard: Path, tmp_path: Path
) -> None:
    invocations = _invocations(family)
    assert len(invocations) >= FEWEST_INVOCATIONS[family], (
        f"the {family} profile shows too few invocations: {invocations}"
    )
    for invocation in invocations:
        result = _judged_by(guard, invocation, tmp_path)
        assert result.returncode == 0, (
            f"the {family} profile shows a call the guard blocks: "
            f"{invocation}\n{result.stderr}"
        )


def test_without_an_override_the_guard_is_a_claimed_copy(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("ACCELERATOR_RESEARCH_BIN", raising=False)

    assert_claimed_copy_of(research_guard(), "accelerator-research")


def test_an_overridden_guard_is_used_without_claiming(
    monkeypatch: pytest.MonkeyPatch,
    mocker: MockerFixture,
    tmp_path: Path,
) -> None:
    stub = tmp_path / "accelerator-research"
    monkeypatch.setenv("ACCELERATOR_RESEARCH_BIN", str(stub))
    claims = mocker.patch.object(artefacts, "claim_task_built")

    assert research_guard() == stub
    claims.assert_not_called()
