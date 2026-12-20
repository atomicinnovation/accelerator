from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from tasks.shared.ci_timing.api_resources import ApiJob, ApiStep
from tasks.shared.ci_timing.cpu_count import cpu_count
from tasks.shared.ci_timing.job_log import (
    LoggedStep,
    lines_by_step,
    read_job_log,
)
from tasks.shared.ci_timing.lanes import lanes_of
from tasks.shared.ci_timing.record import (
    CiRunRecord,
    JobConclusion,
    JobRecord,
    LaneRecord,
    NotReported,
    NotReportedReason,
    OperatingSystem,
    Reading,
    Reported,
    RunEvent,
    StepRecord,
    TaskRecord,
    api_value,
)
from tasks.shared.ci_timing.run_copy import JobRun, RunCopy
from tasks.shared.ci_timing.task_records import task_records
from tasks.shared.ci_timing.workflow import MappedStep, Workflow, WorkflowJob

_JOB_DID_NOT_RUN = NotReported(reason=NotReportedReason.JOB_DID_NOT_RUN)
_STEP_DID_NOT_RUN = NotReported(reason=NotReportedReason.STEP_DID_NOT_RUN)


def _operating_system(labels: Sequence[str]) -> Reading[OperatingSystem]:
    for label in labels:
        if label.startswith("ubuntu-"):
            return Reported(value=OperatingSystem.UBUNTU)
        if label.startswith("macos-"):
            return Reported(
                value=OperatingSystem.MACOS_INTEL
                if label.endswith("-intel")
                else OperatingSystem.MACOS
            )
    return NotReported(reason=NotReportedReason.NO_OS_LABEL)


def _seconds_between(
    start: datetime | None, end: datetime | None, absent: NotReported
) -> Reading[float]:
    if start is None or end is None:
        return absent
    return Reported(value=(end - start).total_seconds())


def _step_record(step: ApiStep, mapped: MappedStep) -> StepRecord:
    return StepRecord(
        name=step.name,
        command=mapped.command,
        execution_seconds=(
            _seconds_between(
                step.started_at, step.completed_at, _STEP_DID_NOT_RUN
            )
            if step.ran
            else _STEP_DID_NOT_RUN
        ),
    )


def _logged_step(
    step: ApiStep, mapped: MappedStep, job_started_at: datetime
) -> LoggedStep:
    def offset(instant: datetime | None) -> int:
        if instant is None:
            return 0
        return int((instant - job_started_at).total_seconds())

    return LoggedStep(
        name=step.name,
        ran=step.ran,
        started_at=offset(step.started_at),
        completed_at=offset(step.completed_at),
        opened_by=mapped.opened_by,
    )


@dataclass(frozen=True, slots=True)
class _LogReadings:
    cpu_count: Reading[int]
    tasks: tuple[TaskRecord, ...] = ()
    lanes: tuple[LaneRecord, ...] = ()


def _readings_of(
    log: str,
    ran_as: ApiJob,
    steps: Sequence[tuple[ApiStep, MappedStep]],
) -> _LogReadings:
    if ran_as.started_at is None:
        return _LogReadings(_JOB_DID_NOT_RUN)
    lines = read_job_log(log, ran_as.started_at)
    by_step = lines_by_step(
        lines,
        [
            _logged_step(step, mapped, ran_as.started_at)
            for step, mapped in steps
        ],
    )
    return _LogReadings(
        cpu_count(lines), task_records(by_step), lanes_of(lines)
    )


def job_record(
    job: ApiJob, run: JobRun | NotReported | None, workflow_job: WorkflowJob
) -> JobRecord:
    steps = tuple(
        zip(
            job.steps,
            workflow_job.map_steps(step.name for step in job.steps),
            strict=True,
        )
    )
    readings: _LogReadings
    queue: Reading[float]
    execution: Reading[float]
    match run:
        case None:
            readings = _LogReadings(_JOB_DID_NOT_RUN)
            queue = execution = _JOB_DID_NOT_RUN
        case NotReported():
            readings = _LogReadings(run)
            queue = execution = run
        case JobRun(ran_as=ran_as, log=log):
            queue = _seconds_between(
                ran_as.created_at, ran_as.started_at, _JOB_DID_NOT_RUN
            )
            execution = _seconds_between(
                ran_as.started_at, ran_as.completed_at, _JOB_DID_NOT_RUN
            )
            if log is None:
                readings = _LogReadings(
                    NotReported(reason=NotReportedReason.NO_JOB_LOG)
                )
            else:
                readings = _readings_of(log, ran_as, steps)
    return JobRecord(
        job_id=job.job_id,
        name=job.name,
        os=_operating_system(job.labels),
        runner_labels=job.labels,
        cpu_count=readings.cpu_count,
        queue_seconds=queue,
        execution_seconds=execution,
        conclusion=api_value(JobConclusion, "conclusion", job.conclusion),
        steps=tuple(_step_record(step, mapped) for step, mapped in steps),
        tasks=readings.tasks,
        lanes=readings.lanes,
    )


def read_run(copy: RunCopy) -> CiRunRecord:
    workflow = Workflow.parse(copy.workflow_text)
    attempt = copy.attempt
    return CiRunRecord(
        repository=copy.manifest.repository,
        run_id=attempt.run_id,
        attempt=attempt.attempt,
        workflow_path=attempt.workflow_path,
        workflow_commit=copy.manifest.workflow_commit,
        workflow_commit_source=copy.manifest.workflow_commit_source,
        head_sha=attempt.head_sha,
        event=api_value(RunEvent, "event", attempt.event),
        created_at=attempt.created_at,
        attempt_started_at=attempt.run_started_at,
        conclusion=api_value(JobConclusion, "conclusion", attempt.conclusion),
        jobs=tuple(
            job_record(job, copy.job_run(job), workflow.job_named(job.name))
            for job in copy.jobs
        ),
    )
