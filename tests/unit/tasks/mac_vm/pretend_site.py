"""A pretended Mac with VMs, in which any wall can be opened."""

import contextlib
import dataclasses

from tasks.mac_vm.walls import GUEST_SUMS, IMAGE_SHAPE, TEMPORARY, Try

GATEWAY = "192.168.64.1"
FIRST, SECOND = "192.168.64.2", "192.168.64.3"
OWN = "192.168.7.20"
ROUTER = "192.168.7.1"
DEVICE = "192.168.7.30"
PUBLIC = "8.8.4.4"


@dataclasses.dataclass
class PretendListener:
    site: PretendSite
    arrived: int = 0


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
        reached = self._reaches(address)
        if reached or address in self.site.one_way:
            for listener in self.site.listeners.get(address, []):
                listener.arrived += 1
            for vm in self.site.running:
                if vm.address == address:
                    vm.counted += 1
        return Try(reached, "")

    def probe(self, kind, **given):  # noqa: C901, PLR0912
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
            case "tcp" | "udp" | "icmp" if ":" in given["address"]:
                return Try("IPv6" in site.broken, "")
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
                return Try("internet" not in site.broken, "")
            case "left the card":
                tried = self.probe(**given["try"])
                left = "the VM's card" not in site.mute
                return Try(left, {"succeeded": tried.succeeded})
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
                return Try("start check" in site.broken, "")
            case "start counting" | "second address" | "version 6 on":
                self.counted = 0
                return Try(succeeded=True, fact="")
            case "counted":
                return Try(self.counted > 0, self.counted)
            case "changed copy":
                return Try(succeeded=True, fact="")
            case "allowed event":
                return Try("start check" not in site.mute, "")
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
        yield listener

    def rules(self):
        from tasks.mac_vm.network_rules import ALWAYS_CLOSED

        return set(ALWAYS_CLOSED) - self.missing_rules

    def own_addresses(self):
        return [OWN]

    def own_version_6_addresses(self):
        return ["fe80::1", "fd00::20"]

    def host_answers_itself(self, address):
        return "the host's listener" not in self.mute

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
