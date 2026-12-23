"""Records of runs in a baseline set, built for the pure derivations.

Times are minutes past 10:00 on one day, so a reader can order runs by
eye.
"""

from collections.abc import Mapping
from datetime import UTC, datetime, timedelta

from tasks.shared.baseline_inventory.copied_runs import CopiedRuns
from tasks.shared.ci_timing.baseline_inventory import AttemptId
from tasks.shared.ci_timing.record import (
    CiRunRecord,
    ExecutedTest,
    JobConclusion,
    JobRecord,
    LaneRecord,
    NotReported,
    NotReportedReason,
    OperatingSystem,
    Reported,
    RunCriticalPath,
    RunEvent,
)
from tests.unit.tasks.shared.ci_timing.doubles import job_record, run_record

UBUNTU = OperatingSystem.UBUNTU
MACOS = OperatingSystem.MACOS
HARNESS = "Check measurement harness"


def at(minutes: int) -> datetime:
    return datetime(2026, 12, 18, 10, tzinfo=UTC) + timedelta(minutes=minutes)


def executed_tests(*names: str) -> tuple[ExecutedTest, ...]:
    return tuple(ExecutedTest(pass_label=None, name=name) for name in names)


def lane(leaf: str, *names: str) -> LaneRecord:
    return LaneRecord(
        leaf=leaf,
        identities=Reported(value=executed_tests(*names)),
        count=Reported(value=len(names)),
        runner_reported_run=Reported(value=len(names)),
    )


def unreported(
    leg: LaneRecord, reason: NotReportedReason, *fields: str
) -> LaneRecord:
    return leg.model_copy(
        update=dict.fromkeys(fields, NotReported(reason=reason))
    )


def job(
    name: str,
    *lanes: LaneRecord,
    os: OperatingSystem = UBUNTU,
    job_id: int = 1,
    conclusion: JobConclusion = JobConclusion.SUCCESS,
) -> JobRecord:
    return job_record(
        name, os=os, job_id=job_id, conclusion=conclusion, lanes=lanes
    )


def harness(
    os: OperatingSystem, conclusion: JobConclusion = JobConclusion.SUCCESS
) -> JobRecord:
    return job(
        f"{HARNESS} ({os})",
        os=os,
        job_id=90 + list(OperatingSystem).index(os),
        conclusion=conclusion,
    )


def run(
    run_id: int,
    *jobs: JobRecord,
    event: RunEvent = RunEvent.PUSH,
    attempt: int = 1,
    created: int = 0,
    started: int | None = None,
    qualifying: bool = True,
    critical_path: RunCriticalPath | None = None,
) -> CiRunRecord:
    return run_record(
        run_id,
        *jobs,
        attempt=attempt,
        qualifying=qualifying,
        critical_path=critical_path,
    ).model_copy(
        update={
            "event": event,
            "head_sha": f"{run_id:x}".rjust(40, "0"),
            "created_at": at(created),
            "attempt_started_at": at(created if started is None else started),
        }
    )


def main_run(run_id: int, *jobs: JobRecord, **timing: int) -> CiRunRecord:
    return run(run_id, harness(UBUNTU), harness(MACOS), *jobs, **timing)


def pull_request_run(
    run_id: int, *jobs: JobRecord, **timing: int
) -> CiRunRecord:
    return run(run_id, *jobs, event=RunEvent.PULL_REQUEST, **timing)


def copied_runs_of(records: Mapping[AttemptId, CiRunRecord]) -> CopiedRuns:
    """The copied runs a records-only check reads: the records alone."""
    return CopiedRuns(
        records=records,
        set_jobs={},
        workflow_texts={},
        derived=None,
        ancestry=None,
    )
