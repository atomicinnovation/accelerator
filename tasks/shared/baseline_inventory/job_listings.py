from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from tasks.shared.baseline_inventory.checks import CheckSources
from tasks.shared.baseline_inventory.jobs_not_run import (
    jobs_not_run,
    steps_not_run,
)
from tasks.shared.ci_timing.baseline_inventory import (
    AttemptId,
    CheckKey,
    NotRun,
    Pipeline,
    PipelineVenue,
    ScheduledWorkflowVenue,
    StepAttribution,
    attempt_id_of,
    check_keys_of,
    step_attributions,
)
from tasks.shared.ci_timing.record import (
    CiRunRecord,
    JobRecord,
    OperatingSystem,
    Reading,
    RustCache,
)


@dataclass(frozen=True, slots=True)
class JobRunFigures:
    run: AttemptId
    cpu_count: Reading[int]
    rust_cache: Reading[RustCache]


@dataclass(frozen=True, slots=True)
class JobListing:
    name: str
    os: Reading[OperatingSystem]
    runs: tuple[JobRunFigures, ...]
    steps: tuple[StepAttribution, ...]


@dataclass(frozen=True, slots=True)
class OtherRunCheck:
    key: CheckKey
    runs: tuple[AttemptId, ...]
    jobs: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class PipelineJobs:
    listings: tuple[JobListing, ...]
    not_run: tuple[NotRun, ...]
    checks_from_other_runs: tuple[OtherRunCheck, ...]


@dataclass(frozen=True, slots=True)
class ScheduledWorkflowJobs:
    workflow: str
    listings: tuple[JobListing, ...]
    not_run: tuple[NotRun, ...]


def _listing(job: JobRecord, runs: Sequence[CiRunRecord]) -> JobListing:
    return JobListing(
        name=job.name,
        os=job.os,
        runs=tuple(
            JobRunFigures(
                run=attempt_id_of(run),
                cpu_count=ran.cpu_count,
                rust_cache=ran.rust_cache,
            )
            for run in runs
            for ran in run.jobs
            if ran.name == job.name and ran.ran
        ),
        steps=step_attributions(job),
    )


def _listings(
    record: CiRunRecord, runs: Sequence[CiRunRecord]
) -> tuple[JobListing, ...]:
    return tuple(_listing(job, runs) for job in record.jobs if job.ran)


def _checks_from_other_runs(
    check_source: CiRunRecord, others: Sequence[CiRunRecord]
) -> tuple[OtherRunCheck, ...]:
    checked = {
        key.text for job in check_source.jobs for key in check_keys_of(job)
    }
    keys: dict[str, CheckKey] = {}
    runs: dict[str, dict[AttemptId, None]] = {}
    jobs: dict[str, set[str]] = {}
    for run in others:
        for job in run.jobs:
            for key in check_keys_of(job):
                if key.text in checked:
                    continue
                keys[key.text] = key
                runs.setdefault(key.text, {})[attempt_id_of(run)] = None
                jobs.setdefault(key.text, set()).add(job.name)
    return tuple(
        OtherRunCheck(
            key=keys[text],
            runs=tuple(runs[text]),
            jobs=tuple(sorted(jobs[text])),
        )
        for text in sorted(keys)
    )


def _pipeline_jobs(sources: CheckSources, pipeline: Pipeline) -> PipelineJobs:
    check_source, *others = sources.runs_of(pipeline)
    venue = PipelineVenue(pipeline=pipeline)
    return PipelineJobs(
        listings=_listings(check_source, sources.runs_of(pipeline)),
        not_run=tuple(
            unrun.not_run
            for unrun in jobs_not_run(
                check_source, sources.main_workflow, venue
            )
        ),
        checks_from_other_runs=_checks_from_other_runs(check_source, others),
    )


def pipeline_jobs(sources: CheckSources) -> Mapping[Pipeline, PipelineJobs]:
    return {
        pipeline: _pipeline_jobs(sources, pipeline) for pipeline in Pipeline
    }


def scheduled_workflow_jobs(sources: CheckSources) -> ScheduledWorkflowJobs:
    guard = sources.runtime_pin_guard
    workflow = sources.runtime_pin_guard_workflow
    venue = ScheduledWorkflowVenue(workflow=sources.scheduled_workflow)
    return ScheduledWorkflowJobs(
        workflow=sources.scheduled_workflow,
        listings=_listings(guard, (guard,)),
        not_run=(
            *(unrun.not_run for unrun in jobs_not_run(guard, workflow, venue)),
            *(unrun.not_run for unrun in steps_not_run(guard, workflow, venue)),
        ),
    )
