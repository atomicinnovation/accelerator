import time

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
from .facts import ACCOUNT, LEAVING, OLD_ROOT, ROOT, VOLUME
from .made_here import (
    ACCOUNT_MADE,
    VOLUME_MADE,
    forget_what_is_gone,
    stop_at_a_namesake,
)
from .our_folders import ALL_OF_THE_PROGRAMS
from .u3_account_and_volume import (
    IS_GONE,
    delete_the_account,
    delete_the_volume,
    mount_the_volume,
)

_COMMAND = "mise run mac-vm:escape"
_LOG = "/var/root/ci-vm-log"
_ROUNDS = 30
_no_account = facts.negated(ACCOUNT_MADE.is_there)


def _number(desk: Desk) -> str:
    return desk.mac.output(["/usr/bin/id", "-u", ACCOUNT]).strip()


def _end_the_session(kind: str) -> Command:
    return sudo(
        *("/bin/launchctl", "bootout"),
        Later(
            f"{kind}/the number of ci-vm",
            lambda desk: f"{kind}/{_number(desk)}",
        ),
        unless=_no_account,
        may_fail=True,
    )


_END_THE_TIMED_PROGRAMS = sudo(
    *("/usr/bin/crontab", "-u", ACCOUNT, "-r"),
    unless=_no_account,
    may_fail=True,
)
_KILL = tuple(
    sudo(
        *("/usr/bin/pkill", "-KILL", whose, ACCOUNT),
        unless=_no_account,
        may_fail=True,
    )
    for whose in ("-U", "-u")
)
_COPY_THE_LOG = sudo("/bin/cp", "-R", f"{VOLUME}/log", _LOG)
_FIND_FILES_ELSEWHERE = sudo(
    *("/usr/bin/find", "/Users/Shared", "/private/tmp", "/private/var/tmp"),
    *("-user", ACCOUNT, "-print"),
)


def _kill_until_nothing_is_left(desk: Desk) -> None:
    for _ in range(_ROUNDS):
        for command in (*_KILL, _END_THE_TIMED_PROGRAMS):
            desk.mac.run(command.resolved(desk))
        if facts.account_is_signed_out(desk):
            return
        time.sleep(0.1)
    raise StepStoppedError(
        "a program of the account ci-vm cannot be ended. Nothing was deleted. "
        "Without a network, restart the Mac, do not sign in to ci-vm, and go on"
    )


def _keep_the_log(desk: Desk) -> None:
    if desk.mac.run(_COPY_THE_LOG.resolved(desk)):
        desk.console.say(
            f"The log is in {_LOG}. Only root can read it, and its text is "
            "not to be trusted."
        )
    elif not desk.console.confirm(
        "The log could not be copied. It is the only evidence, and it goes "
        "with the volume. Shall the volume be deleted now?"
    ):
        raise StepStoppedError("the volume with the log is kept")


def _show_files_elsewhere(desk: Desk) -> None:
    found = desk.mac.ask(_FIND_FILES_ELSEWHERE.resolved(desk))
    desk.console.say(found.text or "It left none.")
    if not found.worked:
        desk.console.say("  That did not work in full, and the step goes on.")


def _name_the_folders_that_stay(desk: Desk) -> None:
    for folder in ALL_OF_THE_PROGRAMS:
        if folder.is_foreign(desk):
            desk.console.say(f"  {folder.path} is not ours, so it stays.")


def _forget_the_notes(desk: Desk) -> None:
    forget_what_is_gone(desk)
    for key in ("u7", "u8", "addresses"):
        desk.notes.forget(key)


def _parts(desk: Desk) -> tuple[Part, ...]:
    return (
        Explain(
            "Switch the Wi-Fi off and take out every network cable, now.",
            until=facts.is_offline,
            otherwise="this Mac still has a network. Take it off first",
        ),
        Do(
            "checks that the volume, the account and the group are those that "
            "U3 made",
            stop_at_a_namesake,
        ),
        _END_THE_TIMED_PROGRAMS,
        _end_the_session("gui"),
        _end_the_session("user"),
        Do(
            "ends every program of the account, again and again until none is "
            "left",
            _kill_until_nothing_is_left,
            (*_KILL, _END_THE_TIMED_PROGRAMS),
            unless=_no_account,
        ),
        mount_the_volume(may_fail=True),
        Do(
            "keeps the keeper's log for root alone",
            _keep_the_log,
            (_COPY_THE_LOG,),
            unless=VOLUME_MADE.is_not_ours,
        ),
        *delete_the_volume(may_fail=True),
        *(
            part
            for folder in ALL_OF_THE_PROGRAMS
            for part in folder.delete(may_fail=True)
        ),
        Do(
            "names each folder that is not ours and stays",
            _name_the_folders_that_stay,
        ),
        Do(
            "shows files that the account left elsewhere",
            _show_files_elsewhere,
            (_FIND_FILES_ELSEWHERE,),
            unless=_no_account,
        ),
        *delete_the_account(may_fail=True),
        *facts.forget_softnets_setting(),
        Do("forgets the notes about the deleted parts", _forget_the_notes),
        Explain(
            "If there were files elsewhere, delete them by hand. Then "
            "restart the Mac, still without a network. After it, run "
            f"{_COMMAND} --check. Connect the network only when that says "
            "that the step is done. On GitHub, from any device, delete the "
            "variable ACCELERATOR_MAC_VM_UNTIL if it exists, and check that "
            "no runner is registered."
        ),
    )


def _undo(desk: Desk) -> tuple[Part, ...]:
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
    can_be_undone=False,
    parts=_parts,
    undo=_undo,
    checks=(
        *IS_GONE,
        Check("the programs are gone", facts.is_missing(ROOT)),
        Check("no old programs are left", facts.is_missing(OLD_ROOT)),
        Check("no programs are half deleted", facts.is_missing(LEAVING)),
        Check(
            "Softnet's network setting is gone",
            facts.negated(facts.has_softnets_setting),
        ),
    ),
)
