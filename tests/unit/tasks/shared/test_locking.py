import errno
import os
import threading
from pathlib import Path

import pytest

from tasks.shared.locking import (
    UnsupportedFlockError,
    held_exclusive_flock,
    held_shared_flock,
    try_exclusive_flock,
    workspace_lock,
)
from tests.support.flock_probes import exclusive_granted, shared_granted

HANDSHAKE_TIMEOUT = 60.0


class TestWorkspaceLock:
    def test_acquires_when_free(self, tmp_path: Path):
        lock = tmp_path / "dev.lock"
        with workspace_lock(lock) as acquired:
            assert acquired is True

    def test_fail_fast_when_held(self, tmp_path: Path):
        lock = tmp_path / "dev.lock"
        with workspace_lock(lock) as outer:
            assert outer is True
            with workspace_lock(lock) as inner:
                assert inner is False  # non-blocking: does not wait

    def test_released_on_context_exit(self, tmp_path: Path):
        lock = tmp_path / "dev.lock"
        with workspace_lock(lock) as first:
            assert first is True
        with workspace_lock(lock) as second:
            assert second is True  # re-acquirable after release


class TestWorkspaceLockMkdirFallback:
    """Exercise the mkdir fallback for filesystems without working flock."""

    @pytest.fixture(autouse=True)
    def _force_mkdir_branch(self, monkeypatch):
        from tasks.shared import locking

        monkeypatch.setattr(locking, "_try_import_fcntl", lambda: None)

    def test_acquire_and_release(self, tmp_path: Path):
        lock = tmp_path / "dev.lock"
        with workspace_lock(lock) as acquired:
            assert acquired is True
            assert (tmp_path / "dev.lock.d").is_dir()
        assert not (tmp_path / "dev.lock.d").exists()  # cleaned up on exit

    def test_fail_fast_when_held(self, tmp_path: Path):
        lock = tmp_path / "dev.lock"
        with workspace_lock(lock) as outer:
            assert outer is True
            with workspace_lock(lock) as inner:
                assert inner is False

    def test_reclaims_stale_dead_owner_lock(self, tmp_path: Path):
        import json

        lock = tmp_path / "dev.lock"
        lock_dir = tmp_path / "dev.lock.d"
        lock_dir.mkdir()
        # A dead owner: a PID that cannot exist.
        (lock_dir / "owner.json").write_text(
            json.dumps({"pid": 2**31 - 1, "start_time": 1.0})
        )
        with workspace_lock(lock) as acquired:
            assert acquired is True  # stale dir reclaimed

    def test_two_contenders_dead_owner_resolve_to_single_winner(
        self, tmp_path: Path
    ):
        import json

        lock = tmp_path / "dev.lock"
        lock_dir = tmp_path / "dev.lock.d"
        lock_dir.mkdir()
        (lock_dir / "owner.json").write_text(
            json.dumps({"pid": 2**31 - 1, "start_time": 1.0})
        )

        # The property is mutual exclusion — never two holders at once — not
        # "exactly one of the eight ever succeeds". Acquisition is
        # non-blocking, so a contender descheduled past the winner's hold and
        # release finds the lock free and legitimately takes it; counting
        # winners made that ordinary scheduling look like a lock failure, and
        # it duly failed under parallel CI load.
        import time

        occupancy = threading.Lock()
        held = 0
        overlaps = 0
        wins = 0

        def contend():
            nonlocal held, overlaps, wins
            barrier.wait()
            with workspace_lock(lock) as acquired:
                if not acquired:
                    return
                with occupancy:
                    wins += 1
                    held += 1
                    if held > 1:
                        overlaps += 1
                # hold briefly so any concurrent holder overlaps us here
                time.sleep(0.05)
                with occupancy:
                    held -= 1

        barrier = threading.Barrier(8)
        threads = [threading.Thread(target=contend) for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert overlaps == 0, "two contenders held the lock at the same time"
        assert wins >= 1, "the stale lock was never reclaimed"


class TestTryExclusiveFlock:
    def test_takes_a_free_lock(self, tmp_path: Path):
        fd = os.open(tmp_path / "run.lock", os.O_CREAT | os.O_RDWR)
        try:
            assert try_exclusive_flock(fd) is True
        finally:
            os.close(fd)

    def test_reports_a_lock_another_descriptor_holds(self, tmp_path: Path):
        holder = os.open(tmp_path / "run.lock", os.O_CREAT | os.O_RDWR)
        contender = os.open(tmp_path / "run.lock", os.O_RDWR)
        try:
            assert try_exclusive_flock(holder) is True
            assert try_exclusive_flock(contender) is False
        finally:
            os.close(contender)
            os.close(holder)


class _Contender:
    def __init__(self, hold, lock: Path):
        self.waits = 0
        self.waiting = threading.Event()
        self.entered = threading.Event()
        self._thread = threading.Thread(
            target=self._acquire, args=(hold, lock), daemon=True
        )

    def _on_wait(self):
        self.waits += 1
        self.waiting.set()

    def _acquire(self, hold, lock: Path):
        with hold(lock, on_wait=self._on_wait):
            self.entered.set()

    def start(self) -> _Contender:
        self._thread.start()
        return self

    def join(self):
        self._thread.join(HANDSHAKE_TIMEOUT)
        assert not self._thread.is_alive(), "the contender never finished"


class TestBlockingFlockHolds:
    def test_two_shared_holders_coexist(self, tmp_path: Path):
        lock = tmp_path / "exchange.lock"
        with held_shared_flock(lock), held_shared_flock(lock):
            assert shared_granted(lock)

    def test_a_shared_holder_refuses_an_exclusive_attempt(self, tmp_path: Path):
        lock = tmp_path / "exchange.lock"
        with held_shared_flock(lock):
            assert not exclusive_granted(lock)

    def test_an_exclusive_holder_refuses_a_shared_attempt(self, tmp_path: Path):
        lock = tmp_path / "exchange.lock"
        with held_exclusive_flock(lock):
            assert not shared_granted(lock)

    @pytest.mark.parametrize(
        ("holder", "acquirer"),
        [
            (held_exclusive_flock, held_shared_flock),
            (held_shared_flock, held_exclusive_flock),
        ],
        ids=["shared-behind-exclusive", "exclusive-behind-shared"],
    )
    def test_a_waiting_acquirer_says_so_once_and_proceeds_once_free(
        self, tmp_path: Path, holder, acquirer
    ):
        lock = tmp_path / "exchange.lock"
        with holder(lock):
            contender = _Contender(acquirer, lock).start()
            assert contender.waiting.wait(HANDSHAKE_TIMEOUT)
            assert not contender.entered.is_set()
        assert contender.entered.wait(HANDSHAKE_TIMEOUT)
        contender.join()
        assert contender.waits == 1

    @pytest.mark.parametrize("hold", [held_shared_flock, held_exclusive_flock])
    def test_a_free_lock_is_taken_without_saying_it_waits(
        self, tmp_path: Path, hold
    ):
        waits = []
        with hold(tmp_path / "exchange.lock", on_wait=lambda: waits.append(1)):
            pass
        assert waits == []

    @pytest.mark.parametrize("hold", [held_shared_flock, held_exclusive_flock])
    def test_the_lock_is_released_when_the_body_raises(
        self, tmp_path: Path, hold
    ):
        lock = tmp_path / "exchange.lock"
        with pytest.raises(RuntimeError), hold(lock):
            raise RuntimeError
        assert exclusive_granted(lock)

    @pytest.mark.parametrize("hold", [held_shared_flock, held_exclusive_flock])
    def test_the_lock_file_s_directory_is_created(self, tmp_path: Path, hold):
        lock = tmp_path / "build" / "locks" / "exchange.lock"
        with hold(lock):
            assert lock.is_file()


def _flock_failing_with(code: int):
    def flock(fd: int, operation: int) -> None:
        raise OSError(code, os.strerror(code))

    return flock


class TestAFilesystemWithoutFlock:
    @pytest.mark.parametrize(
        "code",
        [errno.ENOLCK, errno.ENOTSUP, errno.EOPNOTSUPP],
        ids=["ENOLCK", "ENOTSUP", "EOPNOTSUPP"],
    )
    @pytest.mark.parametrize("hold", [held_shared_flock, held_exclusive_flock])
    def test_says_flock_is_unsupported_naming_the_lock_file_and_errno(
        self, tmp_path: Path, hold, code
    ):
        lock = tmp_path / "exchange.lock"
        with (
            pytest.raises(UnsupportedFlockError) as raised,
            hold(lock, flock=_flock_failing_with(code)),
        ):
            pass
        assert str(lock) in str(raised.value)
        assert errno.errorcode[code] in str(raised.value)
        assert "flock on a local filesystem" in str(raised.value)

    @pytest.mark.parametrize("hold", [held_shared_flock, held_exclusive_flock])
    def test_a_python_without_fcntl_says_flock_is_unsupported(
        self, tmp_path: Path, hold, monkeypatch
    ):
        from tasks.shared import locking

        monkeypatch.setattr(locking, "_try_import_fcntl", lambda: None)
        lock = tmp_path / "exchange.lock"

        with pytest.raises(UnsupportedFlockError) as raised, hold(lock):
            pass

        assert str(lock) in str(raised.value)
        assert "no fcntl module" in str(raised.value)
        assert "flock on a local filesystem" in str(raised.value)

    @pytest.mark.parametrize("hold", [held_shared_flock, held_exclusive_flock])
    def test_any_other_flock_failure_propagates_as_it_is(
        self, tmp_path: Path, hold
    ):
        with (
            pytest.raises(OSError, match="Permission denied") as raised,
            hold(
                tmp_path / "exchange.lock",
                flock=_flock_failing_with(errno.EACCES),
            ),
        ):
            pass
        assert type(raised.value) is PermissionError
