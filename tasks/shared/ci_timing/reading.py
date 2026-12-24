from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Self

from tasks.shared.ci_timing.api_resources import ApiJob, ApiStep
from tasks.shared.ci_timing.concurrency_wait import (
    WaitingJob,
    group_members,
    queue_split,
)
from tasks.shared.ci_timing.cpu_count import cpu_count
from tasks.shared.ci_timing.failures import Signatures, attribute_failure
from tasks.shared.ci_timing.job_graph import JobGraph, critical_path_record
from tasks.shared.ci_timing.job_log import (
    LoggedStep,
    lines_by_step,
    read_job_log,
)
from tasks.shared.ci_timing.lanes import lanes_of
from tasks.shared.ci_timing.probe_step import probe_step_seconds
from tasks.shared.ci_timing.qualification import (
    judgement_of,
    qualify,
    required_jobs,
)
from tasks.shared.ci_timing.record import (
    AWAITING_APPROVAL,
    CiRunRecord,
    FailureAttribution,
    JobConclusion,
    JobRecord,
    LaneRecord,
    NotReported,
    NotReportedReason,
    OperatingSystem,
    QueueSplit,
    Reading,
    Reported,
    RunEvent,
    RunnerSpeedReading,
    RustCache,
    StepRecord,
    TaskRecord,
    api_value,
)
from tasks.shared.ci_timing.run_copy import JobRun, RunCopy
from tasks.shared.ci_timing.runner_speed_line import runner_speed_reading
from tasks.shared.ci_timing.rust_cache import rust_cache
from tasks.shared.ci_timing.task_records import task_records
from tasks.shared.ci_timing.workflow import MappedStep, Workflow, WorkflowJob

_JOB_DID_NOT_RUN = NotReported(reason=NotReportedReason.JOB_DID_NOT_RUN)
_STEP_DID_NOT_RUN = NotReported(reason=NotReportedReason.STEP_DID_NOT_RUN)


def operating_system_of(labels: Sequence[str]) -> Reading[OperatingSystem]:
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


def _probe_free(
    execution: Reading[float], probe_seconds: float
) -> Reading[float]:
    if isinstance(execution, NotReported):
        return execution
    return Reported(value=execution.value - probe_seconds)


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
        failed=step.conclusion == JobConclusion.FAILURE,
    )


@dataclass(frozen=True, slots=True)
class _LogReadings:
    cpu_count: Reading[int]
    runner_speed: RunnerSpeedReading
    rust_cache: Reading[RustCache]
    failure: Reading[FailureAttribution]
    tasks: Reading[tuple[TaskRecord, ...]]
    lanes: Reading[tuple[LaneRecord, ...]]

    @classmethod
    def unreadable(cls, absent: NotReported) -> Self:
        return cls(
            cpu_count=absent,
            runner_speed=absent,
            rust_cache=absent,
            failure=absent,
            tasks=absent,
            lanes=absent,
        )


def _readings_of(
    log: str,
    ran_as: ApiJob,
    steps: Sequence[tuple[ApiStep, MappedStep]],
    signatures: Signatures,
) -> _LogReadings:
    if ran_as.started_at is None:
        return _LogReadings.unreadable(_JOB_DID_NOT_RUN)
    lines = read_job_log(log, ran_as.started_at)
    by_step = lines_by_step(
        lines,
        [
            _logged_step(step, mapped, ran_as.started_at)
            for step, mapped in steps
        ],
    )
    return _LogReadings(
        cpu_count(lines),
        runner_speed_reading(lines),
        rust_cache(lines),
        Reported(value=attribute_failure(by_step, signatures)),
        Reported(value=task_records(by_step)),
        Reported(value=lanes_of(lines)),
    )


def _conclusion(
    conclusion: str | None, *, awaiting_approval: bool
) -> Reading[JobConclusion]:
    if awaiting_approval:
        return AWAITING_APPROVAL
    return Reported(value=api_value(JobConclusion, "conclusion", conclusion))


def job_record(
    job: ApiJob,
    run: JobRun | NotReported | None,
    workflow_job: WorkflowJob,
    split: Reading[QueueSplit] | None,
    signatures: Signatures,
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
            readings = _LogReadings.unreadable(_JOB_DID_NOT_RUN)
            queue = execution = _JOB_DID_NOT_RUN
        case NotReported():
            readings = _LogReadings.unreadable(run)
            queue = execution = run
        case JobRun(ran_as=ran_as, log=log):
            queue = _seconds_between(
                ran_as.created_at, ran_as.started_at, _JOB_DID_NOT_RUN
            )
            execution = _probe_free(
                _seconds_between(
                    ran_as.started_at, ran_as.completed_at, _JOB_DID_NOT_RUN
                ),
                probe_step_seconds(ran_as, workflow_job),
            )
            if log is None:
                readings = _LogReadings.unreadable(
                    NotReported(reason=NotReportedReason.NO_JOB_LOG)
                )
            else:
                readings = _readings_of(log, ran_as, steps, signatures)
    conclusion = _conclusion(
        job.conclusion, awaiting_approval=job.awaiting_approval
    )
    return JobRecord(
        job_id=job.job_id,
        name=job.name,
        os=operating_system_of(job.labels),
        runner_labels=job.labels,
        cpu_count=readings.cpu_count,
        runner_speed=readings.runner_speed,
        queue_seconds=queue,
        queue_split=split,
        execution_seconds=execution,
        conclusion=conclusion,
        steps=tuple(_step_record(step, mapped) for step, mapped in steps),
        tasks=readings.tasks,
        lanes=readings.lanes,
        rust_cache=readings.rust_cache,
        failure=readings.failure
        if conclusion == Reported(value=JobConclusion.FAILURE)
        else None,
    )


def _queue_split(
    copy: RunCopy,
    workflow: Workflow,
    group: str | None,
    run: JobRun | NotReported | None,
) -> Reading[QueueSplit] | None:
    if group is None or run is None:
        return None
    if isinstance(run, NotReported):
        return run
    ran_as = run.ran_as
    if ran_as.started_at is None:
        return None
    return Reported(
        value=queue_split(
            WaitingJob(ran_as.job_id, ran_as.created_at, ran_as.started_at),
            group_members(copy.holder_candidates(ran_as), workflow, group),
        )
    )


def read_run(copy: RunCopy, signatures: Signatures) -> CiRunRecord:
    workflow = Workflow.parse(copy.workflow_text)
    attempt = copy.attempt
    jobs: list[JobRecord] = []
    queue_splits: dict[int, QueueSplit] = {}
    for job in copy.jobs:
        run = copy.job_run(job)
        workflow_job = workflow.job_named(job.name)
        split = _queue_split(
            copy, workflow, workflow_job.concurrency_group, run
        )
        if isinstance(split, Reported):
            queue_splits[job.job_id] = split.value
        jobs.append(job_record(job, run, workflow_job, split, signatures))
    conclusion = _conclusion(
        attempt.conclusion, awaiting_approval=attempt.awaiting_approval
    )
    listed = tuple(job.name for job in copy.jobs)
    event = api_value(RunEvent, "event", attempt.event)
    return CiRunRecord(
        repository=copy.manifest.repository,
        run_id=attempt.run_id,
        attempt=attempt.attempt,
        workflow_path=attempt.workflow_path,
        workflow_commit=copy.manifest.workflow_commit,
        workflow_commit_source=copy.manifest.workflow_commit_source,
        head_sha=attempt.head_sha,
        event=event,
        created_at=attempt.created_at,
        attempt_started_at=attempt.run_started_at,
        conclusion=conclusion,
        critical_path=critical_path_record(
            JobGraph.from_workflow(workflow, copy.jobs, queue_splits), attempt
        ),
        qualification=qualify(
            jobs,
            required_jobs(workflow, listed),
            judgement=judgement_of(workflow, event, conclusion, listed),
        ),
        signatures=signatures.source,
        jobs=tuple(jobs),
    )
