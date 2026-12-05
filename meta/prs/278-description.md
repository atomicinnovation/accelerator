---
type: "pr-description"
id: "278"
title: "Research how far explore-pr decks speed up review, and plan six improvements"
date: "2026-12-05T13:47:58+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/278"
pr_number: 278
tags: ["explore-pr", "research", "plans", "code-review"]
revision: "7ec3af8c8e6ee4b110ef7d6d00c5d05e997fb6b2"
repository: "accelerator"
last_updated: "2026-12-05T13:47:58+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Research how far explore-pr decks speed up review, and plan six improvements

## Summary

Does an `explore-pr` deck make the complete review of a large PR faster, and
where would more work on the skill pay off? This PR answers that from the
records of two real reviews and the transcripts of 24 builds. It then plans
the six improvements the research ranks highest, each to be implemented on
its own, in the order 1a, 4, 3, 1b, 2, 5.

Only Markdown under `meta/` changes. No skill or code changes.

Stacked on #276.

## Changes

- **Research**
  (`meta/research/codebase/2026-12-04-explore-pr-review-deck-effectiveness.md`):
  - Measures where a complete review of #258 spends its reading. 88% of the
    added lines are outside any stop, and 86% of the deck's prose explains
    the fifth of the lines that are production code. Tests (46%) and `meta/`
    records (34%) get one chapter and a sentence per file.
  - Profiles #250's finished review: decisions judged first, then chapter by
    chapter, then 6,690 lines marked by file verdict, including nine
    verdicts in one millisecond and a closing 7-minute sweep.
  - Costs 24 builds across 11 PRs: a median of $167 and 46 minutes for a
    full build, 77% of it in subagents. The cost comes from each reading
    pass's standing context times its turns, not from output.
  - Concludes that, for a reviewer who reads every line, the deck can only
    save time by making each line faster to read, and that the biggest
    savings are in tests, records and moved code rather than in the hard
    production code.
  - Ranks thirteen proposals in three tiers, with an investment order.
- **Six plans** (`meta/plans/2026-12-05-*.md`, all `draft`), in
  implementation order:
  - **1a, review pace** (`explore-pr-review-pace`): measure the reviewer's
    pace by layer from saved records, show the time left, time overview
    paths from what they read, record which views are opened, and add
    `scripts/build_cost.py` with a baseline. #250 becomes the baseline
    for everything after it.
  - **4, decision log** (`decision-log-reviewable-by-construction`):
    `implement-plan` keeps a `## Decision Log` in the plan and commits each
    concept at green with a `Decisions:` trailer. `explore-pr` checks each
    entry against the code instead of working the reasons out again. Ends
    in a pilot.
  - **3, reading plan** (`explore-pr-reading-plan`): every changed line gets
    exactly one *passage*, weighted essential, supporting, routine or bulk.
    The tour shows passages as notes on whole files, and bulk regions are
    confirmed on claims the build checks. `stop:` verdicts migrate to
    `passage:`.
  - **1b, quick wins** (`explore-pr-quick-wins`): word budgets by weight and
    depth, a diff that knows about moves and renames, merged duplicate prior
    findings, and a cheaper build: per-pass bundles, a compact contract, and
    a tests-and-records pass trialled on a cheaper model against criteria
    fixed in advance.
  - **2, context in place and tests by pins**
    (`explore-pr-context-in-place-and-tests-by-pins`): peek any identifier
    to its definition, open the enclosing block or file in place, group
    tests by what they pin, explain helpers once, and show families of
    near-identical tests with their differences marked.
  - **5, streamed deck and asking** (`explore-pr-streamed-deck-and-asking`):
    publish the overview and design first and each chapter as its pass
    finishes. The reviewer can ask questions in the page, and an "answer my
    questions" run answers them with citations the build checks.

## Context

- Grew out of the same review of #258 that led to #275 and #276.
- The reviewer's practice and pains were gathered by interview: they read
  every finding, decision, invariant and line, and the pains are *too much
  to read* and *the token cost of building*. Trust in the deck was not a
  pain.
- Each plan records the decisions agreed with the user in its Overview, and
  names the sibling plans whose interfaces it assumes.

## Testing

- [x] Documents only. No code, skills or tests change.
- [ ] `mise run` was not run: none of its tasks covers `meta/`.
- [ ] The plans have not been through `review-plan` yet.
- [ ] Dollar figures are estimates at list prices. Pricing
  `claude-fable-5-2` as Opus-class is an assumption that covers about $913
  of the ≈$3,930 total.

## Notes for Reviewers

- The plans number themselves after the research's investment order, not the
  order they are implemented in. 1a moved ahead of 1b so that every later
  plan that measures a build has `build_cost.py` first.
- Later plans build on earlier ones: 1b's word budgets use 3's passage
  weights, 2 builds on 3's whole-file frames, and 5 assumes passages and the
  decision log. Their "Interfaces this plan defines" and "Assumed from
  sibling plans" sections are where to check that they agree.
- The research's open questions are still open: where the lines outside the
  tour are actually read, whether `meta/` records count as part of a PR's
  review, and whether a cheaper model keeps the reasons as sound as the
  anchors.
