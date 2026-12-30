import json
import os
import pwd
import socket
import subprocess
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path

from .channel import Answer, Channel, ChannelError, Reason, Word, peer_of
from .guest_programs import probe_program
from .host_state import Host, HostStateError, NetworkState
from .image_record import ImageRecord, sum_of_vm
from .layout import GUEST_PYTHON, Layout
from .network_rules import (
    ClosedNetwork,
    Network,
    OpenedNetwork,
    UnsafeNetworkError,
    closed_network,
)
from .requests import (
    BadRequestError,
    JobRequest,
    ReportRequest,
    TestCopyRequest,
    request_in,
)
from .tart import JOB, TEST, Tart, TartError

LEAST_FREE_BYTES = 50 * 10**9
MOST_JOB_VMS = 1
MOST_VMS = 2
_GETTING_OLD = timedelta(days=45)
_TOO_OLD = timedelta(days=60)
_FAILED_READS_ALLOWED = 1
_GUEST_JOB = "/opt/ci-guest/job.py"
_REQUEST_SECONDS = 10
_PROBE_SECONDS = 300


@dataclass(frozen=True)
class Timing:
    look_every: float = 15
    public_address_every: float = 5 * 60
    job_limit: float = 60 * 60
    configuration_limit: float = 60
    answer_limit: float = 180


class RefusedError(Exception):
    def __init__(self, reason: Reason) -> None:
        super().__init__(reason.value)
        self.reason = reason


class KeeperLog:
    """Takes only fixed words and a VM's name, so no secret can get in."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._lock = threading.Lock()

    def record(self, moment: datetime, vm: str, answer: Answer) -> None:
        line = json.dumps(
            {
                "time": moment.isoformat(),
                "vm": vm,
                "result": answer.word.value,
                "reason": answer.reason.value,
            }
        )
        with self._lock:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            with self._path.open("a") as log:
                log.write(line + "\n")


@dataclass
class NetworkWatch:
    """Stops a VM when the network it was started for is no longer there."""

    host: Host
    before: NetworkState
    public_address: str
    timing: Timing
    stop_vm: Callable[[], None]
    reason: Reason | None = None
    _done: threading.Event = field(default_factory=threading.Event)
    _failed_reads: int = 0

    def _finding(self) -> Reason | None:
        try:
            network = self.host.network()
        except OSError, ValueError, subprocess.SubprocessError:
            return Reason.NETWORK_CHANGED
        if network.vpn_is_up:
            return Reason.VPN_IS_UP
        if network.fingerprint != self.before.fingerprint:
            return Reason.NETWORK_CHANGED
        return None

    def _finding_on_the_address(self) -> Reason | None:
        try:
            address = self.host.public_address()
        except HostStateError:
            self._failed_reads += 1
            too_often = self._failed_reads > _FAILED_READS_ALLOWED
            return Reason.NO_PUBLIC_ADDRESS if too_often else None
        self._failed_reads = 0
        unchanged = address == self.public_address
        return None if unchanged else Reason.NETWORK_CHANGED

    def _watch(self) -> None:
        next_address = time.monotonic() + self.timing.public_address_every
        while not self._done.wait(self.timing.look_every):
            self.reason = self._finding()
            if not self.reason and time.monotonic() >= next_address:
                self.reason = self._finding_on_the_address()
                next_address = (
                    time.monotonic() + self.timing.public_address_every
                )
            if self.reason:
                self.stop_vm()
                return

    @contextmanager
    def watching(self) -> Iterator[None]:
        thread = threading.Thread(target=self._watch, daemon=True)
        thread.start()
        try:
            yield
        finally:
            self._done.set()
            thread.join()


def _stay_awake_while(process: int) -> None:
    subprocess.Popen(
        ["/usr/bin/caffeinate", "-i", "-s", "-w", str(process)],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


@dataclass(frozen=True)
class RunningVm:
    name: str
    process: subprocess.Popen[bytes]
    watch: NetworkWatch


class Keeper:
    def __init__(
        self,
        layout: Layout,
        tart: Tart,
        host: Host,
        log: KeeperLog,
        *,
        timing: Timing | None = None,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        stay_awake: Callable[[int], None] = _stay_awake_while,
    ) -> None:
        self.layout = layout
        self.timing = timing or Timing()
        self._tart = tart
        self._host = host
        self._log = log
        self._now = now
        self._stay_awake = stay_awake
        self._places = threading.Lock()
        self._taken: set[str] = set()

    def clean_up(self) -> None:
        for vm in self._tart.vms():
            if vm.name.startswith((JOB, TEST)):
                self._tart.remove(vm.name)

    def answer_one(self, channel: Channel) -> None:
        with channel.connection:
            try:
                self._serve(channel)
            except BadRequestError, ChannelError:
                self._try_to_answer(
                    channel, Answer(Word.REFUSED, Reason.BAD_REQUEST)
                )

    def _serve(self, channel: Channel) -> None:
        match request_in(channel.read_line(_REQUEST_SECONDS)):
            case ReportRequest() as request:
                channel.send_line(json.dumps(self._report(request)).encode())
            case JobRequest() | TestCopyRequest() as request:
                last = self._life_of(request, channel)
                self._log.record(self._now(), request.vm, last)
                self._try_to_answer(channel, last)

    @staticmethod
    def _try_to_answer(channel: Channel, answer: Answer) -> None:
        try:
            channel.answer(answer)
        except ChannelError:
            return

    def _life_of(
        self, request: JobRequest | TestCopyRequest, channel: Channel
    ) -> Answer:
        try:
            with self._place(request.vm):
                image, warning = self._usable_image()
                self._refuse_a_poor_moment()
                return self._run(request, image, warning, channel)
        except RefusedError as error:
            return Answer(Word.REFUSED, error.reason)
        except TartError:
            return Answer(Word.REFUSED, Reason.VM_FAILED)

    @contextmanager
    def _place(self, vm: str) -> Iterator[None]:
        with self._places:
            jobs = {name for name in self._taken if name.startswith(JOB)}
            no_job_place = vm.startswith(JOB) and len(jobs) >= MOST_JOB_VMS
            if vm in self._taken or no_job_place:
                raise RefusedError(Reason.LIMIT_REACHED)
            if len(self._taken) >= MOST_VMS:
                raise RefusedError(Reason.LIMIT_REACHED)
            self._taken.add(vm)
        try:
            yield
        finally:
            with self._places:
                self._taken.discard(vm)

    def _usable_image(self) -> tuple[ImageRecord, Reason]:
        image = ImageRecord.read(self.layout.image_record)
        if image is None or not self.layout.disk_of(image.name).is_dir():
            raise RefusedError(Reason.IMAGE_IS_MISSING)
        age = self._now() - image.made
        if age > _TOO_OLD:
            raise RefusedError(Reason.IMAGE_IS_TOO_OLD)
        if sum_of_vm(self.layout.disk_of(image.name)) != image.sum:
            raise RefusedError(Reason.IMAGE_CHANGED)
        is_getting_old = age > _GETTING_OLD
        warning = Reason.IMAGE_IS_GETTING_OLD if is_getting_old else Reason.NONE
        return image, warning

    def _refuse_a_poor_moment(self) -> None:
        if not self._host.on_mains_power():
            raise RefusedError(Reason.ON_BATTERY)
        if self._host.free_bytes(self.layout.volume) < LEAST_FREE_BYTES:
            raise RefusedError(Reason.DISK_IS_LOW)

    def _watched_network(self, vm: str) -> tuple[ClosedNetwork, NetworkWatch]:
        before = self._host.network()
        if before.vpn_is_up:
            raise RefusedError(Reason.VPN_IS_UP)
        try:
            address = self._host.public_address()
            network = closed_network(before.own_rules(), address)
        except HostStateError, UnsafeNetworkError:
            raise RefusedError(Reason.NO_PUBLIC_ADDRESS) from None
        watch = NetworkWatch(
            self._host,
            before,
            address,
            self.timing,
            stop_vm=lambda: self._tart.halt(vm),
        )
        return network, watch

    @staticmethod
    def _network_for(
        request: JobRequest | TestCopyRequest, closed: ClosedNetwork
    ) -> Network:
        if isinstance(request, TestCopyRequest) and request.opened:
            return OpenedNetwork(
                closed, request.opened, request.opens_the_gateway
            )
        return closed

    def _run(
        self,
        request: JobRequest | TestCopyRequest,
        image: ImageRecord,
        warning: Reason,
        channel: Channel,
    ) -> Answer:
        network, watch = self._watched_network(request.vm)
        try:
            self._tart.clone(image.name, request.vm)
            self._tart.give_a_jobs_size(request.vm)
            device = getattr(request, "device", None)
            with (
                self._tart.started(
                    request.vm,
                    self._network_for(request, network),
                    device=device,
                ) as process,
                watch.watching(),
            ):
                self._stay_awake(process.pid)
                vm = RunningVm(request.vm, process, watch)
                return self._use(request, vm, warning, channel)
        except (TartError, RefusedError) as error:
            if watch.reason:
                return Answer(Word.ENDED, watch.reason)
            if isinstance(error, RefusedError):
                raise
            return Answer(Word.ENDED, Reason.VM_FAILED)
        finally:
            self._tart.remove(request.vm)

    def _use(
        self,
        request: JobRequest | TestCopyRequest,
        vm: RunningVm,
        warning: Reason,
        channel: Channel,
    ) -> Answer:
        self._tart.wait_until_running(vm.name, self.timing.answer_limit)
        if isinstance(request, TestCopyRequest):
            channel.answer(Answer(Word.READY, warning))
            return self._probe_until_the_client_leaves(vm, channel)
        self._require_a_start_check_that_refuses(vm.name)
        self._in_guest(vm.name, "choose", request.chosen())
        channel.answer(Answer(Word.READY, warning))
        try:
            configuration = channel.read_configuration(
                self.timing.configuration_limit
            )
        except ChannelError:
            return Answer(Word.ENDED, Reason.NO_CONFIGURATION)
        runner = self._tart.begin_in_guest(
            vm.name,
            [GUEST_PYTHON, "-I", _GUEST_JOB, "run"],
            configuration,
        )
        channel.answer(Answer(Word.STARTED))
        try:
            return self._watch_the_job(runner, vm, channel)
        finally:
            runner.kill()
            runner.wait()

    def _in_guest(self, vm: str, task: str, given: bytes = b"") -> bytes:
        return self._tart.execute(
            vm, [GUEST_PYTHON, "-I", _GUEST_JOB, task], given
        )

    def _require_a_start_check_that_refuses(self, vm: str) -> None:
        if self._in_guest(vm, "rehearse-refusal").strip() != b"refused":
            raise RefusedError(Reason.START_CHECK_IS_OPEN)

    def _watch_the_job(
        self, runner: subprocess.Popen[bytes], vm: RunningVm, channel: Channel
    ) -> Answer:
        deadline = time.monotonic() + self.timing.job_limit
        while True:
            if vm.watch.reason:
                return Answer(Word.ENDED, vm.watch.reason)
            if vm.process.poll() is not None:
                return Answer(Word.ENDED, Reason.VM_FAILED)
            if runner.poll() is not None:
                failed = runner.returncode != 0
                reason = Reason.VM_FAILED if failed else Reason.NONE
                return Answer(Word.ENDED, reason)
            if channel.is_closed():
                return Answer(Word.ENDED, Reason.CLIENT_LEFT)
            if time.monotonic() > deadline:
                return Answer(Word.ENDED, Reason.TOO_LONG)
            time.sleep(min(1, self.timing.look_every))

    def _probe_until_the_client_leaves(
        self, vm: RunningVm, channel: Channel
    ) -> Answer:
        while True:
            if vm.watch.reason:
                return Answer(Word.ENDED, vm.watch.reason)
            if channel.is_closed():
                return Answer(Word.ENDED, Reason.CLIENT_LEFT)
            if not channel.has_input(min(1, self.timing.look_every)):
                continue
            try:
                program = probe_program(channel.read_line(_REQUEST_SECONDS))
            except ValueError, ChannelError:
                return Answer(Word.ENDED, Reason.BAD_REQUEST)
            answer = self._tart.execute(
                vm.name, [GUEST_PYTHON, "-I", "-"], program, _PROBE_SECONDS
            )
            channel.send_line(answer.strip().replace(b"\n", b" "))

    def _report(self, request: ReportRequest) -> dict[str, object]:
        image = ImageRecord.read(self.layout.image_record)
        return {
            "commit": self.layout.commit.read_text().strip()
            if self.layout.commit.exists()
            else None,
            "image": image.sum if image else None,
            "vms": [
                {"name": vm.name, "running": vm.is_running}
                for vm in self._tart.vms()
            ],
            "account": account_facts(self.layout, request.planted),
        }


def _can_read(path: str) -> bool:
    try:
        with Path(path).open("rb") as file:
            file.read(1)
    except OSError:
        return False
    return True


def _can_write_in(folder: Path) -> bool:
    attempt = folder / f".write-{os.getpid()}"
    try:
        attempt.touch(exist_ok=False)
    except OSError:
        return False
    attempt.unlink()
    return True


def _may_use_sudo() -> bool:
    return (
        subprocess.run(
            ["/usr/bin/sudo", "-n", "/usr/bin/true"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            check=False,
        ).returncode
        == 0
    )


def account_facts(layout: Layout, planted: str | None) -> dict[str, object]:
    home = Path(pwd.getpwuid(os.getuid()).pw_dir)
    return {
        "reads the planted file": _can_read(planted) if planted else None,
        "changes the program": any(
            _can_write_in(folder)
            for folder in (layout.root, layout.programs, layout.commit.parent)
        ),
        "uses sudo": _may_use_sudo(),
        "writes to its volume": _can_write_in(layout.volume),
        "has VMs in its home": (home / ".tart").exists(),
    }


def serve(
    keeper: Keeper, address: Path, maintainer: int, stop: threading.Event
) -> None:
    keeper.clean_up()
    address.unlink(missing_ok=True)
    with socket.socket(socket.AF_UNIX) as listener:
        listener.bind(str(address))
        # Every account may knock; the check of the peer below decides.
        address.chmod(0o666)
        listener.listen()
        listener.settimeout(0.5)
        while not stop.is_set():
            try:
                connection, _ = listener.accept()
            except TimeoutError:
                continue
            if peer_of(connection) != maintainer:
                connection.close()
                continue
            threading.Thread(
                target=keeper.answer_one,
                args=(Channel(connection),),
                daemon=True,
            ).start()
    address.unlink(missing_ok=True)
