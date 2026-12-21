from collections.abc import Sequence
from dataclasses import dataclass

from tasks.shared.baseline_coverage.gate_changes import (
    GateChangeLedger,
    LaneRemovalExtent,
)
from tasks.shared.baseline_coverage.named_commits import (
    NamedCommitJudgement,
    OrdinaryChange,
)
from tasks.shared.baseline_coverage.observations import (
    ComparedRun,
    LaneComparison,
    RunsShown,
)
from tasks.shared.ci_timing.baseline_inventory import (
    AttemptId,
    BaselineInventory,
    LaneKey,
    Pipeline,
    PipelineLane,
    TestReference,
)
from tasks.shared.ci_timing.record import NotReported, Reading, Reported

_READINGS_HIDING_A_LANE = frozenset({"os", "lanes"})


@dataclass(frozen=True, slots=True)
class FallenLane:
    lane: LaneKey
    run: AttemptId
    pipeline: Pipeline
    count: Reading[int]
    expected: int


def _baseline_count(lane: LaneKey, inventory: BaselineInventory) -> int:
    return next(
        entry.baseline_count for entry in inventory.lanes if entry.lane == lane
    )


def _references_of(
    lane: LaneKey, inventory: BaselineInventory
) -> frozenset[TestReference]:
    return frozenset(
        sourced.reference
        for sourced in inventory.references()
        if sourced.reference.leaf == lane.leaf
        and sourced.reference.os == lane.os
    )


def expected_count(
    lane: LaneKey,
    pipeline: Pipeline,
    inventory: BaselineInventory,
    ledger: GateChangeLedger,
    named: Sequence[NamedCommitJudgement],
) -> int:
    removed_by_commit = {
        judgement.named.reference
        for judgement in named
        if judgement.accepted and judgement.named.kind is OrdinaryChange.REMOVED
    }
    gone = {
        reference
        for reference in _references_of(lane, inventory)
        if reference in removed_by_commit
        or any(
            pipeline in item.pipelines
            for item in (
                *ledger.removals_of(reference),
                *ledger.replacements_of(reference),
            )
        )
    }
    baseline_references = {
        sourced.reference for sourced in inventory.references()
    }
    added = ledger.replacements_into(lane, pipeline) - baseline_references
    return _baseline_count(lane, inventory) - len(gone) + len(added)


def _hiding_reading(compared: ComparedRun, lane: LaneKey) -> NotReported | None:
    return next(
        (
            NotReported(reason=reading.reason)
            for reading in compared.shows.not_reported
            if reading.subject in _READINGS_HIDING_A_LANE
            and reading.os in (lane.os, None)
        ),
        None,
    )


def _below(count: Reading[int], expected: int) -> bool:
    return isinstance(count, NotReported) or count.value < expected


@dataclass(frozen=True, slots=True)
class _LaneCountJudge:
    inventory: BaselineInventory
    ledger: GateChangeLedger
    named: Sequence[NamedCommitJudgement]

    def fallen_in(
        self, compared: ComparedRun, pipeline: Pipeline
    ) -> list[FallenLane]:
        fallen: list[FallenLane] = []
        for pipeline_lane in self.inventory.pipeline(pipeline).lanes:
            lane = pipeline_lane.lane
            if lane not in compared.answers_for or self._removed_from_every_run(
                lane, pipeline
            ):
                continue
            count = self._count_to_compare(compared, pipeline_lane, pipeline)
            expected = self._expected(compared, lane, pipeline)
            if count is not None and _below(count, expected):
                fallen.append(
                    FallenLane(
                        lane, compared.shows.run, pipeline, count, expected
                    )
                )
        return fallen

    def _expected(
        self, compared: ComparedRun, lane: LaneKey, pipeline: Pipeline
    ) -> int:
        if compared.compared_with is LaneComparison.BASELINE_COUNT:
            return _baseline_count(lane, self.inventory)
        return expected_count(
            lane, pipeline, self.inventory, self.ledger, self.named
        )

    def _count_to_compare(
        self,
        compared: ComparedRun,
        pipeline_lane: PipelineLane,
        pipeline: Pipeline,
    ) -> Reading[int] | None:
        lane = pipeline_lane.lane
        if (shown := compared.shows.lanes.get(lane)) is not None:
            return shown.count
        if pipeline_lane.ran_only_in:
            return None
        if (hidden := _hiding_reading(compared, lane)) is not None:
            return hidden
        if self.ledger.lane_removals_of(lane, pipeline):
            return None
        return Reported(value=0)

    def _removed_from_every_run(
        self, lane: LaneKey, pipeline: Pipeline
    ) -> bool:
        return any(
            removal.extent is LaneRemovalExtent.EVERY_RUN
            for removal in self.ledger.lane_removals_of(lane, pipeline)
        )


def fallen_lanes(
    inventory: BaselineInventory,
    ledger: GateChangeLedger,
    named: Sequence[NamedCommitJudgement],
    shown: RunsShown,
) -> tuple[FallenLane, ...]:
    judge = _LaneCountJudge(inventory, ledger, named)
    return tuple(
        fallen
        for pipeline in Pipeline
        for compared in shown.lane_counts(pipeline)
        for fallen in judge.fallen_in(compared, pipeline)
    )
