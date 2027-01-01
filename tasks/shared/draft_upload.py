"""Uploading files to a draft release until it holds every one whole."""

import os
import time
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, Self

from .hashing import compute_sha256
from .workflow_annotations import (
    Annotation,
    Severity,
    annotate_or_report,
    annotations_file,
)


@dataclass(frozen=True, slots=True)
class Pause:
    """Seconds to wait before a retry.

    GitHub asks a client that met a secondary rate limit, and was given no
    Retry-After, to wait at least a minute and then longer each time. gh does
    not show that header.
    """

    after_a_fault: int
    after_a_rate_limit: int

    def after(self, trouble: Exception) -> int:
        if isinstance(trouble, ReleaseHostError) and trouble.rate_limited:
            return self.after_a_rate_limit
        return self.after_a_fault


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
class Shortfall:
    why: str
    other_content: bool = False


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

    def shortfall(self, hosted: HostedFile | None) -> Shortfall | None:
        if hosted is None:
            return Shortfall("missing")
        if not hosted.uploaded:
            return Shortfall("its upload never finished")
        if hosted.size != self.size:
            return Shortfall(
                f"{hosted.size} of {self.size} bytes", other_content=True
            )
        if hosted.sha256 not in (None, self.sha256):
            return Shortfall(
                f"sha256:{hosted.sha256}, not sha256:{self.sha256}",
                other_content=True,
            )
        return None


class IncompleteUploadError(RuntimeError):
    def __init__(self, shortfalls: dict[Path, Shortfall]) -> None:
        self.shortfalls = shortfalls
        listed = "\n".join(
            f"{path.name}: {shortfall.why}"
            for path, shortfall in shortfalls.items()
        )
        super().__init__(f"the release does not hold every file:\n{listed}")


def upload_every_file(
    release: DraftRelease,
    paths: Sequence[Path],
    *,
    sleep: Callable[[float], None] = time.sleep,
) -> None:
    files = [LocalFile.at(path) for path in paths]
    trouble = _trouble_after(lambda: _upload(release, paths, files))
    for pause in RETRY_PAUSES:
        if trouble is None:
            return
        seconds = pause.after(trouble)
        print(f"{trouble}\nlooking again in {seconds} s", flush=True)
        sleep(seconds)
        trouble = _trouble_after(lambda: _upload_what_is_due(release, files))
    if trouble is not None:
        raise trouble


def _trouble_after(
    attempt: Callable[[], None],
) -> ReleaseHostError | IncompleteUploadError | None:
    try:
        attempt()
    except (ReleaseHostError, IncompleteUploadError) as trouble:
        return trouble
    return None


def _upload_what_is_due(
    release: DraftRelease, files: Sequence[LocalFile]
) -> None:
    shortfalls = _shortfalls(release, files)
    if not shortfalls:
        return
    for path, shortfall in shortfalls.items():
        if shortfall.other_content:
            _warn_of_other_content(path, shortfall)
    print(IncompleteUploadError(shortfalls), flush=True)
    _upload(release, list(shortfalls), files)


def _upload(
    release: DraftRelease, due: Sequence[Path], files: Sequence[LocalFile]
) -> None:
    print(f"uploading {len(due)} files", flush=True)
    release.upload(due)
    shortfalls = _shortfalls(release, files)
    if shortfalls:
        raise IncompleteUploadError(shortfalls)


def _shortfalls(
    release: DraftRelease, files: Sequence[LocalFile]
) -> dict[Path, Shortfall]:
    hosted = {file.name: file for file in release.files()}
    shortfalls = {
        file.path: shortfall
        for file in files
        if (shortfall := file.shortfall(hosted.get(file.path.name)))
    }
    if not shortfalls:
        _name_files_without_a_digest(hosted.values())
    return shortfalls


def _name_files_without_a_digest(hosted: Iterable[HostedFile]) -> None:
    names = [file.name for file in hosted if file.sha256 is None]
    if names:
        print(f"compared by size only: {', '.join(names)}", flush=True)


def _warn_of_other_content(path: Path, shortfall: Shortfall) -> None:
    annotate_or_report(
        Annotation(
            Severity.WARNING,
            f"{path.name} changed on the draft",
            f"its upload had finished, but it was {shortfall.why}; finalise "
            "replaces it. Find out who wrote it",
        ),
        annotations_file(os.environ),
    )
