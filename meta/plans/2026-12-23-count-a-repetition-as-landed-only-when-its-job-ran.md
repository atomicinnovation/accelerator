---
type: "plan"
id: "2026-12-23-count-a-repetition-as-landed-only-when-its-job-ran"
title: "Count a Repetition as Landed Only When Its Job Ran Implementation Plan"
date: "2026-12-23T01:26:10+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:draft-aeztay"
parent: "work-item:draft-aeztay"
derived_from: ["codebase-research:2026-12-23-count-a-repetition-as-landed-only-when-its-job-ran"]
relates_to: ["work-item:PP-1052", "work-item:PP-1015", "work-item:PP-1043", "plan:2026-12-22-PP-1052-count-a-topped-up-attempt-once"]
tags: ["build-system", "ci", "experiments"]
revision: "58e8d8ea1ae9de92fd0ce0dbc480c95d417ffb6c"
repository: "accelerator"
last_updated: "2026-12-23T01:26:10+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Count a Repetition as Landed Only When Its Job Ran Implementation Plan

## Overview

The CI experiment harness counts every repetition an attempt carries as
landed once the attempt's gate job succeeds, whatever happened to the
repetition jobs. During the E1 spike this counted baseline 6 and candidate
5 landed repetitions where only baseline 1 and candidate 2 had run, so a
re-run of the push would have pushed no top-up.

This plan judges each repetition by its own job (one job per OS for that
repetition number), sums the arm's landed and settled repetitions per
repetition rather than per attempt, refuses a push when any repetition job
failed, and has `ci-experiment:runs` and the alternating push's progress
lines name each repetition that did not land with its reason.

It is delivered in three phases, each independently mergeable:

1. Refuse a push that finds a failed repetition (safe on its own: it only
   adds a refusal).
2. Count landed repetitions by their own jobs (the core fix).
3. Name each repetition that did not land, in `runs` and in the push's
   progress lines, then check the live experiment.

## Current State Analysis

- `RunTracker._classified` (`tasks/ci_experiment/runs.py:212-249`) reduces a
  run to one `AttemptRunState`. A completed `success` run is `GATE_PASSED`
  with no jobs request; otherwise `_gate_job_of` (`runs.py:251-267`) pages
  the jobs listing only until it finds the gate job, and the gate's
  conclusion alone decides `GATE_PASSED`. Repetition jobs are never read.
- `standing_of` (`tasks/ci_experiment/history.py:198-209`) maps
  `GATE_PASSED` to `AttemptStanding.LANDED`, `IN_FLIGHT` to `LANDING`, a
  missing run within 5 minutes to `PENDING`.
- `ArmHistory.landed_repetitions` and `settled_repetitions`
  (`history.py:129-143`) add `len(plan.repetitions.repetitions)` for each
  counting / `LANDED` attempt: whole attempts, all or nothing.
- `_settle` (`tasks/ci_experiment/push.py:421-443`) works the same sum out
  again from `AttemptRunState.GATE_PASSED`, reports
  `"<branch> run <id> <state>; landed repetitions: ..."`, and
  `_require_landed` (`push.py:446-466`) refuses a cancelled, failed-to-start
  or rejected run.
- `runs_with` (`tasks/ci_experiment/commands.py:382-407`) prints one line
  per attempt and a total per arm from `ArmHistory.landed_repetitions`.
- The repetition job name is written by `name_by_repetition`
  (`tasks/ci_experiment/generator.py:248-262`) as
  `<slug> / <arm> / ${{ matrix.os }} / rep ${{ matrix.rep }}`; GitHub expands
  it to `<slug> / <arm> / <os> / rep <n>`. When the gate fails, the matrix
  is listed as one `skipped` job with the unexpanded name.
- A plan carries the same repetition numbers on every OS
  (`ExperimentRunPlan.os_counts`, `run_plan.py:65`), so a repetition number
  has one job per OS.
- The waiter (`RunWaiter`, `tasks/ci_experiment/schedule.py:109-170`) polls
  `run_status` every 30 s, and calls `run_for` both while waiting for a
  pushed attempt's run to be listed and when it does not yet know a run id.
- The fakes (`tests/unit/tasks/ci_experiment/push_world.py:291-409`) name
  every scripted repetition job `"a job"` with conclusion `success`, and
  `FakeGitHub.start_run` seeds only the gate job.
- Refusals choose their exit code by class (`commands.refused`,
  `commands.py:166-171`); `test_every_refusal_class_is_exercised_by_the_exit_code_test`
  (`tests/unit/tasks/ci_experiment/test_commands.py:255-256`) requires an
  instance of every refusal class in `_refusals()`.

## Desired End State

- A repetition's standing follows its own jobs, as the work item's Expected
  behaviour states, with the multi-OS rule from the decision log: it lands
  and settles only when every OS's job for it concluded `success`.
- `ArmHistory.landed_repetitions` and `settled_repetitions` sum per
  repetition, and `_settle` takes its counts from the same judgement.
- Any repetition job concluded `failure` or `timed_out`, in any arm and any
  run (cancelled runs included), makes `ci-experiment:push` (dry run or not)
  refuse with exit 1 naming the attempt branch, the repetition and the job.
- `ci-experiment:runs` keeps PP-1052's line format for an attempt whose
  repetitions all landed, and appends the attempt's landed count and each
  repetition that did not land, with its reason (`cancelled`, `failed`,
  `skipped`, `missing`) and job, only when one did not.
- The alternating push's progress line after waiting on a run states the
  gate outcome, the corrected landed counts and, when any did not land,
  each repetition that did not with its reason.
- Repetition jobs of an in-flight run are read only when a history is built
  (`run_for`), never on a poll; the `runs` docstring and the README state the
  per-attempt request cost, and a test pins it.
- `tasks/README.md` states the new definition of a landed repetition, the
  failed-repetition refusal and its exit code.

Verify with `mise run test:unit:tasks`, `mise run build-system:check`, the
live read-only check against `e1-release-guard-macos`, and finally
`mise run`.

### Key Discoveries:

- `_gate_job_of` stops at the gate's page; reading every page costs no extra
  request for a run under 100 jobs (`runs.py:251-267`).
- A completed `success` run needs no listing: every job succeeded, so every
  repetition is landed and settled (`runs.py:226-229`).
- `next_first_repetition` (`history.py:161-166`) is the highest repetition
  ever pushed + 1, so a top-up never reuses a number; once
  `landed_repetitions` is right, acceptance criterion 3's 6–9 follows.
- A run concluded `cancelled` is classified `CANCELLED` before its gate is
  read (`runs.py:241-242`), and `_require_landed` raises `RunCancelledError`
  for it, so the failed-repetition check in `_settle` must come first.
- `AwaitingRuns.landed` is each arm's `settled_repetitions` from the history
  that found the awaited attempts in flight (`push.py:248-252`). Once a
  success job in an in-flight run counts as settled, adding the completed
  run's landed repetitions in `_settle` would count it twice; the awaited
  attempts must be left out of that starting count.
- `test_reaching_the_request_limit_exactly_pushes_and_leaves_runs_pending`
  and `test_one_request_past_the_limit_pushes_nothing`
  (`tests/unit/tasks/ci_experiment/test_push.py:397-420`) assume listing a
  freshly pushed pair's runs costs exactly 2 requests; the waiter's
  `run_for` calls therefore must not read an in-flight run's jobs.
- PP-1052's real-jj fixture (`jj_experiment.py:248-273`) seeds `success`
  runs only, so its counts are untouched; its `runs` lines stay exact once
  detail is printed only for an attempt with a repetition that did not land.

## What We're NOT Doing

- Re-trying or re-queuing cancelled jobs, or choosing another runner label.
- Changing the gate job, the 5-minute run-listing patience or budget limits.
- Any override of the failed-repetition refusal.
- Reading job logs, timings or `runner_name`: a repetition is judged by its
  job's conclusion alone.
- Correcting the E1 ledger's macOS counts.
- Adding a `runner_name` field to the fakes: criteria 1 and 2 differ only in
  a field the harness does not read; the test for criterion 2 seeds the
  field in the job record directly to show it is ignored.
- Renaming `AttemptRunState.GATE_PASSED`: after this change it means what it
  says (the run completed, was not cancelled, and its gate passed).

## Implementation Approach

`RunTracker` stays the only reader of GitHub's JSON: it carries the run's
listed jobs on `AttemptRun` as plain `RunJob` values (name, status,
conclusion), or `None` when it did not read them. `history.py` stays the
only place that judges: it knows each attempt's plan, so it looks up each
expected job by `repetition_job_name(branch, os, n)` and judges every
repetition into a `RepetitionOutcome`. An unexpanded matrix name is never
looked up, so it needs no parser. `ArmHistory`, `_settle`, `runs_with` and
the refusal all read the same `AttemptRepetitions`.

Each acceptance criterion is a failing test written first. Tests assert
counts, repetition numbers, job names and reason tokens, not wording.

## Decision Log

1. **`ci-experiment:runs` output (coordinator).** An attempt whose
   repetitions all landed keeps PP-1052's line exactly. Only when a
   repetition did not land does the line gain the attempt's landed count and
   each repetition that did not land with its reason and job. So
   `test_runs_lists_a_top_up_also_named_on_git_once` passes unchanged. The
   work item's Expected behaviour is amended to match.
2. **Multi-OS plans (coordinator).** Repetition *n* lands and settles only
   when every OS's job for *n* concluded `success`. It is pending (landed,
   not settled) while any of them is queued or in progress, or not yet
   listed in an in-flight run. A `failure` or `timed_out` on any OS triggers
   the refusal, and takes precedence over pending. Otherwise it is not
   landed and owed again, with the reason of the first OS, in the plan's OS
   order, whose job did not succeed. Tests cover a two-OS plan. The work
   item is amended to state the rule.
3. **API cost (coordinator).** Repetition jobs of an in-flight run are read
   only when a history is built (`RunTracker.run_for`), never on the 30-second
   poll (`run_status`), so
   `test_polling_counts_every_request_until_the_hours_limit` keeps its exact
   count. The `runs` docstring and the README's API-request wording state
   the new per-attempt cost, pinned by a request-count test. The work item
   is amended to match.
4. **The waiter gets its own listing read (planner, follows from 3).**
   `RunWaiter` also calls `run_for` while waiting for a pushed run to be
   listed; reading jobs there would add a request per poll that finds a run
   and break the request-limit tests that count the listing of a fresh pair
   as 2. The `RunTracking` port gains `run_listed_for(branch)`, which lists
   the run like `run_for` but does not read an in-flight run's jobs, and the
   waiter uses it. `run_for` stays the history read the coordinator named.
5. **Attempts that did not land (planner).** An attempt whose gate rejected
   it, whose run was cancelled or failed to start, or whose run was never
   listed lands none of its repetitions, as today, even if one of its jobs
   succeeded. Its jobs are still judged, but only to find a failed one.
6. **Other job conclusions (planner).** A completed repetition job with a
   conclusion other than `success`, `failure`, `timed_out`, `cancelled` or
   `skipped` (`neutral`, `stale`, `action_required`; not seen for these
   jobs) is treated like `cancelled`: not landed, owed again, no refusal.
7. **A failed job in an in-flight run (planner).** Once `run_for` reads an
   in-flight run's jobs, a job already concluded `failure` refuses the next
   push step rather than waiting for the run to complete: a failed task is
   final, and refusing sooner pushes nothing that would be wasted.
8. **Several failed repetitions (planner).** The refusal lists every failed
   repetition found, one per line, each naming its attempt branch, the
   repetition number and the job.

## Phase 1: Refuse a Push That Finds a Failed Repetition

### Overview

Read every job of a completed run that did not succeed, find any repetition
job concluded `failure` or `timed_out`, and refuse the push experiment-wide,
whether the failure is in the recorded history or in a run the push waited
on. Counting is unchanged in this phase.

### Changes Required:

#### 1. The repetition job's name in one place

**File**: `tasks/ci_experiment/generator.py`
**Changes**: Add `repetition_job_name` and build `name_by_repetition` from
it, passing the matrix expressions.

```python
def repetition_job_name(
    branch: ExperimentBranch, os: str, repetition: int | str
) -> str:
    return f"{branch.slug} / {branch.arm} / {os} / rep {repetition}"
```

```python
job["name"] = repetition_job_name(
    branch,
    f"${{{{ matrix.{OS_AXIS} }}}}",
    f"${{{{ matrix.{REPETITION_AXIS} }}}}",
)
```

**Tests** (`tests/unit/tasks/ci_experiment/test_generator.py`): red first, a
test that `repetition_job_name(ExperimentBranch("e1-release-guard-macos",
Arm.BASELINE, 3), "macos-latest", 3)` is
`"e1-release-guard-macos / baseline / macos-latest / rep 3"`.
`test_each_job_is_named_for_its_attempt_and_repetition` (`:384`) stays
unchanged and guards the refactor.

#### 2. Carry a completed run's jobs on `AttemptRun`

**File**: `tasks/ci_experiment/runs.py`
**Changes**:

- Add `RunJob` (frozen: `name: str`, `status: str`, `conclusion: str | None`)
  and `AttemptRun.jobs: tuple[RunJob, ...] | None = None`, `None` meaning
  "not read", with `job_named(name) -> RunJob | None`.
- Replace `_gate_job_of` with `_jobs_of(run_id)`, which reads every page of
  the listing (stopping on a page shorter than `PAGE_SIZE`) and returns the
  records with the endpoint of the page each came from (for `_id_of`'s error
  message). `_classified` finds the gate among them by `gate_job_name`
  and keeps every job on the `AttemptRun`. A `success` or `startup_failure`
  run still makes no jobs request and carries `jobs=None`.

**Tests** (`tests/unit/tasks/ci_experiment/test_runs.py`), red first:

- A completed `failure` run's `AttemptRun.jobs` holds its gate and its
  repetition job, with their names, statuses and conclusions.
- A jobs listing of 100 jobs on page 1 (the gate among them) and one on
  page 2 is read in full: three calls, and the page-2 job is carried.
- A completed `success` run carries `jobs is None` (one call, as
  `test_a_run_needing_no_jobs_listing_is_classified_from_the_run_alone`
  already pins).

#### 3. Judge an attempt's repetitions for a failed job

**File**: `tasks/ci_experiment/history.py`
**Changes**:

- `FAILED_CONCLUSIONS = frozenset({"failure", "timed_out"})`.
- `RepetitionStanding(StrEnum)` with `FAILED = "failed"` (it grows in
  Phase 2).
- `RepetitionOutcome` (frozen: `branch: ExperimentBranch`,
  `repetition: int`, `standing: RepetitionStanding`, `job: str`).
- `AttemptRepetitions` (frozen: `outcomes: tuple[RepetitionOutcome, ...]`)
  with `judged(branch, plan, run)` and `failed`. For each repetition
  number of the plan, and each OS of `plan.os_counts` in order, it looks up
  `run.job_named(repetition_job_name(branch, os, n))`; a job whose
  conclusion is in `FAILED_CONCLUSIONS` makes that repetition `FAILED`,
  naming that job. Runs with `jobs is None` have no failed repetition.
- `ArmAttempt.repetitions` (property) and `ArmHistory.failed_repetitions`.
- `FailedRepetitionError(ChangeRequiredError)` built from the failed
  outcomes. Its message says a failed task rules the candidate out so
  nothing is pushed, that the task must be fixed or a new slug started, and
  lists each failed repetition as
  `<branch> repetition <n>: <job>`.
- `require_no_failed_repetition(outcomes: Iterable[RepetitionOutcome])`,
  raising it when any are given.

**Tests** (`tests/unit/tasks/ci_experiment/test_history.py`), red first,
building `ArmHistory.of` from `AttemptRun`s with `RunJob`s:

- A `failure` job for repetition 3 makes `failed_repetitions` name
  repetition 3, the attempt's branch and the job name; so does
  `timed_out`.
- `cancelled`, `skipped` and a missing job give no failed repetition.
- Two-OS plan (`macos-latest` and `ubuntu-latest`): `success` on macOS and
  `failure` on Ubuntu gives a failed repetition naming the Ubuntu job;
  `queued` on macOS and `failure` on Ubuntu is failed too.
- A run concluded `cancelled` (state `CANCELLED`) whose repetition 2 job
  failed gives a failed repetition.

#### 4. Refuse in the push

**File**: `tasks/ci_experiment/push.py`
**Changes**:

- In `_push_step`, right after `histories` is built and before the
  `AwaitingRuns` return, call `require_no_failed_repetition` over both
  arms' `failed_repetitions`, so it covers a dry run, both arms and the
  recorded history, and pushes nothing.
- In `_settle`, after the progress lines and before `_require_landed`,
  judge each awaited run with
  `AttemptRepetitions.judged(awaited.branch, awaited.plan, run)` and call
  `require_no_failed_repetition` over their failed outcomes, so a cancelled
  run's failed repetition is named rather than `RunCancelledError`.

#### 5. Fakes that name and vary repetition jobs

**File**: `tests/unit/tasks/ci_experiment/push_world.py`
**Changes**:

- `repetition_job(branch, os, repetition, *, job_id, status="completed",
  conclusion="success", at)`: a `job_record` named by
  `repetition_job_name`.
- `RunScript.repetitions: Mapping[int, str] = {}`: the conclusion of each
  repetition's jobs on every OS, `success` for any not named.
- `_repetitions_of` yields one `repetition_job` per OS and repetition number
  of the plan, with the scripted conclusions, so its jobs carry real names.
- `FakeGitHub.start_run(..., repetition_jobs: Sequence[dict] = ())` appends
  the given jobs after the gate job (seeding a jobs list even when there is
  no gate, for in-flight runs in Phase 2).

#### 6. The exit-code guard

**File**: `tests/unit/tasks/ci_experiment/test_commands.py`
**Changes**: add a `history.FailedRepetitionError` instance to `_refusals()`
with expected code 1. Red: the class exists before the entry does, so
`test_every_refusal_class_is_exercised_by_the_exit_code_test` fails first.

#### 7. Push refusal tests (red first)

**File**: `tests/unit/tasks/ci_experiment/test_push.py`, using `_seed_attempt`
plus `repetition_jobs`, `_refusal` and `world.repository.pushes`:

- Criterion 6: candidate attempt 1 (reps 1–2, `success`), attempt 2 (reps
  3–4, run `failure`, gate `success`, rep 3 `failure`, rep 4 `success`);
  `--repetitions 5`, with and without `--dry-run`, parametrised over
  `failure` and `timed_out`: exit 1, nothing pushed, the message contains
  `ci-experiment/aa-check-cli/candidate/2`, `repetition 3` and the job name
  `aa-check-cli / candidate / ubuntu-latest / rep 3`.
- Criterion 7: a run concluded `cancelled`, gate `success`, rep 2 `failure`:
  exit 1 naming that attempt, repetition 2 and its job.
- Criterion 8: baseline attempt with a failed rep 1 at its target, candidate
  short; `--repetitions 5`: exit 1 naming the baseline job; nothing pushed.
- Criterion 9: `_at_peak(world)`, `world.default_script = RunScript()`,
  candidate/1 scripted `RunScript(conclusion="failure",
  repetitions={1: "failure"})`; `_macos_request()`: exit 1, two pushes only
  (baseline/1 and candidate/1), the message names candidate/1,
  repetition 1 and `... / candidate / macos-latest / rep 1`.
- No refusal for cancelled or skipped: a history whose only non-success
  repetition jobs are `cancelled` (seeded with and without a
  `runner_name` key) and `skipped` plans a `WouldPush` on a dry run.
- Two-OS: an attempt on `macos-latest` and `ubuntu-latest` whose Ubuntu
  rep 1 job failed refuses a dry run, naming the Ubuntu job.

#### 8. README

**File**: `tasks/README.md`
**Changes**:

- In the paragraph after the alternation example (`:1661-1663`), add that
  the push also stops on a failed repetition.
- Add a **Failed repetitions** paragraph near **Exit codes**: any
  repetition job concluded `failure` or `timed_out`, in either arm and in
  any run, cancelled runs included, makes every `ci-experiment:push`,
  dry runs included, refuse with exit 1 naming the attempt, repetition and
  job; a failed task rules the candidate out, so fix the task or start a new
  slug; `ci-experiment:runs` does not refuse.
- Add "a failed repetition" to the exit-1 list (`:1710-1713`).

### Success Criteria:

#### Automated Verification:

- [ ] The new tests fail before the production change and pass after:
      `mise run test:unit:tasks --filter "test_generator or test_runs or test_history or test_push or test_commands"`
- [ ] All task unit tests pass, PP-1052's included:
      `mise run test:unit:tasks`
- [ ] Format, lint and types pass: `mise run build-system:check`
- [ ] The full local CI mirror exits 0: `mise run`

#### Manual Verification:

- [ ] Read-only: `gh api "repos/atomicinnovation/accelerator/actions/runs/51145425368/jobs" --jq '.jobs[].name'`
      lists `e1-release-guard-macos / baseline / macos-latest / rep 3`,
      exactly what `repetition_job_name` gives for that attempt.
- [ ] The refusal message, printed from the criterion-6 test's refusal,
      names the attempt, the repetition
      and the job and tells the operator to fix the task or start a new
      slug.
- [ ] `tasks/README.md` renders the new paragraph and exit-code entry.

---

## Phase 2: Count Landed Repetitions by Their Own Jobs

### Overview

Judge every repetition as landed, landing, or not landed with a reason,
and sum the arm's counts per repetition. Read an in-flight run's jobs when a
history is built, never when polling. `_settle` takes its counts from the
same judgement.

### Changes Required:

#### 1. Read an in-flight run's jobs only when building a history

**Files**: `tasks/ci_experiment/runs.py`, `tasks/ci_experiment/schedule.py`
**Changes**:

- `RunTracker.run_for(branch)` lists the jobs of an in-flight run as well
  (its `AttemptRun.jobs` holds them; `state` stays `IN_FLIGHT`).
- New `RunTracker.run_listed_for(branch)`: the same listing, but an
  in-flight run carries `jobs=None` and costs no jobs request. A completed
  run is classified exactly as by `run_for`.
- `run_status` is unchanged: an in-flight run costs one request and carries
  `jobs=None`.
- `RunTracking` gains `run_listed_for`; `RunWaiter.wait_until_listed` and
  `_current_run` call it instead of `run_for`.
- `ScriptedTracker` (`tests/unit/tasks/ci_experiment/test_schedule.py:163`)
  gains `run_listed_for`, delegating to its `run_for`.

**Tests** (`test_runs.py`), red first:

- An in-flight run read by `run_for` carries its listed jobs: two calls.
- An in-flight run read by `run_listed_for`, or by `run_status`, makes
  exactly one call and carries `jobs is None`.
- **Deliberate change**: the `queued` and `in_progress` rows of
  `test_a_run_needing_no_jobs_listing_is_classified_from_the_run_alone`
  (`test_runs.py:228-247`) encode "an in-flight run needs no jobs listing";
  they move to the two tests above. The completed rows stay.

#### 2. Judge each repetition

**File**: `tasks/ci_experiment/history.py`
**Changes**:

- `RepetitionStanding` gains `LANDED = "landed"`, `LANDING = "landing"`,
  `CANCELLED = "cancelled"`, `SKIPPED = "skipped"`, `MISSING = "missing"`,
  with `counts` (`LANDED` or `LANDING`) and `settled` (`LANDED`).
- Extract `run_standing(run: AttemptRun) -> AttemptStanding` from
  `standing_of` (which keeps its signature and delegates for a listed run).
- `AttemptRepetitions.judged(branch, plan, run, standing)` judges each
  repetition number *n* of the plan:
  - `standing` is `NOT_LANDED`: only a failed job yields an outcome
    (`FAILED`); no repetition counts.
  - `run is None` (pending) or `run.jobs is None`: every repetition is
    `LANDED` when `standing` is `LANDED` (a `success` run), else `LANDING`.
  - Otherwise, over the jobs for *n* on each OS in plan order: any in
    `FAILED_CONCLUSIONS` → `FAILED`; else any not `completed`, or absent
    from an in-flight run → `LANDING`; else all `success` → `LANDED`; else
    the first OS whose job did not succeed decides: `skipped` → `SKIPPED`,
    absent from a completed run → `MISSING`, any other conclusion →
    `CANCELLED`. The outcome names the deciding job (its expected name when
    absent; the first OS's job when all succeeded or all pending).
- `AttemptRepetitions.landed`, `settled` (counts) and `not_landed` (the
  outcomes with a reason: `CANCELLED`, `FAILED`, `SKIPPED`, `MISSING`).
- `ArmAttempt.repetitions` passes its standing.
  `ArmHistory.landed_repetitions` and `settled_repetitions` sum
  `attempt.repetitions.landed` / `.settled`.
- `ArmHistory.settled_repetitions_besides(branches: Collection[ExperimentBranch])`:
  `settled_repetitions` leaving out the given attempts.

**Tests** (`test_history.py`), red first, the first direct `ArmHistory` tests:

- Criterion 4: one attempt, reps 1–5 on `ubuntu-latest`, run `failure`, gate
  `success`, rep 1 `success`, reps 2–5 `cancelled`: landed 1, settled 1
  (fails on current code: 5 and 5).
- Criterion 5: gate passed, repetition `failure`: landed 0. **Deliberate
  change**: the `GATE_PASSED` row of
  `test_a_completed_run_that_did_not_succeed_is_classified_by_its_gate`
  (`test_runs.py:272-301`) pins the defect at the run level; the row is
  kept as a classification (state `GATE_PASSED` still means "the gate
  passed") but the criterion is now asserted at the history level here,
  and the test is renamed
  `test_a_completed_run_that_did_not_succeed_is_classified_by_its_gate_and_carries_its_jobs`
  with an added assertion that the failed repetition job is carried.
- Criterion 13: in-flight run, gate passed, jobs listing lacks rep 2: rep 2
  counts landed, not settled.
- Criterion 14: in-flight run, rep 1 `queued`, rep 2 `in_progress`, rep 3
  `cancelled`: landed 2, settled 0.
- Criterion 15: no run, pushed under 5 minutes ago: landed = carried,
  settled 0 (passes before and after).
- Criterion 16: completed `success` run, `jobs is None`: landed and settled
  = carried.
- `skipped` and a missing job in a completed run: not landed, reasons
  `skipped` and `missing`.
- A rejected attempt with a `success` repetition job lands nothing.
- Two-OS plan: both `success` → landed and settled; macOS `success`,
  Ubuntu `queued` → landed, not settled; macOS `cancelled`, Ubuntu
  `success` → not landed with reason `cancelled` naming the macOS job;
  Ubuntu job absent from a completed run → `missing`.
- `settled_repetitions_besides` leaves out an in-flight attempt's settled
  repetitions.

#### 3. The push counts from the same judgement

**File**: `tasks/ci_experiment/push.py`
**Changes**:

- `_push_step` builds `AwaitingRuns` with
  `histories[arm].settled_repetitions_besides(awaited branches)`.
- `_settle` adds `judged.landed` of each awaited run, where
  `judged = AttemptRepetitions.judged(awaited.branch, awaited.plan, run,
  run_standing(run))`, computed once and reused by the Phase 1 failure
  check; the `AttemptRunState.GATE_PASSED` sum is removed. The progress line
  format is unchanged in this phase.

#### 4. Push and `runs` tests (red first)

**Files**: `test_push.py`, `test_commands.py`
- Criterion 2 (top-up part): baseline attempt 1, rep 1, run `failure`, gate
  `success`, rep 1 `cancelled` with a `runner_name` in the job record;
  `--arm baseline --repetitions 1 --dry-run` plans `RepetitionRange(2, 2)`.
- Criterion 3: baseline attempt 1 reps 1–5 on `ubuntu-latest`, rep 1
  `success`, reps 2–5 `cancelled`; `--arm baseline --repetitions 5
  --dry-run` plans attempt 2 carrying `RepetitionRange(6, 9)`.
- Criterion 11 (top-up part): only `cancelled` (with and without a runner)
  and `skipped` repetitions not landed → a `WouldPush` with the top-up.
- Two-OS: an attempt on two OSes whose macOS rep 1 was `cancelled` and
  Ubuntu rep 1 succeeded is topped up with rep 2 on a dry run.
- Counted once while awaited: a macOS attempt in flight carrying reps 1–2,
  with rep 1's job already `success` and rep 2 `in_progress`, scripted to
  complete with both `success`; after the push waits on it, its progress
  line reports `baseline 2`, not 3.
- Criterion 18 (totals): the 13 attempts of the work item's Context table,
  seeded on `macos-latest` with slug `e1-release-guard-macos`, each one
  repetition numbered as its attempt; gate-failed runs seeded with the
  unexpanded matrix job `skipped`; `runs_with` ends with
  `baseline: 1 landed repetitions` and `candidate: 2 landed repetitions`
  (the current code gives 6 and 5).
- API cost: a `runs` world with one attempt in flight, one completed
  `success`, one gate-rejected and one with no run, asserting the request
  count is 4 listings + 2 jobs listings (in-flight, rejected) + 1
  annotations read.
- **Deliberate change**: the last `LANDING_STATES` row
  (`test_push.py:958-966`), `{"conclusion": "failure", "gate": "success"}`
  with no repetition jobs, encodes "a gate-passed run lands every
  repetition". It gains a `cancelled` repetition job, so it no longer
  lands, and `test_landed_repetitions_follow_each_attempts_run` now expects
  candidate/8 to carry `RepetitionRange(8, 12)` instead of `(8, 11)`.
- **Deliberate change**: `_runs_world` (`test_commands.py:365-407`) seeds
  candidate/1 (reps 1–5, run `failure`, gate `success`) with no repetition
  jobs. It gains jobs: reps 1–3 `success`, rep 4 `cancelled`, rep 5 absent.
  `test_runs_lists_each_attempt_then_each_arms_landed_repetitions` expects
  `candidate: 5 landed repetitions` instead of 7 (3 landed + candidate/3's
  2 pending); its candidate/1 line changes in Phase 3. Its request count
  `5 + 3 + 2` is unchanged.

#### 5. Documentation of the rule and the cost

**Files**: `tasks/README.md`, `tasks/ci_experiment/commands.py`
**Changes**:

- README `--repetitions` (`:1580-1587`): a landed repetition is one whose
  every job (one per OS) concluded `success`, or which is pending: its
  attempt was pushed under 5 minutes ago and has no run listed yet, or one
  of its jobs is queued or in progress, or its run is in flight and the job
  is not yet listed. A repetition whose jobs were cancelled, skipped or
  missing from a completed run is owed again; a failed one refuses.
- README **API requests** (`:1694-1700`): building an arm's history, for a
  push or `ci-experiment:runs`, costs one request per attempt, one more per
  100 jobs of each run that is in flight or did not succeed, and one more
  for each rejected attempt's gate reasons; polling a run costs one request.
- `runs` docstring (`commands.py:339-346`): "Networked: reads GitHub with
  the gh login: one request per attempt, one more for the jobs of each run
  in flight or not succeeded, and one for each rejected attempt's gate
  reasons."

### Success Criteria:

#### Automated Verification:

- [ ] The new tests fail before the production change and pass after:
      `mise run test:unit:tasks --filter "test_runs or test_history or test_push or test_commands or test_schedule"`
- [ ] The polling request-count test passes unchanged:
      `mise run test:unit:tasks --filter test_polling_counts_every_request_until_the_hours_limit`
- [ ] PP-1052's tests pass unchanged:
      `mise run test:unit:tasks --filter "named_on_git or test_vcs"`
- [ ] All task unit tests pass: `mise run test:unit:tasks`
- [ ] Format, lint and types pass: `mise run build-system:check`
- [ ] The full local CI mirror exits 0: `mise run`

#### Manual Verification:

- [ ] Read-only tally: for each run of the Context table, `gh run view <id>
      --repo atomicinnovation/accelerator --json jobs --jq '.jobs[] |
      [.name, .conclusion] | @tsv'`; record per arm the runs whose repetition
      job concluded `success`.
- [ ] `mise run ci-experiment:runs -- --slug e1-release-guard-macos`
      reports exactly those totals (baseline 1, candidate 2 as of
      2026-12-23, unless more have run since). This reads GitHub with GET
      requests only and fetches the experiment bookmarks into the local jj
      repository.
- [ ] The README's `--repetitions` and API-request paragraphs read
      correctly against the code.

---

## Phase 3: Name Each Repetition That Did Not Land

### Overview

`ci-experiment:runs` and the push's progress line after waiting on a run
list each repetition that did not land with its reason and job, only when
one did not. Then the live experiment is checked.

### Changes Required:

#### 1. One description of a repetition that did not land

**File**: `tasks/ci_experiment/history.py`
**Changes**: `RepetitionOutcome.described` gives
`rep <n> <reason> (<job>)`, and `AttemptRepetitions.not_landed_described`
gives `not landed: ` followed by each, comma-separated, or `None` when every
repetition landed or is landing.

#### 2. `ci-experiment:runs`

**File**: `tasks/ci_experiment/commands.py`
**Changes**: `runs_with` builds the `ArmHistory` before the attempt lines and
reads each `ArmAttempt`; an attempt with any repetition not landed gets
`; <landed> of <carried> repetitions landed; not landed: ...` appended to
its unchanged line. An attempt whose repetitions all landed (or are
landing) keeps PP-1052's line exactly. It never refuses.

#### 3. The push's progress line

**File**: `tasks/ci_experiment/push.py`
**Changes**: `_settle` reports
`<branch> run <id> <state>; landed repetitions: <counts>`, followed by
`; not landed: ...` when the awaited run left a repetition not landed. The
gate outcome stays in `<state>` (`gate passed`, `rejected by its gate`,
...).

#### 4. Tests (red first)

**Files**: `test_commands.py`, `test_push.py`
- Criterion 1: baseline/1, one rep, run `failure`, gate `success`, rep 1
  `cancelled` with no runner name: the attempt line contains `0 of 1`,
  `rep 1`, `cancelled` and the job
  `aa-check-cli / baseline / ubuntu-latest / rep 1`; the total is
  `baseline: 0 landed repetitions`.
- Criterion 2 (runs part): as 1 with a runner name on the job: same tokens.
- Criterion 10: the criterion-6 history: `runs_with` returns (exit 0) and
  the attempt line names `rep 3`, `failed` and its job.
- Criterion 12: a `skipped` repetition job, and a completed run missing
  repetition 2's job: the line names `skipped` and `missing` with the
  repetition numbers.
- Criterion 17: `_at_peak`, `_macos_request(repetitions=1)`, baseline/1
  scripted `RunScript(conclusion="failure", repetitions={1: "cancelled"})`:
  the progress line for baseline/1 contains `gate passed`, `baseline 0`,
  `rep 1`, `cancelled` and its job; a later push carries baseline
  `RepetitionRange(2, 2)`.
- Criterion 18 (full): the Context-table world's lines name each cancelled
  repetition with `cancelled`; gate-failed attempts carry no detail.
- Two-OS: an attempt whose macOS rep 1 was cancelled and Ubuntu rep 1
  succeeded lists `rep 1 cancelled` with the macOS job only.
- **Deliberate change**:
  `test_runs_lists_each_attempt_then_each_arms_landed_repetitions` now
  expects candidate/1's line to end
  `; 3 of 5 repetitions landed; not landed: rep 4 cancelled (...), rep 5
  missing (...)` (asserted as tokens).
- `test_runs_lists_a_top_up_also_named_on_git_once` passes unchanged
  (criterion 20, decision 1).

#### 5. README

**File**: `tasks/README.md`
**Changes**: `ci-experiment:runs` (`:1588-1590`): for an attempt with a
repetition that did not land, the line adds how many landed and each that
did not, with its reason (`cancelled`, `failed`, `skipped`, `missing`) and
job; each arm's total is its landed repetitions. In the macOS alternation
paragraph, each line after a run names the repetitions that did not land.

### Success Criteria:

#### Automated Verification:

- [ ] The new tests fail before the production change and pass after:
      `mise run test:unit:tasks --filter "test_history or test_push or test_commands"`
- [ ] PP-1052's `runs` test passes unchanged:
      `mise run test:unit:tasks --filter test_runs_lists_a_top_up_also_named_on_git_once`
- [ ] All task unit tests pass: `mise run test:unit:tasks`
- [ ] Format, lint and types pass: `mise run build-system:check`
- [ ] The full local CI mirror exits 0: `mise run`

#### Manual Verification:

All GitHub access here is read-only: `gh api` / `gh run view` GET requests,
`ci-experiment:runs`, and a push `--dry-run`, which reads and pushes
nothing. No experiment push is made.

- [ ] Re-tally per arm the runs of `e1-release-guard-macos` whose repetition
      job concluded `success` (as in Phase 2).
- [ ] `mise run ci-experiment:runs -- --slug e1-release-guard-macos`
      reports exactly those totals, lists each cancelled repetition with
      `cancelled` and its job, and prints no detail for gate-rejected
      attempts.
- [ ] `mise run ci-experiment:push -- --slug e1-release-guard-macos
      --repetitions 5 --dry-run` plans 5 minus the landed count for each
      arm, or refuses with exit 1 naming the job if a repetition has since
      failed.
- [ ] If the experiment no longer exists, record that the Context-table
      fixture test (criterion 18) stands in for this check.

---

## Testing Strategy

### Unit Tests:

- `test_runs.py`: job reading (all pages, in-flight via `run_for` only),
  request counts per read.
- `test_history.py`: every repetition standing, single- and two-OS, landed
  and settled sums, failed repetitions, `settled_repetitions_besides`.
- `test_push.py`: refusals (recorded, dry run, waited-on, cancelled run,
  other arm, two-OS), top-ups after cancelled or skipped repetitions, the
  alternating progress line and the counted-once case.
- `test_commands.py`: `runs` lines and totals, the Context-table fixture,
  the request cost, the exit-code guard.

### Integration Tests:

- The alternating push tests over `World` exercise `RunTracker`, the
  waiter, `_settle` and the next push end-to-end at the `gh api` level.
- PP-1052's real-jj tests (`test_vcs.py`, `test_runs_lists_a_top_up_also_named_on_git_once`,
  `test_a_top_up_also_named_on_git_is_counted_once_in_planning`) stay
  unchanged.

### Manual Testing Steps:

1. Tally the live experiment's successful repetition jobs with `gh run
   view` (read-only).
2. Compare with `ci-experiment:runs -- --slug e1-release-guard-macos`.
3. Compare the `--dry-run` plan with 5 minus each arm's count.

## Performance Considerations

- No extra request for a run under 100 jobs that is completed and did not
  succeed: the listing already read for the gate is read in full.
- One extra request per in-flight attempt when a history is built; none per
  poll, and none when the waiter lists a freshly pushed run.

## Migration Notes

None in code. Once merged, landed counts of in-flight experiments may fall
and an experiment with a failed repetition refuses further pushes; tell the
PP-1043 operator and any other in-flight experiment's operator.

## References

- Work item: `meta/work/drafts/draft-aeztay-count-a-repetition-as-landed-only-when-its-job-ran.md`
- Research: `meta/research/codebase/2026-12-23-count-a-repetition-as-landed-only-when-its-job-ran.md`
- PP-1052 plan: `meta/plans/2026-12-22-PP-1052-count-a-topped-up-attempt-once.md`
- Classification: `tasks/ci_experiment/runs.py:212-267`
- Counting: `tasks/ci_experiment/history.py:97-209`
- Settling: `tasks/ci_experiment/push.py:244-295`, `:421-466`
- Fakes: `tests/unit/tasks/ci_experiment/push_world.py:291-409`
