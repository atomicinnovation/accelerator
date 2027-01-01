from datetime import UTC, datetime

from ..step_runner import Check, Desk, Do, Explain, Part, Question, Step

_TEXTS = """\
Read these three licences in your browser:
    Tart     https://github.com/openai/tart/blob/2.43.0/LICENSE
    Softnet  https://github.com/openai/softnet/blob/0.26.0/LICENSE
    macOS    https://www.apple.com/legal/sla/ (your version, section 2B(iii))"""


def _note(desk: Desk) -> None:
    desk.notes.write(
        "accept-licences", {"accepted": datetime.now(UTC).isoformat()}
    )


def _parts(desk: Desk) -> tuple[Part, ...]:
    return (
        Explain(_TEXTS),
        Question(
            "Do you accept them, and does this use fit all three?",
            "the licences were not accepted, so the work stops here",
        ),
        Do("notes the date of your yes", _note),
    )


def _undo(desk: Desk) -> tuple[Part, ...]:
    return (
        Do(
            "forgets the noted yes",
            lambda desk: desk.notes.forget("accept-licences"),
        ),
    )


STEP = Step(
    key="accept-licences",
    title="accept the licences",
    command="mise run mac-vm:accept-licences",
    changes=("nothing on the Mac; it notes the date of your yes",),
    minutes="about 10 minutes",
    undo_text="mise run mac-vm:accept-licences --undo forgets the noted yes",
    parts=_parts,
    undo=_undo,
    undone=(
        Check(
            "the yes is forgotten",
            lambda desk: not desk.notes.read("accept-licences"),
        ),
    ),
    checks=(
        Check(
            "you accepted the licences",
            lambda desk: bool(desk.notes.read("accept-licences")),
        ),
    ),
)
