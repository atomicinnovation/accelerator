import pytest

from tasks.mac_vm.pushers import admission_of_pushes
from tasks.mac_vm.rules import Admitted, Reason, Refused
from tests.unit.tasks.mac_vm.recorded import (
    MAINTAINER,
    SOMEBODY_ELSE,
    activity,
    recorded,
)

NOTHING = "0" * 40
FIRST, SECOND, THIRD = "1" * 40, "2" * 40, "3" * 40


def _life(second_kind="push", *, creator=MAINTAINER, pusher=MAINTAINER):
    return [
        activity("push", SECOND, THIRD, MAINTAINER),
        activity(second_kind, FIRST, SECOND, pusher),
        activity("branch_creation", NOTHING, FIRST, creator),
    ]


def test_a_recorded_branch_of_the_maintainer_is_admitted():
    since_its_creation = recorded("branch-activity")[1:]

    assert (
        admission_of_pushes(since_its_creation, since_its_creation[0]["after"])
        == Admitted()
    )


@pytest.mark.parametrize("kind", ["push", "force_push", "pr_merge"])
def test_somebody_elses_change_is_refused_under_the_maintainers_push(kind):
    assert admission_of_pushes(_life(kind), THIRD) == Admitted()
    assert admission_of_pushes(
        _life(kind, pusher=SOMEBODY_ELSE), THIRD
    ) == Refused(Reason.SOMEBODY_ELSE_PUSHED)


def test_a_branch_that_somebody_else_created_is_refused():
    assert admission_of_pushes(_life(creator=SOMEBODY_ELSE), THIRD) == Refused(
        Reason.SOMEBODY_ELSE_PUSHED
    )


@pytest.mark.parametrize("kind", ["merge_queue_merge", "something new", None])
def test_an_unknown_kind_of_change_is_refused(kind):
    assert admission_of_pushes(_life(kind), THIRD) == Refused(
        Reason.UNKNOWN_CHANGE
    )


def test_a_change_by_nobody_known_is_refused():
    changes = _life()
    changes[1]["actor"] = None

    assert admission_of_pushes(changes, THIRD) == Refused(
        Reason.SOMEBODY_ELSE_PUSHED
    )


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param([], id="empty"),
        pytest.param(None, id="no-list"),
        pytest.param({"message": "Not Found"}, id="an-error"),
        pytest.param([None], id="another-shape"),
        pytest.param(_life()[:-1], id="without-the-creation"),
        pytest.param(_life()[1:], id="without-the-newest"),
        pytest.param([_life()[0], _life()[2]], id="with-a-gap"),
        pytest.param(recorded("branch-activity"), id="deleted"),
    ],
)
def test_a_list_that_is_not_complete_is_refused(changes):
    assert admission_of_pushes(changes, THIRD) == Refused(
        Reason.INCOMPLETE_HISTORY
    )


def test_only_the_branchs_present_life_counts():
    earlier = [
        activity("branch_deletion", SECOND, NOTHING, SOMEBODY_ELSE),
        activity("branch_creation", NOTHING, SECOND, SOMEBODY_ELSE),
    ]

    assert admission_of_pushes([*_life(), *earlier], THIRD) == Admitted()
