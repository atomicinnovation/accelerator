"""A last look at the noted volume, because its deletion takes all at once."""

import plistlib
import unicodedata
from dataclasses import dataclass
from typing import Any

from ..step_runner import (
    Desk,
    Do,
    Later,
    NotOursError,
    StepStoppedError,
    printable,
)
from . import facts
from .facts import ACCOUNT, VOLUME
from .made_here import VOLUME_MADE

_BY_HAND = f"delete the volume {ACCOUNT} by hand in Disk Utility"
_AGREED = "the volume that the person agreed to delete"


@dataclass(frozen=True)
class Volume:
    identity: str
    name: str
    roles: tuple[str, ...]
    device: str
    container: str
    container_bytes: int
    used_bytes: int
    limit_bytes: int
    group: str | None
    mount_point: str

    @property
    def called(self) -> str:
        name = unicodedata.normalize("NFC", self.name)
        return printable(name).strip() or self.identity

    @property
    def size(self) -> str:
        if self.limit_bytes:
            return f"at most {_gigabytes(self.limit_bytes)}"
        return f"no limit but the disk's {_gigabytes(self.container_bytes)}"

    @property
    def used(self) -> str:
        return f"{_gigabytes(self.used_bytes)} used"

    @property
    def place(self) -> str:
        return self.mount_point or "not mounted"


@dataclass(frozen=True)
class StartUpDisk:
    container: str
    group: str
    device_of_the_home: str


def _gigabytes(size: int) -> str:
    return f"{size / 10**9:.1f} GB"


def _told_by_diskutil(desk: Desk, *words: str) -> dict[str, Any]:
    told = desk.mac.ask(["/usr/sbin/diskutil", *words])
    try:
        return dict(plistlib.loads(told.text.encode()))
    except (ValueError, plistlib.InvalidFileException) as error:
        raise StepStoppedError("the volumes cannot be read") from error


def _noted_volume(desk: Desk) -> Volume:
    identity = VOLUME_MADE.identity(desk)
    try:
        return _volume_of(identity, desk)
    except (KeyError, TypeError) as error:
        raise StepStoppedError("the noted volume cannot be read") from error


def _volume_of(identity: str, desk: Desk) -> Volume:
    listed = _told_by_diskutil(desk, "apfs", "list", "-plist")
    info = _told_by_diskutil(desk, "info", "-plist", identity)
    found = [
        (container, volume)
        for container in listed.get("Containers", [])
        for volume in container["Volumes"]
        if volume["APFSVolumeUUID"] == identity
    ]
    if len(found) != 1 or info.get("VolumeUUID") != identity:
        raise StepStoppedError("the noted volume cannot be read")
    [(container, volume)] = found
    return Volume(
        identity=identity,
        name=volume["Name"],
        roles=tuple(volume["Roles"]),
        device=volume["DeviceIdentifier"],
        container=container["ContainerReference"],
        container_bytes=container["CapacityCeiling"],
        used_bytes=volume["CapacityInUse"],
        limit_bytes=volume["CapacityQuota"],
        group=info.get("APFSVolumeGroupID"),
        mount_point=info.get("MountPoint", ""),
    )


def _start_up_disk(desk: Desk) -> StartUpDisk:
    info = _told_by_diskutil(desk, "info", "-plist", "/")
    disk = StartUpDisk(
        container=info.get("APFSContainerReference", ""),
        group=info.get("APFSVolumeGroupID", ""),
        device_of_the_home=facts.device_of(desk.mac.home, desk),
    )
    if not (disk.container and disk.group and disk.device_of_the_home):
        raise StepStoppedError("the disk of this Mac's start cannot be read")
    return disk


def _reasons_to_keep(volume: Volume, disk: StartUpDisk) -> list[str]:
    reasons = [f"it has the role {role}" for role in volume.roles]
    if volume.group == disk.group:
        reasons.append("macOS starts from it")
    if volume.device == disk.device_of_the_home:
        reasons.append("your home folder is on it")
    if volume.container != disk.container:
        reasons.append("it is on another disk than macOS")
    return reasons


def _stop_at_a_volume_to_keep(desk: Desk) -> None:
    try:
        _volume_that_may_go(desk)
    except NotOursError as error:
        desk.console.say(f"  {error}.")
        if desk.console.confirm("Shall this program forget this wrong note?"):
            VOLUME_MADE.forget(desk)
            raise NotOursError(
                f"the note was wrong and is forgotten. To go on: {_BY_HAND}, "
                "if it is there, and run this again"
            ) from error
        raise


def _point_out_another_name(volume: Volume, desk: Desk) -> None:
    if volume.name != ACCOUNT:
        desk.console.say(
            f"These steps named it {ACCOUNT}. Go on only if you know who gave "
            "it another name."
        )


def _volume_that_may_go(desk: Desk) -> Volume:
    volume = _noted_volume(desk)
    if reasons := _reasons_to_keep(volume, _start_up_disk(desk)):
        raise NotOursError(
            f"the volume {volume.called} ({volume.identity}) is never deleted: "
            f"{', and '.join(reasons)}. These steps make no such volume, so "
            "somebody changed its note"
        )
    return volume


def _ask_for_its_name(desk: Desk) -> None:
    volume = _volume_that_may_go(desk)
    say = desk.console.say
    say("This volume is deleted for good, with everything on it:")
    say(f"    Name         {volume.called}")
    say(f"    UUID         {volume.identity}")
    say(f"    Size         {volume.size}")
    say(f"    Space        {volume.used}")
    say(f"    Mount point  {volume.place}")
    _point_out_another_name(volume, desk)
    typed = desk.console.type_in("Type the name of this volume to delete it")
    if unicodedata.normalize("NFC", typed) != volume.called:
        raise StepStoppedError(
            "that is not the name of the volume, so it was not deleted"
        )
    desk.found[_AGREED] = volume.identity


def keep_the_volume(desk: Desk) -> None:
    desk.found.pop(_AGREED, None)
    desk.console.say(
        "  The volume stays, with its log in it, and this step stays open. To "
        "delete the volume later, run: mise run mac-vm:emergency-stop"
    )


def _ask_at_once(desk: Desk) -> None:
    say = desk.console.say
    try:
        volume = _volume_that_may_go(desk)
    except NotOursError as error:
        VOLUME_MADE.forget(desk)
        say(
            f"  This volume stays: {error}. The note is forgotten. If {VOLUME} "
            "is there, copy its folder log first, if you want the evidence. "
            "Then delete it by hand in Disk Utility."
        )
        return
    except StepStoppedError as error:
        say(f"  This volume stays: {error}. The rest goes on.")
        return
    say(
        f"  {volume.called}, {volume.identity}, {volume.size}, {volume.used}, "
        f"{volume.place}"
    )
    _point_out_another_name(volume, desk)
    say(
        "  Yes copies the keeper's log and deletes all machines for good. No "
        "keeps the volume, and the rest goes on."
    )
    if desk.console.confirm(f"Delete the volume {volume.called[:30]}?"):
        desk.found[_AGREED] = volume.identity
    else:
        keep_the_volume(desk)


def _agreed_identity(desk: Desk) -> str:
    return desk.found[_AGREED]


def is_agreed(desk: Desk) -> bool:
    return _AGREED in desk.found


AGREED_IDENTITY = Later("the identity of the volume shown", _agreed_identity)

_is_gone = facts.negated(VOLUME_MADE.is_there)

LOOK_AT_THE_VOLUME = Do(
    "checks that the noted volume is none that this Mac or you need",
    _stop_at_a_volume_to_keep,
    unless=_is_gone,
)
ASK_FOR_ITS_NAME = Do(
    "shows the volume, and asks you to type its name",
    _ask_for_its_name,
    unless=_is_gone,
)
ASK_AT_ONCE = Do(
    "shows the volume, and asks once whether it goes",
    _ask_at_once,
    unless=facts.negated(facts.surely(VOLUME_MADE.is_ours)),
)
