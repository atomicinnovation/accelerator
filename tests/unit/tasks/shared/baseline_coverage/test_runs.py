import pytest

from tasks.shared.baseline_coverage.errors import BaselineCommitNotHeldError
from tasks.shared.baseline_coverage.runs import RunApart, run_standings
from tasks.shared.ci_timing.baseline_inventory import (
    InventoryRun,
    Pipeline,
    attempt_id_of,
)
from tasks.shared.ci_timing.record import (
    JobConclusion,
    NonQualifyingKind,
    NotReportedReason,
    RunEvent,
)
from tests.unit.tasks.shared.baseline_coverage.histories import (
    BEFORE_BASELINE,
    LATER,
    NOT_HELD,
    FakeHistory,
    baseline_history,
)
from tests.unit.tasks.shared.baseline_coverage.inventories import (
    BASELINE_COMMIT,
    MACOS,
    RUNTIME_PIN_GUARD,
    TASKS,
    UBUNTU,
    VISUALISER,
    baseline_test,
    inventory,
    lane_key,
)
from tests.unit.tasks.shared.baseline_coverage.records import (
    job,
    not_qualifying,
    pipeline_run,
    scheduled_run,
)

PR = Pipeline.PULL_REQUEST
MAIN = Pipeline.MAIN
INVENTORY = inventory()
DOES_NOT_CONTAIN = "its commit does not contain the baseline commit"
NOT_A_RUN_OF_A_PLACE = "not a run of a pipeline or a scheduled workflow"


def _not_held(commit: str) -> str:
    return (
        f"the repository does not hold its commit {commit}; fetch it as "
        '"Fetching pull-request heads" in tasks/README.md describes'
    )


def _standings(*records, inventory=INVENTORY, history=None):
    return run_standings(records, inventory, history or baseline_history())


def _counted_pipelines(standings):
    return {
        attempt_id_of(run.record): run.pipeline
        for run in standings.counted_pipeline_runs
    }


def _apart(standings):
    return {apart.run: apart for apart in standings.apart}


def test_qualifying_pipeline_runs_containing_the_baseline_are_counted():
    standings = _standings(
        pipeline_run(10, PR, LATER), pipeline_run(11, MAIN, BASELINE_COMMIT)
    )

    assert _counted_pipelines(standings) == {"10/1": PR, "11/1": MAIN}
    assert standings.apart == ()


def test_a_run_that_does_not_qualify_is_apart_with_each_recorded_reason():
    standings = _standings(
        pipeline_run(
            10,
            PR,
            LATER,
            qualifying=False,
            reasons=[
                not_qualifying(NonQualifyingKind.RED_RESULT),
                not_qualifying(
                    NonQualifyingKind.REQUIRED_JOB_DID_NOT_COMPLETE,
                    "Check cli",
                ),
            ],
        )
    )

    assert standings.counted_pipeline_runs == ()
    assert standings.apart == (
        RunApart(
            run="10/1",
            reasons=(
                "the run's result is not green",
                "a required job did not complete: Check cli",
            ),
            jobs_not_completed=(),
        ),
    )


def test_a_run_before_the_baseline_is_apart():
    standings = _standings(pipeline_run(10, PR, BEFORE_BASELINE))

    assert standings.counted_pipeline_runs == ()
    assert _apart(standings)["10/1"].reasons == (DOES_NOT_CONTAIN,)


def test_a_run_whose_commit_is_not_held_is_apart_and_its_ancestry_unasked():
    history = baseline_history()

    standings = _standings(pipeline_run(10, PR, NOT_HELD), history=history)

    assert standings.counted_pipeline_runs == ()
    assert _apart(standings)["10/1"].reasons == (_not_held(NOT_HELD),)
    assert NOT_HELD not in history.commits_asked_about()


def test_a_push_run_of_another_workflow_is_apart_as_no_run_of_a_place():
    standings = _standings(
        pipeline_run(
            10, MAIN, LATER, workflow_path=".github/workflows/docs.yml"
        )
    )

    assert standings.counted_pipeline_runs == ()
    assert standings.counted_scheduled_runs == ()
    assert _apart(standings)["10/1"].reasons == (NOT_A_RUN_OF_A_PLACE,)


@pytest.mark.parametrize(
    "event", [RunEvent.SCHEDULE, RunEvent.WORKFLOW_DISPATCH]
)
def test_a_scheduled_run_whose_jobs_all_completed_is_counted(event):
    standings = _standings(
        scheduled_run(
            10,
            RUNTIME_PIN_GUARD,
            LATER,
            event=event,
            jobs=[
                job("Check pins", UBUNTU),
                job(
                    "Check runtime",
                    MACOS,
                    conclusion=JobConclusion.FAILURE,
                ),
            ],
        )
    )

    assert [
        (attempt_id_of(run.record), run.workflow)
        for run in standings.counted_scheduled_runs
    ] == [("10/1", RUNTIME_PIN_GUARD)]
    assert standings.apart == ()


def test_a_scheduled_run_with_jobs_not_completed_is_counted_and_apart_once():
    standings = _standings(
        scheduled_run(
            10,
            RUNTIME_PIN_GUARD,
            LATER,
            jobs=[
                job("Check pins", UBUNTU),
                job(
                    "Check runtime",
                    MACOS,
                    conclusion=JobConclusion.CANCELLED,
                ),
                job(
                    "Check lock",
                    UBUNTU,
                    conclusion=NotReportedReason.NO_JOB_LOG,
                ),
            ],
        )
    )

    assert len(standings.counted_scheduled_runs) == 1
    assert standings.apart == (
        RunApart(
            run="10/1",
            reasons=(),
            jobs_not_completed=(
                "Check runtime (cancelled)",
                "Check lock (its conclusion is not reported: "
                "the attempt's logs archive holds no log for the job)",
            ),
        ),
    )


def test_a_scheduled_run_before_the_baseline_counts_for_nothing():
    standings = _standings(
        scheduled_run(
            10, RUNTIME_PIN_GUARD, BEFORE_BASELINE, jobs=[job("Pins", UBUNTU)]
        )
    )

    assert standings.counted_scheduled_runs == ()
    assert standings.runtime_pin_guard is None
    assert _apart(standings)["10/1"].reasons == (DOES_NOT_CONTAIN,)


def test_the_inventorys_runtime_pin_guard_run_counts_whatever_its_commit():
    standings = _standings(
        scheduled_run(
            3000,
            RUNTIME_PIN_GUARD,
            BEFORE_BASELINE,
            event=RunEvent.WORKFLOW_DISPATCH,
            jobs=[
                job("Check pins", UBUNTU),
                job(
                    "Check runtime",
                    MACOS,
                    conclusion=JobConclusion.CANCELLED,
                ),
            ],
        )
    )

    assert standings.counted_scheduled_runs == ()
    assert standings.runtime_pin_guard is not None
    assert attempt_id_of(standings.runtime_pin_guard.record) == "3000/1"
    assert standings.runtime_pin_guard.workflow == RUNTIME_PIN_GUARD
    assert standings.apart == (
        RunApart(
            run="3000/1",
            reasons=(DOES_NOT_CONTAIN,),
            jobs_not_completed=("Check runtime (cancelled)",),
        ),
    )


LANE_SOURCE = "4000/1"
OTHER_MAIN_RUN = "5000/1"
SOURCED_INVENTORY = inventory(
    tests=[
        baseline_test(TASKS, "tests/test_a.py::test_a", UBUNTU),
        baseline_test(
            VISUALISER, "src/a.rs tests::a", UBUNTU, source=LANE_SOURCE
        ),
    ],
    runs=[
        InventoryRun(
            run=OTHER_MAIN_RUN, event=RunEvent.PUSH, commit=BEFORE_BASELINE
        )
    ],
)


def test_the_inventorys_source_runs_before_the_baseline_keep_their_roles():
    standings = _standings(
        pipeline_run(4000, MAIN, BEFORE_BASELINE),
        pipeline_run(2000, PR, BEFORE_BASELINE),
        pipeline_run(5000, MAIN, BEFORE_BASELINE),
        inventory=SOURCED_INVENTORY,
    )

    assert {
        lane: attempt_id_of(run.record)
        for lane, run in standings.lane_sources.items()
    } == {lane_key(VISUALISER, UBUNTU): LANE_SOURCE}
    assert {
        pipeline: {attempt_id_of(run.record) for run in runs}
        for pipeline, runs in standings.check_runs.items()
    } == {PR: {"2000/1"}, MAIN: {LANE_SOURCE, OTHER_MAIN_RUN}}
    assert standings.counted_pipeline_runs == ()
    assert {run: apart.reasons for run, apart in _apart(standings).items()} == {
        LANE_SOURCE: (DOES_NOT_CONTAIN,),
        "2000/1": (DOES_NOT_CONTAIN,),
        OTHER_MAIN_RUN: (DOES_NOT_CONTAIN,),
    }


def test_a_lane_source_run_whose_commit_is_not_held_keeps_its_lanes():
    standings = _standings(
        pipeline_run(4000, MAIN, NOT_HELD), inventory=SOURCED_INVENTORY
    )

    assert list(standings.lane_sources) == [lane_key(VISUALISER, UBUNTU)]
    assert _apart(standings)[LANE_SOURCE].reasons == (_not_held(NOT_HELD),)


def test_the_baseline_commit_not_held_is_refused_naming_the_remedy():
    history = FakeHistory(parents={LATER: ()})

    with pytest.raises(BaselineCommitNotHeldError) as refused:
        _standings(pipeline_run(10, PR, LATER), history=history)

    assert str(refused.value) == (
        f"the repository does not hold the baseline commit {BASELINE_COMMIT}; "
        "fetch it from origin, or name a checkout that holds it with "
        "--checkout"
    )


def test_the_standings_name_the_lanes_each_pipeline_ran_at_the_baseline():
    standings = _standings(
        inventory=inventory(
            tests=[
                baseline_test(TASKS, "tests/test_a.py::test_a", UBUNTU),
                baseline_test(VISUALISER, "src/a.rs tests::a", UBUNTU),
            ],
            pipelines={
                PR: [lane_key(TASKS, UBUNTU), lane_key(VISUALISER, UBUNTU)],
                MAIN: [lane_key(TASKS, UBUNTU)],
            },
        )
    )

    assert standings.pipeline_lanes == {
        PR: {lane_key(TASKS, UBUNTU), lane_key(VISUALISER, UBUNTU)},
        MAIN: {lane_key(TASKS, UBUNTU)},
    }
