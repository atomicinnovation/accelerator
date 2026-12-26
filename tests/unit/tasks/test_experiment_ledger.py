import re

import pytest

from tasks.shared.ci_timing.baseline_inventory import CheckKey, TestReference
from tests.unit.tasks.ledger_templates import (
    FIELD,
    ITEM,
    LEDGER,
    gate_change_examples,
    gate_change_fields,
    ledger_section,
    ledger_templates,
)

FIELDS_BY_KIND = {
    "Iteration": [
        "Loop or stage",
        "Hypothesis",
        "Predicted saving",
        "Falsifier",
        "Experiment slug",
        "Base commit",
        "Run IDs per arm",
        "Decision",
        "Speed classes",
        "Measured saving",
        "Pull request",
        "Post-merge comparison",
        "Status",
    ],
    "Gate change": [
        "Gate",
        "Replaced by",
        "Baseline references removed",
        "Baseline references replaced",
        "Lanes removed from a pipeline",
        "Baseline checks removed",
        "Baseline checks moved",
    ],
    "Closure below target": [
        "Stage or loop",
        "Target",
        "Achieved",
        "Shortfall",
    ],
    "Abandoned child": [
        "Work item",
        "Reason",
        "User decision",
    ],
    "Runner speed calibration": [
        "Stratum and runner label",
        "Probe checksum",
        "Experiment slug",
        "Base commit",
        "Run IDs per arm",
        "Repetitions",
        "Cold count",
        "Guard band per part",
        "Result",
        "Classifying part and why",
        "Status",
    ],
    "Classifying measure search": [
        "Work item",
        "Calibration in force",
        "Source experiments and runs",
        "Selection criteria",
        "Candidates",
        "Outcome",
        "Reproduction",
        "Follow-up",
    ],
    "Runner speed probe check": [
        "OS label",
        "Runner CPU count",
        "Experiment slug",
        "Run IDs",
        "Repetitions",
        "Pass criterion",
        "Status",
    ],
}

GATE_CHANGE_SYNTAX_WORDS = {
    "Baseline references removed": ["none", "everywhere"],
    "Baseline references replaced": ["none", "everywhere", " by "],
    "Lanes removed from a pipeline": [
        "none",
        "everywhere",
        "every run",
        "some runs",
    ],
    "Baseline checks removed": ["none", "everywhere"],
    "Baseline checks moved": ["none", " to ", " on "],
}

GATE_CHANGE_LIST_FIELDS = list(GATE_CHANGE_SYNTAX_WORDS)

RECORD_SECTIONS = [
    "Iterations",
    "Gate changes",
    "Closures below target",
    "Abandoned children",
    "Runner speed calibrations",
    "Classifying measure searches",
    "Runner speed probe checks",
]


def _placeholder(field_body: str) -> str:
    return " ".join(
        line.strip() for line in field_body.splitlines() if not ITEM.match(line)
    )


def _example_tokens(field: str) -> list[str]:
    (example,) = gate_change_examples()[field]
    return example.split(" ")


def test_the_ledger_has_one_template_per_kind_of_entry():
    assert list(ledger_templates()) == list(FIELDS_BY_KIND)


@pytest.mark.parametrize("kind", FIELDS_BY_KIND)
def test_each_template_names_the_fields_of_its_kind(kind):
    fields = FIELD.findall(ledger_templates()[kind])
    assert fields == FIELDS_BY_KIND[kind]


def test_the_records_follow_the_templates_in_a_section_per_kind():
    headings = re.findall(r"^## (.+)$", LEDGER.read_text(), re.MULTILINE)
    assert headings == ["Templates", *RECORD_SECTIONS]


@pytest.mark.parametrize("field", GATE_CHANGE_LIST_FIELDS)
def test_each_gate_change_list_field_gives_one_example_item(field):
    assert len(gate_change_examples()[field]) == 1


@pytest.mark.parametrize("field", GATE_CHANGE_LIST_FIELDS)
def test_each_gate_change_list_field_states_its_item_syntax(field):
    placeholder = _placeholder(gate_change_fields()[field])
    for word in GATE_CHANGE_SYNTAX_WORDS[field]:
        assert word in placeholder


def test_the_gate_change_examples_name_tests_and_checks_in_their_text_forms():
    removed = _example_tokens("Baseline references removed")
    replaced, by, replacement, *_ = _example_tokens(
        "Baseline references replaced"
    )
    assert by == "by"
    for reference in (removed[0], replaced, replacement):
        assert TestReference.parse(reference).text == reference
    for field in ("Baseline checks removed", "Baseline checks moved"):
        check = _example_tokens(field)[0]
        assert CheckKey.parse(check).text == check


def test_the_opening_paragraph_names_every_kind_of_entry():
    opening = " ".join(LEDGER.read_text().split("\n## ", 1)[0].lower().split())
    for kind in (
        "runner speed calibration",
        "classifying measure search",
        "runner speed probe check",
    ):
        assert kind in opening, kind


def _template_field(kind: str, field: str) -> str:
    template = ledger_templates()[kind]
    start = template.index(f"- **{field}**:")
    end = template.find("\n- **", start + 1)
    return " ".join(template[start : end if end != -1 else None].split())


def test_a_calibration_records_an_outcome_or_too_cold_never_too_few_warm():
    result = _template_field("Runner speed calibration", "Result")
    for named in ("holds", "one group observed", "fails", "too cold"):
        assert named in result, named
    assert "too few warm yet is never recorded" in result
    assert "fell short" in result


def test_a_calibration_tabulates_each_repetition():
    repetitions = _template_field("Runner speed calibration", "Repetitions")
    for column in (
        "run ID",
        "probe figures",
        "lowest",
        "highest",
        "release-guard",
        "warm",
        "group",
    ):
        assert column in repetitions, column


def test_a_probe_check_records_each_repetitions_checksum_and_step_time():
    repetitions = _template_field("Runner speed probe check", "Repetitions")
    assert "checksum" in repetitions
    assert "probe step time" in repetitions
    status = _template_field("Runner speed probe check", "Status")
    assert "passed" in status
    assert "pending" in status
    assert "follow-up" in status


def test_an_iteration_records_its_speed_classes_or_that_it_was_pooled():
    speed_classes = _template_field("Iteration", "Speed classes")
    for named in (
        "runs per arm",
        "judged or too thin",
        "sha256",
        "pooled across speed classes",
        "--pooled-stratum",
    ):
        assert named in speed_classes, named


def test_a_post_merge_comparison_records_each_sides_runs_per_class():
    post_merge = _template_field("Iteration", "Post-merge comparison")
    assert "each side's runs per speed class" in post_merge


def _entry_field(entry: str, field: str) -> str:
    start = entry.index(f"- **{field}**:")
    end = entry.find("\n- **", start + 1)
    return entry[start : end if end != -1 else None]


def _table_rows(text: str) -> list[list[str]]:
    rows = [
        [cell.strip() for cell in line.strip().strip("|").split("|")]
        for line in text.splitlines()
        if line.strip().startswith("|")
    ]
    return [row for row in rows if not all(set(c) <= {"-"} for c in row)]


def test_a_classifying_measure_search_names_each_criterion_a_candidate_failed():
    candidates = _template_field("Classifying measure search", "Candidates")
    assert "each criterion it failed" in candidates


def test_a_classifying_measure_search_tabulates_each_candidate_with_its_fails():
    section = ledger_section(LEDGER.read_text(), "Classifying measure searches")
    entries = section.split("\n#### ")[1:]
    assert entries
    for entry in entries:
        header, *rows = _table_rows(_entry_field(entry, "Candidates"))
        fails = header.index("fails")
        assert rows
        for row in rows:
            assert row[fails], row
