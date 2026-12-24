import pytest

from tasks.shared.baseline_coverage.places import (
    NotAPlaceError,
    baseline_pipelines,
    baseline_places,
    scheduled_workflow_of,
)
from tasks.shared.ci_timing.baseline_inventory import Pipeline
from tests.unit.tasks.shared.baseline_coverage.inventories import (
    MACOS,
    RUNTIME_PIN_GUARD,
    TASKS,
    UBUNTU,
    VISUALISER,
    baseline_check,
    baseline_test,
    inventory,
    lane_key,
    not_run_in,
    reference,
)


@pytest.mark.parametrize(
    ("path", "workflow"),
    [
        (".github/workflows/runtime-pin-guard.yml", "runtime-pin-guard.yml"),
        (".github/workflows/policy-schedule.yaml", "policy-schedule.yaml"),
    ],
)
def test_a_scheduled_workflow_is_named_by_its_file_name(path, workflow):
    assert scheduled_workflow_of(path) == workflow


def test_the_pipelines_workflow_is_no_scheduled_workflow():
    with pytest.raises(NotAPlaceError, match="pull request or push to main"):
        scheduled_workflow_of(".github/workflows/main.yml")


def test_a_file_that_is_no_workflow_is_no_scheduled_workflow():
    with pytest.raises(NotAPlaceError, match=r"notes\.txt"):
        scheduled_workflow_of(".github/workflows/notes.txt")


_CHECK = "ubuntu|task|lint:check"


def test_a_check_with_no_marker_is_in_every_place_it_ran():
    check = baseline_check(
        _CHECK,
        Pipeline.PULL_REQUEST,
        Pipeline.MAIN,
        scheduled_workflows=[RUNTIME_PIN_GUARD],
    )
    assert baseline_places(check) == {
        Pipeline.PULL_REQUEST,
        Pipeline.MAIN,
        RUNTIME_PIN_GUARD,
    }


def test_a_place_a_marker_names_is_no_baseline_place():
    check = baseline_check(
        _CHECK,
        Pipeline.PULL_REQUEST,
        Pipeline.MAIN,
        scheduled_workflows=[RUNTIME_PIN_GUARD],
        not_run=[not_run_in(RUNTIME_PIN_GUARD)],
    )
    assert baseline_places(check) == {Pipeline.PULL_REQUEST, Pipeline.MAIN}


def test_a_check_marked_not_run_everywhere_has_no_baseline_place():
    check = baseline_check(
        _CHECK,
        Pipeline.MAIN,
        scheduled_workflows=[RUNTIME_PIN_GUARD],
        not_run=[not_run_in(Pipeline.MAIN), not_run_in(RUNTIME_PIN_GUARD)],
    )
    assert baseline_places(check) == frozenset()


def _two_lane_inventory():
    return inventory(
        tests=[
            baseline_test(TASKS, "tests/test_a.py::test_a", UBUNTU, MACOS),
            baseline_test(VISUALISER, "src/a.rs tests::a", UBUNTU),
        ],
        pipelines={
            Pipeline.PULL_REQUEST: [
                lane_key(TASKS, UBUNTU),
                lane_key(TASKS, MACOS),
                lane_key(VISUALISER, UBUNTU),
            ],
            Pipeline.MAIN: [lane_key(TASKS, UBUNTU), lane_key(TASKS, MACOS)],
        },
    )


def test_a_reference_of_a_pull_request_only_lane_is_in_that_pipeline_alone():
    assert baseline_pipelines(
        reference(f"{VISUALISER}|ubuntu|src/a.rs%20tests::a"),
        _two_lane_inventory(),
    ) == {Pipeline.PULL_REQUEST}


def test_a_reference_of_a_lane_both_pipelines_ran_is_in_both():
    assert baseline_pipelines(
        reference(f"{TASKS}|macos|tests/test_a.py::test_a"),
        _two_lane_inventory(),
    ) == {Pipeline.PULL_REQUEST, Pipeline.MAIN}
