from collections.abc import Callable, Iterator, Sequence
from types import MappingProxyType

from tasks.shared.ci_timing.comparison import (
    ArmComparison,
    FailingTask,
    FigureSpread,
    LeftOut,
    NotJudged,
    Regression,
    RegressionKind,
    Spread,
    Stratum,
)

_COMPARED_VALUES = MappingProxyType(
    {
        RegressionKind.ABOVE_THE_BASELINE_MAXIMUM: (
            "baseline maximum",
            "candidate median",
        ),
        RegressionKind.MEDIAN_ROSE_MORE_THAN_5_PERCENT: (
            "baseline median",
            "candidate median",
        ),
        RegressionKind.LOWEST_COUNT_FELL: (
            "baseline lowest",
            "candidate lowest",
        ),
        RegressionKind.ABSENT_FROM_THE_CANDIDATE: (
            "baseline lowest",
            "candidate lowest",
        ),
    }
)


def _stratum(stratum: Stratum) -> str:
    if stratum.cpus is None:
        return str(stratum.os)
    return f"{stratum.os} on {stratum.cpus} CPUs"


def _spread(arm: str, spread: Spread | None) -> str:
    if spread is None:
        return f"    {arm}: no value"
    return (
        f"    {arm}: median {spread.median}, minimum {spread.minimum}, "
        f"maximum {spread.maximum} ({spread.values} runs)"
    )


def _figure(spread: FigureSpread) -> Iterator[str]:
    yield f"  {spread.figure} ({spread.unit})"
    yield _spread("baseline", spread.baseline)
    yield _spread("candidate", spread.candidate)


def _left_out(entry: LeftOut) -> str:
    subject = (
        entry.run if entry.figure is None else f"{entry.run} {entry.figure}"
    )
    cause = (
        f" ({entry.job})"
        if entry.job is not None and entry.figure != f"job:{entry.job}"
        else ""
    )
    why = "" if entry.not_reported is None else f", as {entry.not_reported}"
    return f"  {entry.arm} {subject}: {entry.reason}{why}{cause}"


def _failing(entry: FailingTask) -> str:
    return f"  {entry.run}: {entry.job}/{entry.task} failed"


def _regression(entry: Regression) -> str:
    was, now = _COMPARED_VALUES[entry.kind]
    return (
        f"  {entry.figure}: {entry.kind} "
        f"({was} {entry.baseline}, {now} {entry.candidate})"
    )


def _not_judged(entry: NotJudged) -> str:
    return (
        f"  {entry.figure}: {entry.baseline_values} baseline values, "
        f"{entry.candidate_values} candidate values"
    )


def _section[T](
    heading: str, entries: Sequence[T], line: Callable[[T], str]
) -> Iterator[str]:
    if not entries:
        yield f"{heading}: none"
        return
    yield f"{heading}:"
    yield from (line(entry) for entry in entries)


def _lines(comparison: ArmComparison) -> Iterator[str]:
    yield f"Stratum: {_stratum(comparison.stratum)}"
    yield f"Figure under test: {comparison.figure_under_test}"
    yield f"Baseline runs: {' '.join(comparison.baseline_runs)}"
    yield f"Candidate runs: {' '.join(comparison.candidate_runs)}"
    yield "Figures (median, minimum and maximum over the runs giving a value):"
    for spread in comparison.spreads:
        yield from _figure(spread)
    yield from _section("Left out", comparison.left_out, _left_out)
    yield from _section(
        "Failing candidate tasks", comparison.failing_candidate_tasks, _failing
    )
    yield from _section("Regressions", comparison.regressions, _regression)
    yield from _section("Not judged", comparison.not_judged, _not_judged)
    yield f"Verdict: {comparison.verdict}"


def arm_comparison_report(comparison: ArmComparison) -> str:
    return "".join(f"{line}\n" for line in _lines(comparison))
