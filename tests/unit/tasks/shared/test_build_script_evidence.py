import os
from pathlib import Path

import pytest

from tasks.shared.build_script_evidence import (
    BuildScriptEvidence,
    FileEvidence,
    FileStatus,
    ToolOutcome,
    ToolOutput,
    Unreadable,
    examine_build_script,
)

ORIGINAL = "build_script_build-9721a0742c5bb649"


class ToolStubs:
    def __init__(self, directory: Path):
        self.directory = directory
        self.argv_log = directory / "argv.log"
        directory.mkdir()

    def add(self, name: str, body: str, *, executable: bool = True) -> None:
        stub = self.directory / name
        stub.write_text(f"#!/bin/sh\n{body}\n")
        stub.chmod(0o755 if executable else 0o644)

    def answering(self, name: str) -> None:
        self.add(
            name,
            f'echo "{name} $*" >> {self.argv_log}\necho "{name} says hello"',
        )

    def recorded_argvs(self) -> list[str]:
        return self.argv_log.read_text().splitlines()


@pytest.fixture
def stubs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ToolStubs:
    stubs = ToolStubs(tmp_path / "tools")
    for name in ("xxd", "file", "otool", "shasum"):
        stubs.answering(name)
    monkeypatch.setenv("PATH", str(stubs.directory))
    return stubs


@pytest.fixture
def build_directory(tmp_path: Path) -> Path:
    directory = tmp_path / "debug" / "build" / "probe-9721a0742c5bb649"
    directory.mkdir(parents=True)
    (directory / "build-script-build").write_bytes(bytes(16))
    (directory / ORIGINAL).write_bytes(b"\xcf\xfa\xed\xfe")
    (directory / f"{ORIGINAL}.d").write_text("deps")
    return directory


def tool_output(evidence: FileEvidence, command: str) -> ToolOutput:
    [output] = (
        output for output in evidence.tools if output.command == command
    )
    return output


def test_the_evidence_covers_the_script_and_its_original(
    stubs, build_directory
):
    script = build_directory / "build-script-build"

    evidence = examine_build_script(script)

    assert [file.path for file in evidence.files] == [
        script,
        build_directory / ORIGINAL,
    ]
    assert evidence.files[0].status == FileStatus.of(script.stat())
    assert sorted(stubs.recorded_argvs()) == sorted(
        f"{tool} {path}"
        for path in (script, build_directory / ORIGINAL)
        for tool in ("xxd -l 64", "file", "otool -h", "shasum -a 256")
    )
    assert tool_output(evidence.files[0], "xxd -l 64") == ToolOutput(
        "xxd -l 64", ToolOutcome.RAN, "xxd says hello\n"
    )


def test_the_dep_info_file_beside_the_script_is_left_out(
    stubs, build_directory
):
    evidence = examine_build_script(build_directory / "build-script-build")

    assert build_directory / f"{ORIGINAL}.d" not in [
        file.path for file in evidence.files
    ]


def test_a_missing_tool_is_unavailable(stubs, build_directory):
    (stubs.directory / "otool").unlink()

    evidence = examine_build_script(build_directory / "build-script-build")

    assert tool_output(evidence.files[0], "otool -h").outcome is (
        ToolOutcome.UNAVAILABLE
    )


def test_a_tool_without_the_executable_bit_is_unavailable(
    stubs, build_directory
):
    stubs.add("file", "echo never", executable=False)

    evidence = examine_build_script(build_directory / "build-script-build")

    assert tool_output(evidence.files[0], "file").outcome is (
        ToolOutcome.UNAVAILABLE
    )


def test_a_failing_tool_is_failed_with_its_stderr(stubs, build_directory):
    stubs.add("shasum", "echo 'shasum broke' >&2\nexit 3")

    evidence = examine_build_script(build_directory / "build-script-build")

    assert tool_output(evidence.files[0], "shasum -a 256") == ToolOutput(
        "shasum -a 256", ToolOutcome.FAILED, "shasum broke\n"
    )


def test_a_tool_that_overruns_is_timed_out(stubs, build_directory, tmp_path):
    fifo = tmp_path / "nobody-writes-here"
    os.mkfifo(fifo)
    stubs.add("xxd", f"exec /bin/cat {fifo}")

    evidence = examine_build_script(
        build_directory / "build-script-build", timeout_seconds=0.2
    )

    assert tool_output(evidence.files[0], "xxd -l 64").outcome is (
        ToolOutcome.TIMED_OUT
    )


def test_a_tool_that_cannot_be_launched_is_failed(stubs, build_directory):
    zero_bytes = stubs.directory / "file"
    zero_bytes.write_bytes(b"")
    zero_bytes.chmod(0o755)

    evidence = examine_build_script(build_directory / "build-script-build")

    assert tool_output(evidence.files[0], "file").outcome is ToolOutcome.FAILED


def test_a_vanished_script_is_recorded_as_unreadable(stubs, build_directory):
    script = build_directory / "build-script-build"
    script.unlink()

    evidence = examine_build_script(script)

    assert evidence.files[0].path == script
    assert isinstance(evidence.files[0].status, Unreadable)
    assert "FileNotFoundError" in evidence.files[0].status.reason


def test_a_vanished_build_directory_is_recorded_not_raised(stubs, tmp_path):
    script = tmp_path / "gone" / "build-script-build"

    evidence = examine_build_script(script)

    assert [file.path for file in evidence.files] == [script]
    assert evidence.originals_unlisted_because is not None
    assert "FileNotFoundError" in evidence.originals_unlisted_because


def test_undecodable_tool_output_is_kept_with_replacements(
    stubs, build_directory
):
    stubs.add("xxd", r"printf 'bytes \377 here'")

    evidence = examine_build_script(build_directory / "build-script-build")

    assert tool_output(evidence.files[0], "xxd -l 64").text == ("bytes � here")


def test_the_rendered_evidence_shows_each_files_facts():
    born = FileStatus(
        size=441056,
        inode=773275950,
        links=1,
        mode=0o100755,
        modified=1767182400.0,
        changed=1767182401.0,
        born=1767182399.0,
    )
    evidence = BuildScriptEvidence(
        files=(
            FileEvidence(
                path=Path("/t/build-script-build"),
                status=born,
                tools=tuple(
                    ToolOutput(f"tool-{outcome.name}", outcome, f"{outcome}!")
                    for outcome in ToolOutcome
                ),
            ),
            FileEvidence(
                path=Path("/t/build_script_build-1"),
                status=FileStatus(**{**vars(born), "born": None}),
                tools=(),
            ),
            FileEvidence(
                path=Path("/t/gone"),
                status=Unreadable("FileNotFoundError: no such file"),
                tools=(),
            ),
        ),
        originals_unlisted_because="PermissionError: denied",
    )

    rendered = evidence.rendered()

    for fact in (
        "/t/build-script-build",
        "size 441056 bytes",
        "inode 773275950",
        "links 1",
        "mode 0o100755",
        "modified 2025-12-31T12:00:00.000000+00:00",
        "changed 2025-12-31T12:00:01.000000+00:00",
        "born 2025-12-31T11:59:59.000000+00:00",
        "born unknown",
        "/t/gone: unreadable: FileNotFoundError: no such file",
        "originals not listed: PermissionError: denied",
        *(f"tool-{outcome.name} ({outcome})" for outcome in ToolOutcome),
        *(f"{outcome}!" for outcome in ToolOutcome),
    ):
        assert fact in rendered
