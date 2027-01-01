import http.client
import ipaddress
import os
import re
import shutil
import stat
import subprocess
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from .fetching import Opener, open_address
from .network_rules import ALWAYS_CLOSED_RANGES

_PUBLIC_ADDRESS_SERVICE = "https://checkip.amazonaws.com/"
_LONGEST_ANSWER = 64
_TUNNEL = re.compile(r"(utun|ipsec|ppp|tun|tap)\d+")
_VM_NETWORK = re.compile(r"(bridge1\d\d|vmenet\d+)")
_INTERFACE = re.compile(r"^(\S+): flags=")
_ADDRESS = re.compile(r"^\s+inet (\S+) (?:--> \S+ )?netmask (0x[0-9a-f]{8})")


class HostStateError(Exception):
    pass


def is_vm_network(interface: str) -> bool:
    return _VM_NETWORK.fullmatch(interface) is not None


@dataclass(frozen=True)
class InterfaceAddress:
    interface: str
    network: ipaddress.IPv4Interface


def _a_fixed_rule_is_enough_for(address: InterfaceAddress) -> bool:
    return address.interface.startswith("lo") and any(
        address.network.ip in ipaddress.ip_network(rule)
        for rule in ALWAYS_CLOSED_RANGES
    )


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
            if not _a_fixed_rule_is_enough_for(address):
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
            if not is_vm_network(address.interface)
        }
        leading_out = {
            route
            for route in self.routes
            if (
                route.destination == "default"
                and not is_vm_network(route.interface)
            )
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


def is_guarded(state: os.stat_result, starts_as_root: bool) -> bool:
    others_may_write = state.st_mode & (stat.S_IWGRP | stat.S_IWOTH)
    everybody_may_run = state.st_mode & stat.S_IXOTH
    changes_user = bool(state.st_mode & stat.S_ISUID)
    if state.st_uid != 0 or others_may_write:
        return False
    if starts_as_root:
        return changes_user and not everybody_may_run
    return not changes_user


def on_mains_power(report: str) -> bool:
    return "'AC Power'" in report.partition("\n")[0]


def public_address(opener: Opener = open_address) -> str:
    try:
        with opener(_PUBLIC_ADDRESS_SERVICE) as answer:
            text = answer.read(_LONGEST_ANSWER).decode("ascii").strip()
        return str(ipaddress.IPv4Address(text))
    except (OSError, ValueError, http.client.HTTPException) as error:
        raise HostStateError(
            f"the public address cannot be read: {type(error).__name__}"
        ) from None


class Host(Protocol):
    def network(self) -> NetworkState: ...

    def public_address(self) -> str: ...

    def on_mains_power(self) -> bool: ...

    def free_bytes(self, path: Path) -> int: ...

    def is_own_volume(self, path: Path) -> bool: ...

    def is_guarded_by_root(
        self, path: Path, *, starts_as_root: bool = False
    ) -> bool: ...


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

    def is_guarded_by_root(
        self, path: Path, *, starts_as_root: bool = False
    ) -> bool:
        return path.exists() and is_guarded(path.stat(), starts_as_root)
