import os
from collections.abc import Iterator
from pathlib import Path

import pytest

from tasks.shared.files import atomic_write_at, atomic_write_text


class TestAtomicWriteText:
    def test_successful_write(self, tmp_path: Path):
        target = tmp_path / "out.txt"
        atomic_write_text(target, "hello")
        assert target.read_text() == "hello"
        assert not (tmp_path / "out.txt.tmp").exists()

    def test_overwrites_pre_existing_target(self, tmp_path: Path):
        target = tmp_path / "out.txt"
        target.write_text("original")
        atomic_write_text(target, "updated")
        assert target.read_text() == "updated"
        assert not (tmp_path / "out.txt.tmp").exists()

    def test_mid_write_oserror_preserves_original(self, tmp_path: Path, mocker):
        target = tmp_path / "out.txt"
        target.write_text("original")
        mocker.patch.object(
            Path, "write_text", side_effect=OSError("disk full")
        )
        with pytest.raises(OSError, match="disk full"):
            atomic_write_text(target, "new content")
        assert target.read_text() == "original"
        assert not (tmp_path / "out.txt.tmp").exists()

    def test_keyboard_interrupt_cleans_up_and_propagates(
        self, tmp_path: Path, mocker
    ):
        target = tmp_path / "out.txt"
        target.write_text("original")
        mocker.patch.object(Path, "write_text", side_effect=KeyboardInterrupt)
        with pytest.raises(KeyboardInterrupt):
            atomic_write_text(target, "new content")
        assert target.read_text() == "original"
        assert not (tmp_path / "out.txt.tmp").exists()


@pytest.fixture
def directory_handle(tmp_path: Path) -> Iterator[int]:
    handle = os.open(tmp_path, os.O_RDONLY | os.O_DIRECTORY)
    yield handle
    os.close(handle)


class TestAtomicWriteAt:
    def test_a_write_through_a_directory_handle_lands_the_file(
        self, tmp_path: Path, directory_handle: int
    ):
        atomic_write_at(directory_handle, "index.html", "hello")

        assert (tmp_path / "index.html").read_text() == "hello"
        assert not (tmp_path / "index.html.tmp").exists()

    def test_the_file_lands_where_the_directory_now_is(
        self, tmp_path: Path, directory_handle: int
    ):
        moved = tmp_path.with_name(f"{tmp_path.name}-moved")
        tmp_path.rename(moved)

        atomic_write_at(directory_handle, "index.html", "hello")

        assert (moved / "index.html").read_text() == "hello"

    def test_a_failure_while_writing_leaves_no_temporary_file(
        self, tmp_path: Path, directory_handle: int
    ):
        unencodable = "\udc80"

        with pytest.raises(UnicodeEncodeError):
            atomic_write_at(directory_handle, "index.html", unencodable)

        assert list(tmp_path.iterdir()) == []

    def test_a_failure_to_replace_leaves_no_temporary_file(
        self, tmp_path: Path, directory_handle: int
    ):
        occupied = tmp_path / "index.html"
        occupied.mkdir()
        (occupied / "kept").write_text("kept")

        with pytest.raises(IsADirectoryError):
            atomic_write_at(directory_handle, "index.html", "hello")

        assert sorted(p.name for p in tmp_path.iterdir()) == ["index.html"]
        assert (occupied / "kept").read_text() == "kept"

    def test_a_stale_temporary_file_does_not_stop_the_write(
        self, tmp_path: Path, directory_handle: int
    ):
        (tmp_path / "index.html.tmp").write_text("left by an earlier crash")

        atomic_write_at(directory_handle, "index.html", "hello")

        assert (tmp_path / "index.html").read_text() == "hello"
        assert not (tmp_path / "index.html.tmp").exists()
