from collections import Counter
from collections.abc import Iterable, Mapping, Sequence

from tasks.shared.ci_timing.baseline_inventory import (
    BaselineCheck,
    BaselineInventory,
    BaselineLane,
    BaselineTest,
    CheckKey,
    InventoryRun,
    LaneKey,
    NotRun,
    NotRunReason,
    Pipeline,
    PipelineInventory,
    PipelineLane,
    PipelineVenue,
    ScheduledWorkflowVenue,
    SourcedReference,
    TestReference,
)
from tasks.shared.ci_timing.record import (
    ExecutedTest,
    OperatingSystem,
    RunEvent,
)

UBUNTU = OperatingSystem.UBUNTU
MACOS = OperatingSystem.MACOS

TASKS = "test:unit:tasks"
VISUALISER = "test:unit:visualiser"

BASELINE_COMMIT = "b" * 40
BASELINE_MAIN_RUN = "1000/1"
PULL_REQUEST_RUN = "2000/1"
RUNTIME_PIN_GUARD_RUN = "3000/1"
RUNTIME_PIN_GUARD = "runtime-pin-guard.yml"


def reference(text: str) -> TestReference:
    return TestReference.parse(text)


def check_key(text: str) -> CheckKey:
    return CheckKey.parse(text)


def lane_key(leaf: str, os: OperatingSystem) -> LaneKey:
    return LaneKey(leaf=leaf, os=os)


def baseline_test(
    leaf: str,
    name: str,
    *oses: OperatingSystem,
    source: str = BASELINE_MAIN_RUN,
) -> BaselineTest:
    test = ExecutedTest(pass_label=None, name=name)
    return BaselineTest(
        leaf=leaf,
        test=test,
        oses=oses,
        references=tuple(
            SourcedReference(
                reference=TestReference(leaf=leaf, os=os, test=test),
                run=source,
            )
            for os in oses
        ),
    )


def baseline_check(
    key: str,
    *pipelines: Pipeline,
    scheduled_workflows: Sequence[str] = (),
    not_run: Sequence[NotRun] = (),
) -> BaselineCheck:
    return BaselineCheck(
        key=CheckKey.parse(key),
        pipelines=pipelines,
        scheduled_workflows=tuple(scheduled_workflows),
        jobs=("Check",),
        not_run=tuple(not_run),
    )


def not_run_in(place: Pipeline | str) -> NotRun:
    return NotRun(
        venue=PipelineVenue(pipeline=place)
        if isinstance(place, Pipeline)
        else ScheduledWorkflowVenue(workflow=place),
        job="Check",
        step=None,
        reason=NotRunReason.CONDITION_NOT_MET,
        condition="false",
        needs=(),
    )


DEFAULT_TESTS = (
    baseline_test(TASKS, "tests/test_a.py::test_a", UBUNTU, MACOS),
    baseline_test(TASKS, "tests/test_a.py::test_b", UBUNTU, MACOS),
)


def _lanes_of(tests: Iterable[BaselineTest]) -> tuple[BaselineLane, ...]:
    references = [s for test in tests for s in test.references]
    counts = Counter(
        lane_key(s.reference.leaf, s.reference.os) for s in references
    )
    sources = {
        lane_key(s.reference.leaf, s.reference.os): s.run for s in references
    }
    return tuple(
        BaselineLane(lane=lane, baseline_count=count, source=sources[lane])
        for lane, count in counts.items()
    )


def _runs(
    lanes: Iterable[BaselineLane], extra: Iterable[InventoryRun]
) -> tuple[InventoryRun, ...]:
    runs = {
        BASELINE_MAIN_RUN: InventoryRun(
            run=BASELINE_MAIN_RUN, event=RunEvent.PUSH, commit=BASELINE_COMMIT
        ),
        PULL_REQUEST_RUN: InventoryRun(
            run=PULL_REQUEST_RUN,
            event=RunEvent.PULL_REQUEST,
            commit="c" * 40,
        ),
    }
    for run in extra:
        runs[run.run] = run
    for lane in lanes:
        runs.setdefault(
            lane.source,
            InventoryRun(run=lane.source, event=RunEvent.PUSH, commit="a" * 40),
        )
    return tuple(runs.values())


def inventory(
    *,
    tests: Sequence[BaselineTest] = DEFAULT_TESTS,
    pipelines: Mapping[Pipeline, Iterable[LaneKey]] | None = None,
    checks: Sequence[BaselineCheck] = (),
    runs: Sequence[InventoryRun] = (),
    ran_only_in: Mapping[LaneKey, Sequence[str]] | None = None,
) -> BaselineInventory:
    lanes = _lanes_of(tests)
    pipeline_lanes = pipelines or {
        pipeline: [lane.lane for lane in lanes] for pipeline in Pipeline
    }
    check_sources = {
        Pipeline.PULL_REQUEST: PULL_REQUEST_RUN,
        Pipeline.MAIN: BASELINE_MAIN_RUN,
    }
    return BaselineInventory(
        baseline_commit=BASELINE_COMMIT,
        baseline_main_run=BASELINE_MAIN_RUN,
        runs=_runs(lanes, runs),
        runtime_pin_guard_run=InventoryRun(
            run=RUNTIME_PIN_GUARD_RUN,
            event=RunEvent.SCHEDULE,
            commit=BASELINE_COMMIT,
        ),
        tests=tuple(tests),
        lanes=lanes,
        pipelines=tuple(
            PipelineInventory(
                pipeline=pipeline,
                check_source=check_sources[pipeline],
                lanes=tuple(
                    PipelineLane(
                        lane=lane,
                        ran_only_in=tuple((ran_only_in or {}).get(lane, ())),
                    )
                    for lane in pipeline_lanes.get(pipeline, ())
                ),
            )
            for pipeline in Pipeline
        ),
        checks=tuple(checks),
    )
