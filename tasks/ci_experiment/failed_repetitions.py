import dataclasses
from collections.abc import Callable
from enum import StrEnum, unique
from typing import Self

from tasks.shared.build_measurement.timeline import TaskOutcome
from tasks.shared.ci_timing.record import (
    FailingTask,
    FailureAttribution,
    JobConclusion,
    JobRecord,
    Reported,
    StepRecord,
)

from .history import RepetitionJob
from .measured_lanes import MeasuredLanes

SET_ASIDES_PER_SLUG = 3
TASK_COMMAND_PREFIX = "mise run "
TIMED_OUT = "timed_out"


@unique
class RuleOutReason(StrEnum):
    MEASURED_LANE_FAILED = "a measured lane failed"
    MEASURED_LANE_UNPROVEN = (
        "the job's task step does not show a measured lane run to its end "
        "and passed"
    )
    TIMED_OUT = "the job timed out"
    FAILED_OUTSIDE_THE_TASK_STEP = (
        "the job's record does not show it failed in its task step"
    )
    FAILING_TASKS_UNREADABLE = "its log names no failing task"
    FAILING_TEST_UNREADABLE = "a failing task names no failing test"
    ATTRIBUTION_UNREADABLE = "its record does not attribute the failure"
    RECORD_UNREADABLE = (
        "its run's record cannot be read, or does not hold the failed job "
        "as the run's listing reports it"
    )
    CANDIDATE_CHANGES_UNPROVEN = (
        "the candidate's changed code: no record of the sources each task "
        "declares exists, so the failure cannot be shown to lie outside "
        "the candidate's changes"
    )
    A_RE_RUN_FAILED = "it was its repetition's one re-run"
    SET_ASIDES_EXHAUSTED = (
        f"the slug has already set aside {SET_ASIDES_PER_SLUG} "
        "repetitions, a sign of a broader problem"
    )


@dataclasses.dataclass(frozen=True)
class RecordedJob:
    job: JobRecord
    run_attempt: int


def task_step_of(job: JobRecord) -> StepRecord | None:
    return next(
        (
            step
            for step in reversed(job.steps)
            if isinstance(step.command, Reported)
            and step.command.value.startswith(TASK_COMMAND_PREFIX)
        ),
        None,
    )


def _attribution(job: JobRecord) -> FailureAttribution | None:
    if isinstance(job.failure, Reported):
        return job.failure.value
    return None


def _failing_tasks(job: JobRecord) -> tuple[FailingTask, ...]:
    attribution = _attribution(job)
    return () if attribution is None else attribution.failing_tasks


type JobRule = Callable[[RepetitionJob, RecordedJob, MeasuredLanes], bool]


def _record_disagrees_with_the_listing(
    listed: RepetitionJob, recorded: RecordedJob, _: MeasuredLanes
) -> bool:
    return recorded.run_attempt > 1 or recorded.job.conclusion != Reported(
        value=JobConclusion(listed.observed)
    )


def _timed_out(
    listed: RepetitionJob, _recorded: RecordedJob, _measured: MeasuredLanes
) -> bool:
    return listed.observed == TIMED_OUT


def _attribution_unreadable(
    _: RepetitionJob, recorded: RecordedJob, _measured: MeasuredLanes
) -> bool:
    return _attribution(recorded.job) is None


def _failed_outside_the_task_step(
    _: RepetitionJob, recorded: RecordedJob, _measured: MeasuredLanes
) -> bool:
    attribution = _attribution(recorded.job)
    if attribution is None:
        return False
    if not isinstance(attribution.step, Reported):
        return True
    named = [
        step
        for step in recorded.job.steps
        if step.name == attribution.step.value
    ]
    return len(named) != 1 or named[0] != task_step_of(recorded.job)


def _failing_tasks_unreadable(
    _: RepetitionJob, recorded: RecordedJob, _measured: MeasuredLanes
) -> bool:
    return _attribution(recorded.job) is not None and not _failing_tasks(
        recorded.job
    )


def _failing_test_unreadable(
    _: RepetitionJob, recorded: RecordedJob, _measured: MeasuredLanes
) -> bool:
    return any(
        not isinstance(failing.test, Reported)
        for failing in _failing_tasks(recorded.job)
    )


def _measured_lane_failed(
    _: RepetitionJob, recorded: RecordedJob, measured: MeasuredLanes
) -> bool:
    return any(
        measured.names(failing.task) for failing in _failing_tasks(recorded.job)
    )


def _passed_lanes_in_the_task_step(job: JobRecord) -> frozenset[str]:
    task_step = task_step_of(job)
    if task_step is None or not isinstance(job.tasks, Reported):
        return frozenset()
    return frozenset(
        task.name
        for task in job.tasks.value
        if task.step == task_step.name
        and task.outcome is TaskOutcome.SUCCEEDED
        and isinstance(task.finished_in_seconds, Reported)
    )


def _measured_lane_unproven(
    _: RepetitionJob, recorded: RecordedJob, measured: MeasuredLanes
) -> bool:
    failing = {failing.task for failing in _failing_tasks(recorded.job)}
    passed = _passed_lanes_in_the_task_step(recorded.job)
    return any(lane not in passed for lane in measured if lane not in failing)


_JOB_RULES: tuple[tuple[RuleOutReason, JobRule], ...] = (
    (RuleOutReason.RECORD_UNREADABLE, _record_disagrees_with_the_listing),
    (RuleOutReason.TIMED_OUT, _timed_out),
    (RuleOutReason.ATTRIBUTION_UNREADABLE, _attribution_unreadable),
    (
        RuleOutReason.FAILED_OUTSIDE_THE_TASK_STEP,
        _failed_outside_the_task_step,
    ),
    (RuleOutReason.FAILING_TASKS_UNREADABLE, _failing_tasks_unreadable),
    (RuleOutReason.FAILING_TEST_UNREADABLE, _failing_test_unreadable),
    (RuleOutReason.MEASURED_LANE_FAILED, _measured_lane_failed),
    (RuleOutReason.MEASURED_LANE_UNPROVEN, _measured_lane_unproven),
)


@dataclasses.dataclass(frozen=True)
class FailedJob:
    job_id: int | None
    name: str
    failing_tasks: tuple[FailingTask, ...]
    reasons: tuple[RuleOutReason, ...]

    @classmethod
    def of(
        cls,
        listed: RepetitionJob,
        recorded: RecordedJob | None,
        measured: MeasuredLanes,
    ) -> Self:
        if recorded is None:
            reasons = [RuleOutReason.RECORD_UNREADABLE]
            if listed.observed == TIMED_OUT:
                reasons.append(RuleOutReason.TIMED_OUT)
            return cls(None, listed.name, (), tuple(reasons))
        return cls(
            job_id=recorded.job.job_id,
            name=listed.name,
            failing_tasks=_failing_tasks(recorded.job),
            reasons=tuple(
                reason
                for reason, met in _JOB_RULES
                if met(listed, recorded, measured)
            ),
        )
