from collections.abc import Iterable, Sequence
from typing import Annotated, Literal

from pydantic import Field

from tasks.shared.baseline_coverage.accounting import Accounting
from tasks.shared.baseline_coverage.checks import CheckJudgement
from tasks.shared.baseline_coverage.coverage import Coverage, CoverageSources
from tasks.shared.baseline_coverage.lane_counts import FallenLane
from tasks.shared.baseline_coverage.ledger_entries import MalformedLedgerEntry
from tasks.shared.baseline_coverage.named_commits import (
    FromRecord,
    NamedCommitJudgement,
    NamedCommitOrigin,
    NamedCommitVerdict,
    OrdinaryChange,
)
from tasks.shared.baseline_coverage.observations import (
    ReadingNotReported,
    Sighting,
)
from tasks.shared.baseline_coverage.places import Place, place_of
from tasks.shared.baseline_coverage.references import (
    ReferenceJudgement,
    ReplacementSighting,
)
from tasks.shared.baseline_coverage.runs import (
    ClassifiedRun,
    RunApart,
    RunStandings,
)
from tasks.shared.build_measurement.record_model import RecordModel
from tasks.shared.ci_timing.baseline_inventory import (
    AttemptId,
    CheckKey,
    CommitSha,
    NotRun,
    Pipeline,
    attempt_id_of,
)
from tasks.shared.ci_timing.record import (
    NotReported,
    OperatingSystem,
)


class CountedRun(RecordModel):
    run: str
    place: str
    only_for_the_inventory: bool


class RunListedApart(RecordModel):
    run: str
    reasons: tuple[str, ...]
    checks_not_counted: tuple[str, ...]
    jobs_not_completed: tuple[str, ...]


class RunNotRead(RecordModel):
    run: str
    error: str


class MalformedEntry(RecordModel):
    section: str
    entry: str
    field: str
    problem: str


class ArgumentOrigin(RecordModel):
    kind: Literal["argument"] = "argument"


class RecordOrigin(RecordModel):
    kind: Literal["record"] = "record"
    entry: str


type OriginEntry = Annotated[
    ArgumentOrigin | RecordOrigin, Field(discriminator="kind")
]


class NamedCommitEntry(RecordModel):
    kind: OrdinaryChange
    reference: str
    commit: CommitSha
    verdict: NamedCommitVerdict
    reason: str | None
    origin: OriginEntry


class ReadingEntry(RecordModel):
    run: str
    job: str
    os: OperatingSystem | None
    subject: str
    reason: str


class MissingReference(RecordModel):
    reference: str
    found_on: tuple[OperatingSystem, ...]
    reasons: tuple[str, ...]


class MissingCheck(RecordModel):
    check: str
    reasons: tuple[str, ...]


class FallenLaneCount(RecordModel):
    leaf: str
    os: OperatingSystem
    run: str
    pipeline: Pipeline
    count: int | None
    not_reported: str | None
    expected: int


class NotRunMarker(RecordModel):
    place: str
    job: str
    step: str | None
    reason: str
    condition: str | None
    needs: tuple[str, ...]


class CheckNotRunAtBaseline(RecordModel):
    check: str
    markers: tuple[NotRunMarker, ...]


class Losses(RecordModel):
    missing_references: int
    missing_checks: int
    fallen_lane_counts: int
    malformed_entries: int
    runs_not_read: int


class FoundIn(RecordModel):
    run: str
    place: str
    os: OperatingSystem
    jobs: tuple[str, ...]


class ReplacementFound(RecordModel):
    replacement: str
    found_in: tuple[FoundIn, ...]


class ReferenceMapping(RecordModel):
    reference: str
    accounting: Accounting
    entries: tuple[str, ...]
    named_commit: NamedCommitEntry | None
    found_in: tuple[FoundIn, ...]
    replacements: tuple[ReplacementFound, ...]
    found_on: tuple[OperatingSystem, ...]
    reasons: tuple[str, ...]


class CheckMapping(RecordModel):
    check: str
    accounting: Accounting
    entries: tuple[str, ...]
    found_in: tuple[FoundIn, ...]
    markers: tuple[NotRunMarker, ...]
    reasons: tuple[str, ...]


class CoverageMapping(RecordModel):
    references: tuple[ReferenceMapping, ...]
    checks: tuple[CheckMapping, ...]


class CoverageDocument(RecordModel):
    schema_version: Literal[2] = 2
    inventory: str
    baseline_commit: CommitSha
    ledger: str
    runs_counted: tuple[CountedRun, ...]
    runs_listed_apart: tuple[RunListedApart, ...]
    runs_not_read: tuple[RunNotRead, ...]
    malformed_entries: tuple[MalformedEntry, ...]
    named_commits: tuple[NamedCommitEntry, ...]
    readings_not_reported: tuple[ReadingEntry, ...]
    missing_references: tuple[MissingReference, ...]
    missing_checks: tuple[MissingCheck, ...]
    fallen_lane_counts: tuple[FallenLaneCount, ...]
    checks_not_run_at_baseline: tuple[CheckNotRunAtBaseline, ...]
    holds: bool
    losses: Losses
    mapping: CoverageMapping | None


def _os_order(os: OperatingSystem) -> int:
    return list(OperatingSystem).index(os)


def _place_order(place: Place) -> tuple[int, str]:
    if isinstance(place, Pipeline):
        return list(Pipeline).index(place), ""
    return len(Pipeline), place


def _found_in(sightings: Iterable[Sighting]) -> tuple[FoundIn, ...]:
    in_order = sorted(
        sightings,
        key=lambda sighting: (
            _place_order(sighting.place),
            _os_order(sighting.os),
        ),
    )
    return tuple(
        FoundIn(
            run=sighting.run,
            place=str(sighting.place),
            os=sighting.os,
            jobs=sighting.jobs,
        )
        for sighting in in_order
    )


def _markers(markers: Iterable[NotRun]) -> tuple[NotRunMarker, ...]:
    return tuple(
        NotRunMarker(
            place=str(marker.venue),
            job=marker.job,
            step=marker.step,
            reason=str(marker.reason),
            condition=marker.condition,
            needs=marker.needs,
        )
        for marker in sorted(
            markers, key=lambda marker: _place_order(place_of(marker.venue))
        )
    )


def _inventory_source_runs(
    standings: RunStandings,
) -> dict[AttemptId, ClassifiedRun]:
    runtime_pin_guard = (
        ()
        if standings.runtime_pin_guard is None
        else (standings.runtime_pin_guard,)
    )
    return {
        attempt_id_of(run.record): run
        for run in (
            *standings.lane_sources.values(),
            *(run for runs in standings.check_runs.values() for run in runs),
            *runtime_pin_guard,
        )
    }


def _counted_run(
    run: ClassifiedRun, *, only_for_the_inventory: bool
) -> CountedRun:
    return CountedRun(
        run=attempt_id_of(run.record),
        place=str(run.place),
        only_for_the_inventory=only_for_the_inventory,
    )


def _runs_counted(standings: RunStandings) -> tuple[CountedRun, ...]:
    counted = [
        *standings.counted_pipeline_runs,
        *standings.counted_scheduled_runs,
    ]
    attempts = {attempt_id_of(run.record) for run in counted}
    sources = _inventory_source_runs(standings)
    sources_not_counted = [
        sources[apart.run]
        for apart in standings.apart
        if apart.run in sources and apart.run not in attempts
    ]
    return (
        *(_counted_run(run, only_for_the_inventory=False) for run in counted),
        *(
            _counted_run(run, only_for_the_inventory=True)
            for run in sources_not_counted
        ),
    )


def _run_listed_apart(
    apart: RunApart, checks_not_counted: Sequence[CheckKey]
) -> RunListedApart:
    return RunListedApart(
        run=apart.run,
        reasons=apart.reasons,
        checks_not_counted=tuple(check.text for check in checks_not_counted),
        jobs_not_completed=apart.jobs_not_completed,
    )


def _origin(origin: NamedCommitOrigin) -> ArgumentOrigin | RecordOrigin:
    if isinstance(origin, FromRecord):
        return RecordOrigin(entry=origin.entry)
    return ArgumentOrigin()


def _named_commit(judgement: NamedCommitJudgement) -> NamedCommitEntry:
    return NamedCommitEntry(
        kind=judgement.named.kind,
        reference=judgement.named.reference.text,
        commit=judgement.named.commit,
        verdict=judgement.verdict,
        reason=judgement.reason,
        origin=_origin(judgement.named.origin),
    )


def _malformed(malformed: MalformedLedgerEntry) -> MalformedEntry:
    return MalformedEntry(
        section=malformed.section,
        entry=malformed.entry,
        field=malformed.field,
        problem=malformed.problem,
    )


def _named_commits(
    judgements: Iterable[NamedCommitJudgement],
) -> tuple[NamedCommitEntry, ...]:
    kinds = list(OrdinaryChange)
    return tuple(
        _named_commit(judgement)
        for judgement in sorted(
            judgements,
            key=lambda judgement: (
                judgement.named.reference.text,
                kinds.index(judgement.named.kind),
                judgement.named.commit,
            ),
        )
    )


def _reading(reading: ReadingNotReported) -> ReadingEntry:
    return ReadingEntry(
        run=reading.run,
        job=reading.job,
        os=reading.os,
        subject=str(reading.subject),
        reason=str(reading.reason),
    )


def _fallen(fallen: FallenLane) -> FallenLaneCount:
    count, not_reported = (
        (None, str(fallen.count.reason))
        if isinstance(fallen.count, NotReported)
        else (fallen.count.value, None)
    )
    return FallenLaneCount(
        leaf=fallen.lane.leaf,
        os=fallen.lane.os,
        run=fallen.run,
        pipeline=fallen.pipeline,
        count=count,
        not_reported=not_reported,
        expected=fallen.expected,
    )


def _fallen_lane_counts(
    fallen: Iterable[FallenLane],
) -> tuple[FallenLaneCount, ...]:
    pipelines = list(Pipeline)
    return tuple(
        _fallen(each)
        for each in sorted(
            fallen,
            key=lambda each: (
                each.lane.leaf,
                _os_order(each.lane.os),
                pipelines.index(each.pipeline),
            ),
        )
    )


def _replacement(found: ReplacementSighting) -> ReplacementFound:
    return ReplacementFound(
        replacement=found.replacement.text,
        found_in=_found_in(found.sightings),
    )


def _reference_mapping(judgement: ReferenceJudgement) -> ReferenceMapping:
    return ReferenceMapping(
        reference=judgement.reference.text,
        accounting=judgement.accounting,
        entries=judgement.entries,
        named_commit=None
        if judgement.named_commit is None
        else _named_commit(judgement.named_commit),
        found_in=_found_in(judgement.sightings),
        replacements=tuple(
            _replacement(found)
            for found in sorted(
                judgement.replacements,
                key=lambda found: found.replacement.text,
            )
        ),
        found_on=judgement.found_on,
        reasons=judgement.reasons,
    )


def _check_mapping(judgement: CheckJudgement) -> CheckMapping:
    return CheckMapping(
        check=judgement.check.text,
        accounting=judgement.accounting,
        entries=judgement.entries,
        found_in=_found_in(judgement.sightings),
        markers=_markers(judgement.not_run),
        reasons=judgement.reasons,
    )


def _by_reference(
    judgements: Iterable[ReferenceJudgement],
) -> list[ReferenceJudgement]:
    return sorted(judgements, key=lambda judgement: judgement.reference.text)


def _by_check(judgements: Iterable[CheckJudgement]) -> list[CheckJudgement]:
    return sorted(judgements, key=lambda judgement: judgement.check.text)


def _accounted_as(
    accounting: Accounting, judgements: Iterable[CheckJudgement]
) -> list[CheckJudgement]:
    return [j for j in _by_check(judgements) if j.accounting is accounting]


def _mapping(coverage: Coverage) -> CoverageMapping:
    return CoverageMapping(
        references=tuple(
            _reference_mapping(judgement)
            for judgement in _by_reference(coverage.references)
        ),
        checks=tuple(
            _check_mapping(judgement)
            for judgement in _by_check(coverage.checks)
        ),
    )


def coverage_document(
    coverage: Coverage, sources: CoverageSources, *, mapping: bool
) -> CoverageDocument:
    missing_references = [
        judgement
        for judgement in _by_reference(coverage.references)
        if judgement.accounting is Accounting.MISSING
    ]
    missing_checks = _accounted_as(Accounting.MISSING, coverage.checks)
    return CoverageDocument(
        inventory=str(sources.inventory),
        baseline_commit=coverage.inventory.baseline_commit,
        ledger=str(sources.ledger),
        runs_counted=_runs_counted(coverage.standings),
        runs_listed_apart=tuple(
            _run_listed_apart(
                apart, coverage.checks_not_counted.get(apart.run, ())
            )
            for apart in coverage.standings.apart
        ),
        runs_not_read=tuple(
            RunNotRead(run=unread.run, error=unread.error)
            for unread in coverage.unread
        ),
        malformed_entries=tuple(
            _malformed(malformed) for malformed in coverage.malformed
        ),
        named_commits=_named_commits(coverage.named_commits),
        readings_not_reported=tuple(
            _reading(reading) for reading in coverage.not_reported
        ),
        missing_references=tuple(
            MissingReference(
                reference=judgement.reference.text,
                found_on=judgement.found_on,
                reasons=judgement.reasons,
            )
            for judgement in missing_references
        ),
        missing_checks=tuple(
            MissingCheck(check=judgement.check.text, reasons=judgement.reasons)
            for judgement in missing_checks
        ),
        fallen_lane_counts=_fallen_lane_counts(coverage.fallen),
        checks_not_run_at_baseline=tuple(
            CheckNotRunAtBaseline(
                check=judgement.check.text,
                markers=_markers(judgement.not_run),
            )
            for judgement in _accounted_as(
                Accounting.NOT_RUN_AT_BASELINE, coverage.checks
            )
        ),
        holds=coverage.holds,
        losses=Losses(
            missing_references=len(missing_references),
            missing_checks=len(missing_checks),
            fallen_lane_counts=len(coverage.fallen),
            malformed_entries=len(coverage.malformed),
            runs_not_read=len(coverage.unread),
        ),
        mapping=_mapping(coverage) if mapping else None,
    )


def coverage_document_text(document: CoverageDocument) -> str:
    return document.model_dump_json(indent=2) + "\n"


def parse_coverage_document(text: str) -> CoverageDocument:
    return CoverageDocument.model_validate_json(text)
