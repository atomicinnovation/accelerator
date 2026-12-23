---
type: "pr-description"
id: "331"
title: "[PP-1062] Count a repetition as landed only when its jobs ran"
date: "2026-12-23T04:00:45+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1062"
parent: "work-item:PP-1062"
relates_to: ["work-item:PP-1014", "work-item:PP-1043", "work-item:PP-1052", "work-item:PP-1015"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/331"
pr_number: 331
tags: ["build-system", "ci", "experiments"]
revision: "a60f8a217937296dea6e9237b9f314f44352bcee"
repository: "accelerator"
last_updated: "2026-12-23T04:37:22+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1062] Count a repetition as landed only when its jobs ran

## Summary

`ci-experiment:push` and `ci-experiment:runs` judged whether an attempt's
repetitions had landed from the experiment's gate job alone. A repetition
that GitHub cancelled for want of a runner, that was skipped, or that was
never listed still counted toward its arm's target. E1's macOS experiment
showed this: the harness reported 6 baseline and 5 candidate repetitions
landed where only 1 and 2 had actually run. This PR judges each repetition
by its own jobs, refuses to carry on past a failed one, stops under a
lasting runner shortage, and names every repetition that did not land.

## The fix

1. **A push refuses a failed repetition.** When a repetition ran and
   failed, `ci-experiment:push` refuses (exit 1), both before pushing and
   after a wait. A failed task rules out a candidate, and a top-up would
   hide the failure behind later successes. The refusal names the failed
   arm, its reason and a command to start again under a new slug. That
   command keeps the recorded base and puts `<fixed-candidate>` where the
   fixed candidate goes (or `<fixed-base>` and `<candidate-on-fixed-base>`
   when the baseline failed), and passes `--timeout-minutes` only when the
   job sets no timeout of its own.
2. **Each repetition is judged by its own jobs**, one per OS. A
   repetition has landed only when all its jobs succeeded; it is pending
   while any is unfinished; otherwise it is owed again. A repetition counts
   as landed only once its jobs succeeded; the target is met by
   repetitions landed or pending, and every command prints the landed and
   pending counts apart. An attempt whose run did not land lands none of
   its repetitions.
3. **Every repetition not landed is named.** `ci-experiment:runs` and the
   push's progress line after a run name each repetition that did not
   land, with its reason and its job. Gate-rejected attempts get no
   per-repetition detail.

## Runner shortage

The alternation now stops with exit 75 after two waits in a row in which
every run waited on completed with nothing landed and one or more jobs
cancelled, rather than pushing ever more attempts into a shortage of
runners. The count is of waits: one wait can hold an attempt of each arm,
so up to 3 attempts can be lost before the stop, as the README, `--help`
and the refusal say. A later push carries on from where it stopped.

## Generator

The generated workflow no longer copies the job under test's own `if:`
and `continue-on-error`. With them gone, a run that succeeded means every
repetition in it succeeded, so a successful run's jobs need not be read.

## Run types

A run listed or polled while in flight is an `InFlightRun`, which carries
no jobs. A run whose repetitions can be judged is an `AttemptRun`, which
carries either its jobs or the reason they were not read (the run
succeeded, or it failed to start). So only a judgeable run can reach the
judge; the runtime `InFlightJobsNotReadError` guard is gone. A repetition
outcome with a reason (cancelled, failed, skipped, missing) is a
`ReasonedOutcome` that always names its job; one without is an
`UnreasonedOutcome`; each refuses a standing of the other kind.

## API cost

A completed run's jobs are read unless it succeeded. An in-flight run's
jobs are read only when a history is built; the waiter reads none, so
polling makes the same requests as before
(`test_polling_counts_every_request_until_the_hours_limit` is unchanged).

## Context

- Work item:
  `meta/work/PP-1062-count-a-repetition-as-landed-only-when-its-job-ran.md`
- Research:
  `meta/research/codebase/2026-12-23-count-a-repetition-as-landed-only-when-its-job-ran.md`
- Plan:
  `meta/plans/2026-12-23-count-a-repetition-as-landed-only-when-its-job-ran.md`
- Validation:
  `meta/validations/2026-12-23-count-a-repetition-as-landed-only-when-its-job-ran-validation.md`
- Unblocks PP-1043's macOS half and PP-1063's per-class top-up.

## Testing

- [x] Test-driven unit tests across `repetition_job`, `generator`, `runs`,
  `history`, `push`, `commands`, `schedule` and `design`.
- [x] PP-1052's tests pass unchanged.
- [x] `mise run test:unit:tasks` and `mise run build-system:check` exit 0.
- [x] The bare `mise run` exited 0 end to end.
- [x] The corpus check
  (`accelerator-corpus::frontmatter_goldens this_repositorys_own_corpus_is_clean`)
  passes on this stack.
- [x] A live, read-only check:
  `mise run ci-experiment:runs -- --slug e1-release-guard-macos` reports
  baseline 1 and candidate 2 landed repetitions and names all 8 cancelled
  repetitions with their jobs. A `--dry-run` push plans one alternating
  attempt, `baseline/8 reps 8-8`.

## Notes for Reviewers

- Attempts pushed before this change may still carry the job-level `if:`
  and `continue-on-error`; their successful runs are trusted without
  reading jobs, so a failed repetition in one goes unseen. The README says
  so.
- While a push waits on a run, a repetition that fails mid-run is caught
  only when the run completes, because the waiter reads no jobs. The
  README says so.
- The review's two structural suggestions (building every printed push
  command in one place, and moving the repetition model out of
  `history.py`) are deferred to a low-priority follow-up under PP-1014,
  `meta/work/drafts/draft-55azre-give-the-experiment-harness-s-command-spelling-and.md`,
  not yet promoted to Linear (token timeouts).
- PP-1062's work item no longer lists `blocks: work-item:PP-1063`, since
  PP-1063's item has not reached `main` and the corpus check refuses the
  dangling reference.
- The `done` statuses of PP-1027, PP-1049 and PP-1062 are not yet synced
  to Linear (token timeouts).
