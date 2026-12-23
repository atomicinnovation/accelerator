from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Self

from tasks.shared.baseline_inventory.api_budget import (
    BusiestHour,
    busiest_hour,
)
from tasks.shared.baseline_inventory.checks import (
    CheckSources,
    baseline_checks,
)
from tasks.shared.baseline_inventory.choices import RecordedChoices
from tasks.shared.baseline_inventory.copied_runs import CopiedRuns
from tasks.shared.baseline_inventory.derived_runs import (
    DerivedRuns,
    attempt_time,
    in_attempt_order,
)
from tasks.shared.baseline_inventory.figures import (
    OffThreeCpuRun,
    PipelineFigures,
    off_three_cpu_sections,
    pipeline_figures,
)
from tasks.shared.baseline_inventory.job_listings import (
    PipelineJobs,
    ScheduledWorkflowJobs,
    pipeline_jobs,
    scheduled_workflow_jobs,
)
from tasks.shared.baseline_inventory.overlaps import (
    ContendingSpan,
    contending_run_span,
    overlapping,
    set_run_span,
)
from tasks.shared.baseline_inventory.pull_requests import (
    ImprovementPattern,
    improvement_patterns,
)
from tasks.shared.baseline_inventory.saved_evidence import (
    DateRange,
    ListingRequest,
    ListingScope,
    SavedEvidence,
    SavedFile,
)
from tasks.shared.baseline_inventory.tests_and_lanes import (
    IdentityInSomeLegs,
    LaneCountsByRun,
    OneOsIdentities,
    baseline_lanes,
    baseline_tests,
    identities_in_some_legs,
    lane_counts_by_run,
    one_os_identities,
    pipeline_lanes,
    pipeline_only_lanes,
    refuse_unvouched_lanes,
)
from tasks.shared.baseline_inventory.window import BaselineWindow
from tasks.shared.ci_timing.baseline_inventory import (
    AttemptId,
    BaselineInventory,
    InventoryRun,
    LaneKey,
    Pipeline,
    PipelineInventory,
    attempt_id_of,
    run_and_attempt,
)
from tasks.shared.ci_timing.record import CiRunRecord, RunEvent


@dataclass(frozen=True, slots=True)
class ListingSlice:
    name: str
    scope: ListingScope
    created: DateRange
    read_at: datetime


@dataclass(frozen=True, slots=True)
class PullRequestRunChecked:
    run: AttemptId
    pull_request: int | None


@dataclass(frozen=True, slots=True)
class InventoryInputs:
    choices: RecordedChoices
    copied_runs: CopiedRuns
    evidence: SavedEvidence
    window: BaselineWindow
    copy_digests: Mapping[AttemptId, str]


@dataclass(frozen=True, slots=True)
class InventoryIndex:
    choices: RecordedChoices
    window: BaselineWindow
    attempt_times: Mapping[AttemptId, datetime]
    contending_runs: tuple[ContendingSpan, ...]
    overlapped_by: Mapping[AttemptId, tuple[ContendingSpan, ...]]
    copy_digests: Mapping[AttemptId, str]
    listing_slices: tuple[ListingSlice, ...]
    improvement_patterns: tuple[ImprovementPattern, ...]
    pull_request_runs: tuple[PullRequestRunChecked, ...]
    busiest_hour: BusiestHour | None
    evidence_files: tuple[SavedFile, ...]
    jobs: Mapping[Pipeline, PipelineJobs]
    scheduled_workflow: ScheduledWorkflowJobs
    pipeline_only_lanes: Mapping[Pipeline, tuple[LaneKey, ...]]
    lane_counts: LaneCountsByRun
    one_os_identities: OneOsIdentities
    identities_in_some_legs: tuple[IdentityInSomeLegs, ...]
    figures: tuple[PipelineFigures, ...]
    off_three_cpus: Mapping[int, tuple[OffThreeCpuRun, ...]]


@dataclass(frozen=True, slots=True)
class AssembledInventory:
    inventory: BaselineInventory
    index: InventoryIndex


@dataclass(frozen=True, slots=True)
class _NamedRuns:
    the_set: tuple[CiRunRecord, ...]
    left_out: tuple[CiRunRecord, ...]
    runtime_pin_guard: CiRunRecord

    @classmethod
    def of(cls, inputs: InventoryInputs) -> Self:
        choices = inputs.choices
        records = inputs.copied_runs.records
        return cls(
            the_set=in_attempt_order([records[run] for run in choices.the_set]),
            left_out=in_attempt_order(
                [records[entry.run] for entry in choices.runs_left_out]
            ),
            runtime_pin_guard=records[choices.runtime_pin_guard_run],
        )

    def in_index_order(self) -> tuple[AttemptId, ...]:
        return tuple(
            attempt_id_of(run)
            for run in (*self.the_set, *self.left_out, self.runtime_pin_guard)
        )


def _check_sources(
    inputs: InventoryInputs, runs: _NamedRuns, derived: DerivedRuns
) -> CheckSources:
    check_sources = {
        attempt_id_of(run) for run in derived.check_sources.values()
    }
    workflow_texts = inputs.copied_runs.workflow_texts
    return CheckSources(
        check_sources=derived.check_sources,
        other_runs=tuple(
            run
            for run in runs.the_set
            if attempt_id_of(run) not in check_sources
        ),
        main_workflow=workflow_texts[attempt_id_of(derived.baseline_main)],
        runtime_pin_guard=runs.runtime_pin_guard,
        runtime_pin_guard_workflow=workflow_texts[
            attempt_id_of(runs.runtime_pin_guard)
        ],
    )


def _inventory_run(record: CiRunRecord) -> InventoryRun:
    return InventoryRun(
        run=attempt_id_of(record), event=record.event, commit=record.head_sha
    )


def _inventory(
    runs: _NamedRuns, derived: DerivedRuns, sources: CheckSources
) -> BaselineInventory:
    lanes_of_pipelines = pipeline_lanes(runs.the_set)
    return BaselineInventory(
        baseline_commit=derived.baseline_main.head_sha,
        baseline_main_run=attempt_id_of(derived.baseline_main),
        runs=tuple(_inventory_run(run) for run in runs.the_set),
        runtime_pin_guard_run=_inventory_run(runs.runtime_pin_guard),
        tests=baseline_tests(derived.lane_sources),
        lanes=baseline_lanes(derived.lane_sources),
        pipelines=tuple(
            PipelineInventory(
                pipeline=pipeline,
                check_source=attempt_id_of(derived.check_sources[pipeline]),
                lanes=lanes_of_pipelines[pipeline],
            )
            for pipeline in Pipeline
        ),
        checks=baseline_checks(sources),
    )


def _contending_runs(inputs: InventoryInputs) -> tuple[ContendingSpan, ...]:
    return tuple(
        ContendingSpan(
            contending,
            contending_run_span(
                inputs.evidence.contending_jobs[contending.run],
                inputs.window.horizon_end,
            ),
        )
        for contending in sorted(
            inputs.choices.contending_runs,
            key=lambda contending: run_and_attempt(contending.run),
        )
    )


def _overlapped_by(
    inputs: InventoryInputs,
    runs: _NamedRuns,
    contending: Sequence[ContendingSpan],
) -> dict[AttemptId, tuple[ContendingSpan, ...]]:
    set_jobs = inputs.copied_runs.set_jobs
    return {
        attempt_id_of(run): overlapping(
            set_run_span(attempt_time(run), set_jobs[attempt_id_of(run)]),
            contending,
        )
        for run in runs.the_set
    }


def _listing_slices(evidence: SavedEvidence) -> tuple[ListingSlice, ...]:
    slices = []
    for listing in evidence.listings.values():
        if listing.read is None:
            continue
        request = ListingRequest.parse(listing.read.request)
        slices.append(
            ListingSlice(
                name=listing.name,
                scope=request.scope,
                created=request.created,
                read_at=listing.read.span.ended_at,
            )
        )
    return tuple(sorted(slices, key=lambda each: each.name))


def _pull_request_runs(
    choices: RecordedChoices, runs: _NamedRuns
) -> tuple[PullRequestRunChecked, ...]:
    numbers = {
        evidence.run: evidence.pull_request
        for evidence in choices.pull_request_evidence
    }
    pull_request_runs = [
        attempt_id_of(run)
        for run in runs.the_set
        if run.event is RunEvent.PULL_REQUEST
    ]
    return tuple(
        PullRequestRunChecked(run, numbers.get(run))
        for run in pull_request_runs
    )


def _index(
    inputs: InventoryInputs,
    runs: _NamedRuns,
    derived: DerivedRuns,
    sources: CheckSources,
) -> InventoryIndex:
    contending = _contending_runs(inputs)
    return InventoryIndex(
        choices=inputs.choices,
        window=inputs.window,
        attempt_times={
            attempt_id_of(run): attempt_time(run) for run in runs.the_set
        },
        contending_runs=contending,
        overlapped_by=_overlapped_by(inputs, runs, contending),
        copy_digests={
            run: inputs.copy_digests[run] for run in runs.in_index_order()
        },
        listing_slices=_listing_slices(inputs.evidence),
        improvement_patterns=improvement_patterns(
            inputs.choices.children_checked
        ),
        pull_request_runs=_pull_request_runs(inputs.choices, runs),
        busiest_hour=busiest_hour(inputs.choices.api_reads),
        evidence_files=tuple(
            sorted(inputs.evidence.files, key=lambda file: file.path)
        ),
        jobs=pipeline_jobs(sources),
        scheduled_workflow=scheduled_workflow_jobs(sources),
        pipeline_only_lanes=pipeline_only_lanes(pipeline_lanes(runs.the_set)),
        lane_counts=lane_counts_by_run(
            runs.the_set, contract_bugs=inputs.choices.contract_bugs
        ),
        one_os_identities=one_os_identities(derived.lane_sources),
        identities_in_some_legs=identities_in_some_legs(derived.lane_sources),
        figures=tuple(
            pipeline_figures(pipeline, runs.the_set) for pipeline in Pipeline
        ),
        off_three_cpus=off_three_cpu_sections((*runs.the_set, *runs.left_out)),
    )


def assemble(inputs: InventoryInputs) -> AssembledInventory:
    runs = _NamedRuns.of(inputs)
    derived = inputs.copied_runs.derived
    refuse_unvouched_lanes(runs.the_set, derived.lane_sources)
    sources = _check_sources(inputs, runs, derived)
    return AssembledInventory(
        inventory=_inventory(runs, derived, sources),
        index=_index(inputs, runs, derived, sources),
    )
