from collections.abc import Mapping
from dataclasses import dataclass
from fractions import Fraction
from functools import cache
from typing import Self

from tasks.shared.ci_timing.errors import NoReleasePathError
from tasks.shared.ci_timing.workflow import (
    APPROVE_RELEASE_JOB_KEY,
    RELEASE_JOB_KEY,
    Workflow,
    WorkflowJob,
)


@dataclass(frozen=True, slots=True)
class _Chain:
    total: Fraction
    keys: tuple[str, ...]


def _job_keyed(workflow: Workflow, key: str) -> WorkflowJob:
    if (job := workflow.job_keyed(key)) is None:
        raise NoReleasePathError(f"the workflow has no {key!r} job")
    return job


@dataclass(frozen=True, slots=True)
class ReleasePath:
    jobs: tuple[WorkflowJob, ...]

    @classmethod
    def of(cls, workflow: Workflow) -> Self:
        _job_keyed(workflow, APPROVE_RELEASE_JOB_KEY)
        release = _job_keyed(workflow, RELEASE_JOB_KEY)
        up_to_release = workflow.needs_closure(release)
        if APPROVE_RELEASE_JOB_KEY not in up_to_release:
            raise NoReleasePathError(
                f"the {RELEASE_JOB_KEY!r} job does not follow the "
                f"{APPROVE_RELEASE_JOB_KEY!r} job"
            )
        return cls(
            tuple(
                job
                for job in workflow.jobs
                if job.key in up_to_release
                and job.key != APPROVE_RELEASE_JOB_KEY
                and APPROVE_RELEASE_JOB_KEY in workflow.needs_closure(job)
            )
        )

    def counted_chain(self, totals: Mapping[str, Fraction]) -> tuple[str, ...]:
        needs = {job.key: job.needs for job in self.jobs}

        @cache
        def longest_chain_to(key: str) -> _Chain:
            longest = _Chain(Fraction(0), ())
            for need in (job.key for job in self.jobs if job.key in needs[key]):
                chain = longest_chain_to(need)
                if chain.total > longest.total or not longest.keys:
                    longest = chain
            return _Chain(longest.total + totals[key], (*longest.keys, key))

        return longest_chain_to(RELEASE_JOB_KEY).keys
