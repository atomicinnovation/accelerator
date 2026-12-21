from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType

from tasks.shared.build_measurement.timeline import (
    StampedLine,
    attributed_lines,
    tasks_mise_reported_failing,
    transcripts,
)
from tasks.shared.ci_timing.record import (
    ExecutedTest,
    LaneRecord,
    NotReported,
    NotReportedReason,
    Reading,
    Reported,
)
from tasks.shared.ci_timing.runner_reports import (
    LibtestBlock,
    RunnerFormat,
    RunnerReport,
    first_failing_test,
    libtest_blocks,
    libtest_report,
    runner_report,
)
from tasks.shared.ci_timing.task_records import lines_mise_prefixed

VISUALISER_PASSES = ("dev-frontend", "embed-dist")


@dataclass(frozen=True, slots=True)
class SingleCheck:
    log_prefix: str | None = None


@dataclass(frozen=True, slots=True)
class LabelledLibtestPasses:
    labels: tuple[str, ...]


type LaneRunner = RunnerFormat | SingleCheck | LabelledLibtestPasses

LANE_RUNNERS: Mapping[str, LaneRunner] = MappingProxyType(
    {
        "test:unit:cli": RunnerFormat.NEXTEST,
        "test:unit:visualiser": LabelledLibtestPasses(VISUALISER_PASSES),
        "test:unit:frontend": RunnerFormat.VITEST_VERBOSE,
        "test:unit:tasks": RunnerFormat.PYTEST_VERBOSE,
        "test:unit:frontend-licenses": RunnerFormat.PYTEST_VERBOSE,
        "test:unit:vcs": RunnerFormat.PYTEST_VERBOSE,
        "test:unit:design-automation": RunnerFormat.TAP,
        "test:integration:visualiser": RunnerFormat.LIBTEST,
        "test:integration:design-automation": RunnerFormat.TAP,
        "test:integration:dev": RunnerFormat.PYTEST_VERBOSE,
        "test:integration:entrypoint": RunnerFormat.PYTEST_VERBOSE,
        "test:integration:tasks": RunnerFormat.PYTEST_VERBOSE,
        "test:integration:release-guard": RunnerFormat.PYTEST_VERBOSE,
        "test:integration:skill-invocation": RunnerFormat.PYTEST_VERBOSE,
        "test:integration:eval-fixtures": RunnerFormat.PYTEST_VERBOSE,
        "test:integration:evals": RunnerFormat.PYTEST_VERBOSE,
        "test:integration:hooks": RunnerFormat.PYTEST_VERBOSE,
        "test:integration:research": RunnerFormat.PYTEST_VERBOSE,
        "test:integration:conformance": RunnerFormat.PYTEST_VERBOSE,
        "test:integration:deny": RunnerFormat.PYTEST_VERBOSE,
        "test:integration:pup": RunnerFormat.PYTEST_VERBOSE,
        "test:integration:fixture-size": SingleCheck(
            log_prefix="build:cli:fixture-size"
        ),
        "test:integration:measure": SingleCheck(),
        "test:e2e:visualiser": RunnerFormat.PLAYWRIGHT_LIST,
        "test:e2e:visualiser:docker": RunnerFormat.PLAYWRIGHT_LIST,
    }
)


@dataclass(frozen=True, slots=True)
class _LaneOutput:
    lines: Sequence[StampedLine]
    texts_by_task: Mapping[str, Sequence[str]]

    @classmethod
    def of(cls, lines: Iterable[StampedLine]) -> _LaneOutput:
        prefixed = lines_mise_prefixed(lines)
        texts: dict[str, list[str]] = {}
        for task, line in attributed_lines(prefixed):
            texts.setdefault(task, []).append(line.text)
        return cls(prefixed, MappingProxyType(texts))

    @property
    def a_task_failed(self) -> bool:
        return bool(tasks_mise_reported_failing(self.lines))

    def finished(self, task: str) -> bool:
        transcript = transcripts(self.lines).get(task)
        return (
            transcript is not None and transcript.finished_in is not None
        ) or task in tasks_mise_reported_failing(self.lines)


def _cut_short(leaf: str, identities: tuple[ExecutedTest, ...]) -> LaneRecord:
    did_not_finish = NotReported(reason=NotReportedReason.LANE_DID_NOT_FINISH)
    return LaneRecord(
        leaf=leaf,
        identities=Reported(value=identities),
        count=did_not_finish,
        runner_reported_run=did_not_finish,
    )


def _identified(
    leaf: str,
    report: RunnerReport,
    identities: tuple[ExecutedTest, ...],
    *,
    a_task_failed: bool,
) -> LaneRecord:
    run = report.runner_reported_run
    if run is None and a_task_failed:
        return _cut_short(leaf, identities)
    if run is None:
        return LaneRecord(
            leaf=leaf,
            identities=Reported(value=identities),
            count=Reported(value=len(identities)),
            runner_reported_run=NotReported(
                reason=NotReportedReason.NO_RUNNER_SUMMARY
            ),
        )
    lane_identities: Reading[tuple[ExecutedTest, ...]] = Reported(
        value=identities
    )
    if len(identities) != run:
        lane_identities = NotReported(
            reason=NotReportedReason.PER_TEST_LINES_NOT_RECOGNISED
            if report.names_passing_tests
            else NotReportedReason.REPORTER_NAMES_NO_PASSING_TESTS
        )
    return LaneRecord(
        leaf=leaf,
        identities=lane_identities,
        count=Reported(value=run),
        runner_reported_run=Reported(value=run),
    )


def _pass_labels(
    blocks: Sequence[LibtestBlock], labels: tuple[str, ...]
) -> Sequence[str | None]:
    if any(block.marked_pass is not None for block in blocks):
        return [block.marked_pass for block in blocks]
    if len(blocks) != len(labels):
        return [None] * len(blocks)
    return labels


def _labelled_passes(
    leaf: str, output: _LaneOutput, runner: LabelledLibtestPasses
) -> LaneRecord:
    texts = output.texts_by_task[leaf]
    blocks = libtest_blocks(texts)
    labels = _pass_labels(blocks, runner.labels)
    identities = tuple(
        ExecutedTest(pass_label=label, name=name)
        for block, label in zip(blocks, labels, strict=True)
        if label is not None
        for name in block.named_tests()
    )
    return _identified(
        leaf,
        libtest_report(blocks),
        identities,
        a_task_failed=output.a_task_failed,
    )


def _runner_lane(
    leaf: str, output: _LaneOutput, runner: RunnerFormat
) -> LaneRecord:
    report = runner_report(runner, output.texts_by_task[leaf])
    return _identified(
        leaf,
        report,
        tuple(
            ExecutedTest(pass_label=None, name=name) for name in report.tests
        ),
        a_task_failed=output.a_task_failed,
    )


def _single_check(leaf: str) -> LaneRecord:
    return LaneRecord(
        leaf=leaf,
        identities=Reported(value=(ExecutedTest(pass_label=None, name=leaf),)),
        count=Reported(value=1),
        runner_reported_run=Reported(value=1),
    )


def _lane(
    leaf: str, runner: LaneRunner, output: _LaneOutput
) -> LaneRecord | None:
    match runner:
        case SingleCheck(log_prefix=log_prefix):
            if output.finished(log_prefix or leaf):
                return _single_check(leaf)
            return None
        case _ if leaf not in output.texts_by_task:
            return None
        case LabelledLibtestPasses():
            return _labelled_passes(leaf, output, runner)
        case RunnerFormat():
            return _runner_lane(leaf, output, runner)


def lanes_of(lines: Iterable[StampedLine]) -> tuple[LaneRecord, ...]:
    """Each `test:*` leaf a job's log shows mise running, as its lane."""
    output = _LaneOutput.of(lines)
    return tuple(
        lane
        for leaf, runner in sorted(LANE_RUNNERS.items())
        if (lane := _lane(leaf, runner, output)) is not None
    )


def failing_test(
    task: str, prefixed: Iterable[StampedLine]
) -> Reading[str] | None:
    """Name the first test a failing lane's runner names as failing.

    A task that is not a lane, or a lane that is its own single check, has
    no test to name.
    """
    match LANE_RUNNERS.get(task):
        case RunnerFormat() as runner:
            pass
        case LabelledLibtestPasses():
            runner = RunnerFormat.LIBTEST
        case _:
            return None
    named = first_failing_test(
        runner,
        [
            line.text
            for each, line in attributed_lines(prefixed)
            if each == task
        ],
    )
    if named is None:
        return NotReported(reason=NotReportedReason.NO_FAILING_TEST_NAMED)
    return Reported(value=named)
