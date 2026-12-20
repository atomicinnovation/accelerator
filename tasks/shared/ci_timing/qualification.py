from collections.abc import Iterable, Iterator, Sequence

from tasks.shared.ci_timing.record import (
    JobConclusion,
    JobRecord,
    NonQualifyingKind,
    NonQualifyingReason,
    OperatingSystem,
    Qualification,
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
    return frozenset(
        name for name in api_names if workflow.job_named(name).key in gate.needs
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


def _reasons(
    conclusion: JobConclusion,
    jobs: Sequence[JobRecord],
    required: frozenset[str] | None,
) -> Iterator[NonQualifyingReason]:
    if conclusion is not JobConclusion.SUCCESS:
        yield NonQualifyingReason(kind=NonQualifyingKind.RED_RESULT, job=None)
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


def qualify(
    conclusion: JobConclusion,
    jobs: Sequence[JobRecord],
    required: frozenset[str] | None,
) -> Qualification:
    reasons = tuple(_reasons(conclusion, jobs, required))
    return Qualification(qualifying=not reasons, reasons=reasons)
