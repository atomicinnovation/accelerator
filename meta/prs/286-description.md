---
type: "pr-description"
id: "286"
title: "Budget the deck's words, show moved code, merge repeated findings and cut build turns"
date: "2026-12-06T21:47:24+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/286"
pr_number: 286
tags: ["explore-pr", "skills", "build-cost", "word-budgets", "move-detection", "findings"]
revision: "3c5b236be942f995870b68d6d1bb355525ce3b87"
repository: "accelerator"
last_updated: "2026-12-06T21:47:24+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Budget the deck's words, show moved code, merge repeated findings and cut build turns

## Summary

This PR implements plan 1b, "explore-pr Quick Wins": proposals 1, 3, 4 and
6 of the deck-effectiveness research. Each one cuts reading time, build
cost or both. The build now holds prose to a word budget by stakes, and
the diff shows moved and renamed code as moved. Repeated prior findings
merge under one triage. The reading passes get pre-extracted bundles, a
compact contract and a separate tests-and-records pass.

**The cost goals were not met.** The measured rebuild of #258 cut turns per
reading pass by 41%, but cost per 1,000 changed lines fell only 24%,
against a 50% goal. See "Measured outcome" below.

Stacked on #285 (`main` ← #287 ← #275 ← #276 ← #278 ← #281 ← #283 ← #285 ←
this).

## Changes

- **Merged duplicate prior findings** (phase 1):
  - `parse_review.py` marks a finding that says the same thing at the same
    place as another with `duplicateOf` its cluster's leader, without
    renumbering. Wording likeness lives in a new `scripts/wording.py`. A
    reading pass's finding check may add a `duplicateOf` the script
    missed.
  - The Findings view shows one card per cluster, with every member's
    lenses and locations under "Also raised as". One triage covers the
    cluster.
  - A member's verdict carries over when the leader has none. A
    disagreeing verdict stays visible: on the card ("R1-34 was triaged
    Reject before it was merged here: …") and in Your notes ("R1-34
    (merged into R1-12)").
  - On #258 this folds 58 prior-finding cards into 47. Across the 35
    reviews in `meta/reviews/prs/` it merges 134 findings, each checked by
    eye as a true repeat.
- **Moves and renames in the diff** (phase 2):
  - `extract_diff.py` detects blocks moved within and between files, as
    git's `--color-moved` does, ignoring spacing. A destination file gets
    `moves` (the hint plan 3 reads) and `runs`. A renamed file gets
    `renamedFrom`, from GitHub's `previous_filename`.
  - Every view that draws code rows shows a moved block's unchanged rows
    as moved, linked to their source, with only its edits as additions
    (`assets/moved-lines.js`). Source rows read "moved to".
  - On #258, 303 lines are moved, including `serving.rs:193-292` from
    `fetch.rs:575-674`.
- **Word budgets by stakes, and a self-check for passes** (phase 3):
  - Per passage: essential ≤ 120 words, supporting ≤ 20, routine 0, bulk
    note ≤ 20. Per deck, by `explore.json`'s new `depth`: Quick 8,000,
    Standard 20,000, Deep 30,000, with a breakdown of where the words are.
  - In decks that use passages these are warnings. In decks of stops
    alone they are notes. A sentence restating a decision its passage
    carries is a note.
  - `build.py WORKSPACE --check --about <id>…` prints only the remarks
    naming those ids, with their word counts, and writes no page.
- **Per-pass bundles** (phase 4). New `scripts/pass_bundle.py` writes
  each pass its material in Markdown parts that each fit one Read:
  - the pass's decisions, prior-finding clusters, commits and the PR
    description;
  - each file with its candidates and moves, its changes kept with their
    enclosing block or 30 lines of context, and everything else folded;
  - a manifest with the pass's changed-line count, as `build_cost.py`
    reads it.

  The reading brief tells a pass to read its bundle first and whole, to
  write each file once, and to check itself once.
- **The compact contract** (phase 5). Reading passes read
  `reference/contract/` instead of the 827-line content model: JSON
  Schemas for the chapter, files and ledger, plus one example, 27.6 KB in
  all. The writing rules a pass needs are in the schemas' descriptions.
  `tests/test_contract.py` keeps the schemas in step with what the build
  checks. The content model stays the reference for people, the
  orchestrator and the design pass.
- **The tests-and-records pass** (phase 6):
  - After each reading pass, a second pass writes its chapters' tests
    parts to `content/tests-<chapter>.json`, which the build appends as
    the chapter's tests part. It also writes the group's `files-*.json`
    and ledger. Its brief is `reference/tests-pass-brief.md`.
  - The reading pass now writes the production part only, and its bundle
    lists production files alone (`--part production`). The tests pass's
    bundle lists tests and records (`--part tests`).
  - Its model is named in its brief, and stays `opus` (see below). New
    `scripts/compare_passes.py` scores a trial against an Opus control on
    criteria fixed in advance.
- **The measured rebuild** is recorded in
  `evals/baselines/build-cost/pr-258-rebuild.json`, beside plan 1a's
  `baseline.json`.
- **Plan record**: `meta/plans/2026-12-05-explore-pr-quick-wins.md`
  records each phase, its deviations, the integration onto plans 1a, 4 and
  3, and the checks.

## Measured outcome

The rebuild of #258 was measured with plan 1a's `scripts/build_cost.py`
against #258-1's passes in `baseline.json`.

| Measure | #258-1 | Rebuild | Change | Goal | Met |
|---|---|---|---|---|---|
| Turns per reading pass | 59.3 | 35.0 | −41% | — | — |
| Reading-pass cost per 1,000 changed lines | $5.58 | $4.24 | −24% | −50% | **No** |
| Turns per pass, reading and tests together | — | 29.5 | — | ≤ 25 | **No** |

**Why the cost goal was missed.** Fewer turns did not shrink the context
each turn carries. Mean context per turn barely moved (202k to 186k
tokens): bundles replace what passes read, but passes still read code
beyond them. Output tokens did not fall either (392k to 379k), and at $28
of the reading passes' $73 they are a large share that this plan never
targeted.

**The Sonnet trial.** On the `engine` and pacing chapters, Sonnet tests
passes against Opus controls:

- pass dollars: $3.49 against $22.36, **84% cheaper** (criterion holds);
- warnings: 0 against 0 (holds);
- finding checks: 13 of 13 agree;
- **pin agreement: 81.5%, against the 85% criterion. It fails**, so the
  tests pass **stays on Opus**.

The blind sample of inaccurate notes was **not scored**, by the user's
decision, since pin agreement had already settled the model.

**The compact contract.** In the first trial, the pass read 757 lines of
`content-model.md`. Once the brief stopped sending passes there, the
second trial read the schemas, the example and its bundle, and at most one
search of the content model: a `grep` for `compare`'s shape, which is now
in the schema. Its tool calls fell from 55 to 43, and its chapter built
after one round of `--check` fixes.

**Follow-up.** The next cost work should target output tokens and bundle
size.

## Context

- Plan: `meta/plans/2026-12-05-explore-pr-quick-wins.md` (proposals 1,
  3, 4 and 6 of
  `meta/research/codebase/2026-12-04-explore-pr-review-deck-effectiveness.md`).
- It comes fourth of the six explore-pr plans in #278 (order 1a, 4, 3, 1b,
  2, 5). It reuses plan 1a's `words_in` and `build_cost.py`, and plan 3's
  passages, candidates and `moves` hint. Plan 5's streamed build calls
  `pass_bundle.bundle` and runs `--check --about`.

### Decisions the user made, recorded in the plan

- **Restatement is a note, not a warning**, since the check is a
  heuristic. The user judged at least four of the first five #258
  restatement notes to be real, and kept the overlap threshold at 0.6.
- **The brief no longer sends a pass to the content model**, chosen after
  the first contract trial. What passes needed from it moved into the
  brief and the schemas.
- **Opus stays the tests pass's model**, since pin agreement failed. The
  blind sample was left unscored.

## Testing

- [x] **The full `mise run` exits 0** end to end on top of
  `explore-pr-reading-plan`, and its formatters change nothing.
- [x] The skill's suites pass: 731 pytest tests and 439 Node tests.
  `uv run ruff check` and `uv run ruff format --check` are clean.
- [x] Smoke reports `"ok": true` on plan 3's fixture deck and on a #258
  copy, with the new `mergedFindings` probe holding.
- [x] **The hosted check passed.** A private scratch deck was built from
  the #258 copy in the hosted layout and seeded with the reviewer's real
  verdicts on R1-12 and R1-34, both `fix-now`. The user confirmed that
  R1-12's card lists R1-34 under "Also raised as", with one triage, Fix in
  PR, and no disagreement line, and that Your notes lists R1-12 once.
- [x] Re-parsing #258's review gives the same 58 ids, with `duplicateOf`
  on exactly the 11 expected findings.
- [x] Re-extracting #258 and #250 finds their known moves
  (`serving.rs` and `ports.rs` from `fetch.rs`; `template.rs:82-202`
  across crates). The user judged the moved rows legible in both themes.
- [x] The bundles for #258's three passes hold every changed production
  and test line of their files, each under 400 KB. The user judged a part
  readable without the workspace.
- [x] `tests/test_contract.py` fails when a value is removed from the
  build's vocabulary.
- [x] The trial deck builds with exit 0. The user judged its tests parts
  to read as one passage per family, ordered by what they pin.
- [ ] **The cost goals: not met.** −24% against −50% per 1,000 changed
  lines, and 29.5 turns against 25 (see "Measured outcome").
- [ ] **The blind sample: not scored**, by the user's decision.

## Notes for Reviewers

- **Existing decks keep working.** A deck of stops alone gets its budgets
  as notes. A deck without `depth` gets one note saying the cap is not
  checked. Kept heads written before this PR stay valid: the head check
  ignores the new `moves` and `renamedFrom` keys.
- Deviations from the plan, each recorded in its implementation notes:
  - **Duplicates need more than half their words in common**, not at least
    half: R1-07/R1-44 overlap at exactly 0.5 and are different findings.
  - **A bundle keeps 30 lines of context, not 40**, to keep the largest
    #258 pass under 400 KB.
  - **Any file a region confirms whole folds to its claim** in a bundle,
    not only records.
  - **The reading pass writes the production part only**, and its bundle
    lists production files alone.
- **The trial deck's smoke failed three probes**: `pace`,
  `passages.landsOnPassage` and `evidence.termsNotInStrip`. It is the
  first #258 deck written wholly as passages, and the tests files reach
  the page already merged, so these belong to plan 3's page and were left
  to it.
- **Not done.** Output tokens and bundle size, the levers the measured
  rebuild points to, are the follow-up.

https://claude.ai/code/session_01HEhrwTattup35z74DCxH8L
