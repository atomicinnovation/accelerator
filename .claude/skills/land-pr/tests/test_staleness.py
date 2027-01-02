from datetime import UTC, datetime, timedelta

import pytest

TESTED_AT = datetime(2026, 3, 4, 5, 6, 7, tzinfo=UTC)
MARGIN = timedelta(seconds=60)
SECOND = timedelta(seconds=1)


@pytest.fixture
def staleness(script):
    return script("staleness")


@pytest.fixture
def merge(staleness):
    def build(number="18", merged_at=TESTED_AT, base="main"):
        return staleness.PullRequest(number, base, merged_at, 1, "c" * 40)

    return build


def added(path):
    return {"filename": path, "status": "added"}


def modified(path):
    return {"filename": path, "status": "modified"}


def removed(path):
    return {"filename": path, "status": "removed"}


def renamed(old, new):
    return {"filename": new, "previous_filename": old, "status": "renamed"}


@pytest.mark.parametrize(
    "merged_at",
    [TESTED_AT + SECOND, TESTED_AT, TESTED_AT - SECOND, TESTED_AT - MARGIN],
    ids=["after", "at-creation", "just-before", "at-the-margin"],
)
def test_a_merge_counts_from_a_minute_before_the_run(
    staleness, merge, merged_at
):
    other = merge(merged_at=merged_at)

    assert staleness.merged_since(TESTED_AT, "main", [other]) == [other]


@pytest.mark.parametrize(
    "other",
    [
        {"merged_at": TESTED_AT - MARGIN - SECOND},
        {"merged_at": None},
        {"base": "release"},
    ],
    ids=["earlier", "open", "another-base"],
)
def test_any_other_pull_request_does_not_count(staleness, merge, other):
    assert staleness.merged_since(TESTED_AT, "main", [merge(**other)]) == []


@pytest.fixture
def relation(staleness, merge):
    def between(own, theirs, ignored=(), own_count=None, their_count=None):
        return [
            str(related)
            for related in staleness.related_merges(
                staleness.changed_paths(own, own_count or len(own)),
                [merge()],
                lambda _: staleness.changed_paths(
                    theirs, their_count or len(theirs)
                ),
                ignored,
            )
        ]

    return between


@pytest.mark.parametrize(
    ("own", "theirs", "shared"),
    [
        (renamed("old", "new"), modified("old"), "old"),
        (modified("old"), renamed("old", "new"), "old"),
        (renamed("old", "new"), modified("new"), "new"),
        (removed("gone"), modified("gone"), "gone"),
        (added("fresh"), added("fresh"), "fresh"),
    ],
    ids=[
        "renamed-from",
        "renamed-from-by-the-other",
        "renamed-to",
        "deleted",
        "added-by-both",
    ],
)
def test_two_changes_of_one_path_are_related(relation, own, theirs, shared):
    assert relation([own], [theirs]) == [f"#18 changed {shared}"]


def test_changes_of_different_paths_are_not_related(relation):
    assert relation([modified("a")], [modified("b")]) == []


def test_long_lists_are_related_by_their_last_path(relation):
    own = [modified(f"own/{n}") for n in range(120)] + [modified("shared")]
    theirs = [modified(f"their/{n}") for n in range(120)] + [modified("shared")]

    assert relation(own, theirs) == ["#18 changed shared"]


def test_a_path_under_an_ignored_prefix_relates_nothing(relation):
    files = [modified("meta/work/a.md")]

    assert relation(files, files, ignored=["meta/"]) == []
    assert relation(files, files) == ["#18 changed meta/work/a.md"]


def test_an_ignored_folder_does_not_cover_a_longer_name(relation):
    files = [modified("metadata/a.md")]

    assert relation(files, files, ignored=["meta/"]) == [
        "#18 changed metadata/a.md"
    ]


@pytest.mark.parametrize(
    "counts", [{"own_count": 2}, {"their_count": 2}], ids=["own", "theirs"]
)
def test_an_incomplete_list_relates_whatever_it_holds(relation, counts):
    assert relation([modified("a")], [modified("b")], **counts) == [
        "#18 (file list incomplete)"
    ]


def test_the_shared_paths_are_named_in_order(relation):
    files = [modified("b"), modified("c"), modified("a")]

    assert relation(files, files[::-1]) == ["#18 changed a, b, c"]
