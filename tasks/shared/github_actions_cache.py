"""The ``gh`` adapter for the rust-cache entries on ``main``."""

import json
import subprocess
from typing import Protocol

from tasks.shared.cache_entries import (
    MAIN_REF,
    CacheDeletionError,
    CacheEntry,
    CacheListingError,
)

GH_TIMEOUT_SECONDS = 60
LISTING_LIMIT = 1000
_ALREADY_DELETED = "Could not find a cache matching"


class GhCommandError(Exception):
    pass


class GhRunner(Protocol):
    def __call__(self, argv: list[str]) -> str: ...


def run_gh(argv: list[str]) -> str:
    command = " ".join(["gh", *argv])
    try:
        completed = subprocess.run(
            ["gh", *argv],
            check=True,
            capture_output=True,
            text=True,
            timeout=GH_TIMEOUT_SECONDS,
        )
    except subprocess.CalledProcessError as error:
        raise GhCommandError(
            f"{command}: {(error.stderr or '').strip()}"
        ) from error
    except subprocess.TimeoutExpired as error:
        raise GhCommandError(
            f"{command}: timed out after {GH_TIMEOUT_SECONDS}s"
        ) from error
    except OSError as error:
        raise GhCommandError(f"{command}: {error}") from error
    return completed.stdout


class GhActionsCache:
    def __init__(self, run: GhRunner = run_gh) -> None:
        self._run = run

    def count_on_main(self, prefix: str) -> int:
        return len(self.on_main(prefix))

    def on_main(self, prefix: str) -> list[CacheEntry]:
        try:
            listing = self._run(
                [
                    "cache",
                    "list",
                    "--ref",
                    MAIN_REF,
                    "--key",
                    prefix,
                    "--limit",
                    str(LISTING_LIMIT),
                    "--json",
                    "id,key,ref",
                ]
            )
        except GhCommandError as error:
            raise CacheListingError(str(error)) from error
        return [
            entry
            for entry in _entries(listing)
            if entry.is_on_main_under(prefix)
        ]

    def delete(self, entry: CacheEntry) -> None:
        try:
            self._run(["cache", "delete", str(entry.id)])
        except GhCommandError as error:
            if _ALREADY_DELETED not in str(error):
                raise CacheDeletionError(entry, str(error)) from error


def _entries(listing: str) -> list[CacheEntry]:
    try:
        return [
            CacheEntry(int(entry["id"]), str(entry["key"]), str(entry["ref"]))
            for entry in json.loads(listing)
        ]
    except (ValueError, KeyError, TypeError) as error:
        raise CacheListingError(
            f"gh cache list returned an unreadable listing: {listing}"
        ) from error
