from pathlib import Path

ROOT_GUIDANCE = Path(__file__).resolve().parents[3] / "CLAUDE.md"
SECTION_HEADING = "## Conventions and gotchas"
CONTRIBUTOR_RULE = (
    "a skill script must never pass its arguments to a shell, to `eval`, or"
    " to a subprocess built from a string, and must never load or run code"
    " or a program from a path named by its arguments; an argument-named"
    " page may be opened only in headless Chrome with its default sandbox"
    " and file-origin isolation, and values the page returns never form a"
    " file path, except as a made-safe plain file name inside the script's"
    " own output folder. It must never write under `.claude/` to a path"
    " taken from its arguments, or into any skill's `scripts/`, `bin/` or"
    " `tools/` folder"
)
HAND_RUN_COMMAND = "`uv run --frozen pytest -rs .claude/hooks/tests`"


def conventions_and_gotchas() -> str:
    guidance = ROOT_GUIDANCE.read_text()
    section = guidance.split(SECTION_HEADING, 1)[1]
    return " ".join(section.split("\n## ", 1)[0].split())


def test_the_root_guidance_states_the_skill_script_rule():
    assert CONTRIBUTOR_RULE in conventions_and_gotchas()


def test_the_root_guidance_names_the_command_that_runs_the_gate_tests():
    assert HAND_RUN_COMMAND in conventions_and_gotchas()
