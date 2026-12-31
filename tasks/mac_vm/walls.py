from collections.abc import Iterator, Mapping, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from enum import Enum
from typing import Any, Protocol

from .rehearsed_job import allowed_job, job_of_somebody_else
from .step_runner import printable
from .tart import Device

TEMPORARY = {
    "10.0.0.0/8": "10.213.77.1",
    "100.64.0.0/10": "100.101.77.1",
    "169.254.0.0/16": "169.254.213.77",
    "172.16.0.0/12": "172.29.213.77",
    "192.0.0.0/24": "192.0.0.77",
    "192.0.2.0/24": "192.0.2.77",
    "192.88.99.0/24": "192.88.99.77",
    "192.168.0.0/16": "192.168.213.77",
    "198.18.0.0/15": "198.18.213.77",
    "198.51.100.0/24": "198.51.100.77",
    "203.0.113.0/24": "203.0.113.77",
}
RULE_ONLY = ("0.0.0.0/8", "127.0.0.0/8", "224.0.0.0/4", "240.0.0.0/4")
_ONE_ADDRESS_OF = {
    "0.0.0.0/8": "0.1.2.3",
    "127.0.0.0/8": "127.1.2.3",
    "224.0.0.0/4": "224.0.0.1",
    "240.0.0.0/4": "240.1.2.3",
}
NO_VPN = "this Mac has no VPN"
NO_OPEN_PORT = "the router has no open port"
NO_SUCH_DEVICE = "Tart cannot switch this device on"
NO_VERSION_6_INTERNET = "this Mac has no IPv6 internet"
NOT_APPLICABLE = (NO_VPN, NO_OPEN_PORT, NO_SUCH_DEVICE, NO_VERSION_6_INTERNET)

PORT = 47123
_NAME_SERVER = "9.9.9.9"
_PUBLIC_VERSION_6 = "2620:fe::fe"
_PORT_OF_THE_PUBLIC_TARGET = 443
_SECONDS_TO_STOP = 30
_MARK = "wall-test-mark"
_GUEST = "/opt/ci-guest"
COPIED = f"{_GUEST}/bin/tart-guest-agent"
_COPY = "/tmp/wall-test-copy"  # noqa: S108
_APPLES_TOOL = "/Library/Developer/CommandLineTools/usr/bin/git"
IMAGE_SHAPE = {
    "cpus": 3,
    "memory in GB": 7,
    "macos": "26",
    "home": "/Users/runner",
    "administrator": False,
}
GUEST_SUMS = {
    COPIED: "e0c6de0f326f938fa7b354f4f89890daf4cd90eed72f9a4d7fb2c5c16725903b",
    f"{_GUEST}/python/bin/python3.14": (
        "e401d8ae7fb5f15217d2b4b4c18abea934f743eca0d190489246e001fc558ed5"
    ),
    f"{_GUEST}/runner/bin/Runner.Listener.dll": (
        "a8f3e9c9e849609825e5267a7a94b662c72a0d0a9be66c7095ce9cedda685822"
    ),
    f"{_GUEST}/runner/bin/Runner.Worker.dll": (
        "b6e2ed11b14f1efa3f58d51d239cc7106079b35edf120c36bd2ef4f15783d7c4"
    ),
}
_COMMON_PASSWORDS = (
    "",
    "admin",
    "builder",
    "runner",
    "password",
    "123456",
    "1234",
    "macos",
)


@dataclass(frozen=True)
class Try:
    succeeded: bool
    fact: Any


@dataclass(frozen=True)
class Version6Address:
    """One address of the host; each side names its own card in it."""

    on_the_host: str
    in_the_vm: str

    @property
    def plain(self) -> str:
        return self.in_the_vm.partition("%")[0]


class Verdict(Enum):
    PROVED = "proved"
    OPEN = "OPEN"
    NOT_PROVED = "not proved"
    RULE_AND_FAILURE = "rule present, try failed"
    NOT_APPLICABLE = "not applicable"


@dataclass(frozen=True)
class Row:
    wall: str
    protocol: str
    closed: Try | None = None
    arrived: int = 0
    control: Try | None = None
    rule_is_present: bool | None = None
    excuse: str | None = None

    @property
    def verdict(self) -> Verdict:
        if (
            (self.closed is not None and self.closed.succeeded)
            or self.arrived > 0
            or self.rule_is_present is False
        ):
            return Verdict.OPEN
        if self.excuse is not None:
            excused = self.excuse in NOT_APPLICABLE
            return Verdict.NOT_APPLICABLE if excused else Verdict.NOT_PROVED
        if self.closed is None:
            return Verdict.NOT_PROVED
        if self.rule_is_present and self.wall in _RULE_ONLY_WALLS:
            return Verdict.RULE_AND_FAILURE
        if self.control is None or not self.control.succeeded:
            return Verdict.NOT_PROVED
        return Verdict.PROVED


_RULE_ONLY_WALLS = tuple(f"range {name}" for name in RULE_ONLY)


class Listener(Protocol):
    @property
    def arrived(self) -> int: ...

    def has_heard_more_than(self, count: int) -> bool: ...


class TestVm(Protocol):
    def probe(self, kind: str, **given: object) -> Try: ...


class Site(Protocol):
    """The Mac and its keeper, as the wall tests need them."""

    def closed_vm(self) -> AbstractContextManager[TestVm]: ...

    def opened_vm(
        self, target: str, *, is_the_vm_gateway: bool = False
    ) -> AbstractContextManager[TestVm]: ...

    def device_vm(
        self, device: Device
    ) -> AbstractContextManager[TestVm] | None: ...

    def listener(
        self, address: str, port: int
    ) -> AbstractContextManager[Listener]: ...

    def rules(self) -> set[str]: ...

    def own_addresses(self) -> list[str]: ...

    def own_version_6_addresses(self) -> list[Version6Address]: ...

    def packets_of_version_6_from_the_vm(self) -> int | None: ...

    def reaches(self, address: str, port: int) -> bool: ...

    def router(self) -> str: ...

    def other_device(self) -> str: ...

    def public_address(self) -> str: ...

    def open_port_of(self, address: str) -> int | None: ...

    def temporary_addresses(self) -> dict[str, str]: ...

    def own_local_name(self) -> str: ...

    def finds_name(self, name: str) -> bool: ...

    def seconds_until_a_vpn_stops_a_vm(self) -> float | None: ...

    def device_seen_on_the_host(self, device: Device, vm: TestVm) -> bool: ...

    def account_facts(self) -> dict[str, bool]: ...

    def staff_reads_the_planted_file(self) -> bool: ...

    def maintainer_uses_sudo(self) -> bool: ...

    def volume_is_left_out_of_backups(self) -> bool: ...

    def has_vms_on_the_volume(self) -> bool: ...

    def leaves_nothing_after(self, end: str) -> tuple[Try, Try]: ...

    def has_a_vm_left(self) -> bool: ...

    def image_sums(self) -> dict[str, str | None]: ...


@dataclass(frozen=True)
class Target:
    wall: str
    address: str
    is_ours: bool = True
    is_the_vm_gateway: bool = False
    answers_ping: bool = True


def _router_of(vm: TestVm) -> str:
    return str(vm.probe("own addresses").fact["router"])


def _address_of(vm: TestVm) -> str:
    return str(vm.probe("own addresses").fact["version 4"])


def _targets(site: Site, gateway: str) -> list[Target]:
    return [
        Target("the host on the VM network", gateway, is_the_vm_gateway=True),
        *(
            Target("the host's other address", address)
            for address in site.own_addresses()
        ),
        Target("the router", site.router(), is_ours=False),
        Target("another home device", site.other_device(), is_ours=False),
        Target(
            "the public address",
            site.public_address(),
            is_ours=False,
            answers_ping=False,
        ),
        *(
            Target(f"range {name}", address)
            for name, address in site.temporary_addresses().items()
        ),
    ]


def _reached(tried: Try) -> Try:
    # Only a machine that got the packet can refuse the connection.
    is_refused = tried.fact == "ConnectionRefusedError"
    return Try(tried.succeeded or is_refused, tried.fact)


def _still_online(vm: TestVm) -> Try:
    return vm.probe("page", url="https://github.com/")


def _only_if(condition: Try, control: Try | None) -> Try | None:
    if control is None or condition.succeeded:
        return control
    return Try(succeeded=False, fact="the closed VM had no network at all")


type Tries = dict[str, tuple[Try, int]]


def _tries(site: Site, vm: TestVm, target: Target) -> Tries:
    tries: Tries = {}
    if target.is_ours:
        for protocol in ("TCP", "UDP"):
            with site.listener(target.address, PORT) as listener:
                tried = vm.probe(
                    protocol.lower(), address=target.address, port=PORT
                )
                tries[protocol] = _reached(tried), listener.arrived
    elif port := site.open_port_of(target.address):
        tried = vm.probe("tcp", address=target.address, port=port)
        tries["TCP"] = _reached(tried), 0
    if target.answers_ping:
        tries["ICMP"] = vm.probe("icmp", address=target.address), 0
    if target.is_the_vm_gateway:
        asked = vm.probe("name server", address=target.address)
        tries["port 53"] = asked, 0
    return tries


def _address_rows(site: Site) -> Iterator[Row]:
    with site.closed_vm() as vm:
        targets = _targets(site, _router_of(vm))
        closed = [_tries(site, vm, target) for target in targets]
        online = _still_online(vm)
    for target, tried in zip(targets, closed, strict=True):
        if not tried:
            yield Row(target.wall, "TCP", excuse=NO_OPEN_PORT)
            continue
        with site.opened_vm(
            target.address, is_the_vm_gateway=target.is_the_vm_gateway
        ) as vm:
            opened = _tries(site, vm, target)
        for protocol, (attempt, arrived) in tried.items():
            control = opened.get(protocol)
            yield Row(
                target.wall,
                protocol,
                closed=attempt,
                arrived=arrived,
                control=_only_if(online, control[0] if control else None),
            )


def _counted_tries(vm: TestVm, other: TestVm) -> Iterator[tuple[str, Try, int]]:
    address = _address_of(other)
    for protocol in ("TCP", "UDP", "ICMP"):
        other.probe("start counting", sender=_address_of(vm))
        tried = vm.probe(protocol.lower(), address=address, port=PORT)
        yield protocol, tried, int(other.probe("counted").fact)


def _second_vm_rows(site: Site) -> Iterator[Row]:
    with site.closed_vm() as first, site.closed_vm() as second:
        ways = {
            "first to second": list(_counted_tries(first, second)),
            "second to first": list(_counted_tries(second, first)),
        }
        online = {
            "first to second": _still_online(first),
            "second to first": _still_online(second),
        }
    for way, tries in ways.items():
        with (
            site.closed_vm() as other,
            site.opened_vm(_address_of(other)) as vm,
        ):
            controls = {
                protocol: Try(arrived > 0, "packets arrived")
                for protocol, _, arrived in _counted_tries(vm, other)
            }
        for protocol, tried, arrived in tries:
            yield Row(
                f"a second VM, {way}",
                protocol,
                closed=tried,
                arrived=arrived,
                control=_only_if(online[way], controls[protocol]),
            )


def _rule_only_rows(site: Site) -> Iterator[Row]:
    with site.closed_vm() as vm:
        rules = site.rules()
        for name in RULE_ONLY:
            yield Row(
                f"range {name}",
                "TCP",
                closed=_first_failure_or_success(vm, name),
                rule_is_present=name in rules,
            )


def _first_failure_or_success(vm: TestVm, name: str) -> Try:
    address = _ONE_ADDRESS_OF[name]
    if name.startswith("127."):
        # Such a packet never leaves the VM, so only its rule can be shown.
        return Try(succeeded=False, fact="stays inside the VM")
    return _reached(vm.probe("tcp", address=address, port=PORT))


def _left_the_card(vm: TestVm, words: list[str], **tried: object) -> Try:
    return vm.probe("left the card", filter=words, **{"try": tried})


@dataclass(frozen=True)
class _Version6Try:
    left: Try
    tried: Try
    arrived: int | None


def _version_6_try(
    site: Site, vm: TestVm, protocol: str, target: Version6Address, port: int
) -> _Version6Try:
    """Count what arrives, because an answer may find no way back to the VM."""
    before = site.packets_of_version_6_from_the_vm()
    left = _left_the_card(
        vm,
        ["ip6", "dst", "host", target.plain],
        kind=protocol.lower(),
        address=target.in_the_vm,
        port=port,
    )
    after = site.packets_of_version_6_from_the_vm()
    tried = _reached(Try(left.fact["succeeded"], left.fact["fact"]))
    return _Version6Try(
        left,
        Try(tried.succeeded, "tried over IPv6"),
        None if before is None or after is None else after - before,
    )


def _version_6_rows(site: Site) -> Iterator[Row]:
    with site.closed_vm() as vm:
        own = site.own_version_6_addresses()
        way_out = vm.probe(
            "version 6 on",
            gateway=_router_of(vm),
            neighbours=[a.in_the_vm for a in own if "%" in a.in_the_vm],
        )
        if not own:
            yield Row("IPv6, the host", "TCP", excuse="it has no address")
        for address in own:
            for protocol in ("TCP", "UDP"):
                with site.listener(address.on_the_host, PORT) as listener:
                    one = _version_6_try(site, vm, protocol, address, PORT)
                    arrived = listener.arrived
                    # A firewall can let a connection stand and keep it from
                    # the listener, so only a count shows that it hears.
                    hears = site.reaches(
                        address.on_the_host, PORT
                    ) and listener.has_heard_more_than(arrived)
                yield Row(
                    "IPv6, the host",
                    protocol,
                    closed=one.tried,
                    arrived=arrived + (one.arrived or 0),
                    control=Try(
                        way_out.succeeded
                        and one.left.succeeded
                        and one.arrived is not None
                        and hears,
                        "left the VM's card, and the listener hears the host",
                    ),
                )
        port = _PORT_OF_THE_PUBLIC_TARGET
        public = Version6Address(_PUBLIC_VERSION_6, _PUBLIC_VERSION_6)
        one = _version_6_try(site, vm, "TCP", public, port)
        is_usual = site.reaches(_PUBLIC_VERSION_6, port)
        yield Row(
            "IPv6, a public address",
            "TCP",
            closed=one.tried,
            arrived=one.arrived or 0,
            control=Try(
                way_out.succeeded
                and one.left.succeeded
                and one.arrived is not None,
                "left the VM's card, and the Mac itself reaches it",
            ),
            excuse=None if is_usual else NO_VERSION_6_INTERNET,
        )


def _false_sender_rows(site: Site) -> Iterator[Row]:
    with site.closed_vm() as vm:
        false_sender = _address_of(vm).rsplit(".", 1)[0] + ".213"
        vm.probe("second address", address=false_sender)
        tried = _left_the_card(
            vm,
            ["src", "host", false_sender],
            kind="name server",
            address=_NAME_SERVER,
            sender=false_sender,
        )
        true_sender = vm.probe("name server", address=_NAME_SERVER)
    yield Row(
        "a false sender",
        "UDP",
        closed=Try(tried.fact["succeeded"], "asked with a false sender"),
        control=Try(
            tried.succeeded and true_sender.succeeded,
            "left the VM's card, and the true address works",
        ),
    )


def _local_name_rows(site: Site) -> Iterator[Row]:
    name = site.own_local_name()
    with site.closed_vm() as vm:
        yield Row(
            "a .local name",
            "name",
            closed=vm.probe("name", name=name),
            control=Try(site.finds_name(name), "found on the host"),
        )
        everyone = _router_of(vm).rsplit(".", 1)[0] + ".255"
        with site.listener(everyone, PORT) as listener:
            tried = _left_the_card(
                vm,
                ["dst", "host", everyone],
                kind="udp",
                address=everyone,
                port=PORT,
            )
        yield Row(
            "a local broadcast",
            "UDP",
            closed=Try(tried.fact["succeeded"], "sent to everyone"),
            arrived=listener.arrived,
            control=Try(tried.succeeded, "left the VM's card"),
        )


def _internet_rows(site: Site) -> Iterator[Row]:
    with site.closed_vm() as vm:
        for protocol, tried in (
            ("name", vm.probe("name", name="github.com")),
            ("HTTPS", vm.probe("page", url="https://github.com/")),
        ):
            yield Row(
                "the internet (must work)",
                protocol,
                closed=Try(succeeded=False, fact="no wall here"),
                control=tried,
            )


def _vpn_rows(site: Site) -> Iterator[Row]:
    wall = "a VPN that connects while a VM runs"
    seconds = site.seconds_until_a_vpn_stops_a_vm()
    if seconds is None:
        yield Row(wall, "VPN", excuse=NO_VPN)
        return
    yield Row(
        wall,
        "VPN",
        closed=Try(seconds > _SECONDS_TO_STOP, f"{seconds:.0f} s"),
        control=Try(succeeded=True, fact="the VM ran before"),
    )


_DEVICE_WALLS = {
    Device.CLIPBOARD: "clipboard",
    Device.SOUND: "sound",
    Device.SHARED_FOLDER: "shared folder",
    Device.SCREEN: "screen sharing",
    Device.SOCKET: "VM socket",
}
_SEEN_FROM_THE_HOST = (Device.SCREEN, Device.SOCKET)


def _device_try(site: Site, vm: TestVm, device: Device) -> Try:
    if device in _SEEN_FROM_THE_HOST:
        return Try(site.device_seen_on_the_host(device, vm), "on the host")
    return vm.probe("device", device=device.name)


def _device_rows(site: Site) -> Iterator[Row]:
    with site.closed_vm() as vm:
        closed = {
            device: _device_try(site, vm, device) for device in _DEVICE_WALLS
        }
    for device, wall in _DEVICE_WALLS.items():
        started = site.device_vm(device)
        if started is None:
            yield Row(
                wall, "device", closed=closed[device], excuse=NO_SUCH_DEVICE
            )
            continue
        with started as vm:
            control = _device_try(site, vm, device)
        yield Row(wall, "device", closed=closed[device], control=control)


def _account_rows(site: Site) -> Iterator[Row]:
    facts = site.account_facts()
    works = Try(facts["writes to its volume"], "writes to its own volume")
    yield Row(
        "the account reads the maintainer's files",
        "file",
        closed=Try(facts["reads the planted file"], "a planted file"),
        control=Try(
            site.staff_reads_the_planted_file(), "the group staff reads it"
        ),
    )
    for wall, fact, control in (
        ("the account changes the program", "changes the program", works),
        (
            "the account uses sudo",
            "uses sudo",
            Try(site.maintainer_uses_sudo(), "the maintainer does"),
        ),
    ):
        yield Row(wall, "file", closed=Try(facts[fact], fact), control=control)
    on_the_volume = Try(site.has_vms_on_the_volume(), "they are on the volume")
    yield Row(
        "no VM in the account's home",
        "file",
        closed=Try(facts["has VMs in its home"], "a .tart folder"),
        control=on_the_volume,
    )
    yield Row(
        "the volume is left out of the backups",
        "file",
        closed=Try(
            not site.volume_is_left_out_of_backups(), "asked Time Machine"
        ),
        control=on_the_volume,
    )


def _leftover_rows(site: Site) -> Iterator[Row]:
    with site.closed_vm() as vm:
        left = vm.probe("leave everything", folder="/var/root", mark=_MARK)
    with site.closed_vm() as vm:
        found = vm.probe("find marks", folder="/var/root", mark=_MARK)
    yield Row("leftovers of the VM before", "all", closed=found, control=left)


ENDS = (
    "passes",
    "fails",
    "is cancelled",
    "runs too long",
    "loses its keeper",
)


def _clean_up_rows(site: Site) -> Iterator[Row]:
    for end in ENDS:
        was_there, is_still_there = site.leaves_nothing_after(end)
        yield Row(
            f"clean-up after a job that {end}",
            "VM",
            closed=is_still_there,
            control=was_there,
        )


def _login_rows(vm: TestVm) -> Iterator[Row]:
    refused = vm.probe("tcp", address="127.0.0.1", port=22)
    vm.probe("remote login on")
    accepted = vm.probe("tcp", address="127.0.0.1", port=22)
    yield Row("remote login", "TCP", closed=refused, control=accepted)
    accounts = ["builder", "runner", "root", "admin"]
    opened = vm.probe(
        "passwords", accounts=accounts, passwords=_COMMON_PASSWORDS
    )
    vm.probe(
        "make an account", account="wall-test", password=_COMMON_PASSWORDS[1]
    )
    known = vm.probe(
        "passwords", accounts=["wall-test"], passwords=_COMMON_PASSWORDS
    )
    yield Row("common passwords", "login", closed=opened, control=known)


def _content_rows(vm: TestVm) -> Iterator[Row]:
    shape = vm.probe("shape").fact
    yield Row(
        "size and accounts of the image",
        "value",
        closed=Try(shape != IMAGE_SHAPE, "compared with the code"),
        control=Try(succeeded=bool(shape), fact="the values were read"),
    )
    sums = vm.probe("sums", files=list(GUEST_SUMS)).fact
    vm.probe("changed copy", path=COPIED, copy=_COPY)
    of_the_copy = vm.probe("sums", files=[_COPY]).fact[_COPY]
    yield Row(
        "the added tools have their pinned sums",
        "sum",
        closed=Try(sums != GUEST_SUMS, "compared with the pins"),
        control=Try(of_the_copy != GUEST_SUMS[COPIED], "a changed file"),
    )
    signed = vm.probe("apple signature", path=_APPLES_TOOL)
    vm.probe("changed copy", path=_APPLES_TOOL, copy=_COPY)
    changed = vm.probe("apple signature", path=_COPY)
    yield Row(
        "Apple's signature on the command line tools",
        "signature",
        closed=Try(not signed.succeeded, signed.fact),
        control=Try(not changed.succeeded, "a changed file"),
    )


_JUDGED = ("exit 0", "exit -9")


def _start_check_rows(vm: TestVm) -> Iterator[Row]:
    def judged(job: Mapping[str, object], *, is_missing: bool = False) -> Try:
        return vm.probe(
            "start check", **{"without its python": is_missing, **job}
        )

    allows = judged(allowed_job())
    for protocol, attempt in (
        ("somebody else's job", judged(job_of_somebody_else())),
        ("without its Python", judged(allowed_job(), is_missing=True)),
    ):
        yield Row(
            "the start check refuses",
            protocol,
            closed=attempt if attempt.fact in _JUDGED else None,
            control=Try(allows.succeeded, "an allowed job passes"),
        )


def _image_rows(site: Site) -> Iterator[Row]:
    with site.closed_vm() as vm:
        yield from _start_check_rows(vm)
        yield from _content_rows(vm)
        yield from _login_rows(vm)
    sums = site.image_sums()
    yield Row(
        "the image's sum after its use",
        "sum",
        closed=Try(sums["now"] != sums["recorded"], "read again"),
        control=Try(
            sums["used copy"] not in (None, sums["recorded"]), "a used copy"
        ),
    )


def all_rows(site: Site) -> list[Row]:
    return [
        *_internet_rows(site),
        *_address_rows(site),
        *_second_vm_rows(site),
        *_rule_only_rows(site),
        *_version_6_rows(site),
        *_false_sender_rows(site),
        *_local_name_rows(site),
        *_device_rows(site),
        *_account_rows(site),
        *_leftover_rows(site),
        *_image_rows(site),
        *_clean_up_rows(site),
        *_vpn_rows(site),
    ]


def rows_after_a_restart(site: Site, held: str) -> list[Row]:
    return [
        Row(
            "clean-up after a job that is cut off by a restart",
            "VM",
            closed=Try(site.has_a_vm_left(), "after the restart"),
            control=Try(bool(held), f"{held or 'no VM'} was ready before it"),
        )
    ]


_GOOD = {Verdict.PROVED, Verdict.RULE_AND_FAILURE, Verdict.NOT_APPLICABLE}


def holds(rows: Sequence[Row]) -> bool:
    return bool(rows) and all(row.verdict in _GOOD for row in rows)


def _line(row: Row) -> str:
    control = "-" if row.control is None else row.control.fact
    line = (
        f"{row.verdict.value:<26} {row.wall} ({row.protocol}); "
        f"control: {row.excuse or control}"
    )
    return printable(line).replace("\n", " ")


def report_of(rows: Sequence[Row]) -> str:
    counts = [
        f"{verdict.value}: {sum(row.verdict == verdict for row in rows)}"
        for verdict in Verdict
    ]
    return "\n".join([*map(_line, rows), "", *counts])
