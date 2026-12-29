from dataclasses import replace

import pytest

from tasks.shared.baseline_coverage.accounting import Accounting
from tasks.shared.baseline_coverage.coverage import UnreadRun, judge_coverage
from tasks.shared.baseline_coverage.gate_changes import (
    CheckMove,
    GateChange,
    GateChangeLedger,
)
from tasks.shared.baseline_coverage.lane_counts import FallenLane
from tasks.shared.baseline_coverage.ledger_entries import MalformedLedgerEntry
from tasks.shared.baseline_coverage.named_commits import (
    NamedCommit,
    NamedCommitVerdict,
    OrdinaryChange,
)
from tasks.shared.baseline_coverage.observations import (
    JobTasks,
    ReadingNotReported,
)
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
NO_GATE_CHANGES = GateChangeLedger(gate_changes=(), malformed=())


def _pipeline_jobs(*, ubuntu_tests=(TEST_A, TEST_B), tasks=("lint:check",)):
    return [
        job(
            "Tests ubuntu",
            UBUNTU,
            lanes=[lane(TASKS, *ubuntu_tests)],
            tasks=list(tasks),
        ),
        job("Tests macos", MACOS, lanes=[lane(TASKS, TEST_A, TEST_B)]),
    ]


def _passing_runs():
    return [
        pipeline_run(20, PR, LATER, jobs=_pipeline_jobs()),
        pipeline_run(21, MAIN, LATER, jobs=_pipeline_jobs()),
    ]


def _coverage(
    *records,
    ledger=NO_GATE_CHANGES,
    named=(),
    unread=(),
):
    return judge_coverage(
        INVENTORY,
        ledger,
        named,
        records or _passing_runs(),
        unread,
        baseline_history(),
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
    ledger = GateChangeLedger(
        gate_changes=(
            GateChange(
                entry=ENTRY,
                reference_removals=(),
                reference_replacements=(),
                lane_removals=(),
                check_removals=(),
                check_moves=(CheckMove(LINT, POLICY_SCHEDULE, UBUNTU, ENTRY),),
            ),
        ),
        malformed=(),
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
        ledger=GateChangeLedger(gate_changes=(), malformed=(malformed,)),
        unread=[unread],
    )

    assert coverage.malformed == (malformed,)
    assert coverage.unread == (unread,)
    assert not coverage.holds


def test_a_run_attempt_given_twice_is_refused_naming_it():
    pull_request, main = _passing_runs()

    with pytest.raises(RepeatedRunError) as refused:
        _coverage(pull_request, main, pull_request)

    assert str(refused.value) == (
        "run attempts given more than once: 20/1; name each run attempt "
        "once with --run"
    )
