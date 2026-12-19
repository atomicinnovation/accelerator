import json

import pytest

from tasks.shared.cache_entries import (
    CacheDeletionError,
    CacheEntry,
    CacheListingError,
)
from tasks.shared.github_actions_cache import GhActionsCache
from tests.unit.tasks.stub_gh import StubGh

PREFIX = "v0-rust-0123-check-cli-Linux-x64-"
MAIN = "refs/heads/main"
PULL_REQUEST = "refs/pull/306/merge"


def _listing(*entries: CacheEntry) -> str:
    return json.dumps(
        [{"id": e.id, "key": e.key, "ref": e.ref} for e in entries]
    )


ON_MAIN = CacheEntry(1, f"{PREFIX}b1c81373-eaddbe4b", MAIN)
ALSO_ON_MAIN = CacheEntry(2, f"{PREFIX}b1c81373-6c8ce6eb", MAIN)
ON_A_PULL_REQUEST = CacheEntry(3, f"{PREFIX}b1c81373-eaddbe4b", PULL_REQUEST)
ANOTHER_PREFIX = CacheEntry(4, "v0-rust-0123-check-cli-Darwin-arm64-x", MAIN)


def test_lists_the_main_entries_under_the_prefix(stub_gh: StubGh):
    stub_gh.answer("cache list", stdout=_listing(ON_MAIN, ALSO_ON_MAIN))

    entries = GhActionsCache().on_main(PREFIX)

    assert entries == [ON_MAIN, ALSO_ON_MAIN]
    assert stub_gh.calls == [
        [
            "cache",
            "list",
            "--ref",
            MAIN,
            "--key",
            PREFIX,
            "--limit",
            "1000",
            "--json",
            "id,key,ref",
        ]
    ]


def test_keeps_only_main_entries_whose_key_starts_with_the_prefix(
    stub_gh: StubGh,
):
    stub_gh.answer(
        "cache list",
        stdout=_listing(ON_MAIN, ON_A_PULL_REQUEST, ANOTHER_PREFIX),
    )

    assert GhActionsCache().on_main(PREFIX) == [ON_MAIN]


def test_counts_the_main_entries_under_the_prefix(stub_gh: StubGh):
    stub_gh.answer(
        "cache list",
        stdout=_listing(ON_MAIN, ALSO_ON_MAIN, ON_A_PULL_REQUEST),
    )

    assert GhActionsCache().count_on_main(PREFIX) == 2


def test_a_failed_listing_is_a_listing_error(stub_gh: StubGh):
    stub_gh.answer("cache list", stderr="HTTP 403: forbidden", exit_code=1)

    with pytest.raises(CacheListingError, match="HTTP 403"):
        GhActionsCache().on_main(PREFIX)


def test_an_unreadable_listing_is_a_listing_error(stub_gh: StubGh):
    stub_gh.answer("cache list", stdout="not json")

    with pytest.raises(CacheListingError):
        GhActionsCache().on_main(PREFIX)


def test_deletes_an_entry_by_its_id(stub_gh: StubGh):
    GhActionsCache().delete(ON_MAIN)

    assert stub_gh.calls == [["cache", "delete", "1"]]


def test_a_failed_deletion_names_the_entry(stub_gh: StubGh):
    stub_gh.answer("cache delete", stderr="HTTP 403: forbidden", exit_code=1)

    with pytest.raises(CacheDeletionError) as raised:
        GhActionsCache().delete(ON_MAIN)

    assert raised.value.entry == ON_MAIN
    assert ON_MAIN.key in str(raised.value)


def test_an_entry_already_gone_counts_as_deleted(stub_gh: StubGh):
    stub_gh.answer(
        "cache delete",
        stderr="X Could not find a cache matching 1 in owner/repo\n",
        exit_code=1,
    )

    GhActionsCache().delete(ON_MAIN)
