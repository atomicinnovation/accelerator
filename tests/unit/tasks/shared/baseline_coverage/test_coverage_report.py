from dataclasses import replace

from tasks.shared.baseline_coverage.coverage_report import coverage_report
from tasks.shared.paths import REPO_ROOT
from tests.unit.tasks.shared.baseline_coverage.coverages import (
    SOURCES,
    coverage_with_every_accounting,
    coverage_with_every_finding,
)

GOLDEN = REPO_ROOT / "tests/unit/tasks/fixtures/baseline-coverage"


def _golden(name):
    return (GOLDEN / name).read_text()


def test_the_report_lists_every_finding_by_section():
    report = coverage_report(
        coverage_with_every_finding(), SOURCES, mapping=False
    )

    assert report == _golden("report-every-finding.txt")


def test_the_mapping_comes_before_the_verdict_and_shows_every_accounting():
    report = coverage_report(
        coverage_with_every_accounting(), SOURCES, mapping=True
    )

    assert report == _golden("report-every-accounting-with-mapping.txt")


def test_the_report_holds_no_mapping_unless_asked():
    report = coverage_report(
        coverage_with_every_accounting(), SOURCES, mapping=False
    )

    assert "Mapping:" not in report
    assert report.endswith("runs not read 0)\n")


def test_a_reference_removed_from_pull_requests_still_runs_on_main():
    report = coverage_report(
        coverage_with_every_accounting(), SOURCES, mapping=True
    )

    assert (
        "    test:unit:tasks|ubuntu|tests/test_a.py::test_a: still runs\n"
        "      entry: Gate change: run test_a on main only\n"
        "      found in 21/1 (push to main) on ubuntu, job Tests ubuntu\n"
    ) in report


def test_a_coverage_that_holds_says_so():
    every_accounting = coverage_with_every_accounting()
    holding = replace(every_accounting, references=(), checks=())

    report = coverage_report(holding, SOURCES, mapping=False)

    assert report.endswith("Coverage: holds\n")
