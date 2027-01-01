import re

from ..step_runner import (
    Check,
    Desk,
    Do,
    Explain,
    Part,
    Step,
    StepStoppedError,
)
from . import facts
from .facts import ACCOUNT, BASE, IMAGE

_COMMAND = "/opt/ci-vm/make-base-image"
_LEAST_MACOS = (26, 7, 5)
_LEAST_TEXT = ".".join(map(str, _LEAST_MACOS))
_VERSION = re.compile(r"\d+(\.\d+)*")
_DOWNLOAD_FIRST = """\
A download of about 20 GB comes first. Nothing is shown while it runs, and it
can take an hour or more. Do not stop it: a stopped download begins again. Then
a window opens with a new Mac in it.
"""
_OPEN_AGAIN = """\
The machine of the last run is still there, but its guest agent was not reached.
So there is no download, and its window opens again. Go on with the first line
below that is not done yet.
"""
_CLICKS = """\
Do this in the window with the new Mac:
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


def _stop_on_another_macos(desk: Desk) -> None:
    version = desk.mac.output(["/usr/bin/sw_vers", "-productVersion"]).strip()
    if not _VERSION.fullmatch(version):
        raise StepStoppedError("the version of macOS cannot be read")
    numbers = tuple(map(int, version.split(".")))
    if numbers[0] > _LEAST_MACOS[0]:
        raise StepStoppedError(
            f"this Mac runs macOS {version}. Machines behind Softnet may get "
            "no network on it, and this step is planned for macOS "
            f"{_LEAST_MACOS[0]}. Tell the agent"
        )
    if numbers < _LEAST_MACOS:
        raise StepStoppedError(
            f"this Mac runs macOS {version}, older than {_LEAST_TEXT}. It may "
            "refuse the image, and before 26.6 it has a known flaw in Apple's "
            f"virtualisation. In your own account, install "
            f"the newest minor version of macOS {_LEAST_MACOS[0]}: System "
            "Settings, General, Software Update. Then sign in to the account "
            f"ci-vm and run {_COMMAND} again"
        )


def _look_for_a_base(desk: Desk) -> None:
    desk.work.accept_an_existing_base()


def _parts(desk: Desk) -> tuple[Part, ...]:
    address, expected = desk.work.bootstrap()
    clicks = _CLICKS.format(address=address, sum=expected)
    is_made = facts.exists(BASE)
    return (
        Do("checks the version of macOS", _stop_on_another_macos),
        Do("looks for a base that is finished already", _look_for_a_base),
        Explain(
            _DOWNLOAD_FIRST + clicks,
            then="Press Return to start the download; the window comes later",
            unless=lambda desk: is_made(desk) or desk.work.base_is_begun(),
        ),
        Explain(
            _OPEN_AGAIN + clicks,
            then="Press Return to open the window",
            unless=lambda desk: is_made(desk) or not desk.work.base_is_begun(),
        ),
        Do(
            "downloads Apple's image, checks it, opens the machine behind its "
            "walls, and tries its guest agent afterwards",
            lambda desk: desk.work.make_the_base(),
            unless=is_made,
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
    key="make-base-image",
    title="make the base image",
    command=_COMMAND,
    account=ACCOUNT,
    changes=(
        "about 50 GB on the volume ci-vm, and 20 GB more while it downloads",
        "one network setting of the whole Mac: at each start of a machine, "
        "Softnet writes the lease time of macOS's own address service. The "
        "undo of this step has no right to delete it. mise run "
        "mac-vm:remove-everything and mise run mac-vm:emergency-stop delete it",
    ),
    needs=(f"macOS {_LEAST_TEXT} or a later macOS {_LEAST_MACOS[0]}",),
    minutes="about 30 minutes of clicks in 90 minutes",
    undo_text=f"{_COMMAND} --undo deletes all machines and images, also "
    "the image of an old program that an upgrade put aside",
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
