from dataclasses import replace
from datetime import UTC, datetime

import pytest

from tasks.shared.ci_timing.record import (
    AWAITING_APPROVAL,
    CiRunRecord,
    ExecutedTest,
    JobConclusion,
    NotReported,
    NotReportedReason,
    OperatingSystem,
    Reported,
    RunEvent,
    RustCache,
    RustCacheRestore,
)
from tasks.shared.ci_timing.workflow_commit import WorkflowCommitSource
from tests.unit.tasks.shared.baseline_inventory.saved_runs import (
    SavedHolder,
    SavedJob,
    SavedRun,
    SavedStep,
    SavedTask,
    recorded,
)
from tests.unit.tasks.shared.ci_timing.doubles import runner_output

HEAD = "e" * 40
MERGE = "f" * 40
WORKFLOW = """\
name: Main
on:
  push:
  pull_request:
jobs:
  check-tasks:
    name: Check tasks (${{ matrix.os }})
    runs-on: ${{ matrix.os }}
    strategy:
      matrix:
        os: [ubuntu-latest, macos-latest]
    steps:
      - name: Run unit tests
        run: mise run test:unit
  prerelease:
    name: Create prerelease
    runs-on: macos-latest
    needs: check-tasks
    concurrency:
      group: accelerator-release
    steps:
      - run: mise run prerelease:prepare
"""
UNIT_TESTS = SavedStep(
    "Run unit tests",
    command="mise run test:unit",
    tasks=(
        SavedTask("build:cli"),
        SavedTask(
            "test:unit:tasks", output=runner_output("pytest-verbose.txt")
        ),
    ),
)
PULL_REQUEST_TESTS = (
    ExecutedTest(pass_label=None, name="test_lane.py::test_a_passing_test[1]"),
    ExecutedTest(pass_label=None, name="test_lane.py::test_a_passing_test[2]"),
    ExecutedTest(pass_label=None, name="test_lane.py::test_a_failing_test"),
)


def _run(**overrides) -> SavedRun:
    fields = {
        "run_id": 41,
        "event": "push",
        "head_sha": HEAD,
        "created_at": "2026-12-18T10:00:00Z",
        "run_started_at": "2026-12-18T10:00:00Z",
        "workflow": WORKFLOW,
        "jobs": (
            SavedJob(
                1,
                "Check tasks (ubuntu-latest)",
                labels=("ubuntu-latest",),
                cpus=4,
                steps=(SavedStep("Set up job"), UNIT_TESTS),
                created_at="2026-12-18T10:00:05Z",
            ),
            SavedJob(
                2,
                "Check tasks (macos-latest)",
                labels=("macos-latest",),
                cpus=3,
                steps=(SavedStep("Set up job"), UNIT_TESTS),
                created_at="2026-12-18T10:00:05Z",
            ),
            SavedJob(
                3,
                "Create prerelease",
                labels=("macos-latest",),
                cpus=5,
                steps=(
                    SavedStep(
                        "Run mise run prerelease:prepare",
                        command="mise run prerelease:prepare",
                        tasks=(SavedTask("prerelease:prepare"),),
                    ),
                ),
                created_at="2026-12-18T10:20:00Z",
                started_at="2026-12-18T10:50:00Z",
                holders=(
                    SavedHolder(
                        run_id=40,
                        job_id=30,
                        name="Create prerelease",
                        started_at="2026-12-18T10:05:00Z",
                        completed_at="2026-12-18T10:45:00Z",
                    ),
                ),
            ),
        ),
    }
    return SavedRun(**(fields | overrides))


@pytest.fixture(scope="module")
def record(tmp_path_factory) -> CiRunRecord:
    return recorded(_run(), tmp_path_factory.mktemp("copies"))


def test_the_run_is_read_as_saved(record):
    assert (record.run_id, record.attempt) == (41, 1)
    assert record.event is RunEvent.PUSH
    assert record.head_sha == HEAD
    assert record.created_at == datetime(2026, 12, 18, 10, tzinfo=UTC)
    assert record.workflow_commit == HEAD


def test_each_job_is_read_with_its_os_and_cpus(record):
    assert [
        (job.name, job.os, job.cpu_count, job.conclusion) for job in record.jobs
    ] == [
        (
            "Check tasks (ubuntu-latest)",
            Reported(value=OperatingSystem.UBUNTU),
            Reported(value=4),
            Reported(value=JobConclusion.SUCCESS),
        ),
        (
            "Check tasks (macos-latest)",
            Reported(value=OperatingSystem.MACOS),
            Reported(value=3),
            Reported(value=JobConclusion.SUCCESS),
        ),
        (
            "Create prerelease",
            Reported(value=OperatingSystem.MACOS),
            Reported(value=5),
            Reported(value=JobConclusion.SUCCESS),
        ),
    ]


def test_each_task_is_read_under_the_step_that_ran_it(record):
    tasks = record.jobs[0].tasks

    assert isinstance(tasks, Reported)
    assert [(task.name, task.step) for task in tasks.value] == [
        ("build:cli", "Run unit tests"),
        ("test:unit:tasks", "Run unit tests"),
    ]


def test_each_lane_is_read_with_the_tests_its_runner_named(record):
    lanes = record.jobs[1].lanes

    assert isinstance(lanes, Reported)
    [lane] = lanes.value
    assert lane.leaf == "test:unit:tasks"
    assert lane.identities == Reported(value=PULL_REQUEST_TESTS)
    assert lane.count == Reported(value=3)
    assert lane.runner_reported_run == Reported(value=3)


def test_each_step_is_read_with_its_command(record):
    assert [(step.name, step.command) for step in record.jobs[0].steps] == [
        (
            "Set up job",
            NotReported(reason=NotReportedReason.GITHUB_SUPPLIED_STEP),
        ),
        ("Run unit tests", Reported(value="mise run test:unit")),
    ]


def test_a_release_lock_wait_is_read_from_the_holder_lookups(record):
    split = record.jobs[2].queue_split

    assert isinstance(split, Reported)
    assert split.value.holder_job_id == 30
    assert split.value.lock_wait_seconds == 25 * 60
    assert split.value.runner_queue_seconds == 5 * 60


def test_a_pull_request_run_is_read_at_its_merge_commit(tmp_path):
    record = recorded(_run(event="pull_request", merge_sha=MERGE), tmp_path)

    assert record.event is RunEvent.PULL_REQUEST
    assert record.workflow_commit == MERGE
    assert record.workflow_commit_source is WorkflowCommitSource.MERGE_COMMIT


def test_a_later_attempt_is_read_with_its_start(tmp_path):
    record = recorded(
        _run(attempt=2, run_started_at="2026-12-18T12:00:00Z"), tmp_path
    )

    assert record.attempt == 2
    assert record.attempt_started_at == datetime(2026, 12, 18, 12, tzinfo=UTC)


def test_a_job_that_did_not_run_is_read_as_skipped(tmp_path):
    jobs = (
        *_run().jobs[:2],
        SavedJob(3, "Create prerelease", labels=("macos-latest",), ran=False),
    )

    record = recorded(_run(jobs=jobs), tmp_path)

    assert record.jobs[2].conclusion == Reported(value=JobConclusion.SKIPPED)
    assert not record.jobs[2].ran


def test_a_job_awaiting_approval_is_read_as_awaiting_it(tmp_path):
    jobs = (
        *_run().jobs[:2],
        SavedJob(
            3,
            "Create prerelease",
            labels=("macos-latest",),
            ran=False,
            awaiting_approval=True,
        ),
    )

    record = recorded(_run(jobs=jobs), tmp_path)

    assert record.jobs[2].conclusion == AWAITING_APPROVAL
    assert (
        record.jobs[0].tasks == recorded(_run(), tmp_path / "all").jobs[0].tasks
    )


def test_a_job_cancelled_before_it_ran_is_read_as_cancelled(tmp_path):
    jobs = (
        *_run().jobs[:2],
        SavedJob(
            3,
            "Create prerelease",
            labels=("macos-latest",),
            ran=False,
            conclusion="cancelled",
        ),
    )

    record = recorded(_run(jobs=jobs), tmp_path)

    assert record.jobs[2].conclusion == Reported(value=JobConclusion.CANCELLED)
    assert not record.jobs[2].ran


def test_a_run_with_a_failed_job_is_read_as_failed(tmp_path):
    ubuntu, macos, prerelease = _run().jobs
    jobs = (ubuntu, replace(macos, conclusion="failure"), prerelease)

    record = recorded(_run(jobs=jobs), tmp_path)

    assert record.conclusion == Reported(value=JobConclusion.FAILURE)


def test_a_steps_own_log_lines_are_read_as_its_rust_cache(tmp_path):
    cache_step = SavedStep(
        "Cache cargo build",
        command="Swatinem/rust-cache@v2",
        log=(
            "Cache Key:",
            "  v0-rust-a",
            'Restored from cache key "v0-rust-b" full match: false.',
            "... Saving cache ...",
        ),
    )
    jobs = (
        SavedJob(
            1,
            "Check tasks (ubuntu-latest)",
            cpus=4,
            steps=(cache_step, UNIT_TESTS),
        ),
    )

    record = recorded(_run(jobs=jobs), tmp_path)

    assert record.jobs[0].rust_cache == Reported(
        value=RustCache(
            restores=(
                RustCacheRestore(
                    key="v0-rust-a", restored_from="v0-rust-b", full_match=False
                ),
            ),
            saved=True,
        )
    )
