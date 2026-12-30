import ipaddress
import os
import re
import shutil
import subprocess
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from .fetching import Opener, open_address

_PUBLIC_ADDRESS_SERVICE = "https://checkip.amazonaws.com/"
_LONGEST_ANSWER = 64
_TUNNEL = re.compile(r"(utun|ipsec|ppp|tun|tap)\d+")
_VM_NETWORK = re.compile(r"(bridge1\d\d|vmenet\d+)")
_INTERFACE = re.compile(r"^(\S+): flags=")
_ADDRESS = re.compile(r"^\s+inet (\S+) (?:--> \S+ )?netmask (0x[0-9a-f]{8})")


class HostStateError(Exception):
    pass


@dataclass(frozen=True)
class InterfaceAddress:
    interface: str
    network: ipaddress.IPv4Interface


@dataclass(frozen=True)
class Route:
    destination: str
    gateway: str
    interface: str


@dataclass(frozen=True)
class NetworkState:
    addresses: tuple[InterfaceAddress, ...]
    routes: tuple[Route, ...]

    def own_rules(self) -> tuple[str, ...]:
        rules: list[str] = []
        for address in self.addresses:
            if not address.network.ip.is_loopback:
                rules += [
                    f"{address.network.ip}/32",
                    str(address.network.network),
                ]
        return tuple(dict.fromkeys(rules))

    @property
    def vpn_is_up(self) -> bool:
        return any(_TUNNEL.fullmatch(route.interface) for route in self.routes)

    @property
    def fingerprint(self) -> frozenset[InterfaceAddress | Route]:
        addresses = {
            address
            for address in self.addresses
            if not _VM_NETWORK.fullmatch(address.interface)
        }
        leading_out = {
            route
            for route in self.routes
            if route.destination == "default"
            or _TUNNEL.fullmatch(route.interface)
        }
        return frozenset(addresses | leading_out)


def _addresses(interfaces: str) -> Iterator[InterfaceAddress]:
    interface = ""
    for line in interfaces.splitlines():
        if started := _INTERFACE.match(line):
            interface = started[1]
        elif found := _ADDRESS.match(line):
            mask = ipaddress.IPv4Address(int(found[2], 16))
            yield InterfaceAddress(
                interface, ipaddress.IPv4Interface(f"{found[1]}/{mask}")
            )


def _routes(table: str) -> Iterator[Route]:
    for line in table.splitlines():
        match line.split():
            case [destination, gateway, _, interface, *_] if (
                destination == "default" or destination[0].isdigit()
            ):
                yield Route(destination, gateway, interface)
            case _:
                pass


def network_state_of(interfaces: str, routes: str) -> NetworkState:
    return NetworkState(tuple(_addresses(interfaces)), tuple(_routes(routes)))


def on_mains_power(report: str) -> bool:
    return "'AC Power'" in report.partition("\n")[0]


def public_address(opener: Opener = open_address) -> str:
    try:
        with opener(_PUBLIC_ADDRESS_SERVICE) as answer:
            text = answer.read(_LONGEST_ANSWER).decode("ascii").strip()
        return str(ipaddress.IPv4Address(text))
    except (OSError, ValueError) as error:
        raise HostStateError(
            f"the public address cannot be read: {type(error).__name__}"
        ) from None


class Host(Protocol):
    def network(self) -> NetworkState: ...

    def public_address(self) -> str: ...

    def on_mains_power(self) -> bool: ...

    def free_bytes(self, path: Path) -> int: ...

    def is_own_volume(self, path: Path) -> bool: ...


def _output(*arguments: str) -> str:
    return subprocess.run(
        arguments, check=True, capture_output=True, text=True, timeout=30
    ).stdout


class ThisMac:
    def network(self) -> NetworkState:
        return network_state_of(
            _output("/sbin/ifconfig", "-a"),
            _output("/usr/sbin/netstat", "-rn", "-f", "inet"),
        )

    def public_address(self) -> str:
        return public_address()

    def on_mains_power(self) -> bool:
        return on_mains_power(_output("/usr/bin/pmset", "-g", "batt"))

    def free_bytes(self, path: Path) -> int:
        return shutil.disk_usage(path).free

    def is_own_volume(self, path: Path) -> bool:
        return path.is_mount() and path.stat().st_uid == os.getuid()
