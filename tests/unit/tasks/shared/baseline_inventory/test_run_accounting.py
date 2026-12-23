import json
from datetime import UTC, datetime

import pytest

from tasks.shared.baseline_inventory.choices import RecordedChoices
from tasks.shared.baseline_inventory.errors import (
    UnaccountedListedRunError,
    UnfetchedListedRunError,
)
from tasks.shared.baseline_inventory.run_accounting import (
    refuse_unaccounted_listed_runs,
    refuse_unfetched_listed_runs,
)
from tasks.shared.baseline_inventory.saved_evidence import SavedCopy
from tasks.shared.baseline_inventory.window import BaselineWindow
from tests.unit.tasks.shared.baseline_inventory.recorded_choices import (
    LEFT_OUT_MACOS_5_CPUS,
    MAIN_RUN,
    choices_document,
)
from tests.unit.tasks.shared.baseline_inventory.saved_runs import (
    listed_run,
    loaded_listing,
    saved_evidence,
)

WINDOW = BaselineWindow(
    start=datetime(2026, 12, 18, 10, tzinfo=UTC),
    cut_off=datetime(2026, 12, 20, 9, tzinfo=UTC),
    first_improvement_merge=None,
    horizon_end=datetime(2026, 12, 20, 11, tzinfo=UTC),
    baseline_main_attempt=datetime(2026, 12, 20, 8, tzinfo=UTC),
)
CHOICES = RecordedChoices.model_validate_json(json.dumps(choices_document()))
GUARD_PATH = ".github/workflows/runtime-pin-guard.yml"
IN_THE_WINDOW = "2026-12-19T00:00:00Z"
BEFORE_THE_WINDOW = "2026-12-17T00:00:00Z"
AFTER_THE_CUT_OFF = "2026-12-21T00:00:00Z"


def _evidence(root, *listings, copies=()):
    loaded = {}
    for index, runs in enumerate(listings, start=1):
        listing = loaded_listing(
            root,
            f"main-runs-{index}",
            runs,
            read_end=f"2026-12-22T0{index}:00:00Z",
        )
        loaded[listing.name] = listing
    return saved_evidence(
        listings=loaded, copies={run: SavedCopy(run, 30) for run in copies}
    )


def _unfetched(evidence) -> None:
    refuse_unfetched_listed_runs(CHOICES, evidence, None, WINDOW)


class TestUnfetchedListedRuns:
    @pytest.mark.parametrize(
        ("run", "missing"),
        [
            (listed_run(7, created_at=IN_THE_WINDOW), "7/1"),
            (
                listed_run(
                    7,
                    attempt=2,
                    created_at="2026-12-10T00:00:00Z",
                    run_started_at=IN_THE_WINDOW,
                ),
                "7/2",
            ),
            (
                listed_run(
                    7,
                    attempt=3,
                    created_at=BEFORE_THE_WINDOW,
                    run_started_at=AFTER_THE_CUT_OFF,
                ),
                "7/2",
            ),
        ],
        ids=[
            "a first attempt in the window",
            "a re-run of a run created before the window",
            "an attempt between the first and the latest",
        ],
    )
    def test_a_required_attempt_with_no_copy_is_refused_naming_it(
        self, tmp_path, run, missing
    ):
        with pytest.raises(UnfetchedListedRunError) as refused:
            _unfetched(_evidence(tmp_path, [run]))

        assert missing in str(refused.value)

    def test_every_required_attempt_with_a_copy_passes(self, tmp_path):
        runs = [
            listed_run(7, created_at=IN_THE_WINDOW),
            listed_run(
                8,
                attempt=3,
                created_at=BEFORE_THE_WINDOW,
                run_started_at=AFTER_THE_CUT_OFF,
            ),
        ]

        _unfetched(_evidence(tmp_path, runs, copies=("7/1", "8/2")))

    def test_an_attempt_after_the_cut_off_is_not_required(self, tmp_path):
        _unfetched(
            _evidence(tmp_path, [listed_run(7, created_at=AFTER_THE_CUT_OFF)])
        )

    def test_a_run_of_another_workflow_is_not_required(self, tmp_path):
        guard = listed_run(7, path=GUARD_PATH, created_at=IN_THE_WINDOW)

        _unfetched(_evidence(tmp_path, [guard]))

    def test_a_newer_attempt_only_the_later_slice_lists_is_required(
        self, tmp_path
    ):
        earlier = [listed_run(7, created_at=IN_THE_WINDOW)]
        later = [
            listed_run(
                7,
                attempt=2,
                created_at=IN_THE_WINDOW,
                run_started_at="2026-12-19T06:00:00Z",
            )
        ]

        with pytest.raises(UnfetchedListedRunError) as refused:
            _unfetched(_evidence(tmp_path, earlier, later, copies=("7/1",)))

        assert "7/2" in str(refused.value)


class TestUnaccountedListedRuns:
    def test_a_copied_attempt_in_the_window_in_no_list_is_refused(
        self, tmp_path
    ):
        evidence = _evidence(
            tmp_path,
            [listed_run(106, created_at=IN_THE_WINDOW)],
            copies=("106/1",),
        )

        with pytest.raises(UnaccountedListedRunError) as refused:
            refuse_unaccounted_listed_runs(CHOICES, evidence, None, WINDOW)

        assert "106/1" in str(refused.value)

    def test_a_copied_attempt_in_a_list_passes(self, tmp_path):
        evidence = _evidence(
            tmp_path,
            [listed_run(101, created_at=IN_THE_WINDOW)],
            copies=(MAIN_RUN,),
        )

        refuse_unaccounted_listed_runs(CHOICES, evidence, None, WINDOW)

    def test_a_middle_attempt_left_out_after_the_cut_off_is_accounted(
        self, tmp_path
    ):
        choices = RecordedChoices.model_validate_json(
            json.dumps(
                choices_document(
                    runs_left_out=[
                        {"run": "103/2", "reason": "after-the-cut-off"},
                        {
                            "run": LEFT_OUT_MACOS_5_CPUS,
                            "reason": "does-not-qualify",
                        },
                        {"run": "104/1", "reason": "does-not-qualify"},
                    ]
                )
            )
        )
        evidence = _evidence(
            tmp_path,
            [
                listed_run(
                    103,
                    attempt=3,
                    created_at=BEFORE_THE_WINDOW,
                    run_started_at=AFTER_THE_CUT_OFF,
                )
            ],
            copies=("103/2",),
        )

        refuse_unaccounted_listed_runs(choices, evidence, None, WINDOW)
