import platform
from pathlib import Path

from tasks.shared.directory_exchange import DirectoryExchange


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
        expected = {"Darwin": "renamex_np", "Linux": "renameat2"}

        exchange = DirectoryExchange.of_this_platform()

        assert exchange.function_name == expected[platform.system()]
