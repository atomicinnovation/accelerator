from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from enum import StrEnum, unique
from fractions import Fraction
from typing import Literal

from tasks.shared.build_measurement.record_model import RecordModel
from tasks.shared.build_measurement.timeline import TaskOutcome
from tasks.shared.ci_timing.errors import (
    AmbiguousFigureError,
    CriticalPathStratumError,
    MisplacedRepetitionError,
    RepeatedRunError,
    UnknownFigureError,
)
from tasks.shared.ci_timing.exact_arithmetic import median
from tasks.shared.ci_timing.experiment_jobs import (
    repetition_arm,
)
from tasks.shared.ci_timing.figure_gathering import (
    ArmFigures,
    FiguresSeen,
    Gathering,
    SetLeftOut,
    compared_jobs,
    figure_job,
    gather_figures,
    refuse_mixed_critical_paths,
    reported_items,
    run_reference,
)
from tasks.shared.ci_timing.figures import (
    CratesFigure,
    CriticalPathFigure,
    Figure,
    FigureUnderTest,
    FigureUnit,
    JobFigure,
    LaneFigure,
    TaskFigure,
)
from tasks.shared.ci_timing.left_out import LeftOutReason
from tasks.shared.ci_timing.record import (
    CiRunRecord,
    NotReportedReason,
    OperatingSystem,
)
from tasks.shared.ci_timing.stratum import Stratum

MINIMUM_RUNS_PER_ARM = 5
TASK_REGRESSION_RATIO = Fraction(105, 100)


@unique
class Verdict(StrEnum):
    TOO_FEW_RUNS = "too few runs"
    REJECTED = "rejected"
    ACCEPTED = "accepted"
    WITHIN_NOISE = "within noise"


@unique
class Arm(StrEnum):
    BASELINE = "baseline"
    CANDIDATE = "candidate"


@unique
class RegressionKind(StrEnum):
    ABOVE_THE_BASELINE_MAXIMUM = (
        "the candidate median is above the baseline maximum"
    )
    MEDIAN_ROSE_MORE_THAN_5_PERCENT = (
        "the candidate median is more than 5% above the baseline median"
    )
    LOWEST_COUNT_FELL = (
        "the candidate's lowest count is below the baseline's lowest"
    )
    ABSENT_FROM_THE_CANDIDATE = "no candidate run ran the lane"


class Spread(RecordModel):
    median: float
    minimum: float
    maximum: float
    values: int


class FigureSpread(RecordModel):
    figure: str
    unit: FigureUnit
    baseline: Spread | None
    candidate: Spread | None


class LeftOut(RecordModel):
    arm: Arm
    run: str
    figure: str | None
    job: str | None
    reason: LeftOutReason
    not_reported: NotReportedReason | None = None


class FailingTask(RecordModel):
    run: str
    job: str
    task: str


class Regression(RecordModel):
    figure: str
    kind: RegressionKind
    baseline: float
    candidate: float


class NotJudged(RecordModel):
    figure: str
    baseline_values: int
    candidate_values: int


class ArmComparison(RecordModel):
    schema_version: Literal[1] = 1
    stratum: Stratum
    figure_under_test: str
    qualifying_only: bool
    baseline_runs: tuple[str, ...]
    candidate_runs: tuple[str, ...]
    spreads: tuple[FigureSpread, ...]
    left_out: tuple[LeftOut, ...]
    failing_candidate_tasks: tuple[FailingTask, ...]
    regressions: tuple[Regression, ...]
    not_judged: tuple[NotJudged, ...]
    verdict: Verdict


def comparison_text(comparison: ArmComparison) -> str:
    return comparison.model_dump_json(indent=2) + "\n"


@dataclass(frozen=True, slots=True)
class ExactSpread:
    median: Fraction
    minimum: Fraction
    maximum: Fraction
    values: int

    def shown(self) -> Spread:
        return Spread(
            median=float(self.median),
            minimum=float(self.minimum),
            maximum=float(self.maximum),
            values=self.values,
        )


def exact_spread(values: Sequence[Fraction]) -> ExactSpread:
    return ExactSpread(median(values), min(values), max(values), len(values))


@dataclass(frozen=True, slots=True)
class SetFigures:
    stratum: Stratum
    runs: tuple[str, ...]
    spreads: tuple[tuple[Figure, ExactSpread], ...]
    left_out: tuple[SetLeftOut, ...]

    def spread_of(self, figure: Figure) -> ExactSpread | None:
        return next(
            (spread for each, spread in self.spreads if each == figure), None
        )


def _refuse_repeated_runs(records: Sequence[CiRunRecord]) -> None:
    references = [run_reference(record) for record in records]
    if repeated := sorted(
        {each for each in references if references.count(each) > 1}
    ):
        raise RepeatedRunError(
            f"run attempts given more than once: {', '.join(repeated)}; "
            f"name each run attempt once, in one arm"
        )


def _refuse_misplaced_repetitions(
    arm: Arm, records: Iterable[CiRunRecord]
) -> None:
    for record in records:
        for job in record.jobs:
            if repetition_arm(job.name) not in {None, arm}:
                raise MisplacedRepetitionError(
                    f"run {run_reference(record)}, given as the {arm} arm, "
                    f"holds the repetition {job.name!r} of the other arm; "
                    f"give each experiment run as the arm it ran"
                )


def _figures_under_test_present(
    stratum: Stratum,
    records: Iterable[CiRunRecord],
    figures: Iterable[Figure],
) -> set[str]:
    present = {
        str(figure)
        for figure in figures
        if isinstance(figure, JobFigure | TaskFigure | CriticalPathFigure)
    }
    present.update(
        str(JobFigure(figure_job(job)))
        for record in records
        for job in compared_jobs(record)
        if stratum.holds(job)
    )
    if stratum.os is OperatingSystem.MACOS:
        present.add(str(CriticalPathFigure()))
    return present


def _check_present(
    figure_under_test: FigureUnderTest, present: set[str]
) -> None:
    named = str(figure_under_test)
    if named in present:
        return
    match figure_under_test.figure:
        case TaskFigure(job=job, task=task, step=None):
            bare = str(TaskFigure(job, task, None))
            qualified = sorted(
                each for each in present if each.startswith(f"{bare}#")
            )
            if qualified:
                raise AmbiguousFigureError(
                    f"{named} ran in more than one step; name one of: "
                    f"{', '.join(qualified)}"
                )
    raise UnknownFigureError(
        f"{named} is not a figure in the stratum; the figures are: "
        f"{', '.join(sorted(present))}"
    )


def _regression(
    figure: Figure,
    baseline: ExactSpread,
    candidate: ExactSpread,
    *,
    absent: bool,
) -> Regression | None:
    found: tuple[RegressionKind, Fraction, Fraction] | None = None
    match figure:
        case JobFigure() | CriticalPathFigure():
            if candidate.median > baseline.maximum:
                found = (
                    RegressionKind.ABOVE_THE_BASELINE_MAXIMUM,
                    baseline.maximum,
                    candidate.median,
                )
        case TaskFigure() | CratesFigure():
            if candidate.median > baseline.median * TASK_REGRESSION_RATIO:
                found = (
                    RegressionKind.MEDIAN_ROSE_MORE_THAN_5_PERCENT,
                    baseline.median,
                    candidate.median,
                )
        case LaneFigure():
            if candidate.minimum < baseline.minimum:
                found = (
                    RegressionKind.ABSENT_FROM_THE_CANDIDATE
                    if absent
                    else RegressionKind.LOWEST_COUNT_FELL,
                    baseline.minimum,
                    candidate.minimum,
                )
    if found is None:
        return None
    kind, was, now = found
    return Regression(
        figure=str(figure), kind=kind, baseline=float(was), candidate=float(now)
    )


@dataclass(frozen=True, slots=True)
class _Judgement:
    regressions: tuple[Regression, ...]
    not_judged: tuple[NotJudged, ...]


def _judge(
    figures: Sequence[Figure], baseline: ArmFigures, candidate: ArmFigures
) -> _Judgement:
    regressions = []
    not_judged = []
    for figure in figures:
        before, after = baseline.of(figure), candidate.of(figure)
        if min(len(before), len(after)) < MINIMUM_RUNS_PER_ARM:
            not_judged.append(
                NotJudged(
                    figure=str(figure),
                    baseline_values=len(before),
                    candidate_values=len(after),
                )
            )
        elif regression := _regression(
            figure,
            exact_spread(before),
            exact_spread(after),
            absent=figure not in candidate.lanes_ran,
        ):
            regressions.append(regression)
    return _Judgement(tuple(regressions), tuple(not_judged))


def _failing_tasks(
    records: Iterable[CiRunRecord],
) -> tuple[FailingTask, ...]:
    return tuple(
        FailingTask(run=run_reference(record), job=job.name, task=task.name)
        for record in records
        for job in compared_jobs(record)
        for task in reported_items(job.tasks)
        if task.outcome is TaskOutcome.FAILED
    )


def _figure_spread(
    figure: Figure, baseline: ArmFigures, candidate: ArmFigures
) -> FigureSpread:
    def shown(values: Sequence[Fraction]) -> Spread | None:
        return exact_spread(values).shown() if values else None

    return FigureSpread(
        figure=str(figure),
        unit=figure.unit,
        baseline=shown(baseline.of(figure)),
        candidate=shown(candidate.of(figure)),
    )


def _verdict(
    figure_under_test: Figure,
    baseline: ArmFigures,
    candidate: ArmFigures,
    judgement: _Judgement,
    failing: Sequence[FailingTask],
) -> Verdict:
    if judgement.regressions or failing:
        return Verdict.REJECTED
    improved = (
        exact_spread(candidate.of(figure_under_test)).median
        < exact_spread(baseline.of(figure_under_test)).minimum
    )
    return Verdict.ACCEPTED if improved else Verdict.WITHIN_NOISE


def set_figures(records: Sequence[CiRunRecord], stratum: Stratum) -> SetFigures:
    """Gather one set's figures in the stratum, admitting every run."""
    _refuse_repeated_runs(records)
    gathering = Gathering(stratum, [])
    runs = gathering.compared_runs(records, qualifying_only=False)
    if stratum.os is OperatingSystem.MACOS:
        refuse_mixed_critical_paths(runs)
    figures = gather_figures(gathering, runs, FiguresSeen.across(stratum, runs))
    return SetFigures(
        stratum=stratum,
        runs=tuple(run_reference(record) for record in records),
        spreads=tuple(
            sorted(
                (
                    (figure, exact_spread(values))
                    for figure, values in figures.values.items()
                ),
                key=lambda entry: str(entry[0]),
            )
        ),
        left_out=tuple(gathering.left_out),
    )


def _attached_to_arms(
    left_out: Iterable[SetLeftOut],
    baseline: Iterable[CiRunRecord],
    candidate: Iterable[CiRunRecord],
) -> tuple[LeftOut, ...]:
    arms = {run_reference(record): Arm.BASELINE for record in baseline} | {
        run_reference(record): Arm.CANDIDATE for record in candidate
    }
    return tuple(
        LeftOut(
            arm=arms[entry.run],
            run=entry.run,
            figure=None if entry.figure is None else str(entry.figure),
            job=entry.job,
            reason=entry.reason,
            not_reported=entry.not_reported,
        )
        for entry in left_out
    )


def compare_arms(
    baseline: Sequence[CiRunRecord],
    candidate: Sequence[CiRunRecord],
    stratum: Stratum,
    figure_under_test: FigureUnderTest,
    *,
    qualifying_only: bool,
) -> ArmComparison:
    """Compare the arms' figures in the stratum under the decision rule."""
    under_test = figure_under_test.figure
    if (
        isinstance(under_test, CriticalPathFigure)
        and stratum.os is not OperatingSystem.MACOS
    ):
        raise CriticalPathStratumError(
            f"a critical path crosses both OSes and is compared only in a "
            f"macos stratum, not {stratum.os}"
        )
    _refuse_repeated_runs([*baseline, *candidate])
    _refuse_misplaced_repetitions(Arm.BASELINE, baseline)
    _refuse_misplaced_repetitions(Arm.CANDIDATE, candidate)
    gathering = Gathering(stratum, [])
    baseline_runs = gathering.compared_runs(
        baseline, qualifying_only=qualifying_only
    )
    candidate_runs = gathering.compared_runs(
        candidate, qualifying_only=qualifying_only
    )
    every_run = [*baseline_runs, *candidate_runs]
    if stratum.os is OperatingSystem.MACOS:
        refuse_mixed_critical_paths(every_run)
    seen = FiguresSeen.across(stratum, every_run)
    before = gather_figures(gathering, baseline_runs, seen)
    after = gather_figures(gathering, candidate_runs, seen)
    figures = sorted(before.values.keys() | after.values.keys(), key=str)
    _check_present(
        figure_under_test,
        _figures_under_test_present(stratum, [*baseline, *candidate], figures),
    )
    failing = _failing_tasks(candidate)
    counted = min(len(before.of(under_test)), len(after.of(under_test)))
    if counted < MINIMUM_RUNS_PER_ARM:
        judgement = _Judgement((), ())
        verdict = Verdict.TOO_FEW_RUNS
    else:
        judgement = _judge(figures, before, after)
        verdict = _verdict(under_test, before, after, judgement, failing)
    return ArmComparison(
        stratum=stratum,
        figure_under_test=str(figure_under_test),
        qualifying_only=qualifying_only,
        baseline_runs=tuple(run_reference(record) for record in baseline),
        candidate_runs=tuple(run_reference(record) for record in candidate),
        spreads=tuple(_figure_spread(f, before, after) for f in figures),
        left_out=_attached_to_arms(gathering.left_out, baseline, candidate),
        failing_candidate_tasks=failing,
        regressions=judgement.regressions,
        not_judged=judgement.not_judged,
        verdict=verdict,
    )
