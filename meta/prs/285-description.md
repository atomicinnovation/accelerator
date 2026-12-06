---
type: "pr-description"
id: "285"
title: "Give every changed line one place in the reading order"
date: "2026-12-06T06:53:42+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/285"
pr_number: 285
tags: ["explore-pr", "skills", "review", "reading-plan", "bulk-regions"]
revision: "26f9867a07e86c152265c148e7af65c4fd228ef8"
repository: "accelerator"
last_updated: "2026-12-06T06:53:42+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Give every changed line one place in the reading order

## Summary

An `explore-pr` deck guides only a fraction of a PR's changed lines. On
#258, 81 stops cover 2,624 of 17,496 added lines. The rest, mostly tests
and `meta/` records, are read cold at the end or confirmed in bulk on
trust. This PR implements plan 3, "Reading plan over every changed line".
Every changed line now has exactly one owner, a **passage**, in a reading
order the build checks. Passages are weighted by their stakes and shown as
notes in the margin of whole files. Bulk confirmation becomes **verified
bulk regions**, confirmed on a claim the build checks against the code.

Stacked on #283 (`main` ← #280 ← #275 ← #276 ← #278 ← #281 ← #283 ←
this).

## Changes

- **Stops become passages** (phase 1):
  - A chapter declares `passages`. A deck of `stops` alone still builds
    with exit 0, its stops read as essential passages.
  - Verdicts are recorded under `passage:<id>`. Old `stop:<id>` records are
    copied once through `targetRenames`, keeping `head` and `claimed`, and
    take the kind of their new target. Old `stop-<id>` addresses open their
    passage.
  - A renamed record counts once, in the head-move banner and in the pace
    (`TargetRenames.current`, `TargetRenames.asGiven`).
- **Every changed line has one owner** (phase 2):
  - Passages are weighted `essential`, `supporting`, `routine` or `bulk`.
    A supporting passage needs a one-line note; a routine passage says
    nothing.
  - Each chapter has a production part, then a tests part headed "Tests
    that pin it". Every test passage carries `pins`.
  - Once any chapter declares `passages`, the build warns about each line
    in no passage, each line in two, and each changed file no passage
    names.
- **The tour reads whole files** (phase 3,
  `assets/reading-frames.js`). A chapter is a sequence of frames: a file
  shown whole, folded to the passages read in it, each passage's note
  sticky beside its lines. Tour rows take line marks. New keys: `j`/`k`
  move between passages, `r` reads the current one and moves on, and `R`
  reads a run of adjacent routine passages, with Undo.
- **All files is the plan, file by file** (phase 4). Each file is one frame
  holding every passage of the file in file order. Each passage's reading
  number links to the tour, and a verdict given in either view is the same
  record. The navigator gains a Weight facet and orders by reading order.
- **Verified bulk regions** (phase 5). A bulk passage is confirmed with one
  verdict on a claim the build checks:
  - `reviewed-record`: a record with an approving review in the PR covers
    the lines changed no later, in the PR's commit order, than the last
    commit that changes the review. Later lines are left to read;
  - `generated`: a snapshot an `explore.json` rule names and CI checks;
  - `fixture`: a file a changed test loads;
  - `moved`: a block moved unchanged;
  - `decision-log`: the plan's `## Decision Log` section, composing with
    `reviewed-record` on the same file.

  A claim that fails covers nothing and warns. The page draws a claim card
  with evidence links, folds the covered rows and marks the rest to read.
- **The passes write the reading plan** (phase 6):
  - New `scripts/passages.py` proposes read candidates and region
    candidates using the build's own ownership and claim code, so a
    candidate is exactly what the build accepts. `--unplaced` proposes
    candidates for lines a head move added.
  - The reading-pass brief becomes "Write the reading plan for your
    chapters". `SKILL.md` (still 360 lines), `content-model.md`,
    `re-running.md`, `page.md`, the example chapter and the evals describe
    passages.
- **Integration with #281 and #283.** Plan 1a's path sizing reads passages
  and `owns` (`PATH_READS["passage"]`, `CHAPTER_PARTS["tests"]`), and plan
  4's decisions with `logged` claim their log lines.
- **Tests and probes.** A new fixture deck,
  `tests/fixtures/plan-deck/`, holds passages of every weight and a bulk
  passage of each claim kind. New suites include `test_passages.py`,
  `test_passages_script.py`, `test_reading_plan.py`, `test_regions.py` and
  `reading-frames.test.js`. Smoke gains `PASSAGES_PROBE`,
  `PLACEMENT_PROBE`, `FRAMES_PROBE`, `PHONE_FRAMES_PROBE`,
  `FILES_PLAN_PROBE` and `REGIONS_PROBE`.
- **Plan record**: `meta/plans/2026-12-05-explore-pr-reading-plan.md`
  records each phase, its deviations, the integration and the checks.

## Context

- Plan: `meta/plans/2026-12-05-explore-pr-reading-plan.md` (proposals 7
  and 9 of
  `meta/research/codebase/2026-12-04-explore-pr-review-deck-effectiveness.md`).
- It comes third of the six explore-pr plans in #278 (order 1a, 4, 3, 1b,
  2, 5). Plans 1b, 2 and 5 build on `weight`, `pins`, the frame extension
  points (`registerFrameExtra`, `registerPassageExtra`) and `explore.json`
  `pending`.

### Decisions the user made, recorded in the plan

- **The `routine` weight** is the user's addition: a passage for imports,
  `mod` lines and formatting that carries no note, only a number and a
  control.
- **The commit-order rule for reviewed records.** Dates cannot order a
  record against its review: #258's plan and its review land in one commit,
  so a date rule covers none of its lines. `reviewed-record` therefore
  orders by the PR's commits, never compares timestamps, and treats a
  record changed in the commit that carries its review as the version
  reviewed.
- **The claim card was judged clear** by the user from the #258 records
  screenshot. A reader can tell in five seconds which lines still need
  reading.

## Testing

- [x] **The full `mise run` exits 0** end to end on top of
  `explore-pr-decision-log`, and its formatters change nothing.
- [x] The skill's suites pass: 588 pytest tests
  (`uv run --with pytest python -m pytest -q .claude/skills/explore-pr/tests`)
  and 424 Node tests (`node --test .claude/skills/explore-pr/tests/*.test.js`).
  `uv run ruff check` and `uv run ruff format --check` are clean.
- [x] Smoke reports `"ok": true` on the fixture deck and on the #258
  rebuild.
- [x] **The hosted rename check passed.** A private scratch artifact, built
  from the #258 rebuild in the hosted layout, was seeded with a legacy
  `stop:engine-s4` record. The page created `passage:engine-s4` on load,
  and the user confirmed that passage 3.20 "Backoff is slept with the slot
  held" showed as read, with filled marks.
- [x] **#258 rebuilt from candidates.** One reading pass rewrote the
  `engine` chapter: its twelve stops kept as essential passages, plus 1
  more essential, 45 supporting, 18 routine and an accepted `generated`
  region. The orchestrator wrote a closing `records` chapter. The build
  exits 0 with 0 warnings, every engine and records line is placed, and
  the existing stop verdict lands on its passage.
- [x] **Reviewed-record coverage on #258.** The plan's claim covers 2,019
  of its 2,458 changed lines, leaving 439 to read. The work item's covers
  589 of 819, leaving 230. Confirming the plan region and marking its
  to-read lines leaves the plan read in full in All files.

### Measured cost on #258

| Pass | Scope | Turns | Cost |
|---|---|---|---|
| Old pass B (Fable) | `engine` and DOI chapters, from scratch | 55 | about $34 |
| New engine reading pass (Opus) | `engine` chapter, from stops and candidates, every line placed | 62 | about $25 |

The two are not like for like: the new pass did half the chapters, but
placed every line of them. With its follow-up split, the new pass took 68
turns and about $32. Mean context fell from 222k to 166k.

## Notes for Reviewers

- **Existing decks keep working.** A deck of stops alone builds with exit
  0 and gets one placement note. It is held to every-line placement as soon
  as one chapter declares `passages`. Hosted decks are republished to the
  same artifact, and the rename runs on the first load of the new page.
- **#258's other six chapters are still stops** in the rebuild, listed in
  `pending`; their 102 notes are the pending chapters' own remarks.
- Deviations from the plan, each recorded in its implementation notes:
  - **A bulk passage's `owns`, `covers` and `toRead` are keyed by path**,
    since it may span several files. Code reading `p.owns` must check the
    weight or use `ReadingFrames.legsOf(passage)`.
  - **Removed rows a passage owns are shown with it**, so a verdict never
    claims a line the reader was not shown.
  - **A passage that reaches across another passage's lines warns**: the
    tour draws a passage as one stretch, and such passages lost rows.
  - **A pending chapter's overlaps are notes, not warnings**, so a deck can
    be rewritten one chapter at a time.
  - **A frame breaks where the plan turns to the other side of a file**,
    since base and head line numbers do not compare.
- **Not done.** The claim card gives no review date, since the build passes
  none to the page. Move detection is plan 1b's; `passages.py` reads its
  `moves` hints when present.

https://claude.ai/code/session_01HEhrwTattup35z74DCxH8L
