import json
import multiprocessing
import os
from datetime import UTC, datetime, timedelta

import pytest

from tasks.ci_experiment.api_requests import (
    API_REQUEST_LIMIT,
    ApiRequestFile,
    ApiRequestLimitReachedError,
    ApiRequestRecord,
    ApiRequestRecordUnreadableError,
    CountedGh,
    UncountedPaginationError,
    record_path_of,
)
from tasks.ci_experiment.github_repository import GitHubRepository
from tasks.ci_experiment.refusals import (
    ChangeRequiredError,
    TransientRefusalError,
)
from tests.unit.tasks.ci_experiment.concurrent_reservations import (
    REPOSITORY,
    reserve_from,
)

NOW = datetime(2026, 12, 20, 12, 0, tzinfo=UTC)
HOUR = timedelta(hours=1)


class FixedClock:
    def __init__(self, moment: datetime) -> None:
        self.moment = moment

    def __call__(self) -> datetime:
        return self.moment


def _record_with(path, requests: list[datetime]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps({"requests": [moment.isoformat() for moment in requests]})
    )


def _recorded(path) -> list[str]:
    return json.loads(path.read_text())["requests"]


def test_the_record_lives_under_the_state_home_by_repository(state_home_in_tmp):
    assert record_path_of(REPOSITORY) == (
        state_home_in_tmp
        / "accelerator/ci-experiment/atomic/accelerator/api-requests.json"
    )


@pytest.mark.parametrize("state_home", [None, "", "relative/state"])
def test_without_an_absolute_state_home_the_record_lives_in_local_state(
    state_home, tmp_path, monkeypatch
):
    monkeypatch.setenv("HOME", str(tmp_path))
    if state_home is None:
        monkeypatch.delenv("XDG_STATE_HOME")
    else:
        monkeypatch.setenv("XDG_STATE_HOME", state_home)

    assert record_path_of(REPOSITORY) == (
        tmp_path
        / ".local/state/accelerator/ci-experiment/atomic/accelerator"
        / "api-requests.json"
    )


def test_a_missing_record_counts_no_requests(tmp_path):
    record = ApiRequestRecord(
        ApiRequestFile(tmp_path / "api-requests.json"), now=FixedClock(NOW)
    )

    assert record.count() == 0


def test_a_reservation_records_the_request(tmp_path):
    path = tmp_path / "api-requests.json"
    record = ApiRequestRecord(ApiRequestFile(path), now=FixedClock(NOW))

    record.reserve()

    assert record.count() == 1
    assert _recorded(path) == [NOW.isoformat()]


def test_one_request_below_the_limit_is_reserved(tmp_path):
    path = tmp_path / "api-requests.json"
    _record_with(path, [NOW - timedelta(minutes=30)] * 999)
    record = ApiRequestRecord(ApiRequestFile(path), now=FixedClock(NOW))

    record.reserve()

    assert record.count() == API_REQUEST_LIMIT


def test_at_the_limit_a_reservation_is_refused_and_records_nothing(tmp_path):
    path = tmp_path / "api-requests.json"
    oldest = NOW - timedelta(minutes=50)
    _record_with(path, [oldest] + [NOW - timedelta(minutes=10)] * 999)
    before = path.read_text()
    record = ApiRequestRecord(ApiRequestFile(path), now=FixedClock(NOW))

    with pytest.raises(ApiRequestLimitReachedError) as refused:
        record.reserve()

    assert isinstance(refused.value, TransientRefusalError)
    assert "1000 GitHub API requests an hour" in str(refused.value)
    assert "1000 requests in the last hour" in str(refused.value)
    assert (oldest + HOUR).isoformat() in str(refused.value)
    assert path.read_text() == before


def test_a_request_drops_out_of_the_count_exactly_at_the_hour(tmp_path):
    path = tmp_path / "api-requests.json"
    _record_with(path, [NOW - HOUR + timedelta(microseconds=1), NOW - HOUR])

    assert (
        ApiRequestRecord(ApiRequestFile(path), now=FixedClock(NOW)).count() == 1
    )


def test_requests_that_left_the_hour_free_their_place(tmp_path):
    path = tmp_path / "api-requests.json"
    _record_with(path, [NOW - HOUR] * API_REQUEST_LIMIT)
    record = ApiRequestRecord(ApiRequestFile(path), now=FixedClock(NOW))

    record.reserve()

    assert _recorded(path) == [NOW.isoformat()]


def test_a_smaller_limit_is_reached_sooner(tmp_path):
    record = ApiRequestRecord(
        ApiRequestFile(tmp_path / "api-requests.json"),
        limit=1,
        now=FixedClock(NOW),
    )
    record.reserve()

    with pytest.raises(ApiRequestLimitReachedError):
        record.reserve()


@pytest.mark.parametrize(
    "content",
    [
        "not json",
        "[]",
        '{"requests": "2026-12-20T12:00:00+00:00"}',
        '{"requests": ["yesterday"]}',
        '{"requests": ["2026-12-20T12:00:00"]}',
        '{"requests": [12]}',
        "",
    ],
)
def test_an_unreadable_record_refuses_every_reservation(content, tmp_path):
    path = tmp_path / "api-requests.json"
    path.write_text(content)
    modified = datetime(2026, 12, 20, 11, 15, tzinfo=UTC)
    os.utime(path, (modified.timestamp(), modified.timestamp()))
    record = ApiRequestRecord(ApiRequestFile(path), now=FixedClock(NOW))

    for attempt in (record.reserve, record.count):
        with pytest.raises(ApiRequestRecordUnreadableError) as refused:
            attempt()

        assert isinstance(refused.value, ChangeRequiredError)
        assert str(path) in str(refused.value)
        assert modified.isoformat() in str(refused.value)
        assert (modified + HOUR).isoformat() in str(refused.value)
    assert path.read_text() == content


def test_two_processes_reserving_at_once_lose_no_request(tmp_path):
    spawn = multiprocessing.get_context("spawn")
    barrier = spawn.Barrier(2)
    reservations = 200
    workers = []
    for workspace in ("first-workspace", "second-workspace"):
        working_directory = tmp_path / workspace
        working_directory.mkdir()
        workers.append(
            spawn.Process(
                target=reserve_from,
                args=(working_directory, barrier, reservations),
            )
        )

    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(timeout=120)

    assert [worker.exitcode for worker in workers] == [0, 0]
    assert ApiRequestRecord.of(REPOSITORY).count() == 2 * reservations


class RecordingGh:
    def __init__(self, record: ApiRequestRecord) -> None:
        self.record = record
        self.calls: list[tuple[list[str], int]] = []

    def __call__(self, argv) -> str:
        self.calls.append((list(argv), self.record.count()))
        return "answer"


def test_counted_gh_reserves_a_request_before_running_gh(tmp_path):
    record = ApiRequestRecord(
        ApiRequestFile(tmp_path / "api-requests.json"), now=FixedClock(NOW)
    )
    gh = RecordingGh(record)

    answer = CountedGh(record, gh)(["api", "repos/atomic/accelerator"])

    assert answer == "answer"
    assert gh.calls == [(["api", "repos/atomic/accelerator"], 1)]


def test_counted_gh_runs_nothing_when_the_limit_is_reached(tmp_path):
    record = ApiRequestRecord(
        ApiRequestFile(tmp_path / "api-requests.json"),
        limit=0,
        now=FixedClock(NOW),
    )
    gh = RecordingGh(record)

    with pytest.raises(ApiRequestLimitReachedError):
        CountedGh(record, gh)(["api", "repos/atomic/accelerator"])

    assert gh.calls == []


@pytest.mark.parametrize("flag", ["--paginate", "--paginate=true"])
def test_counted_gh_refuses_a_paginated_request_it_could_not_count(
    flag, tmp_path
):
    record = ApiRequestRecord(
        ApiRequestFile(tmp_path / "api-requests.json"), now=FixedClock(NOW)
    )
    gh = RecordingGh(record)

    with pytest.raises(UncountedPaginationError):
        CountedGh(record, gh)(["api", flag, "repos/atomic/accelerator/runs"])

    assert gh.calls == []
    assert record.count() == 0


def test_the_record_belongs_to_the_repository_not_the_working_directory(
    tmp_path, monkeypatch
):
    other = GitHubRepository(owner="atomic", name="other")
    monkeypatch.chdir(tmp_path)

    assert record_path_of(REPOSITORY) != record_path_of(other)
    assert not record_path_of(REPOSITORY).is_relative_to(tmp_path)


def test_a_record_gone_before_its_refusal_is_described_still_refuses(tmp_path):
    refusal = ApiRequestRecordUnreadableError(tmp_path / "gone.json", "bad")

    assert "gone.json" in str(refusal)
    assert "an hour after the harness's last request" in str(refusal)
