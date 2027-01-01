import contextlib
import time

from ..step_runner import (
    SUDO,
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
from .create_account import (
    IS_GONE,
    delete_the_account,
    delete_the_agreed_volume,
    mount_the_volume,
)
from .facts import ACCOUNT, LEAVING, OLD_ROOT, ROOT, VOLUME
from .made_here import (
    ACCOUNT_MADE,
    ALL_MADE,
    GROUP_MADE,
    VOLUME_MADE,
    Made,
    forget_what_is_gone,
    identity_at_the_mount_point,
)
from .our_folders import ALL_OF_THE_PROGRAMS
from .volume_to_delete import ASK_AT_ONCE, is_agreed, keep_the_volume

_COMMAND = "mise run mac-vm:emergency-stop"
_LOG = "/var/root/ci-vm-log"
_ROUNDS = 30
_ENDED = "the programs of the account were ended"
_IS_NOTED = "the account is noted"
_BY_HAND = {
    VOLUME_MADE.kind: "in Disk Utility",
    ACCOUNT_MADE.kind: "in System Settings, Users & Groups",
    GROUP_MADE.kind: f"with: sudo dseditgroup -o delete {ACCOUNT}",
}
_no_account = facts.negated(facts.account_exists)


def _end_the_session(kind: str) -> Command:
    return sudo(
        *("/bin/launchctl", "bootout"),
        Later(
            f"{kind}/the number of ci-vm",
            lambda desk: f"{kind}/{facts.account_number(desk)}",
        ),
        unless=_no_account,
        may_fail=True,
    )


def _timed_programs_stay(desk: Desk) -> bool:
    return _IS_NOTED not in desk.found


_END_THE_TIMED_PROGRAMS = Command(
    (SUDO, "/usr/bin/crontab", "-u", ACCOUNT, "-r"),
    unless=_timed_programs_stay,
    may_fail=True,
    given=Later("y", lambda _: "y\n"),
)
_SWITCH_THE_SIGN_IN_OFF = sudo(
    *("/usr/bin/pwpolicy", "-u", ACCOUNT, "-disableuser"),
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
_LOG_IS_COPIED = "the log was copied"
_LOGS_FOLDER = "the new folder for the log"
# A log that ci-vm made a link must never lead root's copy to another place.
_MAKE_A_NEW_FOLDER = sudo("/usr/bin/mktemp", "-d", f"{_LOG}.XXXXXX")
_COPY_THE_LOG = sudo(
    *("/bin/cp", "-R", f"{VOLUME}/log"),
    Later(_LOGS_FOLDER, lambda desk: desk.found[_LOGS_FOLDER]),
)
_LOOK_AT_THE_COPY = sudo(
    "/usr/bin/find",
    Later(
        f"{_LOGS_FOLDER}/log", lambda desk: f"{desk.found[_LOGS_FOLDER]}/log"
    ),
    *("-maxdepth", "0", "-type", "d"),
)
_DELETE_AN_EMPTY_FOLDER = sudo("/bin/rmdir", _COPY_THE_LOG.words[-1])
_KEEP_THE_LOG = (_MAKE_A_NEW_FOLDER, _COPY_THE_LOG, _LOOK_AT_THE_COPY)
_FIND_FILES_ELSEWHERE = sudo(
    *("/usr/bin/find", "/Users/Shared", "/private/tmp", "/private/var/tmp"),
    *("-user", ACCOUNT, "-print"),
)


def _is_noted(desk: Desk) -> tuple[bool, str]:
    try:
        is_noted = ACCOUNT_MADE.can_be_deleted(desk)
    except StepStoppedError:
        return False, "The list of accounts cannot be read"
    return is_noted, f"There is no note about the account {ACCOUNT}"


def _ask_about_an_unknown_account(desk: Desk) -> None:
    is_noted, doubt = _is_noted(desk)
    if is_noted:
        desk.found[_IS_NOTED] = "yes"
    elif not desk.console.confirm(
        f"{doubt}. End all programs of {ACCOUNT} and switch its sign-in off?"
    ):
        raise StepStoppedError(
            "you said no, so no program was ended and nothing was deleted"
        )


def _forget_wrong_notes(desk: Desk) -> None:
    for made in (ACCOUNT_MADE, GROUP_MADE):
        if facts.surely(made.has_a_wrong_note)(desk):
            desk.console.say(f"  {made.wrong_note(desk)}. It is forgotten.")
            made.forget(desk)
        elif facts.surely(made.has_another_name)(desk):
            made.ask_whether_it_was_renamed(desk)
    if facts.surely(ACCOUNT_MADE.has_another_name)(desk):
        desk.console.say(
            f"  The noted account now has the name "
            f"{ACCOUNT_MADE.name_now(desk)}. Its programs were NOT ended and "
            f"it can still sign in, because this step ends only {ACCOUNT}. If "
            f"you know that it was {ACCOUNT}, end them by hand first: sudo "
            "pkill -KILL -U <that name>"
        )


def _kill_until_nothing_is_left(desk: Desk) -> None:
    for _ in range(_ROUNDS):
        for command in (*_KILL, _END_THE_TIMED_PROGRAMS):
            if not (command.unless and command.unless(desk)):
                given = command.given.look_up(desk) if command.given else None
                desk.mac.run(command.resolved(desk), given)
        if facts.account_runs_nothing(desk):
            desk.found[_ENDED] = "yes"
            desk.console.say("  Every program of the account was ended.")
            return
        time.sleep(0.1)
    raise StepStoppedError(
        "a program of the account ci-vm cannot be ended. Nothing was deleted. "
        "Without a network, restart the Mac, do not sign in to ci-vm, and go on"
    )


def _log_is_copied_now(desk: Desk) -> bool:
    folder = desk.mac.output(_MAKE_A_NEW_FOLDER.resolved(desk)).strip()
    if not folder:
        return False
    desk.found[_LOGS_FOLDER] = folder
    if not desk.mac.run(_COPY_THE_LOG.resolved(desk)):
        desk.mac.run(_DELETE_AN_EMPTY_FOLDER.resolved(desk))
        return False
    if not desk.mac.output(_LOOK_AT_THE_COPY.resolved(desk)).strip():
        return False
    desk.found[_LOG_IS_COPIED] = "yes"
    desk.console.say(
        f"The log is in {folder}. Only root can read it, and its text is "
        "not to be trusted."
    )
    return True


def _keep_the_log(desk: Desk) -> None:
    if _log_is_copied_now(desk):
        return
    if not desk.console.confirm(
        "The log could not be copied. It is the only evidence, and it goes "
        "with the volume. Shall the volume be deleted now?"
    ):
        keep_the_volume(desk)


def _has_no_unknown_volume(desk: Desk) -> bool:
    return VOLUME_MADE.is_ours(desk) or not identity_at_the_mount_point(desk)


def _keep_the_log_of_an_unknown_volume(desk: Desk) -> None:
    if not _log_is_copied_now(desk):
        desk.console.say("  The log could not be copied.")


def _how_to_delete_by_hand(made: Made, desk: Desk) -> str:
    deletion = f"delete it {_BY_HAND[made.kind]}"
    if made is not VOLUME_MADE or _LOG_IS_COPIED in desk.found:
        return deletion
    return (
        "first keep the keeper's log, the only evidence: mount the volume in "
        f"Disk Utility and run: sudo cp -R {VOLUME}/log "
        f'"$(sudo mktemp -d {_LOG}.XXXXXX)" . Then '
        f"{deletion}"
    )


def _show_files_elsewhere(desk: Desk) -> None:
    found = desk.mac.ask(_FIND_FILES_ELSEWHERE.resolved(desk))
    desk.console.say(found.text or "It left none.")
    if not found.worked:
        desk.console.say("  That did not work in full, and the step goes on.")


def _how_it_stays(made: Made, desk: Desk) -> str | None:
    stays = f"The {made.kind} {ACCOUNT} stays"
    try:
        if made.can_be_deleted(desk):
            return f"{stays}: it was not deleted. Run this step again."
        if made.has_another_name(desk):
            return f"{made.another_name(desk)}. Then run this step again."
        if made.is_there(desk):
            return (
                f"{stays}: these steps have no note that they made it. If "
                f"nobody needs it, {_how_to_delete_by_hand(made, desk)}."
            )
    except StepStoppedError:
        return (
            f"The list of each {made.kind} cannot be read, so whether the "
            f"{made.kind} {ACCOUNT} stays cannot be read either."
        )
    return None


def _what_stays(desk: Desk) -> list[str]:
    parts = [how for made in ALL_MADE if (how := _how_it_stays(made, desk))]
    if desk.mac.exists(facts.HOME) and not facts.account_exists(desk):
        parts.append(
            f"{facts.HOME} stays without its account. Delete it by hand."
        )
    folders = [
        f"{folder.path} is not ours, so it stays. If nobody needs it, delete "
        "it by hand."
        if folder.is_foreign(desk)
        else f"{folder.path} stays: it was not deleted. Run this step again."
        for folder in ALL_OF_THE_PROGRAMS
        if folder.is_there(desk)
    ]
    return [*parts, *folders]


def _say_what_was_ended_and_what_stays(desk: Desk) -> None:
    say = desk.console.say
    if _ENDED in desk.found:
        say(f"  Ended: every program of the account {ACCOUNT}.")
    else:
        say(f"  Ended: nothing, because no account has the name {ACCOUNT}.")
    stays = _what_stays(desk)
    for line in stays or ["Nothing of these steps stays."]:
        say(f"  {line}")
    if facts.account_exists(desk):
        say(
            "  Its sign-in is switched off, unless pwpolicy failed above. To "
            "switch it on again: sudo "
            f"pwpolicy -u {ACCOUNT} -enableuser"
        )
        if _timed_programs_stay(desk):
            say(
                "  Its timed programs were not touched and can start again. To "
                f"delete them: sudo crontab -u {ACCOUNT} -r"
            )


def _forget_the_notes(desk: Desk) -> None:
    with contextlib.suppress(StepStoppedError):
        forget_what_is_gone(desk)
    for key in ("test-walls", "decide", "addresses"):
        desk.notes.forget(key)


def _parts(desk: Desk) -> tuple[Part, ...]:
    return (
        Explain(
            "Switch the Wi-Fi off and take out every network cable, now.",
            until=facts.is_offline,
            otherwise="this Mac still has a network. Take it off first",
        ),
        Do(
            "looks for a note about the account, and asks when there is none",
            _ask_about_an_unknown_account,
            unless=_no_account,
        ),
        _END_THE_TIMED_PROGRAMS,
        _SWITCH_THE_SIGN_IN_OFF,
        _end_the_session("gui"),
        _end_the_session("user"),
        Do(
            "ends every program of the account, again and again until none is "
            "left",
            _kill_until_nothing_is_left,
            (*_KILL, _END_THE_TIMED_PROGRAMS),
            unless=_no_account,
        ),
        Do(
            "looks whether the notes name something that is not ci-vm",
            _forget_wrong_notes,
        ),
        ASK_AT_ONCE,
        mount_the_volume(unless=facts.negated(is_agreed), may_fail=True),
        Do(
            "keeps the keeper's log for root alone",
            _keep_the_log,
            _KEEP_THE_LOG,
            unless=facts.negated(is_agreed),
        ),
        Do(
            "keeps the log of a volume without a note for root alone",
            _keep_the_log_of_an_unknown_volume,
            _KEEP_THE_LOG,
            unless=facts.surely(_has_no_unknown_volume),
        ),
        *delete_the_agreed_volume(may_fail=True),
        *(
            part
            for folder in ALL_OF_THE_PROGRAMS
            for part in folder.delete(may_fail=True)
        ),
        Do(
            "shows files that the account left elsewhere",
            _show_files_elsewhere,
            (_FIND_FILES_ELSEWHERE,),
            unless=_no_account,
        ),
        *delete_the_account(may_fail=True, leaves_others=True),
        Do(
            "says what was ended, what stays and what you must delete by hand",
            _say_what_was_ended_and_what_stays,
        ),
        *facts.forget_softnets_setting(),
        Do("forgets the notes about the deleted parts", _forget_the_notes),
        Explain(
            "What is left for you:\n"
            "  1. Delete the files that were named above, if there are any.\n"
            "  2. Restart the Mac, still without a network.\n"
            f"  3. Run {_COMMAND} --check. If it does not say that the step is "
            f"done, run {_COMMAND} again. It stays open while a part named "
            "above is still there.\n"
            "  4. Connect the network only when it says so.\n"
            "  5. On GitHub, from any device, delete the variable "
            "ACCELERATOR_MAC_VM_UNTIL if it exists, and check that no runner "
            "is registered.",
            then="Press Return now to see whether something could not be "
            "deleted, and restart after that",
        ),
    )


def _undo(desk: Desk) -> tuple[Part, ...]:
    return (
        Explain(
            "This cannot be taken back. Set up again from mise run "
            "mac-vm:create-account, only after the cause is known.",
            then="Press Return to end",
        ),
    )


STEP = Step(
    key="emergency-stop",
    title="emergency stop: a job may have got out, so delete the VM account",
    command=_COMMAND,
    changes=(
        "every program of the account ci-vm is ended and its sign-in is "
        "switched off, also when the notes of these steps are lost",
        "the account ci-vm with its home folder, the group and the volume with "
        "all machines are deleted, if the notes say that these steps made them",
        "/opt/ci-vm is deleted, if it holds our program or the notes name it",
        "a copy of the keeper's log is kept for root alone, when the volume "
        "goes or has no note",
    ),
    minutes="about 15 minutes",
    asks_for_the_password=True,
    undo_text="this cannot be undone; the set-up starts again at "
    "mise run mac-vm:create-account",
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
