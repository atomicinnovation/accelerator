"""Experiment repetitions built for a runner speed calibration to read."""

from collections.abc import Iterable, Mapping, Sequence

from tasks.shared.ci_log_contract import RUNNER_SPEED_COMMAND, ProbePart
from tasks.shared.ci_timing.record import (
    JobConclusion,
    JobRecord,
    NotReported,
    NotReportedReason,
    OperatingSystem,
    ProbePartFigure,
    Reading,
    Reported,
    RunnerSpeed,
    RustCache,
    RustCacheRestore,
    StepRecord,
)
from tasks.shared.ci_timing.speed_calibration import SPEED_GROUPING_TASK
from tests.unit.tasks.shared.ci_timing.doubles import (
    NO_CACHE_STEP,
    job_record,
    run_record,
    task_record,
)

SLUG = "speed-calibration-ubuntu-1"
UBUNTU_LABEL = "ubuntu-latest"
PROBE_STEP = "Probe the runner's speed"
STAND_IN_TASK = "build:stand-in"


def rust_cache(*, warm: bool) -> RustCache:
    key = "v0-rust-test-integration"
    return RustCache(
        restores=(
            RustCacheRestore(key=key, restored_from=key, full_match=warm),
        ),
        saved=False,
    )


def part_figure(
    part: ProbePart, figure: float, spread: float = 0.0
) -> ProbePartFigure:
    return ProbePartFigure(
        part=part,
        figure_seconds=figure,
        lowest_seconds=round(figure - spread / 2, 4),
        highest_seconds=round(figure + spread / 2, 4),
    )


def speed_of(*parts: ProbePartFigure) -> Reported[RunnerSpeed]:
    return Reported(value=RunnerSpeed(parts=parts))


def repetition_job(
    number: int,
    arm: str = "baseline",
    *,
    release_guard: float | None = 900.0,
    stand_in: float | None = None,
    all_core: float = 1.0,
    spread: float = 0.0,
    speed: Reading[RunnerSpeed] | None = None,
    warm: bool | None = True,
    labels: Sequence[str] = (UBUNTU_LABEL,),
    os: OperatingSystem = OperatingSystem.UBUNTU,
    cpus: int | None = 4,
    conclusion: JobConclusion = JobConclusion.SUCCESS,
    probe_step_seconds: float = 2.5,
    slug: str = SLUG,
) -> JobRecord:
    """A repetition job of `slug`, warm unless `warm` says otherwise.

    `warm=None` gives a job whose log shows no rust-cache step.
    """
    job = job_record(
        f"{slug} / {arm} / {labels[0] if labels else 'none'} / rep {number}",
        os=os,
        cpus=cpus,
        conclusion=conclusion,
        tasks=[
            task_record(name, seconds=seconds)
            for name, seconds in (
                (SPEED_GROUPING_TASK, release_guard),
                (STAND_IN_TASK, stand_in),
            )
            if seconds is not None
        ],
        steps=(
            StepRecord(
                name=PROBE_STEP,
                command=Reported(value=RUNNER_SPEED_COMMAND),
                execution_seconds=Reported(value=probe_step_seconds),
            ),
        ),
        rust_cache=NO_CACHE_STEP
        if warm is None
        else Reported(value=rust_cache(warm=warm)),
        speed=speed
        or speed_of(part_figure(ProbePart.ALL_CORE, all_core, spread)),
    )
    return job.model_copy(update={"runner_labels": tuple(labels)})


def unprobed_job(number: int, arm: str = "baseline", **keywords) -> JobRecord:
    return repetition_job(
        number,
        arm,
        speed=NotReported(reason=NotReportedReason.NO_RUNNER_SPEED_LINE),
        **keywords,
    )


def runs_holding(jobs: Iterable[JobRecord], first_run: int = 1000) -> list:
    """One run per job, numbered from `first_run`."""
    return [
        run_record(first_run + offset, job) for offset, job in enumerate(jobs)
    ]


def draw(
    groups: Mapping[float, Sequence[float]],
    *,
    spread: float = 0.1,
    first_number: int = 1,
) -> list[JobRecord]:
    """Warm repetitions, alternating arms, one per all-core figure.

    `groups` maps each release-guard figure to the all-core figures of the
    repetitions that ran it.
    """
    jobs = []
    number = first_number
    for release_guard, figures in groups.items():
        for figure in figures:
            jobs.append(
                repetition_job(
                    number,
                    "baseline" if len(jobs) % 2 == 0 else "candidate",
                    release_guard=release_guard,
                    all_core=figure,
                    spread=spread,
                )
            )
            if len(jobs) % 2 == 0:
                number += 1
    return jobs


def oppositely_ordered_draw(
    *, fast_all_core: float = 1.0, slow_all_core: float = 1.5
) -> list[JobRecord]:
    """Ten repetitions fast by the stand-in, then ten slow by it.

    Release-guard's figures order the same repetitions the other way.
    """
    return [
        repetition_job(
            number,
            release_guard=1000.0,
            stand_in=100.0,
            all_core=fast_all_core,
            spread=0.1,
        )
        for number in range(1, 11)
    ] + [
        repetition_job(
            number,
            release_guard=800.0,
            stand_in=200.0,
            all_core=slow_all_core,
            spread=0.1,
        )
        for number in range(11, 21)
    ]
