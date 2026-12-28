import dataclasses
from collections.abc import Mapping
from typing import Protocol

from tasks.shared.ci_timing.record import JobRecord

from .branches import ExperimentBranch
from .refusals import ChangeRequiredError, TransientRefusalError
from .run_plan import ExperimentRunPlan


@dataclasses.dataclass(frozen=True)
class RepetitionOnOs:
    os: str
    repetition: int


@dataclasses.dataclass(frozen=True)
class RecordedJob:
    job: JobRecord
    run_attempt: int


class RepetitionRecords(Protocol):
    def repetition_jobs(
        self, branch: ExperimentBranch, plan: ExperimentRunPlan, run_id: int
    ) -> Mapping[RepetitionOnOs, RecordedJob]: ...


class RepetitionRecordsUnreachableError(TransientRefusalError):
    def __init__(self, run_id: int, reason: str) -> None:
        super().__init__(
            f"the records of run {run_id} cannot be read yet: {reason}"
        )


class RepetitionRecordsUnreadableError(ChangeRequiredError):
    def __init__(self, run_id: int, reason: str) -> None:
        super().__init__(
            f"the records of run {run_id} cannot be read: {reason}"
        )
