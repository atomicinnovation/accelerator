import contextlib
import errno
import os
import shutil
import sys
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

from tasks.shared import paths
from tasks.shared.build_stamp import stamped_build
from tasks.shared.directory_exchange import DirectoryExchange, Exchange
from tasks.shared.files import WriteAt, atomic_write_at
from tasks.shared.locking import (
    TakeLock,
    UnsupportedFlockError,
    held_exclusive_flock,
    held_shared_flock,
)

PLACEHOLDER = "<!-- accelerator lint stub — not a real build -->\n"
STAMP_NAME = paths.FRONTEND_BUILD_STAMP.name
_INDEX = "index.html"


class IncompleteStagedBuildError(Exception):
    pass


@dataclass(frozen=True)
class FrontendDist:
    live: Path
    exchange_lock: Path
    publish_lock: Path

    @property
    def swap(self) -> Path:
        return self.live.with_name(f"{self.live.name}.swap")

    @classmethod
    def of_checkout(cls) -> FrontendDist:
        return cls(
            live=paths.FRONTEND_DIST_DIR,
            exchange_lock=paths.FRONTEND_DIST_EXCHANGE_LOCK,
            publish_lock=paths.FRONTEND_DIST_PUBLISH_LOCK,
        )

    def ensure_placeholder(self, *, write: WriteAt = atomic_write_at) -> None:
        self.live.mkdir(parents=True, exist_ok=True)
        live_handle = os.open(self.live, os.O_RDONLY | os.O_DIRECTORY)
        try:
            if not _holds_non_empty_file(live_handle, _INDEX):
                write(live_handle, _INDEX, PLACEHOLDER)
        finally:
            os.close(live_handle)

    @contextlib.contextmanager
    def held_for_compiling(
        self, *, take_shared_lock: TakeLock = held_shared_flock
    ) -> Iterator[None]:
        with contextlib.ExitStack() as held:
            try:
                held.enter_context(take_shared_lock(self.exchange_lock))
            except UnsupportedFlockError as unsupported:
                print(
                    f"warning: compiling without the frontend dist's "
                    f"exchange lock: {unsupported}",
                    file=sys.stderr,
                )
            yield

    def publish(
        self,
        build_into: Callable[[Path], object],
        *,
        exchange: Exchange | None = None,
        create_live: Callable[[Path], None] = os.mkdir,
        take_exclusive_lock: TakeLock = held_exclusive_flock,
    ) -> None:
        exchange = exchange or DirectoryExchange.of_this_platform()
        with take_exclusive_lock(
            self.publish_lock, on_wait=self._announce_publish_wait
        ):
            self._discard_staged_output()
            try:
                stamped_build(
                    self.swap / STAMP_NAME, lambda: build_into(self.swap)
                )
                self._ensure_a_build_was_staged()
                with take_exclusive_lock(
                    self.exchange_lock, on_wait=self._announce_exchange_wait
                ):
                    self._exchange_into_live(exchange, create_live)
            except BaseException:
                self._discard_staged_output()
                raise

    def _exchange_into_live(
        self, exchange: Exchange, create_live: Callable[[Path], None]
    ) -> None:
        created_live = self._ensure_live_exists(create_live)
        try:
            exchange(self.swap, self.live)
        except BaseException:
            if created_live:
                _remove_if_empty(self.live)
            raise

    def _ensure_a_build_was_staged(self) -> None:
        staged_index = self.swap / _INDEX
        if not staged_index.is_file() or staged_index.stat().st_size == 0:
            raise IncompleteStagedBuildError(
                f"build:frontend: the build left no non-empty {staged_index}; "
                f"refusing to publish it into {self.live}"
            )

    def _announce_publish_wait(self) -> None:
        print(
            f"build:frontend: another build:frontend in this checkout is "
            f"publishing; waiting for it to release {self.publish_lock}",
            file=sys.stderr,
            flush=True,
        )

    def _announce_exchange_wait(self) -> None:
        print(
            f"build:frontend: waiting for stub-gated tasks to release "
            f"{self.exchange_lock} before swapping the new build into "
            f"{self.live}; the wait has no time limit, so if it does not "
            f"end, stop the other mise run in this checkout",
            file=sys.stderr,
            flush=True,
        )

    def _discard_staged_output(self) -> None:
        shutil.rmtree(self.swap, ignore_errors=True)

    def _ensure_live_exists(self, create_live: Callable[[Path], None]) -> bool:
        try:
            create_live(self.live)
        except FileExistsError:
            return False
        return True


_LEFT_IN_PLACE = frozenset({errno.ENOTEMPTY, errno.EEXIST, errno.ENOENT})


def _remove_if_empty(directory: Path) -> None:
    try:
        directory.rmdir()
    except OSError as refusal:
        if refusal.errno not in _LEFT_IN_PLACE:
            raise


def _holds_non_empty_file(directory: int, name: str) -> bool:
    try:
        return os.stat(name, dir_fd=directory).st_size > 0
    except FileNotFoundError:
        return False


FRONTEND_DIST = FrontendDist.of_checkout()
