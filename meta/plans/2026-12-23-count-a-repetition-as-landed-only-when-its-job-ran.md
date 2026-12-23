---
type: "plan"
id: "2026-12-23-count-a-repetition-as-landed-only-when-its-job-ran"
title: "Count a Repetition as Landed Only When Its Job Ran Implementation Plan"
date: "2026-12-23T01:26:10+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:PP-1062"
parent: "work-item:PP-1062"
derived_from: ["codebase-research:2026-12-23-count-a-repetition-as-landed-only-when-its-job-ran"]
relates_to: ["work-item:PP-1052", "work-item:PP-1015", "work-item:PP-1043", "plan:2026-12-22-PP-1052-count-a-topped-up-attempt-once"]
tags: ["build-system", "ci", "experiments"]
revision: "58e8d8ea1ae9de92fd0ce0dbc480c95d417ffb6c"
repository: "accelerator"
last_updated: "2026-12-23T01:57:02+00:00"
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
2. Count landed repetitions by their own jobs (the core fix), and stop an
   alternating push that a lasting runner shortage keeps cancelling.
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
- `AwaitingRuns.landed` (`push.py:248-252`) and `PushedAlternating.landed`
  (`push.py:371`) both start from `settled_repetitions` of the histories the
  step was built from; `_settle` adds the awaited runs to that start.
- `runs_with` (`tasks/ci_experiment/commands.py:382-407`) prints one line
  per attempt and a total per arm from `ArmHistory.landed_repetitions`;
  `_run_line` (`commands.py:410`) reads a rejected attempt's gate reasons.
  A push's history never reads gate reasons.
- The repetition job name is written by `name_by_repetition`
  (`tasks/ci_experiment/generator.py:248-262`) as
  `<slug> / <arm> / ${{ matrix.os }} / rep ${{ matrix.rep }}`; GitHub expands
  it to `<slug> / <arm> / <os> / rep <n>`. When the gate fails, the matrix
  is listed as one `skipped` job with the unexpanded name. The gate job's
  name is shared by the generator and `RunTracker` through its own module,
  `gate_job.py`; the matrix axis names live in `run_plan.py`.
- A plan carries the same repetition numbers on every OS
  (`ExperimentRunPlan.os_counts`, `run_plan.py:65`), so a repetition number
  has one job per OS.
- The waiter (`RunWaiter`, `tasks/ci_experiment/schedule.py:109-170`) polls
  `run_status` every 30 s, and calls `run_for` both while waiting for a
  pushed attempt's run to be listed and when it does not yet know a run id.
- The alternating loop (`push_experiment`, `push.py:216-228`) repeats
  push step and settle until a step pushes nothing or refuses; the hourly
  request limit (`API_REQUEST_LIMIT = 1000`, a rolling hour,
  `api_requests.py:16`) refuses with exit 75 when reached.
- The fakes (`tests/unit/tasks/ci_experiment/push_world.py:291-409`) give
  every scripted repetition job no name, conclusion `success`, and a
  `started_at`/`completed_at` span of `REPETITION_DURATION` that the macOS
  job-hours budget (`budget.py:272-287`) reads; `RunScript` is a plain
  (non-frozen) dataclass, and `FakeGitHub.start_run` seeds only the gate
  job.
- Refusals choose their exit code by class (`commands.refused`,
  `commands.py:166-171`); `test_every_refusal_class_is_exercised_by_the_exit_code_test`
  (`tests/unit/tasks/ci_experiment/test_commands.py:255-256`) requires an
  instance of every refusal class in `_refusals()`.

## Desired End State

- A repetition's standing follows its own jobs, as the work item's Expected
  behaviour states, with the multi-OS rule of decision 2: it lands
  and settles only when every OS's job for it concluded `success`.
- `ArmHistory.landed_repetitions` and `settled_repetitions` sum per
  repetition, and `_settle` takes its counts from the same judgement.
- Any repetition job concluded `failure` or `timed_out`, in any arm and any
  run (cancelled and in-flight runs included), makes `ci-experiment:push`
  (dry run or not) refuse with exit 1, naming for each failed repetition the
  attempt branch, its run, the repetition and the job, and saying that the
  slug can no longer be pushed.
- `ci-experiment:runs` keeps PP-1052's line format for an attempt whose
  repetitions all landed, and appends the attempt's landed count and each
  repetition that did not land, with its reason (`cancelled`, `failed`,
  `skipped`, `missing`) and job, only when one did not. When a repetition
  failed it ends by saying the push refuses this slug.
- The alternating push's progress line after waiting on a run states the
  gate outcome, the corrected landed counts and, when any did not land,
  each repetition that did not with its reason.
- A push that waits on 2 attempts in a row whose runs completed with no
  repetition landed and one or more cancelled stops with exit 75, naming the
  likely runner shortage, each cancelled repetition's attempt, run and job,
  and the command that resumes it, rather than running on until the hourly
  request limit refuses.
- Repetition jobs of an in-flight run are read only when a history is built
  (`run_for`), never on a poll or while the waiter lists a fresh run; the
  `runs` docstring and the README state the request cost, and a test pins
  it.
- `tasks/README.md` states the new definition of a landed repetition, the
  failed-repetition refusal and its exit code.

Verify with `mise run test:unit:tasks`, `mise run build-system:check`, the
live read-only check against `e1-release-guard-macos`, and finally
`mise run`.

### Key Discoveries:

- `_gate_job_of` stops at the gate's page; reading every page costs no extra
  request for a run under 100 jobs (`runs.py:251-267`). Reading until a page
  shorter than 100 costs one extra, empty page for a run of exactly 100 or
  200 jobs.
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
  run's settled repetitions in `_settle` would count it twice; the awaited
  attempts must be left out of that starting count.
- `test_reaching_the_request_limit_exactly_pushes_and_leaves_runs_pending`
  and `test_one_request_past_the_limit_pushes_nothing`
  (`tests/unit/tasks/ci_experiment/test_push.py:397-420`) assume listing a
  freshly pushed pair's runs costs exactly 2 requests; the waiter's
  listing calls therefore must not read an in-flight run's jobs.
- PP-1052's real-jj fixture (`jj_experiment.py:248-273`) seeds `success`
  runs only, so its counts are untouched; its `runs` lines stay exact once
  detail is printed only for an attempt with a repetition that did not land.
- A slug's base and candidate are fixed by its recorded history, and the
  failed job stays in that history, so once a repetition fails no later push
  of the slug can succeed.
- `alternating_arm` (`schedule.py:83-85`) picks the arm with fewer landed
  repetitions, baseline on a tie. Under a shortage neither arm lands, so
  the alternation pushes baseline/1, then baseline/2 carrying repetition 2
  (a top-up never reuses a number), and so on: the shortage stop's test
  expects two baseline attempts.
- The generator keeps a job-level `continue-on-error` or `if:` on the job
  under test (`generator.py:30-40` only orders the keys), so today a run can
  conclude `success` with a repetition job failed or skipped (decision 13).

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
- Deriving each attempt's job names from its recorded workflow
  (decision 10).
- Remembering completed runs between the alternating loop's push steps:
  each step re-reads every attempt's run, as today, and now every page of a
  completed run that did not succeed. Under a lasting runner shortage the
  stop of decision 12 bounds how many steps a push takes.

## Implementation Approach

`RunTracker` stays the only reader of GitHub's JSON: it carries the run's
listed jobs on `AttemptRun` as a `RunJobs` value (plain `RunJob`s indexed by
name), or `None` when it did not read them. `history.py` stays the only
place that judges: it knows each attempt's plan, so it gathers each
repetition's expected jobs by `repetition_job_name(branch, os, n)` into a
`RepetitionJobs` value and judges it into a `RepetitionOutcome`. An
unexpanded matrix name is never looked up, so it needs no parser. Each
attempt's `AttemptRepetitions` is judged once, when `ArmHistory.of` builds
the attempt, and `ArmHistory`, `_settle`, `runs_with` and the refusal all
read it.

Each acceptance criterion is a failing test written first. Tests assert
counts, repetition numbers, run ids, job names and reason tokens, not
wording.

## Phase 1: Refuse a Push That Finds a Failed Repetition

### Overview

Read every job of a completed run that did not succeed, find any repetition
job concluded `failure` or `timed_out`, and refuse the push experiment-wide,
whether the failure is in the recorded history or in a run the push waited
on. Counting is unchanged in this phase.

### Changes Required:

#### 1. The repetition job's name in one place

**File**: `tasks/ci_experiment/repetition_job.py` (new), and
`tasks/ci_experiment/generator.py`
**Changes**: A module beside `gate_job.py` that the generator (which writes
the name) and `history.py` (which looks it up) both import, so the counting
model does not depend on workflow generation.

```python
def repetition_job_name(
    branch: ExperimentBranch, os: str, repetition: int
) -> str:
    return _named(branch, os, str(repetition))


def matrix_repetition_job_name(branch: ExperimentBranch) -> str:
    return _named(
        branch,
        f"${{{{ matrix.{OS_AXIS} }}}}",
        f"${{{{ matrix.{REPETITION_AXIS} }}}}",
    )


def _named(branch: ExperimentBranch, os: str, repetition: str) -> str:
    return f"{branch.slug} / {branch.arm} / {os} / rep {repetition}"
```

`name_by_repetition` sets `job["name"] = matrix_repetition_job_name(branch)`.

**Tests** (`tests/unit/tasks/ci_experiment/test_repetition_job.py`), red
first: `test_a_repetition_job_is_named_as_pushed_history_records_it`:
`repetition_job_name(ExperimentBranch("e1-release-guard-macos",
Arm.BASELINE, 3), "macos-latest", 3)` is
`"e1-release-guard-macos / baseline / macos-latest / rep 3"`.
`test_each_job_is_named_for_its_attempt_and_repetition`
(`test_generator.py:384`) stays unchanged and guards the refactor.

#### 1a. A successful run means every repetition succeeded

**File**: `tasks/ci_experiment/generator.py`
**Changes**: The rewrite of the job under test removes its job-level
`continue-on-error` and `if:` keys (decision 13).

**Tests** (`test_generator.py`), red first: a job under test carrying
`continue-on-error: true` and `if: github.event_name == 'pull_request'`
is generated with neither key; a job without them is unchanged.

#### 2. Carry a completed run's jobs on `AttemptRun`

**File**: `tasks/ci_experiment/runs.py`
**Changes**:

- Add `RunJob` (frozen: `name: str`, `status: str`, `conclusion: str | None`)
  and `RunJobs` (frozen: `by_name: Mapping[str, RunJob]`, built by
  `RunJobs.of(jobs)`, with `named(name) -> RunJob | None`), so a lookup is
  one dictionary read. `AttemptRun.jobs: RunJobs | None = None`, `None`
  meaning "not read".
- Replace `_gate_job_of` with `_jobs_of(branch, run_id)`, which reads every
  page of the listing (stopping on a page shorter than `PAGE_SIZE`), checks
  the gate job's id with `_id_of` on the page it is found (where the
  endpoint is known), and returns the `RunJobs` and the gate job's id.
  `_classified` decides the state from the gate among them and keeps every
  job on the `AttemptRun`. A `success` or `startup_failure`
  run still makes no jobs request and carries `jobs=None`.

**Tests** (`tests/unit/tasks/ci_experiment/test_runs.py`), red first:

- A completed `failure` run's `AttemptRun.jobs` holds its gate and its
  repetition job, with their names, statuses and conclusions, found by
  `named`.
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
- `RepetitionJob` (frozen: `name: str`, `observed: str`): the job that
  decided a repetition's reason and what GitHub showed for it (its
  conclusion, or its status when it never completed).
- `RepetitionOutcome` (frozen: `repetition: int`,
  `standing: RepetitionStanding`, `job: RepetitionJob | None`), built only
  through `RepetitionOutcome.reasoned(n, standing, job)` and
  `RepetitionOutcome.unreasoned(n, standing)`, so a reasoned outcome always
  has its job and no other outcome has one.
- `RepetitionJobs` (frozen): one repetition's expected jobs, a tuple of
  `(name, RunJob | None)` in the plan's OS order, with `failed_job` (the
  first whose conclusion is in `FAILED_CONCLUSIONS`). It grows the other
  queries in Phase 2.
- `AttemptRepetitions` (frozen: `branch: ExperimentBranch`,
  `run_id: int | None`, `run_in_flight: bool`,
  `outcomes: tuple[RepetitionOutcome, ...]`), holding the attempt's
  identity once, with three constructors whose signatures do not change in
  Phase 2: `judged(branch, plan, run: AttemptRun)` for a listed run, and
  `awaiting_listing(branch, plan)` and `never_listed(branch, plan)` for an
  attempt with no run, which `ArmHistory.of` chooses between from the
  `AttemptStanding` it has already worked out (so the 5-minute patience
  rule stays in `standing_of`). In this phase `judged` yields a `FAILED`
  outcome, naming the failed job, for each repetition whose
  `RepetitionJobs.failed_job` is set, and nothing else; a run with
  `jobs is None` and the two unlisted constructors yield no outcomes.
  `failed` gives the failed outcomes.
- `ArmAttempt` gains a `repetitions: AttemptRepetitions` field, judged once
  in `ArmHistory.of`. `ArmHistory.failed_attempts` gives each attempt's
  `AttemptRepetitions` that has a failed outcome.
- `FailedRepetitionError(ChangeRequiredError)` built from those
  `AttemptRepetitions` and a `start_again` command. It says the slug can no
  longer be pushed: every later push of it refuses, so fix the task, then
  start a new slug. It gives the reason per arm that failed: for the
  candidate, a failed task rules the candidate out; for the baseline, the
  base's task failed, so the experiment has no valid baseline. It lists each
  failed repetition as `<branch> run <id> repetition <n>: <job>`, adding,
  for a run still in flight, that it is still in progress and
  `gh run cancel <id>` stops it (reached once Phase 2 reads in-flight runs'
  jobs). It ends with `start_again` (decision 15).
- `require_no_failed_repetition(attempts: Iterable[AttemptRepetitions],
  start_again: str)`, raising it when any attempt has a failed outcome.
- `ExperimentSettings.new_slug_command(repetitions)`
  (`tasks/ci_experiment/design.py`): the first-push command with every
  recorded setting a first push needs (`--base`, `--candidate`, `--job`,
  each `--os`, and the timeout and cache-policy flags as recorded) and
  `--slug <new-slug>`.

**Tests** (`tests/unit/tasks/ci_experiment/test_history.py`), red first,
building `ArmHistory.of` from `AttemptRun`s with `RunJobs`:

- A `failure` job for repetition 3 makes `failed_attempts` name
  repetition 3, the attempt's branch, its run id and the job name; so does
  `timed_out`.
- Two failed repetitions in one attempt give two outcomes.
- `cancelled`, `skipped` and a missing job give no failed repetition.
- Two-OS plan (`macos-latest` and `ubuntu-latest`): `success` on macOS and
  `failure` on Ubuntu gives a failed repetition naming the Ubuntu job;
  `queued` on macOS and `failure` on Ubuntu is failed too.
- A run concluded `cancelled` (state `CANCELLED`) whose repetition 2 job
  failed gives a failed repetition.
- An attempt pushed under 5 minutes ago with no run, and one never listed,
  give no failed repetition (and no error).

#### 4. Refuse in the push

**File**: `tasks/ci_experiment/push.py`
**Changes**:

- In `_push_step`, right after `settings` is worked out from the histories
  and before the `AwaitingRuns` return, call `require_no_failed_repetition`
  over both arms' `failed_attempts` with
  `settings.new_slug_command(request.repetitions)`, so it covers a dry run,
  both arms and the recorded history, and pushes nothing. `AwaitingRuns` and
  `PushedAlternating` carry that command as `start_again` for `_settle`.
- `_settle` reads as named steps in this order: wait for the runs, judge
  each awaited run with `AttemptRepetitions.judged(awaited.branch,
  awaited.plan, run)`, `require_no_failed_repetition` over them with the
  step's `start_again`, report the progress lines, then `_require_landed`. Refusing
  before reporting keeps a landed count that this phase still works out per
  attempt off the line just before the refusal; refusing before
  `_require_landed` names a cancelled run's failed repetition rather than
  raising `RunCancelledError`.

#### 5. Fakes that name and vary repetition jobs

**File**: `tests/unit/tasks/ci_experiment/push_world.py`
**Changes**:

- `repetition_job(branch, os, repetition, *, job_id, status="completed",
  conclusion="success", started_at, completed_at)`: a `job_record` named by
  `repetition_job_name`, keeping the start and completion times the budget
  reads.
- `RunScript.repetitions: Mapping[int, str] =
  dataclasses.field(default_factory=dict)`: the conclusion of each named
  repetition's jobs on every OS; `RunScript.other_repetitions: str =
  "success"` for any not named.
- `_repetitions_of` yields one `repetition_job` per OS and repetition number
  of the plan, with the scripted conclusions and the same
  `REPETITION_DURATION` span as today.
- `FakeGitHub.start_run(..., repetition_jobs: Sequence[dict] = ())` appends
  the given jobs after the gate job (seeding a jobs list even when there is
  no gate, for in-flight runs in Phase 2).

The budget tests' macOS job-hour readings stay unchanged, which shows the
fake still spans each job.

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
  `ci-experiment/aa-check-cli/candidate/2`, the run id, `repetition 3` and
  the job name `aa-check-cli / candidate / ubuntu-latest / rep 3`.
- Criterion 7: a recorded run concluded `cancelled`, gate `success`, rep 2
  `failure`: exit 1 naming that attempt, repetition 2 and its job.
- Criterion 7 while waiting: `_at_peak(world)`, `world.default_script =
  RunScript()`, candidate/1 scripted `RunScript(conclusion="cancelled",
  repetitions={1: "failure"})`; `_macos_request()`: exit 1, the message
  names `repetition 1` and `... / candidate / macos-latest / rep 1`, which
  `RunCancelledError` never names.
- Criterion 8: baseline attempt with a failed rep 1 at its target, candidate
  short; `--repetitions 5`: exit 1 naming the baseline job; the message
  contains `no valid baseline` and not `rules the candidate out`; nothing
  pushed.
- Criterion 9: `_at_peak(world)`, `world.default_script = RunScript()`,
  candidate/1 scripted `RunScript(conclusion="failure",
  repetitions={1: "failure"})`; `_macos_request()`: exit 1, two pushes only
  (baseline/1 and candidate/1), the message names candidate/1, its run id,
  repetition 1 and `... / candidate / macos-latest / rep 1`, and no
  progress line was reported for candidate/1's run, which shows `_settle`
  refused before the next push step could.
- Starting again: the criterion-6 refusal ends with a command containing
  `--slug <new-slug>`, `--job` with the recorded job and `--os` with the
  recorded OS.
- Several failed: a failed rep in each arm's recorded history: exit 1, the
  message names both branches, both run ids, both repetitions and both
  jobs.
- No refusal for cancelled or skipped: a history whose only non-success
  repetition jobs are `cancelled` (seeded with and without a
  `runner_name` key) and `skipped` plans a `WouldPush` on a dry run.
- Two-OS: an attempt on `macos-latest` and `ubuntu-latest` whose Ubuntu
  rep 1 job failed refuses a dry run, naming the Ubuntu job.

#### 8. README

**File**: `tasks/README.md`
**Changes**:

- After the paragraph following the alternation example (`:1661-1663`),
  whose stops name a command that resumes them, add its own sentence: the
  push also stops for good on a failed repetition (see **Failed
  repetitions**).
- In `--repetitions` (`:1583-1585`), "re-running any push of a slug resumes
  it" gains "unless a repetition failed (see **Failed repetitions**)".
- Add a **Failed repetitions** paragraph near **Exit codes**: any
  repetition job concluded `failure` or `timed_out`, in either arm and in
  any completed run, cancelled runs included, makes every
  `ci-experiment:push`, dry runs included, refuse with exit 1 naming the
  attempt, its run, the repetition and the job. The slug can no longer be
  pushed, because the failed job stays in its history: fix the task, then
  start a new slug; the refusal ends with the first-push command for one.
  A failed candidate task rules the candidate out; a failed baseline task
  leaves the experiment without a valid baseline. `ci-experiment:runs` does
  not refuse.
- Where the README describes the job under test, add that the experiment
  removes its job-level `continue-on-error` and `if:` (decision 13).
- Add "a failed repetition" to the exit-1 list (`:1710-1713`).

### Success Criteria:

#### Automated Verification:

- [x] The new tests fail before the production change and pass after:
      `mise run test:unit:tasks --filter "test_repetition_job or test_generator or test_runs or test_history or test_push or test_commands"`
- [x] All task unit tests pass, PP-1052's included:
      `mise run test:unit:tasks`
- [x] Format, lint and types pass: `mise run build-system:check`
- [x] The full local CI mirror exits 0: `mise run`

#### Manual Verification:

- [x] Read-only: `gh api "repos/atomicinnovation/accelerator/actions/runs/51145425368/jobs" --jq '.jobs[].name'`
      lists `e1-release-guard-macos / baseline / macos-latest / rep 3`,
      exactly what `repetition_job_name` gives for that attempt.
- [x] The refusal message, printed from the criterion-6 and criterion-8
      tests' refusals, names the attempt, its run, the repetition and the
      job, says the slug can no longer be pushed, tells the operator to fix
      the task and start a new slug, and gives the right arm's reason.
- [x] `tasks/README.md` renders the new paragraph and exit-code entry.

---

## Phase 2: Count Landed Repetitions by Their Own Jobs

### Overview

Judge every repetition as landed, landing, or not landed with a reason,
and sum the arm's counts per repetition. Read an in-flight run's jobs when a
history is built, never when polling or listing a fresh run. `_settle` takes
its counts from the same judgement, and the push stops after 2 attempts in a
row lost to cancellation (decision 12).

### Changes Required:

#### 1. Read an in-flight run's jobs only when building a history

**Files**: `tasks/ci_experiment/runs.py`, `tasks/ci_experiment/schedule.py`
**Changes**:

- `_latest_listed_run(branch)` lists the branch's latest run;
  `_classified` never reads an in-flight run's jobs; a named step,
  `_with_in_flight_jobs(run)`, reads them. `run_for` is
  `_with_in_flight_jobs(_classified(_latest_listed_run(branch)))`;
  `run_listed_for(branch)` and `run_status` skip that last step, so no flag
  is passed through `_classified`.
- An in-flight run read by `run_for` keeps `state = IN_FLIGHT` whatever its
  listed gate concluded.
- `RunTracking` gains `run_listed_for`; `RunWaiter.wait_until_listed` and
  `_current_run` call it instead of `run_for`.
- `ScriptedTracker` (`tests/unit/tasks/ci_experiment/test_schedule.py:163`)
  gains `run_listed_for`, delegating to its scripted runs, and its `run_for`
  raises, so a waiter that reads a history-style run fails its tests.

**Tests** (`test_runs.py`, `test_schedule.py`), red first:

- An in-flight run read by `run_for` carries its listed jobs: two calls;
  parametrised over a listed gate concluded `success` and `failure`, its
  state stays `IN_FLIGHT`.
- An in-flight run whose jobs listing has 100 jobs on page 1 and one on
  page 2, read by `run_for`, makes three calls and carries the page-2 job.
- An in-flight run read by `run_listed_for`, or by `run_status`, makes
  exactly one call and carries `jobs is None`.
- A completed `failure` run read by `run_listed_for` has the same state and
  jobs as by `run_for`, in two calls.
- The waiter's listing and polling tests pass with `ScriptedTracker.run_for`
  raising.
- **Deliberate change**: the `queued` and `in_progress` rows of
  `test_a_run_needing_no_jobs_listing_is_classified_from_the_run_alone`
  (`test_runs.py:228-247`) encode "an in-flight run needs no jobs listing";
  they move to the tests above. The completed rows stay.

#### 2. Judge each repetition

**File**: `tasks/ci_experiment/history.py`
**Changes**:

- `RepetitionStanding` gains `LANDED = "landed"`, `PENDING = "pending"`,
  `CANCELLED = "cancelled"`, `SKIPPED = "skipped"`, `MISSING = "missing"`
  and `ATTEMPT_NOT_LANDED = "attempt not landed"`, with `counts` (`LANDED`
  or `PENDING`), `settled` (`LANDED`) and `reasoned` (`CANCELLED`,
  `FAILED`, `SKIPPED`, `MISSING`). "Pending" is the one word for a
  repetition that counts but has not settled, in the enum, the queries, the
  counter and the output; an attempt that is `AttemptStanding.PENDING` (no
  run listed yet) has all its repetitions pending.
- Extract `run_standing(run: AttemptRun) -> AttemptStanding` from
  `standing_of` (which keeps its signature and delegates for a listed run).
  `AttemptStanding.counts` is deleted (decision 14).
- `RepetitionJobs` gains `run_in_flight`, and the queries `pending` (in an
  in-flight run, a job absent or not `completed`), `all_succeeded` and
  `first_unsuccessful` (the first, in plan order, absent or not `success`),
  and `verdict() -> tuple[RepetitionStanding, RepetitionJob | None]`, which
  reads as decision 2 in order: `failed_job` → `FAILED`; else `pending` →
  `PENDING`; else `all_succeeded` → `LANDED`; else `first_unsuccessful`
  decides: `skipped` → `SKIPPED`, absent → `MISSING`, any other conclusion,
  or a status other than `completed` (decision 11) → `CANCELLED`, its
  `RepetitionJob.observed` being that conclusion or status.
  `AttemptRepetitions.judged` turns each verdict into a `RepetitionOutcome`
  with its repetition number.
- `AttemptRepetitions` now yields one outcome per repetition number:
  - `judged(branch, plan, run)` takes the standing from `run_standing(run)`,
    and decides in this order. `NOT_LANDED`: with `jobs is None` (a
    `startup_failure` run) every repetition is `ATTEMPT_NOT_LANDED`;
    otherwise each repetition is `FAILED` when its `failed_job` is set, else
    `ATTEMPT_NOT_LANDED`. `LANDED` with `jobs is None` (a `success` run):
    every repetition is `LANDED`. `AttemptStanding.LANDING` with
    `jobs is None`: it raises
    `InFlightJobsNotReadError`, so a history can only be built from
    `run_for`. Otherwise each repetition's `RepetitionJobs` gives its
    verdict.
  - `awaiting_listing(branch, plan)` is `PENDING` for every repetition;
    `never_listed(branch, plan)` is `ATTEMPT_NOT_LANDED`.
- `InFlightJobsNotReadError` subclasses `RuntimeError`, outside the refusal
  classes: it marks a defect in the harness, surfaces with a traceback, and
  is not listed in `_refusals()`.
- `AttemptRepetitions.landed`, `settled`, `pending` (counts),
  `not_landed` (every reasoned outcome, `FAILED` included, in repetition
  order), `cancelled` (the `CANCELLED` outcomes) and
  `lost_to_cancellation`: the run completed (`run_in_flight` false), none
  of its repetitions landed, and one or more were cancelled.
- `ArmHistory.landed_repetitions` and `settled_repetitions` sum
  `attempt.repetitions.landed` / `.settled`.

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
  `test_an_unsuccessful_run_is_classified_by_its_gate_and_carries_its_jobs`
  (shortened to fit the 80-column limit) with an added assertion that
  every listed job, the failed repetition job included, is carried.
- Criterion 13: in-flight run, gate passed, jobs listing lacks rep 2: rep 2
  counts landed, not settled.
- Criterion 14: in-flight run, rep 1 `queued`, rep 2 `in_progress`, rep 3
  `cancelled`, rep 4 `success`: landed 3, settled 1.
- Decision 7: in-flight run, rep 1 `failure`, rep 2 `queued`: rep 1 is
  `FAILED` (failure wins over the run being in flight).
- Criterion 15: no run, pushed under 5 minutes ago: landed = carried,
  settled 0 (passes before and after).
- Criterion 16: completed `success` run, `jobs is None`: landed and settled
  = carried.
- An in-flight run with `jobs is None` raises `InFlightJobsNotReadError`.
- A `startup_failure` run (`jobs is None`): landed 0, no failed repetition,
  no error.
- `skipped` and a missing job in a completed run: not landed, reasons
  `skipped` and `missing`.
- Decision 6, parametrised over `neutral`, `stale` and `action_required`:
  landed 0, reason `cancelled`, the observed conclusion kept, no failed
  repetition.
- Decision 11: a `queued` job in a completed run: landed 0, reason
  `cancelled`, status `queued` kept.
- A rejected attempt with a `success` repetition job lands nothing; its
  outcomes are `ATTEMPT_NOT_LANDED`.
- Two-OS plan: both `success` → landed and settled; macOS `success`,
  Ubuntu `queued` → landed, not settled; macOS `cancelled`, Ubuntu
  `success` → not landed with reason `cancelled` naming the macOS job;
  Ubuntu job absent from a completed run → `missing`.
- Plan order: a plan listing `ubuntu-latest` before `macos-latest`, Ubuntu
  `skipped` and macOS `cancelled`: reason `skipped`, naming the Ubuntu job.
- `test_an_attempt_is_lost_to_cancellation_when_its_completed_run_landed_none`
  (named to fit the 80-column limit),
  parametrised: a completed run with every repetition `cancelled`
  is; so is one with rep 1 `cancelled` and rep 2 `skipped`. Not lost: one
  rep `success` and one `cancelled`; every rep `skipped`; a `startup_failure`
  run; a run cancelled as a whole (its outcomes are `ATTEMPT_NOT_LANDED`);
  an in-flight run with rep 1 `cancelled` and rep 2 `queued`. Lost too,
  as decision 6 treats it as cancelled: every rep `action_required`.

#### 3. The push counts from the same judgement

**File**: `tasks/ci_experiment/push.py`
**Changes**:

- `AwaitingRuns` and `PushedAlternating` rename `landed` to
  `settled_besides_awaited`, built by one function,
  `_settled_besides(histories, awaited)`, which sums each arm's settled
  repetitions over the attempts not awaited. `_push_step` and
  `_pushed_alternating` both call it (for the alternating step the awaited
  attempt is not yet in the history, so it leaves out nothing).
- `_settle` works its counts out by substitution: `settled_besides_awaited`
  plus each awaited run's `judged.settled`, with `judged` computed once and
  reused by the Phase 1 failure check; the `AttemptRunState.GATE_PASSED` sum
  is removed. The progress line format is unchanged in this phase.
- `_settle` returns the awaited attempts' `AttemptRepetitions`, in the
  order it awaited them, once `_require_landed` has passed for each.
- `CancellationStreak` (frozen: `waits: tuple[tuple[AttemptRepetitions,
  ...], ...]`, empty to begin with): `after(settled)` takes the attempts
  one `_settle` settled as one wait, extending the streak when every one of
  them was lost to cancellation and starting it afresh otherwise;
  `require_runners(request)` raises `RunnerShortageError` once the streak
  holds `CANCELLED_WAITS_BEFORE_STOPPING = 2` waits or more.
- `push_experiment` holds the streak across its loop: after each `_settle`,
  `streak = streak.after(settled)`, then `streak.require_runners(request)`.
  The check comes after `_settle` has reported the progress lines and
  passed `_require_landed`, so the operator sees the last run's line. A
  run cancelled as a whole, rejected or failed to start never joins the
  streak (its outcomes are `ATTEMPT_NOT_LANDED`), so its own refusal is
  unaffected.
- `RunnerShortageError(TransientRefusalError)`, built from the streak's
  attempts and the request. Its lead sentence names every branch in the
  streak and how many waits in a row it spans: their
  runs completed, but none of their repetitions landed, and the ones listed
  were cancelled, most likely because no runner took them. It says the push
  stops rather than spend the hour's API requests pushing the owed
  repetitions again under new numbers. It lists one line per cancelled repetition,
  `<branch> run <id>: rep <n> cancelled (<job>)`, adding the observed
  conclusion or status in brackets when it is not `cancelled` (decision 6),
  so it matches the progress lines Phase 3 prints. It says how to tell
  runners are back (the repository's queued jobs have cleared:
  `gh run list --status queued`), and that a re-run starts the count afresh
  and stops again after at most 2 more such attempts, each spending one of
  the day's experiment runs. It ends, like `RunCancelledError` and
  `AlternationPausedError`, with "once runners are available, re-running
  continues the experiment: " and `request.short_form`.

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
- Decision 7: a macOS attempt in flight (status `in_progress`) seeded with
  rep 1 `failure` and rep 2 `in_progress`: a dry run and a real push both
  exit 1, push nothing, and name the branch, its run id, repetition 1, the
  job and `gh run cancel`.
- Counted once while awaited (a guard: it passes before this phase and
  must stay green through it, going red only if in-flight `success` jobs
  count as settled without `_settled_besides`): a macOS attempt in flight
  carrying reps 1–2, with rep 1's job already `success` and rep 2
  `in_progress`, its completion scripted by setting
  `world.github.scripts[run_id]` for the seeded run to complete with both
  `success`; after the push waits on it, its progress line reports
  `baseline 2`, not 3.
- Settled from the judgement: `_at_peak`, `_macos_request(repetitions=1)`,
  baseline/1 scripted `RunScript(conclusion="failure",
  repetitions={1: "cancelled"})`: the progress line for baseline/1 reports
  `baseline 0` (the current `GATE_PASSED` sum gives 1).
- Decision 12, `test_a_runner_shortage_stops_the_alternation_after_two_attempts`:
  `_at_peak(world)`, `world.default_script
  = RunScript(conclusion="failure", other_repetitions="cancelled")`;
  `_macos_request()` exits 75 having pushed exactly baseline/1 carrying
  `RepetitionRange(1, 1)` and baseline/2 carrying `RepetitionRange(2, 2)`.
  The message contains both branches, both run ids,
  `... / baseline / macos-latest / rep 1` and `... / rep 2`, and
  `_macos_request().short_form`. It does not contain
  `at most 1000 GitHub API requests`. A progress line was reported for
  baseline/2's run id before the refusal, and every line naming
  `landed repetitions` reports `baseline 0, candidate 0`.
- Decision 12, `test_a_runner_shortage_bounds_the_requests_a_push_makes`:
  a rehearsal of the shortage world counts the requests a push makes up to
  its shortage stop, as `_requests_a_first_push_makes` does. A fresh world
  facing the same shortage is seeded with `_seed_requests` so that exactly
  those requests fit under `API_REQUEST_LIMIT`, and any further one would
  cross it. `_macos_request()` stops with the shortage refusal (exit 75,
  not `at most 1000 GitHub API requests`), and the record holds exactly
  `API_REQUEST_LIMIT` requests. It is red before the change: with no stop,
  the third push step's history read reaches the limit and the request
  limit refuses.
- Decision 12, `test_a_runner_shortage_counts_one_wait_as_one`: two
  in-flight macOS attempts, baseline/1 and candidate/1, are seeded, and
  `world.github.scripts` completes both runs with every repetition
  `cancelled`. The push awaits both in one wait, pushes baseline/2 (the
  shortage script), and stops once it is lost too: exactly one push, and
  the refusal names baseline/1, candidate/1 and baseline/2. Counted per
  attempt, it would stop before pushing anything.
- Decision 12, `test_a_runner_shortage_counts_only_attempts_in_a_row`:
  `world.run_scripts` scripts baseline/1
  `RunScript(conclusion="failure", other_repetitions="cancelled")` and
  baseline/2 `RunScript()` (it lands), and `world.default_script` is the
  shortage script for every later attempt. The push exits 75 after
  four pushes (baseline/1, baseline/2, candidate/1, candidate/2), naming
  candidate/1 and candidate/2 and not baseline/1.
- The exit-code guard: `_refusals()` gains a `push.RunnerShortageError`
  instance with expected code 75, so
  `test_every_refusal_class_is_exercised_by_the_exit_code_test` fails first.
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
  attempt's run was not rejected by its gate, cancelled or failed to start,
  and whose every job (one per OS) concluded `success`, or which is
  pending: its attempt was pushed under 5 minutes ago and has no run listed
  yet, or its run is in flight and one of its jobs is queued, in progress
  or not yet listed. A repetition whose jobs were cancelled, skipped or
  missing from a completed run is owed again; a failed one refuses. The
  cases a re-run resumes gain "or a repetition cancelled, skipped or missing
  from its run".
- README **Failed repetitions**: "any completed run" becomes "any run,
  in flight or completed, cancelled runs included"; a refusal for a run
  still in flight says `gh run cancel <id>` stops it.
- README **API requests** (`:1694-1700`): a push's history costs one
  request per attempt, and one per page of up to 100 jobs for each run in
  flight or completed with a conclusion other than `success` or
  `startup_failure` (pages are read until one holds fewer than 100, so a
  run of exactly 100 jobs costs two); `ci-experiment:runs` costs the same
  plus one for each rejected attempt's gate reasons. Polling a run, and
  listing a freshly pushed run, cost one request while the run is in
  flight, plus one per page of up to 100 jobs once it has completed with a
  conclusion other than `success` or `startup_failure`.
- README macOS alternation, the paragraph after the example
  (`:1663-1665`): "a run is cancelled" becomes "a run is cancelled as a
  whole". A sentence adds that a repetition cancelled for want of a runner
  does not by itself stop the push: it is owed again. But after 2 attempts
  in a row whose runs completed with no repetition landed and one or more
  cancelled, the push stops with exit 75, naming the likely runner shortage
  and each cancelled job, rather than spend the hour's API requests, which
  every `ci-experiment` command and every other reader of the token
  shares. Re-run it once the repository's queued jobs have cleared
  (`gh run list --status queued`); a re-run starts the count afresh, so it
  stops again after at most 2 more such attempts.
- README **Exit codes** (`:1702-1708`): the exit-75 list gains "2 attempts
  in a row whose runs completed with no repetition landed and their jobs
  cancelled (a likely runner shortage)"; the exit-1 list's "a cancelled
  run" becomes "a run cancelled as a whole". Beside the `NO_VERDICT`
  caveat: "A runner-shortage stop also exits 75, but each re-run pushes up
  to 2 more attempts while the shortage lasts; do not retry it in a
  loop."
- `push` docstring (`commands.py:299-304`): after "so run it in the
  background", add "A macOS push that waits on runs stops, exiting 75,
  after 2 attempts in a row land nothing because their jobs were
  cancelled, most likely for want of a runner; re-run it once the
  repository's queued jobs have cleared."
- `runs` docstring (`commands.py:339-346`): "Networked: reads GitHub with
  the gh login: one request per attempt, one per page of up to 100 jobs of
  each run in flight or completed other than success or startup_failure,
  and one for each rejected attempt's gate reasons."

### Success Criteria:

#### Automated Verification:

- [x] The new tests fail before the production change and pass after:
      `mise run test:unit:tasks --filter "test_runs or test_history or test_push or test_commands or test_schedule"`
- [x] The polling request-count test passes unchanged:
      `mise run test:unit:tasks --filter test_polling_counts_every_request_until_the_hours_limit`
- [x] The shortage stop's tests, the bounded request count among them,
      fail before the change and pass after:
      `mise run test:unit:tasks --filter "shortage or lost_to_cancellation"`
- [x] PP-1052's tests pass unchanged:
      `mise run test:unit:tasks --filter "named_on_git or test_vcs"`
- [x] All task unit tests pass: `mise run test:unit:tasks`
- [x] Format, lint and types pass: `mise run build-system:check`
- [x] The full local CI mirror exits 0: `mise run`

#### Manual Verification:

- [x] Read-only tally: for each run of the Context table, `gh run view <id>
      --repo atomicinnovation/accelerator --json jobs --jq '.jobs[] |
      [.name, .conclusion] | @tsv'`; record per arm the runs whose repetition
      job concluded `success`.
- [x] `mise run ci-experiment:runs -- --slug e1-release-guard-macos`
      reports exactly those totals (baseline 1, candidate 2 as of
      2026-12-23, unless more have run since). This reads GitHub with GET
      requests only and fetches the experiment bookmarks into the local jj
      repository.
- [x] The README's `--repetitions`, Failed repetitions, API-request,
      macOS alternation and exit-code paragraphs, and the `push` and `runs`
      docstrings, read correctly against the code.
- [x] The shortage refusal, printed from
      `test_a_runner_shortage_stops_the_alternation_after_two_attempts`,
      names both branches and the likely runner shortage, each cancelled
      repetition's attempt, run and job, says how to tell runners are back
      and that a re-run stops again after at most 2 more such attempts,
      reads as distinct from a run cancelled as a whole, and ends with
      "re-running continues the experiment:" and the command.

---

## Phase 3: Name Each Repetition That Did Not Land

### Overview

`ci-experiment:runs` and the push's progress line after waiting on a run
list each repetition that did not land with its reason and job, only when
one did not. Then the live experiment is checked.

### Changes Required:

#### 1. One description of a repetition that did not land

**File**: `tasks/ci_experiment/history.py`
**Changes**: `RepetitionOutcome.described`, which Phase 2 added for the
runner-shortage refusal (D17), gives
`rep <n> <reason> (<job>)`, with the job's `observed` conclusion or status
in brackets after the reason when it is not the reason itself
(`rep 2 cancelled [action_required] (<job>)`), and
`AttemptRepetitions.not_landed_described` gives `not landed: ` followed by
each reasoned outcome, comma-separated, or `None` when there is none.

#### 2. `ci-experiment:runs`

**File**: `tasks/ci_experiment/commands.py`
**Changes**: `runs_with` builds the `ArmHistory` before the attempt lines and
reads each `ArmAttempt`; an attempt with a reasoned outcome gets
`; <landed> of <carried> repetitions landed` appended to its unchanged
line, then `(<pending> pending)` when any of the landed are still pending,
then `; not landed: ...`. An attempt that did not land as a whole (rejected,
cancelled or failed to start) gets only `; not landed: ...` naming its
failed repetitions: its run status already says none landed. An attempt with no reasoned outcome (all landed
or landing, or not landed with its attempt) keeps PP-1052's line exactly.
When any outcome is `FAILED`, the output ends, after the totals, with
`ci-experiment:push refuses this slug: a repetition failed`. It never
refuses.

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
- Criterion 10: the criterion-6 history: `runs_with` returns (exit 0), the
  attempt line names `rep 3`, `failed` and its job, and the output ends with
  the line naming `refuses`.
- A cancelled run with a failed repetition (criterion 7's history): the
  line names `rep 2 failed` and its job, names no other repetition, carries
  no `of` count, and the output ends with the line naming `refuses`.
- Decision 12: the Phase 2 shortage world: both progress lines before the
  stop name the `cancelled` repetition and its job.
- Criterion 12: a `skipped` repetition job, and a completed run missing
  repetition 2's job: the line names `skipped` and `missing` with the
  repetition numbers.
- Pending detail: an in-flight attempt, reps 1–4, rep 1 `success`, rep 2
  `queued`, rep 3 `in_progress`, rep 4 `cancelled`: the line contains
  `3 of 4`, `2 pending` and `rep 4 cancelled`.
- Decision 6: an `action_required` repetition job: the line contains
  `cancelled` and `action_required`.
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
**Changes**: `ci-experiment:runs` (`:1588-1590`): for an attempt whose run
passed its gate or is in flight and has a repetition that did not land, the
line adds how many landed (and how many of those are still pending) and
each that did not, with its reason (`cancelled`, `failed`, `skipped`,
`missing`) and job; a rejected, cancelled or failed-to-start attempt lands
none of its repetitions, as its run status says, and its line names only a
repetition that failed. When a repetition failed, the output ends by saying
the push refuses the slug. Each arm's total is its landed repetitions. In
the macOS alternation paragraph, each line after a run names the
repetitions that did not land, so a `cancelled` line warns of a possible
runner shortage before the push stops for it.

### Success Criteria:

#### Automated Verification:

- [x] The new tests fail before the production change and pass after:
      `mise run test:unit:tasks --filter "test_history or test_push or test_commands"`
- [x] PP-1052's `runs` test passes unchanged:
      `mise run test:unit:tasks --filter test_runs_lists_a_top_up_also_named_on_git_once`
- [x] All task unit tests pass: `mise run test:unit:tasks`
- [x] Format, lint and types pass: `mise run build-system:check`
- [x] The full local CI mirror exits 0: `mise run`

#### Manual Verification:

All GitHub access here is read-only: `gh api` / `gh run view` GET requests,
`ci-experiment:runs`, and a push `--dry-run`, which reads and pushes
nothing. No experiment push is made.

- [x] Re-tally per arm the runs of `e1-release-guard-macos` whose repetition
      job concluded `success` (as in Phase 2).
- [x] `mise run ci-experiment:runs -- --slug e1-release-guard-macos`
      reports exactly those totals, lists each cancelled repetition with
      `cancelled` and its job, and prints no detail for gate-rejected
      attempts.
- [x] `mise run ci-experiment:push -- --slug e1-release-guard-macos
      --repetitions 5 --dry-run` plans 5 minus the landed count for each
      arm, or refuses with exit 1 naming the job if a repetition has since
      failed.
- [x] If the experiment no longer exists, record that the Context-table
      fixture test (criterion 18) stands in for this check. It still
      exists: on 2026-12-23 its 13 runs tallied baseline 1 (rep 1) and
      candidate 2 (reps 2 and 6); `runs` reported exactly those totals,
      named the 8 cancelled repetitions with their jobs and printed no
      detail for the two gate-rejected attempts. The dry run, at peak,
      planned one alternating attempt, `baseline/8` carrying rep 8, the arm
      further behind, rather than both arms' shortfall at once.

---

## Testing Strategy

### Unit Tests:

- `test_repetition_job.py`: the job-name contract.
- `test_generator.py`: the job under test loses `continue-on-error` and `if:`.
- `test_runs.py`: job reading (all pages, completed and in-flight via
  `run_for` only), request counts per read, `run_listed_for` matching
  `run_for` for completed runs, in-flight state kept whatever the gate.
- `test_history.py`: every repetition standing, which attempts are lost
  to cancellation, single- and two-OS, plan
  order, other conclusions and statuses, landed and settled sums, failed
  repetitions (several, in-flight, cancelled runs), runs with no jobs read.
- `test_schedule.py`: the waiter never calls `run_for`.
- `test_push.py`: refusals (recorded, dry run, waited-on, cancelled run
  waited on, in flight, other arm, several, two-OS, the start-again
  command), top-ups after cancelled
  or skipped repetitions, the alternating progress line, the counted-once
  case, and the runner-shortage stop: after 2 attempts in a row, only in
  a row, with a request count that does not grow with the target.
- `test_commands.py`: `runs` lines and totals, pending and raw-conclusion
  detail, the refusal note, the Context-table fixture, the request cost, the
  exit-code guard.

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

- No extra request for a completed run under 100 jobs that did not
  succeed: the listing already read for the gate is read in full. A run of
  exactly 100 or 200 jobs costs one more, empty page.
- One extra request per page of up to 100 jobs for each in-flight attempt
  when a history is built; none per poll of an in-flight run, and none when
  the waiter lists a freshly pushed run.
- Each attempt's repetitions are judged once, when the history is built,
  and each expected job is found by one dictionary lookup.
- Each push step of an alternation still re-reads every attempt's run (see
  What We're NOT Doing). Under a lasting runner shortage the push stops
  after 2 attempts lost to cancellation, so it makes a bounded number of
  steps rather than spending the hour's 1,000 requests.

## Migration Notes

None in code. Once merged, landed counts of in-flight experiments may fall
and an experiment with a failed repetition refuses further pushes; tell the
PP-1043 operator and any other in-flight experiment's operator.

## References

- Work item: `meta/work/PP-1062-count-a-repetition-as-landed-only-when-its-job-ran.md`
- Research: `meta/research/codebase/2026-12-23-count-a-repetition-as-landed-only-when-its-job-ran.md`
- PP-1052 plan: `meta/plans/2026-12-22-PP-1052-count-a-topped-up-attempt-once.md`
- Classification: `tasks/ci_experiment/runs.py:212-267`
- Counting: `tasks/ci_experiment/history.py:97-209`
- Settling: `tasks/ci_experiment/push.py:244-295`, `:421-466`
- Fakes: `tests/unit/tasks/ci_experiment/push_world.py:291-409`

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

The plan's own decisions, which the phases cite as "decision 1" to
"decision 15":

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
   succeeded. Its jobs are still judged, but only to find a failed one; its
   other repetitions are `attempt not landed`, which `runs` does not list
   because the run's status already says it.
6. **Other job conclusions (planner).** A completed repetition job with a
   conclusion other than `success`, `failure`, `timed_out`, `cancelled` or
   `skipped` (`neutral`, `stale`, `action_required`; not seen for these
   jobs) is treated like `cancelled`: not landed, owed again, no refusal.
   Its outcome keeps the raw conclusion, which `runs` and the progress line
   print beside the reason (`rep 2 cancelled [action_required] (...)`) so
   the output never contradicts GitHub's page.
7. **A failed job in an in-flight run (planner).** Once `run_for` reads an
   in-flight run's jobs, a job already concluded `failure` refuses the next
   push step rather than waiting for the run to complete: a failed task is
   final, and refusing sooner pushes nothing that would be wasted. The
   refusal says the run is still in progress and that `gh run cancel <id>`
   stops it.
8. **Several failed repetitions (planner).** The refusal lists every failed
   repetition found, one per line, each naming its attempt branch, run id,
   repetition number and job.
9. **The refusal's guidance (planner).** The refusal says the slug can no
   longer be pushed, because its failed job stays in its history: fix the
   task, then start a new slug. Its reason follows the failed arm: a failed
   candidate task rules the candidate out; a failed baseline task leaves the
   experiment without a valid baseline. It carries no landed counts, unlike
   the resumable refusals, because no count changes what the operator does
   next. The work item is amended to match.
10. **The job name is a contract with pushed history (planner).** Recorded
    attempts are judged against `repetition_job_name` as the code writes it
    today. Changing that format would make every earlier attempt's
    repetitions `missing`, so the format is pinned by a test whose name says
    so, and changing it needs a migration of in-flight experiments.
11. **A job not completed in a completed run (planner).** GitHub can list a
    job as `queued` or `pending` in a run that has completed (after a
    cancel). Such a job never ran: it is treated as decision 6, not landed
    and owed again, with reason `cancelled` and its raw status. Only an
    in-flight run's unfinished or unlisted jobs are pending.
12. **The alternation stops under a lasting runner shortage
    (coordinator).** With cancelled repetitions owed again, an alternating
    push facing a lasting macOS shortage would push one repetition per cycle,
    see it cancelled, and run on until the hourly request limit refused. That
    spends the shared hour's API budget, which every `ci-experiment` command
    for the repository and every other reader of the token draws on. So the
    push stops itself instead. An attempt it waited on whose run completed,
    landed no repetition and had at least one cancelled is *lost to
    cancellation*. After 2 such waits in a row (under alternation, 2
    attempts; `CANCELLED_WAITS_BEFORE_STOPPING`), the push stops with
    `RunnerShortageError` (exit 75). The message names the likely runner
    shortage, lists each cancelled repetition's attempt, run and job, and
    ends with the command that resumes the push once runners are available.
    Any other attempt the push waits on resets the count. The attempts one
    wait settles (several when a macOS push awaits in-flight attempts of
    both arms) ran side by side, so they count as one: lost only if every
    one of them is lost, and the streak counts waits, not attempts. Under
    alternation each wait is one attempt. Why 2: one
    cancelled attempt can be a single lost runner, which the next attempt
    rides over. A second in a row was pushed only after the first's run had
    finished, so the shortage has outlasted a whole run. Every further
    attempt would push baseline's owed repetition again under a new number:
    `alternating_arm` picks baseline on a tie, and neither arm lands. It would also re-read
    every attempt's run. The harness judges a job by its conclusion alone,
    so it cannot tell a job cancelled before a runner took it from one
    cancelled mid-run; the message says the shortage is likely, not
    certain. The count covers only the attempts one `ci-experiment:push`
    waits on, so a re-run starts it afresh, and the request limit remains
    the backstop. A test pins that a shortage-bound push stops within the
    requests two waits cost, where without the stop the request limit
    would refuse it.
13. **A `success` run means every repetition job succeeded (planner;
    accepted by the coordinator).** A
    successful run's jobs are not read, which holds only if the job under
    test cannot succeed its run while a repetition fails or is skipped. A
    job-level `continue-on-error` or `if:` on the job under test breaks
    that, and the generator keeps both today. The generator removes both
    keys from the job under test (the experiment measures the job run
    unconditionally and required to pass), so the shortcut is true by
    construction. The coordinator accepted this: it stops a run concluding
    `success` from hiding a failed or skipped repetition.
14. **`AttemptStanding` stays as the run's settlement (planner; accepted by
    the coordinator).** Renaming
    its members would rewrite tests PP-1052 touched, which this item keeps
    intact. After Phase 2 it no longer answers whether a repetition landed:
    only `AttemptRepetitions` does, and `AttemptStanding.counts` is deleted.
    `AttemptStanding` still drives `unsettled`, `pending_plans` and which
    constructor of `AttemptRepetitions` an unlisted attempt takes.
15. **The refusal shows how to start again (planner).** Following the
    README's convention that a refusal prints the command that moves the
    operator on, the failed-repetition refusal ends with the first-push
    command for a new slug, built from the recorded settings, with the slug
    as `<new-slug>`.

### D1: The repetition job's name is a contract with pushed history

- **Decided in**: plan
- **Status**: active
- **Alternatives**: derive each attempt's job names from its recorded
  workflow
- **Why**: recorded attempts are judged by looking their jobs up by name,
  so the generator and the history must share one definition of it.
- **Cost**: changing the format makes every earlier attempt's repetitions
  unfindable, so it needs a migration of in-flight experiments.
- **Enforced at**:
  - `tasks/ci_experiment/repetition_job.py` — `def repetition_job_name(`
  - `tasks/ci_experiment/generator.py` — `job["name"] = matrix_repetition_job_name(branch)`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_repetition_job.py::test_a_repetition_job_is_named_as_pushed_history_records_it`

### D2: The job under test runs unconditionally and must pass

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep the job's own `if:` and `continue-on-error`, and
  read a successful run's jobs too
- **Why**: a run concluding `success` must mean every repetition job
  succeeded, so that a successful run needs no jobs listing.
- **Cost**: an experiment cannot measure a job as it runs with its own
  condition or tolerated failure.
- **Enforced at**: `tasks/ci_experiment/generator.py` — `EXCUSES_TO_SKIP_OR_FAIL = ("if", "continue-on-error")`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_generator.py::test_the_job_under_test_runs_unconditionally_and_must_pass`

### D3: Read every page of a completed run's jobs unless it succeeded

- **Decided in**: plan
- **Status**: active
- **Alternatives**: stop at the page holding the gate job, as before
- **Why**: the repetition jobs decide whether a repetition failed, and they
  can sit on any page; a run under 100 jobs costs no extra request.
- **Cost**: a run of exactly 100 or 200 jobs costs one more, empty page.
- **Enforced at**: `tasks/ci_experiment/runs.py` — `def _jobs_of(`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_runs.py::test_every_page_of_a_runs_jobs_is_read`
  - `tests/unit/tasks/ci_experiment/test_runs.py::test_a_successful_run_carries_no_jobs`

### D4: A failed repetition refuses every push of the slug

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - top the failed repetition up like a cancelled one
  - refuse only the arm that failed
- **Why**: a failed task is never a timing sample and rules a candidate
  out; topping it up would hide the failure. A `failure` or `timed_out` on
  any OS of a repetition fails it, in any run, a cancelled run included,
  and the refusal covers dry runs and both arms.
- **Cost**: no override: the operator must fix the task and start a new
  slug.
- **Enforced at**:
  - `tasks/ci_experiment/history.py` — `FAILED_CONCLUSIONS = frozenset({"failure", "timed_out"})`
  - `tasks/ci_experiment/push.py` — `start_again = settings.new_slug_command(request.repetitions)`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_push.py::test_a_failed_repetition_in_the_history_refuses_the_push`
  - `tests/unit/tasks/ci_experiment/test_push.py::test_a_cancelled_run_with_a_failed_repetition_refuses_the_push`
  - `tests/unit/tasks/ci_experiment/test_push.py::test_a_failed_baseline_repetition_refuses_a_push_for_the_candidate`
  - `tests/unit/tasks/ci_experiment/test_push.py::test_repetitions_cancelled_or_skipped_refuse_nothing`
  - `tests/unit/tasks/ci_experiment/test_history.py::test_a_repetition_failed_on_any_os_failed`

### D5: A waited-on run's failed repetition refuses before anything else

- **Decided in**: plan
- **Status**: active
- **Alternatives**: report the progress line, or raise the run's own
  cancellation refusal, first
- **Why**: a cancelled run's failed repetition would otherwise be reported
  only as a cancelled run, and a progress line would show a landed count
  this phase still works out per attempt.
- **Cost**: no progress line is printed for a run with a failed
  repetition.
- **Enforced at**: `tasks/ci_experiment/push.py` — `require_no_failed_repetition(judged, step.start_again)`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_push.py::test_a_waited_on_cancelled_run_names_its_failed_repetition`
  - `tests/unit/tasks/ci_experiment/test_push.py::test_a_repetition_failing_in_an_awaited_run_stops_the_alternation`

### D6: The refusal gives the failed arm's reason and how to start again

- **Decided in**: plan
- **Status**: active
- **Alternatives**: one reason for either arm; no start-again command
- **Why**: a failed candidate task rules the candidate out, while a failed
  baseline task leaves no valid baseline; following the README's
  convention, the refusal ends with the command that moves the operator
  on, the first push of a new slug with every recorded setting.
- **Cost**: the operator still picks the new slug's name.
- **Enforced at**:
  - `tasks/ci_experiment/history.py` — `WHY_A_FAILED_TASK_ENDS_THE_EXPERIMENT: Mapping[Arm, str] = {`
  - `tasks/ci_experiment/design.py` — `def new_slug_command(self, repetitions: int) -> str:`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_history.py::test_a_failed_baseline_task_leaves_no_valid_baseline`
  - `tests/unit/tasks/ci_experiment/test_history.py::test_a_failed_candidate_task_rules_the_candidate_out`
  - `tests/unit/tasks/ci_experiment/test_design.py::test_a_new_slug_is_started_with_every_recorded_setting`
  - `tests/unit/tasks/ci_experiment/test_push.py::test_the_failed_repetition_refusal_shows_how_to_start_a_new_slug`

### D7: The push command's prefix lives beside the experiment settings

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - build the start-again command in `push.py`
  - pass the prefix into `new_slug_command`
- **Why**: the plan puts `new_slug_command` on `ExperimentSettings` in
  `design.py`, which `push.py` imports, so the prefix moves there to avoid
  an import cycle.
- **Cost**: `push.py` imports its own command's prefix from `design.py`.
- **Enforced at**: `tasks/ci_experiment/design.py` — `PUSH_COMMAND = "mise run ci-experiment:push --"`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_design.py::test_a_new_slug_is_started_with_every_recorded_setting`

### D8: Phase 1 builds only what its tests use

- **Decided in**: implementation
- **Status**: superseded by D18
- **Alternatives**: give `awaiting_listing` and `never_listed` the `plan`
  parameter now and add `RepetitionOutcome.unreasoned`, as the plan
  sketches, so their signatures do not change in Phase 2
- **Why**: in this phase neither constructor reads the plan and no outcome
  is unreasoned; the unused parameter fails ruff's `ARG003`, and code no
  test demands breaks the TDD rule.
- **Cost**: Phase 2 adds `plan` to both constructors and adds
  `unreasoned`, touching their callers.
- **Enforced at**: `tasks/ci_experiment/history.py` — `def awaiting_listing(cls, branch: ExperimentBranch) -> Self:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_history.py::test_an_attempt_with_no_run_has_no_failed_repetition`

### D9: A repetition is judged by its own jobs, a failure first

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - count every repetition of an attempt whose gate passed, as before
  - let a repetition land when any one OS's job succeeded
- **Why**: a repetition yields a timing sample only when its job ran and
  passed on every OS of the plan. A failure on any OS wins over pending;
  then a repetition with a job unfinished or unlisted in an in-flight run
  is pending; then one whose every job succeeded lands; otherwise the first
  job, in the plan's OS order, that did not succeed gives the reason.
- **Cost**: landed counts of in-flight experiments may fall once merged.
- **Enforced at**: `tasks/ci_experiment/history.py` — `def verdict(self) -> RepetitionVerdict:`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_history.py::test_a_repetition_lands_only_when_its_own_job_succeeded`
  - `tests/unit/tasks/ci_experiment/test_history.py::test_a_failure_in_flight_is_failed_rather_than_pending`
  - `tests/unit/tasks/ci_experiment/test_history.py::test_a_repetition_on_two_oses_settles_only_when_both_jobs_succeeded`
  - `tests/unit/tasks/ci_experiment/test_history.py::test_the_first_os_in_the_plans_order_gives_the_reason`
  - `tests/unit/tasks/ci_experiment/test_push.py::test_an_arm_with_one_of_five_repetitions_run_is_topped_up_by_four`
  - `tests/unit/tasks/ci_experiment/test_commands.py::test_runs_counts_only_the_repetitions_of_the_e1_experiment_that_ran`

### D10: An in-flight run's jobs are read only when a history is built

- **Decided in**: plan
- **Status**: active
- **Alternatives**: read them on every poll and every listing of a fresh
  run
- **Why**: a poll every 30 seconds, or a listing of a freshly pushed pair,
  that read jobs would spend a request each, against the hour's 1,000.
  The waiter lists with `run_listed_for`, which classifies a run as
  `run_for` does without reading an in-flight run's jobs.
- **Cost**: one request per page of jobs for each in-flight attempt when a
  history is built.
- **Enforced at**:
  - `tasks/ci_experiment/runs.py` — `def _with_in_flight_jobs(`
  - `tasks/ci_experiment/schedule.py` — `run := self._tracker.run_listed_for(branch)`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_runs.py::test_an_in_flight_run_read_for_a_history_carries_its_listed_jobs`
  - `tests/unit/tasks/ci_experiment/test_runs.py::test_an_in_flight_run_listed_or_polled_reads_no_jobs`
  - `tests/unit/tasks/ci_experiment/test_schedule.py::test_an_attempt_not_yet_listed_is_waited_for_until_it_is`
  - `tests/unit/tasks/ci_experiment/test_commands.py::test_runs_reads_the_jobs_of_runs_in_flight_or_not_succeeded`
  - `tests/unit/tasks/ci_experiment/test_push.py::test_polling_counts_every_request_until_the_hours_limit`

### D11: An attempt that did not land lands none of its repetitions

- **Decided in**: plan
- **Status**: active
- **Alternatives**: count a succeeded repetition job of a rejected,
  cancelled or failed-to-start run
- **Why**: such a run's status already says none of it landed; its jobs
  are judged only to find a failed one.
- **Cost**: a repetition that happened to succeed in a cancelled run is
  pushed again.
- **Enforced at**: `tasks/ci_experiment/history.py` — `def _failed_or_not_landed(jobs: RepetitionJobs) -> RepetitionVerdict:`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_history.py::test_a_rejected_attempt_lands_nothing_though_a_repetition_succeeded`
  - `tests/unit/tasks/ci_experiment/test_history.py::test_a_run_that_failed_to_start_lands_nothing_and_fails_nothing`

### D12: Any other conclusion, or a job a completed run left unfinished, is owed as cancelled

- **Decided in**: plan
- **Status**: active
- **Alternatives**: refuse, or count it as landed
- **Why**: such a job never gave a sample and its task did not fail; the
  outcome keeps what GitHub showed so the output never contradicts it.
- **Cost**: an unexpected conclusion is topped up rather than investigated.
- **Enforced at**: `tasks/ci_experiment/history.py` — `def _unsuccessful_verdict(name: str, job: RunJob | None) -> RepetitionVerdict:`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_history.py::test_any_other_conclusion_is_owed_as_cancelled_keeping_what_github_showed`
  - `tests/unit/tasks/ci_experiment/test_history.py::test_a_job_never_finished_in_a_completed_run_is_owed_as_cancelled`

### D13: A history refuses to judge an in-flight run whose jobs were not read

- **Decided in**: plan
- **Status**: active
- **Alternatives**: treat every repetition of such a run as pending
- **Why**: only `run_for` reads an in-flight run's jobs, so a run without
  them reached the history by a defect in the harness, which surfaces with
  a traceback rather than as a refusal.
- **Cost**: none while histories are built from `run_for`.
- **Enforced at**: `tasks/ci_experiment/history.py` — `raise InFlightJobsNotReadError(branch, run)`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_history.py::test_a_history_cannot_judge_a_run_in_flight_whose_jobs_were_not_read`

### D14: `AttemptStanding` stays as the run's settlement

- **Decided in**: plan
- **Status**: active
- **Alternatives**: rename its members, or keep `AttemptStanding.counts`
- **Why**: renaming would rewrite tests PP-1052 touched; only
  `AttemptRepetitions` now answers whether a repetition landed, so
  `counts` is deleted, and with it
  `test_only_an_attempt_that_did_not_land_goes_uncounted`.
- **Cost**: two standings to read, one per attempt and one per repetition.
- **Enforced at**: `tasks/ci_experiment/history.py` — `def run_standing(run: AttemptRun) -> AttemptStanding:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_history.py::test_an_attempt_with_a_run_stands_by_its_runs_state`

### D15: An awaited attempt is counted once when its run completes

- **Decided in**: plan
- **Status**: active
- **Alternatives**: start from every attempt's settled repetitions, as
  before
- **Why**: a success job in an in-flight run now settles, so the history
  that found the awaited attempts in flight already counts some of their
  repetitions; the push starts from the attempts not awaited and adds each
  awaited run's judgement.
- **Cost**: none.
- **Enforced at**: `tasks/ci_experiment/push.py` — `def _settled_besides(`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_push.py::test_an_awaited_attempt_is_counted_once_when_its_run_completes`
  - `tests/unit/tasks/ci_experiment/test_push.py::test_a_repetition_cancelled_in_an_awaited_run_is_not_counted`

### D16: A push stops after 2 waits in a row lost to cancellation

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - run on until the hourly request limit refuses
  - count the streak per attempt rather than per wait
- **Why**: under a lasting runner shortage every further attempt pushes
  baseline's owed repetition again and spends the hour's shared API
  budget; the attempts one wait settles ran side by side, so they count
  as one.
- **Cost**: a re-run starts the count afresh and may push up to 2 more
  attempts while the shortage lasts.
- **Enforced at**:
  - `tasks/ci_experiment/push.py` — `CANCELLED_WAITS_BEFORE_STOPPING = 2`
  - `tasks/ci_experiment/push.py` — `streak = streak.after(_settle(step, waiter, request, ports))`
  - `tasks/ci_experiment/history.py` — `def lost_to_cancellation(self) -> bool:`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_push.py::test_a_runner_shortage_stops_the_alternation_after_two_attempts`
  - `tests/unit/tasks/ci_experiment/test_push.py::test_a_runner_shortage_bounds_the_requests_a_push_makes`
  - `tests/unit/tasks/ci_experiment/test_push.py::test_a_runner_shortage_counts_one_wait_as_one`
  - `tests/unit/tasks/ci_experiment/test_push.py::test_a_runner_shortage_counts_only_attempts_in_a_row`
  - `tests/unit/tasks/ci_experiment/test_history.py::test_an_attempt_is_lost_to_cancellation_when_its_completed_run_landed_none`

### D17: A repetition describes itself in one place from Phase 2 on

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: format the shortage refusal's lines in `push.py` and
  move the format to `history.py` in Phase 3
- **Why**: the plan wants the refusal's lines to match the progress lines
  Phase 3 prints, so `RepetitionOutcome.described`, which Phase 3 plans,
  lands with its first user.
- **Cost**: part of Phase 3's first change is already made.
- **Enforced at**: `tasks/ci_experiment/history.py` — `def described(self) -> str:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_push.py::test_a_runner_shortage_stops_the_alternation_after_two_attempts`

### D18: An attempt with no run has one outcome per repetition

- **Decided in**: implementation
- **Status**: active
- **Supersedes**: D8
- **Alternatives**: keep the Phase 1 constructors, which yield no outcomes
- **Why**: the counts now sum outcomes, so an attempt awaiting its run's
  listing yields a pending outcome per repetition and one never listed an
  `attempt not landed` outcome per repetition; both take the plan, and
  `RepetitionOutcome.unreasoned` builds those outcomes.
- **Cost**: none.
- **Enforced at**: `tasks/ci_experiment/history.py` — `def awaiting_listing(`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_history.py::test_an_attempt_awaiting_its_runs_listing_counts_but_has_not_settled`
  - `tests/unit/tasks/ci_experiment/test_history.py::test_an_attempt_whose_run_was_never_listed_lands_nothing`

### D19: Phase 2 builds only the queries its tests use

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: add `RepetitionJobs.all_succeeded` and
  `AttemptRepetitions.pending` and `not_landed`, as the plan sketches
- **Why**: `verdict` reads `first_unsuccessful` directly, and only Phase
  3's output reads the pending count and the repetitions not landed; code
  no test demands breaks the TDD rule.
- **Cost**: Phase 3 adds `pending` and `not_landed`.
- **Enforced at**: `tasks/ci_experiment/history.py` — `def cancelled(self) -> tuple[RepetitionOutcome, ...]:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_history.py::test_a_repetition_in_flight_is_pending_until_done_but_not_once_cancelled`

### D20: `runs` adds detail only for an attempt with a repetition not landed

- **Decided in**: plan
- **Status**: active
- **Alternatives**: give every attempt line its landed count
- **Why**: an attempt whose repetitions all landed keeps PP-1052's line
  exactly, so its tests stand unchanged; an attempt that did not land as a
  whole names only a failed repetition, since its run status already says
  none landed.
- **Cost**: the line's shape varies with what happened to the attempt.
- **Enforced at**:
  - `tasks/ci_experiment/commands.py` — `def _not_landed_detail(attempt: ArmAttempt) -> str:`
  - `tasks/ci_experiment/history.py` — `def not_landed_described(self) -> str | None:`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_commands.py::test_runs_lists_a_top_up_also_named_on_git_once`
  - `tests/unit/tasks/ci_experiment/test_commands.py::test_runs_lists_each_attempt_then_each_arms_landed_repetitions`
  - `tests/unit/tasks/ci_experiment/test_commands.py::test_runs_names_only_the_failed_repetition_of_a_run_cancelled_whole`
  - `tests/unit/tasks/ci_experiment/test_commands.py::test_runs_counts_the_landed_repetitions_still_pending`

### D21: `runs` notes, without refusing, that the push refuses a failed slug

- **Decided in**: plan
- **Status**: active
- **Alternatives**: refuse `runs` too, or say nothing
- **Why**: `runs` is how an operator inspects a slug, including one that
  can no longer be pushed, so it reports and warns rather than refusing.
- **Cost**: none.
- **Enforced at**: `tasks/ci_experiment/commands.py` — `PUSH_REFUSES_A_FAILED_SLUG = (`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_commands.py::test_runs_names_a_failed_repetition_and_that_the_push_refuses_the_slug`

### D22: The line after a run names its repetitions not landed as `runs` does

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep the progress line to the gate outcome and counts
- **Why**: a `cancelled` line warns of a possible runner shortage before
  the push stops for it, in the same words the shortage refusal and `runs`
  use.
- **Cost**: none.
- **Enforced at**: `tasks/ci_experiment/push.py` — `not_landed = attempt.not_landed_described`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_push.py::test_the_line_after_a_run_names_each_repetition_that_did_not_land`
  - `tests/unit/tasks/ci_experiment/test_push.py::test_each_line_of_a_runner_shortage_names_its_cancelled_repetition`
  - `tests/unit/tasks/ci_experiment/test_push.py::test_the_line_after_a_run_whose_repetitions_all_landed_names_none`
