from collections.abc import Mapping
from pathlib import Path

from tasks.shared.baseline_inventory.copy_digest import copy_digest

_TREE = {
    "attempt.json": b'{"id": 1}',
    "jobs/page-1.json": b'{"jobs": []}',
    "logs/attempt-1.zip": b"PK\x03\x04",
}


def _tree(root: Path, files: Mapping[str, bytes] = _TREE) -> Path:
    for relative, content in files.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    return root


def test_equal_trees_have_equal_digests(tmp_path):
    assert copy_digest(_tree(tmp_path / "one")) == copy_digest(
        _tree(tmp_path / "two")
    )


def test_a_changed_byte_changes_the_digest(tmp_path):
    changed = dict(_TREE) | {"attempt.json": b'{"id": 2}'}

    assert copy_digest(_tree(tmp_path / "one")) != copy_digest(
        _tree(tmp_path / "two", changed)
    )


def test_a_renamed_file_changes_the_digest(tmp_path):
    renamed = {
        "jobs/page-2.json" if path == "jobs/page-1.json" else path: content
        for path, content in _TREE.items()
    }

    assert copy_digest(_tree(tmp_path / "one")) != copy_digest(
        _tree(tmp_path / "two", renamed)
    )


def test_an_added_file_changes_the_digest(tmp_path):
    added = dict(_TREE) | {"workflow/abc.yml": b""}

    assert copy_digest(_tree(tmp_path / "one")) != copy_digest(
        _tree(tmp_path / "two", added)
    )


def test_the_record_read_from_the_copy_is_not_part_of_it(tmp_path):
    with_record = dict(_TREE) | {"record.json": b"{}"}

    assert copy_digest(_tree(tmp_path / "one")) == copy_digest(
        _tree(tmp_path / "two", with_record)
    )


def test_the_digest_is_taken_in_sorted_posix_path_order(tmp_path):
    root = _tree(tmp_path, {"a/z": b"second\n", "a.txt": b"first\n"})

    assert copy_digest(root) == (
        "sha256:22f8a826d858e7adc6031f65865b9cc111c47cf6ee90dca0b5c7bbe3d4a17954"
    )
