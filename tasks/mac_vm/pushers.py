from . import allowed
from .answers import found_at, number, text
from .rules import Admitted, Reason, Refused

KINDS_OF_PUSH = frozenset({"push", "force_push"})
_CREATION = "branch_creation"
_KNOWN_KINDS = KINDS_OF_PUSH | {_CREATION, "pr_merge"}


def _since_its_creation(changes: object, head: str | None) -> list[object]:
    """Follow the branch back from its head, change by change."""
    followed: list[object] = []
    expected: object = head
    for change in changes if isinstance(changes, list) else []:
        if found_at(change, "after") != expected or expected is None:
            return []
        followed.append(change)
        if found_at(change, "activity_type") == _CREATION:
            return followed
        expected = found_at(change, "before")
    return []


def admission_of_pushes(
    changes: object, head: str | None
) -> Admitted | Refused:
    followed = _since_its_creation(changes, head)
    if not followed:
        return Refused(Reason.INCOMPLETE_HISTORY)
    for change in followed:
        if text(found_at(change, "activity_type")) not in _KNOWN_KINDS:
            return Refused(Reason.UNKNOWN_CHANGE)
        if number(found_at(change, "actor", "id")) not in allowed.PEOPLE:
            return Refused(Reason.SOMEBODY_ELSE_PUSHED)
    return Admitted()
