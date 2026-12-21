import pytest

from tasks.shared.ci_timing.errors import ApiRequestError
from tasks.shared.ci_timing.transport import CountingTransport, MediaType
from tests.unit.tasks.shared.ci_timing.doubles import RecordedTransport

ENDPOINT = "repos/o/r/actions/runs/1/attempts/1"


def test_nothing_asked_is_nothing_counted():
    assert CountingTransport(RecordedTransport()).request_count == 0


def test_one_get_is_one_request():
    recorded = RecordedTransport()
    recorded.answer(ENDPOINT, b"{}")
    counting = CountingTransport(recorded)

    assert counting.get(ENDPOINT, MediaType.JSON) == b"{}"

    assert counting.request_count == len(recorded.requests) == 1


def test_several_gets_are_counted_each():
    recorded = RecordedTransport()
    recorded.answer(ENDPOINT, b"{}")
    recorded.answer(ENDPOINT, b"raw", MediaType.RAW)
    counting = CountingTransport(recorded)

    counting.get(ENDPOINT, MediaType.JSON)
    counting.get(ENDPOINT, MediaType.RAW)
    counting.get(ENDPOINT, MediaType.JSON)

    assert counting.request_count == len(recorded.requests) == 3


def test_a_request_that_fails_is_still_counted():
    recorded = RecordedTransport()
    recorded.answer(ENDPOINT, ApiRequestError(ENDPOINT, "HTTP 500"))
    counting = CountingTransport(recorded)

    with pytest.raises(ApiRequestError):
        counting.get(ENDPOINT, MediaType.JSON)

    assert counting.request_count == len(recorded.requests) == 1
