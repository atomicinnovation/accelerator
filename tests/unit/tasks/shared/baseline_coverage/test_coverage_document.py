import json
import re
from dataclasses import replace

import pytest
from pydantic import ValidationError

from tasks.shared.baseline_coverage.coverage import judge_coverage
from tasks.shared.baseline_coverage.coverage_document import (
    coverage_document,
    coverage_document_text,
    parse_coverage_document,
)
from tasks.shared.baseline_coverage.coverage_report import coverage_report
from tasks.shared.baseline_coverage.experiment_ledger import ExperimentLedger
from tasks.shared.baseline_coverage.gate_changes import GateChangeLedger
from tasks.shared.baseline_coverage.lane_counts import FallenLane
from tasks.shared.baseline_coverage.test_layouts import repository_test_layouts
from tasks.shared.ci_timing.baseline_inventory import Pipeline
from tasks.shared.ci_timing.record import JobConclusion, Reported
from tests.unit.tasks.shared.baseline_coverage.coverages import (
    MACOS_A_DROPPED,
    SOURCES,
    coverage_with_every_accounting,
    coverage_with_every_finding,
)
from tests.unit.tasks.shared.baseline_coverage.histories import (
    LATER,
    baseline_history,
)
from tests.unit.tasks.shared.baseline_coverage.inventories import (
    MACOS,
    RUNTIME_PIN_GUARD,
    TASKS,
    UBUNTU,
    VISUALISER,
    inventory,
    lane_key,
)
from tests.unit.tasks.shared.baseline_coverage.records import (
    job,
    scheduled_run,
)

_MAPPING_HEAD = re.compile(r"^    (?P<subject>\S+): (?P<accounting>.+)$")


def _section_items(report, heading):
    lines = report.splitlines()
    start = next(
        index
        for index, line in enumerate(lines)
        if line in {f"{heading}:", f"{heading}: none"}
    )
    items = []
    for line in lines[start + 1 :]:
        if not line.startswith("  "):
            break
        if not line.startswith("   "):
            items.append(line.strip())
    return items


def _mapping_heads(report, heading):
    lines = report.splitlines()
    start = lines.index(f"  {heading}:")
    heads = []
    for line in lines[start + 1 :]:
        if not line.startswith("    "):
            break
        if match := _MAPPING_HEAD.match(line):
            heads.append((match["subject"], match["accounting"]))
    return heads


def _inventory_subjects(coverage):
    references = {
        sourced.reference.text for sourced in coverage.inventory.references()
    }
    checks = {check.key.text for check in coverage.inventory.checks}
    return references, checks


def test_the_mapping_lists_every_reference_and_check_once():
    coverage = coverage_with_every_accounting()

    mapping = coverage_document(coverage, SOURCES, mapping=True).mapping

    assert mapping is not None
    references, checks = _inventory_subjects(coverage)
    mapped_references = [each.reference for each in mapping.references]
    mapped_checks = [each.check for each in mapping.checks]
    assert sorted(mapped_references) == sorted(references)
    assert sorted(mapped_checks) == sorted(checks)


def test_the_documents_mapping_accounts_as_the_text_mapping_does():
    coverage = coverage_with_every_accounting()
    report = coverage_report(coverage, SOURCES, mapping=True)

    document = coverage_document(coverage, SOURCES, mapping=True)

    assert document.schema_version == 2
    assert document.mapping is not None
    assert [
        (each.reference, str(each.accounting))
        for each in document.mapping.references
    ] == _mapping_heads(report, "References")
    assert [
        (each.check, str(each.accounting)) for each in document.mapping.checks
    ] == _mapping_heads(report, "Checks")


def _document_items(document):
    return {
        "Runs counted": [run.run for run in document.runs_counted],
        "Runs listed apart": [run.run for run in document.runs_listed_apart],
        "Runs not read": [run.run for run in document.runs_not_read],
        "Malformed ledger entries": [
            f"{entry.section}: {entry.entry}: {entry.field}: {entry.problem}"
            for entry in document.malformed_entries
        ],
        "Named commits": [
            f"{named.kind} {named.reference} at {named.commit}"
            for named in document.named_commits
        ],
        "Readings not reported": [
            f"in {reading.run}, job {reading.job}, {reading.subject}"
            for reading in document.readings_not_reported
        ],
        "Missing references": [
            missing.reference for missing in document.missing_references
        ],
        "Missing checks": [each.check for each in document.missing_checks],
        "Fallen lane counts": [
            f"{fallen.leaf} on {fallen.os} in run {fallen.run}"
            for fallen in document.fallen_lane_counts
        ],
        "Checks not run at the baseline": [
            not_run.check for not_run in document.checks_not_run_at_baseline
        ],
    }


@pytest.mark.parametrize("mapping", [False, True])
def test_each_section_holds_the_text_reports_items(mapping):
    coverage = coverage_with_every_finding()
    report = coverage_report(coverage, SOURCES, mapping=mapping)

    document = coverage_document(coverage, SOURCES, mapping=mapping)

    for heading, items in _document_items(document).items():
        listed = _section_items(report, heading)
        assert len(listed) == len(items), heading
        for line, item in zip(listed, items, strict=True):
            assert line.startswith(item), heading
    assert (document.mapping is not None) is mapping


def test_the_document_names_its_sources_and_tallies_the_losses():
    document = coverage_document(
        coverage_with_every_finding(), SOURCES, mapping=False
    )

    assert document.inventory == str(SOURCES.inventory)
    assert document.ledger == str(SOURCES.ledger)
    assert document.baseline_commit == "b" * 40
    assert not document.holds
    assert document.losses.model_dump() == {
        "missing_references": 2,
        "missing_checks": 3,
        "fallen_lane_counts": 4,
        "malformed_entries": 2,
        "runs_not_read": 5,
    }


def test_without_the_mapping_the_document_holds_a_null_mapping():
    document = coverage_document(
        coverage_with_every_finding(), SOURCES, mapping=False
    )

    assert json.loads(coverage_document_text(document))["mapping"] is None


@pytest.mark.parametrize(
    "coverage", [coverage_with_every_finding, coverage_with_every_accounting]
)
def test_the_document_round_trips_through_its_text(coverage):
    document = coverage_document(coverage(), SOURCES, mapping=True)

    text = coverage_document_text(document)

    assert text.endswith("}\n")
    assert parse_coverage_document(text) == document


@pytest.mark.parametrize("version", [1, 3])
def test_another_schema_version_is_refused(version):
    document = coverage_document(
        coverage_with_every_accounting(), SOURCES, mapping=True
    )
    other = json.loads(coverage_document_text(document))
    other["schema_version"] = version

    with pytest.raises(ValidationError):
        parse_coverage_document(json.dumps(other))


def test_each_named_commit_carries_its_verdict_and_origin():
    document = coverage_document(
        coverage_with_every_finding(), SOURCES, mapping=False
    )

    assert [
        (named.verdict, named.origin.model_dump())
        for named in document.named_commits
    ] == [
        ("not applied", {"kind": "record", "entry": MACOS_A_DROPPED}),
        ("accepted", {"kind": "argument"}),
        ("rejected", {"kind": "argument"}),
    ]


def test_a_counted_source_run_listed_apart_is_counted_once():
    coverage = judge_coverage(
        inventory(),
        ExperimentLedger(
            GateChangeLedger(gate_changes=()), ordinary_changes=(), malformed=()
        ),
        (),
        [
            scheduled_run(
                3000,
                RUNTIME_PIN_GUARD,
                LATER,
                jobs=[
                    job(
                        "Pin guard",
                        UBUNTU,
                        conclusion=JobConclusion.CANCELLED,
                    )
                ],
            )
        ],
        (),
        baseline_history(),
        repository_test_layouts(baseline_history()),
    )

    document = coverage_document(coverage, SOURCES, mapping=False)

    assert [run.run for run in document.runs_listed_apart] == ["3000/1"]
    assert [
        (run.run, run.only_for_the_inventory) for run in document.runs_counted
    ] == [("3000/1", False)]


def test_fallen_lanes_are_listed_by_leaf_before_their_os():
    def fallen_lane(leaf, os):
        return FallenLane(
            lane_key(leaf, os),
            "20/1",
            Pipeline.PULL_REQUEST,
            Reported(value=1),
            2,
        )

    coverage = replace(
        coverage_with_every_accounting(),
        fallen=(fallen_lane(VISUALISER, UBUNTU), fallen_lane(TASKS, MACOS)),
    )

    document = coverage_document(coverage, SOURCES, mapping=False)

    assert [
        (fallen.leaf, fallen.os) for fallen in document.fallen_lane_counts
    ] == [(TASKS, MACOS), (VISUALISER, UBUNTU)]
