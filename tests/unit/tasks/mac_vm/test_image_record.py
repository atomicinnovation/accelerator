import os
from datetime import UTC, datetime

import pytest

from tasks.mac_vm.image_record import ImageRecord

RECORD = ImageRecord("image-1", "5" * 64, datetime(2027, 1, 1, tzinfo=UTC), "c")


def test_a_record_is_read_as_it_was_written(tmp_path):
    (tmp_path / "image.json").write_text(RECORD.to_json())

    assert ImageRecord.read(tmp_path / "image.json") == RECORD


@pytest.mark.parametrize("trick", ["pipe", "link", "deep", "endless", "list"])
def test_a_trick_of_the_other_account_is_no_record(tmp_path, trick):
    path = tmp_path / "image.json"
    match trick:
        case "pipe":
            os.mkfifo(path)
        case "link":
            (tmp_path / "other").write_text(RECORD.to_json())
            path.symlink_to(tmp_path / "other")
        case "deep":
            path.write_text("[" * 60_000)
        case "endless":
            path.write_text(RECORD.to_json() + " " * 10**6)
        case "list":
            path.write_text("[]")

    assert ImageRecord.read(path) is None
