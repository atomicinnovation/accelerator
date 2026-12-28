---
type: "plan"
id: "2026-12-28-PP-1083-re-run-a-repetition-that-failed-outside-the-measured-lane"
title: "Re-run Once a Repetition That Failed Only Outside the Measured Lane Implementation Plan"
date: "2026-12-28T00:13:52+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "done"
work_item_id: "work-item:PP-1083"
parent: "work-item:PP-1083"
derived_from: ["codebase-research:2026-12-28-draft-scdk7m-re-run-a-repetition-that-failed-outside-the-measured-lane"]
relates_to: ["plan:2026-12-23-count-a-repetition-as-landed-only-when-its-job-ran"]
tags: ["build-system", "ci", "ci-experiment", "measurement", "experiments", "flakes"]
revision: "f5bf76c5984e26bb07fe1e36c7b236f83781748d"
repository: "accelerator"
last_updated: "2026-12-28T23:00:00+00:00"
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
  inside `attribute_failure`. The record is at `schema_version` 2; the
  README (`tasks/README.md`, **The record**) says it is never an input,
  every reader rebuilds it from the saved run copy, and a change to its
  shape bumps the version. The harness already reads records for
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
  completed run's record. It is **set aside** when every job the run's
  listing reports failed has a matching record that concluded `failure`,
  attributes the failure to the job's task step, names at least one
  failing task, a failing test for each, and no measured lane, and shows
  every measured lane run to its end in that job; it is in the baseline
  arm; it is not itself a re-run; and the slug has set aside fewer than 3
  repetitions before it. Anything else, including any input the record
  cannot show, rules the slug out with exit 1, naming every reason the
  failure met.
- Every experiment repetition job runs its task steps with `mise run
  --continue-on-error`, so a task that fails does not stop the others and
  a measured lane can be shown to have passed beside an outside-lane
  failure. `main.yml`, and so PR and `main` CI, is unchanged. A slug whose
  attempts were pushed without it is finished as it began.
- A set-aside repetition is owed again like a cancelled one. The attempt
  that pushes it carries an `Experiment-Re-run` trailer naming the new
  repetition, the failed repetition and the failed run. A failure of that
  repetition rules the slug out, naming both runs; a re-run that does not
  land is owed again and keeps its marking.
- Push progress, the dry run's report and `ci-experiment:runs` show every
  set-aside with arm, failed repetition, failed run and job, every failing
  task with its failing test, and its re-run (not yet pushed,
  pending, or its repetition number and run). `ci-experiment:runs` lists
  per arm the run IDs that count, any run holding a set-aside job beside
  landed repetitions apart from them, and the set-aside job IDs.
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
- `FailureAttribution` is part of the CI run record, which no task reads
  back (`parse_record`, `record.py:375`, has no production caller); the
  README's policy is that a shape change bumps `CI_RUN_RECORD_VERSION`
  and a saved run copy simply rebuilds at the new version.
- `SpeedRecords.repetition_jobs` (`speed_records.py:93-99`) silently
  leaves out a job whose name is not in the record, and reads the latest
  saved attempt; the run listing that marks a repetition FAILED and the
  record can therefore disagree, and the judgement must fail closed when
  they do.
- A lane cut short by another task's failure is recorded with
  `LANE_DID_NOT_FINISH` (`lanes.py:102-109`), so whether a measured lane
  ran to its end in a failed job is already in the record.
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
  given, so an ubuntu run that holds a set-aside job beside landed
  repetitions would bring that job's figures in; until it lands such a
  run is not compared, and `ci-experiment:runs` lists it apart.
  The follow-up is PP-1085.
- **A record of task sources, or a path test for candidate failures.** No
  such record exists; every candidate-arm failure stays fatal under the
  changed-code rule. Building the record and the path test is its own item.
- **Relaxing timeouts, set-up or probe failures.** They stay fatal.
- **Naming every failing test of a task.** The record names the first
  failing test of every failing task.
- **Any change to the gate closure**, or to slugs that name no measured
  lane: their push and `ci-experiment:runs` output, and the records they
  read, stay as today.
- **A/A special-casing.** An A/A slug's candidate arm is held to the
  changed-code rule like any other.

## Implementation Approach

Six phases, each mergeable on its own and each driven red-green-refactor:

1. The CI timing record names every failing task with its failing test.
2. A slug records its measured lanes (setting only; no behaviour change).
3. The domain of judging a failed repetition, as pure code with no wiring.
4. Repetition jobs run every task to its end; push sets aside and
   re-runs (the behaviour change, with the README).
5. `ci-experiment:runs` reports set-asides and the runs that count.
6. The ledger and PP-1014's decision rule.

All new harness code lives in three new modules,
`tasks/ci_experiment/measured_lanes.py` (the setting),
`tasks/ci_experiment/failed_repetitions.py` (the pure judgement) and
`tasks/ci_experiment/failed_repetition_records.py` (gathering failed
repetitions through the record port), and in modules already outside the
gate closure. `EXPECTED_CLOSURE` in `test_gate_closure.py` stays byte for
byte and proves it; only that file's list of modules asserted to be
outside the gate changes, with the port's rename and the new modules.

Because `_require_the_gate_untouched` (`admission.py:140-145`) refuses an
attempt whose `tasks/ci_experiment/` differs from its base's, the rule
reaches a slug only once phase 4 has merged to `main` and the slug's base
includes it.

## Phase 1: The CI timing record names every failing task with its failing test

### Overview

`FailureAttribution` gains `failing_tasks`: every task mise reported
failing, in first-seen order, each with the first failing test its lane's
runner names. The first entry agrees with the existing `task` and `test`.
The record's shape changes, so `CI_RUN_RECORD_VERSION` becomes 3, as the
README's record policy requires.

### Changes Required:

#### 1. Record model

**File**: `tasks/shared/ci_timing/record.py`
**Changes**: a `FailingTask` model, a required field, and the version.

```python
CI_RUN_RECORD_VERSION: Final = 3


class FailingTask(RecordModel):
    task: str
    test: Reading[str] | None


class FailureAttribution(RecordModel):
    step: Reading[str]
    task: str | None
    test: Reading[str] | None
    failing_tasks: tuple[FailingTask, ...]
    cause: FailureCause
```

`CiRunRecord.schema_version` becomes `Literal[3]`. A model validator
refuses an attribution whose `task` and `test` disagree with its first
`FailingTask`, that names a `task` with no `failing_tasks`, or that names
`failing_tasks` with no `task`. Every direct `FailureAttribution(...)`
construction in the tests gains `failing_tasks` agreeing with its
`task`.

#### 2. Attribution

**File**: `tasks/shared/ci_timing/failures.py`
**Changes**: `attribute_failure` builds `failing_tasks` from
`tasks_mise_reported_failing(prefixed)` and `failing_test(task, prefixed)`;
then refactor so `task` and `test` are read from the first `FailingTask`
rather than computed separately.

#### 3. Tests first

**Files**: `tests/unit/tasks/shared/ci_timing/test_failures.py`,
`tests/unit/tasks/shared/ci_timing/test_record.py`,
`tests/unit/tasks/shared/ci_timing/doubles.py`, and the direct
constructions in `test_accuracy.py` and `test_reading.py`

- `test_every_failing_task_is_named_with_its_failing_test` — a log in which
  `test:integration:entrypoint` and `test:integration:design-automation`
  both fail yields both, each with its test.
- `test_a_failing_task_that_is_not_a_lane_has_no_failing_test` — `test` is
  `None`.
- `test_a_failing_lane_that_names_no_test_is_marked_not_reported`.
- `test_the_first_failing_task_agrees_with_the_attributed_task`.
- `test_an_attribution_disagreeing_with_its_first_failing_task_is_refused`,
  `test_an_attribution_naming_a_task_with_no_failing_tasks_is_refused` and
  `test_an_attribution_naming_failing_tasks_with_no_task_is_refused`.
- `test_a_record_naming_failing_tasks_round_trips` — `record_text` then
  `parse_record`, a `NotReported` test included.
- `test_a_saved_real_failure_names_its_failing_tasks` — pick a saved copy
  of a PP-1022 baseline run that failed in
  `test:integration:design-automation`, trimmed to the failed job's log
  and the API responses `record_for` needs (as the
  `fixtures/ci-timing/copies` fixtures are), and pin the exact failing
  tasks and tests its record names.
- `test_the_record_is_at_schema_version_3` replaces the version-2 test;
  the other-version test is parametrised over `[1, 2, 4]`.
- Regenerate `record-example.json` and the three `layout-v1/*/record.json`
  goldens, reviewing each diff. The comparison document
  (`COMPARISON_DOCUMENT_VERSION`), `comparison-example.json` and the
  `compare-ci-golden` files stay at their version 2.

#### 4. Docs

**File**: `tasks/README.md`
**Changes**: **The record** states `schema_version` 3 and that a failed
job's attribution names every failing task with its first failing test.

### Success Criteria:

#### Automated Verification:

- [x] New tests fail before the change and pass after:
  `mise run test:unit:tasks --filter "test_failures or test_record"`
- [x] `mise run test:unit:tasks --filter ci_timing` passes with the
  regenerated goldens
- [x] `mise run build-system:check` exits 0

#### Manual Verification:

- [x] `mise run measure:ci-run -- --run <a failed run>` shows
  `failing_tasks` for its failed job and `schema_version` 3.

---

## Phase 2: A slug records its measured lanes

### Overview

The measured lanes become a recorded, immutable setting of the slug, like
its job. No failure handling changes yet.

### Changes Required:

#### 1. The setting

**File**: `tasks/ci_experiment/measured_lanes.py` (new)
**Changes**: a `MeasuredLanes` value: sorted, unique lane names, empty for
a slug that names none. `MeasuredLanes.of(names)` refuses a name not in
`LANE_RUNNERS` (`tasks/shared/ci_timing/lanes.py`) with
`UnknownMeasuredLaneError` (a `ChangeRequiredError`, exit 1) naming the
lanes the CI timing tool knows; it is called only at the first push.
`MeasuredLanes.recorded(names)` reads lanes back from attempts as given
(sorted and unique, not re-checked), so a later change to `LANE_RUNNERS`
cannot stop an in-flight slug. `names(task) -> bool`; `__bool__` for
"names any".

#### 2. The record and the settings

**File**: `tasks/ci_experiment/history.py`
**Changes**: `ExperimentRecord` gains `measured_lanes: MeasuredLanes`
(empty by default), written as one `Experiment-Measured-Lane: <task>` line
each after the required three, and read from any number of such lines;
the three required trailers stay required. `PushedAttempt.settings`
passes them on. Attempts of one slug recording different measured lanes
refuse with `MeasuredLanesDisagreeError` (exit 1), naming the attempts:
the harness cannot know which rule applies, so it applies neither.

**File**: `tasks/ci_experiment/design.py`
**Changes**: `ExperimentSettings.measured_lanes: MeasuredLanes`;
`new_slug_command` adds ` --measured-lane <task>` for each.

#### 3. The request and the first push

**File**: `tasks/ci_experiment/push.py`
**Changes**:
- `ExperimentRequest.measured_lanes: tuple[str, ...] = ()`.
- `_settings` compares `"measured lane"` as `MeasuredLanes` values like
  `"os"`, so order and repeats do not matter; a later push that omits the
  flag keeps the recorded lanes, as for every setting.
- `_first_settings` records `MeasuredLanes.of(request.measured_lanes)`.
- `_attempt_of` writes `settings.measured_lanes` into the record.

**File**: `tasks/ci_experiment/commands.py`
**Changes**: `push` gains an iterable `measured_lane` option ("A mise task
the experiment measures (first push only); repeat for several."). Phase 4
adds the re-run wording once the rule exists.

#### 4. Tests first

**Files**: `tests/unit/tasks/ci_experiment/test_measured_lanes.py` (new),
`test_history.py`, `test_vcs.py`, `test_push.py`, `test_design.py`,
`test_commands.py`

- `test_measured_lanes_are_sorted_and_unique`,
  `test_an_unknown_lane_is_refused_naming_the_known_lanes`,
  `test_recorded_lanes_are_read_back_without_checking_the_known_lanes`.
- `test_a_record_round_trips_its_measured_lanes` and
  `test_a_record_without_measured_lanes_reads_as_naming_none`.
- `test_vcs`: an attempt committed with measured lanes reads back with
  them through real jj.
- `test_the_first_push_records_the_measured_lanes_on_every_attempt`.
- `test_a_later_push_naming_another_measured_lane_refuses` — exit 1,
  "measured lane" in the message.
- `test_a_later_push_naming_the_same_lanes_in_another_order_is_accepted`.
- `test_a_later_push_naming_no_measured_lane_keeps_the_recorded_ones`.
- `test_attempts_recording_different_measured_lanes_refuse`.
- `test_an_unknown_measured_lane_refuses_the_first_push`.
- `test_the_new_slug_command_keeps_the_measured_lanes`.
- `test_push_passes_each_measured_lane_to_the_request`.

#### 5. Docs

**File**: `tasks/README.md`
**Changes**: the first-push flags in "The ci-experiment namespace" name
`--measured-lane`: a lane `LANE_RUNNERS` knows, recorded on every attempt
and fixed after the first push. Phase 4 adds what it changes. **Exit
codes** gains the unknown-lane and disagreeing-lanes refusals (exit 1).

### Success Criteria:

#### Automated Verification:

- [x] `mise run test:unit:tasks --filter ci_experiment` passes
- [x] `test_gate_closure.py` passes with `EXPECTED_CLOSURE` unchanged
- [x] `mise run build-system:check` exits 0

#### Manual Verification:

- [x] `mise run ci-experiment:push -- --help` shows `--measured-lane`.

---

## Phase 3: Judging a failed repetition

### Overview

A pure domain module that decides, for every failed repetition of a slug,
whether it is set aside, held until its run completes, or rules the slug
out, and what each set-aside's re-run stands at. It takes plain values
and reads no port. Nothing calls it yet.

### Changes Required:

#### 1. Every failed job of a repetition

**File**: `tasks/ci_experiment/history.py`
**Changes**: today `RepetitionJobs.failed_job` (`history.py:233-238`)
returns only the first failed job and `ReasonedOutcome` holds one
`RepetitionJob`. A refactor first, all tests green, then the change:
`RepetitionJobs.failed_jobs` returns every job of the repetition that
concluded `failure` or `timed_out`, in `plan.os_counts` order. Every
`ReasonedOutcome` stores a non-empty `jobs` tuple (one entry for a
standing other than FAILED, every failed job for FAILED), and `job`
becomes a property returning `jobs[0]`, so `FailedRepetitionError`'s text
is unchanged.

#### 2. The re-run trailer

**File**: `tasks/ci_experiment/history.py`, `tasks/ci_experiment/vcs.py`
**Changes**: a `ReRun` value with its own `as_trailer()` and
`from_trailer(value) -> ReRun | None`, and `ExperimentRecord.re_runs:
tuple[ReRun, ...] = ()`, one line each:
`Experiment-Re-run: rep <repetition> re-runs rep <failed> of run <run-id>`.
A line that does not parse makes the record unreadable (`None`), as a
missing required trailer does, so `_pushed_attempt` raises
`AttemptUnreadableError`. `from_description` stays syntactic: the check
that a `ReRun`'s `repetition` is one of its attempt's repetitions is an
invariant of `PushedAttempt`, which holds both the record and the plan;
it raises `ReRunOutsideItsAttemptError`, which `_pushed_attempt`
translates into `AttemptUnreadableError` naming the marking. The
`push_world` fakes build `PushedAttempt`s too, so they meet the same
check.

```python
@dataclasses.dataclass(frozen=True)
class ReRun:
    repetition: int
    failed_repetition: int
    failed_run_id: int
```

#### 3. The judgement

**File**: `tasks/ci_experiment/failed_repetitions.py` (new)

```python
SET_ASIDES_PER_SLUG = 3


@unique
class RuleOutReason(StrEnum):
    MEASURED_LANE_FAILED = "a measured lane failed"
    MEASURED_LANE_UNPROVEN = (
        "the job's task step does not show a measured lane run to its end "
        "and passed"
    )
    TIMED_OUT = "the job timed out"
    FAILED_OUTSIDE_THE_TASK_STEP = (
        "the job's record does not show it failed in its task step"
    )
    FAILING_TASKS_UNREADABLE = "its log names no failing task"
    FAILING_TEST_UNREADABLE = "a failing task names no failing test"
    ATTRIBUTION_UNREADABLE = "its record does not attribute the failure"
    RECORD_UNREADABLE = (
        "its run's record cannot be read, or does not hold the failed job "
        "as the run's listing reports it"
    )
    CANDIDATE_CHANGES_UNPROVEN = (
        "the candidate's changed code: no record of the sources each task "
        "declares exists, so the failure cannot be shown to lie outside "
        "the candidate's changes"
    )
    A_RE_RUN_FAILED = "it was its repetition's one re-run"
    SET_ASIDES_EXHAUSTED = (
        f"the slug has already set aside {SET_ASIDES_PER_SLUG} "
        "repetitions, a sign of a broader problem"
    )


@dataclasses.dataclass(frozen=True)
class FailedJob:
    job_id: int | None
    name: str
    failing_tasks: tuple[FailingTask, ...]
    reasons: tuple[RuleOutReason, ...]

    @classmethod
    def of(
        cls,
        listed: RepetitionJob,
        record: JobRecord | None,
        measured: MeasuredLanes,
    ) -> FailedJob: ...


@dataclasses.dataclass(frozen=True)
class FailedRepetition:
    arm: Arm
    repetition: int
    run_id: int
    jobs: tuple[FailedJob, ...]
    re_run_of: ReRun | None


@dataclasses.dataclass(frozen=True)
class FailureInFlight:
    arm: Arm
    repetition: int
    run_id: int
    timed_out: bool
    re_run_of: ReRun | None


@dataclasses.dataclass(frozen=True)
class SetAside:
    failed: FailedRepetition
    re_run: ReRunStanding


@dataclasses.dataclass(frozen=True)
class Held:
    failure: FailureInFlight


@dataclasses.dataclass(frozen=True)
class RuledOut:
    failed: FailedRepetition | FailureInFlight
    reasons: tuple[RuleOutReason, ...]
```

- **`FailedJob.of`** judges one job the run's listing reports failed
  against its record and returns every reason met, not just the first:
  `RECORD_UNREADABLE` when there is no record for the job or its
  conclusion differs from the listing's; `TIMED_OUT` for `timed_out`;
  `ATTRIBUTION_UNREADABLE` when `failure` is `None` or `NotReported`;
  `FAILED_OUTSIDE_THE_TASK_STEP` unless the failure's step is `Reported`,
  exactly one of the job's steps has that name, and that step is the
  task step; `FAILING_TASKS_UNREADABLE` when `failing_tasks` is empty;
  `FAILING_TEST_UNREADABLE` when any failing task's `test` is not
  `Reported`, whether it is `None` (a failing task that is not a lane)
  or `NotReported`; `MEASURED_LANE_FAILED` when any failing task is
  measured; `MEASURED_LANE_UNPROVEN` unless every measured lane has a
  `TaskRecord` in the job's task step with outcome `SUCCEEDED` and a
  `Reported` `finished_in_seconds`; `RECORD_UNREADABLE` too when the
  run was re-run on GitHub (its latest run attempt above 1), since the
  listing and the saved record could then describe different attempts
  with the same conclusion. Each reason is a small named rule over
  `(listed, record, measured)`, and the task-step lookup is its own
  tested function. A lane's runner summary is not used
  as evidence: a libtest-family lane cut short after one test binary
  still reports a run. A lane the job never runs has no such record, so
  it is ruled out too. The job ID comes from the record; with no record
  it is `None`.
- **The task step** is the job's last step whose mapped command is
  reported and starts `mise run `. A job with no such step has no task
  step, so every failure of it is outside the task step. A job that runs
  several task steps has only its last treated as the task step, which
  fails closed.
- A `FailedRepetition` is built from the FAILED outcome's `jobs`, one
  `FailedJob` each, so it never has fewer jobs than the listing reports
  failed. Its reasons are its jobs' reasons, plus
  `CANDIDATE_CHANGES_UNPROVEN` in the candidate arm and `A_RE_RUN_FAILED`
  when a `ReRun` of its attempt names it. A run whose whole record cannot
  be read gives every listed job `RECORD_UNREADABLE`.
- A `FailureInFlight` is a failure in a run not yet completed. It is
  ruled out at once when its listing alone shows a reason (timed out,
  candidate, a re-run, or the slug already holding
  `SET_ASIDES_PER_SLUG` set-asides); otherwise it is `Held`.
- **`RepetitionOutcomes`** is a plain lookup, `at(arm, repetition) ->
  OutcomeInRun(standing, run_id | None)`, built from the histories.
- **`ReRunStanding`** is one of `NotYetReRun`, `Pending(repetition,
  run_id | None)` or `Landed(repetition, run_id)`, taken over every
  `ReRun` that names the set-aside: any landed gives `Landed`; else any
  pending gives `Pending`; else `NotYetReRun`. It needs no target, so
  push and `ci-experiment:runs` agree on it. A re-run that failed is
  judged as its own `FailedRepetition` with `A_RE_RUN_FAILED`, naming the
  run it re-ran, so each failure is ruled out once.
- **`SlugFailures.judged(failed, in_flight, re_runs, outcomes)`**, where
  `re_runs` maps each arm to every `ReRun` its attempts record, walks
  failures in
  arm then repetition order, counts set-asides (two failed repetitions of
  one run are two), and gives the 4th
  otherwise eligible failure `SET_ASIDES_EXHAUSTED`. Every set-aside
  counts, re-run or not.
- A `ReRun` whose failed repetition and run match no FAILED outcome of
  its arm raises `UnmatchedReRunError` (exit 1), naming the attempt: a
  marking that marks nothing would leave its set-aside to be re-run
  twice.
- **`SlugFailures.re_runs_for(arm, repetitions: RepetitionRange) ->
  tuple[ReRun, ...]`** pairs the arm's `NotYetReRun` set-asides, in
  repetition order, with the first repetitions of a new range; a
  set-aside left over when the range is shorter stays `NotYetReRun`.
  Push calls it only when it tops up that arm, so a set-aside in an arm
  needing no more repetitions is not re-run until the arm is topped up.
- `SlugFailures.set_asides(arm) -> tuple[SetAside, ...]`,
  `SlugFailures.held -> tuple[Held, ...]`,
  `SlugFailures.ruled_out -> tuple[RuledOut, ...]`, and
  `SlugFailures.none()` for a slug with no failure.
- **`ArmRuns.of(arm, history, failures)`**, pure, gives the run IDs that
  count (completed, at least one landed repetition, no set-aside job),
  the runs holding a set-aside job beside landed repetitions, and the
  set-aside job IDs: every job of each set-aside repetition, on every
  OS, the passing ones included.
- `RepetitionRulesOutTheSlugError(ChangeRequiredError)`: one line per
  ruled-out failure naming attempt, run, repetition, job, each reason,
  and for a failed re-run the run it re-ran; ends with the start-again
  command, as `FailedRepetitionError` does.

#### 4. Tests first

**File**: `tests/unit/tasks/ci_experiment/test_failed_repetitions.py`
(new), building `RepetitionJob`s and `JobRecord`s with the ci_timing
doubles. Each rule-out test asserts the specific reason, so a failure
ruled out by accident through another reason is caught.

- `test_a_failure_outside_every_measured_lane_in_the_baseline_is_set_aside`
- `test_a_failing_measured_lane_rules_the_slug_out`
- `test_a_measured_lane_not_shown_to_pass_rules_the_slug_out` —
  parametrised over a lane cut short with no `Finished in`, a
  libtest-family lane cut short after its first binary (its runner
  summary reported), a lane whose task did not succeed, a lane that
  succeeded only in a step other than the task step, and a lane the job
  never ran.
- `test_a_run_re_run_on_github_rules_the_slug_out`.
- `test_the_saved_real_failure_is_judged` — the phase 1 fixture's job,
  with measured lane `test:integration:release-guard`, gives exactly the
  reasons it gives, pinned. If they are not empty, the relaxation would
  not apply to the flake that motivated it: record that as a new
  Decision Log entry and raise it with the user before phase 4 merges.
- `test_a_repetition_failed_eligibly_on_one_os_and_in_a_measured_lane_on_another_rules_the_slug_out`
  — in both orders of the OSes.
- `test_a_timed_out_job_rules_the_slug_out`
- `test_a_failure_in_the_speed_probe_step_rules_the_slug_out` and
  `..._in_a_set_up_task_step_...` (`deps:install:nightly` before the
  task step)
- `test_a_record_that_cannot_place_the_failure_in_the_task_step_rules_the_slug_out`
  — parametrised over a `NotReported` step, a job with no reported
  `mise run` command, and a step name held by two steps.
- `test_a_failed_job_missing_from_its_record_rules_the_slug_out`
- `test_a_record_whose_job_did_not_fail_rules_the_slug_out`
- `test_a_failure_with_no_attribution_rules_the_slug_out` — parametrised
  over `None` and `NotReported`.
- `test_a_failure_naming_no_failing_task_rules_the_slug_out`
- `test_a_failing_task_naming_no_failing_test_rules_the_slug_out` —
  parametrised over `None` (a failing build task) and `NotReported` (a
  lane naming no test).
- `test_an_unreadable_record_rules_the_slug_out`
- `test_any_candidate_failure_rules_the_slug_out_under_the_changed_code_rule`
- `test_every_reason_a_failure_meets_is_named`
- `test_two_failing_tasks_are_both_kept_with_their_tests`
- `test_a_failure_of_a_re_run_rules_the_slug_out_naming_both_runs`
- `test_a_re_run_that_did_not_land_leaves_the_set_aside_not_yet_re_run`
- `test_a_pending_re_run_is_pending`
- `test_the_standing_is_taken_over_every_re_run_naming_the_set_aside` —
  parametrised: cancelled then pending is `Pending`, cancelled then
  landed is `Landed`, cancelled then failed rules out once.
- `test_re_runs_pair_set_asides_with_the_first_new_repetitions_in_order`
  and `test_a_set_aside_beyond_the_new_range_is_left_not_yet_re_run`
- `test_a_re_run_marking_no_failed_repetition_refuses`
- `test_two_failed_repetitions_of_one_run_are_two_set_asides`
- `test_arm_runs_list_the_runs_that_count_and_the_runs_holding_a_set_aside`
  and `test_set_aside_job_ids_include_the_passing_jobs_of_the_repetition`
- `test_set_asides_up_to_the_limit_are_kept` — parametrised over the 1st,
  2nd and 3rd eligible failure.
- `test_the_fourth_eligible_failure_rules_the_slug_out`
- `test_a_set_aside_never_re_run_counts_toward_the_cap`
- `test_a_repetition_failed_on_two_oses_is_one_set_aside`
- `test_a_failure_in_flight_is_held` and
  `test_a_failure_in_flight_that_its_listing_rules_out_is_ruled_out_at_once`
  — parametrised over timed out, candidate, a re-run and the cap reached.
- `test_history`: `test_a_failed_outcome_carries_every_failed_job`,
  `test_the_failed_repetition_refusal_still_names_the_first_failed_job`,
  `test_a_record_round_trips_its_re_runs`,
  `test_an_unparseable_re_run_line_makes_the_record_unreadable`.
- `test_history`: `test_a_pushed_attempt_with_a_re_run_outside_its_repetitions_is_refused`;
  `test_vcs`: `test_a_re_run_naming_a_repetition_outside_its_attempt_is_unreadable`.

### Success Criteria:

#### Automated Verification:

- [x] `mise run test:unit:tasks --filter "test_failed_repetitions or
  test_history or test_vcs"` passes
- [x] `test_gate_closure.py` passes with `EXPECTED_CLOSURE` unchanged
- [x] `mise run build-system:check` exits 0

#### Manual Verification:

- [x] None; nothing calls the module yet.

---

## Phase 4: Push sets aside and re-runs

### Overview

Let every task of a repetition job run to its end, then wire the
judgement into `ci-experiment:push` through the failure policy. Slugs
without measured lanes get `RefuseEveryFailure`, which calls
`require_no_failed_repetition` at both call sites as today.

### Changes Required:

#### 1. Repetition jobs run every task to its end

Phase 1 found that in both real flakes mise stopped
`test:integration:release-guard` mid-test when the outside-lane lane
failed, so D13 would set aside neither. The user decided (D21) that
experiment repetition jobs, and only they, run their tasks with mise's
`--continue-on-error`. It lands first in this phase: the judgement it
serves lands in the same phase, and like every change under
`tasks/ci_experiment/` it reaches a slug only through the slug's harness.

**Where the repetition job's command lives.** Nowhere in the harness as
text: `experiment_workflow` (`tasks/ci_experiment/generator.py`) builds the
repetition job from the arm's own `main.yml` job through a chain of
`Rewrite`s (`keep_only_job`, `run_unconditionally_and_required_to_pass`,
`repeat_over`, …), so the task step is the arm's `run: mise run <task>`
copied as is (for `test-integration`, `mise run test:integration` in the
step `Run integration tests`). `main.yml` stays untouched; the generator
alone changes.

**File**: `tasks/ci_experiment/generator.py`
**Changes**:
- A new rewrite, `continuing_past_a_failed_task`, added to
  `experiment_workflow`'s chain. It rewrites each **task step** of the
  job, a step whose `run` is one `mise run <task…>` line other than the
  CPU count report (`REPORT_CPU_COUNTS`) and the speed probe
  (`PROBE_RUNNER_SPEED`), to `mise run --continue-on-error <task…>`. A
  set-up task such as `deps:install:nightly` is a task step too: the flag
  changes nothing for a single task. Multi-line `run:` scripts and action
  steps are left as they are. `_require_testable` keeps checking the
  arm's pipeline before the rewrites, so the report and probe checks are
  unchanged.

**File**: `tasks/ci_experiment/history.py`, `tasks/ci_experiment/push.py`
**Changes**: `PushedAttempt` knows, from its pushed workflow as it knows
its cache policy, whether its repetition job continues past a failed
task. Push refuses to push a new attempt that would continue past a
failed task for a slug whose earlier attempts stop at the first, with
`BegunStoppingAtTheFirstFailedTaskError` (exit 1): "the slug <slug> was
begun from a harness whose repetition jobs stop at the first failed task,
so finish it from a workspace at its base or start a new slug", as
`RunnerSpeedNotProbedError.begun_before_the_probe` does for the probe
(D22). Only the gate closure must match the base
(`_require_the_running_gate`); the generator is the pushing workspace's,
so without this refusal a slug pushed from a newer workspace could mix
job definitions across its attempts.

**Effects** (each stated in the README's **Failed repetitions**):
- **The job's conclusion.** mise still exits non-zero when any task
  fails (checked against mise 2026.10.8: it prints `ERROR 1 task(s)
  failed:`, then `[<task>] exited with status 1` and `[<task>] ERROR task
  failed`, and exits 1), so the task step fails and the job concludes
  `failure` exactly as today; only the tasks that would have been stopped
  run on, each printing its `Finished in` line. A failed repetition still
  rules out a slug naming no measured lane. A failed job now runs longer
  (every lane to its end), within the job's timeout; a job that then
  overruns its timeout concludes `timed_out`, which stays fatal (D1).
- **Comparability.** In a job where no task fails,
  `--continue-on-error` changes nothing, so a landed repetition's figures
  are those it would have had without it. Both arms of a slug are
  generated by one generator with the same rewrite, so they share one job
  definition, and D22 keeps every attempt of a slug on one definition. A
  failed run's figures are never used, so the longer failed jobs reach no
  figure.
- **The gate's "gate modules must match the base" rule.** The change is
  in `generator.py` and `history.py`, outside `gate_closure`, so
  `EXPECTED_CLOSURE` stays byte for byte and `_require_the_running_gate`
  is unaffected. `_require_the_gate_untouched` keeps every attempt's
  `tasks/ci_experiment/` equal to its base's, attempts are pushed from a
  workspace at the slug's base, and D22 refuses the rest, so a slug gets
  the flag exactly when its base includes this phase. Slugs begun before
  it never get it: PP-1022's `release-guard-canary-macos` and
  `release-guard-canary-macos-2`, every `e1-release-guard-*` slug,
  `speed-calibration-ubuntu-1` and `-2`, and the `aa3-*` slugs in the
  ledger. PP-1022's next macOS slug gets it by starting from a base that
  holds phase 4, which D20 already requires.
- **Reading the log.** `tasks_mise_reported_failing` already treats both
  the `exited with status` and the `ERROR task failed` lines as failure
  lines and keeps each task once; the lane that ran on prints its own
  `Finished in`, which D13 reads. D8's task step (the last step whose
  command starts `mise run `) is unchanged by the flag.

**Tests first**:
- `tests/unit/tasks/ci_experiment/test_generator.py`:
  `test_the_repetition_job_runs_its_tasks_past_a_failed_task` (the
  generated `test-integration` job's task step is
  `mise run --continue-on-error test:integration`),
  `test_every_task_step_of_a_job_continues_past_a_failed_task` (a job
  with a set-up task step and two task steps),
  `test_the_cpu_count_report_and_speed_probe_are_left_as_they_are` and
  `test_a_multi_line_run_step_is_left_as_it_is`.
- `tests/unit/tasks/test_continue_on_error_workflow.py` (new, beside
  `test_runner_speed_probe_workflow.py`, reading the real workflows):
  `test_no_pr_or_main_job_continues_past_a_failed_task` (no step of
  `main.yml` or `runtime-pin-guard.yml` passes `--continue-on-error` or
  `-c` to `mise run`) and
  `test_the_experiment_built_from_main_continues_past_a_failed_task` (the
  `test-integration` repetition job generated from the real `main.yml`
  does).
- `test_push.py`:
  `test_a_slug_begun_stopping_at_the_first_failed_task_is_refused_from_a_newer_harness`
  (exit 1, naming finishing from a workspace at its base) and
  `test_a_slug_begun_continuing_past_a_failed_task_is_pushed_as_it_began`.
- `tests/unit/tasks/shared/ci_timing/test_failures.py`:
  `test_a_log_of_tasks_run_past_a_failure_names_the_failing_task_once`
  and `test_a_lane_run_past_another_lanes_failure_finishes` (a log in the
  shape mise prints with `--continue-on-error`: the other lane's
  `TaskRecord` is `SUCCEEDED` with a reported `finished_in_seconds`).
- `test_failed_repetitions.py`:
  `test_a_flake_beside_a_measured_lane_run_to_its_end_is_set_aside`, from
  that log's record.

#### 2. Rename the record port

**Files**: `tasks/ci_experiment/speed_records.py` (renamed
`repetition_records.py`), `speed_class_counts.py`, `push.py`,
`commands.py`, `tests/unit/tasks/ci_experiment/push_world.py`
**Changes**: a refactor first, all tests green: `RepetitionSpeeds` becomes
`RepetitionRecords`, `SpeedRecords` becomes `RepetitionRecordReader`,
`live_speed_records` becomes `live_repetition_records`,
`SpeedRecordsUnreachableError` and `SpeedRecordsUnreadableError` become
`RepetitionRecordsUnreachableError` and `RepetitionRecordsUnreadableError`,
`ExperimentPorts.repetition_speeds` becomes `repetition_records`, and the
two error messages say "the records of run N" rather than "the runner
speeds of run N". `RepetitionOnOs` and the `RepetitionRecords` protocol
move out of `speed_class_counts.py` into `repetition_records.py`, which
`speed_class_counts` then imports. In `test_gate_closure.py`, only the
set of modules asserted to be outside the gate changes: `speed_records`
becomes `repetition_records`, and the three new modules join it;
`EXPECTED_CLOSURE` stays byte for byte. The port now serves failures as
well as speeds.

#### 3. Gathering failed repetitions

**File**: `tasks/ci_experiment/failed_repetition_records.py` (new)
**Changes**: `failed_repetitions_of(histories, records, measured)` turns
every FAILED outcome into a `FailedRepetition` or a `FailureInFlight`. For
a completed run it reads the run's `JobRecord`s through
`RepetitionRecords.repetition_jobs` (each run read once; the saved copy
serves later reads) and builds one `FailedJob.of` per job the history's
listing reports failed; a `RepetitionRecordsUnreadableError` gives each
`RECORD_UNREADABLE`; `RepetitionRecordsUnreachableError` still exits 75.
For a run still in flight it builds a `FailureInFlight` from the listing
alone. `judge_slug(histories, records, measured) -> SlugFailures` is the
one entry point push and `ci-experiment:runs` share.

**`FailedRepetitionPolicy`** lives here too, chosen once from the
settings by `failed_repetition_policy(measured)`, with one interface:

- `before_pushing(histories, records, start_again) -> SlugFailures`:
  `RefuseEveryFailure` calls `require_no_failed_repetition` and returns
  `SlugFailures.none()`, reading no record;
  `SetAsideOutsideMeasuredLanes(measured)` calls `judge_slug` and raises
  `RepetitionRulesOutTheSlugError` for any ruled-out failure.
- `after_waiting(histories, start_again) -> None`: `RefuseEveryFailure`
  calls `require_no_failed_repetition`; the other does nothing, leaving
  judgement to the next `before_pushing`.
- `reported(histories, records) -> SlugFailures`, which returns
  ruled-out failures instead of raising them: `SlugFailures.none()` and
  no record read for `RefuseEveryFailure`; `judge_slug` for the other.
  An unreachable record still exits 75, and an unmatched marking or
  disagreeing measured lanes still refuse with exit 1.

#### 4. The push step

**File**: `tasks/ci_experiment/push.py`
**Changes**:
- A new step, `_judged_failures(histories, settings, start_again,
  ports, progress) -> SlugFailures`, calls the policy's
  `before_pushing` and reports each set-aside newly seen by this command
  and each held failure ("rep N failed in run R, still in progress;
  judged once the run completes"). `_push_step` calls it where it calls
  `require_no_failed_repetition` today, then waits or tops up.
- `_await_and_judge` calls the policy's `after_waiting`.
- `PushedSingleRepetitions` and `AwaitingRuns` carry the policy, not the
  raw lanes.
- `_attempt_of` receives the `ReRun`s that `SlugFailures.re_runs_for`
  gives for the arm and the new range, and writes them into the record.
  Single-repetition attempts carry at most one.
- A dry run with a held failure reports the hold and that a real push
  waits for the run before topping up; it lists no attempt for an arm
  holding a held failure, and the other arm's top-up is unchanged.
- `WouldPush` gains a `re_runs` property derived from its attempts'
  records; the dry run lists each ("would re-run baseline rep 3 of run R
  as rep 12") and exits 0.
- `push_experiment` keeps a `SetAsidesReported` value beside the
  cancellation and landing streaks so each set-aside is reported once per
  command. A set-aside repetition lands none, so it counts toward the
  landing streak exactly as a failed attempt does today.

**File**: `tasks/ci_experiment/commands.py`
**Changes**: `push_with` prints the dry run's re-runs, each set-aside and
each held failure; `_live_ports` builds the renamed port; the
`--measured-lane` help gains "a failure outside every measured lane may
be re-run once".

#### 5. Tests first

**Files**: `tests/unit/tasks/ci_experiment/test_push.py`,
`test_failed_repetition_records.py` (new), `push_world.py` (one helper,
`world.fail(arm, repetition, os=..., conclusion=..., step=..., tasks=...)`,
declares a repetition's failure once and feeds both the fake GitHub job
conclusion and the fake record reader's `JobRecord`).

- `test_a_failure_outside_the_measured_lane_is_re_run_once` — baseline rep
  3 fails in `test:integration:design-automation` with a failing test; the
  push pushes one attempt carrying `Experiment-Re-run: rep <n> re-runs rep
  3 of run <id>` and prints baseline, rep 3, run and job, task and test,
  and the new repetition.
- `test_a_push_waiting_on_the_run_re_runs_once_it_completes`.
- `test_a_push_waiting_on_a_run_that_must_rule_the_slug_out_stops_with_exit_1`
  — parametrised over a failing measured lane, a timeout, a candidate
  failure and a failed re-run: exit 1, the named reason, and no attempt
  pushed after the run completes.
- `test_a_dry_run_lists_the_re_run_and_exits_0`.
- `test_a_dry_run_with_a_held_failure_reports_the_hold` — and the other
  arm's top-up is unchanged.
- `test_a_slug_naming_no_measured_lane_refuses_as_today` — parametrised
  over the existing failed-repetition tests' scenarios, asserting the fake
  reader fetched no record.
- `test_a_failing_measured_lane_refuses_and_pushes_nothing`.
- `test_a_timed_out_job_or_a_probe_failure_refuses_naming_the_reason`.
- `test_any_candidate_failure_refuses_naming_the_changed_code_rule`.
- `test_a_failed_re_run_refuses_naming_both_runs`.
- `test_a_cancelled_re_run_is_pushed_again_and_its_failure_refuses` — and
  while the second re-run is pending, no further attempt is pushed.
- `test_two_owed_set_asides_mark_two_new_repetitions_in_order` and
  `test_a_set_aside_beyond_the_new_range_stays_owed`.
- `test_an_eligible_ubuntu_failure_sets_aside_the_passing_macos_job_too` —
  the re-run is pushed on both OSes and the macOS job lands in no class.
- `test_the_set_aside_repetition_takes_no_room_under_the_cap` — an arm one
  landed repetition short of its cap: the re-run lands and the next push
  reports the cap reached.
- `test_a_fourth_eligible_failure_refuses_the_slug` — naming the limit of
  3, and ending with the start-again command carrying each
  `--measured-lane`.
- `test_a_set_aside_is_reported_once_per_command` — the loop runs two
  steps after the set-aside and prints its line once.
- `test_the_policy_for_a_slug_naming_no_measured_lane_refuses_every_failure_and_reads_no_record`.
- `test_an_eligible_failure_in_an_arm_that_met_its_target_is_reported_and_not_re_run`.
- `test_a_failure_in_a_run_in_flight_is_held_until_the_run_completes`.
- `test_a_candidate_failure_in_a_run_in_flight_refuses_at_once`.
- `test_a_run_whose_record_cannot_be_read_rules_the_slug_out`.
- `test_an_unreachable_record_of_a_failed_run_waits_with_exit_75`.
- `test_set_aside_attempts_count_toward_the_landing_streak`.
- `test_failed_repetition_records.py`: each policy operation for each
  policy (`after_waiting` does nothing for `SetAsideOutsideMeasuredLanes`;
  `reported` returns a ruled-out failure without raising); an unreadable
  record of a two-OS run gives every listed job `RECORD_UNREADABLE`;
  `judge_slug` on a run in flight holds its failure; two failed
  repetitions of one run read the run once.

#### 6. Docs

**File**: `tasks/README.md`
**Changes**: rewrite **Failed repetitions** with: the measured lanes; that
repetition jobs, unlike PR and `main` CI, run their task steps with
`mise run --continue-on-error`, and its effects on the job's conclusion,
comparability and slugs begun without it (D21, D22); one
re-run per repetition; the eligibility conditions; the rule-out cases
(measured lane failed or not shown to pass, timeout, any step but the
task step, an unreadable record, attribution, tasks or tests, a re-run's
failure, any candidate failure, a 4th set-aside); held failures and when
a failure in flight is ruled out at once; that a set-aside job lands in
no class and takes no place toward the target, and is re-run only when
its arm is topped up; that its figures are used in no figure the harness
or `measure:compare-ci` reports. This section holds the one rule for a
run that holds a set-aside job alongside landed repetitions (only on
ubuntu-only slugs): `measure:compare-ci` reads every job of each run it
is given, so until PP-1085 lands such a run is not given to it and is
not recorded under **Run IDs per arm**, and its landed repetitions are
left out of the comparison (if PP-1085 has already merged, say to pass
its job with `--set-aside` instead). Also the start-again command
carrying the measured lanes, and that `--measured-lane` changes the rule
only from this phase on. Add the new refusals to **Exit codes** (exit
1). Qualify every other sentence stating the old rule as "a failure that
rules the slug out (see **Failed repetitions**)": the push bullet's "a
failed one refuses" and "unless a repetition failed", the
single-repetitions section's "It also stops for good on a failed
repetition", **Exit codes**' "a failed repetition", and the `push`
docstring. Extend **API requests**: for a slug with measured lanes, a
push also reads each completed run holding a failed repetition, about
four requests per uncached run, A/A slugs included.

### Success Criteria:

#### Automated Verification:

- [x] `mise run test:unit:tasks --filter ci_experiment` passes
- [x] `test_gate_closure.py` passes with `EXPECTED_CLOSURE` unchanged
- [x] `mise run check` exits 0

#### Manual Verification:

- [ ] A pushed repetition job's log shows `mise run --continue-on-error`
  in its task step, and a `main` run's does not.
- [ ] After merge, PP-1022's next macOS slug, pushed with
  `--measured-lane test:integration:release-guard`, re-runs a
  design-automation or entrypoint flake once and reports it.

---

## Phase 5: `ci-experiment:runs` reports set-asides and the runs that count

### Overview

`ci-experiment:runs` shows every set-aside and lists, per arm, the run IDs
that count and the set-aside job IDs. A slug naming no measured lane
prints exactly what it prints today and reads no record.

### Changes Required:

**File**: `tasks/ci_experiment/commands.py`
**Changes**:
- `runs_with` takes `repetition_records` and gets `SlugFailures` from
  `failed_repetition_policy(settings.measured_lanes).reported(histories,
  records)`, so a ruled-out failure is printed, not raised.
- Each set-aside prints as `set aside: <arm> rep <n>, run <id> job <job-id>
  (<job name>): <task> (<test>)[, <task> (<test>)…]; re-run: not yet
  pushed | rep <m> pending | rep <m> in run <id>`.
- Each held failure prints as `held: <arm> rep <n> failed in run <id>,
  still in progress; judged once the run completes`.
- Per arm, for a slug with measured lanes only: `<arm> runs that count:
  <ids>`, the completed runs with at least one landed repetition and no
  set-aside job, so a run whose only repetition was set aside is left
  out; `<arm> runs holding a set-aside job (not given to
  measure:compare-ci; see Failed repetitions): <id> (jobs <job-ids>)…`,
  only when there is one; and `<arm> set-aside jobs: <job-ids>`. All come
  from `ArmRuns`, not from the command.
- A ruled-out failure, an unreadable record included, prints as push
  would refuse it, with `PUSH_REFUSES_A_FAILED_SLUG`; an unreachable
  record exits 75, as other reads do.
- `PUSH_REFUSES_A_FAILED_SLUG` prints only when a failure rules the slug
  out; for a slug with no measured lanes that is any failure, as today.
- The `runs` docstring names the extra record reads.

**Tests first** (`tests/unit/tasks/ci_experiment/test_commands.py`):

- `test_runs_shows_a_re_run_against_the_failed_run_with_every_field`.
- `test_runs_counts_the_re_run_and_not_the_set_aside_job`.
- `test_runs_leaves_out_of_the_runs_that_count_a_run_holding_only_a_set_aside`.
- `test_runs_lists_a_run_holding_a_set_aside_job_apart_from_the_runs_that_count`.
- `test_runs_shows_each_re_run_standing` — parametrised over not yet
  pushed, pending and landed.
- `test_runs_reports_a_held_failure`.
- `test_runs_for_an_unreadable_record_says_push_refuses`.
- `test_runs_waits_with_exit_75_for_an_unreachable_record`.
- `test_runs_refuses_an_unmatched_re_run_marking`.
- `test_runs_lists_a_run_with_two_set_aside_repetitions_once`.
- `test_runs_lists_the_set_aside_job_ids_of_each_arm`.
- `test_runs_reports_two_failing_tasks_and_their_tests`.
- `test_runs_says_push_refuses_only_when_a_failure_rules_the_slug_out`.
- `test_runs_for_a_slug_naming_no_measured_lane_prints_as_today` — the
  exact output of today's failed-slug scenario, with no record fetched.

**File**: `tasks/README.md`
**Changes**: the `ci-experiment:runs` bullet and its request costs, and
the line of runs holding a set-aside job, pointing to **Failed
repetitions**.

### Success Criteria:

#### Automated Verification:

- [x] `mise run test:unit:tasks --filter test_commands` passes
- [x] `mise run check` exits 0

#### Manual Verification:

- [ ] `mise run ci-experiment:runs -- --slug release-guard-canary-macos`
  prints as before (no measured lanes).

---

## Phase 6: The ledger and PP-1014's decision rule

### Overview

The ledger records each Iteration's re-runs, and the written rules agree.
Historical entries are not rewritten beyond gaining a **Re-runs** line.

### Changes Required:

**File**: `tests/unit/tasks/test_experiment_ledger.py` (tests first)
- `FIELDS_BY_KIND["Iteration"]` gains `"Re-runs"` after
  `"Run IDs per arm"`.
- `test_an_iteration_records_each_re_run_or_none` — the field's
  placeholder names arm, failed repetition, failed run and job, failing
  tasks and tests, the re-run's repetition and run, and `none`.
- `test_run_ids_per_arm_are_the_runs_that_count` — the **Run IDs per
  arm** placeholder names the runs that count as `ci-experiment:runs`
  lists them, and says a set-aside run belongs under **Re-runs** only.
- `test_every_iteration_records_its_re_runs` — every entry under
  **Iterations** carries a **Re-runs** field. It checks only that field,
  so entries that predate other template fields are left as written.
- `test_the_opening_paragraph_states_the_re_run_rule` — the introduction
  names one re-run per repetition, the measured lane, the limit of 3,
  that every candidate failure and every timeout or set-up failure still
  rules a slug out, that a set-aside job's figures are used in no figure
  the harness or `measure:compare-ci` reports, and points to the README's
  **Failed repetitions**.

**File**: `meta/measurements/PP-1014-experiment-ledger.md`
- The Iteration template gains:
  `- **Re-runs**: <for each repetition set aside and re-run: arm, failed
  repetition, failed run and job, each failing task with its failing test,
  and the re-run's repetition and run, and any landed repetitions of that
  run left out of the comparison; or none>`.
- The **Run IDs per arm** field line gains the placeholder `<the runs
  with a landed repetition; for a slug with measured lanes, the runs that
  count as ci-experiment:runs lists them, a run holding a set-aside job
  going under Re-runs only>`; its `baseline:` and `candidate:`
  sub-bullets stay.
- Every existing Iteration entry gains `- **Re-runs**: none`.
- The introduction states, briefly: one re-run per repetition; that only
  a baseline failure wholly outside the slug's measured lanes, in its
  task step, with each failing task's test named, is eligible; the limit
  of 3; that every candidate failure, timeout, set-up or probe failure and
  a re-run's failure rules the slug out; that a set-aside job's figures
  are used in no figure the harness or `measure:compare-ci` reports; and
  points to the README's **Failed repetitions** for the full rule,
  including what to do with a run holding a set-aside job.

**File**: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- The **Decision rule** gains: "A repetition job the harness set aside
  for its one re-run, because it failed in a baseline run only on tests
  outside the slug's measured lanes, in its task step, with a failing
  test named for each failing task and each measured lane shown to have
  passed, is not one of an arm's repetitions. At most 3
  repetitions of a slug are set aside; every candidate failure, timeout,
  set-up or probe failure, failing measured lane, unreadable failing task
  or test, and a re-run's failure still rules the slug out. A set-aside
  job's figures are used in no figure the harness or
  `measure:compare-ci` reports. The README's **Failed repetitions**
  states the full rule." Then sync PP-1014 to Linear (`accelerator work
  sync --push-only --preview --target PP-1014`, then apply).

### Success Criteria:

#### Automated Verification:

- [x] `mise run test:unit:tasks --filter test_experiment_ledger` passes
- [x] Bare `mise run` exits 0

#### Manual Verification:

- [ ] The ledger reads coherently; PP-1014 on Linear shows the sentences.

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
- `test_a_saved_real_failure_names_its_failing_tasks` (phase 1) and
  `test_the_saved_real_failure_is_judged` (phase 3) read and judge a
  saved copy of a real PP-1022 failure.
- `test_gate_closure.py` proves the closure untouched: `EXPECTED_CLOSURE`
  does not change.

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
lane and no re-run, so in-flight slugs keep today's rule. An attempt is
pushed only from a workspace whose `tasks/ci_experiment/` matches its
base's, so attempts of one slug are written by one version of the
harness; a slug whose attempts nonetheless record different measured
lanes refuses. A checkout from before phase 4 that reads a slug with
measured lanes ignores the trailer and refuses on any failure, as today.
Saved run copies rebuild at record version 3; no saved record is read.

## Progress

### Phase 1 (2026-12-28)

- The record names every failing task with its first failing test
  (`FailingTask`, `FailureAttribution.failing_tasks`) at `schema_version` 3.
  The saved copy is
  `tests/unit/tasks/fixtures/ci-timing/copies/experiment-failed-repetition`:
  run 52134378830, keeping only the failed job 161208653022 and, of its
  log, every line outside lane output plus the lines of
  `test:integration:design-automation` and
  `test:integration:release-guard` and every task's start, finish and
  failure lines. Its record agrees with the untrimmed copy's on the job's
  steps, conclusion, failure and both tasks' and the release-guard lane's
  records.

#### Would the two real failures be set aside? No: neither

Both real PP-1022 failures were read from their full job logs (read only)
and through `measure:ci-run` into saved copies, and judged against the
rules of phase 3 with measured lane `test:integration:release-guard`:

| Run / job | Failing task (first test) | release-guard in the task step | Set aside? |
|---|---|---|---|
| 52134378830 / 161208653022 | `test:integration:design-automation` (`a click that navigates to an internal host is refused`) | `TaskRecord` outcome `succeeded`, `finished_in_seconds` not reported (no `Finished in` line); lane `LANE_DID_NOT_FINISH` | No: `MEASURED_LANE_UNPROVEN` |
| 52111435318 / 161135326512 | `test:integration:entrypoint` (`test_concurrent_cold_cache_slow_downloader_all_succeed`) | the same | No: `MEASURED_LANE_UNPROVEN` |

In both jobs mise did **not** let `test:integration:release-guard` finish
when the other lane failed. The lane printed its 16 collected items, then
nothing until the instant mise stopped the run, when it flushed the
unfinished line naming its first test
(`test_a_release_binary_built_with_test_loopback_is_rejected[accelerator]`,
no `PASSED`): that first test was still running 5 min 15 s (161208653022)
and 8 min 1 s (161135326512) after collection, and the only `Finished in`
after it is mise's own total for `mise run test:integration` (323.00 s and
489.41 s, matching the step). Each job meets every other rule: it failed
in its task step (`Run integration tests`, the job's last `mise run`
step), it names one failing task with a reported failing test, and the
failing task is not measured. So the only reason each is ruled out is
D13's cost, met in full: the measured lane runs longer than the
outside-lane lanes that flake, so mise stops it before it finishes on
every such flake. Note too that the record gives a task mise stopped the
outcome `succeeded`; only the missing `Finished in` time shows it did not
finish, which D13's rule already requires.

As the rules stood, phase 4 would have set aside neither flake that
motivated the work. The user decided on 2026-12-28 (below, and D21).

mise's own `--continue-on-error` (`mise run -c`) runs every task to its
end despite a failure; it is one way the measured lane could be let
finish, if the user chooses to change the rule or the repetition job.

#### With `--continue-on-error` (the user's decision of 2026-12-28): eligible if release-guard passes

The user chose that experiment repetition jobs run their tasks with
`--continue-on-error` (D21, phase 4 change 1); D13 is unchanged. Judging
the two flakes again as they would run under it, with measured lane
`test:integration:release-guard`:

- Each job still fails in its task step: `Run integration tests`, whose
  command becomes `mise run --continue-on-error test:integration`, is
  still the job's last step starting `mise run ` (D8), and mise still
  exits 1, so the job concludes `failure`, not `timed_out`.
- Each still names exactly one failing task, outside the measured lane,
  with a reported failing test: `test:integration:design-automation`
  (`a click that navigates to an internal host is refused`) and
  `test:integration:entrypoint`
  (`test_concurrent_cold_cache_slow_downloader_all_succeed`). Both are
  in the baseline arm, neither was a re-run, and the slug would hold
  fewer than 3 set-asides.
- release-guard would no longer be stopped, so the one reason each met,
  `MEASURED_LANE_UNPROVEN`, now turns on how the lane itself ends: if it
  passes and prints its `Finished in` line, its `TaskRecord` is
  `SUCCEEDED` with a reported time, and each flake **would be set
  aside** and re-run once. If release-guard itself fails, the job meets
  `MEASURED_LANE_FAILED`; if the lane runs the job past its timeout, the
  job concludes `timed_out` (`TIMED_OUT`); either rules the slug out, as
  it should.

The saved copies cannot show which: their release-guard was cut off
after 5 min 15 s and 8 min 1 s, part way through its first test, so they
hold no evidence of how it would have ended. Phase 4's
`test_a_flake_beside_a_measured_lane_run_to_its_end_is_set_aside` pins
the eligible case from a log in the `--continue-on-error` shape, and
`test_the_saved_real_failure_is_judged` (phase 3) keeps pinning the
saved, cut-off copy as `MEASURED_LANE_UNPROVEN`, still the right verdict
for a log in which the measured lane did not finish.

#### Checks

- Red: the new `test_failures` and `test_record` tests failed to import
  `FailingTask`; once the model existed, the golden
  `test_the_text_matches_the_committed_example_key_for_key` and the three
  `layout-v1` read-backs failed on `schema_version`, and the existing
  direct `FailureAttribution` constructions failed for want of
  `failing_tasks`. Green after `attribute_failure` built `failing_tasks`,
  the constructions named theirs, and the four goldens were regenerated
  (each diff only `schema_version` 2 to 3: none of them holds a failed
  job). `task` and `test` were then refactored to be read from the first
  `FailingTask`.
- `mise run test:unit:tasks --filter "ci_experiment or ci_timing or
  experiment_ledger or measure"` passes; `mise run build-system:check`,
  `mise run fix` and `mise run check` exit 0.
- `mise run measure:ci-run -- <run> --offline` for 52134378830 and
  52111435318 writes records at `schema_version` 3 whose failed job names
  its `failing_tasks`.
- Bare `mise run` exits 1 on `test:unit:cli` only, from three tests
  resolving `localhost` through hickory
  (`fetch_web::localhost_is_rejected_on_the_address_the_real_resolver_answers`,
  `host_resolver::localhost_resolves_to_a_loopback_address_carrying_the_port`,
  `host_resolver::a_resolved_address_can_then_be_fetched_from_in_the_same_process`):
  an environment failure that PR #355, still open, fixes. `mise run -c`
  shows every other task green, and `test:unit:cli` passes all 9183 other
  tests with those excluded.

### Phase 2 (2026-12-28)

- `MeasuredLanes` (`tasks/ci_experiment/measured_lanes.py`) is the
  setting; `ExperimentRecord` writes and reads one
  `Experiment-Measured-Lane` trailer per lane; `ExperimentSettings`
  carries the lanes into `new_slug_command`; push records them at the
  first push and compares them as the `"measured lane"` setting after it;
  `settings_recorded_by` (`history.py`) refuses attempts that disagree
  (`MeasuredLanesDisagreeError`). The README names `--measured-lane` and
  both refusals. No failure handling changed. The disagreement is tested
  both on `settings_recorded_by` (`test_history.py`) and end to end
  (`test_push.py`).
- Red then green, one concept per commit: the `MeasuredLanes` tests
  failed to import the module; the record tests failed on the missing
  trailer and field; the design tests on the missing setting; the
  `settings_recorded_by` tests on the missing function; five of the new
  push tests failed (no `measured_lanes` on the request, lanes not kept,
  a conflicting lane not refused, disagreeing attempts not refused); the
  command tests on the missing option. The `test_vcs` real-jj round
  trip and `test_the_measured_lanes_are_outside_the_gate` were added
  once their code was green, as pins.
- `mise run test:unit:tasks --filter ci_experiment` passes (1459);
  `test_gate_closure.py` passes with `EXPECTED_CLOSURE` unchanged;
  `mise run build-system:check`, `mise run fix` and `mise run check` exit
  0; `mise run ci-experiment:push -- --help` shows `--measured-lane`.
- Bare `mise run` exits 1 on `test:unit:cli` only, from the hickory
  `localhost` tests that PR #355, still open, fixes (environment).
  `mise run -c` shows every other task green, and `test:unit:cli` passes
  all 9187 other tests with the three excluded.

### Phase 3 (2026-12-28)

- `tasks/ci_experiment/failed_repetitions.py` is the pure judgement:
  `FailedJob.of` judges one failed job against every rule (each a named
  function over the listed job, its `RecordedJob` and the measured
  lanes, D24), `task_step_of` finds the task step (D8),
  `FailedRepetition` and `FailureInFlight` add the candidate and re-run
  reasons, `SlugFailures.judged` sets aside, holds or rules out every
  failure in arm then repetition order under the cap (D2, D29), takes
  each set-aside's `ReRunStanding` over every marking naming it, and
  refuses an unmatched marking (`UnmatchedReRunError`, D28);
  `re_runs_for` pairs owed set-asides with a new range (D18); `ArmRuns`
  lists the runs that count apart from those holding a set-aside (D19);
  `RepetitionRulesOutTheSlugError` names every ruled-out failure. Nothing
  calls it yet, and it is outside the gate
  (`test_the_judgement_of_failed_repetitions_is_outside_the_gate`).
- `history.py`: `ReasonedOutcome` holds every job (`jobs`, with `job` its
  first) and a FAILED outcome every failed job in the plan's OS order;
  `ReRun` reads and writes the `Experiment-Re-run` trailer, an
  unparseable one leaving the record unreadable; `PushedAttempt` refuses
  a marking outside its repetitions (`ReRunOutsideItsAttemptError`),
  which `vcs.py` reads as `AttemptUnreadableError`.
- Shapes the plan did not fix: `FailedJob.of` takes a `RecordedJob` (the
  job's record with its run's attempt, D24); a failure names its attempt
  rather than its arm, a `FailedRepetition` every job ID of its
  repetition, and a `FailureInFlight` its listed jobs rather than a
  `timed_out` flag (D27); markings are given per attempt (D28); rules
  read from the attribution apply only to a readable one (D25); a failing
  measured lane is not also named unproven (D26). Phase 4's gatherer
  builds these.
- **The two real failures, pinned.** The second real flake is now saved
  too, as `tests/unit/tasks/fixtures/ci-timing/copies/
  experiment-failed-repetition-entrypoint` (run 52111435318, job
  161135326512), trimmed exactly as the first (the trimming, rerun over
  the first's full log, reproduces its fixture byte for byte); its record
  agrees with the untrimmed copy's on the job's steps, conclusion,
  failing step, task and test, both tasks' records and the release-guard
  lane, differing only in the failure cause's context lines. With
  measured lane `test:integration:release-guard`:
  - as logged, each is `MEASURED_LANE_UNPROVEN` and nothing else
    (`test_the_saved_real_failure_is_judged`, both copies);
  - with release-guard run to its end and passing, as a
    `--continue-on-error` job would log it, each meets no reason
    (`test_a_real_failure_run_past_with_release_guard_passing_meets_no_reason`);
  - with release-guard failing, each is `MEASURED_LANE_FAILED` only
    (`..._release_guard_failing_rules_the_slug_out`);
  - past the job's timeout, each is `TIMED_OUT` and, release-guard being
    cut off, `MEASURED_LANE_UNPROVEN`
    (`test_a_real_failure_run_past_its_timeout_rules_the_slug_out`).
  These variants change the saved record's release-guard task and the
  job's conclusion; phase 4's log-level test still pins the
  `--continue-on-error` log shape.
- Red then green, one concept per commit: the `ReasonedOutcome` refactor
  (all green before and after); the every-failed-job tests failed on the
  first job only; the trailer tests failed to import `ReRun`; the
  marking-outside tests failed to import the refusal; each
  `test_failed_repetitions` concept failed to import its names, then the
  `re_runs_for`, `ArmRuns` and refusal tests failed on the missing
  method, class and error. A final refactor renamed the marking match.
- `mise run test:unit:tasks --filter "test_failed_repetitions or
  test_history or test_vcs"` passes (251), as does `--filter
  "ci_experiment or ci_timing or experiment_ledger"` (3756);
  `test_gate_closure.py` passes with `EXPECTED_CLOSURE` unchanged;
  `mise run fix` changes nothing and `mise run check` exits 0.
- Bare `mise run` exits 1 on `test:unit:cli` only, from the hickory
  `localhost` test that PR #355, still open, fixes (environment).
  `mise run -c` shows every other task green, and `test:unit:cli` passes
  all 9187 other tests with the three hickory tests excluded.

### Phase 4 (2026-12-28)

- **Every task run to its end.** `continuing_past_a_failed_task`
  (`generator.py`) rewrites each single-line `mise run <task…>` step of
  the repetition job, other than the CPU count report and the speed
  probe, to `mise run --continue-on-error <task…>`; a set-up task and a
  task given arguments are rewritten too, and multi-line scripts are left
  as they are. `continues_past_a_failed_task` reads it back, and every
  `PushedAttempt` records it from its pushed workflow as it records its
  cache policy. Push refuses to add an attempt to a slug any of whose
  attempts stop at the first failed task
  (`BegunStoppingAtTheFirstFailedTaskError`, D22); a slug begun so with
  nothing owed still reports its final state (D33).
  `tests/unit/tasks/test_continue_on_error_workflow.py` pins that no step
  of `main.yml` or `runtime-pin-guard.yml` passes `-c` or
  `--continue-on-error` to `mise run`, and that the `test-integration`
  experiment built from the real `main.yml` passes it.
- **The `-c`-shaped log.** `lines_run_past_a_failure` (the ci_timing
  doubles) is a task step as mise logs it under `--continue-on-error`,
  the failed task named again under mise's count of failed tasks: it
  names the failing task once, shows release-guard run on to `Finished
  in`, and judges as set aside
  (`test_a_flake_beside_a_measured_lane_run_to_its_end_is_set_aside`).
- **The port.** `speed_records.py` became `repetition_records.py`
  (`RepetitionRecords`, `RepetitionRecordReader`,
  `live_repetition_records`, `RepetitionRecords…Error`, "the records of
  run N"), holding `RepetitionOnOs`, the protocol and now `RecordedJob`,
  which pairs each job's record with its run's attempt (D24, D32).
  `speed_class_counts` no longer needs the protocol, so it imports
  nothing from the port.
- **Gathering and the policy.** `failed_repetition_records.py`:
  `judge_slug` reads each completed run holding a failure once, a
  `RepetitionRecordsUnreadableError` giving every listed job
  `RECORD_UNREADABLE` and an unreachable record still exiting 75; a run in
  flight gives `FailureInFlight`s from its listing, reading nothing. The
  policy (`RefuseEveryFailure`, `SetAsideOutsideMeasuredLanes`) is chosen
  once by `failed_repetition_policy` (D16).
- **Push.** `_judged_failures` calls `before_pushing` where the refusal
  was, prints each set-aside once per command (`SetAsidesReported`, D30)
  and each held failure; `_await_and_judge` calls `after_waiting` (D10,
  D31); each new attempt carries the `ReRun`s `re_runs_for` gives for its
  arm and range (D9, D18); an arm holding a held failure gets no attempt
  (D34); a real push prints `re-running <arm> rep <n> of run <id> as rep
  <m>` and a dry run `would re-run …`. `SetAside`, `Held` and each
  `ReRunStanding` describe themselves, in the shape phase 5 prints.
- **README.** Failed repetitions rewritten (running every task to its
  end, eligibility, every rule-out case, held failures, owed and kept out
  of every figure, the run not given to compare-ci until PP-1085,
  starting again); Exit codes, the push bullet, the dry run, the macOS
  stop and API requests qualified; the `push` docstring and the
  `--measured-lane` help too.
- **Red then green.** The generator tests failed on the unrewritten
  command; the read-back on the missing function; the begun-stopping
  refusal tests failed with the refusal disabled; the port tests on
  `JobRecord` having no `job` or `run_attempt`; the gathering tests on the
  missing module; 24 of the 25 new push tests failed before the wiring
  (the one passing is the pin that a slug naming no measured lane refuses
  as before and reads no record); the help test on the missing wording.
  Pins written after their code: the real-workflow guard, the `-c` log
  tests and the judgement of that log (the reader and the judgement
  already handled it), and the cap test.
- `mise run test:unit:tasks --filter ci_experiment` passes (1660);
  `test_gate_closure.py` passes with `EXPECTED_CLOSURE` unchanged;
  `mise run fix` changes nothing and `mise run check` exits 0.
- Rebased onto `main@origin` (046b26c9, PR #355 merged), each
  `last-sync.json` conflict merged with no item lost; bare `mise run`
  then exits 0, the hickory `localhost` tests included.

#### Deviations from the plan

- `after_waiting` takes the attempts the wait judged, not the histories:
  `_await_and_judge` holds those and not the histories (D31).
- `SetAsidesReported` is a reporter the loop hands each step rather than
  a value the step returns (D30).
- `world.fail(arm, repetition, os=…, failure=RepetitionFailure(…))` takes
  the failure as one value; its default is a flake outside the measured
  lane.
- `test_a_cancelled_re_run_is_pushed_again_and_its_failure_refuses`
  became `…_and_not_again_while_pending`: its failure refusing is
  `test_a_failed_re_run_refuses_naming_both_runs`, and while the second
  re-run is pending a real push waits for it, while a speed-class dry
  run, which waits for nothing, may list a top-up but marks no second
  re-run.
- The timeout, probe and failing-lane push tests are one parametrised
  test; several test names were shortened to fit 80 columns.
- Manual verification is left for after the merge: it needs a real push.

### Phase 5 (2026-12-28)

- **Each run holding a set-aside names its set-aside jobs.** `ArmRuns`
  now carries its arm and maps each run holding a set-aside beside
  landed repetitions to that run's set-aside job IDs (D35), and
  describes its own lines: `<arm> runs that count: <ids>`, `<arm> runs
  holding a set-aside job (not given to measure:compare-ci; see Failed
  repetitions): <id> (jobs <ids>)…` only when there is one, and `<arm>
  set-aside jobs: <ids>`, `none` for an empty list.
- **`ci-experiment:runs`.** `runs_with` takes the record port and asks
  `failed_repetition_policy(measured).reported(...)`, the measured lanes
  read from the slug's attempts as push reads them; after the tallies it
  prints each set-aside and each held failure as push does, each arm's
  runs lines for a slug with measured lanes, and each ruled-out failure
  as `ruled out: ` and the line the push's refusal gives it. It ends with
  `PUSH_REFUSES_A_FAILED_SLUG` only when a failure rules the slug out
  (D36); for a slug naming no measured lane that is any failure, and it
  reads no record. An unreachable record raises and exits 75, an
  unmatched re-run marking exits 1. The docstring and the README's
  `ci-experiment:runs` bullet, **API requests** and **Failed
  repetitions** say so.
- `FakeRepetitionRecords` records a job its run's listing holds under the
  listed job ID, so the set-aside job IDs in the output are the ones the
  listing gives.
- **Red then green.** The two `ArmRuns` tests failed on the tuple of runs;
  all 14 new `runs` tests (and the existing ones, through the new
  keyword) failed on `runs_with` taking no record port. Pinned before its
  code: `test_runs_for_a_slug_naming_no_measured_lane_prints_as_today`,
  the exact output of today's failed-slug scenario, which passes on the
  old code apart from the keyword.
- `mise run test:unit:tasks --filter "test_commands or failed_repetition
  or test_push"` passes (495), and the whole `ci_experiment` filter;
  `mise run build-system:check` exits 0.

#### Deviations from the plan

- `ArmRuns.holding_a_set_aside` maps each run to its set-aside jobs
  rather than listing the runs, so the line of such runs comes from
  `ArmRuns` with its job IDs, as the plan asks (D35).
- The manual check is left for after the merge, with the others.

### Phase 6 (2026-12-28)

- **The ledger.** The Iteration template gains **Re-runs** after **Run
  IDs per arm**, whose field line now names the runs that count as
  `ci-experiment:runs` lists them; each of the 9 Iteration entries gains
  `- **Re-runs**: none` (no slug has set a repetition aside yet). The
  introduction states the rule and points to the README's **Failed
  repetitions**. The test checks only the new field on every entry (D37).
- **PP-1014.** The **Decision rule** gains the plan's sentences; pushed to
  Linear (`accelerator work sync --push-only --target PP-1014`, the
  preview then showing it synced).
- **Red then green.** All five ledger tests failed before the ledger
  changed: the Iteration fields, the **Re-runs** and **Run IDs per arm**
  placeholders, every entry's field, and the introduction.
- `mise run test:unit:tasks --filter test_experiment_ledger` passes (34).
- `main@origin` had not moved (046b26c9); `mise run fix` changed only
  the layout of one ledger test, and `mise run check` and bare `mise run`
  exit 0 (12669 unit tests of `tasks/` passed, 1 skipped).

### Review of PR #357 (2026-12-28)

The first review (COMMENT, 10 inline findings and 14 in its summary) was
worked through test first; each code change began with a failing test,
and each test pinning existing behaviour was shown to fail against a
mutant of the code it pins.

- **A run re-run on GitHub rules a slug with measured lanes out (D38).**
  `RunTracker` reads each run's `run_attempt` from its listing, and a
  listing without a whole attempt of 1 or more is a failed read;
  `AttemptRun` and `InFlightRun` carry it. `judge_slug` rules out any run
  of the slug whose attempt is past the first, failed again, succeeded or
  in flight, as `RunReRunOnGitHub` with `RE_RUN_ON_GITHUB`, without
  judging its failures or reading its record; a re-run marking naming
  such a run is not called unmatched. Before, a record saved from
  attempt 1 hid the re-run: a second failure stayed set aside on attempt
  1's log, and a success landed and was classed from the failed job's
  record. `FakeGitHub.re_run_on_github` moves only the listing on, as a
  saved copy would leave the record. Red: the two push tests (failed
  again, succeeded) did not raise; the three judgement tests and the
  tracker tests failed.
- **Two measured lanes.** The judgement tests now cover two lanes, each
  in turn cut short or never run, both passing, and either failing; an
  `any`→`all` mutant fails 5 and a first-lane-only mutant 2.
- **A base that cannot judge measured lanes (D39).** Admission refuses a
  slug naming measured lanes whose base's harness lacks
  `failed_repetitions.py`, as `BaseCannotJudgeMeasuredLanesError` (exit
  1); the base's harness is read once for this and the gate check. Red:
  the push test did not raise.
- **The policy answers `runs` (D40).** `FailedRepetitionPolicy.reported`
  returns `FailuresReported`, the lines to print and whether the slug is
  ruled out; `runs_with` no longer looks at the measured lanes. Today's
  output for a slug naming no measured lane is unchanged. The README's
  `runs` bullet says only a slug with measured lanes gets `ruled out:`
  lines.
- **The begun-stopping refusal with a mixed history.** Parametrised over
  every attempt, only the baseline's and only the candidate's; an
  `all`→`any` mutant fails 4.
- **A re-run's standing says how it ended (D41).** `ReRunFailed` (`rep
  <m> failed in run <id>`) and `OwedAgain` (`owed again (rep <m>
  <standing> in run <id>)`) join `NotYetReRun`, `Pending` and `Landed`;
  only `NotYetReRun` and `OwedAgain` are owed.
- **Why a record could not be read** is kept on `RunRecords` and
  `FailedRepetition` and follows the reasons in the ruled-out line.
- **The PR/`main` pin** scans every `.github/workflows/*.yml` and
  `*.yaml` but the experiment's, tokenised with `shlex`, flagging `-c`,
  `--continue-on-error` or a short-flag group holding `c` anywhere in a
  `mise` invocation running tasks (`run`, `r`, `tasks run`) up to `--` or
  a shell operator (D44). Red: 7 of the new spellings passed the old
  scan.
- **Modules (D42).** The record port's value types, Protocol and errors
  moved to `recorded_repetitions.py`, so the judgement imports no I/O;
  `repetition_records.py` keeps the adapter. The policy moved to
  `failure_policy.py`.
- **Smaller items.** `RepetitionJob.timed_out` replaces three spellings
  of the check; the task step is found with `generator.RUN_A_TASK`; the
  rewritten command is spelt once (`RUN_A_TASK_PAST_A_FAILED_TASK`); the
  in-flight clause is one function; `ReasonedOutcome.job` is
  `first_job` (D43); the main-equality test compares each step with the
  flag removed instead of skipping task steps; a readable record lacking
  a failed job is judged through `judge_slug`; the repeatable-option test
  no longer asserts on invoke metadata; the README's two meanings of
  "continue on error" are told apart.
- **mise's exit status under `-c`**, which no test can check without a
  real run, was checked by hand with mise 2026.10.8: a task depending on
  one failing and one passing task ran both and exited 3.
- `mise run fix` and `mise run check` exit 0; the `ci_experiment`,
  `ci_timing` and ledger tests and `test_gate_closure.py` pass with
  `EXPECTED_CLOSURE` unchanged.

#### Deviations from the plan

- D24's rule that a record read from a later attempt is unreadable stays,
  but no longer carries the GitHub re-run guarantee: D38 does.
- The no-lane refusal and `runs` line still name only the first failed
  job of a repetition (D43), as Phase 3 decided.
- `test_failed_repetition_records.py` keeps the policy's tests beside the
  gathering's, sharing their helpers, though the policy has its own
  module.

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
- **Enforced at**:
  - `tasks/ci_experiment/failed_repetitions.py` — `(RuleOutReason.TIMED_OUT, _timed_out),`
  - `tasks/ci_experiment/failed_repetitions.py` — `def _failed_outside_the_task_step(`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_failed_repetitions.py::test_a_timed_out_job_rules_the_slug_out`
  - `tests/unit/tasks/ci_experiment/test_failed_repetitions.py::test_a_failure_in_a_step_before_the_task_step_rules_the_slug_out`

### D2: At most 3 set-asides per slug

- **Decided in**: plan (coordinator, 2026-12-28)
- **Status**: active
- **Alternatives**: no slug-wide cap; a cap per arm
- **Why**: many outside-lane failures signal a broader problem the
  experiment should not paper over.
- **Cost**: a slug at an 8% flake rate needing about 20 macOS runs is
  still ruled out by a 4th flake, roughly 7% of such slugs.
- **Enforced at**: `tasks/ci_experiment/failed_repetitions.py` — `def _beyond_the_cap(`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_failed_repetitions.py::test_set_asides_up_to_the_limit_are_kept`
  - `tests/unit/tasks/ci_experiment/test_failed_repetitions.py::test_the_fourth_eligible_failure_rules_the_slug_out`
  - `tests/unit/tasks/ci_experiment/test_failed_repetitions.py::test_a_set_aside_never_re_run_counts_toward_the_cap`

### D3: An eligible failure in an arm that met its target counts but is not re-run

- **Decided in**: plan (coordinator, 2026-12-28)
- **Status**: active
- **Alternatives**: re-run it anyway; ignore it
- **Why**: the arm needs no more samples, but the failure is evidence the
  cap must see. It is re-run only if the arm is later topped up (D18).
- **Cost**: none beyond the cap.
- **Enforced at**: `tasks/ci_experiment/push.py` — `failures.re_runs_for(history.arm, repetitions),`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_push.py::test_an_eligible_failure_in_an_arm_that_met_its_target_is_not_re_run`

### D4: `measure:compare-ci --set-aside` is a follow-up item

- **Decided in**: plan (coordinator, 2026-12-28)
- **Status**: active
- **Alternatives**: ship it here
- **Why**: PP-1022's next slug is macOS, one repetition per run, so
  leaving the set-aside run out of an arm suffices.
- **Cost**: an ubuntu run mixing a set-aside job with landed ones cannot
  yet be judged without that job's figures; the README says so and
  until it lands such a run is not compared (D19). Follow-up: PP-1085.

### D5: The first failing test of every failing task

- **Decided in**: plan (coordinator, 2026-12-28)
- **Status**: active
- **Alternatives**: every failing test of every failing task
- **Why**: the coordinator asked for every failing test if the timing
  record made it cheap. It does not: each of the six runner readers is
  built to name the first, while calling `failing_test` per failing task
  is a few lines in `attribute_failure`.
- **Cost**: a task with several failing tests records only the first.
- **Enforced at**: `tasks/shared/ci_timing/failures.py` —
  `FailingTask(task=task, test=failing_test(task, prefixed))`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_failures.py::TestEveryFailingTask::test_every_failing_task_is_named_with_its_failing_test`

### D6: Measured lanes are an optional, repeatable trailer fixed at the first push

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a `measure:compare-ci --figure`-style per-command flag
- **Why**: history is rebuilt from attempt commits on every push, so a
  durable slug property must live in the commit; optional keeps old
  attempts readable.
- **Cost**: two trailer forms to parse.
- **Enforced at**:
  - `tasks/ci_experiment/history.py` —
    `MEASURED_LANE_TRAILER = "Experiment-Measured-Lane"`
  - `tasks/ci_experiment/push.py` — `"measured lane": (`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_history.py::test_a_record_round_trips_its_measured_lanes`
  - `tests/unit/tasks/ci_experiment/test_push.py::test_a_later_push_naming_another_measured_lane_refuses`

### D7: A measured lane must be a lane the CI timing tool knows

- **Decided in**: plan
- **Status**: active
- **Alternatives**: accept any task name
- **Why**: a misspelt lane would make the real lane's failures look
  outside it and so eligible.
- **Cost**: a new lane must be added to `LANE_RUNNERS` before a slug can
  measure it.
- **Enforced at**: `tasks/ci_experiment/measured_lanes.py` —
  `unknown = [lane for lane in lanes if lane not in LANE_RUNNERS]`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_measured_lanes.py::test_an_unknown_lane_is_refused_naming_the_known_lanes`
  - `tests/unit/tasks/ci_experiment/test_measured_lanes.py::test_recorded_lanes_are_read_back_without_checking_the_known_lanes`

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
- **Enforced at**: `tasks/ci_experiment/failed_repetitions.py` —
  `def task_step_of(job: JobRecord) -> StepRecord | None:`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_failed_repetitions.py::test_the_task_step_is_the_last_step_running_mise`
  - `tests/unit/tasks/ci_experiment/test_failed_repetitions.py::test_a_job_running_no_mise_task_has_no_task_step`

### D9: A set-aside is owed again through the existing top-up

- **Decided in**: plan
- **Status**: active
- **Alternatives**: store owed re-runs; push a dedicated re-run attempt
- **Why**: a FAILED repetition already counts toward nothing, so no new
  state is needed; the attempt that pushes it carries `Experiment-Re-run`
  so a later failure is recognised as a second one.
- **Cost**: a re-run lands in whichever speed class its runner falls in.
  Set-asides are re-judged on every push from the saved run copy with the
  CI timing code of the workspace pushing, which
  `_require_the_gate_untouched` does not guard; a change to that code can
  change an earlier judgement.
- **Enforced at**: `tasks/ci_experiment/push.py` — `re_runs=re_runs,`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_push.py::test_a_failure_outside_the_measured_lane_is_re_run_once`

### D10: The waiting path defers judgement to the next push step

- **Decided in**: plan
- **Status**: active
- **Alternatives**: judge inside `_await_and_judge`
- **Why**: the cap and re-run standings need the whole slug's history,
  which only `_push_step` rebuilds, and the loop calls it next anyway.
- **Cost**: one extra history read per completed wait with a failure.
- **Enforced at**: `tasks/ci_experiment/push.py` — `step.policy.after_waiting(judged, step.start_again)`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_push.py::test_a_push_waiting_on_the_run_re_runs_once_it_completes`
  - `tests/unit/tasks/ci_experiment/test_failed_repetition_records.py::test_setting_aside_leaves_judgement_after_waiting_to_the_next_push`

### D11: Every candidate failure stays fatal

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a path test against declared task sources
- **Why**: no record of task sources exists, and the item's fallback says
  a failure that cannot be shown outside the candidate's changes counts as
  inside them.
- **Cost**: a candidate-arm flake still rules a slug out.
- **Enforced at**: `tasks/ci_experiment/failed_repetitions.py` — `if attempt.arm is Arm.CANDIDATE:`
- **Pinned by**:
  `tests/unit/tasks/ci_experiment/test_failed_repetitions.py::test_any_candidate_failure_rules_the_slug_out_under_the_changed_code_rule`

### D12: A new field on `FailureAttribution` takes a default

- **Decided in**: plan
- **Status**: superseded by D14
- **Alternatives**: a required field and a record version bump
- **Why**: saved records were thought to be read back by a later task.
- **Cost**: an old record reads as naming no failing tasks.

### D13: A measured lane must be shown to have passed in the failed job

- **Decided in**: plan review 1, amended in pass 2
- **Status**: active
- **Alternatives**: judge only the failing tasks; check the lane against
  the job's task tree at the first push; read the lane's runner summary
- **Why**: a measured lane the job never runs, or one cut short by the
  outside-lane failure, cannot be shown to have passed, and either would
  otherwise make the relaxation wider than the user's decision. The
  lane's `TaskRecord` (outcome `SUCCEEDED`, a `Finished in` time) is
  positive evidence; a runner summary is not, since a libtest-family
  lane cut short after one binary still reports a run.
- **Cost**: if mise stops the measured lane before it finishes on an
  outside-lane flake, that flake still rules the slug out.
- **Notes**: phase 1 met this cost in full: in both real flakes mise
  stopped release-guard before it finished. The user's decision of
  2026-12-28 (D21) keeps this rule and removes the cause in experiment
  repetition jobs, which run their tasks with `--continue-on-error`, so
  the measured lane runs to its end beside an outside-lane failure and
  this rule then turns on whether it passed. A log in which the measured
  lane still did not finish stays ruled out.
- **Enforced at**: `tasks/ci_experiment/failed_repetitions.py` — `def _measured_lane_unproven(`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_failed_repetitions.py::test_a_measured_lane_not_shown_to_pass_rules_the_slug_out`
  - `tests/unit/tasks/ci_experiment/test_failed_repetitions.py::test_the_saved_real_failure_is_judged`

### D14: The CI run record moves to version 3 with a required field

- **Decided in**: plan review 1
- **Status**: active
- **Alternatives**: a defaulted field at version 2 (D12)
- **Why**: the README's record policy: the record is never an input and a
  shape change bumps its version; no task reads a saved record back.
- **Cost**: the record goldens and the example record are regenerated.
- **Enforced at**:
  - `tasks/shared/ci_timing/record.py` — `CI_RUN_RECORD_VERSION: Final = 3`
  - `tasks/shared/ci_timing/record.py` —
    `failing_tasks: tuple[FailingTask, ...]`
- **Pinned by**:
  - `tests/unit/tasks/shared/ci_timing/test_record.py::test_the_record_is_at_schema_version_3`
  - `tests/unit/tasks/shared/ci_timing/test_record.py::test_an_attribution_naming_a_task_with_no_failing_tasks_is_refused`

### D15: Every input the record cannot show rules the slug out

- **Decided in**: plan review 1
- **Status**: active
- **Alternatives**: judge only what the record holds
- **Why**: the run listing and the record are read separately and can
  disagree; a failed job missing from the record, a disagreeing
  conclusion, a missing attribution, an unnamed failing step or no task
  step would otherwise meet no reason and be set aside.
- **Cost**: a record-reading gap rules out a slug a human could see was
  eligible.
- **Enforced at**: `tasks/ci_experiment/failed_repetitions.py` — `def _record_disagrees_with_the_listing(`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_failed_repetitions.py::test_a_failed_job_missing_from_its_record_rules_the_slug_out`
  - `tests/unit/tasks/ci_experiment/test_failed_repetitions.py::test_a_record_whose_job_did_not_fail_rules_the_slug_out`
  - `tests/unit/tasks/ci_experiment/test_failed_repetitions.py::test_a_run_re_run_on_github_rules_the_slug_out`

### D16: One failure policy chosen once from the settings

- **Decided in**: plan review 1
- **Status**: active
- **Alternatives**: test the measured lanes at each call site
- **Why**: push's two call sites and `ci-experiment:runs` must apply the
  same rule; a policy object keeps slugs without measured lanes on
  today's code path by construction.
- **Cost**: one more abstraction in the push loop.
- **Enforced at**: `tasks/ci_experiment/failed_repetition_records.py` — `def failed_repetition_policy(`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_failed_repetition_records.py::test_a_slug_naming_no_measured_lane_refuses_every_failure`
  - `tests/unit/tasks/ci_experiment/test_push.py::test_a_slug_naming_no_measured_lane_refuses_as_today_reading_no_record`

### D17: A set-aside attempt counts toward the landing streak

- **Decided in**: plan review 1
- **Status**: active
- **Alternatives**: exempt set-asides from the streak
- **Why**: it landed nothing, as a failed or cancelled attempt; the
  streak guards the budget either way.
- **Cost**: a set-aside followed by two cancelled re-runs in one command
  stops the command, as three cancelled attempts do today.
- **Enforced at**: `tasks/ci_experiment/push.py` — `counts[arm] = 0 if attempt.tally.landed else counts.get(arm, 0) + 1`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_push.py::test_set_aside_attempts_count_toward_the_landing_streak`

### D18: A set-aside is re-run only when its arm is topped up

- **Decided in**: plan review 1, pass 2
- **Status**: active
- **Alternatives**: an `Owed`/`NotNeeded` standing computed from the
  push's target
- **Why**: the target is a push request, not a recorded setting, so
  `ci-experiment:runs` could not compute it; pairing set-asides with new
  repetitions only when push tops up the arm gives the same behaviour
  with a standing both commands agree on.
- **Cost**: none beyond D3.
- **Enforced at**: `tasks/ci_experiment/failed_repetitions.py` — `def re_runs_for(`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_failed_repetitions.py::test_re_runs_pair_set_asides_with_the_first_new_repetitions_in_order`
  - `tests/unit/tasks/ci_experiment/test_failed_repetitions.py::test_a_set_aside_beyond_the_new_range_is_left_not_yet_re_run`

### D19: A run holding a set-aside job beside landed repetitions is not compared until PP-1085

- **Decided in**: plan review 1, pass 2
- **Status**: active
- **Alternatives**: list it among the runs that count with a mark (pass
  1); rule out an eligible failure whose run holds other repetitions;
  refuse `--measured-lane` for multi-repetition runs
- **Why**: the user's decision says a failed run's figures are never
  used; `measure:compare-ci` reads every job of a run, so the only way
  to keep the rule without new code there is not to give it the run.
  Only ubuntu-only slugs hold several repetitions per run.
- **Cost**: such a run's landed repetitions count toward the harness's
  target but are left out of the comparison, so an ubuntu-only arm can
  be short of compared repetitions until PP-1085 lands.
- **Enforced at**: `tasks/ci_experiment/failed_repetitions.py` — `"measure:compare-ci; see Failed repetitions): "`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_failed_repetitions.py::test_arm_runs_list_the_runs_that_count_and_the_runs_holding_a_set_aside`
  - `tests/unit/tasks/ci_experiment/test_commands.py::test_runs_lists_a_run_holding_a_set_aside_apart_from_those_that_count`

### D20: Slugs started between the phase 2 and phase 4 merges

- **Decided in**: plan review 1, pass 3
- **Status**: active
- **Alternatives**: refuse `--measured-lane` until phase 4 lands
- **Why**: push runs the harness of the slug's base, so such a slug
  records lanes but refuses every failure; merging phases 2 to 4 close
  together keeps the window small.
- **Cost**: for such a slug, `ci-experiment:runs` from a later checkout
  may report a set-aside that its push rules out; start PP-1022's slug
  only from a base holding phase 4.

### D21: Experiment repetition jobs run their tasks with `--continue-on-error`

- **Decided in**: plan (the user's decision of 2026-12-28)
- **Status**: active
- **Alternatives**:
  - keep D13 as it is, so a flake that stops the measured lane stays
    fatal
  - drop D13's proof that the measured lane passed
  - run every CI job, PR and `main` included, with `--continue-on-error`
- **Why**: phase 1 found that in both real PP-1022 flakes mise stopped
  `test:integration:release-guard` mid-test when another lane failed, so
  under D13 neither would be set aside. Letting every task of a
  repetition job run to its end lets the measured lane be shown passing
  without weakening D13, and changes nothing in a job where no task
  fails, so landed repetitions are measured as before. PR and `main` CI
  keep stopping at the first failed task.
- **Cost**: a failed repetition job runs every lane to its end, spending
  more runner minutes, and can overrun its timeout, which stays fatal;
  experiment repetition jobs no longer run exactly `main.yml`'s task
  command; slugs begun before the change never get it (D22).
- **Enforced at**: `tasks/ci_experiment/generator.py` — `continuing_past_a_failed_task = _rewriting_the_job(_run_every_task_to_its_end)`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_generator.py::test_the_repetition_job_runs_its_tasks_past_a_failed_task`
  - `tests/unit/tasks/test_continue_on_error_workflow.py::test_no_pr_or_main_job_continues_past_a_failed_task`
  - `tests/unit/tasks/test_continue_on_error_workflow.py::test_the_experiment_built_from_main_continues_past_a_failed_task`

### D22: A slug begun stopping at the first failed task is finished as it began

- **Decided in**: plan
- **Status**: active
- **Alternatives**: let a newer workspace push `--continue-on-error`
  attempts into an older slug; tie the flag to slugs naming measured
  lanes
- **Why**: only the gate closure must match the base; the generator is
  the pushing workspace's, so a slug could otherwise mix job definitions
  across attempts. The refusal mirrors `begun_before_the_probe`.
- **Cost**: an older slug is finished from a workspace at its base or
  started again.
- **Enforced at**:
  - `tasks/ci_experiment/push.py` — `class BegunStoppingAtTheFirstFailedTaskError(ChangeRequiredError):`
  - `tasks/ci_experiment/history.py` — `continues_past_a_failed_task: bool`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_push.py::test_a_slug_begun_stopping_at_the_first_failed_task_is_refused`


### D23: A later push's measured lanes are compared as given, not checked

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: check a later push's lanes against `LANE_RUNNERS`
  before comparing them
- **Why**: after the first push the lanes are fixed, so any lanes a later
  push names either match the recorded ones or conflict; reporting the
  conflict names the recorded lanes, which is what the caller needs.
- **Cost**: a misspelt lane on a later push is reported as a conflict,
  not as unknown.
- **Enforced at**: `tasks/ci_experiment/push.py` —
  `MeasuredLanes.recorded(request.measured_lanes),`
- **Pinned by**:
  `tests/unit/tasks/ci_experiment/test_push.py::test_a_later_push_naming_another_measured_lane_refuses`

### D24: A job's record is judged with the attempt of the run it was read from

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: pass the run attempt to `FailedJob.of` as a fourth
  argument; leave the GitHub re-run check to the gatherer
- **Why**: the run attempt lives on the `CiRunRecord`, not the
  `JobRecord`, and the rule that a re-run on GitHub makes the record
  unreadable belongs with the other record rules; pairing them keeps a
  job's record and the attempt it describes from being passed apart.
- **Cost**: the gatherer builds a `RecordedJob` for each job it reads.
- **Enforced at**: `tasks/ci_experiment/repetition_records.py` — `class RecordedJob:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_failed_repetitions.py::test_a_run_re_run_on_github_rules_the_slug_out`

### D25: The rules read from the failure's attribution apply only to a readable one

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: also name the task step, failing task and failing
  test reasons whenever the attribution is missing
- **Why**: with no attribution there is no failing step, task or test to
  judge, so those reasons would only restate `ATTRIBUTION_UNREADABLE`;
  the failure stays ruled out either way.
- **Cost**: none; every other reason a failure meets is still named.
- **Enforced at**: `tasks/ci_experiment/failed_repetitions.py` — `if attribution is None:`
- **Pinned by**:
  `tests/unit/tasks/ci_experiment/test_failed_repetitions.py::test_a_failure_with_no_attribution_rules_the_slug_out`

### D26: A measured lane that failed is named as failed, not also as unproven

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: name both reasons for a failing measured lane
- **Why**: `MEASURED_LANE_UNPROVEN` is about a lane with no evidence
  either way; a lane among the failing tasks has its evidence, and
  naming it twice would blur which happened.
- **Cost**: none; the failure is ruled out by `MEASURED_LANE_FAILED`.
- **Enforced at**: `tasks/ci_experiment/failed_repetitions.py` —
  `return any(lane not in passed for lane in measured if lane not in failing)`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_failed_repetitions.py::test_a_failing_measured_lane_rules_the_slug_out`
  - `tests/unit/tasks/ci_experiment/test_failed_repetitions.py::test_a_real_failure_run_past_with_release_guard_failing_rules_the_slug_out`

### D27: A failure names its attempt, every job of its repetition and its listed jobs

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: the plan's shapes: `FailedRepetition` and
  `FailureInFlight` holding only their arm, and `FailureInFlight` a
  `timed_out` flag
- **Why**: the refusal names the attempt and job of every ruled-out
  failure, including one still in flight, and `ArmRuns` must list every
  job of a set-aside repetition, passing ones included, which only the
  run's record holds; the arm follows from the attempt and the timeout
  from the listed jobs.
- **Cost**: the gatherer fills `repetition_job_ids` from the record of
  each repetition on every OS.
- **Enforced at**:
  - `tasks/ci_experiment/failed_repetitions.py` — `repetition_job_ids: tuple[int, ...]`
  - `tasks/ci_experiment/failed_repetitions.py` — `jobs: tuple[RepetitionJob, ...]`
- **Pinned by**:
  `tests/unit/tasks/ci_experiment/test_failed_repetitions.py::test_a_failure_in_flight_that_its_listing_rules_out_is_ruled_out_at_once`

### D28: Re-run markings are given per attempt, and match a failure of the marking's arm

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: markings given per arm, as the plan wrote
- **Why**: a marking that marks nothing is refused naming the attempt
  that carries it, which a per-arm list cannot; repetition numbers are
  never reused within an arm, so a marking is matched by its arm, failed
  repetition and run.
- **Cost**: none.
- **Enforced at**: `tasks/ci_experiment/failed_repetitions.py` — `class UnmatchedReRunError(ChangeRequiredError):`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_failed_repetitions.py::test_a_re_run_marking_no_failed_repetition_refuses`
  - `tests/unit/tasks/ci_experiment/test_failed_repetitions.py::test_a_re_run_marking_a_failure_of_the_other_arm_refuses`

### D29: A failure in flight is judged after every completed one and is never counted

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: walk failures in flight in arm and repetition order
  among the completed ones
- **Why**: only a completed failure can be set aside; a held failure is
  judged against the set-asides the completed ones make, and once its run
  completes it is judged again in its place.
- **Cost**: none.
- **Enforced at**: `tasks/ci_experiment/failed_repetitions.py` — `for failure in running:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_failed_repetitions.py::test_a_failure_in_flight_is_held`


### D30: Each set-aside is reported once per command by a reporter the loop holds

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: a `SetAsidesReported` value each push step returns
  beside its outcome, as the streaks are folded
- **Why**: the set-asides are judged inside the locked push step, whose
  outcome every caller matches on; returning a second value from it would
  reshape every outcome for a progress line.
- **Cost**: one mutable object in the push loop.
- **Enforced at**: `tasks/ci_experiment/push.py` — `class SetAsidesReported:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_push.py::test_a_set_aside_is_reported_once_per_command`

### D31: After a wait, the policy is given the attempts the wait judged

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: give it the slug's histories, as the plan wrote
- **Why**: the waiting path holds only the awaited attempts, judged from
  their completed runs; refusing every failure needs those and no more,
  and setting aside defers to the next step, which rebuilds the
  histories (D10).
- **Cost**: none.
- **Enforced at**: `tasks/ci_experiment/push.py` — `step.policy.after_waiting(judged, step.start_again)`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_failed_repetition_records.py::test_refusing_every_failure_refuses_after_waiting`

### D32: The record port pairs each job's record with its run's attempt

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: a second port method returning the run's attempt;
  `RecordedJob` staying in the judgement module
- **Why**: the run attempt is on the run's record, which the port reads
  whole; returning `RecordedJob`s keeps a job and the attempt it describes
  together from the read onwards, and the port module, which the judgement
  imports, is where the type the port returns belongs.
- **Cost**: speed placement unwraps `.job`.
- **Enforced at**: `tasks/ci_experiment/repetition_records.py` — `class RecordedJob:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_repetition_records.py::test_each_repetition_job_is_given_with_the_attempt_of_its_run`

### D33: A slug begun stopping at the first failed task is refused only when push would add an attempt

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: refuse every push of such a slug
- **Why**: the refusal guards against mixing job definitions, which only
  a new attempt can do; a slug with nothing owed still reports its final
  state, and its failures are refused as before.
- **Cost**: none.
- **Enforced at**: `tasks/ci_experiment/push.py` — `_require_begun_continuing_past_a_failed_task(request, histories)`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_push.py::test_a_slug_begun_stopping_with_nothing_owed_pushes_nothing`

### D34: A dry run lists no attempt for an arm holding a held failure

- **Decided in**: plan
- **Status**: active
- **Alternatives**: list the arm's top-up as if the failure were set aside
- **Why**: a held failure may yet rule the slug out or be set aside and
  re-run, so what the arm would push is not known until its run completes;
  a real push waits for it.
- **Cost**: a dry run under a held failure understates what the next push
  may do.
- **Enforced at**: `tasks/ci_experiment/push.py` — `if arm not in failures.arms_held`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_push.py::test_a_dry_run_with_a_held_failure_reports_the_hold`


### D35: A run holding a set-aside is given with its set-aside jobs

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: list the runs alone and look up each run's jobs in
  the command
- **Why**: the line naming such a run gives its set-aside jobs, and the
  plan has every runs line come from `ArmRuns`; a run holding two
  set-asides is named once with both.
- **Cost**: none.
- **Enforced at**: `tasks/ci_experiment/failed_repetitions.py` — `holding_a_set_aside: Mapping[int, tuple[int, ...]]`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_failed_repetitions.py::test_a_run_holding_two_set_asides_names_the_jobs_of_both`
  - `tests/unit/tasks/ci_experiment/test_commands.py::test_runs_lists_a_run_with_two_set_aside_repetitions_once`

### D36: `ci-experiment:runs` says push refuses only when a failure rules the slug out

- **Decided in**: plan
- **Status**: active
- **Alternatives**: say so whenever a repetition failed, as before
- **Why**: a set-aside or held failure leaves the slug pushable; saying
  push refuses it would send the reader to start a new slug for
  nothing. A slug naming no measured lane is ruled out by any failure,
  so its output is unchanged.
- **Cost**: none.
- **Enforced at**:
  - `tasks/ci_experiment/commands.py` — `bool(failures.ruled_out) if measured else a_repetition_failed`
  - `tasks/ci_experiment/failed_repetitions.py` — `return f"ruled out: {_ruled_out_line(self)}"`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_commands.py::test_runs_says_push_refuses_only_when_a_failure_rules_the_slug_out`
  - `tests/unit/tasks/ci_experiment/test_commands.py::test_runs_for_a_slug_naming_no_measured_lane_prints_as_today`

### D37: Each Iteration records its re-runs; only that field is checked on every entry

- **Decided in**: plan
- **Status**: active
- **Alternatives**: check every template field on every Iteration entry,
  as the classifying measure searches are checked
- **Why**: entries written before later template fields were added
  (Speed classes, a field name carrying a qualifier) would have to be
  rewritten; each gains only a **Re-runs** line, `none` for all so far.
- **Cost**: an entry can still lack another template field unnoticed.
- **Enforced at**:
  - `meta/measurements/PP-1014-experiment-ledger.md` — `- **Re-runs**: <for each repetition set aside and re-run: arm, failed`
  - `tests/unit/tasks/test_experiment_ledger.py` — `assert "\n- **Re-runs**: " in entry, entry.split("\n", 1)[0]`
- **Pinned by**:
  - `tests/unit/tasks/test_experiment_ledger.py::test_every_iteration_records_its_re_runs`
  - `tests/unit/tasks/test_experiment_ledger.py::test_an_iteration_records_each_re_run_or_none`

### D38: Any run re-run on GitHub rules a slug with measured lanes out

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: compare each record's attempt with the run's current
  one and refuse only when they differ; carry each listed job's ID and
  require the record's to match
- **Why**: a saved copy keeps the attempt it was read from, so after a
  re-run on GitHub the record no longer describes the run the listing
  shows; and only the harness may re-run a repetition, once, from a
  judged record. Refusing on any attempt past the first needs no record
  read and covers a re-run that succeeded, which leaves no failure to
  judge.
- **Cost**: a run re-run on GitHub for any reason ends the slug; a
  listing missing `run_attempt` is a failed read for every slug.
- **Enforced at**:
  - `tasks/ci_experiment/failed_repetition_records.py` — `def _re_run_on_github(attempt: ArmAttempt) -> RunReRunOnGitHub | None:`
  - `tasks/ci_experiment/runs.py` — `def _run_attempt_of(run: Mapping[str, Any], endpoint: str) -> int:`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_push.py::test_a_run_re_run_on_github_after_its_record_was_read_rules_out`
  - `tests/unit/tasks/ci_experiment/test_failed_repetition_records.py::test_a_run_re_run_on_github_with_no_failure_listed_rules_out`
  - `tests/unit/tasks/ci_experiment/test_runs.py::test_a_run_without_a_readable_attempt_on_github_is_a_failed_read`

### D39: Measured lanes need a base whose harness sets failures aside

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: only reword the guarantee; mark the base with a
  version constant
- **Why**: `failed_repetitions.py` is the module that sets failures
  aside, so its presence in the base's harness is what "the base holds
  the harness that judges it" means, and admission already reads the
  base's harness for the gate.
- **Cost**: an older workspace can still push stop-at-first-failure
  attempts into a newer slug; only D22's refusal from a newer workspace
  catches that.
- **Enforced at**: `tasks/ci_experiment/admission.py` — `class BaseCannotJudgeMeasuredLanesError(ChangeRequiredError):`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_push.py::test_measured_lanes_refuse_a_base_whose_harness_cannot_judge_them`

### D40: The failure policy gives `ci-experiment:runs` its lines and verdict

- **Decided in**: implementation
- **Status**: active
- **Supersedes**: D36's enforcement in `commands.py`
- **Alternatives**: have `RefuseEveryFailure.reported` give one
  `RuledOut` per failed attempt; add a `rules_the_slug_out` method
- **Why**: a slug naming no measured lane keeps today's output by
  construction, since `runs_with` no longer branches on the lanes; a
  `RuledOut` per attempt would add lines today's output lacks.
- **Cost**: none.
- **Enforced at**: `tasks/ci_experiment/failure_policy.py` — `class FailuresReported:`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_failed_repetition_records.py::test_refusing_every_failure_reports_any_failure_as_ruling_out_unread`
  - `tests/unit/tasks/ci_experiment/test_commands.py::test_runs_for_a_slug_naming_no_measured_lane_prints_as_today`

### D41: A re-run's standing names how it ended

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: keep `not yet pushed` for every re-run that did not
  land
- **Why**: a ledger's **Re-runs** field is filled from these lines; a
  failed or cancelled re-run described as not yet pushed misleads.
  Landed, then pending, then failed take precedence; otherwise the
  latest re-run that did not land is named.
- **Cost**: none.
- **Enforced at**: `tasks/ci_experiment/failed_repetitions.py` — `class OwedAgain:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_failed_repetitions.py::test_a_set_aside_owed_again_is_re_run_and_one_whose_re_run_failed_is_not`

### D42: The record port and the failure policy have modules of their own

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: keep the port's types in the adapter module and the
  policy beside the gathering
- **Why**: the pure judgement imported the live reader's transport and
  wiring through `RecordedJob`; the module names now say what each holds.
  `RecordedJob`, named in D24 and D32 at `repetition_records.py`, is now
  in `recorded_repetitions.py`.
- **Cost**: two more modules.
- **Enforced at**: `tasks/ci_experiment/recorded_repetitions.py` — `class RepetitionRecords(Protocol):`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_gate_closure.py::test_the_gate_reaches_exactly_the_expected_modules`

### D43: An outcome's first job keeps its name for today's texts

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: name every failed job in the refusal and `runs` line
  of a slug naming no measured lane
- **Why**: Phase 3 kept `FailedRepetitionError`'s text unchanged; the
  rename to `first_job` says the other jobs are left out on purpose,
  and a slug with measured lanes names every job through `FailedJob`.
- **Cost**: a repetition failed on two OSes names one job there.
- **Enforced at**: `tasks/ci_experiment/history.py` — `def first_job(self) -> RepetitionJob:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_history.py::test_the_failed_repetition_refusal_still_names_the_first_failed_job`

### D44: The PR/`main` pin flags a continuing flag anywhere in a `mise` task run

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: stop at the first task name, as before; parse mise's
  options exactly
- **Why**: the pin is the only check behind "PR and `main` CI are
  unchanged", so it errs towards flagging: every workflow file, `run`,
  `r` and `tasks run`, global options between `mise` and the subcommand,
  options with values, and short-flag groups.
- **Cost**: a task given its own `-c` before `--` would be flagged.
- **Enforced at**: `tests/unit/tasks/test_continue_on_error_workflow.py` — `def _continues_past_a_failed_task(command: str) -> bool:`
- **Pinned by**: `tests/unit/tasks/test_continue_on_error_workflow.py::test_a_mise_run_continuing_past_a_failed_task_is_found_however_spelt`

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
