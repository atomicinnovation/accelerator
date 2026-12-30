from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from decimal import Decimal
from fractions import Fraction
from typing import Final

from tasks.shared.baseline_inventory.derived_runs import (
    in_attempt_order,
    runs_of,
)
from tasks.shared.ci_timing.baseline_inventory import (
    AttemptId,
    Pipeline,
    attempt_id_of,
)
from tasks.shared.ci_timing.comparison import (
    ExactSpread,
    SetFigures,
    exact_spread,
    set_figures,
)
from tasks.shared.ci_timing.exact_arithmetic import exactly
from tasks.shared.ci_timing.experiment_jobs import (
    is_experiment_gate,
    repetition_figure,
)
from tasks.shared.ci_timing.figure_gathering import (
    SetLeftOut,
    mac_vm_jobs_left_out,
)
from tasks.shared.ci_timing.figures import (
    CratesFigure,
    Figure,
    JobFigure,
    TaskFigure,
)
from tasks.shared.ci_timing.left_out import LeftOutReason
from tasks.shared.ci_timing.record import (
    CiRunRecord,
    CriticalPath,
    JobRecord,
    MainCriticalPath,
    NotReported,
    NotReportedReason,
    OperatingSystem,
    PullRequestCriticalPath,
    Reading,
    Reported,
    RunCriticalPath,
    WorkflowCriticalPath,
)
from tasks.shared.ci_timing.stratum import Stratum

_THREE_CPUS: Final = 3
_MACOS_ON_3_CPUS: Final = Stratum(os=OperatingSystem.MACOS, cpus=_THREE_CPUS)
INVENTORY_STRATA: Final = (
    Stratum(os=OperatingSystem.UBUNTU, cpus=None),
    _MACOS_ON_3_CPUS,
    Stratum(os=OperatingSystem.MACOS_INTEL, cpus=None),
)
_FIGURE_DECIMAL_PLACES: Final = 3


@dataclass(frozen=True, slots=True)
class JobQueueSpread:
    job: str
    spread: ExactSpread


@dataclass(frozen=True, slots=True)
class StratumFigures:
    stratum: Stratum
    figures: SetFigures
    queue: tuple[JobQueueSpread, ...]
    queue_left_out: tuple[SetLeftOut, ...]


@dataclass(frozen=True, slots=True)
class RunPath:
    run: AttemptId
    path: Reading[CriticalPath]


@dataclass(frozen=True, slots=True)
class NotReportedWall:
    run: AttemptId
    reason: NotReportedReason


@dataclass(frozen=True, slots=True)
class CriticalPathSection:
    paths: tuple[RunPath, ...]
    execution: ExactSpread | None
    runner_queue: ExactSpread | None
    lock_wait: ExactSpread | None
    wall: ExactSpread | None
    walls_not_reported: tuple[NotReportedWall, ...]


@dataclass(frozen=True, slots=True)
class PipelineFigures:
    pipeline: Pipeline
    strata: tuple[StratumFigures, ...]
    mac_vm_jobs: tuple[SetLeftOut, ...]
    critical_path: CriticalPathSection


@dataclass(frozen=True, slots=True)
class OffThreeCpuRun:
    run: AttemptId
    jobs: tuple[JobRecord, ...]
    critical_path: RunCriticalPath


def _spread_or_none(values: Sequence[Fraction]) -> ExactSpread | None:
    return exact_spread(values) if values else None


def _is_stratum_figure(figure: Figure | None) -> bool:
    return isinstance(figure, JobFigure | TaskFigure | CratesFigure)


def _stratum_section(figures: SetFigures) -> SetFigures:
    return replace(
        figures,
        spreads=tuple(
            (figure, spread)
            for figure, spread in figures.spreads
            if _is_stratum_figure(figure)
        ),
        left_out=tuple(
            entry
            for entry in figures.left_out
            if _is_stratum_figure(entry.figure)
        ),
    )


def _queued_jobs(
    stratum: Stratum, run: CiRunRecord
) -> Iterator[JobRecord | SetLeftOut]:
    for job in run.jobs:
        if is_experiment_gate(job.name) or not stratum.holds(job):
            continue
        reason = stratum.reason_to_leave_out(job)
        not_reported = None
        if reason is None and isinstance(job.queue_seconds, NotReported):
            reason = LeftOutReason.VALUE_NOT_REPORTED
            not_reported = job.queue_seconds.reason
        if reason is None:
            yield job
        else:
            yield SetLeftOut(
                run=attempt_id_of(run),
                figure=None,
                job=job.name,
                reason=reason,
                not_reported=not_reported,
            )


def _stratum_figures(
    stratum: Stratum, runs: Sequence[CiRunRecord]
) -> StratumFigures:
    queues: dict[str, list[Fraction]] = {}
    left_out: list[SetLeftOut] = []
    for run in runs:
        for queued in _queued_jobs(stratum, run):
            if isinstance(queued, SetLeftOut):
                left_out.append(queued)
            elif isinstance(queued.queue_seconds, Reported):
                queues.setdefault(
                    repetition_figure(queued.name) or queued.name, []
                ).append(exactly(queued.queue_seconds.value))
    return StratumFigures(
        stratum=stratum,
        figures=_stratum_section(set_figures(runs, stratum)),
        queue=tuple(
            JobQueueSpread(job, exact_spread(values))
            for job, values in sorted(queues.items())
        ),
        queue_left_out=tuple(left_out),
    )


def _wall(critical_path: RunCriticalPath) -> Reading[float] | None:
    match critical_path:
        case PullRequestCriticalPath():
            return critical_path.wall_to_ci_passed_seconds
        case MainCriticalPath():
            return critical_path.wall_to_prerelease_seconds
        case WorkflowCriticalPath():
            return None


def _crosses_a_macos_job_off_3_cpus(run: CiRunRecord) -> bool:
    if not isinstance(run.critical_path.path, Reported):
        return False
    on_the_path = set(run.critical_path.path.value.jobs)
    return any(
        job.name in on_the_path
        and _MACOS_ON_3_CPUS.holds(job)
        and isinstance(job.cpu_count, Reported)
        and job.cpu_count.value != _THREE_CPUS
        for job in run.jobs
    )


def _critical_path_section(
    pipeline_runs: Sequence[CiRunRecord],
) -> CriticalPathSection:
    runs = [
        run for run in pipeline_runs if not _crosses_a_macos_job_off_3_cpus(run)
    ]
    paths = [
        run.critical_path.path.value
        for run in runs
        if isinstance(run.critical_path.path, Reported)
    ]
    walls = [
        (run, wall)
        for run in runs
        if (wall := _wall(run.critical_path)) is not None
    ]
    return CriticalPathSection(
        paths=tuple(
            RunPath(attempt_id_of(run), run.critical_path.path) for run in runs
        ),
        execution=_spread_or_none(
            [exactly(path.execution_seconds) for path in paths]
        ),
        runner_queue=_spread_or_none(
            [exactly(path.runner_queue_seconds) for path in paths]
        ),
        lock_wait=_spread_or_none(
            [exactly(path.lock_wait_seconds) for path in paths]
        ),
        wall=_spread_or_none(
            [
                exactly(wall.value)
                for _, wall in walls
                if isinstance(wall, Reported)
            ]
        ),
        walls_not_reported=tuple(
            NotReportedWall(attempt_id_of(run), wall.reason)
            for run, wall in walls
            if isinstance(wall, NotReported)
        ),
    )


def pipeline_figures(
    pipeline: Pipeline, runs: Sequence[CiRunRecord]
) -> PipelineFigures:
    its_runs = runs_of(pipeline, runs)
    return PipelineFigures(
        pipeline=pipeline,
        strata=tuple(
            _stratum_figures(stratum, its_runs) for stratum in INVENTORY_STRATA
        ),
        mac_vm_jobs=tuple(
            left_out
            for run in its_runs
            for left_out in mac_vm_jobs_left_out(run)
        ),
        critical_path=_critical_path_section(its_runs),
    )


def _macos_jobs(run: CiRunRecord) -> tuple[JobRecord, ...]:
    return tuple(job for job in run.jobs if _MACOS_ON_3_CPUS.holds(job))


def _cpu_counts_off_three(jobs: Sequence[JobRecord]) -> set[int]:
    reported = {
        job.cpu_count.value
        for job in jobs
        if isinstance(job.cpu_count, Reported)
    }
    return reported - {_THREE_CPUS}


def off_three_cpu_sections(
    runs: Sequence[CiRunRecord],
) -> Mapping[int, tuple[OffThreeCpuRun, ...]]:
    sections: dict[int, list[OffThreeCpuRun]] = {}
    for run in in_attempt_order(runs):
        jobs = _macos_jobs(run)
        entry = OffThreeCpuRun(
            run=attempt_id_of(run),
            jobs=jobs,
            critical_path=run.critical_path,
        )
        for cpus in _cpu_counts_off_three(jobs):
            sections.setdefault(cpus, []).append(entry)
    return {cpus: tuple(sections[cpus]) for cpus in sorted(sections)}


def figure_text(value: Fraction) -> str:
    rounded = round(value, _FIGURE_DECIMAL_PLACES)
    if rounded.denominator == 1:
        return str(rounded.numerator)
    in_last_place = int(rounded * 10**_FIGURE_DECIMAL_PLACES)
    decimal = Decimal(in_last_place).scaleb(-_FIGURE_DECIMAL_PLACES)
    return f"{decimal:f}".rstrip("0")
