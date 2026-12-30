import pytest

from tasks.shared.baseline_coverage.accounting import Accounting
from tasks.shared.baseline_coverage.gate_changes import (
    GateChange,
    GateChangeLedger,
    LaneRemoval,
    LaneRemovalExtent,
    ReferenceRemoval,
    ReferenceReplacement,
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
from tasks.shared.baseline_coverage.references import judge_references
from tasks.shared.baseline_coverage.runs import run_standings
from tasks.shared.ci_timing.baseline_inventory import Pipeline
from tasks.shared.ci_timing.record import NonQualifyingKind, NotReportedReason
from tests.unit.tasks.shared.baseline_coverage.histories import (
    BEFORE_BASELINE,
    LATER,
    baseline_history,
)
from tests.unit.tasks.shared.baseline_coverage.inventories import (
    MACOS,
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
    not_qualifying,
    pipeline_run,
)

PR = Pipeline.PULL_REQUEST
MAIN = Pipeline.MAIN
EVERYWHERE = frozenset(Pipeline)
TEST_A = "tests/test_a.py::test_a"
TEST_B = "tests/test_a.py::test_b"
NEW_TEST = "tests/test_new.py::test_new"
OTHER_NEW_TEST = "tests/test_new.py::test_other"
VISUALISER_TEST = "src/a.rs tests::a"
LANE_SOURCE = "4000/1"
ENTRY = "gate: drop a test"
OTHER_ENTRY = "gate: drop another test"
COMMIT = "f" * 40

UBUNTU_A = reference(f"{TASKS}|ubuntu|{TEST_A}")
MACOS_A = reference(f"{TASKS}|macos|{TEST_A}")
UBUNTU_B = reference(f"{TASKS}|ubuntu|{TEST_B}")
NEW = reference(f"{TASKS}|ubuntu|{NEW_TEST}")
OTHER_NEW = reference(f"{TASKS}|ubuntu|{OTHER_NEW_TEST}")
VISUALISER_UBUNTU = reference(f"{VISUALISER}|ubuntu|src/a.rs%20tests::a")

INVENTORY = inventory()
NO_GATE_CHANGES = GateChangeLedger(gate_changes=())


def _tests(os, *names, **options):
    return job(f"Tests {os}", os, lanes=[lane(TASKS, *names, **options)])


def _run(run_id, pipeline, *jobs, commit=LATER, **options):
    return pipeline_run(run_id, pipeline, commit, jobs=jobs, **options)


def _ledger(*changes):
    return GateChangeLedger(gate_changes=tuple(changes))


def _change(entry=ENTRY, *, removals=(), replacements=(), lane_removals=()):
    return GateChange(
        entry=entry,
        reference_removals=tuple(removals),
        reference_replacements=tuple(replacements),
        lane_removals=tuple(lane_removals),
        check_removals=(),
        check_moves=(),
    )


def _removal(of, pipelines=EVERYWHERE, entry=ENTRY):
    return ReferenceRemoval(of, frozenset(pipelines), entry)


def _replacement(of, by, pipelines=EVERYWHERE, entry=ENTRY):
    return ReferenceReplacement(of, by, frozenset(pipelines), entry)


def _named(kind, *, verdict=NamedCommitVerdict.ACCEPTED, reason=None):
    return NamedCommitJudgement(
        NamedCommit(kind=kind, reference=UBUNTU_A, commit=COMMIT),
        verdict=verdict,
        broken=None
        if reason is None
        else BrokenRule(NamedCommitRule.AFTER_THE_BASELINE, reason),
    )


def _judge(*records, inventory=INVENTORY, ledger=NO_GATE_CHANGES, named=()):
    standings = run_standings(records, inventory, baseline_history())
    judgements = judge_references(
        inventory, ledger, named, runs_shown(standings, {})
    )
    return {judgement.reference: judgement for judgement in judgements}


def _runs(judgement):
    return [sighting.run for sighting in judgement.sightings]


def test_a_reference_found_in_a_counted_run_still_runs_naming_it():
    judgement = _judge(_run(20, PR, _tests(UBUNTU, TEST_A)))[UBUNTU_A]

    assert judgement.accounting is Accounting.STILL_RUNS
    assert _runs(judgement) == ["20/1"]
    assert judgement.reasons == ()


def test_each_os_of_a_test_is_found_in_whichever_pipeline_ran_it():
    judgements = _judge(
        _run(20, PR, _tests(UBUNTU, TEST_A)),
        _run(21, MAIN, _tests(MACOS, TEST_A)),
    )

    assert judgements[UBUNTU_A].accounting is Accounting.STILL_RUNS
    assert _runs(judgements[UBUNTU_A]) == ["20/1"]
    assert judgements[MACOS_A].accounting is Accounting.STILL_RUNS
    assert _runs(judgements[MACOS_A]) == ["21/1"]


def test_a_reference_absent_from_its_lane_is_missing_naming_where_it_ran():
    judgement = _judge(
        _run(20, PR, _tests(UBUNTU, TEST_B), _tests(MACOS, TEST_A)),
        _run(21, MAIN, _tests(UBUNTU, TEST_B)),
    )[UBUNTU_A]

    assert judgement.accounting is Accounting.MISSING
    assert any("not found" in reason for reason in judgement.reasons)
    assert judgement.found_on == (MACOS,)


def test_a_test_found_only_on_ubuntu_leaves_its_macos_reference_missing():
    judgement = _judge(_run(20, PR, _tests(UBUNTU, TEST_A, TEST_B)))[MACOS_A]

    assert judgement.accounting is Accounting.MISSING
    assert judgement.found_on == (UBUNTU,)


def test_a_reference_found_only_in_a_run_that_does_not_qualify_is_missing():
    not_green = not_qualifying(NonQualifyingKind.RED_RESULT)
    records = [
        _run(
            20,
            PR,
            _tests(UBUNTU, TEST_A),
            qualifying=False,
            reasons=[not_green],
        )
    ]

    judgement = _judge(*records)[UBUNTU_A]

    assert judgement.accounting is Accounting.MISSING
    apart = run_standings(records, INVENTORY, baseline_history()).apart
    assert [run.run for run in apart] == ["20/1"]


def test_a_lane_whose_tests_are_not_reported_leaves_its_references_missing():
    unrecognised = NotReportedReason.PER_TEST_LINES_NOT_RECOGNISED
    judgements = _judge(
        _run(
            20,
            PR,
            _tests(
                UBUNTU, TEST_A, TEST_B, identities_not_reported=unrecognised
            ),
        )
    )

    for missing in (UBUNTU_A, UBUNTU_B):
        judgement = judgements[missing]
        assert judgement.accounting is Accounting.MISSING
        assert (
            f"in 20/1, job Tests ubuntu, lane {TASKS} identities not "
            f"reported: {unrecognised}"
        ) in judgement.reasons


def test_a_lane_not_reported_in_one_run_still_runs_when_another_found_it():
    unrecognised = NotReportedReason.PER_TEST_LINES_NOT_RECOGNISED
    judgement = _judge(
        _run(
            20, PR, _tests(UBUNTU, TEST_A, identities_not_reported=unrecognised)
        ),
        _run(21, PR, _tests(UBUNTU, TEST_A)),
    )[UBUNTU_A]

    assert judgement.accounting is Accounting.STILL_RUNS
    assert _runs(judgement) == ["21/1"]


def test_a_job_whose_lanes_are_not_reported_leaves_its_references_missing():
    no_log = NotReportedReason.NO_JOB_LOG
    judgement = _judge(
        _run(20, PR, job("Tests", UBUNTU, lanes_not_reported=no_log))
    )[UBUNTU_A]

    assert judgement.accounting is Accounting.MISSING
    assert (
        f"in 20/1, job Tests, lanes not reported: {no_log}"
    ) in judgement.reasons


def test_a_reference_removed_everywhere_is_removed_by_its_gate_change():
    judgement = _judge(
        _run(20, PR, _tests(UBUNTU, TEST_B)),
        ledger=_ledger(_change(removals=[_removal(UBUNTU_A)])),
    )[UBUNTU_A]

    assert judgement.accounting is Accounting.REMOVED_BY_GATE_CHANGE
    assert judgement.entries == (ENTRY,)


def test_a_reference_removed_from_pull_requests_still_runs_on_main():
    ledger = _ledger(_change(removals=[_removal(MACOS_A, [PR])]))

    kept = _judge(
        _run(20, PR, _tests(MACOS, TEST_B)),
        _run(21, MAIN, _tests(MACOS, TEST_A)),
        ledger=ledger,
    )[MACOS_A]
    lost = _judge(
        _run(20, PR, _tests(MACOS, TEST_A)),
        _run(21, MAIN, _tests(MACOS, TEST_B)),
        ledger=ledger,
    )[MACOS_A]

    assert kept.accounting is Accounting.STILL_RUNS
    assert kept.entries == (ENTRY,)
    assert _runs(kept) == ["21/1"]
    assert lost.accounting is Accounting.MISSING


def test_a_reference_is_replaced_everywhere_once_its_replacement_runs():
    judgement = _judge(
        _run(20, PR, _tests(UBUNTU, NEW_TEST)),
        _run(21, MAIN, _tests(UBUNTU, NEW_TEST)),
        ledger=_ledger(_change(replacements=[_replacement(UBUNTU_A, NEW)])),
    )[UBUNTU_A]

    assert judgement.accounting is Accounting.REPLACED_BY_GATE_CHANGE
    assert judgement.entries == (ENTRY,)
    (replaced,) = judgement.replacements
    assert replaced.replacement == NEW
    assert [sighting.run for sighting in replaced.sightings] == [
        "20/1",
        "21/1",
    ]


def test_a_replacement_that_does_not_run_leaves_the_reference_missing():
    judgement = _judge(
        _run(20, PR, _tests(UBUNTU, TEST_B)),
        _run(21, MAIN, _tests(UBUNTU, TEST_B)),
        ledger=_ledger(_change(replacements=[_replacement(UBUNTU_A, NEW)])),
    )[UBUNTU_A]

    assert judgement.accounting is Accounting.MISSING
    assert any(NEW.text in reason for reason in judgement.reasons)


@pytest.mark.parametrize(
    ("extent", "accounting"),
    [
        (LaneRemovalExtent.EVERY_RUN, Accounting.REPLACED_BY_GATE_CHANGE),
        (LaneRemovalExtent.SOME_RUNS, Accounting.MISSING),
    ],
)
def test_a_replacement_is_not_expected_where_its_lane_no_longer_runs(
    extent, accounting
):
    lane_removal = LaneRemoval(
        lane_key(TASKS, UBUNTU), extent, frozenset({PR}), OTHER_ENTRY
    )

    judgement = _judge(
        _run(20, PR, _tests(MACOS, TEST_A)),
        _run(21, MAIN, _tests(UBUNTU, NEW_TEST)),
        ledger=_ledger(
            _change(replacements=[_replacement(UBUNTU_A, NEW)]),
            _change(OTHER_ENTRY, lane_removals=[lane_removal]),
        ),
    )[UBUNTU_A]

    assert judgement.accounting is accounting


def test_a_replacement_is_still_expected_where_its_lane_runs():
    lane_removal = LaneRemoval(
        lane_key(TASKS, UBUNTU),
        LaneRemovalExtent.EVERY_RUN,
        frozenset({PR}),
        OTHER_ENTRY,
    )

    judgement = _judge(
        _run(20, PR, _tests(MACOS, TEST_A)),
        _run(21, MAIN, _tests(UBUNTU, TEST_B)),
        ledger=_ledger(
            _change(replacements=[_replacement(UBUNTU_A, NEW)]),
            _change(OTHER_ENTRY, lane_removals=[lane_removal]),
        ),
    )[UBUNTU_A]

    assert judgement.reasons == (
        f"replacement {NEW.text} not found in a counted run of push to main",
    )


def test_two_replacements_found_in_different_runs_replace_the_reference():
    ledger = _ledger(
        _change(
            replacements=[
                _replacement(UBUNTU_A, NEW),
                _replacement(UBUNTU_A, OTHER_NEW),
            ]
        )
    )

    replaced = _judge(
        _run(20, PR, _tests(UBUNTU, NEW_TEST)),
        _run(21, PR, _tests(UBUNTU, OTHER_NEW_TEST)),
        _run(22, MAIN, _tests(UBUNTU, NEW_TEST, OTHER_NEW_TEST)),
        ledger=ledger,
    )[UBUNTU_A]
    one_absent = _judge(
        _run(20, PR, _tests(UBUNTU, NEW_TEST)),
        _run(22, MAIN, _tests(UBUNTU, NEW_TEST, OTHER_NEW_TEST)),
        ledger=ledger,
    )[UBUNTU_A]

    assert replaced.accounting is Accounting.REPLACED_BY_GATE_CHANGE
    assert one_absent.accounting is Accounting.MISSING
    assert any(OTHER_NEW.text in reason for reason in one_absent.reasons)
    assert not any(f"{NEW.text} " in reason for reason in one_absent.reasons)


def test_a_reference_replaced_in_pull_requests_must_still_run_on_main():
    ledger = _ledger(_change(replacements=[_replacement(UBUNTU_A, NEW, [PR])]))

    replaced = _judge(
        _run(20, PR, _tests(UBUNTU, NEW_TEST)),
        _run(21, MAIN, _tests(UBUNTU, TEST_A)),
        ledger=ledger,
    )[UBUNTU_A]
    lost_on_main = _judge(
        _run(20, PR, _tests(UBUNTU, NEW_TEST)),
        _run(21, MAIN, _tests(UBUNTU, TEST_B)),
        ledger=ledger,
    )[UBUNTU_A]
    replacement_only_on_main = _judge(
        _run(20, PR, _tests(UBUNTU, TEST_B)),
        _run(21, MAIN, _tests(UBUNTU, TEST_A, NEW_TEST)),
        ledger=ledger,
    )[UBUNTU_A]

    assert replaced.accounting is Accounting.REPLACED_BY_GATE_CHANGE
    assert _runs(replaced) == ["21/1"]
    assert lost_on_main.accounting is Accounting.MISSING
    assert replacement_only_on_main.accounting is Accounting.MISSING


def test_an_accepted_named_commit_accounts_for_the_reference():
    removed = _named(OrdinaryChange.REMOVED)
    renamed = _named(OrdinaryChange.RENAMED)

    by_removal = _judge(named=[removed])[UBUNTU_A]
    by_rename = _judge(named=[renamed])[UBUNTU_A]

    assert by_removal.accounting is Accounting.REMOVED_BY_NAMED_COMMIT
    assert by_removal.named_commit == removed
    assert by_rename.accounting is Accounting.RENAMED_BY_NAMED_COMMIT
    assert by_rename.named_commit == renamed


def test_a_rejected_named_commit_leaves_the_reference_missing_even_if_it_runs():
    rejected = _named(
        OrdinaryChange.REMOVED,
        verdict=NamedCommitVerdict.REJECTED,
        reason="reachable from the baseline commit",
    )

    judgement = _judge(
        _run(20, PR, _tests(UBUNTU, TEST_A)),
        _run(21, MAIN, _tests(UBUNTU, TEST_A)),
        named=[rejected],
    )[UBUNTU_A]

    assert judgement.accounting is Accounting.MISSING
    assert judgement.reasons == ("reachable from the baseline commit",)
    assert judgement.named_commit == rejected


def test_a_named_commit_not_applied_leaves_the_reference_to_the_runs():
    not_applied = _named(
        OrdinaryChange.REMOVED,
        verdict=NamedCommitVerdict.NOT_APPLIED,
        reason="no counted run contains the recorded commit yet",
    )

    judgement = _judge(
        _run(20, PR, _tests(UBUNTU, TEST_A)),
        _run(21, MAIN, _tests(UBUNTU, TEST_A)),
        named=[not_applied],
    )[UBUNTU_A]

    assert judgement.accounting is Accounting.STILL_RUNS
    assert judgement.named_commit is None


def test_a_reference_of_a_pull_request_only_lane_needs_no_main_run():
    pull_request_only = inventory(
        pipelines={PR: [lane_key(TASKS, UBUNTU), lane_key(TASKS, MACOS)]}
    )

    removed = _judge(
        inventory=pull_request_only,
        ledger=_ledger(_change(removals=[_removal(UBUNTU_A, [PR])])),
    )[UBUNTU_A]
    replaced = _judge(
        _run(20, PR, _tests(UBUNTU, NEW_TEST)),
        inventory=pull_request_only,
        ledger=_ledger(
            _change(replacements=[_replacement(UBUNTU_A, NEW, [PR])])
        ),
    )[UBUNTU_A]

    assert removed.accounting is Accounting.REMOVED_BY_GATE_CHANGE
    assert replaced.accounting is Accounting.REPLACED_BY_GATE_CHANGE


def test_a_main_only_reference_with_no_counted_main_run_is_missing():
    main_only = inventory(pipelines={MAIN: [lane_key(TASKS, UBUNTU)]})

    judgement = _judge(
        _run(20, PR, _tests(UBUNTU, TEST_A)), inventory=main_only
    )[UBUNTU_A]

    assert judgement.accounting is Accounting.MISSING
    assert judgement.reasons == ("no counted run of push to main in the set",)


def test_a_lane_source_run_before_the_baseline_answers_only_for_its_lanes():
    sourced = inventory(
        tests=[
            baseline_test(TASKS, TEST_A, UBUNTU),
            baseline_test(
                VISUALISER, VISUALISER_TEST, UBUNTU, source=LANE_SOURCE
            ),
        ],
        pipelines={
            MAIN: [lane_key(TASKS, UBUNTU), lane_key(VISUALISER, UBUNTU)]
        },
    )
    source_run = _run(
        4000,
        MAIN,
        job(
            "Tests",
            UBUNTU,
            lanes=[lane(TASKS, TEST_A), lane(VISUALISER, VISUALISER_TEST)],
        ),
        commit=BEFORE_BASELINE,
    )

    judgements = _judge(source_run, inventory=sourced)

    assert judgements[VISUALISER_UBUNTU].accounting is Accounting.STILL_RUNS
    assert _runs(judgements[VISUALISER_UBUNTU]) == [LANE_SOURCE]
    assert judgements[UBUNTU_A].accounting is Accounting.MISSING
    assert judgements[UBUNTU_A].reasons == (
        "no counted run of push to main in the set",
    )


def test_every_inventory_reference_is_judged_exactly_once():
    judgements = judge_references(
        INVENTORY,
        _ledger(_change(removals=[_removal(UBUNTU_A)])),
        [],
        runs_shown(
            run_standings(
                [_run(20, PR, _tests(UBUNTU, TEST_A, TEST_B))],
                INVENTORY,
                baseline_history(),
            ),
            {},
        ),
    )

    judged = [judgement.reference for judgement in judgements]
    assert sorted(judged, key=lambda ref: ref.text) == sorted(
        (sourced.reference for sourced in INVENTORY.references()),
        key=lambda ref: ref.text,
    )


def test_a_pull_request_only_reference_replaced_everywhere_needs_no_main_run():
    pull_request_only = inventory(
        pipelines={PR: [lane_key(TASKS, UBUNTU), lane_key(TASKS, MACOS)]}
    )

    judgement = _judge(
        _run(20, PR, _tests(UBUNTU, NEW_TEST)),
        inventory=pull_request_only,
        ledger=_ledger(_change(replacements=[_replacement(UBUNTU_A, NEW)])),
    )[UBUNTU_A]

    assert judgement.accounting is Accounting.REPLACED_BY_GATE_CHANGE
    assert judgement.reasons == ()


def test_an_accepted_named_commit_outweighs_a_rejected_one():
    rejected = _named(
        OrdinaryChange.REMOVED,
        verdict=NamedCommitVerdict.REJECTED,
        reason="reachable from the baseline commit",
    )
    accepted = _named(OrdinaryChange.RENAMED)

    for named in ([rejected, accepted], [accepted, rejected]):
        judgement = _judge(named=named)[UBUNTU_A]

        assert judgement.accounting is Accounting.RENAMED_BY_NAMED_COMMIT
        assert judgement.named_commit == accepted


def test_a_rejected_named_commit_names_the_oses_its_test_was_found_on():
    rejected = _named(
        OrdinaryChange.REMOVED,
        verdict=NamedCommitVerdict.REJECTED,
        reason="reachable from the baseline commit",
    )

    judgement = _judge(_run(20, PR, _tests(MACOS, TEST_A)), named=[rejected])[
        UBUNTU_A
    ]

    assert judgement.found_on == (MACOS,)


def test_a_reference_accounted_for_names_no_oses_it_was_found_on():
    judgements = _judge(
        _run(20, PR, _tests(UBUNTU, TEST_A, TEST_B)),
        _run(21, MAIN, _tests(UBUNTU, TEST_A, TEST_B)),
        named=[_named(OrdinaryChange.REMOVED)],
    )

    assert judgements[UBUNTU_A].found_on == ()
    assert judgements[UBUNTU_B].found_on == ()


def test_a_job_whose_os_is_not_reported_leaves_its_references_missing():
    no_log = NotReportedReason.NO_JOB_LOG
    judgement = _judge(
        _run(20, PR, job("Tests", UBUNTU, os_not_reported=no_log))
    )[UBUNTU_A]

    assert judgement.accounting is Accounting.MISSING
    assert f"in 20/1, job Tests, os not reported: {no_log}" in (
        judgement.reasons
    )


def test_a_missing_reference_names_no_reading_that_could_not_hide_it():
    no_log = NotReportedReason.NO_JOB_LOG
    judgement = _judge(
        _run(
            20,
            PR,
            job(
                "Tests ubuntu",
                UBUNTU,
                lanes=[lane(TASKS, TEST_B, count=no_log)],
            ),
            job("Tests macos", MACOS, lanes_not_reported=no_log),
        )
    )[UBUNTU_A]

    assert judgement.accounting is Accounting.MISSING
    assert not any("not reported" in reason for reason in judgement.reasons)


def test_a_replacement_with_no_counted_run_of_its_pipeline_says_so():
    judgement = _judge(
        _run(20, PR, _tests(UBUNTU, NEW_TEST)),
        ledger=_ledger(_change(replacements=[_replacement(UBUNTU_A, NEW)])),
    )[UBUNTU_A]

    assert judgement.accounting is Accounting.MISSING
    assert judgement.reasons == (
        f"replacement {NEW.text}: no counted run of push to main in the set",
    )


def test_a_removal_from_a_pipeline_the_reference_never_ran_in_is_not_named():
    pull_request_only = inventory(
        pipelines={PR: [lane_key(TASKS, UBUNTU), lane_key(TASKS, MACOS)]}
    )

    judgement = _judge(
        _run(20, PR, _tests(UBUNTU, TEST_A)),
        inventory=pull_request_only,
        ledger=_ledger(_change(removals=[_removal(UBUNTU_A, [MAIN])])),
    )[UBUNTU_A]

    assert judgement.accounting is Accounting.STILL_RUNS
    assert judgement.entries == ()


def test_an_entry_removing_and_replacing_a_reference_is_named_once():
    judgement = _judge(
        _run(20, MAIN, _tests(UBUNTU, NEW_TEST)),
        ledger=_ledger(
            _change(
                removals=[_removal(UBUNTU_A, [PR])],
                replacements=[_replacement(UBUNTU_A, NEW, [MAIN])],
            )
        ),
    )[UBUNTU_A]

    assert judgement.accounting is Accounting.REPLACED_BY_GATE_CHANGE
    assert judgement.entries == (ENTRY,)


def test_a_replacement_two_entries_expect_is_reported_missing_once():
    judgement = _judge(
        _run(20, PR, _tests(UBUNTU, TEST_B)),
        _run(21, MAIN, _tests(UBUNTU, TEST_B)),
        ledger=_ledger(
            _change(replacements=[_replacement(UBUNTU_A, NEW)]),
            _change(
                OTHER_ENTRY,
                replacements=[_replacement(UBUNTU_A, NEW, entry=OTHER_ENTRY)],
            ),
        ),
    )[UBUNTU_A]

    assert judgement.entries == (ENTRY, OTHER_ENTRY)
    assert judgement.reasons == (
        f"replacement {NEW.text} not found in a counted run of pull request",
        f"replacement {NEW.text} not found in a counted run of push to main",
    )


def test_a_replacement_seen_only_in_a_source_run_does_not_replace():
    other_visualiser_test = "src/b.rs tests::b"
    sourced = inventory(
        tests=[
            baseline_test(
                VISUALISER, VISUALISER_TEST, UBUNTU, source=LANE_SOURCE
            ),
            baseline_test(
                VISUALISER, other_visualiser_test, UBUNTU, source=LANE_SOURCE
            ),
        ],
        pipelines={MAIN: [lane_key(VISUALISER, UBUNTU)]},
    )
    replacement = reference(f"{VISUALISER}|ubuntu|src/b.rs%20tests::b")
    source_run = _run(
        4000,
        MAIN,
        job(
            "Tests",
            UBUNTU,
            lanes=[lane(VISUALISER, VISUALISER_TEST, other_visualiser_test)],
        ),
        commit=BEFORE_BASELINE,
    )
    counted_run = _run(21, MAIN, job("Tests", UBUNTU, lanes=[lane(VISUALISER)]))

    judgement = _judge(
        source_run,
        counted_run,
        inventory=sourced,
        ledger=_ledger(
            _change(replacements=[_replacement(VISUALISER_UBUNTU, replacement)])
        ),
    )[VISUALISER_UBUNTU]

    assert judgement.accounting is Accounting.MISSING
    assert judgement.reasons == (
        f"replacement {replacement.text} not found in a counted run of "
        "push to main",
    )
    (replaced,) = judgement.replacements
    assert replaced.sightings == ()


def test_a_lane_source_run_not_reporting_its_lane_names_that_reading():
    unrecognised = NotReportedReason.PER_TEST_LINES_NOT_RECOGNISED
    sourced = inventory(
        tests=[
            baseline_test(
                VISUALISER, VISUALISER_TEST, UBUNTU, source=LANE_SOURCE
            ),
        ],
        pipelines={MAIN: [lane_key(VISUALISER, UBUNTU)]},
    )
    source_run = _run(
        4000,
        MAIN,
        job(
            "Tests",
            UBUNTU,
            lanes=[
                lane(
                    VISUALISER,
                    VISUALISER_TEST,
                    identities_not_reported=unrecognised,
                )
            ],
        ),
        commit=BEFORE_BASELINE,
    )

    judgement = _judge(source_run, inventory=sourced)[VISUALISER_UBUNTU]

    assert judgement.accounting is Accounting.MISSING
    assert judgement.reasons == (
        "not found in a counted run of push to main",
        f"in {LANE_SOURCE}, job Tests, lane {VISUALISER} identities not "
        f"reported: {unrecognised}",
    )
