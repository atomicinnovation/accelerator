import math
from collections.abc import Callable, Iterator, Sequence
from fractions import Fraction

from tasks.shared.ci_timing.exact_arithmetic import decimal_text
from tasks.shared.ci_timing.prerelease_step_times import (
    ExcludedProbe,
    MedianOfPrereleaseSteps,
    NoRecordedTime,
    SkippedByCondition,
    SumOfTaskMedians,
)
from tasks.shared.ci_timing.release_estimate import (
    ASSUMED_BY_THE_ESTIMATE,
    LEFT_OUT_OF_THE_ESTIMATE,
    RELEASE_AIM,
    AcceptedAllowance,
    CitedAllowance,
    EstimatedFromRun,
    EstimatedStep,
    MissingAllowance,
    ReleaseEstimate,
    StepSource,
)
from tasks.shared.ci_timing.release_step_allowances import (
    CitedRunUnavailable,
    EvidenceDoesNotHold,
    EvidenceHolds,
    ReleaseStepAllowance,
    allowance_step_key,
)

_CITATION_TO_FILL = ("run", "job", "step", "measured_seconds", "why")
_STANZA_INDENT = "      "


def _nearest(value: Fraction) -> int:
    return math.floor(value + Fraction(1, 2))


def _duration(seconds: Fraction) -> str:
    tenths_of_a_minute = _nearest(seconds / 6)
    return (
        f"{tenths_of_a_minute // 10}.{tenths_of_a_minute % 10} min "
        f"({_nearest(seconds)} s)"
    )


def _aim() -> str:
    return f"aim {RELEASE_AIM.shortest / 60}-{RELEASE_AIM.longest / 60} min"


def _counted(count: int, noun: str) -> str:
    return f"{count} {noun}" if count == 1 else f"{count} {noun}s"


def _quoted(names: Sequence[str]) -> str:
    return ", ".join(f'"{name}"' for name in names)


def _median(source: MedianOfPrereleaseSteps) -> str:
    return (
        f"median of {_counted(len(source.times), 'time')} of the prerelease "
        f"job's {_quoted(source.prerelease_steps)}"
    )


def _sum(source: SumOfTaskMedians) -> str:
    parts = "; ".join(
        f"{part.identity} {_duration(part.seconds)} from "
        f"{_quoted(part.prerelease_steps)}"
        for part in source.parts
    )
    return f"sum of task medians: {parts}"


def _no_recorded_time(source: NoRecordedTime) -> str:
    if source.missing_part is not None:
        return (
            f"no recorded time for its part {source.missing_part} in the "
            f"runs read"
        )
    return (
        f"no recorded time for the prerelease job's "
        f"{_quoted(source.prerelease_steps)} in the runs read"
    )


def _check(source: CitedAllowance) -> str:
    match source.check:
        case EvidenceHolds(remeasured):
            return f"re-read {decimal_text(remeasured)} s, holds"
        case EvidenceDoesNotHold(why):
            return f"does not hold: {why}"
        case CitedRunUnavailable(why):
            return f"the cited run is unavailable: {why}"


def _cited(source: CitedAllowance) -> str:
    citation = source.citation
    allowance = (
        "allowance"
        if source.seconds is not None
        else f"allowance of {_duration(source.allowance_seconds)}"
    )
    return (
        f"{allowance}: {citation.why}; cited: {citation.run} "
        f'"{citation.job}" / "{citation.step}", '
        f"{decimal_text(citation.measured_seconds)} s; {_check(source)}"
    )


def _source(source: StepSource) -> str:
    match source:
        case MedianOfPrereleaseSteps():
            return _median(source)
        case SumOfTaskMedians():
            return _sum(source)
        case SkippedByCondition(condition):
            return f"skipped by its condition: {condition}"
        case ExcludedProbe():
            return "excluded: the runner-speed probe"
        case NoRecordedTime():
            return _no_recorded_time(source)
        case CitedAllowance():
            return _cited(source)
        case AcceptedAllowance(acceptance=acceptance):
            return (
                f"allowance: {acceptance.why}; accepted by "
                f"{acceptance.accepted_by}"
            )
        case MissingAllowance():
            return "release-only, with no allowance"


def _step(step: EstimatedStep) -> str:
    if isinstance(step.source, ExcludedProbe):
        return f"    {step.step}: {_source(step.source)}"
    time = "no time" if step.seconds is None else _duration(step.seconds)
    return f"    {step.step}: {time}; {_source(step.source)}"


def _steps(estimate: ReleaseEstimate) -> Iterator[str]:
    yield "Steps:"
    for job in estimate.path_jobs:
        standing = (
            "counted"
            if job in estimate.counted_chain
            else "not counted: off the longest chain"
        )
        yield f"  {job} ({standing})"
        yield from (_step(step) for step in estimate.steps if step.job == job)


def _stanza(step: MissingAllowance) -> Iterator[str]:
    yield "[[allowance]]"
    yield allowance_step_key(step.identity)
    yield 'seconds = ""'
    yield ""
    yield "[allowance.citation]"
    yield from (f'{key} = ""' for key in _CITATION_TO_FILL)


def _incomplete(step: EstimatedStep) -> Iterator[str]:
    where = f"  {step.job} / {step.step}: {_source(step.source)}"
    if not isinstance(step.source, MissingAllowance):
        yield where
        return
    yield f"{where}; add one to the allowances file:"
    yield from (
        f"{_STANZA_INDENT}{line}" if line else line
        for line in _stanza(step.source)
    )


def _unused(allowance: ReleaseStepAllowance) -> Iterator[str]:
    yield (
        f"  {allowance_step_key(allowance.identity)}: "
        f"{_duration(allowance.seconds)}; no release-only step on the path "
        f"has this identity"
    )


def _run(run: EstimatedFromRun) -> Iterator[str]:
    qualifying = "qualifying" if run.qualifying else "not qualifying"
    provisional = "provisional" if run.provisional else "final"
    yield (
        f"  {run.reference}: {qualifying}, {provisional}; "
        f"{run.prerelease_job.value}"
    )


def _section[T](
    heading: str, entries: Sequence[T], lines: Callable[[T], Iterator[str]]
) -> Iterator[str]:
    if not entries:
        yield f"{heading}: none"
        return
    yield f"{heading}:"
    for entry in entries:
        yield from lines(entry)


def _from_allowances(estimate: ReleaseEstimate) -> str:
    if not (seconds := estimate.seconds_from_allowances):
        return ""
    return f", of which {_duration(seconds)} is from allowances"


def _opening(estimate: ReleaseEstimate) -> str:
    total = estimate.total_seconds
    opening = f"Release estimate for {estimate.workflow}: "
    if estimate.complete:
        met = "met" if RELEASE_AIM.holds(total) else "not met"
        return (
            f"{opening}{_duration(total)}{_from_allowances(estimate)}; "
            f"{_aim()}: {met}"
        )
    counted = [
        step
        for step in estimate.counted_steps
        if not isinstance(step.source, ExcludedProbe)
    ]
    timed = [step for step in counted if not step.incomplete]
    from_allowances = _from_allowances(estimate)
    return (
        f"{opening}INCOMPLETE: at least {_duration(total)}{from_allowances}"
        f"{',' if from_allowances else ''} over {len(timed)} of "
        f"{_counted(len(counted), 'step')}; {_aim()}; "
        f"{_without_a_time(estimate)}"
    )


def _without_a_time(estimate: ReleaseEstimate) -> str:
    on_chain = sum(step.incomplete for step in estimate.counted_steps)
    off_chain = len(estimate.incomplete_steps) - on_chain
    if not off_chain:
        return (
            f"{_counted(on_chain, 'step')} {_has(on_chain)} no time, listed "
            f"below"
        )
    if not on_chain:
        return (
            f"every counted step has a time, but "
            f"{_counted(off_chain, 'step')} off the counted chain "
            f"{_has(off_chain)} none, which may change it; listed below"
        )
    return (
        f"{_counted(on_chain, 'step')} {_has(on_chain)} no time, and "
        f"{off_chain} more off the counted chain, which may change it; "
        f"listed below"
    )


def _has(count: int) -> str:
    return "has" if count == 1 else "have"


def _lines(estimate: ReleaseEstimate) -> Iterator[str]:
    yield _opening(estimate)
    yield from _steps(estimate)
    yield from _section("Incomplete", estimate.incomplete_steps, _incomplete)
    yield from _section(
        "Unused allowances", estimate.unused_allowances, _unused
    )
    yield from _section("Runs read", estimate.runs, _run)
    yield f"Assumed: {ASSUMED_BY_THE_ESTIMATE}"
    yield f"Left out: {'; '.join(LEFT_OUT_OF_THE_ESTIMATE)}"


def release_estimate_report(estimate: ReleaseEstimate) -> str:
    return "".join(f"{line}\n" for line in _lines(estimate))
