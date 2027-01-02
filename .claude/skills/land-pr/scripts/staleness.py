"""Which merges since a pull request's CI run make its result stale."""

from collections.abc import Callable, Collection, Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta

GITHUB_MERGES_THE_BASE_BEFORE_IT_CREATES_THE_RUN = timedelta(minutes=1)


@dataclass(frozen=True)
class PullRequest:
    number: str
    base: str
    merged_at: datetime | None
    changed_files: int
    merge_commit: str | None


@dataclass(frozen=True)
class ChangedPaths:
    paths: frozenset[str]
    complete: bool

    def without(self, prefixes: Collection[str]) -> ChangedPaths:
        return ChangedPaths(
            frozenset(
                path
                for path in self.paths
                if not path.startswith(tuple(prefixes))
            ),
            self.complete,
        )


def changed_paths(files: Iterable[dict], expected: int) -> ChangedPaths:
    files = list(files)
    named = (
        path
        for file in files
        for path in (file["filename"], file.get("previous_filename"))
    )
    return ChangedPaths(
        frozenset(path for path in named if path), len(files) >= expected
    )


@dataclass(frozen=True)
class RelatedMerge:
    number: str
    shared: tuple[str, ...]
    complete: bool

    def __str__(self) -> str:
        if not self.complete:
            return f"#{self.number} (file list incomplete)"
        return f"#{self.number} changed {', '.join(self.shared)}"


def merged_since(
    tested_at: datetime, base: str, others: Iterable[PullRequest]
) -> list[PullRequest]:
    earliest = tested_at - GITHUB_MERGES_THE_BASE_BEFORE_IT_CREATES_THE_RUN
    return [
        other
        for other in others
        if other.merged_at is not None
        and other.merged_at >= earliest
        and other.base == base
    ]


def related_merges(
    own: ChangedPaths,
    merges: Iterable[PullRequest],
    paths_of: Callable[[PullRequest], ChangedPaths],
    ignored: Collection[str],
) -> list[RelatedMerge]:
    counted = own.without(ignored)
    related = []
    for merge in merges:
        theirs = paths_of(merge).without(ignored)
        complete = counted.complete and theirs.complete
        shared = tuple(sorted(counted.paths & theirs.paths))
        if shared or not complete:
            related.append(RelatedMerge(merge.number, shared, complete))
    return related
