import errno
from pathlib import Path

import pytest

from tasks.shared.directory_exchange import (
    DirectoryExchange,
    DirectoryExchangeError,
    UnsupportedDirectoryExchangeError,
)
from tests.support.c_library_doubles import (
    EXCHANGE_CALL_OF_THIS_PLATFORM,
    LibcLackingEveryFunction,
    LibcRecordingTheExchangeCall,
    exchange_call_failing_with,
    libc_that_cannot_be_loaded,
)

UNSUPPORTED = "atomic directory exchange is unsupported"


def _directory_holding(path: Path, name: str, text: str) -> Path:
    path.mkdir()
    (path / name).write_text(text)
    return path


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
        libc = LibcRecordingTheExchangeCall()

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
        exchange = DirectoryExchange(
            "renameat2", exchange_call_failing_with(code)
        )

        with pytest.raises(UnsupportedDirectoryExchangeError) as raised:
            exchange(tmp_path / "staged", tmp_path / "live")

        assert UNSUPPORTED in str(raised.value)
        assert errno.errorcode[code] in str(raised.value)
        assert raised.value.errno == code

    def test_an_exdev_says_the_exchange_is_unsupported_across_mounts(
        self, tmp_path: Path
    ):
        exchange = DirectoryExchange(
            "renameat2", exchange_call_failing_with(errno.EXDEV)
        )

        with pytest.raises(UnsupportedDirectoryExchangeError) as raised:
            exchange(tmp_path / "staged", tmp_path / "live")

        assert UNSUPPORTED in str(raised.value)
        assert "EXDEV" in str(raised.value)
        assert "mount or overlayfs layer" in str(raised.value)
        assert raised.value.errno == errno.EXDEV

    def test_any_other_errno_is_named_without_calling_it_unsupported(
        self, tmp_path: Path
    ):
        exchange = DirectoryExchange(
            "renameat2", exchange_call_failing_with(errno.EACCES)
        )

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
            load_libc=LibcLackingEveryFunction
        )

        with pytest.raises(UnsupportedDirectoryExchangeError) as raised:
            exchange(tmp_path / "staged", tmp_path / "live")

        assert UNSUPPORTED in str(raised.value)
        assert EXCHANGE_CALL_OF_THIS_PLATFORM in str(raised.value)

    def test_a_c_library_that_cannot_be_loaded_says_why(self, tmp_path: Path):
        exchange = DirectoryExchange.of_this_platform(
            load_libc=libc_that_cannot_be_loaded
        )

        with pytest.raises(UnsupportedDirectoryExchangeError) as raised:
            exchange(tmp_path / "staged", tmp_path / "live")

        assert UNSUPPORTED in str(raised.value)
        assert "could not load the C library" in str(raised.value)
        assert "cannot open shared object file" in str(raised.value)


@pytest.mark.parametrize(
    "exchange",
    [
        DirectoryExchange(
            "renameat2", exchange_call_failing_with(errno.ENOSYS)
        ),
        DirectoryExchange("renameat2", exchange_call_failing_with(errno.EXDEV)),
        DirectoryExchange.of_this_platform(load_libc=LibcLackingEveryFunction),
        DirectoryExchange.of_this_platform(
            load_libc=libc_that_cannot_be_loaded
        ),
    ],
    ids=["unsupported-errno", "EXDEV", "lacking-the-call", "unloadable"],
)
def test_an_unsupported_exchange_names_its_directories_and_prerequisites(
    tmp_path: Path, exchange: DirectoryExchange
):
    staged, live = tmp_path / "staged", tmp_path / "live"

    with pytest.raises(UnsupportedDirectoryExchangeError) as raised:
        exchange(staged, live)

    assert str(staged) in str(raised.value)
    assert str(live) in str(raised.value)
    assert '"System prerequisites" in tasks/README.md' in str(raised.value)
