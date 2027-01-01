from ..step_runner import (
    Check,
    Desk,
    Do,
    Explain,
    Part,
    Step,
    StepStoppedError,
    sudo,
)
from . import facts
from .create_account import END_WHAT_IS_LEFT, SIGN_OUT
from .facts import LEAVING, OLD_ROOT, ROOT
from .our_folders import (
    LEAVING_PROGRAMS,
    OLD_PROGRAMS,
    PROGRAMS,
    look_at,
)
from .test_walls import STEP as WALL_TESTS

_COMMAND = "mise run mac-vm:upgrade-programs"
_has_an_old_program = facts.exists(OLD_ROOT)
_no_keeper = facts.negated(facts.keeper_answers)

STOP_THE_KEEPER = Explain(
    "Switch to the account ci-vm with the user menu, run "
    "/opt/ci-vm/make-job-image --undo there, and come back to this account.",
    until=_no_keeper,
    otherwise="the keeper still runs",
    unless=_no_keeper,
)


def _stop_until_the_walls_hold(desk: Desk) -> None:
    if not WALL_TESTS.is_complete(desk):
        raise StepStoppedError(
            "the new program is not proved yet. The old one is kept. Run in "
            "this order: mise run mac-vm:install-programs, "
            "/opt/ci-vm/make-base-image, /opt/ci-vm/make-job-image, "
            "mise run mac-vm:test-walls"
        )


def _delete_what_leaves() -> tuple[Part, ...]:
    # A half-deleted program must not have a name from which it can come back.
    return (
        look_at(LEAVING_PROGRAMS),
        SIGN_OUT,
        *END_WHAT_IS_LEFT,
        *LEAVING_PROGRAMS.delete(),
    )


def _parts(desk: Desk) -> tuple[Part, ...]:
    if desk.mac.exists(LEAVING):
        return _delete_what_leaves()
    if _has_an_old_program(desk):
        return (
            Do(
                "checks that the walls hold with the new program",
                _stop_until_the_walls_hold,
            ),
            look_at(OLD_PROGRAMS),
            sudo("/bin/mv", OLD_ROOT, LEAVING),
            *_delete_what_leaves(),
            Explain(
                "To free disk, sign in to the account ci-vm again and run: "
                "/opt/ci-vm/program/ci-vm image prune"
            ),
        )
    return (
        look_at(PROGRAMS),
        STOP_THE_KEEPER,
        sudo("/bin/mv", ROOT, OLD_ROOT),
    )


def _undo(desk: Desk) -> tuple[Part, ...]:
    is_whole = facts.negated(_has_an_old_program)
    return (
        Explain(
            SIGN_OUT.text,
            until=SIGN_OUT.until,
            otherwise=SIGN_OUT.otherwise,
            unless=lambda desk: (
                is_whole(desk) or facts.account_is_signed_out(desk)
            ),
        ),
        *(() if is_whole(desk) else END_WHAT_IS_LEFT),
        look_at(PROGRAMS, OLD_PROGRAMS),
        *PROGRAMS.delete(unless=is_whole),
        sudo("/bin/mv", OLD_ROOT, ROOT, unless=is_whole),
        Explain(
            "In the account ci-vm, run: /opt/ci-vm/program/ci-vm keeper install"
        ),
    )


def _ending(desk: Desk) -> str:
    if not _has_an_old_program(desk):
        return "Done: the upgrade is complete and the old program is gone."
    return (
        "Done: the old program is put aside. Now run, in this order: mise run "
        "mac-vm:install-programs in this account, /opt/ci-vm/make-base-image "
        "and /opt/ci-vm/make-job-image in the account ci-vm, mise run "
        "mac-vm:test-walls in this account, and "
        f"{_COMMAND} once more."
    )


STEP = Step(
    key="upgrade-programs",
    title="upgrade the programs to a new version",
    command=_COMMAND,
    changes=(
        "first run: /opt/ci-vm is renamed to /opt/ci-vm-old and nothing serves",
        "second run, after the new walls hold: /opt/ci-vm-old is deleted",
    ),
    minutes="about 45 minutes with steps 3 to 6",
    asks_for_the_password=True,
    undo_text=f"{_COMMAND} --undo puts the old program back, until the second "
    "run has deleted it",
    parts=_parts,
    undo=_undo,
    ending=_ending,
    repeats=True,
    undone=(
        Check("no program is kept aside", facts.is_missing(OLD_ROOT)),
        Check("the program is there", facts.exists(ROOT)),
    ),
    checks=(
        Check("no old program is kept", facts.is_missing(OLD_ROOT)),
        Check("no old program is half deleted", facts.is_missing(LEAVING)),
    ),
)
