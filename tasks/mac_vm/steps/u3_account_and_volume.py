import plistlib

from ..step_runner import (
    Check,
    Command,
    Desk,
    Do,
    Explain,
    Later,
    Part,
    Step,
    StepStoppedError,
    sudo,
)
from . import facts
from .facts import ACCOUNT, HOME, VOLUME
from .made_here import (
    ACCOUNT_MADE,
    GROUP_MADE,
    VOLUME_MADE,
    forget_what_is_gone,
    stop_at_a_namesake,
    volume_is_mounted,
)
from .our_folders import ALL_OF_THE_PROGRAMS
from .u2_licences import STEP as LICENCES

_COMMAND = "mise run mac-vm:u3"


def _disk(desk: Desk) -> str:
    info = desk.mac.output(["/usr/sbin/diskutil", "info", "-plist", "/"])
    return str(plistlib.loads(info.encode())["APFSContainerReference"])


def _stop_if_the_account_is_not_apart(desk: Desk) -> None:
    if not facts.account_is_set_apart(desk):
        raise StepStoppedError(
            "the new account is in the group staff or admin, so the wall "
            f"between the accounts would be weak. Run {_COMMAND} --undo"
        )


def _stop_unless_the_new_volume_is_mounted(desk: Desk) -> None:
    if not volume_is_mounted(desk):
        raise StepStoppedError(f"the new volume is not at {VOLUME}")


def _stop_while_programs_are_installed(desk: Desk) -> None:
    for folder in ALL_OF_THE_PROGRAMS:
        folder.stop_if_foreign(desk)
    if any(folder.is_there(desk) for folder in ALL_OF_THE_PROGRAMS):
        raise StepStoppedError(
            "the programs are still installed, and one of them has root's "
            "right. First run: mise run mac-vm:u4 --undo"
        )


def _parts(desk: Desk) -> tuple[Part, ...]:
    return (
        Do(
            "checks that nothing else is named ci-vm",
            stop_at_a_namesake,
        ),
        sudo(
            *("/usr/sbin/dseditgroup", "-o", "create"),
            *("-r", "CI virtual machines", ACCOUNT),
            unless=GROUP_MADE.is_there,
            afterwards=GROUP_MADE.note,
        ),
        Explain(
            "The next command asks for a NEW password, for the new account. "
            "Make a long one in your password manager. This program never "
            "sees it.",
            unless=ACCOUNT_MADE.is_there,
        ),
        sudo(
            *("/usr/sbin/sysadminctl", "-addUser", ACCOUNT),
            *("-fullName", "CI virtual machines", "-GID"),
            Later("the number of the group ci-vm", facts.group_number),
            *("-password", "-"),
            unless=ACCOUNT_MADE.is_there,
            afterwards=ACCOUNT_MADE.note,
        ),
        Do(
            "checks that the account is not in staff and not in admin",
            _stop_if_the_account_is_not_apart,
        ),
        sudo(
            *("/usr/sbin/diskutil", "apfs", "addVolume"),
            Later("the disk that macOS starts from", _disk),
            *("APFS", ACCOUNT, "-quota", "150g"),
            unless=VOLUME_MADE.is_there,
            afterwards=VOLUME_MADE.note,
        ),
        mount_the_volume(),
        Do(
            "checks that the new volume is where it belongs",
            _stop_unless_the_new_volume_is_mounted,
        ),
        sudo("/usr/sbin/diskutil", "enableOwnership", VOLUME),
        sudo("/usr/sbin/chown", f"{ACCOUNT}:{ACCOUNT}", VOLUME),
        sudo("/bin/chmod", "700", VOLUME),
        sudo("/usr/bin/tmutil", "addexclusion", "-v", VOLUME),
    )


def mount_the_volume(*, may_fail: bool = False) -> Command:
    return sudo(
        *("/usr/sbin/diskutil", "mount", VOLUME_MADE.by_identity),
        unless=lambda desk: (
            VOLUME_MADE.is_not_ours(desk) or volume_is_mounted(desk)
        ),
        may_fail=may_fail,
    )


def delete_the_volume(*, may_fail: bool = False) -> tuple[Command, ...]:
    return (
        sudo(
            *("/usr/bin/tmutil", "removeexclusion", "-v", VOLUME),
            unless=facts.negated(volume_is_mounted),
            may_fail=True,
        ),
        sudo(
            *("/usr/sbin/diskutil", "apfs", "deleteVolume"),
            VOLUME_MADE.by_identity,
            unless=facts.negated(VOLUME_MADE.is_there),
            may_fail=may_fail,
        ),
    )


def delete_the_account(*, may_fail: bool = False) -> tuple[Command, ...]:
    return (
        sudo(
            *("/usr/sbin/sysadminctl", "-deleteUser", ACCOUNT_MADE.by_name),
            unless=facts.negated(ACCOUNT_MADE.is_there),
            may_fail=may_fail,
        ),
        sudo(
            *("/usr/sbin/dseditgroup", "-o", "delete", GROUP_MADE.by_name),
            unless=facts.negated(GROUP_MADE.is_there),
            may_fail=may_fail,
        ),
    )


SIGN_OUT = Explain(
    "Sign the account ci-vm out: choose it in the user menu, then choose Log "
    "Out in its Apple menu, and come back here.",
    until=facts.account_is_signed_out,
    otherwise="a program of the account ci-vm still runs",
    unless=facts.account_is_signed_out,
)


def _undo(desk: Desk) -> tuple[Part, ...]:
    return (
        Do(
            "checks that the programs of the next step are gone",
            _stop_while_programs_are_installed,
        ),
        Do(
            "checks that the volume, the account and the group are those that "
            "this step made",
            stop_at_a_namesake,
        ),
        SIGN_OUT,
        *delete_the_volume(),
        *delete_the_account(),
        Do("forgets its note, when all is gone", forget_what_is_gone),
    )


IS_GONE = (
    Check("the volume is gone", facts.negated(VOLUME_MADE.is_there)),
    Check("the account is gone", facts.negated(ACCOUNT_MADE.is_there)),
    Check("the group is gone", facts.negated(GROUP_MADE.is_there)),
    Check("its home folder is gone", facts.is_missing(HOME)),
)

STEP = Step(
    key="u3",
    title="Make the VM account and its volume",
    command=_COMMAND,
    changes=(
        "a new group and a new account named ci-vm, with its home folder",
        "a new disk volume named ci-vm, of at most 150 GB, that shares the "
        "free space of the disk and is left out of Time Machine",
        "no existing account, file or volume",
    ),
    minutes="about 15 minutes",
    asks_for_the_password=True,
    undo_text=(
        f"{_COMMAND} --undo deletes the volume ci-vm with everything on it, "
        "the account with its home folder, and the group"
    ),
    before=LICENCES,
    parts=_parts,
    undo=_undo,
    undone=IS_GONE,
    checks=(
        Check("this step made the group ci-vm", GROUP_MADE.is_ours),
        Check("this step made the account ci-vm", ACCOUNT_MADE.is_ours),
        Check(
            "the account ci-vm is in neither staff nor admin",
            facts.account_is_set_apart,
        ),
        Check(
            "the account cannot unlock the disk",
            facts.account_cannot_unlock_the_disk,
        ),
        Check(
            "this step made the volume ci-vm, and only its account may enter",
            lambda desk: (
                volume_is_mounted(desk)
                and facts.volume_belongs_to_the_account(desk)
            ),
        ),
        Check(
            "Time Machine leaves the volume out",
            facts.volume_is_left_out_of_backups,
        ),
    ),
)
