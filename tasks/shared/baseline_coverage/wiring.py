from pathlib import Path

from tasks.shared.baseline_coverage.commit_history import CommitHistory
from tasks.shared.baseline_coverage.errors import UnreadableHistoryError
from tasks.shared.baseline_coverage.history_refusals import RefusingHistory
from tasks.shared.baseline_coverage.test_layouts import (
    TestLayouts,
    repository_test_layouts,
)
from tasks.shared.build_measurement.history import GitHistory, JjHistory
from tasks.shared.repository import NotARepositoryError, repository_kind


def live_history(root: Path) -> CommitHistory:
    try:
        kind = repository_kind(root)
    except NotARepositoryError as error:
        raise UnreadableHistoryError(
            f"the history of the runs is read from a jj or git checkout, "
            f"and {root} is neither; name the repository's checkout with "
            f"--checkout"
        ) from error
    return RefusingHistory(JjHistory(root) if kind.is_jj else GitHistory(root))


def live_test_layouts(history: CommitHistory) -> TestLayouts:
    return repository_test_layouts(history)
