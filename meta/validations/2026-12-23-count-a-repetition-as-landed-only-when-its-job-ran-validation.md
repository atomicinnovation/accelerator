---
type: "plan-validation"
id: "2026-12-23-count-a-repetition-as-landed-only-when-its-job-ran-validation"
title: "Validation Report: Count a Repetition as Landed Only When Its Job Ran Implementation Plan"
date: "2026-12-23T03:37:04+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2026-12-23-count-a-repetition-as-landed-only-when-its-job-ran"
tags: ["build-system", "ci", "experiments"]
last_updated: "2026-12-23T03:37:04+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Count a Repetition as Landed Only When Its Job Ran Implementation Plan

Validated on the stack merged with `main` after PR #329 (PP-1027's baseline
inventory and PP-1049's closure). The only conflict was
`.accelerator/state/integrations/linear/last-sync.json`. It was resolved by
a 3-way item merge, and no item had changed on both sides.

### Implementation Status

✓ Phase 1: Refuse a Push That Finds a Failed Repetition - Fully implemented
✓ Phase 2: Count Landed Repetitions by Their Own Jobs - Fully implemented
✓ Phase 3: Name Each Repetition That Did Not Land - Fully implemented

### Automated Verification Results

✓ All task unit tests pass: `mise run test:unit:tasks` (10721 passed,
  1 skipped)
✓ Phase 1 and 2 targeted filters: `test_repetition_job or test_generator or
  test_runs or test_history or test_push or test_commands or test_schedule or
  test_design` (810 passed)
✓ Polling request count unchanged:
  `test_polling_counts_every_request_until_the_hours_limit` (1 passed)
✓ Shortage stop: `shortage or lost_to_cancellation` (14 passed)
✓ PP-1052 unchanged: `named_on_git or test_vcs` (49 passed) and
  `test_runs_lists_a_top_up_also_named_on_git_once` (1 passed)
✓ Format, lint and types: `mise run build-system:check` (exit 0)
✓ The full local CI mirror exits 0: `mise run`, first attempt, no flaky
  re-runs, no fixture changes

### Code Review Findings

#### Matches Plan:

- `repetition_job.py` names each repetition job in one place. The generator
  uses that name and drops the job-level `if:` / `continue-on-error`, so a
  successful run means every repetition succeeded.
- `runs.py` carries a completed run's jobs on `AttemptRun`. It reads every
  page of jobs unless the run succeeded, and reads an in-flight run's jobs
  only through `run_for`, when a history is built. The waiter uses
  `run_listed_for` and reads no jobs.
- `history.py` judges each repetition by its own jobs, failure first. It
  sums landed and settled repetitions per repetition. An attempt that did
  not land lands none of its repetitions, and a history refuses to judge an
  in-flight run whose jobs were not read.
- `push.py` refuses any push of a slug with a failed repetition, both in
  `_push_step` and after a wait in `_settle`. The refusal gives the failed
  arm's reason and a start-again command from
  `ExperimentSettings.new_slug_command`. A push counts an awaited attempt
  once, when its run completes. `CancellationStreak` stops the alternation
  with `RunnerShortageError` after 2 waits in a row lost to cancellation.
- `runs` and the progress line after a run name each repetition that did
  not land, its reason and its job. `runs` prints no detail for
  gate-rejected attempts, and notes, without refusing, that a push refuses
  a failed slug.
- The README paragraphs (`--repetitions`, Failed repetitions, API requests,
  macOS alternation, exit codes, `runs`) and the `push` / `runs` docstrings
  match the code.
- Every "Enforced at" snippet in D1–D22 matches the code, and every
  "Pinned by" test exists. The new code adds no comments.

#### Deviations from Plan:

- `_with_in_flight_jobs` takes `(branch, run)` instead of `(run)`
  (trivial).
- `RepetitionJobs.all_succeeded` was not added. `verdict` reads
  `first_unsuccessful is None` instead (recorded as D19).
- The "a later push carries (2,2)" half of criterion 17 is asserted in the
  shortage test in `test_push.py`, not in the criterion-17 test.

#### Potential Issues:

- No test asserts that a `startup_failure` run has `jobs is None`. The
  code guarantees it.
- While a push waits on a run, a repetition that fails mid-run is caught
  only when the run completes, because the waiter reads no jobs (D10).
- A paired push returns without settling, so the streak and the
  failed-repetition check wait for the next push.
- Attempts pushed before this change may still carry job-level `if:` /
  `continue-on-error`. Their `success` runs are trusted without reading
  jobs, as the Migration Notes say.

### Manual Testing Required:

These were run read-only on 2026-12-23:

1. Job names:
  - [x] `gh api .../runs/51145425368/jobs` lists
    `e1-release-guard-macos / baseline / macos-latest / rep 3`, the name
    `repetition_job_name` gives.
2. Live experiment:
  - [x] `mise run ci-experiment:runs -- --slug e1-release-guard-macos`
    reports baseline 1 and candidate 2 landed repetitions. It names the 8
    cancelled repetitions with their jobs, and prints no detail for the two
    gate-rejected attempts (`baseline/2`, `candidate/1`).
  - [x] `mise run ci-experiment:push -- --slug e1-release-guard-macos
    --repetitions 5 --dry-run` plans one alternating attempt,
    `baseline/8 reps 8-8`, the arm further behind. Nothing was pushed.

### Recommendations:

- Consider a test pinning that a `startup_failure` run carries no jobs.
- Check the first live push after this change. Its runs should be the
  first ones judged without the job-level `if:` / `continue-on-error`.
