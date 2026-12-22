import shlex
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from tasks.shared.baseline_inventory.ancestry import CommitAncestry
from tasks.shared.baseline_inventory.errors import UnreadableAncestryError
from tasks.shared.build_measurement.errors import HistoryError
from tasks.shared.build_measurement.history import GitHistory, JjHistory
from tasks.shared.repository import NotARepositoryError, repository_kind


@contextmanager
def _read_as_ancestry(root: Path) -> Iterator[None]:
    try:
        yield
    except HistoryError as error:
        raise UnreadableAncestryError(
            f"the ancestry of the runs could not be read: "
            f"{shlex.join(error.argv)} failed with {error.stderr}; run the "
            f"task from a checkout at {root} that holds the runs' history"
        ) from error


@dataclass(frozen=True, slots=True)
class _CheckoutAncestry:
    history: JjHistory | GitHistory

    def has_commit(self, commit: str) -> bool:
        with _read_as_ancestry(self.history.root):
            return self.history.has_commit(commit)

    def is_ancestor(self, ancestor: str, descendant: str) -> bool:
        with _read_as_ancestry(self.history.root):
            return self.history.is_ancestor(ancestor, descendant)


def live_ancestry(root: Path) -> CommitAncestry:
    try:
        kind = repository_kind(root)
    except NotARepositoryError as error:
        raise UnreadableAncestryError(
            f"the ancestry of the runs is read from a jj or git checkout, "
            f"and {root} is neither; run the task from the repository's "
            f"checkout"
        ) from error
    history = JjHistory(root) if kind.is_jj else GitHistory(root)
    return _CheckoutAncestry(history)
