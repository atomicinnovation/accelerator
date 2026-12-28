"""The build timestamp a release launcher carries.

A window opened at HEAD's commit time tells this build's timestamp apart
from any other timestamp-shaped bytes the launcher holds.
"""

import os
import re
import subprocess
import tempfile
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Self, override

from tasks.shared.cargo_command import JOB_TOKEN_VARIABLES

BUILD_TIMESTAMP = re.compile(
    r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,9})?Z"
)
_BUILD_TIMESTAMP_BYTES = re.compile(BUILD_TIMESTAMP.pattern.encode())
STAMP_CLOCK_SKEW = timedelta(minutes=5)
_VERSION_REPORT_TIMEOUT = timedelta(seconds=30)
_MICROSECOND_DIGITS = 6
_LAUNCHER_START_UP_VARIABLES = frozenset(
    {
        "ACCELERATOR_PLUGIN_ROOT",
        "ACCELERATOR_LOG",
        "ACCELERATOR_RELEASE_BASE_URL",
        "ACCELERATOR_CACHE_TRUSTED_OWNERS",
    }
)


def parse_build_timestamp(text: str) -> datetime | None:
    if not BUILD_TIMESTAMP.fullmatch(text):
        return None
    whole_seconds, _, fraction = text.removesuffix("Z").partition(".")
    microseconds = fraction[:_MICROSECOND_DIGITS] or "0"
    try:
        return datetime.fromisoformat(
            f"{whole_seconds}.{microseconds}"
        ).replace(tzinfo=UTC)
    except ValueError:
        return None


def build_timestamps_in(contents: bytes) -> list[datetime]:
    return [
        stamp
        for match in _BUILD_TIMESTAMP_BYTES.finditer(contents)
        if (stamp := parse_build_timestamp(match.group().decode())) is not None
    ]


@dataclass(frozen=True)
class BuildWindow:
    earliest: datetime
    latest: datetime

    def __post_init__(self) -> None:
        if self.earliest.tzinfo is None or self.latest.tzinfo is None:
            raise ValueError("a build window's bounds need a time zone")

    @classmethod
    def since_commit(cls, committed: datetime, now: datetime) -> Self:
        return cls(committed - STAMP_CLOCK_SKEW, now + STAMP_CLOCK_SKEW)

    def admits(self, stamp: datetime) -> bool:
        return self.earliest <= stamp <= self.latest

    @override
    def __str__(self) -> str:
        return (
            f"between {self.earliest:%Y-%m-%dT%H:%M:%SZ} "
            f"and {self.latest:%Y-%m-%dT%H:%M:%SZ}"
        )


def stamp_refusal_cause(stamp: datetime | None) -> str:
    if stamp is None:
        return (
            "only a release-profile build without VERGEN_IDEMPOTENT or "
            "SOURCE_DATE_EPOCH is stamped with its build time"
        )
    return (
        "the launcher is left from an earlier build, or the committer's "
        "clock runs ahead of the runner's"
    )


@dataclass(frozen=True)
class LauncherVersionReport:
    fields: Mapping[str, str]

    @classmethod
    def read(cls, launcher: Path) -> Self:
        with tempfile.TemporaryDirectory(
            prefix="accelerator-version-report-"
        ) as cache:
            stdout, stderr = _version_output(launcher, Path(cache))
        report = cls(_report_fields(stdout))
        if "built" not in report.fields:
            raise RuntimeError(
                f"launcher {launcher} reported no built line"
                f"{_output(stdout, stderr)}"
            )
        return report

    @property
    def built(self) -> str:
        return self.fields["built"]


def _version_output(launcher: Path, cache: Path) -> tuple[str, str]:
    try:
        result = subprocess.run(
            [str(launcher), "version"],
            capture_output=True,
            text=True,
            check=False,
            cwd=cache,
            env=_isolated_environment(cache),
            timeout=_VERSION_REPORT_TIMEOUT.total_seconds(),
        )
    except subprocess.TimeoutExpired as expired:
        raise RuntimeError(
            f"launcher {launcher} did not report its version within "
            f"{_VERSION_REPORT_TIMEOUT.total_seconds():g} s"
            f"{_output(_text(expired.stdout), _text(expired.stderr))}"
        ) from expired
    if result.returncode != 0:
        raise RuntimeError(
            f"launcher {launcher} version exited {result.returncode}"
            f"{_output(result.stdout, result.stderr)}"
        )
    return result.stdout, result.stderr


def _isolated_environment(cache: Path) -> dict[str, str]:
    withheld = JOB_TOKEN_VARIABLES | _LAUNCHER_START_UP_VARIABLES
    return {
        **{
            name: value
            for name, value in os.environ.items()
            if name not in withheld
        },
        "ACCELERATOR_CACHE_DIR": str(cache),
    }


def _report_fields(stdout: str) -> dict[str, str]:
    _heading, *lines = stdout.splitlines() or [""]
    return {
        name.strip(): value.strip()
        for name, separator, value in (line.partition(":") for line in lines)
        if separator
    }


def _text(output: str | bytes | None) -> str:
    if isinstance(output, bytes):
        return output.decode(errors="replace")
    return output or ""


def _output(stdout: str, stderr: str) -> str:
    return f"\nstdout:\n{stdout}\nstderr:\n{stderr}"
