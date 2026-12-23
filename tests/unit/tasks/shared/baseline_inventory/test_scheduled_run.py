import json
from datetime import UTC, datetime

import pytest

from tasks.shared.baseline_inventory.choices import RecordedChoices
from tasks.shared.baseline_inventory.errors import (
    SupersededRuntimePinGuardRunError,
    UnconfirmedSupersededScheduledRunError,
    UnfetchedRuntimePinGuardRunError,
)
from tasks.shared.baseline_inventory.saved_evidence import (
    EVERY_WORKFLOW,
    RUNTIME_PIN_GUARD_RUNS,
    SavedCopy,
)
from tasks.shared.baseline_inventory.scheduled_run import (
    refuse_superseded_runtime_pin_guard_run,
    refuse_unconfirmed_superseded_scheduled_runs,
)
from tasks.shared.baseline_inventory.window import BaselineWindow
from tests.unit.tasks.shared.baseline_inventory.recorded_choices import (
    LEFT_OUT_MACOS_5_CPUS,
    LEFT_OUT_RED,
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
GUARD_PATH = ".github/workflows/runtime-pin-guard.yml"


def _guard(run_id: int, created_at: str, **changes) -> dict:
    fields = {"path": GUARD_PATH, "event": "schedule", "created_at": created_at}
    return listed_run(run_id, **(fields | changes))


SCHEDULED = _guard(105, "2026-12-20T06:17:00Z")
LATER = _guard(108, "2026-12-20T07:00:00Z")


def _evidence(root, runs, *, copies=(), scope=RUNTIME_PIN_GUARD_RUNS):
    listing = loaded_listing(
        root, "runtime-pin-guard-runs-1", list(runs), scope=scope
    )
    return saved_evidence(
        listings={listing.name: listing},
        copies={run: SavedCopy(run, 4) for run in copies},
    )


def _choices(**changes) -> RecordedChoices:
    return RecordedChoices.model_validate_json(
        json.dumps(choices_document(**changes))
    )


def _refuse(evidence, choices=None) -> None:
    refuse_superseded_runtime_pin_guard_run(
        choices or _choices(), evidence, None, WINDOW
    )


class TestTheScheduledRun:
    def test_the_latest_run_before_the_baseline_main_run_passes(self, tmp_path):
        _refuse(_evidence(tmp_path, [SCHEDULED]))

    def test_a_run_created_at_or_after_the_baseline_main_run_is_passed_over(
        self, tmp_path
    ):
        at_the_baseline = _guard(109, "2026-12-20T08:00:00Z")

        _refuse(_evidence(tmp_path, [SCHEDULED, at_the_baseline]))

    @pytest.mark.parametrize(
        "later",
        [LATER, _guard(108, "2026-12-20T07:00:00Z", event="workflow_dispatch")],
        ids=["a later scheduled run", "a later dispatched run"],
    )
    def test_an_older_run_when_the_latest_has_a_copy_is_superseded(
        self, tmp_path, later
    ):
        with pytest.raises(SupersededRuntimePinGuardRunError) as refused:
            _refuse(_evidence(tmp_path, [SCHEDULED, later], copies=("108/1",)))

        message = str(refused.value)
        assert "108/1" in message
        assert "superseded-scheduled-run" in message

    def test_an_older_run_when_the_latest_has_no_copy_is_unfetched(
        self, tmp_path
    ):
        with pytest.raises(UnfetchedRuntimePinGuardRunError) as refused:
            _refuse(_evidence(tmp_path, [SCHEDULED, LATER]))

        assert "108/1" in str(refused.value)


def _left_out_superseded(run: str) -> RecordedChoices:
    return _choices(
        runs_left_out=[
            {"run": LEFT_OUT_MACOS_5_CPUS, "reason": "does-not-qualify"},
            {"run": LEFT_OUT_RED, "reason": "does-not-qualify"},
            {"run": run, "reason": "superseded-scheduled-run"},
        ]
    )


class TestSupersededScheduledRuns:
    def test_a_listed_older_guard_run_left_out_as_superseded_passes(
        self, tmp_path
    ):
        older = _guard(104, "2026-12-19T06:17:00Z")

        refuse_unconfirmed_superseded_scheduled_runs(
            _left_out_superseded("104/2"),
            _evidence(tmp_path, [older, SCHEDULED]),
            None,
            WINDOW,
        )

    def test_one_no_guard_slice_lists_is_refused(self, tmp_path):
        older = _guard(104, "2026-12-19T06:17:00Z")

        with pytest.raises(UnconfirmedSupersededScheduledRunError) as refused:
            refuse_unconfirmed_superseded_scheduled_runs(
                _left_out_superseded("104/2"),
                _evidence(tmp_path, [older, SCHEDULED], scope=EVERY_WORKFLOW),
                None,
                WINDOW,
            )

        assert "104/2" in str(refused.value)

    def test_the_scheduled_run_itself_left_out_as_superseded_is_refused(
        self, tmp_path
    ):
        choices = _left_out_superseded("105/2")

        with pytest.raises(UnconfirmedSupersededScheduledRunError) as refused:
            refuse_unconfirmed_superseded_scheduled_runs(
                choices, _evidence(tmp_path, [SCHEDULED]), None, WINDOW
            )

        assert "105/2" in str(refused.value)
