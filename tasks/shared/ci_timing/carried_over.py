from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum, unique

from tasks.shared.ci_timing.api_resources import ApiJob


@unique
class NotReportedReason(StrEnum):
    NO_CARRIED_OVER_ORIGIN = (
        "carried over, but no earlier attempt lists the job it copies"
    )
    AMBIGUOUS_CARRIED_OVER_ORIGIN = (
        "carried over, and several earlier jobs match the job it copies"
    )


@dataclass(frozen=True, slots=True)
class MissingJobLog:
    reason: NotReportedReason


@dataclass(frozen=True, slots=True)
class LogSource:
    job: ApiJob
    listed_with: tuple[ApiJob, ...]

    @property
    def attempt(self) -> int:
        return self.job.run_attempt


def log_source(
    job: ApiJob,
    attempt_jobs: Sequence[ApiJob],
    every_attempts_jobs: Sequence[ApiJob],
) -> LogSource | MissingJobLog | None:
    if not job.ran:
        return None
    if not job.carried_over:
        return LogSource(job, tuple(attempt_jobs))
    origins = [
        earlier
        for earlier in every_attempts_jobs
        if earlier.run_attempt < job.run_attempt
        and earlier.ran
        and not earlier.carried_over
        and (earlier.name, earlier.runner_name, earlier.started_at)
        == (job.name, job.runner_name, job.started_at)
    ]
    match origins:
        case [origin]:
            return LogSource(
                origin,
                tuple(
                    listed
                    for listed in every_attempts_jobs
                    if listed.run_attempt == origin.run_attempt
                ),
            )
        case []:
            return MissingJobLog(NotReportedReason.NO_CARRIED_OVER_ORIGIN)
        case _:
            return MissingJobLog(
                NotReportedReason.AMBIGUOUS_CARRIED_OVER_ORIGIN
            )
