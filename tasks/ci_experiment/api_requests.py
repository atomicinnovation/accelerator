import json
import os
from collections.abc import Callable, Sequence
from contextlib import AbstractContextManager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Protocol, Self

from tasks.shared.clock import utc_now
from tasks.shared.files import atomic_write_text
from tasks.shared.locking import held_exclusive_flock

from .gh import GhRunner
from .github_repository import GitHubRepository
from .refusals import ChangeRequiredError, TransientRefusalError

API_REQUEST_LIMIT = 1000
ROLLING_WINDOW = timedelta(hours=1)
RECORD_NAME = "api-requests.json"


class ApiRequestLimitReachedError(TransientRefusalError):
    def __init__(self, limit: int, count: int, clears_at: datetime) -> None:
        super().__init__(
            f"the harness makes at most {limit} GitHub API requests an hour "
            f"and has made {count} requests in the last hour; the oldest "
            f"leaves the hour at {clears_at.isoformat()}"
        )


class ApiRequestRecordUnreadableError(ChangeRequiredError):
    def __init__(self, path: Path, reason: str) -> None:
        super().__init__(
            f"the API-request record {path} cannot be read ({reason}); "
            f"{_when_removing_is_safe(path)}"
        )


def _when_removing_is_safe(path: Path) -> str:
    try:
        modified = datetime.fromtimestamp(path.stat().st_mtime, tz=UTC)
    except OSError:
        return (
            "removing it is safe from an hour after the harness's last request"
        )
    return (
        f"it was last modified at {modified.isoformat()}, so removing it is "
        f"safe once {(modified + ROLLING_WINDOW).isoformat()} has passed"
    )


class UncountedPaginationError(ValueError):
    def __init__(self, argv: Sequence[str]) -> None:
        super().__init__(
            f"gh {' '.join(argv)} pages within one call, so its requests "
            "cannot be counted; fetch each page with its own call"
        )


def state_directory_of(repository: GitHubRepository) -> Path:
    state_home = Path(os.environ.get("XDG_STATE_HOME", ""))
    root = (
        state_home if state_home.is_absolute() else Path.home() / ".local/state"
    )
    return (
        root / "accelerator/ci-experiment" / repository.owner / repository.name
    )


def record_path_of(repository: GitHubRepository) -> Path:
    return state_directory_of(repository) / RECORD_NAME


class ApiRequestStore(Protocol):
    def held(self) -> AbstractContextManager[object]: ...

    def read(self) -> list[datetime]: ...

    def replace(self, requests: Sequence[datetime]) -> None: ...


class ApiRequestFile:
    """The requests in a file that several processes share.

    Each replacement is atomic, so a reader needs no hold.
    """

    def __init__(self, path: Path) -> None:
        self._path = path
        self._lock = path.with_suffix(".lock")

    def held(self) -> AbstractContextManager[None]:
        return held_exclusive_flock(self._lock)

    def read(self) -> list[datetime]:
        try:
            return _requests_in(self._path.read_text())
        except FileNotFoundError:
            return []
        except (OSError, ValueError, TypeError, KeyError) as failure:
            raise ApiRequestRecordUnreadableError(
                self._path, repr(failure)
            ) from failure

    def replace(self, requests: Sequence[datetime]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_text(
            self._path,
            json.dumps(
                {"requests": [moment.isoformat() for moment in requests]}
            ),
        )


def _requests_in(content: str) -> list[datetime]:
    requests = json.loads(content)["requests"]
    if not isinstance(requests, list):
        raise TypeError("the requests are not a list")
    moments = [datetime.fromisoformat(moment) for moment in requests]
    if any(moment.tzinfo is None for moment in moments):
        raise ValueError("a request has no time zone")
    return moments


class ApiRequestRecord:
    def __init__(
        self,
        store: ApiRequestStore,
        *,
        limit: int = API_REQUEST_LIMIT,
        now: Callable[[], datetime] = utc_now,
    ) -> None:
        self._store = store
        self._limit = limit
        self._now = now

    @classmethod
    def of(
        cls, repository: GitHubRepository, *, limit: int = API_REQUEST_LIMIT
    ) -> Self:
        return cls(ApiRequestFile(record_path_of(repository)), limit=limit)

    def reserve(self) -> None:
        with self._store.held():
            now = self._now()
            requests = self._requests_within_the_hour_before(now)
            if len(requests) >= self._limit:
                raise ApiRequestLimitReachedError(
                    self._limit,
                    len(requests),
                    min(requests, default=now) + ROLLING_WINDOW,
                )
            self._store.replace([*requests, now])

    def count(self) -> int:
        return len(self._requests_within_the_hour_before(self._now()))

    def _requests_within_the_hour_before(self, now: datetime) -> list[datetime]:
        return [
            moment
            for moment in self._store.read()
            if now - moment < ROLLING_WINDOW
        ]


class CountedGh:
    def __init__(self, record: ApiRequestRecord, run: GhRunner) -> None:
        self._record = record
        self._run = run

    def __call__(self, argv: Sequence[str]) -> str:
        if any(word.startswith("--paginate") for word in argv):
            raise UncountedPaginationError(argv)
        self._record.reserve()
        return self._run(argv)
