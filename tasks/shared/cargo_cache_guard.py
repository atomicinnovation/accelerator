"""The guard that catches an exact cargo cache hit that still recompiles."""

import dataclasses
import re
from collections.abc import Mapping
from enum import StrEnum
from typing import override

from tasks.shared.cache_entries import (
    MAIN_REF,
    IncompleteCacheStateError,
    InvalidCachePrefixError,
)
from tasks.shared.cache_pins import RUST_CACHE_JOBS

RUST_CACHE_PREFIX_KEY = "v0-rust"
RUST_CACHE_OS: Mapping[str, str] = {
    "Linux": "Linux",
    "macOS": "Darwin",
    "Windows": "Windows_NT",
}
RUST_CACHE_ARCH: Mapping[str, str] = {
    "X64": "x64",
    "ARM64": "arm64",
    "X86": "ia32",
    "ARM": "arm",
}
RELEASE_PATH_JOBS = frozenset({"prerelease", "release"})
_KEY_INPUT = re.compile(r"[0-9a-f]{64}(?:-[A-Za-z0-9.+_-]+)?")


class JobClass(StrEnum):
    TEST_OR_CHECK = "test or check"
    RELEASE_PATH = "release path"


@dataclasses.dataclass(frozen=True)
class JobCachePrefix:
    key_input: str
    job: str
    runner_os: str
    runner_arch: str
    shared_key: str | None = None

    @override
    def __str__(self) -> str:
        if self.shared_key is not None:
            leading = (self.shared_key,)
        else:
            leading = (*((self.key_input,) if self.key_input else ()), self.job)
        segments = (
            RUST_CACHE_PREFIX_KEY,
            *leading,
            self.runner_os,
            self.runner_arch,
        )
        return "-".join(segments) + "-"

    def validate(self) -> None:
        if self.shared_key is not None:
            valid = bool(_KEY_INPUT.fullmatch(self.shared_key))
        else:
            valid = bool(_KEY_INPUT.fullmatch(self.key_input)) and (
                self.job in RUST_CACHE_JOBS
            )
        valid = (
            valid
            and self.runner_os in RUST_CACHE_OS.values()
            and self.runner_arch in RUST_CACHE_ARCH.values()
        )
        if not valid:
            raise InvalidCachePrefixError(
                f"{self} is not a job cache prefix the guard can build"
            )


@dataclasses.dataclass(frozen=True)
class CacheState:
    exact_hit: bool
    prefix: JobCachePrefix
    on_main: bool
    job_class: JobClass

    @classmethod
    def from_environment(cls, environ: Mapping[str, str]) -> CacheState | None:
        hit = environ.get("ACCELERATOR_RUST_CACHE_HIT")
        if hit is None:
            return None
        shared_key = environ.get("ACCELERATOR_RUST_CACHE_SHARED_KEY") or None
        key_input = environ.get("ACCELERATOR_RUST_CACHE_KEY", "")
        job = environ.get("GITHUB_JOB", "")
        runner_os = RUST_CACHE_OS.get(environ.get("RUNNER_OS", ""))
        runner_arch = RUST_CACHE_ARCH.get(environ.get("RUNNER_ARCH", ""))
        problems = [
            problem
            for problem, present in (
                (
                    "ACCELERATOR_RUST_CACHE_KEY is empty or unset",
                    bool(shared_key or key_input),
                ),
                (
                    "GITHUB_JOB is not a job with a rust-cache step",
                    job in RUST_CACHE_JOBS,
                ),
                ("RUNNER_OS is unset or unknown", runner_os is not None),
                ("RUNNER_ARCH is unset or unknown", runner_arch is not None),
            )
            if not present
        ]
        if problems or runner_os is None or runner_arch is None:
            raise IncompleteCacheStateError("; ".join(problems))
        return cls(
            exact_hit=hit == "true",
            prefix=JobCachePrefix(
                key_input, job, runner_os, runner_arch, shared_key
            ),
            on_main=environ.get("GITHUB_REF") == MAIN_REF,
            job_class=(
                JobClass.RELEASE_PATH
                if job in RELEASE_PATH_JOBS
                else JobClass.TEST_OR_CHECK
            ),
        )
