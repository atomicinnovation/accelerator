import tomllib
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum, unique
from fractions import Fraction
from pathlib import Path

from tasks.shared.ci_timing.duration_tolerance import within_duration_tolerance
from tasks.shared.ci_timing.errors import UnreadableReferenceFiguresError
from tasks.shared.ci_timing.exact_arithmetic import exactly, median
from tasks.shared.ci_timing.record import (
    CiRunRecord,
    JobRecord,
    MainCriticalPath,
    MatchedSignature,
    NotReported,
    NotReportedReason,
    OperatingSystem,
    PullRequestCriticalPath,
    Reading,
    Reported,
    RustCacheRestore,
    TaskRecord,
)
from tasks.shared.ci_timing.record_lookup import (
    RecordLookupFault,
    job_named_in,
    step_named_in,
)
from tasks.shared.ci_timing.run_reference import RunReference
from tasks.shared.ci_timing.unreadable_run import UnreadableRun
from tasks.shared.ci_timing.workflow import REQUIRED_CHECKS_GATE_NAME

REFERENCE_FIGURES_FILE = Path(__file__).with_name("reference_figures.toml")
_SECONDS_IN_A_MINUTE = 60


@unique
class Allowance(StrEnum):
    BATCHED_COLUMN = "batched-column"
    NOT_BATCHED_MEDIAN = "not-batched-median"
    PRERELEASE_RACE_WINDOW = "prerelease-race-window"
    RELEASE_UPLOAD_WITHIN_STEP = "release-upload-within-step"
    WINDOW_FIGURE = "window-figure"


@unique
class Tolerance(StrEnum):
    DURATION = "duration"
    EXACT = "exact"


@unique
class Combination(StrEnum):
    VALUE = "value"
    MEDIAN = "median"
    SUM = "sum"
    RANGE = "range"
    EACH = "each"
    COUNT = "count"


@unique
class FigureStatus(StrEnum):
    OK = "ok"
    MISS = "MISS"
    UNMAPPED = "UNMAPPED"
    UNALLOWED = "UNALLOWED"
    UNREADABLE = "UNREADABLE"


type Value = Fraction | str | bool


@dataclass(frozen=True, slots=True)
class Unmeasured:
    why: str


@dataclass(frozen=True, slots=True)
class Output:
    selector: OutputSelector
    combination: Combination
    job: str | int | None = None
    step: str | None = None
    task: str | None = None
    compiling: str | None = None
    counting: str | None = None


def _seconds(reading: Reading[float], what: str) -> Fraction | Unmeasured:
    if isinstance(reading, NotReported):
        return Unmeasured(f"{what} not reported: {reading.reason}")
    return exactly(reading.value)


def _minutes(reading: Reading[float], what: str) -> Fraction | Unmeasured:
    seconds = _seconds(reading, what)
    if isinstance(seconds, Unmeasured):
        return seconds
    return seconds / _SECONDS_IN_A_MINUTE


def _job(record: CiRunRecord, job: str | int | None) -> JobRecord | Unmeasured:
    if not isinstance(job, int):
        found = job_named_in(record, str(job))
        if isinstance(found, RecordLookupFault):
            return Unmeasured(found.why)
        return found
    matching = [each for each in record.jobs if each.job_id == job]
    if len(matching) == 1:
        return matching[0]
    if not matching:
        return Unmeasured(f"no job {job}")
    return Unmeasured(f"{len(matching)} jobs named {job!r}")


def _of_job(
    measure: Callable[[JobRecord, Output], Value | Unmeasured],
) -> Callable[[CiRunRecord, Output], Value | Unmeasured]:
    def measured(record: CiRunRecord, output: Output) -> Value | Unmeasured:
        job = _job(record, output.job)
        if isinstance(job, Unmeasured):
            return job
        return measure(job, output)

    return measured


def _wall_to_ci_passed(record: CiRunRecord, _: Output) -> Value | Unmeasured:
    path = record.critical_path
    if not isinstance(path, PullRequestCriticalPath):
        return Unmeasured(
            f"the run has a {path.kind} path, not a pull request's"
        )
    return _minutes(path.wall_to_ci_passed_seconds, "the wall to CI passed")


def _main_path(record: CiRunRecord) -> MainCriticalPath | Unmeasured:
    path = record.critical_path
    if not isinstance(path, MainCriticalPath):
        return Unmeasured(f"the run has a {path.kind} path, not main's")
    return path


def _wall_to_gate(record: CiRunRecord, _: Output) -> Value | Unmeasured:
    path = _main_path(record)
    if isinstance(path, Unmeasured):
        return path
    return _minutes(path.wall_to_gate_seconds, "the wall to the gate")


def _wall_to_prerelease(record: CiRunRecord, _: Output) -> Value | Unmeasured:
    path = _main_path(record)
    if isinstance(path, Unmeasured):
        return path
    return _minutes(path.wall_to_prerelease_seconds, "the wall to prerelease")


def _jobs_before_ci_passed(
    on: OperatingSystem | None,
) -> Callable[[CiRunRecord, Output], Value | Unmeasured]:
    def counted(record: CiRunRecord, _: Output) -> Value | Unmeasured:
        return Fraction(
            sum(
                1
                for job in record.jobs
                if job.ran
                and job.name != REQUIRED_CHECKS_GATE_NAME
                and (on is None or job.os == Reported(value=on))
            )
        )

    return counted


def _execution(job: JobRecord, _: Output) -> Value | Unmeasured:
    return _minutes(job.execution_seconds, "the job's execution")


def _cpu_count(job: JobRecord, _: Output) -> Value | Unmeasured:
    if isinstance(job.cpu_count, NotReported):
        return Unmeasured(f"CPU count not reported: {job.cpu_count.reason}")
    return Fraction(job.cpu_count.value)


def _concurrency_wait(job: JobRecord, _: Output) -> Value | Unmeasured:
    if job.queue_split is None and not job.ran:
        return Unmeasured("the job did not run, so waited on no group")
    if job.queue_split is None:
        return Unmeasured("the job is in no concurrency group")
    if isinstance(job.queue_split, NotReported):
        return Unmeasured(f"queue split not reported: {job.queue_split.reason}")
    split = job.queue_split.value
    return (
        exactly(split.lock_wait_seconds) + exactly(split.runner_queue_seconds)
    ) / _SECONDS_IN_A_MINUTE


def _failure_signature(job: JobRecord, _: Output) -> Value | Unmeasured:
    if job.failure is None:
        return Unmeasured("the job did not fail")
    if isinstance(job.failure, NotReported):
        return Unmeasured(f"failure not reported: {job.failure.reason}")
    cause = job.failure.value.cause
    if isinstance(cause, MatchedSignature):
        return cause.signature
    return cause.kind


def _step_execution(job: JobRecord, output: Output) -> Value | Unmeasured:
    step = step_named_in(job, str(output.step))
    if isinstance(step, RecordLookupFault):
        return Unmeasured(step.why)
    return _minutes(step.execution_seconds, "the step's execution")


def _task(
    measure: Callable[[TaskRecord, Output], Value | Unmeasured],
) -> Callable[[JobRecord, Output], Value | Unmeasured]:
    def measured(job: JobRecord, output: Output) -> Value | Unmeasured:
        if isinstance(job.tasks, NotReported):
            return Unmeasured(f"tasks not reported: {job.tasks.reason}")
        tasks = [task for task in job.tasks.value if task.name == output.task]
        if len(tasks) != 1:
            return Unmeasured(f"{len(tasks)} tasks named {output.task!r}")
        return measure(tasks[0], output)

    return measured


def _finished_in(task: TaskRecord, _: Output) -> Value | Unmeasured:
    return _seconds(task.finished_in_seconds, "Finished in")


def _third_party_crates(task: TaskRecord, _: Output) -> Value | Unmeasured:
    return Fraction(task.third_party_crates)


def _cargo_builds(task: TaskRecord, output: Output) -> Value | Unmeasured:
    builds = [
        build
        for build in task.cargo_builds
        if output.compiling in build.workspace_crates
    ]
    if not builds:
        return Unmeasured(f"no cargo build compiled {output.compiling!r}")
    return (
        sum((exactly(build.seconds) for build in builds), Fraction(0))
        / _SECONDS_IN_A_MINUTE
    )


def _restored_key_fragment(job: JobRecord, _: Output) -> Value | Unmeasured:
    if isinstance(job.rust_cache, NotReported):
        return Unmeasured(f"rust cache not reported: {job.rust_cache.reason}")
    restored = [
        restore.restored_from
        for restore in job.rust_cache.value.restores
        if restore.restored_from is not None
    ]
    if len(restored) != 1:
        return Unmeasured(f"{len(restored)} caches restored")
    return restored[0].rsplit("-", 1)[-1]


_NO_CACHE_TO_RESTORE = frozenset(
    {
        NotReportedReason.JOB_DID_NOT_RUN,
        NotReportedReason.AWAITING_APPROVAL,
        NotReportedReason.NO_CACHE_STEP,
    }
)


def _every_restore_full_match(
    record: CiRunRecord, _: Output
) -> Value | Unmeasured:
    restores: list[RustCacheRestore] = []
    for job in record.jobs:
        if isinstance(job.rust_cache, Reported):
            restores.extend(job.rust_cache.value.restores)
        elif job.rust_cache.reason not in _NO_CACHE_TO_RESTORE:
            return Unmeasured(
                f"rust cache of {job.name!r} not reported: "
                f"{job.rust_cache.reason}"
            )
    if not restores:
        return Unmeasured("no cache was restored in the run")
    return all(restore.full_match for restore in restores)


@unique
class OutputSelector(StrEnum):
    """A value read from a CI run record, in the unit the appendix gives it."""

    WALL_TO_CI_PASSED_MINUTES = "critical-path.wall-to-ci-passed.minutes"
    WALL_TO_GATE_MINUTES = "critical-path.wall-to-gate.minutes"
    WALL_TO_PRERELEASE_MINUTES = "critical-path.wall-to-prerelease.minutes"
    JOBS_BEFORE_CI_PASSED = "jobs-before-ci-passed.count"
    MACOS_JOBS_BEFORE_CI_PASSED = "jobs-before-ci-passed.macos.count"
    JOB_EXECUTION_MINUTES = "job.execution.minutes"
    JOB_CPU_COUNT = "job.cpu-count"
    JOB_CONCURRENCY_WAIT_MINUTES = "job.concurrency-wait.minutes"
    JOB_FAILURE_SIGNATURE = "job.failure.signature"
    STEP_EXECUTION_MINUTES = "step.execution.minutes"
    TASK_FINISHED_IN_SECONDS = "task.finished-in.seconds"
    TASK_THIRD_PARTY_CRATES = "task.third-party-crates"
    TASK_CARGO_BUILDS_MINUTES = "task.cargo-builds.minutes"
    RESTORED_KEY_FRAGMENT = "rust-cache.restored-key-fragment"
    EVERY_RESTORE_FULL_MATCH = "rust-cache.every-restore-full-match"

    @property
    def tolerance(self) -> Tolerance:
        if self.value.endswith((".minutes", ".seconds")):
            return Tolerance.DURATION
        return Tolerance.EXACT

    @property
    def parameters(self) -> frozenset[str]:
        return _PARAMETERS.get(self, frozenset())

    def measure(
        self, record: CiRunRecord, output: Output
    ) -> Value | Unmeasured:
        return _MEASURES[self](record, output)


_JOB = frozenset({"job"})
_JOB_AND_TASK = frozenset({"job", "task"})
_PARAMETERS: Mapping[OutputSelector, frozenset[str]] = {
    OutputSelector.JOB_EXECUTION_MINUTES: _JOB,
    OutputSelector.JOB_CPU_COUNT: _JOB,
    OutputSelector.JOB_CONCURRENCY_WAIT_MINUTES: _JOB,
    OutputSelector.JOB_FAILURE_SIGNATURE: _JOB,
    OutputSelector.STEP_EXECUTION_MINUTES: frozenset({"job", "step"}),
    OutputSelector.TASK_FINISHED_IN_SECONDS: _JOB_AND_TASK,
    OutputSelector.TASK_THIRD_PARTY_CRATES: _JOB_AND_TASK,
    OutputSelector.TASK_CARGO_BUILDS_MINUTES: _JOB_AND_TASK | {"compiling"},
    OutputSelector.RESTORED_KEY_FRAGMENT: _JOB,
}
_MEASURES: Mapping[
    OutputSelector, Callable[[CiRunRecord, Output], Value | Unmeasured]
] = {
    OutputSelector.WALL_TO_CI_PASSED_MINUTES: _wall_to_ci_passed,
    OutputSelector.WALL_TO_GATE_MINUTES: _wall_to_gate,
    OutputSelector.WALL_TO_PRERELEASE_MINUTES: _wall_to_prerelease,
    OutputSelector.JOBS_BEFORE_CI_PASSED: _jobs_before_ci_passed(None),
    OutputSelector.MACOS_JOBS_BEFORE_CI_PASSED: _jobs_before_ci_passed(
        OperatingSystem.MACOS
    ),
    OutputSelector.JOB_EXECUTION_MINUTES: _of_job(_execution),
    OutputSelector.JOB_CPU_COUNT: _of_job(_cpu_count),
    OutputSelector.JOB_CONCURRENCY_WAIT_MINUTES: _of_job(_concurrency_wait),
    OutputSelector.JOB_FAILURE_SIGNATURE: _of_job(_failure_signature),
    OutputSelector.STEP_EXECUTION_MINUTES: _of_job(_step_execution),
    OutputSelector.TASK_FINISHED_IN_SECONDS: _of_job(_task(_finished_in)),
    OutputSelector.TASK_THIRD_PARTY_CRATES: _of_job(_task(_third_party_crates)),
    OutputSelector.TASK_CARGO_BUILDS_MINUTES: _of_job(_task(_cargo_builds)),
    OutputSelector.RESTORED_KEY_FRAGMENT: _of_job(_restored_key_fragment),
    OutputSelector.EVERY_RESTORE_FULL_MATCH: _every_restore_full_match,
}

type Expected = Value | tuple[Fraction, Fraction]


@dataclass(frozen=True, slots=True)
class CellClaim:
    row: str
    column: str
    indices: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class PassageClaim:
    passage: str
    indices: tuple[int, ...]


type Claim = CellClaim | PassageClaim


@dataclass(frozen=True, slots=True)
class Measured:
    output: Output
    expected: Expected
    tolerance: Tolerance


@dataclass(frozen=True, slots=True)
class LeftOut:
    allowance: str


@dataclass(frozen=True, slots=True)
class Unmapped:
    pass


type Reproduction = Measured | LeftOut | Unmapped


@dataclass(frozen=True, slots=True)
class ReferenceFigure:
    """One figure of the appendix, and how the tool reproduces it."""

    figure_id: str
    runs: tuple[RunReference, ...]
    appendix: str
    claim: Claim
    reproduction: Reproduction


_FIGURE_FIELDS = frozenset(
    {
        "id",
        "runs",
        "appendix",
        "passage",
        "cell",
        "index",
        "output",
        "expected",
        "tolerance",
        "left_out",
    }
)
_OUTPUT_FIELDS = frozenset(
    {"selector", "combination", "job", "step", "task", "compiling", "counting"}
)


@dataclass(frozen=True, slots=True)
class _FigureEntry:
    path: Path
    fields: Mapping[str, object]

    def refused(self, why: str) -> UnreadableReferenceFiguresError:
        return UnreadableReferenceFiguresError(
            f"{self.path}: figure {self.fields.get('id')!r} cannot be read: "
            f"{why}"
        )

    def text(self, key: str, fields: Mapping[str, object] | None = None) -> str:
        value = (self.fields if fields is None else fields).get(key)
        if not isinstance(value, str):
            raise self.refused(f"its {key} is not a string")
        return value

    def runs(self) -> tuple[RunReference, ...]:
        runs = self.fields.get("runs", [])
        if not isinstance(runs, list) or not all(
            isinstance(run, str) for run in runs
        ):
            raise self.refused("its runs are not a list of run references")
        references = tuple(RunReference.parse(run) for run in runs)
        if unattempted := [
            str(each) for each in references if each.attempt is None
        ]:
            raise self.refused(f"runs {unattempted} name no attempt")
        return references

    def indices(self) -> tuple[int, ...]:
        index = self.fields.get("index")
        if isinstance(index, int) and not isinstance(index, bool):
            return (index,)
        if (
            isinstance(index, list)
            and len(index) == 2
            and all(isinstance(each, int) for each in index)
        ):
            return tuple(index)
        raise self.refused("its index is not a token index or a pair of them")

    def claim(self) -> Claim:
        passage = self.fields.get("passage")
        cell = self.fields.get("cell")
        if (passage is None) == (cell is None):
            raise self.refused("it claims neither or both of passage and cell")
        if cell is None:
            return PassageClaim(self.text("passage"), self.indices())
        if not isinstance(cell, dict) or cell.keys() != {"row", "column"}:
            raise self.refused("its cell names other than a row and a column")
        return CellClaim(
            self.text("row", cell), self.text("column", cell), self.indices()
        )

    def output(self) -> Output:
        fields = self.fields["output"]
        if not isinstance(fields, dict):
            raise self.refused("its output is not a table")
        if unknown := fields.keys() - _OUTPUT_FIELDS:
            raise self.refused(
                f"its output has unknown fields {sorted(unknown)}"
            )
        try:
            selector = OutputSelector(self.text("selector", fields))
        except ValueError:
            raise self.refused(
                f"its selector {fields['selector']!r} is not one of "
                f"{[str(each) for each in OutputSelector]}"
            ) from None
        try:
            combination = Combination(fields.get("combination", "value"))
        except ValueError:
            raise self.refused(
                f"its combination {fields['combination']!r} is unknown"
            ) from None
        named = fields.keys() - {"selector", "combination", "counting"}
        if named != selector.parameters:
            raise self.refused(
                f"{selector} takes {sorted(selector.parameters)}, not "
                f"{sorted(named)}"
            )
        if (combination is Combination.COUNT) != ("counting" in fields):
            raise self.refused("only a count, and every count, names counting")
        job = fields.get("job")
        if not (job is None or isinstance(job, str) or _is_integer(job)):
            raise self.refused("its job is neither a name nor a job ID")
        return Output(
            selector=selector,
            combination=combination,
            job=job,
            step=self.optional_text("step", fields),
            task=self.optional_text("task", fields),
            compiling=self.optional_text("compiling", fields),
            counting=self.optional_text("counting", fields),
        )

    def optional_text(
        self, key: str, fields: Mapping[str, object]
    ) -> str | None:
        return None if key not in fields else self.text(key, fields)

    def expected(self, combination: Combination) -> Expected:
        expected = self.fields.get("expected")
        if combination is Combination.RANGE:
            if (
                isinstance(expected, list)
                and len(expected) == 2
                and all(_is_number(each) for each in expected)
            ):
                return (exactly(expected[0]), exactly(expected[1]))
            raise self.refused("a range expects a minimum and a maximum")
        if isinstance(expected, bool | str):
            return expected
        if _is_number(expected):
            return exactly(expected)
        raise self.refused("its expected value is not a number, text or flag")

    def measured(self) -> Measured:
        output = self.output()
        try:
            tolerance = Tolerance(self.fields.get("tolerance"))
        except ValueError:
            raise self.refused(
                f"its tolerance {self.fields.get('tolerance')!r} is unknown"
            ) from None
        if tolerance is not output.selector.tolerance:
            raise self.refused(
                f"{output.selector} is judged {output.selector.tolerance}, "
                f"not {tolerance}"
            )
        if not self.runs():
            raise self.refused("it reads no run")
        single = output.combination is Combination.VALUE
        if single and len(self.runs()) != 1:
            raise self.refused("a value is read from exactly one run")
        return Measured(output, self.expected(output.combination), tolerance)

    def reproduction(self) -> Reproduction:
        measures = {"output", "expected", "tolerance"} & self.fields.keys()
        if "left_out" in self.fields:
            if measures:
                raise self.refused(
                    f"it is left out yet names {sorted(measures)}"
                )
            return LeftOut(self.text("left_out"))
        if not measures:
            return Unmapped()
        if measures != {"output", "expected", "tolerance"}:
            raise self.refused(
                "an output needs an expected value and tolerance"
            )
        return self.measured()

    def figure(self) -> ReferenceFigure:
        if unknown := self.fields.keys() - _FIGURE_FIELDS:
            raise self.refused(f"it has unknown fields {sorted(unknown)}")
        return ReferenceFigure(
            figure_id=self.text("id"),
            runs=self.runs(),
            appendix=self.text("appendix"),
            claim=self.claim(),
            reproduction=self.reproduction(),
        )


def _is_integer(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value: object) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool)


def load_reference_figures(path: Path) -> tuple[ReferenceFigure, ...]:
    try:
        document = tomllib.loads(path.read_text())
    except OSError as error:
        raise UnreadableReferenceFiguresError(
            f"{path} cannot be read: {error.strerror}"
        ) from error
    except tomllib.TOMLDecodeError as error:
        raise UnreadableReferenceFiguresError(
            f"{path} is not TOML: {error}"
        ) from error
    if unknown := document.keys() - {"figure"}:
        raise UnreadableReferenceFiguresError(
            f"{path} holds {sorted(unknown)}; only [[figure]] entries are read"
        )
    figures = tuple(
        _FigureEntry(path, entry if isinstance(entry, dict) else {}).figure()
        for entry in document.get("figure", [])
    )
    names = [figure.figure_id for figure in figures]
    if repeated := sorted({name for name in names if names.count(name) > 1}):
        raise UnreadableReferenceFiguresError(
            f"{path} names {repeated} more than once"
        )
    return figures


@dataclass(frozen=True, slots=True)
class FigureResult:
    figure_id: str
    status: FigureStatus
    expected: str | None
    measured: str


@dataclass(frozen=True, slots=True)
class AccuracyReport:
    results: tuple[FigureResult, ...]

    @property
    def failing(self) -> tuple[FigureResult, ...]:
        return tuple(
            result
            for result in self.results
            if result.status is not FigureStatus.OK
        )

    @property
    def passed(self) -> bool:
        return not self.failing


def shown(value: Expected) -> str:
    if isinstance(value, tuple):
        return f"{shown(value[0])} to {shown(value[1])}"
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, str):
        return value
    if value.denominator == 1:
        return str(value.numerator)
    return f"{float(value):.2f}".rstrip("0").rstrip(".")


def _within(measured: Value, expected: Value, tolerance: Tolerance) -> bool:
    if isinstance(measured, Fraction) and isinstance(expected, Fraction):
        if tolerance is Tolerance.DURATION:
            return within_duration_tolerance(measured, of=expected)
        return measured == expected
    return type(measured) is type(expected) and measured == expected


def _numbers(
    values: Sequence[Value], combination: Combination
) -> list[Fraction] | Unmeasured:
    numbers = [value for value in values if isinstance(value, Fraction)]
    if len(numbers) != len(values):
        return Unmeasured(f"a {combination} needs numbers")
    return numbers


@dataclass(frozen=True, slots=True)
class _Judged:
    within: bool
    measured: str


def _judge(values: Sequence[Value], measured: Measured) -> _Judged:
    expected = measured.expected
    tolerance = measured.tolerance
    match measured.output.combination:
        case Combination.VALUE:
            [value] = values
            return _Judged(
                not isinstance(expected, tuple)
                and _within(value, expected, tolerance),
                shown(value),
            )
        case Combination.EACH:
            return _Judged(
                not isinstance(expected, tuple)
                and all(
                    _within(value, expected, tolerance) for value in values
                ),
                ", ".join(shown(value) for value in values),
            )
        case Combination.COUNT:
            count = Fraction(
                sum(1 for value in values if value == measured.output.counting)
            )
            return _Judged(count == expected, shown(count))
    numbers = _numbers(values, measured.output.combination)
    if isinstance(numbers, Unmeasured):
        return _Judged(within=False, measured=numbers.why)
    if measured.output.combination is Combination.RANGE:
        ends = (min(numbers), max(numbers))
        return _Judged(
            isinstance(expected, tuple)
            and all(
                _within(end, bound, tolerance)
                for end, bound in zip(ends, expected, strict=True)
            ),
            shown(ends),
        )
    combined = (
        median(numbers)
        if measured.output.combination is Combination.MEDIAN
        else sum(numbers, Fraction(0))
    )
    return _Judged(
        not isinstance(expected, tuple)
        and _within(combined, expected, tolerance),
        shown(combined),
    )


def _measured_result(
    figure: ReferenceFigure,
    measured: Measured,
    records: Mapping[RunReference, CiRunRecord | UnreadableRun],
) -> FigureResult:
    expected = shown(measured.expected)
    values: list[Value] = []
    for run in figure.runs:
        record = records.get(run, UnreadableRun(f"run {run} was not read"))
        if isinstance(record, UnreadableRun):
            return FigureResult(
                figure.figure_id, FigureStatus.UNREADABLE, None, record.why
            )
        value = measured.output.selector.measure(record, measured.output)
        if isinstance(value, Unmeasured):
            return FigureResult(
                figure.figure_id, FigureStatus.MISS, expected, value.why
            )
        values.append(value)
    judged = _judge(values, measured)
    return FigureResult(
        figure.figure_id,
        FigureStatus.OK if judged.within else FigureStatus.MISS,
        expected,
        judged.measured,
    )


def _result(
    figure: ReferenceFigure,
    records: Mapping[RunReference, CiRunRecord | UnreadableRun],
) -> FigureResult:
    match figure.reproduction:
        case Measured() as measured:
            return _measured_result(figure, measured, records)
        case LeftOut(allowance=allowance) if allowance in set(Allowance):
            return FigureResult(
                figure.figure_id,
                FigureStatus.OK,
                None,
                f"left out ({allowance})",
            )
        case LeftOut(allowance=allowance):
            return FigureResult(
                figure.figure_id,
                FigureStatus.UNALLOWED,
                None,
                f"left out as {allowance!r}, no allowed reason",
            )
        case Unmapped():
            return FigureResult(
                figure.figure_id,
                FigureStatus.UNMAPPED,
                None,
                "neither an output nor an allowance",
            )


def evaluate(
    figures: Sequence[ReferenceFigure],
    records: Mapping[RunReference, CiRunRecord | UnreadableRun],
) -> AccuracyReport:
    return AccuracyReport(tuple(_result(figure, records) for figure in figures))


def runs_read_by(
    figures: Sequence[ReferenceFigure],
) -> tuple[RunReference, ...]:
    return tuple(
        dict.fromkeys(
            run
            for figure in figures
            if isinstance(figure.reproduction, Measured)
            for run in figure.runs
        )
    )
