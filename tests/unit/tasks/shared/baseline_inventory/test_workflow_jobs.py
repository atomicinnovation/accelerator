import pytest

from tasks.shared.baseline_inventory.errors import (
    UnresolvableRunnerLabelsError,
)
from tasks.shared.baseline_inventory.workflow_jobs import (
    WorkflowJobSpec,
    WorkflowStepSpec,
    workflow_jobs,
)
from tasks.shared.ci_timing.errors import UnreadableRunnerOsError
from tasks.shared.ci_timing.record import OperatingSystem
from tasks.shared.ci_timing.workflow import Workflow

WORKFLOW = """\
name: Main
on:
  push:
  pull_request:
jobs:
  check-cli:
    name: Check cli
    runs-on: ubuntu-latest
    steps:
      - name: Checkout code
        uses: actions/checkout@9c091bb21b7c1c1d1991bb908d89e4e9dddfe3e0
      - name: Install acl
        if: runner.os == 'Linux'
        run: |
          sudo apt-get update
          sudo apt-get install --yes acl
      - run: mise run cli:check
  prerelease:
    name: Create prerelease
    if: github.event_name == 'push'
    needs: check-cli
    environment: publish
    runs-on: macos-latest
    steps:
      - run: mise run prerelease:prepare
  release:
    name: Create release
    needs: [check-cli, prerelease]
    runs-on: macos-15-intel
    steps: []
  deploy-docs:
    environment:
      name: github-pages
      url: ${{ steps.deployment.outputs.page_url }}
    runs-on: [self-hosted, ubuntu-24.04-arm]
    steps: []
  smoke-runtime:
    name: Smoke vendored runtime
    strategy:
      matrix:
        include:
          - platform: darwin-x64
            os: macos-15-intel
          - platform: linux-arm64
            os: ubuntu-24.04-arm
    runs-on: ${{ matrix.os }}
    steps: []
  check-measure-harness:
    name: Check measurement harness
    strategy:
      matrix:
        os: [ubuntu-latest, macos-latest]
    runs-on: ${{matrix.os}}
    steps: []
  test-e2e:
    name: Run E2E tests
    strategy:
      matrix:
        os: [ubuntu-latest, macos-latest]
    runs-on: ${{ matrix.os == 'ubuntu-latest' && 'ubuntu-24.04' || matrix.os }}
    steps: []
  unit-mac-vm:
    name: Run unit tests (Mac VM)
    runs-on: accelerator-mac-vm-${{ github.run_id }}-unit
    steps: []
  unit-in-capitals:
    runs-on: Accelerator-Mac-VM-${{ github.run_id }}-Unit
    steps: []
  unit-literal-mac-vm:
    runs-on: accelerator-mac-vm-7-unit
    steps: []
  unit-listed-mac-vm:
    runs-on: [self-hosted, accelerator-mac-vm-7-unit]
    steps: []
  unit-grouped-mac-vm:
    runs-on:
      group: macs
      labels: [accelerator-mac-vm-7-unit]
    steps: []
  unit-grouped-by-one-label:
    runs-on:
      labels: accelerator-mac-vm-7-unit
    steps: []
  unit-over-a-matrix:
    strategy:
      matrix:
        os: [macos-latest, accelerator-mac-vm-7-unit]
    runs-on: ${{ matrix.os }}
    steps: []
  unit-over-a-substituted-matrix:
    strategy:
      matrix:
        os: [ubuntu-latest, macos-latest]
    runs-on: >-
      ${{ matrix.os == 'macos-latest' && 'accelerator-mac-vm-7-unit'
      || matrix.os }}
    steps: []
  grouped-ubuntu:
    runs-on:
      group: large
      labels: ubuntu-latest
    steps: []
  other-mac-vm:
    runs-on: accelerator-mac-vm-${{ github.sha }}-unit
    steps: []
  self-hosted:
    runs-on: self-hosted
    steps: []
  no-os-axis:
    strategy:
      matrix:
        profile: [dev]
    runs-on: ${{ matrix.os }}
    steps: []
  by-runner-axis:
    strategy:
      matrix:
        runner: [ubuntu-latest]
    runs-on: ${{ matrix.runner }}
    steps: []
"""


@pytest.fixture(scope="module")
def jobs() -> dict[str, WorkflowJobSpec]:
    return {job.key: job for job in workflow_jobs(WORKFLOW)}


def test_each_job_is_read_with_its_instances_as_the_workflow_names_them(
    jobs,
):
    parsed = Workflow.parse(WORKFLOW)

    assert [(key, set(job.instance_names)) for key, job in jobs.items()] == [
        (job.key, set(job.instance_names)) for job in parsed.jobs
    ]


def test_a_job_is_read_with_its_condition_needs_and_environment(jobs):
    prerelease = jobs["prerelease"]

    assert prerelease.condition == "github.event_name == 'push'"
    assert prerelease.needs == ("check-cli",)
    assert prerelease.environment == "publish"


def test_a_job_with_none_has_no_condition_needs_or_environment(jobs):
    check_cli = jobs["check-cli"]

    assert check_cli.condition is None
    assert check_cli.needs == ()
    assert check_cli.environment is None


def test_a_job_needs_every_job_its_list_names(jobs):
    assert jobs["release"].needs == ("check-cli", "prerelease")


def test_an_environment_given_as_a_mapping_is_read_by_its_name(jobs):
    assert jobs["deploy-docs"].environment == "github-pages"


def test_each_step_is_read_with_its_name_condition_and_command(jobs):
    assert jobs["check-cli"].steps == (
        WorkflowStepSpec(
            display_name="Checkout code",
            condition=None,
            command="actions/checkout@9c091bb21b7c1c1d1991bb908d89e4e9dddfe3e0",
        ),
        WorkflowStepSpec(
            display_name="Install acl",
            condition="runner.os == 'Linux'",
            command="sudo apt-get update\nsudo apt-get install --yes acl",
        ),
        WorkflowStepSpec(
            display_name="Run mise run cli:check",
            condition=None,
            command="mise run cli:check",
        ),
    )


@pytest.mark.parametrize(
    ("key", "instance", "os"),
    [
        ("check-cli", "Check cli", OperatingSystem.UBUNTU),
        ("prerelease", "Create prerelease", OperatingSystem.MACOS),
        ("release", "Create release", OperatingSystem.MACOS_INTEL),
        ("deploy-docs", "deploy-docs", OperatingSystem.UBUNTU),
        (
            "smoke-runtime",
            "Smoke vendored runtime (darwin-x64, macos-15-intel)",
            OperatingSystem.MACOS_INTEL,
        ),
        (
            "smoke-runtime",
            "Smoke vendored runtime (linux-arm64, ubuntu-24.04-arm)",
            OperatingSystem.UBUNTU,
        ),
        (
            "check-measure-harness",
            "Check measurement harness (ubuntu-latest)",
            OperatingSystem.UBUNTU,
        ),
        (
            "check-measure-harness",
            "Check measurement harness (macos-latest)",
            OperatingSystem.MACOS,
        ),
        (
            "test-e2e",
            "Run E2E tests (ubuntu-latest)",
            OperatingSystem.UBUNTU,
        ),
        ("test-e2e", "Run E2E tests (macos-latest)", OperatingSystem.MACOS),
    ],
)
def test_an_instances_os_is_read_from_its_runs_on(jobs, key, instance, os):
    assert jobs[key].os_of(instance) is os


@pytest.mark.parametrize(
    ("key", "instance"),
    [
        ("self-hosted", "self-hosted"),
        ("no-os-axis", "no-os-axis (dev)"),
    ],
)
def test_a_runs_on_naming_no_os_is_refused_naming_the_job(jobs, key, instance):
    with pytest.raises(UnreadableRunnerOsError, match=f"'{key}'"):
        jobs[key].os_of(instance)


def test_an_instance_the_job_lacks_has_no_os(jobs):
    with pytest.raises(ValueError, match="'Deploy'"):
        jobs["check-cli"].os_of("Deploy")


@pytest.mark.parametrize(
    ("key", "instance", "labels"),
    [
        ("check-cli", "Check cli", ("ubuntu-latest",)),
        ("release", "Create release", ("macos-15-intel",)),
        ("deploy-docs", "deploy-docs", ("self-hosted", "ubuntu-24.04-arm")),
        (
            "smoke-runtime",
            "Smoke vendored runtime (darwin-x64, macos-15-intel)",
            ("macos-15-intel",),
        ),
        (
            "check-measure-harness",
            "Check measurement harness (macos-latest)",
            ("macos-latest",),
        ),
        ("test-e2e", "Run E2E tests (ubuntu-latest)", ("ubuntu-24.04",)),
        ("test-e2e", "Run E2E tests (macos-latest)", ("macos-latest",)),
    ],
)
def test_an_instances_labels_are_resolved_from_its_runs_on(
    jobs, key, instance, labels
):
    assert jobs[key].labels_of(instance) == labels


@pytest.mark.parametrize(
    ("key", "instance", "text"),
    [
        ("no-os-axis", "no-os-axis (dev)", "${{ matrix.os }}"),
        (
            "by-runner-axis",
            "by-runner-axis (ubuntu-latest)",
            "${{ matrix.runner }}",
        ),
    ],
    ids=["matrix os over no os axis", "another expression"],
)
def test_a_runs_on_that_resolves_to_no_labels_is_refused_naming_it(
    jobs, key, instance, text
):
    with pytest.raises(UnresolvableRunnerLabelsError) as refusal:
        jobs[key].labels_of(instance)

    assert f"'{key}'" in str(refusal.value)
    assert text in str(refusal.value)


def test_an_instance_the_job_lacks_has_no_labels(jobs):
    with pytest.raises(ValueError, match="'Deploy'"):
        jobs["check-cli"].labels_of("Deploy")


def test_an_os_is_read_as_before_from_a_runs_on_with_no_labels(jobs):
    with pytest.raises(UnreadableRunnerOsError, match="'by-runner-axis'"):
        jobs["by-runner-axis"].os_of("by-runner-axis (ubuntu-latest)")


def test_an_instance_runs_in_a_mac_vm_by_its_own_labels(jobs):
    assert [
        instance
        for job in jobs.values()
        for instance in job.instance_names
        if job.runs_in_a_mac_vm(instance)
    ] == [
        "Run unit tests (Mac VM)",
        "unit-in-capitals",
        "unit-literal-mac-vm",
        "unit-listed-mac-vm",
        "unit-grouped-mac-vm",
        "unit-grouped-by-one-label",
        "unit-over-a-matrix (accelerator-mac-vm-7-unit)",
        "unit-over-a-substituted-matrix (macos-latest)",
    ]


def test_an_os_is_read_from_the_labels_beside_a_group(jobs):
    os = jobs["grouped-ubuntu"].os_of("grouped-ubuntu")

    assert os is OperatingSystem.UBUNTU


def test_any_other_expression_in_the_mac_vm_label_is_still_refused(jobs):
    with pytest.raises(UnresolvableRunnerLabelsError, match=r"github\.sha"):
        jobs["other-mac-vm"].labels_of("other-mac-vm")
    with pytest.raises(UnreadableRunnerOsError, match="'other-mac-vm'"):
        jobs["other-mac-vm"].os_of("other-mac-vm")
