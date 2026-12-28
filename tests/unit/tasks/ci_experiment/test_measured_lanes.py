import pytest

from tasks.ci_experiment.measured_lanes import (
    MeasuredLanes,
    UnknownMeasuredLaneError,
)
from tasks.ci_experiment.refusals import ChangeRequiredError

RELEASE_GUARD = "test:integration:release-guard"
ENTRYPOINT = "test:integration:entrypoint"


def test_measured_lanes_are_sorted_and_unique():
    lanes = MeasuredLanes.of([RELEASE_GUARD, ENTRYPOINT, RELEASE_GUARD])

    assert tuple(lanes) == (ENTRYPOINT, RELEASE_GUARD)


def test_lanes_name_only_the_tasks_they_hold():
    lanes = MeasuredLanes.of([RELEASE_GUARD])

    assert lanes.names(RELEASE_GUARD)
    assert not lanes.names(ENTRYPOINT)


def test_a_slug_naming_no_lane_measures_none():
    assert not MeasuredLanes.of([])
    assert MeasuredLanes.of([RELEASE_GUARD])
    assert MeasuredLanes.of([]) == MeasuredLanes()


def test_an_unknown_lane_is_refused_naming_the_known_lanes():
    with pytest.raises(UnknownMeasuredLaneError) as refused:
        MeasuredLanes.of([RELEASE_GUARD, "test:integration:relase-guard"])

    assert isinstance(refused.value, ChangeRequiredError)
    message = str(refused.value)
    assert "test:integration:relase-guard" in message
    assert RELEASE_GUARD in message
    assert ENTRYPOINT in message


def test_recorded_lanes_are_read_back_without_checking_the_known_lanes():
    lanes = MeasuredLanes.recorded(["test:integration:retired", RELEASE_GUARD])

    assert tuple(lanes) == (RELEASE_GUARD, "test:integration:retired")


def test_lanes_read_as_their_names_or_none():
    assert str(MeasuredLanes.of([RELEASE_GUARD, ENTRYPOINT])) == (
        f"{ENTRYPOINT}, {RELEASE_GUARD}"
    )
    assert str(MeasuredLanes()) == "none"
