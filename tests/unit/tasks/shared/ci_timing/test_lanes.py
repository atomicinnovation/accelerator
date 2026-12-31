"""Each `test:*` leaf a job ran, as the lane its runner reports.

``visualiser-passes-unmarked.txt`` is ``test:unit:visualiser`` in run
49881498629's ``Run unit tests (ubuntu-latest)`` job, before each pass was
marked; ``visualiser-passes-marked.txt`` is the same lane under
``MISE_TASK_OUTPUT=prefix mise run test:unit:visualiser`` once the lane marked
each pass with ``libtest pass: <feature-set>``. Neither keeps its compile
lines.
"""

from pathlib import Path

import pytest

from tasks.shared.build_measurement.timeline import StampedLine
from tasks.shared.ci_timing.lanes import (
    LANE_RUNNERS,
    VISUALISER_PASSES,
    SingleCheck,
    lanes_of,
)
from tasks.shared.ci_timing.record import (
    ExecutedTest,
    LaneRecord,
    NotReported,
    NotReportedReason,
    Reported,
)
from tasks.shared.ci_timing.runner_reports import libtest_blocks
from tasks.shared.paths import REPO_ROOT
from tasks.shared.yaml_documents import load_yaml
from tests.unit.tasks.mise_task_graph import task_graph, tasks_reached_by
from tests.unit.tasks.shared.ci_timing.doubles import runner_output

_COLOURS = "\x1b[36m\x1b[2m"
_MAIN_WORKFLOW = REPO_ROOT / ".github/workflows/main.yml"


def _lane_lines(task: str, texts: list[str]) -> list[StampedLine]:
    return [
        StampedLine(at=float(at), text=f"{_COLOURS}[{task}]\x1b[0m {text}")
        for at, text in enumerate(texts)
    ]


def _lane(task: str, texts: list[str]) -> LaneRecord:
    [lane] = lanes_of(_lane_lines(task, texts))
    return lane


def _test_leaves_reached_by(workflow: Path) -> set[str]:
    graph = task_graph()
    jobs = load_yaml(workflow.read_text())["jobs"].values()
    reached = set().union(*(tasks_reached_by(job) for job in jobs))
    return {
        task
        for task in reached
        if task.startswith("test:")
        and not any(
            dependency.startswith("test:")
            for dependency in graph.dependencies_of(task)
        )
    }


def test_every_test_leaf_the_workflow_reaches_has_a_runner():
    leaves = _test_leaves_reached_by(_MAIN_WORKFLOW)

    assert not leaves - LANE_RUNNERS.keys(), (
        f"test leaves with no runner in LANE_RUNNERS: "
        f"{sorted(leaves - LANE_RUNNERS.keys())}"
    )


def test_every_mapped_leaf_is_a_test_leaf_the_workflow_reaches():
    assert LANE_RUNNERS.keys() <= _test_leaves_reached_by(_MAIN_WORKFLOW)


def test_a_lane_names_each_test_its_runner_ran():
    lane = _lane(
        "test:unit:vcs",
        [
            "tests/unit/vcs/test_masks.py::test_one PASSED [ 50%]",
            "tests/unit/vcs/test_masks.py::test_two FAILED [100%]",
            "======== 1 failed, 1 passed in 0.10s ========",
        ],
    )

    assert lane == LaneRecord(
        leaf="test:unit:vcs",
        identities=Reported(
            value=(
                ExecutedTest(
                    pass_label=None,
                    name="tests/unit/vcs/test_masks.py::test_one",
                ),
                ExecutedTest(
                    pass_label=None,
                    name="tests/unit/vcs/test_masks.py::test_two",
                ),
            )
        ),
        count=Reported(value=2),
        runner_reported_run=Reported(value=2),
    )


def test_only_lines_mise_coloured_as_the_leaf_belong_to_its_lane():
    lines = [
        StampedLine(at=0.0, text="[test:unit:vcs] a::b PASSED [100%]"),
        StampedLine(
            at=1.0,
            text=f"{_COLOURS}[test:unit:tasks]\x1b[0m "
            "tests/t.py::test_x[test:unit:vcs] PASSED [ 1%]",
        ),
    ]

    assert [lane.leaf for lane in lanes_of(lines)] == ["test:unit:tasks"]


def test_a_task_that_is_not_a_test_leaf_is_no_lane():
    assert lanes_of(_lane_lines("build:frontend", ["Finished in 1.00s"])) == ()


def test_a_lane_without_a_runner_summary_reports_no_run_count():
    lane = _lane("test:unit:vcs", ["a.py::test_a PASSED [100%]"])

    assert lane.runner_reported_run == NotReported(
        reason=NotReportedReason.NO_RUNNER_SUMMARY
    )
    assert lane.count == Reported(value=1)


def test_a_lane_cut_short_by_a_failing_sibling_did_not_finish():
    lines = [
        *_lane_lines("test:unit:vcs", ["a.py::test_a PASSED [ 50%]"]),
        *_lane_lines(
            "test:unit:tasks",
            [
                "t.py::test_x FAILED [100%]",
                "======== 1 failed in 0.10s ========",
                "exited with status 1",
            ],
        ),
    ]

    lanes = {lane.leaf: lane for lane in lanes_of(lines)}

    did_not_finish = NotReported(reason=NotReportedReason.LANE_DID_NOT_FINISH)
    assert lanes["test:unit:vcs"].count == did_not_finish
    assert lanes["test:unit:vcs"].runner_reported_run == did_not_finish
    assert lanes["test:unit:tasks"].count == Reported(value=1)


def test_a_reporter_naming_no_passing_test_reports_only_the_count():
    lane = _lane("test:e2e:visualiser", runner_output("playwright-dot.txt"))

    assert lane.identities == NotReported(
        reason=NotReportedReason.REPORTER_NAMES_NO_PASSING_TESTS
    )
    assert lane.count == Reported(value=355)
    assert lane.runner_reported_run == Reported(value=355)


@pytest.mark.parametrize(
    "texts",
    [
        pytest.param(
            [
                "a.py::test_a PASSED [ 50%]",
                "a.py::test_b PASSED [100%]",
                "==== 1 passed in 0.10s ====",
            ],
            id="more-named-than-counted",
        ),
        pytest.param(
            ["a.py::test_a PASSED [ 50%]", "==== 2 passed in 0.10s ===="],
            id="fewer-named-than-counted",
        ),
    ],
)
def test_a_lane_whose_tests_and_summary_disagree_reports_only_the_count(
    texts,
):
    lane = _lane("test:unit:vcs", texts)

    assert lane.identities == NotReported(
        reason=NotReportedReason.PER_TEST_LINES_NOT_RECOGNISED
    )
    assert lane.count == lane.runner_reported_run


class TestTheVisualiserPasses:
    def test_the_marked_passes_are_the_visualiser_passes_in_order(self):
        blocks = libtest_blocks(runner_output("visualiser-passes-marked.txt"))

        assert tuple(block.marked_pass for block in blocks) == (
            VISUALISER_PASSES
        )

    @pytest.mark.parametrize(
        "fixture",
        ["visualiser-passes-marked.txt", "visualiser-passes-unmarked.txt"],
    )
    def test_each_pass_names_its_tests_apart(self, fixture):
        lane = _lane("test:unit:visualiser", runner_output(fixture))

        assert isinstance(lane.identities, Reported)
        identities = lane.identities.value
        assert lane.count == lane.runner_reported_run
        assert len(set(identities)) == len(identities)
        assert {test.pass_label for test in identities} == set(
            VISUALISER_PASSES
        )
        named_in_both = {
            test.name for test in identities if test.pass_label == "embed-dist"
        } & {
            test.name
            for test in identities
            if test.pass_label == "dev-frontend"
        }
        assert len(named_in_both) > 300

    def test_a_test_has_the_same_identity_either_side_of_the_marker(self):
        identities = [
            set(
                _lane(
                    "test:unit:visualiser", runner_output(fixture)
                ).identities.value
            )
            for fixture in (
                "visualiser-passes-unmarked.txt",
                "visualiser-passes-marked.txt",
            )
        ]

        assert (
            ExecutedTest(
                pass_label="dev-frontend",
                name="src/lib.rs activity_feed::tests::"
                "doc_changed_payload_projects_to_activity_event",
            )
            in identities[0] & identities[1]
        )

    def test_unmarked_passes_beyond_the_known_ones_are_not_recognised(self):
        one_pass = runner_output("visualiser-passes-unmarked.txt")

        lane = _lane("test:unit:visualiser", one_pass * 2)

        assert lane.identities == NotReported(
            reason=NotReportedReason.PER_TEST_LINES_NOT_RECOGNISED
        )


class TestSingleChecks:
    def test_the_fixture_size_floor_is_read_from_its_build_task(self):
        lines = _lane_lines(
            "build:cli:fixture-size",
            [
                "$ invoke build.cli-fixture-size-check",
                "vcs reference artefact: linked 13292576 B, ratio 37.15x",
                "Finished in 211.21s",
            ],
        )

        assert lanes_of(lines) == (
            LaneRecord(
                leaf="test:integration:fixture-size",
                identities=Reported(
                    value=(
                        ExecutedTest(
                            pass_label=None,
                            name="test:integration:fixture-size",
                        ),
                    )
                ),
                count=Reported(value=1),
                runner_reported_run=Reported(value=1),
            ),
        )

    def test_a_check_that_did_not_finish_is_no_lane(self):
        lines = _lane_lines(
            "build:cli:fixture-size", ["$ invoke build.cli-fixture-size-check"]
        )

        assert lanes_of(lines) == ()

    def test_a_check_mise_reports_failing_is_still_a_lane(self):
        lane = _lane(
            "test:integration:measure",
            ["$ invoke measure.smoke-check", "exited with status 1"],
        )

        assert lane.identities == Reported(
            value=(
                ExecutedTest(pass_label=None, name="test:integration:measure"),
            )
        )

    def test_every_other_check_is_named_by_its_leaf(self):
        single_checks = [
            leaf
            for leaf, runner in LANE_RUNNERS.items()
            if isinstance(runner, SingleCheck) and runner.log_prefix is None
        ]

        assert single_checks == ["test:integration:measure"]
        assert _lane(
            "test:integration:measure", ["Finished in 3.10s"]
        ).identities == Reported(
            value=(
                ExecutedTest(pass_label=None, name="test:integration:measure"),
            )
        )
