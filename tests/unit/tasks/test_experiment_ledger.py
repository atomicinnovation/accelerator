import re

import pytest

from tasks.shared.ci_timing.baseline_inventory import CheckKey, TestReference
from tests.unit.tasks.ledger_templates import (
    FIELD,
    ITEM,
    LEDGER,
    gate_change_examples,
    gate_change_fields,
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
