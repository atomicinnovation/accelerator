from collections.abc import Iterable, Iterator, Sequence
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
    OperatingSystem,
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
    ) -> None:
        self.left_out.append(
            LeftOut(
                arm=arm,
                run=_reference(record),
                figure=None if figure is None else str(figure),
                job=job,
                reason=reason,
            )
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


def _task_steps(
    runs: Iterable[_ComparedRun],
) -> dict[tuple[str, str], set[str]]:
    steps: dict[tuple[str, str], set[str]] = {}
    for run in runs:
        for job in run.admitted_jobs:
            for task in job.tasks:
                steps.setdefault((job.name, task.name), set()).add(task.step)
    return steps


def _lane_count(run: _ComparedRun, leaf: str) -> Fraction | None:
    total = 0
    for job in run.admitted_jobs:
        lanes = {lane.leaf: lane for lane in job.lanes}
        if (lane := lanes.get(leaf)) is not None:
            if not isinstance(lane.count, Reported):
                return None
            total += lane.count.value
        elif any(task.outcome is TaskOutcome.FAILED for task in job.tasks):
            return None
    return Fraction(total)


def _add_job_figures(
    figures: _ArmFigures,
    job: JobRecord,
    steps: dict[tuple[str, str], set[str]],
) -> None:
    if isinstance(job.execution_seconds, Reported):
        figures.add(JobFigure(job.name), _exact(job.execution_seconds.value))
    for task in job.tasks:
        step = task.step if len(steps[job.name, task.name]) > 1 else None
        if isinstance(task.finished_in_seconds, Reported):
            figures.add(
                TaskFigure(job.name, task.name, step),
                _exact(task.finished_in_seconds.value),
            )
        figures.add(
            CratesFigure(job.name, task.name, step),
            _exact(task.third_party_crates),
        )
    figures.lanes_ran.update(LaneFigure(lane.leaf) for lane in job.lanes)


def _gather(
    comparing: _Comparing,
    runs: Sequence[_ComparedRun],
    every_run: Sequence[_ComparedRun],
) -> _ArmFigures:
    figures = _ArmFigures()
    steps = _task_steps(every_run)
    leaves = sorted(
        {
            lane.leaf
            for run in every_run
            for job in run.admitted_jobs
            for lane in job.lanes
        }
    )
    for run in runs:
        for job in run.admitted_jobs:
            _add_job_figures(figures, job, steps)
        if run.admitted_jobs:
            for leaf in leaves:
                if (count := _lane_count(run, leaf)) is not None:
                    figures.add(LaneFigure(leaf), count)
        if comparing.stratum.os is OperatingSystem.MACOS:
            seconds = comparing.critical_path_seconds(run)
            if seconds is not None:
                figures.add(CriticalPathFigure(), seconds)
    return figures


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
        for task in job.tasks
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
    before = _gather(comparing, baseline_runs, every_run)
    after = _gather(comparing, candidate_runs, every_run)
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
