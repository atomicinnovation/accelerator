from collections.abc import Callable, Iterator, Sequence
from types import MappingProxyType

from tasks.shared.ci_timing.comparison import (
    REGRESSION_FLOOR_SECONDS,
    Arm,
    ArmComparison,
    ClassVerdict,
    FailingTask,
    FigureSpread,
    LeftOut,
    NotJudged,
    PerSpeedClassJudgement,
    PooledJudgement,
    Regression,
    RegressionKind,
    SpeedClassComparison,
    Spread,
)
from tasks.shared.ci_timing.figures import CriticalPathFigure
from tasks.shared.ci_timing.left_out import LeftOutReason
from tasks.shared.ci_timing.record import NotReportedReason
from tasks.shared.ci_timing.speed_classes import (
    NotCalibratedFor,
    NotPlaceable,
    SpeedLeftOut,
    SpeedLeftOutReason,
    SpeedNotReported,
)

POOLED_WARNING = (
    "pooled across speed classes: runner speed is not judged, so the "
    "verdict may have been decided by the runner draw"
)
UNCALIBRATED_LINE = (
    "stratum not calibrated: every runner is judged as one class"
)
_FLOOR_LINE = (
    "A job or task time regresses only when it also rose by more than "
    f"{REGRESSION_FLOOR_SECONDS} s"
)
JUDGED_UNCALIBRATED = "uncalibrated: judged as one class of unmeasured speed"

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
_LEFT_OUT_AS = MappingProxyType(
    {
        SpeedLeftOutReason.SPEED_NOT_REPORTED: "speed not reported",
        SpeedLeftOutReason.CALIBRATED_ON_ANOTHER_PROBE: (
            "calibrated on another probe"
        ),
        SpeedLeftOutReason.RUNNER_LABEL_NOT_CALIBRATED: (
            "runner label not calibrated"
        ),
        SpeedLeftOutReason.UNCLASSIFIED: "unclassified",
        SpeedLeftOutReason.BEYOND_CLASS_SPANS: "beyond the class spans",
    }
)
_RECALIBRATE = (
    '  recalibrate with mise run measure:calibrate-speed; see "Runner '
    'speed calibration" in tasks/README.md'
)


def _spread(arm: str, spread: Spread | None, indent: str) -> str:
    if spread is None:
        return f"{indent}{arm}: no value"
    return (
        f"{indent}{arm}: median {spread.median}, minimum {spread.minimum}, "
        f"maximum {spread.maximum} ({spread.values} runs)"
    )


def _figure(spread: FigureSpread) -> Iterator[str]:
    yield f"  {spread.figure} ({spread.unit})"
    yield _spread("baseline", spread.baseline, "    ")
    yield _spread("candidate", spread.candidate, "    ")


def _seconds(value: float) -> str:
    return f"{value:.4f} s"


def _speed_not_reported(speed: SpeedNotReported) -> str:
    match speed.not_reported:
        case NotReportedReason.NO_RUNNER_SPEED_LINE:
            return (
                f"speed not reported, as {speed.not_reported}; a job from "
                f"before the probe has none, otherwise look in its log for "
                f"`runner speed: not measured (...)`"
            )
        case NotReportedReason.PROBE_DID_NOT_MEASURE:
            return (
                f"speed not reported, as {speed.not_reported}: "
                f"{speed.probe_said}"
            )
        case reason:
            return f"speed not reported, as {reason}"


def _not_placeable(speed: NotPlaceable) -> str:
    figure = (
        f"{speed.classifying_part} {_seconds(speed.classifying_figure_seconds)}"
    )
    if speed.reason is SpeedLeftOutReason.UNCLASSIFIED:
        faster, slower = speed.nearest_spans
        return (
            f"unclassified: {figure}, between {faster.name} (up to "
            f"{_seconds(faster.highest_seconds)}) and {slower.name} (from "
            f"{_seconds(slower.lowest_seconds)})"
        )
    [nearest] = speed.nearest_spans
    if speed.classifying_figure_seconds < nearest.lowest_seconds:
        where = (
            f"below {nearest.name} (from {_seconds(nearest.lowest_seconds)})"
        )
    else:
        where = (
            f"past {nearest.name} (up to {_seconds(nearest.highest_seconds)})"
        )
    return f"beyond the class spans: {figure}, {where}"


def _speed(speed: SpeedLeftOut) -> str:
    match speed:
        case SpeedNotReported():
            return _speed_not_reported(speed)
        case NotCalibratedFor(reason=reason):
            return str(reason)
        case NotPlaceable():
            return _not_placeable(speed)


def _cause(entry: LeftOut) -> str:
    named = [
        each
        for each in (
            None if entry.figure == f"job:{entry.job}" else entry.job,
            None if entry.job_id is None else f"job {entry.job_id}",
            entry.conclusion,
        )
        if each is not None
    ]
    return f" ({', '.join(named)})" if named else ""


def _left_out(entry: LeftOut) -> str:
    subject = (
        entry.run if entry.figure is None else f"{entry.run} {entry.figure}"
    )
    cause = _cause(entry)
    if entry.speed is not None:
        return f"  {entry.arm} {subject}: {_speed(entry.speed)}{cause}"
    why = "" if entry.not_reported is None else f", as {entry.not_reported}"
    return f"  {entry.arm} {subject}: {entry.reason}{why}{cause}"


def _failing(entry: FailingTask) -> str:
    return f"  {entry.run}: {entry.job}/{entry.task} failed"


def _regression(entry: Regression, indent: str = "  ") -> str:
    was, now = _COMPARED_VALUES[entry.kind]
    return (
        f"{indent}{entry.figure}: {entry.kind} "
        f"({was} {entry.baseline}, {now} {entry.candidate})"
    )


def _not_judged(entry: NotJudged, indent: str = "  ") -> str:
    return (
        f"{indent}{entry.figure}: {entry.baseline_values} baseline values, "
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


def _everything_left_out(left_out: Sequence[LeftOut]) -> Iterator[str]:
    yield from _section("Left out", left_out, _left_out)
    in_a_mac_vm = sum(
        entry.reason is LeftOutReason.RUNS_IN_A_MAC_VM for entry in left_out
    )
    if in_a_mac_vm:
        yield (
            f"Jobs left out because they run in a VM on the maintainer's "
            f"Mac: {in_a_mac_vm}"
        )


def _runs(count: int, arm: Arm) -> str:
    return f"{count} {arm} run" + ("" if count == 1 else "s")


def _needs(speed_class: SpeedClassComparison) -> str:
    needs = [
        f"{need} more {arm} runs"
        for arm, need in (
            (Arm.BASELINE, speed_class.baseline_needs),
            (Arm.CANDIDATE, speed_class.candidate_needs),
        )
        if need
    ]
    return (
        f"  needs {' and '.join(needs)}; re-run ci-experiment:push, which "
        "tops up the class needing the fewest runs"
    )


def _speed_class(
    speed_class: SpeedClassComparison, *, uncalibrated: bool
) -> Iterator[str]:
    yield (
        f"Speed class {speed_class.speed_class}: "
        f"{_runs(speed_class.baseline_runs, Arm.BASELINE)}, "
        f"{_runs(speed_class.candidate_runs, Arm.CANDIDATE)}; "
        f"{speed_class.verdict}"
        + (f"; {JUDGED_UNCALIBRATED}" if uncalibrated else "")
    )
    for spread in speed_class.spreads:
        yield from _figure(spread)
    if speed_class.verdict is ClassVerdict.TOO_THIN:
        yield _needs(speed_class)
        return
    yield from _section(
        "  Regressions",
        speed_class.regressions,
        lambda entry: _regression(entry, "    "),
    )
    yield from _section(
        "  Not judged",
        speed_class.not_judged,
        lambda entry: _not_judged(entry, "    "),
    )


def _jobs_left_out_for_speed(comparison: ArmComparison) -> list[LeftOut]:
    return [
        entry
        for entry in comparison.left_out
        if entry.speed is not None and entry.figure != str(CriticalPathFigure())
    ]


def _left_out_as(
    left_out: Sequence[LeftOut], reason: SpeedLeftOutReason, arm: Arm
) -> int:
    return sum(
        1
        for entry in left_out
        if entry.arm is arm
        and entry.speed is not None
        and entry.speed.reason is reason
    )


def _no_class_judged(comparison: ArmComparison) -> str:
    left_out = _jobs_left_out_for_speed(comparison)
    by_reason = [
        f"{baseline} baseline and {candidate} candidate jobs left out as "
        f"{_LEFT_OUT_AS[reason]}"
        for reason in SpeedLeftOutReason
        if (baseline := _left_out_as(left_out, reason, Arm.BASELINE))
        + (candidate := _left_out_as(left_out, reason, Arm.CANDIDATE))
    ]
    if not by_reason:
        return "no class judged: no job was left out for its runner speed"
    return f"no class judged: {'; '.join(by_reason)}"


def _recalibration(comparison: ArmComparison) -> Iterator[str]:
    yield "Recalibration needed, for:"
    yield from (
        _left_out(entry)
        for entry in _jobs_left_out_for_speed(comparison)
        if entry.speed is not None
        and entry.speed.reason.sets_recalibration_needed
    )
    yield _RECALIBRATE


def _heading(comparison: ArmComparison) -> Iterator[str]:
    yield f"Stratum: {comparison.stratum}"
    yield f"Figure under test: {comparison.figure_under_test}"
    yield f"Baseline runs: {' '.join(comparison.baseline_runs)}"
    yield f"Candidate runs: {' '.join(comparison.candidate_runs)}"


def _per_speed_class_lines(
    comparison: ArmComparison, judgement: PerSpeedClassJudgement
) -> Iterator[str]:
    if comparison.stratum_uncalibrated:
        yield UNCALIBRATED_LINE
    yield from _heading(comparison)
    if judgement.calibration is not None:
        source = judgement.calibration
        yield (
            f"Calibration: {source.path} (sha256 {source.sha256}), "
            f"classifying part {source.classifying_part} on "
            f"{source.runner_label}"
        )
    yield _FLOOR_LINE
    if judgement.speed_classes:
        yield (
            "Speed classes (median, minimum and maximum over the runs "
            "giving a value):"
        )
    else:
        yield "Speed classes: none"
    for speed_class in judgement.speed_classes:
        yield from _speed_class(
            speed_class, uncalibrated=comparison.stratum_uncalibrated
        )
    yield from _section(
        "Test-count regressions (over every admitted job)",
        judgement.test_count_regressions,
        _regression,
    )
    yield from _section(
        "Test counts not judged", judgement.test_count_not_judged, _not_judged
    )
    yield from _everything_left_out(comparison.left_out)
    yield from _section(
        "Failing candidate tasks", comparison.failing_candidate_tasks, _failing
    )
    if judgement.recalibration_needed:
        yield from _recalibration(comparison)
    if all(
        each.verdict is ClassVerdict.TOO_THIN
        for each in judgement.speed_classes
    ):
        yield _no_class_judged(comparison)
    if comparison.stratum_uncalibrated:
        yield f"Verdict: {comparison.verdict} ({JUDGED_UNCALIBRATED})"
    else:
        yield f"Verdict: {comparison.verdict}"


def _pooled_lines(
    comparison: ArmComparison, judgement: PooledJudgement
) -> Iterator[str]:
    yield POOLED_WARNING
    yield from _heading(comparison)
    yield "Figures (median, minimum and maximum over the runs giving a value):"
    for spread in judgement.spreads:
        yield from _figure(spread)
    yield from _everything_left_out(comparison.left_out)
    yield from _section(
        "Failing candidate tasks", comparison.failing_candidate_tasks, _failing
    )
    yield from _section("Regressions", judgement.regressions, _regression)
    yield from _section("Not judged", judgement.not_judged, _not_judged)
    yield f"Verdict: {comparison.verdict} (pooled across speed classes)"


def _lines(comparison: ArmComparison) -> Iterator[str]:
    match comparison.judgement:
        case PooledJudgement() as judgement:
            yield from _pooled_lines(comparison, judgement)
        case PerSpeedClassJudgement() as judgement:
            yield from _per_speed_class_lines(comparison, judgement)


def arm_comparison_report(comparison: ArmComparison) -> str:
    return "".join(f"{line}\n" for line in _lines(comparison))
