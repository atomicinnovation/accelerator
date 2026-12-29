import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum, unique
from types import MappingProxyType

from tasks.shared import ci_log_contract


@unique
class RunnerFormat(StrEnum):
    PYTEST_VERBOSE = "pytest -v"
    NEXTEST = "nextest"
    LIBTEST = "libtest"
    TAP = "node --test TAP"
    PLAYWRIGHT_LIST = "Playwright list"
    VITEST_VERBOSE = "Vitest verbose"


@dataclass(frozen=True, slots=True)
class RunnerReport:
    tests: tuple[str, ...]
    names_passing_tests: bool
    runner_reported_run: int | None


@dataclass(slots=True)
class _Tally:
    tests: dict[str, None] = field(default_factory=dict)
    names_passing_tests: bool = False
    run: int | None = None

    def ran(self, test: str, *, passed: bool) -> None:
        self.tests[test] = None
        self.names_passing_tests |= passed

    def counted(self, run: int) -> None:
        self.run = run if self.run is None else self.run + run

    def report(self) -> RunnerReport:
        return RunnerReport(
            tests=tuple(self.tests),
            names_passing_tests=self.names_passing_tests,
            runner_reported_run=self.run,
        )


_PYTEST_OUTCOMES = "PASSED|FAILED"
_PYTEST_SERIAL = re.compile(
    rf"(?P<test>\S.*?) (?P<outcome>{_PYTEST_OUTCOMES}) +\[ *\d+%\]"
)
_PYTEST_XDIST = re.compile(
    rf"\[gw\d+\] \[ *\d+%\] (?P<outcome>{_PYTEST_OUTCOMES}) (?P<test>\S.*?)"
)
_PYTEST_STARTED = re.compile(r"(?P<test>\S+::\S.*?)")
_PYTEST_FINISHED = re.compile(rf"(?P<outcome>{_PYTEST_OUTCOMES}) +\[ *\d+%\]")
_PYTEST_SUMMARY = re.compile(
    r"=+ (?P<counts>\d+ \w+(?:, \d+ \w+)*) in [\d.]+s(?: \([^)]*\))? =+"
)
_PYTEST_COUNT = re.compile(r"(?P<count>\d+) (?P<outcome>\w+)")


@dataclass(frozen=True, slots=True)
class _PytestOutcome:
    test: str
    passed: bool


@dataclass(slots=True)
class _PytestReader:
    """Reads the tests `pytest -v` names, serially or under xdist.

    A test that writes past pytest's capture splits its line: its node ID,
    then what it wrote, then its outcome on a line of its own.
    """

    outcomes: list[_PytestOutcome] = field(default_factory=list)
    run: int | None = None
    started: str | None = None

    def read(self, line: str) -> None:
        text = line.strip()
        if (named := _PYTEST_SERIAL.fullmatch(text)) or (
            named := _PYTEST_XDIST.fullmatch(text)
        ):
            self._finished(named["test"], named["outcome"])
        elif self.started is not None and (
            finished := _PYTEST_FINISHED.fullmatch(text)
        ):
            self._finished(self.started, finished["outcome"])
            self.started = None
        elif begun := _PYTEST_STARTED.fullmatch(text):
            self.started = begun["test"]
        elif summary := _PYTEST_SUMMARY.fullmatch(text):
            self._counted(summary["counts"])

    def _finished(self, test: str, outcome: str) -> None:
        self.outcomes.append(_PytestOutcome(test, passed=outcome == "PASSED"))

    def _counted(self, counts: str) -> None:
        self.run = (self.run or 0) + sum(
            int(count["count"])
            for count in _PYTEST_COUNT.finditer(counts)
            if count["outcome"] in {"passed", "failed"}
        )

    def report(self) -> RunnerReport:
        tally = _Tally()
        for outcome in self.outcomes:
            tally.ran(outcome.test, passed=outcome.passed)
        if self.run is not None:
            tally.counted(self.run)
        return tally.report()


def _pytest(lines: Iterable[str]) -> RunnerReport:
    reader = _PytestReader()
    for line in lines:
        reader.read(line)
    return reader.report()


_NEXTEST_RESULT = re.compile(
    r"(?:TRY \d+ )?(?P<status>PASS|LEAK|LEAK-FAIL|FAIL|FLAKY \d+/\d+|TIMEOUT"
    r"|ABORT|SIG[A-Z]+) \[[^\]]*\] (?:\([^)]*\) )?(?P<test>\S+ \S.*?)"
)
_NEXTEST_PASSING = re.compile(r"PASS|LEAK|FLAKY .*")
_NEXTEST_SUMMARY = re.compile(r"Summary \[[^\]]*\] (?P<run>\d+) tests? run:.*")


def _nextest(lines: Iterable[str]) -> RunnerReport:
    tally = _Tally()
    for line in lines:
        text = line.strip()
        if result := _NEXTEST_RESULT.fullmatch(text):
            tally.ran(
                result["test"],
                passed=bool(_NEXTEST_PASSING.fullmatch(result["status"])),
            )
        elif summary := _NEXTEST_SUMMARY.fullmatch(text):
            tally.counted(int(summary["run"]))
    return tally.report()


_LIBTEST_RUNNING = re.compile(r"Running (?:unittests )?(?P<source>\S+) \(.*\)")
_LIBTEST_BLOCK_START = re.compile(r"running \d+ tests?")
_LIBTEST_TEST = re.compile(
    r"test (?P<test>.+?) \.\.\. (?P<outcome>ok|FAILED|ignored)\b.*"
)
_LIBTEST_RESULT = re.compile(
    r"test result: \w+\. (?P<passed>\d+) passed; (?P<failed>\d+) failed;.*"
)


@dataclass(frozen=True, slots=True)
class LibtestBlock:
    marked_pass: str | None
    binary: str | None
    tests: tuple[str, ...]
    names_passing_tests: bool
    runner_reported_run: int | None

    def named_tests(self) -> tuple[str, ...]:
        if self.binary is None:
            return ()
        return tuple(f"{self.binary} {test}" for test in self.tests)


@dataclass(slots=True)
class _OpenBlock:
    marked_pass: str | None
    tally: _Tally = field(default_factory=_Tally)


def libtest_blocks(lines: Iterable[str]) -> tuple[LibtestBlock, ...]:
    """Each test binary's libtest block, in the order they ran.

    Cargo prints a binary's `Running` line on stderr and libtest its tests on
    stdout, so a `Running` line can arrive inside another binary's block: the
    Nth `Running` line names the Nth block.
    """
    binaries: list[str] = []
    closed: list[tuple[_OpenBlock, int | None]] = []
    marked_pass: str | None = None
    block: _OpenBlock | None = None
    for line in lines:
        text = line.strip()
        if marker := ci_log_contract.LIBTEST_PASS_LINE.fullmatch(text):
            marked_pass = marker["feature_set"]
        elif running := _LIBTEST_RUNNING.fullmatch(text):
            binaries.append(running["source"])
        elif _LIBTEST_BLOCK_START.fullmatch(text):
            block = _OpenBlock(marked_pass)
        elif block is not None and (test := _LIBTEST_TEST.fullmatch(text)):
            if test["outcome"] != "ignored":
                block.tally.ran(test["test"], passed=test["outcome"] == "ok")
        elif block is not None and (result := _LIBTEST_RESULT.fullmatch(text)):
            closed.append(
                (block, int(result["passed"]) + int(result["failed"]))
            )
            block = None
    if block is not None:
        closed.append((block, None))
    return tuple(
        LibtestBlock(
            marked_pass=each.marked_pass,
            binary=binaries[ordinal] if ordinal < len(binaries) else None,
            tests=tuple(each.tally.tests),
            names_passing_tests=each.tally.names_passing_tests,
            runner_reported_run=run,
        )
        for ordinal, (each, run) in enumerate(closed)
    )


def libtest_report(blocks: Sequence[LibtestBlock]) -> RunnerReport:
    runs = [
        block.runner_reported_run
        for block in blocks
        if block.runner_reported_run is not None
    ]
    return RunnerReport(
        tests=tuple(test for block in blocks for test in block.named_tests()),
        names_passing_tests=any(block.names_passing_tests for block in blocks),
        runner_reported_run=sum(runs) if runs else None,
    )


def _libtest(lines: Iterable[str]) -> RunnerReport:
    return libtest_report(libtest_blocks(lines))


_TAP_SUBTEST = re.compile(r"(?P<indent> *)# Subtest: (?P<name>.*)")
_TAP_POINT = re.compile(
    r"(?P<indent> *)(?P<failed>not )?ok \d+ - (?P<name>.*?)"
    r"(?P<directive> # (?i:SKIP|TODO)\b.*)?"
)
_TAP_DIAGNOSTICS_OPEN = re.compile(r" *---")
_TAP_DIAGNOSTICS_CLOSE = re.compile(r" *\.\.\.")
_TAP_SUITE = re.compile(r" *type: 'suite'")
_TAP_COUNT = re.compile(r"# (?P<kind>pass|fail) (?P<count>\d+)")
_TAP_INDENT = 4


@dataclass(slots=True)
class _TapPoint:
    name: str
    passed: bool
    counted: bool
    suite: bool = False


@dataclass(slots=True)
class _TapReader:
    subtests: list[str] = field(default_factory=list)
    points: list[_TapPoint] = field(default_factory=list)
    counts: dict[str, int] = field(default_factory=dict)
    in_diagnostics: bool = False

    def read(self, line: str) -> None:
        if self.in_diagnostics:
            self._read_diagnostic(line)
        elif _TAP_DIAGNOSTICS_OPEN.fullmatch(line):
            self.in_diagnostics = True
        elif subtest := _TAP_SUBTEST.fullmatch(line):
            depth = len(subtest["indent"]) // _TAP_INDENT
            self.subtests[depth:] = [subtest["name"]]
        elif point := _TAP_POINT.fullmatch(line):
            depth = len(point["indent"]) // _TAP_INDENT
            self.points.append(
                _TapPoint(
                    name=" > ".join([*self.subtests[:depth], point["name"]]),
                    passed=point["failed"] is None,
                    counted=point["directive"] is None,
                )
            )
        elif count := _TAP_COUNT.fullmatch(line):
            self.counts[count["kind"]] = int(count["count"])

    def _read_diagnostic(self, line: str) -> None:
        if _TAP_SUITE.fullmatch(line) and self.points:
            self.points[-1].suite = True
        self.in_diagnostics = not _TAP_DIAGNOSTICS_CLOSE.fullmatch(line)

    def report(self) -> RunnerReport:
        tally = _Tally()
        for point in self.points:
            if point.counted and not point.suite:
                tally.ran(point.name, passed=point.passed)
        if self.counts:
            tally.counted(sum(self.counts.values()))
        return tally.report()


def _tap(lines: Iterable[str]) -> RunnerReport:
    reader = _TapReader()
    for line in lines:
        reader.read(line)
    return reader.report()


_PLAYWRIGHT_TITLE_SEPARATOR = " \N{SINGLE RIGHT-POINTING ANGLE QUOTATION MARK} "
_IN = _PLAYWRIGHT_TITLE_SEPARATOR
_PLAYWRIGHT_TEST = re.compile(
    rf"(?P<status>\S+) +\d+ (?P<project>\[[^\]]+\]){_IN}"
    rf"(?P<file>\S+?):\d+:\d+{_IN}"
    r"(?P<titles>.+?)(?: \(retry #\d+\))?"
    r"(?: \((?P<duration>[\d.]+(?:ms|s|m|h))\))?"
)
_PLAYWRIGHT_FAILED = "\N{HEAVY BALLOT X}"
_PLAYWRIGHT_COUNT = re.compile(
    r"(?P<count>\d+) (?P<outcome>passed|failed|flaky|skipped|interrupted"
    r"|did not run)(?: \(.*\))?"
)
_PLAYWRIGHT_RAN = frozenset({"passed", "failed", "flaky"})


def _playwright_list(lines: Iterable[str]) -> RunnerReport:
    tally = _Tally()
    counts: dict[str, int] = {}
    for line in lines:
        text = line.strip()
        if (test := _PLAYWRIGHT_TEST.fullmatch(text)) is not None:
            if test["duration"] is not None:
                tally.ran(
                    _PLAYWRIGHT_TITLE_SEPARATOR.join(
                        (test["project"], test["file"], test["titles"])
                    ),
                    passed=test["status"] != _PLAYWRIGHT_FAILED,
                )
        elif count := _PLAYWRIGHT_COUNT.fullmatch(text):
            counts[count["outcome"]] = int(count["count"])
    if counts:
        tally.counted(
            sum(
                count
                for outcome, count in counts.items()
                if outcome in _PLAYWRIGHT_RAN
            )
        )
    return tally.report()


_VITEST_TEST = re.compile(
    r"(?P<status>\S+) (?P<file>\S+\.(?:test|spec)\.[cm]?[jt]sx?) > "
    r"(?P<titles>.+?)(?: (?P<duration>\d+(?:\.\d+)?m?s))?"
)
_VITEST_FAILED = "\N{MULTIPLICATION SIGN}"
_VITEST_SUMMARY = re.compile(r"Tests +(?P<counts>.*)")
_VITEST_COUNT = re.compile(r"(?P<count>\d+) (?P<outcome>passed|failed)\b")


_VITEST_TITLE_ENDS = re.compile(r"(?P<rest>.*?) (?P<duration>\d+(?:\.\d+)?m?s)")


@dataclass(slots=True)
class _VitestTitleSpanningLines:
    test: re.Match[str]
    lines: list[str]

    def name(self, last_line: str) -> str:
        titles = "\n".join((self.test["titles"], *self.lines, last_line))
        return f"{self.test['file']} > {titles}"


def _vitest_verbose(lines: Iterable[str]) -> RunnerReport:
    tally = _Tally()
    spanning: _VitestTitleSpanningLines | None = None
    for line in lines:
        text = line.strip()
        if (test := _VITEST_TEST.fullmatch(text)) is not None:
            spanning = None
            if test["duration"] is None:
                spanning = _VitestTitleSpanningLines(test, [])
            else:
                tally.ran(
                    f"{test['file']} > {test['titles']}",
                    passed=test["status"] != _VITEST_FAILED,
                )
        elif summary := _VITEST_SUMMARY.fullmatch(text):
            spanning = None
            tally.counted(
                sum(
                    int(count["count"])
                    for count in _VITEST_COUNT.finditer(summary["counts"])
                )
            )
        elif spanning is not None:
            if ended := _VITEST_TITLE_ENDS.fullmatch(line.rstrip()):
                tally.ran(
                    spanning.name(ended["rest"]),
                    passed=spanning.test["status"] != _VITEST_FAILED,
                )
                spanning = None
            else:
                spanning.lines.append(line.rstrip())
    return tally.report()


_PARSERS: Mapping[RunnerFormat, Callable[[Iterable[str]], RunnerReport]] = (
    MappingProxyType(
        {
            RunnerFormat.PYTEST_VERBOSE: _pytest,
            RunnerFormat.NEXTEST: _nextest,
            RunnerFormat.LIBTEST: _libtest,
            RunnerFormat.TAP: _tap,
            RunnerFormat.PLAYWRIGHT_LIST: _playwright_list,
            RunnerFormat.VITEST_VERBOSE: _vitest_verbose,
        }
    )
)


def runner_report(runner: RunnerFormat, lines: Iterable[str]) -> RunnerReport:
    """Read the tests a runner names as having run, and the count it reports.

    A retried test's attempts collapse to the test; a skipped test is not
    named. A line is recognised by its shape, never by its status glyph
    alone: a saved log copy may carry U+FFFD in place of a split glyph.
    """
    return _PARSERS[runner](lines)


def _pytest_failing(lines: Iterable[str]) -> str | None:
    reader = _PytestReader()
    for line in lines:
        reader.read(line)
    return next(
        (outcome.test for outcome in reader.outcomes if not outcome.passed),
        None,
    )


def _nextest_failing(lines: Iterable[str]) -> str | None:
    """Name the first test whose last try failed: a retry may pass."""
    passed: dict[str, bool] = {}
    for line in lines:
        if result := _NEXTEST_RESULT.fullmatch(line.strip()):
            passed[result["test"]] = bool(
                _NEXTEST_PASSING.fullmatch(result["status"])
            )
    return next((test for test, ok in passed.items() if not ok), None)


_LIBTEST_FAILURE_OUTPUT = re.compile(r"---- (?P<test>.+?) stdout ----")
_PLAYWRIGHT_FAILURE_HEADER = re.compile(
    rf"\d+\) (?P<project>\[[^\]]+\]){_IN}(?P<file>\S+?):\d+:\d+{_IN}"
    r"(?P<titles>.+?) ─+"
)
_VITEST_FAILURE_HEADER = re.compile(
    r"FAIL +(?P<file>\S+\.(?:test|spec)\.[cm]?[jt]sx?) > (?P<titles>.+?)"
)


def _first_named(
    signal: re.Pattern[str], name: Callable[[re.Match[str]], str]
) -> Callable[[Iterable[str]], str | None]:
    def first(lines: Iterable[str]) -> str | None:
        for line in lines:
            if failed := signal.fullmatch(line.strip()):
                return name(failed)
        return None

    return first


def _tap_failing(lines: Iterable[str]) -> str | None:
    reader = _TapReader()
    for line in lines:
        reader.read(line)
    return next(
        (
            point.name
            for point in reader.points
            if not point.passed and point.counted and not point.suite
        ),
        None,
    )


_FAILURE_SIGNALS: Mapping[
    RunnerFormat, Callable[[Iterable[str]], str | None]
] = MappingProxyType(
    {
        RunnerFormat.PYTEST_VERBOSE: _pytest_failing,
        RunnerFormat.NEXTEST: _nextest_failing,
        RunnerFormat.LIBTEST: _first_named(
            _LIBTEST_FAILURE_OUTPUT, lambda failed: failed["test"]
        ),
        RunnerFormat.TAP: _tap_failing,
        RunnerFormat.PLAYWRIGHT_LIST: _first_named(
            _PLAYWRIGHT_FAILURE_HEADER,
            lambda failed: _PLAYWRIGHT_TITLE_SEPARATOR.join(
                (failed["project"], failed["file"], failed["titles"])
            ),
        ),
        RunnerFormat.VITEST_VERBOSE: _first_named(
            _VITEST_FAILURE_HEADER,
            lambda failed: f"{failed['file']} > {failed['titles']}",
        ),
    }
)


def first_failing_test(
    runner: RunnerFormat, lines: Iterable[str]
) -> str | None:
    return _FAILURE_SIGNALS[runner](lines)
