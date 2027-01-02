import fcntl
import json
import os
import pwd
import socket
import subprocess
import threading
import time
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from .allowed import MOST_JOB_VMS
from .channel import Answer, Channel, ChannelError, Reason, Word, peer_of
from .guest_programs import probe_program
from .host_state import Host
from .image_record import ImageRecord, sum_of_vm
from .layout import GUEST_PYTHON, Layout
from .network_rules import (
    ClosedNetwork,
    Network,
    OpenedNetwork,
)
from .network_watch import (
    NetworkWatch,
    RefusedError,
    Timing,
    watched_network,
)
from .requests import (
    BadRequestError,
    JobRequest,
    ReportRequest,
    TestCopyRequest,
    request_in,
)
from .tart import JOB, TEST, NoNetworkError, Tart, TartError

DISK = Path("/")
GIGABYTE = 10**9
LEAST_FREE_BYTES = 50 * GIGABYTE
_LEAST_FREE_WHILE_A_VM_RUNS = 20 * GIGABYTE
SECONDS_TO_STOP = 90
TART_REFUSES_THE_SWITCH = 64
MOST_VMS = 2
_GETTING_OLD = timedelta(days=45)
_TOO_OLD = timedelta(days=60)
_GUEST_JOB = "/opt/ci-guest/job.py"
_REQUEST_SECONDS = 10
_PROBE_SECONDS = 300
FINISH = b"finish"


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


def _stay_awake_while(process: int) -> None:
    subprocess.Popen(
        ["/usr/bin/caffeinate", "-i", "-s", "-w", str(process)],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _seconds_with_sleep() -> float:
    # The usual monotonic clock of Python stands still while a Mac sleeps.
    return time.clock_gettime(time.CLOCK_MONOTONIC)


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
        self._stayed: set[str] = set()
        self._stopping = threading.Event()
        self._processes: dict[str, int] = {}
        self.clock = _seconds_with_sleep

    def clean_up(self) -> None:
        left = [
            vm.name
            for vm in self._tart.vms()
            if vm.name.startswith((JOB, TEST)) and not self._is_deleted(vm.name)
        ]
        if left:
            raise TartError(f"these cannot be deleted: {', '.join(left)}")

    def finish(self, served: Sequence[threading.Thread]) -> None:
        self._stopping.set()
        deadline = self.clock() + SECONDS_TO_STOP
        while self.clock() < deadline and any(t.is_alive() for t in served):
            for vm in tuple(self._processes):
                self._tart.halt(vm)
            for thread in served:
                thread.join(0.1)
        self.clean_up()

    def _is_deleted(self, vm: str, tries: int | None = None) -> bool:
        try:
            self._tart.remove(vm, tries)
        except TartError:
            return False
        return True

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
                self._try_to_answer(channel, last)
                self._note(request.vm, last)

    def _note(self, vm: str, answer: Answer) -> None:
        # A full volume must not cost more than a line.
        with suppress(OSError):
            self._log.record(self._now(), vm, answer)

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
                if channel.is_closed():
                    return Answer(Word.ENDED, Reason.CLIENT_LEFT)
                return self._run(request, image, warning, channel)
        except RefusedError as error:
            return Answer(Word.REFUSED, error.reason)
        except TartError:
            return Answer(Word.REFUSED, Reason.VM_FAILED)
        except ChannelError:
            return Answer(Word.ENDED, Reason.CLIENT_LEFT)
        except Exception:  # noqa: BLE001
            return Answer(Word.ENDED, Reason.KEEPER_FAILED)

    def _refuse_after_a_stop(self) -> None:
        if self._stopping.is_set():
            raise RefusedError(Reason.KEEPER_STOPPED)

    def _delete_what_stayed(self) -> None:
        for vm in tuple(self._stayed):
            if self._is_deleted(vm, tries=1):
                with self._places:
                    self._stayed.discard(vm)
                    self._taken.discard(vm)

    @contextmanager
    def _place(self, vm: str) -> Iterator[None]:
        self._delete_what_stayed()
        with self._places:
            self._refuse_after_a_stop()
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
                if vm not in self._stayed:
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
        if self._host.free_bytes(DISK) < LEAST_FREE_BYTES:
            raise RefusedError(Reason.DISK_IS_LOW)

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
        self._refuse_after_a_stop()
        network, watch = watched_network(
            self._host, self.timing, lambda: self._tart.halt(request.vm)
        )
        try:
            self._tart.clone(image.name, request.vm)
            self._tart.give_a_jobs_size(request.vm)
            with (
                self._started(request, network) as process,
                watch.watching(),
            ):
                self._stay_awake(process.pid)
                self._processes[request.vm] = process.pid
                vm = RunningVm(request.vm, process, watch)
                return self._use(request, vm, warning, channel)
        except (TartError, RefusedError) as error:
            if watch.reason:
                return Answer(Word.ENDED, watch.reason)
            if self._stopping.is_set():
                return Answer(Word.ENDED, Reason.KEEPER_STOPPED)
            if isinstance(error, RefusedError):
                raise
            has_no_network = isinstance(error, NoNetworkError)
            return Answer(
                Word.ENDED,
                Reason.VM_HAS_NO_NETWORK
                if has_no_network
                else Reason.VM_FAILED,
            )
        finally:
            self._processes.pop(request.vm, None)
            if not self._is_deleted(request.vm):
                self._stayed.add(request.vm)
                self._note(request.vm, Answer(Word.ENDED, Reason.VM_STAYED))

    @contextmanager
    def _started(
        self, request: JobRequest | TestCopyRequest, network: ClosedNetwork
    ) -> Iterator[subprocess.Popen[bytes]]:
        device = getattr(request, "device", None)
        with self._tart.started(
            request.vm, self._network_for(request, network), device=device
        ) as process:
            try:
                yield process
            except TartError:
                if device and process.poll() == TART_REFUSES_THE_SWITCH:
                    raise RefusedError(Reason.DEVICE_IS_IMPOSSIBLE) from None
                raise

    def _use(
        self,
        request: JobRequest | TestCopyRequest,
        vm: RunningVm,
        warning: Reason,
        channel: Channel,
    ) -> Answer:
        self._tart.wait_until_running(
            vm.name, self.timing.answer_limit, vm.process
        )
        self._tart.wait_until_online(
            vm.name, self.timing.network_limit, vm.process
        )
        if isinstance(request, TestCopyRequest):
            deadline = self.clock() + (request.limit or self.timing.job_limit)
            channel.answer(Answer(Word.READY, warning))
            return self._probe_until_the_client_leaves(vm, channel, deadline)
        self._require_a_start_check_that_refuses(vm.name)
        self._in_guest(vm.name, "choose", request.chosen())
        channel.answer(Answer(Word.READY, warning))
        try:
            configuration = channel.read_configuration(
                self.timing.configuration_limit
            )
        except ChannelError:
            return Answer(Word.ENDED, Reason.NO_CONFIGURATION)
        deadline = self.clock() + self.timing.job_limit
        runner = self._tart.begin_in_guest(
            vm.name,
            [GUEST_PYTHON, "-I", _GUEST_JOB, "run"],
            configuration,
        )
        channel.answer(Answer(Word.STARTED))
        try:
            return self._watch_the_job(runner, vm, channel, deadline)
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

    def _reason_to_end(self, vm: RunningVm) -> Reason | None:
        # Whoever stops a VM names the cause first, so the end is read first.
        has_ended = vm.process.poll() is not None
        if vm.watch.reason:
            return vm.watch.reason
        if self._stopping.is_set():
            return Reason.KEEPER_STOPPED
        if has_ended:
            return Reason.VM_FAILED
        if self._host.free_bytes(DISK) < _LEAST_FREE_WHILE_A_VM_RUNS:
            return Reason.DISK_RAN_LOW
        return None

    def _watch_the_job(
        self,
        runner: subprocess.Popen[bytes],
        vm: RunningVm,
        channel: Channel,
        deadline: float,
    ) -> Answer:
        while True:
            result = runner.poll()
            if reason := self._reason_to_end(vm):
                return Answer(Word.ENDED, reason)
            if result is not None:
                reason = Reason.VM_FAILED if result else Reason.NONE
                return Answer(Word.ENDED, reason)
            if channel.is_closed():
                return Answer(Word.ENDED, Reason.CLIENT_LEFT)
            if self.clock() > deadline:
                return Answer(Word.ENDED, Reason.TOO_LONG)
            time.sleep(min(1, self.timing.look_every))

    def _probe_until_the_client_leaves(
        self, vm: RunningVm, channel: Channel, deadline: float
    ) -> Answer:
        while True:
            if self.clock() > deadline:
                return Answer(Word.ENDED, Reason.TOO_LONG)
            if reason := self._reason_to_end(vm):
                return Answer(Word.ENDED, reason)
            if channel.is_closed():
                return Answer(Word.ENDED, Reason.CLIENT_LEFT)
            if not channel.has_input(min(1, self.timing.look_every)):
                continue
            try:
                line = channel.read_line(_REQUEST_SECONDS)
                if line == FINISH:
                    return Answer(Word.ENDED)
                program = probe_program(line)
            except ValueError, ChannelError:
                return Answer(Word.ENDED, Reason.BAD_REQUEST)
            answer = self._tart.execute(
                vm.name, [GUEST_PYTHON, "-I", "-"], program, _PROBE_SECONDS
            )
            channel.send_line(answer.strip().replace(b"\n", b" "))

    def _places_taken(self) -> list[str]:
        """Name each VM that is there, or that may still be made."""
        with self._places:
            return sorted(self._taken)

    def _report(self, request: ReportRequest) -> dict[str, object]:
        image = ImageRecord.read(self.layout.image_record)
        return {
            "commit": self.layout.commit.read_text().strip()
            if self.layout.commit.exists()
            else None,
            "image": image.sum if image else None,
            "places": self._places_taken(),
            "vms": [
                {
                    "name": vm.name,
                    "running": vm.is_running,
                    "listens": _listens(self._processes.get(vm.name)),
                    "sockets": sorted(
                        socket.name
                        for socket in self.layout.disk_of(vm.name).glob(
                            "*.sock"
                        )
                    ),
                }
                for vm in self._tart.vms()
            ],
            "account": account_facts(self.layout, request.planted)
            if request.planted
            else None,
            "sums": self._sums(image) if request.with_sums and image else None,
        }

    def _sums(self, image: ImageRecord) -> dict[str, str | None]:
        copies = [name for name in self._processes if name.startswith(TEST)]
        return {
            "recorded": image.sum,
            "now": sum_of_vm(self.layout.disk_of(image.name)),
            "used copy": sum_of_vm(self.layout.disk_of(copies[0]))
            if copies
            else None,
        }


def _listens(process: int | None) -> bool:
    if process is None:
        return False
    found = subprocess.run(
        [
            "/usr/sbin/lsof",
            "-nP",
            "-a",
            "-p",
            str(process),
            "-iTCP",
            "-sTCP:LISTEN",
        ],
        capture_output=True,
        check=False,
    )
    return bool(found.stdout)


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


def may_use_sudo() -> bool:
    return (
        subprocess.run(
            ["/usr/bin/sudo", "-n", "/usr/bin/true"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            check=False,
        ).returncode
        == 0
    )


def _own_home() -> Path:
    return Path(pwd.getpwuid(os.getuid()).pw_dir)


def account_facts(
    layout: Layout,
    planted: str,
    home: Path | None = None,
    uses_sudo: Callable[[], bool] = may_use_sudo,
) -> dict[str, bool]:
    return {
        "reads the planted file": _can_read(planted),
        "changes the program": any(
            _can_write_in(folder)
            for folder in (layout.root, layout.programs, layout.commit.parent)
        ),
        "uses sudo": uses_sudo(),
        "writes to its volume": _can_write_in(layout.volume),
        "has VMs in its home": ((home or _own_home()) / ".tart").exists(),
    }


@contextmanager
def _only_one_keeper(path: Path) -> Iterator[None]:
    with path.open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise TartError("another keeper runs already") from None
        yield


def serve(
    keeper: Keeper, address: Path, maintainer: int, stop: threading.Event
) -> None:
    with _only_one_keeper(address.with_name("keeper.lock")):
        keeper.clean_up()
        served: list[threading.Thread] = []
        try:
            _listen(keeper, address, maintainer, stop, served)
        finally:
            address.unlink(missing_ok=True)
            keeper.finish(served)


def _listen(
    keeper: Keeper,
    address: Path,
    maintainer: int,
    stop: threading.Event,
    served: list[threading.Thread],
) -> None:
    fresh = address.with_name("new.sock")
    fresh.unlink(missing_ok=True)
    with socket.socket(socket.AF_UNIX) as listener:
        listener.bind(str(fresh))
        # Every account may knock; the check of the peer below decides.
        fresh.chmod(0o666)
        listener.listen()
        fresh.replace(address)
        listener.settimeout(0.5)
        while not stop.is_set():
            try:
                connection, _ = listener.accept()
            except TimeoutError:
                continue
            if peer_of(connection) != maintainer:
                connection.close()
                continue
            thread = threading.Thread(
                target=keeper.answer_one,
                args=(Channel(connection),),
                daemon=True,
            )
            thread.start()
            served[:] = [one for one in served if one.is_alive()] + [thread]
