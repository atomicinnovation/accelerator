from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum, unique
from fractions import Fraction
from typing import Literal, Self, override

from tasks.shared.build_measurement.record_model import RecordModel
from tasks.shared.build_measurement.timeline import TaskOutcome
from tasks.shared.ci_timing.errors import (
    AmbiguousFigureError,
    CriticalPathStratumError,
    IncomparableCriticalPathsError,
    InvalidStratumError,
    MisplacedRepetitionError,
    RepeatedRunError,
    UnknownFigureError,
)
from tasks.shared.ci_timing.exact_arithmetic import exactly, median
from tasks.shared.ci_timing.experiment_jobs import (
    is_experiment_gate,
    repetition_arm,
    repetition_figure,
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
from tasks.shared.ci_timing.record import (
    CiRunRecord,
    JobRecord,
    NotReported,
    NotReportedReason,
    OperatingSystem,
    Reading,
    Reported,
)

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
class LeftOutReason(StrEnum):
    RUN_DOES_NOT_QUALIFY = "the run does not qualify"
    DID_NOT_COMPLETE = "the job did not complete"
    CPU_COUNT_NOT_REPORTED = "the job ran with no reported CPU count"
    OFF_THE_STRATUMS_CPU_COUNT = "the job ran off the stratum's CPU count"
    PATH_NOT_REPORTED = "the run's critical path is not reported"
    VALUE_NOT_REPORTED = "the run does not report the value"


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


class Stratum(RecordModel):
    os: OperatingSystem
    cpus: int | None

    @classmethod
    def parse(cls, os: str | None, cpus: str | None) -> Self:
        systems = ", ".join(OperatingSystem)
        if os is None:
            raise InvalidStratumError(
                f"name the stratum's OS with --os: one of {systems}"
            )
        try:
            system = OperatingSystem(os)
        except ValueError:
            raise InvalidStratumError(
                f"{os!r} is no runner OS: give --os as one of {systems}"
            ) from None
        if system is OperatingSystem.MACOS and cpus is None:
            raise InvalidStratumError(
                "a macos stratum is one runner CPU count: give --cpus"
            )
        if system is not OperatingSystem.MACOS and cpus is not None:
            raise InvalidStratumError(
                f"only a macos stratum takes --cpus; {system} runners are "
                f"not split by CPU count"
            )
        if cpus is None:
            return cls(os=system, cpus=None)
        if not cpus.isdecimal() or int(cpus) == 0:
            raise InvalidStratumError(f"--cpus {cpus!r} is not a CPU count")
        return cls(os=system, cpus=int(cpus))

    def cpu_count_reason_to_leave_out(
        self, job: JobRecord
    ) -> LeftOutReason | None:
        if self.cpus is None or job.cpu_count == Reported(value=self.cpus):
            return None
        if isinstance(job.cpu_count, Reported):
            return LeftOutReason.OFF_THE_STRATUMS_CPU_COUNT
        return LeftOutReason.CPU_COUNT_NOT_REPORTED

    def reason_to_leave_out(self, job: JobRecord) -> LeftOutReason | None:
        if not job.completed:
            return LeftOutReason.DID_NOT_COMPLETE
        return self.cpu_count_reason_to_leave_out(job)

    def holds(self, job: JobRecord) -> bool:
        return job.os == Reported(value=self.os)

    @override
    def __str__(self) -> str:
        if self.cpus is None:
            return str(self.os)
        return f"{self.os} on {self.cpus} CPUs"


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


@dataclass(frozen=True, slots=True)
class SetLeftOut:
    run: str
    figure: Figure | None
    job: str | None
    reason: LeftOutReason
    not_reported: NotReportedReason | None = None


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


def _reference(record: CiRunRecord) -> str:
    return f"{record.run_id}/{record.attempt}"


@dataclass(frozen=True, slots=True)
class _ComparedRun:
    record: CiRunRecord
    admitted_jobs: tuple[JobRecord, ...]

    @property
    def reference(self) -> str:
        return _reference(self.record)


@dataclass
class _ArmFigures:
    values: dict[Figure, list[Fraction]] = field(default_factory=dict)
    lanes_ran: set[LaneFigure] = field(default_factory=set)

    def add(self, figure: Figure, value: Fraction) -> None:
        self.values.setdefault(figure, []).append(value)

    def of(self, figure: Figure) -> list[Fraction]:
        return self.values.get(figure, [])


def _figure_job(job: JobRecord) -> str:
    return repetition_figure(job.name) or job.name


def _compared_jobs(record: CiRunRecord) -> Iterator[JobRecord]:
    return (job for job in record.jobs if not is_experiment_gate(job.name))


@dataclass(frozen=True, slots=True)
class _LaneSample:
    repetitions_of: str | None
    jobs: tuple[JobRecord, ...]

    def figure(self, leaf: str) -> LaneFigure:
        return LaneFigure(leaf, self.repetitions_of)


def _lane_samples(run: _ComparedRun) -> Iterator[_LaneSample]:
    yield _LaneSample(
        None,
        tuple(
            job
            for job in run.admitted_jobs
            if repetition_figure(job.name) is None
        ),
    )
    for job in run.admitted_jobs:
        if (repetitions_of := repetition_figure(job.name)) is not None:
            yield _LaneSample(repetitions_of, (job,))


def _reported[T](reading: Reading[tuple[T, ...]]) -> tuple[T, ...]:
    return reading.value if isinstance(reading, Reported) else ()


def _a_task_failed(job: JobRecord) -> bool:
    return any(
        task.outcome is TaskOutcome.FAILED for task in _reported(job.tasks)
    )


@dataclass(frozen=True, slots=True)
class _FiguresSeen:
    task_steps: Mapping[tuple[str, str], frozenset[str]]
    lane_jobs: Mapping[str, frozenset[str]]
    leaves: Mapping[str | None, tuple[str, ...]]

    @classmethod
    def across(cls, stratum: Stratum, runs: Sequence[_ComparedRun]) -> Self:
        task_steps: dict[tuple[str, str], set[str]] = {}
        lane_jobs: dict[str, set[str]] = {}
        leaves: dict[str | None, set[str]] = {}
        for run in runs:
            for job in run.admitted_jobs:
                for task in _reported(job.tasks):
                    task_steps.setdefault(
                        (_figure_job(job), task.name), set()
                    ).add(task.step)
                for lane in _reported(job.lanes):
                    leaves.setdefault(repetition_figure(job.name), set()).add(
                        lane.leaf
                    )
            for job in _compared_jobs(run.record):
                if stratum.holds(job) and repetition_figure(job.name) is None:
                    for lane in _reported(job.lanes):
                        lane_jobs.setdefault(lane.leaf, set()).add(job.name)
        return cls(
            {key: frozenset(steps) for key, steps in task_steps.items()},
            {leaf: frozenset(jobs) for leaf, jobs in lane_jobs.items()},
            {
                repetitions_of: tuple(sorted(each))
                for repetitions_of, each in leaves.items()
            },
        )

    def task_figures(
        self, job: str, task: str, step: str
    ) -> tuple[TaskFigure, CratesFigure]:
        named_step = step if len(self.task_steps[job, task]) > 1 else None
        return (
            TaskFigure(job, task, named_step),
            CratesFigure(job, task, named_step),
        )

    def task_figures_of(self, job: str) -> Iterator[TaskFigure | CratesFigure]:
        for (named, task), steps in self.task_steps.items():
            if named == job:
                for step in sorted(steps):
                    yield from self.task_figures(job, task, step)


@dataclass(frozen=True, slots=True)
class _Gathering:
    stratum: Stratum
    left_out: list[SetLeftOut]

    def leave_out(
        self,
        record: CiRunRecord,
        reason: LeftOutReason,
        *,
        figure: Figure | None = None,
        job: str | None = None,
        not_reported: NotReported | None = None,
    ) -> None:
        self.left_out.append(
            SetLeftOut(
                run=_reference(record),
                figure=figure,
                job=job,
                reason=reason,
                not_reported=None
                if not_reported is None
                else not_reported.reason,
            )
        )

    def _not_reported(
        self,
        run: _ComparedRun,
        figure: Figure,
        job: JobRecord,
        absent: NotReported,
    ) -> None:
        self.leave_out(
            run.record,
            LeftOutReason.VALUE_NOT_REPORTED,
            figure=figure,
            job=job.name,
            not_reported=absent,
        )

    def compared_runs(
        self,
        records: Sequence[CiRunRecord],
        *,
        qualifying_only: bool,
    ) -> list[_ComparedRun]:
        compared = []
        for record in records:
            if qualifying_only and not record.qualification.qualifying:
                self.leave_out(record, LeftOutReason.RUN_DOES_NOT_QUALIFY)
                continue
            compared.append(_ComparedRun(record, tuple(self._admitted(record))))
        return compared

    def _admitted(self, record: CiRunRecord) -> Iterator[JobRecord]:
        for job in _compared_jobs(record):
            if not self.stratum.holds(job):
                continue
            if reason := self.stratum.reason_to_leave_out(job):
                self.leave_out(
                    record,
                    reason,
                    figure=JobFigure(_figure_job(job)),
                    job=job.name,
                )
            else:
                yield job

    def critical_path_seconds(self, run: _ComparedRun) -> Fraction | None:
        path = run.record.critical_path.path
        if not isinstance(path, Reported):
            self.leave_out(
                run.record,
                LeftOutReason.PATH_NOT_REPORTED,
                figure=CriticalPathFigure(),
                not_reported=path,
            )
            return None
        jobs = {job.name: job for job in run.record.jobs}
        for name in path.value.jobs:
            job = jobs.get(name)
            if job is None or not self.stratum.holds(job) or not job.ran:
                continue
            if reason := self.stratum.cpu_count_reason_to_leave_out(job):
                self.leave_out(
                    run.record,
                    reason,
                    figure=CriticalPathFigure(),
                    job=name,
                )
                return None
        return exactly(path.value.execution_seconds)

    def add_job_figures(
        self,
        figures: _ArmFigures,
        run: _ComparedRun,
        job: JobRecord,
        seen: _FiguresSeen,
    ) -> None:
        named = _figure_job(job)
        if isinstance(job.execution_seconds, Reported):
            figures.add(JobFigure(named), exactly(job.execution_seconds.value))
        else:
            self._not_reported(
                run, JobFigure(named), job, job.execution_seconds
            )
        if isinstance(job.tasks, NotReported):
            for figure in seen.task_figures_of(named):
                self._not_reported(run, figure, job, job.tasks)
            return
        for task in job.tasks.value:
            timing, crates = seen.task_figures(named, task.name, task.step)
            if isinstance(task.finished_in_seconds, Reported):
                figures.add(timing, exactly(task.finished_in_seconds.value))
            else:
                self._not_reported(run, timing, job, task.finished_in_seconds)
            figures.add(crates, exactly(task.third_party_crates))
        figures.lanes_ran.update(
            LaneFigure(lane.leaf, repetition_figure(job.name))
            for lane in _reported(job.lanes)
        )

    def lane_count(
        self,
        run: _ComparedRun,
        sample: _LaneSample,
        leaf: str,
        seen: _FiguresSeen,
    ) -> Fraction | None:
        figure = sample.figure(leaf)
        for job in run.record.jobs:
            if (
                sample.repetitions_of is None
                and job.name in seen.lane_jobs[leaf]
                and self.stratum.holds(job)
                and (reason := self.stratum.reason_to_leave_out(job))
            ):
                self.leave_out(run.record, reason, figure=figure, job=job.name)
                return None
        if not sample.jobs:
            return None
        total = 0
        for job in sample.jobs:
            if isinstance(job.lanes, NotReported):
                self._not_reported(run, figure, job, job.lanes)
                return None
            lane = next(
                (lane for lane in job.lanes.value if lane.leaf == leaf), None
            )
            if lane is None and _a_task_failed(job):
                self._not_reported(run, figure, job, _LANE_DID_NOT_FINISH)
                return None
            if lane is None:
                continue
            if isinstance(lane.count, NotReported):
                self._not_reported(run, figure, job, lane.count)
                return None
            total += lane.count.value
        return Fraction(total)


_LANE_DID_NOT_FINISH = NotReported(reason=NotReportedReason.LANE_DID_NOT_FINISH)


def _gather(
    gathering: _Gathering,
    runs: Sequence[_ComparedRun],
    seen: _FiguresSeen,
) -> _ArmFigures:
    figures = _ArmFigures()
    for run in runs:
        for job in run.admitted_jobs:
            gathering.add_job_figures(figures, run, job, seen)
        for sample in _lane_samples(run):
            for leaf in seen.leaves.get(sample.repetitions_of, ()):
                count = gathering.lane_count(run, sample, leaf, seen)
                if count is not None:
                    figures.add(sample.figure(leaf), count)
        if gathering.stratum.os is OperatingSystem.MACOS:
            seconds = gathering.critical_path_seconds(run)
            if seconds is not None:
                figures.add(CriticalPathFigure(), seconds)
    return figures


def _refuse_repeated_runs(records: Sequence[CiRunRecord]) -> None:
    references = [_reference(record) for record in records]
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
                    f"run {_reference(record)}, given as the {arm} arm, "
                    f"holds the repetition {job.name!r} of the other arm; "
                    f"give each experiment run as the arm it ran"
                )


def _refuse_mixed_critical_paths(runs: Iterable[_ComparedRun]) -> None:
    kinds = sorted({run.record.critical_path.kind for run in runs})
    if len(kinds) > 1:
        raise IncomparableCriticalPathsError(
            f"the arms hold {' and '.join(kinds)} critical paths, which run "
            f"to different jobs; compare runs of one kind"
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
        str(JobFigure(_figure_job(job)))
        for record in records
        for job in _compared_jobs(record)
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
    figures: Sequence[Figure], baseline: _ArmFigures, candidate: _ArmFigures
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
        FailingTask(run=_reference(record), job=job.name, task=task.name)
        for record in records
        for job in _compared_jobs(record)
        for task in _reported(job.tasks)
        if task.outcome is TaskOutcome.FAILED
    )


def _figure_spread(
    figure: Figure, baseline: _ArmFigures, candidate: _ArmFigures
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
    baseline: _ArmFigures,
    candidate: _ArmFigures,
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
    gathering = _Gathering(stratum, [])
    runs = gathering.compared_runs(records, qualifying_only=False)
    if stratum.os is OperatingSystem.MACOS:
        _refuse_mixed_critical_paths(runs)
    figures = _gather(gathering, runs, _FiguresSeen.across(stratum, runs))
    return SetFigures(
        stratum=stratum,
        runs=tuple(_reference(record) for record in records),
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
    arms = {_reference(record): Arm.BASELINE for record in baseline} | {
        _reference(record): Arm.CANDIDATE for record in candidate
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
    gathering = _Gathering(stratum, [])
    baseline_runs = gathering.compared_runs(
        baseline, qualifying_only=qualifying_only
    )
    candidate_runs = gathering.compared_runs(
        candidate, qualifying_only=qualifying_only
    )
    every_run = [*baseline_runs, *candidate_runs]
    if stratum.os is OperatingSystem.MACOS:
        _refuse_mixed_critical_paths(every_run)
    seen = _FiguresSeen.across(stratum, every_run)
    before = _gather(gathering, baseline_runs, seen)
    after = _gather(gathering, candidate_runs, seen)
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
        baseline_runs=tuple(_reference(record) for record in baseline),
        candidate_runs=tuple(_reference(record) for record in candidate),
        spreads=tuple(_figure_spread(f, before, after) for f in figures),
        left_out=_attached_to_arms(gathering.left_out, baseline, candidate),
        failing_candidate_tasks=failing,
        regressions=judgement.regressions,
        not_judged=judgement.not_judged,
        verdict=verdict,
    )
