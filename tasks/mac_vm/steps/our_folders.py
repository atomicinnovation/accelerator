"""Folders in /opt, told from those that somebody else made."""

from dataclasses import dataclass

from ..step_runner import Command, Desk, Do, Fact, NotOursError, Part, sudo
from . import facts

_NOTE = "folders"


@dataclass(frozen=True)
class OurFolder:
    path: str

    def is_there(self, desk: Desk) -> bool:
        return desk.mac.exists(self.path)

    def is_ours(self, desk: Desk) -> bool:
        return self.is_there(desk) and (
            desk.mac.exists(f"{self.path}/program/COMMIT")
            or self.path in desk.notes.read(_NOTE)
        )

    def is_foreign(self, desk: Desk) -> bool:
        return self.is_there(desk) and not self.is_ours(desk)

    def stop_if_foreign(self, desk: Desk) -> None:
        if self.is_foreign(desk):
            raise NotOursError(
                f"there is a folder {self.path} that is not ours, or whose "
                "note is lost. It is left as it is. If you know that nobody "
                "needs it, delete it by hand first"
            )

    def note(self, desk: Desk) -> None:
        if self.is_there(desk):
            noted = desk.notes.read(_NOTE)
            desk.notes.write(_NOTE, {**noted, self.path: True})

    def _forget(self, desk: Desk) -> None:
        noted = desk.notes.read(_NOTE)
        if self.is_there(desk) or self.path not in noted:
            return
        rest = {path: v for path, v in noted.items() if path != self.path}
        if rest:
            desk.notes.write(_NOTE, rest)
        else:
            desk.notes.forget(_NOTE)

    def removal(
        self, *, unless: Fact | None = None, may_fail: bool = False
    ) -> Command:
        return sudo(
            *("/bin/rm", "-rf", self.path),
            unless=lambda desk: (
                not self.is_ours(desk) or (unless is not None and unless(desk))
            ),
            may_fail=may_fail,
            afterwards=self._forget,
        )

    def delete(
        self, *, unless: Fact | None = None, may_fail: bool = False
    ) -> tuple[Part, ...]:
        """Note it first, because a deletion that stops can take its sign."""
        return (
            Do(
                f"notes that {self.path} is ours, before it goes",
                self.note,
                unless=lambda desk: (
                    not self.is_ours(desk)
                    or (unless is not None and unless(desk))
                ),
            ),
            self.removal(unless=unless, may_fail=may_fail),
        )


PROGRAMS = OurFolder(facts.ROOT)
OLD_PROGRAMS = OurFolder(facts.OLD_ROOT)
LEAVING_PROGRAMS = OurFolder(facts.LEAVING)
ARRIVED = OurFolder(facts.ARRIVALS)
ALL_OF_THE_PROGRAMS = (PROGRAMS, OLD_PROGRAMS, LEAVING_PROGRAMS)


def look_at(*folders: OurFolder) -> Do:
    def stop_at_a_foreign_one(desk: Desk) -> None:
        for folder in folders:
            folder.stop_if_foreign(desk)

    return Do(
        "checks that each folder in /opt that would go is ours",
        stop_at_a_foreign_one,
    )
