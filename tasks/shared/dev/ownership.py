"""Who owns the members of a dev-stack watcher's process group."""

import enum
from collections.abc import Mapping
from typing import NamedTuple

from tasks.shared.dev.circus import StackMarker
from tasks.shared.processes import ProcessInspectionOps


class MemberOwnership(enum.Enum):
    OURS = enum.auto()
    STRANGER = enum.auto()
    UNREADABLE = enum.auto()
    GONE = enum.auto()


class OrphanedGroup(NamedTuple):
    pgid: int
    ours: tuple[int, ...]
    strangers: tuple[int, ...]
    unreadable: tuple[int, ...]

    @property
    def holds_unproven_members(self) -> bool:
        return bool(self.strangers or self.unreadable)

    def left_running_report(self) -> str:
        return (
            f"Left process group {self.pgid} running: it outlived its "
            f"watcher but {self._why_left_running()}. Inspect it with "
            f"`pgrep -lg {self.pgid}`; if it belongs to this dev stack, stop "
            f"it with `kill -TERM -{self.pgid}`."
        )

    def _why_left_running(self) -> str:
        reasons: list[str] = []
        if self.strangers:
            reasons.append(
                "holds processes from outside this dev stack "
                f"{list(self.strangers)}"
            )
        if self.unreadable:
            reasons.append(
                "holds processes whose environment could not be read to "
                f"prove they belong to this dev stack {list(self.unreadable)}"
            )
        return " and ".join(reasons)


def survey_orphaned_group(
    pgid: int, marker: StackMarker, killer: ProcessInspectionOps
) -> OrphanedGroup:
    """Sort a group that outlived its watcher by who owns each member.

    A live group's ID cannot be reused, but nothing shows the group has been
    live without a break since the watcher died. If it ever emptied, the ID
    may now belong to an unrelated group, so each member must prove it is
    ours. A member that exits during the survey is neither.
    """
    members: dict[MemberOwnership, list[int]] = {
        ownership: [] for ownership in MemberOwnership
    }
    for pid in killer.group_member_pids(pgid):
        members[_ownership_of(pid, marker, killer)].append(pid)
    return OrphanedGroup(
        pgid,
        ours=tuple(members[MemberOwnership.OURS]),
        strangers=tuple(members[MemberOwnership.STRANGER]),
        unreadable=tuple(members[MemberOwnership.UNREADABLE]),
    )


def _ownership_of(
    pid: int, marker: StackMarker, killer: ProcessInspectionOps
) -> MemberOwnership:
    environment = killer.environment_of(pid)
    if environment is None:
        if killer.is_alive(pid):
            return MemberOwnership.UNREADABLE
        return MemberOwnership.GONE
    if _carries(marker, environment):
        return MemberOwnership.OURS
    return MemberOwnership.STRANGER


def _carries(marker: StackMarker, environment: Mapping[str, str]) -> bool:
    return environment.get(marker.name) == marker.value
