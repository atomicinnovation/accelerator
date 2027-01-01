"""What these steps made, told from its namesakes by an identity that stays."""

import plistlib
from collections.abc import Callable
from dataclasses import dataclass

from ..step_runner import Desk, Later, NotOursError, StepStoppedError
from .facts import ACCOUNT, VOLUME

_NOTE = "create-account"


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
        name = self.name_of_each(desk).get(self._noted(desk) or "", ACCOUNT)
        if self.is_deleted_by_name and name.casefold() != ACCOUNT:
            raise NotOursError(
                f"the {self.kind} that these steps made now has the name "
                f"{name}, and macOS deletes it by its name only. Give it the "
                f"name {ACCOUNT} back first"
            )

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
