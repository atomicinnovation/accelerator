from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from tasks.shared.baseline_inventory.choices import ContendingRun, TimeSpan
from tasks.shared.ci_timing.api_resources import ApiJob


@dataclass(frozen=True, slots=True)
class ContendingSpan:
    run: ContendingRun
    span: TimeSpan | None


def _completions(jobs: Sequence[ApiJob]) -> list[datetime]:
    return [job.completed_at for job in jobs if job.completed_at is not None]


def set_run_span(attempt_time: datetime, jobs: Sequence[ApiJob]) -> TimeSpan:
    return TimeSpan(
        started_at=attempt_time,
        ended_at=max(_completions(jobs), default=attempt_time),
    )


def contending_run_span(
    jobs: Sequence[ApiJob], horizon_end: datetime
) -> TimeSpan | None:
    if not jobs:
        return None
    started_at = min(job.created_at for job in jobs)
    completions = _completions(jobs)
    if len(completions) < len(jobs):
        return TimeSpan(
            started_at=started_at, ended_at=max(started_at, horizon_end)
        )
    return TimeSpan(started_at=started_at, ended_at=max(completions))


def overlapping(
    set_span: TimeSpan, contending: Sequence[ContendingSpan]
) -> tuple[ContendingSpan, ...]:
    return tuple(
        each
        for each in contending
        if each.span is not None and each.span.meets(set_span)
    )
