import dataclasses
from collections.abc import Mapping
from pathlib import Path
from typing import Protocol

from tasks.shared.ci_timing.calibration_file import (
    RUNNER_SPEED_CALIBRATION_FILE,
    load_calibration_file,
)
from tasks.shared.ci_timing.copy_source import CopySource
from tasks.shared.ci_timing.errors import ApiRequestError, CiTimingRefusedError
from tasks.shared.ci_timing.failures import (
    SIGNATURES_FILE,
    Signatures,
    load_signatures,
)
from tasks.shared.ci_timing.locations import CI_COPIES_ROOT
from tasks.shared.ci_timing.read_path import record_for
from tasks.shared.ci_timing.record import CiRunRecord, JobRecord
from tasks.shared.ci_timing.run_reference import RunReference
from tasks.shared.ci_timing.speed_classes import (
    SpeedClassification,
    classification_for,
)
from tasks.shared.ci_timing.transport import ApiTransport, MediaType
from tasks.shared.ci_timing.wiring import live_transport
from tasks.shared.paths import REPO_ROOT

from .api_requests import ApiRequestRecord
from .branches import ExperimentBranch
from .refusals import ChangeRequiredError, TransientRefusalError
from .repetition_job import repetition_job_name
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


class SignaturesUnreadableError(ChangeRequiredError):
    def __init__(self, reason: str) -> None:
        super().__init__(
            "the failure signatures a run's record is read with cannot be "
            f"loaded: {reason}"
        )


class CalibrationUnreadableError(ChangeRequiredError):
    def __init__(self, reason: str) -> None:
        super().__init__(
            "the runner speed calibration that places repetitions in speed "
            f"classes cannot be loaded: {reason}"
        )


class ReservedTransport:
    def __init__(
        self, record: ApiRequestRecord, transport: ApiTransport
    ) -> None:
        self._record = record
        self._transport = transport

    def get(self, endpoint: str, accept: MediaType) -> bytes:
        self._record.reserve()
        return self._transport.get(endpoint, accept)


class RepetitionRecordReader:
    def __init__(
        self,
        repository: str,
        transport: ApiTransport,
        source: CopySource,
        signatures: Signatures,
    ) -> None:
        self._repository = repository
        self._transport = transport
        self._source = source
        self._signatures = signatures

    def repetition_jobs(
        self, branch: ExperimentBranch, plan: ExperimentRunPlan, run_id: int
    ) -> Mapping[RepetitionOnOs, RecordedJob]:
        record = self._record_of(run_id)
        jobs = {job.name: job for job in record.jobs}
        return {
            RepetitionOnOs(os, repetition): RecordedJob(
                jobs[name], record.attempt
            )
            for os in plan.os_counts
            for repetition in plan.repetitions.repetitions
            if (name := repetition_job_name(branch, os, repetition)) in jobs
        }

    def _record_of(self, run_id: int) -> CiRunRecord:
        saved = self._source.saved_attempts(run_id)
        try:
            return record_for(
                self._repository,
                RunReference(run_id, saved[-1] if saved else None),
                self._transport,
                self._source,
                offline=bool(saved),
                signatures=self._signatures,
            )
        except ApiRequestError as error:
            raise RepetitionRecordsUnreachableError(
                run_id, str(error)
            ) from error
        except CiTimingRefusedError as error:
            raise RepetitionRecordsUnreadableError(
                run_id, str(error)
            ) from error


def live_repetition_records(
    repository: str,
    record: ApiRequestRecord,
    *,
    signatures_file: Path = SIGNATURES_FILE,
    copies_root: Path = REPO_ROOT / CI_COPIES_ROOT,
) -> RepetitionRecordReader:
    try:
        signatures = load_signatures(signatures_file)
    except CiTimingRefusedError as error:
        raise SignaturesUnreadableError(str(error)) from error
    return RepetitionRecordReader(
        repository,
        ReservedTransport(record, live_transport()),
        CopySource(copies_root, writable=True),
        signatures,
    )


def live_speed_classification(
    calibration_file: Path = RUNNER_SPEED_CALIBRATION_FILE,
) -> SpeedClassification:
    try:
        calibration = load_calibration_file(calibration_file)
    except CiTimingRefusedError as error:
        raise CalibrationUnreadableError(str(error)) from error
    return lambda stratum: classification_for(stratum, calibration)
