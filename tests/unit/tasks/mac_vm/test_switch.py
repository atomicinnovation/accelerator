from datetime import UTC, datetime, timedelta

import pytest

from tasks.mac_vm.switch import serving_until

NOW = datetime(2026, 12, 30, 10, tzinfo=UTC)


def _text(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


@pytest.mark.parametrize(
    "ahead", [timedelta(seconds=1), timedelta(hours=8), timedelta(hours=12)]
)
def test_an_end_time_within_twelve_hours_is_on(ahead):
    assert serving_until(_text(NOW + ahead), NOW) == NOW + ahead


@pytest.mark.parametrize(
    "ahead",
    [
        timedelta(),
        timedelta(seconds=-1),
        timedelta(days=-1),
        timedelta(hours=12, seconds=1),
        timedelta(days=365),
    ],
)
def test_an_end_time_that_is_past_or_too_far_is_off(ahead):
    assert serving_until(_text(NOW + ahead), NOW) is None


@pytest.mark.parametrize(
    "text",
    [
        None,
        "",
        "on",
        "true",
        "2026-12-30T12:00:00",
        "2026-12-30T12:00:00+00:00",
        "2026-12-30",
        " 2026-12-30T12:00:00Z",
        "2026-12-30T25:00:00Z",
    ],
)
def test_a_missing_or_unreadable_end_time_is_off(text):
    assert serving_until(text, NOW) is None
