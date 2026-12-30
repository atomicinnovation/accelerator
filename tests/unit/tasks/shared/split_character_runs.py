import io
import shlex
import sys
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from typing import Literal

import pytest
from invoke import Config, Context
from invoke.runners import Runner

from tasks.shared.streamed_output import WholeCharacterRunner

ARROW = "→".encode()
SPLIT_ARROW = (b"before " + ARROW[:1], ARROW[1:])
CUT_OFF_ARROW = (b"before " + ARROW[:1], ARROW[1:2])


def a_command_writing(
    stdout: Sequence[bytes] = (), stderr: Sequence[bytes] = ()
) -> str:
    script = "import sys, time\n" + "".join(
        f"sys.{stream}.buffer.write(bytes.fromhex('{piece.hex()}'))\n"
        f"sys.{stream}.flush()\n"
        "time.sleep(0.3)\n"
        for stream, pieces in (("stdout", stdout), ("stderr", stderr))
        for piece in pieces
    )
    return shlex.join([sys.executable, "-c", script])


def a_stock_context() -> Context:
    return Context(Config(overrides={"run": {"in_stream": False}}))


def a_context_running_whole_characters() -> Context:
    return Context(
        Config(
            overrides={
                "runners": {"local": WholeCharacterRunner},
                "run": {"in_stream": False},
            }
        )
    )


def a_terminal_stdout(monkeypatch: pytest.MonkeyPatch) -> None:
    # Invoke's pty child sizes its window through sys.stdout.fileno() before
    # it execs, and pytest's capture puts a temporary file behind that fileno.
    monkeypatch.setattr(sys, "stdout", sys.__stdout__)


@dataclass(frozen=True)
class RunOutput:
    captured: str
    streamed: str


@dataclass(frozen=True)
class RunPath:
    stream: Literal["stdout", "stderr"]
    pty: bool = False

    @property
    def stream_option(self) -> Literal["out_stream", "err_stream"]:
        return "out_stream" if self.stream == "stdout" else "err_stream"

    def run(
        self,
        context: Context,
        pieces: Sequence[bytes],
        monkeypatch: pytest.MonkeyPatch,
    ) -> RunOutput:
        if self.pty:
            a_terminal_stdout(monkeypatch)
        streamed = io.StringIO()
        result = context.run(
            a_command_writing(**{self.stream: pieces}),
            hide=False,
            pty=self.pty,
            fallback=False,
            encoding="utf-8",
            **{self.stream_option: streamed},
        )
        return RunOutput(
            captured=getattr(result, self.stream),
            streamed=streamed.getvalue(),
        )


RUN_PATHS = pytest.mark.parametrize(
    "run_path",
    [
        RunPath("stdout"),
        RunPath("stderr"),
        RunPath("stdout", pty=True),
    ],
    ids=["stdout", "stderr", "pty"],
)


def a_utf8_runner(runner: type[Runner] = WholeCharacterRunner) -> Runner:
    utf8_runner = runner(Context())
    utf8_runner.encoding = "utf-8"
    return utf8_runner


def replaying(runner: Runner, reads: Sequence[bytes]) -> Iterator[str]:
    replayed = iter(reads)
    return runner.read_proc_output(lambda _size: next(replayed, b""))


def a_runner_replaying(
    reads: Sequence[bytes],
    runner: type[Runner] = WholeCharacterRunner,
) -> Iterator[str]:
    return replaying(a_utf8_runner(runner), reads)
