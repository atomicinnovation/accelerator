from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass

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
    RunEvent,
)
from tasks.shared.ci_timing.workflow import Workflow

QUALIFYING_MACOS_CPUS = 3


@dataclass(frozen=True, slots=True)
class MergeTarget:
    judged_names: frozenset[str]

    def judges(self, job: JobRecord) -> bool:
        return job.name in self.judged_names

    def result_reason(
        self, jobs: Sequence[JobRecord]
    ) -> NonQualifyingReason | None:
        green = {job.name for job in jobs if job.green}
        if self.judged_names <= green:
            return None
        return NonQualifyingReason(kind=NonQualifyingKind.RED_RESULT, job=None)


def _reported_names(
    workflow: Workflow, keys: Iterable[str], api_names: Iterable[str]
) -> frozenset[str]:
    listed_by_key: dict[str, set[str]] = {key: set() for key in keys}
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


def required_jobs(
    workflow: Workflow, api_names: Iterable[str]
) -> frozenset[str] | None:
    gate = workflow.required_checks_gate()
    if gate is None:
        return None
    return _reported_names(workflow, gate.needs, api_names)


def merge_target_of(
    workflow: Workflow, event: RunEvent, api_names: Iterable[str]
) -> MergeTarget | None:
    if event is not RunEvent.PUSH:
        return None
    if (prerelease := workflow.prerelease()) is None:
        return None
    gate = workflow.required_checks_gate()
    judged_keys = workflow.needs_closure(prerelease).union(
        gate.needs if gate is not None else ()
    )
    return MergeTarget(_reported_names(workflow, judged_keys, api_names))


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


def _whole_run_result_reason(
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
    *,
    merge_target: MergeTarget | None,
) -> Iterator[NonQualifyingReason]:
    result_reason = (
        _whole_run_result_reason(conclusion)
        if merge_target is None
        else merge_target.result_reason(jobs)
    )
    if result_reason is not None:
        yield result_reason
    for job in jobs:
        if required is not None and job.name in required and not job.completed:
            yield NonQualifyingReason(
                kind=NonQualifyingKind.REQUIRED_JOB_DID_NOT_COMPLETE,
                job=job.name,
            )
        judged = merge_target is None or merge_target.judges(job)
        if judged and (cpu_reason := _cpu_reason(job)) is not None:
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
    *,
    merge_target: MergeTarget | None,
) -> Qualification:
    reasons = tuple(
        _reasons(conclusion, jobs, required, merge_target=merge_target)
    )
    return Qualification(qualifying=not reasons, reasons=reasons)
