from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum, unique
from fractions import Fraction
from typing import Annotated, Final, Literal, Self

from pydantic import Field, model_validator

from tasks.shared.build_measurement.record_model import RecordModel
from tasks.shared.build_measurement.timeline import TaskOutcome
from tasks.shared.ci_timing.errors import (
    AmbiguousFigureError,
    CriticalPathStratumError,
    MisplacedRepetitionError,
    RepeatedRunError,
    UnknownFigureError,
)
from tasks.shared.ci_timing.exact_arithmetic import exactly, median
from tasks.shared.ci_timing.experiment_jobs import (
    repetition_arm,
)
from tasks.shared.ci_timing.figure_gathering import (
    ArmFigures,
    ComparedRun,
    FiguresSeen,
    Gathering,
    SetLeftOut,
    compared_jobs,
    figure_job,
    gather_figures,
    gather_job_and_task_figures,
    gather_lane_counts,
    jobs_on_the_path,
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
    JobConclusion,
    JobRecord,
    NotReportedReason,
    OperatingSystem,
    Reported,
)
from tasks.shared.ci_timing.set_aside import NO_JOB_SET_ASIDE, SetAsideJobs
from tasks.shared.ci_timing.speed_classes import (
    CalibrationSource,
    LeftOutForSpeed,
    Placed,
    Placement,
    RunnerSpeedClassification,
    SpeedClassification,
    SpeedLeftOut,
)
from tasks.shared.ci_timing.stratum import Stratum

COMPARISON_DOCUMENT_VERSION: Final = 2
MINIMUM_RUNS_PER_ARM = 5
TASK_REGRESSION_RATIO = Fraction(105, 100)
REGRESSION_FLOOR_SECONDS = Fraction(2)
NO_REGRESSION_FLOOR = Fraction(0)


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


def _absent(value: object) -> bool:
    return value is None


class LeftOut(RecordModel):
    arm: Arm
    run: str
    figure: str | None
    job: str | None
    job_id: int | None = Field(default=None, exclude_if=_absent)
    conclusion: JobConclusion | None = Field(default=None, exclude_if=_absent)
    reason: LeftOutReason
    not_reported: NotReportedReason | None = None
    speed: SpeedLeftOut | None = None

    @model_validator(mode="after")
    def _speed_says_why_a_job_was_left_out_for_speed(self) -> Self:
        for_speed = self.reason is LeftOutReason.LEFT_OUT_FOR_SPEED
        if for_speed != (self.speed is not None):
            raise ValueError(
                "a job left out for its runner speed, and only such a job, "
                "carries the speed placement that left it out"
            )
        return self

    @model_validator(mode="after")
    def _a_job_id_names_a_set_aside_job(self) -> Self:
        set_aside = self.reason is LeftOutReason.SET_ASIDE_FOR_A_RE_RUN
        if set_aside != (self.job_id is not None):
            raise ValueError(
                "a job set aside for a re-run, and only such a job, carries "
                "its job ID"
            )
        return self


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


@unique
class ClassVerdict(StrEnum):
    TOO_THIN = "too thin"
    REJECTED = "rejected"
    ACCEPTED = "accepted"
    WITHIN_NOISE = "within noise"


class SpeedClassComparison(RecordModel):
    speed_class: str
    baseline_runs: int
    candidate_runs: int
    baseline_needs: int
    candidate_needs: int
    spreads: tuple[FigureSpread, ...]
    regressions: tuple[Regression, ...]
    not_judged: tuple[NotJudged, ...]
    verdict: ClassVerdict


class PerSpeedClassJudgement(RecordModel):
    kind: Literal["per speed class"] = "per speed class"
    calibration: CalibrationSource | None
    speed_classes: tuple[SpeedClassComparison, ...]
    test_count_regressions: tuple[Regression, ...]
    test_count_not_judged: tuple[NotJudged, ...]
    recalibration_needed: bool


class PooledJudgement(RecordModel):
    kind: Literal["pooled across speed classes"] = "pooled across speed classes"
    spreads: tuple[FigureSpread, ...]
    regressions: tuple[Regression, ...]
    not_judged: tuple[NotJudged, ...]


class ArmComparison(RecordModel):
    schema_version: Literal[2] = COMPARISON_DOCUMENT_VERSION
    stratum: Stratum
    figure_under_test: str
    qualifying_only: bool
    baseline_runs: tuple[str, ...]
    candidate_runs: tuple[str, ...]
    judgement: Annotated[
        PerSpeedClassJudgement | PooledJudgement,
        Field(discriminator="kind"),
    ]
    left_out: tuple[LeftOut, ...]
    failing_candidate_tasks: tuple[FailingTask, ...]
    verdict: Verdict
    pooled_across_speed_classes: bool
    stratum_uncalibrated: bool

    @model_validator(mode="after")
    def _marked_as_pooled_exactly_when_pooled(self) -> Self:
        pooled = isinstance(self.judgement, PooledJudgement)
        if pooled != self.pooled_across_speed_classes:
            raise ValueError(
                "pooled_across_speed_classes must say whether the judgement "
                "was pooled across speed classes"
            )
        return self

    @model_validator(mode="after")
    def _marked_as_uncalibrated_exactly_when_judged_with_no_calibration(
        self,
    ) -> Self:
        uncalibrated = (
            isinstance(self.judgement, PerSpeedClassJudgement)
            and self.judgement.calibration is None
        )
        if uncalibrated != self.stratum_uncalibrated:
            raise ValueError(
                "stratum_uncalibrated must say whether the stratum was "
                "judged per speed class with no calibration"
            )
        return self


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


def refuse_repeated_runs(records: Sequence[CiRunRecord]) -> None:
    references = [run_reference(record) for record in records]
    if repeated := sorted(
        {each for each in references if references.count(each) > 1}
    ):
        raise RepeatedRunError(
            f"run attempts given more than once: {', '.join(repeated)}; "
            f"name each run attempt once, in one arm"
        )


def refuse_misplaced_repetitions(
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


def figures_under_test_present(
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


def check_present(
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


type RisingFigure = JobFigure | CriticalPathFigure | TaskFigure | CratesFigure


def _rise_limit(
    figure: RisingFigure, baseline: ExactSpread, floor_seconds: Fraction
) -> tuple[RegressionKind, Fraction, Fraction]:
    match figure:
        case JobFigure():
            return (
                RegressionKind.ABOVE_THE_BASELINE_MAXIMUM,
                baseline.maximum,
                baseline.maximum + floor_seconds,
            )
        case CriticalPathFigure():
            return (
                RegressionKind.ABOVE_THE_BASELINE_MAXIMUM,
                baseline.maximum,
                baseline.maximum,
            )
        case TaskFigure():
            return (
                RegressionKind.MEDIAN_ROSE_MORE_THAN_5_PERCENT,
                baseline.median,
                max(
                    baseline.median * TASK_REGRESSION_RATIO,
                    baseline.median + floor_seconds,
                ),
            )
        case CratesFigure():
            return (
                RegressionKind.MEDIAN_ROSE_MORE_THAN_5_PERCENT,
                baseline.median,
                baseline.median * TASK_REGRESSION_RATIO,
            )


def _regression(
    figure: Figure,
    baseline: ExactSpread,
    candidate: ExactSpread,
    *,
    absent: bool,
    floor_seconds: Fraction,
) -> Regression | None:
    if isinstance(figure, LaneFigure):
        if candidate.minimum >= baseline.minimum:
            return None
        kind = (
            RegressionKind.ABSENT_FROM_THE_CANDIDATE
            if absent
            else RegressionKind.LOWEST_COUNT_FELL
        )
        was, now = baseline.minimum, candidate.minimum
    else:
        kind, was, limit = _rise_limit(figure, baseline, floor_seconds)
        if candidate.median <= limit:
            return None
        now = candidate.median
    return Regression(
        figure=str(figure), kind=kind, baseline=float(was), candidate=float(now)
    )


@dataclass(frozen=True, slots=True)
class Judgement:
    regressions: tuple[Regression, ...]
    not_judged: tuple[NotJudged, ...]


def judge_figures(
    figures: Sequence[Figure],
    baseline: ArmFigures,
    candidate: ArmFigures,
    *,
    floor_seconds: Fraction,
) -> Judgement:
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
            floor_seconds=floor_seconds,
        ):
            regressions.append(regression)
    return Judgement(tuple(regressions), tuple(not_judged))


def failing_tasks(
    records: Iterable[CiRunRecord], set_aside: SetAsideJobs
) -> tuple[FailingTask, ...]:
    return tuple(
        FailingTask(run=run_reference(record), job=job.name, task=task.name)
        for record in records
        for job in compared_jobs(record)
        if not set_aside.holds(job)
        for task in reported_items(job.tasks)
        if task.outcome is TaskOutcome.FAILED
    )


def figure_spread(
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


def set_figures(records: Sequence[CiRunRecord], stratum: Stratum) -> SetFigures:
    """Gather one set's figures in the stratum, admitting every run."""
    refuse_repeated_runs(records)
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


def attached_to_arms(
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
            job_id=entry.job_id,
            conclusion=entry.conclusion,
            reason=entry.reason,
            not_reported=entry.not_reported,
        )
        for entry in left_out
    )


def refuse_a_critical_path_outside_macos(
    under_test: Figure, stratum: Stratum
) -> None:
    if (
        isinstance(under_test, CriticalPathFigure)
        and stratum.os is not OperatingSystem.MACOS
    ):
        raise CriticalPathStratumError(
            f"a critical path crosses both OSes and is compared only in a "
            f"macos stratum, not {stratum.os}"
        )


@dataclass(frozen=True, slots=True)
class _ClassedRun:
    arm: Arm
    run: ComparedRun
    placements: Mapping[str, Placement]

    def in_class(self, speed_class: str) -> ComparedRun:
        return ComparedRun(
            self.run.record,
            tuple(
                job
                for job in self.run.admitted_jobs
                if self.placements[job.name] == Placed(speed_class)
            ),
        )


@dataclass(frozen=True, slots=True)
class _ClassedPath:
    arm: Arm
    record: CiRunRecord
    speed_class: str
    seconds: Fraction
    other_strata: frozenset[tuple[Stratum, str]]


@dataclass
class _SpeedPlacement:
    stratum: Stratum
    classification: SpeedClassification
    left_out: list[LeftOut] = field(default_factory=list)

    @property
    def of_the_stratum(self) -> RunnerSpeedClassification:
        return self.classification(self.stratum)

    def classed(self, arm: Arm, run: ComparedRun) -> _ClassedRun:
        placements = {}
        for job in run.admitted_jobs:
            placement = self.of_the_stratum.place(job)
            placements[job.name] = placement
            if isinstance(placement, LeftOutForSpeed):
                self._leave_out(
                    arm,
                    run,
                    str(JobFigure(figure_job(job))),
                    job.name,
                    placement,
                )
        return _ClassedRun(arm, run, placements)

    def _leave_out(
        self,
        arm: Arm,
        run: ComparedRun,
        figure: str,
        job: str,
        placement: LeftOutForSpeed,
    ) -> None:
        self.left_out.append(
            LeftOut(
                arm=arm,
                run=run_reference(run.record),
                figure=figure,
                job=job,
                reason=LeftOutReason.LEFT_OUT_FOR_SPEED,
                speed=placement.speed,
            )
        )

    def _stratum_of(self, job: JobRecord) -> Stratum | None:
        if self.stratum.holds(job):
            return self.stratum
        if isinstance(job.os, Reported):
            return Stratum.of_os(job.os.value)
        return None

    def _placement_on_the_path(
        self, classed: _ClassedRun, stratum: Stratum, job: JobRecord
    ) -> Placement | None:
        if stratum == self.stratum:
            return classed.placements.get(job.name)
        return self.classification(stratum).place(job)

    def path_class(
        self, classed: _ClassedRun, gathering: Gathering
    ) -> _ClassedPath | None:
        path = gathering.admitted_critical_path(classed.run)
        if path is None:
            return None
        classes_of: dict[Stratum, set[str]] = {}
        for job in jobs_on_the_path(classed.run.record, path):
            stratum = self._stratum_of(job)
            if stratum is None:
                gathering.leave_out(
                    classed.run.record,
                    LeftOutReason.PATH_JOB_IN_NO_STRATUM,
                    figure=CriticalPathFigure(),
                    job=job.name,
                )
                return None
            on_the_path = self._placement_on_the_path(classed, stratum, job)
            if on_the_path is None:
                continue
            if isinstance(on_the_path, LeftOutForSpeed):
                self._leave_out(
                    classed.arm,
                    classed.run,
                    str(CriticalPathFigure()),
                    job.name,
                    on_the_path,
                )
                return None
            classes_of.setdefault(stratum, set()).add(on_the_path.speed_class)
        own = classes_of.pop(self.stratum, set())
        if not own and len(self.of_the_stratum.speed_classes) == 1:
            own = set(self.of_the_stratum.speed_classes)
        if len(own) != 1 or any(len(each) > 1 for each in classes_of.values()):
            gathering.leave_out(
                classed.run.record,
                LeftOutReason.PATH_SPANS_SPEED_CLASSES,
                figure=CriticalPathFigure(),
            )
            return None
        [speed_class] = own
        return _ClassedPath(
            classed.arm,
            classed.run.record,
            speed_class,
            exactly(path.execution_seconds),
            frozenset(
                (stratum, other_class)
                for stratum, [other_class] in classes_of.items()
            ),
        )

    @property
    def recalibration_needed(self) -> bool:
        return any(
            entry.speed is not None
            and entry.figure != str(CriticalPathFigure())
            and entry.speed.reason.sets_recalibration_needed
            for entry in self.left_out
        )


def _paths_judged_in(
    speed_class: str,
    paths: Iterable[_ClassedPath],
    gathering: Gathering,
) -> list[_ClassedPath]:
    in_class = [path for path in paths if path.speed_class == speed_class]
    classes_of: dict[Stratum, set[str]] = {}
    for path in in_class:
        for stratum, other_class in path.other_strata:
            classes_of.setdefault(stratum, set()).add(other_class)
    if all(len(classes) == 1 for classes in classes_of.values()):
        return in_class
    for path in in_class:
        gathering.leave_out(
            path.record,
            LeftOutReason.PATH_CROSSES_ANOTHER_STRATUMS_SPEED_CLASSES,
            figure=CriticalPathFigure(),
        )
    return []


def _leave_out_the_jobs_placed_in(
    speed_class: str, classed: Iterable[_ClassedRun], gathering: Gathering
) -> None:
    for run in classed:
        for job in run.in_class(speed_class).admitted_jobs:
            gathering.leave_out(
                run.run.record,
                LeftOutReason.NO_RUN_OF_THE_FIGURE_UNDER_TEST_IN_ITS_CLASS,
                figure=JobFigure(figure_job(job)),
                job=job.name,
            )


def _needs(runs: int) -> int:
    return max(0, MINIMUM_RUNS_PER_ARM - runs)


def _class_verdict(
    under_test: Figure,
    before: ArmFigures,
    after: ArmFigures,
    judgement: Judgement,
) -> ClassVerdict:
    if judgement.regressions:
        return ClassVerdict.REJECTED
    improved = (
        exact_spread(after.of(under_test)).median
        < exact_spread(before.of(under_test)).minimum
    )
    return ClassVerdict.ACCEPTED if improved else ClassVerdict.WITHIN_NOISE


def _judge_class(
    speed_class: str,
    under_test: Figure,
    before: ArmFigures,
    after: ArmFigures,
) -> SpeedClassComparison | None:
    baseline_runs = len(before.of(under_test))
    candidate_runs = len(after.of(under_test))
    if baseline_runs == candidate_runs == 0:
        return None
    figures = sorted(before.values.keys() | after.values.keys(), key=str)
    thin = min(baseline_runs, candidate_runs) < MINIMUM_RUNS_PER_ARM
    judgement = (
        Judgement((), ())
        if thin
        else judge_figures(
            figures, before, after, floor_seconds=REGRESSION_FLOOR_SECONDS
        )
    )
    return SpeedClassComparison(
        speed_class=speed_class,
        baseline_runs=baseline_runs,
        candidate_runs=candidate_runs,
        baseline_needs=_needs(baseline_runs),
        candidate_needs=_needs(candidate_runs),
        spreads=tuple(figure_spread(f, before, after) for f in figures),
        regressions=judgement.regressions,
        not_judged=judgement.not_judged,
        verdict=ClassVerdict.TOO_THIN
        if thin
        else _class_verdict(under_test, before, after, judgement),
    )


def _test_count_guard(before: ArmFigures, after: ArmFigures) -> Judgement:
    regressions = []
    not_judged = []
    lanes = {
        figure
        for figure in before.values.keys() | before.lanes_ran
        if isinstance(figure, LaneFigure)
    }
    for lane in sorted(lanes, key=str):
        counted, candidate = before.of(lane), after.of(lane)
        ran = lane in after.lanes_ran
        if not counted or (ran and not candidate):
            not_judged.append(
                NotJudged(
                    figure=str(lane),
                    baseline_values=len(counted),
                    candidate_values=len(candidate),
                )
            )
            continue
        lowest = min(counted)
        candidate_lowest = min(candidate, default=Fraction(0))
        if candidate_lowest < lowest:
            regressions.append(
                Regression(
                    figure=str(lane),
                    kind=RegressionKind.LOWEST_COUNT_FELL
                    if ran
                    else RegressionKind.ABSENT_FROM_THE_CANDIDATE,
                    baseline=float(lowest),
                    candidate=float(candidate_lowest),
                )
            )
    return Judgement(tuple(regressions), tuple(not_judged))


def overall_verdict(
    classes: Iterable[ClassVerdict],
    *,
    test_count_regressed: bool,
    a_candidate_task_failed: bool,
) -> Verdict:
    judged = [each for each in classes if each is not ClassVerdict.TOO_THIN]
    if (
        test_count_regressed
        or a_candidate_task_failed
        or ClassVerdict.REJECTED in judged
    ):
        return Verdict.REJECTED
    if not judged:
        return Verdict.TOO_FEW_RUNS
    if all(each is ClassVerdict.ACCEPTED for each in judged):
        return Verdict.ACCEPTED
    return Verdict.WITHIN_NOISE


def _present_figures(seen: FiguresSeen) -> list[Figure]:
    return list(seen.every_task_figure())


def compare_arms(
    baseline: Sequence[CiRunRecord],
    candidate: Sequence[CiRunRecord],
    stratum: Stratum,
    figure_under_test: FigureUnderTest,
    *,
    qualifying_only: bool,
    classification: SpeedClassification,
    set_aside: SetAsideJobs = NO_JOB_SET_ASIDE,
) -> ArmComparison:
    """Compare the arms within each runner speed class of the stratum."""
    under_test = figure_under_test.figure
    refuse_a_critical_path_outside_macos(under_test, stratum)
    refuse_repeated_runs([*baseline, *candidate])
    refuse_misplaced_repetitions(Arm.BASELINE, baseline)
    refuse_misplaced_repetitions(Arm.CANDIDATE, candidate)
    gathering = Gathering(stratum, [], set_aside)
    arms = {
        Arm.BASELINE: gathering.compared_runs(
            baseline, qualifying_only=qualifying_only
        ),
        Arm.CANDIDATE: gathering.compared_runs(
            candidate, qualifying_only=qualifying_only
        ),
    }
    admission = len(gathering.left_out)
    every_run = [*arms[Arm.BASELINE], *arms[Arm.CANDIDATE]]
    if stratum.os is OperatingSystem.MACOS:
        refuse_mixed_critical_paths(every_run)
    seen = FiguresSeen.across(stratum, every_run)
    check_present(
        figure_under_test,
        figures_under_test_present(
            stratum, [*baseline, *candidate], _present_figures(seen)
        ),
    )
    placement = _SpeedPlacement(stratum, classification)
    speed_classes_of_the_stratum = placement.of_the_stratum.speed_classes
    classed = {
        arm: [placement.classed(arm, run) for run in runs]
        for arm, runs in arms.items()
    }
    paths = [
        path
        for runs in classed.values()
        for run in runs
        if stratum.os is OperatingSystem.MACOS
        and (path := placement.path_class(run, gathering)) is not None
    ]
    judged_paths = {
        speed_class: _paths_judged_in(speed_class, paths, gathering)
        for speed_class in speed_classes_of_the_stratum
    }

    def class_figures(arm: Arm, speed_class: str) -> ArmFigures:
        figures = ArmFigures()
        for run in classed[arm]:
            gather_job_and_task_figures(
                gathering, run.in_class(speed_class), seen, figures
            )
        for path in judged_paths[speed_class]:
            if path.arm is arm:
                figures.add(CriticalPathFigure(), path.seconds)
        return figures

    judged_classes: list[SpeedClassComparison] = []
    for speed_class in speed_classes_of_the_stratum:
        judged = _judge_class(
            speed_class,
            under_test,
            class_figures(Arm.BASELINE, speed_class),
            class_figures(Arm.CANDIDATE, speed_class),
        )
        if judged is None:
            _leave_out_the_jobs_placed_in(
                speed_class,
                (run for runs in classed.values() for run in runs),
                gathering,
            )
        else:
            judged_classes.append(judged)
    speed_classes = tuple(judged_classes)

    def lane_counts(arm: Arm) -> ArmFigures:
        figures = ArmFigures()
        for run in arms[arm]:
            gather_lane_counts(gathering, run, seen, figures)
        return figures

    guard = _test_count_guard(
        lane_counts(Arm.BASELINE), lane_counts(Arm.CANDIDATE)
    )
    failing = failing_tasks(candidate, gathering.set_aside)
    return ArmComparison(
        stratum=stratum,
        figure_under_test=str(figure_under_test),
        qualifying_only=qualifying_only,
        baseline_runs=tuple(run_reference(record) for record in baseline),
        candidate_runs=tuple(run_reference(record) for record in candidate),
        judgement=PerSpeedClassJudgement(
            calibration=placement.of_the_stratum.calibration,
            speed_classes=speed_classes,
            test_count_regressions=guard.regressions,
            test_count_not_judged=guard.not_judged,
            recalibration_needed=placement.recalibration_needed,
        ),
        left_out=(
            *attached_to_arms(
                gathering.left_out[:admission], baseline, candidate
            ),
            *placement.left_out,
            *attached_to_arms(
                gathering.left_out[admission:], baseline, candidate
            ),
        ),
        failing_candidate_tasks=failing,
        verdict=overall_verdict(
            (each.verdict for each in speed_classes),
            test_count_regressed=bool(guard.regressions),
            a_candidate_task_failed=bool(failing),
        ),
        pooled_across_speed_classes=False,
        stratum_uncalibrated=placement.of_the_stratum.calibration is None,
    )
