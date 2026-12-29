import shlex
import sys
from collections.abc import Sequence

import pytest
from invoke import Config, Context

from tasks.shared.streamed_output import WholeCharacterRunner

ARROW = "→".encode()
SPLIT_ARROW = (b"before " + ARROW[:1], ARROW[1:])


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
