---
type: "pr-description"
id: "349"
title: "[PP-1078] Raise the CI experiment harness's daily run limit to 60"
date: "2026-12-27T05:20:45+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1078"
parent: "work-item:PP-1078"
relates_to: ["work-item:PP-1014", "work-item:PP-1072", "work-item:PP-1043"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/349"
pr_number: 349
tags: ["build-system", "ci"]
revision: "a3e24b14ee31e32056e969a3e7f1d784f02c6bc2"
repository: "accelerator"
last_updated: "2026-12-27T12:00:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1078] Raise the CI experiment harness's daily run limit to 60

## Summary

This PR raises the CI experiment harness's limit on experiment runs from 24
to 60 a UTC day. Since PR #343 (PP-1072), every macOS attempt is a single
repetition, so one 10-per-arm macOS experiment uses about 20 of the 24
runs. That made the daily limit, not the runners, the cap on how much an
agent can measure in a day. The repository is public, so runner minutes
are free. The other gate rules, which stay unchanged, keep runners free for
pull requests and real `main` runs.

The PR also carries the recorded Linear sync: the sync state file and the
local changes the syncs made, including promoting six drafts to PP-1073 to
PP-1078.

## Changes

### The run limit

- `tasks/ci_experiment/budget.py`: a new `EXPERIMENT_RUNS_A_DAY = 60` sets
  the limit in one place. `Budget.runs_a_day` defaults to it, and
  `BudgetLimit.DAILY_RUNS`'s reason text is built from it. The breach
  detail still states the limit of whichever budget the gate checks.
- `tests/unit/tasks/ci_experiment/`: the boundary tests move to 59/60
  ("61 against a limit of 60"). New tests cover:
  - every planned run counting towards the day's total (58 earlier runs
    plus 2 planned is admitted, plus 3 is refused)
  - the breach detail taking the limit from a non-default budget (30)
  - the reason text stating 60

  The gate, push, runs and commands tests update only their 24/25
  fixtures. The boundary tests keep 59/60 written out; fixtures that only
  need a full day of runs use `EXPERIMENT_RUNS_A_DAY`.
- `tasks/ci_experiment/gate_reasons.py`, `runs.py`: a gate from an older
  base still writes `at most 24 experiment runs a day: ...`. Reading its
  annotation now strips that earlier reason text as well as the current
  one, so `ci-experiment runs` shows only the measurement. A test feeds an
  old gate's 24-limit annotation.
- `tasks/README.md`: the budget now says 60. A new note says that a slug
  begun from an older base keeps its limit of 24. Its old gate counts
  every experiment run that day, newer slugs' runs included.
- `meta/work/`: the epic's budget (PP-1014) and the four loop items that
  restate it (PP-1025, PP-1032, PP-1036, PP-1038) now say 60. PP-1014
  also says why.

### The recorded Linear sync

- `.accelerator/state/integrations/linear/last-sync.json` records the
  PP-1063 and PP-1072 syncs, then the syncs that promoted six drafts and
  pushed twenty-one items. It now holds 482 items.
- The drafts promoted to Linear keys, with their files moved out of
  `meta/work/drafts/`:
  - draft-0j2f3y → PP-1073
  - draft-p8yba0 → PP-1074
  - draft-g3rqsw → PP-1075
  - draft-awnxed → PP-1076
  - draft-t7whcn → PP-1077
  - draft-d3d6np → PP-1078 (this PR's work item)
- The promotion also updated references to these drafts in plans,
  research, reviews, validations, PR descriptions and the related work
  items. The three edits under `meta/measurements/` (the PP-1014 ledger's
  Work item and Follow-up fields, and the exit-126 log excerpts' work
  item) were made by hand: promotion does not reach that directory.
- The promotion also rewrote draft IDs in historical and quoted prose,
  where the draft ID was what was true at the time: the draft-g3rqsw
  plan's step 0, success-criterion grep and decisions D1 and D4, its
  validation, the PR #344 to #346 descriptions and the #344 and #345
  reviews (whose recorded titles no longer matched GitHub), and PP-1077's
  own evidence. Those statements name the draft IDs again; where one
  describes a state that has since changed, a dated note gives the key it
  was promoted to. PP-1076's `meta/work/drafts/../PP-1075-...` path is now
  direct. PP-1077 gains this over-rewrite as a second finding, with
  acceptance criteria that promotion keep historical and quoted prose and
  write direct paths.
- After rebasing onto PR #348, draft-adaz61 (added by #348) now points at
  PP-1074 instead of draft-p8yba0. This covers its `relates_to` entry, its
  prose and its path to the moved work-item file.

## Context

- Work item: `meta/work/PP-1078-raise-the-ci-experiment-harness-s-daily-experiment-run.md`
  (its review: `meta/reviews/work/draft-d3d6np-raise-the-ci-experiment-harness-s-daily-experiment-run-review-1.md`)
- Epic: PP-1014. Related: PP-1072 (single-repetition macOS attempts) and
  PP-1043 (E1).

## Testing

- [x] `mise run fix && mise run check` exit 0
- [x] `mise run` (the full local CI mirror) exits 0
- [x] The tests that pin the gate's module closure pass
- [x] The tests for the other limits pass with no changes
- [x] No item was lost when merging the sync state file with #348: every
      key from both sides is present, and #348's change to PP-1043's entry
      is kept

## Notes for Reviewers

- The change applies only to experiments whose base commit carries it.
  Slugs begun from an older base, such as E1 (PP-1043), keep the limit of
  24. On any day such a slug is still running, newer slugs' runs count
  against its 24 and can block its attempts until 00:00 UTC.
- The research, plan and review files of the promoted drafts keep their
  `draft-…` filenames, so references to those paths still use the draft
  IDs.
