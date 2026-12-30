from ..step_runner import (
    Check,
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
from .u7_wall_tests import STEP as WALL_TESTS

_COMMAND = "mise run mac-vm:upgrade"
_has_an_old_program = facts.exists(OLD_ROOT)

STOP_THE_KEEPER = Explain(
    "Switch to the account ci-vm with the user menu, run /opt/ci-vm/u6 --undo "
    "there, and come back to this account.",
    until=facts.is_missing(SOCKET),
    otherwise="the keeper still runs",
    unless=facts.is_missing(SOCKET),
)


def _stop_until_the_walls_hold(context: Context) -> None:
    if not WALL_TESTS.is_complete(context):
        raise StepStoppedError(
            "the new program is not proved yet. The old one is kept. Run in "
            "this order: mise run mac-vm:u4, /opt/ci-vm/u5, /opt/ci-vm/u6, "
            "mise run mac-vm:u7"
        )


def _parts(context: Context) -> tuple[Part, ...]:
    if _has_an_old_program(context):
        return (
            Do(
                "checks that the walls hold with the new program",
                _stop_until_the_walls_hold,
            ),
            sudo("/bin/rm", "-rf", OLD_ROOT),
            Explain(
                "To free disk, run in the account ci-vm: "
                "/opt/ci-vm/program/ci-vm image prune"
            ),
        )
    return (STOP_THE_KEEPER, sudo("/bin/mv", ROOT, OLD_ROOT))


def _undo(context: Context) -> tuple[Part, ...]:
    is_whole = facts.negated(_has_an_old_program)
    return (
        Explain(
            STOP_THE_KEEPER.text,
            until=STOP_THE_KEEPER.until,
            otherwise=STOP_THE_KEEPER.otherwise,
            unless=lambda context: (
                is_whole(context) or not context.mac.exists(SOCKET)
            ),
        ),
        sudo(
            *("/bin/rm", "-rf", ROOT),
            unless=lambda context: (
                is_whole(context) or not context.mac.exists(ROOT)
            ),
        ),
        sudo("/bin/mv", OLD_ROOT, ROOT, unless=is_whole),
        Explain(
            "In the account ci-vm, run: /opt/ci-vm/program/ci-vm keeper install"
        ),
    )


def _ending(context: Context) -> str:
    if not _has_an_old_program(context):
        return "Done: the upgrade is complete and the old program is gone."
    return (
        "Done: the old program is put aside. Now run, in this order: mise run "
        "mac-vm:u4 in this account, /opt/ci-vm/u5 and /opt/ci-vm/u6 in the "
        "account ci-vm, mise run mac-vm:u7 in this account, and "
        f"{_COMMAND} once more."
    )


STEP = Step(
    key="upgrade",
    title="Change to a new version of the programs",
    command=_COMMAND,
    changes=(
        "first run: /opt/ci-vm is renamed to /opt/ci-vm-old and nothing serves",
        "second run, after the new walls hold: /opt/ci-vm-old is deleted",
    ),
    minutes="about 45 minutes with the steps U4 to U7",
    asks_for_the_password=True,
    undo_text=f"{_COMMAND} --undo puts the old program back, until the second "
    "run has deleted it",
    parts=_parts,
    undo=_undo,
    ending=_ending,
    repeats=True,
    checks=(
        Check("no old program is kept", facts.negated(_has_an_old_program)),
    ),
)
