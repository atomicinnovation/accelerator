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


def _directory_holding(path: Path, name: str, text: str) -> Path:
    path.mkdir()
    (path / name).write_text(text)
    return path


def _failing_with(code: int):
    def call(first: bytes, second: bytes) -> int:
        ctypes.set_errno(code)
        return -1

    return call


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
        expected = {"Darwin": "renamex_np", "Linux": "renameat2"}

        exchange = DirectoryExchange.of_this_platform()

        assert exchange.function_name == expected[platform.system()]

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
