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
last_updated: "2026-12-25T13:29:18+00:00"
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
requests and real `main` runs, and the other gate rules already handle
that. This PR removes the daily limit and changes no other rule.

## Changes

- **Gate** (`tasks/ci_experiment/budget.py`): removes
  `BudgetLimit.DAILY_MACOS_JOB_HOURS`, `Budget.macos_job_hours_a_day`,
  the check itself and the code that added up each day's macOS job-hours
  (`_macos_job_hours_on`, `_job_hours`, `hours_and_minutes`). The
  remaining checks and their thresholds are unchanged.
- **Schedule** (`tasks/ci_experiment/schedule.py`): a macOS experiment's
  two arms now push together whenever it is off-peak and both fit within
  the macOS concurrency limit. Hours already used, and the pair's planned
  hours, no longer split them.
- **Dry-run report** (`tasks/ci_experiment/commands.py`): stops printing
  each attempt's planned macOS job-hours. With that gone,
  `ExperimentRunPlan.macos_job_hours` and `ListedJob.is_unfinished` had no
  callers, so they are removed too.
- **Tests**: the tests that pinned the 4-hour rule and its day-boundary
  accounting are replaced by tests of the new behaviour:
  - after a 12-hour macOS day, a macOS run is still admitted;
  - the same long day is still refused, for that reason alone, by the
    macOS concurrency limit at peak and by a running real macOS job;
  - off-peak, a long macOS pair still pushes together after 11 hours of
    use;
  - the dry-run report mentions no macOS job-hours.

  Two tests for the macOS pair, one at peak and one with another macOS
  experiment in flight, still expect alternation and are unchanged.
- **Docs**: `tasks/README.md` now says macOS job-hours are not limited
  and why. The epic's budget (PP-1014) and the four loop items that
  restate it (PP-1025, PP-1032, PP-1036, PP-1038) drop the limit.
- **Work item**: PP-1072, its review, and the Linear sync state from
  promoting it.

## Context

- Work item: `meta/work/PP-1072-remove-the-ci-experiment-harness-s-daily-macos-job-hours-limit.md`
- The user first asked to raise the limit to 12 hours, then decided to
  remove it. The work item records the reasons.

## Testing

- [x] Wrote the new behaviour tests first and watched them fail against
      the old gate (9 failures), then made the change.
- [x] `mise run test:unit:tasks --filter ci_experiment`: 1417 passed.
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
  under that base's 4-hour limit. Only experiments started from a later
  base get unlimited macOS hours. That includes E1: it benefits only if
  it is restarted from a newer base.
- If this harness reads an old run's gate annotations, any titled
  `DAILY_MACOS_JOB_HOURS` are no longer recognised. When that is the only
  reason, the `runs` report shows the attempt as `NO_VERDICT` and does
  not crash.
- `ListedJob` still carries `started_at` and `completed_at`. Nothing in
  production reads them any more, but the tests use them to build a long
  macOS day. Remove them if you'd rather keep `ListedJob` minimal.
- PP-1072 is marked `done` locally, but pushing that status to Linear
  failed twice with `E_COMMAND_TIMED_OUT` from `linear.token_cmd`. Run
  `accelerator work sync --push-only --target PP-1072` once the token
  command responds.
