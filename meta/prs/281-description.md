---
type: "pr-description"
id: "281"
title: "Measure the reviewer's own pace, and time each reading path from what it reads"
date: "2026-12-05T16:29:43+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/281"
pr_number: 281
tags: ["explore-pr", "skills", "review-pace", "instrumentation", "build-cost"]
revision: "1e24021586121ed1f57c0008141d575a3cbee4c3"
repository: "accelerator"
last_updated: "2026-12-05T16:29:43+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Measure the reviewer's own pace, and time each reading path from what it reads

## Summary

An `explore-pr` deck saves a record for every verdict and line mark, but its
time estimates were guesses. The attention map used fixed planning rates, and
the model wrote the overview's path times by hand. This PR implements plan 1a,
"Measure explore-pr Review Pace". The deck now measures the reviewer's own
pace from those records, shows the time left at that pace, and times each
reading path from what it reads. It also records what the owner opens and for
how long, adds a profiler with #250 as its baseline, and adds a script that
measures what a build costs, with four past builds as its baseline.

Stacked on #278 (`main` ← #280 ← #275 ← #276 ← #278 ← this).

## Changes

- **Pace model** (`assets/review-pace.js`, `ReviewPace`): a pure UMD
  module, inlined into every build and also used by the profiler.
  - It groups saves into sittings (a gap of over 45 minutes starts a new one).
    Records saved with the same timestamp form one gesture, and each line is
    credited to the first verdict that reads it.
  - **Bulk confirmations are kept out of the pace.** A gesture counts as
    confirmed when it holds more than one record, is faster than 3,000 lines
    an hour, or confirms a bulk passage. Without the cutoff, #250's pace
    would read 1,633 lines an hour instead of 382.
  - Pace is reported per layer, as total lines over total hours. It only
    appears once a layer has at least 100 paced lines over 10 minutes.
- **Pace in the page** (`assets/page.html`): **Where you are** shows the time
  so far, the pace per layer, the lines confirmed in bulk, and the time left.
  The Files meter and the attention map use the same pace, and fall back to
  the planning rates for any layer without one, saying so. **Your notes** can
  copy the records as JSON for the profiler.
- **Path times from what each path reads**: overview `paths[]` drop `time`
  and list `reads` (`design`, `chapter:<id>`, `chapter:<id>:figures`, the
  catalogues, `layer:<id>`, `view:<id>`).
  - `build.py` checks each reference against a registry (`PATH_READS`,
    `CHAPTER_PARTS`) and writes the path's `size`: words, figures, view
    minutes, and the lines read, with each line counted once.
  - The page turns that size into a time: prose at 200 words a minute, 45
    seconds a figure, and code at the reviewer's pace or the planning rate.
  - A path with no `reads`, or one that still gives a `time`, is a build
    warning.
- **Layers keep their rules**: `assemble` passes each layer's `match` and
  `fallback` to the page, so any path can be placed in a layer, including
  one the deck no longer lists.
- **Activity, for the owner alone** (`assets/review-activity.js`,
  `ReviewActivity`):
  - The page folds what is opened into spans of active time per view or item.
    Only visible, in-use time counts, and glances under 5 seconds are
    dropped.
  - A hosted deck saves the spans in an `activity` collection that only the
    owner can read or write. A standalone deck keeps them in local storage.
  - Recording stops at 1,000 documents, or when the store refuses for any
    reason other than being busy. It never affects review saving.
  - The page shows none of this. `SKILL.md` step 10 and `re-running.md` now
    declare the `activity` rule.
- **Profiler** (`scripts/profile_review.js`): reports a deck's records, and
  its activity when given, as Markdown or JSON. It covers sittings, pace by
  layer, sensitivity to the bulk cutoff, and confirmed gestures. With
  activity, it adds dwell time and items that were opened but not marked.
- **#250 baseline** (`evals/baselines/pr-250/`): the records with notes
  stripped, the content the profiler needs, and the generated profile. A
  golden test keeps the three in step.
- **Build cost** (`scripts/build_cost.py`): turns a build session's
  transcripts into turns, context, tokens and dollars per pass, plus dollars
  per 1,000 changed lines. `evals/baselines/build-cost/` holds builds 258-1,
  250-1, 250-2 and 264-2, which match the cost report's totals, and the
  targets plan 1b is judged against.
- **Overview recount fix** (`refreshOverview`, `OVERVIEW_PROBE`): see
  Notes for Reviewers.
- **Plan record**: `meta/plans/2026-12-05-explore-pr-review-pace.md` records
  each phase, its deviations and the full check.

## Context

- Plan: `meta/plans/2026-12-05-explore-pr-review-pace.md` (plan 1a; proposal
  5 and half of proposal 13 in
  `meta/research/codebase/2026-12-04-explore-pr-review-deck-effectiveness.md`).
- It comes first of the six explore-pr plans in #278 (order 1a, 4, 3, 1b, 2,
  5). Plan 1b's measured rebuild and plan 4's pilot both need
  `build_cost.py`, and the plans after this one are judged against the #250
  profile.

## Testing

- [x] The skill's suites pass:
  `uv run --with pytest python -m pytest -q .claude/skills/explore-pr/tests`
  and `node --test .claude/skills/explore-pr/tests/*.test.js`. New suites:
  `review-pace`, `review-activity`, `profile-review` (including the #250
  golden files), `test_paths.py` and `test_build_cost.py`.
- [x] `ruff format --check` and `ruff check` on `.claude/skills/explore-pr`
  are clean.
- [x] The smoke check against a rebuilt #258 deck (with `reads`) reports
  `"ok": true`, with `PACE_PROBE`, `PATH_TIMES_PROBE` and `ACTIVITY_PROBE`
  passing. `OVERVIEW_PROBE` was added with the recount fix.
- [x] `build_cost.py` reproduces the cost report: $151.73 for 258-1, and
  250-1, 250-2 and 264-2 round to $162.7, $154.0 and $187.5.
- [x] **Hosted checks** on a private scratch deck: activity is recorded for
  the owner and hidden at viewer level, and verdicts are saved.
- [x] The overview recount fix was confirmed by the user on the hosted deck.
- [ ] `mise run` is green except for `docs:audit:check`. That failure is
  already on `main`: the ignore of GHSA-fc5q-39xc-vjpf in
  `docs-site/audit-ignores.toml` is past its review-by date. #280, at the
  bottom of this stack, fixes it.

## Notes for Reviewers

- **The overview recount bug was already there, and is fixed here.** The
  user found it while checking this PR. A deck that loaded on the Overview
  did not update the Overview's counts after a verdict. The page draws its
  first view before the store loads, and a state change redrew only part of
  the Overview. **Where you are**, the chapters' sign-off and the readiness
  counts stayed at zero until the reviewer left the Overview and came back.
  The meters were right. The bug dates from the skill's first commit.
  `refreshOverview` now redraws all four, and `OVERVIEW_PROBE` covers it.
- **Existing hosted decks need the `activity` rule declared before the new
  page is published to them.** Publish in the other order and the root
  rule's `read: "view"` would let every viewer read the owner's activity.
  `re-running.md` gives the order.
- **Existing workspaces will warn after a rebuild** until their `paths` give
  `reads` and drop `time`. This is intended.
- Deviations from the plan, each recorded in the plan's implementation
  notes:
  - A record with no `status` (a note alone, or a verdict taken back) reads
    nothing.
  - A path's lines are counted once, however many of its reads show them.
    Without this, #258's ownership path counted 3,195 lines instead of
    2,849.
  - The tour notes the passage in view as soon as it leads, so a stop held
    for 7 seconds is no longer dropped as a glance.
  - `PASS_ID` no longer reads "for" as a pass id.
- The planning rates are not recalibrated. The #250 profile reports the
  measured pace beside them.
- Build costs are estimates at list prices, with `claude-fable-5-2` priced
  as Opus. Changed lines per pass are approximate, because the surviving
  workspaces were rebuilt at later heads.
