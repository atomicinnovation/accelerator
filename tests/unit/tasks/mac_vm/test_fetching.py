import hashlib
import io

import pytest

from tasks.mac_vm.fetching import FetchError, fetch_pinned
from tasks.mac_vm.pins import Pin

CONTENT = b"an archive"


def _pin(sha256: str = hashlib.sha256(CONTENT).hexdigest()) -> Pin:
    return Pin("tart", "1", "https://example.invalid/tart", sha256, "list")


def _opener(content: bytes = CONTENT):
    return lambda url: io.BytesIO(content)


def test_a_pinned_archive_lands_in_a_new_folder(tmp_path):
    folder = tmp_path / "build"

    fetched = fetch_pinned([_pin()], folder, _opener())

    assert fetched == [folder / "tart.tar.gz"]
    assert fetched[0].read_bytes() == CONTENT


def test_an_existing_folder_is_never_reused(tmp_path):
    with pytest.raises(FetchError, match="exists already"):
        fetch_pinned([_pin()], tmp_path, _opener())


def test_a_wrong_sum_stops_and_deletes_nothing(tmp_path):
    folder = tmp_path / "build"

    with pytest.raises(FetchError, match="tart has the wrong sum"):
        fetch_pinned([_pin("0" * 64), _pin()], folder, _opener())

    assert (folder / "tart.tar.gz.refused").read_bytes() == CONTENT
    assert not (folder / "tart.tar.gz").exists()
