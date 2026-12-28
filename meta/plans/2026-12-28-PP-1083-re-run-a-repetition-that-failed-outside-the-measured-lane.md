---
type: "plan"
id: "2026-12-28-PP-1083-re-run-a-repetition-that-failed-outside-the-measured-lane"
title: "Re-run Once a Repetition That Failed Only Outside the Measured Lane Implementation Plan"
date: "2026-12-28T00:13:52+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:PP-1083"
parent: "work-item:PP-1083"
derived_from: ["codebase-research:2026-12-28-draft-scdk7m-re-run-a-repetition-that-failed-outside-the-measured-lane"]
relates_to: ["plan:2026-12-23-count-a-repetition-as-landed-only-when-its-job-ran"]
tags: ["build-system", "ci", "ci-experiment", "measurement", "experiments", "flakes"]
revision: "f5bf76c5984e26bb07fe1e36c7b236f83781748d"
repository: "accelerator"
last_updated: "2026-12-28T00:13:52+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Re-run Once a Repetition That Failed Only Outside the Measured Lane Implementation Plan

## Overview

Today one failed repetition job, in either arm, rules a ci-experiment slug
out for good. PP-1022's macOS slugs keep being ruled out by flakes in tests
outside the lane they measure (about 8% of macOS repetitions), so a slug is
more likely than not to die before it reaches its target. This plan lets
`ci-experiment:push` set aside, and re-run once, a repetition whose job
failed only on tests outside the lanes the slug names as measured. Every
other failure still rules the slug out, and every set-aside is recorded with
its run, job, failing tasks and failing tests.

The change is opt-in per slug: a slug names its measured lanes at its first
push (`--measured-lane`). A slug that names none, including the existing
PP-1022 canary slugs, keeps today's rule exactly.

## Current State Analysis

- **Ruling out is one check on job conclusions.** `FAILED_CONCLUSIONS`
  (`tasks/ci_experiment/history.py:29`) makes a repetition FAILED when any
  of its OS jobs concluded `failure` or `timed_out`.
  `require_no_failed_repetition` (`history.py:480-485`) raises
  `FailedRepetitionError` (exit 1) from two call sites: `_push_step`
  (`push.py:367-375`, before any wait or dry-run branch) and
  `_await_and_judge` (`push.py:681`, once a waited-on run completes). The
  harness never reads which task failed.
- **Owed repetitions are recomputed, never stored.** A repetition that did
  not land counts toward nothing (`RepetitionTally`, `history.py:143-165`),
  so the top-up pushes it again under the next, never-reused number
  (`ArmHistory.next_first_repetition`, `history.py:548-553`). A FAILED
  repetition already counts toward nothing: the only thing that stops it
  being owed again today is the refusal. The speed-class cap counts landed
  repetitions only (`speed_class_counts.py:337-351`).
- **Task-level results exist one layer over.** `record_for`
  (`tasks/shared/ci_timing/read_path.py:32`) builds a `CiRunRecord` from a
  saved run copy. A failed job's `JobRecord.failure` is a
  `FailureAttribution` naming the failing API step, the *first* failing
  task and that task's first failing test (`failures.py:197-225`,
  `record.py:226-230`). `tasks_mise_reported_failing` yields every failing
  task, and `failing_test(task, prefixed)` (`lanes.py:227`) names the first
  failing test of any one task, but only while the log lines are at hand
  inside `attribute_failure`. The harness already reads records for
  completed runs through `SpeedRecords.repetition_jobs`
  (`speed_records.py:90-111`), which returns each repetition job's
  `JobRecord` keyed by `RepetitionOnOs`.
- **A slug records only base, baseline and candidate as trailers.**
  `ExperimentRecord.from_description` (`history.py:57-79`) returns `None`
  unless all three are present, which makes the attempt unreadable
  (`vcs.py:337-338`). Job, OSes, timeout and cache policy come from the
  pushed workflow; `_settings` (`push.py:773-811`) compares given against
  recorded values and raises `ConflictingSettingError`.
- **The gate closure.** `gate_closure` (`harness.py:13-33`, pinned by
  `tests/unit/tasks/ci_experiment/test_gate_closure.py:22-39`) holds
  `actions_state, annotations, branches, budget, cache_actions, gate,
  gate_job, gate_reasons, gh, guard, job_token, publishing, refusals,
  run_plan, wall_clock, workflow`. None of these needs to change. `history`,
  `push`, `commands`, `design`, `vcs`, `speed_records` and
  `speed_class_counts` sit outside it and may import `tasks.shared`.
- **No record of task sources exists.** `mise.toml` declares `sources` on a
  few build and docs tasks only; the integration lanes declare `depends`.
  Under the item's fallback, every candidate-arm failure stays fatal.
- **The task step is not marked.** In `main.yml` each job runs its tasks in
  a `run: mise run <task>` step that follows the set-up steps, the CPU
  count report (`mise run host:cpu-counts`) and the speed probe
  (`mise run host:runner-speed`); some jobs also run a set-up task such as
  `mise run deps:install:nightly`. `StepRecord` (`record.py:160-163`)
  carries each API step's name and its mapped workflow command.
- **`ci-experiment:runs`** (`commands.py:447-517`) reads histories through
  `attempt_branches` and `run_tracker` only, and ends with
  `PUSH_REFUSES_A_FAILED_SLUG` whenever any attempt failed.
- **Ledger.** The Iteration template
  (`meta/measurements/PP-1014-experiment-ledger.md:27-53`) has no field for
  failed repetitions; `tests/unit/tasks/test_experiment_ledger.py` pins
  each template's fields (`FIELDS_BY_KIND`) but not the entries'.

## Desired End State

- `ci-experiment:push --measured-lane <task>` (repeatable, first push only)
  records each measured lane as an `Experiment-Measured-Lane` trailer on
  every attempt of the slug. A later push naming other lanes refuses with
  exit 1 as a conflicting setting does; a lane the CI timing tool does not
  know as a lane refuses with exit 1.
- For a slug with measured lanes, each failed repetition is judged from its
  completed run's record. It is **set aside** when every failed job of it
  concluded `failure`, failed in the job's task step, names at least one
  failing task, a failing test for each, and no measured lane; it is in the
  baseline arm; it is not itself a re-run; and the slug has set aside
  fewer than 3 repetitions before it. Anything else rules the slug out with
  exit 1, naming every rule the failure met.
- A set-aside repetition is owed again like a cancelled one. The attempt
  that pushes it carries an `Experiment-Re-run` trailer naming the new
  repetition, the failed repetition and the failed run. A failure of that
  repetition rules the slug out, naming both runs; a re-run that does not
  land is owed again and keeps its marking.
- Push progress, the dry run's report and `ci-experiment:runs` show every
  set-aside with arm, failed repetition, failed run and job, every failing
  task with its failing test, and its re-run (owed, pending, or its
  repetition number and run). `ci-experiment:runs` lists per arm the run
  IDs that count and the set-aside job IDs.
- The ledger's Iteration template has a **Re-runs** field; the ledger's
  introduction, the README's **Failed repetitions** and **Exit codes**, and
  PP-1014's decision rule state the rule.
- Bare `mise run` exits 0.

Verify with `mise run test:unit:tasks --filter "ci_experiment or ci_timing
or experiment_ledger"` during the work and bare `mise run` at the end.

### Key Discoveries:

- A FAILED repetition already counts toward nothing, so removing the
  refusal for a set-aside repetition is all the top-up needs to owe it
  again (`history.py:143-165`, `top_up.py:95-96`,
  `speed_class_counts.py:337-351`).
- The waiting path can defer judgement to the loop's next step:
  `push_experiment` (`push.py:322-339`) calls `_locked_push_step` again
  after every `_await_and_judge`, and that step rebuilds every history.
- `FailureAttribution` is serialised into saved CI run records that
  `measure:ci-diff` reads back (`record.py:374-383`), so a new field needs
  a default to keep older records readable at `CI_RUN_RECORD_VERSION` 2.
- Each runner reader in `runner_reports.py:419-474` is built to name the
  first failing test; naming every failing test would rework six readers.
  `failing_test` per failing task is already cheap.
- `ExperimentSettings` (`design.py:39-81`) is outside the gate closure and
  feeds `new_slug_command`, so the start-again command can carry the
  measured lanes.

## What We're NOT Doing

- **`measure:compare-ci --set-aside <job-id>`.** PP-1022's next slug is
  macOS, whose attempts hold one repetition per run, so leaving a
  set-aside run out of an arm is enough. Requirement 8 and its two
  acceptance criteria move to a follow-up work item. Until it lands, the
  README says that `measure:compare-ci` reads every job of each run it is
  given, so an ubuntu run listed as counting that also holds a set-aside
  job brings that job's figures in.
- **A record of task sources, or a path test for candidate failures.** No
  such record exists; every candidate-arm failure stays fatal under the
  changed-code rule. Building the record and the path test is its own item.
- **Relaxing timeouts, set-up or probe failures.** They stay fatal.
- **Naming every failing test of a task.** The record names the first
  failing test of every failing task.
- **Any change to the gate closure**, or to slugs that name no measured
  lane.
- **A/A special-casing.** An A/A slug's candidate arm is held to the
  changed-code rule like any other.

## Implementation Approach

Six phases, each mergeable on its own and each driven red-green-refactor:

1. The CI timing record names every failing task with its failing test.
2. A slug records its measured lanes (setting only; no behaviour change).
3. The domain of judging a failed repetition, as pure code with no wiring.
4. Push sets aside and re-runs (the behaviour change, with the README).
5. `ci-experiment:runs` reports set-asides and the runs that count.
6. The ledger and PP-1014's decision rule.

All new harness code lives in a new module,
`tasks/ci_experiment/failed_repetitions.py`, and in modules already outside
the gate closure. `test_gate_closure.py` stays unchanged and proves it.

Because `_require_the_gate_untouched` (`admission.py:140-145`) refuses an
attempt whose `tasks/ci_experiment/` differs from its base's, the rule
reaches a slug only once phase 4 has merged to `main` and the slug's base
includes it.

## Phase 1: The CI timing record names every failing task with its failing test

### Overview

`FailureAttribution` gains `failing_tasks`: every task mise reported
failing, in first-seen order, each with the first failing test its lane's
runner names. The first entry agrees with the existing `task` and `test`.

### Changes Required:

#### 1. Record model

**File**: `tasks/shared/ci_timing/record.py`
**Changes**: a `FailingTask` model and a defaulted field.

```python
class FailingTask(RecordModel):
    task: str
    test: Reading[str] | None


class FailureAttribution(RecordModel):
    step: Reading[str]
    task: str | None
    test: Reading[str] | None
    failing_tasks: tuple[FailingTask, ...] = ()
    cause: FailureCause
```

#### 2. Attribution

**File**: `tasks/shared/ci_timing/failures.py`
**Changes**: `attribute_failure` builds `failing_tasks` from
`tasks_mise_reported_failing(prefixed)` and `failing_test(task, prefixed)`;
then refactor so `task` and `test` are read from the first `FailingTask`
rather than computed separately.

#### 3. Tests first

**Files**: `tests/unit/tasks/shared/ci_timing/test_failures.py`,
`tests/unit/tasks/shared/ci_timing/test_reading.py`,
`tests/unit/tasks/shared/ci_timing/doubles.py`

- `test_every_failing_task_is_named_with_its_failing_test` — a log in which
  `test:integration:entrypoint` and `test:integration:design-automation`
  both fail yields both, each with its test.
- `test_a_failing_task_that_is_not_a_lane_has_no_failing_test` — `test` is
  `None`.
- `test_a_failing_lane_that_names_no_test_is_marked_not_reported`.
- `test_the_first_failing_task_agrees_with_the_attributed_task`.
- `test_a_record_saved_before_failing_tasks_were_named_still_reads` — a
  saved record JSON without the field parses through `parse_record`.

### Success Criteria:

#### Automated Verification:

- [ ] New tests fail before the change and pass after:
  `mise run test:unit:tasks --filter "test_failures or test_reading"`
- [ ] `mise run build-system:check` exits 0

#### Manual Verification:

- [ ] `mise run measure:ci-run -- --run <a failed run>` shows
  `failing_tasks` for its failed job.

---

## Phase 2: A slug records its measured lanes

### Overview

The measured lanes become a recorded, immutable setting of the slug, like
its job. No failure handling changes yet.

### Changes Required:

#### 1. The record and the settings

**File**: `tasks/ci_experiment/history.py`
**Changes**: `ExperimentRecord` gains `measured_lanes: tuple[str, ...] =
()`, written as one `Experiment-Measured-Lane: <task>` line each after the
required three, and read from any number of such lines; the three required
trailers stay required. `PushedAttempt.settings` passes them on.

**File**: `tasks/ci_experiment/design.py`
**Changes**: `ExperimentSettings.measured_lanes: tuple[str, ...] = ()`;
`new_slug_command` adds ` --measured-lane <task>` for each.

#### 2. The request and the first push

**File**: `tasks/ci_experiment/push.py`
**Changes**:
- `ExperimentRequest.measured_lanes: tuple[str, ...] = ()`.
- `_settings` compares `"measured lane"` (sorted tuples) like `"os"`.
- `_first_settings` records them; a lane not in `LANE_RUNNERS`
  (`tasks/shared/ci_timing/lanes.py`) raises `UnknownMeasuredLaneError`
  (a `ChangeRequiredError`, exit 1) naming the lanes the CI timing tool
  knows. A misspelt lane would otherwise make the real lane's failures
  look eligible.
- `_attempt_of` writes `settings.measured_lanes` into the record.

**File**: `tasks/ci_experiment/commands.py`
**Changes**: `push` gains an iterable `measured_lane` option ("A mise task
the experiment measures; a failure outside every measured lane may be
re-run once (first push only); repeat for several.").

#### 3. Tests first

**Files**: `tests/unit/tasks/ci_experiment/test_history.py`,
`test_vcs.py`, `test_push.py`, `test_design.py`, `test_commands.py`

- `test_a_record_round_trips_its_measured_lanes` and
  `test_a_record_without_measured_lanes_reads_as_naming_none`.
- `test_vcs`: an attempt committed with measured lanes reads back with
  them through real jj.
- `test_the_first_push_records_the_measured_lanes_on_every_attempt`.
- `test_a_later_push_naming_another_measured_lane_refuses` — exit 1,
  "measured lane" in the message.
- `test_an_unknown_measured_lane_refuses_the_first_push`.
- `test_the_new_slug_command_keeps_the_measured_lanes`.
- `test_push_passes_each_measured_lane_to_the_request`.

#### 4. Docs

**File**: `tasks/README.md`
**Changes**: the first-push flags in "The ci-experiment namespace" name
`--measured-lane`, fixed after the first push.

### Success Criteria:

#### Automated Verification:

- [ ] `mise run test:unit:tasks --filter ci_experiment` passes
- [ ] `test_gate_closure.py` passes unchanged
- [ ] `mise run build-system:check` exits 0

#### Manual Verification:

- [ ] `mise run ci-experiment:push -- --help` shows `--measured-lane`.

---

## Phase 3: Judging a failed repetition

### Overview

A pure domain module that decides, for every failed repetition of a slug,
whether it is set aside or rules the slug out, and which set-asides are
owed a re-run. Nothing calls it yet.

### Changes Required:

#### 1. The re-run trailer

**File**: `tasks/ci_experiment/history.py`
**Changes**: a `ReRun` value and `ExperimentRecord.re_runs: tuple[ReRun,
...] = ()`, one line each:
`Experiment-Re-run: rep <repetition> re-runs rep <failed> of run <run-id>`.
A line that does not parse makes the record unreadable (`None`), as a
missing required trailer does.

```python
@dataclasses.dataclass(frozen=True)
class ReRun:
    repetition: int
    failed_repetition: int
    failed_run_id: int
```

#### 2. The judgement

**File**: `tasks/ci_experiment/failed_repetitions.py` (new)

```python
SET_ASIDES_PER_SLUG = 3


@unique
class RuleOut(StrEnum):
    MEASURED_LANE_FAILED = "a measured lane failed"
    TIMED_OUT = "the job timed out"
    FAILED_OUTSIDE_THE_TASK_STEP = "the job failed outside its task step"
    FAILING_TASKS_UNREADABLE = "its log names no failing task"
    FAILING_TEST_UNREADABLE = "a failing task names no failing test"
    LOG_UNREADABLE = "its run's record cannot be read"
    CANDIDATE_CHANGES_UNPROVEN = (
        "the candidate's changed code: no record of the sources each task "
        "declares exists, so the failure cannot be shown to lie outside "
        "the candidate's changes"
    )
    ALREADY_RE_RUN = "its repetition was already re-run"
    SET_ASIDES_EXHAUSTED = (
        f"the slug has already set aside {SET_ASIDES_PER_SLUG} "
        "repetitions, a sign of a broader problem"
    )


@dataclasses.dataclass(frozen=True)
class FailedJob:
    job_id: int
    name: str
    failing_tasks: tuple[FailingTask, ...]


@dataclasses.dataclass(frozen=True)
class FailedRepetition:
    arm: Arm
    repetition: int
    run_id: int
    jobs: tuple[FailedJob, ...]
    re_run_of: ReRun | None


@dataclasses.dataclass(frozen=True)
class SetAside:
    failed: FailedRepetition
    re_run: ReRunStanding


@dataclasses.dataclass(frozen=True)
class RuledOut:
    failed: FailedRepetition
    rules: tuple[RuleOut, ...]
```

- `rules_met_by(job: JobRecord, measured: MeasuredLanes) -> tuple[RuleOut,
  ...]`: `TIMED_OUT` for `timed_out`; `LOG_UNREADABLE` when `failure` is
  `NotReported`; `FAILED_OUTSIDE_THE_TASK_STEP` when the failing step is
  not the job's task step; `FAILING_TASKS_UNREADABLE` when
  `failing_tasks` is empty; `FAILING_TEST_UNREADABLE` when any failing
  task's `test` is not `Reported`; `MEASURED_LANE_FAILED` when any failing
  task is measured. Every rule met is returned, not just the first.
- **The task step** is the job's last step whose mapped command is a
  `mise run` invocation (`StepRecord.command` reported and starting
  `mise run `). A job that runs several task steps has only its last
  treated as the task step, which fails closed.
- `rules_met_by_arm(arm)`: `CANDIDATE_CHANGES_UNPROVEN` for the candidate.
- `ALREADY_RE_RUN` when the repetition is named by a `ReRun` of its
  attempt, whatever else it met.
- `SlugFailures.judged(failed: Sequence[FailedRepetition], measured,
  landed_or_pending: Callable[[Arm, int], bool])` walks failures in arm
  then repetition order, counts set-asides, and gives the 4th otherwise
  eligible failure `SET_ASIDES_EXHAUSTED`. An eligible failure in an arm
  that has met its target still counts.
- `ReRunStanding` is one of `Owed`, `Pending(repetition, run_id | None)`
  or `Landed(repetition, run_id)`, from the outcome of the repetition
  whose `ReRun` names the set-aside: landed and pending as their
  standings say; cancelled, skipped, missing or attempt not landed leave
  it `Owed`; failed is a `RuledOut` with `ALREADY_RE_RUN` naming both runs.
- `SlugFailures.owed(arm) -> tuple[SetAside, ...]` and
  `SlugFailures.ruled_out -> tuple[RuledOut, ...]`.
- `RepetitionRulesOutTheSlugError(ChangeRequiredError)`: one line per
  ruled-out failure naming attempt, run, repetition, job, each rule met,
  and for an already-re-run failure the run it re-ran; ends with the
  start-again command, as `FailedRepetitionError` does.

#### 3. Tests first

**File**: `tests/unit/tasks/ci_experiment/test_failed_repetitions.py`
(new), building `JobRecord`s with the ci_timing doubles.

- `test_a_failure_outside_every_measured_lane_in_the_baseline_is_set_aside`
- `test_a_failing_measured_lane_rules_the_slug_out`
- `test_a_timed_out_job_rules_the_slug_out`
- `test_a_failure_in_the_speed_probe_step_rules_the_slug_out` and
  `..._in_a_set_up_task_step_...` (`deps:install:nightly` before the
  task step)
- `test_a_failure_naming_no_failing_task_rules_the_slug_out`
- `test_a_failing_task_naming_no_failing_test_rules_the_slug_out`
- `test_an_unreadable_log_rules_the_slug_out`
- `test_any_candidate_failure_rules_the_slug_out_under_the_changed_code_rule`
- `test_every_rule_a_failure_meets_is_named`
- `test_two_failing_tasks_are_both_kept_with_their_tests`
- `test_a_failure_of_a_re_run_rules_the_slug_out_naming_both_runs`
- `test_a_re_run_that_did_not_land_is_owed_again`
- `test_a_pending_re_run_is_not_owed`
- `test_the_fourth_eligible_failure_rules_the_slug_out`
- `test_a_set_aside_in_an_arm_that_met_its_target_counts_toward_the_cap`
- `test_a_repetition_failed_on_two_oses_is_one_set_aside`
- `test_history`: `test_a_record_round_trips_its_re_runs`,
  `test_an_unparseable_re_run_line_makes_the_record_unreadable`.

### Success Criteria:

#### Automated Verification:

- [ ] `mise run test:unit:tasks --filter "test_failed_repetitions or
  test_history"` passes
- [ ] `test_gate_closure.py` passes unchanged
- [ ] `mise run build-system:check` exits 0

#### Manual Verification:

- [ ] None; nothing calls the module yet.

---

## Phase 4: Push sets aside and re-runs

### Overview

Wire the judgement into `ci-experiment:push` for slugs with measured
lanes. Slugs without them keep `require_no_failed_repetition` at both call
sites, byte for byte.

### Changes Required:

#### 1. Rename the record port

**Files**: `tasks/ci_experiment/speed_records.py`, `speed_class_counts.py`,
`push.py`, `commands.py`, `tests/unit/tasks/ci_experiment/push_world.py`
**Changes**: a refactor first, all tests green: `RepetitionSpeeds` becomes
`RepetitionRecords`, `SpeedRecords` becomes `RepetitionRecordReader`,
`ExperimentPorts.repetition_speeds` becomes `repetition_records`, and the
two error messages say "the records of run N" rather than "the runner
speeds of run N". The port now serves failures as well as speeds.

#### 2. Gathering failed repetitions

**File**: `tasks/ci_experiment/failed_repetitions.py`
**Changes**: `failed_repetitions_of(histories, records)` turns every FAILED
outcome into a `FailedRepetition`: for a completed run it reads the run's
`JobRecord`s through `RepetitionRecords.repetition_jobs` (each run read
once; the saved copy serves later reads); a `SpeedRecordsUnreadableError`
becomes `LOG_UNREADABLE`; `SpeedRecordsUnreachableError` still exits 75.
For a run still in flight, a failure is ruled out at once when its
conclusion, arm or re-run marking alone rules it out (timed out, candidate,
already re-run), and otherwise held until the run completes.

#### 3. The push step

**File**: `tasks/ci_experiment/push.py`
**Changes**:
- `_push_step`: when `settings.measured_lanes` is empty, call
  `require_no_failed_repetition` as today. Otherwise judge the slug's
  failures: raise `RepetitionRulesOutTheSlugError` for any ruled-out
  failure; report each set-aside newly seen by this command and each held
  failure ("rep N failed in run R, still in progress; judged once the run
  completes"); go on to wait or top up.
- `_await_and_judge`: when the slug names measured lanes, skip
  `require_no_failed_repetition`; the loop's next `_push_step` judges the
  completed run with the whole slug's history.
- `_attempt_of` takes the arm's owed set-asides and writes a `ReRun` for
  each of the first repetitions of the new range, one per set-aside, in
  repetition order. Single-repetition attempts carry at most one.
- `WouldPush` gains `re_runs: tuple[ReRun, ...]`; the dry run lists each
  ("would re-run baseline rep 3 of run R as rep 12") and exits 0.
- `push_experiment` keeps a `SetAsidesReported` value beside the
  cancellation and landing streaks so each set-aside is reported once per
  command.
- `PushedSingleRepetitions` and `AwaitingRuns` carry the measured lanes so
  `_await_and_judge` knows which rule applies.

**File**: `tasks/ci_experiment/commands.py`
**Changes**: `push_with` prints the dry run's re-runs and each set-aside;
`_live_ports` builds the renamed port.

#### 4. Tests first

**Files**: `tests/unit/tasks/ci_experiment/test_push.py`,
`push_world.py` (the fake record reader gains per-repetition failures:
conclusion, failing step, failing tasks and tests).

- `test_a_failure_outside_the_measured_lane_is_re_run_once` — baseline rep
  3 fails in `test:integration:design-automation` with a failing test; the
  push pushes one attempt carrying `Experiment-Re-run: rep <n> re-runs rep
  3 of run <id>` and prints baseline, rep 3, run and job, task and test,
  and the new repetition.
- `test_a_push_waiting_on_the_run_re_runs_once_it_completes`.
- `test_a_dry_run_lists_the_re_run_and_exits_0`.
- `test_a_slug_naming_no_measured_lane_refuses_as_today` — parametrised
  over the existing failed-repetition tests' scenarios.
- `test_a_failing_measured_lane_refuses_and_pushes_nothing`.
- `test_a_timed_out_job_or_a_probe_failure_refuses_naming_the_rule`.
- `test_any_candidate_failure_refuses_naming_the_changed_code_rule`.
- `test_a_failed_re_run_refuses_naming_both_runs`.
- `test_a_cancelled_re_run_is_pushed_again_and_its_failure_refuses`.
- `test_an_eligible_ubuntu_failure_sets_aside_the_passing_macos_job_too` —
  the re-run is pushed on both OSes and the macOS job lands in no class.
- `test_the_set_aside_repetition_takes_no_room_under_the_cap` — an arm one
  landed repetition short of its cap: the re-run lands and the next push
  reports the cap reached.
- `test_a_fourth_eligible_failure_refuses_the_slug`.
- `test_an_eligible_failure_in_an_arm_that_met_its_target_is_reported_and_not_re_run`.
- `test_a_failure_in_a_run_in_flight_is_held_until_the_run_completes`.
- `test_a_candidate_failure_in_a_run_in_flight_refuses_at_once`.
- `test_a_run_whose_record_cannot_be_read_rules_the_slug_out`.

#### 5. Docs

**File**: `tasks/README.md`
**Changes**: rewrite **Failed repetitions** with: the measured lanes; one
re-run per repetition; the eligibility conditions; the rule-out cases
(measured lane, timeout, any step but the task step, unreadable tasks,
tests or log, a re-run's failure, any candidate failure, a 4th set-aside);
that a set-aside job lands in no class and takes no place toward the
target; and that its figures are used in nothing the harness reports. Add
the new refusals to **Exit codes** (exit 1). Update the push bullet ("a
failed one refuses") and the `push` docstring.

### Success Criteria:

#### Automated Verification:

- [ ] `mise run test:unit:tasks --filter ci_experiment` passes
- [ ] `test_gate_closure.py` passes unchanged
- [ ] `mise run check` exits 0

#### Manual Verification:

- [ ] After merge, PP-1022's next macOS slug, pushed with
  `--measured-lane test:integration:release-guard`, re-runs a
  design-automation or entrypoint flake once and reports it.

---

## Phase 5: `ci-experiment:runs` reports set-asides and the runs that count

### Overview

`ci-experiment:runs` shows every set-aside and lists, per arm, the run IDs
that count and the set-aside job IDs.

### Changes Required:

**File**: `tasks/ci_experiment/commands.py`
**Changes**:
- `runs_with` takes `repetition_records` and, for a slug with measured
  lanes, judges the slug's failures as push does (it never refuses).
- Each set-aside prints as `set aside: <arm> rep <n>, run <id> job <job-id>
  (<job name>): <task> (<test>)[, <task> (<test>)…]; re-run: owed | rep <m>
  pending | rep <m> in run <id>`.
- Per arm: `<arm> runs that count: <ids>`, the completed runs with at
  least one landed repetition, so a run whose only repetition was set aside
  is left out; and `<arm> set-aside jobs: <job-ids>`.
- `PUSH_REFUSES_A_FAILED_SLUG` prints only when a failure rules the slug
  out; for a slug with no measured lanes that is any failure, as today.
- The `runs` docstring names the extra record reads.

**Tests first** (`tests/unit/tasks/ci_experiment/test_commands.py`):

- `test_runs_shows_a_re_run_against_the_failed_run_with_every_field`.
- `test_runs_counts_the_re_run_and_not_the_set_aside_job`.
- `test_runs_leaves_out_of_the_runs_that_count_a_run_holding_only_a_set_aside`.
- `test_runs_lists_the_set_aside_job_ids_of_each_arm`.
- `test_runs_reports_two_failing_tasks_and_their_tests`.
- `test_runs_says_push_refuses_only_when_a_failure_rules_the_slug_out`.

**File**: `tasks/README.md`
**Changes**: the `ci-experiment:runs` bullet and its request costs; the
note that `measure:compare-ci` reads every job of a run it is given, so a
run that counts and also holds a set-aside job brings that job's figures
in, which never happens on macOS.

### Success Criteria:

#### Automated Verification:

- [ ] `mise run test:unit:tasks --filter test_commands` passes
- [ ] `mise run check` exits 0

#### Manual Verification:

- [ ] `mise run ci-experiment:runs -- --slug release-guard-canary-macos`
  prints as before (no measured lanes).

---

## Phase 6: The ledger and PP-1014's decision rule

### Overview

The ledger records each Iteration's re-runs, and the written rules agree.

### Changes Required:

**File**: `tests/unit/tasks/test_experiment_ledger.py` (tests first)
- `FIELDS_BY_KIND["Iteration"]` gains `"Re-runs"` after
  `"Run IDs per arm"`.
- `test_an_iteration_records_each_re_run_or_none` — the field's
  placeholder names arm, failed repetition, failed run and job, failing
  tasks and tests, the re-run's repetition and run, and `none`.
- `test_every_iteration_records_every_field_of_its_kind` — every entry
  under **Iterations** carries every Iteration field, in order.
- `test_the_opening_paragraph_states_the_re_run_rule` — the introduction
  names one re-run per repetition, the measured lane, and that a set-aside
  job's figures are never used.

**File**: `meta/measurements/PP-1014-experiment-ledger.md`
- The Iteration template gains:
  `- **Re-runs**: <for each repetition set aside and re-run: arm, failed
  repetition, failed run and job, each failing task with its failing test,
  and the re-run's repetition and run; or none>`.
- Every existing Iteration entry gains `- **Re-runs**: none`.
- The introduction states: one re-run per repetition; the eligibility
  conditions; the rule-out cases; that a set-aside job's figures are never
  used.

**File**: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- The **Decision rule** gains: "A repetition job the harness set aside for
  its one re-run, because it failed only outside the slug's measured lanes,
  is not one of an arm's runs; the harness rules a slug out on every other
  failure, and a set-aside job's figures are used in nothing." Then sync
  PP-1014 to Linear (`accelerator work sync --push-only --preview --target
  PP-1014`, then apply).

### Success Criteria:

#### Automated Verification:

- [ ] `mise run test:unit:tasks --filter test_experiment_ledger` passes
- [ ] Bare `mise run` exits 0

#### Manual Verification:

- [ ] The ledger reads coherently; PP-1014 on Linear shows the sentence.

---

## Testing Strategy

### Unit Tests:

- The judgement (phase 3) is pure and tested exhaustively per rule, per
  arm, for multiple OSes, for re-run standings and for the cap.
- Push behaviour (phase 4) is tested end to end through `push_world`'s
  fake repository, GitHub and record reader, one test per acceptance
  criterion of PP-1083 that this plan covers.
- Slugs without measured lanes are pinned by the existing failed-repetition
  tests, which stay unchanged.

### Integration Tests:

- `test_vcs.py` round-trips both new trailers through real jj.
- `test_gate_closure.py` proves the closure untouched.

### Manual Testing Steps:

1. After phase 4 merges, start PP-1022's next macOS slug with
   `--measured-lane test:integration:release-guard` from a base including
   it.
2. On the first outside-lane flake, confirm the push reports the set-aside
   and the next attempt carries `Experiment-Re-run`.
3. Confirm `ci-experiment:runs` leaves the failed run out of the arm's runs
   that count, and record the re-run in the ledger's **Re-runs** field.

## Performance Considerations

Judging a completed run's failures reads its record once (about 4 GitHub
requests for an uncached run; later reads use the saved copy), from the
shared 1,000-an-hour budget, as speed-class placement already does. Slugs
without measured lanes read nothing new.

## Migration Notes

Existing attempts lack both new trailers and read as naming no measured
lane and no re-run, so in-flight slugs keep today's rule. Saved CI run
records lacking `failing_tasks` still parse.

## Decision Log

Kept by implement-plan as this plan is implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.
Entries were written with the plan; each gains its Enforced at and Pinned
by fields when the code that enforces it lands.

### D1: Timeouts, set-up and probe failures stay fatal

- **Decided in**: plan (coordinator, 2026-12-28)
- **Status**: active
- **Alternatives**: re-run any failure outside the measured lane
- **Why**: the user's wording is "fails only on a test" outside the
  measured lane; a timeout or a set-up or probe failure is not a test
  failure and can be caused by the candidate or hide a lane failure.
- **Cost**: a flaky set-up step still rules a slug out.

### D2: At most 3 set-asides per slug

- **Decided in**: plan (coordinator, 2026-12-28)
- **Status**: active
- **Alternatives**: no slug-wide cap; a cap per arm
- **Why**: many outside-lane failures signal a broader problem the
  experiment should not paper over.
- **Cost**: a slug at an 8% flake rate needing about 20 macOS runs is
  still ruled out by a 4th flake, roughly 7% of such slugs.

### D3: An eligible failure in an arm that met its target counts but is not re-run

- **Decided in**: plan (coordinator, 2026-12-28)
- **Status**: active
- **Alternatives**: re-run it anyway; ignore it
- **Why**: the arm needs no more samples, but the failure is evidence the
  cap must see.
- **Cost**: none beyond the cap.

### D4: `measure:compare-ci --set-aside` is a follow-up item

- **Decided in**: plan (coordinator, 2026-12-28)
- **Status**: active
- **Alternatives**: ship it here
- **Why**: PP-1022's next slug is macOS, one repetition per run, so
  leaving the set-aside run out of an arm suffices.
- **Cost**: an ubuntu run mixing a set-aside job with landed ones cannot
  yet be judged without that job's figures; the README says so.

### D5: The first failing test of every failing task

- **Decided in**: plan (coordinator, 2026-12-28)
- **Status**: active
- **Alternatives**: every failing test of every failing task
- **Why**: the coordinator asked for every failing test if the timing
  record made it cheap. It does not: each of the six runner readers is
  built to name the first, while calling `failing_test` per failing task
  is a few lines in `attribute_failure`.
- **Cost**: a task with several failing tests records only the first.

### D6: Measured lanes are an optional, repeatable trailer fixed at the first push

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a `measure:compare-ci --figure`-style per-command flag
- **Why**: history is rebuilt from attempt commits on every push, so a
  durable slug property must live in the commit; optional keeps old
  attempts readable.
- **Cost**: two trailer forms to parse.

### D7: A measured lane must be a lane the CI timing tool knows

- **Decided in**: plan
- **Status**: active
- **Alternatives**: accept any task name
- **Why**: a misspelt lane would make the real lane's failures look
  outside it and so eligible.
- **Cost**: a new lane must be added to `LANE_RUNNERS` before a slug can
  measure it.

### D8: The task step is the job's last `mise run` step

- **Decided in**: plan
- **Status**: active
- **Alternatives**: name the task step in the generated workflow; "the step
  holding the failing tasks, if not the probe"
- **Why**: it tells the job's tasks from set-up tasks
  (`deps:install:nightly`), the CPU count report and the probe using only
  what the record already holds, and fails closed for jobs with several
  task steps.
- **Cost**: a failure in an earlier task step of such a job stays fatal.

### D9: A set-aside is owed again through the existing top-up

- **Decided in**: plan
- **Status**: active
- **Alternatives**: store owed re-runs; push a dedicated re-run attempt
- **Why**: a FAILED repetition already counts toward nothing, so no new
  state is needed; the attempt that pushes it carries `Experiment-Re-run`
  so a later failure is recognised as a second one.
- **Cost**: a re-run lands in whichever speed class its runner falls in.

### D10: The waiting path defers judgement to the next push step

- **Decided in**: plan
- **Status**: active
- **Alternatives**: judge inside `_await_and_judge`
- **Why**: the cap and re-run standings need the whole slug's history,
  which only `_push_step` rebuilds, and the loop calls it next anyway.
- **Cost**: one extra history read per completed wait with a failure.

### D11: Every candidate failure stays fatal

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a path test against declared task sources
- **Why**: no record of task sources exists, and the item's fallback says
  a failure that cannot be shown outside the candidate's changes counts as
  inside them.
- **Cost**: a candidate-arm flake still rules a slug out.

### D12: A new field on `FailureAttribution` takes a default

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a required field and a record version bump
- **Why**: saved records are read back by `measure:ci-diff`; a default
  keeps them readable without a version change.
- **Cost**: an old record reads as naming no failing tasks.

## References

- Work item: `meta/work/PP-1083-re-run-once-a-repetition-that-failed-only-outside-the.md`
- Research: `meta/research/codebase/2026-12-28-draft-scdk7m-re-run-a-repetition-that-failed-outside-the-measured-lane.md`
- Earlier rule and rationale: `meta/plans/2026-12-23-count-a-repetition-as-landed-only-when-its-job-ran.md` (D4)
- Refusal: `tasks/ci_experiment/history.py:442-485`; call sites
  `tasks/ci_experiment/push.py:367-375, 673-700`
- Records: `tasks/ci_experiment/speed_records.py:90-111`,
  `tasks/shared/ci_timing/failures.py:197-225`,
  `tasks/shared/ci_timing/lanes.py:227-251`
- Ledger test: `tests/unit/tasks/test_experiment_ledger.py`
