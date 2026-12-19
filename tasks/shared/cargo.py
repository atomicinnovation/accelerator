"""The one way a task runs a compiling cargo call."""

import contextlib
import functools
import io
import os
import shlex
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import TextIO, override

from invoke import Context, Exit, Result, UnexpectedExit

from tasks.shared.cargo_cache_guard import (
    CacheGuard,
    GuardedBuild,
    StaleCacheEntryError,
)
from tasks.shared.cargo_command import (
    CargoCommand,
    MessageFormat,
    cargo_environment,
    cargo_message,
)

MESSAGE_FORMATS: Mapping[tuple[str, ...], MessageFormat] = {
    ("build",): MessageFormat.CARGO,
    ("check",): MessageFormat.CARGO,
    ("clippy",): MessageFormat.CARGO,
    ("test",): MessageFormat.CARGO,
    ("zigbuild",): MessageFormat.CARGO,
    ("pup",): MessageFormat.CARGO,
    ("nextest", "run"): MessageFormat.FORWARDED,
    ("llvm-cov", "nextest"): MessageFormat.FORWARDED,
}

UNGUARDED_CALLS: Mapping[tuple[str, ...], str] = {
    ("nextest", "list"): (
        "its stdout must be the one JSON document nextest prints for the "
        "listing, so cargo's messages cannot share it"
    ),
    ("public-api",): (
        "its stdout is the rendered API compared byte for byte with the "
        "snapshot, and it passes no message format to its rustdoc build"
    ),
}

_STDOUT_HIDDEN = (True, "out", "stdout", "both")


class UnknownCargoCallError(Exception):
    pass


class HumanReadableEcho(io.TextIOBase):
    """Echo a build's stdout line by line, leaving out cargo's messages."""

    def __init__(self, sink: TextIO) -> None:
        super().__init__()
        self._sink = sink
        self._partial = ""

    @override
    def write(self, s: str, /) -> int:
        *complete, self._partial = (self._partial + s).split("\n")
        for line in complete:
            if cargo_message(line) is None:
                self._sink.write(f"{line}\n")
        self._sink.flush()
        return len(s)

    def finish(self) -> None:
        if self._partial and cargo_message(self._partial) is None:
            self._sink.write(self._partial)
            self._sink.flush()
        self._partial = ""


@functools.cache
def default_guard() -> CacheGuard | None:
    return CacheGuard.for_ci(os.environ)


def run_cargo(
    context: Context,
    command: CargoCommand,
    *,
    inherited: Mapping[str, str] | None = None,
    environment: Mapping[str, str] | None = None,
    cwd: Path | None = None,
    pty: bool = False,
    hide: bool | str | None = None,
    warn: bool = False,
    guard: CacheGuard | None = None,
) -> Result:
    effective_environment = cargo_environment(
        os.environ if inherited is None else inherited, environment or {}
    )
    working_directory = cwd or Path.cwd()
    directory = (
        context.cd(str(cwd)) if cwd is not None else contextlib.nullcontext()
    )
    if command.subcommand in UNGUARDED_CALLS:
        with directory:
            return context.run(
                shlex.join(command.argv()),
                env=effective_environment,
                replace_env=True,
                pty=pty,
                hide=hide,
                warn=warn,
            )
    message_format = MESSAGE_FORMATS.get(command.subcommand)
    if message_format is None:
        raise UnknownCargoCallError(
            f"cargo {' '.join(command.subcommand)} is neither a guarded nor "
            "a reviewed unguarded call"
        )
    guarded = command.with_message_format(message_format)
    effective_environment = {
        **effective_environment,
        "RUSTFLAGS": "--cfg cargo_cache_guard_probe",
    }
    echo = None if hide in _STDOUT_HIDDEN else HumanReadableEcho(sys.stdout)
    with directory:
        result = context.run(
            shlex.join(guarded.argv()),
            env=effective_environment,
            replace_env=True,
            pty=pty,
            hide=hide,
            warn=True,
            **({"out_stream": echo} if echo else {}),
        )
    if echo:
        echo.finish()
    _inspect(
        guard or default_guard(),
        GuardedBuild(
            command=guarded,
            environment=effective_environment,
            target_directory=guarded.target_directory(
                effective_environment, working_directory
            ),
            output=result.stdout,
            succeeded=result.ok,
        ),
    )
    if result.failed and not warn:
        raise UnexpectedExit(result)
    return result


def _inspect(guard: CacheGuard | None, build: GuardedBuild) -> None:
    if guard is None:
        return
    try:
        guard.inspect(build)
    except StaleCacheEntryError as stale:
        raise Exit(str(stale), code=1) from stale
