"""The table of the steps that only a person can do."""

import sys
from collections.abc import Sequence
from dataclasses import replace
from itertools import zip_longest

from .setup_work import live_desk
from .step_runner import (
    ClosedFromOutside,
    Desk,
    Mode,
    Step,
    place_of,
    run_step,
    unwind_when_the_terminal_closes,
)
from .steps import (
    accept_licences,
    create_account,
    decide,
    emergency_stop,
    install_programs,
    make_base_image,
    make_job_image,
    remove_everything,
    test_walls,
    upgrade_programs,
)


def _words_on(following: Step) -> str:
    return (
        f"Next: {following.heading}. Run {following.command} in "
        f"{place_of(following)}."
    )


def _in_order(*steps: Step) -> tuple[Step, ...]:
    placed: list[Step] = []
    for number, step in enumerate(steps, start=1):
        place = f"step {number} of {len(steps)}"
        before = placed[-1] if placed else None
        placed.append(replace(step, place=place, before=before))
    return tuple(
        replace(step, next_step=_words_on(following) if following else "")
        for step, following in zip_longest(placed, placed[1:])
        if step
    )


_IN_ORDER = _in_order(
    accept_licences.STEP,
    create_account.STEP,
    install_programs.STEP,
    make_base_image.STEP,
    make_job_image.STEP,
    test_walls.STEP,
    decide.STEP,
)
_AT_ANY_TIME = (
    upgrade_programs.STEP,
    emergency_stop.STEP,
    remove_everything.STEP,
)
STEPS: tuple[Step, ...] = (*_IN_ORDER, *_AT_ANY_TIME)
START = "mise run mac-vm:start -- --hours 8"
STOP = "mise run mac-vm:stop"
COMING = (
    ("rehearse-failures", "rehearse the failures of the Mac", "phase E"),
    ("approve-use", "agree to the use and merge the final wiring", "phase E"),
    ("renew-job-image", "make the monthly job image", "phase F"),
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
    lines = ["The plan is approved. These steps follow, in this order:"]
    upcoming: Step | None = None
    for step in _IN_ORDER:
        is_done = step.is_complete(desk)
        if not is_done and upcoming is None:
            upcoming = step
        lines.append(
            f"  {step.heading} [{step.state(desk)}] {_place(step)}: "
            f"{step.command}"
        )
    lines += [
        f"  later: {title} ({key}, comes with {phase})"
        for key, title, phase in COMING
    ]
    lines.append(
        f"To serve, after the yes of the last step: {START}. To stop: {STOP}"
    )
    lines.append("At any time, in your account:")
    upgrade = upgrade_programs.STEP
    is_half_upgraded = not upgrade.is_complete(desk)
    for step in _AT_ANY_TIME:
        note = " [half done]" if step is upgrade and is_half_upgraded else ""
        lines.append(f"  {step.title}: {step.command}{note}")
    lines.append("Each command also takes --check, --print and --undo.")
    if decide.said_no(desk):
        lines.append(f"Next: nothing. {decide.NO_MORE}")
    elif is_half_upgraded and _IN_ORDER[5].is_complete(desk):
        lines.append(
            f"Next: {upgrade.command} once more, to delete the old program"
        )
    elif upcoming:
        lines.append(f"Next: {upcoming.command} {_place(upcoming)}")
    else:
        lines.append(f"Next: {START} in your account, when jobs shall come")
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
