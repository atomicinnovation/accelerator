import os
from pathlib import Path

import pytest
from invoke import Exit, Result, UnexpectedExit

from tasks.shared import build_script_retry
from tasks.shared.build_script_evidence import (
    BuildScriptEvidence,
    FileEvidence,
    Unreadable,
)
from tasks.shared.build_script_retry import (
    PERSISTED_ANNOTATION_TITLE,
    RETRY_ANNOTATION_TITLE,
    run_cargo_retrying_an_unexecutable_build_script,
)
from tasks.shared.cargo_cache_guard import StaleCacheEntryError
from tasks.shared.cargo_command import CargoCommand
from tasks.shared.workflow_annotations import annotations_file
from tests.support.cache_guards import RecordingGuard
from tests.support.cargo_build_script_failures import (
    A_COMPILE_ERROR,
    NEAR_MISSES,
    PROBE,
    PROBE_BUILD_SCRIPT,
    UNEXECUTABLE_PROBE_BUILD_SCRIPT,
    UNEXECUTABLE_VISUALISER_BUILD_SCRIPT,
    VISUALISER_BUILD_SCRIPT,
    failed_build_script,
    the_shell_could_not_execute,
)
from tests.unit.tasks.recording_context import RecordingContext

COMMAND = CargoCommand(("build",), ("--features", "dev-frontend"))
SUCCEEDED = Result(stdout="", stderr="", exited=0)
UNEXECUTABLE = Result(
    stdout="", stderr=UNEXECUTABLE_VISUALISER_BUILD_SCRIPT, exited=101
)
COMPILE_ERROR = Result(stdout="", stderr=A_COMPILE_ERROR, exited=101)
EVIDENCE_MARKER = "the bytes read back as zeros"


class RecordingExamination:
    def __init__(
        self,
        fault: Exception | None = None,
        watching: RecordingContext | None = None,
    ):
        self.examined: list[Path] = []
        self.cargo_calls_already_run: list[int] = []
        self.fault = fault
        self.watching = watching

    def __call__(self, path: Path) -> BuildScriptEvidence:
        self.examined.append(path)
        if self.watching:
            self.cargo_calls_already_run.append(len(self.watching.calls))
        if self.fault:
            raise self.fault
        return BuildScriptEvidence(
            files=(
                FileEvidence(
                    path=path, status=Unreadable(EVIDENCE_MARKER), tools=()
                ),
            ),
            originals_unlisted_because=None,
        )


@pytest.fixture
def examination() -> RecordingExamination:
    return RecordingExamination()


def retrying(context, examination, **options) -> Result:
    return run_cargo_retrying_an_unexecutable_build_script(
        context,
        COMMAND,
        examination=examination,
        guard=options.pop("guard", RecordingGuard()),
        **options,
    )


def annotations() -> str:
    path = annotations_file(os.environ)
    return path.read_text() if path and path.exists() else ""


def test_a_build_that_succeeds_is_run_once_and_examines_nothing(examination):
    context = RecordingContext.replaying(SUCCEEDED)

    result = retrying(context, examination)

    assert result.ok
    assert len(context.calls) == 1
    assert examination.examined == []


def test_a_build_failing_on_the_signature_is_retried_once_and_succeeds(
    examination, capsys
):
    context = RecordingContext.replaying(UNEXECUTABLE, SUCCEEDED)

    result = retrying(context, examination)

    assert result.ok
    first, second = context.argvs
    assert first == second
    assert examination.examined == [Path(VISUALISER_BUILD_SCRIPT)]
    printed = capsys.readouterr().err
    assert EVIDENCE_MARKER in printed
    assert printed.count("Retrying:") == 1
    assert "accelerator-visualiser" in printed
    raised = annotations()
    assert raised.count("::warning ") == 1
    assert RETRY_ANNOTATION_TITLE in raised
    assert "accelerator-visualiser" in raised
    assert VISUALISER_BUILD_SCRIPT in raised
    assert PERSISTED_ANNOTATION_TITLE not in raised


def test_the_build_script_is_examined_before_the_retry_runs():
    context = RecordingContext.replaying(UNEXECUTABLE, SUCCEEDED)
    examination = RecordingExamination(watching=context)

    retrying(context, examination)

    assert examination.cargo_calls_already_run == [1]


def test_a_retry_that_fails_again_on_the_signature_fails(examination):
    second_failure = Result(
        stdout="", stderr=UNEXECUTABLE_VISUALISER_BUILD_SCRIPT, exited=101
    )
    context = RecordingContext.replaying(UNEXECUTABLE, second_failure)

    with pytest.raises(UnexpectedExit) as failure:
        retrying(context, examination)

    assert failure.value.result is second_failure
    assert len(context.calls) == 2
    assert len(examination.examined) == 1
    raised = annotations()
    assert raised.count(RETRY_ANNOTATION_TITLE) == 1
    assert raised.count(f"::error title={PERSISTED_ANNOTATION_TITLE}") == 1


def test_a_signature_persisting_on_another_build_script_names_that_one(
    examination,
):
    context = RecordingContext.replaying(
        UNEXECUTABLE,
        Result(stdout="", stderr=UNEXECUTABLE_PROBE_BUILD_SCRIPT, exited=101),
    )

    with pytest.raises(UnexpectedExit):
        retrying(context, examination)

    [persisted] = (
        line
        for line in annotations().splitlines()
        if PERSISTED_ANNOTATION_TITLE in line
    )
    assert PROBE_BUILD_SCRIPT in persisted
    assert VISUALISER_BUILD_SCRIPT not in persisted


def test_a_retry_that_fails_otherwise_fails(examination):
    context = RecordingContext.replaying(UNEXECUTABLE, COMPILE_ERROR)

    with pytest.raises(UnexpectedExit) as failure:
        retrying(context, examination)

    assert failure.value.result is COMPILE_ERROR
    assert len(context.calls) == 2
    assert len(examination.examined) == 1
    assert PERSISTED_ANNOTATION_TITLE not in annotations()


@pytest.mark.parametrize("stderr", NEAR_MISSES.values(), ids=NEAR_MISSES.keys())
def test_a_build_failing_otherwise_is_never_retried(examination, stderr):
    failed = Result(stdout="", stderr=stderr, exited=101)
    context = RecordingContext.replaying(failed)

    with pytest.raises(UnexpectedExit) as failure:
        retrying(context, examination)

    assert failure.value.result is failed
    assert len(context.calls) == 1
    assert examination.examined == []
    assert annotations() == ""


def test_the_cache_guard_inspects_both_attempts(examination):
    guard = RecordingGuard()
    context = RecordingContext.replaying(UNEXECUTABLE, SUCCEEDED)

    retrying(context, examination, guard=guard)

    assert [build.succeeded for build in guard.builds] == [False, True]


def test_a_cache_guard_stop_on_the_first_attempt_is_not_retried(examination):
    guard = RecordingGuard(fault=StaleCacheEntryError("stale"))
    context = RecordingContext.replaying(UNEXECUTABLE)

    with pytest.raises(Exit):
        retrying(context, examination, guard=guard)

    assert len(context.calls) == 1
    assert examination.examined == []


def test_the_options_reach_run_cargo(examination, tmp_path):
    guard = RecordingGuard()
    context = RecordingContext.replaying(UNEXECUTABLE, SUCCEEDED)

    retrying(
        context,
        examination,
        guard=guard,
        environment={"PROBE_RUN": "1"},
        cwd=tmp_path,
        hide="out",
    )

    for _, cwd, options in context.calls:
        assert cwd == str(tmp_path)
        assert options["env"]["PROBE_RUN"] == "1"
        assert options["hide"] == "out"
    assert len(guard.builds) == 2


def test_an_annotation_that_cannot_be_written_still_gives_exactly_one_retry(
    examination, monkeypatch, capsys
):
    def refuse(*_):
        raise PermissionError("annotations file is read-only")

    monkeypatch.setattr(build_script_retry, "annotate", refuse)
    context = RecordingContext.replaying(UNEXECUTABLE, SUCCEEDED)

    result = retrying(context, examination)

    assert result.ok
    assert len(context.calls) == 2
    printed = capsys.readouterr().err
    assert "Retrying:" in printed
    assert (
        f'could not write the annotation "{RETRY_ANNOTATION_TITLE}": '
        "annotations file is read-only"
    ) in printed


def test_an_examination_that_raises_still_gives_exactly_one_retry(capsys):
    examination = RecordingExamination(fault=ValueError("rendering broke"))
    context = RecordingContext.replaying(UNEXECUTABLE, SUCCEEDED)

    result = retrying(context, examination)

    assert result.ok
    assert len(context.calls) == 2
    assert "evidence unavailable: ValueError: rendering broke" in (
        capsys.readouterr().err
    )


def test_the_examination_defaults_to_examining_the_build_script(
    tmp_path, capsys
):
    script = (
        tmp_path
        / "target/debug/build/probe-0123456789abcdef"
        / "build-script-build"
    )
    script.parent.mkdir(parents=True)
    script.write_bytes(bytes(16))
    unexecutable = failed_build_script(
        PROBE,
        str(script),
        "exit status: 126",
        the_shell_could_not_execute(str(script)),
    )
    context = RecordingContext.replaying(
        Result(stdout="", stderr=unexecutable, exited=101), SUCCEEDED
    )

    run_cargo_retrying_an_unexecutable_build_script(
        context, COMMAND, guard=RecordingGuard()
    )

    assert f"{script}\n  size 16 bytes" in capsys.readouterr().err
