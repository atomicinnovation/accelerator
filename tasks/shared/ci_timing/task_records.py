import re
from collections.abc import Iterable

from tasks.shared.build_measurement.timeline import (
    StampedLine,
    TaskOutcome,
    TaskTranscript,
    tasks_mise_reported_failing,
    transcripts,
)
from tasks.shared.ci_log_contract import RUNNER_SPEED_TASK
from tasks.shared.ci_timing.cargo_builds import cargo_builds
from tasks.shared.ci_timing.job_log import StepLines
from tasks.shared.ci_timing.record import (
    NotReported,
    NotReportedReason,
    Reading,
    Reported,
    TaskRecord,
)
from tasks.shared.ci_timing.third_party_crates import third_party_crates

_COLOURED_TASK_PREFIX = re.compile(r"(?:\x1b\[[0-9;]*m)+\[[^\]]+\]\x1b\[0m")


def lines_mise_prefixed(lines: Iterable[StampedLine]) -> list[StampedLine]:
    return [line for line in lines if _COLOURED_TASK_PREFIX.match(line.text)]


def _finished_in(transcript: TaskTranscript) -> Reading[float]:
    if transcript.finished_in is None:
        return NotReported(reason=NotReportedReason.NO_FINISHED_IN_LINE)
    return Reported(value=transcript.finished_in)


def _outcome(transcript: TaskTranscript, failed: bool) -> TaskOutcome:
    if failed:
        return TaskOutcome.FAILED
    if transcript.skipped_at is not None:
        return TaskOutcome.SKIPPED
    return TaskOutcome.SUCCEEDED


def _step_task_records(step: StepLines) -> Iterable[TaskRecord]:
    prefixed = lines_mise_prefixed(step.lines)
    failing = set(tasks_mise_reported_failing(prefixed))
    for task, transcript in transcripts(prefixed).items():
        if task == RUNNER_SPEED_TASK:
            continue
        yield TaskRecord(
            name=task,
            step=step.step.name,
            finished_in_seconds=_finished_in(transcript),
            outcome=_outcome(transcript, task in failing),
            third_party_crates=third_party_crates(transcript.counted),
            cargo_builds=cargo_builds(transcript.counted),
        )


def task_records(steps: Iterable[StepLines]) -> tuple[TaskRecord, ...]:
    return tuple(
        record for step in steps for record in _step_task_records(step)
    )
