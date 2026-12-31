from ..step_runner import Check, Desk, Do, Part, Step
from . import facts
from .facts import ACCOUNT, IMAGE
from .u5_base_image import STEP as BASE_IMAGE

_COMMAND = "/opt/ci-vm/u6"


def _parts(desk: Desk) -> tuple[Part, ...]:
    return (
        Do(
            "builds the job image from the base, with no hand work",
            lambda desk: desk.work.build_the_image(),
        ),
        Do(
            "makes one start entry in this account and starts the keeper",
            lambda desk: desk.work.install_the_keeper(),
        ),
    )


def _undo(desk: Desk) -> tuple[Part, ...]:
    return (
        Do(
            "stops the keeper and deletes its start entry",
            lambda desk: desk.work.remove_the_keeper(),
        ),
    )


STEP = Step(
    key="u6",
    title="Make the job image and start the keeper",
    command=_COMMAND,
    account=ACCOUNT,
    changes=(
        "a second image that shares most of its disk with the base",
        "one start entry in the account ci-vm only. The keeper does nothing "
        "until your own account asks it",
    ),
    minutes="about 5 minutes of work in 45 minutes",
    undo_text=(
        f"{_COMMAND} --undo stops the keeper and removes its start entry. "
        "/opt/ci-vm/u5 --undo deletes the images"
    ),
    before=BASE_IMAGE,
    parts=_parts,
    undo=_undo,
    undone=(
        Check("no keeper answers", facts.negated(facts.keeper_answers)),
        Check(
            "its start entry is gone",
            lambda desk: not desk.work.keeper_is_installed(),
        ),
    ),
    checks=(
        Check("there is a job image", facts.exists(IMAGE)),
        Check(
            "the keeper runs and answers",
            facts.keeper_answers,
        ),
    ),
)
