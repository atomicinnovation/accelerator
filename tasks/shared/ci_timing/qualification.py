from collections.abc import Iterable, Iterator, Sequence

from tasks.shared.ci_timing.record import (
    JobConclusion,
    JobRecord,
    NonQualifyingKind,
    NonQualifyingReason,
    NotReported,
    OperatingSystem,
    Qualification,
    Reading,
    Reported,
)
from tasks.shared.ci_timing.workflow import Workflow

QUALIFYING_MACOS_CPUS = 3


def required_jobs(
    workflow: Workflow, api_names: Iterable[str]
) -> frozenset[str] | None:
    gate = workflow.required_checks_gate()
    if gate is None:
        return None
    listed_by_key: dict[str, set[str]] = {key: set() for key in gate.needs}
    for name in api_names:
        listed = listed_by_key.get(workflow.job_named(name).key)
        if listed is not None:
            listed.add(name)
    return frozenset(
        name
        for job in workflow.jobs
        if job.key in listed_by_key
        for name in listed_by_key[job.key] or job.instance_names
    )


def _cpu_reason(job: JobRecord) -> NonQualifyingReason | None:
    if job.os != Reported(value=OperatingSystem.MACOS) or not job.ran:
        return None
    if job.cpu_count == Reported(value=QUALIFYING_MACOS_CPUS):
        return None
    return NonQualifyingReason(
        kind=NonQualifyingKind.MACOS_JOB_OFF_THREE_CPUS
        if isinstance(job.cpu_count, Reported)
        else NonQualifyingKind.MACOS_CPU_COUNT_NOT_REPORTED,
        job=job.name,
    )


def _result_reason(
    conclusion: Reading[JobConclusion],
) -> NonQualifyingReason | None:
    match conclusion:
        case Reported(value=JobConclusion.SUCCESS):
            return None
        case NotReported():
            kind = NonQualifyingKind.AWAITING_APPROVAL
        case Reported():
            kind = NonQualifyingKind.RED_RESULT
    return NonQualifyingReason(kind=kind, job=None)


def _reasons(
    conclusion: Reading[JobConclusion],
    jobs: Sequence[JobRecord],
    required: frozenset[str] | None,
) -> Iterator[NonQualifyingReason]:
    if (result_reason := _result_reason(conclusion)) is not None:
        yield result_reason
    for job in jobs:
        if required is not None and job.name in required and not job.completed:
            yield NonQualifyingReason(
                kind=NonQualifyingKind.REQUIRED_JOB_DID_NOT_COMPLETE,
                job=job.name,
            )
        if (cpu_reason := _cpu_reason(job)) is not None:
            yield cpu_reason
    if required is None:
        yield NonQualifyingReason(
            kind=NonQualifyingKind.NO_REQUIRED_CHECKS_GATE, job=None
        )
        return
    for missing in sorted(required - {job.name for job in jobs}):
        yield NonQualifyingReason(
            kind=NonQualifyingKind.REQUIRED_JOB_DID_NOT_COMPLETE, job=missing
        )


def qualify(
    conclusion: Reading[JobConclusion],
    jobs: Sequence[JobRecord],
    required: frozenset[str] | None,
) -> Qualification:
    reasons = tuple(_reasons(conclusion, jobs, required))
    return Qualification(qualifying=not reasons, reasons=reasons)
