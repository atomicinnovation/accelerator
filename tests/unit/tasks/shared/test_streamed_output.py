import io

import pytest

from tests.unit.tasks.shared.split_character_runs import (
    SPLIT_ARROW,
    a_command_writing,
    a_context_running_whole_characters,
    a_terminal_stdout,
)


def test_a_character_split_across_two_reads_is_captured_whole():
    result = a_context_running_whole_characters().run(
        a_command_writing(stdout=SPLIT_ARROW), hide=True, encoding="utf-8"
    )

    assert result.stdout == "before →"


def test_a_character_split_across_two_reads_is_streamed_whole():
    streamed = io.StringIO()

    a_context_running_whole_characters().run(
        a_command_writing(stdout=SPLIT_ARROW),
        hide=False,
        out_stream=streamed,
        encoding="utf-8",
    )

    assert streamed.getvalue() == "before →"


def test_a_character_split_across_two_reads_of_stderr_is_captured_whole():
    result = a_context_running_whole_characters().run(
        a_command_writing(stderr=SPLIT_ARROW), hide=True, encoding="utf-8"
    )

    assert result.stderr == "before →"


def test_a_character_split_across_two_pty_reads_is_captured_whole(
    monkeypatch: pytest.MonkeyPatch,
):
    a_terminal_stdout(monkeypatch)

    result = a_context_running_whole_characters().run(
        a_command_writing(stdout=SPLIT_ARROW),
        hide=True,
        pty=True,
        fallback=False,
        encoding="utf-8",
    )

    assert result.stdout == "before →"
