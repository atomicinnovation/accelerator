from dataclasses import replace

import pytest

from tasks.shared.ci_timing.comparison import set_figures
from tasks.shared.ci_timing.figure_gathering import SetLeftOut
from tasks.shared.ci_timing.figures import JobFigure
from tasks.shared.ci_timing.left_out import LeftOutReason
from tasks.shared.ci_timing.record import (
    CiRunRecord,
    JobConclusion,
    NonQualifyingKind,
    NonQualifyingReason,
    NotReported,
    NotReportedReason,
    OperatingSystem,
    PullRequestCriticalPath,
    Reported,
)
from tasks.shared.ci_timing.stratum import Stratum
from tests.unit.tasks.shared.baseline_inventory.saved_runs import (
    SavedJob,
    SavedRun,
    recorded,
)

UNIT_MACOS = "Run unit tests (macos-latest)"
MAC_VM = "Run unit tests (Mac VM)"
WORKFLOW = """\
name: Main
on: pull_request
jobs:
  test-unit:
    name: Run unit tests
    strategy:
      matrix:
        os: [macos-latest]
    runs-on: ${{ matrix.os }}
    steps: []
  test-unit-mac-vm:
    name: Run unit tests (Mac VM)
    runs-on: accelerator-mac-vm-${{ github.run_id }}-unit
    steps: []
  ci-passed:
    name: CI passed
    needs: test-unit
    runs-on: ubuntu-latest
    steps: []
"""
RUN = SavedRun(
    run_id=21,
    event="pull_request",
    workflow=WORKFLOW,
    jobs=(
        SavedJob(1, UNIT_MACOS, labels=("macos-latest",), cpus=3),
        SavedJob(2, "CI passed", cpus=4),
        SavedJob(3, MAC_VM, labels=("accelerator-mac-vm-21-unit",), cpus=3),
    ),
)


def _with_the_mac_vm_job(**changes) -> SavedRun:
    *ordinary, mac_vm_job = RUN.jobs
    return replace(RUN, jobs=(*ordinary, replace(mac_vm_job, **changes)))


@pytest.fixture
def record(tmp_path) -> CiRunRecord:
    return recorded(RUN, tmp_path)


def test_the_run_does_not_qualify_naming_the_job(record):
    assert record.qualification.reasons == (
        NonQualifyingReason(
            kind=NonQualifyingKind.JOB_RAN_IN_A_MAC_VM, job=MAC_VM
        ),
    )


def test_the_run_reports_no_path_and_no_total_time(record):
    not_reported = NotReported(reason=NotReportedReason.RUNS_IN_A_MAC_VM)

    assert record.critical_path == PullRequestCriticalPath(
        path=not_reported, wall_to_ci_passed_seconds=not_reported
    )


def test_the_job_is_left_out_of_the_macos_figures(record):
    figures = set_figures([record], Stratum(os=OperatingSystem.MACOS, cpus=3))

    assert [
        figure for figure, _ in figures.spreads if isinstance(figure, JobFigure)
    ] == [JobFigure(UNIT_MACOS)]
    assert (
        SetLeftOut(
            run="21/1",
            figure=None,
            job=MAC_VM,
            reason=LeftOutReason.RUNS_IN_A_MAC_VM,
            conclusion=JobConclusion.SUCCESS,
        )
        in figures.left_out
    )


def test_a_run_whose_mac_vm_job_was_skipped_qualifies_and_has_a_path(tmp_path):
    record = recorded(_with_the_mac_vm_job(ran=False), tmp_path)

    assert record.qualification.qualifying
    assert isinstance(record.critical_path.path, Reported)


def test_a_job_with_the_same_name_on_macos_latest_counts(tmp_path):
    record = recorded(_with_the_mac_vm_job(labels=("macos-latest",)), tmp_path)

    assert record.qualification.qualifying
    assert isinstance(record.critical_path.path, Reported)
