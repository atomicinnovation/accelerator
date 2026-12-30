import pytest

from tasks.shared.baseline_coverage.errors import UnreadableHistoryError
from tasks.shared.baseline_coverage.history_refusals import RefusingHistory
from tasks.shared.baseline_coverage.wiring import live_history
from tasks.shared.build_measurement.errors import HistoryError
from tasks.shared.build_measurement.history import GitHistory, JjHistory
from tests.unit.tasks.shared.baseline_coverage.histories import FakeTree
from tests.unit.tasks.shared.build_measurement.repositories import (
    GitRepository,
    JjRepository,
    isolate,
)

_COMMIT = "0123456789abcdef0123456789abcdef01234567"
_ARGV = ("git", "rev-list", "--no-walk", _COMMIT)
_STDERR = "fatal: not a git repository"


class _UnreadableHistory:
    def _refuse(self):
        raise HistoryError(_ARGV, _STDERR)

    def has_commit(self, commit):
        self._refuse()

    def is_ancestor(self, ancestor, descendant):
        self._refuse()

    def changed_paths(self, commit):
        self._refuse()

    def tree_before(self, commit):
        self._refuse()


class _UnreadableTree:
    def holds(self, path):
        return True

    def text_of(self, path):
        raise HistoryError(_ARGV, _STDERR)


class _HistoryOfUnreadableTrees:
    def tree_before(self, commit):
        return _UnreadableTree()


class _AnsweringHistory:
    def has_commit(self, commit):
        return commit == _COMMIT

    def is_ancestor(self, ancestor, descendant):
        return (ancestor, descendant) == (_COMMIT, _COMMIT)

    def changed_paths(self, commit):
        return ("tasks/a.py",) if commit == _COMMIT else ()

    def tree_before(self, commit):
        return FakeTree({"a.txt": "a"})


_ASKS = {
    "has_commit": lambda history: history.has_commit(_COMMIT),
    "is_ancestor": lambda history: history.is_ancestor(_COMMIT, _COMMIT),
    "changed_paths": lambda history: history.changed_paths(_COMMIT),
    "tree_before": lambda history: history.tree_before(_COMMIT),
}


@pytest.mark.parametrize("ask", _ASKS.values(), ids=_ASKS)
def test_a_history_that_cannot_be_read_is_refused_naming_the_command(ask):
    with pytest.raises(UnreadableHistoryError) as refused:
        ask(RefusingHistory(_UnreadableHistory()))

    message = str(refused.value)
    assert "git rev-list --no-walk" in message
    assert _STDERR in message
    assert "; " in message
    assert isinstance(refused.value.__cause__, HistoryError)


def test_a_tree_whose_files_cannot_be_read_is_refused_naming_the_command():
    tree = RefusingHistory(_HistoryOfUnreadableTrees()).tree_before(_COMMIT)

    with pytest.raises(UnreadableHistoryError, match="git rev-list --no-walk"):
        tree.text_of("a.txt")


def test_a_readable_history_answers_through_the_refusals():
    history = RefusingHistory(_AnsweringHistory())

    assert history.has_commit(_COMMIT)
    assert not history.has_commit("f" * 40)
    assert history.is_ancestor(_COMMIT, _COMMIT)
    assert history.changed_paths(_COMMIT) == ("tasks/a.py",)
    tree = history.tree_before(_COMMIT)
    assert tree.holds("a.txt")
    assert not tree.holds("b.txt")
    assert tree.text_of("a.txt") == "a"


@pytest.mark.parametrize(
    ("repository_type", "adapter"),
    [(JjRepository, JjHistory), (GitRepository, GitHistory)],
    ids=["jj", "git"],
)
def test_the_live_history_reads_the_checkout_through_its_kinds_adapter(
    repository_type, adapter, monkeypatch, tmp_path
):
    isolate(monkeypatch, tmp_path)
    repository = repository_type(tmp_path / "repo")
    base = repository.commit({"a.txt": "a"}, "base")
    child = repository.commit({"tasks/b.py": "b"}, "child")

    history = live_history(repository.root)

    assert isinstance(history, RefusingHistory)
    assert isinstance(history.history, adapter)
    assert history.has_commit(child)
    assert history.is_ancestor(base, child)
    assert history.changed_paths(child) == ("tasks/b.py",)


def test_a_directory_that_is_no_checkout_is_refused_naming_it(tmp_path):
    with pytest.raises(UnreadableHistoryError, match=str(tmp_path)) as refused:
        live_history(tmp_path)

    assert "; " in str(refused.value)
