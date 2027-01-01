"""What these steps made, told from its namesakes by an identity that stays."""

import plistlib
from collections.abc import Callable
from dataclasses import dataclass

from ..step_runner import Desk, Later, NotOursError, StepStoppedError
from .facts import ACCOUNT, VOLUME, names_of_the_person

_NOTE = "create-account"
_OF_THE_SYSTEM = {"root", "wheel", "daemon", "nobody", "nogroup", "everyone"}


type _NameOfEach = dict[str, str]


def _records_in(folder: str) -> Callable[[Desk], _NameOfEach]:
    def names(desk: Desk) -> _NameOfEach:
        listed = desk.mac.ask(
            ["/usr/bin/dscl", ".", "-list", folder, "GeneratedUID"]
        )
        rows = [line.split() for line in listed.text.splitlines()]
        if not listed.worked or not rows:
            raise StepStoppedError(f"the list {folder} cannot be read")
        return {row[-1]: row[0] for row in rows if row}

    return names


def identity_at_the_mount_point(desk: Desk) -> str | None:
    text = desk.mac.output(["/usr/sbin/diskutil", "info", "-plist", VOLUME])
    try:
        info = plistlib.loads(text.encode())
    except ValueError, plistlib.InvalidFileException:
        return None
    if info.get("MountPoint", "").casefold() != VOLUME.casefold():
        return None
    return str(info.get("VolumeUUID", "a volume without an identity"))


def _volumes(desk: Desk) -> _NameOfEach:
    listed = desk.mac.ask(["/usr/sbin/diskutil", "apfs", "list", "-plist"])
    try:
        containers = plistlib.loads(listed.text.encode())["Containers"]
    except (KeyError, ValueError, plistlib.InvalidFileException) as error:
        raise StepStoppedError("the list of volumes cannot be read") from error
    names = {
        str(volume["APFSVolumeUUID"]): str(volume["Name"])
        for container in containers
        for volume in container["Volumes"]
    }
    mounted = identity_at_the_mount_point(desk)
    return names | ({mounted: ACCOUNT} if mounted else {})


@dataclass(frozen=True)
class Made:
    kind: str
    name_of_each: Callable[[Desk], _NameOfEach]
    is_deleted_by_name: bool = True

    def _noted(self, desk: Desk) -> str | None:
        return desk.notes.read(_NOTE).get(self.kind)

    def _named(self, desk: Desk) -> list[str]:
        return [
            identity
            for identity, name in self.name_of_each(desk).items()
            if name.casefold() == ACCOUNT
        ]

    def is_ours(self, desk: Desk) -> bool:
        return self._noted(desk) in self.name_of_each(desk)

    def is_there(self, desk: Desk) -> bool:
        return self.is_ours(desk) or bool(self._named(desk))

    def is_not_ours(self, desk: Desk) -> bool:
        return not self.is_ours(desk)

    def name_now(self, desk: Desk) -> str | None:
        return self.name_of_each(desk).get(self._noted(desk) or "")

    def has_another_name(self, desk: Desk) -> bool:
        name = self.name_now(desk)
        return (
            self.is_deleted_by_name
            and name is not None
            and name.casefold() != ACCOUNT
        )

    def has_a_wrong_note(self, desk: Desk) -> bool:
        name = self.name_now(desk) or ""
        return self.has_another_name(desk) and (
            bool(self._named(desk))
            or name.startswith("_")
            or name in _OF_THE_SYSTEM | names_of_the_person(desk)
        )

    def can_be_deleted(self, desk: Desk) -> bool:
        return self.is_ours(desk) and not self.has_another_name(desk)

    def note(self, desk: Desk) -> None:
        named = self._named(desk)
        if len(named) == 1:
            [identity] = named
            notes = desk.notes.read(_NOTE)
            desk.notes.write(_NOTE, {**notes, self.kind: identity})

    def forget(self, desk: Desk) -> None:
        notes = desk.notes.read(_NOTE)
        rest = {k: v for k, v in notes.items() if k != self.kind}
        if rest:
            desk.notes.write(_NOTE, rest)
        else:
            desk.notes.forget(_NOTE)

    def stop_at_a_namesake(self, desk: Desk) -> None:
        if self.is_there(desk) and not self.is_ours(desk):
            raise NotOursError(
                f"there is a {self.kind} named {ACCOUNT} that these steps did "
                "not make, or whose note is lost. It is left as it is. If you "
                "know that nobody needs it, delete it by hand first"
            )
        self._stop_at_a_new_name(desk)

    def _stop_at_a_new_name(self, desk: Desk) -> None:
        if self.has_a_wrong_note(desk):
            self._ask_to_forget(desk)
        if self.has_another_name(desk):
            self.ask_whether_it_was_renamed(desk)
        if self.has_another_name(desk):
            raise NotOursError(
                f"{self.another_name(desk)}. Then run this again"
            )

    def ask_whether_it_was_renamed(self, desk: Desk) -> None:
        if not desk.console.confirm(
            f"The noted {self.kind} has the name {self.name_now(desk)}. Was it "
            f"{ACCOUNT} before?"
        ):
            self.forget(desk)
            desk.console.say("  Then the note was wrong. It is forgotten.")

    def another_name(self, desk: Desk) -> str:
        name = self.name_now(desk)
        return (
            f"the noted {self.kind} now has the name {name}, and macOS "
            f"deletes it by its name only. If you know that it was {ACCOUNT} "
            f"and that somebody renamed it, give it the name {ACCOUNT} back. "
            f"Otherwise the note is wrong: never rename a {self.kind} of your "
            "own"
        )

    def wrong_note(self, desk: Desk) -> str:
        return (
            f"the note about the {self.kind} is wrong: it names "
            f"{self.name_now(desk)}, which these steps did not make"
        )

    def _ask_to_forget(self, desk: Desk) -> None:
        wrong = self.wrong_note(desk)
        if desk.console.confirm(
            f"{wrong}. Shall this program forget this wrong note?"
        ):
            self.forget(desk)
            raise NotOursError(f"{wrong}. It is forgotten. Run this again")
        raise NotOursError(wrong)

    def identity(self, desk: Desk) -> str:
        noted = self._noted(desk)
        if noted is None or self.is_not_ours(desk):
            raise NotOursError(
                f"the {self.kind} named {ACCOUNT} is no longer the one that "
                "these steps made"
            )
        return noted

    def _name(self, desk: Desk) -> str:
        self.identity(desk)
        self._stop_at_a_new_name(desk)
        return ACCOUNT

    @property
    def by_identity(self) -> Later:
        return Later(f"the noted identity of the {self.kind}", self.identity)

    @property
    def by_name(self) -> Later:
        return Later(
            f"{ACCOUNT}, after a look at the noted identity of the {self.kind}",
            self._name,
        )


GROUP_MADE = Made("group", _records_in("/Groups"))
ACCOUNT_MADE = Made("account", _records_in("/Users"))
VOLUME_MADE = Made("volume", _volumes, is_deleted_by_name=False)
ALL_MADE = (GROUP_MADE, ACCOUNT_MADE, VOLUME_MADE)


def volume_is_mounted(desk: Desk) -> bool:
    mounted = identity_at_the_mount_point(desk)
    return (
        mounted is not None
        and VOLUME_MADE.is_ours(desk)
        and (mounted == VOLUME_MADE.identity(desk))
    )


def stop_at_a_namesake(desk: Desk) -> None:
    for made in ALL_MADE:
        made.stop_at_a_namesake(desk)


def forget_what_is_gone(desk: Desk) -> None:
    if not any(made.is_ours(desk) for made in ALL_MADE):
        desk.notes.forget(_NOTE)
