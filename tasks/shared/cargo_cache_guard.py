"""The guard that catches an exact cargo cache hit that still recompiles."""

import dataclasses
import fcntl
import hashlib
import re
import shlex
import subprocess
import sys
from collections.abc import Callable, Mapping
from enum import StrEnum
from pathlib import Path
from typing import override

from tasks.shared.cache_entries import (
    MAIN_REF,
    CacheDeletionError,
    CacheEntries,
    CacheEntry,
    CacheGuardFaultError,
    DependencyGraphUnavailableError,
    IncompleteCacheStateError,
    InvalidCachePrefixError,
    MissingJobTokenError,
    UnreadableBuildOutputError,
)
from tasks.shared.cache_pins import RUST_CACHE_JOBS
from tasks.shared.cargo_command import CargoCommand, cargo_message
from tasks.shared.cargo_metadata import DependencyGraph, resolved_dependencies
from tasks.shared.github_actions_cache import GhActionsCache
from tasks.shared.paths import CLI_DIR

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
CACHED_TARGET_DIRECTORIES = (CLI_DIR / "target", CLI_DIR / ".pup")
THIRD_PARTY_SOURCES = ("registry+", "git+", "sparse+")
PATH_SOURCE = "path+"
CRATES_NAMED_IN_A_FINDING = 20
STALE_ENTRY_TITLE = "Stale cargo cache entry"
GUARD_FAULT_TITLE = "Cargo cache guard fault"
ANNOTATIONS_FILE_NAME = "cargo-cache-guard-annotations"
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


@dataclasses.dataclass(frozen=True)
class GuardedBuild:
    command: CargoCommand
    environment: Mapping[str, str]
    target_directory: Path
    output: str
    succeeded: bool


@dataclasses.dataclass(frozen=True)
class RecompiledCrates:
    package_ids: tuple[str, ...]

    @classmethod
    def from_build(
        cls, messages: str, dependencies: Callable[[], DependencyGraph]
    ) -> RecompiledCrates:
        artefacts = [
            message
            for line in messages.splitlines()
            if (message := cargo_message(line))
            and message.get("reason") == "compiler-artifact"
        ]
        if not artefacts:
            raise UnreadableBuildOutputError(
                "the build printed no compiler-artifact message"
            )
        rebuilt = list(
            dict.fromkeys(
                str(artefact["package_id"])
                for artefact in artefacts
                if artefact.get("fresh") is False
            )
        )
        third_party = [p for p in rebuilt if p.startswith(THIRD_PARTY_SOURCES)]
        if not third_party:
            return cls(())
        rebuilt_paths = [p for p in rebuilt if p.startswith(PATH_SOURCE)]
        above_rebuilt_paths = dependencies().dependents_of(rebuilt_paths)
        return cls(
            tuple(p for p in third_party if p not in above_rebuilt_paths)
        )

    def condensed(self) -> str:
        named = ", ".join(
            _crate_name(package_id)
            for package_id in self.package_ids[:CRATES_NAMED_IN_A_FINDING]
        )
        unnamed = len(self.package_ids) - CRATES_NAMED_IN_A_FINDING
        return f"{named} and {unnamed} more" if unnamed > 0 else named


def _crate_name(package_id: str) -> str:
    url, _, name_and_version = package_id.partition("#")
    if "@" in name_and_version:
        return name_and_version
    url_name = url.partition("?")[0].rstrip("/").rpartition("/")[2]
    return f"{url_name}@{name_and_version}"


class Verdict(StrEnum):
    NOTHING = "nothing"
    WARN = "warn"
    FAIL_AND_DELETE = "fail and delete"
    DELETE_AND_WARN = "delete and warn"


def verdict(state: CacheState, recompiled: RecompiledCrates) -> Verdict:
    if not (state.exact_hit and recompiled.package_ids):
        return Verdict.NOTHING
    if not state.on_main:
        return Verdict.WARN
    if state.job_class is JobClass.TEST_OR_CHECK:
        return Verdict.FAIL_AND_DELETE
    return Verdict.DELETE_AND_WARN


class StaleCacheEntryError(Exception):
    pass


class JobReport:
    """Reports the guard's findings to the job.

    A workflow command only becomes an annotation at the start of a log line,
    and mise prefixes every line a task prints with the task's name, so the
    commands go to a file a final step of the job prints unprefixed.
    """

    def __init__(self, summary: Path | None, annotations: Path | None) -> None:
        self._summary = summary
        self._annotations = annotations

    @classmethod
    def from_environment(cls, environ: Mapping[str, str]) -> JobReport:
        runner_temp = _path_or_none(environ.get("RUNNER_TEMP"))
        return cls(
            _path_or_none(environ.get("GITHUB_STEP_SUMMARY")),
            runner_temp / ANNOTATIONS_FILE_NAME if runner_temp else None,
        )

    def log(self, message: str) -> None:
        print(f"cargo cache guard: {message}", flush=True)

    def warning(self, title: str, message: str) -> None:
        self._annotate("warning", title, message)

    def error(self, title: str, message: str) -> None:
        self._annotate("error", title, message)

    def _annotate(self, level: str, title: str, message: str) -> None:
        command = (
            f"::{level} title={_escaped_property(title)}::"
            f"{_escaped_data(message)}\n"
        )
        if self._annotations is None:
            print(command, end="", file=sys.stderr, flush=True)
        else:
            self.log(f"{level}: {title}: {message}")
            _append_whole(self._annotations, command)
        if self._summary is not None:
            with self._summary.open("a") as summary:
                summary.write(f"- **{title}**: {message}\n")


def _append_whole(path: Path, line: str) -> None:
    with path.open("a") as file:
        fcntl.flock(file, fcntl.LOCK_EX)
        file.write(line)


def _escaped_data(text: str) -> str:
    return text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def _escaped_property(text: str) -> str:
    return _escaped_data(text).replace(":", "%3A").replace(",", "%2C")


class CountMemoisedEntries:
    def __init__(
        self, entries: CacheEntries, marker_directory: Path | None
    ) -> None:
        self._entries = entries
        self._marker_directory = marker_directory

    def count_on_main(self, prefix: str) -> int:
        if self._marker_directory is None:
            return self._entries.count_on_main(prefix)
        digest = hashlib.sha256(prefix.encode()).hexdigest()[:16]
        marker = self._marker_directory / f"cargo-cache-guard-count-{digest}"
        if marker.exists():
            return int(marker.read_text())
        count = self._entries.count_on_main(prefix)
        marker.write_text(str(count))
        return count

    def on_main(self, prefix: str) -> list[CacheEntry]:
        return self._entries.on_main(prefix)

    def delete(self, entry: CacheEntry) -> None:
        self._entries.delete(entry)


_UNAUTHENTICATED_MAIN_RUN = "GH_TOKEN is unset on a main run"


class EntriesWithoutJobToken:
    def count_on_main(self, prefix: str) -> int:
        raise MissingJobTokenError(_UNAUTHENTICATED_MAIN_RUN)

    def on_main(self, prefix: str) -> list[CacheEntry]:
        raise MissingJobTokenError(_UNAUTHENTICATED_MAIN_RUN)

    def delete(self, entry: CacheEntry) -> None:
        raise MissingJobTokenError(_UNAUTHENTICATED_MAIN_RUN)


def load_dependency_graph() -> DependencyGraph:
    try:
        return resolved_dependencies()
    except subprocess.CalledProcessError as error:
        raise DependencyGraphUnavailableError(
            f"cargo metadata failed: {(error.stderr or '').strip()}"
        ) from error


@dataclasses.dataclass(frozen=True)
class _Deletion:
    deleted: tuple[CacheEntry, ...]
    undeleted: tuple[CacheEntry, ...]

    def outcome(self) -> str:
        deleted = ", ".join(e.key for e in self.deleted) or "no entries"
        outcome = f"Deleted {deleted} from {MAIN_REF}."
        if self.undeleted:
            undeleted = ", ".join(e.key for e in self.undeleted)
            outcome += f" The guard could not delete {undeleted}."
        return outcome


class CacheGuard:
    def __init__(
        self,
        state: CacheState,
        entries: CacheEntries,
        report: JobReport,
        dependencies: Callable[[], DependencyGraph],
    ) -> None:
        self._state = state
        self._entries = entries
        self._report = report
        self._dependencies = dependencies
        self._graph: DependencyGraph | None = None

    @classmethod
    def for_ci(cls, environ: Mapping[str, str]) -> CacheGuard | None:
        report = JobReport.from_environment(environ)
        try:
            state = CacheState.from_environment(environ)
        except IncompleteCacheStateError as fault:
            report.warning(GUARD_FAULT_TITLE, _fault_line(fault))
            return None
        if state is None:
            return None
        entries = (
            GhActionsCache()
            if environ.get("GH_TOKEN")
            else EntriesWithoutJobToken()
        )
        return cls(
            state,
            CountMemoisedEntries(
                entries, _path_or_none(environ.get("RUNNER_TEMP"))
            ),
            report,
            load_dependency_graph,
        )

    def inspect(self, build: GuardedBuild) -> None:
        if not _in_a_cached_directory(build.target_directory):
            return
        prefix = str(self._state.prefix)
        try:
            self._report.log(f"job cache prefix {prefix}")
            if self._state.on_main:
                count = self._entries.count_on_main(prefix)
                self._report.log(
                    f"{count} entries on {MAIN_REF} under {prefix}"
                )
            if not self._state.exact_hit:
                return
            recompiled = self._recompiled(build)
            self._act_on(verdict(self._state, recompiled), recompiled)
        except CacheGuardFaultError as fault:
            self._report.warning(
                GUARD_FAULT_TITLE,
                f"{_fault_line(fault)}; prefix {prefix}; "
                f"command {shlex.join(build.command.argv())}",
            )

    def _recompiled(self, build: GuardedBuild) -> RecompiledCrates:
        try:
            return RecompiledCrates.from_build(
                build.output, self._dependency_graph
            )
        except UnreadableBuildOutputError:
            if build.succeeded:
                raise
            return RecompiledCrates(())

    def _dependency_graph(self) -> DependencyGraph:
        if self._graph is None:
            self._graph = self._dependencies()
        return self._graph

    def _act_on(self, action: Verdict, recompiled: RecompiledCrates) -> None:
        if action is Verdict.NOTHING:
            return
        self._report.log(
            "recompiled third-party crates: "
            + ", ".join(recompiled.package_ids)
        )
        finding = (
            f"An exact cache hit on {self._state.prefix} recompiled "
            f"{len(recompiled.package_ids)} third-party crates: "
            f"{recompiled.condensed()}."
        )
        match action:
            case Verdict.NOTHING:
                return
            case Verdict.WARN:
                self._report.warning(
                    STALE_ENTRY_TITLE,
                    f"{finding} On {MAIN_REF} this fails a test or check job "
                    "and deletes the job's entries.",
                )
            case Verdict.FAIL_AND_DELETE:
                message = f"{finding} {self._delete_main_entries().outcome()}"
                self._report.error(STALE_ENTRY_TITLE, message)
                raise StaleCacheEntryError(message)
            case Verdict.DELETE_AND_WARN:
                self._report.warning(
                    STALE_ENTRY_TITLE,
                    f"{finding} {self._delete_main_entries().outcome()} "
                    "prepare builds a newer HEAD than the checkout rust-cache "
                    "keyed, so a dependency bump merged in between can cause "
                    "this recompile.",
                )

    def _delete_main_entries(self) -> _Deletion:
        self._state.prefix.validate()
        prefix = str(self._state.prefix)
        deleted: list[CacheEntry] = []
        undeleted: list[CacheEntry] = []
        for entry in self._entries.on_main(prefix):
            if not entry.is_on_main_under(prefix):
                continue
            try:
                self._entries.delete(entry)
            except CacheDeletionError:
                undeleted.append(entry)
            else:
                deleted.append(entry)
        return _Deletion(tuple(deleted), tuple(undeleted))


def _in_a_cached_directory(target_directory: Path) -> bool:
    resolved = target_directory.resolve()
    return any(
        resolved.is_relative_to(cached.resolve())
        for cached in CACHED_TARGET_DIRECTORIES
    )


def _fault_line(fault: CacheGuardFaultError) -> str:
    return f"{type(fault).__name__}: {fault}"


def _path_or_none(value: str | None) -> Path | None:
    return Path(value) if value else None
