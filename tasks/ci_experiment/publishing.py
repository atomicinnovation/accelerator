import dataclasses
from typing import Self

from .workflow import Workflow

PUBLISH_ENVIRONMENT = "publish"


@dataclasses.dataclass(frozen=True)
class PublishingChain:
    jobs: frozenset[str]

    @classmethod
    def of(cls, pipeline: Workflow) -> Self:
        jobs = pipeline.jobs
        chain = {
            job_id
            for job_id, job in jobs.items()
            if job.environment_name == PUBLISH_ENVIRONMENT
        }
        while True:
            grown = chain | {
                job_id
                for job_id, job in jobs.items()
                if chain.intersection(job.needs)
            }
            if grown == chain:
                return cls(frozenset(chain))
            chain = grown

    def __contains__(self, job_id: object) -> bool:
        return job_id in self.jobs


def publisher_reached_by(pipeline: Workflow, job_id: str) -> str | None:
    jobs = pipeline.jobs
    reached: set[str] = set()
    pending = [job_id]
    while pending:
        current = pending.pop(0)
        job = jobs.get(current)
        if current in reached or job is None:
            continue
        if job.environment_name == PUBLISH_ENVIRONMENT:
            return current
        reached.add(current)
        pending.extend(job.needs)
    return None
