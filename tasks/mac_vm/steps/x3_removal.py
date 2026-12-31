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
from .facts import LEAVING, OLD_ROOT, ROOT
from .made_here import forget_what_is_gone, stop_at_a_namesake
from .our_folders import (
    ALL_OF_THE_PROGRAMS,
    ARRIVED,
    LEAVING_PROGRAMS,
    OLD_PROGRAMS,
    look_at,
)
from .u3_account_and_volume import (
    IS_GONE,
    SIGN_OUT,
    delete_the_account,
    delete_the_volume,
)
from .u4_programs import delete_the_programs
from .u7_wall_tests import remove_the_addresses
from .x1_upgrade import STOP_THE_KEEPER

_COMMAND = "mise run mac-vm:remove"
_SWITCH = "ACCELERATOR_MAC_VM_UNTIL"


def _switch_is_set(desk: Desk) -> bool:
    return _SWITCH in desk.mac.output(
        ["gh", "variable", "list", "--json", "name", "--jq", ".[].name"]
    )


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
    for key in ("u2", "u7", "u8", "addresses"):
        desk.notes.forget(key)


def _parts(desk: Desk) -> tuple[Part, ...]:
    return (
        Do(
            "checks that the volume, the account and the group are those that "
            "U3 made",
            stop_at_a_namesake,
        ),
        look_at(*ALL_OF_THE_PROGRAMS, ARRIVED),
        Command(
            ("gh", "variable", "delete", _SWITCH),
            unless=facts.negated(_switch_is_set),
        ),
        Do(
            "asks GitHub whether a runner is still registered",
            _stop_if_a_runner_is_registered,
        ),
        STOP_THE_KEEPER,
        SIGN_OUT,
        *delete_the_volume(),
        *delete_the_programs(),
        *OLD_PROGRAMS.delete(),
        *LEAVING_PROGRAMS.delete(),
        *delete_the_account(),
        *remove_the_addresses(),
        *facts.forget_softnets_setting(),
        Explain(
            "In System Settings, Network, Firewall, Options: remove the "
            "permission for Python, if U7 made one."
        ),
        Do("deletes the notes of these steps", _forget_all_notes),
    )


def _undo(desk: Desk) -> tuple[Part, ...]:
    return (
        Explain("To set everything up again, start at mise run mac-vm:u2."),
    )


STEP = Step(
    key="remove",
    title="Take everything off this Mac",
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
    undo_text="the set-up starts again at mise run mac-vm:u2",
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
