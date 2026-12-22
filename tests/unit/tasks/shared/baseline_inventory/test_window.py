from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from tasks.shared.baseline_inventory.window import BaselineWindow
from tests.unit.tasks.shared.baseline_inventory.assembly_runs import (
    MAIN_RUN,
    PULL_REQUEST_RUN,
    copied_runs,
    main_run,
    scenario_choices,
    scenario_runs,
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
