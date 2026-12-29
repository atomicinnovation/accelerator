import re

import pytest

from tasks.shared.baseline_coverage.experiment_ledger import (
    parse_experiment_ledger,
)
from tasks.shared.ci_timing.baseline_inventory import (
    CheckKey,
    TestReference,
    read_inventory,
)
from tasks.shared.sources import repo_root
from tests.unit.tasks.ledger_templates import (
    FIELD,
    ITEM,
    LEDGER,
    field_body,
    gate_change_examples,
    gate_change_fields,
    ledger_section,
    ledger_templates,
    ordinary_change_example_entry,
    template_examples,
)

INVENTORY = repo_root() / "meta/measurements/PP-1014-baseline-inventory.json"

FIELDS_BY_KIND = {
    "Iteration": [
        "Loop or stage",
        "Hypothesis",
        "Predicted saving",
        "Falsifier",
        "Experiment slug",
        "Base commit",
        "Run IDs per arm",
        "Re-runs",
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
    "Ordinary removal or rename": [
        "Commit",
        "Baseline references removed",
        "Baseline references renamed",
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
    "Ordinary removals and renames",
    "Closures below target",
    "Abandoned children",
    "Runner speed calibrations",
    "Classifying measure searches",
    "Runner speed probe checks",
]


def _placeholder(body: str) -> str:
    return " ".join(
        line.strip() for line in body.splitlines() if not ITEM.match(line)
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


def test_the_ordinary_change_examples_name_tests_in_their_text_form():
    examples = template_examples("Ordinary removal or rename")
    for field in ("Baseline references removed", "Baseline references renamed"):
        (example,) = examples[field]
        assert TestReference.parse(example).text == example


def _ordinary_change_records() -> list[str]:
    section = ledger_section(
        LEDGER.read_text(), "Ordinary removals and renames"
    )
    return section.split("\n#### ")[1:] or [
        ordinary_change_example_entry("0" * 40).removeprefix("#### ")
    ]


def test_every_ordinary_change_record_has_its_kinds_fields_in_order():
    for record in _ordinary_change_records():
        fields = [match["name"] for match in FIELD.finditer(record)]
        assert fields == FIELDS_BY_KIND["Ordinary removal or rename"], (
            record.split("\n", 1)[0]
        )


def test_the_committed_ledger_reads_with_no_malformed_entry():
    ledger = parse_experiment_ledger(
        LEDGER.read_text(), read_inventory(INVENTORY), source=LEDGER
    )

    assert ledger.malformed == ()


def test_the_opening_paragraph_names_every_kind_of_entry():
    opening = " ".join(LEDGER.read_text().split("\n## ", 1)[0].lower().split())
    for kind in (
        "ordinary removal or rename",
        "runner speed calibration",
        "classifying measure search",
        "runner speed probe check",
    ):
        assert kind in opening, kind


def _template_field(kind: str, field: str) -> str:
    return " ".join(field_body(ledger_templates()[kind], field).split())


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


_ALIGNMENT_CELL = re.compile(r":?-+:?")


def _table_rows(text: str) -> list[list[str]]:
    rows = [
        [cell.strip() for cell in line.strip().strip("|").split("|")]
        for line in text.splitlines()
        if line.strip().startswith("|")
    ]
    return [
        row
        for row in rows
        if not all(_ALIGNMENT_CELL.fullmatch(cell) for cell in row)
    ]


def _classifying_measure_searches() -> dict[str, str]:
    section = ledger_section(LEDGER.read_text(), "Classifying measure searches")
    entries = section.split("\n#### ")[1:]
    return {entry.split("\n", 1)[0]: entry for entry in entries}


def test_a_classifying_measure_search_names_each_criterion_a_candidate_failed():
    candidates = _template_field("Classifying measure search", "Candidates")
    assert (
        "each criterion it failed, or none, in a `fails` column" in candidates
    )


def test_a_classifying_measure_search_records_every_field_of_its_kind():
    searches = _classifying_measure_searches()
    assert searches
    for entry in searches.values():
        fields = [match["name"] for match in FIELD.finditer(entry)]
        assert fields == FIELDS_BY_KIND["Classifying measure search"]


def test_a_classifying_measure_search_tabulates_each_candidate_with_its_fails():
    searches = _classifying_measure_searches()
    assert searches
    for heading, entry in searches.items():
        header, *rows = _table_rows(field_body(entry, "Candidates"))
        fails = header.index("fails")
        assert rows
        for row in rows:
            assert len(row) == len(header), row
            assert row[fails], row
        qualifying = [row for row in rows if row[fails] == "none"]
        if heading.endswith(": no candidate qualifies"):
            assert not qualifying, heading
        else:
            assert qualifying, heading


_README_SEARCH_POINTER = re.compile(
    r'under "Classifying measure searches", in its `(?P<key>[^`]+)` entry'
)


def test_the_readme_points_at_a_classifying_measure_search_by_its_heading():
    readme = " ".join((repo_root() / "tasks/README.md").read_text().split())
    pointer = _README_SEARCH_POINTER.search(readme)
    assert pointer
    keys = [
        heading.rsplit(": ", 1)[0]
        for heading in _classifying_measure_searches()
    ]
    assert pointer["key"] in keys


def test_an_iteration_records_each_re_run_or_none():
    re_runs = _template_field("Iteration", "Re-runs")
    for named in (
        "arm",
        "failed repetition",
        "failed run and job",
        "each failing task with its failing test",
        "the re-run's repetition and run",
        "the job IDs given to measure:compare-ci's --set-aside (none "
        "when its run was not given)",
        "or none",
    ):
        assert named in re_runs, named
    assert "left out of the comparison" not in re_runs


def test_run_ids_per_arm_are_the_runs_given_to_the_comparison():
    run_ids = _template_field("Iteration", "Run IDs per arm")
    assert (
        "the runs that count and the runs holding a set-aside job beside "
        "landed repetitions, as ci-experiment:runs lists them"
    ) in run_ids
    assert "Re-runs only" not in run_ids


def _iterations() -> list[str]:
    section = ledger_section(LEDGER.read_text(), "Iterations")
    return section.split("\n#### ")[1:]


def test_every_iteration_records_its_re_runs():
    iterations = _iterations()
    assert iterations
    for entry in iterations:
        assert "\n- **Re-runs**: " in entry, entry.split("\n", 1)[0]


def test_the_opening_paragraph_states_the_re_run_rule():
    opening = " ".join(LEDGER.read_text().split("\n## ", 1)[0].split())
    for named in (
        "one re-run",
        "measured lanes",
        "at most 3",
        "every candidate failure",
        "timeout",
        "set-up or probe failure",
        "used in no figure the harness or `measure:compare-ci` reports",
        "**Failed repetitions**",
    ):
        assert named in opening, named
