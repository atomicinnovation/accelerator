"""The rust-cache entries on ``main`` the cargo cache guard can act on."""

import dataclasses
from typing import Protocol

MAIN_REF = "refs/heads/main"


@dataclasses.dataclass(frozen=True)
class CacheEntry:
    id: int
    key: str
    ref: str

    def is_on_main_under(self, prefix: str) -> bool:
        return self.ref == MAIN_REF and self.key.startswith(prefix)


class CacheEntries(Protocol):
    def count_on_main(self, prefix: str) -> int: ...

    def on_main(self, prefix: str) -> list[CacheEntry]: ...

    def delete(self, entry: CacheEntry) -> None: ...


class CacheDeletionError(Exception):
    def __init__(self, entry: CacheEntry, reason: str) -> None:
        super().__init__(f"could not delete {entry.key}: {reason}")
        self.entry = entry


class CacheGuardFaultError(Exception):
    pass


class IncompleteCacheStateError(CacheGuardFaultError):
    pass


class CacheListingError(CacheGuardFaultError):
    pass


class DependencyGraphUnavailableError(CacheGuardFaultError):
    pass


class UnreadableBuildOutputError(CacheGuardFaultError):
    pass


class MissingJobTokenError(CacheGuardFaultError):
    pass


class InvalidCachePrefixError(CacheGuardFaultError):
    pass
