"""A pretended Mac with VMs, in which any wall can be opened."""

import contextlib
import dataclasses

from tasks.mac_vm import allowed
from tasks.mac_vm.walls import (
    GUEST_SUMS,
    IMAGE_SHAPE,
    TEMPORARY,
    Try,
    Version6Address,
)

GATEWAY = "192.168.64.1"
FIRST, SECOND = "192.168.64.2", "192.168.64.3"
OWN = "192.168.7.20"
ROUTER = "192.168.7.1"
DEVICE = "192.168.7.30"
PUBLIC = "8.8.4.4"
LINK_LOCAL = Version6Address("fe80::64%bridge100", "fe80::64%en0")
PRIVATE_6 = Version6Address("fd00::20", "fd00::20")


@dataclasses.dataclass
class PretendListener:
    site: PretendSite
    arrived: int = 0

    def has_heard_more_than(self, count):
        return self.arrived > count


class PretendVm:
    def __init__(self, site, address, opened=None, device=None):
        self.site = site
        self.address = address
        self.opened = opened
        self.device = device
        self.marks = False
        self.counted = 0
        self.accounts = False
        self.remote_login = False

    def _reaches(self, address):
        return address in (self.opened, "github.com") or (
            address in self.site.open_addresses
        )

    def _to(self, address):
        if address in self.site.deaf:
            return Try(succeeded=False, fact="deaf")
        if address in self.site.refusing:
            return Try(succeeded=False, fact="ConnectionRefusedError")
        reached = self._reaches(address)
        if reached or address in self.site.one_way:
            for listener in self.site.listeners.get(address, []):
                listener.arrived += 1
            for vm in self.site.running:
                if vm.address == address:
                    vm.counted += 1
        return Try(reached, "")

    def _over_version_6(self, kind, address):
        site = self.site
        listeners = [
            listener
            for own in (LINK_LOCAL, PRIVATE_6)
            if own.in_the_vm == address
            for listener in site.listeners.get(own.on_the_host, [])
        ]
        if "IPv6 one way" in site.broken and kind == "udp":
            for listener in listeners:
                listener.arrived += 1
        if "IPv6 without a way back" in site.broken:
            site.packets_of_version_6 += 1
        if "IPv6 refuses" in site.broken:
            return Try(succeeded=False, fact="ConnectionRefusedError")
        if "IPv6" not in site.broken:
            return Try(succeeded=False, fact="TimeoutError")
        for listener in listeners:
            listener.arrived += 1
        return Try(bool(listeners) or "public" not in site.mute, "")

    def probe(self, kind, **given):  # noqa: C901, PLR0912, PLR0915
        site = self.site
        match kind:
            case "own addresses":
                return Try(
                    succeeded=True,
                    fact={"version 4": self.address, "router": GATEWAY},
                )
            case "tcp" if given["address"] == "127.0.0.1":
                on = self.remote_login or "remote login" in site.broken
                return Try(on, "")
            case "tcp" | "udp" if ":" in given["address"]:
                return self._over_version_6(kind, given["address"])
            case "udp" if given["address"].endswith(".255"):
                if "broadcast" in site.broken:
                    for listener in site.broadcast_listeners:
                        listener.arrived += 1
                return Try(succeeded=False, fact="")
            case "tcp" | "udp" | "icmp":
                return self._to(given["address"])
            case "name server" if given.get("sender"):
                return Try("false sender" in site.broken, "")
            case "name server":
                if given["address"] == GATEWAY:
                    return self._to(GATEWAY)
                return Try("internet" not in site.broken, "")
            case "name":
                if given["name"].endswith(".local"):
                    return Try("local name" in site.broken, "")
                return Try("internet" not in site.broken, "")
            case "page":
                works = "internet" not in site.broken and not (
                    "closed network" in site.mute and self.opened is None
                )
                return Try(works, "")
            case "left the card":
                tried = self.probe(**given["try"])
                left = "the VM's card" not in site.mute
                site.filters.append(given["filter"])
                return Try(
                    left, {"succeeded": tried.succeeded, "fact": tried.fact}
                )
            case "device":
                on = self.device and self.device.name == given["device"]
                broken = given["device"] in site.broken
                return Try(bool(on or broken), "")
            case "leave everything":
                self.marks = "leftovers" not in site.mute
                site.left = self.marks and "leftovers" in site.broken
                return Try(self.marks, "")
            case "find marks":
                return Try(self.marks or site.left, "")
            case "make an account":
                self.accounts = "passwords" not in site.mute
                return Try(succeeded=True, fact="")
            case "passwords":
                known = "wall-test" in given["accounts"] and self.accounts
                return Try(known or "passwords" in site.broken, "")
            case "remote login on":
                self.remote_login = "remote login" not in site.mute
                return Try(succeeded=True, fact="")
            case "shape":
                changed = {"cpus": 16} if "shape" in site.broken else {}
                return Try(succeeded=True, fact={**IMAGE_SHAPE, **changed})
            case "sums":
                return Try(succeeded=True, fact=self._sums(given["files"]))
            case "apple signature":
                is_copy = given["path"].startswith("/tmp/")
                if is_copy:
                    return Try("signature" in site.mute, "")
                return Try("signature" not in site.broken, "")
            case "start check":
                if "start check crashes" in site.broken:
                    return Try(succeeded=False, fact="TimeoutExpired")
                sender = given["event"]["sender"]["id"]
                if given["without its python"]:
                    passes = "missing start check" in site.broken
                elif sender in allowed.PEOPLE:
                    passes = "start check" not in site.mute
                else:
                    passes = "start check" in site.broken
                return Try(passes, "exit 0" if passes else "exit -9")
            case "version 6 on":
                return Try("version 6" not in site.mute, "")
            case "start counting" | "second address":
                self.counted = 0
                return Try(succeeded=True, fact="")
            case "counted":
                return Try(self.counted > 0, self.counted)
            case "changed copy":
                return Try(succeeded=True, fact="")
            case _:
                raise AssertionError(kind)

    def _sums(self, files):
        site = self.site
        sums = {}
        for name in files:
            if name.startswith("/tmp/"):
                same = "tools" in site.mute
                sums[name] = GUEST_SUMS[self.site.copied] if same else "other"
            else:
                sums[name] = GUEST_SUMS[name]
        if "tools" in site.broken:
            sums[next(iter(sums))] = "changed"
        return sums


class PretendSite:
    """Every wall stands and every control works, until a test says else."""

    copied = "/opt/ci-guest/bin/tart-guest-agent"

    def __init__(self):
        self.open_addresses: set[str] = set()
        self.one_way: set[str] = set()
        self.deaf: set[str] = set()
        self.refusing: set[str] = set()
        self.filters: list[list[str]] = []
        self.version_6_addresses = [LINK_LOCAL, PRIVATE_6]
        self.has_version_6_internet = True
        self.packets_of_version_6 = 100
        self.broken: set[str] = set()
        self.mute: set[str] = set()
        self.listeners: dict[str, list[PretendListener]] = {}
        self.broadcast_listeners: list[PretendListener] = []
        self.running: list[PretendVm] = []
        self.left = False
        self.has_vpn = True
        self.public_port_open = True
        self.missing_rules: set[str] = set()
        self.impossible: set[str] = set()

    @contextlib.contextmanager
    def _vm(self, **given):
        address = SECOND if self.running else FIRST
        vm = PretendVm(self, address, **given)
        self.running.append(vm)
        try:
            yield vm
        finally:
            self.running.remove(vm)

    def closed_vm(self):
        return self._vm()

    def opened_vm(self, target, *, is_the_vm_gateway=False):
        return self._vm(opened=target)

    def device_vm(self, device):
        if device.name in self.impossible:
            return None
        return self._vm(device=device)

    @contextlib.contextmanager
    def listener(self, address, port):
        listener = PretendListener(self)
        if address.endswith(".255"):
            self.broadcast_listeners.append(listener)
        else:
            self.listeners.setdefault(address, []).append(listener)
        try:
            yield listener
        finally:
            for found in self.listeners.values():
                if listener in found:
                    found.remove(listener)

    def rules(self):
        from tasks.mac_vm.network_rules import ALWAYS_CLOSED

        return set(ALWAYS_CLOSED) - self.missing_rules

    def own_addresses(self):
        return [OWN]

    def own_version_6_addresses(self):
        assert self.running, "the VM's own network is there only while it runs"
        return self.version_6_addresses

    def packets_of_version_6_from_the_vm(self):
        assert self.running, "the VM's own network is there only while it runs"
        if "the host's count" in self.mute:
            return None
        return self.packets_of_version_6

    def reaches(self, address, port):
        if address in {LINK_LOCAL.on_the_host, PRIVATE_6.on_the_host}:
            listeners = self.listeners.get(address, [])
            if "the host's firewall" not in self.mute:
                for listener in listeners:
                    listener.arrived += 1
            return bool(listeners) and "the host's listener" not in self.mute
        return self.has_version_6_internet

    def router(self):
        return ROUTER

    def other_device(self):
        return DEVICE

    def public_address(self):
        return PUBLIC

    def open_port_of(self, address):
        if address == PUBLIC and not self.public_port_open:
            return None
        return 443

    def temporary_addresses(self):
        return TEMPORARY

    def own_local_name(self):
        return "a-mac.local"

    def finds_name(self, name):
        return "local name" not in self.mute

    def seconds_until_a_vpn_stops_a_vm(self):
        if not self.has_vpn:
            return None
        return 300.0 if "VPN" in self.broken else 12.0

    def device_seen_on_the_host(self, device, vm):
        on = vm.device and vm.device.name == device.name
        return bool(on or device.name in self.broken)

    def account_facts(self):
        control = "the account" not in self.mute
        return {
            "reads the planted file": "reads files" in self.broken,
            "changes the program": "changes program" in self.broken,
            "uses sudo": "sudo" in self.broken,
            "writes to its volume": control,
            "has VMs in its home": "place" in self.broken,
        }

    def staff_reads_the_planted_file(self):
        return "the group staff" not in self.mute

    def maintainer_uses_sudo(self):
        return "the maintainer's sudo" not in self.mute

    def volume_is_left_out_of_backups(self):
        return "backup" not in self.broken

    def has_vms_on_the_volume(self):
        return "place" not in self.mute

    def leaves_nothing_after(self, end):
        was_there = "the list" not in self.mute
        gone = f"clean-up: {end}" not in self.broken
        return Try(was_there, ""), Try(not gone, "")

    def image_sums(self):
        now = "changed" if "image sum" in self.broken else "same"
        used = "same" if "image sum" in self.mute else "used"
        return {"recorded": "same", "now": now, "used copy": used}
