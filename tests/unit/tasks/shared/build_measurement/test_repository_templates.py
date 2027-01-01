import shutil
import tempfile
from pathlib import Path

import pytest

from tasks.shared.baseline_coverage.wiring import live_history
from tests.unit.tasks.shared.build_measurement.repositories import (
    GitRepository,
    JjRepository,
    isolate,
)
from tests.unit.tasks.shared.build_measurement.repository_templates import (
    RepositoryTemplates,
    TemplatedRepository,
)


@pytest.fixture(params=[JjRepository, GitRepository], ids=["jj", "git"])
def kind(request, monkeypatch, tmp_path):
    isolate(monkeypatch, tmp_path)
    return request.param


@pytest.fixture
def templates_folder(tmp_path):
    folder = tmp_path / "templates"
    folder.mkdir()
    return folder


@pytest.fixture
def templates(templates_folder):
    return RepositoryTemplates(
        lambda name: Path(tempfile.mkdtemp(prefix=name, dir=templates_folder))
    )


@pytest.fixture
def new_repository(kind, templates, tmp_path):
    return lambda name: TemplatedRepository(tmp_path / name, kind, templates)


def _contents(folder):
    return {
        path.relative_to(folder): path.read_bytes()
        for path in folder.rglob("*")
        if path.is_file()
    }


def _with_a_merge(repository):
    first = repository.commit({"a.txt": "a"}, "first")
    left = repository.commit({"left.txt": "l"}, "left")
    repository.checkout(first)
    moved = repository.move("a.txt", "moved/a.txt", "move")
    return left, moved, repository.merge(left, moved)


def test_a_copy_works_alone_once_every_template_is_gone(
    new_repository, templates_folder
):
    repository = new_repository("repo")
    left, moved, merged = _with_a_merge(repository)
    root = repository.root
    shutil.rmtree(templates_folder)

    history = live_history(root)
    later = repository.commit({"later.txt": "later"}, "later")

    assert history.is_ancestor(left, merged)
    assert history.is_ancestor(moved, merged)
    assert history.is_ancestor(merged, later)
    assert not history.is_ancestor(left, moved)
    assert history.changed_paths(merged) == ("a.txt", "moved/a.txt")
    assert (root / "later.txt").read_text() == "later"


def test_work_in_a_copy_reaches_neither_a_template_nor_another_copy(
    new_repository, templates_folder
):
    one, other = new_repository("one"), new_repository("other")
    baseline = one.commit({"a.txt": "a"}, "baseline")
    other.commit({"a.txt": "a"}, "baseline")
    (one.root / "a.txt").write_text("changed")
    templates_before = _contents(templates_folder)

    added = one.commit({"b.txt": "b"}, "only in one")
    one.checkout(baseline)

    assert _contents(templates_folder) == templates_before
    assert (other.root / "a.txt").read_text() == "a"
    assert not live_history(other.root).has_commit(added)


def test_a_history_is_built_once(new_repository, templates_folder):
    built = _with_a_merge(new_repository("one"))
    templates_before = _contents(templates_folder)

    assert _with_a_merge(new_repository("other")) == built
    assert _contents(templates_folder) == templates_before


def test_histories_part_where_their_changes_differ(new_repository):
    one, other = new_repository("one"), new_repository("other")
    assert one.commit({"a.txt": "a"}, "first") == (
        other.commit({"a.txt": "a"}, "first")
    )

    of_one = one.commit({"b.txt": "b"}, "second")
    of_other = other.commit({"b.txt": "changed"}, "second")

    assert of_one != of_other
    assert (one.root / "b.txt").read_text() == "b"
    assert (other.root / "b.txt").read_text() == "changed"
