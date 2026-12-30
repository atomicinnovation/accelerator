import re
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parent.parent
COORDINATOR = SKILL / "SKILL.md"
GLOSSARY = SKILL / "reference" / "glossary.md"
SCHEDULING = SKILL / "reference" / "scheduling.md"
BRIEFS = SKILL / "reference" / "briefs.md"
RECOVERY = SKILL / "reference" / "recovery-and-hand-over.md"
HAND_OVER_TEMPLATE = SKILL / "templates" / "hand-over.md"
INVOLVEMENT_LEVELS = SKILL / "reference" / "involvement-levels.md"
SET_UP_INTERVIEW = SKILL / "reference" / "set-up-interview.md"
SKILLS = SKILL.parent
STEP_SKILL = SKILLS / "advance-work-item" / "SKILL.md"
LANDING_SKILL = SKILLS / "land-pr" / "SKILL.md"
QUESTIONS_TEMPLATE = SKILLS / "advance-work-item" / "templates" / "questions.md"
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


def on_one_line(text):
    return " ".join(text.split()).lower()


def documents_mentioning(text):
    return [
        str(document.relative_to(SKILLS))
        for name in ORCHESTRATION_SKILLS
        for document in sorted((SKILLS / name).rglob("*.md"))
        if text in on_one_line(document.read_text())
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


def passage(document, start, end):
    _, found, rest = document.read_text().partition(start)
    assert found, f"{document} has no passage starting {start!r}"
    return on_one_line(start + re.split(end, rest, maxsplit=1)[0])


NEXT_HEADING = r"\n#+ "
NEXT_PIPELINE_STEP = r"\n\*\*W"
NEXT_GLOSSARY_ENTRY = r"\n- \*\*|\n#+ "


def test_only_a_definition_or_a_record_of_a_decision_lists_trade_offs():
    assert set(documents_mentioning("trade-off")) == {
        "orchestrate-work/reference/glossary.md",
        "orchestrate-work/reference/briefs.md",
        "advance-work-item/templates/questions.md",
        "create-decision-journal/SKILL.md",
        "create-decision-journal/templates/decision-journal.md",
    }


PROTOCOL_STATEMENTS = [
    (GLOSSARY, "## Decision protocol", r"\n\*\*Example of a target summary"),
    (BRIEFS, "Putting a decision to the user:", r"\n```"),
    (QUESTIONS_TEMPLATE, "## Q{n}.1", r"\n## "),
]


@pytest.mark.parametrize(
    ("document", "start", "end"),
    PROTOCOL_STATEMENTS,
    ids=[document.name for document, _, _ in PROTOCOL_STATEMENTS],
)
@pytest.mark.parametrize(
    "label",
    [
        r"(\d\. |### )\W*target summary",
        r"(\d\. |### )\W*context",
        r"(\d\. |### )\W*problem",
        r"(\d\. |### )\W*options",
        r"(\d\. |### )\W*recommendation",
        r"- \W*what it is for",
        r"- \W*where it sits in the run",
        r"- \W*what led here",
        r"- \W*what the decision touches",
    ],
)
def test_every_statement_of_the_decision_protocol_defines_each_part(
    document, start, end, label
):
    assert re.search(label, passage(document, start, end))


@pytest.mark.parametrize(
    ("document", "start"),
    [
        (COORDINATOR, "**How to ask for any decision**"),
        (SET_UP_INTERVIEW, "# The set-up interview"),
        (INVOLVEMENT_LEVELS, "## Level 4: the user takes part"),
        (STEP_SKILL, "**Live mode.**"),
        (STEP_SKILL, "### 5. The questions file"),
        (LANDING_SKILL, "## Decisions"),
    ],
)
def test_a_passage_on_asking_the_user_refers_to_the_decision_protocol(
    document, start
):
    assert "decision protocol" in passage(document, start, NEXT_HEADING)


def test_an_agreed_item_is_recorded_as_added():
    assert '"added": true' in passage(
        SCHEDULING, "## Adding an item", NEXT_HEADING
    )


def test_the_deferral_names_the_command_that_records_it():
    assert "items/<key>/status deferred" in passage(
        SCHEDULING, "## Deferring an item", NEXT_HEADING
    )


def test_a_deferral_writes_in_the_order_that_survives_an_interruption():
    deferral = passage(SCHEDULING, "## Deferring an item", NEXT_HEADING)

    positions = [
        deferral.index(write)
        for write in (
            "items/<key>/on_hold <reason>",
            "land the item's file",
            "items/<key>/status deferred",
            "unset the deferred item's `on_hold`",
        )
    ]

    assert positions == sorted(positions)


def test_no_pull_request_is_raised_for_an_item_with_a_draft_id():
    raising = passage(LANDING_SKILL, "1. **L1 Raise.**", r"\n2\. ")

    assert "if the id starts `draft-`, raise no pull request" in raising
    assert "/sync-work-items --target <draft id>" in raising


def test_the_draft_sync_names_the_one_draft_it_syncs():
    assert "/sync-work-items --target <draft id>" in passage(
        PIPELINE, "**W1.1 Sync draft.**", NEXT_PIPELINE_STEP
    )


def test_a_deferred_items_file_is_landed_under_a_field_of_its_own():
    brief = passage(BRIEFS, "## Landing a deferred item's file", NEXT_HEADING)

    assert "items/<key>/deferral_pr" in brief
    assert "items/<key>/pr" not in brief


def test_a_resumed_deferral_looks_for_the_pull_request_it_already_has():
    assert "`deferral_pr`" in passage(RECOVERY, "- **`on_hold`**", r"\n- \*\*")


def test_the_long_wait_names_the_command_that_blocks_the_follow_up():
    assert "items/<key>/status blocked" in passage(
        SCHEDULING, "## Long external waits", NEXT_HEADING
    )


def test_the_coordinator_knows_the_line_for_an_item_on_hold():
    assert "`held <key> <reason>`" in passage(
        COORDINATOR, "## 3. The tick loop", NEXT_HEADING
    )


def test_a_hand_over_passes_on_the_items_the_run_added():
    assert "must finish every added item" in passage(
        HAND_OVER_TEMPLATE, "## Items added during the run", NEXT_HEADING
    )


def test_the_questions_file_entry_leaves_the_protocol_to_its_definition():
    entry = passage(GLOSSARY, "- **Questions file**", NEXT_GLOSSARY_ENTRY)

    assert "decision protocol" in entry
    assert "trade-off" not in entry


@pytest.mark.parametrize(
    ("document", "start"),
    [
        (COORDINATOR, "## 7. Rules for the whole run"),
        (BRIEFS, "Every brief ends with:"),
        (STEP_SKILL, "## Rules"),
    ],
    ids=["coordinator", "briefs", "step"],
)
def test_no_agent_in_a_run_may_edit_a_work_item_by_hand(document, start):
    rules = passage(document, start, NEXT_HEADING)

    assert "only through the accelerator work-item skills" in rules
    assert "never edit a work item's file by hand" in rules


def test_the_final_sync_names_the_one_item_it_syncs():
    assert "/sync-work-items --target <work_item>" in passage(
        PIPELINE, "**W13 Sync.**", NEXT_PIPELINE_STEP
    )


def test_the_clean_up_names_the_command_that_closes_the_item_in_the_run():
    assert "items/<key>/status done" in passage(
        PIPELINE, "**W14 Clean up.**", NEXT_PIPELINE_STEP
    )


def test_a_repair_withdraws_the_approval_before_it_changes_anything():
    repair = passage(LANDING_SKILL, "## Stage: repair", NEXT_HEADING)

    assert repair.index("unset `items/{item}/approved`") < repair.index(
        "push the branch"
    )


def test_an_update_withdraws_the_approval_before_it_pushes_a_resolution():
    update = passage(LANDING_SKILL, "## Stage: update", NEXT_HEADING)

    assert update.index("unset `items/{item}/approved`") < update.index(
        "push the branch"
    )


@pytest.mark.parametrize(
    ("document", "start"),
    [
        (STEP_SKILL, "### 5. The questions file"),
        (LANDING_SKILL, "## Decisions"),
    ],
    ids=["step", "landing"],
)
def test_a_question_passed_back_is_recorded_on_the_item(document, start):
    rule = passage(document, start, NEXT_HEADING)

    assert "items/{item}/needs_user" in rule
    assert "items/{item}/questions" in rule
    assert "`needs-user`" in rule


@pytest.mark.parametrize("stage", ["update", "repair"])
def test_the_coordinator_records_a_landing_stage_as_the_next_step(stage):
    assert f"set `next` to `{stage}`" in passage(
        COORDINATOR, "## 5. Landing", NEXT_HEADING
    )


def test_the_coordinator_knows_the_line_for_a_missing_approval():
    assert "`approval <key>`" in passage(
        COORDINATOR, "## 3. The tick loop", NEXT_HEADING
    )
