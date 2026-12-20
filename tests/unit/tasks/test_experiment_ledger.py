import re

import pytest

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
        "Baseline tests its replacements cover",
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

RECORD_SECTIONS = [
    "Iterations",
    "Gate changes",
    "Closures below target",
    "Abandoned children",
]

_FIELD = re.compile(r"^- \*\*(?P<name>[^*]+)\*\*:", re.MULTILINE)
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


def test_the_ledger_has_one_template_per_kind_of_entry():
    assert list(_templates()) == list(FIELDS_BY_KIND)


@pytest.mark.parametrize("kind", FIELDS_BY_KIND)
def test_each_template_names_the_fields_of_its_kind(kind):
    fields = _FIELD.findall(_templates()[kind])
    assert fields == FIELDS_BY_KIND[kind]


def test_the_records_follow_the_templates_in_a_section_per_kind():
    headings = re.findall(r"^## (.+)$", LEDGER.read_text(), re.MULTILINE)
    assert headings == ["Templates", *RECORD_SECTIONS]
