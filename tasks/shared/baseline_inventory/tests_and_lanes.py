from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass

from tasks.shared.baseline_inventory.choices import ContractBug
from tasks.shared.baseline_inventory.derived_runs import (
    in_attempt_order,
    runs_of,
)
from tasks.shared.baseline_inventory.errors import (
    LaneCountMismatchError,
    LaneIdentitiesNotReportedError,
)
from tasks.shared.ci_timing.baseline_inventory import (
    AttemptId,
    BaselineLane,
    BaselineTest,
    LaneKey,
    LaneReferences,
    Pipeline,
    PipelineLane,
    SourcedReference,
    TestReference,
    attempt_id_of,
    lane_order,
    lane_references_of,
)
from tasks.shared.ci_timing.record import (
    CiRunRecord,
    ExecutedTest,
    LaneRecord,
    NotReported,
    NotReportedReason,
    OperatingSystem,
    Reading,
    Reported,
)


@dataclass(frozen=True, slots=True)
class LegCount:
    job: str
    count: Reading[int]
    runner_count: Reading[int]
    identity_count: Reading[int]


@dataclass(frozen=True, slots=True)
class RunLaneCount:
    lane: LaneKey
    legs: tuple[LegCount, ...]
    contract_bugs: tuple[ContractBug, ...]


@dataclass(frozen=True, slots=True)
class RunLaneCounts:
    run: AttemptId
    commit: str
    lanes: tuple[RunLaneCount, ...]


type LaneCountsByRun = tuple[RunLaneCounts, ...]


@dataclass(frozen=True, slots=True)
class LeafIdentitiesOnOneOs:
    leaf: str
    os: OperatingSystem
    tests: tuple[ExecutedTest, ...]


type OneOsIdentities = tuple[LeafIdentitiesOnOneOs, ...]


@dataclass(frozen=True, slots=True)
class IdentityInSomeLegs:
    lane: LaneKey
    test: ExecutedTest
    legs: tuple[str, ...]


type LaneSources = Mapping[LaneKey, CiRunRecord]


@dataclass(frozen=True, slots=True)
class _Leg:
    job: str
    record: LaneRecord


def _legs_of(run: CiRunRecord, lane: LaneKey) -> Iterator[_Leg]:
    for job in run.jobs:
        if not (job.ran and job.os == Reported(value=lane.os)):
            continue
        if isinstance(job.lanes, Reported):
            for leg in job.lanes.value:
                if leg.leaf == lane.leaf:
                    yield _Leg(job.name, leg)


_OS_ORDER = {os: position for position, os in enumerate(OperatingSystem)}


def _test_order(test: ExecutedTest) -> tuple[bool, str, str]:
    return (test.pass_label is not None, test.pass_label or "", test.name)


def baseline_tests(lane_sources: LaneSources) -> tuple[BaselineTest, ...]:
    sourced: dict[tuple[str, ExecutedTest], list[SourcedReference]] = {}
    for lane, references in _vouched_lane_references(lane_sources).items():
        run = attempt_id_of(lane_sources[lane])
        for reference in references:
            sourced.setdefault((lane.leaf, reference.test), []).append(
                SourcedReference(reference=reference, run=run)
            )
    entries = []
    for (leaf, test), references in sourced.items():
        ordered = tuple(
            sorted(references, key=lambda s: _OS_ORDER[s.reference.os])
        )
        entries.append(
            BaselineTest(
                leaf=leaf,
                test=test,
                oses=tuple(s.reference.os for s in ordered),
                references=ordered,
            )
        )
    return tuple(
        sorted(
            entries, key=lambda entry: (entry.leaf, *_test_order(entry.test))
        )
    )


def baseline_lanes(lane_sources: LaneSources) -> tuple[BaselineLane, ...]:
    return tuple(
        BaselineLane(
            lane=lane,
            baseline_count=len(references),
            source=attempt_id_of(lane_sources[lane]),
        )
        for lane, references in _vouched_lane_references(lane_sources).items()
    )


def one_os_identities(lane_sources: LaneSources) -> OneOsIdentities:
    oses_of_leaf: dict[str, set[OperatingSystem]] = {}
    for lane in lane_sources:
        oses_of_leaf.setdefault(lane.leaf, set()).add(lane.os)
    alone: dict[LaneKey, list[ExecutedTest]] = {}
    for entry in baseline_tests(lane_sources):
        if len(entry.oses) == 1 and len(oses_of_leaf[entry.leaf]) > 1:
            lane = LaneKey(leaf=entry.leaf, os=entry.oses[0])
            alone.setdefault(lane, []).append(entry.test)
    return tuple(
        LeafIdentitiesOnOneOs(leaf=lane.leaf, os=lane.os, tests=tuple(tests))
        for lane, tests in sorted(
            alone.items(), key=lambda entry: lane_order(entry[0])
        )
    )


def identities_in_some_legs(
    lane_sources: LaneSources,
) -> tuple[IdentityInSomeLegs, ...]:
    found: list[IdentityInSomeLegs] = []
    for lane in sorted(lane_sources, key=lane_order):
        legs = list(_legs_of(lane_sources[lane], lane))
        legs_of_test: dict[ExecutedTest, list[str]] = {}
        for leg in legs:
            if isinstance(leg.record.identities, Reported):
                for test in dict.fromkeys(leg.record.identities.value):
                    legs_of_test.setdefault(test, []).append(leg.job)
        found.extend(
            IdentityInSomeLegs(lane=lane, test=test, legs=tuple(jobs))
            for test, jobs in sorted(
                legs_of_test.items(), key=lambda entry: _test_order(entry[0])
            )
            if len(jobs) < len(legs)
        )
    return tuple(found)


def pipeline_lanes(
    the_set: Sequence[CiRunRecord],
) -> Mapping[Pipeline, tuple[PipelineLane, ...]]:
    return {
        pipeline: _lanes_of_pipeline(runs_of(pipeline, the_set))
        for pipeline in Pipeline
    }


def _lanes_of_pipeline(
    runs: Sequence[CiRunRecord],
) -> tuple[PipelineLane, ...]:
    ran_in: dict[LaneKey, list[AttemptId]] = {}
    for run in runs:
        for lane in lane_references_of(run):
            ran_in.setdefault(lane, []).append(attempt_id_of(run))
    return tuple(
        PipelineLane(
            lane=lane,
            ran_only_in=()
            if len(ran_in[lane]) == len(runs)
            else tuple(ran_in[lane]),
        )
        for lane in sorted(ran_in, key=lane_order)
    )


def pipeline_only_lanes(
    lanes: Mapping[Pipeline, tuple[PipelineLane, ...]],
) -> Mapping[Pipeline, tuple[LaneKey, ...]]:
    run_by = {
        pipeline: [entry.lane for entry in entries]
        for pipeline, entries in lanes.items()
    }
    return {
        pipeline: tuple(
            lane
            for lane in run_by[pipeline]
            if not any(
                lane in run_by[other] for other in run_by if other != pipeline
            )
        )
        for pipeline in run_by
    }


def _identity_count(leg: LaneRecord) -> Reading[int]:
    if isinstance(leg.identities, NotReported):
        return leg.identities
    return Reported(value=len(set(leg.identities.value)))


def _leg_count(leg: _Leg) -> LegCount:
    return LegCount(
        job=leg.job,
        count=leg.record.count,
        runner_count=leg.record.runner_reported_run,
        identity_count=_identity_count(leg.record),
    )


def _run_lane_counts(
    run: CiRunRecord, contract_bugs: Sequence[ContractBug]
) -> RunLaneCounts:
    run_id = attempt_id_of(run)
    return RunLaneCounts(
        run=run_id,
        commit=run.head_sha,
        lanes=tuple(
            RunLaneCount(
                lane=lane,
                legs=tuple(_leg_count(leg) for leg in _legs_of(run, lane)),
                contract_bugs=tuple(
                    bug
                    for bug in contract_bugs
                    if (bug.run, bug.lane) == (run_id, lane)
                ),
            )
            for lane in lane_references_of(run)
        ),
    )


def lane_counts_by_run(
    the_set: Sequence[CiRunRecord], *, contract_bugs: Sequence[ContractBug]
) -> LaneCountsByRun:
    return tuple(
        _run_lane_counts(run, contract_bugs)
        for run in in_attempt_order(the_set)
    )


_UNVOUCHED_REMEDY = (
    "leave the run out of the_set, or fix how the tool reads the lane's "
    "runner and save the run again"
)


def _sourced_from(lane: LaneKey, run: CiRunRecord) -> str:
    return (
        f"lane {lane.leaf} on {lane.os}, sourced from run {attempt_id_of(run)}"
    )


def _vouched[T](
    reading: Reading[T], refusal: Callable[[NotReportedReason], Exception]
) -> T:
    if isinstance(reading, NotReported):
        raise refusal(reading.reason)
    return reading.value


def _refuse_unvouched_leg(lane: LaneKey, run: CiRunRecord, leg: _Leg) -> None:
    where = f"{_sourced_from(lane, run)}, has leg {leg.job!r}"

    def tests_not_reported(reason: NotReportedReason) -> Exception:
        return LaneIdentitiesNotReportedError(
            f"{where}, whose tests are not reported: {reason}; "
            f"{_UNVOUCHED_REMEDY}"
        )

    def count_not_reported(reason: NotReportedReason) -> Exception:
        return LaneCountMismatchError(
            f"{where}, whose count cannot be shown equal to its runner's: "
            f"{reason}; {_UNVOUCHED_REMEDY}"
        )

    record = leg.record
    distinct = len(set(_vouched(record.identities, tests_not_reported)))
    count = _vouched(record.count, count_not_reported)
    runner_count = _vouched(record.runner_reported_run, count_not_reported)
    if count != runner_count or count != distinct:
        raise LaneCountMismatchError(
            f"{where}, which counts {count} tests, its runner "
            f"{runner_count}, but names {distinct} distinct tests; "
            f"{_UNVOUCHED_REMEDY}"
        )


def _vouched_references(
    lane: LaneKey, run: CiRunRecord, references: LaneReferences
) -> frozenset[TestReference]:
    for leg in _legs_of(run, lane):
        _refuse_unvouched_leg(lane, run, leg)
    if isinstance(references, NotReported):
        raise LaneIdentitiesNotReportedError(
            f"{_sourced_from(lane, run)}, names no tests: "
            f"{references.reason}; {_UNVOUCHED_REMEDY}"
        )
    return references.value


def _vouched_lane_references(
    lane_sources: LaneSources,
) -> dict[LaneKey, frozenset[TestReference]]:
    of_run: dict[AttemptId, Mapping[LaneKey, LaneReferences]] = {}
    vouched: dict[LaneKey, frozenset[TestReference]] = {}
    for lane in sorted(lane_sources, key=lane_order):
        run = lane_sources[lane]
        run_id = attempt_id_of(run)
        if run_id not in of_run:
            of_run[run_id] = lane_references_of(run)
        vouched[lane] = _vouched_references(lane, run, of_run[run_id][lane])
    return vouched


def _refuse_jobs_with_unreported_lanes(the_set: Sequence[CiRunRecord]) -> None:
    for run in the_set:
        lane_references_of(run)


def refuse_unvouched_lanes(
    the_set: Sequence[CiRunRecord], lane_sources: LaneSources
) -> None:
    _refuse_jobs_with_unreported_lanes(the_set)
    _vouched_lane_references(lane_sources)
