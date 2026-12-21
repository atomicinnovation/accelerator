from datetime import UTC, datetime, timedelta

import pytest
from invoke import Exit

from tasks.ci_experiment.cache_quota import (
    QUOTA_BYTES,
    ExperimentCacheEntry,
    GhExperimentCaches,
    RepositoryCacheUsage,
    entries_to_evict,
    trim_to_quota,
)
from tasks.ci_experiment.commands import quota_with
from tasks.ci_experiment.refusals import (
    ChangeRequiredError,
    GhRequestFailedError,
    GhRequestRejectedError,
)
from tests.unit.tasks.ci_experiment.actions_api import REPOSITORY
from tests.unit.tasks.ci_experiment.cache_api import (
    STORAGE_LIMIT,
    USAGE,
    FakeCaches,
    cache_record,
)

MOMENT = datetime(2026, 12, 20, 12, 0, tzinfo=UTC)
GB = 10**9
LISTING = (
    f"repos/{REPOSITORY}/actions/caches?key=ci-experiment-&per_page=100&page="
)


def _entry(
    cache_id: int,
    size: int,
    *,
    used_hours_ago: int = 0,
    created_hours_ago: int = 0,
    key: str | None = None,
) -> ExperimentCacheEntry:
    return ExperimentCacheEntry(
        id=cache_id,
        key=key or f"ci-experiment-probe-baseline-v0-rust-{cache_id}",
        size_in_bytes=size,
        last_accessed_at=MOMENT - timedelta(hours=used_hours_ago),
        created_at=MOMENT - timedelta(hours=created_hours_ago),
    )


def _ids(entries) -> list[int]:
    return [entry.id for entry in entries]


def test_the_quota_is_twenty_billion_bytes():
    assert QUOTA_BYTES == 20 * GB


def test_at_exactly_the_quota_nothing_is_evicted():
    entries = [_entry(1, 12 * GB), _entry(2, 8 * GB)]

    assert entries_to_evict(entries) == []


def test_one_byte_past_the_quota_evicts_the_least_recently_used():
    entries = [
        _entry(1, 12 * GB, used_hours_ago=1),
        _entry(2, 8 * GB + 1, used_hours_ago=2),
    ]

    assert _ids(entries_to_evict(entries)) == [2]


def test_the_least_recently_used_go_first_until_within_the_quota():
    entries = [
        _entry(1, 9 * GB, used_hours_ago=1),
        _entry(2, 9 * GB, used_hours_ago=5),
        _entry(3, 9 * GB, used_hours_ago=3),
        _entry(4, 9 * GB, used_hours_ago=4),
    ]

    assert _ids(entries_to_evict(entries)) == [2, 4]


def test_among_equal_last_use_the_oldest_created_goes_first():
    entries = [
        _entry(1, 11 * GB, used_hours_ago=2, created_hours_ago=3),
        _entry(2, 11 * GB, used_hours_ago=2, created_hours_ago=9),
    ]

    assert _ids(entries_to_evict(entries)) == [2]


def test_an_entry_outside_the_prefix_is_never_chosen_even_if_listed():
    entries = [
        _entry(1, 30 * GB, used_hours_ago=9, key="v0-rust-check-cli-main"),
        _entry(2, 15 * GB, used_hours_ago=1),
        _entry(3, 10 * GB, used_hours_ago=2),
    ]

    assert _ids(entries_to_evict(entries)) == [3]


def test_an_entry_names_the_slug_whose_experiment_saved_it():
    entry = _entry(
        1, GB, key="ci-experiment-aa-check-cli-candidate-mise-cli-v1-linux"
    )

    assert entry.slug == "aa-check-cli"


def _fake(*sizes_and_ages: tuple[int, int], **options) -> FakeCaches:
    return FakeCaches(
        [
            cache_record(
                cache_id,
                f"ci-experiment-slug-{cache_id}-baseline-v0-rust",
                size,
                last_accessed_at=MOMENT - timedelta(hours=age),
                created_at=MOMENT - timedelta(hours=age + 1),
            )
            for cache_id, (size, age) in enumerate(sizes_and_ages, start=1)
        ],
        **options,
    )


def test_the_prefix_is_listed_a_page_at_a_time_until_a_short_page():
    fake = _fake(*[(GB, 1)] * 150)

    entries = GhExperimentCaches(REPOSITORY, fake).entries()

    assert len(entries) == 150
    assert fake.calls == [["api", f"{LISTING}1"], ["api", f"{LISTING}2"]]


def test_a_full_last_page_is_followed_by_an_empty_one():
    fake = _fake(*[(GB, 1)] * 100)

    GhExperimentCaches(REPOSITORY, fake).entries()

    assert fake.calls == [["api", f"{LISTING}1"], ["api", f"{LISTING}2"]]


def test_an_entry_is_deleted_by_its_id():
    fake = _fake((GB, 1))
    caches = GhExperimentCaches(REPOSITORY, fake)

    caches.delete(caches.entries()[0])

    assert fake.calls[-1] == [
        "api",
        f"repos/{REPOSITORY}/actions/caches/1",
        "-X",
        "DELETE",
    ]
    assert fake.caches == []


def test_the_repositorys_cache_usage_is_read_against_its_limit():
    fake = FakeCaches()
    fake.repository_bytes = 236 * GB
    fake.limit_gb = 250

    usage = GhExperimentCaches(REPOSITORY, fake).repository_usage()

    assert usage == RepositoryCacheUsage(236 * GB, 250 * GB)
    assert fake.calls == [["api", USAGE], ["api", STORAGE_LIMIT]]


@pytest.mark.parametrize(
    ("used", "room"),
    [(230 * GB - 1, True), (230 * GB, True), (230 * GB + 1, False)],
    ids=["just under", "at", "just over"],
)
def test_a_saving_experiment_has_room_only_while_its_quota_fits_the_limit(
    used, room
):
    usage = RepositoryCacheUsage(used, 250 * GB)

    assert usage.has_room_to_save is room


@pytest.mark.parametrize(
    ("endpoint", "answer"),
    [
        (USAGE, "{}"),
        (USAGE, '{"active_caches_size_in_bytes": "many"}'),
        (STORAGE_LIMIT, "{}"),
        (STORAGE_LIMIT, '{"max_cache_size_gb": true}'),
    ],
)
def test_a_malformed_usage_answer_is_a_failed_read(endpoint, answer):
    fake = FakeCaches()

    def answering(argv):
        return answer if argv[-1] == endpoint else fake(argv)

    with pytest.raises(GhRequestFailedError, match=endpoint):
        GhExperimentCaches(REPOSITORY, answering).repository_usage()


def test_a_malformed_listing_is_a_failed_read():
    def answer(argv):
        return '{"actions_caches": [{"id": "x"}]}'

    with pytest.raises(GhRequestFailedError, match="actions/caches"):
        GhExperimentCaches(REPOSITORY, answer).entries()


def test_trimming_deletes_the_rest_when_one_deletion_answers_404():
    fake = _fake((10 * GB, 5), (10 * GB, 4), (10 * GB, 3), (10 * GB, 1))
    fake.vanished.add(1)

    trim = trim_to_quota(GhExperimentCaches(REPOSITORY, fake))

    assert fake.deletions == [1, 2]
    assert _ids(trim.evicted) == [1, 2]
    assert fake.total <= QUOTA_BYTES


def test_a_deletion_refused_other_than_404_stops_the_trim():
    fake = _fake((10 * GB, 5), (10 * GB, 4), (10 * GB, 3), (10 * GB, 1))
    fake.refused_deletions[1] = "gh: Forbidden (HTTP 403)"

    with pytest.raises(ChangeRequiredError) as refused:
        trim_to_quota(GhExperimentCaches(REPOSITORY, fake))

    cause = refused.value.__cause__
    assert isinstance(cause, GhRequestRejectedError)
    assert cause.status == 403
    assert fake.deletions == [1]
    assert len(fake.caches) == 4


@pytest.mark.parametrize(
    ("refusal", "exit_code"),
    [("gh: Bad Gateway (HTTP 502)", 75), ("gh: Forbidden (HTTP 403)", 1)],
    ids=["clears by waiting", "needs a change"],
)
def test_a_trim_stopped_partway_names_what_it_had_deleted(refusal, exit_code):
    fake = _fake((10 * GB, 5), (10 * GB, 4), (10 * GB, 3), (10 * GB, 1))
    fake.refused_deletions[2] = refusal

    with pytest.raises(Exit) as refused:
        quota_with(GhExperimentCaches(REPOSITORY, fake), dry_run=False)

    message = str(refused.value.message)
    assert refused.value.code == exit_code
    assert "ci-experiment-slug-1-baseline-v0-rust" in message
    assert "slug-1" in message
    assert "ci-experiment-slug-2-baseline-v0-rust" not in message
    assert refusal in message
    assert fake.deletions == [1, 2]


def test_trimming_leaves_the_prefix_within_the_quota_and_names_the_slugs():
    fake = _fake((15 * GB, 5), (15 * GB, 4), (6 * GB, 1))

    trim = trim_to_quota(GhExperimentCaches(REPOSITORY, fake))

    assert fake.deletions == [1, 2]
    assert trim.total_after == 6 * GB == fake.total
    assert trim.slugs == ("slug-1", "slug-2")


def test_trimming_entries_outside_the_listed_prefix_touches_none_of_them():
    fake = _fake((15 * GB, 5), (15 * GB, 4), honours_the_key_filter=False)
    fake.caches.append(
        cache_record(
            9,
            "v0-rust-check-cli-main",
            40 * GB,
            last_accessed_at=MOMENT - timedelta(days=9),
            created_at=MOMENT - timedelta(days=9),
        )
    )

    trim_to_quota(GhExperimentCaches(REPOSITORY, fake))

    assert fake.deletions == [1]


def test_each_page_and_deletion_is_one_request():
    fake = _fake(*[(GB, 1)] * 120, (10 * GB, 9))
    requests: list[list[str]] = []

    def counted(argv):
        requests.append(list(argv))
        return fake(argv)

    trim_to_quota(GhExperimentCaches(REPOSITORY, counted))

    assert requests == fake.calls
    assert len(requests) == 2 + len(fake.deletions)


def test_the_quota_command_prints_what_it_deleted_the_slugs_and_the_total():
    fake = _fake((15 * GB, 5), (15 * GB, 4), (6 * GB, 1))

    report = quota_with(GhExperimentCaches(REPOSITORY, fake), dry_run=False)

    assert "deleted ci-experiment-slug-1-baseline-v0-rust" in report
    assert "deleted ci-experiment-slug-2-baseline-v0-rust" in report
    assert "slug-1, slug-2" in report
    assert f"{6 * GB} bytes" in report
    assert fake.deletions == [1, 2]


def test_a_dry_run_prints_what_it_would_delete_and_deletes_nothing():
    fake = _fake((15 * GB, 5), (15 * GB, 4), (6 * GB, 1))

    report = quota_with(GhExperimentCaches(REPOSITORY, fake), dry_run=True)

    assert "would delete ci-experiment-slug-1-baseline-v0-rust" in report
    assert "would delete ci-experiment-slug-2-baseline-v0-rust" in report
    assert "slug-1, slug-2" in report
    assert f"{6 * GB} bytes" in report
    assert fake.deletions == []
    assert fake.total == 36 * GB


def test_a_prefix_within_the_quota_is_reported_untouched():
    fake = _fake((5 * GB, 1))

    report = quota_with(GhExperimentCaches(REPOSITORY, fake), dry_run=False)

    assert "nothing to delete" in report
    assert f"{5 * GB} bytes" in report
    assert fake.deletions == []


def test_a_failed_read_exits_75():
    def failing(argv):
        raise GhRequestFailedError("gh api x", "HTTP 502")

    with pytest.raises(Exit) as refused:
        quota_with(GhExperimentCaches(REPOSITORY, failing), dry_run=False)

    assert refused.value.code == 75


@pytest.mark.parametrize(
    ("dry_run", "deletions"), [(True, []), (False, [1, 2])]
)
def test_the_quota_task_deletes_only_when_not_a_dry_run(
    monkeypatch, capsys, dry_run, deletions
):
    from types import SimpleNamespace

    from invoke import Context

    from tasks.ci_experiment import commands

    fake = _fake((15 * GB, 5), (15 * GB, 4), (6 * GB, 1))
    monkeypatch.setattr(
        commands,
        "_live_ports",
        lambda: SimpleNamespace(
            experiment_caches=GhExperimentCaches(REPOSITORY, fake)
        ),
    )

    commands.quota.body(Context(), dry_run=dry_run)

    assert fake.deletions == deletions
    assert "ci-experiment-slug-1-baseline-v0-rust" in capsys.readouterr().out
