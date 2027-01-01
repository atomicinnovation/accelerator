from datetime import UTC, datetime

from ..step_runner import Check, Desk, Do, Explain, Part, Step

NO_MORE = (
    "You said no, so the work stops here. To take everything off this Mac, "
    "run: mise run mac-vm:remove-everything. To answer again, run: mise run "
    "mac-vm:decide"
)


def _installed_program(desk: Desk) -> str | None:
    return (desk.work.version() or {}).get("commit")


def _answer(desk: Desk) -> str | None:
    note = desk.notes.read("decide")
    installed = _installed_program(desk)
    is_current = installed is not None and note.get("commit") == installed
    return note.get("answer") if is_current else None


def said_yes(desk: Desk) -> bool:
    return _answer(desk) == "yes"


def said_no(desk: Desk) -> bool:
    return _answer(desk) == "no"


def _ending(desk: Desk) -> str:
    return NO_MORE if said_no(desk) else ""


def _decide(desk: Desk) -> None:
    answer = desk.console.choose(
        "Do the walls hold, and may the trial be prepared?", ["yes", "no"]
    )
    desk.notes.write(
        "decide",
        {
            "answer": answer,
            "date": datetime.now(UTC).isoformat(),
            "commit": _installed_program(desk),
        },
    )


def _parts(desk: Desk) -> tuple[Part, ...]:
    return (
        Explain(
            "Ask the agent for its report on the walls, and read it. The table "
            "of all walls is in ~/.config/accelerator-mac-vm/walls.txt, and "
            "the look after the restart is in walls-after-restart.txt beside "
            "it."
        ),
        Do("asks for your yes or no and notes it with its date", _decide),
    )


def _undo(desk: Desk) -> tuple[Part, ...]:
    return (
        Do(
            "forgets the noted answer",
            lambda desk: desk.notes.forget("decide"),
        ),
    )


STEP = Step(
    key="decide",
    title="decide: yes or no",
    command="mise run mac-vm:decide",
    changes=("nothing on the Mac; it notes your answer and its date",),
    minutes="about 5 minutes",
    undo_text="mise run mac-vm:decide --undo forgets the answer",
    parts=_parts,
    undo=_undo,
    undone=(
        Check("the answer is forgotten", lambda d: not d.notes.read("decide")),
    ),
    ending=_ending,
    answer=_answer,
    checks=(Check("you said yes for the installed program", said_yes),),
)
