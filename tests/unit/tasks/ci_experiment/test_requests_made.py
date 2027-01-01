import json
from datetime import timedelta

import pytest

from tasks.ci_experiment.api_requests import (
    API_REQUEST_LIMIT,
    RECORD_NAME,
    ROLLING_WINDOW,
    ApiRequestFile,
    ApiRequestLimitReachedError,
    ApiRequestRecord,
)
from tests.unit.tasks.ci_experiment.push_world import NOW, FakeTime, World
from tests.unit.tasks.ci_experiment.requests_made import (
    record_requests_made,
)


def _record(path, time: FakeTime) -> ApiRequestRecord:
    return ApiRequestRecord(ApiRequestFile(path), now=time.now)


def _reserved(path, time: FakeTime, count: int) -> None:
    record = _record(path, time)
    for _ in range(count):
        record.reserve()


def test_requests_made_add_to_those_already_reserved(tmp_path):
    path = tmp_path / RECORD_NAME
    time = FakeTime()
    _reserved(path, time, 2)

    record_requests_made(ApiRequestFile(path), NOW, 3)

    assert _record(path, time).count() == 5


def test_requests_made_are_recorded_as_reservations_at_that_moment(
    tmp_path,
):
    made = tmp_path / "made" / RECORD_NAME
    reserved = tmp_path / "reserved" / RECORD_NAME
    _reserved(reserved, FakeTime(), 3)

    record_requests_made(ApiRequestFile(made), NOW, 3)

    assert json.loads(made.read_text()) == json.loads(reserved.read_text())


@pytest.mark.parametrize(
    ("elapsed", "still_counted"),
    [
        (timedelta(0), 3),
        (ROLLING_WINDOW - timedelta(microseconds=1), 3),
        (ROLLING_WINDOW, 0),
    ],
)
def test_requests_made_leave_the_hour_as_reservations_do(
    tmp_path, elapsed, still_counted
):
    made = tmp_path / "made" / RECORD_NAME
    reserved = tmp_path / "reserved" / RECORD_NAME
    time = FakeTime()
    _reserved(reserved, time, 3)
    record_requests_made(ApiRequestFile(made), NOW, 3)

    time.moment = NOW + elapsed

    assert _record(made, time).count() == still_counted
    assert _record(reserved, time).count() == still_counted


def test_requests_made_after_older_ones_left_the_hour_count_alone(
    tmp_path,
):
    made = tmp_path / "made" / RECORD_NAME
    reserved = tmp_path / "reserved" / RECORD_NAME
    time = FakeTime()
    _reserved(made, time, 2)
    _reserved(reserved, time, 2)
    time.moment = NOW + ROLLING_WINDOW

    record_requests_made(ApiRequestFile(made), time.moment, 3)
    _reserved(reserved, time, 3)

    assert _record(made, time).count() == 3
    assert _record(reserved, time).count() == 3


def test_at_the_limit_of_requests_made_a_reservation_is_refused(tmp_path):
    path = tmp_path / RECORD_NAME
    record_requests_made(ApiRequestFile(path), NOW, API_REQUEST_LIMIT)

    with pytest.raises(ApiRequestLimitReachedError):
        _record(path, FakeTime()).reserve()


def test_one_below_the_limit_of_requests_made_a_reservation_is_admitted(
    tmp_path,
):
    path = tmp_path / RECORD_NAME
    record = _record(path, FakeTime())
    record_requests_made(ApiRequestFile(path), NOW, API_REQUEST_LIMIT - 1)

    record.reserve()

    assert record.count() == API_REQUEST_LIMIT


def test_a_world_records_requests_made_at_its_own_clock():
    world = World()
    world.time.moment = NOW + ROLLING_WINDOW

    world.record_requests_made(4)

    assert world.request_count() == 4


def test_a_world_adds_requests_made_to_those_it_reserved():
    world = World()
    world.record.reserve()

    world.record_requests_made(4)

    assert world.request_count() == 5


def test_a_world_refuses_requests_made_past_the_hours_limit():
    world = World()
    world.record.reserve()

    with pytest.raises(ValueError, match="past the limit"):
        world.record_requests_made(API_REQUEST_LIMIT)

    assert world.request_count() == 1


def test_a_world_admits_requests_made_up_to_the_hours_limit():
    world = World()
    world.record.reserve()

    world.record_requests_made(API_REQUEST_LIMIT - 1)

    assert world.request_count() == API_REQUEST_LIMIT
