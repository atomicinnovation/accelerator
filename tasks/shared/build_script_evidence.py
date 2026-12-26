"""What a build script's bytes looked like when cargo could not run it.

Observation only: every failure to observe becomes part of the evidence,
so examining a build script never raises.
"""

from __future__ import annotations

import dataclasses
import datetime
import os
import shutil
import subprocess
from enum import StrEnum
from pathlib import Path

ORIGINAL_PREFIX = "build_script_build-"
DEP_INFO_SUFFIX = ".d"
TOOLS: tuple[tuple[str, ...], ...] = (
    ("xxd", "-l", "64"),
    ("file",),
    ("otool", "-h"),
    ("shasum", "-a", "256"),
)


class ToolOutcome(StrEnum):
    RAN = "ran"
    FAILED = "failed"
    UNAVAILABLE = "unavailable"
    TIMED_OUT = "timed out"


@dataclasses.dataclass(frozen=True)
class ToolOutput:
    command: str
    outcome: ToolOutcome
    text: str


@dataclasses.dataclass(frozen=True)
class FileStatus:
    size: int
    inode: int
    links: int
    mode: int
    modified: float
    changed: float
    born: float | None

    @classmethod
    def of(cls, status: os.stat_result) -> FileStatus:
        return cls(
            size=status.st_size,
            inode=status.st_ino,
            links=status.st_nlink,
            mode=status.st_mode,
            modified=status.st_mtime,
            changed=status.st_ctime,
            born=getattr(status, "st_birthtime", None),
        )

    def rendered(self) -> str:
        born = _moment(self.born) if self.born is not None else "unknown"
        return (
            f"  size {self.size} bytes, inode {self.inode}, "
            f"links {self.links}, mode {self.mode:#o}\n"
            f"  modified {_moment(self.modified)}, "
            f"changed {_moment(self.changed)}, born {born}\n"
        )


@dataclasses.dataclass(frozen=True)
class Unreadable:
    reason: str


@dataclasses.dataclass(frozen=True)
class FileEvidence:
    path: Path
    status: FileStatus | Unreadable
    tools: tuple[ToolOutput, ...]

    def rendered(self) -> str:
        if isinstance(self.status, Unreadable):
            facts = f"{self.path}: unreadable: {self.status.reason}\n"
        else:
            facts = f"{self.path}\n{self.status.rendered()}"
        return facts + "".join(
            f"  {output.command} ({output.outcome}):\n{_indented(output.text)}"
            for output in self.tools
        )


@dataclasses.dataclass(frozen=True)
class BuildScriptEvidence:
    files: tuple[FileEvidence, ...]
    originals_unlisted_because: str | None

    def rendered(self) -> str:
        unlisted = (
            f"originals not listed: {self.originals_unlisted_because}\n"
            if self.originals_unlisted_because is not None
            else ""
        )
        return unlisted + "".join(file.rendered() for file in self.files)


def examine_build_script(
    path: Path, *, timeout_seconds: float = 10
) -> BuildScriptEvidence:
    try:
        originals = _originals_beside(path)
        unlisted_because = None
    except OSError as error:
        originals, unlisted_because = (), _described(error)
    return BuildScriptEvidence(
        files=tuple(
            _examine_file(file, timeout_seconds) for file in (path, *originals)
        ),
        originals_unlisted_because=unlisted_because,
    )


def _originals_beside(script: Path) -> tuple[Path, ...]:
    with os.scandir(script.parent) as entries:
        return tuple(
            sorted(
                Path(entry.path)
                for entry in entries
                if entry.name.startswith(ORIGINAL_PREFIX)
                and not entry.name.endswith(DEP_INFO_SUFFIX)
            )
        )


def _examine_file(path: Path, timeout_seconds: float) -> FileEvidence:
    try:
        status: FileStatus | Unreadable = FileStatus.of(path.stat())
    except OSError as error:
        status = Unreadable(_described(error))
    return FileEvidence(
        path=path,
        status=status,
        tools=tuple(_run(tool, path, timeout_seconds) for tool in TOOLS),
    )


def _run(
    tool: tuple[str, ...], path: Path, timeout_seconds: float
) -> ToolOutput:
    name, *arguments = tool
    command = " ".join(tool)
    executable = shutil.which(name)
    if executable is None:
        return ToolOutput(command, ToolOutcome.UNAVAILABLE, "not on PATH\n")
    try:
        completed = subprocess.run(
            [executable, *arguments, str(path)],
            capture_output=True,
            timeout=timeout_seconds,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return ToolOutput(
            command,
            ToolOutcome.TIMED_OUT,
            f"no result within {timeout_seconds} seconds\n",
        )
    except OSError as error:
        return ToolOutput(command, ToolOutcome.FAILED, f"{_described(error)}\n")
    if completed.returncode != 0:
        return ToolOutput(
            command, ToolOutcome.FAILED, _decoded(completed.stderr)
        )
    return ToolOutput(command, ToolOutcome.RAN, _decoded(completed.stdout))


def _described(error: OSError) -> str:
    return f"{type(error).__name__}: {error.strerror or error}"


def _decoded(output: bytes) -> str:
    return output.decode(errors="replace")


def _moment(seconds: float) -> str:
    return datetime.datetime.fromtimestamp(seconds, datetime.UTC).isoformat(
        timespec="microseconds"
    )


def _indented(text: str) -> str:
    return "".join(f"    {line}\n" for line in text.splitlines())
