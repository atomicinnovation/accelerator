import json
import random
from datetime import UTC, datetime, timedelta

import pytest

from tasks.shared.baseline_inventory.api_budget import (
    busiest_hour,
    refuse_api_request_limit_breach,
)
from tasks.shared.baseline_inventory.choices import ApiRead, RecordedChoices
from tasks.shared.baseline_inventory.errors import ApiRequestLimitBreachedError
from tests.unit.tasks.shared.baseline_inventory.recorded_choices import (
    api_read,
    choices_document,
)
from tests.unit.tasks.shared.baseline_inventory.saved_runs import (
    saved_evidence,
)

MIDNIGHT = datetime(2026, 12, 21, tzinfo=UTC)
HOUR = timedelta(hours=1)


def _at(minutes: float) -> datetime:
    return MIDNIGHT + timedelta(minutes=minutes)


def _read(start: float, end: float, requests: int, name: str = "r") -> dict:
    return api_read(
        f"pull request {name}",
        started_at=_at(start).isoformat(),
        ended_at=_at(end).isoformat(),
        requests_made=requests,
        counted_by="tool",
    )


def _refuse(*reads: dict) -> None:
    refuse_api_request_limit_breach(
        RecordedChoices.model_validate_json(
            json.dumps(choices_document(api_reads=list(reads)))
        ),
        saved_evidence(),
    )


def _models(*reads: dict) -> list[ApiRead]:
    return [ApiRead.model_validate_json(json.dumps(read)) for read in reads]


def test_a_thousand_requests_in_an_hour_pass():
    _refuse(_read(0, 1, 600, "1"), _read(30, 31, 400, "2"))


def test_a_thousand_and_one_are_refused_naming_the_hour_and_its_reads():
    with pytest.raises(ApiRequestLimitBreachedError) as refused:
        _refuse(_read(0, 1, 600, "1"), _read(30, 31, 401, "2"))

    message = str(refused.value)
    assert "1001 requests" in message
    assert _at(1).isoformat() in message
    assert "'pull request 1'" in message
    assert "'pull request 2'" in message


def test_a_read_spanning_two_hours_counts_in_full_in_both():
    spanning = _read(50, 70, 500, "spanning")

    assert (
        busiest_hour(_models(spanning, _read(0, 1, 400, "early"))).requests
        == 900
    )
    assert (
        busiest_hour(_models(spanning, _read(119, 120, 400, "late"))).requests
        == 900
    )


def test_each_hour_opens_at_a_reads_end():
    hour = busiest_hour(_models(_read(0, 1, 10, "1"), _read(30, 45, 20, "2")))

    assert hour.start == _at(1)
    assert hour.requests == 30


def test_an_hour_after_a_reads_end_finds_a_read_starting_an_hour_later():
    with pytest.raises(ApiRequestLimitBreachedError):
        _refuse(_read(0, 1, 600, "a"), _read(61, 200, 401, "b"))


def test_a_read_starting_a_second_after_that_hour_is_apart():
    later = api_read(
        "pull request b",
        started_at=(_at(61) + timedelta(seconds=1)).isoformat(),
        ended_at=_at(200).isoformat(),
        requests_made=401,
        counted_by="tool",
    )

    _refuse(_read(0, 1, 600, "a"), later)


def test_no_reads_have_no_busiest_hour():
    assert busiest_hour([]) is None


def _brute_force(reads: list[ApiRead]) -> int:
    first = min(read.span.started_at for read in reads) - HOUR
    last = max(read.span.ended_at for read in reads)
    busiest = 0
    start = first
    while start <= last:
        end = start + HOUR
        busiest = max(
            busiest,
            sum(
                read.requests_made
                for read in reads
                if read.span.started_at <= end and read.span.ended_at >= start
            ),
        )
        start += timedelta(minutes=1)
    return busiest


def test_the_busiest_hour_is_the_busiest_of_every_hour():
    rng = random.Random(1027)
    for _ in range(200):
        reads = []
        for index in range(rng.randint(1, 20)):
            start = rng.randint(0, 360)
            reads.append(
                _read(
                    start,
                    start + rng.randint(0, 180),
                    rng.randint(0, 400),
                    str(index),
                )
            )
        models = _models(*reads)

        assert busiest_hour(models).requests == _brute_force(models), reads
