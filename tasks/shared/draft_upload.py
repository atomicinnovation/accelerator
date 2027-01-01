"""Uploading files to a draft release until it holds every one whole."""

import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, Self

from .hashing import compute_sha256


@dataclass(frozen=True, slots=True)
class Pause:
    """Seconds to wait before a retry.

    GitHub asks a client that met a secondary rate limit, and was given no
    Retry-After, to wait at least a minute and then longer each time. gh does
    not show that header.
    """

    after_a_fault: int
    after_a_rate_limit: int


RETRY_PAUSES = (Pause(10, 60), Pause(30, 120), Pause(90, 240))


@dataclass(frozen=True, slots=True)
class HostedFile:
    name: str
    size: int
    uploaded: bool
    sha256: str | None


class ReleaseHostError(RuntimeError):
    def __init__(self, message: str, *, rate_limited: bool = False) -> None:
        super().__init__(message)
        self.rate_limited = rate_limited


class DraftRelease(Protocol):
    """A draft release; both methods raise only `ReleaseHostError`."""

    def upload(self, files: Sequence[Path]) -> None: ...

    def files(self) -> Sequence[HostedFile]: ...


@dataclass(frozen=True, slots=True)
class LocalFile:
    path: Path
    size: int
    sha256: str

    @classmethod
    def at(cls, path: Path) -> Self:
        return cls(
            path=path, size=path.stat().st_size, sha256=compute_sha256(path)
        )

    def shortfall(self, hosted: HostedFile | None) -> str | None:
        if hosted is None:
            return "missing"
        if not hosted.uploaded:
            return "its upload never finished"
        if hosted.size != self.size:
            return f"{hosted.size} of {self.size} bytes"
        if hosted.sha256 is not None and hosted.sha256 != self.sha256:
            return f"sha256:{hosted.sha256}, not sha256:{self.sha256}"
        return None


class IncompleteUploadError(RuntimeError):
    def __init__(self, shortfalls: dict[Path, str]) -> None:
        self.shortfalls = shortfalls
        listed = "\n".join(
            f"{path.name}: {why}" for path, why in shortfalls.items()
        )
        super().__init__(f"the release does not hold every file:\n{listed}")


def upload_every_file(
    release: DraftRelease,
    paths: Sequence[Path],
    *,
    sleep: Callable[[float], None] = time.sleep,
) -> None:
    files = [LocalFile.at(path) for path in paths]
    due = list(paths)
    for pause in RETRY_PAUSES:
        trouble = _trouble_after_uploading(release, due, files)
        if trouble is None:
            return
        seconds = (
            pause.after_a_rate_limit
            if isinstance(trouble, ReleaseHostError) and trouble.rate_limited
            else pause.after_a_fault
        )
        print(f"{trouble}\nlooking again in {seconds} s", flush=True)
        sleep(seconds)
        due = _files_known_to_be_due(release, files)
    trouble = _trouble_after_uploading(release, due, files)
    if trouble is not None:
        raise trouble


def _trouble_after_uploading(
    release: DraftRelease, due: Sequence[Path], files: Sequence[LocalFile]
) -> ReleaseHostError | IncompleteUploadError | None:
    try:
        if due:
            print(f"uploading {len(due)} files", flush=True)
            release.upload(due)
        shortfalls = _shortfalls(release, files)
    except ReleaseHostError as failure:
        return failure
    return IncompleteUploadError(shortfalls) if shortfalls else None


def _files_known_to_be_due(
    release: DraftRelease, files: Sequence[LocalFile]
) -> list[Path]:
    try:
        due = list(_shortfalls(release, files))
    except ReleaseHostError as failure:
        print(f"the release could not be read: {failure}", flush=True)
        return []
    if due:
        print(f"due: {', '.join(path.name for path in due)}", flush=True)
    return due


def _shortfalls(
    release: DraftRelease, files: Sequence[LocalFile]
) -> dict[Path, str]:
    hosted = {file.name: file for file in release.files()}
    return {
        file.path: why
        for file in files
        if (why := file.shortfall(hosted.get(file.path.name)))
    }
