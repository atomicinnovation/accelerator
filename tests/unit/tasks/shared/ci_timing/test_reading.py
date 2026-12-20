"""A run's record, built from nothing but its saved copy.

``copies/pull-request/`` is run 49881498629's attempt 1, saved by
``mise run measure:ci-run -- 49881498629/1``: ``attempt.json`` and the
workflow file as saved, ``jobs/page-1.json`` cut to five of its jobs, and
trimmed excerpts of three of their logs under ``logs/attempt-1/`` keeping
each step's opening line, the checkout's commit lines, the CPU-count line and
each mise task's command, ``Finished in`` and failure lines, and
``test:unit:vcs``'s test and summary lines.
"""

import dataclasses
from datetime import UTC, datetime

import pytest

from tasks.shared.build_measurement.timeline import TaskOutcome
from tasks.shared.ci_timing.api_resources import ApiJob
from tasks.shared.ci_timing.errors import UnknownApiValueError
from tasks.shared.ci_timing.reading import job_record, read_run
from tasks.shared.ci_timing.record import (
    ExecutedTest,
    JobConclusion,
    JobRecord,
    LaneRecord,
    NotReported,
    NotReportedReason,
    OperatingSystem,
    Reported,
    RunEvent,
    StepRecord,
    TaskRecord,
)
from tasks.shared.ci_timing.run_copy import JobRun
from tasks.shared.ci_timing.workflow import Workflow
from tasks.shared.ci_timing.workflow_commit import WorkflowCommitSource
from tests.unit.tasks.shared.ci_timing.doubles import (
    WORKFLOW,
    api_job,
    api_step,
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
    return {job.name: job for job in read_run(copy).jobs}


def _tasks(job: JobRecord) -> dict[tuple[str, str], TaskRecord]:
    return {(task.step, task.name): task for task in job.tasks}


def test_the_run_is_described_as_its_copy_records_it(copy):
    record = read_run(copy)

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
        JobConclusion.SUCCESS,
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
        JobConclusion.SUCCESS,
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
    lanes = {lane.leaf: lane for lane in jobs[UNIT_UBUNTU].lanes}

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
        JobConclusion.SKIPPED,
        (),
        (),
        (),
    )


def test_a_skipped_job_with_a_label_records_its_os(jobs):
    assert jobs["Create prerelease"].os == Reported(value=OperatingSystem.MACOS)


class TestJobRecord:
    WORKFLOW_JOB = Workflow.parse(WORKFLOW.decode()).job_named("Check cli")

    def _job(self, **fields) -> ApiJob:
        return ApiJob.from_api(
            api_job(
                3,
                "Check cli",
                created_at="2026-12-16T17:14:59Z",
                started_at="2026-12-16T17:15:04Z",
                completed_at="2026-12-16T17:16:04Z",
                steps=[
                    api_step(
                        1,
                        "Set up job",
                        "2026-12-16T17:15:04Z",
                        "2026-12-16T17:15:06Z",
                    )
                ],
                **fields,
            )
        )

    def _record(self, job: ApiJob, log: str | None = "") -> JobRecord:
        return job_record(job, JobRun(job, log), self.WORKFLOW_JOB)

    def test_a_timed_out_job_is_read(self):
        record = self._record(self._job(conclusion="timed_out"))

        assert record.conclusion is JobConclusion.TIMED_OUT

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

    def test_a_job_whose_log_is_missing_reports_no_cpu_count(self):
        record = self._record(self._job(), log=None)

        assert record.cpu_count == NotReported(
            reason=NotReportedReason.NO_JOB_LOG
        )
        assert record.execution_seconds == Reported(value=60.0)

    def test_a_carried_over_job_is_timed_as_the_job_it_copies(self):
        origin = self._job()
        carried = dataclasses.replace(
            origin,
            job_id=13,
            run_attempt=2,
            created_at=datetime(2026, 12, 16, 17, 44, 39, tzinfo=UTC),
        )

        record = job_record(carried, JobRun(origin, ""), self.WORKFLOW_JOB)

        assert record.job_id == 13
        assert record.queue_seconds == Reported(value=5.0)

    def test_a_carried_over_job_without_its_origin_reports_why(self):
        missing = NotReported(reason=NotReportedReason.NO_CARRIED_OVER_ORIGIN)

        record = job_record(self._job(), missing, self.WORKFLOW_JOB)

        assert (
            record.cpu_count,
            record.queue_seconds,
            record.execution_seconds,
            record.tasks,
            record.lanes,
        ) == (missing, missing, missing, (), ())
        assert record.steps[0].execution_seconds == Reported(value=2.0)
