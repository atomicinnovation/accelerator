from ..step_runner import Check, Desk, Do, Explain, Part, Step
from . import facts
from .facts import ACCOUNT, BASE, IMAGE
from .u4_programs import STEP as PROGRAMS

_COMMAND = "/opt/ci-vm/u5"
_CLICKS = """\
A download of about 20 GB comes first. Then a window opens with a new Mac in it.
Do this in that window:
  1. Choose language and country. Skip every sign-in, and every offer to share
     something. Make the user "builder", with any password.
  2. Open Terminal there and type these lines, one by one:
         sudo networksetup -setdnsservers Ethernet 9.9.9.9 1.1.1.1
         ping -c 1 github.com
     If the second line fails, close the window and tell the agent. Never start
     the machine without its walls to get past this.
  3. Type this, and click through what it shows:
         xcode-select --install
  4. When that is done, type:
         curl -fsSLo b.py {address}
         shasum -a 256 b.py
     The answer must be
         {sum}
     If it is, type:
         sudo python3 b.py
  5. In System Settings, General, Software Update: install what is offered for
     macOS 26. Do not change to a newer major version.
  6. Shut that Mac down from its own Apple menu.
Keep these lines in view."""


def _look_for_a_base(desk: Desk) -> None:
    desk.work.accept_an_existing_base()


def _parts(desk: Desk) -> tuple[Part, ...]:
    address, expected = desk.work.bootstrap()
    return (
        Do("looks for a base that is finished already", _look_for_a_base),
        Explain(
            _CLICKS.format(address=address, sum=expected),
            unless=facts.exists(BASE),
        ),
        Do(
            "downloads Apple's image, checks it, opens the machine behind its "
            "walls, and tries its guest agent afterwards",
            lambda desk: desk.work.make_the_base(),
            unless=facts.exists(BASE),
        ),
    )


def _undo(desk: Desk) -> tuple[Part, ...]:
    return (
        Do(
            "deletes the base, the job images and the downloads",
            lambda desk: desk.work.delete_the_images(),
        ),
    )


STEP = Step(
    key="u5",
    title="Make the base image",
    command=_COMMAND,
    account=ACCOUNT,
    changes=("about 50 GB on the volume ci-vm, and nothing else",),
    minutes="about 30 minutes of clicks in 90 minutes",
    undo_text=f"{_COMMAND} --undo deletes all machines and images",
    before=PROGRAMS,
    parts=_parts,
    undo=_undo,
    undone=(
        Check("no base is noted", facts.is_missing(BASE)),
        Check("no job image is noted", facts.is_missing(IMAGE)),
    ),
    checks=(
        Check("the base is made and its agent answered", facts.exists(BASE)),
    ),
)
