"""Workflow commands a task raises as annotations on the job.

A workflow command only becomes an annotation at the start of a log line, and
mise prefixes every line a task prints with the task's name, so on a runner
the commands go to a file the job's final step prints unprefixed.
"""

import dataclasses
import fcntl
import sys
from collections.abc import Mapping
from enum import StrEnum
from pathlib import Path

ANNOTATIONS_FILE_NAME = "workflow-annotations"


class Severity(StrEnum):
    ERROR = "error"
    WARNING = "warning"


@dataclasses.dataclass(frozen=True)
class Annotation:
    severity: Severity
    title: str
    message: str

    def workflow_command(self) -> str:
        return (
            f"::{self.severity} title={_escaped_property(self.title)}::"
            f"{_escaped_data(self.message)}\n"
        )


def annotations_file(environ: Mapping[str, str]) -> Path | None:
    runner_temp = environ.get("RUNNER_TEMP")
    return Path(runner_temp) / ANNOTATIONS_FILE_NAME if runner_temp else None


def annotate(annotation: Annotation, annotations: Path | None) -> None:
    command = annotation.workflow_command()
    if annotations is None:
        print(command, end="", file=sys.stderr, flush=True)
        return
    with annotations.open("a") as file:
        fcntl.flock(file, fcntl.LOCK_EX)
        file.write(command)


def annotate_or_report(
    annotation: Annotation, annotations: Path | None
) -> None:
    try:
        annotate(annotation, annotations)
    except OSError as error:
        print(
            f'could not write the annotation "{annotation.title}": {error}',
            file=sys.stderr,
            flush=True,
        )


def _escaped_data(text: str) -> str:
    return text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def _escaped_property(text: str) -> str:
    return _escaped_data(text).replace(":", "%3A").replace(",", "%2C")
