import json
from datetime import UTC, datetime

import pytest

from tasks.shared.baseline_inventory.choices import RecordedChoices
from tasks.shared.baseline_inventory.contending_runs import (
    refuse_unrecorded_contending_runs,
    refuse_unsaved_contending_runs,
)
from tasks.shared.baseline_inventory.errors import (
    UnrecordedContendingRunError,
    UnsavedContendingRunError,
)
from tasks.shared.baseline_inventory.saved_evidence import EVERY_WORKFLOW
from tasks.shared.baseline_inventory.window import BaselineWindow
from tests.unit.tasks.shared.baseline_inventory.recorded_choices import (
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
EXPERIMENT = listed_run(
    950,
    attempt=2,
    head_branch="ci-experiment/e1",
    created_at="2026-12-19T00:00:00Z",
    updated_at="2026-12-19T01:00:00Z",
)
PROBE = listed_run(
    960,
    head_branch="main",
    path=".github/workflows/ci-experiment.yml",
    created_at="2026-12-19T00:00:00Z",
)


def _choices(*recorded: str) -> RecordedChoices:
    return RecordedChoices.model_validate_json(
        json.dumps(
            choices_document(
                contending_runs=[
                    {"run": run, "kind": "experiment"} for run in recorded
                ]
            )
        )
    )


def _evidence(root, *runs, saved=()):
    listing = loaded_listing(
        root, "all-runs-1", list(runs), scope=EVERY_WORKFLOW
    )
    return saved_evidence(
        listings={listing.name: listing},
        contending_jobs=dict.fromkeys(saved, ()),
    )


def _unsaved(choices, evidence) -> None:
    refuse_unsaved_contending_runs(choices, evidence, None, WINDOW)


class TestUnsavedContendingRuns:
    def test_an_attempt_with_no_saved_jobs_page_is_refused_naming_it(
        self, tmp_path
    ):
        with pytest.raises(UnsavedContendingRunError) as refused:
            _unsaved(
                _choices(), _evidence(tmp_path, EXPERIMENT, saved=("950/2",))
            )

        assert "950/1" in str(refused.value)

    def test_a_run_of_a_contending_workflow_is_required(self, tmp_path):
        with pytest.raises(UnsavedContendingRunError) as refused:
            _unsaved(_choices(), _evidence(tmp_path, PROBE))

        assert "960/1" in str(refused.value)

    def test_every_attempt_saved_passes(self, tmp_path):
        _unsaved(
            _choices(),
            _evidence(
                tmp_path, EXPERIMENT, PROBE, saved=("950/1", "950/2", "960/1")
            ),
        )

    def test_a_run_a_second_outside_the_window_is_not_required(self, tmp_path):
        before = listed_run(
            950,
            attempt=2,
            head_branch="ci-experiment/e1",
            created_at="2026-12-17T00:00:00Z",
            updated_at="2026-12-18T09:59:59Z",
        )
        after = listed_run(
            951,
            head_branch="ci-experiment/e1",
            created_at="2026-12-20T11:00:01Z",
        )

        _unsaved(_choices(), _evidence(tmp_path, before, after))

    def test_a_run_created_before_the_window_and_re_run_in_it_is_required(
        self, tmp_path
    ):
        re_run = listed_run(
            950,
            attempt=2,
            head_branch="ci-experiment/e1",
            created_at="2026-11-28T10:00:00Z",
            run_started_at="2026-12-19T00:00:00Z",
            updated_at="2026-12-19T01:00:00Z",
        )

        with pytest.raises(UnsavedContendingRunError):
            _unsaved(_choices(), _evidence(tmp_path, re_run))

    def test_a_main_run_on_another_branch_is_not_contending(self, tmp_path):
        _unsaved(
            _choices(),
            _evidence(
                tmp_path, listed_run(7, created_at="2026-12-19T00:00:00Z")
            ),
        )


class TestUnrecordedContendingRuns:
    def test_a_saved_attempt_absent_from_the_choices_is_refused(self, tmp_path):
        with pytest.raises(UnrecordedContendingRunError) as refused:
            refuse_unrecorded_contending_runs(
                _choices("950/1"),
                _evidence(tmp_path, EXPERIMENT, saved=("950/1", "950/2")),
                None,
                WINDOW,
            )

        assert "950/2" in str(refused.value)

    def test_every_saved_attempt_recorded_passes(self, tmp_path):
        refuse_unrecorded_contending_runs(
            _choices("950/1", "950/2"),
            _evidence(tmp_path, EXPERIMENT, saved=("950/1", "950/2")),
            None,
            WINDOW,
        )
