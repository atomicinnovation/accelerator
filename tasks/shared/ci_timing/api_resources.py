import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Self

from tasks.shared.ci_timing.errors import UnreadableRunCopyError

COMMIT_SHA_PATTERN = "[0-9a-f]{40}"
_COMMIT_SHA = re.compile(COMMIT_SHA_PATTERN)
COMPLETED = "completed"
WAITING = "waiting"
SKIPPED = "skipped"


def json_object(content: bytes, described_as: str) -> Mapping[str, Any]:
    try:
        document = json.loads(content)
    except ValueError as error:
        raise UnreadableRunCopyError(
            f"{described_as} is not JSON: {error}"
        ) from error
    if not isinstance(document, dict):
        raise UnreadableRunCopyError(f"{described_as} is not a JSON object")
    return document


def unreadable(described_as: str, error: Exception) -> UnreadableRunCopyError:
    return UnreadableRunCopyError(
        f"{described_as} lacks a field the tool reads: {error!r}"
    )


def instant(stamp: str | None) -> datetime | None:
    return None if stamp is None else datetime.fromisoformat(stamp)


@dataclass(frozen=True, slots=True)
class RunAttempt:
    run_id: int
    attempt: int
    event: str
    status: str
    conclusion: str | None
    head_sha: str
    head_branch: str
    workflow_id: int
    workflow_path: str
    created_at: datetime
    run_started_at: datetime

    @classmethod
    def parse(cls, content: bytes, *, described_as: str) -> Self:
        document = json_object(content, described_as)
        head_sha = document.get("head_sha")
        if not isinstance(head_sha, str) or not _COMMIT_SHA.fullmatch(head_sha):
            raise UnreadableRunCopyError(
                f"{described_as} has head_sha {head_sha!r}, not a commit SHA"
            )
        try:
            return cls(
                run_id=int(document["id"]),
                attempt=int(document["run_attempt"]),
                event=str(document["event"]),
                status=str(document["status"]),
                conclusion=document["conclusion"],
                head_sha=head_sha,
                head_branch=str(document["head_branch"]),
                workflow_id=int(document["workflow_id"]),
                workflow_path=str(document["path"]),
                created_at=datetime.fromisoformat(document["created_at"]),
                run_started_at=datetime.fromisoformat(
                    document["run_started_at"]
                ),
            )
        except (KeyError, TypeError, ValueError) as error:
            raise unreadable(described_as, error) from error

    @property
    def completed(self) -> bool:
        return self.status == COMPLETED

    @property
    def awaiting_approval(self) -> bool:
        return self.status == WAITING


@dataclass(frozen=True, slots=True)
class ApiStep:
    number: int
    name: str
    conclusion: str | None
    started_at: datetime | None
    completed_at: datetime | None

    @classmethod
    def from_api(cls, entry: Mapping[str, Any]) -> Self:
        return cls(
            number=int(entry["number"]),
            name=str(entry["name"]),
            conclusion=entry["conclusion"],
            started_at=instant(entry["started_at"]),
            completed_at=instant(entry["completed_at"]),
        )

    @property
    def ran(self) -> bool:
        return (
            self.conclusion != SKIPPED
            and self.started_at is not None
            and self.completed_at is not None
        )


@dataclass(frozen=True, slots=True)
class ApiJob:
    job_id: int
    name: str
    run_attempt: int
    status: str
    conclusion: str | None
    runner_name: str | None
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
    labels: tuple[str, ...]
    steps: tuple[ApiStep, ...]

    @classmethod
    def from_api(cls, entry: Mapping[str, Any]) -> Self:
        return cls(
            job_id=int(entry["id"]),
            name=str(entry["name"]),
            run_attempt=int(entry["run_attempt"]),
            status=str(entry["status"]),
            conclusion=entry["conclusion"],
            runner_name=entry["runner_name"],
            created_at=datetime.fromisoformat(entry["created_at"]),
            started_at=instant(entry["started_at"]),
            completed_at=instant(entry["completed_at"]),
            labels=tuple(str(label) for label in entry["labels"]),
            steps=tuple(ApiStep.from_api(step) for step in entry["steps"]),
        )

    @property
    def ran(self) -> bool:
        return bool(self.runner_name)

    @property
    def finished(self) -> bool:
        return self.status == COMPLETED

    @property
    def awaiting_approval(self) -> bool:
        return self.status == WAITING

    @property
    def carried_over(self) -> bool:
        return (
            self.ran
            and self.started_at is not None
            and self.started_at < self.created_at
        )


def jobs_on_page(content: bytes, *, described_as: str) -> tuple[ApiJob, ...]:
    document = json_object(content, described_as)
    try:
        return tuple(ApiJob.from_api(entry) for entry in document["jobs"])
    except (KeyError, TypeError, ValueError) as error:
        raise unreadable(described_as, error) from error
