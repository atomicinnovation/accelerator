import io

import pytest
from invoke.runners import Local

from tests.unit.tasks.shared.split_character_runs import (
    CUT_OFF_ARROW,
    RUN_PATHS,
    SPLIT_ARROW,
    RunOutput,
    RunPath,
    a_command_writing,
    a_context_running_whole_characters,
    a_runner_replaying,
    a_stock_context,
    a_terminal_stdout,
    a_utf8_runner,
    replaying,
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


def test_one_command_splitting_a_character_on_both_streams_keeps_each_whole():
    result = a_context_running_whole_characters().run(
        a_command_writing(stdout=SPLIT_ARROW, stderr=SPLIT_ARROW),
        hide=True,
        encoding="utf-8",
    )

    assert (result.stdout, result.stderr) == ("before →", "before →")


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


def test_each_stream_keeps_its_own_partial_character():
    runner = a_utf8_runner()
    stdout = replaying(runner, [b"a\xe2", b"\x86\x92", b""])
    stderr = replaying(runner, [b"b\xe2", b"\x9c\x93", b""])

    interleaved = [next(stdout), next(stderr), next(stdout), next(stderr)]

    assert interleaved == ["a", "b", "→", "✓"]


def test_invalid_bytes_decode_as_a_whole_buffer_decode_would():
    pieces = (b"before \xe2", b"A after \xff\xfe")

    result = a_context_running_whole_characters().run(
        a_command_writing(stdout=pieces), hide=True, encoding="utf-8"
    )

    assert result.stdout == b"".join(pieces).decode("utf-8", "replace")


def test_output_is_decoded_in_the_encoding_the_run_names():
    result = a_context_running_whole_characters().run(
        a_command_writing(stdout=(b"caf", b"\xe9")),
        hide=True,
        encoding="latin-1",
    )

    assert result.stdout == "café"


def test_the_stock_runner_breaks_a_character_split_across_two_reads():
    pieces = a_runner_replaying(
        [b"before \xe2", b"\x86\x92", b""], runner=Local
    )

    assert "".join(pieces) == "before \ufffd\ufffd\ufffd"


@RUN_PATHS
def test_the_stock_runner_breaks_a_split_character_on_every_run_path(
    run_path: RunPath, monkeypatch: pytest.MonkeyPatch
):
    output = run_path.run(a_stock_context(), SPLIT_ARROW, monkeypatch)

    broken = "before \ufffd\ufffd\ufffd"
    assert output == RunOutput(captured=broken, streamed=broken)


@RUN_PATHS
def test_the_stock_runner_breaks_a_cut_off_character_on_every_run_path(
    run_path: RunPath, monkeypatch: pytest.MonkeyPatch
):
    output = run_path.run(a_stock_context(), CUT_OFF_ARROW, monkeypatch)

    broken = "before \ufffd\ufffd"
    assert output == RunOutput(captured=broken, streamed=broken)


def test_the_stock_runner_breaks_a_character_split_on_both_streams():
    result = a_stock_context().run(
        a_command_writing(stdout=SPLIT_ARROW, stderr=SPLIT_ARROW),
        hide=True,
        encoding="utf-8",
    )

    broken = "before \ufffd\ufffd\ufffd"
    assert (result.stdout, result.stderr) == (broken, broken)
