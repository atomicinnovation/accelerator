from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum, unique
from fractions import Fraction
from typing import Literal, Self

from tasks.shared.build_measurement.record_model import RecordModel
from tasks.shared.build_measurement.timeline import TaskOutcome
from tasks.shared.ci_timing.errors import (
    AmbiguousFigureError,
    CriticalPathStratumError,
    IncomparableCriticalPathsError,
    InvalidStratumError,
    RepeatedRunError,
    UnknownFigureError,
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
    ordered = sorted(values)
    middle = len(ordered) // 2
    median = (
        ordered[middle]
        if len(ordered) % 2
        else (ordered[middle - 1] + ordered[middle]) / 2
    )
    return ExactSpread(median, ordered[0], ordered[-1], len(ordered))


def _exact(value: float) -> Fraction:
    return Fraction(str(value))


def _reference(record: CiRunRecord) -> str:
    return f"{record.run_id}/{record.attempt}"


@dataclass(frozen=True, slots=True)
class _ComparedRun:
    arm: Arm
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
    leaves: tuple[str, ...]

    @classmethod
    def across(cls, stratum: Stratum, runs: Sequence[_ComparedRun]) -> Self:
        task_steps: dict[tuple[str, str], set[str]] = {}
        lane_jobs: dict[str, set[str]] = {}
        for run in runs:
            for job in run.admitted_jobs:
                for task in _reported(job.tasks):
                    task_steps.setdefault((job.name, task.name), set()).add(
                        task.step
                    )
            for job in run.record.jobs:
                if stratum.holds(job):
                    for lane in _reported(job.lanes):
                        lane_jobs.setdefault(lane.leaf, set()).add(job.name)
        return cls(
            {key: frozenset(steps) for key, steps in task_steps.items()},
            {leaf: frozenset(jobs) for leaf, jobs in lane_jobs.items()},
            tuple(
                sorted(
                    {
                        lane.leaf
                        for run in runs
                        for job in run.admitted_jobs
                        for lane in _reported(job.lanes)
                    }
                )
            ),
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
class _Comparing:
    stratum: Stratum
    left_out: list[LeftOut]

    def leave_out(
        self,
        arm: Arm,
        record: CiRunRecord,
        reason: LeftOutReason,
        *,
        figure: Figure | None = None,
        job: str | None = None,
        not_reported: NotReported | None = None,
    ) -> None:
        self.left_out.append(
            LeftOut(
                arm=arm,
                run=_reference(record),
                figure=None if figure is None else str(figure),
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
            run.arm,
            run.record,
            LeftOutReason.VALUE_NOT_REPORTED,
            figure=figure,
            job=job.name,
            not_reported=absent,
        )

    def compared_runs(
        self,
        arm: Arm,
        records: Sequence[CiRunRecord],
        *,
        qualifying_only: bool,
    ) -> list[_ComparedRun]:
        compared = []
        for record in records:
            if qualifying_only and not record.qualification.qualifying:
                self.leave_out(arm, record, LeftOutReason.RUN_DOES_NOT_QUALIFY)
                continue
            compared.append(
                _ComparedRun(arm, record, tuple(self._admitted(arm, record)))
            )
        return compared

    def _admitted(self, arm: Arm, record: CiRunRecord) -> Iterator[JobRecord]:
        for job in record.jobs:
            if not self.stratum.holds(job):
                continue
            if reason := self.stratum.reason_to_leave_out(job):
                self.leave_out(
                    arm,
                    record,
                    reason,
                    figure=JobFigure(job.name),
                    job=job.name,
                )
            else:
                yield job

    def critical_path_seconds(self, run: _ComparedRun) -> Fraction | None:
        path = run.record.critical_path.path
        if not isinstance(path, Reported):
            self.leave_out(
                run.arm,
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
                    run.arm,
                    run.record,
                    reason,
                    figure=CriticalPathFigure(),
                    job=name,
                )
                return None
        return _exact(path.value.execution_seconds)

    def add_job_figures(
        self,
        figures: _ArmFigures,
        run: _ComparedRun,
        job: JobRecord,
        seen: _FiguresSeen,
    ) -> None:
        if isinstance(job.execution_seconds, Reported):
            figures.add(
                JobFigure(job.name), _exact(job.execution_seconds.value)
            )
        else:
            self._not_reported(
                run, JobFigure(job.name), job, job.execution_seconds
            )
        if isinstance(job.tasks, NotReported):
            for figure in seen.task_figures_of(job.name):
                self._not_reported(run, figure, job, job.tasks)
            return
        for task in job.tasks.value:
            timing, crates = seen.task_figures(job.name, task.name, task.step)
            if isinstance(task.finished_in_seconds, Reported):
                figures.add(timing, _exact(task.finished_in_seconds.value))
            else:
                self._not_reported(run, timing, job, task.finished_in_seconds)
            figures.add(crates, _exact(task.third_party_crates))
        figures.lanes_ran.update(
            LaneFigure(lane.leaf) for lane in _reported(job.lanes)
        )

    def lane_count(
        self, run: _ComparedRun, leaf: str, seen: _FiguresSeen
    ) -> Fraction | None:
        figure = LaneFigure(leaf)
        for job in run.record.jobs:
            if (
                job.name in seen.lane_jobs[leaf]
                and self.stratum.holds(job)
                and (reason := self.stratum.reason_to_leave_out(job))
            ):
                self.leave_out(
                    run.arm, run.record, reason, figure=figure, job=job.name
                )
                return None
        if not run.admitted_jobs:
            return None
        total = 0
        for job in run.admitted_jobs:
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
    comparing: _Comparing,
    runs: Sequence[_ComparedRun],
    seen: _FiguresSeen,
) -> _ArmFigures:
    figures = _ArmFigures()
    for run in runs:
        for job in run.admitted_jobs:
            comparing.add_job_figures(figures, run, job, seen)
        for leaf in seen.leaves:
            if (count := comparing.lane_count(run, leaf, seen)) is not None:
                figures.add(LaneFigure(leaf), count)
        if comparing.stratum.os is OperatingSystem.MACOS:
            seconds = comparing.critical_path_seconds(run)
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
        str(JobFigure(job.name))
        for record in records
        for job in record.jobs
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
        for job in record.jobs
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
    comparing = _Comparing(stratum, [])
    baseline_runs = comparing.compared_runs(
        Arm.BASELINE, baseline, qualifying_only=qualifying_only
    )
    candidate_runs = comparing.compared_runs(
        Arm.CANDIDATE, candidate, qualifying_only=qualifying_only
    )
    every_run = [*baseline_runs, *candidate_runs]
    if stratum.os is OperatingSystem.MACOS:
        _refuse_mixed_critical_paths(every_run)
    seen = _FiguresSeen.across(stratum, every_run)
    before = _gather(comparing, baseline_runs, seen)
    after = _gather(comparing, candidate_runs, seen)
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
        left_out=tuple(comparing.left_out),
        failing_candidate_tasks=failing,
        regressions=judgement.regressions,
        not_judged=judgement.not_judged,
        verdict=verdict,
    )
