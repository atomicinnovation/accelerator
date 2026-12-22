import re
from collections.abc import Mapping
from dataclasses import dataclass

from tasks.shared.baseline_inventory.workflow_jobs import (
    WorkflowJobSpec,
    WorkflowStepSpec,
    workflow_jobs,
)
from tasks.shared.ci_timing.baseline_inventory import (
    NotRun,
    NotRunReason,
    Venue,
)
from tasks.shared.ci_timing.record import (
    AWAITING_APPROVAL,
    CiRunRecord,
    JobConclusion,
    JobRecord,
    NotReported,
    NotReportedReason,
    Reported,
)

_STATUS_FUNCTION = re.compile(r"\b(?:always|failure|cancelled)\(\s*\)")
_SUCCEEDED = Reported(value=JobConclusion.SUCCESS)
_CANCELLED = Reported(value=JobConclusion.CANCELLED)
_STEP_DID_NOT_RUN = NotReported(reason=NotReportedReason.STEP_DID_NOT_RUN)


def not_run_in(
    venue: Venue,
    job: str,
    reason: NotRunReason,
    *,
    step: str | None = None,
    condition: str | None = None,
    needs: tuple[str, ...] = (),
) -> NotRun:
    return NotRun(
        venue=venue,
        job=job,
        step=step,
        reason=reason,
        condition=condition,
        needs=needs,
    )


@dataclass(frozen=True, slots=True)
class UnrunJob:
    spec: WorkflowJobSpec
    instance: str
    not_run: NotRun


@dataclass(frozen=True, slots=True)
class UnrunStep:
    spec: WorkflowJobSpec
    job: JobRecord
    step: WorkflowStepSpec
    not_run: NotRun


def _listed_as(
    record: CiRunRecord, spec: WorkflowJobSpec, instance: str
) -> JobRecord | None:
    by_name = {job.name: job for job in record.jobs}
    bare_names = sorted(spec.listed_names - set(spec.instance_names))
    return next(
        (by_name[name] for name in (instance, *bare_names) if name in by_name),
        None,
    )


@dataclass(frozen=True, slots=True)
class _ListedRun:
    record: CiRunRecord
    specs: Mapping[str, WorkflowJobSpec]
    venue: Venue

    def succeeded(self, key: str) -> bool:
        spec = self.specs.get(key)
        names = spec.listed_names if spec is not None else {key}
        jobs = [job for job in self.record.jobs if job.name in names]
        return bool(jobs) and all(job.conclusion == _SUCCEEDED for job in jobs)

    def not_run(
        self, spec: WorkflowJobSpec, instance: str, listed: JobRecord | None
    ) -> NotRun:
        if listed is not None and listed.conclusion == AWAITING_APPROVAL:
            return not_run_in(
                self.venue, instance, NotRunReason.AWAITED_APPROVAL
            )
        if listed is not None and listed.conclusion == _CANCELLED:
            return not_run_in(self.venue, instance, NotRunReason.CANCELLED)
        if listed is None:
            return not_run_in(self.venue, instance, NotRunReason.NOT_LISTED)
        unmet = tuple(need for need in spec.needs if not self.succeeded(need))
        if unmet and not _STATUS_FUNCTION.search(spec.condition or ""):
            return not_run_in(
                self.venue,
                instance,
                NotRunReason.NEEDED_JOB_DID_NOT_SUCCEED,
                needs=unmet,
            )
        if spec.condition is not None:
            return not_run_in(
                self.venue,
                instance,
                NotRunReason.CONDITION_NOT_MET,
                condition=spec.condition,
            )
        return not_run_in(self.venue, instance, NotRunReason.SKIPPED)


def jobs_not_run(
    record: CiRunRecord, workflow: str, venue: Venue
) -> tuple[UnrunJob, ...]:
    specs = {spec.key: spec for spec in workflow_jobs(workflow)}
    run = _ListedRun(record, specs, venue)
    unrun: list[UnrunJob] = []
    for spec in specs.values():
        for instance in spec.instance_names:
            listed = _listed_as(record, spec, instance)
            if listed is None or not listed.ran:
                unrun.append(
                    UnrunJob(
                        spec, instance, run.not_run(spec, instance, listed)
                    )
                )
    return tuple(unrun)


def _unrun_step(
    venue: Venue, spec: WorkflowJobSpec, job: JobRecord, name: str
) -> UnrunStep:
    step = next(step for step in spec.steps if step.display_name == name)
    not_run = (
        not_run_in(
            venue,
            job.name,
            NotRunReason.CONDITION_NOT_MET,
            step=name,
            condition=step.condition,
        )
        if step.condition is not None
        else not_run_in(venue, job.name, NotRunReason.SKIPPED, step=name)
    )
    return UnrunStep(spec, job, step, not_run)


def steps_not_run(
    record: CiRunRecord, workflow: str, venue: Venue
) -> tuple[UnrunStep, ...]:
    specs = workflow_jobs(workflow)
    return tuple(
        _unrun_step(venue, spec, job, step.name)
        for job in record.jobs
        if job.ran
        for spec in specs
        if job.name in spec.listed_names
        for step in job.steps
        if isinstance(step.command, Reported)
        and step.execution_seconds == _STEP_DID_NOT_RUN
    )
