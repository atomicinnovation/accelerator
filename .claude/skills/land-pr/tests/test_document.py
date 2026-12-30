import re
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent / "SKILL.md"


def review_deck_step():
    skill = SKILL.read_text()
    start = skill.index("**L3 Review deck**")
    following = re.compile(r"\n\d+\. \*\*L4 ").search(skill, start)
    return " ".join(skill[start : following.start()].split())


def test_the_review_deck_is_built_at_the_depth_chosen():
    assert "`/explore-pr <n> --depth <chosen depth>`" in review_deck_step()


def test_each_kind_of_change_is_given_a_named_depth():
    step = review_deck_step()

    assert "judged from its description and the lines added per file" in step
    assert "`quick` for a small, mechanical change" in step
    assert "`deep` for a large, cross-cutting or risky change" in step
    assert "`standard` otherwise" in step


def test_the_other_shape_questions_keep_their_answers():
    step = review_deck_step()

    assert "**Goal**: a merge decision" in step
    assert "**Views**: those the skill recommends" in step
    assert "a hosted page when the session can publish one" in step
    assert "otherwise a standalone file" in step


def test_the_step_report_gives_the_depth_the_deck_was_built_at():
    assert "the deck's depth when a recorded one stood" in review_deck_step()
