from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction
from itertools import pairwise
from pathlib import Path
from typing import Protocol

from tasks.shared.ci_timing.calibration_file import (
    CalibrationEntry,
    CalibrationOutcome,
    ReplacedEntry,
)
from tasks.shared.ci_timing.comparison import Arm
from tasks.shared.ci_timing.exact_arithmetic import decimal_text
from tasks.shared.ci_timing.left_out import LeftOutReason
from tasks.shared.ci_timing.speed_calibration import (
    MAXIMUM_CALIBRATION_REPETITIONS,
    MINIMUM_WARM_REPETITIONS,
    SEPARATION_IN_GUARD_BANDS,
    CalibrationResult,
    CalibrationSelection,
    Fails,
    Holds,
    Interleaved,
    OneGroupObserved,
    PartSeparation,
    Separated,
    SpeedGroup,
    TooCold,
    TooFewWarmYet,
    UsableRepetition,
)
from tasks.shared.ci_timing.stratum import Stratum

_PUSH_COMMAND = "mise run ci-experiment:push --"


@dataclass(frozen=True, slots=True)
class RunRead:
    reference: str
    arm: Arm | None


def result_name(result: CalibrationResult) -> str:
    match result:
        case Holds():
            return CalibrationOutcome.HOLDS
        case OneGroupObserved():
            return CalibrationOutcome.ONE_GROUP_OBSERVED
        case Fails():
            return CalibrationOutcome.FAILS
        case TooFewWarmYet():
            return "too few warm yet"
        case TooCold():
            return "too cold"


def _seconds(value: Fraction) -> str:
    return f"{decimal_text(value)} s"


def _named_groups(result: CalibrationResult) -> tuple[str, ...]:
    match result:
        case Holds(classes=classes) | OneGroupObserved(classes=classes):
            return tuple(each.name for each in classes)
        case Fails(groups=groups):
            return tuple(f"group {n}" for n in range(1, len(groups) + 1))
        case _:
            return ()


def _groups(result: CalibrationResult) -> tuple[SpeedGroup, ...]:
    match result:
        case Holds(classes=classes) | OneGroupObserved(classes=classes):
            return tuple(each.group for each in classes)
        case Fails(groups=groups):
            return groups
        case _:
            return ()


def _group_of(result: CalibrationResult) -> Mapping[tuple[str, str], str]:
    return {
        (member.run, member.job): name
        for name, group in zip(
            _named_groups(result), _groups(result), strict=True
        )
        for member in group.members
    }


class _Placed(Protocol):
    @property
    def run(self) -> str: ...
    @property
    def repetition(self) -> int: ...
    @property
    def arm(self) -> Arm: ...


def _place(repetition: _Placed) -> str:
    return f"  {repetition.run} rep {repetition.repetition} {repetition.arm}"


def _usable(
    repetition: UsableRepetition, group: str | None, grouping_task: str
) -> str:
    parts = "; ".join(
        f"{reading.part} {_seconds(reading.figure)} (lowest "
        f"{_seconds(reading.lowest)}, highest {_seconds(reading.highest)})"
        for reading in repetition.speed
    )
    warmth = (
        "warm"
        if repetition.cold_because is None
        else f"cold ({repetition.cold_because})"
    )
    placed = f"; {group}" if group else ""
    return (
        f"{_place(repetition)}: {parts}; probe step "
        f"{_seconds(repetition.probe_step_seconds)}; {grouping_task} "
        f"{_seconds(repetition.grouping_seconds)}; {warmth}{placed}"
    )


def _considered(
    selection: CalibrationSelection, groups: Mapping[tuple[str, str], str]
) -> Iterator[str]:
    yield (
        f"Considered repetitions: {len(selection.considered)} of at most "
        f"{MAXIMUM_CALIBRATION_REPETITIONS}"
    )
    for repetition in selection.considered:
        if isinstance(repetition, UsableRepetition):
            yield _usable(
                repetition,
                groups.get((repetition.run, repetition.job)),
                selection.grouping_task,
            )
        else:
            reasons = "; ".join(str(each) for each in repetition.reasons)
            yield f"{_place(repetition)}: unusable: {reasons}"


def _set_apart(selection: CalibrationSelection) -> Iterator[str]:
    if selection.ignored:
        yield (
            f"Ignored repetitions, beyond the first "
            f"{MAXIMUM_CALIBRATION_REPETITIONS}:"
        )
        yield from (_place(each) for each in selection.ignored)
    if selection.did_not_run:
        yield "Repetitions that did not run:"
        yield from (_place(each) for each in selection.did_not_run)
    if selection.left_out:
        yield "Repetitions the stratum leaves out:"
        yield from (
            f"{_place(each)}: {each.reason}" for each in selection.left_out
        )
    in_a_mac_vm = sum(
        each.reason is LeftOutReason.RUNS_IN_A_MAC_VM
        for each in selection.left_out
    )
    if in_a_mac_vm:
        yield (
            f"Repetitions left out because they run in a VM on the "
            f"maintainer's Mac: {in_a_mac_vm}"
        )
    yield (
        f"Warm repetitions: {len(selection.warm)}; cold repetitions: "
        f"{selection.cold_count}"
    )


def _gap(
    gap: Separated | Interleaved, lower: str, upper: str, band: Fraction
) -> str:
    between = f"    {lower} to {upper}"
    if isinstance(gap, Interleaved):
        return f"{between}: overlap {_seconds(gap.overlap)}"
    if gap.multiple is None:
        return f"{between}: gap {_seconds(gap.gap)}, the guard band being 0"
    line = (
        f"{between}: gap {_seconds(gap.gap)}, {float(gap.multiple):.2f} "
        f"guard bands"
    )
    needed = SEPARATION_IN_GUARD_BANDS * band
    if gap.gap <= needed:
        line += (
            f": not more than twice the guard band ({_seconds(needed)}), "
            f"short by {_seconds(needed - gap.gap)}"
        )
    return line


def _separation(
    separation: PartSeparation, names: Sequence[str], grouping_task: str
) -> Iterator[str]:
    yield f"  {separation.part}: guard band {_seconds(separation.guard_band)}"
    order = [names[index] for index in separation.group_order]
    for (lower, upper), gap in zip(
        pairwise(order),
        separation.adjacent_gaps,
        strict=True,
    ):
        yield _gap(gap, lower, upper, separation.guard_band)
    if not separation.order_matches:
        yield (
            f"    its figures order the groups {', '.join(order)}, not as "
            f"{grouping_task} orders them: {', '.join(names)}"
        )


def _parts(result: CalibrationResult) -> Iterator[str]:
    match result:
        case Holds(separations=separations) | Fails(separations=separations):
            yield "Parts:"
            names = _named_groups(result)
            for separation in separations:
                yield from _separation(
                    separation, names, result.selection.grouping_task
                )
        case OneGroupObserved(classifying_part=part, guard_band=band):
            yield "Parts:"
            yield f"  {part}: guard band {_seconds(band)}"
        case _:
            pass


def _classes(result: Holds | OneGroupObserved) -> Iterator[str]:
    yield f"  classifying part: {result.classifying_part}"
    yield f"  why: {result.why}"
    for each in result.classes:
        yield (
            f"  {each.name}: observed {_seconds(each.observed.lowest)} to "
            f"{_seconds(each.observed.highest)}; class span "
            f"{_seconds(each.class_span.lowest)} to "
            f"{_seconds(each.class_span.highest)}"
        )


def _outcome(result: CalibrationResult, experiment: str) -> Iterator[str]:
    yield f"Result: {result_name(result)}"
    match result:
        case Holds() | OneGroupObserved():
            yield from _classes(result)
        case Fails(selection=selection):
            yield (
                f"  no part separates the groups by more than "
                f"{SEPARATION_IN_GUARD_BANDS} guard bands in "
                f"{selection.grouping_task} order"
            )
        case TooFewWarmYet(
            selection=selection,
            warm_needed=needed,
            repetitions_to_ask_for=target,
        ):
            yield (
                f"  {len(selection.warm)} warm of the "
                f"{MINIMUM_WARM_REPETITIONS} needed; {needed} more warm "
                f"needed"
            )
            if target is None:
                yield (
                    "  offline the arms' counts toward the target are unknown: "
                    "calibrate online for the push command"
                )
            else:
                yield (
                    f"  push for a total of {target} per arm: "
                    f"{_PUSH_COMMAND} --slug {experiment} --repetitions "
                    f"{target}"
                )
        case TooCold(selection=selection):
            yield (
                f"  {selection.cold_count} cold among "
                f"{len(selection.considered)} considered: "
                f"{MINIMUM_WARM_REPETITIONS} warm can no longer be reached "
                f"within {MAXIMUM_CALIBRATION_REPETITIONS}"
            )
            yield (
                "  this slug cannot calibrate: push a new A/A slug once the "
                "arms' rust caches are warm"
            )


def _run_read(run: RunRead) -> str:
    return f"  {run.reference}" + ("" if run.arm is None else f" {run.arm}")


def calibration_report(
    experiment: str,
    stratum: Stratum,
    runs: Sequence[RunRead],
    result: CalibrationResult,
) -> str:
    selection = result.selection
    lines = [
        f"Runner speed calibration of {experiment} in the {stratum} stratum",
        "Runs read:",
        *(_run_read(run) for run in runs),
        *_considered(selection, _group_of(result)),
        *_set_apart(selection),
        *_parts(result),
        *_outcome(result, experiment),
    ]
    return "\n".join(lines) + "\n"


def _entry_text(entry: CalibrationEntry) -> str:
    return f"{entry.outcome} ({', '.join(entry.class_names)})"


def _why_no_entry(result: CalibrationResult, stratum: Stratum) -> str:
    if isinstance(result, OneGroupObserved):
        return (
            f"{result_name(result)} is not recorded for a {stratum.os} stratum"
        )
    return f"the result is {result_name(result)}"


def would_write_line(
    entry: CalibrationEntry | None,
    result: CalibrationResult,
    stratum: Stratum,
    path: Path,
) -> str:
    if entry is None:
        return (
            f"--write would write nothing, because "
            f"{_why_no_entry(result, stratum)}"
        )
    return (
        f"--write would write the {entry.stratum} entry, "
        f"{_entry_text(entry)}, to {path}"
    )


def written_line(
    entry: CalibrationEntry, path: Path, replaced: ReplacedEntry | None
) -> str:
    line = (
        f"wrote the {entry.stratum} entry to {path}; commit it "
        f"with its ledger entry"
    )
    if replaced is None:
        return line
    return (
        f"{line}; replaces {replaced.outcome} "
        f"({', '.join(replaced.class_names)}) with {_entry_text(entry)}"
    )


def nothing_written_line(result: CalibrationResult, stratum: Stratum) -> str:
    return f"--write: nothing written, because {_why_no_entry(result, stratum)}"
