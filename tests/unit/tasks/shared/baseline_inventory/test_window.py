import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from tasks.shared.baseline_inventory.choices import RecordedChoices
from tasks.shared.baseline_inventory.errors import (
    MisrecordedCutOffError,
    RunOutsideWindowError,
    SupersededOpeningMarkerError,
)
from tasks.shared.baseline_inventory.saved_evidence import SavedEvidence
from tasks.shared.baseline_inventory.window import (
    BaselineWindow,
    refuse_misrecorded_cut_off,
    refuse_runs_outside_the_window,
    refuse_superseded_opening_marker,
)
from tests.unit.tasks.shared.baseline_inventory.assembly_runs import (
    MAIN_RUN,
    PULL_REQUEST_RUN,
    copied_runs,
    main_run,
    scenario_choices,
    scenario_runs,
)
from tests.unit.tasks.shared.baseline_inventory.recorded_choices import (
    MARKER_COMMIT,
    OPENING_MARKER,
    choices_document,
    merged_marker,
    unmerged_marker,
)
from tests.unit.tasks.shared.baseline_inventory.saved_runs import SavedJob

ONE_SECOND = timedelta(seconds=1)
RERUN = "11/2"


def _window(root, choices=None, runs=None) -> BaselineWindow:
    choices = choices or scenario_choices()
    return BaselineWindow.of(
        choices, copied_runs(root, choices, runs or scenario_runs())
    )


def test_it_opens_at_the_opening_runs_attempt_time(tmp_path):
    window = _window(tmp_path)

    assert window.start == datetime(2026, 12, 18, 10, tzinfo=UTC)
    assert window.cut_off == datetime(2026, 12, 18, 11, tzinfo=UTC)
    assert window.first_improvement_merge == datetime(
        2026, 12, 21, 9, tzinfo=UTC
    )


def test_a_rerun_opening_the_window_opens_it_at_its_attempt_time(tmp_path):
    choices = scenario_choices(
        window_opening={"opening_run": RERUN, "opening_marker": "PP-1045"},
        the_set=[RERUN, PULL_REQUEST_RUN],
        ancestry=[
            {
                **entry.model_dump(mode="json"),
                "run": RERUN if entry.run == MAIN_RUN else entry.run,
            }
            for entry in scenario_choices().ancestry
        ],
        contract_bugs=[],
        api_reads=[],
    )
    rerun = replace(
        main_run(), attempt=2, run_started_at="2026-12-18T10:20:00Z"
    )

    window = _window(tmp_path, choices, (rerun, *scenario_runs()[1:]))

    assert window.start == datetime(2026, 12, 18, 10, 20, tzinfo=UTC)


def _with_a_longer_prerelease(run, seconds: int):
    return replace(
        run,
        jobs=tuple(
            replace(job, step_seconds=seconds)
            if job.name == "Create prerelease"
            else job
            for job in run.jobs
        ),
    )


def test_the_horizon_ends_at_the_sets_latest_job_completion(tmp_path):
    main, pull_request, *others = scenario_runs()
    runs = (
        _with_a_longer_prerelease(main, 7200),
        pull_request,
        *others,
    )

    window = _window(tmp_path, runs=runs)

    assert window.horizon_end > datetime(2026, 12, 18, 11, 30, tzinfo=UTC)
    assert window.horizon_end == max(
        job.completed_at
        for jobs in copied_runs(
            tmp_path / "again", scenario_choices(), runs
        ).set_jobs.values()
        for job in jobs
        if job.completed_at is not None
    )


def test_a_job_awaiting_approval_is_passed_over_for_the_horizon(tmp_path):
    main, *others = scenario_runs()
    *jobs, approval = main.jobs
    awaiting = replace(
        main,
        jobs=(
            *jobs,
            SavedJob(approval.job_id, approval.name, awaiting_approval=True),
        ),
    )

    window = _window(tmp_path, runs=(awaiting, *others))

    assert window.horizon_end >= window.cut_off


@pytest.mark.parametrize(
    ("offset", "contained"),
    [
        (-ONE_SECOND, False),
        (timedelta(0), True),
        (timedelta(minutes=30), True),
        (timedelta(hours=1), True),
        (timedelta(hours=1) + ONE_SECOND, False),
    ],
    ids=[
        "a second before the start",
        "the start",
        "inside",
        "the cut-off",
        "a second after the cut-off",
    ],
)
def test_it_holds_its_start_and_cut_off_and_no_more(
    tmp_path, offset, contained
):
    window = _window(tmp_path)

    assert window.contains(window.start + offset) is contained


NO_EVIDENCE = SavedEvidence(contending_jobs={})
PULL_REQUEST_ATTEMPT = datetime(2026, 12, 18, 11, tzinfo=UTC)


def _refuse_outside(root, choices) -> None:
    copied = copied_runs(root, choices, scenario_runs())
    refuse_runs_outside_the_window(
        choices, NO_EVIDENCE, copied, BaselineWindow.of(choices, copied)
    )


def _refuse_cut_off(root, choices) -> None:
    copied = copied_runs(root, choices, scenario_runs())
    refuse_misrecorded_cut_off(
        choices, NO_EVIDENCE, copied, BaselineWindow.of(choices, copied)
    )


def _merged_first_at(merged_at: datetime) -> dict:
    return {
        "first_improvement_merge": {
            "item": "PP-1015",
            "commit": "d" * 40,
            "merged_at": merged_at.isoformat(),
        }
    }


def _without_the_opening_marker(run: str) -> list[dict]:
    return [
        {
            **entry.model_dump(mode="json"),
            "contains": [
                {
                    "marker": each.marker,
                    "contained": each.contained
                    and not (entry.run == run and each.marker == "PP-1045"),
                }
                for each in entry.contains
            ],
        }
        for entry in scenario_choices().ancestry
    ]


class TestRunsOutsideTheWindow:
    def test_a_set_inside_the_window_passes(self, tmp_path):
        _refuse_outside(tmp_path, scenario_choices())

    def test_a_set_run_without_the_opening_marker_is_refused(self, tmp_path):
        choices = scenario_choices(
            ancestry=_without_the_opening_marker(PULL_REQUEST_RUN)
        )

        with pytest.raises(RunOutsideWindowError) as refusal:
            _refuse_outside(tmp_path, choices)

        assert f"run {PULL_REQUEST_RUN}" in str(refusal.value)
        assert "PP-1045" in str(refusal.value)

    def test_a_set_run_started_at_the_first_improvement_merge_is_refused(
        self, tmp_path
    ):
        choices = scenario_choices(**_merged_first_at(PULL_REQUEST_ATTEMPT))

        with pytest.raises(RunOutsideWindowError) as refusal:
            _refuse_outside(tmp_path, choices)

        assert f"run {PULL_REQUEST_RUN}" in str(refusal.value)
        assert "2026-12-18T11:00:00+00:00" in str(refusal.value)

    def test_a_set_run_started_a_second_before_the_merge_passes(self, tmp_path):
        choices = scenario_choices(
            **_merged_first_at(PULL_REQUEST_ATTEMPT + ONE_SECOND)
        )

        _refuse_outside(tmp_path, choices)

    def test_with_no_improvement_merged_no_run_is_refused_for_it(
        self, tmp_path
    ):
        _refuse_outside(
            tmp_path, scenario_choices(first_improvement_merge=None)
        )

    def test_a_set_run_started_before_the_opening_run_is_refused(
        self, tmp_path
    ):
        choices = scenario_choices(
            window_opening={
                "opening_run": PULL_REQUEST_RUN,
                "opening_marker": "PP-1045",
            }
        )

        with pytest.raises(RunOutsideWindowError) as refusal:
            _refuse_outside(tmp_path, choices)

        message = str(refusal.value)
        assert f"run {MAIN_RUN}" in message
        assert "before the window opens" in message
        assert f"opening run {PULL_REQUEST_RUN}" in message


class TestTheCutOff:
    def test_the_latest_attempt_time_in_the_set_passes(self, tmp_path):
        _refuse_cut_off(tmp_path, scenario_choices())

    def test_a_cut_off_a_second_early_is_refused_printing_the_derived_one(
        self, tmp_path
    ):
        early = PULL_REQUEST_ATTEMPT - ONE_SECOND
        choices = scenario_choices(cut_off=early.isoformat())

        with pytest.raises(MisrecordedCutOffError) as refusal:
            _refuse_cut_off(tmp_path, choices)

        message = str(refusal.value)
        assert early.isoformat() in message
        assert PULL_REQUEST_ATTEMPT.isoformat() in message
        assert '"cut_off": "2026-12-18T11:00:00Z"' in message


def _opening_choices(**overrides) -> RecordedChoices:
    return RecordedChoices.model_validate_json(
        json.dumps(choices_document(**overrides))
    )


LATER_FIX_COMMIT = "f" * 40


def _with_a_later_contract_fix() -> dict:
    document = choices_document()
    return {
        "ancestry_markers": [
            *document["ancestry_markers"],
            merged_marker("PP-1060", LATER_FIX_COMMIT, "2026-12-12T12:00:00Z"),
        ],
        "contract_fixes": [
            *document["contract_fixes"],
            {
                "commit": LATER_FIX_COMMIT,
                "caused_by": document["runs_left_out"][0]["run"],
                "summary": "print the labels",
            },
        ],
        "ancestry": [
            {
                **entry,
                "contains": [
                    *entry["contains"],
                    {"marker": "PP-1060", "contained": True},
                ],
            }
            for entry in document["ancestry"]
        ],
    }


class TestASupersededOpeningMarker:
    def test_the_latest_contract_fixs_marker_passes(self):
        refuse_superseded_opening_marker(_opening_choices(), NO_EVIDENCE)

    def test_a_marker_older_than_the_latest_contract_fix_is_refused(self):
        choices = _opening_choices(**_with_a_later_contract_fix())

        with pytest.raises(SupersededOpeningMarkerError) as refusal:
            refuse_superseded_opening_marker(choices, NO_EVIDENCE)

        message = str(refusal.value)
        assert OPENING_MARKER in message
        assert "PP-1060" in message
        assert "'print the labels'" in message

    def test_the_later_fixs_marker_opening_the_window_passes(self):
        choices = _opening_choices(
            **_with_a_later_contract_fix(),
            window_opening={
                "opening_run": "101/1",
                "opening_marker": "PP-1060",
            },
        )

        refuse_superseded_opening_marker(choices, NO_EVIDENCE)

    def test_with_no_contract_fix_any_merged_marker_opens_the_window(self):
        choices = _opening_choices(
            contract_fixes=[],
            ancestry_markers=[
                merged_marker(OPENING_MARKER, MARKER_COMMIT),
                merged_marker("PP-1060", LATER_FIX_COMMIT),
                unmerged_marker("PP-1033"),
            ],
            ancestry=[
                {
                    **entry,
                    "contains": [
                        *entry["contains"],
                        {"marker": "PP-1060", "contained": True},
                    ],
                }
                for entry in choices_document()["ancestry"]
            ],
        )

        refuse_superseded_opening_marker(choices, NO_EVIDENCE)
