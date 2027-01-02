import json
import os
import re
import subprocess
import time
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from .host_state import Host
from .layout import Layout
from .network_rules import (
    ClosedNetwork,
    Network,
    OpenedNetwork,
    UnsafeNetworkError,
    require_every_block,
)

JOB = "job-"
TEST = "test-"
BASE = "base-"
IMAGE = "image-"
LONGEST_ANSWER = 64 * 1024
_NAME = re.compile(r"(job|test|base|image)-[a-z0-9-]{1,40}")
_CPUS = 3
_MEMORY_MB = 7 * 1024
_DELETE_TRIES = 30
_PAUSE_SECONDS = 1.0
_SHORT_SECONDS = 120
_LONG_SECONDS = 3 * 60 * 60
_OPEN_A_PAGE = (
    *("/usr/bin/curl", "--fail", "--silent", "--proto", "=https"),
    *("--max-time", "15", "--output", "/dev/null", "https://github.com/"),
)
_NETWORK_SWITCHES = (
    "--net-softnet-block=",
    "--net-softnet-allow=",
)


class TartError(Exception):
    pass


class NoNetworkError(TartError):
    pass


class UnsafeStartError(Exception):
    pass


class Device(Enum):
    """What a control run switches on, each with the switch that it changes."""

    CLIPBOARD = "--no-clipboard"
    SOUND = "--no-audio"
    SHARED_FOLDER = "--dir=/opt/ci-vm/program:ro"
    SCREEN = "--vnc-experimental"
    SOCKET = "--vsock-socket=4000"

    @property
    def is_on_unless_switched_off(self) -> bool:
        return self.value.startswith("--no-")


@dataclass(frozen=True)
class Vm:
    name: str
    is_running: bool


_CLOSING = ("--no-audio", "--no-clipboard")


def require_a_safe_start(
    arguments: Sequence[str],
    *,
    window: bool = False,
    lifted: frozenset[str] = frozenset(),
    device: Device | None = None,
) -> None:
    name = arguments[-1] if _NAME.fullmatch(arguments[-1]) else ""
    is_a_test_copy = name.startswith(TEST)
    if (lifted or device) and not is_a_test_copy:
        raise UnsafeStartError("only a test copy may have something open")
    if window and not name.startswith(BASE):
        raise UnsafeStartError("only the base may have a window")
    expected = {*_CLOSING, "--net-softnet"}
    if not window:
        expected.add("--no-graphics")
    if device:
        expected ^= {device.value}
    switches = {
        word
        for word in arguments[1:-1]
        if not word.startswith(_NETWORK_SWITCHES)
    }
    if not name or arguments[0] != "run":
        raise UnsafeStartError("this is not the start of a known VM")
    if switches != expected:
        raise UnsafeStartError(
            f"not the planned switches: {sorted(switches ^ expected)}"
        )
    try:
        require_every_block(arguments, lifted)
    except UnsafeNetworkError as error:
        raise UnsafeStartError(str(error)) from None


def start_command(
    name: str,
    network: Network,
    *,
    window: bool = False,
    device: Device | None = None,
) -> tuple[str, ...]:
    switches = [*_CLOSING, *network.switches()]
    if not window:
        switches.insert(0, "--no-graphics")
    if device and device.is_on_unless_switched_off:
        switches.remove(device.value)
    elif device:
        switches.append(device.value)
    command = ("run", *switches, name)
    require_a_safe_start(
        command, window=window, lifted=network.lifted, device=device
    )
    return command


class Tart:
    """The only place that starts Tart."""

    def __init__(self, layout: Layout, host: Host) -> None:
        if not host.is_own_volume(layout.volume):
            raise TartError(f"{layout.volume} is not this account's own volume")
        if not host.is_guarded_by_root(
            layout.tart
        ) or not host.is_guarded_by_root(layout.softnet, starts_as_root=True):
            raise TartError(
                "Tart and Softnet must be files only root can change"
            )
        self._layout = layout

    def _environment(self) -> dict[str, str]:
        own = {
            name: os.environ[name]
            for name in ("HOME", "USER", "LOGNAME", "TMPDIR")
            if name in os.environ
        }
        return {
            **own,
            "PATH": f"{self._layout.programs}:/usr/bin:/bin:/usr/sbin:/sbin",
            "TART_HOME": str(self._layout.tart_home),
            "TART_NO_AUTO_PRUNE": "1",
        }

    def _run(
        self,
        *arguments: str,
        given: bytes = b"",
        seconds: float = _SHORT_SECONDS,
    ) -> bytes:
        try:
            return subprocess.run(
                [self._layout.tart, *arguments],
                env=self._environment(),
                input=given,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                timeout=seconds,
                check=True,
            ).stdout
        except OSError, subprocess.SubprocessError:
            raise TartError(f"tart {arguments[0]} failed") from None

    def _begin(self, *arguments: str) -> subprocess.Popen[bytes]:
        try:
            return subprocess.Popen(
                [self._layout.tart, *arguments],
                env=self._environment(),
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        except OSError:
            raise TartError(f"tart {arguments[0]} failed") from None

    def vms(self) -> list[Vm]:
        text = self._run("list", "--source", "local", "--format", "json")
        try:
            return [
                Vm(vm["Name"], bool(vm["Running"])) for vm in json.loads(text)
            ]
        except (KeyError, TypeError, ValueError) as error:
            raise TartError("tart list gave no list") from error

    def create(self, name: str, image: Path, disk_gigabytes: int) -> None:
        self._run(
            "create",
            name,
            f"--from-ipsw={image}",
            f"--disk-size={disk_gigabytes}",
            "--disk-format=raw",
            seconds=_LONG_SECONDS,
        )

    def clone(self, source: str, name: str) -> None:
        self._run("clone", source, name)

    def give_a_jobs_size(self, name: str) -> None:
        self._run(
            "set",
            name,
            f"--cpu={_CPUS}",
            f"--memory={_MEMORY_MB}",
            "--random-mac",
            "--random-serial",
        )

    @contextmanager
    def started(
        self,
        name: str,
        network: ClosedNetwork | OpenedNetwork,
        *,
        window: bool = False,
        device: Device | None = None,
    ) -> Iterator[subprocess.Popen[bytes]]:
        process = self._begin(
            *start_command(name, network, window=window, device=device)
        )
        try:
            yield process
        finally:
            self.halt(name)
            process.kill()
            process.wait()

    def halt(self, name: str) -> None:
        try:
            self._run("stop", "--timeout=5", name)
        except TartError:
            return

    def execute(
        self,
        name: str,
        words: Sequence[str],
        given: bytes = b"",
        seconds: float = _SHORT_SECONDS,
    ) -> bytes:
        answer = self._run(
            "exec", "-i", name, *words, given=given, seconds=seconds
        )
        if len(answer) > LONGEST_ANSWER:
            raise TartError("the guest's answer is too long")
        return answer

    def begin_in_guest(
        self, name: str, words: Sequence[str], given: bytes
    ) -> subprocess.Popen[bytes]:
        process = self._begin("exec", "-i", name, *words)
        if process.stdin is None:
            raise TartError("tart exec failed")
        try:
            process.stdin.write(given)
            process.stdin.close()
        except OSError:
            process.kill()
            process.wait()
            raise TartError("tart exec failed") from None
        return process

    def _repeat(
        self,
        name: str,
        words: Sequence[str],
        seconds: float,
        process: subprocess.Popen[bytes] | None,
        failure: str,
    ) -> None:
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            if process and process.poll() is not None:
                raise TartError("the VM ended")
            try:
                self._run("exec", name, *words, seconds=20)
            except TartError:
                time.sleep(min(_PAUSE_SECONDS, seconds / 20))
            else:
                return
        raise TartError(failure)

    def wait_until_running(
        self,
        name: str,
        seconds: float = 180,
        process: subprocess.Popen[bytes] | None = None,
    ) -> None:
        self._repeat(
            name,
            ["/usr/bin/true"],
            seconds,
            process,
            "the VM does not answer",
        )

    def wait_until_online(
        self, name: str, seconds: float, process: subprocess.Popen[bytes]
    ) -> None:
        try:
            self._repeat(name, _OPEN_A_PAGE, seconds, process, "no page")
        except TartError:
            if process.poll() is not None:
                raise
            raise NoNetworkError("the VM has no network") from None

    def _is_gone(self, name: str) -> bool:
        try:
            return name not in {vm.name for vm in self.vms()}
        except TartError:
            return False

    def remove(self, name: str, tries: int | None = None) -> None:
        for _ in range(tries or _DELETE_TRIES):
            if self._is_gone(name):
                return
            self.halt(name)
            try:
                self._run("delete", name)
            except TartError:
                time.sleep(_PAUSE_SECONDS / 10)
        if not self._is_gone(name):
            raise TartError(f"{name} cannot be deleted")
