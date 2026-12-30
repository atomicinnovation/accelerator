from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum, unique
from fractions import Fraction
from itertools import pairwise
from math import ceil
from typing import Final, override

from tasks.shared.ci_log_contract import PINNED_CHECKSUM, ProbePart
from tasks.shared.ci_timing.calibration_file import (
    CalibrationEntry,
    CalibrationOutcome,
    EntryClass,
    Span,
)
from tasks.shared.ci_timing.comparison import (
    Arm,
)
from tasks.shared.ci_timing.errors import (
    MixedRunnerLabelsError,
    NoRepetitionInTheStratumError,
)
from tasks.shared.ci_timing.exact_arithmetic import exactly
from tasks.shared.ci_timing.experiment_jobs import (
    repetition_arm,
    repetition_number,
)
from tasks.shared.ci_timing.left_out import LeftOutReason
from tasks.shared.ci_timing.probe_step import runs_the_probe
from tasks.shared.ci_timing.record import (
    CiRunRecord,
    JobRecord,
    NotReported,
    NotReportedReason,
    OperatingSystem,
    ProbeDidNotMeasure,
    Reading,
    Reported,
    RunnerSpeed,
    RustCache,
)
from tasks.shared.ci_timing.stratum import Stratum

SPEED_GROUPING_TASK: Final = "test:integration:release-guard"
MAXIMUM_CALIBRATION_REPETITIONS: Final = 40
MINIMUM_WARM_REPETITIONS: Final = 20
SPEED_GROUP_GAP: Final = Fraction(1, 10)
SEPARATION_IN_GUARD_BANDS: Final = 2
_MACOS = frozenset({OperatingSystem.MACOS, OperatingSystem.MACOS_INTEL})
ONE_GROUP_CLASSIFYING_PART: Final = ProbePart.ALL_CORE


@dataclass(frozen=True, slots=True)
class GroupingFigureMissing:
    grouping_task: str

    @override
    def __str__(self) -> str:
        return f"the job reports no Finished in figure for {self.grouping_task}"


type UnusableReason = (
    NotReportedReason | ProbeDidNotMeasure | GroupingFigureMissing
)


@unique
class Coldness(StrEnum):
    RUST_CACHE_NOT_REPORTED = "rust-cache not reported"
    NO_RESTORE = "no rust-cache restore read"
    RESTORE_NOT_FULLY_MATCHED = "a rust-cache restore did not fully match"


@dataclass(frozen=True, slots=True)
class PartReading:
    part: ProbePart
    figure: Fraction
    lowest: Fraction
    highest: Fraction

    @property
    def spread(self) -> Fraction:
        return self.highest - self.lowest


@dataclass(frozen=True, slots=True)
class UsableRepetition:
    run: str
    job: str
    repetition: int
    arm: Arm
    cold_because: Coldness | None
    grouping_seconds: Fraction
    runner_labels: tuple[str, ...]
    speed: tuple[PartReading, ...]
    probe_step_seconds: Fraction

    @property
    def warm(self) -> bool:
        return self.cold_because is None

    def reading(self, part: ProbePart) -> PartReading:
        return next(each for each in self.speed if each.part is part)


@dataclass(frozen=True, slots=True)
class UnusableRepetition:
    run: str
    job: str
    repetition: int
    arm: Arm
    reasons: tuple[UnusableReason, ...]


@dataclass(frozen=True, slots=True)
class LeftOutRepetition:
    run: str
    job: str
    repetition: int
    arm: Arm
    reason: LeftOutReason


@dataclass(frozen=True, slots=True)
class RepetitionThatDidNotRun:
    run: str
    job: str
    repetition: int
    arm: Arm


type ConsideredRepetition = UsableRepetition | UnusableRepetition


@dataclass(frozen=True, slots=True)
class CalibrationRepetitions:
    grouping_task: str
    considered: tuple[ConsideredRepetition, ...]
    did_not_run: tuple[RepetitionThatDidNotRun, ...]
    left_out: tuple[LeftOutRepetition, ...]


def _coldness(cache: Reading[RustCache]) -> Coldness | None:
    if not isinstance(cache, Reported):
        return Coldness.RUST_CACHE_NOT_REPORTED
    if not cache.value.restores:
        return Coldness.NO_RESTORE
    if not all(restore.full_match for restore in cache.value.restores):
        return Coldness.RESTORE_NOT_FULLY_MATCHED
    return None


def _grouping_seconds(job: JobRecord, grouping_task: str) -> Fraction | None:
    if not isinstance(job.tasks, Reported):
        return None
    for task in job.tasks.value:
        if task.name == grouping_task and isinstance(
            task.finished_in_seconds, Reported
        ):
            return exactly(task.finished_in_seconds.value)
    return None


def _probe_step_seconds(job: JobRecord) -> Fraction:
    return sum(
        (
            exactly(step.execution_seconds.value)
            for step in job.steps
            if runs_the_probe(step.command)
            and isinstance(step.execution_seconds, Reported)
        ),
        start=Fraction(0),
    )


def _readings(speed: RunnerSpeed) -> tuple[PartReading, ...]:
    return tuple(
        PartReading(
            part.part,
            exactly(part.figure_seconds),
            exactly(part.lowest_seconds),
            exactly(part.highest_seconds),
        )
        for part in speed.parts
    )


def _considered(
    run: str, job: JobRecord, repetition: int, arm: Arm, grouping_task: str
) -> ConsideredRepetition:
    grouping = _grouping_seconds(job, grouping_task)
    if isinstance(job.runner_speed, Reported) and grouping is not None:
        return UsableRepetition(
            run=run,
            job=job.name,
            repetition=repetition,
            arm=arm,
            cold_because=_coldness(job.rust_cache),
            grouping_seconds=grouping,
            runner_labels=job.runner_labels,
            speed=_readings(job.runner_speed.value),
            probe_step_seconds=_probe_step_seconds(job),
        )
    reasons: list[UnusableReason] = []
    match job.runner_speed:
        case ProbeDidNotMeasure():
            reasons.append(job.runner_speed)
        case NotReported(reason=reason):
            reasons.append(reason)
        case Reported():
            pass
    if grouping is None:
        reasons.append(GroupingFigureMissing(grouping_task))
    return UnusableRepetition(run, job.name, repetition, arm, tuple(reasons))


def _arm_order(arm: Arm) -> int:
    return list(Arm).index(arm)


def _require_a_repetition_to_consider(
    repetitions: CalibrationRepetitions, stratum: Stratum
) -> None:
    if repetitions.considered or repetitions.did_not_run:
        return
    refusal = (
        f"the experiment holds no repetition of the {stratum} stratum to "
        f"consider"
    )
    if repetitions.left_out:
        reasons = ", ".join(
            dict.fromkeys(each.reason for each in repetitions.left_out)
        )
        refusal += (
            f"; {len(repetitions.left_out)} repetitions are left out: {reasons}"
        )
    raise NoRepetitionInTheStratumError(refusal)


def calibration_repetitions(
    records: Sequence[CiRunRecord], stratum: Stratum, grouping_task: str
) -> CalibrationRepetitions:
    considered: list[ConsideredRepetition] = []
    did_not_run: list[RepetitionThatDidNotRun] = []
    left_out: list[LeftOutRepetition] = []
    for record in records:
        run = f"{record.run_id}/{record.attempt}"
        for job in record.jobs:
            number = repetition_number(job.name)
            named_arm = repetition_arm(job.name)
            if number is None or named_arm is None:
                continue
            arm = Arm(named_arm)
            if job.ran_in_a_mac_vm:
                left_out.append(
                    LeftOutRepetition(
                        run,
                        job.name,
                        number,
                        arm,
                        LeftOutReason.RUNS_IN_A_MAC_VM,
                    )
                )
                continue
            if not stratum.holds(job):
                continue
            if not job.ran:
                did_not_run.append(
                    RepetitionThatDidNotRun(run, job.name, number, arm)
                )
            elif reason := stratum.reason_to_leave_out(job):
                left_out.append(
                    LeftOutRepetition(run, job.name, number, arm, reason)
                )
            else:
                considered.append(
                    _considered(run, job, number, arm, grouping_task)
                )
    repetitions = CalibrationRepetitions(
        grouping_task=grouping_task,
        considered=tuple(
            sorted(
                considered,
                key=lambda each: (each.repetition, _arm_order(each.arm)),
            )
        ),
        did_not_run=tuple(did_not_run),
        left_out=tuple(left_out),
    )
    _require_a_repetition_to_consider(repetitions, stratum)
    return repetitions


@dataclass(frozen=True, slots=True)
class SpeedGroup:
    members: tuple[UsableRepetition, ...]

    def span_of(self, part: ProbePart) -> Span:
        figures = [member.reading(part).figure for member in self.members]
        return Span(min(figures), max(figures))


def speed_groups(warm: Iterable[UsableRepetition]) -> tuple[SpeedGroup, ...]:
    groups: list[list[UsableRepetition]] = []
    for repetition in sorted(warm, key=lambda each: each.grouping_seconds):
        if groups:
            previous = groups[-1][-1].grouping_seconds
            gap = repetition.grouping_seconds - previous
            if gap <= previous * SPEED_GROUP_GAP:
                groups[-1].append(repetition)
                continue
        groups.append([repetition])
    return tuple(SpeedGroup(tuple(group)) for group in groups)


def guard_band(part: ProbePart, warm: Iterable[UsableRepetition]) -> Fraction:
    return max(
        (repetition.reading(part).spread for repetition in warm),
        default=Fraction(0),
    )


@dataclass(frozen=True, slots=True)
class Separated:
    gap: Fraction
    multiple: Fraction | None


@dataclass(frozen=True, slots=True)
class Interleaved:
    overlap: Fraction


type AdjacentGap = Separated | Interleaved


@dataclass(frozen=True, slots=True)
class PartSeparation:
    part: ProbePart
    guard_band: Fraction
    adjacent_gaps: tuple[AdjacentGap, ...]
    group_order: tuple[int, ...]

    @property
    def order_matches(self) -> bool:
        return self.group_order == tuple(range(len(self.group_order)))

    @property
    def separates(self) -> bool:
        return self.order_matches and all(
            isinstance(gap, Separated)
            and (
                gap.multiple is None or gap.multiple > SEPARATION_IN_GUARD_BANDS
            )
            for gap in self.adjacent_gaps
        )

    @property
    def narrowest_multiple(self) -> Fraction | None:
        multiples = [
            gap.multiple
            for gap in self.adjacent_gaps
            if isinstance(gap, Separated) and gap.multiple is not None
        ]
        return min(multiples, default=None)


def _adjacent_gap(lower: Span, upper: Span, band: Fraction) -> AdjacentGap:
    gap = upper.lowest - lower.highest
    if gap <= 0:
        return Interleaved(overlap=-gap)
    return Separated(gap=gap, multiple=None if band == 0 else gap / band)


def part_separation(
    part: ProbePart,
    groups: Sequence[SpeedGroup],
    warm: Sequence[UsableRepetition],
) -> PartSeparation:
    band = guard_band(part, warm)
    spans = [group.span_of(part) for group in groups]
    order = sorted(
        range(len(spans)),
        key=lambda index: (spans[index].lowest, spans[index].highest),
    )
    return PartSeparation(
        part=part,
        guard_band=band,
        adjacent_gaps=tuple(
            _adjacent_gap(spans[lower], spans[upper], band)
            for lower, upper in pairwise(order)
        ),
        group_order=tuple(order),
    )


@dataclass(frozen=True, slots=True)
class SpeedClass:
    name: str
    group: SpeedGroup
    observed: Span
    class_span: Span


def class_names(count: int) -> tuple[str, ...]:
    if count == 1:
        return ("one group",)
    middles = tuple(f"middle {number}" for number in range(1, count - 1))
    return ("fast", *middles, "slow")


def _classes(
    groups: Sequence[SpeedGroup], part: ProbePart, band: Fraction
) -> tuple[SpeedClass, ...]:
    return tuple(
        SpeedClass(
            name=name,
            group=group,
            observed=group.span_of(part),
            class_span=group.span_of(part).widened_by(band),
        )
        for name, group in zip(class_names(len(groups)), groups, strict=True)
    )


@dataclass(frozen=True, slots=True)
class CalibrationSelection:
    grouping_task: str
    considered: tuple[ConsideredRepetition, ...]
    ignored: tuple[ConsideredRepetition, ...]
    did_not_run: tuple[RepetitionThatDidNotRun, ...]
    left_out: tuple[LeftOutRepetition, ...]

    @property
    def usable(self) -> tuple[UsableRepetition, ...]:
        return tuple(
            each
            for each in self.considered
            if isinstance(each, UsableRepetition)
        )

    @property
    def unusable(self) -> tuple[UnusableRepetition, ...]:
        return tuple(
            each
            for each in self.considered
            if isinstance(each, UnusableRepetition)
        )

    @property
    def warm(self) -> tuple[UsableRepetition, ...]:
        return tuple(each for each in self.usable if each.warm)

    @property
    def cold_count(self) -> int:
        return len(self.usable) - len(self.warm)


@dataclass(frozen=True, slots=True)
class Holds:
    selection: CalibrationSelection
    separations: tuple[PartSeparation, ...]
    classifying_part: ProbePart
    why: str
    classes: tuple[SpeedClass, ...]

    @property
    def guard_band(self) -> Fraction:
        return next(
            each.guard_band
            for each in self.separations
            if each.part is self.classifying_part
        )


@dataclass(frozen=True, slots=True)
class OneGroupObserved:
    selection: CalibrationSelection
    guard_band: Fraction
    classes: tuple[SpeedClass, ...]

    @property
    def classifying_part(self) -> ProbePart:
        return ONE_GROUP_CLASSIFYING_PART

    @property
    def why(self) -> str:
        return (
            f"one group was observed, so the {self.classifying_part} part "
            f"classifies"
        )


@dataclass(frozen=True, slots=True)
class Fails:
    selection: CalibrationSelection
    separations: tuple[PartSeparation, ...]
    groups: tuple[SpeedGroup, ...]


@dataclass(frozen=True, slots=True)
class TooFewWarmYet:
    selection: CalibrationSelection
    warm_needed: int
    repetitions_to_ask_for: int | None


@dataclass(frozen=True, slots=True)
class TooCold:
    selection: CalibrationSelection


type CalibrationResult = (
    Holds | OneGroupObserved | Fails | TooFewWarmYet | TooCold
)


def _selection(repetitions: CalibrationRepetitions) -> CalibrationSelection:
    selection = CalibrationSelection(
        grouping_task=repetitions.grouping_task,
        considered=repetitions.considered[:MAXIMUM_CALIBRATION_REPETITIONS],
        ignored=repetitions.considered[MAXIMUM_CALIBRATION_REPETITIONS:],
        did_not_run=repetitions.did_not_run,
        left_out=repetitions.left_out,
    )
    label_sets = {each.runner_labels for each in selection.usable}
    if len(label_sets) > 1 or any(len(each) != 1 for each in label_sets):
        named = "; ".join(
            " ".join(each) or "no label" for each in sorted(label_sets)
        )
        raise MixedRunnerLabelsError(
            f"the usable repetitions ran on the runner labels {named}; "
            f"a calibration is of one runner label"
        )
    return selection


def _parts(warm: Sequence[UsableRepetition]) -> tuple[ProbePart, ...]:
    present = {reading.part for reading in warm[0].speed}
    return tuple(part for part in ProbePart if part in present)


def _ranking(separation: PartSeparation) -> tuple[bool, Fraction]:
    multiple = separation.narrowest_multiple
    return (multiple is None, multiple or Fraction(0))


def _multiple_of_the_guard_band(multiple: Fraction | None) -> str:
    if multiple is None:
        return "an unbounded multiple of its guard band, which is 0"
    return f"{float(multiple):.2f} times its guard band"


def _listed(parts: Sequence[ProbePart]) -> str:
    *leading, last = parts
    return f"{', '.join(leading)} and {last}" if leading else str(last)


def _why(chosen: PartSeparation, separating: Sequence[PartSeparation]) -> str:
    if len(separating) == 1:
        return (
            f"{chosen.part} is the only part that separates the groups by "
            f"more than twice its guard band"
        )
    tied = [
        each.part
        for each in separating
        if each is not chosen and _ranking(each) == _ranking(chosen)
    ]
    why = (
        f"{chosen.part} separates the groups with the widest narrowest gap, "
        f"{_multiple_of_the_guard_band(chosen.narrowest_multiple)}"
    )
    if tied:
        why += (
            f"; it ties with {_listed(tied)}, and comes first in probe "
            f"part order"
        )
    return why


def _judged(
    selection: CalibrationSelection,
) -> Holds | OneGroupObserved | Fails:
    warm = selection.warm
    groups = speed_groups(warm)
    if len(groups) == 1:
        band = guard_band(ONE_GROUP_CLASSIFYING_PART, warm)
        return OneGroupObserved(
            selection=selection,
            guard_band=band,
            classes=_classes(groups, ONE_GROUP_CLASSIFYING_PART, band),
        )
    separations = tuple(
        part_separation(part, groups, warm) for part in _parts(warm)
    )
    separating = [each for each in separations if each.separates]
    if not separating:
        return Fails(selection, separations, groups)
    chosen = max(
        separating,
        key=lambda each: (_ranking(each), -list(ProbePart).index(each.part)),
    )
    return Holds(
        selection=selection,
        separations=separations,
        classifying_part=chosen.part,
        why=_why(chosen, separating),
        classes=_classes(groups, chosen.part, chosen.guard_band),
    )


def calibrate(
    repetitions: CalibrationRepetitions,
    toward_the_target_per_arm: Mapping[Arm, int] | None,
) -> CalibrationResult:
    selection = _selection(repetitions)
    warm = len(selection.warm)
    if warm >= MINIMUM_WARM_REPETITIONS:
        return _judged(selection)
    warm_needed = MINIMUM_WARM_REPETITIONS - warm
    places_left = MAXIMUM_CALIBRATION_REPETITIONS - len(selection.considered)
    if places_left < warm_needed:
        return TooCold(selection)
    return TooFewWarmYet(
        selection=selection,
        warm_needed=warm_needed,
        repetitions_to_ask_for=None
        if toward_the_target_per_arm is None
        else max(toward_the_target_per_arm.values(), default=0)
        + ceil(warm_needed / 2),
    )


def _runs_of(selection: CalibrationSelection) -> tuple[str, ...]:
    return tuple(dict.fromkeys(each.run for each in selection.considered))


def entry_of(
    result: CalibrationResult, stratum: Stratum, experiment: str
) -> CalibrationEntry | None:
    match result:
        case Holds():
            outcome = CalibrationOutcome.HOLDS
        case OneGroupObserved() if stratum.os not in _MACOS:
            outcome = CalibrationOutcome.ONE_GROUP_OBSERVED
        case _:
            return None
    [runner_label] = result.classes[0].group.members[0].runner_labels
    return CalibrationEntry(
        stratum=stratum,
        runner_label=runner_label,
        probe_checksum=PINNED_CHECKSUM,
        outcome=outcome,
        classifying_part=result.classifying_part,
        why_this_part=result.why,
        guard_band_seconds=result.guard_band,
        grouping_task=result.selection.grouping_task,
        experiment=experiment,
        runs=_runs_of(result.selection),
        classes=tuple(
            EntryClass(each.name, each.observed, each.class_span)
            for each in result.classes
        ),
    )
