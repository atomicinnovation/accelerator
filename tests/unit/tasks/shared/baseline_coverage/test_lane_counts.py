import pytest

from tasks.shared.baseline_coverage.gate_changes import (
    GateChange,
    GateChangeLedger,
    LaneRemoval,
    LaneRemovalExtent,
    ReferenceRemoval,
    ReferenceReplacement,
)
from tasks.shared.baseline_coverage.lane_counts import (
    FallenLane,
    expected_count,
    fallen_lanes,
)
from tasks.shared.baseline_coverage.named_commits import (
    BrokenRule,
    NamedCommit,
    NamedCommitJudgement,
    NamedCommitRule,
    NamedCommitVerdict,
    OrdinaryChange,
)
from tasks.shared.baseline_coverage.observations import runs_shown
from tasks.shared.baseline_coverage.runs import run_standings
from tasks.shared.ci_timing.baseline_inventory import Pipeline
from tasks.shared.ci_timing.record import (
    NotReported,
    NotReportedReason,
    Reported,
)
from tests.unit.tasks.shared.baseline_coverage.histories import (
    BEFORE_BASELINE,
    LATER,
    baseline_history,
)
from tests.unit.tasks.shared.baseline_coverage.inventories import (
    BASELINE_COMMIT,
    MACOS,
    PULL_REQUEST_RUN,
    TASKS,
    UBUNTU,
    VISUALISER,
    baseline_test,
    inventory,
    lane_key,
    reference,
)
from tests.unit.tasks.shared.baseline_coverage.records import (
    job,
    lane,
    pipeline_run,
)

PR = Pipeline.PULL_REQUEST
MAIN = Pipeline.MAIN
EVERYWHERE = frozenset(Pipeline)
ENTRY = "gate: change the tasks lane"
OTHER_ENTRY = "gate: change it again"
COMMIT = "f" * 40
LANE_SOURCE = "4000/1"
NOT_FINISHED = NotReportedReason.LANE_DID_NOT_FINISH
NO_LOG = NotReportedReason.NO_JOB_LOG
NO_OS_LABEL = NotReportedReason.NO_OS_LABEL

TASKS_UBUNTU = lane_key(TASKS, UBUNTU)
TASKS_MACOS = lane_key(TASKS, MACOS)
VISUALISER_UBUNTU = lane_key(VISUALISER, UBUNTU)

TASKS_TESTS = [f"tests/test_a.py::test_{n}" for n in range(10)]
VISUALISER_TESTS = ["src/a.rs::a", "src/a.rs::b"]
NEW_TASKS_TEST = "tests/test_new.py::test_new"
NEW_VISUALISER_TEST = "src/new.rs::new"


def _tasks(name, os=UBUNTU):
    return reference(f"{TASKS}|{os}|{name}")


def _visualiser(name):
    return reference(f"{VISUALISER}|ubuntu|{name}")


TWO_LANES = inventory(
    tests=[
        *(baseline_test(TASKS, name, UBUNTU) for name in TASKS_TESTS),
        *(baseline_test(VISUALISER, name, UBUNTU) for name in VISUALISER_TESTS),
    ]
)
NO_GATE_CHANGES = GateChangeLedger(gate_changes=(), malformed=())


def _ledger(*changes):
    return GateChangeLedger(gate_changes=tuple(changes), malformed=())


def _change(entry=ENTRY, *, removals=(), replacements=(), lane_removals=()):
    return GateChange(
        entry=entry,
        reference_removals=tuple(removals),
        reference_replacements=tuple(replacements),
        lane_removals=tuple(lane_removals),
        check_removals=(),
        check_moves=(),
    )


def _removal(of, pipelines=EVERYWHERE):
    return ReferenceRemoval(of, frozenset(pipelines), ENTRY)


def _replacement(of, by, pipelines=EVERYWHERE):
    return ReferenceReplacement(of, by, frozenset(pipelines), ENTRY)


def _lane_removal(lane, extent, pipelines=(PR,)):
    return LaneRemoval(lane, extent, frozenset(pipelines), ENTRY)


def _named(kind, of, *, verdict=NamedCommitVerdict.ACCEPTED):
    return NamedCommitJudgement(
        NamedCommit(kind=kind, reference=of, commit=COMMIT),
        verdict=verdict,
        broken=None
        if verdict is NamedCommitVerdict.ACCEPTED
        else BrokenRule(
            NamedCommitRule.AFTER_THE_BASELINE,
            "reachable from the baseline commit",
        ),
    )


WORKED_LEDGER = _ledger(
    _change(removals=[_removal(_tasks(TASKS_TESTS[0]))]),
    _change(
        replacements=[
            _replacement(
                _tasks(TASKS_TESTS[1]), _visualiser(NEW_VISUALISER_TEST)
            ),
            _replacement(
                _visualiser(VISUALISER_TESTS[0]), _tasks(NEW_TASKS_TEST)
            ),
        ]
    ),
)
WORKED_NAMED = (
    _named(OrdinaryChange.REMOVED, _tasks(TASKS_TESTS[2])),
    _named(OrdinaryChange.RENAMED, _tasks(TASKS_TESTS[3])),
)


def _tests_job(os=UBUNTU, *lanes, **options):
    return job(f"Tests {os}", os, lanes=list(lanes), **options)


def _run(run_id, pipeline, *jobs, commit=LATER):
    return pipeline_run(run_id, pipeline, commit, jobs=jobs)


def _fallen(*records, inventory=TWO_LANES, ledger=NO_GATE_CHANGES, named=()):
    standings = run_standings(records, inventory, baseline_history())
    return fallen_lanes(inventory, ledger, named, runs_shown(standings, {}))


def _both_lanes(tasks_count, visualiser_count=2):
    return _tests_job(
        UBUNTU,
        lane(TASKS, *TASKS_TESTS[:tasks_count]),
        lane(VISUALISER, *VISUALISER_TESTS[:visualiser_count]),
    )


@pytest.mark.parametrize("pipeline", list(Pipeline))
def test_the_worked_example_expects_eight_in_either_pipeline(pipeline):
    assert (
        expected_count(
            TASKS_UBUNTU, pipeline, TWO_LANES, WORKED_LEDGER, WORKED_NAMED
        )
        == 8
    )


def test_a_run_counting_the_expected_count_has_no_fallen_lane():
    assert (
        _fallen(
            _run(20, PR, _both_lanes(8)),
            _run(21, MAIN, _both_lanes(8)),
            ledger=WORKED_LEDGER,
            named=WORKED_NAMED,
        )
        == ()
    )


def test_a_run_counting_below_the_expected_count_is_fallen():
    assert _fallen(
        _run(20, PR, _both_lanes(7)), ledger=WORKED_LEDGER, named=WORKED_NAMED
    ) == (FallenLane(TASKS_UBUNTU, "20/1", PR, Reported(value=7), 8),)


def test_a_new_replacement_named_by_two_entries_is_added_once():
    ledger = _ledger(
        _change(
            replacements=[
                _replacement(
                    _visualiser(VISUALISER_TESTS[0]), _tasks(NEW_TASKS_TEST)
                )
            ]
        ),
        _change(
            OTHER_ENTRY,
            replacements=[
                _replacement(
                    _visualiser(VISUALISER_TESTS[1]), _tasks(NEW_TASKS_TEST)
                )
            ],
        ),
    )

    assert expected_count(TASKS_UBUNTU, PR, TWO_LANES, ledger, ()) == 11


def test_a_replacement_that_is_a_baseline_reference_is_not_added():
    ledger = _ledger(
        _change(
            replacements=[
                _replacement(
                    _visualiser(VISUALISER_TESTS[0]), _tasks(TASKS_TESTS[0])
                )
            ]
        )
    )

    assert expected_count(TASKS_UBUNTU, PR, TWO_LANES, ledger, ()) == 10


@pytest.mark.parametrize(
    "verdict", [NamedCommitVerdict.REJECTED, NamedCommitVerdict.NOT_APPLIED]
)
def test_a_removal_not_accepted_does_not_lower_the_expected_count(verdict):
    named = [
        _named(OrdinaryChange.REMOVED, _tasks(TASKS_TESTS[0]), verdict=verdict)
    ]

    assert (
        expected_count(TASKS_UBUNTU, PR, TWO_LANES, NO_GATE_CHANGES, named)
        == 10
    )


def test_a_pull_request_only_removal_lowers_only_pull_request_counts():
    both_oses = inventory()
    ledger = _ledger(
        _change(
            removals=[_removal(_tasks("tests/test_a.py::test_a", MACOS), [PR])]
        )
    )

    assert expected_count(TASKS_MACOS, PR, both_oses, ledger, ()) == 1
    assert expected_count(TASKS_MACOS, MAIN, both_oses, ledger, ()) == 2


def test_a_removal_on_one_os_does_not_lower_the_lane_on_another():
    both_oses = inventory()
    ledger = _ledger(
        _change(removals=[_removal(_tasks("tests/test_a.py::test_a", MACOS))])
    )

    assert expected_count(TASKS_UBUNTU, PR, both_oses, ledger, ()) == 2


def test_a_pull_request_only_replacement_raises_only_pull_request_counts():
    ledger = _ledger(
        _change(
            replacements=[
                _replacement(
                    _visualiser(VISUALISER_TESTS[0]),
                    _tasks(NEW_TASKS_TEST),
                    [PR],
                )
            ]
        )
    )

    assert expected_count(TASKS_UBUNTU, PR, TWO_LANES, ledger, ()) == 11
    assert expected_count(TASKS_UBUNTU, MAIN, TWO_LANES, ledger, ()) == 10


def test_a_pull_request_only_lane_counting_one_less_is_fallen():
    pull_request_only = inventory(
        tests=[baseline_test(TASKS, name, UBUNTU) for name in TASKS_TESTS],
        pipelines={PR: [TASKS_UBUNTU]},
    )

    assert _fallen(
        _run(20, PR, _tests_job(UBUNTU, lane(TASKS, *TASKS_TESTS[:9]))),
        _run(21, MAIN, _tests_job(UBUNTU)),
        inventory=pull_request_only,
    ) == (FallenLane(TASKS_UBUNTU, "20/1", PR, Reported(value=9), 10),)


def _without_visualiser(tasks_count=10):
    return _tests_job(UBUNTU, lane(TASKS, *TASKS_TESTS[:tasks_count]))


def _with_visualiser(visualiser_count):
    return _both_lanes(10, visualiser_count)


def _visualiser_removed(extent):
    return _ledger(
        _change(lane_removals=[_lane_removal(VISUALISER_UBUNTU, extent)])
    )


def test_a_lane_the_run_did_not_run_is_fallen_at_zero():
    assert _fallen(_run(20, PR, _without_visualiser())) == (
        FallenLane(VISUALISER_UBUNTU, "20/1", PR, Reported(value=0), 2),
    )


def test_a_lane_removed_from_some_runs_may_be_absent_but_not_fall():
    ledger = _visualiser_removed(LaneRemovalExtent.SOME_RUNS)

    assert _fallen(_run(20, PR, _without_visualiser()), ledger=ledger) == ()
    assert _fallen(_run(20, PR, _with_visualiser(1)), ledger=ledger) == (
        FallenLane(VISUALISER_UBUNTU, "20/1", PR, Reported(value=1), 2),
    )


def test_a_lane_removed_from_a_pipeline_only_in_another_still_falls_there():
    ledger = _visualiser_removed(LaneRemovalExtent.SOME_RUNS)

    assert _fallen(_run(21, MAIN, _without_visualiser()), ledger=ledger) == (
        FallenLane(VISUALISER_UBUNTU, "21/1", MAIN, Reported(value=0), 2),
    )


def test_a_lane_removed_from_every_run_is_not_compared():
    ledger = _visualiser_removed(LaneRemovalExtent.EVERY_RUN)

    assert _fallen(_run(20, PR, _without_visualiser()), ledger=ledger) == ()
    assert _fallen(_run(20, PR, _with_visualiser(1)), ledger=ledger) == ()


def test_a_lane_that_ran_only_in_some_runs_may_be_absent_but_not_fall():
    some_runs = inventory(
        tests=TWO_LANES.tests,
        ran_only_in={VISUALISER_UBUNTU: [PULL_REQUEST_RUN]},
    )

    assert (
        _fallen(_run(20, PR, _without_visualiser()), inventory=some_runs) == ()
    )
    assert _fallen(_run(20, PR, _with_visualiser(1)), inventory=some_runs) == (
        FallenLane(VISUALISER_UBUNTU, "20/1", PR, Reported(value=1), 2),
    )


def test_a_lane_whose_count_is_not_reported_is_fallen_with_the_reason():
    run = _run(
        20,
        PR,
        _tests_job(
            UBUNTU,
            lane(TASKS, *TASKS_TESTS, count=NOT_FINISHED),
            lane(VISUALISER, *VISUALISER_TESTS),
        ),
    )

    assert _fallen(run) == (
        FallenLane(
            TASKS_UBUNTU, "20/1", PR, NotReported(reason=NOT_FINISHED), 10
        ),
    )


def _with_lane_source(**options):
    return inventory(
        tests=[
            *(baseline_test(TASKS, name, UBUNTU) for name in TASKS_TESTS),
            *(
                baseline_test(VISUALISER, name, UBUNTU, source=LANE_SOURCE)
                for name in VISUALISER_TESTS
            ),
        ],
        **options,
    )


def test_a_lane_source_run_is_compared_with_baseline_counts_for_its_lanes():
    ledger = _ledger(
        _change(
            replacements=[
                _replacement(
                    _tasks(TASKS_TESTS[0]), _visualiser(NEW_VISUALISER_TEST)
                )
            ]
        )
    )
    source = _run(
        4000,
        MAIN,
        _tests_job(UBUNTU, lane(VISUALISER, *VISUALISER_TESTS)),
        commit=BEFORE_BASELINE,
    )
    short_source = _run(
        4000,
        MAIN,
        _tests_job(UBUNTU, lane(VISUALISER, VISUALISER_TESTS[0])),
        commit=BEFORE_BASELINE,
    )

    assert _fallen(source, inventory=_with_lane_source(), ledger=ledger) == ()
    assert _fallen(
        short_source, inventory=_with_lane_source(), ledger=ledger
    ) == (
        FallenLane(VISUALISER_UBUNTU, LANE_SOURCE, MAIN, Reported(value=1), 2),
    )


def test_a_lane_not_in_the_runs_pipeline_is_not_compared():
    main_only_visualiser = inventory(
        tests=TWO_LANES.tests,
        pipelines={
            PR: [TASKS_UBUNTU],
            MAIN: [TASKS_UBUNTU, VISUALISER_UBUNTU],
        },
    )

    assert (
        _fallen(
            _run(20, PR, _with_visualiser(1)), inventory=main_only_visualiser
        )
        == ()
    )
    assert (
        _fallen(
            _run(20, PR, _without_visualiser()), inventory=main_only_visualiser
        )
        == ()
    )


def test_the_baseline_main_run_is_compared_with_baseline_counts():
    ledger = _ledger(
        _change(
            replacements=[
                _replacement(
                    _visualiser(VISUALISER_TESTS[0]), _tasks(NEW_TASKS_TEST)
                )
            ]
        )
    )
    baseline_main = _run(1000, MAIN, _both_lanes(10), commit=BASELINE_COMMIT)

    assert expected_count(TASKS_UBUNTU, MAIN, TWO_LANES, ledger, ()) == 11
    assert _fallen(baseline_main, ledger=ledger) == ()


def _lanes_not_reported():
    return _tests_job(UBUNTU, lanes_not_reported=NO_LOG)


def _macos_tasks():
    return _tests_job(MACOS, lane(TASKS, "tests/test_a.py::test_a"))


def _ubuntu_hidden(**options):
    return inventory(
        tests=[
            baseline_test(TASKS, "tests/test_a.py::test_a", UBUNTU, MACOS),
            *(
                baseline_test(VISUALISER, name, UBUNTU)
                for name in VISUALISER_TESTS
            ),
        ],
        **options,
    )


def test_a_job_whose_lanes_are_not_reported_leaves_lanes_on_its_os_fallen():
    run = _run(20, PR, _lanes_not_reported(), _macos_tasks())

    assert _fallen(run, inventory=_ubuntu_hidden()) == (
        FallenLane(TASKS_UBUNTU, "20/1", PR, NotReported(reason=NO_LOG), 1),
        FallenLane(
            VISUALISER_UBUNTU, "20/1", PR, NotReported(reason=NO_LOG), 2
        ),
    )


def test_a_job_whose_os_is_not_reported_leaves_every_absent_lane_fallen():
    unknown_os = _tests_job(
        UBUNTU,
        lane(TASKS, "tests/test_a.py::test_a"),
        os_not_reported=NO_OS_LABEL,
    )
    run = _run(20, PR, unknown_os, _macos_tasks())

    assert _fallen(run, inventory=_ubuntu_hidden()) == (
        FallenLane(
            TASKS_UBUNTU, "20/1", PR, NotReported(reason=NO_OS_LABEL), 1
        ),
        FallenLane(
            VISUALISER_UBUNTU, "20/1", PR, NotReported(reason=NO_OS_LABEL), 2
        ),
    )


def test_a_job_whose_lanes_are_not_reported_hides_no_lane_on_another_os():
    run = _run(20, PR, _lanes_not_reported())

    assert FallenLane(TASKS_MACOS, "20/1", PR, Reported(value=0), 1) in _fallen(
        run, inventory=_ubuntu_hidden()
    )


def test_a_lane_whose_count_is_not_reported_hides_no_absent_lane():
    run = _run(
        20,
        PR,
        _tests_job(UBUNTU, lane(TASKS, *TASKS_TESTS, count=NOT_FINISHED)),
    )

    assert FallenLane(
        VISUALISER_UBUNTU, "20/1", PR, Reported(value=0), 2
    ) in _fallen(run)


def test_a_lane_whose_identities_are_not_reported_hides_no_absent_lane():
    run = _run(
        20,
        PR,
        _tests_job(
            UBUNTU,
            lane(TASKS, *TASKS_TESTS, identities_not_reported=NO_LOG),
        ),
    )

    assert FallenLane(
        VISUALISER_UBUNTU, "20/1", PR, Reported(value=0), 2
    ) in _fallen(run)


def test_a_lane_hidden_by_a_reading_falls_even_when_removed_from_some_runs():
    run = _run(20, PR, _lanes_not_reported(), _macos_tasks())
    ledger = _visualiser_removed(LaneRemovalExtent.SOME_RUNS)

    assert [
        fallen.lane
        for fallen in _fallen(run, inventory=_ubuntu_hidden(), ledger=ledger)
    ] == [TASKS_UBUNTU, VISUALISER_UBUNTU]


def test_a_hidden_lane_removed_from_every_run_is_not_fallen():
    run = _run(20, PR, _lanes_not_reported(), _macos_tasks())
    ledger = _visualiser_removed(LaneRemovalExtent.EVERY_RUN)

    assert [
        fallen.lane
        for fallen in _fallen(run, inventory=_ubuntu_hidden(), ledger=ledger)
    ] == [TASKS_UBUNTU]


def test_a_hidden_lane_that_ran_only_in_some_runs_is_not_fallen():
    run = _run(20, PR, _lanes_not_reported(), _macos_tasks())
    some_runs = _ubuntu_hidden(
        ran_only_in={VISUALISER_UBUNTU: [PULL_REQUEST_RUN]}
    )

    assert [fallen.lane for fallen in _fallen(run, inventory=some_runs)] == [
        TASKS_UBUNTU
    ]


def test_an_inventory_run_that_answers_for_no_lane_has_none_fallen():
    not_counted = _run(2000, PR, _tests_job(UBUNTU), commit=BEFORE_BASELINE)

    assert _fallen(not_counted) == ()
