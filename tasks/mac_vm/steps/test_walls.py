import ipaddress
import re
from datetime import UTC, datetime

from ..step_runner import (
    SUDO,
    Check,
    ClosedFromOutside,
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

_COMMAND = "mise run mac-vm:test-walls"
_NEIGHBOUR = re.compile(
    r"\((\d+\.\d+\.\d+\.\d+)\) at (?!\(incomplete\))(?!.* permanent )"
)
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


def _session(desk: Desk) -> str:
    session = desk.mac.boot_session()
    if not session:
        raise StepStoppedError("this Mac does not say since when it runs")
    return session


def _was_not_added_here(desk: Desk) -> bool:
    noted = desk.notes.read("addresses").get("session")
    return noted is None or noted != desk.mac.boot_session()


def _is_not_there_from_here(address: str) -> Fact:
    return lambda desk: _was_not_added_here(desk) or _is_absent(address)(desk)


def _remove_alias(address: str, unless: Fact) -> Command:
    return sudo(*("/sbin/ifconfig", "lo0", "-alias", address), unless=unless)


def _stop_if_an_address_is_taken(desk: Desk) -> None:
    text = desk.mac.output(["/sbin/ifconfig", "-a"])
    loopback = desk.mac.output(["/sbin/ifconfig", "lo0"])
    own = [
        ipaddress.ip_interface(
            f"{found[1]}/{ipaddress.IPv4Address(int(found[2], 16))}"
        )
        for line in text.splitlines()
        if (found := _OWN_NETWORK.match(line)) and found[1] != "127.0.0.1"
    ]
    # A card without an address server gives itself such a link-local address.
    networks = [each.network for each in own if not each.ip.is_link_local]
    for address in TEMPORARY.values():
        is_used = any(ipaddress.ip_address(address) in net for net in networks)
        if is_used or f"inet {address} " in text + loopback:
            raise StepStoppedError(f"this Mac uses {address} already")
    desk.notes.write("addresses", {"session": _session(desk)})


def _choose_the_device(desk: Desk) -> None:
    neighbours = _NEIGHBOUR.findall(desk.mac.output(["/usr/sbin/arp", "-an"]))
    usable = sorted(
        {
            address
            for address in neighbours
            if not address.endswith(".255")
            and not ipaddress.ip_address(address).is_multicast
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
    judged = desk.notes.read("test-walls").get("judged", "")
    desk.notes.write("test-walls", {**version, "judged": judged, **more})


def _try_the_walls(desk: Desk) -> None:
    holds, report = desk.work.try_the_walls(
        desk.console, desk.found["device"], (END_THE_KEEPER,)
    )
    desk.console.say(report)
    if not holds:
        desk.notes.forget("test-walls")
        raise StepStoppedError(
            "at least one wall is open or not proved. Show the table to the "
            "agent, and do not go on"
        )
    _note(desk, held="", judged=datetime.now(UTC).isoformat())


def _try_after_the_restart(desk: Desk) -> None:
    held = desk.notes.read("test-walls")["held"]
    holds, report = desk.work.try_after_the_restart(held)
    desk.console.say(report)
    if not holds:
        raise StepStoppedError("a machine is still there after the restart")
    _note(desk, restarted=True)


def _is_noted_for_this_version(desk: Desk) -> bool:
    version = desk.work.version()
    note = desk.notes.read("test-walls")
    return version is not None and all(
        note.get(name) == value for name, value in version.items()
    )


def waits_for_the_restart(desk: Desk) -> bool:
    return _is_noted_for_this_version(desk) and "held" in desk.notes.read(
        "test-walls"
    )


def _was_restarted_with_a_vm(desk: Desk) -> bool:
    note = desk.notes.read("test-walls")
    return bool(note.get("held")) and note["session"] != _session(desk)


def _parts(desk: Desk) -> tuple[Part, ...]:
    if waits_for_the_restart(desk) and _was_restarted_with_a_vm(desk):
        return (
            Explain(
                "Sign in to the account ci-vm once, so that its keeper "
                "starts, and come back to this account.",
                until=facts.keeper_answers,
                otherwise="the keeper did not start",
            ),
            Do(
                "looks for a machine that the restart left behind",
                _try_after_the_restart,
                (),
            ),
        )
    if waits_for_the_restart(desk):
        return ()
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
            (
                staff_reads(f"~/{PLANTED}"),
                sudo("-n", "/usr/bin/true"),
                END_THE_KEEPER,
            ),
        ),
    )


def _ask_for_the_restart(desk: Desk, vm: str, session: str) -> None:
    _note(desk, held=vm, session=session)
    desk.console.say(
        "It is ready. Leave this window open and restart the Mac now, from the "
        "Apple menu. Then sign in to both accounts and run "
        f"{_COMMAND} again."
    )


def _hold_until_the_restart(desk: Desk) -> str:
    if not waits_for_the_restart(desk):
        return ""
    desk.console.say(
        "The walls hold. One thing is left: a restart while a machine runs. "
        "That machine starts now. Do not restart yet. This window says when it "
        "is ready."
    )
    session = _session(desk)
    try:
        desk.work.hold_a_vm_until_the_restart(
            lambda vm: _ask_for_the_restart(desk, vm, session)
        )
    except ClosedFromOutside:
        raise
    except KeyboardInterrupt:
        _note(desk, held="")
        raise StepStoppedError("you stopped it before the restart") from None
    _note(desk, held="")
    raise StepStoppedError("the machine ended before the Mac was restarted")


def _addresses_are_gone(desk: Desk) -> bool:
    return all(
        _is_not_there_from_here(address)(desk) for address in TEMPORARY.values()
    )


def remove_the_addresses() -> tuple[Command, ...]:
    return tuple(
        _remove_alias(address, _is_not_there_from_here(address))
        for address in TEMPORARY.values()
    )


def _forget(desk: Desk) -> None:
    desk.notes.forget("test-walls")
    desk.notes.forget("addresses")


def _undo(desk: Desk) -> tuple[Part, ...]:
    return (*remove_the_addresses(), Do("forgets the noted result", _forget))


STEP = Step(
    key="test-walls",
    title="test the walls",
    command=_COMMAND,
    changes=(
        "eleven temporary extra addresses on the Mac itself, which the step "
        "removes at its end",
        "test machines and test listeners, while the test runs",
        "perhaps one lasting firewall permission for Python, which you take "
        "back by hand after the step",
    ),
    minutes="about 20 minutes of work in 60 minutes, with one restart",
    asks_for_the_password=True,
    undo_text=(
        f"{_COMMAND} --undo removes the temporary addresses, and so does a "
        "restart. The firewall permission is in System Settings, Network, "
        "Firewall"
    ),
    parts=_parts,
    undo=_undo,
    undone=(
        Check("the temporary addresses are gone", _addresses_are_gone),
        Check(
            "the result is forgotten", lambda d: not d.notes.read("test-walls")
        ),
    ),
    always_at_the_end=remove_the_addresses(),
    ending=_hold_until_the_restart,
    checks=(
        Check(
            "all walls held for the installed program and image",
            _is_noted_for_this_version,
        ),
        Check(
            "no machine was left after a restart",
            lambda desk: bool(desk.notes.read("test-walls").get("restarted")),
        ),
    ),
)


def walls_that_hold(desk: Desk) -> dict[str, str] | None:
    """Name the program, the image and the run of the tests that passed."""
    version = desk.work.version()
    if version is None or not STEP.is_complete(desk):
        return None
    return {**version, "judged": desk.notes.read("test-walls")["judged"]}
