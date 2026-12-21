import re
from dataclasses import dataclass
from enum import StrEnum, unique

from tasks.shared.baseline_coverage.errors import UnreadableNamedCommitError
from tasks.shared.ci_timing.api_resources import COMMIT_SHA_PATTERN
from tasks.shared.ci_timing.baseline_inventory import (
    BaselineInventory,
    TestReference,
)
from tasks.shared.ci_timing.errors import UnreadableTestReferenceError


@unique
class OrdinaryChange(StrEnum):
    REMOVED = "removed"
    RENAMED = "renamed"


@dataclass(frozen=True, slots=True)
class NamedCommit:
    kind: OrdinaryChange
    reference: TestReference
    commit: str


def named_commit(
    kind: OrdinaryChange, argument: str, inventory: BaselineInventory
) -> NamedCommit:
    def refuse(why: str) -> UnreadableNamedCommitError:
        return UnreadableNamedCommitError(
            f"--{kind} {argument!r} {why}; write --{kind} "
            f"'<leaf>|<os>|<identity>=<commit>', naming a baseline reference "
            f"and the full 40-character SHA of the commit that {kind} it"
        )

    text, separator, commit = argument.rpartition("=")
    if not separator:
        raise refuse("names no commit")
    if not re.fullmatch(COMMIT_SHA_PATTERN, commit):
        raise refuse(f"names {commit!r}, which is no full commit SHA")
    try:
        reference = TestReference.parse(text)
    except UnreadableTestReferenceError as error:
        raise refuse(f"names no readable reference: {error}") from error
    if reference not in {s.reference for s in inventory.references()}:
        raise refuse(
            f"names {text}, which the baseline inventory does not hold"
        )
    return NamedCommit(kind=kind, reference=reference, commit=commit)
