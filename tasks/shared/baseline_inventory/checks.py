from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import PurePosixPath

from tasks.shared.baseline_inventory.jobs_not_run import (
    jobs_not_run,
    steps_not_run,
)
from tasks.shared.ci_timing.baseline_inventory import (
    BaselineCheck,
    CheckKey,
    NotRun,
    Pipeline,
    PipelineVenue,
    ScheduledWorkflowVenue,
    Venue,
    check_keys_of,
    workflow_step_checks,
)
from tasks.shared.ci_timing.record import CiRunRecord


@dataclass(frozen=True, slots=True)
class CheckSources:
    check_sources: Mapping[Pipeline, CiRunRecord]
    other_runs: Sequence[CiRunRecord]
    main_workflow: str
    runtime_pin_guard: CiRunRecord
    runtime_pin_guard_workflow: str

    def runs_of(self, pipeline: Pipeline) -> tuple[CiRunRecord, ...]:
        return (
            self.check_sources[pipeline],
            *(
                run
                for run in self.other_runs
                if Pipeline.of(run.event) is pipeline
            ),
        )

    @property
    def scheduled_workflow(self) -> str:
        return PurePosixPath(self.runtime_pin_guard.workflow_path).name


@dataclass(frozen=True, slots=True)
class _Holding:
    key: CheckKey
    venue: Venue
    job: str
    not_run: NotRun | None


def _ran(runs: Sequence[CiRunRecord], venue: Venue) -> Iterator[_Holding]:
    for run in runs:
        for job in run.jobs:
            for key in check_keys_of(job):
                yield _Holding(key, venue, job.name, None)


def _unrun_jobs(
    record: CiRunRecord, workflow: str, venue: Venue
) -> Iterator[_Holding]:
    for unrun in jobs_not_run(record, workflow, venue):
        if unrun.spec.runs_in_a_mac_vm:
            continue
        os = unrun.spec.os_of(unrun.instance)
        for step in unrun.spec.steps:
            for subject in workflow_step_checks(step.command):
                yield _Holding(
                    CheckKey(os=os, subject=subject),
                    venue,
                    unrun.instance,
                    unrun.not_run,
                )


def _unrun_steps(
    record: CiRunRecord, workflow: str, venue: Venue
) -> Iterator[_Holding]:
    for unrun in steps_not_run(record, workflow, venue):
        if unrun.spec.runs_in_a_mac_vm:
            continue
        os = unrun.spec.os_of(unrun.job.name)
        for subject in workflow_step_checks(unrun.step.command):
            yield _Holding(
                CheckKey(os=os, subject=subject),
                venue,
                unrun.job.name,
                unrun.not_run,
            )


def _holdings(sources: CheckSources) -> Iterator[_Holding]:
    for pipeline in Pipeline:
        venue = PipelineVenue(pipeline=pipeline)
        yield from _ran(sources.runs_of(pipeline), venue)
        yield from _unrun_jobs(
            sources.check_sources[pipeline], sources.main_workflow, venue
        )
    scheduled = ScheduledWorkflowVenue(workflow=sources.scheduled_workflow)
    guard = sources.runtime_pin_guard
    yield from _ran((guard,), scheduled)
    yield from _unrun_jobs(guard, sources.runtime_pin_guard_workflow, scheduled)
    yield from _unrun_steps(
        guard, sources.runtime_pin_guard_workflow, scheduled
    )


_PIPELINE_ORDER = {
    pipeline: position for position, pipeline in enumerate(Pipeline)
}


def _venue_order(venue: Venue) -> tuple[int, str]:
    match venue:
        case PipelineVenue(pipeline=pipeline):
            return (_PIPELINE_ORDER[pipeline], "")
        case ScheduledWorkflowVenue(workflow=workflow):
            return (len(_PIPELINE_ORDER), workflow)


def _not_run_order(not_run: NotRun) -> tuple[tuple[int, str], str, str]:
    return (_venue_order(not_run.venue), not_run.job, not_run.step or "")


def _baseline_check(key: CheckKey, holdings: list[_Holding]) -> BaselineCheck:
    ran = {holding.venue for holding in holdings if holding.not_run is None}
    kept = [
        holding
        for holding in holdings
        if holding.not_run is None or holding.venue not in ran
    ]
    return BaselineCheck(
        key=key,
        pipelines=tuple(
            pipeline
            for pipeline in Pipeline
            if PipelineVenue(pipeline=pipeline) in ran
        ),
        scheduled_workflows=tuple(
            sorted(
                venue.workflow
                for venue in ran
                if isinstance(venue, ScheduledWorkflowVenue)
            )
        ),
        jobs=tuple(sorted({holding.job for holding in kept})),
        not_run=tuple(
            sorted(
                {
                    holding.not_run
                    for holding in kept
                    if holding.not_run is not None
                },
                key=_not_run_order,
            )
        ),
    )


def baseline_checks(sources: CheckSources) -> tuple[BaselineCheck, ...]:
    by_key: dict[str, list[_Holding]] = {}
    for holding in _holdings(sources):
        by_key.setdefault(holding.key.text, []).append(holding)
    return tuple(
        _baseline_check(by_key[text][0].key, by_key[text])
        for text in sorted(by_key)
    )
