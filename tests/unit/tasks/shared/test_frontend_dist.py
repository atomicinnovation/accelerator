import errno
import os
import select
import signal
import subprocess
import sys
import threading
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pathspec
import pytest

from tasks.shared import paths
from tasks.shared.directory_exchange import (
    DirectoryExchange,
    DirectoryExchangeError,
    UnsupportedDirectoryExchangeError,
)
from tasks.shared.files import atomic_write_at
from tasks.shared.frontend_dist import (
    PLACEHOLDER,
    FrontendDist,
    IncompleteStagedBuildError,
)
from tasks.shared.locking import (
    UnsupportedFlockError,
    held_exclusive_flock,
    held_shared_flock,
)
from tests.support.c_library_doubles import (
    EXCHANGE_CALL_OF_THIS_PLATFORM,
    LibcLackingEveryFunction,
    LibcRecordingTheExchangeCall,
    exchange_call_failing_with,
)
from tests.support.fake_frontend_build import (
    FakeBuildError,
    FakeViteBuild,
    Tree,
    expected_output,
    tree_of,
)
from tests.support.flock_probes import exclusive_granted, shared_granted

REAL_INDEX = "<!doctype html><script src=assets/index-abc123.js></script>\n"
HANDSHAKE_TIMEOUT = 60.0
NOTHING_HAPPENS_WINDOW = 0.2
STAMP = ".build-complete"


class TestThePlaceholder:
    def test_it_is_written_where_there_is_no_dist(
        self, frontend_dist_in_tmp: FrontendDist
    ):
        frontend_dist_in_tmp.ensure_placeholder()

        assert (
            frontend_dist_in_tmp.live / "index.html"
        ).read_text() == PLACEHOLDER

    def test_it_replaces_an_empty_index(
        self, frontend_dist_in_tmp: FrontendDist
    ):
        frontend_dist_in_tmp.live.mkdir(parents=True)
        (frontend_dist_in_tmp.live / "index.html").touch()

        frontend_dist_in_tmp.ensure_placeholder()

        assert (
            frontend_dist_in_tmp.live / "index.html"
        ).read_text() == PLACEHOLDER

    def test_it_leaves_a_real_index_byte_for_byte(
        self, frontend_dist_in_tmp: FrontendDist
    ):
        frontend_dist_in_tmp.live.mkdir(parents=True)
        (frontend_dist_in_tmp.live / "index.html").write_text(REAL_INDEX)

        frontend_dist_in_tmp.ensure_placeholder()

        assert (
            frontend_dist_in_tmp.live / "index.html"
        ).read_text() == REAL_INDEX

    def test_one_racing_an_exchange_lands_in_the_swapped_out_tree(
        self, frontend_dist_in_tmp: FrontendDist
    ):
        frontend_dist_in_tmp.swap.mkdir(parents=True)
        (frontend_dist_in_tmp.swap / "index.html").write_text(REAL_INDEX)
        exchange = DirectoryExchange.of_this_platform()

        def write_after_an_exchange(directory: int, name: str, text: str):
            exchange(frontend_dist_in_tmp.swap, frontend_dist_in_tmp.live)
            atomic_write_at(directory, name, text)

        frontend_dist_in_tmp.ensure_placeholder(write=write_after_an_exchange)

        assert (
            frontend_dist_in_tmp.live / "index.html"
        ).read_text() == REAL_INDEX
        assert (
            frontend_dist_in_tmp.swap / "index.html"
        ).read_text() == PLACEHOLDER


class TestTheCheckoutsFrontendDist:
    def test_its_live_directory_is_the_checkouts(self):
        assert FrontendDist.of_checkout().live == paths.FRONTEND_DIST_DIR

    def test_its_lock_files_lie_outside_its_directories_and_are_ignored(self):
        checkout = FrontendDist.of_checkout()
        scratch = paths.REPO_ROOT / ".accelerator/tmp"
        ignored = pathspec.GitIgnoreSpec.from_lines(
            (scratch / ".gitignore").read_text().splitlines()
        )

        for lock in (checkout.exchange_lock, checkout.publish_lock):
            assert not lock.is_relative_to(checkout.live)
            assert not lock.is_relative_to(checkout.swap)
            assert ignored.match_file(str(lock.relative_to(scratch)))


def _taking_a_shared_lock_failing_with(code: int):
    def flock(fd: int, operation: int) -> None:
        raise OSError(code, os.strerror(code))

    def take_shared_lock(path: Path, **_):
        return held_shared_flock(path, flock=flock)

    return take_shared_lock


class TestCompilingAgainstTheFrontendDist:
    def test_the_exchange_lock_is_held_shared_while_compiling(
        self, frontend_dist_in_tmp: FrontendDist
    ):
        lock = frontend_dist_in_tmp.exchange_lock

        with frontend_dist_in_tmp.held_for_compiling():
            assert not exclusive_granted(lock)
            assert shared_granted(lock)

        assert exclusive_granted(lock)

    def test_a_filesystem_without_flock_compiles_unlocked_with_a_warning(
        self, frontend_dist_in_tmp: FrontendDist, capsys
    ):
        compiled = []

        with frontend_dist_in_tmp.held_for_compiling(
            take_shared_lock=_taking_a_shared_lock_failing_with(errno.ENOLCK)
        ):
            compiled.append(True)

        assert compiled == [True]
        warning = capsys.readouterr().err
        assert str(frontend_dist_in_tmp.exchange_lock) in warning
        assert "ENOLCK" in warning

    def test_any_other_failure_to_lock_stops_the_compile(
        self, frontend_dist_in_tmp: FrontendDist
    ):
        compiled = []

        with (
            pytest.raises(PermissionError),
            frontend_dist_in_tmp.held_for_compiling(
                take_shared_lock=_taking_a_shared_lock_failing_with(
                    errno.EACCES
                )
            ),
        ):
            compiled.append(True)

        assert compiled == []

    def test_a_failure_while_compiling_propagates_unchanged(
        self, frontend_dist_in_tmp: FrontendDist
    ):
        failure = UnsupportedFlockError(errno.ENOLCK, "raised by the compile")

        with (
            pytest.raises(UnsupportedFlockError) as raised,
            frontend_dist_in_tmp.held_for_compiling(),
        ):
            raise failure

        assert raised.value is failure


@dataclass(frozen=True)
class FakeFrontend:
    dist: FrontendDist
    sources: Path

    @property
    def directory(self) -> Path:
        return self.dist.live.parent

    def change_sources(self, change: str) -> None:
        (self.sources / "App.tsx").write_text(change)

    def build(
        self, *, on_partial_write: Callable[[Path], None] | None = None
    ) -> FakeViteBuild:
        if on_partial_write is None:
            return FakeViteBuild(self.sources)
        return FakeViteBuild(self.sources, on_partial_write=on_partial_write)

    def publish(self, **seams) -> None:
        self.dist.publish(self.build(), **seams)

    def expected(self) -> Tree:
        return expected_output(self.sources)


@pytest.fixture
def frontend(frontend_dist_in_tmp: FrontendDist) -> FakeFrontend:
    sources = frontend_dist_in_tmp.live.parent / "src"
    sources.mkdir(parents=True)
    (sources / "main.tsx").write_text("render(<App />)")
    built = FakeFrontend(frontend_dist_in_tmp, sources)
    built.change_sources("original")
    return built


def _without_stamp(tree: Tree) -> Tree:
    return {name: content for name, content in tree.items() if name != STAMP}


def _join(thread: threading.Thread) -> None:
    thread.join(HANDSHAKE_TIMEOUT)
    assert not thread.is_alive()


class TestPublishing:
    def test_each_run_exchanges_the_staged_build_into_dist_with_one_call(
        self, frontend: FakeFrontend
    ):
        libc = LibcRecordingTheExchangeCall()
        exchange = DirectoryExchange.of_this_platform(load_libc=lambda: libc)
        expected_paths = [
            os.fsencode(frontend.dist.swap),
            os.fsencode(frontend.dist.live),
        ]

        frontend.publish(exchange=exchange)
        frontend.change_sources("changed")
        frontend.publish(exchange=exchange)

        assert libc.paths_exchanged() == [expected_paths, expected_paths]

    def test_the_previous_dist_is_swapped_out_whole(
        self, frontend: FakeFrontend
    ):
        frontend.publish()
        previous_inode = frontend.dist.live.stat().st_ino
        previous = tree_of(frontend.dist.live)
        frontend.change_sources("changed")

        frontend.publish()

        assert frontend.dist.swap.stat().st_ino == previous_inode
        assert tree_of(frontend.dist.swap) == previous

    def test_a_reader_sees_one_whole_build_or_the_other_throughout(
        self, frontend: FakeFrontend
    ):
        frontend.publish()
        previous = _without_stamp(tree_of(frontend.dist.live))
        frontend.change_sources("changed")
        new = frontend.expected()
        reader = _Reader(frontend.dist.live, previous=previous, new=new)

        def pause_until_the_reader_saw_the_old_build(_out: Path):
            assert reader.saw_previous.wait(HANDSHAKE_TIMEOUT)

        reader.start()
        try:
            frontend.dist.publish(
                frontend.build(
                    on_partial_write=pause_until_the_reader_saw_the_old_build
                )
            )
        finally:
            reader.stop()

        assert reader.failures == []
        assert reader.saw_previous.is_set()
        assert reader.saw_new

    def test_nothing_of_an_earlier_build_lingers_in_dist(
        self, frontend: FakeFrontend
    ):
        frontend.publish()
        first_assets = {
            name for name in tree_of(frontend.dist.live) if "assets/" in name
        }
        frontend.change_sources("changed")

        frontend.publish()

        published = tree_of(frontend.dist.live)
        assert first_assets.isdisjoint(published)
        assert _without_stamp(published) == frontend.expected()

    def test_a_first_run_leaves_an_empty_swap_directory(
        self, frontend: FakeFrontend
    ):
        frontend.publish()

        assert _without_stamp(tree_of(frontend.dist.live)) == (
            frontend.expected()
        )
        assert list(frontend.dist.swap.iterdir()) == []

    def test_the_stubs_placeholder_is_swapped_out(self, frontend: FakeFrontend):
        frontend.dist.ensure_placeholder()

        frontend.publish()

        assert tree_of(frontend.dist.swap) == {
            "index.html": PLACEHOLDER.encode()
        }

    def test_a_stub_making_dist_alongside_has_its_placeholder_swapped_out(
        self, frontend: FakeFrontend
    ):
        def make_dist_as_the_stub_writes_into_it(live: Path) -> None:
            live.mkdir()
            frontend.dist.ensure_placeholder()

        frontend.publish(create_live=make_dist_as_the_stub_writes_into_it)

        assert _without_stamp(tree_of(frontend.dist.live)) == (
            frontend.expected()
        )
        assert tree_of(frontend.dist.swap) == {
            "index.html": PLACEHOLDER.encode()
        }

    def test_a_dist_another_creator_made_first_is_swapped_out(
        self, frontend: FakeFrontend
    ):
        frontend.publish(create_live=_made_first_by_another_creator)

        assert tree_of(frontend.dist.swap) == {"marker": b"made first"}

    def test_the_frontend_gains_only_dist_and_its_swap_directory(
        self, frontend: FakeFrontend
    ):
        original = set(frontend.directory.iterdir())
        frontend.publish()
        frontend.change_sources("first change")
        frontend.publish()
        assets_of_the_first_change = {
            name for name in tree_of(frontend.dist.live) if "assets/" in name
        }
        frontend.change_sources("second change")

        frontend.publish()

        assert set(frontend.directory.iterdir()) - original == {
            frontend.dist.live,
            frontend.dist.swap,
        }
        assert {
            name for name in tree_of(frontend.dist.swap) if "assets/" in name
        } == assets_of_the_first_change

    def test_the_stamp_is_no_newer_than_the_build_it_marks(
        self, frontend: FakeFrontend
    ):
        frontend.publish()

        stamp = (frontend.dist.live / STAMP).stat().st_mtime_ns
        for built in frontend.dist.live.rglob("*"):
            assert stamp <= built.stat().st_mtime_ns

    def test_the_live_stamp_is_untouched_until_the_exchange(
        self, frontend: FakeFrontend
    ):
        frontend.publish()
        live_stamp = frontend.dist.live / STAMP
        before = live_stamp.stat().st_mtime_ns
        frontend.change_sources("changed")
        during = []

        frontend.dist.publish(
            frontend.build(
                on_partial_write=lambda _out: during.append(
                    live_stamp.stat().st_mtime_ns
                )
            )
        )

        assert during == [before]


@dataclass(frozen=True)
class Snapshot:
    tree: Tree
    stamp_mtime_ns: int

    @classmethod
    def of(cls, live: Path) -> Snapshot:
        return cls(tree_of(live), (live / STAMP).stat().st_mtime_ns)


UNSUPPORTED = "atomic directory exchange is unsupported"
_FAILED_EXCHANGES = {
    "EINVAL": (
        DirectoryExchange(
            "renameat2", exchange_call_failing_with(errno.EINVAL)
        ),
        UnsupportedDirectoryExchangeError,
        [UNSUPPORTED, "EINVAL"],
    ),
    "ENOTSUP": (
        DirectoryExchange(
            "renameat2", exchange_call_failing_with(errno.ENOTSUP)
        ),
        UnsupportedDirectoryExchangeError,
        [UNSUPPORTED, "ENOTSUP"],
    ),
    "ENOSYS": (
        DirectoryExchange(
            "renameat2", exchange_call_failing_with(errno.ENOSYS)
        ),
        UnsupportedDirectoryExchangeError,
        [UNSUPPORTED, "ENOSYS"],
    ),
    "EACCES": (
        DirectoryExchange(
            "renameat2", exchange_call_failing_with(errno.EACCES)
        ),
        DirectoryExchangeError,
        ["EACCES"],
    ),
    "a C library lacking the call": (
        DirectoryExchange.of_this_platform(load_libc=LibcLackingEveryFunction),
        UnsupportedDirectoryExchangeError,
        [UNSUPPORTED, EXCHANGE_CALL_OF_THIS_PLATFORM],
    ),
}
_FAILING_WITH_EACCES = _FAILED_EXCHANGES["EACCES"][0]


def _failing_after(change_live: Callable[[Path], None]):
    def exchange(staged: Path, live: Path) -> None:
        change_live(live)
        _FAILING_WITH_EACCES(staged, live)

    return exchange


def _fail_the_build(_out: Path) -> None:
    raise FakeBuildError("vite failed")


class TestAFailedPublish:
    @pytest.mark.parametrize(
        ("exchange", "error", "phrases"),
        _FAILED_EXCHANGES.values(),
        ids=_FAILED_EXCHANGES.keys(),
    )
    def test_a_failed_exchange_leaves_dist_as_it_was(
        self, frontend: FakeFrontend, exchange, error, phrases
    ):
        frontend.publish()
        before = Snapshot.of(frontend.dist.live)
        frontend.change_sources("changed")

        with pytest.raises(error) as raised:
            frontend.publish(exchange=exchange)

        for phrase in phrases:
            assert phrase in str(raised.value)
        if error is DirectoryExchangeError:
            assert UNSUPPORTED not in str(raised.value)
        assert not frontend.dist.swap.exists()
        assert Snapshot.of(frontend.dist.live) == before
        assert shared_granted(frontend.dist.exchange_lock)

    def test_a_failed_exchange_removes_the_dist_it_made(
        self, frontend: FakeFrontend
    ):
        with pytest.raises(DirectoryExchangeError):
            frontend.publish(exchange=_FAILING_WITH_EACCES)

        assert not frontend.dist.live.exists()
        assert not frontend.dist.swap.exists()

    def test_a_failed_exchange_keeps_a_placeholder_written_into_its_dist(
        self, frontend: FakeFrontend
    ):
        def make_dist_as_the_stub_writes_into_it(live: Path) -> None:
            live.mkdir()
            frontend.dist.ensure_placeholder()

        with pytest.raises(DirectoryExchangeError):
            frontend.publish(
                exchange=_FAILING_WITH_EACCES,
                create_live=make_dist_as_the_stub_writes_into_it,
            )

        assert tree_of(frontend.dist.live) == {
            "index.html": PLACEHOLDER.encode()
        }
        assert not frontend.dist.swap.exists()

    def test_a_failed_exchange_keeps_a_dist_another_creator_made_first(
        self, frontend: FakeFrontend
    ):
        with pytest.raises(DirectoryExchangeError):
            frontend.publish(
                exchange=_FAILING_WITH_EACCES,
                create_live=_made_first_by_another_creator,
            )

        assert tree_of(frontend.dist.live) == {"marker": b"made first"}
        assert not frontend.dist.swap.exists()

    def test_a_dist_it_made_that_vanished_fails_with_the_exchange_error(
        self, frontend: FakeFrontend
    ):
        with pytest.raises(DirectoryExchangeError):
            frontend.publish(exchange=_failing_after(lambda live: live.rmdir()))

        assert not frontend.dist.live.exists()
        assert not frontend.dist.swap.exists()

    def test_a_dist_it_made_that_cannot_be_removed_fails_saying_so(
        self, frontend: FakeFrontend
    ):
        def replace_with_a_file(live: Path) -> None:
            live.rmdir()
            live.write_text("not a directory")

        with pytest.raises(NotADirectoryError) as raised:
            frontend.publish(exchange=_failing_after(replace_with_a_file))

        assert isinstance(raised.value.__context__, DirectoryExchangeError)
        assert not frontend.dist.swap.exists()

    def test_a_dist_that_cannot_be_made_leaves_dist_as_it_was(
        self, frontend: FakeFrontend
    ):
        def refuse(live: Path) -> None:
            raise PermissionError(errno.EACCES, "refused", str(live))

        with pytest.raises(PermissionError):
            frontend.publish(create_live=refuse)

        assert not frontend.dist.live.exists()
        assert not frontend.dist.swap.exists()

    def test_a_failure_to_take_the_exchange_lock_leaves_dist_as_it_was(
        self, frontend: FakeFrontend
    ):
        frontend.publish()
        before = Snapshot.of(frontend.dist.live)
        frontend.change_sources("changed")

        with pytest.raises(PermissionError):
            frontend.publish(
                take_exclusive_lock=_refusing_the_lock(
                    frontend.dist.exchange_lock,
                    PermissionError(errno.EACCES, "refused"),
                )
            )

        assert not frontend.dist.swap.exists()
        assert Snapshot.of(frontend.dist.live) == before

    def test_an_exchange_lock_flock_cannot_take_fails_with_that_error(
        self, frontend: FakeFrontend
    ):
        unsupported = UnsupportedFlockError(errno.ENOLCK, "no flock here")

        with pytest.raises(UnsupportedFlockError) as raised:
            frontend.publish(
                take_exclusive_lock=_refusing_the_lock(
                    frontend.dist.exchange_lock, unsupported
                )
            )

        assert raised.value is unsupported

    def test_a_failed_build_step_leaves_dist_as_it_was(
        self, frontend: FakeFrontend
    ):
        libc = LibcRecordingTheExchangeCall()
        exchange = DirectoryExchange.of_this_platform(load_libc=lambda: libc)
        frontend.publish()
        before = Snapshot.of(frontend.dist.live)
        frontend.change_sources("changed")

        with pytest.raises(FakeBuildError):
            frontend.dist.publish(
                frontend.build(on_partial_write=_fail_the_build),
                exchange=exchange,
            )

        assert libc.paths_exchanged() == []
        assert not frontend.dist.swap.exists()
        assert Snapshot.of(frontend.dist.live) == before

    def test_a_failed_first_build_step_makes_no_dist(
        self, frontend: FakeFrontend
    ):
        with pytest.raises(FakeBuildError):
            frontend.dist.publish(
                frontend.build(on_partial_write=_fail_the_build)
            )

        assert not frontend.dist.live.exists()
        assert not frontend.dist.swap.exists()

    @pytest.mark.parametrize(
        "stage_index",
        [
            pytest.param(lambda _out: None, id="no-index"),
            pytest.param(
                lambda out: (out / "index.html").write_text(""),
                id="empty-index",
            ),
        ],
    )
    def test_a_build_that_staged_no_index_leaves_dist_as_it_was(
        self, frontend: FakeFrontend, stage_index
    ):
        frontend.publish()
        before = Snapshot.of(frontend.dist.live)
        exchange = _SpyExchange()

        def build_staging_no_index(out: Path) -> None:
            out.mkdir(parents=True, exist_ok=True)
            stage_index(out)

        with pytest.raises(IncompleteStagedBuildError) as raised:
            frontend.dist.publish(build_staging_no_index, exchange=exchange)

        assert str(frontend.dist.swap / "index.html") in str(raised.value)
        assert exchange.calls == []
        assert not frontend.dist.swap.exists()
        assert Snapshot.of(frontend.dist.live) == before

    def test_a_killed_build_leaves_dist_as_it_was_for_the_next_run(
        self, frontend: FakeFrontend
    ):
        frontend.publish()
        before = Snapshot.of(frontend.dist.live)
        frontend.change_sources("changed")
        child = _PublishingChild(frontend)

        child.kill()

        assert set(tree_of(frontend.dist.swap)) == {"index.html"}
        assert Snapshot.of(frontend.dist.live) == before
        frontend.publish()
        assert _without_stamp(tree_of(frontend.dist.live)) == (
            frontend.expected()
        )


def _refusing_the_lock(refused: Path, error: OSError):
    def take_exclusive_lock(path: Path, **kwargs):
        if path == refused:
            raise error
        return held_exclusive_flock(path, **kwargs)

    return take_exclusive_lock


class _SignallingWhenWaiting:
    def __init__(self) -> None:
        self.waiting: dict[Path, threading.Event] = {}

    def waiting_for(self, path: Path) -> threading.Event:
        return self.waiting.setdefault(path, threading.Event())

    def __call__(self, path: Path, *, on_wait: Callable[[], None]):
        waiting = self.waiting_for(path)

        def announce_then_signal() -> None:
            on_wait()
            waiting.set()

        return held_exclusive_flock(path, on_wait=announce_then_signal)


class _SpyExchange:
    def __init__(
        self,
        before: Callable[[], None] = lambda: None,
        real: Callable[[Path, Path], None] | None = None,
    ) -> None:
        self.calls: list[tuple[Path, Path]] = []
        self.before = before
        self._real = real or DirectoryExchange.of_this_platform()

    def __call__(self, first: Path, second: Path) -> None:
        self.calls.append((first, second))
        self.before()
        self._real(first, second)


def _lines_naming(path: Path, output: str) -> list[str]:
    return [line for line in output.splitlines() if str(path) in line]


class TestTheExchangeLock:
    def test_the_exchange_waits_for_compiles_holding_it_saying_so_once(
        self, frontend: FakeFrontend, capsys
    ):
        frontend.publish()
        before = Snapshot.of(frontend.dist.live)
        frontend.change_sources("changed")
        expected = frontend.expected()
        exchange = _SpyExchange()
        locks = _SignallingWhenWaiting()
        built = threading.Event()

        with held_shared_flock(frontend.dist.exchange_lock):
            publishing = _Publishing(
                frontend.dist,
                frontend.build(on_partial_write=lambda _: built.set()),
                exchange=exchange,
                take_exclusive_lock=locks,
            )
            assert built.wait(HANDSHAKE_TIMEOUT)
            assert locks.waiting_for(frontend.dist.exchange_lock).wait(
                HANDSHAKE_TIMEOUT
            )
            threading.Event().wait(NOTHING_HAPPENS_WINDOW)

            assert exchange.calls == []
            assert Snapshot.of(frontend.dist.live) == before
        publishing.finish()

        assert publishing.error is None
        assert exchange.calls == [(frontend.dist.swap, frontend.dist.live)]
        assert _without_stamp(tree_of(frontend.dist.live)) == expected
        output = capsys.readouterr()
        [waiting_line] = _lines_naming(
            frontend.dist.exchange_lock, output.out + output.err
        )
        assert "no time limit" in waiting_line
        assert "stop the other mise run" in waiting_line

    def test_a_publish_with_both_locks_free_says_nothing_of_waiting(
        self, frontend: FakeFrontend, capsys
    ):
        frontend.publish()

        output = capsys.readouterr()
        for lock in (frontend.dist.exchange_lock, frontend.dist.publish_lock):
            assert _lines_naming(lock, output.out + output.err) == []

    def test_compiles_never_wait_for_the_build_itself(
        self, frontend: FakeFrontend
    ):
        granted = []

        frontend.dist.publish(
            frontend.build(
                on_partial_write=lambda _: granted.append(
                    shared_granted(frontend.dist.exchange_lock)
                )
            )
        )

        assert granted == [True]

    def test_it_is_held_from_making_dist_until_the_exchange_is_done(
        self, frontend: FakeFrontend
    ):
        granted = []

        def try_a_compile() -> None:
            granted.append(shared_granted(frontend.dist.exchange_lock))

        def make_dist_trying_a_compile(live: Path) -> None:
            try_a_compile()
            live.mkdir()

        frontend.publish(
            create_live=make_dist_trying_a_compile,
            exchange=_SpyExchange(before=try_a_compile),
        )

        assert granted == [False, False]
        assert shared_granted(frontend.dist.exchange_lock)


class _Publishing:
    def __init__(self, dist: FrontendDist, build_into, **seams) -> None:
        self.error: BaseException | None = None
        self._thread = threading.Thread(
            target=self._publish, args=(dist, build_into), kwargs=seams
        )
        self._thread.start()

    def _publish(self, dist: FrontendDist, build_into, **seams) -> None:
        try:
            dist.publish(build_into, **seams)
        except Exception as error:  # noqa: BLE001
            self.error = error

    def finish(self) -> None:
        _join(self._thread)


class _PausedBuild:
    def __init__(self, sources: Path) -> None:
        self.paused = threading.Event()
        self.resume = threading.Event()
        self.build = FakeViteBuild(sources, on_partial_write=self._pause)

    def _pause(self, _out: Path) -> None:
        self.paused.set()
        assert self.resume.wait(HANDSHAKE_TIMEOUT)


class _BuildRecordingTheLiveDist:
    def __init__(self, sources: Path, live: Path) -> None:
        self.seen: list[Tree] = []
        self._live = live
        self._build = FakeViteBuild(sources)

    def __call__(self, out: Path) -> None:
        self.seen.append(_without_stamp(tree_of(self._live)))
        self._build(out)


@pytest.fixture
def other_sources(tmp_path: Path) -> Path:
    sources = tmp_path / "other-src"
    sources.mkdir()
    (sources / "main.tsx").write_text("render(<OtherApp />)")
    return sources


class TestThePublishLock:
    def test_a_second_publish_waits_for_the_first_saying_so_once(
        self, frontend: FakeFrontend, other_sources: Path, capsys
    ):
        locks = _SignallingWhenWaiting()
        paused = _PausedBuild(frontend.sources)
        second_build = _BuildRecordingTheLiveDist(
            other_sources, frontend.dist.live
        )
        first = _Publishing(
            frontend.dist, paused.build, take_exclusive_lock=locks
        )
        assert paused.paused.wait(HANDSHAKE_TIMEOUT)

        second = _Publishing(
            frontend.dist, second_build, take_exclusive_lock=locks
        )
        assert locks.waiting_for(frontend.dist.publish_lock).wait(
            HANDSHAKE_TIMEOUT
        )
        threading.Event().wait(NOTHING_HAPPENS_WINDOW)

        assert second_build.seen == []
        assert tree_of(frontend.dist.swap) == {
            "index.html": frontend.expected()["index.html"]
        }
        paused.resume.set()
        first.finish()
        second.finish()
        assert first.error is None
        assert second.error is None
        assert second_build.seen == [frontend.expected()]
        assert _without_stamp(tree_of(frontend.dist.live)) == (
            expected_output(other_sources)
        )
        assert _without_stamp(tree_of(frontend.dist.swap)) == (
            frontend.expected()
        )
        output = capsys.readouterr()
        assert (
            len(
                _lines_naming(
                    frontend.dist.publish_lock, output.out + output.err
                )
            )
            == 1
        )

    @pytest.mark.parametrize(
        "exchange_succeeds", [True, False], ids=["succeeds", "fails"]
    )
    def test_a_second_publish_waits_until_the_firsts_exchange_is_over(
        self, frontend: FakeFrontend, other_sources: Path, exchange_succeeds
    ):
        frontend.publish()
        before = _without_stamp(tree_of(frontend.dist.live))
        frontend.change_sources("changed")
        locks = _SignallingWhenWaiting()
        exchanging = threading.Event()
        resume = threading.Event()

        def block_the_exchange() -> None:
            exchanging.set()
            assert resume.wait(HANDSHAKE_TIMEOUT)

        exchange = _SpyExchange(
            before=block_the_exchange,
            real=None if exchange_succeeds else _FAILING_WITH_EACCES,
        )
        second_build = _BuildRecordingTheLiveDist(
            other_sources, frontend.dist.live
        )
        first = _Publishing(
            frontend.dist,
            frontend.build(),
            exchange=exchange,
            take_exclusive_lock=locks,
        )
        assert exchanging.wait(HANDSHAKE_TIMEOUT)

        second = _Publishing(
            frontend.dist, second_build, take_exclusive_lock=locks
        )
        assert locks.waiting_for(frontend.dist.publish_lock).wait(
            HANDSHAKE_TIMEOUT
        )
        threading.Event().wait(NOTHING_HAPPENS_WINDOW)

        assert second_build.seen == []
        resume.set()
        first.finish()
        second.finish()
        assert second.error is None
        if exchange_succeeds:
            assert first.error is None
            assert second_build.seen == [frontend.expected()]
        else:
            assert isinstance(first.error, DirectoryExchangeError)
            assert second_build.seen == [before]

    def test_compiles_go_ahead_while_it_is_held_for_the_build(
        self, frontend: FakeFrontend
    ):
        granted = {}

        def try_a_publish_and_a_compile(_out: Path) -> None:
            granted["publish"] = exclusive_granted(frontend.dist.publish_lock)
            granted["compile"] = shared_granted(frontend.dist.exchange_lock)

        frontend.dist.publish(
            frontend.build(on_partial_write=try_a_publish_and_a_compile)
        )

        assert granted == {"publish": False, "compile": True}

    def test_it_is_released_after_a_failed_build_step(
        self, frontend: FakeFrontend
    ):
        with pytest.raises(FakeBuildError):
            frontend.dist.publish(
                frontend.build(on_partial_write=_fail_the_build)
            )

        assert exclusive_granted(frontend.dist.publish_lock)

    def test_it_is_released_after_a_failed_exchange(
        self, frontend: FakeFrontend
    ):
        with pytest.raises(DirectoryExchangeError):
            frontend.publish(exchange=_FAILING_WITH_EACCES)

        assert exclusive_granted(frontend.dist.publish_lock)

    def test_a_publish_lock_flock_cannot_take_fails_with_that_error(
        self, frontend: FakeFrontend
    ):
        unsupported = UnsupportedFlockError(errno.ENOLCK, "no flock here")

        with pytest.raises(UnsupportedFlockError) as raised:
            frontend.publish(
                take_exclusive_lock=_refusing_the_lock(
                    frontend.dist.publish_lock, unsupported
                )
            )

        assert raised.value is unsupported


_PUBLISHING_CHILD = """
import sys
from pathlib import Path

from tasks.shared.frontend_dist import FrontendDist
from tests.support.fake_frontend_build import FakeViteBuild


def say_ready_then_block(_out):
    print("ready", flush=True)
    sys.stdin.read()


live, exchange_lock, publish_lock, sources = map(Path, sys.argv[1:])
FrontendDist(live, exchange_lock, publish_lock).publish(
    FakeViteBuild(sources, on_partial_write=say_ready_then_block)
)
"""


class _PublishingChild:
    def __init__(self, frontend: FakeFrontend) -> None:
        dist = frontend.dist
        self.process = subprocess.Popen(
            [
                sys.executable,
                "-c",
                _PUBLISHING_CHILD,
                str(dist.live),
                str(dist.exchange_lock),
                str(dist.publish_lock),
                str(frontend.sources),
            ],
            cwd=paths.REPO_ROOT,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
        )
        assert self.process.stdout is not None
        ready, _, _ = select.select(
            [self.process.stdout], [], [], HANDSHAKE_TIMEOUT
        )
        assert ready, "the child never reported its build under way"
        assert self.process.stdout.readline().strip() == "ready"

    def kill(self) -> None:
        self.process.send_signal(signal.SIGKILL)
        self.process.communicate(timeout=HANDSHAKE_TIMEOUT)


def _made_first_by_another_creator(live: Path) -> None:
    live.mkdir()
    (live / "marker").write_text("made first")
    raise FileExistsError(errno.EEXIST, os.strerror(errno.EEXIST), str(live))


class _Reader:
    def __init__(self, live: Path, *, previous: Tree, new: Tree) -> None:
        self.live = live
        self.outputs = {"previous": previous, "new": new}
        self.saw_previous = threading.Event()
        self.saw_new = False
        self.failures: list[str] = []
        self._stopping = threading.Event()
        self._thread = threading.Thread(target=self._sample_until_stopped)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stopping.set()
        _join(self._thread)

    def _sample_until_stopped(self) -> None:
        while True:
            last = self._stopping.is_set()
            self._sample()
            if last:
                return

    def _sample(self) -> None:
        handle = os.open(self.live, os.O_RDONLY | os.O_DIRECTORY)
        try:
            index = _read_at(handle, "index.html")
            seen = next(
                (
                    name
                    for name, output in self.outputs.items()
                    if output["index.html"] == index
                ),
                None,
            )
            if seen is None:
                self.failures.append(f"an index of neither build: {index!r}")
                return
            for asset in self.outputs[seen]:
                os.stat(asset, dir_fd=handle)
        except OSError as failure:
            self.failures.append(repr(failure))
            return
        finally:
            os.close(handle)
        if seen == "previous":
            self.saw_previous.set()
        else:
            self.saw_new = True


def _read_at(directory: int, name: str) -> bytes:
    descriptor = os.open(name, os.O_RDONLY, dir_fd=directory)
    with os.fdopen(descriptor, "rb") as file:
        return file.read()
