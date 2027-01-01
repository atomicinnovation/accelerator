import threading
from datetime import UTC, datetime, timedelta, timezone

import pytest

from tasks.ci_experiment.api_requests import (
    API_REQUEST_LIMIT,
    ROLLING_WINDOW,
    ApiRequestFile,
    ApiRequestLimitReachedError,
    ApiRequestRecord,
)
from tests.unit.tasks.ci_experiment.api_request_memory import ApiRequestMemory

NOW = datetime(2026, 12, 20, 12, 0, tzinfo=UTC)
MOMENTS = [
    NOW - timedelta(microseconds=1),
    NOW.astimezone(timezone(timedelta(hours=5, minutes=30))),
    NOW,
]


@pytest.fixture(params=["file", "memory"])
def store(request, tmp_path):
    if request.param == "memory":
        return ApiRequestMemory()
    return ApiRequestFile(tmp_path / "state" / "api-requests.json")


def test_a_new_store_holds_no_request(store):
    assert store.read() == []


def test_a_store_gives_back_the_requests_it_was_last_given(store):
    store.replace([NOW])
    store.replace(MOMENTS)

    assert store.read() == MOMENTS


def test_a_change_to_requests_read_or_given_stays_out_of_the_store(store):
    given = [NOW]
    store.replace(given)

    given.append(NOW)
    store.read().append(NOW)

    assert store.read() == [NOW]


def test_a_held_store_makes_a_second_holder_wait(store):
    asks, holds = threading.Event(), threading.Event()

    def hold() -> None:
        asks.set()
        with store.held():
            holds.set()

    second = threading.Thread(target=hold, daemon=True)
    with store.held():
        second.start()
        assert asks.wait(timeout=30)
        assert not holds.wait(timeout=0.05)

    assert holds.wait(timeout=30)
    second.join(timeout=30)


def test_a_store_held_by_a_failed_holder_is_free_again(store):
    with pytest.raises(RuntimeError), store.held():
        raise RuntimeError

    with store.held():
        pass


def test_a_record_counts_and_refuses_alike_on_every_store(store):
    record = ApiRequestRecord(store, now=lambda: NOW)
    left_the_hour = NOW - ROLLING_WINDOW
    store.replace([left_the_hour] + [NOW] * (API_REQUEST_LIMIT - 1))

    record.reserve()

    assert record.count() == API_REQUEST_LIMIT
    assert store.read() == [NOW] * API_REQUEST_LIMIT
    with pytest.raises(ApiRequestLimitReachedError):
        record.reserve()
    assert store.read() == [NOW] * API_REQUEST_LIMIT
