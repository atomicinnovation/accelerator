import subprocess
import sys

from tasks.shared.paths import REPO_ROOT
from tasks.shared.workflow_annotations import (
    ANNOTATIONS_FILE_NAME,
    Annotation,
    Severity,
    annotate,
    annotate_or_report,
    annotations_file,
)


def test_an_annotation_is_appended_to_the_annotations_file(tmp_path):
    annotations = tmp_path / "annotations"
    annotations.write_text("::warning title=Earlier::finding\n")

    annotate(
        Annotation(Severity.ERROR, "Stable release v1.0.0", "draft preserved"),
        annotations,
    )

    assert annotations.read_text() == (
        "::warning title=Earlier::finding\n"
        "::error title=Stable release v1.0.0::draft preserved\n"
    )


def test_an_annotation_never_reaches_the_job_log_on_a_runner(capsys, tmp_path):
    annotate(
        Annotation(Severity.WARNING, "Stale cargo cache", "serde recompiled"),
        tmp_path / "annotations",
    )

    output = capsys.readouterr()
    assert "::warning" not in output.out + output.err


def test_an_annotation_escapes_what_would_end_it(tmp_path):
    annotations = tmp_path / "annotations"

    annotate(Annotation(Severity.WARNING, "a: b, c", "50%\nnext"), annotations)

    assert annotations.read_text() == (
        "::warning title=a%3A b%2C c::50%25%0Anext\n"
    )


def test_outside_a_runner_the_annotation_goes_to_stderr(capsys):
    annotate(
        Annotation(Severity.ERROR, "Stable release v1.0.0", "draft preserved"),
        None,
    )

    assert capsys.readouterr().err == (
        "::error title=Stable release v1.0.0::draft preserved\n"
    )


def test_an_annotation_that_cannot_be_written_is_reported_on_stderr(
    capsys, tmp_path
):
    annotate_or_report(
        Annotation(Severity.WARNING, "Stale cargo cache", "serde recompiled"),
        tmp_path / "absent" / "annotations",
    )

    assert capsys.readouterr().err.startswith(
        'could not write the annotation "Stale cargo cache": '
    )


def test_an_annotation_that_can_be_written_is_raised_and_not_reported(
    capsys, tmp_path
):
    annotations = tmp_path / "annotations"

    annotate_or_report(
        Annotation(Severity.WARNING, "Stale cargo cache", "serde recompiled"),
        annotations,
    )

    assert annotations.read_text() == (
        "::warning title=Stale cargo cache::serde recompiled\n"
    )
    assert capsys.readouterr().err == ""


def test_the_annotations_file_is_in_the_runner_temp_directory(tmp_path):
    assert annotations_file({"RUNNER_TEMP": str(tmp_path)}) == (
        tmp_path / ANNOTATIONS_FILE_NAME
    )


def test_there_is_no_annotations_file_outside_a_runner():
    assert annotations_file({}) is None
    assert annotations_file({"RUNNER_TEMP": ""}) is None


def test_annotators_appending_at_once_keep_every_annotation_whole(tmp_path):
    annotations = tmp_path / "annotations"
    annotators = 8
    message = "x" * 100 * 1024
    script = (
        "import sys\n"
        "from pathlib import Path\n"
        "from tasks.shared.workflow_annotations import (\n"
        "    Annotation, Severity, annotate,\n"
        ")\n"
        "for _ in range(4):\n"
        "    annotate(\n"
        "        Annotation(Severity.WARNING, sys.argv[2], sys.argv[3]),\n"
        "        Path(sys.argv[1]),\n"
        "    )\n"
    )

    processes = [
        subprocess.Popen(
            [
                sys.executable,
                "-c",
                script,
                str(annotations),
                f"annotator {annotator}",
                message,
            ],
            cwd=REPO_ROOT,
        )
        for annotator in range(annotators)
    ]
    assert [process.wait() for process in processes] == [0] * annotators

    assert sorted(annotations.read_text().splitlines()) == sorted(
        f"::warning title=annotator {annotator}::{message}"
        for annotator in range(annotators)
        for _ in range(4)
    )
