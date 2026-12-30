import re
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parent.parent
COORDINATOR = SKILL / "SKILL.md"
GLOSSARY = SKILL / "reference" / "glossary.md"
SCHEDULING = SKILL / "reference" / "scheduling.md"
SKILLS = SKILL.parent
PIPELINE = SKILLS / "advance-work-item" / "reference" / "steps.md"
ORCHESTRATION_SKILLS = (
    "orchestrate-work",
    "advance-work-item",
    "land-pr",
    "report-progress",
    "create-decision-journal",
)
COORDINATOR_BYTE_BUDGET = 20_000


@pytest.fixture
def item_status(script):
    return script("item_status")


def glossary_defines_status(status):
    entry = f"- `{status}` — "
    return any(
        line.strip().startswith(entry)
        for line in GLOSSARY.read_text().splitlines()
    )


def test_the_glossary_defines_every_settled_status(item_status):
    undefined = [
        status
        for status in sorted(item_status.SETTLED)
        if not glossary_defines_status(status)
    ]

    assert undefined == []


def test_the_glossary_defines_the_deferred_status(item_status):
    assert glossary_defines_status(item_status.DEFERRED)


def test_the_coordinator_skill_stays_within_its_byte_budget():
    size = COORDINATOR.stat().st_size

    assert size < COORDINATOR_BYTE_BUDGET, (
        f"{COORDINATOR} is {size} bytes: move detail to reference/"
    )


def documents_mentioning(text):
    return [
        str(document.relative_to(SKILLS))
        for name in ORCHESTRATION_SKILLS
        for document in sorted((SKILLS / name).rglob("*.md"))
        if text in document.read_text()
    ]


@pytest.mark.parametrize("retired", ["items/<id>", "created_as"])
def test_no_document_uses_a_retired_name_for_an_item(retired):
    assert documents_mentioning(retired) == []


def pipeline_steps():
    rows = (line.split("|") for line in PIPELINE.read_text().splitlines())
    return [
        cells[1].strip()
        for cells in rows
        if len(cells) > 1 and re.match(r"\s*W\d", cells[1])
    ]


def test_a_draft_is_synced_between_its_creation_and_its_refinement():
    steps = pipeline_steps()
    creation = steps.index("W1")

    assert steps[creation : creation + 3] == ["W1", "W1.1", "W2"]


def test_the_final_sync_still_follows_landing():
    steps = pipeline_steps()

    assert steps.index("W13") > steps.index("W12")


def test_the_scheduling_rules_list_the_steps_dispatch_calls_preparation(
    script,
):
    listed = re.search(
        r"preparation\s+steps\s+\(([^)]*)\)", SCHEDULING.read_text()
    )

    assert (
        set(re.findall(r"`([^`]+)`", listed.group(1)))
        == script("run_state").PREPARATION_STEPS
    )
