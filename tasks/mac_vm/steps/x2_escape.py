from ..step_runner import (
    SUDO,
    Check,
    Command,
    Context,
    Do,
    Explain,
    Later,
    Part,
    Step,
    sudo,
)
from . import facts
from .facts import ACCOUNT, OLD_ROOT, ROOT, VOLUME
from .u3_account_and_volume import (
    IS_GONE,
    delete_the_account,
    delete_the_volume,
)

_COMMAND = "mise run mac-vm:escape"
_no_account = facts.negated(facts.has_the_account)


def _number(context: Context) -> str:
    return context.mac.output(["/usr/bin/id", "-u", ACCOUNT]).strip()


def _end_the_session(kind: str) -> Command:
    return sudo(
        *("/bin/launchctl", "bootout"),
        Later(
            f"{kind}/the number of ci-vm",
            lambda context: f"{kind}/{_number(context)}",
        ),
        unless=_no_account,
        may_fail=True,
    )


def _forget_the_notes(context: Context) -> None:
    for key in ("u3", "u7", "u8"):
        context.notes.forget(key)


def _parts(context: Context) -> tuple[Part, ...]:
    return (
        Explain(
            "Switch the Wi-Fi off and take out every network cable, now.",
            until=facts.is_offline,
            otherwise="this Mac still has a network. Take it off first",
        ),
        _end_the_session("gui"),
        _end_the_session("user"),
        sudo(
            *("/usr/bin/pkill", "-KILL", "-U", ACCOUNT),
            unless=_no_account,
            may_fail=True,
        ),
        sudo(
            *("/bin/cp", "-R", f"{VOLUME}/log", "/var/root/ci-vm-log"),
            unless=facts.negated(facts.has_the_volume),
            may_fail=True,
        ),
        sudo(
            *("/usr/bin/crontab", "-u", ACCOUNT, "-r"),
            unless=_no_account,
            may_fail=True,
        ),
        *delete_the_volume(),
        sudo("/bin/rm", "-rf", ROOT, OLD_ROOT),
        Command(
            (
                *(SUDO, "/usr/bin/find", "/Users/Shared", "/private/tmp"),
                *("/private/var/tmp", "-user", ACCOUNT, "-print"),
            ),
            unless=_no_account,
        ),
        *delete_the_account(),
        Do("forgets the notes about the deleted parts", _forget_the_notes),
        Explain(
            "If the line with find showed files, delete them by hand. Then "
            "restart the Mac, still without a network. After it, run "
            f"{_COMMAND} --check. Connect the network only when that says "
            "that the step is done. The log is in /var/root/ci-vm-log: only "
            "root can read it, and its text is not to be trusted. On GitHub, "
            "from any device, delete the variable ACCELERATOR_MAC_VM_UNTIL if "
            "it exists, and check that no runner is registered."
        ),
    )


def _undo(context: Context) -> tuple[Part, ...]:
    return (
        Explain(
            "This cannot be taken back. Set up again from mise run mac-vm:u3, "
            "only after the cause is known."
        ),
    )


STEP = Step(
    key="escape",
    title="A job may have got out: remove the VM account at once",
    command=_COMMAND,
    changes=(
        "the account ci-vm, its volume with all machines, its home folder "
        "and /opt/ci-vm are deleted",
        "a copy of the keeper's log is kept for root alone",
    ),
    minutes="about 15 minutes",
    asks_for_the_password=True,
    undo_text="this cannot be undone; the set-up starts again at U3",
    parts=_parts,
    undo=_undo,
    checks=(
        *IS_GONE,
        Check("the programs are gone", facts.is_missing(ROOT)),
        Check("no old programs are left", facts.is_missing(OLD_ROOT)),
    ),
)
