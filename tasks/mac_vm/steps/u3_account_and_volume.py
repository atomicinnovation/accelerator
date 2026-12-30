import plistlib

from ..step_runner import (
    Check,
    Command,
    Context,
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
from .u2_licences import STEP as LICENCES

_COMMAND = "mise run mac-vm:u3"


def _disk(context: Context) -> str:
    info = context.mac.output(["/usr/sbin/diskutil", "info", "-plist", "/"])
    return str(plistlib.loads(info.encode())["APFSContainerReference"])


def _stop_if_the_account_is_not_apart(context: Context) -> None:
    if not facts.account_is_set_apart(context):
        raise StepStoppedError(
            "the new account is in the group staff or admin, so the wall "
            f"between the accounts would be weak. Run {_COMMAND} --undo"
        )


def _stop_if_the_volume_is_not_ours(context: Context) -> None:
    was_made_here = context.notes.read("u3").get("volume") == "begun"
    if (
        facts.has_the_volume(context)
        and not facts.volume_belongs_to_the_account(context)
        and not was_made_here
    ):
        raise StepStoppedError(
            "there is a volume named ci-vm that this step did not make"
        )
    context.notes.write("u3", {"volume": "begun"})


def _parts(context: Context) -> tuple[Part, ...]:
    return (
        sudo(
            *("/usr/sbin/dseditgroup", "-o", "create"),
            *("-r", "CI virtual machines", ACCOUNT),
            unless=facts.has_the_group,
        ),
        Explain(
            "The next command asks for a NEW password, for the new account. "
            "Make a long one in your password manager. This program never "
            "sees it.",
            unless=facts.has_the_account,
        ),
        sudo(
            *("/usr/sbin/sysadminctl", "-addUser", ACCOUNT),
            *("-fullName", "CI virtual machines", "-GID"),
            Later("the number of the group ci-vm", facts.group_number),
            *("-password", "-"),
            unless=facts.has_the_account,
        ),
        Do(
            "checks that the account is not in staff and not in admin",
            _stop_if_the_account_is_not_apart,
        ),
        Do(
            "checks that no other volume is named ci-vm",
            _stop_if_the_volume_is_not_ours,
        ),
        sudo(
            *("/usr/sbin/diskutil", "apfs", "addVolume"),
            Later("the disk that macOS starts from", _disk),
            *("APFS", ACCOUNT, "-quota", "150g"),
            unless=facts.has_the_volume,
        ),
        sudo("/usr/sbin/diskutil", "enableOwnership", VOLUME),
        sudo("/usr/sbin/chown", f"{ACCOUNT}:{ACCOUNT}", VOLUME),
        sudo("/bin/chmod", "700", VOLUME),
        sudo("/usr/bin/tmutil", "addexclusion", "-v", VOLUME),
    )


def delete_the_volume() -> tuple[Command, ...]:
    is_gone = facts.negated(facts.has_the_volume)
    return (
        sudo(
            *("/usr/bin/tmutil", "removeexclusion", "-v", VOLUME),
            unless=is_gone,
            may_fail=True,
        ),
        sudo(
            *("/usr/sbin/diskutil", "apfs", "deleteVolume", VOLUME),
            unless=is_gone,
        ),
    )


def delete_the_account() -> tuple[Command, ...]:
    return (
        sudo(
            *("/usr/sbin/sysadminctl", "-deleteUser", ACCOUNT),
            unless=facts.negated(facts.has_the_account),
        ),
        sudo(
            *("/usr/sbin/dseditgroup", "-o", "delete", ACCOUNT),
            unless=facts.negated(facts.has_the_group),
        ),
    )


SIGN_OUT = Explain(
    "Sign the account ci-vm out: choose it in the user menu, then choose Log "
    "Out in its Apple menu, and come back here.",
    until=facts.account_is_signed_out,
    otherwise="a program of the account ci-vm still runs",
    unless=facts.account_is_signed_out,
)


def _undo(context: Context) -> tuple[Part, ...]:
    return (
        SIGN_OUT,
        *delete_the_volume(),
        *delete_the_account(),
        Do("forgets its note", lambda context: context.notes.forget("u3")),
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
    checks=(
        Check("there is a group ci-vm", facts.has_the_group),
        Check(
            "the account ci-vm is in neither staff nor admin",
            facts.account_is_set_apart,
        ),
        Check(
            "the account cannot unlock the disk",
            facts.account_cannot_unlock_the_disk,
        ),
        Check(
            "the volume ci-vm is there and only its account may enter",
            lambda context: (
                facts.has_the_volume(context)
                and facts.volume_belongs_to_the_account(context)
            ),
        ),
        Check(
            "Time Machine leaves the volume out",
            facts.volume_is_left_out_of_backups,
        ),
    ),
)

IS_GONE = (
    Check("the volume is gone", facts.negated(facts.has_the_volume)),
    Check("the account is gone", facts.negated(facts.has_the_account)),
    Check("the group is gone", facts.negated(facts.has_the_group)),
    Check("its home folder is gone", facts.is_missing(HOME)),
)
