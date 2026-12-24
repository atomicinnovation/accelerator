from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final

from tasks.shared.baseline_coverage.commit_history import CommitHistory
from tasks.shared.baseline_coverage.errors import BaselineCommitNotHeldError
from tasks.shared.baseline_coverage.places import (
    PIPELINE_WORKFLOW,
    NotAPlaceError,
    ScheduledWorkflow,
    scheduled_workflow_of,
)
from tasks.shared.ci_timing.baseline_inventory import (
    AttemptId,
    BaselineInventory,
    LaneKey,
    Pipeline,
    attempt_id_of,
)
from tasks.shared.ci_timing.record import (
    CiRunRecord,
    JobRecord,
    NonQualifyingReason,
    NotReported,
    RunEvent,
)

_PIPELINE_EVENTS: Final = frozenset({RunEvent.PULL_REQUEST, RunEvent.PUSH})
_SCHEDULED_EVENTS: Final = frozenset(
    {RunEvent.SCHEDULE, RunEvent.WORKFLOW_DISPATCH}
)
_FETCH_REMEDY: Final = (
    'fetch it as "Fetching pull-request heads" in tasks/README.md describes'
)
_NOT_A_RUN_OF_A_PLACE: Final = "not a run of a pipeline or a scheduled workflow"
_DOES_NOT_CONTAIN_THE_BASELINE: Final = (
    "its commit does not contain the baseline commit"
)


@dataclass(frozen=True, slots=True)
class PipelineRun:
    record: CiRunRecord
    pipeline: Pipeline

    @property
    def place(self) -> Pipeline:
        return self.pipeline


@dataclass(frozen=True, slots=True)
class ScheduledRun:
    record: CiRunRecord
    workflow: ScheduledWorkflow

    @property
    def place(self) -> ScheduledWorkflow:
        return self.workflow


type ClassifiedRun = PipelineRun | ScheduledRun


@dataclass(frozen=True, slots=True)
class RunApart:
    run: AttemptId
    reasons: tuple[str, ...]
    jobs_not_completed: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class RunStandings:
    counted_pipeline_runs: tuple[PipelineRun, ...]
    counted_scheduled_runs: tuple[ScheduledRun, ...]
    lane_sources: Mapping[LaneKey, PipelineRun]
    check_runs: Mapping[Pipeline, tuple[PipelineRun, ...]]
    runtime_pin_guard: ScheduledRun | None
    apart: tuple[RunApart, ...]
    pipeline_lanes: Mapping[Pipeline, frozenset[LaneKey]]


def _classified(record: CiRunRecord) -> ClassifiedRun | None:
    if record.workflow_path == PIPELINE_WORKFLOW:
        if record.event in _PIPELINE_EVENTS:
            return PipelineRun(record, Pipeline.of(record.event))
        return None
    if record.event not in _SCHEDULED_EVENTS:
        return None
    try:
        return ScheduledRun(record, scheduled_workflow_of(record.workflow_path))
    except NotAPlaceError:
        return None


def jobs_not_completed(record: CiRunRecord) -> tuple[JobRecord, ...]:
    return tuple(job for job in record.jobs if not job.completed)


def _job_not_completed(job: JobRecord) -> str:
    if isinstance(job.conclusion, NotReported):
        return (
            f"{job.name} (its conclusion is not reported: "
            f"{job.conclusion.reason})"
        )
    return f"{job.name} ({job.conclusion.value})"


def _qualification_reason(reason: NonQualifyingReason) -> str:
    if reason.job is None:
        return reason.kind
    return f"{reason.kind}: {reason.job}"


@dataclass(frozen=True, slots=True)
class _HeldBaselineCommit:
    commit: str
    history: CommitHistory

    def why_not_contained(self, record: CiRunRecord) -> str | None:
        if not self.history.has_commit(record.head_sha):
            return (
                f"the repository does not hold its commit {record.head_sha}; "
                f"{_FETCH_REMEDY}"
            )
        if not self.history.is_ancestor(self.commit, record.head_sha):
            return _DOES_NOT_CONTAIN_THE_BASELINE
        return None


def _held_baseline(
    inventory: BaselineInventory, history: CommitHistory
) -> _HeldBaselineCommit:
    if not history.has_commit(inventory.baseline_commit):
        raise BaselineCommitNotHeldError(
            f"the repository does not hold the baseline commit "
            f"{inventory.baseline_commit}; fetch it from origin, or name a "
            f"checkout that holds it with --checkout"
        )
    return _HeldBaselineCommit(inventory.baseline_commit, history)


def _why_apart(
    run: ClassifiedRun | None, baseline: _HeldBaselineCommit
) -> list[str]:
    if run is None:
        return [_NOT_A_RUN_OF_A_PLACE]
    reasons = (
        [
            _qualification_reason(reason)
            for reason in run.record.qualification.reasons
        ]
        if isinstance(run, PipelineRun)
        else []
    )
    not_contained = baseline.why_not_contained(run.record)
    if not_contained is not None:
        reasons.append(not_contained)
    return reasons


def _apart(
    run: ClassifiedRun | None, record: CiRunRecord, reasons: Sequence[str]
) -> RunApart | None:
    not_completed = (
        tuple(_job_not_completed(job) for job in jobs_not_completed(record))
        if isinstance(run, ScheduledRun)
        else ()
    )
    if not reasons and not not_completed:
        return None
    return RunApart(attempt_id_of(record), tuple(reasons), not_completed)


def _pipeline_runs_by_attempt(
    runs: Sequence[ClassifiedRun | None],
) -> dict[AttemptId, PipelineRun]:
    return {
        attempt_id_of(run.record): run
        for run in runs
        if isinstance(run, PipelineRun)
    }


def _check_runs(
    inventory: BaselineInventory, by_attempt: Mapping[AttemptId, PipelineRun]
) -> dict[Pipeline, tuple[PipelineRun, ...]]:
    inventory_runs = {run.run for run in inventory.runs}
    named = [
        run for attempt, run in by_attempt.items() if attempt in inventory_runs
    ]
    return {
        pipeline: runs
        for pipeline in Pipeline
        if (runs := tuple(run for run in named if run.pipeline is pipeline))
    }


def _runtime_pin_guard(
    inventory: BaselineInventory, runs: Sequence[ClassifiedRun | None]
) -> ScheduledRun | None:
    return next(
        (
            run
            for run in runs
            if isinstance(run, ScheduledRun)
            and attempt_id_of(run.record) == inventory.runtime_pin_guard_run.run
        ),
        None,
    )


def run_standings(
    records: Sequence[CiRunRecord],
    inventory: BaselineInventory,
    history: CommitHistory,
) -> RunStandings:
    baseline = _held_baseline(inventory, history)
    runs = [_classified(record) for record in records]
    counted: list[ClassifiedRun] = []
    apart: list[RunApart] = []
    for run, record in zip(runs, records, strict=True):
        reasons = _why_apart(run, baseline)
        if run is not None and not reasons:
            counted.append(run)
        if (listed := _apart(run, record, reasons)) is not None:
            apart.append(listed)
    by_attempt = _pipeline_runs_by_attempt(runs)
    return RunStandings(
        counted_pipeline_runs=tuple(
            run for run in counted if isinstance(run, PipelineRun)
        ),
        counted_scheduled_runs=tuple(
            run for run in counted if isinstance(run, ScheduledRun)
        ),
        lane_sources={
            lane.lane: by_attempt[lane.source]
            for lane in inventory.lanes
            if lane.source in by_attempt
        },
        check_runs=_check_runs(inventory, by_attempt),
        runtime_pin_guard=_runtime_pin_guard(inventory, runs),
        apart=tuple(apart),
        pipeline_lanes={
            entry.pipeline: frozenset(lane.lane for lane in entry.lanes)
            for entry in inventory.pipelines
        },
    )
