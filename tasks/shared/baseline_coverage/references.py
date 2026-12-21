from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Final

from tasks.shared.baseline_coverage.accounting import Accounting
from tasks.shared.baseline_coverage.gate_changes import (
    GateChangeLedger,
    ReferenceReplacement,
)
from tasks.shared.baseline_coverage.named_commits import (
    NamedCommitJudgement,
    OrdinaryChange,
)
from tasks.shared.baseline_coverage.observations import (
    ReadingNotReported,
    RunsShown,
    Sighting,
)
from tasks.shared.baseline_coverage.places import baseline_pipelines
from tasks.shared.ci_timing.baseline_inventory import (
    BaselineInventory,
    LaneKey,
    Pipeline,
    TestReference,
)
from tasks.shared.ci_timing.record import OperatingSystem

_BY_NAMED_COMMIT: Final = {
    OrdinaryChange.REMOVED: Accounting.REMOVED_BY_NAMED_COMMIT,
    OrdinaryChange.RENAMED: Accounting.RENAMED_BY_NAMED_COMMIT,
}


@dataclass(frozen=True, slots=True)
class ReplacementSighting:
    replacement: TestReference
    sightings: tuple[Sighting, ...]


@dataclass(frozen=True, slots=True)
class ReferenceJudgement:
    reference: TestReference
    accounting: Accounting
    sightings: tuple[Sighting, ...]
    entries: tuple[str, ...]
    replacements: tuple[ReplacementSighting, ...]
    named_commit: NamedCommitJudgement | None
    reasons: tuple[str, ...]
    found_on: tuple[OperatingSystem, ...]


def _no_counted_run(pipeline: Pipeline) -> str:
    return f"no counted run of {pipeline} in the set"


def _in_order(pipelines: Iterable[Pipeline]) -> list[Pipeline]:
    wanted = set(pipelines)
    return [pipeline for pipeline in Pipeline if pipeline in wanted]


def _reading(reading: ReadingNotReported) -> str:
    return (
        f"in {reading.run}, job {reading.job}, {reading.subject} not "
        f"reported: {reading.reason}"
    )


@dataclass(frozen=True, slots=True)
class _ReferenceJudge:
    inventory: BaselineInventory
    ledger: GateChangeLedger
    shown: RunsShown

    def by_named_commit(
        self, reference: TestReference, named: NamedCommitJudgement
    ) -> ReferenceJudgement:
        return ReferenceJudgement(
            reference=reference,
            accounting=_BY_NAMED_COMMIT[named.named.kind]
            if named.accepted
            else Accounting.MISSING,
            sightings=(),
            entries=(),
            replacements=(),
            named_commit=named,
            reasons=() if named.reason is None else (named.reason,),
            found_on=() if named.accepted else self._found_on(reference),
        )

    def by_runs(self, reference: TestReference) -> ReferenceJudgement:
        pipelines = baseline_pipelines(reference, self.inventory)
        removals = [
            removal
            for removal in self.ledger.removals_of(reference)
            if removal.pipelines & pipelines
        ]
        replacements = [
            replacement
            for replacement in self.ledger.replacements_of(reference)
            if replacement.pipelines & pipelines
        ]
        residual = pipelines.difference(
            *(item.pipelines for item in (*removals, *replacements))
        )
        sightings = self._sightings(reference, residual)
        reasons = [
            reason
            for replacement in replacements
            for reason in self._replacement_not_found(replacement, pipelines)
        ]
        if residual and not sightings:
            reasons.extend(self._not_sighted(reference, residual))
        replaced = tuple(
            self._replacement_sighting(replacement, pipelines)
            for replacement in replacements
        )
        return ReferenceJudgement(
            reference=reference,
            accounting=_accounting(reasons, replaced, residual),
            sightings=sightings,
            entries=tuple(
                dict.fromkeys(item.entry for item in (*removals, *replacements))
            ),
            replacements=replaced,
            named_commit=None,
            reasons=tuple(dict.fromkeys(reasons)),
            found_on=self._found_on(reference) if reasons else (),
        )

    def _sightings(
        self, reference: TestReference, pipelines: Iterable[Pipeline]
    ) -> tuple[Sighting, ...]:
        return tuple(
            sighting
            for pipeline in _in_order(pipelines)
            for sighting in self.shown.sightings_of_reference(
                reference, pipeline
            )
        )

    def _counted_sightings(
        self, reference: TestReference, pipeline: Pipeline
    ) -> tuple[Sighting, ...]:
        counted = {shows.run for shows in self.shown.counted.get(pipeline, ())}
        return tuple(
            sighting
            for sighting in self.shown.sightings_of_reference(
                reference, pipeline
            )
            if sighting.run in counted
        )

    def _replacement_sighting(
        self, replacement: ReferenceReplacement, pipelines: frozenset[Pipeline]
    ) -> ReplacementSighting:
        return ReplacementSighting(
            replacement=replacement.replacement,
            sightings=tuple(
                sighting
                for pipeline in _in_order(replacement.pipelines & pipelines)
                for sighting in self._counted_sightings(
                    replacement.replacement, pipeline
                )
            ),
        )

    def _replacement_not_found(
        self, replacement: ReferenceReplacement, pipelines: frozenset[Pipeline]
    ) -> list[str]:
        expected = replacement.replacement
        return [
            f"replacement {expected.text} not found in a counted run of "
            f"{pipeline}"
            if self.shown.has_counted_run(pipeline)
            else f"replacement {expected.text}: {_no_counted_run(pipeline)}"
            for pipeline in _in_order(replacement.pipelines & pipelines)
            if not self._counted_sightings(expected, pipeline)
        ]

    def _not_sighted(
        self, reference: TestReference, pipelines: Iterable[Pipeline]
    ) -> list[str]:
        lane = LaneKey(leaf=reference.leaf, os=reference.os)
        reasons: list[str] = []
        for pipeline in _in_order(pipelines):
            if self._answers_for(lane, pipeline):
                reasons.append(f"not found in a counted run of {pipeline}")
                reasons.extend(self._readings_hiding(lane, pipeline))
            else:
                reasons.append(_no_counted_run(pipeline))
        return reasons

    def _answers_for(self, lane: LaneKey, pipeline: Pipeline) -> bool:
        return self.shown.has_counted_run(pipeline) or any(
            lane in compared.answers_for
            for compared in self.shown.lane_counts(pipeline)
        )

    def _readings_hiding(self, lane: LaneKey, pipeline: Pipeline) -> list[str]:
        subjects = {"os", "lanes", f"lane {lane.leaf} identities"}
        return [
            _reading(reading)
            for shows in (
                *self.shown.counted.get(pipeline, ()),
                *self.shown.sources.get(pipeline, ()),
            )
            for reading in shows.not_reported
            if reading.subject in subjects and reading.os in (lane.os, None)
        ]

    def _found_on(
        self, reference: TestReference
    ) -> tuple[OperatingSystem, ...]:
        return tuple(
            os
            for os in OperatingSystem
            if self._sightings(
                reference.model_copy(update={"os": os}), Pipeline
            )
        )


def _accounting(
    reasons: Sequence[str],
    replaced: Sequence[ReplacementSighting],
    residual: frozenset[Pipeline],
) -> Accounting:
    if reasons:
        return Accounting.MISSING
    if replaced:
        return Accounting.REPLACED_BY_GATE_CHANGE
    if not residual:
        return Accounting.REMOVED_BY_GATE_CHANGE
    return Accounting.STILL_RUNS


def _named_by_reference(
    named: Sequence[NamedCommitJudgement],
) -> Mapping[TestReference, NamedCommitJudgement]:
    by_reference: dict[TestReference, NamedCommitJudgement] = {}
    for judgement in named:
        reference = judgement.named.reference
        if judgement.accepted or reference not in by_reference:
            by_reference[reference] = judgement
    return by_reference


def judge_references(
    inventory: BaselineInventory,
    ledger: GateChangeLedger,
    named: Sequence[NamedCommitJudgement],
    shown: RunsShown,
) -> tuple[ReferenceJudgement, ...]:
    judge = _ReferenceJudge(inventory, ledger, shown)
    named_by_reference = _named_by_reference(named)
    references = dict.fromkeys(
        sourced.reference for sourced in inventory.references()
    )
    return tuple(
        judge.by_runs(reference)
        if (by_commit := named_by_reference.get(reference)) is None
        else judge.by_named_commit(reference, by_commit)
        for reference in references
    )
