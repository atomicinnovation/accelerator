import dataclasses
from collections.abc import Mapping
from typing import Any, Self

from .gate_job import GATE_JOB_ID
from .refusals import ChangeRequiredError, RunPlanUnreadableError
from .workflow import Workflow

MACOS_PREFIX = "macos"
OS_AXIS = "os"
REPETITION_AXIS = "rep"


class InvalidRepetitionRangeError(ChangeRequiredError):
    def __init__(self, first: int, last: int) -> None:
        super().__init__(
            f"the repetitions {first} to {last} do not form a range "
            "starting at 1 or later"
        )


def is_macos(os: str) -> bool:
    return os.startswith(MACOS_PREFIX)


@dataclasses.dataclass(frozen=True)
class RepetitionRange:
    first: int
    last: int

    def __post_init__(self) -> None:
        if self.first < 1 or self.last < self.first:
            raise InvalidRepetitionRangeError(self.first, self.last)

    @property
    def repetitions(self) -> tuple[int, ...]:
        return tuple(range(self.first, self.last + 1))


@dataclasses.dataclass(frozen=True)
class ExperimentRunPlan:
    job_id: str
    os_counts: Mapping[str, int]
    max_parallel: int
    timeout_minutes: int
    repetitions: RepetitionRange

    @classmethod
    def of(cls, workflow: Workflow) -> Self:
        job_id, job = _job_under_test(workflow)
        strategy = _mapping(job, "strategy")
        matrix = _mapping(strategy, "matrix")
        repetitions = _repetition_range(matrix.get(REPETITION_AXIS))
        oses = matrix.get(OS_AXIS)
        if not isinstance(oses, list) or not oses:
            raise RunPlanUnreadableError(f"{job_id} has no os axis")
        return cls(
            job_id=job_id,
            os_counts={str(os): len(repetitions.repetitions) for os in oses},
            max_parallel=_whole_number(strategy, "max-parallel"),
            timeout_minutes=_whole_number(job, "timeout-minutes"),
            repetitions=repetitions,
        )


def _job_under_test(workflow: Workflow) -> tuple[str, Mapping[str, Any]]:
    jobs = [
        (job_id, job.definition)
        for job_id, job in workflow.jobs.items()
        if job_id != GATE_JOB_ID
    ]
    if len(jobs) != 1:
        raise RunPlanUnreadableError(
            f"it holds {len(jobs)} jobs under test, not one"
        )
    return jobs[0]


def _mapping(container: Mapping[str, Any], key: str) -> Mapping[str, Any]:
    value = container.get(key)
    if not isinstance(value, Mapping):
        raise RunPlanUnreadableError(f"it has no {key}")
    return value


def _whole_number(container: Mapping[str, Any], key: str) -> int:
    value = container.get(key)
    if not isinstance(value, int) or isinstance(value, bool):
        raise RunPlanUnreadableError(f"its {key} is not a whole number")
    return value


def _repetition_range(repetitions: object) -> RepetitionRange:
    if (
        not isinstance(repetitions, list)
        or not repetitions
        or not all(
            isinstance(repetition, int) and not isinstance(repetition, bool)
            for repetition in repetitions
        )
    ):
        raise RunPlanUnreadableError("its repetitions are not whole numbers")
    first, last = repetitions[0], repetitions[-1]
    if repetitions != list(range(first, last + 1)) or first < 1:
        raise RunPlanUnreadableError(
            f"its repetitions {repetitions} are not a range from 1 or later"
        )
    return RepetitionRange(first, last)
