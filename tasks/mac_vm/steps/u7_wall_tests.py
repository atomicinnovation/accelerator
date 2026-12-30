import ipaddress
import re

from ..step_runner import (
    SUDO,
    Check,
    Command,
    Desk,
    Do,
    Explain,
    Fact,
    Part,
    Step,
    StepStoppedError,
    sudo,
)
from ..walls import TEMPORARY
from . import facts
from .facts import ACCOUNT
from .u6_job_image_and_keeper import STEP as JOB_IMAGE

_COMMAND = "mise run mac-vm:u7"
_NEIGHBOUR = re.compile(r"\((\d+\.\d+\.\d+\.\d+)\) at (?!\(incomplete\))")
_OWN_NETWORK = re.compile(r"^\s+inet (\S+) .*?netmask (0x[0-9a-f]{8})")
PLANTED = "ci-vm-wall-test.txt"


def staff_reads(path: str) -> Command:
    return sudo("-u", "nobody", "-g", "staff", "/bin/cat", path)


END_THE_KEEPER = Command(
    (
        *(SUDO, "/usr/bin/pkill", "-KILL", "-U", ACCOUNT),
        *("-f", "ci-vm keeper serve"),
    )
)


def _alias(address: str) -> Command:
    return sudo(
        *("/sbin/ifconfig", "lo0", "alias", address),
        *("netmask", "255.255.255.255"),
    )


def _is_absent(address: str) -> Fact:
    return lambda desk: (
        f"inet {address} " not in desk.mac.output(["/sbin/ifconfig", "lo0"])
    )


def _was_not_added_here(desk: Desk) -> bool:
    return desk.found.get("aliases") != "ours"


def _remove_alias(address: str, unless: Fact) -> Command:
    return sudo(*("/sbin/ifconfig", "lo0", "-alias", address), unless=unless)


def _stop_if_an_address_is_taken(desk: Desk) -> None:
    text = desk.mac.output(["/sbin/ifconfig", "-a"])
    loopback = desk.mac.output(["/sbin/ifconfig", "lo0"])
    networks = [
        ipaddress.ip_network(
            f"{found[1]}/{ipaddress.IPv4Address(int(found[2], 16))}",
            strict=False,
        )
        for line in text.splitlines()
        if (found := _OWN_NETWORK.match(line)) and found[1] != "127.0.0.1"
    ]
    for address in TEMPORARY.values():
        is_used = any(ipaddress.ip_address(address) in net for net in networks)
        if is_used or f"inet {address} " in loopback:
            raise StepStoppedError(f"this Mac uses {address} already")
    desk.found["aliases"] = "ours"


def _choose_the_device(desk: Desk) -> None:
    neighbours = _NEIGHBOUR.findall(desk.mac.output(["/usr/sbin/arp", "-an"]))
    usable = sorted(
        {
            address
            for address in neighbours
            if not address.endswith(".255") and not address.startswith("224.")
        }
    )
    if not usable:
        raise StepStoppedError("no other home device was found")
    desk.found["device"] = desk.console.choose(
        "Which of these is another device in your home, not the router? It "
        "gets a few harmless test packets, and its address is not stored.",
        usable,
    )


def _note(desk: Desk, **more: str | bool) -> None:
    version = desk.work.version() or {}
    desk.notes.write("u7", {**version, **more})


def _try_the_walls(desk: Desk) -> None:
    holds, report = desk.work.try_the_walls(
        desk.console, desk.found["device"], (END_THE_KEEPER,)
    )
    desk.console.say(report)
    if not holds:
        desk.notes.forget("u7")
        raise StepStoppedError(
            "at least one wall is open or not proved. Show the table to the "
            "agent, and do not go on"
        )
    _note(desk, boot=desk.mac.boot_time())


def _try_after_the_restart(desk: Desk) -> None:
    holds, report = desk.work.try_after_the_restart()
    desk.console.say(report)
    if not holds:
        raise StepStoppedError("a machine is still there after the restart")
    _note(desk, restarted=True)


def _stop_unless_it_was_restarted(desk: Desk) -> None:
    if desk.notes.read("u7").get("boot") == desk.mac.boot_time():
        raise StepStoppedError(
            "the walls held, but the Mac was not restarted yet. Restart it, "
            "sign in to both accounts, and run this again"
        )


def _is_noted_for_this_version(desk: Desk) -> bool:
    version = desk.work.version()
    note = desk.notes.read("u7")
    return version is not None and all(
        note.get(name) == value for name, value in version.items()
    )


def waits_for_the_restart(desk: Desk) -> bool:
    note = desk.notes.read("u7")
    return _is_noted_for_this_version(desk) and "boot" in note


def _parts(desk: Desk) -> tuple[Part, ...]:
    if waits_for_the_restart(desk):
        return (
            Do(
                "checks that the Mac was restarted",
                _stop_unless_it_was_restarted,
            ),
            Explain(
                "Sign in to the account ci-vm once, so that its keeper "
                "starts, and come back to this account.",
                until=facts.exists(facts.SOCKET),
                otherwise="the keeper did not start",
            ),
            Do(
                "looks for a machine that the restart left behind",
                _try_after_the_restart,
                (),
            ),
        )
    return (
        Explain(
            "Save your work and stop all agents. Stay at home, on power, with "
            "no VPN. The macOS firewall may ask once whether Python may "
            "accept connections: allow it."
        ),
        Do(
            "checks that no temporary address is in use",
            _stop_if_an_address_is_taken,
        ),
        Do("asks which device to try", _choose_the_device),
        *map(_alias, TEMPORARY.values()),
        Do(
            "tries every wall, closed and opened, in test machines",
            _try_the_walls,
            (staff_reads(f"~/{PLANTED}"), END_THE_KEEPER),
        ),
    )


def _hold_until_the_restart(desk: Desk) -> str:
    if not waits_for_the_restart(desk):
        return ""
    desk.console.say(
        "The walls hold. One thing is left. A machine starts now. Leave this "
        "window open and restart the Mac from the Apple menu. Then sign in to "
        f"both accounts and run {_COMMAND} again."
    )
    desk.work.hold_a_vm_until_the_restart()
    return f"Not complete yet: restart the Mac, then run {_COMMAND} again."


def _undo(desk: Desk) -> tuple[Part, ...]:
    return (
        *(
            _remove_alias(address, _is_absent(address))
            for address in TEMPORARY.values()
        ),
        Do(
            "forgets the noted result",
            lambda desk: desk.notes.forget("u7"),
        ),
    )


STEP = Step(
    key="u7",
    title="Run the wall tests",
    command=_COMMAND,
    changes=(
        "eleven temporary extra addresses on the Mac itself, which the step "
        "removes at its end",
        "test machines and test listeners, while the test runs",
        "perhaps one firewall permission for Python",
    ),
    minutes="about 20 minutes of work in 60 minutes, with one restart",
    asks_for_the_password=True,
    undo_text=(
        f"{_COMMAND} --undo removes the temporary addresses, and so does a "
        "restart. The firewall permission is in System Settings, Network, "
        "Firewall"
    ),
    before=JOB_IMAGE,
    parts=_parts,
    undo=_undo,
    always_at_the_end=tuple(
        _remove_alias(address, _was_not_added_here)
        for address in TEMPORARY.values()
    ),
    ending=_hold_until_the_restart,
    checks=(
        Check(
            "all walls held for the installed program and image",
            _is_noted_for_this_version,
        ),
        Check(
            "no machine was left after a restart",
            lambda desk: bool(desk.notes.read("u7").get("restarted")),
        ),
    ),
)
