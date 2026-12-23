import json
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from tasks.shared.baseline_inventory.choices import ApiRead, RecordedChoices
from tasks.shared.baseline_inventory.errors import (
    IncompleteListingError,
    MisrecordedListingTimeError,
    StaleListingError,
    UncoveredListingRangeError,
    UnloggedEvidenceError,
)
from tasks.shared.baseline_inventory.listing_completeness import (
    refuse_incomplete_listings,
    refuse_misrecorded_listing_time,
    refuse_stale_listings,
    refuse_uncovered_listing_ranges,
)
from tasks.shared.baseline_inventory.saved_evidence import (
    EVERY_WORKFLOW,
    MAIN_RUNS,
    RUNTIME_PIN_GUARD_RUNS,
    DateRange,
    ListingRequest,
    SavedListing,
    read_listing,
)
from tasks.shared.baseline_inventory.window import BaselineWindow
from tests.unit.tasks.shared.baseline_inventory.recorded_choices import (
    api_read,
    choices_document,
)
from tests.unit.tasks.shared.baseline_inventory.saved_runs import (
    listed_run,
    saved_evidence,
    saved_listing,
)

START = datetime(2026, 12, 18, 10, tzinfo=UTC)
CUT_OFF = datetime(2026, 12, 20, 9, tzinfo=UTC)
HORIZON_END = datetime(2026, 12, 20, 11, tzinfo=UTC)
BASELINE_MAIN = datetime(2026, 12, 20, 8, tzinfo=UTC)
FRESH = HORIZON_END + timedelta(hours=1)
ONE_SECOND = timedelta(seconds=1)
GUARD_PATH = ".github/workflows/runtime-pin-guard.yml"
REPOSITORY = "atomic/accelerator"


def _window(start: datetime = START) -> BaselineWindow:
    return BaselineWindow(
        start=start,
        cut_off=CUT_OFF,
        first_improvement_merge=None,
        horizon_end=HORIZON_END,
        baseline_main_attempt=BASELINE_MAIN,
    )


def _slice(
    root: Path,
    name: str,
    scope,
    first: date,
    last: date,
    runs=(),
    *,
    read_end: datetime = FRESH,
    repository: str = REPOSITORY,
    **listing,
) -> SavedListing:
    path = saved_listing(root, name, list(runs), **listing)
    pages = read_listing(path)
    request = ListingRequest(name, repository, scope, DateRange(first, last))
    return SavedListing(
        name=name,
        path=path,
        runs=pages.runs,
        total_counts=pages.total_counts,
        read=ApiRead.model_validate_json(
            json.dumps(
                api_read(
                    request.render(),
                    started_at=(read_end - ONE_SECOND).isoformat(),
                    ended_at=read_end.isoformat(),
                    counted_by="pages",
                )
            )
        ),
    )


def _whole_listing(root: Path, *extra: SavedListing) -> dict:
    slices = [
        _slice(
            root,
            "main-runs-1",
            MAIN_RUNS,
            date(2026, 11, 18),
            date(2026, 12, 20),
        ),
        _slice(
            root,
            "all-runs-1",
            EVERY_WORKFLOW,
            date(2026, 11, 18),
            date(2026, 12, 20),
        ),
        _slice(
            root,
            "runtime-pin-guard-runs-1",
            RUNTIME_PIN_GUARD_RUNS,
            date(2026, 12, 16),
            date(2026, 12, 20),
        ),
        *extra,
    ]
    return {each.name: each for each in slices}


def _choices(listings: dict, taken_at: datetime = FRESH) -> RecordedChoices:
    document = choices_document()
    document["listing"] = {
        "taken_at": taken_at.isoformat(),
        "files": list(listings),
        "contending_workflows": [],
    }
    return RecordedChoices.model_validate_json(json.dumps(document))


def _covered(listings: dict, window: BaselineWindow | None = None) -> None:
    refuse_uncovered_listing_ranges(
        _choices(listings),
        saved_evidence(listings=listings),
        None,
        window or _window(),
    )


class TestRequiredListingDates:
    @pytest.mark.parametrize(
        ("scope", "first", "last"),
        [
            (MAIN_RUNS, date(2026, 11, 18), date(2026, 12, 20)),
            (EVERY_WORKFLOW, date(2026, 11, 18), date(2026, 12, 20)),
            (RUNTIME_PIN_GUARD_RUNS, date(2026, 12, 16), date(2026, 12, 20)),
        ],
        ids=str,
    )
    def test_each_scope_requires_its_dates(self, scope, first, last):
        assert _window().required_listing_dates(scope) == DateRange(first, last)

    def test_a_window_opening_a_second_before_midnight_requires_that_day(
        self,
    ):
        late = datetime(2026, 12, 18, 23, 59, 59, tzinfo=UTC)

        assert _window(late).required_listing_dates(MAIN_RUNS).first == (
            date(2026, 11, 18)
        )


class TestIncompleteListings:
    def test_a_listing_holding_every_run_it_counts_passes(self, tmp_path):
        listings = _whole_listing(tmp_path)

        refuse_incomplete_listings(
            _choices(listings), saved_evidence(listings=listings)
        )

    @pytest.mark.parametrize(
        ("runs", "counts", "words"),
        [
            ([listed_run(1), listed_run(2)], {"total_count": 3}, "3 runs"),
            ([listed_run(1)], {"total_count": 1001}, "split"),
        ],
        ids=["fewer runs than its count", "over a thousand"],
    )
    def test_an_incomplete_listing_is_refused_naming_it(
        self, tmp_path, runs, counts, words
    ):
        slice_ = _slice(
            tmp_path,
            "main-runs-2",
            MAIN_RUNS,
            date(2026, 12, 1),
            date(2026, 12, 2),
            runs,
            page_size=1,
            **counts,
        )
        listings = _whole_listing(tmp_path, slice_)

        with pytest.raises(IncompleteListingError) as refused:
            refuse_incomplete_listings(
                _choices(listings), saved_evidence(listings=listings)
            )

        assert str(slice_.path) in str(refused.value)
        assert words in str(refused.value)

    def test_pages_whose_counts_differ_are_refused(self, tmp_path):
        slice_ = _slice(
            tmp_path,
            "main-runs-2",
            MAIN_RUNS,
            date(2026, 12, 1),
            date(2026, 12, 2),
            [listed_run(1), listed_run(2)],
            page_size=1,
        )
        path = slice_.path
        pages = json.loads(path.read_text())
        pages[1]["total_count"] = 3
        path.write_text(json.dumps(pages))
        changed = SavedListing(
            name=slice_.name,
            path=path,
            runs=slice_.runs,
            total_counts=read_listing(path).total_counts,
            read=slice_.read,
        )
        listings = _whole_listing(tmp_path, changed)

        with pytest.raises(IncompleteListingError) as refused:
            refuse_incomplete_listings(
                _choices(listings), saved_evidence(listings=listings)
            )

        assert str(path) in str(refused.value)


class TestUncoveredListingRanges:
    def test_slices_covering_every_required_date_pass(self, tmp_path):
        _covered(_whole_listing(tmp_path))

    def test_abutting_and_overlapping_slices_pass(self, tmp_path):
        listings = _whole_listing(tmp_path)
        listings["main-runs-1"] = _slice(
            tmp_path,
            "main-runs-1",
            MAIN_RUNS,
            date(2026, 11, 18),
            date(2026, 12, 1),
        )
        for each in (
            _slice(
                tmp_path,
                "main-runs-2",
                MAIN_RUNS,
                date(2026, 12, 2),
                date(2026, 12, 10),
            ),
            _slice(
                tmp_path,
                "main-runs-3",
                MAIN_RUNS,
                date(2026, 12, 5),
                date(2026, 12, 20),
            ),
        ):
            listings[each.name] = each

        _covered(listings)

    def test_a_scope_with_a_days_gap_is_refused_naming_the_day(self, tmp_path):
        listings = _whole_listing(tmp_path)
        listings["main-runs-1"] = _slice(
            tmp_path,
            "main-runs-1",
            MAIN_RUNS,
            date(2026, 11, 18),
            date(2026, 12, 1),
        )
        listings["main-runs-2"] = _slice(
            tmp_path,
            "main-runs-2",
            MAIN_RUNS,
            date(2026, 12, 3),
            date(2026, 12, 20),
        )

        with pytest.raises(UncoveredListingRangeError) as refused:
            _covered(listings)

        assert "2026-12-02" in str(refused.value)
        assert "main.yml" in str(refused.value)

    @pytest.mark.parametrize(
        ("first", "last", "day"),
        [
            (date(2026, 11, 19), date(2026, 12, 20), "2026-11-18"),
            (date(2026, 11, 18), date(2026, 12, 19), "2026-12-20"),
        ],
        ids=["a day late", "a day early"],
    )
    def test_a_scope_starting_late_or_ending_early_is_refused(
        self, tmp_path, first, last, day
    ):
        listings = _whole_listing(tmp_path)
        listings["all-runs-1"] = _slice(
            tmp_path, "all-runs-1", EVERY_WORKFLOW, first, last
        )

        with pytest.raises(UncoveredListingRangeError) as refused:
            _covered(listings)

        assert day in str(refused.value)

    def test_a_listed_run_created_outside_its_reads_dates_is_refused(
        self, tmp_path
    ):
        outside = listed_run(7, created_at="2026-12-21T00:00:00Z")
        listings = _whole_listing(tmp_path)
        listings["main-runs-1"] = _slice(
            tmp_path,
            "main-runs-1",
            MAIN_RUNS,
            date(2026, 11, 18),
            date(2026, 12, 20),
            [outside],
        )

        with pytest.raises(UncoveredListingRangeError) as refused:
            _covered(listings)

        assert "run 7" in str(refused.value)

    def test_a_run_of_another_workflow_in_a_one_workflow_slice_is_refused(
        self, tmp_path
    ):
        guard = listed_run(
            8, path=GUARD_PATH, created_at="2026-12-19T00:00:00Z"
        )
        listings = _whole_listing(tmp_path)
        listings["main-runs-1"] = _slice(
            tmp_path,
            "main-runs-1",
            MAIN_RUNS,
            date(2026, 11, 18),
            date(2026, 12, 20),
            [guard],
        )

        with pytest.raises(UncoveredListingRangeError) as refused:
            _covered(listings)

        assert "run 8" in str(refused.value)


    def test_a_slice_of_another_repository_is_refused_naming_both(
        self, tmp_path
    ):
        listings = _whole_listing(tmp_path)
        listings["main-runs-1"] = _slice(
            tmp_path,
            "main-runs-1",
            MAIN_RUNS,
            date(2026, 11, 18),
            date(2026, 12, 20),
            repository="a-fork/accelerator",
        )

        with pytest.raises(UncoveredListingRangeError) as refused:
            _covered(listings)

        message = str(refused.value)
        assert str(listings["main-runs-1"].path) in message
        assert "a-fork/accelerator" in message
        assert REPOSITORY in message

    def test_a_slice_no_read_names_is_refused_when_checked_alone(
        self, tmp_path
    ):
        listings = _whole_listing(tmp_path)
        listings["main-runs-1"] = replace(listings["main-runs-1"], read=None)

        with pytest.raises(UnloggedEvidenceError) as refused:
            _covered(listings)

        assert str(listings["main-runs-1"].path) in str(refused.value)


class TestStaleListings:
    def test_a_listing_read_before_the_horizon_end_is_refused(self, tmp_path):
        stale_at = HORIZON_END - ONE_SECOND
        listings = _whole_listing(tmp_path)
        listings["main-runs-1"] = _slice(
            tmp_path,
            "main-runs-1",
            MAIN_RUNS,
            date(2026, 11, 18),
            date(2026, 12, 20),
            read_end=stale_at,
        )
        fresh = _slice(
            tmp_path,
            "main-runs-2",
            MAIN_RUNS,
            date(2026, 11, 18),
            date(2026, 12, 20),
        )
        listings[fresh.name] = fresh

        with pytest.raises(StaleListingError) as refused:
            refuse_stale_listings(
                _choices(listings),
                saved_evidence(listings=listings),
                None,
                _window(),
            )

        message = str(refused.value)
        assert str(listings["main-runs-1"].path) in message
        assert stale_at.isoformat() in message
        assert HORIZON_END.isoformat() in message

    def test_listings_read_at_the_horizon_end_pass(self, tmp_path):
        listings = _whole_listing(tmp_path)

        refuse_stale_listings(
            _choices(listings),
            saved_evidence(listings=listings),
            None,
            _window(),
        )


class TestTheListingTime:
    def test_the_latest_listing_read_end_passes(self, tmp_path):
        listings = _whole_listing(tmp_path)

        refuse_misrecorded_listing_time(
            _choices(listings), saved_evidence(listings=listings)
        )

    def test_a_listing_time_a_second_early_is_refused_printing_the_derived(
        self, tmp_path
    ):
        listings = _whole_listing(tmp_path)

        with pytest.raises(MisrecordedListingTimeError) as refused:
            refuse_misrecorded_listing_time(
                _choices(listings, FRESH - ONE_SECOND),
                saved_evidence(listings=listings),
            )

        assert '"taken_at": "2026-12-20T12:00:00Z"' in str(refused.value)
