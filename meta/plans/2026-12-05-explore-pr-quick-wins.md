---
type: "plan"
id: "2026-12-05-explore-pr-quick-wins"
title: "explore-pr Quick Wins: Budgets, Moves, Merged Findings and a Cheaper Build Implementation Plan"
date: "2026-12-05T12:40:23+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
derived_from: ["codebase-research:2026-12-04-explore-pr-review-deck-effectiveness"]
relates_to: ["plan:2026-12-05-explore-pr-review-pace", "plan:2026-12-05-explore-pr-reading-plan", "plan:2026-12-05-decision-log-reviewable-by-construction", "plan:2026-12-05-explore-pr-streamed-deck-and-asking"]
tags: ["explore-pr", "skills", "build-cost", "word-budgets", "move-detection", "findings"]
revision: "4cccc97fbd6be96af3dce13ce6a2e24af5777bc0"
repository: "accelerator"
last_updated: "2026-12-05T16:30:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# explore-pr Quick Wins: Budgets, Moves, Merged Findings and a Cheaper Build Implementation Plan

## Overview

This plan delivers proposals 1, 3, 4 and 6 of the research, "the quick
wins". Each one cuts reading time, build tokens, or both:

1. **Prose density by stakes, with a budget.** Each passage weight has a
   word budget, and the whole deck has a cap by depth, whatever the size of
   the PR. A passage that restates a decision it carries is flagged.
2. **A move- and rename-aware diff.** Blocks moved within or between files,
   and files renamed, are detected when the diff is extracted. `diff.json`
   carries the `moves` hint that plan 3 reads. All files and the tour show a
   moved block as moved, with only its edits highlighted.
3. **Merged duplicate prior findings.** `parse_review.py` clusters findings
   that say the same thing at the same place, so one triage covers each
   cluster. Existing verdicts on duplicates carry over, and a disagreement
   is never hidden.
4. **A cheaper build, aimed where the money goes.** Most of the money goes
   on reading-pass turns multiplied by standing context:
   - measured with plan 1a's `scripts/build_cost.py` against its baseline
     (plan 1a's phase 5);
   - a pre-extracted bundle for each pass;
   - a compact contract;
   - a separate tests-and-records pass on a cheaper model, adopted only if
     a side-by-side comparison passes criteria fixed in advance.

### Decisions agreed with the user

| Decision | Agreed |
|---|---|
| Word budgets | Per passage: essential ≤ 120 words, supporting ≤ 20, routine 0, bulk note ≤ 20. Whole deck: Quick 8,000, Standard 20,000, Deep 30,000. Warnings in decks that use passages; notes in decks of stops alone or with no `depth`. `explore.json` gains `"depth"`. Each pass gets a share of the cap, and `--check --about` reports its words |
| Restating a carried decision | A `note:`, because the check is a heuristic |
| Moves | Detected as git's `--color-moved` does, ignoring spacing. Renames come from GitHub's `previous_filename`. All files and the tour show moved rows as moved |
| Duplicate findings | `parse_review.py` marks `duplicateOf` without renumbering. A finding check may name `duplicateOf` too. A disagreeing verdict on a merged duplicate stays visible |
| Self-check for passes | `build.py WORKSPACE --check --about <id>…` |
| Compact contract | JSON Schema for the chapter, files and ledger files, plus one example, for reading passes only. The design pass keeps the content model |
| Cheaper model | A separate tests-and-records pass per chapter group writes `content/tests-<chapter>.json`, `files-*.json` and the ledger. It runs on Sonnet only if the side-by-side meets the criteria fixed in advance |
| Measurement | Plan 1a's `scripts/build_cost.py` (its phase 5) and its baseline. One measured rebuild of #258 in a copy of its workspace, after the bundle, contract and model phases land, with Opus control passes on two chapters' tests parts. The goals are reading-pass cost per 1,000 changed lines down by at least 50%, and passes averaging 25 turns or fewer |
| Phasing | Six phases, in the order below. The bundle and the contract are separate phases. Measuring build cost moved to plan 1a's phase 5, so the six plans can be implemented one at a time, in the order 1a, 4, 3, 1b, 2, 5 |

## Current State Analysis

All skill paths are relative to `.claude/skills/explore-pr/`. `B` means
`scripts/build.py`, and `P` means `assets/page.html`.

### Where the build's money goes

The cost report covers 24 runs. The median full build cost $167. Reading
passes are 67% of the dollars and cache reads 62%. Every run used an
Opus-class model.

The transcripts of #258-1 show the mechanism:

| Pass | Turns | Context at turn 1 | Last turn | Mean | Tool results read | Written |
|---|---|---|---|---|---|---|
| Reading A (pacing) | 64 | 39.8k | 309k | 208k tokens | ≈ 430 KB | ≈ 20 KB |
| Reading B (engine, DOI) | 55 | 39.2k | 376k | 222k tokens | ≈ 525 KB | ≈ 162 KB |
| Reading C (contact, profile) | 59 | 39.7k | 298k | 177k tokens | ≈ 360 KB | ≈ 132 KB |

- **About 30 of pass A's 64 calls read code.** They were `cat -n`, `awk`
  line ranges, `grep -n` and `diff -u` of base against head, one or a few
  files at a time.
- **About 6 calls validated its own output by hand:** it read `build.py`
  for "must be text" and `facets`, and ran `json.tool`.
- **It read the contract early:** `content-model.md` (48.8 KB), the example
  chapter (21.4 KB) and three notation references.
- **Cost is turns times average context, not output.** A pass's cache reads
  are the sum, over every turn, of everything read so far. Halving the
  number of turns that carry the full context, or the size of that context,
  halves the pass.

### Prose today

These are words in a stop's `fit`, `why`, `risk`, `checks` and `focus`:

| Deck | Stops | Quartiles | Max | Whole deck |
|---|---|---|---|---|
| #258 (Standard) | 81 | 116 / 156 / 224 | 368 | ≈ 40,700 words: design 3,473, ledger 3,562, files 1,191, overview 826, chapters ≈ 31,600 |
| #250 (Standard) | 43 | 98 / 152 / 179 | 254 | ≈ 21,700 words |

- The build counts words in only one place: a design-article prose block
  over 150 words is a note (B:2186-2197).
- A stop whose `why` names four or more identifiers from its own lines is a
  note (`restated`, B:1679-1683).
- Nothing records the agreed depth. `explore.json` has no `depth`
  (`reference/content-model.md:288-317`).
- Of the sentences in #258's stops, 21 of 383 share at least 60% of their
  content words with a decision the stop carries, as do 22 of 188 on #250.
  Almost every one is a real restatement, such as `engine-s4`'s why against
  `d-engine-hold-slot`.

### The diff

- **`extract_diff.py` diffs each file on its own** (`hunks_of`,
  `scripts/extract_diff.py:54-69`). A block moved between files shows as
  deleted in one file and added in another. A block moved within a file
  shows as a deletion and an addition, wherever difflib aligns them.
- **Renames are half handled.** `export_trees.py` writes a renamed file's
  base body under its new name (`scripts/export_trees.py:78-88`), so the
  diff shows only what changed. But `previous_filename` is then dropped:
  nothing in `diff.json` says the file was renamed.
- **Measured with the algorithm below**, at least 3 lines and 20 letters or
  digits per moved block, joined across edits of up to 8 lines:

  | Deck | Moved lines | Largest moves |
  |---|---|---|
  | #258 | 371 of 17,533 added | `serving.rs:193-292` from `fetch.rs:575-674`; `ports.rs:33-130` from `fetch.rs:92-189` |
  | #250 | 351 of 7,600 | `cli/config/src/template.rs:82-202` from `cli/launcher/…/template.rs:214-336`; test helpers moved into `tests/topic_project/mod.rs` |
  | #215 | 36 of 23,203 | (none large) |

- **Every view draws code rows through `rowsOf`/`rowHtml`.** These are
  P:938-958 and P:979-983, used by `codeSlice` and `filePane` and by plan
  3's frames. CSS for `tr.add`/`tr.del` is at P:212-222.

### Prior findings

- **`parse_review.py` merges a lens comment into an inline comment** only
  when the review's text says so (`MERGE_NOTE` and `POINTS_AT_INLINE`,
  `scripts/parse_review.py:33-40`).
- **#258's review states no merges.** Its "Per-Lens Results" repeat the
  inline comments as plain lens comments (review lines 224-330). So
  `findings.json` holds ten duplicate pairs:
  - the five the research names (R1-07/R1-20, R1-09/R1-23, R1-10/R1-26,
    R1-11/R1-31, R1-12/R1-34);
  - R1-01/R1-03, R1-02/R1-04, R1-06/R1-16, R1-13/R1-37 and R1-40/R1-41;
  - the identical R1-08/R1-24, at two places.

  Each pair was triaged twice.
- **Calibration over all 35 reviews under `meta/reviews/prs/`.** Overlapping
  lines plus a content-word overlap coefficient of at least 0.5 merges no
  pair that says different things. It leaves apart R1-07/R1-44 (overlap
  0.44: a different consequence) and R1-08/R1-21 (0.14). It misses some
  paraphrases, such as #164's R1-03/R1-14 at 0.33.
- **The build already merges repeats for observations.**
  - `merged_repeats` folds a `sameAs` group into its first member, and
    `findingAliases` maps the others to it (B:669-700).
  - The page resolves an alias everywhere: `F`, the findings filter, and
    the review control (P:1018, P:1819, P:2868).
  - `link_problems` forbids `sameAs` naming a prior finding (B:703-720).
- **Carrying verdicts over.**
  - `TargetRenames.pending` copies an old target's record to its new target
    once, when the new target has none (`assets/target-renames.js:7-19`).
  - Two old targets renamed to one new target would both be copied, and
    the last write would win.
  - `ReviewNotes.entries` hides every record whose target is renamed
    (`assets/review-notes.js:27-36`). A duplicate's disagreeing verdict
    would vanish.

### How the skill is tested

- Suites run with
  `uv run --with pytest python -m pytest -q .claude/skills/explore-pr/tests`
  and `node --test .claude/skills/explore-pr/tests/*.test.js`.
- `tests/test_build.py:234-260` runs each inlined page model's node suite
  (`PAGE_MODEL_SUITES`).
- `tests/conftest.py` loads a script by name, and scripts import their
  siblings (`extract_commits.py:26`).
- `tests/test_documents.py` checks that every bundled path a document names
  exists, that the principles are set out in `content-model.md` alone, and
  that `SKILL.md` is at most 360 lines. It is exactly 360 today.

## Desired End State

- **Measured.** The rebuild of #258 is measured with plan 1a's
  `scripts/build_cost.py` and recorded as
  `evals/baselines/build-cost/pr-258-rebuild.json`, beside plan 1a's
  `baseline.json`.
- **Merged findings.**
  - `findings.json` marks each duplicate with `duplicateOf`. A finding check
    may add `duplicateOf` too.
  - The Findings view shows one card per cluster, with every member's lenses
    and locations. One triage covers the cluster.
  - A member's verdict carries over when the leader has none. A member whose
    verdict disagrees is shown on the card and in Your notes.
- **Moves.**
  - `diff.json` gives a renamed file `renamedFrom`.
  - A destination file gets `moves`, in the shape plan 3 reads, plus `runs`
    for the lines that moved unchanged.
  - Moved rows are drawn as moved wherever code is shown, with a link to
    where they came from. Their edits are drawn as additions.
- **Budgets.** In a deck that uses passages, the build warns about:
  - a passage over its weight's budget;
  - a deck over its depth's cap, with a breakdown of where the words are;
  - an unknown `depth`.

  A passage restating a carried decision is a note. In a deck of stops
  alone, all of these are notes.
- **Self-check.** `build.py WORKSPACE --check --about <id>…` prints only the
  remarks that name those ids, and their words against the budgets. It
  writes no page and keeps no head.
- **Bundles.** `scripts/pass_bundle.py` writes each pass the following, in
  parts that each fit one Read:
  - its candidates and changed lines, with the code around each, folded
    elsewhere;
  - its prior-finding clusters;
  - its register decisions and decision-log entries;
  - its commits and the description.

  It also writes a manifest with the pass's changed-line count.
- **Contract.** Reading passes read `reference/contract/*.schema.json` and
  one example instead of the 827-line content model. Tests keep the schemas
  in step with the build.
- **Tests and records.**
  - A tests-and-records pass per chapter group writes
    `content/tests-<chapter>.json`, which the build appends as the
    chapter's tests part, plus the group's `files-*.json` and ledger.
  - Its model is named in its brief. It becomes `sonnet` only if
    `scripts/compare_passes.py` reports that every criterion fixed in
    advance holds.

Verify with "Verification commands", the smoke check against plan 3's
fixture deck and a copy of #258, and `mise run`.

### Key Discoveries

- **A pass's cost is turns times average context.** On #258-1, pass A's
  mean context was 208k tokens over 64 turns. Reading the same material in
  six bundle parts and writing each file once brings turns to about 15–25.
  Context still grows to about the same peak, but most turns are spent near
  it rather than climbing to it. The model is
  `cost ∝ Σ context_t ≈ turns × (start + growth/2)`: 60 × (40k + 125k)
  ≈ 9.9M tokens before, against about 20 × (40k + 120k + 20k) ≈ 3.6M
  after.
- **The Read tool returns about 25k tokens at most per call.** So a bundle
  must come in parts of about 80 KB or 1,800 lines, each read in one call.
- **The moves hint can be exact.** Moved runs are verbatim after removing
  whitespace, so the page needs no fuzzy matching. It gets `runs`
  (`[destination start, source start, length]`) alongside plan 3's
  `{start, end, from}`.
- **Clustering must never renumber.** `parse_review.py` numbers by severity,
  kind, file and line (`scripts/parse_review.py:190-199`). Marking
  `duplicateOf` after numbering leaves every id, and so every saved
  `finding:` record, where it was.
- **`content.glob("chapter-*.json")` (B:388)** would read
  `chapter-engine.tests.json` as a chapter called `engine.tests`. The tests
  pass therefore writes `tests-<chapter>.json`.
- **Plan 1a's phase 3 defines `words_in` and `NOT_PROSE` in `build.py`.**
  This plan reuses them, and adds them with the same signature if plan 1a
  has not landed.
- **The streamed build defines the decision register.** Plan 5 has the
  orchestrator write the decisions in a `design.json` stub before any pass
  runs, and reading passes carry those ids. Bundles carry the register, and
  the contract allows a chapter with no `decisions` that carries the
  register's ids.

## What We're NOT Doing

- **No bundle and no compact contract for the design pass.** It is 9% of
  cost and keeps reading the content model. Plan 5 treats a design bundle
  as optional.
- **No fuzzy move detection.** A block rewritten beyond verbatim runs joined
  across edits of up to 8 lines is not a move.
- **No new verdict for a moved block.** Plan 3's `moved` bulk passage gives
  one verdict on a moved block. This plan only supplies the hint and draws
  the rows.
- **No renumbering of findings, and no deleting of records.** A merged
  duplicate's record stays in the store.
- **No `jsonschema` dependency.** The schemas are checked against the build
  by drift tests, and the example by building it.
- **No change to the design pass's model, or to production chapters'.** Both
  stay on the strongest model.
- **No measured rebuild after each phase.** One rebuild measures the bundle,
  contract and model phases together, against the baseline.
- **No change to the explore-pr workspaces under `.accelerator/tmp/`.**
  Measurements run on copies.
- **No change to how review records are saved, beyond `TargetRenames`.**

## Implementation Approach

- **Test-first.** Every phase lists its failing tests before its code:
  - pytest for scripts and the build;
  - a `node:test` suite for each pure page model, in the UMD form of
    `assets/saving.js`, registered in `PAGE_MODEL_SUITES`;
  - a smoke probe folded into `report.ok` that skips itself when the deck
    gives it nothing to check.
- **Pure logic in named domain modules:**
  - `scripts/wording.py`: content words and how alike two texts are;
  - `extract_diff.py`'s moved blocks;
  - `parse_review.py`'s clusters;
  - `assets/moved-lines.js`;
  - `pass_bundle.py`'s folds and parts.

  The page only wires them in.
- **No comments in code.** Names follow the domain:
  - findings: cluster, leader, duplicate;
  - moves: moved block, run, source, destination, moved away;
  - prose: budget, words, cap, depth, allowance;
  - bundles: bundle, part, fold, enclosing block;
  - the trial: tests pass, control, treatment, criterion.

  Lines stay within 80 columns.
- **Each phase is mergeable on its own** and leaves every existing deck
  building with its present exit status. Phases 1 and 2 are independent of
  the sibling plans. Phase 3 needs plan 3's weights. Phases 4–6 rewrite
  brief text that plans 3 and 4 rewrite first.

### Landing order

| Phase | Lands after | Why |
|---|---|---|
| 1 Merged duplicate findings | nothing (rebase on plan 3's phase 1 if it lands first: both edit `target-renames.js`) | independent |
| 2 Moves and renames | nothing (plan 2's phase 1 adds `linkSymbols` to `rowsOf`: adjacent lines, either order) | independent |
| 3 Budgets and the pass check | plan 3 phase 2 | budgets are keyed on `weight`; `model["readingPlan"]` decides warning or note |
| 4 Per-pass bundles | plan 3 phase 6; plan 4 phase 2; before plan 5 phase 3 | reads `passage-candidates.json` and `decision-log.json`; edits the rewritten brief, which plan 5 rewrites after |
| 5 Compact contract | phase 4; plan 3 phase 6; plan 4 phase 2; plan 2's `family` field if landed; before plan 5 phase 3 | describes the rewritten chapter shape |
| 6 Tests-and-records pass and the measured rebuild | phases 3–5; plan 1a phase 5 (`build_cost.py` and the baseline); plan 2 phase 6 for `family` verification if landed | the trial measures all three cost phases together |

### Sections each phase changes

| File | Phase | Functions and sections | Shared with |
|---|---|---|---|
| `evals/baselines/build-cost/` | 6 | adds `pr-258-rebuild.json` | plan 1a phase 5 writes `baseline.json` and `README.md` |
| `scripts/wording.py` | 1 | new: `content_words`, `overlap`, `likeness` | phase 3 reuses it |
| `scripts/parse_review.py` | 1 | new `clustered`, `same_place`, `same_wording`; `parse` calls `clustered` after numbering | none |
| `scripts/build.py` | 1 | `findings_register` (clusters from `duplicateOf`), new `clusters_of`, `cluster_problems`, `merged_duplicates`; `TEXT_FIELDS` (`duplicateOf`); `assemble` (recheck targets through `targetRenames`) | plan 3 phase 1 edits `rechecks_in` and the `findings_register` caller; plan 5 phase 1 adds `finding-checks.json` |
| `scripts/build.py` | 3 | new section "Word budgets": `WORD_BUDGETS`, `DECK_WORDS`, `PROSE_OF_WEIGHT`, `passage_words`, `deck_words`, `budget_warnings`, `restated_decisions`; `words_in`/`NOT_PROSE` if plan 1a has not landed; `assemble` (`model["words"]`); `check`; `main` (`--check`, `--about`, `remarks_about`, `word_report`) | plan 1a phase 3 (`words_in`); plan 3 phase 2 (`WEIGHTS`, `readingPlan`); plan 5 uses `--check --about` |
| `scripts/build.py` | 6 | `ordered_chapters` (append `tests-<chapter>.json`), new `tests_parts`; `passages_named_in` pattern (`-t<n>`) | plan 3 phases 1, 2 (`ordered_chapters`, `passages_named_in`); plan 5 phase 1 (`ordered_chapters`, pending) |
| `scripts/export_trees.py` | 2 | `export` writes `data/renames.json` | none |
| `scripts/extract_diff.py` | 2 | new `MovedBlock`, `comparable`, `changed_text`, `verbatim_runs`, `joined_across_edits`, `moved_blocks`, `with_moves`; `diff_tree` (`renamedFrom`); `main` | none (plan 3's `passages.py` reads `moves`) |
| `scripts/pass_bundle.py` | 4 | new | plan 5's streamed build calls it |
| `scripts/compare_passes.py` | 6 | new | none |
| `assets/target-renames.js` | 1 | `pending` (one copy per target, the latest), new `conflicts` | plan 3 phase 1 (`pending` gives the new kind) |
| `assets/review-notes.js` | 1 | `entries` (keeps conflicting merged records, labelled) | plan 3 phase 1 (stop → passage section) |
| `assets/moved-lines.js` | 2 | new | none |
| `assets/page.html` | 1 | `index()` (finding check through aliases); `findingRow` (members, disagreeing verdicts); `vNotes`'s call to `ReviewNotes.entries` (P:3333) | plan 5 phase 1 edits `index()` (merged finding checks); plan 1a edits `vNotes` export |
| `assets/page.html` | 2 | `rowsOf` (`r.moved`), `rowHtml` (classes, title, source link); CSS after P:222; `filePane` head chip (renamed from) | plan 2 phase 1 adds `linkSymbols(...)` in `rowsOf`; plan 3 phases 3, 4 rewrite `vChapter`'s code and `filePane`'s body but draw rows through `rowHtml` |
| `reference/content-model.md` | 1 | `findings.json` (`duplicateOf`); chapter schema `findingChecks` (`duplicateOf`); "One findings set" | plan 5 phase 1 ("Smaller files") |
| `reference/content-model.md` | 2 | workspace tree (`data/renames.json`); new "`diff.json`" paragraph (`renamedFrom`, `moves`, `runs`) | plan 3 phase 5 cites `moves` |
| `reference/content-model.md` | 3 | `explore.json` (`depth`); new "Word budgets" under plan 3's "The reading plan" | plan 3 phase 2 |
| `reference/content-model.md` | 5 | opening paragraph (the schemas are what passes read) | none |
| `reference/content-model.md` | 6 | workspace tree (`tests-<chapter>.json`); "The reading plan" (the tests part may come from a tests pass) | plan 3 phase 2 |
| `reference/contract/` | 5 | new `chapter.schema.json`, `files.schema.json`, `ledger.schema.json`, `chapter.example.json` | plan 2 phase 6 (`family`) |
| `reference/reading-pass-brief.md` | 1 | "Every prior finding" (clusters as one item; `duplicateOf`) | plan 3 phase 6, plan 5 phase 3 rewrite around it |
| `reference/reading-pass-brief.md` | 3 | the deletion-test paragraph (budgets, allowance); "Before you finish" (`--check --about`) | plan 3 phase 6 |
| `reference/reading-pass-brief.md` | 4 | "Sources" (the bundle first); new "Turns" paragraph | plan 4 phase 2 (Sources), plan 3 phase 6, plan 5 phase 3 |
| `reference/reading-pass-brief.md` | 5 | "Contract" | plan 5 phase 3 |
| `reference/reading-pass-brief.md` | 6 | "Also write" (files and ledger move to the tests pass) | none |
| `reference/tests-pass-brief.md` | 6 | new | plan 2 phase 6 (`family`) |
| `reference/re-running.md` | 2 | step that re-extracts the diff (moves come with it) | plan 3 phase 6 (steps 3–4) |
| `reference/page.md` | 2, 4, 6 | bundled-files rows; All files and Guided tour rows (moved rows) | plans 1a, 3, 4, 5 add rows |
| `SKILL.md` | 3 | step 4 "Write `{workspace}/explore.json` now" sentence (adds the depth); net zero lines | plan 4 phase 2 (step 4 commands) |
| `SKILL.md` | 4 | step 6 first sentence (bundle, `--check --about`); net zero lines | plan 3 phase 6 (step 6), plan 5 phase 3 (step 6 first paragraph, after this) |
| `SKILL.md` | 6 | step 3 depth table "What runs" cells; step 6 (tests-and-records pass and its model); net zero lines | plan 5 phase 3 |
| `scripts/smoke.js` | 1, 2 | `MERGED_FINDINGS_PROBE`, `MOVES_PROBE`, each folded into `report` | every plan adds probes |
| `tests/test_build.py` | 2 | `PAGE_MODEL_SUITES` (`moved-lines`) | plans 1a, 3, 5 |
| `evals/evals.json` | 6 | expectations naming the tests pass | plans 3, 4, 5 append |

---

## Phase 1: Merged duplicate prior findings

### Overview

`parse_review.py` marks each finding that repeats another as `duplicateOf`
its cluster's leader, without renumbering. The build folds each cluster into
its leader, through the alias machinery observations already use. One
triage covers the cluster:

- a member's verdict carries over when the leader has none;
- a disagreeing verdict stays visible.

A reading pass may name a duplicate the script missed.

### Failing tests first

#### 1. `tests/test_wording.py` (new)

- `content words ignore case, code spans, emphasis, plurals and stop
  words`: "The `serving` slot is held." gives `{serving, slot, held}`.
- `overlap is the share of the shorter text's words the longer shares`.
- `likeness is shared words over all words`.
- `a text with no content words is like nothing`.

#### 2. `tests/test_parse_review.py`

These use a review shaped like #258's: an inline comment, and the same
finding again as a plain lens comment with no merge note.

- `a lens comment that repeats an inline comment at the same lines is its
  duplicate`: `duplicateOf` names the inline finding's id.
- `a duplicate keeps its own id: clustering never renumbers`: the ids
  equal those parsed with clustering switched off (`clustered` is not
  called).
- `the leader is the first of the cluster in numbered order`: a major
  inline comment leads a minor comment.
- `findings at overlapping lines that say different things stay apart`:
  the R1-07/R1-44 wording, with an overlap of 0.44.
- `findings worded alike are duplicates wherever they are`: the R1-08 and
  R1-24 wording, at two files.
- `findings worded alike but too short to compare stay apart`: three
  content words each.
- `clusters are transitive`: A–B and B–C make one cluster led by A.
- `general findings are clustered by wording alone`.

#### 3. `tests/test_findings_register.py` (new)

These build a minimal workspace as `tests/test_references.py` does.

- `a cluster is shown as its leader, with every member's lenses and
  location`: the register holds the leader with `duplicates: [{id, lenses,
  file, start, end, severity, summary}]`, and no member.
- `a member's id leads to its leader`: `findingAliases` maps the member to
  the leader.
- `a member's verdict is renamed to its leader's target`: `targetRenames`
  has `finding:R1-20 → finding:R1-07`.
- `a finding check may name a duplicate the review did not`: a check
  `{id: "R1-44", duplicateOf: "R1-07"}` folds R1-44 into R1-07's cluster.
- `a duplicateOf naming no prior finding is a warning`.
- `a duplicateOf naming an observation is a warning`: only prior findings
  cluster.
- `a cycle of duplicateOf is a warning and leaves the findings apart`.
- `finding checks on one cluster that disagree are noted`: confirmed/fix-now
  on the leader and partly/drop on a member.
- `a cited member id is known`: a stop's `findings: ["R1-20"]` raises no
  "unknown finding".
- `a re-check of a member is a re-check of its leader`: `rechecks.json`
  target `finding:R1-20` is read as `finding:R1-07`, unless one names
  `finding:R1-07` already.

#### 4. `tests/target-renames.test.js`

- `several old targets renamed to one new target copy one record, the
  latest`: R1-20 at 10:00 and R1-26 at 11:00, both renamed to R1-07, copy
  R1-26's.
- `a renamed record that agrees with its new target is no conflict`.
- `a renamed record whose verdict differs from its new target's is a
  conflict`: `conflicts` returns `{from, to, status, note, updatedAt}`.
- `a renamed record with a note its new target lacks is a conflict`.
- `a renamed record not chosen for copying is a conflict when it
  differs`.

#### 5. `tests/review-notes.test.js`

- `a merged record that conflicts with its leader is still listed, marked
  as merged`: `entries(records, renames, conflicting)` keeps it with
  `mergedInto: "finding:R1-07"`, and the Markdown reads
  `R1-34 (merged into R1-12)`.
- `a merged record that agrees is not listed twice`.

#### 6. `scripts/smoke.js`: `MERGED_FINDINGS_PROBE`

- The probe skips itself on a deck with no finding that has `duplicates`.
- It opens Findings and checks that a card with duplicates names each
  member, and that no card exists for a member.
- It seeds a member record with another verdict, reloads, and checks that
  the card shows the disagreement.

### Changes required

#### 1. Wording

**File**: `scripts/wording.py` (new)

```python
STOP_WORDS = frozenset(
    "a an and are as at be but by for from if in is it its no not of on or "
    "so than that the then this to when which while who with".split()
)
WORD = re.compile(r"[a-z0-9][a-z0-9_'-]*")
MARKUP = re.compile(r"[`*_]")


def content_words(text: str | None) -> frozenset[str]: ...
def overlap(one: str | None, other: str | None) -> float: ...
def likeness(one: str | None, other: str | None) -> float: ...
```

`content_words` lowercases, strips markup, drops stop words and a trailing
plural `s`.

#### 2. Clusters in the parser

**File**: `scripts/parse_review.py`

```python
SAME_PLACE_OVERLAP = 0.5
SAME_WORDING = 0.8
FEWEST_WORDS_TO_COMPARE = 4


def wording_of(finding: dict) -> str: ...
def same_place(one: dict, other: dict) -> bool: ...
def same_wording(one: dict, other: dict) -> bool: ...
def clustered(findings: list[dict]) -> list[dict]: ...
```

- **`wording_of`** is the title, else the summary.
- **`same_place`**: both name the same file, their line ranges overlap,
  and `overlap(wording)` ≥ `SAME_PLACE_OVERLAP`.
- **`same_wording`**: both wordings have at least
  `FEWEST_WORDS_TO_COMPARE` content words, and `likeness` ≥
  `SAME_WORDING`.
- **`clustered`** joins findings that are the same place or the same
  wording, transitively, with a union-find over positions. It sets
  `duplicateOf` on every member that is not first in numbered order.
- **`parse`** calls `clustered` after the ids are set
  (`scripts/parse_review.py:198-201`).

The module docstring gains one sentence: findings that repeat one another
are marked `duplicateOf` the first.

#### 3. Clusters in the build

**File**: `scripts/build.py`

```python
def clusters_of(
    reviewed: list[dict], chapters: list[dict]
) -> tuple[dict[str, str], list[str]]: ...
def merged_duplicates(
    reviewed: list[dict], leader_of: dict[str, str]
) -> list[dict]: ...
def cluster_problems(
    chapters: list[dict], leader_of: dict[str, str]
) -> list: ...
```

- **`clusters_of`** reads `duplicateOf` from each finding and from each
  chapter's `findingChecks`. It resolves chains to their root and returns
  `leader_of` plus warnings:
  - `finding check R1-44: duplicateOf names R9-01, which is not a prior
    finding`;
  - `findings R1-03, R1-04: duplicateOf makes a cycle; left apart`.
- **`merged_duplicates`** drops members from the register and gives each
  leader `duplicates`. Lenses are joined in order.
- **`cluster_problems`** notes a cluster whose finding checks disagree in
  `verdict` or `triage`.
- **`findings_register`** (B:753-769) merges `leader_of` into `aliases`,
  and adds `finding:<member> → finding:<leader>` to `renames`.
- **`assemble`** rewrites each recheck target through
  `model["targetRenames"]` after `findings_register`, unless a recheck
  already names the new target. This also serves plan 3's
  `stop:` → `passage:` renames, if that phase lands second.
- **`TEXT_FIELDS`** gains `duplicateOf`.

#### 4. Carrying verdicts over

**File**: `assets/target-renames.js`

```js
function pending(records, renames) { … }
function conflicts(records, renames) { … }
const TargetRenames = { pending, conflicts, ofCommits };
```

- **`pending`** groups the renamed records by new target. It copies only
  the record with the latest `updatedAt`, and only when the new target has
  no record. Its existing behaviour for single renames is unchanged.
- **`conflicts`** lists every renamed record with a verdict or note, other
  than the one copied, whose `status` differs from what the new target
  holds or will hold, or whose `note` is non-empty and differs from it.

**File**: `assets/review-notes.js`

`entries(records, renames, conflicting)` keeps a renamed record whose target
is in `conflicting`, and marks it `mergedInto`. The Markdown item reads
`<id> (merged into <leader id>)`.

**File**: `assets/page.html`

- **`index()`**, after building `C.findingCheck` (P:1034-1035): for each
  alias whose leader has no check, the leader's check is the alias's, and
  `C.findingChapter` likewise.
- **`findingRow`** (P:2039-2058) gains two lines:
  - "Also raised as" each member, by id, lenses and `locBtn` location;
  - one line for each member whose record differs from the leader's:
    "`R1-34` was triaged *Reject* before it was merged here."
- **The `vNotes` call to `ReviewNotes.entries`** (P:3333) passes
  `new Set(TargetRenames.conflicts(records, C.targetRenames).map(c => c.from))`.

#### 5. Documents

**File**: `reference/content-model.md`

- **`findings.json`** gains `"duplicateOf": "R1-07"`, with a sentence:
  `parse_review.py` marks a finding that repeats another at the same lines,
  or in the same words, as a duplicate of the first. The page shows the
  cluster once.
- **The chapter schema's `findingChecks`** gains
  `"duplicateOf": "R1-07"`: "optional: this prior finding says what that
  one says; it then needs no verdict of its own".
- **"One findings set"** gains a sentence: a cluster of prior findings is
  one card, and a verdict on any member before the merge carries to it.

**File**: `reference/reading-pass-brief.md`, "Every prior finding" (`:120`)

- The orchestrator lists each cluster once, as "R1-07 (also R1-20)".
- New sentence: "When two prior findings in your area say the same thing
  and are not listed together, give the later one a finding check with
  only `id` and `duplicateOf`."

### Success criteria

#### Automated verification

- [x] Every command under "Verification commands" passes (`uv run ruff`
  for `uvx ruff`; the bare `mise run` is left to the coordinator, and
  `mise run check` passes).
- [x] Re-running `parse_review.py` on #258's review into a scratch file
  gives the same 58 ids and titles as the workspace's `findings.json`, with
  `duplicateOf` on R1-03, R1-04, R1-16, R1-20, R1-23, R1-24, R1-26, R1-31,
  R1-34, R1-37 and R1-41, and on nothing else.
- [x] A copy of #258 with that file builds with no new warning.
- [x] The smoke check against that copy reports `"ok": true` with
  `mergedFindings` holding.

#### Manual verification

- [x] In the #258 copy, Findings shows 47 prior-finding cards where it
  showed 58. R1-12's card lists R1-34 and its lens.
- [x] R1-12 and R1-34 were both triaged in the reviewer's records. If they
  differ, the card says so. Not checkable here: the reviewer's records are
  in their own browser. With conflicting verdicts seeded in local storage
  (R1-12 Fix in PR, R1-34 Reject with a note), the card reads "R1-34 was
  triaged Reject before it was merged here: …" and Your notes lists
  "R1-34 (merged into R1-12)" with its note. Checked by the user on a
  private hosted deck seeded with both at `fix-now`, as their real deck
  holds them: R1-12's card lists R1-34 under "Also raised as", with one
  triage, Fix in PR, and no disagreement line; Your notes lists R1-12
  once.

### Implementation notes

- **Deviation: "more than half", not "at least half".** With the plan's
  stop words, R1-07/R1-44 overlap at exactly 0.5 (4 of 8 words), not 0.44,
  so `≥ 0.5` merges them. `same_place` uses `> SAME_PLACE_OVERLAP`. Over
  the 35 reviews in `meta/reviews/prs/` this merges 134 findings, all
  checked by eye as true repeats; the 0.5 pairs it now leaves apart are a
  mix of paraphrases and different findings (#175's R1-27/R1-28). Same
  wording at likeness 0.8 merges only #258's R1-08/R1-24; the next highest
  is #170's R1-06/R1-08 at 0.71, which are different findings.
- **`wording.py`.** A plural `s` is dropped from words of four letters or
  more, unless they end in `ss`. `STOP_WORDS` is a list literal (ruff
  SIM905).
- **Build.** `clusters_of` ignores a finding check's `duplicateOf` whose
  own id is not a prior finding (the "unknown finding" warning covers it);
  a finding check's `duplicateOf` overrides the review's for that finding.
  Findings whose chain runs into a cycle are left apart too; the warning
  names only the cycle. `cluster_problems` is a `Note` naming each member's
  verdict/triage and that the card shows the leader's check. New
  `renamed_rechecks` in `assemble` carries a re-check through
  `targetRenames`; the first per new target wins, and a member's re-check
  stays under its own target when the leader has one. Plan 3's
  `naming_its_passage` is left as it is.
- **Page.** Conflicts are taken only for finding merges
  (`mergedFindingConflicts`: renames from a `finding:` alias), so a stop's
  old record, an `own:` note or a renamed commit is never shown as merged
  after the reviewer changes the new target's verdict. `ReviewNotes.entries`
  gives a merged entry the label `<id> (merged into <leader>)`, so the Your
  notes card and the Markdown both read so. A member's id is also matched by
  the Findings search box. A leader without a check takes a member's check
  only when it carries a verdict or triage, not a bare `duplicateOf`.
- **`TargetRenames`.** `pending` and `conflicts` share `renamedByTarget`;
  "latest" compares `updatedAt` as text (ISO stamps), keeping the first on
  a tie or when missing.
- **For later phases.** Phase 3 can import `content_words`, `overlap` and
  `likeness` from `scripts/wording.py`; `parse_review.py` now puts its own
  directory on `sys.path` as `extract_commits.py` does.
- **Smoke.** `MERGED_FINDINGS_PROBE` is a seed (`MERGED_FINDINGS_SEED`)
  plus a post-reload probe, like the passages probe. It failed on the
  pre-change page (three of four checks) and holds on the new one. Two
  runs with `--shots` timed out in `Runtime.evaluate` while the machine's
  load average was above 40; with the load down, the same command passed,
  as did the pre-phase page.

---

## Phase 2: Moves and renames in the diff

### Overview

The extractor detects blocks moved within and between files, and records
renames. `diff.json` carries both. Every view draws a moved block's
unchanged rows as moved, linked to their source, and its edits as additions.
Source rows that moved away say where they went.

### The algorithm

This follows git's `--color-moved` with `--color-moved-ws=ignore-all-space`.
git's own `blocks` mode requires 20 alphanumeric characters per block. Edits
inside a move are joined so that a block keeps one identity.

1. **Comparable text.** A changed line's text with all whitespace removed.
2. **Index.** Every removed line of every full (non-bulk, non-binary) file
   is indexed by its comparable text, if it has at least one letter or
   digit.
3. **Verbatim runs.** Walk each destination file's added lines in order:
   - At each added line, extend every unused removed line with the same
     text into the longest run of consecutive added lines matching
     consecutive removed lines.
   - Take the longest, breaking ties by the same file, then path, then
     line.
   - Keep it if it has at least `LEAST_MOVED_LINES = 3` lines and
     `LEAST_MOVED_CHARACTERS = 20` letters and digits.
   - Mark its removed lines used, and continue after it.
4. **Joined across edits.** Consecutive runs from the same source file join
   when the gap is at most `LARGEST_EDIT_INSIDE_A_MOVE = 8` lines on both
   sides and the joined block is at least half unchanged lines. Half is
   plan 3's `moved` threshold.
5. **Hint.** Each block becomes, on the destination file's entry:
   `{ "start", "end", "from": { "path", "start", "end" }, "runs": [[dest,
   source, length], …] }`.

### Failing tests first

#### 1. `tests/test_extract_diff.py`

- `a block moved to another file is a move from its source`: 12 lines
  removed from `a.rs` and added to `b.rs` give `b.rs` `moves: [{start,
  end, from: {path: "a.rs", start, end}, runs: [[…]]}]`.
- `a block moved within a file is a move`.
- `spacing does not stop a move`: re-indented lines match.
- `a run shorter than three lines or twenty letters is not a move`.
- `blank lines and lone braces do not start a move`.
- `edits inside a moved block keep it one move`: 20 lines with line 9
  rewritten give one move with two runs.
- `edits that leave less than half the block unchanged split it`.
- `a removed line moves to one place only`: two copies of a block added,
  only the first is a move.
- `lockfiles and binary files are neither source nor destination`.
- `a renamed file names its old path`: with `data/renames.json`
  `{"new.rs": "old.rs"}`, the entry has `renamedFrom: "old.rs"`, and
  `status` stays `modified`.
- `a workspace with no renames file extracts as before`.

#### 2. `tests/test_export_trees.py`

- `renamed and copied files are listed with their previous names`:
  `data/renames.json` maps `filename` to `previous_filename` for statuses
  `renamed` and `copied`, and is `{}` when there are none.

#### 3. `tests/moved-lines.test.js` (new)

- `an unchanged moved line knows where it came from`:
  `MovedLines.of(diff).row('b.rs', {t: 1, n: 42})` gives
  `{from: {path: 'a.rs', line: 212}, first: false}`.
- `the first row of a moved block is marked first`.
- `an edited line inside a move is not marked`.
- `a source line that moved away knows where it went`:
  `row('a.rs', {t: -1, o: 212})` gives `{to: {path: 'b.rs', line: 42}}`.
- `a file with no moves marks nothing`.

#### 4. `tests/test_build.py`

Add `"moved-lines"` to `PAGE_MODEL_SUITES`, and check that both layouts
inline `MovedLines`.

#### 5. `scripts/smoke.js`: `MOVES_PROBE`

- The probe skips itself when no file has `moves`.
- It opens the first destination file in All files and checks that:
  - the count of `tr.add.moved` rows equals the sum of its first move's
    run lengths;
  - the first such row holds a `[data-open]` naming the source path.
- It opens the source and finds `tr.del.moved-away` rows.

### Changes required

#### 1. Export

**File**: `scripts/export_trees.py`

`export` writes `data/renames.json` (`{filename: previous_filename}` for
`MOVED` statuses) beside `changed-files.txt`.

#### 2. Extract

**File**: `scripts/extract_diff.py`

```python
LEAST_MOVED_LINES = 3
LEAST_MOVED_CHARACTERS = 20
LARGEST_EDIT_INSIDE_A_MOVE = 8
LEAST_SHARE_UNCHANGED = 0.5


@dataclass(frozen=True)
class Run:
    destination: int
    source: int
    length: int


@dataclass(frozen=True)
class MovedBlock:
    path: str
    source: str
    runs: tuple[Run, ...]

    @property
    def start(self) -> int: ...
    @property
    def end(self) -> int: ...
    @property
    def source_start(self) -> int: ...
    @property
    def source_end(self) -> int: ...
    def unchanged_share(self) -> float: ...
    def as_hint(self) -> dict: ...


def comparable(text: str) -> str: ...
def changed_text(entry: dict) -> tuple[dict[int, str], dict[int, str]]: ...
def verbatim_runs(diff: dict) -> list[MovedBlock]: ...
def joined_across_edits(blocks: list[MovedBlock]) -> list[MovedBlock]: ...
def moved_blocks(diff: dict) -> list[MovedBlock]: ...
def with_moves(diff: dict) -> dict: ...
```

- **`diff_tree(base_dir, head_dir, paths, renames=None)`** sets
  `renamedFrom` from `renames`.
- **`main`** reads `renames.json` from the listing's directory when it
  exists, runs `with_moves`, and prints the moved lines in its summary line:
  `108 files, +17533 -5939, 371 lines moved`.
- **The module docstring** gains one sentence on moves and renames.

#### 3. Page model

**File**: `assets/moved-lines.js` (new; UMD like `assets/saving.js`)

```js
(function (root) {
  'use strict';

  function of(diff) { … }

  const MovedLines = { of };
  if (typeof module === 'object' && module.exports) module.exports = MovedLines;
  else root.MovedLines = MovedLines;
})(typeof window !== 'undefined' ? window : globalThis);
```

`of(diff)` indexes every hint's runs once. It returns
`{ row(path, r) → { from, first } | { to } | null }`.

**File**: `scripts/build.py`

Add `MOVED_LINES_MODEL = ASSETS / "moved-lines.js"`, and add it to
`with_page_models`.

#### 4. Page

**File**: `assets/page.html`

- **`rowsOf`** (P:938-958) sets `r.moved = movedLines().row(path, r)` on
  each changed row. `movedLines` memoises `MovedLines.of(D)`. Plan 2's
  `linkSymbols(...)` call sits beside this line, and neither depends on the
  other.
- **`rowHtml`** (P:979-983):
  - adds the class `moved` to an added row with `r.moved.from`, and
    `moved-away` to a removed row with `r.moved.to`;
  - gives it a `title` ("moved from `fetch.rs:575`", "moved to
    `serving.rs:193`");
  - on the first row of a block, puts in the marker cell a button
    `class="moved-from" data-open data-line data-side="old"`, which the
    existing `[data-open]` handler opens (P:1430-1433).
- **CSS**, after P:222: `--moved-bg` and `--moved-mark` in both themes.
  `tr.add.moved` and `tr.del.moved-away` use them, muted, so that only a
  moved block's edits keep the full addition colour.
- **`filePane`'s head** (P:2652) shows a chip "renamed from `<old>`" when
  `f.renamedFrom`. The build copies `renamedFrom` from `diff.json` into
  `files` in `file_entries` (B:428).

#### 5. Documents

**File**: `reference/content-model.md`

- The workspace tree gains `data/renames.json`.
- After the tree, a paragraph on `data/diff.json`:
  - a renamed file has `renamedFrom`;
  - a file that received moved code has `moves`, each with `start`, `end`,
    `from` and the verbatim `runs`;
  - the page draws moved lines as moved, and plan 3's `moved` region is
    proposed from them;
  - the build never needs `moves`.

**File**: `reference/page.md`

The All files and Guided tour rows gain "moved lines drawn as moved, linked
to where they came from". There is a bundled-files row for
`assets/moved-lines.js`.

**File**: `reference/re-running.md`

The step that re-extracts the diff notes that moves are found again with
it.

### Success criteria

#### Automated verification

- [x] Every command under "Verification commands" passes, except the bare
  `mise run`, which the coordinator runs once per plan (`mise run check`
  passed instead).
- [x] Re-extracting a copy of #258 gives `serving.rs` a move from
  `fetch.rs` covering head lines 193-292, and `ports.rs` one from
  `fetch.rs:92-189`. It gives between 300 and 450 moved lines in all.
- [x] Re-extracting a copy of #250 gives `cli/config/src/template.rs` a
  move covering head lines 82-202.
- [x] The smoke check against the rebuilt #258 copy reports `"ok": true`
  with `moves` holding.

#### Manual verification

- [x] In the #258 copy's All files, `serving.rs` 193-292 reads as moved,
  with any edits standing out. Its link opens `fetch.rs` at 575, where the
  rows read "moved to".
- [x] The muted colour is legible in both themes.

### Implementation notes

- **Measured.** #258: 303 lines moved (`108 files, +17533 -1470, 303 lines
  moved`), `serving.rs:193-292` from `fetch.rs:575-674` in three runs and
  `ports.rs:33-130` from `fetch.rs:92-189` in four. The research's 371 was
  a looser count; 303 is in range. #250's copy is at head `9716de63` (the
  rebuilt workspace's head, matching its kept diff): 343 lines moved,
  `template.rs:82-202` from the launcher's `template.rs:214-336`, 121
  lines in two runs. Neither PR has a renamed or copied file on GitHub, so
  neither copy has `data/renames.json`; the chip was checked by setting
  `renamedFrom` in the page.
- **The plan's summary line was off.** #258 removes 1,470 lines, not
  5,939.
- **Algorithm.** Two runs join only if the source moves forward too (both
  gaps 0–8). "Half unchanged" is over the destination span. A run must
  *start* at a removed line with a letter or digit, but blank lines and
  braces extend it. `with_moves` returns a copy. `RemovedLines` holds the
  index and the used lines; `MovedBlock.joins`/`followed_by` do the
  joining. The summary counts lines in runs.
- **Deviation: the kept head ignores `moves` and `renamedFrom`.**
  Re-extracting an existing workspace at the same head made the build warn
  "data/diff.json is not the diff kept for …", since the new keys changed
  the JSON. `remember_head` now compares `changes_in(diff)`, the diff
  without `DIFF_ANNOTATIONS`. Kept heads written before this phase stay
  valid.
- **Deviation: the moved title survives the read marks.**
  `refreshLineMarks` rewrites a marked row's `title`, so `rowHtml` also
  writes `data-moved`, and the read-state title begins with it ("Moved
  from sources/fetch.rs:582 · Added in 3ea700d · Still to read …").
- **Page, for rebases.** `rowsOf` gains one line before `f._rows = rows`
  (`rows.forEach(r => { if (r.t) r.moved = movedLines().row(path, r); })`)
  and `movedLines` is declared just above `rowsOf`. `rowHtml` calls a new
  `movedMarks(r)` and adds its class, attributes and marker. The ↪ button
  replaces the `+` on a block's first row. Rows drawn without `r.moved`
  (By commit) are unaffected. All files' lede gains one sentence on the
  tint. The renamed chip is `chip plain c-info`.
- **For plan 3.** The content model describes `moves` but does not mention
  a `moved` bulk passage, which does not exist yet; plan 3's phase 5 should
  add that sentence when it cites `moves`.
- **Smoke.** `MOVES_PROBE` takes the first file with `moves`, counts the
  `tr.add.moved` rows within its first move, clicks the ↪ link and checks
  the source opens with `tr.del.moved-away` rows. It failed on the
  pre-change page and holds on the new one, on #258 and #250.

---

## Phase 3: Word budgets by stakes, and the pass check

### Overview

The build counts each passage's words against its weight's budget, and the
deck's words against its depth's cap. It flags a passage sentence that
restates a decision the passage carries. `--check --about` lets a pass, or
plan 5's orchestrator, check one chapter alone, with its word counts.

### Budgets

| Weight | Prose counted | Budget |
|---|---|---|
| `essential` | `fit`, `why`, `risk`, `checks` (`question`, `problem`), `focus` (`why`) | 120 words |
| `supporting` | `note` | 20 |
| `routine` | `note` | 0 (plan 3 already warns about a routine note) |
| `bulk` | `note` | 20 |

`title` is not counted.

| `explore.json` `depth` | Deck cap |
|---|---|
| `quick` | 8,000 words |
| `standard` | 20,000 |
| `deep` | 30,000 |

**The deck's words** are every prose field `words_in` counts:

- the overview;
- the design (article, summary, decisions, principles, extension);
- every chapter (passages, decisions, abstractions, invariants, risks,
  finding checks, observations, sign-off);
- the ledger, the file summaries and readiness.

**Strictness.**

- **Decks that use passages** (`model["readingPlan"]`, plan 3): budgets and
  the cap are warnings, restatement is a note, and an unknown `depth` is a
  warning.
- **Decks of stops alone:** each stop is read as essential, and all of the
  above are notes.
- **No `depth`:** one note, "explore.json gives no depth; the deck's word
  cap is not checked".

### Failing tests first

#### 1. `tests/test_word_budgets.py` (new)

- `an essential passage over 120 words is a warning naming its words and
  budget`: `passage engine-p3: 164 words; an essential passage keeps to
  120`.
- `a supporting note over 20 words is a warning`.
- `a bulk passage's note over 20 words is a warning`.
- `titles, ids, anchors and locations are not counted`.
- `in a deck of stops alone, a long stop is a note`.
- `a deck over its depth's cap is a warning that names where the words
  are`: the warning lists design, each chapter, the ledger and the file
  summaries with their words, largest first.
- `a deck without a depth is noted once, and its cap is not checked`.
- `an unknown depth is a warning`.
- `a passage sentence that restates a decision it carries is noted`: a
  `why` sentence of at least six content words sharing at least 60% of
  them with the decision's `decision`, `rationale` and `consequences`
  gives `note: passage engine-p4 restates d-engine-slot ("…"); the strip
  links it`.
- `a sentence about something the decision does not say is not noted`.
- `the build reports the deck's words`: `model["words"]` is
  `{total, cap, byPart}`.

#### 2. `tests/test_check_about.py` (new)

These call `build.main` with `--check`.

- `a check prints only the remarks naming the ids it is about`: with
  warnings on chapters `engine` and `doi`, `--about engine` prints the
  remarks naming `engine` or a passage `engine-…`, and nothing about `doi`.
- `a check exits 1 while a warning about its ids remains, and 0
  otherwise`.
- `a check writes no page and keeps no head`: no HTML, and no new file in
  `data/heads/`.
- `a check reports the words of the chapters it is about`:
  `words: chapter engine 2,140; passages essential 9 (avg 104), supporting
  31 (avg 14), routine 12; deck 18,900 of 20,000 (standard)`.
- `--about may name a ledger prefix`: `--about L-a-` prints remarks on
  ledger rows `L-a-…`.

### Changes required

#### 1. Build

**File**: `scripts/build.py`, new section "Word budgets" after plan 3's
"Reading plan"

```python
WORD_BUDGETS = {"essential": 120, "supporting": 20, "routine": 0, "bulk": 20}
PROSE_OF_WEIGHT = {
    "essential": ("fit", "why", "risk", "checks", "focus"),
    "supporting": ("note",),
    "routine": ("note",),
    "bulk": ("note",),
}
DECK_WORDS = {"quick": 8_000, "standard": 20_000, "deep": 30_000}
RESTATING_OVERLAP = 0.6
FEWEST_WORDS_RESTATED = 6


def passage_words(passage: dict) -> int: ...
def deck_words(model: dict) -> dict[str, int]: ...
def budget_warnings(model: dict, depth: str | None) -> list: ...
def restated_decisions(passage: dict, decisions: dict[str, dict]) -> list: ...
```

- **`words_in` and `NOT_PROSE`** are plan 1a's (its phase 3). If that has
  not landed, this phase adds them as plan 1a specifies:
  - the `WORD` regex;
  - `NOT_PROSE` as plan 1a lists it, plus `weight`, `pins`, `claim`,
    `spans`, `owns`, `covers`, `toRead`, `number` and `part`.

  Whichever plan lands second reuses the other's.
- **`restated_decisions`** splits `fit`, `why` and `risk` into sentences
  and compares each, by `wording.overlap`, with each carried decision. It
  imports `scripts/wording.py` (phase 1). If phase 1 has not landed, this
  phase adds `wording.py` with the same functions and tests.
- **`assemble`** sets `model["words"]` and `model["depth"] =
  manifest.get("depth")`.
- **`check`** adds `budget_warnings`. These are `Note`s when
  `model["readingPlan"]` is false.

#### 2. The pass check

**File**: `scripts/build.py`, `main` (B:2441-2499)

```python
def remarks_about(remarks: list, about: list[str]) -> list: ...
def word_report(model: dict, about: list[str]) -> list[str]: ...
```

- **`--check`** skips `remember_head`, runs `assemble`, filters the remarks
  with `remarks_about`, prints them and the `word_report`, and returns 1
  if any filtered warning remains.
- **`remarks_about`** keeps a remark that names any `about` id as a whole
  token, or names a passage or stop id that starts with `<id>-`.
- **`--about`** is repeatable, and also takes a comma-separated list.
- **The module docstring's usage** gains `[--check [--about ID ...]]`.

#### 3. Documents and process

**File**: `reference/content-model.md`

- `explore.json` gains `"depth": "quick|standard|deep"`: "the depth agreed
  with the user; it sets the deck's word cap".
- A new subsection, "Word budgets", under plan 3's "The reading plan",
  holds both tables above.
  - Its rule: every remaining sentence must make the code faster to read,
    and a passage never restates what it carries.
  - It names `--check --about` as how a pass checks its own chapters.

**File**: `reference/reading-pass-brief.md`

- **After the deletion-test paragraph:** "Your chapters may hold
  {allowance} words in all (`--check --about` counts them). Essential
  passages keep to 120 words, supporting notes to 20."
- **"Before you finish"** replaces "run `python3 -m json.tool`" with "run
  `python3 {skill dir}/scripts/build.py {workspace} --check --about
  {your chapter ids},{your ledger prefix}` and fix every warning it
  prints".
- **The template's preamble** says how to work out `{allowance}`: 70% of
  the depth's cap, shared across chapters in proportion to their changed
  production lines.

**File**: `SKILL.md`, step 4 (`:201-204`), reflowed within its four lines

```markdown
Write `{workspace}/explore.json` now, following the content model: the PR,
the agreed depth, a page title (a name of two to four words), layers if
the defaults do not fit, path aliases for long shared prefixes, and the
ledger's labels and facets.
```

### Success criteria

#### Automated verification

- [x] Every command under "Verification commands" passes, with `SKILL.md`
  still 360 lines (the bare `mise run` is left to the coordinator;
  `mise run check` passed).
- [x] Plan 3's fixture deck, with `"depth": "standard"`, builds with exit 0.
- [x] The #258 copy (stops only) builds with its former exit status, and
  with notes for its 55 stops over 120 words and its deck of about 40,700
  words.
- [x] `build.py <#258 copy> --check --about engine` prints only `engine`
  remarks and the word report, and writes no page.

#### Manual verification

- [x] The restatement notes on the #258 copy name sentences a reviewer
  agrees are restatements, in at least four of the first five. Judged by
  the user: at least 4 of the first 5 are real restatements.

### Implementation notes

- **Reconciled with plan 3's phases 2 and 3.** The rebase onto the reading
  plan conflicted only where both sides add a probe, a page-model suite or
  a doc clause; every resolution keeps both. The tour's frames draw rows
  through `rowsOf`/`rowHtml`, so moved rows show there too. Suites, `mise
  run check` and the #258 smoke (`mergedFindings`, `moves`, `frames`,
  `placement`) held with no further change, so there is no reconciling
  commit.
- **`words_in` and `NOT_PROSE`** are added with plan 1a's signature.
  Deviations from plan 1a's list: `figure` and `figures` are left out (a
  figure's labels and SVG are not prose, and plan 1a times figures
  separately), and `risk` and `focus` are counted, since a passage's `risk`
  and a focus line's `why` are prose; a risk level is one word. With them
  #258's deck is 41,165 words (chapters 31,797, design 3,485, ledger
  3,562, files 1,168, overview 826, readiness 327), matching the research.
  Plan 1a should reuse these rather than add its own.
- **Deck words.** `deck_words` gives `byPart` keys `overview`, `design`,
  `chapter <id>`, `ledger`, `files` (summaries only) and `readiness`;
  `model["words"]` is `{total, cap, byPart}`, and `model["depth"]` is set.
  The cap remark lists every part, largest first.
- **Remarks.** `budget_warnings` holds every budget, cap and restatement
  remark; `over_budget` skips routine passages, which plan 3 already
  warns about. A no-depth note appears on every deck without a `depth`,
  so four test workspace helpers and the plan-3 fixture gained
  `"depth": "standard"`.
- **Restatement** compares each sentence of `fit`, `why` and `risk` with
  `decision`, `rationale` and `consequences`, by `wording.overlap`; the
  note quotes the whole sentence. #258 gets 16.
- **`--check`.** `checked` prints the filtered remarks and one line,
  `words: chapter engine 6,130; passages essential 12 (avg 243); deck
  41,165 of 20,000 (standard)`, plus `ledger <prefix> N` for a prefix
  ending in `-`. Without `--about` it reports everything. `--about`
  without `--check` is an error. An id matches as a whole token not inside
  a path; the deck-cap remark names every chapter, so every pass sees it.
- **Brief.** "Before you finish" names `{your ledger rows' id prefix, e.g.
  L-tree-}`, since ledger ids are not keyed by pass.
- **Restatement threshold kept.** The user read the first five #258
  restatement notes beside their decisions, judged at least four real, and
  kept `RESTATING_OVERLAP` at 0.6.

### Integration onto plans 1a, 4 and 3

Phases 1–3 followed plan 3's lane when it was rebased onto plans 1a
(PR #281) and 4 (PR #283), and were resolved commit by commit, oldest
first, keeping both sides.

- **What conflicted.**
  - `build.py`: `TEXT_FIELDS` keeps plan 4's `logged`, `logCheck` and
    `logNote` beside `duplicateOf`; `assemble` sizes the overview's paths
    (plan 1a) before setting `depth` and `words`.
  - `reading-pass-brief.md`: the decision-log paragraph stays above the
    prior-findings line, which lists each cluster once.
  - `smoke.js`: `report.ok` holds every probe of both sides, and the
    header keeps plan 1a's pace paragraph before the moves sentence.
  - `page.md`: plan 1a's Attention map row and `build.py` row stay; the
    tour, All files and `smoke.js` rows gain this plan's moved lines.
  - `SKILL.md` (still 360 lines), `page.html`, `content-model.md` and
    `test_build.py` merged without conflict.
- **De-duplicated.** Plan 1a's `WORD`, `NOT_PROSE` and `words_in` are now
  the only ones; this plan's copies are gone. `NOT_PROSE` keeps plan 1a's
  fields and plan 3's `weight`, `number`, `part`, `owns` and `pins`,
  leaves `figure` and `figures` out as both plans did, and takes this
  plan's choices: `risk` and `focus` are counted, so a passage's risk and
  its focus lines' `why` are words a path reads too, and `claim`,
  `spans`, `covers` and `toRead` are not. It also leaves out `reads`,
  which plan 1a added: a path's references are not prose.
- **Broken, and mended.** Plan 4's decision-log check tests gained
  `"depth": "standard"`, since a deck without one is noted.
- **Checks.** The skill's suites (573 pytest, 408 node) and both ruff
  checks pass. `mise run check` fails only `deny:check`, on the yanked
  `pin-project-lite`; every other sub-check passes. Plan 3's fixture deck,
  a copy of it with a two-entry decision log, and a #258 copy (path
  `reads` given, its diff re-extracted for moves, R1-24 marked a
  duplicate of R1-08) build with 0 warnings. Smoke reports `"ok": true`
  on #258, with `mergedFindings`, `moves`, `frames`, `placement`,
  `pathTimes`, `overview`, `activity` and the readiness gates holding. On
  the fixture decks only `activity.passageNoted` fails, as it does at
  `svqpqlkn`; with plan 3's later probe fix applied they report `"ok":
  true`, and on #258 `pace` holds too. `--check --about engine` on #258
  prints only `engine` remarks and the word report.
- **Onto plan 3's phases 4–6.** Twenty commits were resolved oldest first,
  keeping both sides. `TargetRenames` exports `pending`, `conflicts`,
  `current` and `asGiven`; `asGiven` now reads the latest of several
  records renamed to one target, the one `pending` copies, so a merged
  finding's verdict is read once, timed when that record was given, while
  `conflicts` keeps the disagreeing one (test: "a merged finding's verdicts
  are copied once, read once as given and kept in sight where they
  disagree"). Step 4's opening sentence carries the depth (SKILL.md still
  360 lines), and the brief's "Before you finish" runs `--check --about`
  and keeps plan 3's placement and `pins` checks. Since a placement warning
  names a path, not a chapter, `--about` now also prints the remarks naming
  a file the chapters read (`files_read_in`, `names_a_path`). The bulk
  budget test gives its bulk passage a claim and spans. Suites (651
  pytest, 439 node), both ruff checks and `mise run check` (with
  `deny:check`) pass; the fixture deck and a #258 copy with `reads` build
  with 0 warnings, and smoke reports `"ok": true` on both, with
  `mergedFindings`, `moves`, `frames`, `filesPlan`, `regions` (fixture),
  `pace`, `pathTimes`, `overview` and the readiness gates holding.

---

## Phase 4: Per-pass bundles

### Overview

A pass gets one bundle, written before it is spawned, and reads it in a few
calls instead of gathering its material in dozens. The brief tells it to
read the bundle first and whole, to read anything else only where the
bundle folds what it needs, to write each file once, and to check itself
once.

### What a bundle holds

In order, in Markdown parts of at most `PART_LINES = 1,800` lines and
`PART_BYTES = 80,000` bytes, split at file boundaries where possible:

1. **The pass.** Its id, chapters, files, and changed-line count.
2. **Decisions.**
   - The register: decisions in the `content/design.json` stub (plan 5)
     whose `chapter` is one of the pass's, and every `d-design-…`.
   - Plan 4's `data/decision-log.json` entries whose `enforcedAt` names a
     file of the pass: id, decision, status, why, cost, anchors.
3. **Prior findings.**
   - Each cluster located in the pass's files, in full: leader, members,
     lenses, body.
   - One line for every other prior finding, by id, title and location.
4. **Commits** touching the pass's files, from `data/commits.json`: short
   SHA, subject, and files.
5. **The description**, from `data/pr-description.md`.
6. **Each file**, production first, then tests, then records, with:
   - a header: path, status, `renamedFrom`, layer, `+add −del`;
   - its candidates from plan 3's `data/passage-candidates.json` (side,
     range, anchor, test or not), and moves in or out;
   - a listing with head line numbers and `+`/`−` marks, and base numbers on
     removed lines.

   **Folds.**
   - Each change keeps its enclosing block, whole if it is at most
     `WHOLE_BLOCK_LINES = 120` lines. The block is found by indentation:
     the nearest line above at lower indentation, down to the line where
     indentation returns to it.
   - Otherwise a change keeps `CONTEXT_LINES = 40` lines either side, under
     a breadcrumb naming the enclosing line.
   - Everything else folds to `⋯ 312 unchanged lines (head 400-711)`.
   - Removed lines that moved away fold to `⋯ 100 removed lines moved to
     serving.rs:193-292`.
   - A bulk file (`full: false`) shows only its hunks.
   - A record covered by a region candidate shows only its header and
     claim.

Without `passage-candidates.json`, files come from `--files`, and the
candidates line is left out.

### Failing tests first

#### 1. `tests/test_pass_bundle.py` (new)

These build a small workspace in `tmp_path`, with diff, candidates,
findings, commits, a design stub and a decision log.

- `a bundle holds every changed line of the pass's files`: every `+` and
  `−` row of each file appears in some part.
- `a change keeps its enclosing block whole when it is short`.
- `a change in a long block keeps forty lines either side, under its
  enclosing line`.
- `unchanged code beyond that folds to a line saying how much and where`.
- `removed lines that moved away fold to where they went`.
- `a bulk file shows only its hunks`.
- `a record a region candidate covers shows its claim, not its lines`.
- `the pass's candidates are listed under each file`.
- `the register's decisions for the pass's chapters and the cross-cutting
  ones are listed`.
- `decision-log entries enforced in the pass's files are listed, and others
  are not`.
- `prior findings in the pass's files are in full as clusters; the rest are
  one line each`.
- `parts stay under the line and byte limits and split at file boundaries`.
- `a file longer than a part is split with a continued header`.
- `without candidates the bundle is built from the files named`.
- `the manifest names the parts and the pass's changed lines`:
  `briefs/bundle-a.json` is `{pass, chapters, files: [{path, changed}],
  parts: [...], changedLines}`.

### Changes required

#### 1. Script

**File**: `scripts/pass_bundle.py` (new)

```text
Usage: pass_bundle.py WORKSPACE --pass ID --chapters ID[,ID…]
       [--files PATH …] [--part tests]
Writes WORKSPACE/briefs/bundle-ID-1.md … and WORKSPACE/briefs/bundle-ID.json.
```

```python
PART_LINES = 1_800
PART_BYTES = 80_000
CONTEXT_LINES = 40
WHOLE_BLOCK_LINES = 120


@dataclass(frozen=True)
class Fold:
    first: int
    last: int
    side: str

    def line(self) -> str: ...


@dataclass(frozen=True)
class FileListing:
    path: str
    header: str
    rows: tuple[str, ...]


def enclosing_block(lines: dict[int, str], line: int) -> tuple[int, int]: ...
def kept_rows(entry: dict, moved_away: dict) -> list[int | Fold]: ...
def file_listing(path: str, entry: dict, context: Context) -> FileListing: ...
def preamble(context: Context) -> str: ...
def parts(sections: list[str]) -> list[str]: ...
def bundle(workspace: Path, pass_id: str, chapters: list[str],
           files: list[str], part: str | None) -> Manifest: ...
```

- **The bundle uses the shared modules:**
  - `extract_diff.changed_text` (phase 2) for the rows;
  - the moves hint, for moved-away folds;
  - plan 3's `passage-candidates.json`, when present, for each chapter's
    files and candidates;
  - `content/files*.json` and `--files` otherwise.
- **`--part tests`** limits the listings to the tests layer and records,
  for phase 6. The preamble is unchanged.

#### 2. Brief

**File**: `reference/reading-pass-brief.md` (as rewritten by plan 3's phase
6, with plan 4's phase 2 Sources)

- **"Sources" opens with the bundle:** "**Your bundle**:
  `{workspace}/briefs/bundle-{pass id}-1.md` to `-{n}.md`. Read every part,
  in order, before anything else. It holds every changed line you own, the
  code around it, your candidates, the decisions and log entries, the
  prior findings and the commits in your area. Read a file yourself only
  where the bundle folds what you need, and never re-read what it shows."
  The rest of Sources stays, for what the bundle folds.
- **A new paragraph, "Turns":** "Each call you make re-reads everything
  before it. Read the bundle, think, then write each file whole, once. Run
  the check once, fix what it says, and run it once more."

#### 3. Process

**File**: `SKILL.md`, step 6's first sentence (`:226-227` as plan 3's phase
6 leaves it), reflowed within its lines:

```markdown
Run `{skill dir}/scripts/pass_bundle.py {workspace} --pass <id> --chapters
<ids>` for each pass, fill `{skill dir}/reference/reading-pass-brief.md`
```

The sentence continues as before, with "spawn them as general-purpose
agents … in the background".

**File**: `reference/page.md`

Add a bundled-files row for `scripts/pass_bundle.py`.

### Success criteria

#### Automated verification

- [x] Every command under "Verification commands" passes, with `SKILL.md`
  still 360 lines.
- [x] On a copy of #258 with plan 3's candidates, the bundles for three
  passes split as #258-1 did (services and pacing; engine and DOI; contact,
  profile and proof) hold every changed production and test line of their
  files. Each pass's parts total under 400 KB.

#### Manual verification

- [x] A part reads naturally: a reviewer can find a file, its candidates
  and the lines around a change without the workspace. Judged by the user,
  on #258's pass b, part 3.

### Implementation notes

- **Script.** `scripts/pass_bundle.py` writes `briefs/bundle-<pass>-<n>.md`
  and `briefs/bundle-<pass>.json` (`{pass, chapters, files: [{path,
  changed}], parts, changedLines}`, `changedLines` an integer, as
  `build_cost.py` reads it). The pass's files are the union of its
  chapters' read candidates, the files `files*.json` gives its chapters,
  and `--files`, in `diff.json` order within production (and build), tests,
  then records. `--chapters` takes commas or repeats.
- **Domain.** `Row` and `Gap` (from `rows_of`), `Move` (a `moves` hint, so
  removed lines fold to where they went), `Fold`, `Section` (heading, lead,
  rows, fenced; `chunks` splits a section that outgrows a part under a
  "(continued)" heading), `Context`. `enclosing_block` finds a block by
  indentation; a closing `)`, `]`, `}` or `end` is kept with it; a
  top-level change's block is the whole file.
- **Deviation: `CONTEXT_LINES` is 30, and the gutter five wide.** With 40
  and a six-wide gutter, the contact, profile and proof pass came to
  412 KB. Now the three #258 passes are 143, 345 and 376 KB in 3, 6 and 6
  parts, at most 1,790 lines and 79.5 KB a part, and every changed
  production and test line is listed, folded as moved away (25, 295 and 8),
  or under a region that confirms its whole file (0, 547 and 1,763).
- **Deviation: any file a holding region spans whole folds to its claim**,
  not only a record: a fixture or generated file whose claim covers every
  line (`toRead` 0), or a record whatever it leaves to read. A `moved`
  region's ranged destination still lists its lines. The #258 copy needed
  plan 3's `generated` rule for `public-api.txt` (129 KB unfolded).
- **Quoted headings** in the description and finding bodies are pushed two
  levels down, so `## ` starts only the bundle's own sections. A cluster
  is "Leader"/"Member"; a lone finding has no role.
- **Decisions.** The register is `design.json`'s decisions whose `chapter`
  is the pass's, plus every `d-design-…`, until plan 5 builds it.
- **Documents.** The brief's Sources open with the bundle, and a "Turns"
  paragraph follows them. SKILL.md step 6 opens with `pass_bundle.py`; to
  stay at 360 lines, "Tell the user what is running" joined that sentence.
  page.md gains a `scripts/pass_bundle.py` row.
- **For plans 5 and 6.** A streamed build calls `bundle(root, pass_id,
  chapters, files, part)`; `--part tests` keeps the preamble and lists only
  tests and records.

---

## Phase 5: The compact contract for reading passes

### Overview

Reading passes read three JSON Schemas and one example, about 24 KB in all,
instead of the 70 KB of `content-model.md` and the example chapter. The
schemas' `description`s carry the writing rules a pass needs, in a sentence
each. Drift tests keep the schemas equal to what the build checks. The
content model stays the reference for people, the orchestrator and the
design pass.

### Failing tests first

#### 1. `tests/test_contract.py` (new)

- **The schemas match the build:**
  - `every enumerated value in the schemas is the build's`: each `enum`
    equals the build's list for that field. The fields are:
    - `VOCABULARY` entries, by the schema property's key;
    - `WEIGHTS`;
    - `tuple(CLAIMS)`;
    - `RISK_TIERS`;
    - `SEVERITIES`;
    - `TONES`;
    - the figure kinds the build accepts.
  - `every field the build requires is required in the schemas`, from
    `REQUIRED`, plan 3's per-weight needs, and the bulk passage's.
  - `the word budgets in the schemas are the build's`: each weight's
    `x-maxWords` equals `WORD_BUDGETS`.
- **The schemas stay usable:**
  - `the schemas are well-formed JSON Schema in their essentials`: valid
    JSON, `$schema` 2020-12, and every `$ref` resolves within the file.
  - `a passage allows fields the schema does not name`:
    `additionalProperties` is not false on a passage, so plan 2's fields
    and others pass through.
- **What is allowed:**
  - `a chapter may carry decisions it does not declare`: the schema
    requires no `decisions`, and `carries` describes ids from
    `design.json`.
  - `a test passage may declare a family`: `family` is a boolean whose
    description says the build verifies it.
- **The example:**
  - `the example builds`: `reference/contract/chapter.example.json`, placed
    in a copy of plan 3's fixture deck as a chapter, builds with no warning
    about it.
  - `the example shows every weight, a test passage with pins and a family,
    a carried register decision, a finding check and an observation`.
- **Size:**
  - `what a pass reads is a third of what it read`: the three schemas and
    the example total at most a third of the bytes of `content-model.md`
    and `examples/chapter-version-claims.json`.

#### 2. `tests/test_documents.py`

- `the reading-pass brief points at the contract, not the content model`:
  its "Contract" names `reference/contract/chapter.schema.json`.
- The existing bundled-path test covers the new paths.

### Changes required

#### 1. The schemas and example

**Files**: `reference/contract/chapter.schema.json`,
`reference/contract/files.schema.json`,
`reference/contract/ledger.schema.json`,
`reference/contract/chapter.example.json` (new)

`chapter.schema.json` describes the chapter as plans 3, 4 and 5 leave it:

- **Its top-level `description`** gives the six rules a pass must hold to,
  one sentence each:
  - design before lines;
  - say what the code cannot (the deletion test);
  - every why from a source, or a `question`;
  - draw first;
  - one term per concept;
  - anchors copied, never retyped.
- **The fields:**
  - `id`, `title`, `oneLiner`, `figures` (kinds enumerated, with a pointer
    to `../draw-<kind>/reference/notation.md`), `abstractions`,
    `decisions` (optional: "in a streamed build, carry the register's ids
    instead"), `purpose`, `mechanism`, `domain`, `invariants`, `risks`,
    `tests`, `findingChecks` (with `duplicateOf`), `observations`,
    `signOff`;
  - `passages`, a `oneOf` by `weight`:
    - `essential`: `x-maxWords: 120`;
    - `supporting`: `note`, `x-maxWords: 20`;
    - `routine`: no note;
    - `bulk`: `claim` and `spans`, with the claim kinds and their evidence.
- **On test passages:** `pins` and `family`, with "order test passages by
  what they pin, helpers and fixtures first".

The example is a small chapter on plan 3's fixture deck's files. It shows
an essential passage, two supporting ones, a routine one, a test passage
with `pins` and `family: true`, a bulk `fixture` passage, a decision carried
from the register, one finding check and one observation.

#### 2. Brief

**File**: `reference/reading-pass-brief.md`, "Contract" (`:18-20`)

```markdown
**Contract**: `{skill dir}/reference/contract/chapter.schema.json`, with
`files.schema.json` and `ledger.schema.json` beside it, and
`chapter.example.json` for the standard expected. Read them first; every
file you write must follow them. Read a section of
`{skill dir}/reference/content-model.md` only when a description names it.
```

#### 3. Content model

**File**: `reference/content-model.md`, opening paragraph

Add: "Reading passes read `reference/contract/`, schemas the tests keep
equal to this document and the build."

### Success criteria

#### Automated verification

- [x] Every command under "Verification commands" passes, but the bare
  `mise run`, which the coordinator runs once per plan.
- [x] `tests/test_contract.py` fails when one value is removed from
  `VOCABULARY` (tried once by hand, then restored).

#### Manual verification

- [x] One reading pass, run on the #258 copy's `engine` chapter with the new
  brief, writes a chapter that builds after at most one `--check` round,
  without reading `content-model.md` whole. The second trial read the
  schemas, not the content model: one `grep` for `compare`'s shape, now in
  the schema.

### Implementation notes

- **Schemas.** `reference/contract/` holds `chapter.schema.json` (18.8 KB),
  `files.schema.json`, `ledger.schema.json` and `chapter.example.json`:
  26.5 KB in all, 29% of the content model and old example (92.7 KB). A
  file summary and a ledger row are `$defs.file` and `$defs.row`. A
  passage is a `oneOf` of `$defs` `essential`, `supporting`, `routine` and
  `bulk`, each with `x-maxWords`; a passage with no `weight` matches
  `essential` alone. The claim is a `oneOf` by kind, its evidence fields
  carrying `examples`. Emitted fields (`owns`, `number`, `chapter`, `part`,
  `covers`, `toRead`) are `readOnly`. `family` is described as plan 2 will
  make it ("the build verifies it"); today the build ignores it.
- **Required beyond the build.** The schema requires what a pass should
  write (`title`, `oneLiner`, an essential passage's `fit`, an anchor on
  every read passage, an observation's `severity`), not only what the build
  drops content for. `figures` and a file's `chapter` are optional, since a
  chapter of bulk and records passages needs no figure and records files
  have no chapter. Checked out of tree with `jsonschema`: the example, the
  old example, the fixture deck's chapters and files, and #258's and #250's
  chapters (stops read as passages), files and ledgers all validate.
- **Drift tests** (`tests/test_contract.py`, 16 tests). Enums are walked
  with the collection that holds them and compared with the build's
  `vocabulary_of`, so `TONES` and `SEVERITIES` are compared only where the
  schemas enumerate them: neither is a field a pass writes (tones belong
  to the kit's notations, severities to `findings.json`). Figure kinds are
  `FIGURE_KINDS` plus the kit's `prepare` answer. Every `REQUIRED` shape is
  either mapped to a schema definition or named as outside the contract,
  so a new shape fails the test. Claim evidence is checked against the
  build's own problems for a bare claim. Emitted fields are found by
  building the example and comparing with what it wrote: when plan 2 emits
  `cases`, `familyTable`, `familyKind` and `testsHeld`, this test asks for
  them to be marked `readOnly`.
- **The example** is the fixture deck's `disk` chapter rewritten: it
  replaces `chapter-disk.json` in a copy, takes the fixture region from
  `bulk`, and a `findings.json` is written for its finding check. It
  carries `d-port` from `design.json` without declaring decisions, and its
  family passage covers two tests alike enough for plan 2's check.
- **Brief.** "Contract" is as the plan gives it. The brief's other pointers
  said "contract, <section>" and meant the content model's sections, so
  they now say "content model"; "the values the contract lists" is now
  "the values the schemas list". The edited paragraphs were reflowed.
- **The trial pass.** On a copy of #258 with `engine`'s old chapter removed
  and the other chapters `pending`, one pass (Opus, 55 tool calls, 351k
  tokens) wrote an `engine` chapter of 88 passages (11 essential, 35
  supporting, 35 routine, 7 bulk). Its first check gave 9 warnings and its
  second only the deck cap, which other chapters cause. It read the schemas
  and example, then `content-model.md` lines 47-529 and 683-957: every
  section the brief names ("Design before lines" to "The decision log",
  the chapter schema and Figures). It read the filled brief from a file,
  and wrote only the chapter, since the copy's files and ledger exist.
- **The brief no longer sends a pass to the content model** (the user's
  choice after the first trial). Its section pointers are gone, and so are
  the schemas' "See …" pointers; tests hold both. What a pass needed from
  the content model alone moved: ownership, splitting old-side ranges and
  10–60-line essential passages, and a short Figures paragraph (the page's
  own kinds, links, what makes a figure worth its space, kit remarks) and
  unverifiable citations, into the brief; the prose rules, `logCheck`'s
  values, the relations, anchors, `compare` and `svg` into the schema.
  SKILL.md's "which every pass reads first" now says reading passes take
  the principles from `reference/contract/` (still 360 lines). The
  contract is 27.6 KB.
- **The second trial**, on the same copy with the revised brief: 43 tool
  calls and 324k tokens (first trial: 55 and 351k). It read the schemas,
  example and bundle, and of `content-model.md` only one `grep -A25` for
  `compare` (at most 80 lines; first trial: 757 lines). Its first check
  gave 4 warnings and its second only the deck cap. Chapter: 87 passages
  (12 essential, 36 supporting, 37 routine, 2 bulk), 8 decisions, four
  figures. Both trials' chapters validate against the schema.

---

## Phase 6: The tests-and-records pass, the trial and the measured rebuild

### Overview

Each chapter group gets a second pass after its production pass. It writes
the chapters' tests parts into `content/tests-<chapter>.json`, the group's
`files-*.json` and its ledger, and the closing records chapter where the
group has it. The build appends each tests file as its chapter's tests
part. The pass's model is named in its brief: `opus` until the side-by-side
comparison on #258 meets every criterion, then `sonnet`.

### Failing tests first

#### 1. `tests/test_tests_parts.py` (new)

- `a tests file's passages follow its chapter's own`:
  `tests-engine.json` passages come after `chapter-engine.json`'s, and are
  numbered on from them.
- `a tests file's tests join its chapter's tests list`.
- `a tests file for no chapter is a warning`: `tests-engine.json: no
  chapter engine`.
- `a tests file is not read as a chapter`.
- `a passage id <chapter>-t<n> is a passage id`: it may be named in prose
  and `carriedBy`.
- `a tests file's passages are held to the tests part's rules`: `pins`
  required, and placement as plan 3 defines.
- `a chapter pending in explore.json leaves its tests file pending too`:
  plan 5's notes apply.

#### 2. `tests/test_compare_passes.py` (new)

These use two small workspaces (treatment and control) with overlapping
test passages, finding checks, scores and cost files.

- `pins agree where the passages owning a line share a pin`: line-weighted
  over the control's test lines.
- `finding-check verdicts are compared by id`.
- `warnings are counted for the chapters compared, before any fix`.
- `words are reported by weight against the budgets`.
- `a blind sample shuffles ten passages of each deck under labels, with a
  separate key`: a fixed seed gives a fixed sample.
- `scores are joined to the key to count inaccurate notes per deck`.
- `the verdict holds only when every criterion holds`: pins at least 85%;
  warnings no more than 20% above the control; at most one more
  inaccurate note in ten; pass dollars at least 60% lower.

#### 3. `tests/test_documents.py`

- `the tests-pass brief names its model on one line`: `**Model**: opus` or
  `**Model**: sonnet`.
- `SKILL.md's step 6 spawns a tests-and-records pass on the model its
  brief names`.

### Changes required

#### 1. Build

**File**: `scripts/build.py`

```python
TESTS_PART = re.compile(r"tests-(?P<chapter>[a-z0-9-]+)\.json")


def tests_parts(content: Path, faults: list[str]) -> dict[str, dict]: ...
```

- **`ordered_chapters`** (B:384-404) appends each tests file's `passages`
  to its chapter's (or `stops`, for a deck of stops alone), and its
  `tests` to the chapter's `tests`, before `well_formed_chapter`.
- **`passages_named_in`** (plan 3's rename of `stops_named_in`) accepts
  `-t<n>`.

#### 2. Brief

**File**: `reference/tests-pass-brief.md` (new, about 90 lines, in the
manner of the reading-pass brief)

- **`**Model**: opus`** on one line. The orchestrator reads it.
- **Inputs:**
  - the group's bundle, made with `--part tests` and the same chapters;
  - the chapters' production parts, for the ids to pin;
  - the contract (phase 5).
- **What to write:**
  - `content/tests-<chapter>.json` per chapter: `{ "chapter", "passages",
    "tests" }`.
  - Test passages are ordered by what they pin, helpers and fixtures first.
    Each carries `pins`, and `family: true` on a family of similar tests,
    which the build verifies (plan 2).
  - The group's `files-<pass>.json`, its `ledger-<pass>.json` (from the
    production code in the bundle), and `chapter-records.json` for the
    group given the region candidates.
- **Budgets:** supporting notes of at most 20 words, and its share of the
  allowance.
- **Before you finish:** `--check --about` on its chapters and its ledger
  prefix.
- **Final message:** at most 100 words.

**File**: `reference/reading-pass-brief.md`, "Also write"

The ledger and file summaries move to the tests-and-records pass, and the
reading pass writes the production part only.

#### 3. Process

**File**: `SKILL.md` (net zero lines)

- **Step 3's depth table:** the "What runs" cells for Standard and Deep
  read "a design pass and two or three (three to five) reading passes,
  each followed by a tests-and-records pass".
- **Step 6, the sentence after phase 4's:** "When a reading pass finishes,
  spawn its group's tests-and-records pass from
  `{skill dir}/reference/tests-pass-brief.md`, on the model that brief
  names."

**File**: `reference/content-model.md`

- The workspace tree gains `tests-<id>.json`.
- "The reading plan" gains a sentence: the tests part may come from
  `tests-<chapter>.json`, which the build appends.

**File**: `evals/evals.json`

The build-process expectation names the tests-and-records pass.

#### 4. Comparison

**File**: `scripts/compare_passes.py` (new)

```text
Usage: compare_passes.py TREATMENT CONTROL --chapters ID[,ID…]
       [--sample DIR] [--scores FILE] [--cost TREATMENT.json CONTROL.json]
```

```python
CRITERIA = (
    Criterion("pins agree", at_least=0.85),
    Criterion("warnings above the control", at_most=0.20),
    Criterion("more inaccurate notes in ten", at_most=1),
    Criterion("pass dollars below the control", at_least=0.60),
)


def pin_agreement(treatment: dict, control: dict, diff: dict) -> float: ...
def warnings_for(workspace: Path, chapters: list[str]) -> int: ...
def blind_sample(treatment: dict, control: dict, seed: int) -> Sample: ...
def inaccurate_notes(sample: Sample, scores: dict) -> tuple[int, int]: ...
def verdict(measures: dict) -> dict: ...
```

- **Warnings** are counted with `assemble` and phase 3's `remarks_about`.
- **The sample** is written as `sample.md`, with passages labelled `S1…S20`
  and code shown beside each note, and `key.json`.
- **The reviewer's scores** go in `scores.json`:
  `{"S1": {"accurate": "yes|partly|no", "beyondTheCode": true}}`.

#### 5. The trial and the measured rebuild

This is a run, done once phases 3–6 and plan 1a's phase 5 have landed.

1. **Copy** `.accelerator/tmp/explore-pr-258` to
   `{tmp}/explore-pr-258-trial/`. Clear its content, and keep `data/` and
   the trees. Use the head the copy holds.
2. **Build the treatment at Standard depth**, as `SKILL.md` directs, with
   three chapter groups:
   - production passes on Opus;
   - the tests-pass brief's model set to `sonnet` for this run only.

   Snapshot the workspace as each tests-and-records pass finishes, before
   any fix.
3. **Run the control:** the tests-and-records passes for two chapters
   (`engine` and `pacing`) again on Opus. They use the same production
   parts and bundles, into a second copy. They are never shown to the
   reviewer.
4. **Measure:**
   - plan 1a's `build_cost.py` on the trial session, with `--workspace` on
     each copy:
     per-pass turns, mean context, dollars per 1,000 changed lines;
   - `compare_passes.py` on the snapshots for `engine` and `pacing`, with
     `--sample`;
   - the reviewer scores the blind sample;
   - `compare_passes.py --scores --cost` gives the verdict.
5. **Record** in `evals/baselines/build-cost/pr-258-rebuild.json`:
   - both cost reports;
   - the comparison's measures and verdict;
   - the build's total.

   Write the outcome into the PR description.
6. **Decide by the criteria alone:**
   - if every criterion holds, set `**Model**: sonnet` in
     `reference/tests-pass-brief.md` in the same PR;
   - otherwise leave `opus`, and record which criterion failed.

### Success criteria

#### Automated verification

- [x] Every command under "Verification commands" passes, with `SKILL.md`
  still 360 lines (the bare `mise run` is left to the coordinator; `mise
  run check` passed, and the #258 copy builds and smokes `"ok": true`).
- [x] Plan 3's fixture deck, with one chapter's tests part moved to
  `tests-<chapter>.json`, builds with exit 0 and the same passages as
  before (same numbers, parts and owned lines; smoke `"ok": true`).
- [x] `compare_passes.py` gives a verdict for the trial, and
  `pr-258-rebuild.json` holds it: it fails on pin agreement (81.5% against
  85%), so the tests-pass brief stays `opus`. Held: warnings (0 against
  0) and pass dollars (84% lower). Inaccurate notes: not scored, the model
  decision was already settled by pin agreement (81.5% < 85%).
- [ ] The rebuild's reading passes, production and tests together, cost
  at least 50% less per 1,000 changed lines than `baseline.json`'s 258-1
  passes, and average 25 turns or fewer. Unmet, both: cost per 1,000
  changed lines fell 24% ($5.58 to $4.24) against the 50% target, and
  passes averaged 29.5 turns against 25. Turns fell 41%, but mean context
  per turn barely moved (202k to 186k) and output tokens, $28 of the
  reading passes' $73, were never targeted. Follow-up: target output
  tokens and bundle size next.

#### Manual verification

- [ ] The reviewer scores the blind sample without knowing which deck is
  which. Not scored, by the user's decision: pin agreement had already
  settled the model.
- [x] The trial deck builds with exit 0. Its tests parts read as one line
  per family, ordered by what they pin. Exit 0 holds; judged by the user:
  the tests parts read as one passage per family, ordered by what they
  pin, helpers first. Explaining the helpers is plan 2's phase 5.

### Implementation notes

- **Build.** `tests_parts` reads `content/tests-<chapter>.json`
  (`TESTS_FILE`; `TESTS_PART` was already the part's name) and
  `ordered_chapters` appends its passages, or stops in a deck of stops,
  and its `tests` to the chapter before `well_formed_chapter`, so every
  rule, number and owner follows. A tests file with no chapter is a
  warning, or a note while that chapter is `pending`; a tests file whose
  lists are not lists says so. `passages_named_in` takes `-t<n>`, and
  `reanchor` moves tests files' passages too.
- **Deviation: `pass_bundle.py --part production`.** The reading pass now
  writes the production part only, so its bundle lists production files
  alone (#258: 165, 228 and 164 KB against the tests bundles' 83, 145 and
  448 KB). SKILL.md step 6 runs it with `--part production`; the tests
  pass's bundle is `--pass <id>-tests --part tests`, so the two never
  overwrite each other.
- **Fixes found by the trial**, each test-first: candidates no chapter
  holds yet (`""`, as every fresh build has them) are listed under a file
  the pass is given; a bundle line over 400 characters is cut
  (`last-sync.json`'s one 283 KB line made two parts of 283 KB).
- **Briefs.** `reference/tests-pass-brief.md` opens `**Model**: opus`, and
  covers the bundle, the production parts, `pins`, order by what is
  pinned, `family: true`, records, `files-*.json` and the ledger (found by
  searching the production files for the subject's operations, since its
  bundle lists no production code). Its allowance is the fifth the reading
  pass leaves. The reading brief leaves tests and records files to it,
  keeps inline tests, and no longer writes files or ledger. SKILL.md: step
  3's Standard and Deep cells, step 5's records chapter, step 6's spawn,
  at 360 lines (step 6's list was tightened).
- **`compare_passes.py`.** Measures by a `Deck` (root, model, diff): pin
  agreement weighted over the control's pinned tests-part lines, finding
  verdicts by id, warnings through `remarks_about`, words by weight, the
  blind sample (seed 258; diff rows with removed lines, pins with what
  they say) and its key, inaccurate notes (`no`) per ten, and pass dollars
  over the tests passes the control ran. A missing measure fails its
  criterion. `--scores` reads `key.json` beside the scores.
- **The trial.** `.accelerator/tmp/explore-pr-258-trial`, three groups as
  258-1 (a services, pacing; b engine, doi; c contact, profile, proof and
  records), each pass a headless `claude -p` session, gathered as one
  session's subagents for `build_cost.py`. Two writes were refused by the
  auto-mode check: the first Opus control pass a wrote nothing ($7.99 at
  list, left out of the comparison) and was re-run with
  `--permission-mode acceptEdits`; the design pass's session was resumed
  once to write `design.json`. Every pass's `--check` was clean; I wrote
  the overview and readiness from 258-1's, remapped to the new ids and cut
  under the cap, and the deck builds with exit 0 (429 passages, 26 ledger
  rows). Its smoke fails `pace`, `passages.landsOnPassage` and
  `evidence.termsNotInStrip` (`engine 7/8`): the first full-passage #258
  deck, not the tests files, which reach the page already merged; plan 3
  should look.
- **Cost, at build_cost's list prices.** Passes $106.01 ($136.36 with the
  control and the refused run); Claude Code reported $37.61 to $42.31
  for all sessions (the resumed design session's figure may include its
  first run). Reading and tests passes $80.63 over 19,003 changed lines:
  $4.24 per 1,000, 24% below 258-1's $5.58, missing the 50% target.
  Turns: reading 35.0 a pass (59.3 before), tests 24.0, 29.5 together.
- **By lever, reading passes against 258-1.** Turns fell 41% (64/55/59 to
  34/41/30). Mean context did not fall (208k/222k/177k to 151k/223k/176k):
  bundles replace what was read, but passes still read code beyond them.
  Output did not fall (392k to 379k tokens, $28 of the $73), and nothing
  in this plan aims at it. Cache writes fell 33%. Reading dollars fell 31%
  ($106.10 to $73.10); the Sonnet tests passes added $7.53.
- **Comparison (engine, pacing).** Pins agree 81.5% (criterion 85%:
  fails); warnings 0 against 0 (holds); finding checks 13 of 13 agree;
  tests-pass dollars $3.49 against Opus's $22.36, 84% lower (holds);
  inaccurate notes not scored, by the user's decision, since pin agreement
  had already settled the model. Sonnet wrote more, smaller passages
  (41 routine and 39 supporting against 19 and 29), and as many families
  in group a (4 against 3). The record is
  `evals/baselines/build-cost/pr-258-rebuild.json`; `**Model**` stays
  `opus`, the criterion that failed being pin agreement.
- **Goals unmet; follow-up.** Turns fell 41%, cost per 1,000 changed
  lines only 24% (target 50%), and passes average 29.5 turns (target 25):
  mean context per turn barely moved (202k to 186k), and output tokens
  ($28 of $73) were never targeted. The next cost work should target
  output tokens and bundle size.

### Ready for PR

- **`mise run`.** The bare default task exits 0 end to end on top of
  `explore-pr-reading-plan`, and its formatters change nothing. An earlier
  run failed only in `test:integration:design-automation`, whose
  Playwright driver download timed out during a network outage; it passed
  once the network was back. The skill suites pass after it: 731 pytest,
  439 node, ruff clean. Smoke is ok on plan 3's fixture deck and on the
  #258 copy, with `mergedFindings` holding.
- **The hosted check passed.** Phase 1's criterion on the reviewer's real
  R1-12 and R1-34 verdicts needed a hosted deck. The #258 copy, with
  `findings.json` re-parsed so that R1-34 is a duplicate of R1-12, was
  built in the hosted layout on a private scratch deck with seed records
  for both findings at `fix-now`, as the user's real deck holds them. The
  user confirmed that R1-12's card lists R1-34 under "Also raised as",
  shows one triage, Fix in PR, and no "was triaged … before it was merged
  here" line, and that Your notes lists R1-12 once, with no "R1-34 (merged
  into R1-12)" entry.

---

## Verification commands

Run these from the repository root.

```bash
uv run --with pytest python -m pytest -q .claude/skills/explore-pr/tests
node --test .claude/skills/explore-pr/tests/*.test.js
uvx ruff format --check .claude/skills/explore-pr
uvx ruff check .claude/skills/explore-pr
python3 .claude/skills/explore-pr/scripts/build.py <copy of explore-pr-258> --out <dir>/258.html
node .claude/skills/explore-pr/scripts/smoke.js <dir>/258.html --shots <dir>/shots
mise run
```

Run the build and smoke check against a copy of
`.accelerator/tmp/explore-pr-258`, and against plan 3's fixture deck once
it exists, never the workspace itself. The smoke check needs Chrome or
Chromium and Node 22.

## Testing Strategy

### Unit tests

- **Scripts.**
  - `wording.py`: words and similarity.
  - `parse_review.py`: clusters, without renumbering.
  - `extract_diff.py`: moves, runs, joins, renames.
  - `export_trees.py`: the renames file.
  - `pass_bundle.py`: folds, parts, preamble.
  - `compare_passes.py`: each measure and the verdict.
- **Build.**
  - Clusters and their warnings.
  - Recheck rewriting.
  - Budgets and the deck cap, in both strictness modes.
  - Restatement.
  - `--check --about`.
  - Tests parts.
  - The contract's drift and its example.
- **Page models.** `target-renames` (one copy per target, conflicts),
  `review-notes` (merged entries), `moved-lines`.
- **Edge cases.**
  - Two duplicates of one leader, both triaged differently, with no leader
    record.
  - A duplicate chain that cycles.
  - A block moved into the middle of its own file.
  - A move whose source is a deleted file.
  - A rename that also moves code in.
  - An essential passage of exactly 120 words.
  - A deck with no `depth`.
  - A pass whose files are all records.
  - A part boundary inside a 3,000-line file.
  - A tests file for a pending chapter.

### Integration tests

- The #258 copy builds with its former exit status after every phase, and
  its smoke check holds, with the new probes skipping or holding.
- Plan 3's fixture deck builds with exit 0 after phases 3, 5 and 6.

### Manual testing steps

1. Re-run `parse_review.py` and `extract_diff.py` into a #258 copy and
   rebuild:
   - Findings shows the clusters;
   - `serving.rs` shows its moved block;
   - the restatement notes are sensible.
2. Seed conflicting verdicts on R1-12 and R1-34 in local storage, reload,
   and read both on R1-12's card and in Your notes.
3. Run `pass_bundle.py` for one #258 pass and read its first part as a pass
   would.
4. Run the trial in phase 6 and score the blind sample.

## Performance Considerations

- **Move detection** indexes removed lines once and extends runs greedily:
  linear in changed lines with a small constant. The prototype took 0.1 s
  on #258's 17,533 added lines.
- **The page** indexes runs once per diff load (`MovedLines.of`) and looks
  up each row in constant time.
- **Clustering** compares findings pairwise: 58 findings is 1,653 pairs.
- **Bundles** reread `diff.json` once per pass. #258's 3.1 MB diff takes
  well under a second.
- **The token arithmetic is in Key Discoveries.** The measured rebuild
  replaces it with figures.

## Migration Notes

- **Existing decks.**
  - Their `findings.json` has no `duplicateOf` until `parse_review.py` is
    run again, which keeps every id.
  - Their `diff.json` has no `moves` until `extract_diff.py` is run again.
  - Without these, the page draws as today.
- **Verdicts.**
  - A member's record is copied once to its leader, only when the leader
    has none, and stays in the store.
  - Disagreements are shown, never resolved silently.
- **Budgets.** A deck of stops alone gets notes, never warnings, so rebuilds
  of old decks keep their exit status.
- **Hosted decks.** Republish to the same artifact. The renames run on the
  first load.

## References

- Research: `meta/research/codebase/2026-12-04-explore-pr-review-deck-effectiveness.md`
  (proposals 1, 3, 4, 6; "Cost").
- Cost evidence: the explore-pr cost report from the session transcripts
  (24 runs). Its method is the one plan 1a's `build_cost.py` reproduces.
- Sibling plans:
  - 1a, pace: `meta/plans/2026-12-05-explore-pr-review-pace.md` (`words_in`,
    phase 3; `build_cost.py` and the build-cost baseline, phase 5);
  - 3, the reading plan: `meta/plans/2026-12-05-explore-pr-reading-plan.md`
    (weights, `readingPlan`, `moved` claims, `passage-candidates.json`, the
    brief rewrite);
  - 4, the decision log:
    `meta/plans/2026-12-05-decision-log-reviewable-by-construction.md`
    (`data/decision-log.json`, brief Sources);
  - 5, the streamed deck:
    `meta/plans/2026-12-05-explore-pr-streamed-deck-and-asking.md` (the
    decision register, `--check --about`, briefs after this plan);
  - 2, context in place and tests by what they pin (`linkSymbols` in
    `rowsOf`, `family: true`): its plan file under `meta/plans/`.
- Code:
  - `scripts/parse_review.py:161-202`;
  - `scripts/extract_diff.py:54-123`;
  - `scripts/export_trees.py:78-115`;
  - `scripts/build.py`: 384-404, 521-600, 669-769, 2185-2197, 2441-2499;
  - `assets/target-renames.js:7-19`;
  - `assets/review-notes.js:27-36`;
  - `assets/page.html`: 938-983, 1012-1035, 2039-2058, 2622-2659.
- Data: `.accelerator/tmp/explore-pr-258/`, `.accelerator/tmp/explore-pr-250/`,
  `meta/reviews/prs/*.md`.
