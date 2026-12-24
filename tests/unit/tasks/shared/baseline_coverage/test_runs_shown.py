from tasks.shared.baseline_coverage.observations import (
    LaneComparison,
    Sighting,
    runs_shown,
)
from tasks.shared.baseline_coverage.runs import run_standings
from tasks.shared.ci_timing.baseline_inventory import InventoryRun, Pipeline
from tasks.shared.ci_timing.record import (
    JobConclusion,
    NotReportedReason,
    RunEvent,
)
from tests.unit.tasks.shared.baseline_coverage.histories import (
    BEFORE_BASELINE,
    LATER,
    baseline_history,
)
from tests.unit.tasks.shared.baseline_coverage.inventories import (
    BASELINE_COMMIT,
    BASELINE_MAIN_RUN,
    PULL_REQUEST_RUN,
    RUNTIME_PIN_GUARD,
    RUNTIME_PIN_GUARD_RUN,
    TASKS,
    UBUNTU,
    VISUALISER,
    baseline_test,
    check_key,
    inventory,
    lane_key,
    reference,
)
from tests.unit.tasks.shared.baseline_coverage.records import (
    job,
    lane,
    pipeline_run,
    scheduled_run,
)

PR = Pipeline.PULL_REQUEST
MAIN = Pipeline.MAIN
TEST_A = "tests/test_a.py::test_a"
VISUALISER_TEST = "src/a.rs tests::a"
LANE_SOURCE = "4000/1"
OTHER_MAIN_RUN = "5000/1"
LINT = check_key("ubuntu|task|lint:check")
PINS = check_key("ubuntu|task|pins:check")
RUNTIME = check_key("ubuntu|task|runtime:check")
LOCK = check_key("ubuntu|task|lock:check")
MOVED = check_key("ubuntu|task|moved:check")

TASKS_UBUNTU = lane_key(TASKS, UBUNTU)
VISUALISER_UBUNTU = lane_key(VISUALISER, UBUNTU)
TASKS_REFERENCE = reference(f"{TASKS}|ubuntu|{TEST_A}")

INVENTORY = inventory(
    tests=[
        baseline_test(TASKS, TEST_A, UBUNTU),
        baseline_test(VISUALISER, VISUALISER_TEST, UBUNTU, source=LANE_SOURCE),
    ],
    runs=[
        InventoryRun(
            run=OTHER_MAIN_RUN, event=RunEvent.PUSH, commit=BEFORE_BASELINE
        )
    ],
)


def _tests_job(name="Tests", *, tasks=("lint:check",)):
    return job(
        name,
        UBUNTU,
        lanes=[lane(TASKS, TEST_A), lane(VISUALISER, VISUALISER_TEST)],
        tasks=list(tasks),
    )


def _main_run(run_id, commit):
    return pipeline_run(run_id, MAIN, commit, jobs=[_tests_job()])


def _shown(*records, expected=None, inventory=INVENTORY):
    standings = run_standings(records, inventory, baseline_history())
    return runs_shown(standings, expected or {})


def _runs(shows):
    return [run.run for run in shows]


def test_each_counted_run_is_shown_under_its_place():
    shown = _shown(
        pipeline_run(10, PR, LATER, jobs=[_tests_job()]),
        _main_run(11, LATER),
        scheduled_run(12, RUNTIME_PIN_GUARD, LATER, jobs=[_tests_job()]),
    )

    assert {place: _runs(runs) for place, runs in shown.counted.items()} == {
        PR: ["10/1"],
        MAIN: ["11/1"],
        RUNTIME_PIN_GUARD: ["12/1"],
    }
    assert set(shown.counted[PR][0].lanes) == {TASKS_UBUNTU, VISUALISER_UBUNTU}
    assert shown.sources == {}


def test_each_source_run_not_counted_shows_only_what_it_counts_for():
    shown = _shown(
        _main_run(4000, BEFORE_BASELINE),
        _main_run(5000, BEFORE_BASELINE),
        scheduled_run(
            3000,
            RUNTIME_PIN_GUARD,
            BEFORE_BASELINE,
            jobs=[
                job("Pins", UBUNTU, tasks=["pins:check"]),
                job(
                    "Runtime",
                    UBUNTU,
                    tasks=["runtime:check"],
                    conclusion=JobConclusion.CANCELLED,
                ),
            ],
        ),
    )

    assert shown.counted == {}
    lane_source, other_run = shown.sources[MAIN]
    assert (lane_source.run, other_run.run) == (LANE_SOURCE, OTHER_MAIN_RUN)
    assert set(lane_source.lanes) == {VISUALISER_UBUNTU}
    assert set(lane_source.checks) == {LINT}
    assert other_run.lanes == {}
    assert set(other_run.checks) == {LINT}
    (pin_guard,) = shown.sources[RUNTIME_PIN_GUARD]
    assert pin_guard.run == RUNTIME_PIN_GUARD_RUN
    assert pin_guard.lanes == {}
    assert set(pin_guard.checks) == {PINS}


def test_a_lane_source_that_is_its_pipelines_check_source_is_shown_once():
    shown = _shown(
        pipeline_run(2000, PR, BEFORE_BASELINE, jobs=[_tests_job()]),
        inventory=inventory(
            tests=[
                baseline_test(TASKS, TEST_A, UBUNTU, source=PULL_REQUEST_RUN)
            ]
        ),
    )

    (source,) = shown.sources[PR]
    assert source.run == PULL_REQUEST_RUN
    assert set(source.lanes) == {TASKS_UBUNTU}
    assert set(source.checks) == {LINT}


def test_the_counted_baseline_main_run_is_shown_once():
    shown = _shown(_main_run(1000, BASELINE_COMMIT))

    assert _runs(shown.counted[MAIN]) == [BASELINE_MAIN_RUN]
    assert shown.sources == {}
    assert shown.sightings_of_reference(TASKS_REFERENCE, MAIN) == (
        Sighting(BASELINE_MAIN_RUN, MAIN, UBUNTU, ("Tests",)),
    )


def test_a_reference_is_sighted_in_counted_and_source_runs_of_its_pipeline():
    shown = _shown(
        _main_run(4000, BEFORE_BASELINE),
        _main_run(11, LATER),
        pipeline_run(12, PR, LATER),
    )
    visualiser = reference(f"{VISUALISER}|ubuntu|src/a.rs%20tests::a")

    assert shown.sightings_of_reference(visualiser, MAIN) == (
        Sighting("11/1", MAIN, UBUNTU, ("Tests",)),
        Sighting(LANE_SOURCE, MAIN, UBUNTU, ("Tests",)),
    )
    assert shown.sightings_of_reference(TASKS_REFERENCE, MAIN) == (
        Sighting("11/1", MAIN, UBUNTU, ("Tests",)),
    )
    assert shown.sightings_of_reference(visualiser, PR) == ()


def test_a_check_is_sighted_in_its_place_on_its_os_naming_its_jobs():
    shown = _shown(
        pipeline_run(
            10,
            PR,
            LATER,
            jobs=[_tests_job("Check 1"), _tests_job("Check 2")],
        ),
        _main_run(11, LATER),
    )

    assert shown.sightings_of_check(LINT, PR) == (
        Sighting("10/1", PR, UBUNTU, ("Check 1", "Check 2")),
    )
    assert (
        shown.sightings_of_check(check_key("macos|task|lint:check"), PR) == ()
    )
    assert shown.sightings_of_check(LINT, RUNTIME_PIN_GUARD) == ()


def test_a_place_with_only_source_runs_has_no_counted_run():
    shown = _shown(
        _main_run(4000, BEFORE_BASELINE), pipeline_run(10, PR, LATER)
    )

    assert not shown.has_counted_run(MAIN)
    assert shown.has_counted_run(PR)
    assert not shown.has_counted_run(RUNTIME_PIN_GUARD)


def test_the_inventorys_own_runs_are_compared_with_baseline_counts():
    shown = _shown(
        _main_run(12, LATER),
        _main_run(1000, BASELINE_COMMIT),
        _main_run(4000, BEFORE_BASELINE),
        _main_run(5000, BEFORE_BASELINE),
    )

    assert [
        (compared.shows.run, compared.compared_with, compared.answers_for)
        for compared in shown.lane_counts(MAIN)
    ] == [
        (
            "12/1",
            LaneComparison.EXPECTED_COUNT,
            {TASKS_UBUNTU, VISUALISER_UBUNTU},
        ),
        (
            BASELINE_MAIN_RUN,
            LaneComparison.BASELINE_COUNT,
            {TASKS_UBUNTU, VISUALISER_UBUNTU},
        ),
        (LANE_SOURCE, LaneComparison.BASELINE_COUNT, {VISUALISER_UBUNTU}),
    ]
    assert shown.lane_counts(PR) == ()


def test_a_partly_completed_scheduled_run_names_the_checks_it_does_not_count():
    shown = _shown(
        scheduled_run(
            10,
            RUNTIME_PIN_GUARD,
            LATER,
            jobs=[
                job("Pins", UBUNTU, tasks=["pins:check"]),
                job(
                    "Runtime",
                    UBUNTU,
                    tasks=["runtime:check"],
                    conclusion=JobConclusion.CANCELLED,
                ),
                job(
                    "Lock",
                    UBUNTU,
                    tasks_not_reported=NotReportedReason.NO_JOB_LOG,
                ),
            ],
        ),
        scheduled_run(11, RUNTIME_PIN_GUARD, LATER, jobs=[job("Pins", UBUNTU)]),
        expected={RUNTIME_PIN_GUARD: frozenset({PINS, RUNTIME, LOCK, MOVED})},
    )

    assert shown.checks_not_counted == {"10/1": (LOCK, MOVED, RUNTIME)}


def test_the_runtime_pin_guard_run_names_the_checks_it_does_not_count():
    shown = _shown(
        scheduled_run(
            3000,
            RUNTIME_PIN_GUARD,
            BEFORE_BASELINE,
            jobs=[
                job("Pins", UBUNTU, tasks=["pins:check"]),
                job(
                    "Runtime",
                    UBUNTU,
                    tasks=["runtime:check"],
                    conclusion=JobConclusion.CANCELLED,
                ),
            ],
        ),
        scheduled_run(
            12,
            RUNTIME_PIN_GUARD,
            BEFORE_BASELINE,
            jobs=[
                job(
                    "Runtime",
                    UBUNTU,
                    conclusion=JobConclusion.CANCELLED,
                ),
            ],
        ),
        expected={RUNTIME_PIN_GUARD: frozenset({PINS, RUNTIME})},
    )

    assert shown.checks_not_counted == {RUNTIME_PIN_GUARD_RUN: (RUNTIME,)}


def test_a_source_run_reports_no_reading_of_lanes_it_does_not_supply():
    no_log = NotReportedReason.NO_JOB_LOG
    unrecognised = NotReportedReason.PER_TEST_LINES_NOT_RECOGNISED
    shown = _shown(
        pipeline_run(
            4000,
            MAIN,
            BEFORE_BASELINE,
            jobs=[
                job(
                    "Tests",
                    UBUNTU,
                    lanes=[
                        lane(
                            TASKS, count=1, identities_not_reported=unrecognised
                        ),
                        lane(VISUALISER, VISUALISER_TEST),
                    ],
                )
            ],
        ),
        pipeline_run(
            5000,
            MAIN,
            BEFORE_BASELINE,
            jobs=[job("Tests", UBUNTU, lanes_not_reported=no_log)],
        ),
    )

    lane_source, other_run = shown.sources[MAIN]
    assert lane_source.not_reported == ()
    assert other_run.not_reported == ()
