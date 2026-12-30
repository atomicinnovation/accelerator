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
class WholeRun:
    conclusion: Reading[JobConclusion]

    def judges(self, job: JobRecord) -> bool:
        return True

    def result_reason(
        self, jobs: Sequence[JobRecord]
    ) -> NonQualifyingReason | None:
        match self.conclusion:
            case Reported(value=JobConclusion.SUCCESS):
                return None
            case NotReported():
                kind = NonQualifyingKind.AWAITING_APPROVAL
            case Reported():
                kind = NonQualifyingKind.RED_RESULT
        return NonQualifyingReason(kind=kind, job=None)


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


type Judgement = WholeRun | MergeTarget


def judgement_of(
    workflow: Workflow,
    event: RunEvent,
    conclusion: Reading[JobConclusion],
    api_names: Iterable[str],
) -> Judgement:
    if (prerelease := workflow.main_run_prerelease(event)) is None:
        return WholeRun(conclusion)
    gate = workflow.required_checks_gate()
    judged_keys = workflow.needs_closure(prerelease).union(
        gate.needs if gate is not None else ()
    )
    return MergeTarget(_reported_names(workflow, judged_keys, api_names))


def macos_cpu_reason(job: JobRecord) -> NonQualifyingReason | None:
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
    jobs: Sequence[JobRecord],
    required: frozenset[str] | None,
    *,
    judgement: Judgement,
) -> Iterator[NonQualifyingReason]:
    if (result_reason := judgement.result_reason(jobs)) is not None:
        yield result_reason
    for job in jobs:
        if required is not None and job.name in required and not job.completed:
            yield NonQualifyingReason(
                kind=NonQualifyingKind.REQUIRED_JOB_DID_NOT_COMPLETE,
                job=job.name,
            )
        if (
            judgement.judges(job)
            and (cpu_reason := macos_cpu_reason(job)) is not None
        ):
            yield cpu_reason
        if job.ran_in_a_mac_vm:
            yield NonQualifyingReason(
                kind=NonQualifyingKind.JOB_RAN_IN_A_MAC_VM, job=job.name
            )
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
    jobs: Sequence[JobRecord],
    required: frozenset[str] | None,
    *,
    judgement: Judgement,
) -> Qualification:
    reasons = tuple(_reasons(jobs, required, judgement=judgement))
    return Qualification(qualifying=not reasons, reasons=reasons)
