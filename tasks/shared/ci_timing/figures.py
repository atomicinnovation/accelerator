from dataclasses import dataclass
from enum import StrEnum, unique
from typing import ClassVar, Self, override

from tasks.shared.ci_timing.errors import UnknownFigureError

FIGURE_UNDER_TEST_FORMS = (
    "job:<job>, task:<job>/<task>[#<step>] or critical-path"
)


@unique
class FigureUnit(StrEnum):
    SECONDS = "seconds"
    CRATES = "third-party crates"
    TESTS = "tests"


def _task_spelling(job: str, task: str, step: str | None) -> str:
    return f"{job}/{task}" if step is None else f"{job}/{task}#{step}"


@dataclass(frozen=True, slots=True)
class JobFigure:
    job: str
    unit: ClassVar[FigureUnit] = FigureUnit.SECONDS

    @override
    def __str__(self) -> str:
        return f"job:{self.job}"


@dataclass(frozen=True, slots=True)
class TaskFigure:
    job: str
    task: str
    step: str | None
    unit: ClassVar[FigureUnit] = FigureUnit.SECONDS

    @override
    def __str__(self) -> str:
        return f"task:{_task_spelling(self.job, self.task, self.step)}"


@dataclass(frozen=True, slots=True)
class CratesFigure:
    job: str
    task: str
    step: str | None
    unit: ClassVar[FigureUnit] = FigureUnit.CRATES

    @override
    def __str__(self) -> str:
        return f"crates:{_task_spelling(self.job, self.task, self.step)}"


@dataclass(frozen=True, slots=True)
class LaneFigure:
    leaf: str
    repetitions_of: str | None = None
    unit: ClassVar[FigureUnit] = FigureUnit.TESTS

    @override
    def __str__(self) -> str:
        if self.repetitions_of is None:
            return f"lane:{self.leaf}"
        return f"lane:{self.repetitions_of}/{self.leaf}"


@dataclass(frozen=True, slots=True)
class CriticalPathFigure:
    unit: ClassVar[FigureUnit] = FigureUnit.SECONDS

    @override
    def __str__(self) -> str:
        return "critical-path"


type Figure = (
    JobFigure | TaskFigure | CratesFigure | LaneFigure | CriticalPathFigure
)
type FigureUnderTestKind = JobFigure | TaskFigure | CriticalPathFigure


def _unknown(text: str) -> UnknownFigureError:
    return UnknownFigureError(
        f"{text!r} is not a figure under test: give {FIGURE_UNDER_TEST_FORMS}"
    )


def _task_figure(text: str, spelling: str) -> TaskFigure:
    job_and_task, hash_mark, step = spelling.partition("#")
    job, slash, task = job_and_task.rpartition("/")
    if not (job and slash and task) or (hash_mark and not step):
        raise _unknown(text)
    return TaskFigure(job, task, step if hash_mark else None)


@dataclass(frozen=True, slots=True)
class FigureUnderTest:
    figure: FigureUnderTestKind

    @classmethod
    def parse(cls, text: str) -> Self:
        if text == str(CriticalPathFigure()):
            return cls(CriticalPathFigure())
        kind, colon, spelling = text.partition(":")
        if not colon or not spelling:
            raise _unknown(text)
        if kind == "job":
            return cls(JobFigure(spelling))
        if kind == "task":
            return cls(_task_figure(text, spelling))
        raise _unknown(text)

    @override
    def __str__(self) -> str:
        return str(self.figure)
