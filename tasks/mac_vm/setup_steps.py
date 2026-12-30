"""The table of the steps that only a person can do."""

import sys
from collections.abc import Sequence

from .setup_work import live_desk
from .step_runner import (
    ClosedFromOutside,
    Desk,
    Mode,
    Step,
    run_step,
    unwind_when_the_terminal_closes,
)
from .steps import (
    u2_licences,
    u3_account_and_volume,
    u4_programs,
    u5_base_image,
    u6_job_image_and_keeper,
    u7_wall_tests,
    u8_decision,
    x1_upgrade,
    x2_escape,
    x3_removal,
)

_IN_ORDER = (
    u2_licences.STEP,
    u3_account_and_volume.STEP,
    u4_programs.STEP,
    u5_base_image.STEP,
    u6_job_image_and_keeper.STEP,
    u7_wall_tests.STEP,
    u8_decision.STEP,
)
_AT_ANY_TIME = (x1_upgrade.STEP, x2_escape.STEP, x3_removal.STEP)
STEPS: tuple[Step, ...] = (*_IN_ORDER, *_AT_ANY_TIME)
COMING = (
    ("u9", "Agree to the trial and start it", "phase D"),
    ("u10", "The rehearsal with the Mac", "phase E"),
    ("u11", "Agree, and merge the final wiring", "phase E"),
    ("u12", "The monthly image", "phase F"),
)
_MODES: dict[tuple[str, ...], Mode] = {
    (): Mode.RUN,
    ("--check",): Mode.CHECK,
    ("--print",): Mode.PRINT,
    ("--undo",): Mode.UNDO,
    ("--print", "--undo"): Mode.PRINT_UNDO,
}


def step_named(key: str) -> Step:
    return next(step for step in STEPS if step.key == key)


def _place(step: Step) -> str:
    is_the_vm_accounts = step.account == "ci-vm"
    return "in the account ci-vm" if is_the_vm_accounts else "in your account"


def overview(desk: Desk) -> str:
    lines = ["The steps in order, U1 (the approval) being done:"]
    upcoming: Step | None = None
    for step in _IN_ORDER:
        is_done = step.is_complete(desk)
        if not is_done and upcoming is None:
            upcoming = step
        state = "done" if is_done else "open"
        lines.append(
            f"  {step.key.upper():<4} {state}  {step.title}: {step.command} "
            f"({_place(step)})"
        )
    lines += [
        f"  {key.upper():<4} later {title}: comes with {phase}"
        for key, title, phase in COMING
    ]
    lines.append("At any time, in your account:")
    lines += [f"  {step.command}: {step.title}" for step in _AT_ANY_TIME]
    lines.append("Each command also takes --check, --print and --undo.")
    if upcoming:
        lines.append(f"Next: {upcoming.command} {_place(upcoming)}")
    else:
        lines.append("Next: nothing until the next phase is ready.")
    return "\n".join(lines)


def main(key: str, arguments: Sequence[str] | None = None) -> int:
    given = sys.argv[1:] if arguments is None else arguments
    mode = _MODES.get(tuple(sorted(given)))
    if mode is None:
        print(
            "This takes --check, --print, --undo, or --print --undo.",
            file=sys.stderr,
        )
        return 2
    unwind_when_the_terminal_closes()
    try:
        return run_step(step_named(key), live_desk(), mode)
    except ClosedFromOutside:
        return 1
