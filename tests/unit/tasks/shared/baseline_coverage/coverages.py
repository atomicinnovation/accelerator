from pathlib import Path

from tasks.shared.baseline_coverage.coverage import (
    Coverage,
    CoverageSources,
    UnreadRun,
    judge_coverage,
)
from tasks.shared.baseline_coverage.experiment_ledger import ExperimentLedger
from tasks.shared.baseline_coverage.gate_changes import (
    CheckMove,
    CheckRemoval,
    GateChange,
    GateChangeLedger,
    ReferenceRemoval,
    ReferenceReplacement,
)
from tasks.shared.baseline_coverage.ledger_entries import MalformedLedgerEntry
from tasks.shared.baseline_coverage.named_commits import (
    NamedCommit,
    OrdinaryChange,
)
from tasks.shared.baseline_coverage.ordinary_change_records import (
    OrdinaryChangeRecord,
)
from tasks.shared.baseline_coverage.test_layouts import repository_test_layouts
from tasks.shared.ci_timing.baseline_inventory import Pipeline
from tasks.shared.ci_timing.record import (
    JobConclusion,
    NonQualifyingKind,
    NotReportedReason,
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
    RUNTIME_PIN_GUARD,
    TASKS,
    UBUNTU,
    VISUALISER,
    baseline_check,
    baseline_test,
    check_key,
    inventory,
    not_run_in,
    reference,
)
from tests.unit.tasks.shared.baseline_coverage.records import (
    job,
    lane,
    not_qualifying,
    pipeline_run,
    scheduled_run,
    step,
)

PR = Pipeline.PULL_REQUEST
MAIN = Pipeline.MAIN
POLICY_SCHEDULE = "policy-schedule.yml"

TEST_A = "tests/test_a.py::test_a"
TEST_A_FAST = "tests/test_a.py::test_a_fast"
TEST_B = "tests/test_a.py::test_b"
TEST_V = "tests/visualiser.rs::renders"
TEST_V_RENAMED = "tests/visualiser.rs::renders_a_page"
OTHER_V = "tests/visualiser.rs::serves"

UBUNTU_A = reference(f"{TASKS}|ubuntu|{TEST_A}")
MACOS_A = reference(f"{TASKS}|macos|{TEST_A}")
MACOS_A_FAST = reference(f"{TASKS}|macos|{TEST_A_FAST}")
UBUNTU_B = reference(f"{TASKS}|ubuntu|{TEST_B}")
MACOS_B = reference(f"{TASKS}|macos|{TEST_B}")
UBUNTU_V = reference(f"{VISUALISER}|ubuntu|{TEST_V}")

LINT = check_key("ubuntu|task|lint:check")
DEPLOY = check_key("ubuntu|task|deploy:check")
FORMAT = check_key("ubuntu|task|format:check")
AUDIT_ON_MACOS = check_key("macos|task|audit:check")
AUDIT = check_key("ubuntu|task|audit:check")
PACKAGE = check_key("ubuntu|task|package:check")

SOURCES = CoverageSources(
    inventory=Path("meta/measurements/PP-1014-baseline-inventory.json"),
    ledger=Path("meta/measurements/PP-1014-experiment-ledger.md"),
)

LINT_ON_MAIN_ONLY = "Gate change: lint on main only"
AUDITS_ON_A_SCHEDULE = "Gate change: audit and package on a schedule"
DOCS_LANE_DROPPED = "Gate change: drop the docs lane"
MACOS_A_DROPPED = f"{NOT_HELD[:12]}: drop test_a on macos"
MACOS_B_DROPPED = f"{LATER[:12]}: drop test_b on macos"

_TESTS = (
    baseline_test(TASKS, TEST_A, UBUNTU, MACOS),
    baseline_test(TASKS, TEST_B, UBUNTU, MACOS),
    baseline_test(VISUALISER, TEST_V, UBUNTU, MACOS),
)


def _gate_change(entry, **items):
    return GateChange(
        entry=entry,
        reference_removals=items.get("reference_removals", ()),
        reference_replacements=items.get("reference_replacements", ()),
        lane_removals=(),
        check_removals=items.get("check_removals", ()),
        check_moves=items.get("check_moves", ()),
    )


def _every_finding_inventory():
    return inventory(
        tests=_TESTS,
        checks=[
            baseline_check(LINT.text, PR, MAIN),
            baseline_check(
                DEPLOY.text,
                PR,
                MAIN,
                not_run=[not_run_in(MAIN), not_run_in(PR)],
            ),
            baseline_check(FORMAT.text, PR, MAIN),
            baseline_check(AUDIT_ON_MACOS.text, PR, MAIN),
            baseline_check(PACKAGE.text, PR, MAIN),
        ],
    )


def _every_finding_ledger():
    return ExperimentLedger(
        GateChangeLedger(
            gate_changes=(
                _gate_change(
                    LINT_ON_MAIN_ONLY,
                    check_removals=(
                        CheckRemoval(LINT, frozenset({PR}), LINT_ON_MAIN_ONLY),
                    ),
                ),
                _gate_change(
                    AUDITS_ON_A_SCHEDULE,
                    check_moves=(
                        CheckMove(
                            AUDIT_ON_MACOS,
                            POLICY_SCHEDULE,
                            MACOS,
                            AUDITS_ON_A_SCHEDULE,
                        ),
                        CheckMove(
                            PACKAGE,
                            POLICY_SCHEDULE,
                            UBUNTU,
                            AUDITS_ON_A_SCHEDULE,
                        ),
                    ),
                ),
            ),
        ),
        ordinary_changes=(
            OrdinaryChangeRecord(
                entry=MACOS_A_DROPPED,
                commit=NOT_HELD,
                removed=(MACOS_A,),
                renamed=(),
            ),
        ),
        malformed=(
            MalformedLedgerEntry(
                "Gate changes",
                DOCS_LANE_DROPPED,
                "Lanes removed from a pipeline",
                "'test:unit:docs|windows on every run everywhere': 'windows' "
                "is no operating system",
            ),
            MalformedLedgerEntry(
                "Ordinary removals and renames",
                "eeeeeeeeeeee: a record with no commit",
                "Commit",
                "field missing",
            ),
        ),
    )


def _partly_reported_pipeline_jobs(visualiser_not_reported):
    return [
        job(
            "Tests ubuntu",
            UBUNTU,
            lanes=[lane(TASKS, TEST_A), lane(VISUALISER, TEST_V)],
            tasks=["lint:check"],
        ),
        job(
            "Tests macos",
            MACOS,
            lanes=[
                lane(TASKS, TEST_A, TEST_B),
                lane(
                    VISUALISER,
                    count=visualiser_not_reported,
                    identities_not_reported=visualiser_not_reported,
                ),
            ],
        ),
    ]


def coverage_with_every_finding() -> Coverage:
    records = [
        pipeline_run(
            20,
            PR,
            LATER,
            jobs=_partly_reported_pipeline_jobs(NotReportedReason.NO_JOB_LOG),
        ),
        pipeline_run(
            21,
            MAIN,
            LATER,
            jobs=_partly_reported_pipeline_jobs(
                NotReportedReason.JOB_DID_NOT_RUN
            ),
        ),
        pipeline_run(
            22,
            PR,
            BEFORE_BASELINE,
            qualifying=False,
            reasons=[
                not_qualifying(NonQualifyingKind.RED_RESULT),
                not_qualifying(
                    NonQualifyingKind.REQUIRED_JOB_DID_NOT_COMPLETE,
                    "Tests macos",
                ),
            ],
        ),
        pipeline_run(
            2000,
            PR,
            BEFORE_BASELINE,
            jobs=[
                job(
                    "Check",
                    UBUNTU,
                    tasks=["lint:check"],
                    steps=[
                        step("Audit", NotReportedReason.NO_WORKFLOW_STEP),
                    ],
                )
            ],
        ),
        scheduled_run(
            31,
            POLICY_SCHEDULE,
            LATER,
            jobs=[
                job(
                    "Audit",
                    MACOS,
                    tasks=["audit:check"],
                    conclusion=JobConclusion.CANCELLED,
                ),
                job(
                    "Package",
                    UBUNTU,
                    tasks=["package:check"],
                    conclusion=NotReportedReason.NO_JOB_LOG,
                ),
            ],
        ),
    ]
    named = [
        NamedCommit(OrdinaryChange.REMOVED, UBUNTU_B, NOT_HELD),
        NamedCommit(OrdinaryChange.RENAMED, MACOS_B, LATER),
    ]
    unread = [
        UnreadRun(f"4{n}/1", f"the run's copy is missing (offline) {n}")
        for n in range(5)
    ]
    history = baseline_history()
    return judge_coverage(
        _every_finding_inventory(),
        _every_finding_ledger(),
        named,
        records,
        unread,
        history,
        repository_test_layouts(history),
    )


def _every_accounting_inventory():
    return inventory(
        tests=_TESTS,
        checks=[
            baseline_check(LINT.text, PR, MAIN),
            baseline_check(DEPLOY.text, MAIN, not_run=[not_run_in(MAIN)]),
            baseline_check(FORMAT.text, PR, MAIN),
            baseline_check(AUDIT.text, PR, MAIN),
            baseline_check(PACKAGE.text, PR, MAIN),
        ],
    )


TEST_A_ON_MAIN_ONLY = "Gate change: run test_a on main only"
TEST_A_SPLIT = "Gate change: split test_a on macos"
TEST_B_DROPPED = "Gate change: drop test_b, format and the audit's job"


def _every_accounting_ledger():
    return ExperimentLedger(
        GateChangeLedger(
            gate_changes=(
                _gate_change(
                    TEST_A_ON_MAIN_ONLY,
                    reference_removals=(
                        ReferenceRemoval(
                            UBUNTU_A, frozenset({PR}), TEST_A_ON_MAIN_ONLY
                        ),
                    ),
                ),
                _gate_change(
                    TEST_A_SPLIT,
                    reference_replacements=(
                        ReferenceReplacement(
                            MACOS_A,
                            MACOS_A_FAST,
                            frozenset({PR, MAIN}),
                            TEST_A_SPLIT,
                        ),
                    ),
                ),
                _gate_change(
                    TEST_B_DROPPED,
                    reference_removals=(
                        ReferenceRemoval(
                            UBUNTU_B, frozenset({PR, MAIN}), TEST_B_DROPPED
                        ),
                    ),
                    check_removals=(
                        CheckRemoval(
                            FORMAT, frozenset({PR, MAIN}), TEST_B_DROPPED
                        ),
                    ),
                    check_moves=(
                        CheckMove(
                            AUDIT, RUNTIME_PIN_GUARD, UBUNTU, TEST_B_DROPPED
                        ),
                    ),
                ),
            ),
        ),
        ordinary_changes=(
            OrdinaryChangeRecord(
                entry=MACOS_B_DROPPED,
                commit=LATER,
                removed=(MACOS_B,),
                renamed=(),
            ),
        ),
        malformed=(),
    )


def _accounted_pipeline_jobs(*ubuntu_tests):
    tasks_lanes = [lane(TASKS, *ubuntu_tests)] if ubuntu_tests else []
    return [
        job(
            "Tests ubuntu",
            UBUNTU,
            lanes=[*tasks_lanes, lane(VISUALISER, TEST_V_RENAMED)],
            tasks=["lint:check"],
        ),
        job(
            "Tests macos",
            MACOS,
            lanes=[lane(TASKS, TEST_A_FAST), lane(VISUALISER, OTHER_V)],
        ),
    ]


def coverage_with_every_accounting() -> Coverage:
    records = [
        pipeline_run(20, PR, LATER, jobs=_accounted_pipeline_jobs()),
        pipeline_run(21, MAIN, LATER, jobs=_accounted_pipeline_jobs(TEST_A)),
        scheduled_run(
            30,
            RUNTIME_PIN_GUARD,
            LATER,
            jobs=[job("Audit", UBUNTU, tasks=["audit:check"])],
        ),
    ]
    named = [NamedCommit(OrdinaryChange.RENAMED, UBUNTU_V, LATER)]
    history = FakeHistory(
        parents=baseline_history().parents,
        changed={LATER: ("tests/test_a.py",)},
    )
    return judge_coverage(
        _every_accounting_inventory(),
        _every_accounting_ledger(),
        named,
        records,
        (),
        history,
        repository_test_layouts(history),
    )
