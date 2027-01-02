"""The wall tests' view of the real Mac, in the maintainer's account."""

import json
import re
import secrets
import socket
import subprocess
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from pathlib import Path
from types import TracebackType
from typing import Any, Self

from .channel import Answer, Channel, ChannelError, Reason, Word, peer_of
from .host_state import Host, NetworkState
from .keeper import FINISH
from .layout import Layout
from .network_rules import blocks_in
from .tart import JOB, TEST, Device
from .walls import TEMPORARY, TestVm, Try, Version6Address

_READY_SECONDS = 600
_PROBE_SECONDS = 330
_REPORT_SECONDS = 900
_EMPTY_SECONDS = 120
_LONGEST_PROBE_ANSWER = 64 * 1024
_PORTS_THAT_MAY_BE_OPEN = (443, 80, 22, 53, 8080, 7547)
_VM_INTERFACES = re.compile(r"(bridge1\d\d|vmenet\d+|lo\d+)")
_NONSENSE = b"no configuration of a runner"
_SHORT_LIMIT_SECONDS = 5


class SiteError(Exception):
    pass


class KeeperClient:
    def __init__(self, address: Path, account: int) -> None:
        self._address = address
        self._account = account

    def connect(self, request: dict[str, Any]) -> Channel:
        connection = socket.socket(socket.AF_UNIX)
        try:
            connection.connect(str(self._address))
        except OSError:
            connection.close()
            raise SiteError("the keeper does not answer") from None
        if peer_of(connection) != self._account:
            connection.close()
            raise SiteError("the keeper runs in another account")
        channel = Channel(connection)
        channel.send_line(json.dumps(request).encode())
        return channel

    def answers(self) -> bool:
        with socket.socket(socket.AF_UNIX) as connection:
            connection.settimeout(5)
            try:
                connection.connect(str(self._address))
            except OSError:
                return False
        return True

    def report(
        self, seconds: float = _REPORT_SECONDS, **given: object
    ) -> dict[str, Any]:
        channel = self.connect({"ask": "report", **given})
        with channel.connection:
            line = channel.read_line(seconds, _LONGEST_PROBE_ANSWER)
        return dict(json.loads(line))


class LiveVm:
    def __init__(self, name: str, channel: Channel) -> None:
        self.name = name
        self.channel = channel

    def probe(self, kind: str, **given: object) -> Try:
        try:
            self.channel.send_line(
                json.dumps({"probe": {"kind": kind, **given}}).encode()
            )
            line = self.channel.read_line(_PROBE_SECONDS, _LONGEST_PROBE_ANSWER)
            answer = json.loads(line)
            succeeded, fact = answer["succeeded"], answer["fact"]
        except ChannelError, ValueError, TypeError, KeyError:
            raise SiteError(f"the probe {kind!r} gave no answer") from None
        if not isinstance(succeeded, bool):
            raise SiteError(f"the probe {kind!r} gave no answer")
        return Try(succeeded, fact)


def address_to_bind(host: str, port: int) -> tuple[Any, ...]:
    # Only a looked-up address keeps the card that `fe80::1%en0` names.
    [first, *_] = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    return first[4]


_VM_NETWORK = "bridge1"


class LiveListener:
    """Answers on one address, over TCP and UDP, and counts what arrives."""

    def __init__(self, address: str, port: int) -> None:
        family = socket.AF_INET6 if ":" in address else socket.AF_INET
        self._is_for_everyone = address.endswith(".255")
        host = "0.0.0.0" if self._is_for_everyone else address  # noqa: S104
        bound = address_to_bind(host, port)
        self._tcp = socket.create_server(bound, family=family)
        self.port = int(self._tcp.getsockname()[1])
        self._udp = socket.socket(family, socket.SOCK_DGRAM)
        self._udp.bind((bound[0], self.port, *bound[2:]))
        self._stop = threading.Event()
        self._threads = [
            threading.Thread(target=self._accept, daemon=True),
            threading.Thread(target=self._echo, daemon=True),
        ]
        self.arrived = 0

    def __enter__(self) -> Self:
        for thread in self._threads:
            thread.start()
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        trace: TracebackType | None,
    ) -> None:
        self._stop.set()
        for thread in self._threads:
            thread.join()
        self._tcp.close()
        self._udp.close()

    def has_heard_more_than(self, count: int) -> bool:
        deadline = time.monotonic() + 2
        while self.arrived <= count and time.monotonic() < deadline:
            time.sleep(0.05)
        return self.arrived > count

    def _accept(self) -> None:
        self._tcp.settimeout(0.1)
        while not self._stop.is_set():
            try:
                connection, _ = self._tcp.accept()
            except TimeoutError:
                continue
            self.arrived += 1
            connection.close()

    def _echo(self) -> None:
        self._udp.settimeout(0.1)
        while not self._stop.is_set():
            try:
                content, sender = self._udp.recvfrom(100)
            except TimeoutError:
                continue
            self.arrived += 1
            self._udp.sendto(content, sender)


def _output(*words: str) -> str:
    return subprocess.run(
        words, capture_output=True, text=True, check=False, timeout=60
    ).stdout


def running_rules_in(processes: str) -> list[set[str]]:
    return [
        set(blocks_in(line.split()))
        for line in processes.splitlines()
        if line.startswith(f"{Layout().tart} run ")
    ]


def own_addresses_in(state: NetworkState) -> list[str]:
    return [
        str(address.network.ip)
        for address in state.addresses
        if not _VM_INTERFACES.fullmatch(address.interface)
    ]


def version_6_addresses_in(interfaces: str) -> list[Version6Address]:
    if not interfaces:
        raise SiteError("the Mac's IPv6 addresses cannot be read")
    found: list[Version6Address] = []
    interface = ""
    for line in interfaces.splitlines():
        if not line.startswith("\t"):
            interface = line.partition(":")[0]
        elif line.startswith("\tinet6 "):
            address, _, _ = line.split()[1].partition("%")
            is_local = address.startswith("fe80")
            if is_local and interface.startswith(_VM_NETWORK):
                found.append(
                    Version6Address(f"{address}%{interface}", f"{address}%en0")
                )
            elif not is_local and interface != "lo0":
                found.append(Version6Address(address, address))
    return found


_INPUT = re.compile(r"^\t(\d+) total input datagrams?$", re.MULTILINE)
_TO_MANY = re.compile(r"^\t(\d+) multicast datagrams? received$", re.MULTILINE)


def single_packets_of_version_6_in(counts: str) -> int | None:
    """Leave multicast out, because the Mac hears its own as well."""
    _, _, of_version_6 = counts.partition("\nip6 on ")
    received, to_many = (
        counted.search(of_version_6) for counted in (_INPUT, _TO_MANY)
    )
    if received is None or to_many is None:
        return None
    return int(received[1]) - int(to_many[1])


def _connects(address: str, port: int) -> bool:
    try:
        with socket.create_connection((address, port), timeout=3):
            return True
    except OSError:
        return False


class LiveSite:
    def __init__(
        self,
        keeper: KeeperClient,
        mac: Host,
        *,
        other_device: str,
        planted: str,
        staff_reads: Callable[[], bool],
        may_use_sudo: Callable[[], bool],
        end_the_keeper: Callable[[], None],
        ask_for_a_vpn: Callable[[], bool],
        say: Callable[[str], None],
    ) -> None:
        self._keeper = keeper
        self._mac = mac
        self._other_device = other_device
        self._planted = planted
        self._staff_reads = staff_reads
        self._may_use_sudo = may_use_sudo
        self._end_the_keeper = end_the_keeper
        self._ask_for_a_vpn = ask_for_a_vpn
        self._say = say

    def _started(self, **given: object) -> LiveVm | Reason:
        number = secrets.randbelow(10**9) + 1
        channel = self._keeper.connect(
            {"ask": "test copy", "number": number, **given}
        )
        answer = channel.read_answer(_READY_SECONDS)
        if answer.word != Word.READY:
            channel.connection.close()
            return answer.reason
        for rules in self._running_rules():
            self._say(f"closed in this run: {' '.join(sorted(rules))}")
        if opened := given.get("opened"):
            self._say(f"opened in this run: {opened}")
        return LiveVm(f"{TEST}{number}", channel)

    @contextmanager
    def _vm(self, **given: object) -> Iterator[LiveVm]:
        started = self._started(**given)
        if isinstance(started, Reason):
            raise SiteError(f"no test VM: {started.value}")
        with started.channel.connection:
            yield started
        self.wait_until_gone(started.name)

    @contextmanager
    def held_vm(self) -> Iterator[LiveVm]:
        with self._vm() as vm:
            if vm.name not in self._names():
                raise SiteError("the keeper does not list its new VM")
            yield vm

    def closed_vm(self) -> AbstractContextManager[LiveVm]:
        return self._vm()

    def opened_vm(
        self, target: str, *, is_the_vm_gateway: bool = False
    ) -> AbstractContextManager[LiveVm]:
        return self._vm(opened=target, gateway=is_the_vm_gateway)

    def device_vm(
        self, device: Device
    ) -> AbstractContextManager[LiveVm] | None:
        started = self._started(device=device.name)
        if isinstance(started, Reason):
            if started == Reason.DEVICE_IS_IMPOSSIBLE:
                return None
            raise SiteError(f"no test VM: {started.value}")
        return self._already_started(started)

    @contextmanager
    def _already_started(self, vm: LiveVm) -> Iterator[LiveVm]:
        with vm.channel.connection:
            yield vm
        self.wait_until_gone(vm.name)

    def _names(self) -> set[str]:
        return {vm["name"] for vm in self._keeper.report()["vms"]}

    def _wait(self, done: Callable[[], bool]) -> bool:
        deadline = time.monotonic() + _EMPTY_SECONDS
        while time.monotonic() < deadline:
            try:
                if done():
                    return True
            except SiteError, ChannelError, ValueError:
                pass
            time.sleep(0.2)
        return False

    def wait_until_gone(self, name: str) -> bool:
        return self._wait(lambda: name not in self._names())

    def _is_empty(self) -> bool:
        return not any(name.startswith((TEST, JOB)) for name in self._names())

    def wait_until_empty(self) -> bool:
        return self._wait(self._is_empty)

    def listener(self, address: str, port: int) -> LiveListener:
        return LiveListener(address, port)

    @staticmethod
    def _running_rules() -> list[set[str]]:
        return running_rules_in(_output("/bin/ps", "-axww", "-o", "args="))

    def rules(self) -> set[str]:
        started = self._running_rules()
        return set.intersection(*started) if started else set()

    def own_addresses(self) -> list[str]:
        return own_addresses_in(self._mac.network())

    def own_version_6_addresses(self) -> list[Version6Address]:
        return version_6_addresses_in(_output("/sbin/ifconfig", "-a"))

    def packets_of_version_6_from_the_vm(self) -> int | None:
        cards = [
            card
            for card in _output("/sbin/ifconfig", "-l").split()
            if card.startswith(_VM_NETWORK)
        ]
        counted = [
            single_packets_of_version_6_in(
                _output(*("/usr/sbin/netstat", "-s", "-f", "inet6", "-I", card))
            )
            for card in cards
        ]
        known = [count for count in counted if count is not None]
        return sum(known) if known and len(known) == len(cards) else None

    def reaches(self, address: str, port: int) -> bool:
        return _connects(address, port)

    def router(self) -> str:
        words = _output("/sbin/route", "-n", "get", "default").split()
        if "gateway:" not in words:
            raise SiteError("this Mac has no router")
        return words[words.index("gateway:") + 1]

    def other_device(self) -> str:
        return self._other_device

    def public_address(self) -> str:
        return self._mac.public_address()

    def open_port_of(self, address: str) -> int | None:
        for port in _PORTS_THAT_MAY_BE_OPEN:
            if _connects(address, port):
                return port
        return None

    def temporary_addresses(self) -> dict[str, str]:
        return TEMPORARY

    def own_local_name(self) -> str:
        name = _output("/usr/sbin/scutil", "--get", "LocalHostName").strip()
        return f"{name}.local"

    def finds_name(self, name: str) -> bool:
        try:
            socket.getaddrinfo(name, None)
        except OSError:
            return False
        return True

    def seconds_until_a_vpn_stops_a_vm(self) -> float | None:
        if not self._ask_for_a_vpn():
            return None
        with self._vm() as vm:
            self._say("Connect the VPN now. The test waits for five minutes.")
            deadline = time.monotonic() + 300
            while not self._mac.network().vpn_is_up:
                if time.monotonic() > deadline:
                    raise SiteError("no VPN was connected")
                time.sleep(0.5)
            connected = time.monotonic()
            try:
                answer = vm.channel.read_answer(120)
            except ChannelError:
                return float("inf")
            seconds = time.monotonic() - connected
        self._say("Disconnect the VPN now. The test waits until it is off.")
        while self._mac.network().vpn_is_up:
            time.sleep(0.5)
        stopped_for_it = answer == Answer(Word.ENDED, Reason.VPN_IS_UP)
        return seconds if stopped_for_it else float("inf")

    def device_seen_on_the_host(self, device: Device, vm: TestVm) -> bool:
        name = getattr(vm, "name", "")
        [found] = [
            listed
            for listed in self._keeper.report()["vms"]
            if listed["name"] == name
        ]
        if device == Device.SCREEN:
            return bool(found["listens"])
        return any(name.startswith("vsock-") for name in found["sockets"])

    def account_facts(self) -> dict[str, bool]:
        facts = self._keeper.report(planted=self._planted)["account"]
        return {name: bool(fact) for name, fact in facts.items()}

    def staff_reads_the_planted_file(self) -> bool:
        return self._staff_reads()

    def maintainer_uses_sudo(self) -> bool:
        return self._may_use_sudo()

    def volume_is_left_out_of_backups(self) -> bool:
        return "[Excluded]" in _output(
            "/usr/bin/tmutil", "isexcluded", "/Volumes/ci-vm"
        )

    def has_vms_on_the_volume(self) -> bool:
        return bool(self._names())

    def _end(self, vm: LiveVm, end: str) -> None:
        match end:
            case "passes":
                vm.channel.send_line(FINISH)
                vm.channel.read_answer(_EMPTY_SECONDS)
            case "runs too long":
                vm.channel.read_answer(_EMPTY_SECONDS)
            case "loses its keeper":
                self._end_the_keeper()
            case _:
                vm.channel.connection.close()

    def _failing_job(self) -> LiveVm:
        number = secrets.randbelow(10**9) + 1
        channel = self._keeper.connect(
            {
                "ask": "job",
                "number": number,
                "run": 1,
                "job": "wall-test",
                "commit": "0" * 40,
            }
        )
        if channel.read_answer(_READY_SECONDS).word != Word.READY:
            raise SiteError("the VM of a failing job did not start")
        return LiveVm(f"{JOB}{number}", channel)

    def leaves_nothing_after(self, end: str) -> tuple[Try, Try]:
        if end == "fails":
            vm = self._failing_job()
            was_there = vm.name in self._names()
            vm.channel.send_configuration(_NONSENSE)
            vm.channel.read_answer(_EMPTY_SECONDS)
            vm.channel.read_answer(_EMPTY_SECONDS)
        else:
            limit = _SHORT_LIMIT_SECONDS if end == "runs too long" else None
            started = self._started(**({"limit": limit} if limit else {}))
            if isinstance(started, Reason):
                raise SiteError(f"no test VM: {started.value}")
            vm = started
            was_there = vm.name in self._names()
            self._end(vm, end)
        is_gone = self.wait_until_gone(vm.name)
        vm.channel.connection.close()
        return Try(was_there, "it was listed"), Try(not is_gone, "listed again")

    def has_a_vm_left(self) -> bool:
        return not self._is_empty()

    def image_sums(self) -> dict[str, str | None]:
        with self.closed_vm():
            return dict(self._keeper.report(sums=True)["sums"])
