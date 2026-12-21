import base64
import binascii
import dataclasses
import json
from collections.abc import Callable, Iterator, Mapping
from datetime import datetime
from enum import StrEnum, unique
from typing import Any, Self
from urllib.parse import urlencode

from .branches import ExperimentBranch
from .gh import GhRunner, run_gh
from .refusals import ChangeRequiredError, GhRequestFailedError
from .run_plan import EXPERIMENT_WORKFLOW_PATH, ExperimentRunPlan, is_macos
from .wall_clock import UtcDay
from .workflow import UnreadableWorkflowError, Workflow

PAGE_SIZE = 100
COMPLETED = "completed"
WAITING = "waiting"
IN_PROGRESS = "in_progress"
QUEUED_STATUSES = frozenset({"requested", "pending", "queued"})
KNOWN_RUN_STATUSES = QUEUED_STATUSES | {WAITING, IN_PROGRESS, COMPLETED}
UBUNTU_PREFIX = "ubuntu"
PUSH_EVENT = "push"


class MalformedRecordError(ValueError):
    pass


@unique
class JobPhase(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    WAITING = "waiting"
    FINISHED = "finished"

    @classmethod
    def of(cls, status: str) -> JobPhase:
        if status == IN_PROGRESS:
            return cls.RUNNING
        if status == WAITING:
            return cls.WAITING
        if status == COMPLETED:
            return cls.FINISHED
        return cls.QUEUED


@dataclasses.dataclass(frozen=True)
class ListedJob:
    phase: JobPhase
    on_macos: bool
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None

    @property
    def is_unfinished(self) -> bool:
        return self.phase is not JobPhase.FINISHED


@dataclasses.dataclass(frozen=True)
class RealRun:
    in_progress: bool
    last_active: datetime
    jobs: tuple[ListedJob, ...]


@dataclasses.dataclass(frozen=True)
class ExperimentRun:
    created_at: datetime
    in_flight: bool
    plan: ExperimentRunPlan | None
    jobs: tuple[ListedJob, ...]

    @property
    def plan_or_worst_case(self) -> ExperimentRunPlan:
        if self.plan is None:
            return ExperimentRunPlan.worst_case(len(self.jobs))
        return self.plan


@dataclasses.dataclass(frozen=True)
class ActionsState:
    real_runs: tuple[RealRun, ...]
    experiment_runs: tuple[ExperimentRun, ...]

    @property
    def experiment_runs_in_flight(self) -> tuple[ExperimentRun, ...]:
        return tuple(run for run in self.experiment_runs if run.in_flight)


@dataclasses.dataclass(frozen=True)
class JobRecord:
    status: str
    labels: tuple[str, ...]
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None

    @classmethod
    def from_api(cls, raw: object) -> Self:
        record = _record(raw)
        labels = record.get("labels")
        if not isinstance(labels, list):
            raise MalformedRecordError("a job record has no labels")
        return cls(
            status=_text(record, "status"),
            labels=tuple(map(str, labels)),
            created_at=_moment(record, "created_at"),
            started_at=_optional_moment(record, "started_at"),
            completed_at=_optional_moment(record, "completed_at"),
        )

    @property
    def runs_on_macos(self) -> bool:
        if any(map(is_macos, self.labels)):
            return True
        return not any(label.startswith(UBUNTU_PREFIX) for label in self.labels)

    def listed(self) -> ListedJob:
        return ListedJob(
            phase=JobPhase.of(self.status),
            on_macos=self.runs_on_macos,
            created_at=self.created_at,
            started_at=self.started_at,
            completed_at=self.completed_at,
        )


@dataclasses.dataclass(frozen=True)
class RunRecord:
    id: int
    status: str
    event: str
    path: str
    head_branch: str | None
    head_sha: str
    head_repository: str | None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_api(cls, raw: object) -> Self:
        record = _record(raw)
        run_id = record.get("id")
        if not isinstance(run_id, int):
            raise MalformedRecordError("a run record has no id")
        head_repository = record.get("head_repository")
        head_branch = record.get("head_branch")
        return cls(
            id=run_id,
            status=_text(record, "status"),
            event=_text(record, "event"),
            path=_text(record, "path"),
            head_branch=head_branch if isinstance(head_branch, str) else None,
            head_sha=_text(record, "head_sha"),
            head_repository=(
                str(head_repository.get("full_name"))
                if isinstance(head_repository, dict)
                else None
            ),
            created_at=_moment(record, "created_at"),
            updated_at=_moment(record, "updated_at"),
        )

    @property
    def is_in_flight(self) -> bool:
        return self.status != COMPLETED

    @property
    def is_in_progress(self) -> bool:
        return self.status == IN_PROGRESS or (
            self.status not in KNOWN_RUN_STATUSES
        )

    @property
    def is_running(self) -> bool:
        return self.is_in_flight and self.status != WAITING

    def is_experiment_run(self, repository: str) -> bool:
        return (
            self.event == PUSH_EVENT
            and self.head_repository == repository
            and self.path == EXPERIMENT_WORKFLOW_PATH
            and _is_attempt_branch(self.head_branch)
        )

    def may_hold_jobs_counted_on(self, day: UtcDay, repository: str) -> bool:
        if not self.is_experiment_run(repository):
            return self.is_in_flight
        return self.is_in_flight or self.updated_at >= day.start


@dataclasses.dataclass(frozen=True)
class ActionsRecords:
    repository: str
    own_run_id: int | None
    runs: tuple[RunRecord, ...]
    jobs: Mapping[int, tuple[JobRecord, ...]]
    workflows: Mapping[int, str | None]


class GhActions:
    def __init__(self, repository: str, run: GhRunner = run_gh) -> None:
        self._repository = repository
        self._run = run

    def records(
        self, now: datetime, own_run_id: int | None = None
    ) -> ActionsRecords:
        today = UtcDay.of(now)
        runs = self._runs_since(today.previous)
        siblings = [run for run in runs if run.id != own_run_id]
        return ActionsRecords(
            repository=self._repository,
            own_run_id=own_run_id,
            runs=runs,
            jobs={
                run.id: self._jobs_of(run)
                for run in siblings
                if run.may_hold_jobs_counted_on(today, self._repository)
            },
            workflows={
                run.id: self._workflow_at(run.head_sha)
                for run in siblings
                if run.is_experiment_run(self._repository) and run.is_in_flight
            },
        )

    def _runs_since(self, day: UtcDay) -> tuple[RunRecord, ...]:
        listings = (
            {"created": f">={day.date.isoformat()}"},
            {"status": "queued"},
            {"status": IN_PROGRESS},
        )
        runs: dict[int, RunRecord] = {}
        for filters in listings:
            for run in self._pages(
                f"repos/{self._repository}/actions/runs",
                filters,
                "workflow_runs",
                RunRecord.from_api,
            ):
                runs.setdefault(run.id, run)
        return tuple(runs.values())

    def _jobs_of(self, run: RunRecord) -> tuple[JobRecord, ...]:
        return tuple(
            self._pages(
                f"repos/{self._repository}/actions/runs/{run.id}/jobs",
                {},
                "jobs",
                JobRecord.from_api,
            )
        )

    def _pages[Record](
        self,
        path: str,
        filters: Mapping[str, str],
        key: str,
        parse: Callable[[object], Record],
    ) -> Iterator[Record]:
        page = 1
        while True:
            query = urlencode({**filters, "per_page": PAGE_SIZE, "page": page})
            endpoint = f"{path}?{query}"
            listed = self._read(endpoint).get(key)
            if not isinstance(listed, list):
                raise GhRequestFailedError(endpoint, f"its answer has no {key}")
            try:
                yield from [parse(record) for record in listed]
            except MalformedRecordError as error:
                raise GhRequestFailedError(endpoint, str(error)) from error
            if len(listed) < PAGE_SIZE:
                return
            page += 1

    def _workflow_at(self, sha: str) -> str | None:
        query = urlencode({"ref": sha})
        answer = self._read(
            f"repos/{self._repository}/contents/{EXPERIMENT_WORKFLOW_PATH}"
            f"?{query}"
        )
        content = answer.get("content")
        if answer.get("encoding") != "base64" or not isinstance(content, str):
            return None
        try:
            return base64.b64decode(content).decode()
        except binascii.Error, UnicodeDecodeError:
            return None

    def _read(self, endpoint: str) -> Mapping[str, Any]:
        answer = self._run(["api", endpoint])
        try:
            parsed = json.loads(answer)
        except json.JSONDecodeError as error:
            raise GhRequestFailedError(
                endpoint, "its answer is not JSON"
            ) from error
        if not isinstance(parsed, dict):
            raise GhRequestFailedError(endpoint, "its answer is not an object")
        return parsed


def actions_state_of(records: ActionsRecords, now: datetime) -> ActionsState:
    real: list[RealRun] = []
    experiments: list[ExperimentRun] = []
    for run in records.runs:
        if run.id == records.own_run_id:
            continue
        jobs = tuple(job.listed() for job in records.jobs.get(run.id, ()))
        if run.is_experiment_run(records.repository):
            experiments.append(
                ExperimentRun(
                    created_at=run.created_at,
                    in_flight=run.is_in_flight,
                    plan=_plan_of(records.workflows.get(run.id)),
                    jobs=jobs,
                )
            )
        else:
            real.append(
                RealRun(
                    in_progress=run.is_in_progress,
                    last_active=now if run.is_running else run.updated_at,
                    jobs=jobs,
                )
            )
    return ActionsState(
        real_runs=tuple(real), experiment_runs=tuple(experiments)
    )


def _plan_of(workflow: str | None) -> ExperimentRunPlan | None:
    if workflow is None:
        return None
    try:
        return ExperimentRunPlan.of(Workflow.load(workflow))
    except UnreadableWorkflowError, ChangeRequiredError:
        return None


def _is_attempt_branch(name: str | None) -> bool:
    if name is None:
        return False
    try:
        ExperimentBranch.parse(name)
    except ChangeRequiredError:
        return False
    return True


def _record(raw: object) -> Mapping[str, Any]:
    if not isinstance(raw, dict):
        raise MalformedRecordError("a record is not an object")
    return raw


def _text(record: Mapping[str, Any], key: str) -> str:
    value = record.get(key)
    if not isinstance(value, str):
        raise MalformedRecordError(f"a record has no {key}")
    return value


def _moment(record: Mapping[str, Any], key: str) -> datetime:
    moment = _optional_moment(record, key)
    if moment is None:
        raise MalformedRecordError(f"a record has no {key}")
    return moment


def _optional_moment(record: Mapping[str, Any], key: str) -> datetime | None:
    value = record.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise MalformedRecordError(f"a record's {key} is not a time")
    try:
        return datetime.fromisoformat(value)
    except ValueError as error:
        raise MalformedRecordError(f"a record's {key} is not a time") from error
