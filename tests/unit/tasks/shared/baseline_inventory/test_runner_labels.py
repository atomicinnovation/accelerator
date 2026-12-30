import pytest

from tasks.shared.baseline_inventory.copied_runs import CopiedRuns
from tasks.shared.baseline_inventory.derived_runs import DerivedRuns
from tasks.shared.baseline_inventory.errors import (
    RunnerLabelsChangedError,
    UnresolvableRunnerLabelsError,
)
from tasks.shared.baseline_inventory.runner_labels import (
    refuse_changed_runner_labels,
)
from tasks.shared.ci_timing.baseline_inventory import Pipeline
from tasks.shared.ci_timing.record import JobConclusion, RunEvent
from tests.unit.tasks.shared.baseline_inventory.assembly_runs import (
    MAIN_RUN,
    PULL_REQUEST_RUN,
    scenario_choices,
)
from tests.unit.tasks.shared.baseline_inventory.set_records import run
from tests.unit.tasks.shared.ci_timing.doubles import (
    job_record,
    mac_vm_job_record,
)

WORKFLOW = """\
name: Main
on:
  push:
  pull_request:
jobs:
  check-cli:
    name: Check cli
    runs-on: ubuntu-latest
    steps: []
  test-e2e:
    name: Run E2E tests
    strategy:
      matrix:
        os: [ubuntu-latest, macos-latest]
    runs-on: ${{ matrix.os == 'ubuntu-latest' && 'ubuntu-24.04' || matrix.os }}
    steps: []
  check-measure-harness:
    name: Check measurement harness
    if: github.event_name == 'push'
    strategy:
      matrix:
        os: [ubuntu-latest, macos-latest]
    runs-on: ${{ matrix.os }}
    steps: []
  prerelease:
    name: Create prerelease
    if: github.event_name == 'push'
    runs-on: macos-latest
    steps: []
"""
E2E_UBUNTU = "Run E2E tests (ubuntu-latest)"
E2E_MACOS = "Run E2E tests (macos-latest)"
HARNESS_MATRIX = (
    "os: [ubuntu-latest, macos-latest]\n    runs-on: ${{ matrix.os }}"
)


def _job(name: str, *labels: str, ran: bool = True):
    return job_record(
        name,
        conclusion=JobConclusion.SUCCESS if ran else JobConclusion.SKIPPED,
    ).model_copy(update={"runner_labels": labels})


def _main_jobs():
    return (
        _job("Check cli", "ubuntu-latest"),
        _job(E2E_UBUNTU, "ubuntu-24.04"),
        _job(E2E_MACOS, "macos-latest"),
        _job("Check measurement harness (ubuntu-latest)", "ubuntu-latest"),
        _job("Check measurement harness (macos-latest)", "macos-latest"),
        _job("Create prerelease", "macos-latest"),
    )


def _pull_request_jobs():
    return (
        _job("Check cli", "ubuntu-latest"),
        _job(E2E_UBUNTU, "ubuntu-24.04"),
        _job(E2E_MACOS, "macos-latest"),
        _job("Check measurement harness", ran=False),
        _job("Create prerelease", ran=False),
    )


def _copied_runs(
    *,
    pull_request_workflow: str = WORKFLOW,
    pull_request_jobs=None,
    main_workflow: str = WORKFLOW,
) -> CopiedRuns:
    main = run(11, *_main_jobs())
    pull_request = run(
        21,
        *(
            _pull_request_jobs()
            if pull_request_jobs is None
            else pull_request_jobs
        ),
        event=RunEvent.PULL_REQUEST,
    )
    return CopiedRuns(
        records={MAIN_RUN: main, PULL_REQUEST_RUN: pull_request},
        set_jobs={},
        workflow_texts={
            MAIN_RUN: main_workflow,
            PULL_REQUEST_RUN: pull_request_workflow,
        },
        derived=DerivedRuns(
            baseline_main=main,
            check_sources={
                Pipeline.MAIN: main,
                Pipeline.PULL_REQUEST: pull_request,
            },
            lane_sources={},
        ),
        ancestry=None,
    )


def _refuse(copied_runs: CopiedRuns) -> None:
    refuse_changed_runner_labels(scenario_choices(), None, copied_runs, None)


def test_the_identical_workflow_and_labels_pass():
    _refuse(_copied_runs(pull_request_jobs=_main_jobs()))


def test_a_pull_request_run_with_skipped_jobs_listed_under_bare_names_passes():
    _refuse(_copied_runs(pull_request_jobs=_pull_request_jobs()))


@pytest.mark.parametrize(
    ("changed", "instance", "baseline", "run_labels"),
    [
        (
            WORKFLOW.replace(
                "    runs-on: macos-latest\n    steps: []",
                "    runs-on: macos-15\n    steps: []",
            ),
            "Create prerelease",
            "macos-latest",
            "macos-15",
        ),
        (
            WORKFLOW.replace(
                HARNESS_MATRIX,
                "os: [ubuntu-latest, macos-15]\n    runs-on: ${{ matrix.os }}",
            ),
            "Check measurement harness (macos-15)",
            "none",
            "macos-15",
        ),
        (
            WORKFLOW.replace(
                HARNESS_MATRIX,
                "os: [ubuntu-latest, macos-latest, ubuntu-24.04-arm]\n"
                "    runs-on: ${{ matrix.os }}",
            ),
            "Check measurement harness (ubuntu-24.04-arm)",
            "none",
            "ubuntu-24.04-arm",
        ),
    ],
    ids=[
        "a different literal label",
        "a changed matrix os",
        "an added combination",
    ],
)
def test_a_set_runs_workflow_that_changes_a_label_is_refused(
    changed, instance, baseline, run_labels
):
    with pytest.raises(RunnerLabelsChangedError) as refusal:
        _refuse(_copied_runs(pull_request_workflow=changed))

    message = str(refusal.value)
    assert f"run {PULL_REQUEST_RUN}" in message
    assert repr(instance) in message
    assert baseline in message
    assert run_labels in message


def test_a_set_runs_recorded_labels_that_differ_are_refused():
    jobs = (
        _job("Check cli", "ubuntu-latest"),
        _job(E2E_UBUNTU, "ubuntu-latest"),
        _job(E2E_MACOS, "macos-latest"),
    )

    with pytest.raises(RunnerLabelsChangedError) as refusal:
        _refuse(_copied_runs(pull_request_jobs=jobs))

    message = str(refusal.value)
    assert f"run {PULL_REQUEST_RUN}" in message
    assert repr(E2E_UBUNTU) in message
    assert "ubuntu-24.04" in message
    assert "ubuntu-latest" in message


def test_a_runs_on_that_resolves_to_no_labels_is_refused():
    workflow = WORKFLOW.replace(
        "    runs-on: macos-latest\n    steps: []",
        "    runs-on: ${{ vars.RELEASE_RUNNER }}\n    steps: []",
    )

    with pytest.raises(UnresolvableRunnerLabelsError, match="'prerelease'"):
        _refuse(_copied_runs(pull_request_workflow=workflow))


def test_a_mac_vm_job_with_the_name_of_a_baseline_job_changes_no_label():
    jobs = [
        mac_vm_job_record(E2E_MACOS) if job.name == E2E_MACOS else job
        for job in _pull_request_jobs()
    ]

    _refuse(_copied_runs(pull_request_jobs=jobs))


MAC_VM = "Run unit tests (Mac VM)"
WORKFLOW_WITH_A_MAC_VM_JOB = f"""\
{WORKFLOW}\
  unit-mac-vm:
    name: {MAC_VM}
    runs-on: accelerator-mac-vm-${{{{ github.run_id }}}}-unit
    steps: []
"""


@pytest.mark.parametrize(
    ("main_workflow", "pull_request_workflow"),
    [
        (WORKFLOW, WORKFLOW_WITH_A_MAC_VM_JOB),
        (WORKFLOW_WITH_A_MAC_VM_JOB, WORKFLOW),
        (WORKFLOW_WITH_A_MAC_VM_JOB, WORKFLOW_WITH_A_MAC_VM_JOB),
    ],
    ids=["old baseline", "old run", "both new"],
)
def test_a_mac_vm_job_keeps_old_and_new_runs_comparable(
    main_workflow, pull_request_workflow
):
    _refuse(
        _copied_runs(
            main_workflow=main_workflow,
            pull_request_workflow=pull_request_workflow,
            pull_request_jobs=(
                *_pull_request_jobs(),
                mac_vm_job_record(MAC_VM),
            ),
        )
    )
