import json
from collections.abc import Iterable
from pathlib import Path

import pytest

from tasks.shared.baseline_inventory.ancestry import confirm_ancestry
from tasks.shared.baseline_inventory.choices import (
    RecordedChoices,
    parse_choices,
)
from tasks.shared.baseline_inventory.errors import AncestryContradictionError
from tests.unit.tasks.shared.baseline_inventory.recorded_choices import (
    LEFT_OUT_MACOS_5_CPUS,
    LEFT_OUT_RED,
    MAIN_RUN,
    MARKER_COMMIT,
    PULL_REQUEST_RUN,
    RUNTIME_PIN_GUARD_RUN,
    choices_document,
    run_ancestry,
)

MAIN_COMMIT = "1" * 40
PULL_REQUEST_COMMIT = "2" * 40
RUN_COMMITS = {
    MAIN_RUN: MAIN_COMMIT,
    PULL_REQUEST_RUN: PULL_REQUEST_COMMIT,
    LEFT_OUT_MACOS_5_CPUS: "3" * 40,
    LEFT_OUT_RED: "4" * 40,
    RUNTIME_PIN_GUARD_RUN: "5" * 40,
}


class RecordingAncestry:
    def __init__(
        self,
        held: Iterable[str],
        ancestry: Iterable[tuple[str, str]] = (),
    ) -> None:
        self._held = frozenset(held)
        self._ancestry = frozenset(ancestry)
        self.asked: list[tuple[str, str]] = []

    def has_commit(self, commit: str) -> bool:
        return commit in self._held

    def is_ancestor(self, ancestor: str, descendant: str) -> bool:
        self.asked.append((ancestor, descendant))
        return (ancestor, descendant) in self._ancestry


def _choices(**overrides) -> RecordedChoices:
    return parse_choices(
        json.dumps(choices_document(**overrides)), source=Path("c")
    )


def _with_the_pull_request_run_outside_the_marker() -> RecordedChoices:
    ancestry = choices_document()["ancestry"]
    ancestry[1] = run_ancestry(
        PULL_REQUEST_RUN,
        "2026-12-21T09:41:00Z",
        contains_the_opening_marker=False,
    )
    return _choices(ancestry=ancestry)


def test_ancestry_agreeing_with_the_repository_is_confirmed():
    lookup = RecordingAncestry(
        held={MARKER_COMMIT, MAIN_COMMIT, PULL_REQUEST_COMMIT},
        ancestry={(MARKER_COMMIT, MAIN_COMMIT)},
    )

    confirm_ancestry(
        _with_the_pull_request_run_outside_the_marker(), RUN_COMMITS, lookup
    )

    assert sorted(lookup.asked) == sorted(
        [(MARKER_COMMIT, MAIN_COMMIT), (MARKER_COMMIT, PULL_REQUEST_COMMIT)]
    )


def test_ancestry_the_repository_contradicts_is_refused():
    lookup = RecordingAncestry(
        held={MARKER_COMMIT, MAIN_COMMIT, PULL_REQUEST_COMMIT},
        ancestry={
            (MARKER_COMMIT, MAIN_COMMIT),
            (MARKER_COMMIT, PULL_REQUEST_COMMIT),
        },
    )

    with pytest.raises(AncestryContradictionError) as refused:
        confirm_ancestry(
            _with_the_pull_request_run_outside_the_marker(),
            RUN_COMMITS,
            lookup,
        )

    message = str(refused.value)
    assert PULL_REQUEST_RUN in message
    assert "PP-1045" in message
    assert "contained: false" in message
    assert "contains it" in message
    assert "; correct" in message


def test_a_contradiction_names_a_missing_containment_too():
    lookup = RecordingAncestry(
        held={MARKER_COMMIT, MAIN_COMMIT, PULL_REQUEST_COMMIT}
    )

    with pytest.raises(AncestryContradictionError) as refused:
        confirm_ancestry(_choices(), RUN_COMMITS, lookup)

    assert MAIN_RUN in str(refused.value)
    assert "contained: true" in str(refused.value)
    assert "does not contain it" in str(refused.value)


@pytest.mark.parametrize(
    "held",
    [
        {MAIN_COMMIT, PULL_REQUEST_COMMIT},
        {MARKER_COMMIT},
    ],
    ids=["marker absent", "run commits absent"],
)
def test_an_absent_commit_leaves_the_recorded_value_unchecked(held):
    lookup = RecordingAncestry(held=held)

    confirm_ancestry(_choices(), RUN_COMMITS, lookup)

    assert lookup.asked == []


def test_a_runs_commit_comes_from_its_record():
    lookup = RecordingAncestry(
        held={MARKER_COMMIT, MAIN_COMMIT, "9" * 40},
        ancestry={(MARKER_COMMIT, MAIN_COMMIT), (MARKER_COMMIT, "9" * 40)},
    )

    with pytest.raises(AncestryContradictionError, match="9" * 40):
        confirm_ancestry(
            _with_the_pull_request_run_outside_the_marker(),
            RUN_COMMITS | {PULL_REQUEST_RUN: "9" * 40},
            lookup,
        )


def test_an_unmerged_marker_is_never_asked_of_the_repository():
    lookup = RecordingAncestry(
        held={MARKER_COMMIT, MAIN_COMMIT, PULL_REQUEST_COMMIT},
        ancestry={
            (MARKER_COMMIT, MAIN_COMMIT),
            (MARKER_COMMIT, PULL_REQUEST_COMMIT),
        },
    )

    confirm_ancestry(_choices(), RUN_COMMITS, lookup)

    assert {ancestor for ancestor, _ in lookup.asked} == {MARKER_COMMIT}


def test_a_run_left_out_before_the_marker_is_confirmed_like_a_set_run():
    left_out_commit = RUN_COMMITS[LEFT_OUT_RED]
    lookup = RecordingAncestry(
        held={MARKER_COMMIT, MAIN_COMMIT, PULL_REQUEST_COMMIT, left_out_commit},
        ancestry={
            (MARKER_COMMIT, MAIN_COMMIT),
            (MARKER_COMMIT, PULL_REQUEST_COMMIT),
            (MARKER_COMMIT, left_out_commit),
        },
    )
    choices = _choices(
        runs_left_out=[
            {"run": LEFT_OUT_RED, "reason": "before-opening-marker"}
        ],
        ancestry=[
            *choices_document()["ancestry"],
            run_ancestry(
                LEFT_OUT_RED,
                "2026-12-21T09:42:00Z",
                contains_the_opening_marker=False,
            ),
        ],
    )

    with pytest.raises(AncestryContradictionError, match=LEFT_OUT_RED):
        confirm_ancestry(choices, RUN_COMMITS, lookup)
