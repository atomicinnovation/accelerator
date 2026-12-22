"""A run's record, built from nothing but its saved copy.

``copies/pull-request/`` is run 49881498629's attempt 1, saved by
``mise run measure:ci-run -- 49881498629/1``: ``attempt.json`` and the
workflow file as saved, ``jobs/page-1.json`` cut to five of its jobs, and
trimmed excerpts of three of their logs under ``logs/attempt-1/`` keeping
each step's opening line, the checkout's commit lines, the CPU-count line,
each mise task's command, ``Finished in`` and failure lines,
``test:unit:vcs``'s test and summary lines, and rust-cache's ``Cache Key:``,
``Restored from cache key`` and ``Cache up-to-date.`` lines.

``copies/main/`` is run 48501144593's attempt 1, saved the same way: its jobs
cut to five, around the prerelease job that waited on the release lock, the
first lines of four logs, and its holder lookup with the runs page and each
kept run's jobs cut to the release jobs and ``CI passed``.
``copies/experiment/`` is a hand-made run of another workflow file.
"""

import dataclasses
from datetime import UTC, datetime
from typing import ClassVar

import pytest

from tasks.shared.build_measurement.timeline import TaskOutcome
from tasks.shared.ci_timing.api_resources import ApiJob
from tasks.shared.ci_timing.copy_source import CopySource
from tasks.shared.ci_timing.errors import UnknownApiValueError
from tasks.shared.ci_timing.read_path import record_for
from tasks.shared.ci_timing.reading import job_record, read_run
from tasks.shared.ci_timing.record import (
    CiRunRecord,
    CriticalPath,
    ExecutedTest,
    FailureAttribution,
    JobConclusion,
    JobRecord,
    LaneRecord,
    MainCriticalPath,
    NonQualifyingKind,
    NonQualifyingReason,
    NotReported,
    NotReportedReason,
    OperatingSystem,
    PullRequestCriticalPath,
    Qualification,
    QueueSplit,
    Reported,
    RunEvent,
    RustCache,
    RustCacheRestore,
    StepRecord,
    TaskRecord,
    Unmatched,
    WorkflowCriticalPath,
    record_text,
)
from tasks.shared.ci_timing.run_copy import JobRun, RunCopy, fetch_run_copy
from tasks.shared.ci_timing.run_reference import RunAddress, RunReference
from tasks.shared.ci_timing.workflow import Workflow
from tasks.shared.ci_timing.workflow_commit import WorkflowCommitSource
from tasks.shared.paths import REPO_ROOT
from tests.unit.tasks.shared.ci_timing.doubles import (
    GROUP_WORKFLOW,
    HEAD_SHA,
    REPOSITORY,
    RUN_ID,
    SIGNATURES,
    WORKFLOW,
    FixtureRun,
    RecordedTransport,
    api_job,
    api_step,
    awaiting_approval_job,
    carried_over_job,
    checkout_log,
    saved_fixture_copy,
)

UNIT_UBUNTU = "Run unit tests (ubuntu-latest)"
INTEGRATION_MACOS = "Run integration tests (macos-latest)"
NOT_RUN = NotReported(reason=NotReportedReason.JOB_DID_NOT_RUN)


@pytest.fixture(scope="module")
def copy(tmp_path_factory):
    return saved_fixture_copy("pull-request", tmp_path_factory.mktemp("copies"))


@pytest.fixture(scope="module")
def jobs(copy) -> dict[str, JobRecord]:
    return {job.name: job for job in read_run(copy, SIGNATURES).jobs}


def _tasks(job: JobRecord) -> dict[tuple[str, str], TaskRecord]:
    assert isinstance(job.tasks, Reported)
    return {(task.step, task.name): task for task in job.tasks.value}


def test_the_run_is_described_as_its_copy_records_it(copy):
    record = read_run(copy, SIGNATURES)

    assert (
        record.repository,
        record.run_id,
        record.attempt,
        record.workflow_path,
        record.workflow_commit,
        record.workflow_commit_source,
        record.head_sha,
        record.event,
        record.created_at,
        record.attempt_started_at,
        record.conclusion,
    ) == (
        "atomicinnovation/accelerator",
        49881498629,
        1,
        ".github/workflows/main.yml",
        "f5eb83afb5397c85ec7d6652f05bb9d11f2eb2d6",
        WorkflowCommitSource.MERGE_COMMIT,
        "bc81a3e86374322468e5ec44e01ee990f8dae193",
        RunEvent.PULL_REQUEST,
        datetime(2026, 12, 16, 19, 12, 47, tzinfo=UTC),
        datetime(2026, 12, 16, 19, 12, 47, tzinfo=UTC),
        Reported(value=JobConclusion.SUCCESS),
    )


def test_every_job_is_recorded_in_the_order_github_lists_it(jobs):
    assert list(jobs) == [
        UNIT_UBUNTU,
        INTEGRATION_MACOS,
        "Check measurement harness",
        "CI passed",
        "Create prerelease",
    ]


def test_a_job_that_ran_records_its_runner_and_times(jobs):
    integration = jobs[INTEGRATION_MACOS]

    assert (
        integration.job_id,
        integration.os,
        integration.runner_labels,
        integration.cpu_count,
        integration.queue_seconds,
        integration.execution_seconds,
        integration.conclusion,
    ) == (
        153718138276,
        Reported(value=OperatingSystem.MACOS),
        ("macos-latest",),
        Reported(value=3),
        Reported(value=303.0),
        Reported(value=1999.0),
        Reported(value=JobConclusion.SUCCESS),
    )


def test_a_job_without_the_cpu_count_line_does_not_report_one(jobs):
    unit = jobs[UNIT_UBUNTU]

    assert unit.os == Reported(value=OperatingSystem.UBUNTU)
    assert unit.cpu_count == NotReported(
        reason=NotReportedReason.NO_CPU_COUNT_LINE
    )


def test_each_step_records_its_name_command_and_execution(jobs):
    steps = {step.name: step for step in jobs[UNIT_UBUNTU].steps}

    assert steps["Set up job"] == StepRecord(
        name="Set up job",
        command=NotReported(reason=NotReportedReason.GITHUB_SUPPLIED_STEP),
        execution_seconds=Reported(value=4.0),
    )
    assert steps["Run unit tests"].command == Reported(
        value="mise run test:unit"
    )
    assert steps["Run unit tests"].execution_seconds == Reported(value=455.0)
    assert list(steps)[-1] == "Complete job"


def test_a_skipped_step_records_no_execution(jobs):
    zsh = next(
        step
        for step in jobs[INTEGRATION_MACOS].steps
        if step.name == "Install zsh"
    )

    assert zsh.execution_seconds == NotReported(
        reason=NotReportedReason.STEP_DID_NOT_RUN
    )


def test_each_task_records_the_step_that_ran_it(jobs):
    tasks = _tasks(jobs[UNIT_UBUNTU])

    assert tasks["Run unit tests", "test:unit:cli"] == TaskRecord(
        name="test:unit:cli",
        step="Run unit tests",
        finished_in_seconds=Reported(value=402.41),
        outcome=TaskOutcome.SUCCEEDED,
        third_party_crates=0,
        cargo_builds=(),
    )


def test_a_task_two_steps_ran_is_recorded_for_each(jobs):
    tasks = _tasks(jobs[INTEGRATION_MACOS])

    assert tasks[
        "Report the runner's CPU counts", "deps:install:python"
    ].finished_in_seconds == NotReported(
        reason=NotReportedReason.NO_FINISHED_IN_LINE
    )
    assert tasks[
        "Run integration tests", "deps:install:python"
    ].finished_in_seconds == Reported(value=2.03)


def test_each_lane_a_job_ran_records_the_tests_its_runner_named(jobs):
    ran = jobs[UNIT_UBUNTU].lanes
    assert isinstance(ran, Reported)
    lanes = {lane.leaf: lane for lane in ran.value}

    assert set(lanes) == {
        "test:unit:cli",
        "test:unit:design-automation",
        "test:unit:frontend",
        "test:unit:frontend-licenses",
        "test:unit:tasks",
        "test:unit:vcs",
        "test:unit:visualiser",
    }
    assert lanes["test:unit:vcs"] == LaneRecord(
        leaf="test:unit:vcs",
        identities=Reported(
            value=(
                ExecutedTest(
                    pass_label=None,
                    name="tests/unit/vcs/test_masks.py::"
                    "test_masks_toml_defines_every_named_category",
                ),
                ExecutedTest(
                    pass_label=None,
                    name="tests/unit/vcs/test_masks.py::"
                    "test_each_pattern_matches_its_positive_sample_and_not_"
                    "negative",
                ),
            )
        ),
        count=Reported(value=2),
        runner_reported_run=Reported(value=2),
    )


def test_a_skipped_job_records_nothing_it_would_have_measured(jobs):
    harness = jobs["Check measurement harness"]

    assert (
        harness.os,
        harness.runner_labels,
        harness.cpu_count,
        harness.queue_seconds,
        harness.execution_seconds,
        harness.conclusion,
        harness.steps,
        harness.tasks,
        harness.lanes,
    ) == (
        NotReported(reason=NotReportedReason.NO_OS_LABEL),
        (),
        NOT_RUN,
        NOT_RUN,
        NOT_RUN,
        Reported(value=JobConclusion.SKIPPED),
        (),
        NOT_RUN,
        NOT_RUN,
    )


@pytest.mark.parametrize(
    ("job", "key"),
    [
        (UNIT_UBUNTU, "v0-rust-test-unit-Linux-x64-b1c81373-0a1b5451"),
        (
            INTEGRATION_MACOS,
            "v0-rust-test-integration-Darwin-arm64-e4753c4d-b9c20090",
        ),
    ],
)
def test_each_job_records_its_rust_cache_restore_and_save(jobs, job, key):
    assert jobs[job].rust_cache == Reported(
        value=RustCache(
            restores=(
                RustCacheRestore(key=key, restored_from=key, full_match=True),
            ),
            saved=False,
        )
    )


def test_a_job_without_a_cache_step_reports_why(jobs):
    assert jobs["CI passed"].rust_cache == NotReported(
        reason=NotReportedReason.NO_CACHE_STEP
    )
    assert jobs["Check measurement harness"].rust_cache == NOT_RUN


def test_the_run_names_the_signatures_its_failures_were_matched_with(copy):
    assert read_run(copy, SIGNATURES).signatures == SIGNATURES.source


def test_a_job_that_did_not_fail_records_no_failure(jobs):
    assert {job.failure for job in jobs.values()} == {None}


def test_a_green_run_lacking_required_jobs_names_only_those_jobs(copy):
    assert read_run(copy, SIGNATURES).qualification == Qualification(
        qualifying=False,
        reasons=tuple(
            NonQualifyingReason(
                kind=NonQualifyingKind.REQUIRED_JOB_DID_NOT_COMPLETE, job=job
            )
            for job in (
                "Check architecture",
                "Check build system",
                "Check cli",
                "Check documentation site",
                "Check supply chain",
                "Check third-party attribution",
                "Check visualiser frontend",
                "Check visualiser server",
                "Run E2E tests (macos-latest)",
                "Run E2E tests (ubuntu-latest)",
                "Run visual regression tests",
            )
        ),
    )


def test_a_skipped_job_with_a_label_records_its_os(jobs):
    assert jobs["Create prerelease"].os == Reported(value=OperatingSystem.MACOS)


class TestJobRecord:
    WORKFLOW_JOB = Workflow.parse(WORKFLOW.decode()).job_named("Check cli")

    def _job(self, **fields) -> ApiJob:
        fields.setdefault(
            "steps",
            [
                api_step(
                    1,
                    "Set up job",
                    "2026-12-16T17:15:04Z",
                    "2026-12-16T17:15:06Z",
                )
            ],
        )
        return ApiJob.from_api(
            api_job(
                3,
                "Check cli",
                created_at="2026-12-16T17:14:59Z",
                started_at="2026-12-16T17:15:04Z",
                completed_at="2026-12-16T17:16:04Z",
                **fields,
            )
        )

    def _record(self, job: ApiJob, log: str | None = "") -> JobRecord:
        return job_record(
            job, JobRun(job, log), self.WORKFLOW_JOB, None, SIGNATURES
        )

    def test_a_timed_out_job_is_read(self):
        record = self._record(self._job(conclusion="timed_out"))

        assert record.conclusion == Reported(value=JobConclusion.TIMED_OUT)

    def test_an_unknown_conclusion_is_refused_naming_it(self):
        with pytest.raises(UnknownApiValueError, match="'exploded'"):
            self._record(self._job(conclusion="exploded"))

    @pytest.mark.parametrize(
        ("labels", "os"),
        [
            (["macos-15-intel"], OperatingSystem.MACOS_INTEL),
            (["macos-latest"], OperatingSystem.MACOS),
            (["ubuntu-24.04-arm"], OperatingSystem.UBUNTU),
            (["self-hosted", "linux"], None),
        ],
    )
    def test_the_os_comes_from_the_runner_labels(self, labels, os):
        record = self._record(self._job(labels=labels))

        assert record.os == (
            NotReported(reason=NotReportedReason.NO_OS_LABEL)
            if os is None
            else Reported(value=os)
        )

    def test_a_job_whose_log_is_missing_reports_nothing_its_log_holds(self):
        record = self._record(self._job(), log=None)

        no_log = NotReported(reason=NotReportedReason.NO_JOB_LOG)
        assert (
            record.cpu_count,
            record.rust_cache,
            record.tasks,
            record.lanes,
        ) == (no_log, no_log, no_log, no_log)
        assert record.execution_seconds == Reported(value=60.0)

    def test_a_failed_job_records_its_failure(self):
        job = self._job(
            conclusion="failure",
            steps=[
                api_step(
                    1,
                    "Set up job",
                    "2026-12-16T17:15:04Z",
                    "2026-12-16T17:15:06Z",
                    conclusion="failure",
                )
            ],
        )

        record = self._record(
            job,
            "2026-12-16T17:15:05.1Z preparing\n"
            "2026-12-16T17:15:05.2Z ##[error]No runner image\n",
        )

        assert record.failure == Reported(
            value=FailureAttribution(
                step=Reported(value="Set up job"),
                task=None,
                test=None,
                cause=Unmatched(
                    error_lines=("##[error]No runner image",),
                    lines_before=("preparing",),
                ),
            )
        )

    def test_a_failed_job_whose_log_is_missing_reports_why(self):
        record = self._record(self._job(conclusion="failure"), log=None)

        assert record.failure == NotReported(
            reason=NotReportedReason.NO_JOB_LOG
        )

    def test_a_carried_over_job_is_timed_as_the_job_it_copies(self):
        origin = self._job()
        carried = dataclasses.replace(
            origin,
            job_id=13,
            run_attempt=2,
            created_at=datetime(2026, 12, 16, 17, 44, 39, tzinfo=UTC),
        )

        record = job_record(
            carried, JobRun(origin, ""), self.WORKFLOW_JOB, None, SIGNATURES
        )

        assert record.job_id == 13
        assert record.queue_seconds == Reported(value=5.0)

    def test_a_carried_over_job_without_its_origin_reports_why(self):
        missing = NotReported(reason=NotReportedReason.NO_CARRIED_OVER_ORIGIN)

        record = job_record(
            self._job(), missing, self.WORKFLOW_JOB, None, SIGNATURES
        )

        assert (
            record.cpu_count,
            record.rust_cache,
            record.queue_seconds,
            record.execution_seconds,
            record.tasks,
            record.lanes,
        ) == (missing, missing, missing, missing, missing, missing)
        assert record.steps[0].execution_seconds == Reported(value=2.0)


def test_a_pull_request_run_records_its_path_to_ci_passed(copy):
    assert read_run(copy, SIGNATURES).critical_path == PullRequestCriticalPath(
        path=Reported(
            value=CriticalPath(
                jobs=(INTEGRATION_MACOS, "CI passed"),
                execution_seconds=1999.0 + 3.0,
                runner_queue_seconds=303.0 + 3.0,
                lock_wait_seconds=0.0,
            )
        ),
        wall_to_ci_passed_seconds=Reported(value=38 * 60 + 37.0),
    )


def test_a_skipped_job_in_a_group_waited_on_nothing(jobs):
    assert jobs["Create prerelease"].queue_split is None


def test_a_job_outside_any_group_has_no_queue_split(jobs):
    assert jobs[UNIT_UBUNTU].queue_split is None


class TestAMainRun:
    @pytest.fixture(scope="class")
    def record(self, tmp_path_factory):
        return read_run(
            saved_fixture_copy("main", tmp_path_factory.mktemp("copies")),
            SIGNATURES,
        )

    def test_the_prerelease_waited_on_the_previous_release(self, record):
        prerelease = next(
            job for job in record.jobs if job.name == "Create prerelease"
        )

        assert prerelease.queue_split == Reported(
            value=QueueSplit(
                holder_job_id=149009682350,
                lock_wait_seconds=86 * 60 + 24.0,
                runner_queue_seconds=5 * 60 + 3.0,
            )
        )

    def test_the_run_records_its_walls_and_path_to_prerelease(self, record):
        critical_path = record.critical_path

        assert isinstance(critical_path, MainCriticalPath)
        assert critical_path.wall_to_gate_seconds == Reported(
            value=35 * 60 + 15.0
        )
        assert critical_path.wall_to_prerelease_seconds == Reported(
            value=3 * 3600 + 51 * 60 + 7.0
        )
        assert critical_path.path == Reported(
            value=CriticalPath(
                jobs=(INTEGRATION_MACOS, "Create prerelease"),
                execution_seconds=(30 * 60 + 28.0) + (1 * 3600 + 44 * 60 + 25),
                runner_queue_seconds=(4 * 60 + 46.0) + (5 * 60 + 3),
                lock_wait_seconds=86 * 60 + 24.0,
            )
        )


def test_another_workflows_path_ends_at_its_last_job(tmp_path):
    record = read_run(saved_fixture_copy("experiment", tmp_path), SIGNATURES)

    assert record.workflow_path == ".github/workflows/experiment.yml"
    assert record.critical_path == WorkflowCriticalPath(
        path=Reported(
            value=CriticalPath(
                jobs=("Build", "Measure"),
                execution_seconds=600.0 + 2400.0,
                runner_queue_seconds=4.0 + 60.0,
                lock_wait_seconds=0.0,
            )
        )
    )
    assert NonQualifyingKind.NO_REQUIRED_CHECKS_GATE in {
        reason.kind for reason in record.qualification.reasons
    }


def test_a_carried_over_group_job_without_its_origin_reports_why(tmp_path):
    origin = api_job(9, "Create prerelease", started_at="2026-12-16T17:20:00Z")
    run = FixtureRun(
        event="push",
        attempt=2,
        pages=(
            (
                api_job(2, "Check cli", run_attempt=2),
                carried_over_job(31, "Create prerelease", origin=origin),
            ),
        ),
        all_pages=((api_job(1, "Check cli"),),),
        archives={2: {"0_Check cli.txt": checkout_log()}},
        workflows={HEAD_SHA: GROUP_WORKFLOW},
    )
    address = RunAddress(REPOSITORY, RUN_ID, 2)
    source = CopySource(tmp_path, writable=True)
    fetch_run_copy(
        address, run.transport(), source.attempt_directory(RUN_ID, 2)
    )

    record = read_run(RunCopy.open(address, source), SIGNATURES)

    assert record.jobs[1].queue_split == NotReported(
        reason=NotReportedReason.NO_CARRIED_OVER_ORIGIN
    )


class TestARunAwaitingApproval:
    AWAITING_APPROVAL = NotReported(reason=NotReportedReason.AWAITING_APPROVAL)

    @pytest.fixture
    def record(self, tmp_path):
        run = FixtureRun(
            status="waiting",
            pages=(
                (
                    api_job(1, "Check cli"),
                    awaiting_approval_job(2, "Release"),
                ),
            ),
            archives={},
            job_logs={1: checkout_log()},
        )
        address = RunAddress(REPOSITORY, RUN_ID, 1)
        source = CopySource(tmp_path, writable=True)
        fetch_run_copy(
            address, run.transport(), source.attempt_directory(RUN_ID, 1)
        )
        preserved = CopySource(tmp_path, writable=False)
        return read_run(RunCopy.open(address, preserved), SIGNATURES)

    def test_the_run_is_provisional_with_no_conclusion(self, record):
        assert record.provisional
        assert record.conclusion == self.AWAITING_APPROVAL

    def test_a_completed_run_is_not_provisional(self, copy):
        assert not read_run(copy, SIGNATURES).provisional

    def test_the_job_awaiting_approval_reports_nothing_it_would_measure(
        self, record
    ):
        release = record.jobs[1]

        assert (
            release.conclusion,
            release.queue_seconds,
            release.execution_seconds,
            release.cpu_count,
        ) == (self.AWAITING_APPROVAL,) * 4
        assert not release.ran

    def test_the_jobs_that_finished_are_read_in_full(self, record):
        check_cli = record.jobs[0]

        assert check_cli.conclusion == Reported(value=JobConclusion.SUCCESS)
        assert check_cli.ran

    def test_it_does_not_qualify_for_awaiting_approval_not_for_red(
        self, record
    ):
        kinds = {reason.kind for reason in record.qualification.reasons}

        assert NonQualifyingKind.AWAITING_APPROVAL in kinds
        assert NonQualifyingKind.RED_RESULT not in kinds


class TestAMainRunAwaitingItsReleaseApproval:
    WORKFLOW = b"""\
on: push
jobs:
  check-cli:
    name: Check cli
    runs-on: ubuntu-latest
  prerelease:
    name: Create prerelease
    runs-on: macos-latest
    needs: check-cli
  ci-passed:
    name: CI passed
    runs-on: ubuntu-latest
    needs: check-cli
  approve-release:
    name: Approve release
    runs-on: ubuntu-latest
    needs: prerelease
  release:
    name: Create release
    runs-on: macos-latest
    needs: approve-release
"""
    PRERELEASE_LOG = "2026-12-16T17:16:00.0000000Z logical CPUs (psutil): 3\n"
    CHECK_CLI = api_job(
        1,
        "Check cli",
        started_at="2026-12-16T17:15:00Z",
        completed_at="2026-12-16T17:16:00Z",
    )
    PRERELEASE = api_job(
        2,
        "Create prerelease",
        labels=("macos-latest",),
        started_at="2026-12-16T17:16:00Z",
        completed_at="2026-12-16T17:19:00Z",
    )
    GATE = api_job(
        3,
        "CI passed",
        started_at="2026-12-16T17:16:00Z",
        completed_at="2026-12-16T17:16:10Z",
    )
    FINISHED = (CHECK_CLI, PRERELEASE, GATE)
    FINISHED_LOGS: ClassVar[dict[str, str]] = {
        "0_Check cli.txt": checkout_log(),
        "1_Create prerelease.txt": PRERELEASE_LOG,
        "2_CI passed.txt": checkout_log(),
    }

    @classmethod
    def _waiting(cls) -> FixtureRun:
        return FixtureRun(
            event="push",
            status="waiting",
            pages=(
                (*cls.FINISHED, awaiting_approval_job(4, "Approve release")),
            ),
            archives={},
            job_logs={
                1: checkout_log(),
                2: cls.PRERELEASE_LOG,
                3: checkout_log(),
            },
            workflows={HEAD_SHA: cls.WORKFLOW},
        )

    @classmethod
    def _completed(
        cls, conclusion: str, approval: str, release: str
    ) -> FixtureRun:
        release_ran = release != "skipped"
        return FixtureRun(
            event="push",
            conclusion=conclusion,
            pages=(
                (
                    *cls.FINISHED,
                    api_job(
                        4,
                        "Approve release",
                        conclusion=approval,
                        started_at="2026-12-16T17:19:00Z",
                        completed_at="2026-12-16T18:19:00Z",
                    ),
                    api_job(
                        5,
                        "Create release",
                        conclusion=release,
                        labels=("macos-latest",),
                        runner_name="GitHub Actions 5" if release_ran else None,
                        started_at="2026-12-16T18:19:00Z",
                        completed_at="2026-12-16T18:29:00Z",
                    ),
                ),
            ),
            archives={
                1: cls.FINISHED_LOGS
                | {"3_Approve release.txt": checkout_log()}
                | (
                    {"4_Create release.txt": cls.PRERELEASE_LOG}
                    if release_ran
                    else {}
                )
            },
            workflows={HEAD_SHA: cls.WORKFLOW},
        )

    @staticmethod
    def _read(run: FixtureRun, root) -> CiRunRecord:
        address = RunAddress(REPOSITORY, RUN_ID, 1)
        source = CopySource(root, writable=True)
        fetch_run_copy(
            address, run.transport(), source.attempt_directory(RUN_ID, 1)
        )
        return read_run(RunCopy.open(address, source), SIGNATURES)

    def test_the_evidence_copy_awaiting_approval_qualifies(self):
        layout_v1 = CopySource(
            REPO_ROOT / "tests/unit/tasks/fixtures/ci-timing/layout-v1",
            writable=False,
        )
        address = RunAddress("atomicinnovation/accelerator", 50686327383, 1)

        record = read_run(RunCopy.open(address, layout_v1), SIGNATURES)

        assert record.qualification == Qualification(
            qualifying=True, reasons=()
        )

    def test_the_approval_outcome_changes_neither_qualification_nor_main_path(
        self, tmp_path
    ):
        runs = {
            "waiting": self._waiting(),
            "rejected": self._completed("failure", "failure", "skipped"),
            "timed out": self._completed("failure", "timed_out", "skipped"),
            "released": self._completed("success", "success", "success"),
            "release failed": self._completed("failure", "success", "failure"),
        }

        records = {
            outcome: self._read(run, tmp_path / outcome)
            for outcome, run in runs.items()
        }

        waiting = records["waiting"]
        assert waiting.qualification == Qualification(
            qualifying=True, reasons=()
        )
        assert isinstance(waiting.critical_path, MainCriticalPath)
        for record in records.values():
            assert record.qualification == waiting.qualification
            assert record.critical_path == waiting.critical_path
        assert {
            outcome: record.conclusion for outcome, record in records.items()
        } == {
            "waiting": NotReported(reason=NotReportedReason.AWAITING_APPROVAL),
            "rejected": Reported(value=JobConclusion.FAILURE),
            "timed out": Reported(value=JobConclusion.FAILURE),
            "released": Reported(value=JobConclusion.SUCCESS),
            "release failed": Reported(value=JobConclusion.FAILURE),
        }

    def test_an_online_read_of_a_main_run_rebuilds_byte_for_byte_offline(
        self, tmp_path
    ):
        source = CopySource(tmp_path / "ci", writable=True)
        reference = RunReference(RUN_ID, 1)
        fetched = record_for(
            REPOSITORY,
            reference,
            self._waiting().transport(),
            source,
            offline=False,
            signatures=SIGNATURES,
        )
        transport = RecordedTransport()

        rebuilt = record_for(
            REPOSITORY,
            reference,
            transport,
            source,
            offline=True,
            signatures=SIGNATURES,
        )

        assert fetched.qualification.qualifying
        assert record_text(rebuilt) == record_text(fetched)
        assert transport.requests == []
