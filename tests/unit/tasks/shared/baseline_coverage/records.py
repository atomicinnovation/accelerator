from collections.abc import Sequence

from tasks.shared.baseline_coverage.places import PIPELINE_WORKFLOW
from tasks.shared.ci_timing.baseline_inventory import (
    AttemptId,
    Pipeline,
    attempt_id,
)
from tasks.shared.ci_timing.record import (
    CiRunRecord,
    ExecutedTest,
    JobConclusion,
    JobRecord,
    LaneRecord,
    NonQualifyingKind,
    NonQualifyingReason,
    NotReported,
    NotReportedReason,
    OperatingSystem,
    Reading,
    Reported,
    RunEvent,
    StepRecord,
)
from tests.unit.tasks.shared.ci_timing.doubles import (
    job_record,
    run_record,
    task_record,
)

_PIPELINE_EVENTS = {
    Pipeline.PULL_REQUEST: RunEvent.PULL_REQUEST,
    Pipeline.MAIN: RunEvent.PUSH,
}


def attempt_of(run_id: int) -> AttemptId:
    return attempt_id(run_id, 1)


def not_qualifying(
    kind: NonQualifyingKind, job: str | None = None
) -> NonQualifyingReason:
    return NonQualifyingReason(kind=kind, job=job)


def pipeline_run(
    run_id: int,
    pipeline: Pipeline,
    commit: str,
    *,
    jobs: Sequence[JobRecord] = (),
    qualifying: bool = True,
    reasons: Sequence[NonQualifyingReason] = (),
    workflow_path: str = PIPELINE_WORKFLOW,
) -> CiRunRecord:
    return run_record(
        run_id,
        *jobs,
        workflow_path=workflow_path,
        event=_PIPELINE_EVENTS[pipeline],
        head_sha=commit,
        qualifying=qualifying,
        reasons=reasons,
    )


def scheduled_run(
    run_id: int,
    workflow: str,
    commit: str,
    *,
    event: RunEvent = RunEvent.SCHEDULE,
    jobs: Sequence[JobRecord] = (),
) -> CiRunRecord:
    return run_record(
        run_id,
        *jobs,
        workflow_path=f".github/workflows/{workflow}",
        event=event,
        head_sha=commit,
        qualifying=False,
        reasons=(not_qualifying(NonQualifyingKind.NO_REQUIRED_CHECKS_GATE),),
    )


def _reading[T](value: T, reason: NotReportedReason | None) -> Reading[T]:
    return (
        Reported(value=value) if reason is None else NotReported(reason=reason)
    )


def lane(
    leaf: str,
    *names: str,
    count: int | NotReportedReason | None = None,
    identities_not_reported: NotReportedReason | None = None,
) -> LaneRecord:
    counted: Reading[int] = (
        NotReported(reason=count)
        if isinstance(count, NotReportedReason)
        else Reported(value=len(names) if count is None else count)
    )
    return LaneRecord(
        leaf=leaf,
        identities=_reading(
            tuple(ExecutedTest(pass_label=None, name=name) for name in names),
            identities_not_reported,
        ),
        count=counted,
        runner_reported_run=counted,
    )


def step(name: str, command: str | NotReportedReason) -> StepRecord:
    return StepRecord(
        name=name,
        command=NotReported(reason=command)
        if isinstance(command, NotReportedReason)
        else Reported(value=command),
        execution_seconds=Reported(value=1.0),
    )


def job(
    name: str,
    os: OperatingSystem,
    *,
    lanes: Sequence[LaneRecord] = (),
    tasks: Sequence[str] = (),
    steps: Sequence[StepRecord] = (),
    conclusion: JobConclusion | NotReportedReason = JobConclusion.SUCCESS,
    os_not_reported: NotReportedReason | None = None,
    tasks_not_reported: NotReportedReason | None = None,
    lanes_not_reported: NotReportedReason | None = None,
) -> JobRecord:
    built = job_record(
        name,
        os=os,
        conclusion=JobConclusion.SUCCESS
        if isinstance(conclusion, NotReportedReason)
        else conclusion,
        tasks=[task_record(task) for task in tasks],
        lanes=lanes,
        steps=steps,
    )
    updates: dict[str, object] = {}
    if isinstance(conclusion, NotReportedReason):
        updates["conclusion"] = NotReported(reason=conclusion)
    if os_not_reported is not None:
        updates["os"] = NotReported(reason=os_not_reported)
    if tasks_not_reported is not None:
        updates["tasks"] = NotReported(reason=tasks_not_reported)
    if lanes_not_reported is not None:
        updates["lanes"] = NotReported(reason=lanes_not_reported)
    return built.model_copy(update=updates)
