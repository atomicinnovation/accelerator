import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from tasks.shared.baseline_inventory.choices import ApiRead, RecordedChoices
from tasks.shared.baseline_inventory.errors import (
    MisrecordedImprovementMergeError,
    StaleImprovementPullRequestError,
)
from tasks.shared.baseline_inventory.improvement_merges import (
    refuse_misrecorded_improvement_merges,
    refuse_stale_improvement_pull_requests,
)
from tasks.shared.baseline_inventory.saved_evidence import (
    PullRequest,
    SavedPullRequest,
)
from tests.unit.tasks.shared.baseline_inventory.recorded_choices import (
    MARKER_COMMIT,
    OPENING_MARKER,
    UNMERGED_MARKER,
    api_read,
    choices_document,
    merged_marker,
    unmerged_marker,
)
from tests.unit.tasks.shared.baseline_inventory.saved_runs import (
    saved_evidence,
)

CUT_OFF = datetime(2026, 12, 20, tzinfo=UTC)
ONE_SECOND = timedelta(seconds=1)
FIRST_MERGE = datetime(2026, 12, 21, 9, tzinfo=UTC)
LATER_MERGE = datetime(2026, 12, 21, 11, tzinfo=UTC)
EARLY_MERGE = datetime(2026, 12, 19, tzinfo=UTC)
FIRST_COMMIT = "d" * 40
LATER_COMMIT = "e" * 40
MARKER_PULL_REQUEST = 270


def _improvement(item: str, number: int, pull_request: int | None) -> dict:
    return {"item": item, "number": number, "pull_request": pull_request}


IMPROVEMENTS = [
    _improvement("PP-1039", 1, 240),
    _improvement(UNMERGED_MARKER, 2, MARKER_PULL_REQUEST),
    _improvement("PP-1015", 3, 260),
    _improvement("PP-1024", 16, 261),
    _improvement("PP-1018", 5, None),
]


def _choices(**changes) -> RecordedChoices:
    document = choices_document(
        children_checked={
            "items": ["PP-1015", "PP-1024"],
            "improvements": IMPROVEMENTS,
            "checked_at": "2026-12-21T09:30:00Z",
        },
        first_improvement_merge={
            "item": "PP-1015",
            "commit": FIRST_COMMIT,
            "merged_at": FIRST_MERGE.isoformat(),
        },
    )
    return RecordedChoices.model_validate_json(json.dumps(document | changes))


def _pull_request(
    number: int,
    merged_at: datetime | None = None,
    merge_commit: str | None = None,
    read_end: datetime = CUT_OFF + timedelta(hours=1),
) -> SavedPullRequest:
    return SavedPullRequest(
        pull_request=PullRequest(
            number=number,
            title="t",
            body=None,
            head_branch="b",
            merged_at=merged_at,
            merge_commit=merge_commit,
            commits=(),
        ),
        path=Path(f"pull-requests/{number}/pull.json"),
        read=ApiRead.model_validate_json(
            json.dumps(
                api_read(
                    f"pull request {number}",
                    started_at=(read_end - ONE_SECOND).isoformat(),
                    ended_at=read_end.isoformat(),
                )
            )
        ),
    )


def _evidence(**pull_requests: SavedPullRequest):
    saved = {
        240: _pull_request(240, EARLY_MERGE, "1" * 40),
        MARKER_PULL_REQUEST: _pull_request(MARKER_PULL_REQUEST),
        260: _pull_request(260, FIRST_MERGE, FIRST_COMMIT),
        261: _pull_request(261, LATER_MERGE, LATER_COMMIT),
    }
    for number, pull_request in pull_requests.items():
        saved[int(number.removeprefix("n"))] = pull_request
    return saved_evidence(pull_requests=saved)


def _refuse(choices: RecordedChoices, evidence) -> None:
    refuse_misrecorded_improvement_merges(choices, evidence)


class TestTheFirstImprovementMerge:
    def test_values_agreeing_with_the_saved_pull_requests_pass(self):
        _refuse(_choices(), _evidence())

    def test_an_earlier_merge_of_the_first_or_second_improvement_passes(self):
        _refuse(_choices(), _evidence(n270=_pull_request(270)))

    @pytest.mark.parametrize(
        "recorded",
        [
            {
                "item": "PP-1015",
                "commit": FIRST_COMMIT,
                "merged_at": (FIRST_MERGE + ONE_SECOND).isoformat(),
            },
            {
                "item": "PP-1024",
                "commit": LATER_COMMIT,
                "merged_at": LATER_MERGE.isoformat(),
            },
            {
                "item": "PP-1015",
                "commit": LATER_COMMIT,
                "merged_at": FIRST_MERGE.isoformat(),
            },
            None,
        ],
        ids=["a second late", "a later merge", "another commit", "null"],
    )
    def test_a_misrecorded_merge_is_refused_printing_the_derived_one(
        self, recorded
    ):
        with pytest.raises(MisrecordedImprovementMergeError) as refused:
            _refuse(_choices(first_improvement_merge=recorded), _evidence())

        assert (
            '"first_improvement_merge": {"item": "PP-1015", "commit": '
            f'"{FIRST_COMMIT}", "merged_at": "2026-12-21T09:00:00Z"}}'
        ) in str(refused.value)

    def test_a_merge_recorded_when_none_has_merged_is_refused_as_null(self):
        unmerged = _evidence(n260=_pull_request(260), n261=_pull_request(261))

        with pytest.raises(MisrecordedImprovementMergeError) as refused:
            _refuse(_choices(), unmerged)

        assert '"first_improvement_merge": null' in str(refused.value)

    def test_no_merge_recorded_when_none_has_merged_passes(self):
        unmerged = _evidence(n260=_pull_request(260), n261=_pull_request(261))

        _refuse(_choices(first_improvement_merge=None), unmerged)

    def test_an_open_pull_request_with_a_merge_commit_has_not_merged(self):
        open_with_a_test_merge = _evidence(
            n260=_pull_request(260, None, FIRST_COMMIT),
            n261=_pull_request(261),
        )

        with pytest.raises(MisrecordedImprovementMergeError):
            _refuse(_choices(), open_with_a_test_merge)


def _markers(marker_merge: dict) -> list[dict]:
    return [
        merged_marker(OPENING_MARKER, MARKER_COMMIT),
        {"name": UNMERGED_MARKER, "merge": marker_merge},
    ]


MARKER_MERGED_AT = datetime(2026, 12, 21, 10, tzinfo=UTC)
MARKER_MERGE = "a" * 40


class TestAMarkerNamedForAnImprovement:
    def test_an_unmerged_marker_whose_pull_request_is_open_passes(self):
        _refuse(_choices(), _evidence())

    def test_a_merged_marker_agreeing_with_its_pull_request_passes(self):
        merged = merged_marker(
            UNMERGED_MARKER, MARKER_MERGE, MARKER_MERGED_AT.isoformat()
        )

        _refuse(
            _choices(ancestry_markers=_markers(merged["merge"])),
            _evidence(n270=_pull_request(270, MARKER_MERGED_AT, MARKER_MERGE)),
        )

    def test_one_recorded_as_not_merged_when_its_pull_request_has_is_refused(
        self,
    ):
        with pytest.raises(MisrecordedImprovementMergeError) as refused:
            _refuse(
                _choices(),
                _evidence(
                    n270=_pull_request(270, MARKER_MERGED_AT, MARKER_MERGE)
                ),
            )

        assert UNMERGED_MARKER in str(refused.value)
        assert (
            f'"merge": {{"standing": "merged", "commit": "{MARKER_MERGE}", '
            f'"merged_at": "2026-12-21T10:00:00Z"}}'
        ) in str(refused.value)

    @pytest.mark.parametrize(
        "saved",
        [
            _pull_request(MARKER_PULL_REQUEST),
            _pull_request(MARKER_PULL_REQUEST, None, MARKER_MERGE),
        ],
        ids=["open", "open with a test merge commit"],
    )
    def test_one_recorded_as_merged_when_its_pull_request_is_open_is_refused(
        self, saved
    ):
        merged = merged_marker(
            UNMERGED_MARKER, MARKER_MERGE, MARKER_MERGED_AT.isoformat()
        )

        with pytest.raises(MisrecordedImprovementMergeError) as refused:
            _refuse(
                _choices(ancestry_markers=_markers(merged["merge"])),
                _evidence(n270=saved),
            )

        assert '"standing": "not merged"' in str(refused.value)

    @pytest.mark.parametrize(
        ("commit", "merged_at"),
        [
            ("b" * 40, MARKER_MERGED_AT),
            (MARKER_MERGE, MARKER_MERGED_AT + ONE_SECOND),
        ],
        ids=["another commit", "another time"],
    )
    def test_one_merged_with_another_commit_or_time_is_refused(
        self, commit, merged_at
    ):
        merged = merged_marker(UNMERGED_MARKER, commit, merged_at.isoformat())

        with pytest.raises(MisrecordedImprovementMergeError):
            _refuse(
                _choices(ancestry_markers=_markers(merged["merge"])),
                _evidence(
                    n270=_pull_request(270, MARKER_MERGED_AT, MARKER_MERGE)
                ),
            )

    def test_an_unmerged_marker_of_another_name_is_not_compared(self):
        _refuse(
            _choices(
                ancestry_markers=[
                    merged_marker(OPENING_MARKER, MARKER_COMMIT),
                    unmerged_marker("PP-1070"),
                ],
                ancestry=[],
                the_set=[],
                window_opening={
                    "opening_run": "105/1",
                    "opening_marker": OPENING_MARKER,
                },
                contract_bugs=[],
                pull_request_evidence=[],
                api_reads=[],
            ),
            _evidence(n270=_pull_request(270, MARKER_MERGED_AT, MARKER_MERGE)),
        )


class TestStaleImprovementPullRequests:
    def test_a_pull_request_read_exactly_at_the_cut_off_passes(self):
        refuse_stale_improvement_pull_requests(
            _choices(),
            _evidence(
                n260=_pull_request(260, FIRST_MERGE, FIRST_COMMIT, CUT_OFF)
            ),
        )

    def test_one_read_before_the_cut_off_is_refused_naming_it_and_both_times(
        self,
    ):
        early = CUT_OFF - ONE_SECOND

        with pytest.raises(StaleImprovementPullRequestError) as refused:
            refuse_stale_improvement_pull_requests(
                _choices(),
                _evidence(
                    n260=_pull_request(260, FIRST_MERGE, FIRST_COMMIT, early)
                ),
            )

        message = str(refused.value)
        assert "pull-requests/260/pull.json" in message
        assert early.isoformat() in message
        assert CUT_OFF.isoformat() in message
