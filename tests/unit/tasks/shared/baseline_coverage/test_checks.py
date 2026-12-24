from tasks.shared.baseline_coverage.accounting import Accounting
from tasks.shared.baseline_coverage.checks import (
    expected_scheduled_checks,
    judge_checks,
)
from tasks.shared.baseline_coverage.gate_changes import (
    CheckMove,
    CheckRemoval,
    GateChange,
    GateChangeLedger,
)
from tasks.shared.baseline_coverage.observations import runs_shown
from tasks.shared.baseline_coverage.runs import run_standings
from tasks.shared.ci_timing.baseline_inventory import (
    CheckKey,
    InventoryRun,
    NotRunReason,
    Pipeline,
    PipelineVenue,
    StepCommandCheck,
)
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
    MACOS,
    PULL_REQUEST_RUN,
    RUNTIME_PIN_GUARD,
    TASKS,
    UBUNTU,
    baseline_check,
    check_key,
    inventory,
    not_run_in,
)
from tests.unit.tasks.shared.baseline_coverage.records import (
    job,
    lane,
    pipeline_run,
    scheduled_run,
    step,
)

PR = Pipeline.PULL_REQUEST
MAIN = Pipeline.MAIN
POLICY_SCHEDULE = "policy-schedule.yml"
ENTRY = "gate: rearrange the checks"
OTHER_MAIN_RUN = "5000/1"
SHELLCHECK = "shellcheck bin/accelerator"

LINT = check_key("ubuntu|task|lint:check")
TYPES = check_key("ubuntu|task|types:check")
PINS = check_key("ubuntu|task|pins:check")
RUNTIME = check_key("ubuntu|task|runtime:check")
DEPLOY = check_key("ubuntu|task|deploy:check")
AUDIT = check_key("ubuntu|task|audit:check")
SHELL = CheckKey(os=UBUNTU, subject=StepCommandCheck(command=SHELLCHECK))

INVENTORY = inventory(
    checks=[
        baseline_check(LINT.text, PR, MAIN),
        baseline_check(TYPES.text, MAIN),
        baseline_check(SHELL.text, PR),
        baseline_check(PINS.text, scheduled_workflows=[RUNTIME_PIN_GUARD]),
        baseline_check(RUNTIME.text, scheduled_workflows=[RUNTIME_PIN_GUARD]),
        baseline_check(DEPLOY.text, MAIN, not_run=[not_run_in(MAIN)]),
        baseline_check(AUDIT.text, PR, MAIN, not_run=[not_run_in(MAIN)]),
    ],
    runs=[
        InventoryRun(
            run=OTHER_MAIN_RUN, event=RunEvent.PUSH, commit=BEFORE_BASELINE
        )
    ],
)
NO_GATE_CHANGES = GateChangeLedger(gate_changes=(), malformed=())


def _checking(*tasks, name="Check", os=UBUNTU, **options):
    return job(name, os, tasks=list(tasks), **options)


def _run(run_id, pipeline, *jobs, commit=LATER):
    return pipeline_run(run_id, pipeline, commit, jobs=jobs)


def _scheduled(run_id, *jobs, workflow=RUNTIME_PIN_GUARD, commit=LATER):
    return scheduled_run(run_id, workflow, commit, jobs=jobs)


def _ledger(*, removals=(), moves=()):
    return GateChangeLedger(
        gate_changes=(
            GateChange(
                entry=ENTRY,
                reference_removals=(),
                reference_replacements=(),
                lane_removals=(),
                check_removals=tuple(removals),
                check_moves=tuple(moves),
            ),
        ),
        malformed=(),
    )


def _removal(check, *places):
    return CheckRemoval(check, frozenset(places), ENTRY)


def _move(check, destination, os=UBUNTU):
    return CheckMove(check, destination, os, ENTRY)


def _shown(records, ledger):
    standings = run_standings(records, INVENTORY, baseline_history())
    return runs_shown(standings, expected_scheduled_checks(INVENTORY, ledger))


def _judge(*records, ledger=NO_GATE_CHANGES):
    judgements = judge_checks(INVENTORY, ledger, _shown(records, ledger))
    return {judgement.check: judgement for judgement in judgements}


def _runs(judgement):
    return [sighting.run for sighting in judgement.sightings]


def test_a_check_a_counted_run_of_its_places_ran_still_runs_naming_it():
    judgement = _judge(_run(20, PR, _checking("lint:check")))[LINT]

    assert judgement.accounting is Accounting.STILL_RUNS
    assert _runs(judgement) == ["20/1"]
    assert judgement.reasons == ()


def test_a_check_no_counted_run_of_its_places_ran_is_missing():
    judgement = _judge(
        _run(20, PR, _checking("types:check")),
        _run(21, MAIN, _checking("types:check")),
    )[LINT]

    assert judgement.accounting is Accounting.MISSING
    assert judgement.reasons == (
        "not found on ubuntu in a counted run of pull request",
        "not found on ubuntu in a counted run of push to main",
    )


def test_a_check_removed_from_everywhere_it_ran_is_removed_by_the_entry():
    ledger = _ledger(removals=[_removal(LINT, PR, MAIN)])

    judgement = _judge(ledger=ledger)[LINT]

    assert judgement.accounting is Accounting.REMOVED_BY_GATE_CHANGE
    assert judgement.entries == (ENTRY,)


def test_a_check_removed_from_pull_requests_still_runs_in_a_main_run():
    ledger = _ledger(removals=[_removal(LINT, PR)])

    judgement = _judge(_run(21, MAIN, _checking("lint:check")), ledger=ledger)[
        LINT
    ]

    assert judgement.accounting is Accounting.STILL_RUNS
    assert judgement.entries == (ENTRY,)
    assert _runs(judgement) == ["21/1"]


def test_a_check_removed_from_pull_requests_and_not_run_on_main_is_missing():
    ledger = _ledger(removals=[_removal(LINT, PR)])

    judgement = _judge(
        _run(20, PR, _checking("lint:check")),
        _run(21, MAIN, _checking("types:check")),
        ledger=ledger,
    )[LINT]

    assert judgement.accounting is Accounting.MISSING
    assert judgement.reasons == (
        "not found on ubuntu in a counted run of push to main",
    )


def test_a_check_moved_to_a_scheduled_workflow_that_ran_it_is_moved():
    ledger = _ledger(moves=[_move(LINT, RUNTIME_PIN_GUARD)])

    judgement = _judge(_scheduled(30, _checking("lint:check")), ledger=ledger)[
        LINT
    ]

    assert judgement.accounting is Accounting.MOVED_BY_GATE_CHANGE
    assert judgement.entries == (ENTRY,)
    assert _runs(judgement) == ["30/1"]
    assert judgement.destinations_not_found == ()


def test_a_check_moved_to_a_scheduled_workflow_that_did_not_run_it_is_missing():
    move = _move(LINT, RUNTIME_PIN_GUARD)

    judgement = _judge(
        _run(20, PR, _checking("lint:check")),
        _scheduled(30, _checking("pins:check")),
        ledger=_ledger(moves=[move]),
    )[LINT]

    assert judgement.accounting is Accounting.MISSING
    assert judgement.destinations_not_found == (move,)
    assert judgement.reasons == (
        "moved, but not found on ubuntu in a counted run of "
        "runtime-pin-guard.yml",
    )


def test_a_check_moved_to_another_os_is_found_only_on_that_os():
    ledger = _ledger(moves=[_move(LINT, PR, MACOS)])

    moved = _judge(
        _run(20, PR, _checking("lint:check", os=MACOS)), ledger=ledger
    )[LINT]
    not_moved = _judge(_run(20, PR, _checking("lint:check")), ledger=ledger)[
        LINT
    ]

    assert moved.accounting is Accounting.MOVED_BY_GATE_CHANGE
    assert [sighting.os for sighting in moved.sightings] == [MACOS]
    assert not_moved.accounting is Accounting.MISSING
    assert not_moved.reasons == (
        "moved, but not found on macos in a counted run of pull request",
    )


def test_a_check_moved_to_a_schedule_plus_main_needs_both():
    to_schedule = _move(LINT, RUNTIME_PIN_GUARD)
    to_main = _move(LINT, MAIN)
    ledger = _ledger(moves=[to_schedule, to_main])
    scheduled = _scheduled(30, _checking("lint:check"))

    half = _judge(scheduled, ledger=ledger)[LINT]
    both = _judge(
        scheduled, _run(21, MAIN, _checking("lint:check")), ledger=ledger
    )[LINT]

    assert half.accounting is Accounting.MISSING
    assert half.destinations_not_found == (to_main,)
    assert both.accounting is Accounting.MOVED_BY_GATE_CHANGE
    assert _runs(both) == ["30/1", "21/1"]


def test_a_check_moved_to_a_new_scheduled_workflow_is_found_in_its_runs():
    ledger = _ledger(moves=[_move(LINT, POLICY_SCHEDULE)])

    judgement = _judge(
        _scheduled(30, _checking("lint:check"), workflow=POLICY_SCHEDULE),
        ledger=ledger,
    )[LINT]

    assert judgement.accounting is Accounting.MOVED_BY_GATE_CHANGE


def test_a_new_scheduled_run_whose_job_did_not_complete_names_the_moved_check():
    ledger = _ledger(moves=[_move(LINT, POLICY_SCHEDULE)])
    records = [
        _scheduled(
            30,
            _checking("lint:check", conclusion=JobConclusion.CANCELLED),
            workflow=POLICY_SCHEDULE,
        )
    ]

    judgement = _judge(*records, ledger=ledger)[LINT]

    assert judgement.accounting is Accounting.MISSING
    assert _shown(records, ledger).checks_not_counted == {"30/1": (LINT,)}


def test_a_check_not_run_at_the_baseline_is_never_missing():
    judgement = _judge(_run(21, MAIN, _checking("lint:check")))[DEPLOY]

    assert judgement.accounting is Accounting.NOT_RUN_AT_BASELINE
    assert [(marker.venue, marker.reason) for marker in judgement.not_run] == [
        (PipelineVenue(pipeline=MAIN), NotRunReason.CONDITION_NOT_MET)
    ]
    assert judgement.reasons == ()


def test_a_check_not_run_on_main_and_removed_from_pull_requests_is_removed():
    ledger = _ledger(removals=[_removal(AUDIT, PR)])

    judgement = _judge(ledger=ledger)[AUDIT]

    assert judgement.accounting is Accounting.REMOVED_BY_GATE_CHANGE


def test_a_check_run_by_a_differently_named_job_still_runs_naming_it():
    judgement = _judge(
        _run(20, PR, _checking("lint:check", name="Lint and format"))
    )[LINT]

    assert judgement.accounting is Accounting.STILL_RUNS
    assert [sighting.jobs for sighting in judgement.sightings] == [
        ("Lint and format",)
    ]


def test_a_step_command_check_is_matched_by_its_command():
    def run_of(command):
        return _run(20, PR, _checking(steps=[step("Shellcheck", command)]))

    same = _judge(run_of(SHELLCHECK))[SHELL]
    changed = _judge(run_of("shellcheck bin/accelerator hooks/x.sh"))[SHELL]

    assert same.accounting is Accounting.STILL_RUNS
    assert changed.accounting is Accounting.MISSING


def test_a_check_found_only_on_another_os_is_missing():
    judgement = _judge(_run(20, PR, _checking("lint:check", os=MACOS)))[LINT]

    assert judgement.accounting is Accounting.MISSING


def test_a_scheduled_job_that_failed_still_ran_its_check():
    judgement = _judge(
        _scheduled(
            30, _checking("pins:check", conclusion=JobConclusion.FAILURE)
        )
    )[PINS]

    assert judgement.accounting is Accounting.STILL_RUNS


def test_a_scheduled_job_that_did_not_complete_does_not_count_for_its_check():
    records = [
        _scheduled(
            30,
            _checking("pins:check", conclusion=JobConclusion.CANCELLED),
        )
    ]

    judgement = _judge(*records)[PINS]

    assert judgement.accounting is Accounting.MISSING
    assert _shown(records, NO_GATE_CHANGES).checks_not_counted == {
        "30/1": (PINS, RUNTIME)
    }
    (apart,) = run_standings(records, INVENTORY, baseline_history()).apart
    assert apart.jobs_not_completed == ("Check (cancelled)",)


def test_with_no_counted_scheduled_run_each_scheduled_check_is_missing():
    judgements = _judge(_run(20, PR, _checking("lint:check")))

    for check in (PINS, RUNTIME):
        assert judgements[check].accounting is Accounting.MISSING
        assert judgements[check].reasons == (
            "no counted run of runtime-pin-guard.yml in the set",
        )


def test_a_scheduled_run_counts_for_the_checks_its_completed_jobs_ran():
    records = [
        _scheduled(
            30,
            _checking("pins:check", name="Pins"),
            _checking(
                "runtime:check",
                name="Runtime",
                conclusion=JobConclusion.CANCELLED,
            ),
        )
    ]

    judgements = _judge(*records)

    assert judgements[PINS].accounting is Accounting.STILL_RUNS
    assert judgements[RUNTIME].accounting is Accounting.MISSING
    assert _shown(records, NO_GATE_CHANGES).checks_not_counted == {
        "30/1": (RUNTIME,)
    }
    (apart,) = run_standings(records, INVENTORY, baseline_history()).apart
    assert apart.jobs_not_completed == ("Runtime (cancelled)",)


def test_a_check_source_run_before_the_baseline_answers_for_its_checks():
    check_source = _run(
        2000,
        PR,
        _checking("lint:check", lanes=[lane(TASKS, "tests/test_a.py::test_a")]),
        commit=BEFORE_BASELINE,
    )

    judgement = _judge(check_source)[LINT]

    assert judgement.accounting is Accounting.STILL_RUNS
    assert _runs(judgement) == [PULL_REQUEST_RUN]
    (shows,) = _shown([check_source], NO_GATE_CHANGES).sources[PR]
    assert shows.lanes == {}


def test_another_inventory_run_before_the_baseline_answers_for_its_checks():
    judgement = _judge(
        _run(5000, MAIN, _checking("types:check"), commit=BEFORE_BASELINE)
    )[TYPES]

    assert judgement.accounting is Accounting.STILL_RUNS
    assert _runs(judgement) == [OTHER_MAIN_RUN]


def test_a_missing_check_names_each_reading_that_could_hide_it():
    no_log = NotReportedReason.NO_JOB_LOG
    no_step = NotReportedReason.NO_WORKFLOW_STEP
    judgements = _judge(
        _run(
            20,
            PR,
            _checking(name="Tasks unread", tasks_not_reported=no_log),
            _checking(name="OS unread", os_not_reported=no_log),
            _checking(
                name="Tasks unread on macOS",
                os=MACOS,
                tasks_not_reported=no_log,
            ),
            _checking(name="Step unread", steps=[step("Mystery", no_step)]),
        )
    )

    assert judgements[LINT].reasons == (
        "not found on ubuntu in a counted run of pull request",
        f"in 20/1, job OS unread, os not reported: {no_log}",
        f"in 20/1, job Tasks unread, tasks not reported: {no_log}",
        "no counted run of push to main in the set",
    )
    assert judgements[SHELL].reasons == (
        "not found on ubuntu in a counted run of pull request",
        f"in 20/1, job OS unread, os not reported: {no_log}",
        f"in 20/1, job Tasks unread, tasks not reported: {no_log}",
        f"in 20/1, job Step unread, step Mystery command not reported: "
        f"{no_step}",
    )


def test_a_missing_check_names_no_reading_of_lanes():
    no_log = NotReportedReason.NO_JOB_LOG
    not_finished = NotReportedReason.LANE_DID_NOT_FINISH
    judgements = _judge(
        _run(
            20,
            PR,
            _checking(name="Lanes unread", lanes_not_reported=no_log),
            _checking(
                name="Lane unread",
                lanes=[
                    lane(
                        TASKS,
                        count=not_finished,
                        identities_not_reported=no_log,
                    )
                ],
            ),
        )
    )

    for check in (LINT, SHELL):
        assert judgements[check].reasons[0] == (
            "not found on ubuntu in a counted run of pull request"
        )
        assert not any(
            "not reported" in reason for reason in judgements[check].reasons
        )


def test_a_step_command_not_reported_hides_no_task_check():
    no_step = NotReportedReason.NO_WORKFLOW_STEP
    judgement = _judge(
        _run(
            20,
            PR,
            _checking(name="Step unread", steps=[step("Mystery", no_step)]),
        )
    )[LINT]

    assert not any("not reported" in reason for reason in judgement.reasons)


def test_every_inventory_check_is_judged_exactly_once():
    judgements = judge_checks(
        INVENTORY,
        NO_GATE_CHANGES,
        _shown([_run(20, PR, _checking("lint:check"))], NO_GATE_CHANGES),
    )

    assert [judgement.check for judgement in judgements] == [
        check.key for check in INVENTORY.checks
    ]


def test_the_expected_scheduled_checks_follow_the_moves_and_removals():
    ledger = _ledger(
        removals=[_removal(RUNTIME, RUNTIME_PIN_GUARD)],
        moves=[_move(LINT, POLICY_SCHEDULE), _move(TYPES, POLICY_SCHEDULE)],
    )

    assert expected_scheduled_checks(INVENTORY, ledger) == {
        RUNTIME_PIN_GUARD: frozenset({PINS}),
        POLICY_SCHEDULE: frozenset({LINT, TYPES}),
    }


def test_a_check_moved_out_of_a_scheduled_workflow_is_expected_where_it_went():
    ledger = _ledger(moves=[_move(PINS, POLICY_SCHEDULE, MACOS)])

    assert expected_scheduled_checks(INVENTORY, ledger) == {
        RUNTIME_PIN_GUARD: frozenset({RUNTIME}),
        POLICY_SCHEDULE: frozenset({check_key("macos|task|pins:check")}),
    }


def test_a_removal_from_a_place_the_check_never_ran_in_is_not_named():
    ledger = _ledger(removals=[_removal(TYPES, PR)])

    judgement = _judge(_run(21, MAIN, _checking("types:check")), ledger=ledger)[
        TYPES
    ]

    assert judgement.accounting is Accounting.STILL_RUNS
    assert judgement.entries == ()


def test_a_moved_check_seen_only_in_a_source_run_is_not_moved():
    ledger = _ledger(moves=[_move(LINT, MAIN, MACOS)])

    judgement = _judge(
        _run(
            5000,
            MAIN,
            _checking("lint:check", os=MACOS),
            commit=BEFORE_BASELINE,
        ),
        ledger=ledger,
    )[LINT]

    assert judgement.accounting is Accounting.MISSING
    assert judgement.reasons == (
        "moved, but no counted run of push to main in the set",
    )
