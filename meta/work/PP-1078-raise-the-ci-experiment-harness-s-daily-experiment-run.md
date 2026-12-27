---
type: "work-item"
id: "PP-1078"
external_id: "PP-1078"
aliases: ["draft-d3d6np"]
title: "Raise the CI experiment harness's daily experiment-run limit to 60"
date: "2026-12-25T16:21:51+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "done"
kind: "task"
priority: "medium"
parent: "work-item:PP-1014"
relates_to: ["work-item:PP-1072", "work-item:PP-1043"]
tags: []
last_updated: "2026-12-25T16:43:19+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1078: Raise the CI experiment harness's daily experiment-run limit to 60

**Kind**: Task
**Status**: Done
**Priority**: Medium
**Author**: Toby Clemson

## Summary

Raise the CI experiment harness's daily limit on experiment runs from 24 to
60 a UTC day, and build the rule's reason text and breach detail from
the limit's value rather than writing the number twice. Since macOS experiments push one repetition per attempt, a single
10-per-arm macOS experiment (10 repetitions of each of its two arms, the
baseline and the candidate) uses about 20 of the 24 runs, so the limit,
not the runners, now caps how much an agent can measure in a day. Every
other gate rule stays as it is.

## Context

- The gate is the set of budget and guard rules run both by the push
  command before it pushes and by the in-workflow gate job of each
  experiment run. Its daily-runs rule counts the experiment runs created
  in the current UTC day plus the runs the push is about to create, one
  per attempt pushed, and refuses when that total passes the limit.
- Since PR #343 (PP-1072) every macOS push uses single-repetition
  attempts, so macOS experiments always yield to real runs (any run in
  the repository that is not an experiment). Each attempt is one
  experiment run, so a macOS experiment with 10 repetitions per arm needs
  about 20 runs. With 24 a day, that leaves about 4 runs for every other
  experiment that day, and another macOS experiment cannot finish until
  00:00 UTC.
- The user (the repository's maintainer, who directs the agents and
  merges their pull requests) decided on 2026-12-25 to raise the limit to 60. Their
  reasoning: the repository is public, so runner minutes are free and the
  run limit is not about cost. Keeping runners for pull requests and real
  `main` runs is the job of the other gate rules, which stay: at most 1
  macOS experiment job at a time, or 2 off-peak (no real run queued or in
  progress for the last 30 minutes); at most 5 concurrent experiment
  jobs; at most 2 experiment runs in flight; a pause while a real run has
  a job queued for over 3 minutes or a macOS job queued or running; and a
  pause while 3 or more real runs are in progress.
- The epic's other budgets are not gate rules and do not change: the
  experiments' 20 GB cache quota under their own key prefix, and at most
  1,000 GitHub API requests an hour, which the harness enforces itself
  whatever the number of runs.
- The in-workflow gate checks an experiment against the gate modules (the
  harness modules the gate imports) of the experiment's base commit, and
  the push command refuses to push from a harness whose gate modules
  differ from the base's. So the change applies only to experiments based
  on a commit that carries it.

## Requirements

- The gate admits up to 60 experiment runs a UTC day, counting the runs
  already created that day and the runs the push is about to create, and
  refuses beyond that.
- The breach detail states the limit of the budget the gate checks
  against. The reason text, a fixed description of the rule, is built
  from the default budget's limit, so the number is written once.
- Every other gate rule and its threshold is unchanged.
- `tasks/README.md`, the epic's budget (PP-1014) and the loop items that
  restate it (PP-1025, PP-1032, PP-1036, PP-1038) state 60 experiment runs
  a day, and PP-1014 says why: runner minutes are free for a public
  repository, and the other rules keep runners for real runs.
- `tasks/README.md`'s note on slugs (an experiment's name, fixed to one
  base commit) begun from older bases says that a slug begun from a base
  that limits runs to 24 a day keeps that limit, counted over every
  experiment run that day, newer slugs' included.

## Acceptance Criteria

- [x] Given the default budget, no experiment run in flight, no real run
      queued or in progress, and 59 experiment runs created today, when an
      experiment plans one more run, then the gate admits it; given 60
      runs created today, when an experiment plans one more run, then the
      gate refuses only for the daily-runs limit, with the detail "61
      against a limit of 60".
- [x] Given the default budget, no experiment run in flight, no real run
      queued or in progress, and 60 finished experiment runs created on
      one UTC day and none since, when an experiment plans one run at
      00:00 UTC the next day, then the gate admits it.
- [x] Given the default budget and 58 experiment runs created today, when
      a push plans 2 runs, then the daily-runs limit is not breached; when
      it plans 3, then it is, with the detail "61 against a limit of 60".
- [x] Given a budget whose daily-runs limit is 30 and 30 runs created
      today, when an experiment plans one run, then the breach detail is
      "31 against a limit of 30".
- [x] The daily-runs reason text reads "at most 60 experiment runs a
      day", under any budget, and the daily-runs limit's value is written
      in one place in `tasks/ci_experiment/budget.py`, from which both the
      default budget and the reason text take it.
- [x] The other limits (1 macOS job at a time, 2 off-peak; 5 concurrent
      jobs; 2 in flight; the pauses for a real job queued over 3 minutes, a
      real macOS job queued or running, and 3 or more real runs in
      progress) keep their values, and their existing tests pass
      unmodified.
- [x] `tasks/README.md`, PP-1014, PP-1025, PP-1032, PP-1036 and PP-1038
      each state 60 experiment runs a day; PP-1014's budget says runner
      minutes are free for a public repository and the other gate rules
      keep runners for pull requests and real `main` runs; and a search
      for "24 experiment runs", "24 runs a day", "24 a day" and "limit of
      24" finds nothing in `tasks/` or in those items, except the README's
      note on slugs from older bases.
- [x] `tasks/README.md`'s note on slugs from older bases states that such
      a slug keeps the limit of 24 runs a day, counted over every
      experiment run that day, newer slugs' included.
- [x] The tests that pin the gate's module closure (the set of harness
      modules the in-workflow gate imports) pass.
- [x] `mise run` exits 0.

## Dependencies

- Blocked by: none
- Blocks: none formally. The change takes effect once the user merges
  it, and then only for new slugs whose base commit includes it. Work
  that needs more macOS experiment runs a day, such as PP-1022's,
  benefits when its slugs start from such a base.
- E1 (PP-1043) runs on an older base. On any day it is still running,
  newer slugs' runs count against its 24, so running them can stop E1's
  attempts until 00:00 UTC. Whoever runs E1 either restarts it from a
  base that carries this change or leaves it room that day.

## Assumptions

- Slugs begun from a base that predates this change keep their base's
  limit of 24, because they must be pushed from a harness matching the
  base. Their old gate counts every experiment run that day, newer slugs'
  included, so once 24 runs are used that day their attempts are refused
  until 00:00 UTC. Starting such an experiment again from a newer base is
  left to whoever runs it; nothing is done for slugs already begun.
- Free runner minutes for a public repository are an external condition
  this relies on, as in PP-1072.
- More runs a day do not raise cache storage past the experiments' 20 GB
  quota, which bounds what experiments save whatever their number; the
  epic's stopping rule for a read-only cache still applies.

## Technical Notes

- The rule lives in `tasks/ci_experiment/budget.py`
  (`BudgetLimit.DAILY_RUNS` and `Budget.runs_a_day`, checked by
  `BudgetGate._daily_runs`).

## Drafting Notes

- 60 is the user's number. It allows about three 10-per-arm macOS
  experiments a day, or one beside a full day of ubuntu experiments.
- PP-1015's record, plans, research and earlier reviews, and PP-1072's
  record, state the old limit as history and are left as they are.

## References

- Epic: PP-1014 (its budget)
- Related: PP-1072 (single-repetition macOS attempts), PP-1043 (E1),
  PP-1022 (needs macOS experiments)
- Loop items restating the budget: PP-1025 (stage 2), PP-1032 (stage 3),
  PP-1036 (merge to release), PP-1038 (stage 1)
