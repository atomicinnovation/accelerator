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
from .keeper import DISK, GIGABYTE, LEAST_FREE_BYTES
from .layout import GUEST_PYTHON, Layout
from .network_watch import RefusedError, Timing, watched_network
from .pins import Pin, pinned
from .start_hook import hook_text
from .tart import BASE, IMAGE, Tart, TartError

BASE_VM = f"{BASE}macos-26"
RESOLVERS = ["9.9.9.9", "1.1.1.1"]
_APPLES_PYTHON = "/usr/bin/python3"
_DISK_GIGABYTES = 50
_LEAST_FREE_FOR_A_NEW_BASE = 100 * GIGABYTE
_SET_UP_SECONDS = 2 * 60 * 60
_SHUT_DOWN_SECONDS = 180
_PACKAGE = Path(__file__).parent
_NEEDS_THE_BUILD_TOOLING = "commands.py"


class ImageError(Exception):
    pass


def package_modules() -> dict[str, str]:
    return {
        module.name: module.read_text()
        for pattern in ("*.py", "*.toml")
        for module in sorted(_PACKAGE.glob(pattern))
        if module.name != _NEEDS_THE_BUILD_TOOLING
    }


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
        self.timing = timing or Timing()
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

    def _refuse_a_poor_moment(self, least_free: int = LEAST_FREE_BYTES) -> None:
        if not self._host.on_mains_power():
            raise ImageError("the Mac is on battery: connect the power")
        if self._host.free_bytes(DISK) < least_free:
            raise ImageError(
                f"less than {least_free // GIGABYTE} GB of disk is free"
            )

    def _noted_images(self) -> set[str]:
        records = (
            ImageRecord.read(self._layout.image_record),
            ImageRecord.read(self._layout.old_image_record),
        )
        return {record.name for record in records if record is not None}

    def _end_what_was_left(self) -> None:
        noted = self._noted_images()
        for vm in self._tart.vms():
            if vm.name.startswith(IMAGE) and vm.name not in noted:
                self._tart.remove(vm.name)
            elif vm.name.startswith((BASE, IMAGE)) and vm.is_running:
                self._tart.halt(vm.name)

    @contextmanager
    def _running(
        self, name: str, *, window: bool = False
    ) -> Iterator[subprocess.Popen[bytes]]:
        try:
            network, watch = watched_network(
                self._host, self.timing, lambda: self._tart.halt(name)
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

    def base_is_begun(self) -> bool:
        return BASE_VM in self._names()

    def make_the_base(self) -> None:
        self._end_what_was_left()
        is_begun = self.base_is_begun()
        self._refuse_a_poor_moment(
            LEAST_FREE_BYTES if is_begun else _LEAST_FREE_FOR_A_NEW_BASE
        )
        if not is_begun:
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
        if not self.base_is_begun():
            raise ImageError("there is no base VM")
        self._end_what_was_left()
        try:
            with self._running(BASE_VM) as process:
                self._tart.wait_until_running(BASE_VM, self.timing.answer_limit)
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
            process.wait(min(_SHUT_DOWN_SECONDS, self.timing.answer_limit))
        except subprocess.TimeoutExpired:
            raise ImageError(f"{name} did not shut down") from None

    def _record(self, path: Path, name: str) -> ImageRecord:
        whole = sum_of_vm(self._layout.disk_of(name))
        if whole is None:
            raise ImageError(f"{name} lacks a part that each start reads")
        record = ImageRecord(
            name=name,
            sum=whole,
            made=self._now(),
            commit=self._commit(),
        )
        fresh = path.with_name(f"{path.name}.new")
        fresh.write_text(record.to_json())
        fresh.chmod(0o644)
        os.replace(fresh, path)  # noqa: PTH105
        return record

    def preparation(self) -> dict[str, object]:
        python, runner = pinned("python"), pinned("runner")
        return {
            "resolvers": RESOLVERS,
            "python": [python.url, python.sha256],
            "runner": [runner.url, runner.sha256],
            "files": {
                "job.py": (_PACKAGE / "guest/job.py").read_text(),
                "hook.sh": hook_text(Path("/opt/ci-guest"), GUEST_PYTHON),
            },
            "package": package_modules(),
        }

    def build(self) -> ImageRecord:
        self._refuse_a_poor_moment()
        base = ImageRecord.read(self._layout.base_record)
        if base is None or base.name not in self._names():
            raise ImageError(
                "there is no base: run /opt/ci-vm/make-base-image first"
            )
        self._end_what_was_left()
        name = f"{IMAGE}{self._now():%Y%m%d-%H%M}"
        try:
            self._tart.clone(base.name, name)
            self._tart.give_a_jobs_size(name)
            with self._running(name) as process:
                self._tart.wait_until_running(name, self.timing.answer_limit)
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
        noted = self._noted_images()
        for name in self._names():
            if name.startswith(IMAGE) and name not in noted:
                self._tart.remove(name)
        self._delete_the_downloads()

    def _delete_the_downloads(self) -> None:
        if self._downloads.is_dir():
            for download in self._downloads.iterdir():
                download.unlink()

    def delete_all(self) -> None:
        for record in (
            self._layout.image_record,
            self._layout.base_record,
            self._layout.old_image_record,
            self._layout.old_base_record,
        ):
            record.unlink(missing_ok=True)
        for name in self._names():
            self._tart.remove(name)
        self.prune()
