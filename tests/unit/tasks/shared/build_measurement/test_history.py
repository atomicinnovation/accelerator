import shlex
from collections.abc import Callable, Sequence
from pathlib import Path

import pytest

from tasks.shared.build_measurement.errors import HistoryError
from tasks.shared.build_measurement.history import (
    GitHistory,
    JjHistory,
    checked_run,
)
from tasks.shared.build_measurement.provenance import (
    History,
    differing_paths,
    measured_commit,
)
from tests.unit.tasks.shared.build_measurement.repositories import (
    GitRepository,
    JjRepository,
    isolate,
)
from tests.unit.tasks.shared.build_measurement.repository_templates import (
    RepositoryTemplates,
    TemplatedRepository,
)

_KEPT_RECORD = {"meta/measurements/build_x.json": "{}"}


class _HistoryOfACopy:
    """Copies the repository from its template at the first question."""

    def __init__(
        self, repository: TemplatedRepository, adapter: Callable[..., History]
    ) -> None:
        self._repository = repository
        self._adapter = adapter

    def __getattr__(self, name: str):
        return getattr(self._adapter(self._repository.root), name)


@pytest.fixture(scope="module")
def templates(new_folder):
    return RepositoryTemplates(new_folder)


@pytest.fixture(
    params=[(JjRepository, JjHistory), (GitRepository, GitHistory)],
    ids=["jj", "git"],
)
def repository(request, monkeypatch, tmp_path, templates):
    isolate(monkeypatch, tmp_path)
    kind, adapter = request.param
    repo = TemplatedRepository(tmp_path / "repo", kind, templates)
    return repo, _HistoryOfACopy(repo, adapter)


def _write(root: Path, relative: str, content: str) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)


def test_an_uncommitted_kept_record_names_the_same_commit_and_matches(
    repository,
):
    repo, history = repository
    code = repo.commit({"a.txt": "a"}, "code")
    _write(repo.root, *next(iter(_KEPT_RECORD.items())))
    assert measured_commit(history) == code
    assert differing_paths(history, code) == ()


def test_a_committed_kept_record_names_the_same_commit_and_matches(
    repository,
):
    repo, history = repository
    code = repo.commit({"a.txt": "a"}, "code")
    repo.commit(_KEPT_RECORD, "record")
    assert measured_commit(history) == code
    assert differing_paths(history, code) == ()


def test_an_edit_outside_measurements_does_not_match(repository):
    repo, history = repository
    code = repo.commit({"a.txt": "a"}, "code")
    _write(repo.root, "a.txt", "edited")
    assert differing_paths(history, code) == ("a.txt",)


def test_an_untracked_file_outside_measurements_does_not_match(repository):
    repo, history = repository
    code = repo.commit({"a.txt": "a"}, "code")
    _write(repo.root, "new.txt", "new")
    assert differing_paths(history, code) == ("new.txt",)


def test_a_clean_merge_is_measured_by_its_difference_from_its_first_parent(
    repository,
):
    repo, history = repository
    base = repo.commit({"a.txt": "a"}, "base")
    side = repo.commit({"b.txt": "b"}, "side")
    repo.checkout(base)
    main = repo.commit({"c.txt": "c"}, "main")
    merge = repo.merge(main, side)
    assert measured_commit(history) == merge
    assert differing_paths(history, merge) == ()


def test_a_merged_working_copy_follows_its_first_parent(monkeypatch, tmp_path):
    isolate(monkeypatch, tmp_path)
    repo = JjRepository(tmp_path / "repo")
    base = repo.commit({"a.txt": "a"}, "base")
    left = repo.commit({"b.txt": "b"}, "left")
    repo.checkout(base)
    repo.commit({"c.txt": "c"}, "right, the newer")
    right = repo.commit({"d.txt": "d"}, "right tip")
    repo.checkout(left, right)
    assert measured_commit(JjHistory(repo.root)) == left


def test_a_committed_non_ascii_path_is_named_as_written(repository):
    repo, history = repository
    code = repo.commit({"café.txt": "a"}, "code")
    assert history.changed_paths(code) == ("café.txt",)


def test_a_committed_move_names_both_the_source_and_the_target(repository):
    repo, history = repository
    repo.commit({"tests/test_a.py": "a"}, "code")
    move = repo.move("tests/test_a.py", "tests/moved/test_a.py", "move")
    assert sorted(history.changed_paths(move)) == [
        "tests/moved/test_a.py",
        "tests/test_a.py",
    ]


def test_an_uncommitted_non_ascii_path_is_named_as_written(repository):
    repo, history = repository
    code = repo.commit({"a.txt": "a"}, "code")
    _write(repo.root, "café.txt", "new")
    assert differing_paths(history, code) == ("café.txt",)


def test_a_gitignored_run_directory_does_not_break_the_match(repository):
    repo, history = repository
    code = repo.commit({".gitignore": "/.accelerator-measure/\n"}, "ignore")
    _write(repo.root, ".accelerator-measure/build/record.json", "{}")
    assert differing_paths(history, code) == ()


def test_a_failing_command_names_its_argv_and_stderr(repository):
    repo, history = repository
    repo.commit({"a.txt": "a"}, "code")
    with pytest.raises(HistoryError) as refused:
        history.changed_paths("0" * 40)
    assert "0" * 40 in shlex.join(refused.value.argv)
    assert refused.value.stderr
    assert refused.value.stderr in str(refused.value)
    assert shlex.join(refused.value.argv) in str(refused.value)


_ABSENT = "0123456789abcdef" * 2 + "01234567"


def test_a_held_commit_is_held_and_an_absent_one_is_not(repository):
    repo, history = repository
    code = repo.commit({"a.txt": "a"}, "code")
    assert history.has_commit(code)
    assert not history.has_commit(_ABSENT)


def test_a_commit_is_its_own_ancestor_and_its_parents(repository):
    repo, history = repository
    base = repo.commit({"a.txt": "a"}, "base")
    child = repo.commit({"b.txt": "b"}, "child")
    assert history.is_ancestor(base, child)
    assert history.is_ancestor(child, child)
    assert not history.is_ancestor(child, base)


def test_a_merges_second_parent_is_its_ancestor_and_a_sibling_is_not(
    repository,
):
    repo, history = repository
    base = repo.commit({"a.txt": "a"}, "base")
    side = repo.commit({"b.txt": "b"}, "side")
    repo.checkout(base)
    main = repo.commit({"c.txt": "c"}, "main")
    merge = repo.merge(main, side)
    assert history.is_ancestor(side, merge)
    assert not history.is_ancestor(side, main)
    assert not history.is_ancestor(main, side)


@pytest.mark.parametrize("adapter", [JjHistory, GitHistory])
def test_asking_ancestry_outside_a_repository_is_refused(
    adapter, monkeypatch, tmp_path
):
    isolate(monkeypatch, tmp_path)
    history = adapter(tmp_path)
    with pytest.raises(HistoryError):
        history.has_commit(_ABSENT)
    with pytest.raises(HistoryError):
        history.is_ancestor(_ABSENT, _ABSENT)


def test_the_tree_before_a_commit_lists_its_first_parents_paths(repository):
    repo, history = repository
    repo.commit({"a.txt": "a"}, "base")
    child = repo.commit({"cli/b c.txt": "b"}, "child")
    grandchild = repo.commit({"d.txt": "d"}, "grandchild")

    before_child = history.tree_before(child)
    before_grandchild = history.tree_before(grandchild)

    assert before_child.holds("a.txt")
    assert not before_child.holds("cli/b c.txt")
    assert before_grandchild.holds("cli/b c.txt")
    assert not before_grandchild.holds("d.txt")
    assert not before_grandchild.holds("cli")


def test_the_tree_before_a_merge_is_its_first_parents(repository):
    repo, history = repository
    base = repo.commit({"a.txt": "a"}, "base")
    side = repo.commit({"side.txt": "s"}, "side")
    repo.checkout(base)
    main = repo.commit({"main.txt": "m"}, "main")
    merge = repo.merge(main, side)

    tree = history.tree_before(merge)

    assert tree.holds("main.txt")
    assert not tree.holds("side.txt")


def test_the_tree_before_a_commit_gives_a_files_text(repository):
    repo, history = repository
    repo.commit({"cli/Cargo.toml": "[workspace]\nbefore = 1\n"}, "base")
    child = repo.commit({"cli/Cargo.toml": "after"}, "child")

    tree = history.tree_before(child)

    assert tree.text_of("cli/Cargo.toml") == "[workspace]\nbefore = 1\n"
    assert tree.text_of("cli/launcher/Cargo.toml") is None


def test_the_tree_before_a_root_commit_is_empty(repository):
    repo, history = repository
    root = repo.commit({"a.txt": "a"}, "root")

    tree = history.tree_before(root)

    assert not tree.holds("a.txt")
    assert tree.text_of("a.txt") is None


@pytest.mark.parametrize("adapter", [JjHistory, GitHistory])
def test_the_tree_before_a_commit_not_held_is_refused(
    adapter, monkeypatch, tmp_path
):
    isolate(monkeypatch, tmp_path)
    with pytest.raises(HistoryError):
        adapter(tmp_path).tree_before(_ABSENT)


def _subcommand(argv: Sequence[str]) -> str:
    [command, *rest] = [arg for arg in argv[1:] if not arg.startswith("-")]
    return f"{command} {rest[0]}" if command == "file" else command


def _may_snapshot_the_working_copy(argv: Sequence[str]) -> bool:
    return argv[0] == "jj" and "--ignore-working-copy" not in argv


def _compares_with_the_working_copy(argv: Sequence[str]) -> bool:
    return "@" in argv


def test_the_adapters_only_issue_read_only_commands(monkeypatch, tmp_path):
    isolate(monkeypatch, tmp_path)
    issued: list[Sequence[str]] = []

    def recording_run(argv: Sequence[str], *, cwd: Path) -> str:
        issued.append(argv)
        return checked_run(argv, cwd=cwd)

    for build, adapter in (
        (JjRepository, JjHistory),
        (GitRepository, GitHistory),
    ):
        repo = build(tmp_path / adapter.__name__)
        code = repo.commit({"a.txt": "a"}, "code")
        history = adapter(repo.root, run=recording_run)
        commit = measured_commit(history)
        differing_paths(history, commit)
        assert history.has_commit(code)
        assert history.is_ancestor(code, commit)
        assert commit == code
        child = repo.commit({"b.txt": "b"}, "child")
        assert history.tree_before(child).text_of("a.txt") == "a"

    assert {_subcommand(argv) for argv in issued} <= {
        "log",
        "diff",
        "rev-list",
        "diff-tree",
        "ls-files",
        "file list",
        "file show",
        "ls-tree",
        "show",
    }
    assert [
        argv
        for argv in issued
        if _may_snapshot_the_working_copy(argv)
        and not _compares_with_the_working_copy(argv)
    ] == []
