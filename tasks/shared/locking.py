"""Per-path advisory locks, held through ``fcntl.flock``.

``workspace_lock`` never waits: it reports whether it took the lock, and a
``mkdir``-with-recorded-owner fallback covers the rare filesystem where
``flock`` is unavailable, reclaiming a stale lock left by a SIGKILLed holder.

``held_shared_flock`` and ``held_exclusive_flock`` wait for the lock and hold
it for their body. A ``mkdir`` lock cannot be shared, so they have no
fallback: where ``flock`` is unavailable they raise ``UnsupportedFlockError``.
Every ``flock`` is released when its holder dies.
"""

import contextlib
import enum
import errno
import json
import os
import shutil
import uuid
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager
from pathlib import Path
from types import ModuleType
from typing import Protocol

import psutil

from tasks.shared.processes import START_TIME_TOLERANCE, pid_identity_matches


def _try_import_fcntl() -> ModuleType | None:
    try:
        import fcntl
    except ImportError:
        return None
    return fcntl


@contextlib.contextmanager
def workspace_lock(path: Path | str) -> Iterator[bool]:
    """Non-blocking lock over ``path``; yields whether it was acquired.

    Primary path is ``fcntl.flock(LOCK_EX | LOCK_NB)`` on a held fd (available
    on macOS and Linux, auto-released if the holder dies). A ``mkdir``-with-
    recorded-owner fallback fires only when ``flock`` is unavailable on the
    filesystem (raises ``OSError``) or the module is absent.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fcntl = _try_import_fcntl()
    if fcntl is None:
        with _mkdir_lock(path) as acquired:
            yield acquired
        return

    fd = os.open(str(path), os.O_CREAT | os.O_RDWR, 0o600)
    try:
        try:
            acquired = try_exclusive_flock(fd)
        except OSError:
            # flock unsupported on this filesystem — fall back to mkdir.
            os.close(fd)
            fd = None
            with _mkdir_lock(path) as acquired:
                yield acquired
            return
        if not acquired:
            yield False
            return
        try:
            yield True
        finally:
            with contextlib.suppress(OSError):
                fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        if fd is not None:
            os.close(fd)


class UnsupportedFlockError(OSError):
    pass


class TakeLock(Protocol):
    def __call__(
        self, path: Path, *, on_wait: Callable[[], None] = ...
    ) -> AbstractContextManager[None]: ...


type FlockCall = Callable[[int, int], None]

_FLOCK_UNSUPPORTED_ERRNOS = frozenset(
    {errno.ENOLCK, errno.ENOTSUP, errno.EOPNOTSUPP}
)
_FLOCK_PREREQUISITE = "the build needs flock on a local filesystem"


class _Mode(enum.Enum):
    SHARED = enum.auto()
    EXCLUSIVE = enum.auto()

    def operation(self, fcntl: ModuleType) -> int:
        return fcntl.LOCK_SH if self is _Mode.SHARED else fcntl.LOCK_EX


def _nothing() -> None:
    pass


def _system_flock(fd: int, operation: int) -> None:
    import fcntl

    fcntl.flock(fd, operation)


@contextlib.contextmanager
def held_shared_flock(
    path: Path,
    *,
    on_wait: Callable[[], None] = _nothing,
    flock: FlockCall = _system_flock,
) -> Iterator[None]:
    with _held_flock(path, _Mode.SHARED, on_wait=on_wait, flock=flock):
        yield


@contextlib.contextmanager
def held_exclusive_flock(
    path: Path,
    *,
    on_wait: Callable[[], None] = _nothing,
    flock: FlockCall = _system_flock,
) -> Iterator[None]:
    with _held_flock(path, _Mode.EXCLUSIVE, on_wait=on_wait, flock=flock):
        yield


@contextlib.contextmanager
def _held_flock(
    path: Path,
    mode: _Mode,
    *,
    on_wait: Callable[[], None],
    flock: FlockCall,
) -> Iterator[None]:
    fcntl = _try_import_fcntl()
    if fcntl is None:
        raise UnsupportedFlockError(
            f"cannot lock {path}: this Python has no fcntl module; "
            f"{_FLOCK_PREREQUISITE}"
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        try:
            _flock_naming_no_support(
                flock, fd, mode.operation(fcntl) | fcntl.LOCK_NB, path
            )
        except BlockingIOError:
            on_wait()
            _flock_naming_no_support(flock, fd, mode.operation(fcntl), path)
        yield
    finally:
        os.close(fd)


def _flock_naming_no_support(
    flock: FlockCall, fd: int, operation: int, path: Path
) -> None:
    try:
        flock(fd, operation)
    except OSError as failure:
        code = failure.errno
        if code is None or code not in _FLOCK_UNSUPPORTED_ERRNOS:
            raise
        raise UnsupportedFlockError(
            code,
            f"cannot lock {path}: flock failed with {errno.errorcode[code]} "
            f"({os.strerror(code)}); {_FLOCK_PREREQUISITE}",
        ) from failure


def try_exclusive_flock(fd: int) -> bool:
    """Take an exclusive ``flock`` on ``fd`` without waiting.

    Returns whether it was taken; any failure other than another holder
    raises ``OSError``.
    """
    import fcntl

    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return False
    return True


@contextlib.contextmanager
def _mkdir_lock(path: Path) -> Iterator[bool]:
    lock_dir = path.with_name(path.name + ".d")
    acquired = _acquire_mkdir(lock_dir)
    try:
        yield acquired
    finally:
        if acquired:
            shutil.rmtree(lock_dir, ignore_errors=True)


def _acquire_mkdir(lock_dir: Path) -> bool:
    # Create the lock dir already-populated and rename it into place
    # atomically, so there is never an owner-less window a contender could
    # mis-read as stale.
    staged = lock_dir.with_name(f"{lock_dir.name}.stage.{uuid.uuid4().hex}")
    staged.mkdir(parents=True)
    _write_owner(staged / "owner.json")
    try:
        staged.rename(lock_dir)  # atomic; fails if lock_dir already exists
    except OSError:
        shutil.rmtree(staged, ignore_errors=True)
        return _try_reclaim(lock_dir)
    else:
        return True


def _try_reclaim(lock_dir: Path) -> bool:
    owner = _read_owner(lock_dir / "owner.json")
    if owner is not None and _owner_alive(owner):
        return False  # genuinely held
    # Provably stale (dead/unreadable owner). Serialise the reclaim through a
    # dedicated arbitration dir: ``os.mkdir`` is atomic, so exactly one
    # contender holds it at a time and removes-then-recreates the stale lock —
    # no two contenders can both reclaim. (Losers simply fail fast this round.)
    arb = lock_dir.with_name(lock_dir.name + ".reclaim")
    try:
        arb.mkdir()
    except FileExistsError:
        return False  # another reclaimer holds the arbitration; we lose
    try:
        # Re-check under the arbitration: skip if it was reclaimed live
        # meanwhile.
        owner = _read_owner(lock_dir / "owner.json")
        if owner is not None and _owner_alive(owner):
            return False
        shutil.rmtree(lock_dir, ignore_errors=True)
        return _acquire_mkdir(lock_dir)
    finally:
        with contextlib.suppress(OSError):
            arb.rmdir()


def _write_owner(owner_file: Path) -> None:
    pid = os.getpid()
    try:
        start: float | None = psutil.Process(pid).create_time()
    except psutil.NoSuchProcess:
        start = None
    owner_file.write_text(json.dumps({"pid": pid, "start_time": start}))


def _read_owner(owner_file: Path) -> tuple[int, float | None] | None:
    try:
        data = json.loads(owner_file.read_text())
        start = data["start_time"]
        return (int(data["pid"]), float(start) if start is not None else None)
    except OSError, ValueError, KeyError, TypeError:
        return None


def _owner_alive(owner: tuple[int, float | None]) -> bool:
    pid, start = owner
    if start is None:
        return psutil.pid_exists(pid)
    return pid_identity_matches(pid, start, tolerance=START_TIME_TOLERANCE)
