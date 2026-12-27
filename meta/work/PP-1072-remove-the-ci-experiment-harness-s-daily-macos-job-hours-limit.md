---
type: "work-item"
id: "PP-1072"
external_id: "PP-1072"
aliases: ["draft-mt6j2z"]
title: "Remove the CI experiment harness's daily macOS job-hours limit"
date: "2026-12-25T12:53:56+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "done"
kind: "task"
priority: "medium"
parent: "work-item:PP-1014"
relates_to: ["work-item:PP-1022", "work-item:PP-1043"]
tags: []
last_updated: "2026-12-25T13:04:51+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1072: Remove the CI experiment harness's daily macOS job-hours limit

**Kind**: Task
**Status**: Done
**Priority**: Medium
**Author**: Toby Clemson

## Summary

Remove the CI experiment harness's daily limit of 4 macOS job-hours, so
macOS experiments are no longer refused for the hours they have used in a
UTC day. On quiet days, when no real run is queued or in progress, that
limit and not the real-run queue stops macOS experiments, and PP-1022
needs macOS experiments. Every other gate rule stays as it is.

## Context

- On 2026-12-25 E1 (PP-1043) reached the limit: the gate counted 4h02m of
  macOS job-hours (hours used today plus the planned jobs at their
  timeouts) against 4h00m, while no real run was queued. Its macOS
  experiments were refused until the day cleared at 00:00 UTC.
- A restart cannot lift the limit. The in-workflow gate checks an
  experiment against the gate modules of the experiment's base commit, and
  the push command refuses to push from a harness whose gate modules differ
  from the base's. So the change applies only to experiments based on a
  commit that carries it.
- The gate is the set of budget and guard rules run both by the push
  command before it pushes and by the in-workflow gate job. The macOS pair
  decision, whether both arms of a macOS experiment (baseline and
  candidate) push together, is the push command's schedule; it consults
  the gate's macOS limits.
- The user first asked on 2026-12-25 to raise the limit to 12 hours, then
  decided to remove it. Their reasoning: the repository is public and
  open source, so macOS runner minutes cost nothing. The only concern is
  not taking every macOS runner from pull requests and real `main` runs,
  and the other gate rules already guard that: no experiment push while a
  real run has a macOS job queued or running; at most 1 macOS experiment
  job at a time, or 2 off-peak; at most 2 experiment runs in flight; at
  most 5 concurrent experiment jobs; a pause while a real run has a job
  queued for over 3 minutes; and a pause while 3 or more real runs are in
  progress. The daily limit of 24 experiment runs also stays.

## Requirements

- The gate no longer has a daily macOS job-hours rule: its reason,
  setting and accounting are removed.
- macOS experiments always yield to real runs: every macOS push, at any
  time of day, uses single-repetition attempts, so each attempt holds a
  macOS runner for one repetition and the gate is checked again before the
  next. Whether both arms run side by side, an attempt each, depends only on
  being off-peak and within the macOS concurrency limit; otherwise they
  alternate.
- Nothing that reported macOS job-hours against the limit still does: the
  dry-run report no longer gives each attempt's planned macOS job-hours.
- Every other gate rule and its threshold is unchanged.
- `tasks/README.md`, the epic's budget (PP-1014) and the loop items that
  restate it (PP-1025, PP-1032, PP-1036, PP-1038) no longer state a daily
  macOS job-hours limit; the epic records why there is none.

## Acceptance Criteria

- [x] Given the default budget, no real run queued or in progress for the
      last 30 minutes (off-peak) and 12 hours of finished macOS experiment
      jobs today, when an experiment plans one macOS job, then the gate
      admits it.
- [x] Given that same long macOS day, at peak with another macOS
      experiment run in flight, the gate refuses only for the macOS
      concurrency limit; and with a real run's macOS job running, it
      refuses only for the real macOS job.
- [x] Given off-peak, no other macOS experiment in flight, 11 hours of
      macOS jobs already used today and a macOS pair whose jobs would run
      for many hours (5 repetitions per arm at a 180-minute timeout), the
      schedule pushes both arms side by side as single-repetition attempts,
      never as a multi-repetition attempt, and consults the gate again
      before each next attempt; a day of runs used up does not change that;
      at peak, or off-peak with another macOS experiment in flight, it
      alternates.
- [x] A dry-run report lists every limit the gate checks, none of them a
      daily macOS job-hours limit, and gives no planned macOS job-hours for
      any attempt.
- [x] The other limits (1 macOS job at a time, 2 off-peak; 5 concurrent
      jobs; 24 runs a day; 2 in flight; the pauses for a real job queued
      over 3 minutes, a real macOS job queued or running, and 3 or more
      real runs in progress) keep their values. Existing tests for them
      pass unmodified; the only existing tests changed or removed are those
      whose subject is the daily macOS job-hours rule, the pair decision's
      use of it or the dry-run's macOS job-hours.
- [x] A search for `DAILY_MACOS_JOB_HOURS`, `macos_job_hours`,
      `hours_and_minutes`, `4 macOS job-hours` and `job-hours a day` finds
      nothing in PP-1014, PP-1025, PP-1032, PP-1036 and PP-1038, and in
      `tasks/` only the retired reason that reads an old gate's rejection
      and the README's note on slugs from older bases.
- [x] Given an attempt rejected by an old base's gate for
      `DAILY_MACOS_JOB_HOURS`, alone or beside another reason, the push
      and the `runs` report name it as a transient reason, not as a gate
      that reached no verdict.
- [x] PP-1014's budget says there is no macOS job-hours limit and gives
      the reason: free runner minutes for a public repository, with the
      other rules keeping macOS runners for real runs.
- [x] `mise run` exits 0.

## Decisions

- 2026-12-25, after the PR's review: removing the limit took away the only
  thing that split a long off-peak macOS pair into single-repetition
  attempts, so a pair could hold 2 macOS runners for hours while a pull
  request or a `main` run queued behind it; the gate rules only admit an
  attempt and never stop one already running. The user's concern is that
  experiments must not take macOS runners from real runs, so macOS
  experiments always yield: every macOS push uses single-repetition
  attempts, at any time of day, and the gate is checked before each next
  attempt. Both arms may still run side by side, an attempt each, when the
  concurrency limits admit it. A wait can then hold an attempt of each
  arm, so a runner shortage can lose up to 4 attempts before the push
  stops, not 3.
- 2026-12-25, after the PR's review: an old base's gate can still reject
  an attempt for `DAILY_MACOS_JOB_HOURS`, and a new harness waits on such
  an attempt before it refuses the slug for its harness. So that reason
  stays readable as a retired limit, transient and never checked, and the
  push and the `runs` report name it rather than reporting no verdict.

## Dependencies

- Blocked by: none
- Blocks: none formally. Only experiments started, as a new slug (an
  experiment's name, fixed to one base commit), from a base commit that
  carries this change once the user merges it get unlimited macOS hours.
  E1 (PP-1043) runs on a base that predates it, so it benefits only if it
  is started again from a newer base; otherwise it finishes under the old
  limit and the gain goes to later experiments, such as PP-1022's and
  PP-1063's macOS live check.

## Assumptions

- Experiments whose base commit predates this change keep their base's
  4-hour limit, because they must be pushed from a harness matching the
  base. Nothing is done for slugs already begun. Their old gate counts the
  macOS hours of every experiment run in the day, newer slugs' included,
  so once those pass 4 hours their macOS attempts are refused until 00:00
  UTC. `tasks/README.md` says so.
- The other gate rules are enough to keep macOS runners for real work, as
  the user judged; free runner minutes for a public repository are an
  external condition this relies on.

## Technical Notes

- The rule lives in `tasks/ci_experiment/budget.py`
  (`BudgetLimit.DAILY_MACOS_JOB_HOURS`, `Budget.macos_job_hours_a_day`
  and its accounting). `tasks/ci_experiment/schedule.py` consults it for
  the macOS pair decision, and the dry-run report in
  `tasks/ci_experiment/commands.py` prints each attempt's planned macOS
  job-hours from `ExperimentRunPlan.macos_job_hours`.

## Drafting Notes

- PP-1015's record, plans, research and earlier reviews state the old limit
  as history and are left as they are.

## References

- Epic: PP-1014 (its budget)
- Related: PP-1022 (needs macOS experiments), PP-1043 (E1, which hit the
  limit), PP-1063 (runs macOS repetitions)
- Loop items restating the budget: PP-1025 (stage 2), PP-1032 (stage 3),
  PP-1036 (merge to release), PP-1038 (stage 1)
- Harness: PP-1015
