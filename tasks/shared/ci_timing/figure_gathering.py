from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Self

from tasks.shared.build_measurement.timeline import TaskOutcome
from tasks.shared.ci_timing.errors import IncomparableCriticalPathsError
from tasks.shared.ci_timing.exact_arithmetic import exactly
from tasks.shared.ci_timing.experiment_jobs import (
    is_experiment_gate,
    repetition_figure,
)
from tasks.shared.ci_timing.figures import (
    CratesFigure,
    CriticalPathFigure,
    Figure,
    JobFigure,
    LaneFigure,
    TaskFigure,
)
from tasks.shared.ci_timing.left_out import LeftOutReason
from tasks.shared.ci_timing.record import (
    CiRunRecord,
    CriticalPath,
    JobConclusion,
    JobRecord,
    NotReported,
    NotReportedReason,
    OperatingSystem,
    Reading,
    Reported,
)
from tasks.shared.ci_timing.set_aside import NO_JOB_SET_ASIDE, SetAsideJobs
from tasks.shared.ci_timing.stratum import Stratum


@dataclass(frozen=True, slots=True)
class SetLeftOut:
    run: str
    figure: Figure | None
    job: str | None
    reason: LeftOutReason
    not_reported: NotReportedReason | None = None
    job_id: int | None = None
    conclusion: JobConclusion | None = None


def run_reference(record: CiRunRecord) -> str:
    return record.reference


def mac_vm_jobs_left_out(record: CiRunRecord) -> Iterator[SetLeftOut]:
    for job in record.jobs:
        if job.ran_in_a_mac_vm:
            yield SetLeftOut(
                run=run_reference(record),
                figure=None,
                job=job.name,
                reason=LeftOutReason.RUNS_IN_A_MAC_VM,
                conclusion=job.conclusion.value
                if isinstance(job.conclusion, Reported)
                else None,
            )


@dataclass(frozen=True, slots=True)
class ComparedRun:
    record: CiRunRecord
    admitted_jobs: tuple[JobRecord, ...]

    @property
    def reference(self) -> str:
        return run_reference(self.record)


@dataclass
class ArmFigures:
    values: dict[Figure, list[Fraction]] = field(default_factory=dict)
    lanes_ran: set[LaneFigure] = field(default_factory=set)

    def add(self, figure: Figure, value: Fraction) -> None:
        self.values.setdefault(figure, []).append(value)

    def of(self, figure: Figure) -> list[Fraction]:
        return self.values.get(figure, [])


def figure_job(job: JobRecord) -> str:
    return repetition_figure(job.name) or job.name


def compared_jobs(record: CiRunRecord) -> Iterator[JobRecord]:
    return (
        job
        for job in record.jobs
        if not is_experiment_gate(job.name) and not job.asks_for_a_mac_vm
    )


@dataclass(frozen=True, slots=True)
class _LaneSample:
    repetitions_of: str | None
    jobs: tuple[JobRecord, ...]

    def figure(self, leaf: str) -> LaneFigure:
        return LaneFigure(leaf, self.repetitions_of)


def _lane_samples(run: ComparedRun) -> Iterator[_LaneSample]:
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


def jobs_on_the_path(
    record: CiRunRecord, path: CriticalPath
) -> Iterator[JobRecord]:
    jobs = {job.name: job for job in record.jobs}
    for name in path.jobs:
        job = jobs.get(name)
        if job is not None and job.ran:
            yield job


def reported_items[T](reading: Reading[tuple[T, ...]]) -> tuple[T, ...]:
    return reading.value if isinstance(reading, Reported) else ()


def _a_task_failed(job: JobRecord) -> bool:
    return any(
        task.outcome is TaskOutcome.FAILED for task in reported_items(job.tasks)
    )


@dataclass(frozen=True, slots=True)
class FiguresSeen:
    task_steps: Mapping[tuple[str, str], frozenset[str]]
    lane_jobs: Mapping[str, frozenset[str]]
    leaves: Mapping[str | None, tuple[str, ...]]

    @classmethod
    def across(cls, stratum: Stratum, runs: Sequence[ComparedRun]) -> Self:
        task_steps: dict[tuple[str, str], set[str]] = {}
        lane_jobs: dict[str, set[str]] = {}
        leaves: dict[str | None, set[str]] = {}
        for run in runs:
            for job in run.admitted_jobs:
                for task in reported_items(job.tasks):
                    task_steps.setdefault(
                        (figure_job(job), task.name), set()
                    ).add(task.step)
                for lane in reported_items(job.lanes):
                    leaves.setdefault(repetition_figure(job.name), set()).add(
                        lane.leaf
                    )
            for job in compared_jobs(run.record):
                if stratum.holds(job) and repetition_figure(job.name) is None:
                    for lane in reported_items(job.lanes):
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

    def every_task_figure(self) -> Iterator[TaskFigure | CratesFigure]:
        for job in sorted({named for named, _ in self.task_steps}):
            yield from self.task_figures_of(job)

    def task_figures_of(self, job: str) -> Iterator[TaskFigure | CratesFigure]:
        for (named, task), steps in self.task_steps.items():
            if named == job:
                for step in sorted(steps):
                    yield from self.task_figures(job, task, step)


@dataclass(frozen=True, slots=True)
class Gathering:
    stratum: Stratum
    left_out: list[SetLeftOut]
    set_aside: SetAsideJobs = NO_JOB_SET_ASIDE

    def leave_out(
        self,
        record: CiRunRecord,
        reason: LeftOutReason,
        *,
        figure: Figure | None = None,
        job: str | None = None,
        not_reported: NotReported | None = None,
        job_id: int | None = None,
    ) -> None:
        self.left_out.append(
            SetLeftOut(
                run=run_reference(record),
                figure=figure,
                job=job,
                reason=reason,
                not_reported=None
                if not_reported is None
                else not_reported.reason,
                job_id=job_id,
            )
        )

    def _leave_out_set_aside(
        self, record: CiRunRecord, job: JobRecord, figure: Figure
    ) -> None:
        self.leave_out(
            record,
            LeftOutReason.SET_ASIDE_FOR_A_RE_RUN,
            figure=figure,
            job=job.name,
            job_id=job.job_id,
        )

    def _set_aside_jobs_of(self, record: CiRunRecord) -> Iterator[JobRecord]:
        return (
            job
            for job in compared_jobs(record)
            if self.stratum.holds(job) and self.set_aside.holds(job)
        )

    def _notreported_items(
        self,
        run: ComparedRun,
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
    ) -> list[ComparedRun]:
        compared = []
        for record in records:
            self.left_out.extend(mac_vm_jobs_left_out(record))
            if qualifying_only and not record.qualification.qualifying:
                self.leave_out(record, LeftOutReason.RUN_DOES_NOT_QUALIFY)
                for job in self._set_aside_jobs_of(record):
                    self._leave_out_set_aside(
                        record, job, JobFigure(figure_job(job))
                    )
                continue
            compared.append(ComparedRun(record, tuple(self._admitted(record))))
        return compared

    def _admitted(self, record: CiRunRecord) -> Iterator[JobRecord]:
        for job in compared_jobs(record):
            if not self.stratum.holds(job):
                continue
            if self.set_aside.holds(job):
                self._leave_out_set_aside(
                    record, job, JobFigure(figure_job(job))
                )
            elif reason := self.stratum.reason_to_leave_out(job):
                self.leave_out(
                    record,
                    reason,
                    figure=JobFigure(figure_job(job)),
                    job=job.name,
                )
            else:
                yield job

    def admitted_critical_path(self, run: ComparedRun) -> CriticalPath | None:
        path = run.record.critical_path.path
        if not isinstance(path, Reported):
            self.leave_out(
                run.record,
                LeftOutReason.PATH_NOT_REPORTED,
                figure=CriticalPathFigure(),
                not_reported=path,
            )
            return None
        on_the_path = tuple(jobs_on_the_path(run.record, path.value))
        for job in on_the_path:
            if self.set_aside.holds(job):
                self._leave_out_set_aside(run.record, job, CriticalPathFigure())
                return None
        for job in on_the_path:
            if not self.stratum.holds(job):
                continue
            if reason := self.stratum.cpu_count_reason_to_leave_out(job):
                self.leave_out(
                    run.record,
                    reason,
                    figure=CriticalPathFigure(),
                    job=job.name,
                )
                return None
        return path.value

    def critical_path_seconds(self, run: ComparedRun) -> Fraction | None:
        path = self.admitted_critical_path(run)
        return None if path is None else exactly(path.execution_seconds)

    def add_job_figures(
        self,
        figures: ArmFigures,
        run: ComparedRun,
        job: JobRecord,
        seen: FiguresSeen,
    ) -> None:
        named = figure_job(job)
        if isinstance(job.execution_seconds, Reported):
            figures.add(JobFigure(named), exactly(job.execution_seconds.value))
        else:
            self._notreported_items(
                run, JobFigure(named), job, job.execution_seconds
            )
        if isinstance(job.tasks, NotReported):
            for figure in seen.task_figures_of(named):
                self._notreported_items(run, figure, job, job.tasks)
            return
        for task in job.tasks.value:
            timing, crates = seen.task_figures(named, task.name, task.step)
            if isinstance(task.finished_in_seconds, Reported):
                figures.add(timing, exactly(task.finished_in_seconds.value))
            else:
                self._notreported_items(
                    run, timing, job, task.finished_in_seconds
                )
            figures.add(crates, exactly(task.third_party_crates))

    def lane_count(
        self,
        run: ComparedRun,
        sample: _LaneSample,
        leaf: str,
        seen: FiguresSeen,
    ) -> Fraction | None:
        figure = sample.figure(leaf)
        for job in run.record.jobs:
            if (
                sample.repetitions_of is None
                and job.name in seen.lane_jobs[leaf]
                and self.stratum.holds(job)
                and not self.set_aside.holds(job)
                and (reason := self.stratum.reason_to_leave_out(job))
            ):
                self.leave_out(run.record, reason, figure=figure, job=job.name)
                return None
        if not sample.jobs:
            return None
        total = 0
        for job in sample.jobs:
            if isinstance(job.lanes, NotReported):
                self._notreported_items(run, figure, job, job.lanes)
                return None
            lane = next(
                (lane for lane in job.lanes.value if lane.leaf == leaf), None
            )
            if lane is None and _a_task_failed(job):
                self._notreported_items(run, figure, job, _LANE_DID_NOT_FINISH)
                return None
            if lane is None:
                continue
            if isinstance(lane.count, NotReported):
                self._notreported_items(run, figure, job, lane.count)
                return None
            total += lane.count.value
        return Fraction(total)


_LANE_DID_NOT_FINISH = NotReported(reason=NotReportedReason.LANE_DID_NOT_FINISH)


def gather_job_and_task_figures(
    gathering: Gathering,
    run: ComparedRun,
    seen: FiguresSeen,
    into: ArmFigures,
) -> None:
    for job in run.admitted_jobs:
        gathering.add_job_figures(into, run, job, seen)


def gather_lane_counts(
    gathering: Gathering,
    run: ComparedRun,
    seen: FiguresSeen,
    into: ArmFigures,
) -> None:
    into.lanes_ran.update(
        LaneFigure(lane.leaf, repetition_figure(job.name))
        for job in run.admitted_jobs
        for lane in reported_items(job.lanes)
    )
    for sample in _lane_samples(run):
        for leaf in seen.leaves.get(sample.repetitions_of, ()):
            count = gathering.lane_count(run, sample, leaf, seen)
            if count is not None:
                into.add(sample.figure(leaf), count)


def gather_critical_path(
    gathering: Gathering, run: ComparedRun, into: ArmFigures
) -> None:
    if gathering.stratum.os is not OperatingSystem.MACOS:
        return
    seconds = gathering.critical_path_seconds(run)
    if seconds is not None:
        into.add(CriticalPathFigure(), seconds)


def gather_figures(
    gathering: Gathering,
    runs: Sequence[ComparedRun],
    seen: FiguresSeen,
) -> ArmFigures:
    figures = ArmFigures()
    for run in runs:
        gather_job_and_task_figures(gathering, run, seen, figures)
        gather_lane_counts(gathering, run, seen, figures)
        gather_critical_path(gathering, run, figures)
    return figures


def refuse_mixed_critical_paths(runs: Iterable[ComparedRun]) -> None:
    kinds = sorted({run.record.critical_path.kind for run in runs})
    if len(kinds) > 1:
        raise IncomparableCriticalPathsError(
            f"the arms hold {' and '.join(kinds)} critical paths, which run "
            f"to different jobs; compare runs of one kind"
        )
