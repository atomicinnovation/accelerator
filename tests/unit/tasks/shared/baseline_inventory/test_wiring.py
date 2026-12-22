import pytest

from tasks.shared.baseline_inventory.errors import UnreadableAncestryError
from tasks.shared.baseline_inventory.wiring import live_ancestry
from tests.unit.tasks.shared.build_measurement.repositories import (
    GitRepository,
    JjRepository,
    isolate,
)

_ABSENT = "0123456789abcdef" * 2 + "01234567"


@pytest.fixture(params=[JjRepository, GitRepository], ids=["jj", "git"])
def repository(request, monkeypatch, tmp_path):
    isolate(monkeypatch, tmp_path)
    return request.param(tmp_path / "repo")


def test_the_ancestry_is_read_from_the_checkout(repository):
    marker = repository.commit({"a.txt": "a"}, "marker")
    run = repository.commit({"b.txt": "b"}, "run")
    ancestry = live_ancestry(repository.root)

    assert ancestry.has_commit(run)
    assert not ancestry.has_commit(_ABSENT)
    assert ancestry.is_ancestor(marker, run)
    assert not ancestry.is_ancestor(run, marker)


def test_a_directory_that_is_no_checkout_is_refused_naming_it(tmp_path):
    with pytest.raises(UnreadableAncestryError, match=str(tmp_path)):
        live_ancestry(tmp_path)


def test_a_failing_history_command_is_refused_naming_it(repository):
    run = repository.commit({"a.txt": "a"}, "run")
    ancestry = live_ancestry(repository.root)

    with pytest.raises(UnreadableAncestryError, match=_ABSENT) as refused:
        ancestry.is_ancestor(_ABSENT, run)

    assert "; " in str(refused.value)


@pytest.mark.parametrize("marker", [".jj", ".git"])
def test_a_directory_that_only_looks_like_a_checkout_is_refused(
    marker, monkeypatch, tmp_path
):
    isolate(monkeypatch, tmp_path)
    (tmp_path / marker).mkdir()
    ancestry = live_ancestry(tmp_path)

    with pytest.raises(UnreadableAncestryError):
        ancestry.has_commit(_ABSENT)
