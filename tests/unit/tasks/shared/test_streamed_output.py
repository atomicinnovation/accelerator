import io

import pytest

from tests.unit.tasks.shared.split_character_runs import (
    CUT_OFF_ARROW,
    RUN_PATHS,
    SPLIT_ARROW,
    RunOutput,
    RunPath,
    a_command_writing,
    a_context_running_whole_characters,
    a_runner_replaying,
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


@RUN_PATHS
def test_a_character_cut_off_by_the_end_of_the_stream_is_one_replacement(
    run_path: RunPath, monkeypatch: pytest.MonkeyPatch
):
    output = run_path.run(
        a_context_running_whole_characters(), CUT_OFF_ARROW, monkeypatch
    )

    assert output == RunOutput(
        captured="before \ufffd", streamed="before \ufffd"
    )


def test_a_read_holding_only_part_of_a_character_yields_no_text():
    pieces = a_runner_replaying([b"\xe2", b"\x86", b"\x92", b""])

    assert list(pieces) == ["→"]
