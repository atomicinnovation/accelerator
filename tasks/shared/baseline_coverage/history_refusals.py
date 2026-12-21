import shlex
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass

from tasks.shared.baseline_coverage.commit_history import CommitHistory
from tasks.shared.baseline_coverage.errors import UnreadableHistoryError
from tasks.shared.build_measurement.errors import HistoryError


@contextmanager
def _read_as_commit_history() -> Iterator[None]:
    try:
        yield
    except HistoryError as error:
        raise UnreadableHistoryError(
            f"the history of the runs could not be read: "
            f"{shlex.join(error.argv)} failed with {error.stderr}; name a jj "
            f"or git checkout that holds the runs' history with --checkout"
        ) from error


@dataclass(frozen=True, slots=True)
class RefusingHistory:
    history: CommitHistory

    def has_commit(self, commit: str) -> bool:
        with _read_as_commit_history():
            return self.history.has_commit(commit)

    def is_ancestor(self, ancestor: str, descendant: str) -> bool:
        with _read_as_commit_history():
            return self.history.is_ancestor(ancestor, descendant)

    def changed_paths(self, commit: str) -> tuple[str, ...]:
        with _read_as_commit_history():
            return self.history.changed_paths(commit)
