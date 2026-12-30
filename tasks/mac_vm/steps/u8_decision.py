from datetime import UTC, datetime

from ..step_runner import Check, Context, Do, Explain, Part, Step
from .u7_wall_tests import STEP as WALL_TESTS


def _decide(context: Context) -> None:
    answer = context.console.choose(
        "Do the walls hold, and may the trial be prepared?", ["yes", "no"]
    )
    context.notes.write(
        "u8", {"answer": answer, "date": datetime.now(UTC).isoformat()}
    )
    if answer == "no":
        context.console.say(
            "Then the work stops here. To take everything off this Mac, run: "
            "mise run mac-vm:remove"
        )


def _parts(context: Context) -> tuple[Part, ...]:
    return (
        Explain("Read the agent's report on the walls."),
        Do("asks for your yes or no and notes it with its date", _decide),
    )


def _undo(context: Context) -> tuple[Part, ...]:
    return (
        Do(
            "forgets the noted answer",
            lambda context: context.notes.forget("u8"),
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
    checks=(
        Check("you decided", lambda context: bool(context.notes.read("u8"))),
    ),
)
