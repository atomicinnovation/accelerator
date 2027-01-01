from ..step_runner import (
    Check,
    Command,
    Desk,
    Do,
    Explain,
    Part,
    Step,
    StepStoppedError,
)
from . import facts
from .create_account import (
    END_WHAT_IS_LEFT,
    IS_GONE,
    SIGN_OUT,
    delete_the_account,
    delete_the_agreed_volume,
)
from .facts import LEAVING, OLD_ROOT, ROOT
from .install_programs import delete_the_programs
from .made_here import forget_what_is_gone, stop_at_a_namesake
from .our_folders import (
    ALL_OF_THE_PROGRAMS,
    ARRIVED,
    LEAVING_PROGRAMS,
    OLD_PROGRAMS,
    look_at,
)
from .test_walls import remove_the_addresses
from .upgrade_programs import STOP_THE_KEEPER
from .volume_to_delete import ASK_FOR_ITS_NAME, LOOK_AT_THE_VOLUME

_COMMAND = "mise run mac-vm:remove-everything"
_SWITCH = "ACCELERATOR_MAC_VM_UNTIL"


def _switch_is_set(desk: Desk) -> bool:
    listed = desk.mac.ask(
        ["gh", "variable", "list", "--json", "name", "--jq", ".[].name"]
    )
    if not listed.worked:
        raise StepStoppedError(
            "GitHub does not say whether the switch is set. Look at: gh auth "
            "status"
        )
    return _SWITCH in listed.text.split()


def _stop_if_a_runner_is_registered(desk: Desk) -> None:
    count = desk.mac.output(
        [
            *("gh", "api", "repos/{owner}/{repo}/actions/runners"),
            *("--jq", ".total_count"),
        ]
    ).strip()
    if count != "0":
        raise StepStoppedError(
            "GitHub still lists a runner, or does not answer. Look at the "
            "repository's settings, Actions, Runners"
        )


def _forget_all_notes(desk: Desk) -> None:
    forget_what_is_gone(desk)
    desk.work.forget_the_registrar()
    for key in ("accept-licences", "test-walls", "decide", "addresses"):
        desk.notes.forget(key)


def _parts(desk: Desk) -> tuple[Part, ...]:
    return (
        Command(
            ("gh", "variable", "delete", _SWITCH),
            unless=facts.negated(_switch_is_set),
        ),
        Do(
            "asks GitHub whether a runner is still registered",
            _stop_if_a_runner_is_registered,
        ),
        STOP_THE_KEEPER,
        Do(
            "checks that the volume, the account and the group are those that "
            "these steps made",
            stop_at_a_namesake,
        ),
        LOOK_AT_THE_VOLUME,
        look_at(*ALL_OF_THE_PROGRAMS, ARRIVED),
        SIGN_OUT,
        *END_WHAT_IS_LEFT,
        ASK_FOR_ITS_NAME,
        *delete_the_agreed_volume(),
        *delete_the_programs(),
        *OLD_PROGRAMS.delete(),
        *LEAVING_PROGRAMS.delete(),
        *delete_the_account(),
        *remove_the_addresses(),
        *facts.forget_softnets_setting(),
        Explain(
            "In System Settings, Network, Firewall, Options: remove the "
            "permission for Python, if the wall tests made one."
        ),
        Do("deletes the notes of these steps", _forget_all_notes),
    )


def _undo(desk: Desk) -> tuple[Part, ...]:
    return (
        Explain(
            "To set everything up again, start at mise run "
            "mac-vm:accept-licences.",
            then="Press Return to end",
        ),
    )


STEP = Step(
    key="remove-everything",
    title="remove everything from this Mac",
    command=_COMMAND,
    changes=(
        "the account ci-vm, its volume with all machines and images, and "
        "/opt/ci-vm are deleted",
        "the network setting that Softnet wrote is deleted, if it is still "
        "as Softnet wrote it",
        "the switch on GitHub is deleted, if it exists",
    ),
    minutes="about 15 minutes",
    asks_for_the_password=True,
    undo_text="the set-up starts again at mise run mac-vm:accept-licences",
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
        Check(
            "the notes of these steps are gone",
            lambda desk: not desk.notes.path.exists(),
        ),
    ),
)
