from datetime import UTC, datetime

import pytest

from tasks.mac_vm.answers import commit, found_at, moment, number, number_in


@pytest.mark.parametrize("value", ["7", True, 0, -1, 7.0, None, [7]])
def test_only_a_whole_positive_number_is_a_number(value):
    assert number(value) is None
    assert number(7) == 7


@pytest.mark.parametrize(
    "value", ["", "07", "+7", "7\n", "\u0667", "1e3", None]
)
def test_only_plain_digits_are_a_number_in_a_text(value):
    assert number_in(value) is None
    assert number_in("7") == 7


@pytest.mark.parametrize("value", ["main", "A" * 40, "a" * 41, "a" * 39, None])
def test_only_a_whole_sum_is_a_commit(value):
    assert commit(value) is None
    assert commit("a" * 40) == "a" * 40


@pytest.mark.parametrize(
    "value",
    [
        "2026-12-30",
        "2026-12-30T10:00:00",
        "2026-12-30T10:00:00+02:00",
        "2026-13-30T10:00:00Z",
        "2026-12-30T10:00:00Z\n",
        1798538719,
        None,
    ],
)
def test_only_githubs_form_of_a_moment_is_one(value):
    assert moment(value) is None
    assert moment("2026-12-30T10:00:00Z") == datetime(
        2026, 12, 30, 10, tzinfo=UTC
    )


def test_a_look_past_the_end_finds_nothing():
    document = {"head": {"repo": None}}

    assert found_at(document, "head", "repo", "full_name") is None
    assert found_at(document, "head") == {"repo": None}
