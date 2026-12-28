import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final, Self

from tasks.shared.ci_timing.errors import (
    InvalidJobIdError,
    RepeatedSetAsideJobError,
    UnknownSetAsideJobError,
)
from tasks.shared.ci_timing.record import CiRunRecord, JobRecord

_JOB_ID = re.compile(r"[1-9][0-9]*")


def job_ids_from(texts: Sequence[str]) -> tuple[int, ...]:
    for text in texts:
        if not _JOB_ID.fullmatch(text):
            raise InvalidJobIdError(
                f"{text!r} is not a job ID: give the bare number "
                "ci-experiment:runs lists"
            )
    return tuple(int(text) for text in texts)


def _listed(job_ids: Sequence[int]) -> str:
    return ", ".join(str(job_id) for job_id in job_ids)


def _refuse_repeated(job_ids: Sequence[int]) -> None:
    if repeated := sorted(
        {job_id for job_id in job_ids if job_ids.count(job_id) > 1}
    ):
        raise RepeatedSetAsideJobError(
            f"set-aside jobs given more than once: {_listed(repeated)}; "
            "name each set-aside job once"
        )


def _no_job_of_a_run_given(
    unknown: Sequence[int], runs: Sequence[CiRunRecord]
) -> UnknownSetAsideJobError:
    return UnknownSetAsideJobError(
        f"set-aside jobs {_listed(unknown)} are no job of a run given: "
        f"{', '.join(run.reference for run in runs)}; give the run holding "
        "each with --baseline or --candidate, or drop its --set-aside"
    )


@dataclass(frozen=True, slots=True)
class SetAsideJobs:
    job_ids: frozenset[int]

    @classmethod
    def named(cls, job_ids: Sequence[int], runs: Sequence[CiRunRecord]) -> Self:
        _refuse_repeated(job_ids)
        given = {job.job_id for run in runs for job in run.jobs}
        if unknown := [job_id for job_id in job_ids if job_id not in given]:
            raise _no_job_of_a_run_given(unknown, runs)
        return cls(frozenset(job_ids))

    def holds(self, job: JobRecord) -> bool:
        return job.job_id in self.job_ids


NO_JOB_SET_ASIDE: Final = SetAsideJobs(frozenset())
