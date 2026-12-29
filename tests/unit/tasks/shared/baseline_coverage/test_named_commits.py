import pytest

from tasks.shared.baseline_coverage.errors import UnreadableNamedCommitError
from tasks.shared.baseline_coverage.named_commits import (
    FromArgument,
    FromRecord,
    NamedCommit,
    OrdinaryChange,
    named_commit,
)
from tests.unit.tasks.shared.baseline_coverage.inventories import (
    TASKS,
    UBUNTU,
    baseline_test,
    inventory,
    reference,
)

_COMMIT = "0123456789abcdef0123456789abcdef01234567"
_REFERENCE = f"{TASKS}|ubuntu|tests/test_a.py::test_a"
_EQUALS_REFERENCE = f"{TASKS}|ubuntu|tests/test_a.py::test_a[x=1]"


def _inventory():
    return inventory(
        tests=[
            baseline_test(TASKS, "tests/test_a.py::test_a", UBUNTU),
            baseline_test(TASKS, "tests/test_a.py::test_a[x=1]", UBUNTU),
        ]
    )


@pytest.mark.parametrize("kind", list(OrdinaryChange))
def test_a_named_commit_names_its_kind_reference_and_commit(kind):
    assert named_commit(
        kind, f"{_REFERENCE}={_COMMIT}", _inventory()
    ) == NamedCommit(kind=kind, reference=reference(_REFERENCE), commit=_COMMIT)


def test_a_named_commit_from_an_argument_says_so():
    named = named_commit(
        OrdinaryChange.REMOVED, f"{_REFERENCE}={_COMMIT}", _inventory()
    )

    assert named.origin == FromArgument()


def test_named_commits_making_the_same_claim_are_equal_whatever_their_origin():
    claim = {
        "kind": OrdinaryChange.REMOVED,
        "reference": reference(_REFERENCE),
        "commit": _COMMIT,
    }

    assert NamedCommit(**claim, origin=FromRecord("a record")) == NamedCommit(
        **claim, origin=FromArgument()
    )


def test_a_reference_holding_an_equals_sign_splits_at_the_last_one():
    named = named_commit(
        OrdinaryChange.REMOVED, f"{_EQUALS_REFERENCE}={_COMMIT}", _inventory()
    )
    assert named.reference == reference(_EQUALS_REFERENCE)
    assert named.commit == _COMMIT


@pytest.mark.parametrize(
    "argument",
    [
        _REFERENCE,
        f"{_REFERENCE}={_COMMIT[:12]}",
        f"{_REFERENCE}=main",
        f"{_REFERENCE}={_COMMIT.upper()}",
        f"{TASKS}|ubuntu={_COMMIT}",
        f"{TASKS}|ubuntu|tests/test_a.py::test_gone={_COMMIT}",
    ],
    ids=[
        "no equals sign",
        "short sha",
        "a branch",
        "uppercase hex",
        "unparseable reference",
        "reference not in the inventory",
    ],
)
def test_an_unreadable_argument_is_refused_naming_it(argument):
    with pytest.raises(UnreadableNamedCommitError) as refused:
        named_commit(OrdinaryChange.RENAMED, argument, _inventory())

    message = str(refused.value)
    assert argument in message
    assert "--renamed" in message
    assert "; " in message
