from dataclasses import replace

import pytest

from tasks.shared.baseline_coverage.accounting import Accounting
from tasks.shared.baseline_coverage.coverage import UnreadRun, judge_coverage
from tasks.shared.baseline_coverage.experiment_ledger import ExperimentLedger
from tasks.shared.baseline_coverage.gate_changes import (
    CheckMove,
    GateChange,
    GateChangeLedger,
)
from tasks.shared.baseline_coverage.lane_counts import FallenLane
from tasks.shared.baseline_coverage.ledger_entries import MalformedLedgerEntry
from tasks.shared.baseline_coverage.named_commits import (
    FromArgument,
    NamedCommit,
    NamedCommitRule,
    NamedCommitVerdict,
    OrdinaryChange,
)
from tasks.shared.baseline_coverage.observations import (
    JobTasks,
    ReadingNotReported,
)
from tasks.shared.baseline_coverage.ordinary_change_records import (
    OrdinaryChangeRecord,
)
from tasks.shared.baseline_coverage.test_layouts import repository_test_layouts
from tasks.shared.ci_timing.baseline_inventory import Pipeline
from tasks.shared.ci_timing.errors import RepeatedRunError
from tasks.shared.ci_timing.record import (
    JobConclusion,
    NonQualifyingKind,
    NotReportedReason,
    Reported,
)
from tests.unit.tasks.shared.baseline_coverage.histories import (
    BEFORE_BASELINE,
    LATER,
    NOT_HELD,
    FakeHistory,
    baseline_history,
)
from tests.unit.tasks.shared.baseline_coverage.inventories import (
    MACOS,
    PULL_REQUEST_RUN,
    TASKS,
    UBUNTU,
    baseline_check,
    check_key,
    inventory,
    lane_key,
    not_run_in,
    reference,
)
from tests.unit.tasks.shared.baseline_coverage.records import (
    job,
    lane,
    not_qualifying,
    pipeline_run,
    scheduled_run,
)

PR = Pipeline.PULL_REQUEST
MAIN = Pipeline.MAIN
TEST_A = "tests/test_a.py::test_a"
TEST_B = "tests/test_a.py::test_b"
POLICY_SCHEDULE = "policy-schedule.yml"
ENTRY = "gate: move lint to a schedule"
LINT = check_key("ubuntu|task|lint:check")
DEPLOY = check_key("ubuntu|task|deploy:check")
UBUNTU_A = reference(f"{TASKS}|ubuntu|{TEST_A}")

INVENTORY = inventory(
    checks=[
        baseline_check(LINT.text, PR, MAIN),
        baseline_check(DEPLOY.text, MAIN, not_run=[not_run_in(MAIN)]),
    ]
)
MACOS_A = reference(f"{TASKS}|macos|{TEST_A}")
RECORD = f"{LATER[:12]}: remove test_a"
NO_GATE_CHANGES = GateChangeLedger(gate_changes=())
NO_ENTRIES = ExperimentLedger(
    NO_GATE_CHANGES, ordinary_changes=(), malformed=()
)


def _ledger(*records, gate_changes=NO_GATE_CHANGES, malformed=()):
    return ExperimentLedger(gate_changes, tuple(records), tuple(malformed))


def _record(*, removed=(), renamed=(), commit=LATER):
    return OrdinaryChangeRecord(
        entry=RECORD,
        commit=commit,
        removed=tuple(removed),
        renamed=tuple(renamed),
    )


def _changing(*paths):
    history = baseline_history()
    return FakeHistory(parents=history.parents, changed={LATER: paths})


def _pipeline_jobs(
    *,
    ubuntu_tests=(TEST_A, TEST_B),
    macos_tests=(TEST_A, TEST_B),
    tasks=("lint:check",),
):
    return [
        job(
            "Tests ubuntu",
            UBUNTU,
            lanes=[lane(TASKS, *ubuntu_tests)],
            tasks=list(tasks),
        ),
        job("Tests macos", MACOS, lanes=[lane(TASKS, *macos_tests)]),
    ]


def _runs_without_test_a(**oses):
    return [
        pipeline_run(20, PR, LATER, jobs=_pipeline_jobs(**oses)),
        pipeline_run(21, MAIN, LATER, jobs=_pipeline_jobs(**oses)),
    ]


def _passing_runs():
    return [
        pipeline_run(20, PR, LATER, jobs=_pipeline_jobs()),
        pipeline_run(21, MAIN, LATER, jobs=_pipeline_jobs()),
    ]


def _coverage(
    *records,
    ledger=NO_ENTRIES,
    named=(),
    unread=(),
    history=None,
):
    history = history or baseline_history()
    return judge_coverage(
        INVENTORY,
        ledger,
        named,
        records or _passing_runs(),
        unread,
        history,
        repository_test_layouts(history),
    )


def test_a_set_that_runs_everything_holds():
    coverage = _coverage()

    assert coverage.holds
    assert {judgement.accounting for judgement in coverage.references} == {
        Accounting.STILL_RUNS
    }
    assert [judgement.accounting for judgement in coverage.checks] == [
        Accounting.STILL_RUNS,
        Accounting.NOT_RUN_AT_BASELINE,
    ]


def _missing(judgements):
    return (replace(judgements[0], accounting=Accounting.MISSING),)


@pytest.mark.parametrize(
    "lost",
    [
        pytest.param(
            lambda coverage: {"references": _missing(coverage.references)},
            id="a missing reference",
        ),
        pytest.param(
            lambda coverage: {"checks": _missing(coverage.checks)},
            id="a missing check",
        ),
        pytest.param(
            lambda _: {
                "fallen": (
                    FallenLane(
                        lane_key(TASKS, UBUNTU),
                        "20/1",
                        PR,
                        Reported(value=1),
                        2,
                    ),
                )
            },
            id="a fallen lane",
        ),
        pytest.param(
            lambda _: {
                "malformed": (
                    MalformedLedgerEntry(
                        "Gate changes", ENTRY, "Gate", "field missing"
                    ),
                )
            },
            id="a malformed entry",
        ),
        pytest.param(
            lambda _: {"unread": (UnreadRun("22/1", "no saved copy"),)},
            id="a run not read",
        ),
    ],
)
def test_coverage_does_not_hold_with_any_one_loss(lost):
    coverage = _coverage()

    assert not replace(coverage, **lost(coverage)).holds


def test_runs_apart_and_checks_not_run_at_the_baseline_leave_it_holding():
    not_green = not_qualifying(NonQualifyingKind.RED_RESULT)
    coverage = _coverage(
        *_passing_runs(),
        pipeline_run(
            22,
            PR,
            LATER,
            jobs=_pipeline_jobs(),
            qualifying=False,
            reasons=[not_green],
        ),
    )

    assert [apart.run for apart in coverage.standings.apart] == ["22/1"]
    assert coverage.holds


def test_a_reading_not_reported_in_a_source_run_is_listed():
    no_log = NotReportedReason.NO_JOB_LOG
    coverage = _coverage(
        *_passing_runs(),
        pipeline_run(
            2000,
            PR,
            BEFORE_BASELINE,
            jobs=[job("Check", UBUNTU, tasks_not_reported=no_log)],
        ),
    )

    assert (
        ReadingNotReported(
            PULL_REQUEST_RUN, "Check", UBUNTU, JobTasks(), no_log
        )
        in coverage.not_reported
    )


def test_a_moved_check_whose_job_did_not_complete_names_its_run_apart():
    ledger = _ledger(
        gate_changes=GateChangeLedger(
            gate_changes=(
                GateChange(
                    entry=ENTRY,
                    reference_removals=(),
                    reference_replacements=(),
                    lane_removals=(),
                    check_removals=(),
                    check_moves=(
                        CheckMove(LINT, POLICY_SCHEDULE, UBUNTU, ENTRY),
                    ),
                ),
            )
        )
    )
    coverage = _coverage(
        *_passing_runs(),
        scheduled_run(
            30,
            POLICY_SCHEDULE,
            LATER,
            jobs=[
                job(
                    "Lint",
                    UBUNTU,
                    tasks=["lint:check"],
                    conclusion=JobConclusion.CANCELLED,
                )
            ],
        ),
        ledger=ledger,
    )

    assert coverage.checks_not_counted == {"30/1": (LINT,)}
    assert "30/1" in [apart.run for apart in coverage.standings.apart]
    assert not coverage.holds


def test_a_rejected_removal_does_not_lower_the_expected_count():
    coverage = _coverage(
        pipeline_run(20, PR, LATER, jobs=_pipeline_jobs(ubuntu_tests=[TEST_B])),
        pipeline_run(21, MAIN, LATER, jobs=_pipeline_jobs()),
        named=[NamedCommit(OrdinaryChange.REMOVED, UBUNTU_A, NOT_HELD)],
    )

    (named,) = coverage.named_commits
    assert named.verdict is NamedCommitVerdict.REJECTED
    assert [
        (fallen.lane, fallen.run, fallen.expected) for fallen in coverage.fallen
    ] == [(lane_key(TASKS, UBUNTU), "20/1", 2)]
    assert not coverage.holds


def test_a_malformed_entry_and_a_run_not_read_are_carried_and_lose_coverage():
    malformed = MalformedLedgerEntry(
        "Gate changes", ENTRY, "Gate", "field missing"
    )
    unread = UnreadRun("22/1", "no saved copy")

    coverage = _coverage(
        ledger=_ledger(malformed=[malformed]),
        unread=[unread],
    )

    assert coverage.malformed == (malformed,)
    assert coverage.unread == (unread,)
    assert not coverage.holds


def _lanes_fallen(coverage):
    return [
        (fallen.lane, fallen.run, fallen.expected) for fallen in coverage.fallen
    ]


def _accounting_of(coverage, of):
    (judgement,) = [j for j in coverage.references if j.reference == of]
    return judgement.accounting


def test_an_accepted_recorded_removal_accounts_and_lowers_the_lane_count():
    coverage = _coverage(
        *_runs_without_test_a(ubuntu_tests=[TEST_B]),
        ledger=_ledger(_record(removed=[UBUNTU_A])),
        history=_changing("tests/test_a.py"),
    )

    assert (
        _accounting_of(coverage, UBUNTU_A) is Accounting.REMOVED_BY_NAMED_COMMIT
    )
    assert _lanes_fallen(coverage) == []
    assert coverage.holds


def test_an_accepted_recorded_rename_leaves_the_expected_count():
    coverage = _coverage(
        *_runs_without_test_a(ubuntu_tests=[TEST_B]),
        ledger=_ledger(_record(renamed=[UBUNTU_A])),
        history=_changing("tests/test_a.py"),
    )

    assert (
        _accounting_of(coverage, UBUNTU_A) is Accounting.RENAMED_BY_NAMED_COMMIT
    )
    assert _lanes_fallen(coverage) == [
        (lane_key(TASKS, UBUNTU), "20/1", 2),
        (lane_key(TASKS, UBUNTU), "21/1", 2),
    ]


def test_a_recorded_removal_not_applied_leaves_the_reference_to_the_runs():
    coverage = _coverage(
        ledger=_ledger(_record(removed=[UBUNTU_A], commit=NOT_HELD)),
        history=_changing("tests/test_a.py"),
    )

    (named,) = coverage.named_commits
    assert named.verdict is NamedCommitVerdict.NOT_APPLIED
    assert _accounting_of(coverage, UBUNTU_A) is Accounting.STILL_RUNS
    assert coverage.holds


def test_a_recorded_removal_not_applied_keeps_the_baseline_count():
    coverage = _coverage(
        *_runs_without_test_a(ubuntu_tests=[TEST_B]),
        ledger=_ledger(_record(removed=[UBUNTU_A], commit=NOT_HELD)),
        history=_changing("tests/test_a.py"),
    )

    assert _accounting_of(coverage, UBUNTU_A) is Accounting.MISSING
    assert (lane_key(TASKS, UBUNTU), "20/1", 2) in _lanes_fallen(coverage)


def test_a_rejected_recorded_removal_leaves_the_reference_missing():
    coverage = _coverage(
        *_runs_without_test_a(ubuntu_tests=[TEST_B]),
        ledger=_ledger(_record(removed=[UBUNTU_A])),
        history=_changing("src/elsewhere.py"),
    )

    (named,) = coverage.named_commits
    assert named.verdict is NamedCommitVerdict.REJECTED
    assert _accounting_of(coverage, UBUNTU_A) is Accounting.MISSING
    assert (lane_key(TASKS, UBUNTU), "20/1", 2) in _lanes_fallen(coverage)
    assert not coverage.holds


def test_a_record_for_one_os_does_not_account_for_the_other():
    coverage = _coverage(
        *_runs_without_test_a(ubuntu_tests=[TEST_B], macos_tests=[TEST_B]),
        ledger=_ledger(_record(removed=[UBUNTU_A])),
        history=_changing("tests/test_a.py"),
    )

    assert (
        _accounting_of(coverage, UBUNTU_A) is Accounting.REMOVED_BY_NAMED_COMMIT
    )
    assert _accounting_of(coverage, MACOS_A) is Accounting.MISSING
    assert {lane for lane, _, _ in _lanes_fallen(coverage)} == {
        lane_key(TASKS, MACOS)
    }


def test_a_ci_change_with_no_gate_change_entry_leaves_it_missing_if_recorded():
    coverage = _coverage(
        *_runs_without_test_a(ubuntu_tests=[TEST_B]),
        ledger=_ledger(_record(removed=[UBUNTU_A])),
        history=_changing("tests/test_a.py", "tasks/a.py"),
    )

    (named,) = coverage.named_commits
    assert named.verdict is NamedCommitVerdict.REJECTED
    assert named.broken.rule is NamedCommitRule.NO_CI_CHANGE
    assert _accounting_of(coverage, UBUNTU_A) is Accounting.MISSING
    assert not coverage.holds


def test_a_malformed_record_loses_coverage():
    malformed = MalformedLedgerEntry(
        "Ordinary removals and renames", RECORD, "Commit", "field missing"
    )

    coverage = _coverage(ledger=_ledger(malformed=[malformed]))

    assert coverage.malformed == (malformed,)
    assert not coverage.holds


def test_an_argument_making_a_recorded_claim_is_judged_once_as_the_argument():
    argument = NamedCommit(OrdinaryChange.REMOVED, UBUNTU_A, NOT_HELD)

    coverage = _coverage(
        ledger=_ledger(_record(removed=[UBUNTU_A], commit=NOT_HELD)),
        named=[argument],
        history=_changing("tests/test_a.py"),
    )

    (named,) = coverage.named_commits
    assert named.named.origin == FromArgument()
    assert named.verdict is NamedCommitVerdict.REJECTED


def test_a_run_attempt_given_twice_is_refused_naming_it():
    pull_request, main = _passing_runs()

    with pytest.raises(RepeatedRunError) as refused:
        _coverage(pull_request, main, pull_request)

    assert str(refused.value) == (
        "run attempts given more than once: 20/1; name each run attempt "
        "once with --run"
    )
