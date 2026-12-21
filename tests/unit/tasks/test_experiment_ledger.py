import re

import pytest

from tasks.shared.ci_timing.baseline_inventory import CheckKey, TestReference
from tasks.shared.sources import repo_root

LEDGER = repo_root() / "meta/measurements/PP-1014-experiment-ledger.md"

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

_FIELD = re.compile(r"^- \*\*(?P<name>[^*]+)\*\*:", re.MULTILINE)
_ITEM = re.compile(r"^  - (?P<item>.*)$", re.MULTILINE)
_TEMPLATE_BLOCK = re.compile(
    r"^```markdown\n(?P<template>.*?)^```$", re.DOTALL | re.MULTILINE
)


def _section(text: str, heading: str) -> str:
    start = text.index(f"\n## {heading}\n")
    end = text.find("\n## ", start + 1)
    return text[start : end if end != -1 else len(text)]


def _templates() -> dict[str, str]:
    templates_section = _section(LEDGER.read_text(), "Templates")
    kinds = re.split(r"^### (.+)$", templates_section, flags=re.MULTILINE)
    return {
        kind: _TEMPLATE_BLOCK.search(body)["template"]
        for kind, body in zip(kinds[1::2], kinds[2::2], strict=True)
    }


def _gate_change_fields() -> dict[str, str]:
    template = _templates()["Gate change"]
    starts = [match.start() for match in _FIELD.finditer(template)]
    bodies = [
        template[start:end]
        for start, end in zip(starts, [*starts[1:], len(template)], strict=True)
    ]
    return {_FIELD.match(body)["name"]: body for body in bodies}


def _placeholder(field_body: str) -> str:
    return " ".join(
        line.strip()
        for line in field_body.splitlines()
        if not _ITEM.match(line)
    )


def gate_change_examples() -> dict[str, list[str]]:
    return {
        field: _ITEM.findall(body)
        for field, body in _gate_change_fields().items()
    }


def _example_tokens(field: str) -> list[str]:
    (example,) = gate_change_examples()[field]
    return example.split(" ")


def test_the_ledger_has_one_template_per_kind_of_entry():
    assert list(_templates()) == list(FIELDS_BY_KIND)


@pytest.mark.parametrize("kind", FIELDS_BY_KIND)
def test_each_template_names_the_fields_of_its_kind(kind):
    fields = _FIELD.findall(_templates()[kind])
    assert fields == FIELDS_BY_KIND[kind]


def test_the_records_follow_the_templates_in_a_section_per_kind():
    headings = re.findall(r"^## (.+)$", LEDGER.read_text(), re.MULTILINE)
    assert headings == ["Templates", *RECORD_SECTIONS]


@pytest.mark.parametrize("field", GATE_CHANGE_LIST_FIELDS)
def test_each_gate_change_list_field_gives_one_example_item(field):
    assert len(gate_change_examples()[field]) == 1


@pytest.mark.parametrize("field", GATE_CHANGE_LIST_FIELDS)
def test_each_gate_change_list_field_states_its_item_syntax(field):
    placeholder = _placeholder(_gate_change_fields()[field])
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
