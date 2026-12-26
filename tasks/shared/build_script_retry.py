"""A dev build retried once when cargo could not execute a build script.

Before the retry the build script's evidence goes to the step's log: an
annotation reaches only the job's summary on a runner.
"""

import os
import sys
from collections.abc import Callable, Mapping
from pathlib import Path

from invoke import Context, Result, UnexpectedExit

from tasks.shared.build_script_evidence import (
    BuildScriptEvidence,
    examine_build_script,
)
from tasks.shared.cargo import run_cargo
from tasks.shared.cargo_cache_guard import CacheGuard
from tasks.shared.cargo_command import CargoCommand
from tasks.shared.unexecutable_build_script import UnexecutableBuildScript
from tasks.shared.workflow_annotations import (
    Annotation,
    Severity,
    annotate,
    annotations_file,
)

RETRY_ANNOTATION_TITLE = "Retried a build whose build script could not execute"
PERSISTED_ANNOTATION_TITLE = (
    "A build script still could not execute after the retry"
)

Examination = Callable[[Path], BuildScriptEvidence]


def run_cargo_retrying_an_unexecutable_build_script(
    context: Context,
    command: CargoCommand,
    *,
    examination: Examination = examine_build_script,
    environment: Mapping[str, str] | None = None,
    cwd: Path | None = None,
    hide: bool | str | None = None,
    guard: CacheGuard | None = None,
) -> Result:
    def attempt() -> Result:
        return run_cargo(
            context,
            command,
            environment=environment,
            cwd=cwd,
            hide=hide,
            guard=guard,
            warn=True,
        )

    first = attempt()
    if first.ok:
        return first
    script = UnexecutableBuildScript.reported_in(first.stderr)
    if script is None:
        raise UnexpectedExit(first)
    _announce_the_retry(script, examination)
    second = attempt()
    if second.ok:
        return second
    persisted = UnexecutableBuildScript.reported_in(second.stderr)
    if persisted is not None:
        _annotate(Severity.ERROR, PERSISTED_ANNOTATION_TITLE, persisted)
    raise UnexpectedExit(second)


def _announce_the_retry(
    script: UnexecutableBuildScript, examination: Examination
) -> None:
    print(
        f"Evidence for the build script of {script.package}:\n"
        f"{_evidence_or_why_it_is_missing(script, examination)}"
        f"Retrying: the build script of {script.package} could not execute: "
        f"{script.path}",
        file=sys.stderr,
        flush=True,
    )
    _annotate(Severity.WARNING, RETRY_ANNOTATION_TITLE, script)


def _evidence_or_why_it_is_missing(
    script: UnexecutableBuildScript, examination: Examination
) -> str:
    try:
        return examination(script.path).rendered()
    except Exception as error:  # noqa: BLE001
        return f"evidence unavailable: {type(error).__name__}: {error}\n"


def _annotate(
    severity: Severity, title: str, script: UnexecutableBuildScript
) -> None:
    try:
        annotate(
            Annotation(
                severity,
                title,
                f"the build script of {script.package}: {script.path}",
            ),
            annotations_file(os.environ),
        )
    except OSError as error:
        print(
            f'could not write the annotation "{title}": {error}',
            file=sys.stderr,
            flush=True,
        )
