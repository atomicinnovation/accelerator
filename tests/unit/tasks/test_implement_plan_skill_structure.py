"""The implement-plan skill's decision log and commit contract.

A pure content scan. The log is read by people and parsed by review tooling,
so its heading, entry shape and field labels are fixed, and the skill must
keep it truthful: append-only, superseded rather than edited, its anchors
checked. Commits follow the concepts of the change and never rewrite what
was committed.
"""

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SKILL = REPO_ROOT / "skills/planning/implement-plan/SKILL.md"
LOG_HEADING = "## Decision Log"
FIELD_LABELS = (
    "Decided in",
    "Status",
    "Alternatives",
    "Why",
    "Cost",
    "Enforced at",
    "Pinned by",
    "Supersedes",
)
FENCE = re.compile(r"^ *```(\w*)\n(.*?)^ *```", re.MULTILINE | re.DOTALL)


def _skill() -> str:
    return SKILL.read_text(encoding="utf-8")


def _fenced(language: str) -> list[str]:
    return [body for tag, body in FENCE.findall(_skill()) if tag == language]


def _example_log() -> str:
    logs = [body for body in _fenced("markdown") if LOG_HEADING in body]
    assert len(logs) == 1, "one fenced example of the log"
    return logs[0]


def _section(heading: str) -> str:
    skill = _skill()
    start = skill.index(f"\n{heading}\n")
    end = skill.find("\n## ", start + 1)
    return _unwrapped(skill[start : end if end != -1 else len(skill)])


def _unwrapped(prose: str) -> str:
    return re.sub(r"\s+", " ", prose)


def test_the_log_is_the_last_section_of_the_plan_it_implements():
    log = _section("## Decision Log")
    assert LOG_HEADING in log
    assert re.search(r"last section of the plan", log)


def test_the_log_is_started_before_the_first_change_even_if_empty():
    log = _section("## Decision Log")
    assert re.search(r"before the first change", log)
    assert re.search(r"no entries", log)
    assert re.search(r"without it", log)


def test_the_example_entry_carries_every_field_label():
    example = _example_log()
    assert re.search(r"^### D1: ", example, re.MULTILINE)
    for label in FIELD_LABELS:
        assert f"- **{label}**:" in example, label


def test_the_example_shows_a_superseded_entry_and_its_successor():
    example = _example_log()
    assert "**Status**: superseded by D2" in example
    assert "**Supersedes**: D1" in example


def test_the_example_opens_with_the_sentence_that_says_it_is_not_a_phase():
    assert "Not a phase." in _example_log()


def test_entries_are_append_only_and_changed_by_superseding():
    log = _section("## Decision Log")
    assert re.search(r"append-only", log, re.IGNORECASE)
    assert re.search(r"never edit", log, re.IGNORECASE)
    assert "superseded by D" in log


def test_enforced_at_names_an_anchor_on_exactly_one_line_without_line_numbers():
    log = _section("## Decision Log")
    assert re.search(r"no other line of the file", log)
    assert re.search(r"[Nn]o line numbers", log)


def test_each_phase_ends_by_checking_every_active_anchor():
    verification = _section("## Verification Approach")
    assert "Enforced at" in verification
    assert re.search(r"exactly one line", verification)


def test_resuming_continues_the_logs_numbering():
    assert re.search(r"highest", _section("## Resuming Work"))


def test_the_log_holds_no_checkboxes():
    assert "- [ ]" not in _example_log()
    assert "- [x]" not in _example_log()
    assert re.search(r"[Nn]o checkboxes", _section("## Decision Log"))


def test_consent_to_commit_by_concept_is_asked_once_with_a_per_phase_fallback():
    committing = _section("## Committing by Concept")
    assert "AskUserQuestion" in committing
    assert re.search(r"\bonce\b", committing)
    assert re.search(r"once per phase", committing)


def test_a_concept_is_committed_only_when_green():
    committing = _section("## Committing by Concept")
    assert "green" in committing
    assert re.search(r"never on red", committing)


def test_each_commit_names_its_decisions_in_a_trailer():
    trailers = [body for body in _fenced("text") if "Decisions: D" in body]
    assert trailers
    assert re.search(r"trailer", _section("## Committing by Concept"))


def test_history_is_never_rewritten_and_fixes_are_new_commits():
    committing = _section("## Committing by Concept")
    assert re.search(r"[Nn]ever rewrite history", committing)
    for verb in ("amend", "squash", "rebase"):
        assert verb in committing, verb
    assert re.search(r"new commit", committing)


def test_commits_follow_the_commit_skills_conventions():
    committing = _section("## Committing by Concept")
    assert re.search(r"by name", committing)
    assert re.search(r"co-author", committing, re.IGNORECASE)
