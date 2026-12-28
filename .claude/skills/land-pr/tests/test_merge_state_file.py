import json

import pytest


@pytest.fixture
def merge(script):
    return script("merge_state_file").merge


def test_a_change_on_one_side_is_kept(merge):
    assert merge({"a": 1}, {"a": 2}, {"a": 1}) == ({"a": 2}, [])
    assert merge({"a": 1}, {"a": 1}, {"a": 3}) == ({"a": 3}, [])


def test_the_same_change_on_both_sides_is_kept_once(merge):
    assert merge({"a": 1}, {"a": 2}, {"a": 2}) == ({"a": 2}, [])


def test_keys_added_on_each_side_are_both_kept(merge):
    merged, conflicts = merge({}, {"ours": 1}, {"theirs": 2})

    assert merged == {"ours": 1, "theirs": 2}
    assert conflicts == []


def test_records_changed_in_different_fields_are_merged(merge):
    base = {"items": {"0042": {"status": "draft", "hash": "x"}}}
    ours = {"items": {"0042": {"status": "ready", "hash": "x"}}}
    theirs = {"items": {"0042": {"status": "draft", "hash": "y"}}}

    merged, conflicts = merge(base, ours, theirs)

    assert merged == {"items": {"0042": {"status": "ready", "hash": "y"}}}
    assert conflicts == []


def test_a_value_changed_differently_on_both_sides_conflicts(merge):
    _, conflicts = merge(
        {"items": {"0042": {"status": "draft"}}},
        {"items": {"0042": {"status": "ready"}}},
        {"items": {"0042": {"status": "done"}}},
    )

    assert conflicts == ["items/0042/status"]


def test_a_key_removed_on_one_side_and_untouched_on_the_other_goes(merge):
    assert merge({"a": 1, "b": 2}, {"a": 1}, {"a": 1, "b": 2}) == (
        {"a": 1},
        [],
    )


def test_a_key_removed_on_one_side_and_changed_on_the_other_conflicts(
    merge,
):
    _, conflicts = merge({"a": 1, "b": 2}, {"a": 1}, {"a": 1, "b": 3})

    assert conflicts == ["b"]


def test_lists_changed_on_both_sides_keep_every_new_entry(merge):
    merged, conflicts = merge(
        {"ids": ["a"]}, {"ids": ["a", "b"]}, {"ids": ["a", "c"]}
    )

    assert merged == {"ids": ["a", "b", "c"]}
    assert conflicts == []


def test_lists_lose_entries_removed_on_either_side(merge):
    merged, _ = merge(
        {"ids": ["a", "b", "c"]},
        {"ids": ["a", "c"]},
        {"ids": ["a", "b", "c", "d"]},
    )

    assert merged == {"ids": ["a", "c", "d"]}


def write(path, value):
    path.write_text(json.dumps(value))
    return str(path)


def test_the_merged_file_is_written_where_asked(script, tmp_path):
    output = tmp_path / "merged.json"
    status = script("merge_state_file").main(
        [
            write(tmp_path / "base.json", {"a": 1}),
            write(tmp_path / "ours.json", {"a": 2}),
            write(tmp_path / "theirs.json", {"a": 1, "b": 1}),
            "--into",
            str(output),
        ]
    )

    assert status == 0
    assert output.read_text() == '{\n  "a": 2,\n  "b": 1\n}\n'


def test_conflicts_are_named_and_nothing_is_written(script, tmp_path, capsys):
    output = tmp_path / "merged.json"
    status = script("merge_state_file").main(
        [
            write(tmp_path / "base.json", {"a": 1}),
            write(tmp_path / "ours.json", {"a": 2}),
            write(tmp_path / "theirs.json", {"a": 3}),
            "--into",
            str(output),
        ]
    )

    assert status == 1
    assert not output.exists()
    assert capsys.readouterr().err == "conflict: a\n"
