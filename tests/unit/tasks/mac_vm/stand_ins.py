"""Stand-ins for the Mac, for Tart and for what runs inside a VM."""

import dataclasses
import json
import os
import sys
from pathlib import Path

import pytest

from tasks.mac_vm.host_state import HostStateError, network_state_of
from tasks.mac_vm.layout import Layout

only_on_a_mac = pytest.mark.skipif(
    sys.platform != "darwin", reason="asks what only macOS answers"
)
INTERFACES = """\
en0: flags=8863<UP,BROADCAST> mtu 1500
\tinet 192.168.7.20 netmask 0xffffff00 broadcast 192.168.7.255
"""
ROUTES = "default 192.168.7.1 UGScg en0\n"
VPN_ROUTE = "10.9/16 10.9.0.1 UGSc utun9\n"
GIGABYTE = 10**9

_TART = """\
#!{python} -I
import hashlib, json, os, pathlib, shutil, signal, sys, time

here = pathlib.Path({state!r})
vms = here / "vms"
arguments = sys.argv[1:]
with (here / "calls.jsonl").open("a") as calls:
    calls.write(json.dumps([arguments, dict(os.environ)]) + "\\n")
behaviour = json.loads((here / "behaviour.json").read_text())
verb = arguments[0]
if verb in behaviour.get("fails", []):
    sys.exit("stand-in: " + verb + " failed")
name = next((a for a in arguments[1:] if not a.startswith("-")), "")
disks = pathlib.Path(os.environ["TART_HOME"]) / "vms"


def add(vm, content):
    (vms / vm).mkdir(parents=True)
    (disks / vm).mkdir(parents=True)
    for part in ("config.json", "nvram.bin"):
        (disks / vm / part).write_text(part)
    (disks / vm / "disk.img").write_text(content)


if verb == "list" and behaviour.get("failing_lists", 0):
    behaviour["failing_lists"] -= 1
    (here / "behaviour.json").write_text(json.dumps(behaviour))
    sys.exit("stand-in: busy")
elif verb == "list":
    print(json.dumps([
        dict(Name=vm.name, Running=(vm / "pid").exists(), Source="local")
        for vm in sorted(vms.iterdir())
    ]))
elif verb == "create":
    add(name, "base")
elif verb == "clone":
    source, target = arguments[1:3]
    add(target, (disks / source / "disk.img").read_text())
elif verb == "delete":
    deletes = here / "failed-deletes"
    failed = int(deletes.read_text()) if deletes.exists() else 0
    if failed < behaviour.get("failing_deletes", 0):
        deletes.write_text(str(failed + 1))
        sys.exit("stand-in: busy")
    shutil.rmtree(vms / name)
    shutil.rmtree(disks / name)
elif verb == "stop":
    pid = vms / name / "pid"
    if not pid.exists():
        sys.exit("not running")
    try:
        os.kill(int(pid.read_text()), signal.SIGKILL)
    except ProcessLookupError:
        pass
    pid.unlink()
elif verb == "run":
    if behaviour.get("run_dies"):
        sys.exit(behaviour["run_dies"])
    pid = vms / name / "pid"
    fresh = vms / name / "pid.new"
    fresh.write_text(str(os.getpid()))
    fresh.replace(pid)
    deadline = time.monotonic() + 60
    while (vms / name).exists() and time.monotonic() < deadline:
        if (here / "shut-down").exists() or (vms / name / "off").exists():
            break
        time.sleep(0.01)
    for left in (pid, vms / name / "off"):
        if left.exists():
            left.unlink()
elif verb == "exec":
    words = arguments[3:] if arguments[1] == "-i" else arguments[2:]
    name = arguments[2] if arguments[1] == "-i" else arguments[1]
    if not (vms / name / "pid").exists():
        sys.exit("not running")
    given = sys.stdin.buffer.read() if arguments[1] == "-i" else b""
    task = words[-1]
    if words[0] == "/sbin/shutdown" and not behaviour.get("ignores_shutdown"):
        (vms / name / "off").touch()
    with (here / "given.jsonl").open("a") as log:
        log.write(json.dumps([task, hashlib.sha256(given).hexdigest()]) + "\\n")
    answer = behaviour["guest"].get(task, dict())
    hold = answer.get("until")
    deadline = time.monotonic() + 60
    while hold and not (here / hold).exists() and time.monotonic() < deadline:
        if not (vms / name / "pid").exists():
            sys.exit("the VM is gone")
        time.sleep(0.01)
    sys.stdout.write(answer.get("says", ""))
    sys.exit(answer.get("exit", 0))
"""


@dataclasses.dataclass
class StandInMac:
    interfaces: str = INTERFACES
    routes: str = ROUTES
    address: str | None = "8.8.4.4"
    mains: bool = True
    free: int = 500 * GIGABYTE
    volume_is_own: bool = True
    programs_are_guarded: bool = True

    def network(self):
        return network_state_of(self.interfaces, self.routes)

    def public_address(self):
        if self.address is None:
            raise HostStateError("the public address cannot be read")
        return self.address

    def on_mains_power(self):
        return self.mains

    def free_bytes(self, path):
        # A volume with a limit of its own says little about the disk.
        return self.free if path == Path("/") else 0

    def is_own_volume(self, path):
        return self.volume_is_own

    def is_guarded_by_root(self, path, *, starts_as_root=False):
        return path.exists() and self.programs_are_guarded


class StandInTart:
    def __init__(self, layout: Layout, state: Path) -> None:
        self.layout = layout
        self.state = state
        (state / "vms").mkdir(parents=True)
        self.guest = {
            "/usr/bin/true": {},
            "rehearse-refusal": {"says": "refused\n"},
        }
        self.behaviour: dict = {"guest": self.guest}
        self.save()
        layout.tart.parent.mkdir(parents=True)
        layout.tart.write_text(
            _TART.format(python=sys.executable, state=str(state))
        )
        layout.tart.chmod(0o755)
        layout.programs.mkdir()
        layout.softnet.write_text("softnet")
        layout.socket.parent.mkdir()
        layout.volume.mkdir()

    def save(self, **behaviour) -> None:
        self.behaviour.update(behaviour)
        text = json.dumps(self.behaviour)
        fresh = self.state / "behaviour.new"
        fresh.write_text(text)
        fresh.replace(self.state / "behaviour.json")

    def add(self, name: str, content: str = "image") -> None:
        (self.state / "vms" / name).mkdir()
        disk = self.layout.disk_of(name)
        disk.mkdir(parents=True)
        for part in ("config.json", "nvram.bin"):
            (disk / part).write_text(part)
        (disk / "disk.img").write_text(content)

    def mark(self, name: str) -> None:
        (self.state / name).touch()

    @property
    def vms(self) -> list[str]:
        return sorted(vm.name for vm in (self.state / "vms").iterdir())

    def is_running(self, name: str) -> bool:
        return (self.state / "vms" / name / "pid").exists()

    def _lines(self, name: str) -> list:
        log = self.state / name
        if not log.exists():
            return []
        return [json.loads(line) for line in log.read_text().splitlines()]

    @property
    def calls(self) -> list[list[str]]:
        return [arguments for arguments, _ in self._lines("calls.jsonl")]

    @property
    def environments(self) -> list[dict[str, str]]:
        return [environ for _, environ in self._lines("calls.jsonl")]

    @property
    def given(self) -> list[list[str]]:
        return self._lines("given.jsonl")

    def starts(self) -> list[list[str]]:
        return [call for call in self.calls if call[0] == "run"]


def text_under(*folders: Path) -> str:
    return "\n".join(
        path.read_text(errors="replace")
        for folder in folders
        for path in folder.rglob("*")
        if path.is_file() and os.access(path, os.R_OK)
    )
