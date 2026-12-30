from datetime import UTC, datetime

from ..step_runner import Check, Context, Do, Explain, Part, Question, Step

_TEXTS = """\
Read these three licences in your browser:
    Tart     https://github.com/openai/tart/blob/2.43.0/LICENSE
    Softnet  https://github.com/openai/softnet/blob/0.26.0/LICENSE
    macOS    https://www.apple.com/legal/sla/ (your version, section 2B(iii))"""


def _note(context: Context) -> None:
    context.notes.write("u2", {"accepted": datetime.now(UTC).isoformat()})


def _parts(context: Context) -> tuple[Part, ...]:
    return (
        Explain(_TEXTS),
        Question(
            "Do you accept them, and does this use fit all three?",
            "the licences were not accepted, so the work stops here",
        ),
        Do("notes the date of your yes", _note),
    )


def _undo(context: Context) -> tuple[Part, ...]:
    return (
        Do("forgets the noted yes", lambda context: context.notes.forget("u2")),
    )


STEP = Step(
    key="u2",
    title="Accept the licences",
    command="mise run mac-vm:u2",
    changes=("nothing on the Mac; it notes the date of your yes",),
    minutes="about 10 minutes",
    undo_text="mise run mac-vm:u2 --undo forgets the noted yes",
    parts=_parts,
    undo=_undo,
    checks=(
        Check(
            "you accepted the licences",
            lambda context: bool(context.notes.read("u2")),
        ),
    ),
)
