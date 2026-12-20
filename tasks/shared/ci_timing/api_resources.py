import json
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Self

from tasks.shared.ci_timing.errors import UnreadableRunCopyError

COMPLETED = "completed"


def _document(content: bytes, described_as: str) -> Mapping[str, Any]:
    try:
        document = json.loads(content)
    except ValueError as error:
        raise UnreadableRunCopyError(
            f"{described_as} is not JSON: {error}"
        ) from error
    if not isinstance(document, dict):
        raise UnreadableRunCopyError(f"{described_as} is not a JSON object")
    return document


def _unreadable(described_as: str, error: Exception) -> UnreadableRunCopyError:
    return UnreadableRunCopyError(
        f"{described_as} lacks a field the tool reads: {error!r}"
    )


@dataclass(frozen=True, slots=True)
class RunAttempt:
    run_id: int
    attempt: int
    event: str
    status: str
    head_sha: str
    workflow_id: int
    workflow_path: str

    @classmethod
    def parse(cls, content: bytes, *, described_as: str) -> Self:
        document = _document(content, described_as)
        try:
            return cls(
                run_id=int(document["id"]),
                attempt=int(document["run_attempt"]),
                event=str(document["event"]),
                status=str(document["status"]),
                head_sha=str(document["head_sha"]),
                workflow_id=int(document["workflow_id"]),
                workflow_path=str(document["path"]),
            )
        except (KeyError, TypeError, ValueError) as error:
            raise _unreadable(described_as, error) from error

    @property
    def completed(self) -> bool:
        return self.status == COMPLETED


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

    @classmethod
    def from_api(cls, entry: Mapping[str, Any]) -> Self:
        started_at = entry["started_at"]
        return cls(
            job_id=int(entry["id"]),
            name=str(entry["name"]),
            run_attempt=int(entry["run_attempt"]),
            status=str(entry["status"]),
            conclusion=entry["conclusion"],
            runner_name=entry["runner_name"],
            created_at=datetime.fromisoformat(entry["created_at"]),
            started_at=(
                None
                if started_at is None
                else datetime.fromisoformat(started_at)
            ),
        )

    @property
    def ran(self) -> bool:
        return bool(self.runner_name)

    @property
    def carried_over(self) -> bool:
        return (
            self.ran
            and self.started_at is not None
            and self.started_at < self.created_at
        )


def jobs_on_page(content: bytes, *, described_as: str) -> tuple[ApiJob, ...]:
    document = _document(content, described_as)
    try:
        return tuple(ApiJob.from_api(entry) for entry in document["jobs"])
    except (KeyError, TypeError, ValueError) as error:
        raise _unreadable(described_as, error) from error
