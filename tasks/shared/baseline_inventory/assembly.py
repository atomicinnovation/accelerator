from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Self

from tasks.shared.baseline_inventory.checks import (
    CheckSources,
    baseline_checks,
)
from tasks.shared.baseline_inventory.choices import RecordedChoices
from tasks.shared.baseline_inventory.derived_runs import (
    DerivedRuns,
    attempt_time,
    derive_runs,
    in_attempt_order,
)
from tasks.shared.baseline_inventory.errors import (
    IncompleteRecordedChoicesError,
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
from tasks.shared.ci_timing.baseline_inventory import (
    AttemptId,
    BaselineInventory,
    InventoryRun,
    LaneKey,
    Pipeline,
    PipelineInventory,
    attempt_id_of,
)
from tasks.shared.ci_timing.record import CiRunRecord, RunEvent

_PIPELINE_EVENTS = frozenset({RunEvent.PULL_REQUEST, RunEvent.PUSH})


@dataclass(frozen=True, slots=True)
class InventoryInputs:
    choices: RecordedChoices
    records: Mapping[AttemptId, CiRunRecord]
    workflow_texts: Mapping[AttemptId, str]
    copy_digests: Mapping[AttemptId, str]


@dataclass(frozen=True, slots=True)
class InventoryIndex:
    choices: RecordedChoices
    attempt_times: Mapping[AttemptId, datetime]
    copy_digests: Mapping[AttemptId, str]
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


def _refuse_runs_of_no_pipeline(the_set: Sequence[CiRunRecord]) -> None:
    for run in the_set:
        if run.event not in _PIPELINE_EVENTS:
            raise IncompleteRecordedChoicesError(
                f"run {attempt_id_of(run)} in the_set is a {run.event} run, "
                f"of neither pipeline; leave it out of the_set, which holds "
                f"only pull_request and push runs"
            )


def _refuse_pull_requests_with_no_evidence(
    the_set: Sequence[CiRunRecord], choices: RecordedChoices
) -> None:
    evidenced = {evidence.run for evidence in choices.pull_request_evidence}
    for run in the_set:
        run_id = attempt_id_of(run)
        if run.event is RunEvent.PULL_REQUEST and run_id not in evidenced:
            raise IncompleteRecordedChoicesError(
                f"run {run_id} in the_set is a pull-request run with no "
                f"pull_request_evidence; record the evidence that its pull "
                f"request merged"
            )


@dataclass(frozen=True, slots=True)
class _NamedRuns:
    the_set: tuple[CiRunRecord, ...]
    left_out: tuple[CiRunRecord, ...]
    runtime_pin_guard: CiRunRecord

    @classmethod
    def of(cls, inputs: InventoryInputs) -> Self:
        choices = inputs.choices
        return cls(
            the_set=in_attempt_order(
                [inputs.records[run] for run in choices.the_set]
            ),
            left_out=in_attempt_order(
                [inputs.records[entry.run] for entry in choices.runs_left_out]
            ),
            runtime_pin_guard=inputs.records[choices.runtime_pin_guard_run],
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
    return CheckSources(
        check_sources=derived.check_sources,
        other_runs=tuple(
            run
            for run in runs.the_set
            if attempt_id_of(run) not in check_sources
        ),
        main_workflow=inputs.workflow_texts[
            attempt_id_of(derived.baseline_main)
        ],
        runtime_pin_guard=runs.runtime_pin_guard,
        runtime_pin_guard_workflow=inputs.workflow_texts[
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


def _index(
    inputs: InventoryInputs,
    runs: _NamedRuns,
    derived: DerivedRuns,
    sources: CheckSources,
) -> InventoryIndex:
    return InventoryIndex(
        choices=inputs.choices,
        attempt_times={
            attempt_id_of(run): attempt_time(run) for run in runs.the_set
        },
        copy_digests={
            run: inputs.copy_digests[run] for run in runs.in_index_order()
        },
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
    _refuse_runs_of_no_pipeline(runs.the_set)
    _refuse_pull_requests_with_no_evidence(runs.the_set, inputs.choices)
    derived = derive_runs(runs.the_set)
    refuse_unvouched_lanes(runs.the_set, derived.lane_sources)
    sources = _check_sources(inputs, runs, derived)
    return AssembledInventory(
        inventory=_inventory(runs, derived, sources),
        index=_index(inputs, runs, derived, sources),
    )
