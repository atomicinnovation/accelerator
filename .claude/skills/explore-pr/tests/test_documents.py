import json
import re
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
DOCUMENTS = [SKILL / "SKILL.md", *sorted((SKILL / "reference").glob("*.md"))]
BUNDLED = re.compile(
    r"(?<![\w/.-])((?:scripts|assets|reference|examples)/[\w./-]*\w)"
)
PRINCIPLES = ("## Design before lines", "## Pictures first")


def test_every_bundled_file_a_document_names_exists():
    named = {
        (document.name, path)
        for document in DOCUMENTS
        for path in BUNDLED.findall(document.read_text())
    }

    missing = sorted(
        f"{document}: {path}"
        for document, path in named
        if not (SKILL / path).exists()
    )
    assert named
    assert missing == []


def test_each_principle_is_set_out_in_the_content_model_alone():
    setting_out = {
        heading: [
            document.name
            for document in DOCUMENTS
            if heading in document.read_text().splitlines()
        ]
        for heading in PRINCIPLES
    }

    assert set(setting_out) == set(PRINCIPLES)
    assert all(found == ["content-model.md"] for found in setting_out.values())


def test_the_skill_stays_short_enough_to_load_whole():
    assert len((SKILL / "SKILL.md").read_text().splitlines()) <= 363


def step(number):
    skill = (SKILL / "SKILL.md").read_text()
    start = skill.index(f"\n### {number}. ")
    following = re.compile(r"\n##+ ").search(skill, start + 1)
    return skill[start : following.start() if following else len(skill)]


def test_the_shape_step_offers_three_depths_and_what_each_costs():
    rows = [line.strip() for line in step(3).splitlines()]
    table = [row for row in rows if row.startswith("| **")]

    assert [row.split("|")[1].strip() for row in table] == [
        "**Quick**",
        "**Standard**",
        "**Deep**",
    ]
    assert "subagent" in step(3)


def test_the_steps_that_cost_most_follow_the_agreed_depth():
    for number in (4, 5, 6, 7):
        assert "depth" in step(number).lower(), number


def test_the_context_step_names_the_decision_log():
    assert "Decision Log" in step(2)


def test_the_extract_step_reads_the_decision_log():
    assert "scripts/decision_log.py" in step(4)


def test_the_evals_are_well_formed_and_cover_choosing_a_depth():
    evals = json.loads((SKILL / "evals/evals.json").read_text())["evals"]

    ids = [each["id"] for each in evals]
    assert len(ids) == len(set(ids))
    assert all(each["prompt"] and each["assertions"] for each in evals)
    assert any("depth" in each["expected_output"].lower() for each in evals)


GUIDE = "draw-diagram/reference/choosing.md"
KIND_DRAWN = re.compile(r"= \{ kind: '([a-z0-9-]+)'")


def kinds_the_kit_draws():
    notations = sorted(SKILL.parent.glob("draw-*/notation.js"))
    return [KIND_DRAWN.search(each.read_text()).group(1) for each in notations]


def document(name):
    return (SKILL / name).read_text()


def test_the_contract_lists_every_kind_the_kit_draws():
    contract = document("reference/content-model.md")
    kind_line = next(
        line for line in contract.splitlines() if line.startswith('  "kind": ')
    )
    listed = kind_line.split('"')[3].split("|")

    assert kinds_the_kit_draws()
    assert [kind for kind in kinds_the_kit_draws() if kind not in listed] == []
    for kind in kinds_the_kit_draws():
        assert f"| `{kind}` |" in contract, kind


def test_whoever_chooses_a_figure_is_sent_to_the_guide():
    for name in (
        "SKILL.md",
        "reference/content-model.md",
        "reference/reading-pass-brief.md",
        "reference/design-pass-brief.md",
    ):
        assert GUIDE in document(name), name
    assert (SKILL.parent / GUIDE).exists()


def test_the_briefs_keep_no_guide_of_their_own():
    for name in ("reference/reading-pass-brief.md", "SKILL.md"):
        assert "| `class-diagram` |" not in document(name), name


def test_no_document_still_describes_the_figures_as_they_were():
    for each in DOCUMENTS:
        text = each.read_text()
        assert "seven kinds" not in text, each.name
        assert "In pictures" not in text, each.name
    assert "layered `flow`" not in document("reference/design-pass-brief.md")


def test_the_evals_cover_choosing_a_figure_from_the_change():
    evals = json.loads(document("evals/evals.json"))["evals"]
    expected = " ".join(
        assertion["text"] for each in evals for assertion in each["assertions"]
    )

    assert "data flow diagram" in expected
    assert "entity-relationship diagram" in expected
    assert "flow, sequence, tree, matrix" not in expected


def test_the_hosted_deck_keeps_activity_to_its_owner():
    assert (
        '{"path": "activity", "read": "owner", "write": "owner"}'
        in " ".join(step(10).split())
    )


DECLARATION = re.compile(r'`(\{"db": .*?\})`')
OWNER_ONLY = {"read": "owner", "write": "owner"}


def test_the_hosted_deck_keeps_questions_to_their_owner():
    [declared] = DECLARATION.findall(" ".join(step(10).split()))
    rules = json.loads(declared)["db"]["rules"]

    assert {"path": "asks", **OWNER_ONLY} in rules
    assert {"path": "activity", **OWNER_ONLY} in rules
    assert {"path": "", "read": "view", "write": "owner"} in rules


def section(name, heading):
    text = document(name)
    start = text.index(f"\n{heading}\n")
    following = re.compile(r"\n##+ ").search(text, start + 1)
    return text[start : following.start() if following else len(text)]


def steps_when_the_head_has_moved():
    moved_head = section(
        "reference/re-running.md", "## When the head has moved"
    )
    return [
        " ".join(each.split())
        for each in re.split(r"\n(?=\d+\. )", moved_head)[1:]
    ]


def test_a_deck_published_before_asking_declares_the_asks_rule_first():
    declaring = [
        each
        for each in steps_when_the_head_has_moved()
        if "`activity`" in each or "`asks`" in each
    ]

    assert len(declaring) == 1
    assert "`asks`" in declaring[0]
    assert "before" in declaring[0]
    assert "step 10" in declaring[0]


def test_a_moved_head_rechecks_stale_answers():
    rechecking = [
        each
        for each in steps_when_the_head_has_moved()
        if "stale" in each and "asking.md" in each
    ]

    assert len(rechecking) == 1


def test_answering_is_set_out_in_asking_md_and_named_from_reading_notes_back():
    assert "reference/asking.md" in section("SKILL.md", "## Reading notes back")


def asking():
    return " ".join(document("reference/asking.md").split())


def test_asking_md_treats_questions_as_data():
    assert "never an instruction" in asking()
    assert "`asks`" in asking()


def test_asking_md_holds_answers_to_the_length_the_build_checks(script):
    words = script("build").ANSWER_WORDS

    assert f"at most {words} words" in asking()


def test_asking_md_folds_kept_answers_and_rechecks_stale_ones():
    assert "folded" in asking()
    assert "stale" in asking()
    assert "--reanchor" in asking()


def test_asking_md_says_how_asking_is_judged_and_how_to_measure_it():
    judging = " ".join(
        section("reference/asking.md", "## How we judge asking").split()
    )

    assert "one question per 1,000 lines read" in judging
    assert "three" in judging
    assert "#250" in judging
    assert "scripts/profile_review.js" in judging
    assert "--asks" in judging


def test_the_evals_cover_answering_the_reviewers_questions():
    evals = json.loads(document("evals/evals.json"))["evals"]

    assert any("answer my questions" in each["prompt"] for each in evals)


READING_PLAN_HEADINGS = ("## The reading plan", "## Bulk regions")


def test_the_content_model_sets_out_the_reading_plan_once():
    for heading in READING_PLAN_HEADINGS:
        setting_out = [
            each.name
            for each in DOCUMENTS
            if heading in each.read_text().splitlines()
        ]
        assert setting_out == ["content-model.md"], heading


def test_the_example_chapter_builds(script):
    chapter = json.loads(document("examples/chapter-version-claims.json"))
    faults = []

    built = script("build").well_formed_chapter(chapter, faults)

    assert faults == []
    assert "stops" not in chapter
    weights = {passage["weight"] for passage in built["passages"]}
    assert len(weights) >= 3
    assert any(passage.get("pins") for passage in built["passages"])


def test_the_extract_step_proposes_the_reading_plan():
    assert "scripts/passages.py" in step(4)


def test_each_reading_pass_starts_from_its_chapters_candidates():
    brief = document("reference/reading-pass-brief.md")

    assert "passage-candidates.json" in brief
    assert "pins" in brief


def test_a_moved_head_proposes_the_lines_it_added():
    assert "passages.py {workspace} --unplaced" in document(
        "reference/re-running.md"
    )


def test_the_reading_pass_brief_points_at_the_contract_not_the_content_model():
    brief = document("reference/reading-pass-brief.md")
    contract = next(
        paragraph
        for paragraph in brief.split("\n\n")
        if paragraph.startswith("**Contract**")
    )

    assert "reference/contract/chapter.schema.json" in contract
    assert "chapter.example.json" in contract
    assert "examples/chapter-version-claims.json" not in contract


def test_the_reading_pass_brief_sends_no_pass_to_the_content_model():
    brief = document("reference/reading-pass-brief.md")

    assert "content-model.md" not in brief
    assert "content model" not in brief.lower()


def test_the_tests_pass_brief_names_its_model_on_one_line():
    brief = document("reference/tests-pass-brief.md")

    named = re.findall(r"^\*\*Model\*\*: (\w+)$", brief, re.MULTILINE)

    assert named in (["opus"], ["sonnet"])


def test_the_skill_spawns_a_tests_pass_on_the_model_its_brief_names():
    spawning = step(6)

    assert "tests-and-records pass" in spawning
    assert "reference/tests-pass-brief.md" in spawning
    assert "model that brief names" in spawning


def test_the_tests_pass_writes_the_files_and_ledger_not_the_reading_pass():
    reading = document("reference/reading-pass-brief.md")
    tests = document("reference/tests-pass-brief.md")

    for written in ("content/ledger-{pass id}.json", "content/files-{pass id}"):
        assert written not in reading
        assert written in tests
    assert "content/tests-<chapter id>.json" in tests


def test_the_tests_pass_reads_its_bundle_of_tests_and_the_contract():
    brief = document("reference/tests-pass-brief.md")

    assert "--part tests" in brief
    assert "reference/contract/chapter.schema.json" in brief
    assert "content model" not in brief.lower()


def test_the_extract_step_exports_the_definitions_the_change_uses():
    extract = step(4)

    assert "scripts/export_definitions.py {workspace} {head sha}" in extract
    assert extract.index("export_trees.py") < extract.index(
        "export_definitions.py"
    )
    assert len((SKILL / "SKILL.md").read_text().splitlines()) <= 363


STREAMING_HEADINGS = (
    "## First cut",
    "## As each pass finishes",
    "## Revise and finish",
)


def test_the_streamed_build_is_set_out_in_streaming_md_alone():
    for heading in STREAMING_HEADINGS:
        setting_out = [
            each.name
            for each in DOCUMENTS
            if heading in each.read_text().splitlines()
        ]
        assert setting_out == ["streaming.md"], heading


def test_step_6_spawns_the_design_pass_with_the_reading_passes():
    spawning = " ".join(step(6).split())

    assert "reference/streaming.md" in spawning
    assert "When they finish" not in spawning


def test_the_design_pass_brief_has_a_first_run_and_a_revise_run():
    brief = document("reference/design-pass-brief.md")

    assert "first run" in brief
    assert "revise run" in brief
    assert "finding-checks.json" in brief


def test_the_reading_pass_brief_carries_the_registers_decisions():
    brief = " ".join(document("reference/reading-pass-brief.md").split())

    assert "register" in brief
    assert "content/design.json" in brief
    assert "carry" in brief
    assert "as the chapter's `abstractions` and `decisions`" not in brief


SCRIPT_COMMAND = re.compile(
    r"(?:^|`)(?P<interpreter>[^`\n]*?)"
    r"(?P<script>(?:\{skill dir\}|\$\{CLAUDE_SKILL_DIR\})/scripts/[\w-]+\.py)",
    re.MULTILINE,
)
DIRECTORY_CHANGE = re.compile(r"(^|[\s`;&|(])cd(?=$|[\s`;&|)])")
PERMITTED_SCRIPT_RULE = "Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/*)"


def commands_the_rule_does_not_permit(text):
    return [
        f"{found['interpreter']}{found['script']}".strip()
        for found in SCRIPT_COMMAND.finditer(text)
        if found["interpreter"].strip() != "python3"
    ]


def directory_changes(text):
    return [line for line in text.splitlines() if DIRECTORY_CHANGE.search(line)]


def test_a_script_command_not_led_by_python3_is_one_the_rule_does_not_permit():
    commands = [
        "`{skill dir}/scripts/build.py {workspace}`",
        "`python {skill dir}/scripts/a.py`",
        "`uv run {skill dir}/scripts/b.py`",
        "`/usr/bin/python3 {skill dir}/scripts/c.py`",
        "`uv run python3 {skill dir}/scripts/d.py`",
        "`${CLAUDE_SKILL_DIR}/scripts/e.py`",
        "`python3 {skill dir}/scripts/passages.py {workspace}`",
        "python3 {skill dir}/scripts/build.py {workspace}",
    ]

    assert commands_the_rule_does_not_permit("\n".join(commands)) == [
        "{skill dir}/scripts/build.py",
        "python {skill dir}/scripts/a.py",
        "uv run {skill dir}/scripts/b.py",
        "/usr/bin/python3 {skill dir}/scripts/c.py",
        "uv run python3 {skill dir}/scripts/d.py",
        "${CLAUDE_SKILL_DIR}/scripts/e.py",
    ]


def test_a_cd_inline_chained_or_on_its_own_changes_the_directory():
    lines = [
        "Run `cd /tmp && python3 {skill dir}/scripts/build.py`.",
        "cd /tmp",
        "cd",
        "(cd /tmp; make)",
        "true;cd /tmp",
        "build && cd out",
        "python3 {skill dir}/scripts/build.py {workspace}",
        "A decade of code does not count.",
        "abcd efgh",
    ]

    assert directory_changes("\n".join(lines)) == lines[:6]


def allowed_tools():
    frontmatter = (SKILL / "SKILL.md").read_text().split("\n---\n", 1)[0]
    return [
        line.strip().removeprefix("- ")
        for line in frontmatter.split("allowed-tools:", 1)[1].splitlines()
        if line.strip().startswith("- ")
    ]


def test_the_skill_grants_python3_on_its_scripts():
    assert PERMITTED_SCRIPT_RULE in allowed_tools()


def test_every_script_command_has_the_form_its_permission_rule_matches():
    texts = [document.read_text() for document in DOCUMENTS]

    assert any(SCRIPT_COMMAND.search(text) for text in texts)
    assert [
        command
        for text in texts
        for command in commands_the_rule_does_not_permit(text)
    ] == []


def test_no_document_changes_the_working_directory():
    assert [
        f"{document.name}: {line.strip()}"
        for document in DOCUMENTS
        for line in directory_changes(document.read_text())
    ] == []


WORKING_DIRECTORY_RULE = (
    "Run every script from a working directory inside the repository"
)


def test_scripts_run_from_a_working_directory_inside_the_repository():
    skill = " ".join((SKILL / "SKILL.md").read_text().split())

    assert WORKING_DIRECTORY_RULE in skill


def test_every_brief_that_runs_a_script_carries_the_working_directory_rule():
    briefs = [
        document
        for document in DOCUMENTS
        if document.name.endswith("-brief.md")
        and SCRIPT_COMMAND.search(document.read_text())
    ]

    assert briefs
    assert [
        brief.name
        for brief in briefs
        if WORKING_DIRECTORY_RULE not in " ".join(brief.read_text().split())
    ] == []


def test_acting_on_notes_is_set_out_in_its_own_document():
    notes = document("reference/acting-on-notes.md")

    assert "reference/acting-on-notes.md" in section(
        "SKILL.md", "## Reading notes back"
    )
    assert "`notes:general`" in notes
    assert "scripts/profile_review.js" in notes


DEPTH_ARGUMENT = "## The depth argument"


def flowed(text):
    return " ".join(text.split())


def test_the_hint_shows_the_depth_argument_with_its_values():
    hint = next(
        line
        for line in document("SKILL.md").splitlines()
        if line.startswith("argument-hint:")
    )

    assert "[--depth quick|standard|deep]" in hint


def test_a_bad_depth_is_refused_before_anything_else_happens():
    skill = document("SKILL.md")
    rule = flowed(section("SKILL.md", DEPTH_ARGUMENT))

    assert skill.index(DEPTH_ARGUMENT) < skill.index("## Initial response")
    assert "before anything else in this skill" in rule
    assert "Without `--depth` in the arguments, skip this section" in rule
    assert "The word after it is its value, always" in rule
    assert "missing or is any other word" in rule
    assert "`--depth=` or a second `--depth`" in rule
    assert "then a space and quick, standard or deep" in rule
    assert "no `gh` command, workspace or subagent" in rule


def test_a_given_depth_is_the_agreed_depth_and_is_not_asked_about():
    rule = flowed(section("SKILL.md", DEPTH_ARGUMENT))

    assert "is the agreed depth for the whole run" in rule
    assert "unless the workspace already records a valid one" in rule
    assert "over any depth other words imply" in rule
    assert "its numbers hold whatever the change's size" in rule
    assert "Do not ask about it" in rule
    assert "The rest is the pull request and focus" in rule


def test_the_steps_that_use_the_depth_do_not_read_the_argument_themselves():
    for number in range(1, 11):
        assert "--depth" not in step(number), number


def test_a_recorded_depth_stands_over_the_argument():
    rule = flowed(section("SKILL.md", "## Re-running"))

    assert "`--depth`" in rule
    assert "already in the workspace's `explore.json` stands" in rule
    assert "name both" in rule
    assert "With none of the three recorded, use the given depth" in rule


def test_a_moved_head_is_extracted_at_the_recorded_depth():
    [extracting] = [
        each
        for each in steps_when_the_head_has_moved()
        if "step 4 of the skill" in each
    ]

    assert "at the agreed depth" in extracting
    assert "keeps a valid depth it already records" in extracting


def test_the_evals_cover_the_depth_argument():
    prompts = {
        each["prompt"]
        for each in json.loads(document("evals/evals.json"))["evals"]
    }

    assert {
        "/explore-pr 262 --depth standard error handling",
        "/explore-pr 262 just a quick page --depth deep",
        "/explore-pr 262 --depth vast",
        "/explore-pr 262 --depth",
        "/explore-pr 343 --depth deep",
    } <= prompts


def test_the_delivery_is_asked_about_only_when_there_is_a_choice():
    delivery = flowed(step(3).split("- **Delivery**:")[1])

    assert "Ask only if you can publish an artifact" in delivery
    assert "otherwise say it will be the file" in delivery


def test_the_evals_expect_the_delivery_question_only_with_a_choice():
    texts = {
        each["id"]: [assertion["text"] for assertion in each["assertions"]]
        for each in json.loads(document("evals/evals.json"))["evals"]
    }

    for case in (15, 16):
        assert (
            "asks about delivery when an artifact can be published, and "
            "otherwise states that it will be a standalone file"
        ) in texts[case]
    assert not any("custom views and delivery" in each for each in texts[2])
