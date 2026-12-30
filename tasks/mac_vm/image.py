import json
import os
import subprocess
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from .fetching import Opener, fetch_one, open_address
from .guest_programs import program_with
from .host_state import Host
from .image_record import ImageRecord, sum_of_vm
from .keeper import DISK, LEAST_FREE_BYTES
from .layout import GUEST_PYTHON, Layout
from .network_watch import RefusedError, Timing, watched_network
from .pins import Pin, pinned
from .start_hook import hook_text
from .tart import BASE, IMAGE, Tart, TartError

BASE_VM = f"{BASE}macos-26"
RESOLVERS = ["9.9.9.9", "1.1.1.1"]
_APPLES_PYTHON = "/usr/bin/python3"
_DISK_GIGABYTES = 50
_SET_UP_SECONDS = 2 * 60 * 60
_SHUT_DOWN_SECONDS = 180
_PACKAGE = Path(__file__).parent
_NEEDS_THE_BUILD_TOOLING = "commands.py"


class ImageError(Exception):
    pass


class Images:
    def __init__(
        self,
        layout: Layout,
        tart: Tart,
        host: Host,
        *,
        timing: Timing | None = None,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        macos: Pin | None = None,
        opener: Opener = open_address,
    ) -> None:
        self._layout = layout
        self._tart = tart
        self._host = host
        self._timing = timing or Timing()
        self._now = now
        self.macos = macos or pinned("macos")
        self._opener = opener

    @property
    def _downloads(self) -> Path:
        return self._layout.volume / "downloads"

    def _commit(self) -> str:
        return self._layout.commit.read_text().strip()

    def _names(self) -> set[str]:
        return {vm.name for vm in self._tart.vms()}

    def _refuse_a_poor_moment(self) -> None:
        if not self._host.on_mains_power():
            raise ImageError("the Mac is on battery: connect the power")
        if self._host.free_bytes(DISK) < LEAST_FREE_BYTES:
            raise ImageError("less than 50 GB of disk is free")

    @contextmanager
    def _running(
        self, name: str, *, window: bool = False
    ) -> Iterator[subprocess.Popen[bytes]]:
        try:
            network, watch = watched_network(
                self._host, self._timing, lambda: self._tart.halt(name)
            )
        except RefusedError as error:
            raise ImageError(error.reason.value) from None
        with (
            self._tart.started(name, network, window=window) as process,
            watch.watching(),
        ):
            yield process
        if watch.reason:
            raise ImageError(watch.reason.value)

    def make_the_base(self) -> None:
        self._refuse_a_poor_moment()
        if BASE_VM not in self._names():
            self._tart.create(BASE_VM, self._apples_image(), _DISK_GIGABYTES)
            self._tart.give_a_jobs_size(BASE_VM)
        with self._running(BASE_VM, window=True) as window:
            window.wait()

    def _apples_image(self) -> Path:
        self._downloads.mkdir(exist_ok=True)
        image = self._downloads / f"macos-{self.macos.version}.ipsw"
        if not image.exists():
            for unfinished in self._downloads.glob("*.unchecked"):
                unfinished.unlink()
            fetch_one(self.macos, image, self._opener)
        return image

    def accept_the_base(self) -> None:
        if BASE_VM not in self._names():
            raise ImageError("there is no base VM")
        try:
            with self._running(BASE_VM) as process:
                self._tart.wait_until_running(
                    BASE_VM, self._timing.answer_limit
                )
                self._shut_down(BASE_VM, process)
        except TartError:
            raise ImageError(
                "the guest agent in the base does not answer"
            ) from None
        self._record(self._layout.base_record, BASE_VM)
        self._delete_the_downloads()

    def _shut_down(self, name: str, process: subprocess.Popen[bytes]) -> None:
        self._tart.execute(name, ["/sbin/shutdown", "-h", "now"])
        try:
            process.wait(min(_SHUT_DOWN_SECONDS, self._timing.answer_limit))
        except subprocess.TimeoutExpired:
            return

    def _record(self, path: Path, name: str) -> ImageRecord:
        record = ImageRecord(
            name=name,
            sum=sum_of_vm(self._layout.disk_of(name)),
            made=self._now(),
            commit=self._commit(),
        )
        fresh = path.with_name(f"{path.name}.new")
        fresh.write_text(record.to_json())
        fresh.chmod(0o644)
        os.replace(fresh, path)  # noqa: PTH105
        return record

    def preparation(self) -> dict[str, object]:
        package = {
            str(module.relative_to(_PACKAGE)): module.read_text()
            for pattern in ("*.py", "*.toml")
            for module in sorted(_PACKAGE.glob(pattern))
            if module.name != _NEEDS_THE_BUILD_TOOLING
        }
        python, runner = pinned("python"), pinned("runner")
        return {
            "resolvers": RESOLVERS,
            "python": [python.url, python.sha256],
            "runner": [runner.url, runner.sha256],
            "files": {
                "job.py": (_PACKAGE / "guest/job.py").read_text(),
                "hook.sh": hook_text(Path("/opt/ci-guest"), GUEST_PYTHON),
            },
            "package": package,
        }

    def build(self) -> ImageRecord:
        self._refuse_a_poor_moment()
        base = ImageRecord.read(self._layout.base_record)
        if base is None or base.name not in self._names():
            raise ImageError("there is no base: run /opt/ci-vm/u5 first")
        name = f"{IMAGE}{self._now():%Y%m%d-%H%M}"
        try:
            self._tart.clone(base.name, name)
            self._tart.give_a_jobs_size(name)
            with self._running(name) as process:
                self._tart.wait_until_running(name, self._timing.answer_limit)
                answer = self._tart.execute(
                    name,
                    [_APPLES_PYTHON, "-I", "-"],
                    program_with("prepare.py", self.preparation()),
                    _SET_UP_SECONDS,
                )
                self._shut_down(name, process)
            if json.loads(answer).get("updated") is False:
                print(
                    "Apple's updates were not installed. If macOS itself has "
                    "a new minor version, install it in the base by hand."
                )
            return self._record(self._layout.image_record, name)
        except TartError, ValueError:
            self._tart.remove(name)
            raise ImageError("the set-up of the image failed") from None
        except ImageError:
            self._tart.remove(name)
            raise

    def prune(self) -> None:
        current = ImageRecord.read(self._layout.image_record)
        for name in self._names():
            if name.startswith(IMAGE) and (
                current is None or name != current.name
            ):
                self._tart.remove(name)
        self._delete_the_downloads()

    def _delete_the_downloads(self) -> None:
        if self._downloads.is_dir():
            for download in self._downloads.iterdir():
                download.unlink()

    def delete_all(self) -> None:
        self._layout.image_record.unlink(missing_ok=True)
        self._layout.base_record.unlink(missing_ok=True)
        for name in self._names():
            self._tart.remove(name)
        self.prune()
