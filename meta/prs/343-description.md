---
type: "pr-description"
id: "343"
title: "[PP-1072] Remove the experiment harness's daily macOS job-hours limit"
date: "2026-12-25T13:29:18+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1072"
parent: "work-item:PP-1072"
relates_to: ["work-item:PP-1014", "work-item:PP-1022", "work-item:PP-1043"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/343"
pr_number: 343
tags: []
revision: "c273efecb6c0173160a616bd657014b1c4016e18"
repository: "accelerator"
last_updated: "2026-12-25T16:00:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1072] Remove the experiment harness's daily macOS job-hours limit

## Summary

The CI experiment gate refused macOS experiments once 4 macOS job-hours
had been counted in a UTC day. On 2026-12-25 E1 (PP-1043) reached 4h02m
against that limit with no real run queued, and its macOS experiments
stalled until midnight UTC. The repository is public, so macOS minutes
cost nothing. The only real concern is leaving macOS runners free for pull
requests and real `main` runs. The gate rules only admit an attempt and
never stop one already running, so this PR also makes macOS experiments
always yield: every macOS push uses single-repetition attempts, and the
gate is checked again before each next one. No other rule changes.

## Changes

- **Gate** (`tasks/ci_experiment/budget.py`): removes
  `BudgetLimit.DAILY_MACOS_JOB_HOURS`, `Budget.macos_job_hours_a_day`,
  the check itself and the code that added up each day's macOS job-hours
  (`_macos_job_hours_on`, `_job_hours`, `hours_and_minutes`). The
  remaining checks and their thresholds are unchanged.
- **Schedule** (`tasks/ci_experiment/schedule.py`,
  `tasks/ci_experiment/push.py`): a macOS experiment is always pushed as
  single-repetition attempts, at any time of day, so each holds a macOS
  runner for one repetition and the gate is checked again before the
  next. Off-peak and within the macOS concurrency limit, the two arms run
  side by side (the new `PAIRED_SINGLE_REPETITIONS` schedule); otherwise
  they alternate as before. `PushedAlternating` becomes
  `PushedSingleRepetitions`, holding one attempt or two. Since one wait
  can now hold an attempt of each arm, a runner shortage can lose up to 4
  attempts before the push stops, not 3.
- **Retired reason** (`tasks/ci_experiment/gate_reasons.py`): an old
  base's gate can still reject an attempt for `DAILY_MACOS_JOB_HOURS`.
  The title is read as a retired, transient limit that is never checked,
  so the push and the `runs` report name it instead of reporting
  `NO_VERDICT`.
- **Actions reading** (`tasks/ci_experiment/actions_state.py`): jobs are
  fetched only for runs in flight, and job start and completion times are
  no longer read, since nothing uses them now. The previous-day run
  listing stays, because a `waiting` run created yesterday is found only
  through it.
- **Dry-run report** (`tasks/ci_experiment/commands.py`): stops printing
  each attempt's planned macOS job-hours. With that gone,
  `ExperimentRunPlan.macos_job_hours` and `ListedJob.is_unfinished` had no
  callers, so they are removed too.
- **Tests**: the tests that pinned the 4-hour rule and its day-boundary
  accounting are replaced by tests of the new behaviour:
  - after a 12-hour macOS day, a macOS run is still admitted;
  - the same long day is still refused, for that reason alone, by the
    macOS concurrency limit at peak and by a running real macOS job;
  - off-peak, a long macOS pair runs side by side as single-repetition
    attempts, never as one multi-repetition attempt, and a real macOS job
    arriving after the first pair stops the next push;
  - neither 11 hours of macOS use nor a day of runs used up splits a pair;
    only the macOS concurrency reading does;
  - a push after hours of finished macOS jobs today runs both arms side by
    side;
  - an old gate's `DAILY_MACOS_JOB_HOURS` reason is named, alone or
    beside another reason;
  - the dry-run report mentions no macOS job-hours.

  Two tests for the macOS pair, one at peak and one with another macOS
  experiment in flight, still expect alternation and are unchanged.
- **Docs**: `tasks/README.md` now says macOS job-hours are not limited
  and why, that the rules only admit an attempt so macOS pushes always use
  single-repetition attempts, and that slugs from older bases keep the
  4-hour limit, shared with newer slugs' hours. The epic's budget (PP-1014) and the four loop items that
  restate it (PP-1025, PP-1032, PP-1036, PP-1038) drop the limit.
- **Work item**: PP-1072, its review, the PR review, and the Linear sync
  state from promoting it. PP-1072 records the decisions taken after the
  PR's review.

## Context

- Work item: `meta/work/PP-1072-remove-the-ci-experiment-harness-s-daily-macos-job-hours-limit.md`
- The user first asked to raise the limit to 12 hours, then decided to
  remove it. The work item records the reasons.

## Testing

- [x] Wrote the new behaviour tests first and watched them fail against
      the old gate (9 failures), then made the change.
- [x] Wrote each review fix's tests first and watched the new behaviour
      fail, then made the change.
- [x] `mise run test:unit:tasks --filter ci_experiment`: 1427 passed.
- [x] `mise run build-system:check`: clean.
- [x] `mise run test:unit:cli --filter 'test(this_repositorys_own_corpus_is_clean)'`:
      passed.
- [x] `mise run` (the full default task): exit 0. The gate-closure
      tests passed in that run, and the set of gate modules is unchanged.

## Notes for Reviewers

- **Experiments that already exist keep the 4-hour limit.** The push
  command refuses to run from a harness whose gate modules differ from
  the base commit's (`HarnessDiffersError`). Any slug started before this
  merges must keep pushing from a workspace at its own base, so it stays
  under that base's 4-hour limit, and its old gate counts every
  experiment run's macOS hours in the day, newer slugs' included. Only
  experiments started from a later base get unlimited macOS hours. That
  includes E1: it benefits only if it is restarted from a newer base.
- **macOS experiments trade some throughput for yielding.** A long
  off-peak macOS pair no longer runs as one multi-repetition block per
  arm. Each repetition is its own attempt and spends one of the day's 24
  experiment runs, so a 5-repetition pair now uses 10 runs, not 2.
- PP-1072 is marked `done` locally, but pushing that status to Linear
  still fails with `E_COMMAND_TIMED_OUT` from `linear.token_cmd` (four
  attempts so far). Run `accelerator work sync --push-only --target
  PP-1072` once the token command responds.
