import dataclasses
import json
import re
from collections.abc import Iterator, Mapping, Sequence
from datetime import datetime
from http import HTTPStatus
from typing import Any, Protocol, Self
from urllib.parse import urlencode

from .actions_state import PAGE_SIZE
from .branches import Arm
from .cache_actions import EXPERIMENT_CACHE_PREFIX
from .gh import GhRunner
from .refusals import (
    ChangeRequiredError,
    ExperimentRefusedError,
    GhRequestFailedError,
    GhRequestRejectedError,
    TransientRefusalError,
)

QUOTA_BYTES = 20 * 10**9
BYTES_IN_A_GB = 10**9

_SAVED_BY_A_SLUG = re.compile(
    rf"{EXPERIMENT_CACHE_PREFIX}(?P<slug>.+?)-(?:{'|'.join(Arm)})-"
)


class MalformedCacheEntryError(ValueError):
    pass


@dataclasses.dataclass(frozen=True)
class ExperimentCacheEntry:
    id: int
    key: str
    size_in_bytes: int
    last_accessed_at: datetime
    created_at: datetime

    @classmethod
    def from_api(cls, raw: object) -> Self:
        if not isinstance(raw, dict):
            raise MalformedCacheEntryError("a cache entry is not an object")
        return cls(
            id=_whole_number(raw, "id"),
            key=_text(raw, "key"),
            size_in_bytes=_whole_number(raw, "size_in_bytes"),
            last_accessed_at=_moment(raw, "last_accessed_at"),
            created_at=_moment(raw, "created_at"),
        )

    @property
    def is_an_experiments(self) -> bool:
        return self.key.startswith(EXPERIMENT_CACHE_PREFIX)

    @property
    def slug(self) -> str | None:
        saved = _SAVED_BY_A_SLUG.match(self.key)
        return saved["slug"] if saved else None


def entries_to_evict(
    entries: Sequence[ExperimentCacheEntry], quota: int = QUOTA_BYTES
) -> list[ExperimentCacheEntry]:
    experiments = [entry for entry in entries if entry.is_an_experiments]
    total = sum(entry.size_in_bytes for entry in experiments)
    evicted: list[ExperimentCacheEntry] = []
    for entry in sorted(experiments, key=_least_recently_used_first):
        if total <= quota:
            break
        evicted.append(entry)
        total -= entry.size_in_bytes
    return evicted


def _least_recently_used_first(
    entry: ExperimentCacheEntry,
) -> tuple[datetime, datetime]:
    return entry.last_accessed_at, entry.created_at


@dataclasses.dataclass(frozen=True)
class RepositoryCacheUsage:
    used_bytes: int
    limit_bytes: int

    @property
    def has_room_to_save(self) -> bool:
        return self.used_bytes + QUOTA_BYTES <= self.limit_bytes

    @property
    def described(self) -> str:
        return (
            f"the repository's Actions caches total {self.used_bytes} bytes "
            f"of GitHub's {self.limit_bytes}-byte limit, and a saving "
            f"experiment needs {QUOTA_BYTES} bytes of headroom, the "
            "experiments' quota"
        )


class ExperimentCaches(Protocol):
    def entries(self) -> list[ExperimentCacheEntry]: ...

    def delete(self, entry: ExperimentCacheEntry) -> None: ...

    def repository_usage(self) -> RepositoryCacheUsage: ...


@dataclasses.dataclass(frozen=True)
class QuotaTrim:
    evicted: tuple[ExperimentCacheEntry, ...]
    total_after: int

    @property
    def slugs(self) -> tuple[str, ...]:
        return tuple(
            sorted({entry.slug for entry in self.evicted if entry.slug})
        )


def _interrupted_trim_message(
    deleted: Sequence[ExperimentCacheEntry], cause: ExperimentRefusedError
) -> str:
    trim = QuotaTrim(tuple(deleted), 0)
    return (
        f"the quota trim stopped: {cause}; before it stopped it deleted "
        f"{', '.join(entry.key for entry in deleted) or 'nothing'}, and the "
        f"slugs that lost entries are {', '.join(trim.slugs) or 'none'}"
    )


class QuotaTrimInterruptedError(ChangeRequiredError):
    def __init__(
        self,
        deleted: Sequence[ExperimentCacheEntry],
        cause: ExperimentRefusedError,
    ) -> None:
        super().__init__(_interrupted_trim_message(deleted, cause))


class QuotaTrimInterruptedTransientlyError(TransientRefusalError):
    def __init__(
        self,
        deleted: Sequence[ExperimentCacheEntry],
        cause: ExperimentRefusedError,
    ) -> None:
        super().__init__(_interrupted_trim_message(deleted, cause))


def quota_trim_interrupted(
    deleted: Sequence[ExperimentCacheEntry], cause: ExperimentRefusedError
) -> QuotaTrimInterruptedError | QuotaTrimInterruptedTransientlyError:
    if isinstance(cause, TransientRefusalError):
        return QuotaTrimInterruptedTransientlyError(deleted, cause)
    return QuotaTrimInterruptedError(deleted, cause)


def trim_to_quota(
    caches: ExperimentCaches, *, dry_run: bool = False
) -> QuotaTrim:
    entries = [entry for entry in caches.entries() if entry.is_an_experiments]
    evicted = entries_to_evict(entries)
    if not dry_run:
        _delete_in_turn(caches, evicted)
    total = sum(entry.size_in_bytes for entry in entries)
    return QuotaTrim(
        tuple(evicted),
        total - sum(entry.size_in_bytes for entry in evicted),
    )


def _delete_in_turn(
    caches: ExperimentCaches, evicted: Sequence[ExperimentCacheEntry]
) -> None:
    deleted: list[ExperimentCacheEntry] = []
    for entry in evicted:
        try:
            caches.delete(entry)
        except ExperimentRefusedError as cause:
            raise quota_trim_interrupted(deleted, cause) from cause
        deleted.append(entry)


def quota_report(trim: QuotaTrim, *, dry_run: bool) -> list[str]:
    if not trim.evicted:
        return [
            f"nothing to delete; the {EXPERIMENT_CACHE_PREFIX} prefix totals "
            f"{trim.total_after} bytes of its {QUOTA_BYTES}-byte quota"
        ]
    deleted = "would delete" if dry_run else "deleted"
    lines = [
        f"{deleted} {entry.key} ({entry.size_in_bytes} bytes, last used "
        f"{entry.last_accessed_at.isoformat()})"
        for entry in trim.evicted
    ]
    lost = "would lose" if dry_run else "lost"
    totals = "would total" if dry_run else "totals"
    return [
        *lines,
        f"slugs that {lost} entries: {', '.join(trim.slugs) or 'none'}",
        f"the {EXPERIMENT_CACHE_PREFIX} prefix {totals} {trim.total_after} "
        f"bytes of its {QUOTA_BYTES}-byte quota",
    ]


class GhExperimentCaches:
    def __init__(self, repository: str, run: GhRunner) -> None:
        self._caches = f"repos/{repository}/actions/caches"
        self._cache_settings = f"repos/{repository}/actions/cache"
        self._run = run

    def repository_usage(self) -> RepositoryCacheUsage:
        usage = f"{self._cache_settings}/usage"
        limit = f"{self._cache_settings}/storage-limit"
        return RepositoryCacheUsage(
            used_bytes=_counted(
                self._read(usage), "active_caches_size_in_bytes", usage
            ),
            limit_bytes=_counted(self._read(limit), "max_cache_size_gb", limit)
            * BYTES_IN_A_GB,
        )

    def entries(self) -> list[ExperimentCacheEntry]:
        return list(self._pages())

    def delete(self, entry: ExperimentCacheEntry) -> None:
        try:
            self._run(["api", f"{self._caches}/{entry.id}", "-X", "DELETE"])
        except GhRequestRejectedError as rejected:
            if rejected.status != HTTPStatus.NOT_FOUND:
                raise

    def _pages(self) -> Iterator[ExperimentCacheEntry]:
        page = 1
        while True:
            query = urlencode(
                {
                    "key": EXPERIMENT_CACHE_PREFIX,
                    "per_page": PAGE_SIZE,
                    "page": page,
                }
            )
            endpoint = f"{self._caches}?{query}"
            listed = self._read(endpoint).get("actions_caches")
            if not isinstance(listed, list):
                raise GhRequestFailedError(
                    endpoint, "its answer has no actions_caches"
                )
            try:
                yield from [
                    ExperimentCacheEntry.from_api(raw) for raw in listed
                ]
            except MalformedCacheEntryError as error:
                raise GhRequestFailedError(endpoint, str(error)) from error
            if len(listed) < PAGE_SIZE:
                return
            page += 1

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


def _counted(answer: Mapping[str, Any], key: str, endpoint: str) -> int:
    value = answer.get(key)
    if not isinstance(value, int) or isinstance(value, bool):
        raise GhRequestFailedError(endpoint, f"its {key} is not a number")
    return value


def _text(raw: Mapping[str, Any], key: str) -> str:
    value = raw.get(key)
    if not isinstance(value, str):
        raise MalformedCacheEntryError(f"a cache entry has no {key}")
    return value


def _whole_number(raw: Mapping[str, Any], key: str) -> int:
    value = raw.get(key)
    if not isinstance(value, int) or isinstance(value, bool):
        raise MalformedCacheEntryError(f"a cache entry's {key} is not a number")
    return value


def _moment(raw: Mapping[str, Any], key: str) -> datetime:
    text = _text(raw, key)
    try:
        return datetime.fromisoformat(text)
    except ValueError as error:
        raise MalformedCacheEntryError(
            f"a cache entry's {key} is not a time"
        ) from error
