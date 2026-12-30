from ..step_runner import (
    Check,
    Command,
    Context,
    Do,
    Explain,
    Part,
    Step,
    StepStoppedError,
    sudo,
)
from . import facts
from .facts import OLD_ROOT, ROOT, SOCKET
from .u3_account_and_volume import (
    IS_GONE,
    SIGN_OUT,
    delete_the_account,
    delete_the_volume,
)
from .u4_programs import delete_the_programs
from .x1_upgrade import STOP_THE_KEEPER

_COMMAND = "mise run mac-vm:remove"
_SWITCH = "ACCELERATOR_MAC_VM_UNTIL"


def _switch_is_set(context: Context) -> bool:
    return _SWITCH in context.mac.output(
        ["gh", "variable", "list", "--json", "name", "--jq", ".[].name"]
    )


def _stop_if_a_runner_is_registered(context: Context) -> None:
    count = context.mac.output(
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


def _forget_all_notes(context: Context) -> None:
    for key in ("u2", "u3", "u7", "u8"):
        context.notes.forget(key)


def _parts(context: Context) -> tuple[Part, ...]:
    return (
        Command(
            ("gh", "variable", "delete", _SWITCH),
            unless=facts.negated(_switch_is_set),
        ),
        Do(
            "asks GitHub whether a runner is still registered",
            _stop_if_a_runner_is_registered,
        ),
        Explain(
            STOP_THE_KEEPER.text,
            until=facts.is_missing(SOCKET),
            otherwise=STOP_THE_KEEPER.otherwise,
            unless=facts.is_missing(SOCKET),
        ),
        SIGN_OUT,
        *delete_the_volume(),
        *delete_the_programs(),
        sudo("/bin/rm", "-rf", OLD_ROOT, unless=facts.is_missing(OLD_ROOT)),
        *delete_the_account(),
        sudo(
            *facts.FORGET_SOFTNETS_SETTING,
            unless=facts.negated(facts.has_softnets_setting),
        ),
        Explain(
            "In System Settings, Network, Firewall, Options: remove the "
            "permission for Python, if U7 made one."
        ),
        Do("deletes the notes of these steps", _forget_all_notes),
    )


def _undo(context: Context) -> tuple[Part, ...]:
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
    parts=_parts,
    undo=_undo,
    checks=(
        *IS_GONE,
        Check("the programs are gone", facts.is_missing(ROOT)),
        Check("no old programs are left", facts.is_missing(OLD_ROOT)),
        Check(
            "Softnet's network setting is gone",
            facts.negated(facts.has_softnets_setting),
        ),
        Check(
            "the notes of these steps are gone",
            lambda context: not context.notes.path.exists(),
        ),
    ),
)
