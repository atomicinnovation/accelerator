from datetime import UTC, datetime

from ..step_runner import Check, Desk, Do, Explain, Part, Step
from .u7_wall_tests import STEP as WALL_TESTS


def _decide(desk: Desk) -> None:
    answer = desk.console.choose(
        "Do the walls hold, and may the trial be prepared?", ["yes", "no"]
    )
    desk.notes.write(
        "u8", {"answer": answer, "date": datetime.now(UTC).isoformat()}
    )
    if answer == "no":
        desk.console.say(
            "Then the work stops here. To take everything off this Mac, run: "
            "mise run mac-vm:remove"
        )


def _parts(desk: Desk) -> tuple[Part, ...]:
    return (
        Explain("Read the agent's report on the walls."),
        Do("asks for your yes or no and notes it with its date", _decide),
    )


def _undo(desk: Desk) -> tuple[Part, ...]:
    return (
        Do(
            "forgets the noted answer",
            lambda desk: desk.notes.forget("u8"),
        ),
    )


STEP = Step(
    key="u8",
    title="Decide: yes or no",
    command="mise run mac-vm:u8",
    changes=("nothing on the Mac; it notes your answer and its date",),
    minutes="about 5 minutes",
    undo_text="mise run mac-vm:u8 --undo forgets the answer",
    before=WALL_TESTS,
    parts=_parts,
    undo=_undo,
    undone=(
        Check("the answer is forgotten", lambda d: not d.notes.read("u8")),
    ),
    checks=(Check("you decided", lambda desk: bool(desk.notes.read("u8"))),),
)
