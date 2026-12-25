from dataclasses import dataclass

from tasks.shared.ci_timing.record import CiRunRecord, JobRecord, StepRecord


@dataclass(frozen=True, slots=True)
class RecordLookupFault:
    why: str


def job_named_in(
    record: CiRunRecord, name: str
) -> JobRecord | RecordLookupFault:
    matching = [job for job in record.jobs if job.name == name]
    if len(matching) == 1:
        return matching[0]
    if not matching:
        return RecordLookupFault(f"no job named {name!r}")
    return RecordLookupFault(f"{len(matching)} jobs named {name!r}")


def step_named_in(job: JobRecord, name: str) -> StepRecord | RecordLookupFault:
    matching = [step for step in job.steps if step.name == name]
    if len(matching) != 1:
        return RecordLookupFault(f"{len(matching)} steps named {name!r}")
    return matching[0]
