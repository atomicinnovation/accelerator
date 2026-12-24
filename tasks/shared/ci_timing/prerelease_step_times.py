from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import Enum
from fractions import Fraction
from typing import Self

from tasks.shared.ci_timing.exact_arithmetic import exactly, median
from tasks.shared.ci_timing.record import (
    CiRunRecord,
    JobRecord,
    NotReported,
    NotReportedReason,
    Reported,
    StepRecord,
)
from tasks.shared.ci_timing.run_reference import RunReference
from tasks.shared.ci_timing.run_under_its_workflow import RunUnderItsWorkflow
from tasks.shared.ci_timing.step_identity import (
    PROBE_IDENTITY,
    StepIdentity,
    TaskRun,
    identity_of_definition,
    identity_of_step_record,
)
from tasks.shared.ci_timing.workflow import WorkflowJob, WorkflowStep

_STEP_DID_NOT_RUN = NotReported(reason=NotReportedReason.STEP_DID_NOT_RUN)


@dataclass(frozen=True, slots=True)
class MedianOfPrereleaseSteps:
    identity: StepIdentity
    prerelease_steps: tuple[str, ...]
    times: tuple[Fraction, ...]

    @property
    def seconds(self) -> Fraction:
        return median(self.times)


@dataclass(frozen=True, slots=True)
class SumOfTaskMedians:
    parts: tuple[MedianOfPrereleaseSteps, ...]

    @property
    def seconds(self) -> Fraction:
        return sum((part.seconds for part in self.parts), start=Fraction(0))


@dataclass(frozen=True, slots=True)
class SkippedByCondition:
    condition: str

    @property
    def seconds(self) -> Fraction:
        return Fraction(0)


@dataclass(frozen=True, slots=True)
class ExcludedProbe:
    @property
    def seconds(self) -> Fraction:
        return Fraction(0)


@dataclass(frozen=True, slots=True)
class NoRecordedTime:
    identity: StepIdentity
    prerelease_steps: tuple[str, ...]
    missing_part: StepIdentity | None

    @property
    def seconds(self) -> None:
        return None


@dataclass(frozen=True, slots=True)
class ReleaseOnly:
    identity: StepIdentity


type TimedFromPrerelease = (
    MedianOfPrereleaseSteps
    | SumOfTaskMedians
    | SkippedByCondition
    | ExcludedProbe
    | NoRecordedTime
)


class PrereleaseJobStanding(Enum):
    GREEN = "its prerelease job succeeded; its times are used"
    NOT_GREEN = "its prerelease job did not succeed; its times are not used"
    ABSENT = "no job of the record has the prerelease job's name"


@dataclass(frozen=True, slots=True)
class PooledPrereleaseStep:
    prerelease_steps: tuple[str, ...]
    condition: str | None
    times: tuple[Fraction, ...]
    skipped_under: tuple[str | None, ...]

    def skipped_by(self, condition: str | None) -> bool:
        return (
            condition is not None
            and self.condition == condition
            and not self.times
            and bool(self.skipped_under)
            and all(under == condition for under in self.skipped_under)
        )

    def source(
        self, identity: StepIdentity
    ) -> MedianOfPrereleaseSteps | NoRecordedTime:
        if self.times:
            return MedianOfPrereleaseSteps(
                identity, self.prerelease_steps, self.times
            )
        return NoRecordedTime(identity, self.prerelease_steps, None)


@dataclass(frozen=True, slots=True)
class PrereleaseStepTimes:
    by_identity: Mapping[StepIdentity, PooledPrereleaseStep]
    standings: Mapping[RunReference, PrereleaseJobStanding]

    @classmethod
    def of(
        cls, prerelease: WorkflowJob, runs: Sequence[RunUnderItsWorkflow]
    ) -> Self:
        found = [
            (run, _prerelease_job_of(run.record, prerelease)) for run in runs
        ]
        green_steps = [
            _RecordedStep(step, run.workflow.prerelease())
            for run, job in found
            if job is not None and job.green
            for step in job.steps
        ]
        return cls(
            by_identity=_pooled_by_identity(prerelease, green_steps),
            standings={
                RunReference(run.record.run_id, run.record.attempt): _standing(
                    job
                )
                for run, job in found
            },
        )

    def source_of(
        self, step: WorkflowStep
    ) -> TimedFromPrerelease | ReleaseOnly:
        identity = identity_of_definition(step)
        if identity == PROBE_IDENTITY:
            return ExcludedProbe()
        if (pooled := self.by_identity.get(identity)) is not None:
            if pooled.skipped_by(step.condition):
                return SkippedByCondition(str(step.condition))
            return pooled.source(identity)
        if (summed := self._sum_of_task_medians(identity)) is not None:
            return summed
        return ReleaseOnly(identity)

    def _sum_of_task_medians(
        self, identity: StepIdentity
    ) -> SumOfTaskMedians | NoRecordedTime | None:
        if not isinstance(identity, TaskRun) or len(identity.tasks) < 2:
            return None
        task_identities = [TaskRun((task,)) for task in identity.tasks]
        if not all(task in self.by_identity for task in task_identities):
            return None
        parts = [
            self.by_identity[task].source(task) for task in task_identities
        ]
        medians = tuple(
            part for part in parts if isinstance(part, MedianOfPrereleaseSteps)
        )
        if len(medians) == len(parts):
            return SumOfTaskMedians(medians)
        first_missing = next(
            part for part in parts if isinstance(part, NoRecordedTime)
        )
        return NoRecordedTime(
            identity,
            tuple(step for part in parts for step in part.prerelease_steps),
            first_missing.identity,
        )


def _prerelease_job_of(
    record: CiRunRecord, prerelease: WorkflowJob
) -> JobRecord | None:
    return next(
        (job for job in record.jobs if job.name in prerelease.listed_names),
        None,
    )


def _standing(job: JobRecord | None) -> PrereleaseJobStanding:
    if job is None:
        return PrereleaseJobStanding.ABSENT
    if job.green:
        return PrereleaseJobStanding.GREEN
    return PrereleaseJobStanding.NOT_GREEN


def _shared_condition(steps: Sequence[WorkflowStep]) -> str | None:
    conditions = {step.condition for step in steps}
    return conditions.pop() if len(conditions) == 1 else None


def _steps_by_identity(
    job: WorkflowJob,
) -> dict[StepIdentity, list[WorkflowStep]]:
    defined: dict[StepIdentity, list[WorkflowStep]] = {}
    for step in job.steps:
        defined.setdefault(identity_of_definition(step), []).append(step)
    return defined


@dataclass(frozen=True, slots=True)
class _RecordedStep:
    step: StepRecord
    ran_under: WorkflowJob | None

    def condition_ran_under(self, identity: StepIdentity) -> str | None:
        if self.ran_under is None:
            return None
        definitions = _steps_by_identity(self.ran_under).get(identity, [])
        return _shared_condition(definitions) if definitions else None


def _pooled_by_identity(
    prerelease: WorkflowJob, recorded: Sequence[_RecordedStep]
) -> dict[StepIdentity, PooledPrereleaseStep]:
    defined = _steps_by_identity(prerelease)
    times: dict[StepIdentity, list[Fraction]] = {}
    skipped_under: dict[StepIdentity, list[str | None]] = {}
    for each in recorded:
        identity = identity_of_step_record(each.step)
        if identity not in defined:
            continue
        execution = each.step.execution_seconds
        if isinstance(execution, Reported):
            times.setdefault(identity, []).append(exactly(execution.value))
        elif execution == _STEP_DID_NOT_RUN:
            skipped_under.setdefault(identity, []).append(
                each.condition_ran_under(identity)
            )
    return {
        identity: PooledPrereleaseStep(
            prerelease_steps=tuple(step.display_name for step in steps),
            condition=_shared_condition(steps),
            times=tuple(times.get(identity, ())),
            skipped_under=tuple(skipped_under.get(identity, ())),
        )
        for identity, steps in defined.items()
    }
