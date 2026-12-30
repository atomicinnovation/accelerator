from datetime import datetime
from enum import StrEnum, unique
from pathlib import Path
from typing import Annotated, Final, Literal, Self, override

from pydantic import Field, ValidationError, model_validator

from tasks.shared.build_measurement.record_model import RecordModel
from tasks.shared.build_measurement.timeline import TaskOutcome
from tasks.shared.ci_log_contract import ProbePart
from tasks.shared.ci_timing.errors import (
    UnknownApiValueError,
    UnreadableCiRecordError,
)
from tasks.shared.ci_timing.workflow_commit import WorkflowCommitSource
from tasks.shared.files import atomic_write_text
from tasks.shared.mac_vm_label import asks_for_a_mac_vm

RECORD_NAME = "record.json"
CI_RUN_RECORD_VERSION: Final = 3


@unique
class NotReportedReason(StrEnum):
    NO_CARRIED_OVER_ORIGIN = (
        "carried over, but no earlier attempt lists the job it copies"
    )
    AMBIGUOUS_CARRIED_OVER_ORIGIN = (
        "carried over, and several earlier jobs match the job it copies"
    )
    JOB_DID_NOT_RUN = "the job did not run"
    AWAITING_APPROVAL = "an environment approval is still pending"
    NO_JOB_LOG = "the attempt's logs archive holds no log for the job"
    NO_CPU_COUNT_LINE = "the job's log has no logical CPUs line"
    NO_RUNNER_SPEED_LINE = "the job's log has no runner speed line"
    PROBE_DID_NOT_MEASURE = "the runner speed probe did not measure"
    RUNNER_SPEED_CHECKSUM_DIFFERS = (
        "the runner speed line's checksum differs from the probe's pinned "
        "checksum"
    )
    NO_OS_LABEL = "no runner label names an operating system"
    RUNS_IN_A_MAC_VM = "a job runs in a VM on the maintainer's Mac"
    STEP_DID_NOT_RUN = "the step did not run"
    GITHUB_SUPPLIED_STEP = "GitHub supplies the step; the workflow has none"
    NO_WORKFLOW_STEP = "no step of the workflow job matches the step"
    NO_FINISHED_IN_LINE = "mise printed no Finished in line for the task"
    NO_RUNNER_SUMMARY = "the lane's runner printed no summary of the tests run"
    REPORTER_NAMES_NO_PASSING_TESTS = (
        "the lane's reporter names no test that passed"
    )
    PER_TEST_LINES_NOT_RECOGNISED = (
        "the tests the lane's runner names disagree with its summary"
    )
    TARGET_CARRIED_OVER = (
        "the path's last job was carried over from an earlier attempt"
    )
    TARGET_DID_NOT_RUN = "the path's last job did not run"
    PATH_JOB_DID_NOT_SUCCEED = "a job on the path did not succeed"
    NO_GATE_JOB_FINISHED = "no job the prerelease needs finished"
    PRERELEASE_DID_NOT_SUCCEED = "the prerelease job did not succeed"
    NO_JOB_RAN = "no job ran in the attempt"
    NO_CACHE_STEP = "the job's log shows no rust-cache restore or save"
    LANE_DID_NOT_FINISH = (
        "a task failed in the job before the lane printed its summary"
    )
    NO_FAILING_STEP = "no step of the job concluded failure"
    NO_FAILING_TEST_NAMED = "the failing lane's runner named no failing test"


class Reported[T](RecordModel):
    standing: Literal["reported"] = "reported"
    value: T


class NotReported(RecordModel):
    standing: Literal["not reported"] = "not reported"
    reason: NotReportedReason


type Reading[T] = Annotated[
    Reported[T] | NotReported, Field(discriminator="standing")
]


@unique
class OperatingSystem(StrEnum):
    UBUNTU = "ubuntu"
    MACOS = "macos"
    MACOS_INTEL = "macos-intel"


@unique
class JobConclusion(StrEnum):
    SUCCESS = "success"
    FAILURE = "failure"
    CANCELLED = "cancelled"
    SKIPPED = "skipped"
    NEUTRAL = "neutral"
    TIMED_OUT = "timed_out"
    ACTION_REQUIRED = "action_required"
    STALE = "stale"
    STARTUP_FAILURE = "startup_failure"


_COMPLETED_CONCLUSIONS = (
    Reported(value=JobConclusion.SUCCESS),
    Reported(value=JobConclusion.FAILURE),
)
AWAITING_APPROVAL = NotReported(reason=NotReportedReason.AWAITING_APPROVAL)
_NOT_RUN = (
    NotReported(reason=NotReportedReason.JOB_DID_NOT_RUN),
    AWAITING_APPROVAL,
)


@unique
class RunEvent(StrEnum):
    BRANCH_PROTECTION_RULE = "branch_protection_rule"
    CHECK_RUN = "check_run"
    CHECK_SUITE = "check_suite"
    CREATE = "create"
    DELETE = "delete"
    DEPLOYMENT = "deployment"
    DEPLOYMENT_STATUS = "deployment_status"
    DISCUSSION = "discussion"
    DISCUSSION_COMMENT = "discussion_comment"
    FORK = "fork"
    GOLLUM = "gollum"
    IMAGE_VERSION = "image_version"
    ISSUE_COMMENT = "issue_comment"
    ISSUES = "issues"
    LABEL = "label"
    MERGE_GROUP = "merge_group"
    MILESTONE = "milestone"
    PAGE_BUILD = "page_build"
    PUBLIC = "public"
    PULL_REQUEST = "pull_request"
    PULL_REQUEST_REVIEW = "pull_request_review"
    PULL_REQUEST_REVIEW_COMMENT = "pull_request_review_comment"
    PULL_REQUEST_TARGET = "pull_request_target"
    PUSH = "push"
    REGISTRY_PACKAGE = "registry_package"
    RELEASE = "release"
    REPOSITORY_DISPATCH = "repository_dispatch"
    SCHEDULE = "schedule"
    STATUS = "status"
    WATCH = "watch"
    WORKFLOW_CALL = "workflow_call"
    WORKFLOW_DISPATCH = "workflow_dispatch"
    WORKFLOW_RUN = "workflow_run"


def api_value[E: StrEnum](kind: type[E], field: str, value: object) -> E:
    if not isinstance(value, str):
        raise UnknownApiValueError(field, value)
    try:
        return kind(value)
    except ValueError as error:
        raise UnknownApiValueError(field, value) from error


class StepRecord(RecordModel):
    name: str
    command: Reading[str]
    execution_seconds: Reading[float]


class CargoBuild(RecordModel):
    profile: str
    seconds: float
    workspace_crates: tuple[str, ...]


class TaskRecord(RecordModel):
    name: str
    step: str
    finished_in_seconds: Reading[float]
    outcome: TaskOutcome
    third_party_crates: int
    cargo_builds: tuple[CargoBuild, ...]


class ExecutedTest(RecordModel):
    pass_label: str | None
    name: str


class LaneRecord(RecordModel):
    leaf: str
    identities: Reading[tuple[ExecutedTest, ...]]
    count: Reading[int]
    runner_reported_run: Reading[int]


class QueueSplit(RecordModel):
    holder_job_id: int | None
    lock_wait_seconds: float
    runner_queue_seconds: float


class RustCacheRestore(RecordModel):
    key: str
    restored_from: str | None
    full_match: bool


class RustCache(RecordModel):
    restores: tuple[RustCacheRestore, ...]
    saved: bool


class MatchedSignature(RecordModel):
    kind: Literal["matched"] = "matched"
    signature: str


class Unmatched(RecordModel):
    kind: Literal["unmatched"] = "unmatched"
    error_lines: tuple[str, ...]
    lines_before: tuple[str, ...]


type FailureCause = Annotated[
    MatchedSignature | Unmatched, Field(discriminator="kind")
]


class FailingTask(RecordModel):
    task: str
    test: Reading[str] | None


class FailureAttribution(RecordModel):
    step: Reading[str]
    task: str | None
    test: Reading[str] | None
    failing_tasks: tuple[FailingTask, ...]
    cause: FailureCause

    @model_validator(mode="after")
    def _attributed_to_the_first_failing_task(self) -> Self:
        match self.failing_tasks, self.task:
            case (), None:
                pass
            case (), _:
                raise ValueError(f"it names {self.task} but no failing task")
            case _, None:
                raise ValueError("it names failing tasks but names no task")
            case (first, *_), _ if (first.task, first.test) != (
                self.task,
                self.test,
            ):
                raise ValueError(
                    "its task and test disagree with its first failing task"
                )
        return self


class SignaturesSource(RecordModel):
    path: str
    sha256: str


class ProbePartFigure(RecordModel):
    part: ProbePart
    figure_seconds: float
    lowest_seconds: float
    highest_seconds: float


class RunnerSpeed(RecordModel):
    parts: tuple[ProbePartFigure, ...]


class ProbeDidNotMeasure(RecordModel):
    standing: Literal["not reported"] = "not reported"
    reason: Literal[NotReportedReason.PROBE_DID_NOT_MEASURE] = (
        NotReportedReason.PROBE_DID_NOT_MEASURE
    )
    why: str

    @override
    def __str__(self) -> str:
        return f"{self.reason}: {self.why}"


type RunnerSpeedReading = Annotated[
    Reported[RunnerSpeed] | ProbeDidNotMeasure | NotReported,
    Field(union_mode="smart"),
]


class JobRecord(RecordModel):
    job_id: int
    name: str
    os: Reading[OperatingSystem]
    runner_labels: tuple[str, ...]
    cpu_count: Reading[int]
    runner_speed: RunnerSpeedReading
    queue_seconds: Reading[float]
    queue_split: Reading[QueueSplit] | None
    execution_seconds: Reading[float]
    conclusion: Reading[JobConclusion]
    steps: tuple[StepRecord, ...]
    tasks: Reading[tuple[TaskRecord, ...]]
    lanes: Reading[tuple[LaneRecord, ...]]
    rust_cache: Reading[RustCache]
    failure: Reading[FailureAttribution] | None

    @property
    def ran(self) -> bool:
        return self.execution_seconds not in _NOT_RUN

    @property
    def asks_for_a_mac_vm(self) -> bool:
        return asks_for_a_mac_vm(self.runner_labels)

    @property
    def ran_in_a_mac_vm(self) -> bool:
        return self.ran and self.asks_for_a_mac_vm

    @property
    def completed(self) -> bool:
        return self.conclusion in _COMPLETED_CONCLUSIONS

    @property
    def green(self) -> bool:
        return self.conclusion == Reported(value=JobConclusion.SUCCESS)


class CriticalPath(RecordModel):
    jobs: tuple[str, ...]
    execution_seconds: float
    runner_queue_seconds: float
    lock_wait_seconds: float


class PullRequestCriticalPath(RecordModel):
    kind: Literal["pull request"] = "pull request"
    path: Reading[CriticalPath]
    wall_to_ci_passed_seconds: Reading[float]


class MainCriticalPath(RecordModel):
    kind: Literal["main"] = "main"
    path: Reading[CriticalPath]
    wall_to_gate_seconds: Reading[float]
    wall_to_prerelease_seconds: Reading[float]


class WorkflowCriticalPath(RecordModel):
    kind: Literal["workflow"] = "workflow"
    path: Reading[CriticalPath]


type RunCriticalPath = Annotated[
    PullRequestCriticalPath | MainCriticalPath | WorkflowCriticalPath,
    Field(discriminator="kind"),
]


@unique
class NonQualifyingKind(StrEnum):
    RED_RESULT = "the run's result is not green"
    REQUIRED_JOB_DID_NOT_COMPLETE = "a required job did not complete"
    MACOS_JOB_OFF_THREE_CPUS = "a macos job ran on a runner without 3 CPUs"
    MACOS_CPU_COUNT_NOT_REPORTED = "a macos job ran with no reported CPU count"
    JOB_RAN_IN_A_MAC_VM = "a job ran in a VM on the maintainer's Mac"
    NO_REQUIRED_CHECKS_GATE = "no required-checks gate"
    AWAITING_APPROVAL = "an environment approval is still pending"


class NonQualifyingReason(RecordModel):
    kind: NonQualifyingKind
    job: str | None


class Qualification(RecordModel):
    qualifying: bool
    reasons: tuple[NonQualifyingReason, ...]


class CiRunRecord(RecordModel):
    schema_version: Literal[3] = CI_RUN_RECORD_VERSION
    repository: str
    run_id: int
    attempt: int
    workflow_path: str
    workflow_commit: str
    workflow_commit_source: WorkflowCommitSource
    head_sha: str
    event: RunEvent
    created_at: datetime
    attempt_started_at: datetime
    conclusion: Reading[JobConclusion]
    critical_path: RunCriticalPath
    qualification: Qualification
    signatures: SignaturesSource
    jobs: tuple[JobRecord, ...]

    @property
    def provisional(self) -> bool:
        return self.conclusion == AWAITING_APPROVAL

    @property
    def reference(self) -> str:
        return f"{self.run_id}/{self.attempt}"


def record_text(record: CiRunRecord) -> str:
    return record.model_dump_json(indent=2) + "\n"


def parse_record(text: str, *, source: Path) -> CiRunRecord:
    try:
        return CiRunRecord.model_validate_json(text)
    except ValidationError as error:
        first = error.errors()[0]
        location = ".".join(str(part) for part in first["loc"]) or "record"
        raise UnreadableCiRecordError(
            f"{source} is not a readable CI run record: {location}: "
            f"{first['msg']}"
        ) from error


def write_record(record: CiRunRecord, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(path, record_text(record))
