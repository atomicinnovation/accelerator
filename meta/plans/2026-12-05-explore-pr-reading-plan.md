---
type: "plan"
id: "2026-12-05-explore-pr-reading-plan"
title: "explore-pr Reading Plan Over Every Changed Line Implementation Plan"
date: "2026-12-05T08:05:42+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
derived_from: ["codebase-research:2026-12-04-explore-pr-review-deck-effectiveness"]
relates_to: ["plan:2026-12-05-explore-pr-review-pace"]
tags: ["explore-pr", "skills", "review", "reading-plan", "bulk-regions"]
revision: "b7de4d7412e44ab8a4d42f5ea0ff0ce24665e491"
repository: "accelerator"
last_updated: "2026-12-05T19:00:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# explore-pr Reading Plan Over Every Changed Line Implementation Plan

## Overview

The reviewer this deck serves reads every finding, decision, invariant and
every changed line. Today's deck guides about 15% of those lines. On #258,
81 stops cover 2,624 of 17,496 added lines. Tests (46%) and `meta/` records
(34%) get one chapter and a sentence per file. The other ~14,000 lines are
read cold at the end, in tree order. On #250 they were confirmed in bulk on
trust: nine file verdicts in one millisecond, then a seven-minute sweep. A
stop is an excerpt, so the reviewer sees it through a keyhole.

This plan covers proposals 7 and 9 of the research. It does four things:

1. It gives every changed line exactly one owner, a **passage**, in a
   reading order. The build checks that every line is placed and that no
   line is placed twice.
2. It weights each passage by its stakes:
   - **essential** passages get today's full treatment;
   - **supporting** passages get one line;
   - **routine** passages get no note;
   - **bulk** passages are confirmed on a claim.
3. It shows passages as notes in the margin of whole files. The tour and All
   files become two views of one plan.
4. It turns bulk confirmation into **verified bulk regions**. A region is
   confirmed with one verdict, on a claim the build checks:
   - a record reviewed in an earlier phase;
   - a generated snapshot;
   - a fixture loaded by tests;
   - a block moved unchanged;
   - a decision-log entry a decision adopts.

Existing decks keep building with exit 0, and every verdict keyed by a stop
id carries over to its passage.

### Decisions agreed with the user

| Decision | Agreed |
|---|---|
| Records under `meta/` | Every line is placed. A record with an approving review in the PR is a `reviewed-record` bulk passage covering the lines changed no later, in the PR's commit order, than the last commit that changes the review. Later lines are left to read. A record with no review is read as passages with one-line notes |
| Tests | Each chapter has a production part, then a tests part headed "Tests that pin it". Every test passage carries `pins`. A test passage may sit straight after the passage that carries what it pins |
| Authoring | A deterministic `scripts/passages.py` proposes candidates. The passes refine them, and the build checks the result |
| Verdicts | `passage:<id>` for every passage, migrated from `stop:<id>` through `targetRenames`. Every passage takes a control, compact on lighter weights. The tour gains `j`/`k` and `r` |
| Weights | `essential \| supporting \| routine \| bulk`. `routine` is the user's addition: it carries no note |
| Decision log | A fifth claim kind, `decision-log`, over the `## Decision Log` section of a plan document. It composes with `reviewed-record` on the same file |
| Phasing | Six phases in the order below, each mergeable on its own |

## Current State Analysis

All paths in this plan are relative to `.claude/skills/explore-pr/`. `P`
means `assets/page.html` and `B` means `scripts/build.py`.

- **A diff.json hunk is the whole file.** `extract_diff.py` keeps every
  source file whole (`WHOLE_FILE` context, `scripts/extract_diff.py:19,93`).
  So each of #258's 108 files has exactly one hunk.
  - The unit to assign is the changed line.
  - #258 has 727 runs of changed rows. Merged across gaps of up to eight
    unchanged lines, these come to 344 candidate passages; across gaps of
    20, to 243. #250 has 362 runs, which come to 181 and 138.
  - #258 has 35 runs that only remove lines; #250 has 29.
- **Stops claim one side only.** A stop claims `start`–`end` on its `side`
  (`assets/review-coverage.js:19-33`). Removed rows inside it are never
  claimed, and three pairs of #258's stops overlap.
- **Stops run through the whole skill.**
  - In B: `REQUIRED`/`OPTIONAL` (B:152-174), `well_formed_chapter` (B:282),
    `stop_warnings` (B:966), `stop_anchorage`/`anchored_items`/`reanchor`
    (B:1025-1184), `finding_references` (B:1359), `stop_ids`, `carried_ids`,
    `unknown_carriers` and `evidence_warnings` (B:1619-1773),
    `stops_named_in` (B:2091), `readiness_warnings` (B:2243), the
    duplicate-id check in `check` (B:2282) and `main`'s summary (B:2492).
  - In P: `index()` (P:1015-1040), `stopStrip`/`repaintStopStrips`
    (P:1574-1590), `stopLink` (P:1728), `vTour`/`vChapter` (P:1952-2012),
    `pathFacts` (P:2262-2281), `annotationsFor` (P:2614-2621) and the
    extension `api()` (P:3423).
  - In the models: `stop-evidence.js`, `stop-terms.js`,
    `prose-references.js:38-47`, `review-coverage.js:21-24`,
    `verdict-marks.js` (`LINKED.stop`) and `review-notes.js:12`.
- **The rename machinery exists.**
  - `TargetRenames.pending` copies a record's status, note, `head` and
    `claimed` once to a new target, leaving the old record ignored
    (`assets/target-renames.js:7-19`).
  - The page applies it on every load (`carryOverRenames`, P:691-696).
  - The build already supplies renames for retired observation ids
    (`findings_register`, B:753-769, read at B:571).
  - Two gaps: it copies the record's old `kind`, and `rechecks.json` names
    targets directly (`rechecks_in`, B:500).
- **All files already draws whole files with notes inline.** `filePane`
  draws a file whole, folds unchanged runs of more than three lines
  (`data-unfold`), and puts stop, ledger and finding notes after their last
  line as `tr.anno` rows (P:2614-2659). The tour draws each stop as a
  `codeSlice` excerpt (P:984-994, P:1985).
- **Line marks work wherever a row is drawn.** A changed row is
  `tr[data-lk][data-lp]`. Clicking or shift-clicking a line number marks it,
  and `refreshLineMarks` styles every such row on the page (P:1136-1190).
  Rows drawn in the tour would take marks with no new code.
- **Records state whether they were reviewed.** #258 ships
  `meta/reviews/plans/2026-11-21-PP-891-…-review-1.md`, whose frontmatter
  holds `target: "plan:2026-11-21-PP-891-…"`, `status: "complete"`,
  `verdict: "APPROVE"` and `last_updated: "2026-11-22T01:23:52+00:00"`.
  - The plan itself was updated on 23 Nov.
  - **Dates cannot order a record against its review.** #258's plan and
    its review land in one commit, two minutes after the review's
    `last_updated`. A rule comparing dates covers none of the plan's 2,458
    lines; ordering by commit covers 2,019 and leaves the 439 changed by
    later commits to read. The claim therefore orders by the PR's commits
    and never compares timestamps, and a record changed in the commit that
    carries its review is taken as the version reviewed.
  - The work item is `type: "work-item"`, `id: "PP-891"`. It was reviewed on
    20 Nov and then changed by +653/−166 in the PR.
  - `commits.json` holds each commit's `date` and each traced line's `fate`.
    `ReviewCoverage.originsOf` (`review-coverage.js:254-262`) already maps
    each line the whole diff changes to the commit that changed it last.
- **What reading passes cost.** Reading passes are 67% of build spend, and
  turns multiplied by standing context dominate. The research ranks "fewer
  turns per pass" and "not sending tests and records to a reasoning pass"
  as the first levers.
- **How the skill is tested.**
  - The skill sits outside the `mise` task tree. Its suites run with
    pytest and `node --test`.
  - `tests/test_build.py:234-292` registers each page model's node suite in
    `PAGE_MODEL_SUITES` and checks both layouts inline it.
  - `scripts/smoke.js` runs by hand against a built page and folds each
    probe into `report.ok` (smoke.js:1401).
  - `SKILL.md` is at its 360-line cap (`tests/test_documents.py:44`).

## Desired End State

- **Chapters.** Each chapter declares an ordered `passages` list in two
  parts, production then tests. Every changed line of every changed file has
  exactly one owner. A deck that declares `passages` fails its build with a
  warning naming each line in no passage, each line in two, and each file
  no passage names. A deck of stops alone gets one `note:` and still exits
  0.
- **The tour.** A chapter is a sequence of **frames**: a file shown whole,
  folded to the passages being read in it. Each passage sits beside its
  lines as a margin note:
  - an essential passage gets the full fit, why, risk and checks;
  - a supporting passage gets its note;
  - a routine passage gets its number and a control;
  - a bulk passage gets its claim and evidence.

  Keys: `j`/`k` move between passages, `r` reads the current one and moves
  on, and `R` reads the current run of adjacent routine passages.
- **All files** draws the same frames, file by file. Every passage of the
  file appears in file order, with its reading number linking back to the
  tour. Ordering by reading order and a weight facet come from the plan.
- **Bulk passages.** A bulk passage's verdict confirms the lines its claim
  covers. The build checks every claim against the code, the frontmatter,
  the commit dates, `ci.json`, the tests or the decision log. Lines the
  claim does not cover are shown and left to read.
- **Verdicts.** They are recorded under `passage:<id>`. Old `stop:<id>`
  records are copied there once, keeping `head` and `claimed`.
- **Process.** `scripts/passages.py` proposes the candidates, the reading
  passes refine them, and the content model, both briefs, re-running.md and
  `SKILL.md` describe the reading plan.

Verify with the commands under "Verification commands", the smoke check
against the fixture deck and a rebuilt #258, and `mise run check`.

### Key Discoveries

- The tour can reuse All files' rendering of whole files (P:2622-2659), the
  fold control (`data-unfold`) and line marks (P:1136-1190). No margin
  positioning is needed. A frame is a vertical list of **segments**, each a
  note beside a short table of that passage's rows, with fold rows between
  them. The columns stay aligned because every segment's table shares fixed
  line-number widths.
- Head moves need nothing new. Records keep `head` and `claimed`, and
  `standingClaim` (`review-coverage.js:147-152`) already carries a keyed
  claim through the lineage. A head move that adds lines leaves them
  unowned, so the build reports them: placing them is the new step in
  re-running.md.
- `TargetRenames.pending` must give the copied record the kind its new
  target is recorded under (`VerdictMarks.kindRecordedUnder`). Otherwise a
  copied stop record keeps `kind: "stop"`, and `Rechecks.raised`
  (`assets/rechecks.js:15-20`) and Your notes would sort it as an unknown
  kind.
- Plan 1a (`meta/plans/2026-12-05-explore-pr-review-pace.md`) sizes paths
  with `stop_lines(chapter["stops"], …)` and `layer_read` counts lines "no
  stop's `start`–`end` covers". After phase 1 of this plan, chapters hold
  `passages`, not `stops`. Whichever of the two lands second makes both
  read `passages`, and after phase 2, `owns`.
- A decision-log section is appended to a plan *after* the plan's review,
  so `reviewed-record` would leave it all to read. The `decision-log` claim
  owns the section explicitly, ahead of the record's whole-file span, so the
  two compose without double ownership.

## What We're NOT Doing

- No move detection. Plan 1b detects moves; this plan only reads its
  `diff.json` `moves` hints in `passages.py`. A `moved` claim checks itself.
- No word budgets per weight. Plan 1b keys them on `weight`; this build
  checks only that each weight has its fields.
- No grouping of tests by what they pin, and no skeleton-and-cases view.
  Plan 2 owns those and builds on `pins` and the frame extension points.
- No identifier peeks or enclosing-function views. Plan 2 adds them through
  `registerFrameExtra` and `registerPassageExtra`.
- No streaming. Plan 5 uses `explore.json` `pending`, which this plan
  defines.
- No change to the ledger, findings, design article excerpts or By commit.
  Ledger rows and findings keep their own claims and notes, and By commit
  still reads lines through the whole diff.
- No claim over a review document itself, or over the PR's own review that
  `parse_review.py` turns into findings. Those are read as passages.
- No new readiness gate. Passages and regions count through lines read, as
  stops do.
- No exporting unchanged files. A `reviewed-record` claim needs its review
  among the changed files; otherwise the build warns and the record is read.
- No rewrite of existing workspaces under `.accelerator/tmp/`.

## Implementation Approach

- **Order and mergeability.** The phases land in order. Each one leaves
  the page working and every existing deck building with exit 0:
  - Phases 1 and 2 change the model, and the tour looks almost as it does
    today.
  - Phase 3 changes the tour, phase 4 All files, phase 5 adds bulk regions,
    and phase 6 changes the process.
- **Test-first.** Every phase lists its failing tests first:
  - pytest in `tests/` for the build and `passages.py`;
  - a `node:test` suite for each pure page model, in the UMD form of
    `assets/saving.js`, registered in `PAGE_MODEL_SUITES`;
  - a smoke probe folded into `report.ok`.
- **Fixture deck.** `tests/fixtures/plan-deck/` is a small hand-written
  workspace that declares `passages`. It grows phase by phase: essential,
  supporting, routine and test passages, then a bulk passage of each kind.
  A pytest builds it with exit 0, and the smoke check runs against it.
- **Pure logic in models.** The page draws what pure modules compute:
  - the build works out ownership and claims, and emits `owns`, `covers`
    and `toRead`;
  - `assets/reading-frames.js` lays a frame out;
  - the page never re-derives ownership.
- **Code style.** No comments in code. Names follow the review domain:
  passage, weight, frame, segment, owner, claim, covers, to read, pins.
  Lines stay within 80 columns.

### Sections each phase changes (for ordering landings with sibling plans)

| File | Phase | Sections |
|---|---|---|
| `scripts/build.py` | 1 | `REQUIRED`/`OPTIONAL` (`passage`); `OBJECT_LISTS["chapter"]` (`passages`); `VOCABULARY` (`("passages","side")`); `TEXT_LIST_FIELDS` (`pins`); `well_formed_chapter`, `ordered_chapters`; `stop_warnings` → `passage_warnings`; `stop_anchorage` → `passage_anchorage`; `anchored_items`, `reanchor`; `stop_ids` → `passage_ids`; `carried_ids`, `unknown_carriers`, `evidence_warnings`, `stop_evidence_problems` → `passage_evidence_problems`; `own_lines`, `restated`; `finding_references`; `stops_named_in` → `passages_named_in`, `prose_problems`; `readiness_warnings`; `rechecks_in`; `findings_register` caller in `assemble` (stop renames); duplicate ids in `check`; `with_page_models` (renamed model constants); `main` summary. If plan 1a's phase 3 has landed: `stop_lines`/`whole_chapter`/`layer_read` read `passages` |
| `scripts/build.py` | 2 | new section "Reading plan": `WEIGHTS`, `changed_lines`, `owners`, `placement_warnings`, `weight_warnings`, `test_part_warnings`, `numbered`; `VOCABULARY` (`weight`); `assemble` (emits `readingPlan`, `owns`, `number`, `chapter`, `part`); `check`. If plan 1a's phase 3 has landed: `PATH_READS["passage"]`, `CHAPTER_PARTS["tests"]`, and `layer_read` over `owns` |
| `scripts/build.py` | 5 | new section "Bulk regions": `frontmatter_of`, `line_commits`, `CLAIMS` registry, `claim_problems`, `covered_lines`, `moved_lines`, `logged_lines`; `owners` gains whole-file and explicit precedence; `figure_warnings` and `unevidenced` exempt bulk-only chapters; `VOCABULARY` (`("claim","kind")`) |
| `assets/page.html` | 1 | `index()` (`PASSAGE_CHAPTER`, `EVIDENCE`, `TERMS`); `stopStrip`/`repaintStopStrips` → `passageStrip`/`repaintPassageStrips`; `stopLink` → `passageLink`; `linesOf`, `vTour`; `vChapter` stops section (same markup, over passages, `data-passage` on `.stop`); `annotationsFor`; `pathFacts`; `measureStopNotes`; `landOnItem` (retired item addresses); `api()` |
| `assets/page.html` | 2 | `vChapter`: compact branch for supporting and routine passages |
| `assets/page.html` | 3 | `vChapter` "Where it lives in the code" → frames; new `frameHtml`, `segmentHtml`, `marginNoteHtml`, `routineRunHtml`; `after.tour`; `COMMANDS` (tour commands); `window.ExplorePR` (`registerPassageExtra`, `registerFrameExtra`); `api()` (`passages`, `passageAt`, `frameOf`) |
| `assets/page.html` | 4 | `filePane` body (frames by file); `annotationsFor` (stop notes removed; ledger and finding notes kept); `pathFacts`, `fileEntries` (reading order, weights, chapters); `facetUi` |
| `assets/page.html` | 5 | `marginNoteHtml` (bulk card); `toReadHtml` |
| `assets/*.js` | 1 | `stop-evidence.js` → `passage-evidence.js`; `stop-terms.js` → `passage-terms.js`; `prose-references.js`; `review-coverage.js` (`readingClaimsIn`); `verdict-marks.js`; `target-renames.js`; `item-addresses.js`; `review-notes.js` |
| `assets/*.js` | 2 | `review-coverage.js` (keyed claims throughout) |
| `assets/*.js` | 3 | new `reading-frames.js`; `review-keys.js` (tour bindings) |
| `assets/*.js` | 4 | `file-navigator.js` (`weight` facet, chapters as a list) |
| `assets/*.js` | 5 | `review-coverage.js` (bulk and logged claims); `verdict-marks.js` (`bulk`) |
| `reference/content-model.md` | 1 | "Design before lines"; "What a stop says" → "What a passage says"; `chapter-<id>.json` schema; "Anchors"; "Review state" |
| `reference/content-model.md` | 2 | new "The reading plan" (weights, ownership, order, tests part, `pins`, `pending`); "What the build requires"; "Lines read" |
| `reference/content-model.md` | 5 | new "Bulk regions"; "References the build checks" |
| `reference/content-model.md` | 6 | `explore.json` (`generated`); wording |
| `reference/page.md` | 1, 3, 4, 5, 6 | Guided tour and All files rows; bundled-files rows |
| `reference/reading-pass-brief.md`, `design-pass-brief.md` | 1, 6 | phase 1 renames stops; phase 6 rewrites the reading-pass brief around candidates |
| `reference/re-running.md` | 6 | step 3–4: place the lines a head move adds |
| `SKILL.md` | 1, 6 | stop wording (phase 1); steps 4–6 (phase 6); net zero lines |
| `scripts/passages.py` | 6 | new |
| `scripts/smoke.js` | 1–5 | `PASSAGES_PROBE`, `PLACEMENT_PROBE`, `FRAMES_PROBE`, `FILES_PLAN_PROBE`, `REGIONS_PROBE`; the existing probes that read `stops` |
| `examples/chapter-version-claims.json` | 6 | rewritten as passages |

Where this plan and plan 1a touch the same function:

- **`with_page_models`.** Both add or rename constants. These are
  independent lines.
- **`vChapter` and `after.tour`.** Plan 1a hooks its activity tracking
  there, observing `[data-passage]` with a fallback to `.stop[id^="stop-"]`.
  - Phase 1 puts `data-passage` on `.stop`.
  - Phase 3 puts it on `.segment`.
  - Neither phase moves `after.tour` out of the tour route.
- **`filePane`.** Plan 1a's phase 4 hooks `showFile`, not `filePane`, so
  phase 4 of this plan leaves `showFile` alone.
- **Untouched.** This plan does not touch `vOverview`, `renderMeters`, the
  attention map, `vNotes`, `Store` or `render`.

## Interfaces this plan defines

The coordinator holds these as the brief for plans 1b, 2 and 5. They are
restated here as built; the "Changes from the briefed interfaces" note at
the end lists what the plan settled beyond the brief.

### 1. Passage, as a chapter file declares it

```jsonc
"passages": [
  { "id": "engine-p3",
    "file": "cli/research/src/sources/serving.rs",
    "side": "new",
    "start": 120, "end": 160,
    "anchor": "pub fn serve(", "anchorLine": 121,
    "weight": "essential",
    "title": "Hold the slot until the response",
    "carries": ["d-engine-slot"],
    "fit": "…", "why": "…", "risk": "…", "checks": [],
    "focus": [], "figure": {}, "findings": [] },
  { "id": "engine-p4", "file": "cli/research/src/sources/mod.rs",
    "start": 3, "end": 9, "anchor": "pub mod serving;",
    "weight": "supporting",
    "note": "Re-exports the serving port; no logic." },
  { "id": "engine-p5", "file": "cli/research/src/sources/fetch.rs",
    "start": 1, "end": 6, "anchor": "use crate::sources::serving::",
    "weight": "routine" },
  { "id": "engine-p11", "file": "cli/research/tests/service.rs",
    "start": 40, "end": 118,
    "anchor": "fn a_slot_is_released_on_backoff(",
    "weight": "supporting",
    "note": "Six backoff cases; only the delay differs.",
    "pins": ["engine-i2", "ac-4"] }
]
```

- **Ids.** A passage id is `<chapter>-p<n>`, and a bulk passage id is
  `<chapter>-b<n>`. A legacy stop keeps its `<chapter>-s<n>` id.
- **Spans.** A read passage (any weight except `bulk`) has one span in one
  file. `side: "old"` is for removals that sit before no head line the
  author wants to name.

| Weight | The build requires | It warns about |
|---|---|---|
| `essential` | `title`, `why`, `carries` (at least one id): today's stop | everything it warns about on a stop today |
| `supporting` | `note` | a missing `note` |
| `routine` | nothing | a `note` or `carries` ("a routine passage says nothing; make it supporting") |
| `bulk` | `claim`, `spans` | see Bulk regions |

These fields are emitted into `content.json` and are never authored:

```jsonc
{ "number": "3.11", "chapter": "engine", "part": "production",
  "owns": ["new:40-118", "old:52-60"],
  "covers": ["new:40-90"],
  "toRead": ["new:91-118"] }
```

`covers` and `toRead` appear on bulk passages only. A chapter's legacy
`stops` list is read as passages of weight `essential`. Unknown passage
fields are passed through.

### 2. Ownership and order

- **Changed lines.** These are added head lines (`new:n`) and removed base
  lines (`old:o`). A removed line *sits before* the head line that follows
  it in the diff. A removal after the file's last head line sits before
  that last line.
- **Precedence.** A line has three possible levels of owner, and the
  highest level that claims it owns it.
  1. **Explicit**: a `side: "old"` passage's base lines; a `moved` claim's
     `from` base lines; a `decision-log` claim's log section.
  2. **Ranged**: a `side: "new"` passage or a ranged bulk span over s–e owns
     the added lines in s–e and every removed line that sits before a head
     line in s–e.
  3. **Whole file**: a bulk span with no range owns every changed line of
     its file that nothing above owns.

  Two owners at the same level are a warning.
- **Warnings**, for a deck where any chapter declares `passages`:
  - `placement: <path>: new:12-30, old:4 in no passage`
  - `placement: <path>: new:40-44 owned by both engine-p3 and engine-p4`
  - `placement: <path> is named by no passage`, for a binary file or one
    with no changed lines.

  A deck of stops alone gets one note instead: "`N` changed lines in `M`
  files are in no passage; the tour leaves them to All files".
- **Streaming.** For every chapter id listed in `explore.json`
  `"pending": ["<chapter id>"]`, placement warnings about files `files*.json`
  assigns to that chapter become notes.
- **Order.** Chapters follow the manifest order, and passages follow their
  list order. `number` is `<chapter position>.<passage position>`.
- **The tests part.** A **test passage** is in the `tests` layer or has
  `pins`.
  - It must carry `pins`, unless it is `routine`.
  - It sits in the tests part, after the chapter's last production passage.
  - It may sit in the production part only directly after a passage that
    carries one of its pins.
  - `pins` name a declared invariant, decision, abstraction or risk, or
    `ac-<n>` for `criteria.json` entry `n`.

### 3. Bulk regions

```jsonc
{ "id": "records-b1", "weight": "bulk",
  "title": "The plan, as reviewed",
  "note": "Approved in review 1; lines changed since are left to read.",
  "claim": { "kind": "reviewed-record",
             "review": "meta/reviews/plans/2026-11-21-PP-891-…-review-1.md" },
  "spans": [{ "file": "meta/plans/2026-11-21-PP-891-….md" }] }
```

A span is `{ file, side?, start?, end?, anchor? }`. A span with a range
needs an anchor; a span without one is the whole file. Each bulk passage
has exactly one claim. Two claims over one file are two bulk passages with
spans the precedence rules keep disjoint.

| `claim.kind` | Evidence | The build checks | `covers` |
|---|---|---|---|
| `reviewed-record` | `review`: a changed file | The review's frontmatter `target` equals `<type>:<id>` from each span file's frontmatter; `status` is `complete`; `verdict` is `APPROVE`; `data/commits.json` is present | Changed lines whose last commit comes no later, in the PR's commit order, than the last commit that changes the review file |
| `generated` | `generator`; `checkedBy`: `{ "ci": name }` or `{ "test": "path::name" }` | The CI check is in `ci.json` with `status: pass`, or the test resolves and its file names the span file's basename | Every changed line of the spans |
| `fixture` | `loadedBy`: one or more `path::name` | Each test resolves, and its file names the fixture's basename | Every changed line of the spans |
| `moved` | `from`: `"path:start-end"` in base lines; one ranged span, the destination | Compared line by line, ignoring spacing; a warning when fewer than half the lines match | Destination lines and `from` lines that match |
| `decision-log` | none beyond `data/decision-log.json`; one span, the plan file | The plan file holds one `## Decision Log` line; each entry's start line in `decision-log.json` holds `### <id>:` inside that section; entries do not overlap | Changed lines of entries some decision adopts (`logged`) |

- **What is left to read.** `toRead` is `owns` minus `covers`. A bulk
  verdict claims `covers` only, so `toRead` lines are read by line marks or
  a file verdict.
- **Composing on a plan file.**
  - The `decision-log` passage owns the log section explicitly.
  - The `reviewed-record` passage's whole-file span owns the rest.
  - Log entries a decision adopts are covered; other log lines and lines
    changed after the review are left to read.
- **What a decision's verdict reads.** A decision that names `logged` gets
  `logLines` emitted on it. Its verdict (`design:<id>`) reads those lines as
  well, as a claim with `confirms: true`.
- **Move hints.** `diff.json` `moves` from plan 1b sit on the destination
  file's entry:
  `"moves": [{ "start": 40, "end": 92, "from": { "path": "…/fetch.rs", "start": 210, "end": 262 } }]`.
  Only `passages.py` reads them, to propose `moved` candidates.
- **The decision log's file.** From plan 4, this plan assumes
  `data/decision-log.json` has the shape
  `{ "plan": "<path>", "entries": [{ "id": "D3", "start": 2470, "end": 2490, … }] }`,
  with `start`/`end` as head lines of the plan file. Without the file, a
  `decision-log` claim is a warning, and nothing else changes.

### 4. Tests

Plan 2 groups by `pins`: `api.passages().filter(p => p.pins)`. A family of
similar tests should be one passage. Plan 2 may add fields such as `family`
or `cases`, which are passed through. The chapter's `tests` list stays as a
reference list.

### 5. Page extension points

- **Markup:**
  - a frame is `<section class="frame" data-frame-file="<path>">`;
  - a segment is `<div class="segment" data-passage="<id>">`, holding
    `.margin-note` and `.code`;
  - code rows are `tr[data-lp][data-lk]`, with `data-n` and `data-o`;
  - a fold is `tr.gap button[data-unfold="i-j"]`;
  - a run of lines owned by a passage of another frame is
    `tr.gap[data-elsewhere="<id>"]`.
- **`ExplorePR.registerPassageExtra({ id, render(passage, api), mount?(element, passage, api) })`**
  draws below the control in every margin note, in both views.
- **`ExplorePR.registerFrameExtra({ id, render(frame, api) })`** draws in
  the frame head.
- **The API:**
  - `api.passages()` returns the plan in reading order;
  - `api.passageAt(path, side, line)` returns the owning passage or `null`;
  - `api.frameOf(id)` returns `{ file, passages }`.
- **Navigation:** addresses are `#tour-<chapter>/passage-<id>`, and an old
  `stop-<id>` item opens `passage-<id>`. Tour keys:
  - `j`/`k` move to the next or previous passage;
  - `r` reads the current passage and moves on;
  - `R` reads the current routine run and moves on.

### 6. Verdicts and coverage

- **Targets.** Every passage's verdict is recorded under `passage:<id>`:
  - kind `passage`: Read / Question / Issue (`ok`, `question`, `issue`);
  - kind `bulk`: Confirmed / Question / Issue.
- **Records.** They carry `claimed` (owned lines for a read passage,
  covered lines for a bulk one) and `head`, as stops' records do.
- **Claims.** `ReviewCoverage.readingClaimsIn` gives one claim per path per
  passage: `{ path, keys, by: { target, label, confirms? } }`, with
  `confirms: true` on every bulk claim and every logged-decision claim.
- **Migration.** `targetRenames` maps `stop:<id>` to `passage:<id>`, and a
  copied record takes the kind its new target is recorded under.
  `rechecks.json` targets are rewritten from `stop:` to `passage:` when the
  build reads them.
- **Plan 1a.** `PATH_READS["passage"]` and `CHAPTER_PARTS["tests"]` are
  registered in plan 1a's path sizing.

---

## Phase 1: Stops become passages

### Overview

This is a rename through the model, the build, the page models and the
documents. The tour renders as it does today. Every stop is an essential
passage, verdicts move to `passage:<id>`, and nothing about lines read
changes.

### Failing tests first

#### 1. `tests/test_passages.py` (new)

Use the workspace helpers of `tests/test_stops.py`. Tests:

- `a chapter of stops is read as essential passages with the same ids`: a
  chapter file with `stops: [STOP]` assembles to `chapter["passages"] ==
  [dict(STOP, weight="essential")]`, and `"stops"` is not in the chapter.
- `a chapter's passages keep their order`.
- `a chapter with both stops and passages is reported`: the warning
  `chapter c: write its stops as passages; stops left out`.
- `a passage without a weight is essential`.
- `every stop verdict is renamed to its passage`:
  `model["targetRenames"]["stop:c-s1"] == "passage:c-s1"`, and
  `passage:c-s1` itself is not renamed.
- `a recheck of a stop is a recheck of its passage`: a `rechecks.json` entry
  with target `stop:c-s1` is in `model["rechecks"]` as `passage:c-s1`.
- `prose may name a passage by its id`: `` `c-p1` `` and `` `c-s1` `` both
  resolve, and `` `c-p9` `` is reported as `names unknown passage c-p9`.
- `a readiness condition may cite a passage`.
- `duplicate passage ids are reported`.

#### 2. Existing pytest suites

- `tests/test_stops.py`, `tests/test_anchors.py` and `tests/test_build.py`
  keep their content, which writes `stops`. Their expected warnings change
  from `stop <id>:` to `passage <id>:`.
- `test_anchors.py` gains `reanchoring moves a passage written as passages`.
- `test_build.py` `PAGE_MODEL_SUITES` and the both-layouts test change
  `stop-terms` to `passage-terms` and `StopTerms` to `PassageTerms`. They
  add `passage-evidence`/`PassageEvidence`, a suite that exists today as
  `stop-evidence.test.js` but is run only through `test_stop_evidence.py`.
  That file is removed.

#### 3. Node suites

- `tests/passage-evidence.test.js`, renamed from `stop-evidence.test.js`:
  `index(content)` reads `chapter.passages`, and `carriedBy`, `shownAt` and
  `introducedAt` take passages.
- `tests/passage-terms.test.js`, renamed from `stop-terms.test.js`: terms are
  indexed for essential passages only. A supporting passage whose code names
  a term shows no term.
- `tests/review-coverage.test.js`: `readingClaimsIn` reads
  `chapter.passages`. A claim is
  `{ target: 'passage:c-s1', label: 'Passage 1.1' }`. Content with only
  `stops` gives no claims, since the build always emits `passages`.
- `tests/verdict-marks.test.js`:
  - `targetOf('passage', 'c-s1') === 'passage:c-s1'`;
  - `of('passage:c-s1', { status: 'ok' })` says `Read`;
  - `targetOf('stop', …)` is gone.
- `tests/target-renames.test.js`: `pending` gives the copied record the kind
  its new target is recorded under, so a `stop:` record with `kind: 'stop'`
  arrives at `passage:` with `kind: 'passage'`, keeping `head` and
  `claimed`.
- `tests/item-addresses.test.js`: `current('stop-c-s1') === 'passage-c-s1'`,
  and every other item is returned unchanged.
- `tests/prose-references.test.js`: a passage id links to it as
  `<number> <title>`, else `<number> <note>`, else `<number>`.
- `tests/review-notes.test.js`: the section "Passages" lists `passage`
  records.

### Changes required

#### 1. Build: read passages, rename stops

**File**: `scripts/build.py`

```python
REQUIRED["passage"] = {"id": str}
OPTIONAL["passage"] = {
    "start": int,
    "end": int,
    "anchorLine": int,
    "figure": dict,
}
READ_PASSAGE = {"id": str, "file": str, "start": int, "end": int}
LEGACY_WEIGHT = "essential"


def passages_of(chapter: dict, faults: list[str]) -> list[dict]:
    if "stops" in chapter and "passages" in chapter:
        faults.append(
            f"chapter {chapter['id']}: write its stops as passages; "
            "stops left out"
        )
    written = chapter.get("passages", chapter.get("stops", []))
    where = f"chapter {chapter['id']}"
    return [
        {"weight": LEGACY_WEIGHT, **passage}
        for passage in well_formed("passage", written, where, faults)
    ]


def stop_renames(chapters: list[dict]) -> dict[str, str]:
    return {
        f"stop:{passage['id']}": f"passage:{passage['id']}"
        for chapter in chapters
        for passage in chapter["passages"]
    }
```

- **`well_formed_chapter`** sets `chapter["passages"] =
  passages_of(chapter, faults)`, drops `stops`, and applies
  `well_formed_stop_parts` (renamed `well_formed_passage_parts`) to each
  passage.
- **Required fields.** A read passage must have `file`, `start` and `end`,
  checked with `shape_problem` against `READ_PASSAGE`. In phase 1 every
  passage is a read passage. Phase 5 adds `spans`.
- **Rename the stop functions over `chapter["passages"]`.** Warnings say
  `passage <id>`.
  - `stop_warnings` → `passage_warnings`
  - `stop_anchorage` → `passage_anchorage`
  - `stop_ids` → `passage_ids`
  - `stop_evidence_problems` → `passage_evidence_problems`, applied to
    passages whose weight is `essential`
  - `own_lines`, `restated`
- **`anchored_items` and `reanchor`** iterate passages. `reanchor` rewrites
  whichever list the chapter file holds, `stops` or `passages`.
- **`carried_ids` and `unknown_carriers`** iterate all passages, whatever
  their weight.
- **`passages_named_in`** (was `stops_named_in`) matches
  `` <chapter>-[spb]\d+ ``, and the message reads `names unknown passage`.
- **Other consumers.** `finding_references` and `readiness_warnings` read
  passages, and the duplicate-id check in `check` names `passage`.
- **`rechecks_in`** rewrites a `stop:` prefix to `passage:`.
- **`assemble`** merges `stop_renames(chapters)` into
  `model["targetRenames"]`.
- **`main`** prints `… N passages …`.
- **Model constants.** `STOP_EVIDENCE_MODEL` and `STOP_TERMS_MODEL` become
  `PASSAGE_EVIDENCE_MODEL` and `PASSAGE_TERMS_MODEL`.
- **Plan 1a.** If plan 1a's phase 3 has landed, `stop_lines`,
  `whole_chapter` and `layer_read` read `chapter["passages"]`.

#### 2. Page models

- **`assets/passage-evidence.js`** (renamed from `stop-evidence.js`)
  exports `PassageEvidence.index(content)`. `stopsOf` becomes `passagesOf`.
- **`assets/passage-terms.js`** (renamed from `stop-terms.js`) indexes
  terms for essential passages only.
- **`assets/review-coverage.js` `readingClaimsIn`** iterates
  `chapter.passages`, with
  `by: { target: 'passage:' + p.id, label: 'Passage ' + p.number }`.
  `number` is emitted from phase 2. Until then the label is computed as
  `i + 1 + '.' + (j + 1)`, as today.
- **`assets/verdict-marks.js`.** `KINDS.passage` takes over the labels of
  `KINDS.stop` (`Read`, `Question`, `Issue`), and `KINDS.stop` is removed.
  `LINKED.passage = ['passage', 'passage']`.
- **`assets/target-renames.js`.** The copied record's kind becomes
  `VerdictMarks.kindRecordedUnder(to) || record.kind || 'finding'`.
- **`assets/item-addresses.js`** adds `current(item)`, which maps
  `stop-<id>` to `passage-<id>`.
- **`assets/prose-references.js`** builds `passageLinks` from
  `chapter.passages`.
- **`assets/review-notes.js`** relabels "Tour stops" as "Passages" over
  kind `passage`.

#### 3. Page

**File**: `assets/page.html`

- `index()` builds `PASSAGE_CHAPTER` (was `STOP_CHAPTER`) from
  `ch.passages`, and `EVIDENCE` from `PassageEvidence.index`.
- `stopStrip`, `repaintStopStrips` and `stopLink` become `passageStrip`,
  `repaintPassageStrips` and `passageLink`. The link points at
  `#tour-<chapter>/passage-<id>` and its mark slot at `passage:<id>`.
- `vChapter` iterates `ch.passages` with today's markup. The element is
  `<div class="stop" id="passage-<id>" data-passage="<id>">`, and its
  control is `ctl('passage:' + id, 'passage', …)`.
- `vTour`, `linesOf`, `annotationsFor`, `pathFacts` and `measureStopNotes`
  read passages.
- `landOnItem` tries `ItemAddresses.current(item)` when no element has the
  item's id.
- `api()` keeps its members; `content.chapters[].passages` replaces
  `stops`.

#### 4. Smoke

**File**: `scripts/smoke.js`

- Every probe that selects `.stop`, `stop:` or `chapter.stops` reads
  passages instead: `COVERAGE_PROBE`, `EVIDENCE_PROBE`, `MARKS_PROBE`,
  `HEADS_PROBE` and `REGIVEN_PROBE`.
- A new **`PASSAGES_PROBE`**:
  - seeds a `stop:<first passage id>` record in local storage, reloads, and
    finds the verdict on `passage:<id>` with the same `head` and `claimed`;
  - opens `#tour-<chapter>/stop-<id>` and lands on `passage-<id>`.

#### 5. Documents

- **`reference/content-model.md`:**
  - in "Design before lines", "What a stop says" becomes "What a passage
    says", and every rule applies to essential passages;
  - the `chapter-<id>.json` schema shows `passages` with `weight:
    "essential"` and adds a sentence: `stops` is still read, as essential
    passages;
  - "Anchors" names passages;
  - "Review state" names `passage:<id>` and the copy from `stop:<id>`.
- **`reference/page.md`:** the Guided tour row and the bundled-files rows
  (renamed modules).
- **`reference/reading-pass-brief.md` and `design-pass-brief.md`:** "stop"
  becomes "passage" (`passages`, `<chapter id>-p<n>`, `carriedBy` naming
  passages).
- **`SKILL.md`:** "stop" becomes "passage" at lines 70–77, 278 and 307–311,
  with the line count unchanged.

### Success criteria

#### Automated verification

- [x] `uv run --with pytest python -m pytest -q .claude/skills/explore-pr/tests`
  passes, including `test_passages.py`.
- [x] `node --test .claude/skills/explore-pr/tests/*.test.js` passes.
- [x] `uvx ruff format --check .claude/skills/explore-pr` passes.
- [x] `uvx ruff check .claude/skills/explore-pr` reports nothing in lines
  this phase touches.
- [x] `python3 .claude/skills/explore-pr/scripts/build.py <copy of .accelerator/tmp/explore-pr-258>`
  exits 0, and its warnings and notes equal those of the same build before
  the phase, with `stop` changed to `passage`.
- [x] `node .claude/skills/explore-pr/scripts/smoke.js <copy>/explore-pr-258.html --shots <dir>`
  reports `"ok": true` with `passages` holding.
- [x] `mise run check` passes.

#### Manual verification

- [x] The #258 tour looks as it did before the phase.
- [x] A deck hosted before the phase, republished after it, shows every
  stop verdict on its passage. Its head-move banner counts are unchanged.
  Verified in local storage by `PASSAGES_PROBE` (reload, copy, landing and
  banner count), and hosted on a private scratch artifact seeded with a
  legacy `stop:engine-s4` record: the page created `passage:engine-s4` on
  load, and passage 3.20 "Backoff is slept with the slot held" showed as
  read, with filled marks.

### Implementation notes

- **Build.** `REQUIRED["passage"]` is `{id}`; a read passage's `file`,
  `start` and `end` are checked as `REQUIRED["read passage"]` by
  `names_its_lines`, so a fault still reads `passage <id> has no start`.
  `ESSENTIAL` is the default weight; `essential_passages` feeds
  `passage_evidence_problems` and the `no fit` warning. `written_passages`
  lets `reanchor` rewrite `stops` or `passages`. Rechecks are renamed by
  `naming_its_passage`; `stop_renames` merges into `targetRenames`.
- **Content model unchanged otherwise.** #258's and #250's `content.json`
  equal the pre-phase ones once `stops` is read as `passages` with
  `weight: "essential"` and the stop renames are added. #215 still exits 1
  with the same three warnings.
- **Markup kept.** The `.stop`, `.stop-note`, `.stop-num`, `.stop-figure`
  and `.stop-risk` classes stay; the element is
  `<div class="stop" id="passage-<id>" data-passage="<id>">`, and the
  scroll-margin selector is `[id^="passage-"]`.
- **Wording.** Visible text now says passage: the tour lede and counts, the
  chapter eyebrow and intro sentence, the coverage label (`Passage 1.1`), Your
  notes ("Passages"), the All files lede and gutter badge (`P`, mark kind
  `passage`) and the mentions facet. Against a pre-phase build, the tour's
  chapter shots are pixel-identical apart from the eyebrow and the intro
  sentence. One tile (`tour-contact-2`) is captured 30 px lower after the last
  commit, but matches once shifted, so the capture offset moved, not the
  layout. The source workspace's `shots/` came from an older page (1440 px
  wide, no scrollbar), so they were compared by eye, not by pixel: the
  passages look the same.
- **Deviation: `vOverview` and `totals`.** `totals()` now keys `passages`,
  so two `vOverview` tokens changed: the chapters table header
  ("Passages") and its count, and "Passages read". Plan 1a edits
  `vOverview`; expect a one-line conflict.
- **Deviation: renamed records count once.** The head-move banner counted
  an old `stop:` record and its `passage:` copy, so it doubled. New
  `TargetRenames.current(records, renames)` and the page's
  `currentRecords()` drop records whose target was renamed; `renderBanner`
  and `sinceLastPass` use it. This also stops the same doubling for
  observation and commit renames. The probe fails on the pre-fix page
  (banner said 2, not 1).
- **Smoke.** `PASSAGES_PROBE` seeds a `stop:` record for the last passage of
  the first chapter (so landing is not at the top by chance), reloads at
  `#tour-<chapter>/stop-<id>`, and checks the copy, the landing and the
  banner count. `HEADS_PROBE` and `REGIVEN_PROBE` read no stops, so they
  are unchanged. #258 and #250 both report `"ok": true`.
- **Models.** `PassageTerms` indexes essential passages only.
  `ProseReferences` names a passage `<number> <title>`, else
  `<number> <note>`, else `<number>` (it used the id).
  `ItemAddresses.current` maps `stop-<id>` to `passage-<id>`.
  `VerdictMarks.kindRecordedUnder` is exported; `target-renames.js` now
  requires `verdict-marks.js`.
- **Not done here.** `pins` is not yet in `TEXT_LIST_FIELDS`: nothing in
  phase 1 tests it, so phase 2 adds it with its tests. `re-running.md`,
  `evals/evals.json` and `examples/chapter-version-claims.json` still say
  stops; the table assigns them to phase 6. `tests/fixtures/plan-deck/` is
  not created yet.
- **For phase 2.** `test_page_shell.py` asserts `md(p.note)` is not in the
  page (an essential passage does not narrate). The compact supporting
  branch must relax it.
- **For plan 1a.** `.stop` elements carry `data-passage`; `after.tour` is
  unchanged except `measureStopNotes` → `measurePassageNotes`.
- **Ruff.** The remaining findings are on lines this phase did not touch:
  `CPY001` on every test file (new `test_passages.py` included, matching
  the rest), `ISC004` in `LIBRARIES` and `test_diagrams.py`, and `PLR0917`
  on `standalone`/`hosted`. Four touched concatenations in
  `test_anchors.py` were parenthesised.

---

## Phase 2: Every changed line has one owner

### Overview

The build works out who owns each changed line and checks that the plan is
total and exclusive. It adds the `supporting` and `routine` weights and the
tests part with `pins`, and emits `owns`, `number`, `chapter` and `part`.
Reading claims become the owned lines, so a passage's verdict now reads the
removed lines inside it. In the tour, supporting and routine passages render
compactly in the existing layout.

### Failing tests first

#### 1. `tests/test_reading_plan.py` (new)

This suite builds small diffs with `added(…)` and `modified(…)` helpers in
the manner of `tests/test_lineage.py`.

Ownership:
- `a passage owns the added lines in its span`
- `a passage owns the removed lines that sit before its head lines`: for a
  `-old`/`+new` pair at head line 7, a passage on 7–7 owns `new:7` and
  `old:7`.
- `removed lines after the last head line belong to the passage holding that
  line`
- `an old-side passage owns its base lines ahead of a head-line passage`
- `a line in no passage is reported, grouped into ranges`: `placement:
  src/a.rs: new:6-9, old:4 in no passage`.
- `a line in two passages is reported`
- `a binary file no passage names is reported`
- `a deck of stops alone is noted, not warned`: one `Note`, and the build
  status is 0.
- `lines of a file assigned to a pending chapter are noted, not warned`
- `unchanged lines inside a passage are owned by nothing and cost nothing`

Emitted fields:
- `each passage carries its number, chapter, part and owned lines`

Weights:
- `a weight outside the vocabulary is reported`
- `a supporting passage without a note is reported`
- `a supporting passage needs no why and carries nothing`
- `a routine passage with a note is reported`
- `a decision carried only by a supporting passage counts as carried`

The tests part:
- `a test passage without pins is reported`, where its file is in the
  `tests` layer.
- `a routine test passage needs no pins`
- `pins naming nothing declared are reported`: an unknown id, and `ac-9`
  when `criteria.json` has no entry 9.
- `a test passage before the chapter's production part ends is reported`
- `a test passage may sit straight after a passage carrying what it pins`
- `inline tests are test passages when they carry pins`: a `src/` passage
  with `pins` gets `part: "tests"`.

Plan 1a, run only when `PATH_READS` exists (`pytest.importorskip`-style
guard on the attribute):
- `a path may read one passage`
- `a path may read a chapter's tests part`

#### 2. `tests/review-coverage.test.js`

- `a passage claims the lines it owns, removals included`: a claim built
  from `owns` has `keys` holding `old:7`.
- `claimedLines of a keyed claim lists its ranges`
- `changedSince of a keyed claim counts owned lines rewritten since`
- `coveredElsewhere works for a keyed claim`
- `a passage without owns claims its range, as content built before owns
  did`

#### 3. `tests/fixtures/plan-deck/` (new) and `tests/test_plan_deck.py` (new)

The fixture is a two-chapter workspace that declares `passages`:
- an essential passage and a supporting passage;
- a routine passage on imports;
- a test file with two test passages in the tests part;
- a removal-only change, owned positionally.

Test: `the fixture deck builds with no warning`.

### Changes required

#### 1. The reading plan in the build

**File**: `scripts/build.py`, new section after "Anchors"

```python
WEIGHTS = ("essential", "supporting", "routine", "bulk")
NEEDS = {"essential": (), "supporting": ("note",), "routine": ()}
SAYS_NOTHING = ("note", "carries")
TESTS_LAYER = "tests"
CRITERION = re.compile(r"ac-(\d+)")


@dataclass(frozen=True)
class ChangedLine:
    key: str
    sits_before: int | None


def changed_lines(entry: dict) -> list[ChangedLine]: ...


def owners(
    chapters: list[dict], diff: dict
) -> dict[str, dict[str, list[str]]]: ...


def placement_warnings(
    model: dict, diff: dict, owned: dict, pending: set[str]
) -> list[str]: ...


def weight_warnings(passage: dict) -> list[str]: ...


def test_part_warnings(
    chapter: dict, layers: list[dict], pinnable: set[str]
) -> list[str]: ...


def numbered(chapters: list[dict], owned: dict, layers: list) -> None: ...
```

- **`changed_lines`** walks the hunk rows as `changed_keys` (B:463) does.
  It gives each removed row the head line number of the next row that has
  one, or the file's last head line when none follows.
- **`owners`** maps path to line key to owning passage ids. It assigns
  explicit owners first (`side: "old"`), then ranged ones, and skips keys
  already owned at a higher level. Phase 5 adds the whole-file level.
- **`placement_warnings`** reports keys with no owner and keys with two,
  grouped into ranges by `as_runs` (B:1204). It also reports files with no
  changed lines that no passage names. It returns one `Note` instead when
  `model["readingPlan"]` is false, and a `Note` for each path whose
  `files*.json` chapter is in `explore.json` `pending`.
- **`model["readingPlan"]`** is true when any chapter file declared
  `passages`. `ordered_chapters` records this before normalising.
- **`numbered`** sets `number`, `chapter`, `part` and `owns` on every
  passage. `owns` lists the passage's keys as `side:start-end` strings.
- **Where they run.** `assemble` calls `owners` and `numbered` after
  `findings_register`. `check` adds `placement_warnings`, and
  `weight_warnings` and `test_part_warnings` for each chapter.
- **`VOCABULARY`** gains `("passages", "weight"): WEIGHTS`.
- **`essential` rules.** `passage_evidence_problems` applies to `essential`
  passages only. `carried_ids` counts every passage's `carries`.
- **Plan 1a.** If plan 1a's phase 3 has landed:
  - `PATH_READS["passage"]` sizes one passage, by the words of its prose
    fields and its owned lines;
  - `CHAPTER_PARTS["tests"]` sizes a chapter's tests part;
  - `layer_read` counts the layer's changed lines that `owns` leaves
    unowned.

#### 2. Coverage from owned lines

**File**: `assets/review-coverage.js`

```js
function passageClaims(passage, by) {
  if (!passage.owns) {
    return [{ path: passage.file, side: passage.side || 'new',
      start: passage.start, end: passage.end, by }];
  }
  return [{ path: passage.file, keys: keysOf(passage.owns), by }];
}
```

- `keysOf(lines)` expands `side:start-end` strings into a `Set` of line
  keys.
- `linesClaimedBy`, `claimedLines` and `changedSince` gain the keyed case:
  `claimedLines` returns `asLines` per side from the keys.

#### 3. Compact passages in today's tour

**File**: `assets/page.html`, `vChapter`

- An essential passage keeps today's markup.
- A supporting passage renders `.stop.compact`: its number, its note, its
  carries strip when it carries anything, a compact `ctl`, and its code
  slice.
- A routine passage renders its number, the word "Routine", a compact
  `ctl` and its code slice.
- The chapter card counts passages by weight and the lines they own.

#### 4. Documents

**File**: `reference/content-model.md`

- A new section, "The reading plan", sets out the weights and what each
  needs, the ownership and precedence rule, the order, the tests part,
  `pins` and `pending`.
- "What the build requires" lists the new checks.
- "Lines read" says that a passage reads the lines it owns, removed lines
  included.

### Success criteria

#### Automated verification

- [x] Every command under "Verification commands" passes (with
  `uv run ruff` in place of `uvx ruff`).
- [x] `tests/test_plan_deck.py` builds the fixture deck with exit 0.
- [x] The #258 copy (stops only) builds with exit 0 and one placement note.
- [x] The smoke check against the fixture deck reports `"ok": true` with
  `placement` holding. The probe:
  - gives a verdict on the removal-only passage;
  - finds its removed rows read in All files.

#### Manual verification

- [x] In the fixture deck, a supporting passage reads as one line beside
  its code, and a routine passage as a number and a control.

### Implementation notes

- **Build.** The "Reading plan" section sits before `changed_numbers`.
  `ChangedLine` holds `side`, `number` and `sits_before`, with `key` and
  `head_line` properties; a removal sits before the head line the diff's
  counter has reached, or the file's last head line. `OWNERSHIP_LEVELS =
  (owned_explicitly, owned_by_range)` is where phase 5 adds the whole-file
  level. `line_spans` writes keys as `side:start-end`, head side first.
- **Deviations in signatures.** `ordered_chapters` returns `(chapters,
  reading_plan)`; `model["readingPlan"]` is emitted. `numbered` takes a
  path-to-layer map (`layers_by_path(model["files"])`).
  `test_part_warnings(chapter, pinnable)` reads the emitted `part`, so it
  needs no layers. `placement_warnings` runs in `assemble`, not `check`,
  because it needs `owned` and `explore.json`'s `pending`. `NEEDS` and
  `CRITERION` were not needed: `weight_warnings` checks the supporting note
  directly, and `pinnable_ids` reads `ac-<n>` from each criterion's `n`.
- **Decks of stops alone.** They are exempt from the tests-part checks too:
  #258's test stops would otherwise each warn "pins nothing". A deck with no
  passage at all gets no placement note (no tour to leave lines out of);
  this kept nineteen existing tests that expect no remarks unchanged.
- **"Straight after".** A test passage may follow other test passages after
  the production passage that carries one of its pins; the check walks back
  to the nearest production passage.
- **Messages.** `placement: …` as the plan words them; `owned by each of A,
  B and C` for three or more. Weights: "a supporting passage needs a note;
  say in one line what it shows" and "a routine passage says nothing; make
  it supporting". Tests part: "a test passage pins nothing; name in pins
  what it holds in place", "pins unknown <id>", and "a test passage before
  the chapter's last production passage; …".
- **Page.** `compactPassageHtml(p, number, chapterTitle)` draws supporting
  and routine passages (`.stop.compact`, `data-weight`, `ctl(…, {
  compact: true })`). Numbers come from `p.number`. The tour card shows
  `weightTally(c)` ("5 passages: 1 essential, 3 supporting, 1 routine") and
  `linesOf` counts owned lines, so #258's card and eyebrow line counts fall
  (owned changed lines, not ranges).
- **Deviation: removed rows are shown.** A head-side `codeSlice` now
  includes the removed rows its passage owns (`withRemovalsItOwns`), so a
  verdict never claims a line the reader was not shown. #258's tour now
  shows removals above some passages.
- **Coverage.** `passageClaim` gives a keyed claim from `owns`;
  `linesClaimedBy` and `claimedLines` handle keys; `keysOf` replaces two
  inline copies in `standingClaim` and `orphanedCommitClaims`.
- **Smoke.** `PLACEMENT_PROBE` also checks that every owned row is drawn in
  its passage in the tour (`ownedRowsUnshown`), on every deck. The fixture
  has no `pr.head` (a head would make each build write `data/heads/` into
  the repository), so head-only checks now say so instead of failing:
  `REGIVEN_PROBE` skips, the passages probe's `bannerCountsOnce` is `null`,
  and `filtersPinned` and `hoursFall` are `null` when the file list cannot
  scroll or the hours shown are 0.0. `REFERENCES_PROBE` accepts a passage
  link labelled by its number. #258 still reports `"ok": true` with each
  of these checked.
- **Fixture deck.** `tests/fixtures/plan-deck/`: chapter `disk` (routine
  imports owning a rewritten `use`, an essential passage owning a rewritten
  block, a supporting port, two supporting test passages pinning `disk-i1`
  and `d-port`), chapter `retire` (a supporting passage owning
  `old:4-7` positionally). It builds with no warning and no note.
- **To register when rebased onto plan 1a.** `PATH_READS["passage"]` (one
  passage, by its prose words and owned lines), `CHAPTER_PARTS["tests"]`,
  and `layer_read` counting lines `owns` leaves unowned; with them, the two
  tests "a path may read one passage" and "a path may read a chapter's
  tests part". Not written here, since plan 1a's code is absent.
- **For phase 3.** `p.number`, `p.part` and `p.owns` are on every passage;
  build the owner index from `owns`. `compactPassageHtml` and
  `withRemovalsItOwns` are what frames replace.

---

## Phase 3: The tour reads whole files

### Overview

Each chapter shows its passages as frames of whole files, folded to what is
being read, with the notes in the margin. Supporting and routine passages
sit beside their lines, and essential passages keep their full note. Keys
move through the passages. Routine passages render **compact, not folded**:
their lines are shown, because a routine passage is still read. A run of
adjacent routine passages shares one margin note with one "Read all"
control, and `R` reads the run.

### Failing tests first

#### 1. `tests/reading-frames.test.js` (new)

- `consecutive passages on one file make one frame`
- `a passage on another file starts a new frame`
- `the tests part starts a new frame even on the same file`
- `a frame's segments are its passages in order, folded runs between`: rows
  come from a fixture shaped like `rowsOf`.
- `unchanged lines next to a passage are kept as context up to three
  lines`
- `the rest of the file before and after is folded`
- `lines owned by a passage of another frame fold as elsewhere, naming it`
- `adjacent routine passages in a frame form one run`
- `a supporting passage between two routine ones breaks the run`
- `the next and previous passage follow reading order across frames and
  chapters`
- `passageAt finds the owner of a line key`

#### 2. `tests/review-keys.test.js`

- `on the tour j and k move between passages`
- `on the tour r reads the passage and R reads the routine run`
- `the tour's keys are listed under their own group in help`
- `j on All files still moves to the next file`

#### 3. `scripts/smoke.js`, new `FRAMES_PROBE`

The probe runs against the fixture deck:
- every changed row of a chapter's files sits in exactly one
  `[data-passage]` segment of the tour, or in a fold naming another
  passage;
- each segment has a `.margin-note`;
- `j` brings the next segment below the top bar;
- `r` writes `passage:<id>`, and All files shows its rows read;
- `R` on a routine run writes one record per passage in one gesture;
- unfolding before the first passage shows the file's opening lines;
- at phone width each margin note sits above its code.

### Changes required

#### 1. Frame model

**File**: `assets/reading-frames.js` (new), registered in `with_page_models`
and `PAGE_MODEL_SUITES`

```js
function framesOf(passages) { ... }
function segmentsOf(rows, frame, ownerOf, { context = 3 } = {}) { ... }
function routineRuns(frame) { ... }
function stepFrom(order, id, by) { ... }
function passageAt(owners, path, key) { ... }

const ReadingFrames = {
  framesOf, segmentsOf, routineRuns, stepFrom, passageAt,
};
```

- **Frames.** A frame is
  `{ file, part, passages: [ids], first, last }`.
- **Segments.** A segment is one of these kinds:
  - `{ kind: 'passage', id, first, last }`;
  - `{ kind: 'context', first, last }`;
  - `{ kind: 'fold', first, last }`;
  - `{ kind: 'elsewhere', id, first, last }`.

  `first` and `last` index rows. A passage segment spans from the first to
  the last row it owns or ranges over.
- **The owner index.** `ownerOf(path, key)` reads an index the page builds
  once from every passage's `owns`.

#### 2. The chapter as frames

**File**: `assets/page.html`

- **`vChapter`.** "Where it lives in the code" becomes "Reading". It shows
  `ReadingFrames.framesOf(ch.passages)` drawn by `frameHtml`, with a
  heading "Tests that pin it" before the first frame of the tests part.
- **`frameHtml(frame, view)`** draws
  `<section class="frame" data-frame-file>`:
  - a head with the path, risk chip, `+add −del`, a coverage bar
    (`data-coverage-of`), a link to All files, and the frame extras;
  - then `segmentHtml` for each segment.
- **`segmentHtml`** draws
  `<div class="segment" data-passage><div class="margin-note">…</div><div class="code"><table>…</table></div></div>`.
  - Rows are drawn by `rowHtml` with `lineAttrs`, so line marks and
    `refreshLineMarks` work unchanged.
  - A fold is a `tr.gap` with a `data-unfold` button.
  - An elsewhere run is a `tr.gap[data-elsewhere]` naming the passage and
    linking to it.
- **`marginNoteHtml(passage, view)`.**
  - **essential**: today's `.stop-note` content, with a full-width figure
    above the segment when `spansTheRow`.
  - **supporting**: the number, the note, the carries strip and a compact
    control.
  - **routine**: drawn by `routineRunHtml` once per run: the numbers, "N
    routine passages · M lines", one compact control per passage, and a
    "Read all" button.

  Each passage extra draws below the control.
- **`after.tour`** fills pending code once the diff loads, as
  `fillPendingSlices` does today: a frame drawn before the diff arrives
  holds `data-pending-frame`. It then measures the notes.
- **Keyboard.** `COMMANDS` gains `next-passage`, `previous-passage`,
  `read-passage` and `read-routine-run`. The current passage is outlined.
  `read-routine-run` gives every passage of the run `ok` in one
  `Store.putMany`, under one undo entry.
- **The extension API.** `window.ExplorePR` gains `registerPassageExtra`
  and `registerFrameExtra`. `api()` gains `passages`, `passageAt` and
  `frameOf`.

**File**: `assets/review-keys.js`: a `TOUR = ['tour']` route list, and
bindings `j`, `k`, `r`, `R` and `?` for it under the group "Reading the
plan".

#### 3. Documents

- **`reference/page.md`:** the Guided tour row describes frames, margin
  notes, folds, routine runs and the tour keys; a bundled-files row for
  `reading-frames.js`.
- **`reference/content-model.md`, "The reading plan":** one paragraph on
  how each weight is shown.

### Success criteria

#### Automated verification

- [x] Every command under "Verification commands" passes, including
  `reading-frames.test.js` through `PAGE_MODEL_SUITES` (with `uv run ruff`
  in place of `uvx ruff`).
- [x] The smoke check against the fixture deck reports `"ok": true` with
  `frames` holding.
- [x] The smoke check against the #258 copy (stops only) reports
  `"ok": true`. Its essential passages render as frames of their own lines.

#### Manual verification

- [x] In the fixture deck, reading a chapter from top to bottom never needs
  a file opened elsewhere, and every line of each file is reachable by
  unfolding.
- [x] A run of three routine import passages reads as one quiet block, and
  `R` reads it.
- [x] At phone width the notes sit above their lines, and nothing scrolls
  sideways.

### Implementation notes

- **Model.** `assets/reading-frames.js` exports `framesOf`,
  `testsPartFrom`, `segmentsOf`, `routineRuns`, `stepFrom`, `ownersOf`,
  `passageAt` and `keyOf`.
  - A frame is `{ file, part, passages: [ids], first, last }`, where
    `first` and `last` are the positions of its passages in the list
    given (the chapter's). This is also what `api.frameOf(id)` and a
    frame extra's `render(frame, api)` receive.
  - A frame also breaks when a passage reads back up its file, so a
    frame's segments are always in file order.
  - Deviation: `segmentsOf(rows, framePassages, ownerOf, { context })`
    and `routineRuns(framePassages)` take the frame's passage objects,
    since ranges and weights are not on the frame. `ownerOf(key)` is
    bound to the file.
  - Context is unchanged lines only, three either side of a passage. A
    stretch of one unchanged line is shown rather than folded; a lone
    changed line in no passage is folded. Unchanged lines between two
    rows read elsewhere join that elsewhere run.
  - `testsPartFrom(frames)` is the first frame of the trailing run of
    tests-part frames, so a test passage sitting straight after what it
    pins is not put under the heading.
- **Page.** `readingHtml`, `frameHtml`, `frameSegmentsHtml`,
  `segmentHtml`, `segmentRowsHtml`, `gapRowHtml`, `marginNoteHtml`
  (`essentialNoteHtml`, `supportingNoteHtml`, `routineNoteHtml`),
  `routineRunHtml`, `passageControl` and `fillPendingFrames`.
  `compactPassageHtml` and `withRemovalsItOwns`'s use by the tour are
  gone; `codeSlice` stays for the design article and custom views.
  - Markup is as the interface states. A segment also carries
    `id="passage-<id>"` and `data-weight`; non-passage segments between
    passages are drawn as one `.interlude` table.
  - Decision: a routine run gives each passage its own segment and
    `.margin-note` (number, "Routine", compact control, extras), the
    first one led by the run's head ("3 routine passages · 6 lines",
    "Read all"), all inside one `.routine-run`, so plan 1a's observer and
    the extras see every passage.
  - Decision: segment code is not height-capped and `measurePassageNotes`
    is removed; the note is sticky beside the whole passage.
  - The chapter's old "Tests that pin it" reference list is now "Tests
    named here", so the heading names only the tests part.
  - Tour rows carry `lineAttrs`, so they show read and unread edges and
    take line marks; the "Mark N lines below read" link is left out
    inside segments, whose control reads them.
  - Keys: `r` sets Read (it does not toggle) and moves on; `R` reads the
    current routine run through `changeUndoably`, with an Undo toast;
    on a passage that is not routine it says so. With no current passage,
    `j`/`k` take the next or previous segment from the top bar.
  - Passage numbers fall back to `<chapter>.<position>` in `index()`.
  - Extras: an extra that throws draws an error note in place; `mount`
    runs once per drawn element. Registering re-renders an open tour.
- **Smoke.** `FRAMES_PROBE` checks per frame that every changed row is in
  exactly one segment, a fold, or an elsewhere fold owned by the passage
  it names, every chapter with passages draws a frame, and the keys,
  `R`, and unfolding the opening lines. `PHONE_FRAMES_PROBE` checks notes
  above code and no sideways scroll in every chapter at 400 px.
  `LAYOUT_PROBE` now checks a segment's code never scrolls inside and
  never outgrows its note or rows. The probe fails on the pre-phase page.
- **Fixture.** `src/lib.rs` gains three routine passages (a run, with
  folds above and below), and `src/store.rs` is read in two frames (its
  imports, then the port, then the store) so each frame folds the other's
  lines as elsewhere. Still no warning and no note.
- **Screenshots.** Fixture and #258 compared before and after. #258's
  essential passages read as before, each beside its own lines, now with
  the file's head, context and folds around it; unowned lines fold as
  "N lines, M changed in no passage". The phone check was judged on the
  smoke's emulated 400 px viewport; headless Chrome's `--screenshot`
  clips at that width both before and after the phase.
- **For plan 2.** `frameHtml(frame)` redraws a frame; the unfold handler
  serves `.frame [data-unfold]` as well as `#file-code`. `frameExtrasHtml`
  draws inside `.frame-head`.
- **For phase 4.** `frameHtml` takes no view yet; All files still draws
  `filePane`. `segmentRowsHtml` and `gapRowHtml` are ready to reuse.

---

## Phase 4: All files is the plan, file by file

### Overview

All files draws each file as one frame holding every passage of the file,
in file order. Each note is compact and carries its reading number, which
links to the tour. A verdict given here is the same record as one given in
the tour. The navigator orders and filters by the plan.

### Failing tests first

#### 1. `tests/file-navigator.test.js`

- `a weight facet narrows to files holding a passage of that weight`
- `a file in no passage has the weight none`
- `a file whose passages sit in several chapters matches each chapter`
- `grouping by chapter places a file in the chapter of its first passage`

#### 2. `tests/reading-frames.test.js`

- `a file's frame holds every passage of the file in file order`

#### 3. `scripts/smoke.js`, new `FILES_PLAN_PROBE`

The probe runs against the fixture deck:
- the file pane draws every passage of the file once, with its number;
- the number links to `#tour-<chapter>/passage-<id>`;
- `Read` given in All files shows on that passage in the tour;
- sorting by reading order puts the first chapter's first file first.

### Changes required

**File**: `assets/page.html`

- **`filePane`.** The body becomes `frameHtml(ReadingFrames.fileFrame(path,
  passages), 'files')`.
  - Notes are compact for every weight. An essential passage shows its
    title, its `fit` and a link to the tour.
  - Lines that no passage owns (decks of stops alone) render as plain rows,
    as today.
- **`annotationsFor`** no longer emits stop notes. Ledger and finding notes
  stay, as `tr.anno` rows inside the segment that owns their line.
- **`pathFacts` and `fileEntries`.**
  - `readingOrder` is the ordinal of the file's first passage.
  - `weights` lists the weights of the file's passages, or `none` when it
    has none.
  - `chapters` lists the chapters of the file's passages, falling back to
    the `files*.json` chapter.
- **`facetUi`** adds the Weight facet.

**File**: `assets/file-navigator.js`

- `BLANK.weight = []`.
- `VALUES_OF.weight = entry => entry.weights || ['none']`.
- `VALUES_OF.chapter` reads `entry.chapters`.
- `GROUP_KEY.chapter` takes the first chapter.

**File**: `assets/reading-frames.js`: `fileFrame(path, passages)`.

**File**: `reference/page.md`, All files row.

### Success criteria

#### Automated verification

- [x] Every command under "Verification commands" passes (with
  `uv run ruff` in place of `uvx ruff`).
- [x] The smoke check against the fixture deck reports `"ok": true` with
  `filesPlan` and `navigator` holding.
- [x] The smoke check against the #258 copy reports `"ok": true`.

#### Manual verification

- [x] On the fixture deck, reading a file in All files shows the same notes
  and verdicts as the tour, and no line has two notes.

### Implementation notes

- **Model.** `ReadingFrames.fileFrame(path, passages, rows = [])` returns
  `{ file, part: null, passages, first, last }`: `passages` are the file's
  passages in file order (by the first row each ranges over when `rows`
  are given, else by `start`, so an old-side passage sits where its base
  lines are drawn), and `first`/`last` are the reading positions of the
  file's first and last passage in the list given (`-1` when none).
  `segmentsOf` takes a `shown(row, i)` option: rows it names are kept
  visible, with `context` lines around them, outside passages. All files
  passes every changed row, every row a ledger row or finding notes, and
  the rows near a line opened by link, so unowned lines (decks of stops
  alone) render as plain rows, as before.
- **Page.** `frameHtml(frame, view = 'tour')`, `frameSegmentsHtml`,
  `segmentHtml` and `marginNoteHtml` take a view (`TOUR_VIEW`,
  `FILES_VIEW`). In All files the frame is
  `<section class="frame" data-view="files">` inside `#file-code`
  (kept, so the keys, chunks, `n` and probes still find it); its head is
  the path and the frame extras; segments carry `data-passage` but no
  `id`, so tour addresses stay unique; numbers are links
  (`passageNumberHtml`). An essential note there gives its title, `fit`,
  a "Read it in the tour" link and a compact control. The tour's head is
  now `tourFrameHeadHtml`. `filePane`'s head panel is unchanged; only its
  body changed.
- **Notes.** `annotationsFor` now returns `{ badges, after }` for ledger
  rows and findings only (no `P` badge); `segmentRowsHtml` takes it as a
  fifth argument and draws `tr.anno` rows in whichever segment or
  interlude holds the line. Each annotation's content is wrapped in one
  element and its list is sticky within the code column, so a note no
  longer breaks at each inline code span or runs off under the scroll.
- **Navigator.** Entries carry `chapters` (every chapter that reads the
  file, in reading order, falling back to the `files*.json` chapter) and
  `weights` (or none) instead of `chapter`; `readingOrder` is the ordinal
  of the file's first passage, and a file in no passage sorts after its
  `files*.json` chapter's passages. The Weight facet lists the four
  weights and "in no passage". Commit entries carry the same facts.
- **Deviation: unread-run links.** "Mark N lines below read" is left out
  only inside the tour's segments (`.reading .segment`); All files keeps
  it in every table, as before. `COMMITS_PROBE` now counts unread runs per
  table.
- **Layout.** In All files a segment's columns are
  `minmax(13rem, 1fr) minmax(0, 3fr)` (the tour's 5:7 squeezed the code
  beside the navigator); one column below 980 px.
- **Smoke.** `FILES_PLAN_PROBE` (`filesPlan`) opens every file and checks
  each draws exactly its passages, numbered and linked to
  `#tour-<chapter>/passage-<id>`, with no changed row drawn twice; that
  Read given in All files shows pressed on the tour's control; that the
  reading-order sort puts the first passage's file first; and that the
  Weight facet narrows to the files holding that weight. #258 takes about
  three minutes more for it.
- **For plan 1b.** `filePane`'s head is untouched; the body is one
  `frameHtml(…, FILES_VIEW)` call. **For plan 1a.** `showFile` gained one
  `mountPassageExtras` call; nothing else in it moved.

### Integration onto plans 1a and 4

Phases 1–4 were rebased onto `explore-pr-decision-log` (plan 4's PR #283,
on plan 1a's #281) and resolved commit by commit, oldest first.

- **What conflicted.**
  - `build.py`: `check()` keeps `decision_log_warnings` beside the passage
    ids; the imports merge.
  - `page.html`: the Overview's chapter row keeps plan 1a's sign-off cell
    over a passage count, and **Where you are** says "Passages read";
    `renamesOf` and `currentRecords` sit after the `Activity` block;
    `after.tour` fills frames, outlines the current passage and starts
    `PassageWatch`; `api()` keeps `pace`.
  - `smoke.js`: `report.ok` holds every probe of both sides; `mapHolds`
    takes this plan's `hoursFall !== false`.
  - `test_build.py`: plan 1a's model tests stay, and `reading-frames`
    follows plan 1a's suites in `PAGE_MODEL_SUITES`.
  - `SKILL.md` (still 360 lines), `content-model.md` and `page.md` keep
    both sides' sentences; plan 4's `carriedBy` names passages.
- **The rename reaches plans 1a and 4.** `code_read_in` reads passages,
  and `NOT_PROSE` leaves out `weight`, `number`, `part`, `owns` and
  `pins`, which would otherwise count as words. `PACE_PROBE` picks
  `passage:` claims. The tour hook and `ACTIVITY_PROBE` observe
  `[data-passage]` alone: the `.stop[id^="stop-"]` fallback matched
  nothing after phase 1. The profiler names a `passage:` item by its
  title, test-first.
- **Registrations.** `PATH_READS["passage"]` (`passage_read`: the
  passage's prose and owned lines) and `CHAPTER_PARTS["tests"]`
  (`chapter_tests`). `code_read_in` now reads `owns` through
  `CodeSpan.owned`, so a whole chapter is sized by its owned lines and
  `layer:<id>` counts what no passage owns, removals included. Tests:
  "a path may read one passage", "… a chapter's tests part" and "reading
  a layer leaves out the removed lines a passage owns".
- **Reconciled.** `ACTIVITY_PROBE` scrolled the first segment to the top
  and expected it to lead, but a short routine segment is outsized by the
  one below it, so it now holds the chapter's tallest segment.
  `PACE_PROBE` sized claims by `start`/`end`, which keyed claims lack, so
  on #258 it skipped; it now counts and compares claimed lines.
- **Checks.** The skill's suites (517 pytest, 404 node) and both ruff
  checks pass. The fixture deck, a copy of it with a decision log, and a
  #258 copy given path `reads` build with 0 warnings, and smoke reports
  `"ok": true` on all three, with `frames`, `filesPlan`, `placement`,
  `pathTimes`, `activity`, `overview` and the readiness gates holding;
  on #258, `pace` holds too. `mise run check` fails only `deny:check`, on
  the yanked `pin-project-lite` 0.2.17 in `cli/Cargo.lock`, which this
  lane does not touch; every other task it depends on passes.
- **A renamed verdict counts once.** The pace read every record, so after
  a rebuild a `stop:` verdict and its `passage:` copy were two saves, and
  the copy, timed when it was copied, could stretch a sitting. New
  `TargetRenames.asGiven(records, renames)` reads each verdict once, under
  its current target, at the time it was first given: a copy takes its
  original's earlier `updatedAt`, and a renamed record with no copy yet
  (an old export) is read under its new target. The page's pace reads
  `recordsAsGiven()`; the banner and rechecks keep `currentRecords()`.
  `profile_review.js` applies it with `content.targetRenames`, so an old
  export of `stop:` records is sized through the passages' claims.

---

## Phase 5: Verified bulk regions

### Overview

A bulk passage confirms lines on a claim the build checks. It owns its
spans, covers what its claim verifies, and leaves the rest to read. There
are five claim kinds:
- `reviewed-record`
- `generated`
- `fixture`
- `moved`
- `decision-log`

The whole-file level of ownership lets a record's whole-file span compose
with a decision-log section or with read passages on the same file. Bulk
verdicts carry `confirms: true` for plan 1a's pace.

### Failing tests first

#### 1. `tests/test_regions.py` (new)

The fixture records copy the frontmatter shapes of #258.

`reviewed-record`:
- `a record approved by a review in the PR is covered up to the review`:
  with a `commits.json` in which every commit changing the record comes no
  later than the review's commit, `covers == owns`.
- `a record committed with its review is covered`: the record and the
  review change in one commit, dated after the review's `last_updated`,
  as on #258.
- `lines a commit changed after the review are left to read`
- `a review that does not approve is reported`
- `a review whose target names another record is reported`
- `a review that is not a changed file is reported`
- `without commit history the claim is reported, naming the export
  commands`
- `a record that grows after its review leaves the growth to read`

`generated`:
- `a generated file checked by a passing CI check is covered`
- `a failing or missing CI check is reported`
- `a test whose file names the generated file is evidence`

`fixture`:
- `a fixture named by its loading test is covered`
- `a test whose file does not name the fixture is reported`
- `an unknown test is reported`

`moved`:
- `a block moved unchanged covers both sides`
- `a moved block with edits covers the matching lines and leaves the edits
  to read`
- `a block that mostly does not match is reported`
- `a move's base lines are owned ahead of the base file's passages`

`decision-log`:
- `the log section of a plan is owned by its decision-log passage`
- `entries a decision adopts are covered and the others left to read`
- `an entry whose start line is not its heading is reported`
- `a decision-log claim without data/decision-log.json is reported`
- `a reviewed plan and its decision log compose without double ownership`
- `a decision that logs an entry carries its lines`: `logLines` is emitted
  on the decision.

Precedence:
- `a whole-file span yields to a ranged passage on the same file`
- `two whole-file spans on one file are reported`

Chapters:
- `a chapter of bulk passages alone needs no figure and no decision`

Vocabulary:
- `a claim kind outside the vocabulary is reported`

#### 2. Node suites

- `tests/review-coverage.test.js`:
  - `a bulk passage claims its covered lines, one claim per path, with
    confirms`
  - `a decision that logs an entry claims its lines with confirms`
  - `lines left to read are claimed by nothing`
- `tests/verdict-marks.test.js`:
  - `a bulk passage is confirmed under its passage target`;
  - `of` says `Confirmed` for a record whose kind is `bulk`.

#### 3. `scripts/smoke.js`, new `REGIONS_PROBE`

The fixture deck gains one bulk passage of each kind. The probe checks that:
- each bulk passage draws its claim card with evidence links;
- confirming a bulk passage marks its covered rows read and leaves its
  to-read rows unread;
- line-marking a to-read row reads it;
- a `passage:` record of kind `bulk` carries `claimed` equal to `covers`.

### Changes required

#### 1. Claims in the build

**File**: `scripts/build.py`, new section after "Reading plan"

```python
@dataclass(frozen=True)
class Claim:
    explicit: Callable[[dict, dict], dict[str, set[str]]]
    problems: Callable[[dict, "Evidence"], list[str]]
    covered: Callable[[dict, set[str], "Evidence"], set[str]]


@dataclass(frozen=True)
class Evidence:
    diff: dict
    line_commits: dict[str, dict[str, int]]
    ci: dict
    decision_log: dict | None
    decisions: list[dict]


CLAIMS: dict[str, Claim] = {
    "reviewed-record": Claim(...),
    "generated": Claim(...),
    "fixture": Claim(...),
    "moved": Claim(...),
    "decision-log": Claim(...),
}


def frontmatter_of(text: str) -> dict[str, str]: ...
def line_commits(commits: dict) -> dict[str, dict[str, int]]: ...
def review_commit(review: str, commits: dict) -> int | None: ...
def moved_lines(passage: dict, diff: dict) -> tuple[set[str], set[str]]: ...
def log_section(entry: dict) -> tuple[int, int] | None: ...
def logged_lines(decision: dict, log: dict, diff: dict) -> list[str]: ...
```

- **`frontmatter_of`** reads the scalar `key: value` lines between the
  opening and closing `---`.
- **`line_commits`** ports `originsOf`: it maps path to line key to the
  position, in the PR's commit order, of the last commit counted for it.
- **`review_commit`** is the position of the last commit that changes the
  review file. `reviewed-record` covers a record's changed lines whose
  position is at most that. No date is compared.
- **`REQUIRED["bulk passage"]`** is `{"id": str, "claim": dict, "spans":
  list}`, and a span is `{"file": str}`.
- **`passages_of`** accepts a passage with `spans` in place of
  `file`/`start`/`end`.
- **Owners and claims.** `owners` takes whole-file spans at the third level
  and `CLAIMS[kind].explicit` at the first. `assemble` reads `ci.json`,
  `commits.json` and `data/decision-log.json`, and computes `covers` and
  `toRead` for each bulk passage. `check` adds `claim_problems`.
- **Exemptions.** `figure_warnings` and `unevidenced` skip a chapter whose
  passages are all `bulk`.
- **`VOCABULARY`** gains `("claim", "kind"): tuple(CLAIMS)`.
- **Decisions.** Each decision with `logged` gets `logLines` emitted.

#### 2. Coverage

**File**: `assets/review-coverage.js`, `readingClaimsIn`

- A bulk passage yields one claim per path of its `covers`, with
  `by: { target: 'passage:' + id, label: 'Passage ' + number, confirms:
  true }`.
- Each decision with `logLines` yields
  `by: { target: 'design:' + id, label: 'Decision ' + id, confirms: true }`.

**File**: `assets/verdict-marks.js`:
- `KINDS.bulk` is `{ label: 'Bulk region', open: 'Not confirmed', opts:
  [['ok','Confirmed','ok'], ['question','Question','warn'],
  ['issue','Issue','bad']] }`;
- `of` prefers `KINDS[record.kind]` when the record names a known kind.

#### 3. Page

**File**: `assets/page.html`

- **`marginNoteHtml`, for `bulk`:**
  - the title and note;
  - a claim line in words ("Approved in `review-1`, 22 Nov; 31 lines
    changed since"; "Moved unchanged from `fetch.rs:210-262`"; "Checked by
    CI `cargo-public-api`, passed"; "Loaded by `crossref.rs::…`";
    "Decision-log entries adopted by 4 decisions");
  - evidence links, opened with `whereBtn`/`testRef`;
  - the spans with their line counts;
  - a `bulk` control.
- **Layout.** A whole-file span folds its covered rows to one row, "N lines
  covered by the claim · show", and leaves `toRead` rows unfolded with an
  amber edge.

#### 4. Documents

**File**: `reference/content-model.md`

- A new section, "Bulk regions", holds the claim table, the precedence
  levels and the composition on a plan file.
- "References the build checks" lists the claim checks.

### Success criteria

#### Automated verification

- [x] Every command under "Verification commands" passes (with
  `uv run ruff` in place of `uvx ruff`; `mise run check` fails only
  `deny:check`, on the yanked `pin-project-lite` in `cli/Cargo.lock`, which
  this lane does not touch).
- [x] The fixture deck builds with exit 0, and `REGIONS_PROBE` holds.
- [x] With the #258 copy given a records chapter of a `reviewed-record`
  bulk passage over the plan, the build reports the plan's lines changed
  after the commit that carries its review in `toRead`: 2,019 of its
  2,458 changed lines covered and 439 to read. The work item's approving
  review covers 589 of its 819 changed lines, and 230 are left to read.
  (Updated with the user's approval for the commit-order rule; it was
  written for the old date rule.)

#### Manual verification

- [x] On the #258 copy, the plan's claim card is honest about what the
  review did and did not see: a reader can tell in five seconds which lines
  still need reading. Judged clear by the user from the #258 records
  screenshot.
- [x] Confirming the plan region and then marking its to-read lines leaves
  the plan read in full in All files.

### Implementation notes

- **Build.** New section "Bulk regions" after "Reading plan": `Evidence`
  (diff, commits, `ci.json`, the decision log, the declared decisions;
  `line_commits` cached), `Claim(problems, covered, explicit,
  takes_whole_files)` and the `CLAIMS` registry, `frontmatter_of`,
  `line_commits`, `review_commit`, `move_of`/`moved_from`/`matching_lines`,
  `log_section`/`log_lines_held`/`logged_lines`, `claimed_regions` and
  `with_logged_lines`. Ownership levels take a `Changes` (diff and changed
  lines) and yield `(path, key)`: `owned_explicitly` (old-side ranges and a
  claim's explicit lines), `owned_by_range`, `owned_as_a_whole_file`. A
  bulk passage is `weight: "bulk"` with `REQUIRED["bulk passage"]` (`id`,
  `claim`, `spans`); a span is ranged only with both `start` and `end`.
  Ranged spans are anchored and reanchored as `passage <id> span <n>`.
- **Deviation: a bulk passage's `owns`, `covers` and `toRead` are keyed by
  path** (`{"meta/plans/….md": ["new:1-2019"]}`), since it may span several
  files. A read passage's `owns` is still a list. Plan 2, and anything
  reading `p.owns`, must check the weight or use
  `ReadingFrames.legsOf(passage)`, which gives a bulk passage one
  read-passage-shaped leg per file it owns (`file`, `side`, `start`,
  `end`, and that file's `owns`, `covers`, `toRead`).
- **Commit order, not dates.** `reviewed-record` covers owned lines whose
  last commit's position in `commits.json` is at most that of the last
  commit changing the review. On #258 the plan gives 2,019 covered and 439
  to read. The work item has its own approving review in the PR
  (`meta/reviews/work/…-review-1.md`, carried by commit 3 of 83); under the
  same rule it would cover 589 of its 819 changed lines and leave 230 to
  read. The criterion's "needs its changed lines read" was written for the
  date rule; in the scratch copy the work item has no bulk passage, so all
  of it is reported unplaced, to read.
- **Claims that fail** are warnings ending "read the record" or "read its
  lines", and cover nothing. An unknown claim kind is reported only by
  `VOCABULARY[("claim", "kind")]`, and still owns its spans. `fixture`
  asks that some loading test's file names each span file. A `moved`
  claim's half-match threshold is on the destination's range; a move
  within one file covers both of its places.
- **Exemptions.** A chapter of bulk passages alone skips "no figure",
  "no abstractions or decisions" (`design_warnings`, beyond the plan's
  list) and `unevidenced`. A bulk passage whose files are all in `tests`
  sits in the tests part and needs no `pins`.
- **Decision log.** The claim owns the section from the `## Decision Log`
  line to the next `## ` line explicitly, and takes no whole-file lines.
  Each decision whose `logged` names an entry gets `logLines` whenever the
  plan is a changed file, with or without a `decision-log` passage;
  `readingClaimsIn` claims them on `decisionLog.plan` as `design:<id>` with
  `confirms: true`.
- **Path sizing (plan 1a).** `code_read_in` and `passage_read` size a bulk
  passage by `toRead`; `lines_in_chapters`, which `layer:<id>` leaves out,
  uses all it owns. `NOT_PROSE` leaves out `claim`, `spans`, `covers` and
  `toRead`.
- **Page models.** `readingClaimsIn` gives a bulk passage one claim per path
  of `covers`. `standingClaim` reads `claimed` per path when it is recorded
  as `[{ path, lines }]`, which the page records for a bulk passage over
  several files (one file keeps the plain list). `VerdictMarks.KINDS.bulk`;
  `of` prefers the record's own kind, on linked targets only.
  `ReadingFrames` gains `legsOf`, `legOn` and `bulkStretches`, and exports
  `keysOf`.
- **Page.** `READING_CLAIMS_OF[target]` holds every claim of a target
  (`READING_CLAIM` keeps the first, for the pace and the via marks).
  `bulkNoteHtml` draws the card in both views: number, title, a "bulk" chip,
  the claim in words, evidence links, the spans with their line counts and a
  `bulk` control. A later leg says which passage it continues, and only the
  first leg carries `id="passage-<id>"`. `bulkRowsHtml` folds covered rows
  to "N lines covered by the claim · show", dims covered rows kept as
  context, and marks lines to read `to-read`. Every bulk verdict, `r`
  included, is recorded as kind `bulk`.
- **Fixture deck.** A third chapter, `bulk`, holds one passage of each
  kind: a plan with a decision log (its review read as a supporting passage
  in `disk`), an API snapshot checked by CI, a fixture loaded by a new test
  at the end of `tests/store.rs`, and a block moved from `src/clock.rs` to
  `src/time.rs`. The deck gains `commits.json`, `ci.json` and
  `decision-log.json`, and `d-port` adopts `D1`. It builds with 0 warnings
  and one note (`d-retire` is not in the log).
- **Smoke.** `REGIONS_PROBE` (`regions`) checks every bulk passage draws a
  card with a `bulk` control, and an evidence link for record, move and
  fixture claims. It confirms a passage that both covers and leaves lines,
  then checks the record is kind `bulk` with `claimed` equal to `covers`,
  and that All files folds the covered rows. Unfolded, those rows must show
  read and the rest unread, and marking a to-read row must read it.
  `PLACEMENT_PROBE` and `FILES_PLAN_PROBE` read bulk passages leg by leg.
  Smoke reports `"ok": true` on the fixture, the decision-log deck copy, a
  #258 copy with path `reads` (`pace` holding) and the #258 records copy.
- **Manual.** Confirming the #258 plan and marking its 439 lines takes the
  file from 2,019 to 2,458 of 2,458 read; `ReviewCoverage` checked the
  count, and the probe checked the page. The card reads "Approved in
  `…-review-1.md`: 2,019 lines as reviewed, 439 lines changed since the
  review left to read". Whether that card, with dimmed covered rows and
  amber to-read edges, shows a reader in five seconds what to read is the
  user's call. The screenshot is
  `/private/tmp/claude-501/s/585452356443/scratchpad/p5run/tour-records2.png`.
- **Not done.** The card gives no review date, since the build passes none
  to the page. `passages.py` and its use of `moves` stay in phase 6.

---

## Phase 6: The passes write the reading plan

### Overview

A deterministic script proposes every passage and region a pass might
write, with anchors that are already valid. The orchestrator hands each
reading pass its chapters' candidates. The passes order, merge, split,
weight and annotate them. The documents describe the reading plan
end to end, and the example chapter shows it. A head move ends with
`--unplaced` proposing candidates for the lines it added.

### Failing tests first

#### 1. `tests/test_passages_script.py` (new)

Read candidates:
- `changes within eight unchanged lines are one candidate`
- `a candidate's anchor is a line of its span that no other line of the
  file has`
- `a candidate's chapter comes from the file's summary`
- `a candidate in the tests layer is marked as a test candidate`
- `an isolated removal is an old-side candidate`

Region candidates:
- `a changed record with an approving review in the PR is a reviewed-record
  candidate`
- `a non-source file under tests named by a changed test is a fixture
  candidate`
- `a file matching an explore.json generated rule is a generated
  candidate`
- `a moves hint in the diff is a moved candidate`
- `a decision log in data makes a decision-log candidate`

Output:
- `the candidates of a workspace build with no placement warning when
  written as passages`: every candidate written as a passage with the
  weight `supporting` and a stub note gives a plan the build accepts as
  total and exclusive.
- `with --unplaced only lines no passage owns are proposed`

#### 2. `tests/test_documents.py`

- `the content model sets out the reading plan once`: the headings "The
  reading plan" and "Bulk regions" appear only in `content-model.md`.
- `the example chapter builds`: `examples/chapter-version-claims.json`
  passes `well_formed_chapter` with no faults, and declares `passages` of
  at least three weights, including a tests part.

### Changes required

#### 1. Candidate script

**File**: `scripts/passages.py` (new)

```text
Usage: passages.py WORKSPACE [--unplaced] [--gap N]
Writes WORKSPACE/data/passage-candidates.json.
```

```jsonc
{ "chapters": {
    "engine": [
      { "file": "…/serving.rs", "side": "new", "start": 118, "end": 162,
        "anchor": "pub fn serve(", "lines": 41, "test": false }
    ],
    "": [] },
  "regions": [
    { "claim": { "kind": "reviewed-record", "review": "…-review-1.md" },
      "spans": [{ "file": "meta/plans/….md" }], "covers": 2401, "toRead": 57 }
  ] }
```

The script imports the build's `changed_lines`, `owners`, `side_lines`,
`lines_holding`, `frontmatter_of`, `line_commits` and `CLAIMS`, so a
candidate is exactly what the build will accept.

#### 2. Documents and process

- **`reference/reading-pass-brief.md`.** "Choose stops as evidence" becomes
  "Write the reading plan for your chapters". It covers:
  - starting from the candidates;
  - ordering them so the mental model builds;
  - merging and splitting at the code's own boundaries;
  - giving each a weight: essential where a decision or invariant is
    enforced or a high risk lives, supporting by default, routine for
    imports, `mod` lines and formatting;
  - a note for each supporting passage, and the deletion test still
    applying;
  - `pins` on every test passage, and the tests part;
  - accepting or rejecting each region candidate, against the code;
  - running the build's placement check on its own chapters before
    finishing.

  The fields the build requires replace today's "6–12 stops".
- **`reference/design-pass-brief.md`.** `carriedBy` names passages.
- **`reference/content-model.md`.**
  - `explore.json` gains `generated` (`[{ "match", "generator",
    "checkedBy" }]`) and `pending`;
  - "The reading plan" gains how candidates are used.
- **`reference/re-running.md`.**
  - Step 3 runs `passages.py --unplaced` after re-anchoring.
  - Step 4 adds: lines a head move added are in no passage, so place them.
- **`SKILL.md`.** Changed lines net zero:
  - step 4 adds `python3 {skill dir}/scripts/passages.py {workspace}`;
  - step 5's "Assign every changed file to exactly one pass" becomes
    "Every changed line goes to a passage: give each pass its chapters'
    candidates, and a closing records chapter the region candidates";
  - step 6 runs the commit export whenever a `reviewed-record` candidate
    exists.
- **`examples/chapter-version-claims.json`** is rewritten as passages: its
  essential passages are today's stops, alongside supporting, routine and
  test passages with `pins`.
- **`evals/evals.json`.** The expectations that name stops name passages.

### Success criteria

#### Automated verification

- [x] Every command under "Verification commands" passes (with
  `uv run ruff`; `mise run check` passes in full, `deny:check` included).
- [x] `python3 .claude/skills/explore-pr/scripts/passages.py <copy of explore-pr-258>`
  writes candidates whose stub passages build with no placement warning.

#### Manual verification

- [x] Rebuild #258 into a copy of its workspace from candidates, with one
  reading pass on the `engine` chapter and the records chapter written by
  the orchestrator. Then check that:
  - the build exits 0;
  - every line is placed;
  - the reviewer's existing records show on their passages;
  - the tour reads `engine` as whole files;
  - the plan and work item show as `reviewed-record` regions with honest
    to-read lines.
- [ ] Compare the reading pass's turns and tokens for `engine` with the
  #258 build's pass. Record both in the PR description. Compared and
  recorded below; the PR description is the coordinator's to update.

### Implementation notes

- **Phase 5 judgement recorded first.** The claim card is clear, as the
  user judged from the #258 records screenshot, and the work-item criterion
  now reads 589 of 819 covered and 230 to read, as the user approved.
- **`scripts/passages.py`.** It imports the build's `changed_lines`,
  `owners`, `side_lines`, `lines_holding`, `frontmatter_of`, `claim_of`,
  `CLAIMS`' checks and `Evidence`; `tests/conftest.py`'s `script` fixture now
  puts `scripts/` on `sys.path` so it can.
  - Read candidates: changes at most `--gap` (8) unchanged lines apart, in
    diff order. A run of removals alone is old-side, and so is a removal
    that sits before another candidate's added line. The anchor is the
    first line of the span no other line holds (its first 60 characters
    when that piece alone is unique); with none, the span widens to the
    nearest unique line short of its neighbours' lines.
  - Each candidate carries `lines` (changed lines) and `test` (tests layer).
    Chapters come from `files*.json`; before the passes write it, every
    candidate is under `""`.
  - Regions, as bulk passages with `spans`: `reviewed-record` (the latest
    approving review of a changed record), `decision-log`, `generated`
    (`explore.json` rules), `fixture` (a non-source file under tests whose
    basename a changed test names; the test name is the nearest declaration
    above the mention) and `moved` (`diff.json` `moves`, skipped when
    absent). Each reports `covers`, `toRead` and the build's `problems`. A
    region's lines are left out of the read candidates, so the two together
    place every line once.
  - `--unplaced` proposes read candidates for lines no passage owns, and no
    region. It writes the same file, so two passes must not run it at once.
- **Deviation: two placement rules the rebuild needed.**
  - A pending chapter's own remarks are notes: lines its passages share with
    another chapter's, and its tests part. Without this a deck rewritten one
    chapter at a time cannot exit 0, because legacy stops overlap.
  - A read passage whose lines, in diff order, have another passage's lines
    among them is a warning ("reaches across"). The tour draws a passage as
    one stretch, and the engine pass's wide old-side passages lost 75 rows.
- **Deviation: records chapter.** A chapter of bulk passages and passages
  over the `records` layer needs no figure or design items, so the closing
  `records` chapter of regions and one-line notes builds clean.
- **Fixes found by the rebuild.** `framesOf` starts a new frame where the
  plan turns to the other side of a file, since base and head numbers do
  not compare. All files unfolds covered rows near the line it was opened
  at, so a By commit mark shows. `FRAMES_PROBE` probes the routine run it
  found in one frame.
- **Documents.** The reading-pass brief gains "Write the reading plan for
  your chapters", a region-candidates placeholder, the candidates source,
  the build's placement check before finishing, and passage counts in the
  final message. Plan 4's decision-log paragraphs and Sources are kept.
  The design-pass brief names passages in `carriedBy` by weight. SKILL.md
  stays at 360 lines: step 4 writes `explore.json` first, with `generated`
  rules, and ends with `passages.py`; step 5 sends every line to a passage
  and the records to a closing chapter. The content model gains
  "Candidates", `generated`, the crossing warning, pending notes, the
  records exemption, `ReadingFrames.legsOf` for bulk `owns` and
  `--unplaced` after a head move. re-running.md runs `--unplaced` in step 3
  and places the new lines in step 4. Also updated: page.md (a
  `passages.py` row), the example chapter (three essential, one supporting,
  one routine and one test passage pinning `claims-i2`) and the evals.
- **Rebuild of #258** (`.accelerator/tmp/explore-pr-258-plan`). The other
  six chapters stayed as stops and are listed in `pending`. The overview
  comes from the copy with path `reads`. A `generated` rule covers
  `cli/research/tests/fixtures/public-api.txt` (Check architecture). One
  reading pass rewrote `engine`: the twelve stops kept as essential
  passages, plus 1 more essential, 45 supporting, 18 routine and the
  accepted `generated` region. The orchestrator wrote `records`: plan and
  work item as `reviewed-record` regions (2,019 of 2,458 and 589 of 819
  covered) and eight records with one-line notes. The build exits 0 with
  0 warnings. Every engine and records line is placed; 102 notes are the
  pending chapters'. Smoke reports `"ok": true`: the stop verdict lands on
  its passage, frames and regions hold, and engine reads as whole files.
  The fixture deck still builds with 0 warnings, and its smoke is ok.
- **Cost.** The #258 build's pass B (engine and DOI, from scratch, Fable):
  55 turns, 11.8M cache read, 0.38M cache write, 123k output, mean context
  222k, about $34. This engine pass (one chapter, from stops and candidates,
  Opus): 62 turns, 10.0M cache read, 0.25M cache write, 67k output, mean
  context 166k, about $25. With its follow-up split, 68 turns and about $32.
  The two are not like for like: half the chapters, but every line placed.
- **For plans 1b, 2 and 5.** `placement_problems` returns `(problem, ids)`,
  and `placement_warnings` notes any problem that touches a pending
  chapter. `tests_part_warnings` moved from `check` to `assemble`.
  `bulkStretches` takes `shown`. `passages.py` reads plan 1b's `moves`
  when present.
- **Comment audit.** It kept 21 docstrings, each stating a return shape or
  side effect the name does not, and rewrote the one in smoke.js that
  narrated the rename.
- **No heading over nothing.** A chapter draws "Why it exists" and "How it
  works" only for the prose it has, and neither when it has none, as in the
  records chapter. The fixture deck's `bulk` chapter now has neither, and
  smoke visits every chapter, not only those with figures, and fails a
  route with a heading that has nothing under it.

### Ready for PR

- **`mise run`.** The bare default task exits 0 end to end (460 s) on top
  of `explore-pr-decision-log`, and its formatters change nothing. The
  skill suites pass after it: 588 pytest, 424 node, ruff clean. Smoke is
  ok on the fixture deck and on the #258 rebuild.
- **The hosted check passed.** Phase 1's criterion that a hosted deck
  republished keeps its stop verdicts as passage verdicts held on a private
  scratch artifact built from the #258 rebuild in the hosted layout. Seeded
  with a legacy `stop:engine-s4` record, the page created
  `passage:engine-s4` on load, and the user confirmed that passage 3.20
  "Backoff is slept with the slot held" showed as read, with filled marks.

---

## Verification commands

Run these from the repository root.

```bash
uv run --with pytest python -m pytest -q .claude/skills/explore-pr/tests
node --test .claude/skills/explore-pr/tests/*.test.js
uvx ruff format --check .claude/skills/explore-pr
uvx ruff check .claude/skills/explore-pr
python3 .claude/skills/explore-pr/scripts/build.py .claude/skills/explore-pr/tests/fixtures/plan-deck --out <dir>/plan-deck.html
node .claude/skills/explore-pr/scripts/smoke.js <dir>/plan-deck.html --shots <dir>/shots
mise run check
```

`uvx ruff check` reports nothing in lines a phase touches. The smoke check
needs Chrome or Chromium and Node 22. Run it against the fixture deck and
against a copy of `.accelerator/tmp/explore-pr-258`, never the workspace
itself.

## Testing Strategy

### Unit tests

- **Build.** Each rule has its own pytest:
  - ownership and precedence;
  - weights and the tests part;
  - each claim kind's check and coverage;
  - renames and rechecks;
  - the placement note for decks of stops alone.
- **Page models.** Each has a node suite:
  - `review-coverage` (keyed, bulk and logged claims);
  - `reading-frames` (frames, segments, routine runs, stepping);
  - `review-keys` (tour bindings);
  - `file-navigator` (weight facet, chapters);
  - `verdict-marks`, `target-renames`, `item-addresses`,
    `passage-evidence` and `passage-terms`.
- **Edge cases:**
  - a removal at the very end of a file;
  - a deleted file, owned only through old-side passages;
  - a binary file;
  - a passage on unchanged lines only;
  - a moved block within one file;
  - a decision-log entry adopted by two decisions;
  - a record whose review's `last_updated` is earlier than the commit
    that carries both;
  - a pending chapter.

### Integration tests

- The fixture deck builds with exit 0 at every phase, and its smoke probes
  hold.
- The #258 copy (stops only) builds with exit 0 and a placement note
  through phases 1–5.

### Manual testing steps

1. Open the fixture deck. Read chapter 1 with `j` and `r` alone, then open
   All files and check every line of chapter 1's files shows read.
2. Confirm the records region, mark its to-read lines, and check the
   record shows read in full.
3. Seed an old `stop:` verdict in local storage, reload, and find it on
   its passage with "Recorded at …" intact.
4. Move the head in the #258 copy by one commit, rebuild, run
   `passages.py --unplaced`, and check the new lines are proposed.

## Performance Considerations

- **Build.** Ownership is linear in changed lines: #258 has about 23,000
  changed rows. Claims read only their spans' files.
- **Page.** It indexes owners once per content load. Frames draw only the
  open chapter, as today. All files draws one file. A frame folds
  everything outside its passages, so a 2,458-line plan in a records
  chapter draws only its to-read rows and fold rows.
- **Routine runs.** `R` writes a whole run in one `putMany` gesture. Plan
  1a counts a shared timestamp as a bulk gesture, so routine runs read this
  way are not paced. That is honest: they were confirmed with one key.

## Migration Notes

- **Content.** Decks of stops alone keep building with exit 0. Their
  stops are essential passages, and the placement check is one note. A
  deck is held to every-line placement as soon as one chapter declares
  `passages`.
- **Verdicts.** `stop:<id>` records are copied once to `passage:<id>`,
  keeping `status`, `note`, `head` and `claimed`. The copy takes the kind
  `passage`, and the old record stays, ignored. `rechecks.json` targets are
  rewritten when read. Old item addresses (`stop-<id>`) open their passage.
- **Head moves.** Lineage works as before: a passage record from an earlier
  head claims the lines that survive. New lines are unowned until placed,
  which the build reports and `passages.py --unplaced` proposes.
- **Hosted decks.** Republish to the same artifact. The rename runs on the
  first load of the new page.

## Changes from the briefed interfaces

The interfaces above match the brief the coordinator holds. Beyond it, they
settle these points:

- A span with a range needs an anchor. Precedence has three levels
  (explicit, ranged, whole file), so two claims over one file are two bulk
  passages, not one passage with two claims.
- A routine test passage needs no `pins`.
- A decision with `logged` gets `logLines` emitted, and its `design:<id>`
  verdict reads them with `confirms: true`.
- `tr.gap[data-elsewhere="<id>"]` marks lines owned by a passage of another
  frame.
- Tour keys add `R` (read the current routine run).
- The shape of `data/decision-log.json` is assumed (plan 4 to confirm):
  `{ plan, entries: [{ id, start, end }] }`.

## References

- Research: `meta/research/codebase/2026-12-04-explore-pr-review-deck-effectiveness.md`
  (proposals 7 and 9).
- Sibling plan 1a: `meta/plans/2026-12-05-explore-pr-review-pace.md`
  ("Interfaces fixed with plan 3", "Sections each phase changes").
- Prior explore-pr plans: `meta/plans/2026-11-22-explore-pr-file-navigator.md`,
  `meta/plans/2026-11-19-explore-pr-review-deck-restructure.md`.
- Real data: `.accelerator/tmp/explore-pr-258/`,
  `.accelerator/tmp/explore-pr-250/`.
- Patterns to follow:
  - pure UMD page models: `assets/file-navigator.js`, `assets/saving.js`;
  - claim and coverage: `assets/review-coverage.js:19-33`, `:147-160`;
  - whole-file rendering: `assets/page.html:2622-2659`;
  - renames: `assets/target-renames.js:7-19`, `scripts/build.py:753-769`.
