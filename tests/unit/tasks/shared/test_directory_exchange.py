import ctypes
import errno
import platform
from pathlib import Path

import pytest

from tasks.shared.directory_exchange import (
    DirectoryExchange,
    DirectoryExchangeError,
    UnsupportedDirectoryExchangeError,
)

UNSUPPORTED = "atomic directory exchange is unsupported"
EXCHANGE_CALL_OF_THIS_PLATFORM = {
    "Darwin": "renamex_np",
    "Linux": "renameat2",
}[platform.system()]


def _directory_holding(path: Path, name: str, text: str) -> Path:
    path.mkdir()
    (path / name).write_text(text)
    return path


def _failing_with(code: int):
    def call(first: bytes, second: bytes) -> int:
        ctypes.set_errno(code)
        return -1

    return call


class _LibcLackingEveryFunction:
    pass


def _libc_that_cannot_be_loaded() -> ctypes.CDLL:
    raise OSError("libc.so.6: cannot open shared object file")


class _RecordingFunction:
    def __init__(self, real):
        object.__setattr__(self, "_real", real)
        object.__setattr__(self, "calls", [])

    def __setattr__(self, name, value):
        setattr(self._real, name, value)

    def __call__(self, *arguments):
        self.calls.append(arguments)
        return self._real(*arguments)


class _LibcRecordingTheExchangeCall:
    def __init__(self):
        real = ctypes.CDLL(None, use_errno=True)
        self.exchange_call = _RecordingFunction(
            getattr(real, EXCHANGE_CALL_OF_THIS_PLATFORM)
        )

    def __getattr__(self, name):
        if name == EXCHANGE_CALL_OF_THIS_PLATFORM:
            return self.exchange_call
        raise AttributeError(name)


class TestTheExchangeOfThisPlatform:
    def test_each_directory_takes_the_others_place(self, tmp_path: Path):
        staged = _directory_holding(tmp_path / "staged", "new.txt", "new")
        live = _directory_holding(tmp_path / "live", "old.txt", "old")
        staged_inode = staged.stat().st_ino
        live_inode = live.stat().st_ino

        DirectoryExchange.of_this_platform()(staged, live)

        assert (live / "new.txt").read_text() == "new"
        assert (staged / "old.txt").read_text() == "old"
        assert live.stat().st_ino == staged_inode
        assert staged.stat().st_ino == live_inode

    def test_it_is_named_for_the_platforms_exchange_call(self):
        exchange = DirectoryExchange.of_this_platform()

        assert exchange.function_name == EXCHANGE_CALL_OF_THIS_PLATFORM

    def test_it_exchanges_with_exactly_one_call(self, tmp_path: Path):
        staged = _directory_holding(tmp_path / "staged", "new.txt", "new")
        live = _directory_holding(tmp_path / "live", "old.txt", "old")
        libc = _LibcRecordingTheExchangeCall()

        DirectoryExchange.of_this_platform(load_libc=lambda: libc)(staged, live)

        assert len(libc.exchange_call.calls) == 1
        assert (live / "new.txt").read_text() == "new"

    def test_a_missing_target_fails_without_calling_it_unsupported(
        self, tmp_path: Path
    ):
        staged = _directory_holding(tmp_path / "staged", "new.txt", "new")

        with pytest.raises(DirectoryExchangeError) as raised:
            DirectoryExchange.of_this_platform()(staged, tmp_path / "live")

        assert raised.value.errno == errno.ENOENT
        assert "ENOENT" in str(raised.value)
        assert UNSUPPORTED not in str(raised.value)
        assert not isinstance(raised.value, UnsupportedDirectoryExchangeError)


class TestAFailedExchange:
    @pytest.mark.parametrize(
        "code",
        [errno.EINVAL, errno.ENOTSUP, errno.ENOSYS],
        ids=["EINVAL", "ENOTSUP", "ENOSYS"],
    )
    def test_an_errno_meaning_no_support_says_the_exchange_is_unsupported(
        self, tmp_path: Path, code
    ):
        exchange = DirectoryExchange("renameat2", _failing_with(code))

        with pytest.raises(UnsupportedDirectoryExchangeError) as raised:
            exchange(tmp_path / "staged", tmp_path / "live")

        assert UNSUPPORTED in str(raised.value)
        assert errno.errorcode[code] in str(raised.value)
        assert raised.value.errno == code

    def test_any_other_errno_is_named_without_calling_it_unsupported(
        self, tmp_path: Path
    ):
        exchange = DirectoryExchange("renameat2", _failing_with(errno.EACCES))

        with pytest.raises(DirectoryExchangeError) as raised:
            exchange(tmp_path / "staged", tmp_path / "live")

        assert "EACCES" in str(raised.value)
        assert "renameat2" in str(raised.value)
        assert UNSUPPORTED not in str(raised.value)
        assert not isinstance(raised.value, UnsupportedDirectoryExchangeError)


class TestAnExchangeTheCLibraryCannotOffer:
    def test_a_c_library_lacking_the_call_says_the_exchange_is_unsupported(
        self, tmp_path: Path
    ):
        exchange = DirectoryExchange.of_this_platform(
            load_libc=_LibcLackingEveryFunction
        )

        with pytest.raises(UnsupportedDirectoryExchangeError) as raised:
            exchange(tmp_path / "staged", tmp_path / "live")

        assert UNSUPPORTED in str(raised.value)
        assert EXCHANGE_CALL_OF_THIS_PLATFORM in str(raised.value)

    def test_a_c_library_that_cannot_be_loaded_says_why(self, tmp_path: Path):
        exchange = DirectoryExchange.of_this_platform(
            load_libc=_libc_that_cannot_be_loaded
        )

        with pytest.raises(UnsupportedDirectoryExchangeError) as raised:
            exchange(tmp_path / "staged", tmp_path / "live")

        assert UNSUPPORTED in str(raised.value)
        assert "could not load the C library" in str(raised.value)
        assert "cannot open shared object file" in str(raised.value)
