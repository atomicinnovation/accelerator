import contextlib
import os
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from tasks.shared import paths
from tasks.shared.files import WriteAt, atomic_write_at
from tasks.shared.locking import (
    TakeLock,
    UnsupportedFlockError,
    held_shared_flock,
)

PLACEHOLDER = "<!-- accelerator lint stub — not a real build -->\n"
_INDEX = "index.html"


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


def _holds_non_empty_file(directory: int, name: str) -> bool:
    try:
        return os.stat(name, dir_fd=directory).st_size > 0
    except FileNotFoundError:
        return False


FRONTEND_DIST = FrontendDist.of_checkout()
