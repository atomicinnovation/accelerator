import hashlib
import re
import tomllib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Self

from tasks.shared.build_measurement.timeline import (
    ANSI_CSI,
    StampedLine,
    tasks_mise_reported_failing,
)
from tasks.shared.ci_timing.errors import UnreadableSignaturesError
from tasks.shared.ci_timing.job_log import StepLines
from tasks.shared.ci_timing.lanes import failing_test
from tasks.shared.ci_timing.record import (
    FailingTask,
    FailureAttribution,
    FailureCause,
    MatchedSignature,
    NotReported,
    NotReportedReason,
    Reading,
    Reported,
    SignaturesSource,
    Unmatched,
)
from tasks.shared.ci_timing.shown_path import shown_path
from tasks.shared.ci_timing.task_records import lines_mise_prefixed

SIGNATURES_FILE = Path(__file__).with_name("failure_signatures.toml")
ERROR_LINE = "##[error]"
LINES_BEFORE_THE_FIRST_ERROR = 10
_DECLARABLE = ("step", "task", "pattern")


@dataclass(frozen=True, slots=True)
class _Failure:
    step: str | None
    task: str | None
    lines: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Signature:
    """A known cause of failure: every field it declares must hold."""

    name: str
    step: str | None
    tasks: frozenset[str] | None
    pattern: re.Pattern[str] | None

    def matches(self, failure: _Failure) -> bool:
        return (
            (self.step is None or self.step == failure.step)
            and (self.tasks is None or failure.task in self.tasks)
            and (
                self.pattern is None
                or any(self.pattern.search(line) for line in failure.lines)
            )
        )


@dataclass(frozen=True, slots=True)
class Signatures:
    source: SignaturesSource
    signatures: tuple[Signature, ...]

    def first_matching(self, failure: _Failure) -> Signature | None:
        return next(
            (each for each in self.signatures if each.matches(failure)), None
        )


@dataclass(frozen=True, slots=True)
class _SignatureEntry:
    path: Path
    fields: Mapping[str, object]

    def refused(self, why: str) -> UnreadableSignaturesError:
        return UnreadableSignaturesError(
            f"{self.path}: signature {self.fields.get('name')!r} cannot be "
            f"read: {why}"
        )

    def text(self, key: str) -> str | None:
        value = self.fields.get(key)
        if value is None or isinstance(value, str):
            return value
        raise self.refused(f"its {key} is not a string")

    def task_names(self) -> frozenset[str] | None:
        tasks = self.fields.get("task")
        if tasks is None:
            return None
        if isinstance(tasks, list) and all(isinstance(t, str) for t in tasks):
            return frozenset(tasks)
        raise self.refused("its task is not a list of task names")

    def pattern(self) -> re.Pattern[str] | None:
        pattern = self.text("pattern")
        try:
            return None if pattern is None else re.compile(pattern)
        except re.error as error:
            raise self.refused(
                f"its pattern does not compile: {error}"
            ) from error

    def signature(self) -> Signature:
        name = self.text("name")
        if name is None:
            raise self.refused("it has no name")
        if unknown := self.fields.keys() - {"name", *_DECLARABLE}:
            raise self.refused(f"it has unknown fields {sorted(unknown)}")
        if not self.fields.keys() & set(_DECLARABLE):
            raise self.refused("it declares none of step, task or pattern")
        return Signature(
            name=name,
            step=self.text("step"),
            tasks=self.task_names(),
            pattern=self.pattern(),
        )


def _signature(entry: object, path: Path) -> Signature:
    if not isinstance(entry, dict):
        raise _SignatureEntry(path, {}).refused("it is not a table")
    return _SignatureEntry(path, entry).signature()


def load_signatures(path: Path) -> Signatures:
    try:
        content = path.read_bytes()
    except OSError as error:
        raise UnreadableSignaturesError(
            f"{path} cannot be read: {error.strerror}"
        ) from error
    try:
        document = tomllib.loads(content.decode())
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
        raise UnreadableSignaturesError(
            f"{path} is not TOML: {error}"
        ) from error
    if unknown := document.keys() - {"signature"}:
        raise UnreadableSignaturesError(
            f"{path} holds {sorted(unknown)}; only [[signature]] entries "
            f"are read"
        )
    signatures = tuple(
        _signature(entry, path) for entry in document.get("signature", [])
    )
    names = [each.name for each in signatures]
    if repeated := sorted({name for name in names if names.count(name) > 1}):
        raise UnreadableSignaturesError(
            f"{path} names {repeated} more than once"
        )
    return Signatures(
        source=SignaturesSource(
            path=shown_path(path),
            sha256=hashlib.sha256(content).hexdigest(),
        ),
        signatures=signatures,
    )


def _plain(lines: Sequence[StampedLine]) -> tuple[str, ...]:
    return tuple(ANSI_CSI.sub("", line.text) for line in lines)


def _unmatched(lines: tuple[str, ...]) -> Unmatched:
    errors = [n for n, line in enumerate(lines) if line.startswith(ERROR_LINE)]
    first = errors[0] if errors else len(lines)
    return Unmatched(
        error_lines=tuple(lines[n] for n in errors),
        lines_before=lines[
            max(0, first - LINES_BEFORE_THE_FIRST_ERROR) : first
        ],
    )


@dataclass(frozen=True, slots=True)
class _FailingStep:
    step: Reading[str]
    lines: tuple[StampedLine, ...]
    every_failing_line: tuple[StampedLine, ...]

    @classmethod
    def of(cls, steps: Sequence[StepLines]) -> Self:
        failing = [each for each in steps if each.step.failed]
        every_line = tuple(
            line for each in failing or steps for line in each.lines
        )
        if not failing:
            return cls(
                NotReported(reason=NotReportedReason.NO_FAILING_STEP),
                every_line,
                every_line,
            )
        first = failing[0]
        return cls(Reported(value=first.step.name), first.lines, every_line)


def _failing_tasks(lines: Sequence[StampedLine]) -> tuple[FailingTask, ...]:
    prefixed = lines_mise_prefixed(lines)
    return tuple(
        FailingTask(task=task, test=failing_test(task, prefixed))
        for task in tasks_mise_reported_failing(prefixed)
    )


def attribute_failure(
    steps: Sequence[StepLines], signatures: Signatures
) -> FailureAttribution:
    """Attribute a failed job to its step, failing tasks and cause.

    The step, its task and the cause are the first failing step's; the
    failing tasks are those of every failing step.

    With no step concluding failure, the whole log stands in for the
    failing step's lines.
    """
    failing = _FailingStep.of(steps)
    first = next(iter(_failing_tasks(failing.lines)), None)
    task = None if first is None else first.task
    lines = _plain(failing.lines)
    failure = _Failure(
        step=failing.step.value if isinstance(failing.step, Reported) else None,
        task=task,
        lines=lines,
    )
    matched = signatures.first_matching(failure)
    cause: FailureCause = (
        _unmatched(lines)
        if matched is None
        else MatchedSignature(signature=matched.name)
    )
    return FailureAttribution(
        step=failing.step,
        task=task,
        test=None if first is None else first.test,
        failing_tasks=_failing_tasks(failing.every_failing_line),
        cause=cause,
    )
