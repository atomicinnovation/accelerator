---
type: "plan"
id: "2026-12-05-explore-pr-review-pace"
title: "Measure explore-pr Review Pace Implementation Plan"
date: "2026-12-05T07:55:23+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
derived_from: ["codebase-research:2026-12-04-explore-pr-review-deck-effectiveness"]
tags: ["explore-pr", "skills", "review-pace", "instrumentation", "build-cost"]
revision: "91e9707667f7e54241b5323a1afe6cf1ba8bebc4"
repository: "accelerator"
last_updated: "2026-12-05T16:30:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Measure explore-pr Review Pace Implementation Plan

## Overview

The `explore-pr` deck saves a record for every verdict and line mark, with
the lines it read and when. Nothing turns those records into a measure of how
fast review goes. The page's time estimates are guesses: the attention map's
budget uses fixed planning rates, and the overview's path times are written
by the model.

This plan (proposal 5, plus the cheap half of proposal 13 in the research)
does five things:

1. Measures the reviewer's own pace, in lines read per active hour by layer,
   from the saved records. Confirmations given in bulk are kept apart, so
   they never pass for reading.
2. Shows that pace, and the time left at it, where the page already shows
   progress.
3. Times each overview path from the words and code lines it reads. The build
   sizes the path and the page times it.
4. Records which views and items are opened and for how long, privately to
   the owner, and adds a tested profiler. PR #250, profiled with it, becomes
   the baseline that later changes are judged against.
5. Measures what a deck costs to build. A tested `scripts/build_cost.py`
   turns a build session's transcripts into turns, context and dollars per
   pass, and four past builds become its baseline. It moved here from the
   quick-wins plan (1b) so that every plan measuring a build, including plan
   4's pilot, has it first, and so the six explore-pr plans can be
   implemented one at a time, in the order 1a, 4, 3, 1b, 2, 5.

## Current State Analysis

- **Records are overwritten in place.** Each review control writes one
  record per target (`.claude/skills/explore-pr/assets/page.html:640-668`).
  The store keeps only the last `updatedAt` per target. A `lines:<path>`
  record that was saved 18 times keeps its final time alone. The db export
  carries a `version` count, but no history.
- **A bulk verdict is one gesture with one timestamp.** `Store.putMany` stamps
  every record it writes with a single `updatedAt` (`page.html:643`). That is
  how PR #250's nine file verdicts share one millisecond.
- **Records say what they read.** Stops, ledger rows and files carry
  `claimed` (`["new:12-15", …]`) and `where` (`path:start-end`). Line marks
  carry `lines`. Commit and commit-file verdicts carry
  `claimed: [{path, lines}]` (`reference/content-model.md`, "Review state",
  "When the head moves").
- **Progress is shown in three places:**
  - "Where you are" on the Overview (`page.html:1684-1696`).
  - The top bar's meters (`renderMeters`, `page.html:1276-1284`).
  - The attention map's budget. It uses
    `REVIEW_RATE = { high: 200, medium: 400, low: 1000, skim: 5000 }`
    (`page.html:1843-1857`) and says of itself: "The rates are a planning
    device, not a measurement" (`page.html:1873-1881`).
- **Path times are free text.** `overview.json` `paths[]` is
  `{ title, time, body }` (`reference/content-model.md:398-407`), and the page
  shows `time` verbatim (`page.html:1699`). `SKILL.md:275-278` asks for "an
  honest time" and fixes the first path at "half an hour".
- **Layers reach the page without their rules.** The build classifies each
  file into a layer (`scripts/build.py:364-370`, `:428-448`). It passes the
  page only `{id, label}` per layer (`build.py:552`), so the page cannot place
  a path it does not list.
- **The store's limits** (from the db capability's contract):
  - 256 KiB per document and 25,000 documents per artifact;
  - one write at a time per document, and no timer that rewrites unchanged
    values;
  - per-path rules for who may read and write, with the root defaulting to
    read `view`;
  - `quota_exceeded` is permanent.

  Hosted decks today declare
  `{"db": {"rules": [{"path": "", "read": "view", "write": "owner"}]}, "user": {}}`
  (`SKILL.md:318-323`).
- **Saving handles refusals.** `assets/saving.js` retries a write that fails
  with an unknown or transient code, sets aside a write the store will never
  accept, and turns the page read-only when permission is refused. It treats
  `quota_exceeded` as transient. This plan leaves that alone.
- **How the skill is tested.** The skill sits outside the `mise` task tree.
  Its suites run with
  `uv run --with pytest python -m pytest -q .claude/skills/explore-pr/tests`
  and `node --test .claude/skills/explore-pr/tests/*.test.js`.
  `tests/test_build.py:234-260` runs every page model's node suite through
  pytest (`PAGE_MODEL_SUITES`). Formatting and linting run through
  `uvx ruff format --check` and `uvx ruff check` on
  `.claude/skills/explore-pr` (the skill's `ruff.toml` extends the repo's
  `pyproject.toml`). `scripts/smoke.js` runs by hand against a built page.
  `SKILL.md` is at its 360-line cap (`tests/test_documents.py:44`).

## Desired End State

- `assets/review-pace.js` (`ReviewPace`) is a pure model, inlined into every
  build. It works out sittings, gestures, the first time each line was read,
  which lines were read at a measurable pace and which were confirmed in
  bulk, the pace per layer, the hours left, and the minutes a path takes.
- **Where you are** shows:
  - active time and sittings;
  - the reviewer's pace per layer, or "not enough yet";
  - the lines confirmed in bulk, which are not counted in the pace;
  - the lines still to read, with the time they take at the reviewer's pace.

  The Files meter's tooltip and the attention map use the same pace. Where a
  layer has no measured pace, they fall back to the planning rates and say
  so.
- `overview.json` paths list what they read (`reads`). The build checks each
  reference and writes `size`. The page shows each path's time, worked out
  from that size and the reviewer's pace. `time` is gone.
- `assets/review-activity.js` (`ReviewActivity`) folds page events into
  spans of active time on a view or item. A hosted page saves them, for the
  owner only, in an `activity` collection that only the owner can read. A
  standalone page keeps them in local storage. The page shows none of it.
- `scripts/profile_review.js` profiles a deck's exported records, and its
  activity when given, as Markdown or JSON. With activity it adds dwell time
  and "opened but not marked".
- `evals/baselines/pr-250/` holds the #250 records (notes stripped), the
  content the profiler needs, and the generated profile. A golden test keeps
  the three in step.
- `scripts/build_cost.py` reports each pass of a build session: role,
  model, turns, mean and peak context, tokens, dollars, and dollars per
  1,000 changed lines. `evals/baselines/build-cost/baseline.json` holds the
  figures for builds 258-1, 250-1, 250-2 and 264-2.

Verify by running the skill's checks (see "Verification commands"), the smoke
check against a rebuilt deck, and `mise run`.

### Key Discoveries

- **The #250 workspace was rebuilt at a later head.**
  `.accelerator/tmp/explore-pr-250/explore.json` has head `9716de6` and five
  chapters. Every #250 record is at `673863a`, from a seven-chapter deck: its
  stops include `docs-*` and `spawn-contract-*`. Sixteen claimed paths are not
  in the current files list. So:
  - the profiler must place lines from the record itself (`where`, the
    `file:` or `lines:` target, a commit's claimed paths) before it asks the
    content;
  - layers must travel with their match rules so that any path can be
    classified.
- **Measured on #250** (first-read credit; interval since the previous
  line-claiming save; 45-minute sittings):
  - 10,073 lines were first read.
  - At a 3,000 lines/h cutoff, 1,216 of them were read at a measurable pace
    (≈380 lines/h, almost all at stops) and ≈8,860 were confirmed in bulk.
  - At 1,500 lines/h the pace is ≈310 lines/h; at 5,000 it is ≈435.
  - With no cutoff, the pace would read as 1,633 lines/h: bulk marks would
    inflate it fourfold.

  These figures came from a scratch script. The golden profile fixes the
  exact values.
- A gesture's records share `updatedAt` exactly (`page.html:643`). This is a
  deterministic signal, not a heuristic.
- The db and local stores hold the same record shape. The db export the
  ArtifactData tools return is `[{id, data, updatedAt, version}]`. Local
  storage holds `{target: record}` under `explore-pr:<repo>#<n>`
  (`page.html:607-632`).
- Page models follow the UMD pattern of `assets/saving.js`: module exports
  under node, a global in the browser. The build inlines them in
  `with_page_models` (`build.py:2330-2355`).

### Interfaces fixed with plan 3 (reading plan)

- Verdicts become `passage:<id>`. A `passage` takes Read, Question or Issue;
  a `bulk` passage takes Confirmed, Question or Issue. Records keep `claimed`.
  `stop:<id>` records are copied to `passage:<id>` through `targetRenames`.
- Every claim of a bulk passage carries `by.confirms: true` in
  `ReviewCoverage.readingClaimsIn`. Every weight except `bulk` (`essential`,
  `supporting`, `routine`) counts as reading.
- Plan 3 registers `passage:<id>` and `chapter:<id>:tests` in this plan's
  `PATH_READS`.
- The tour's activity hook observes `[data-passage]` segments and reports
  `passage:<id>`. Until plan 3's phase 3 lands, essential passages carry
  `data-passage` on the existing `.stop` element.
- Plan 3 rewrites `vChapter`/`after.tour` and `filePane`. It does not touch
  `vOverview`, `renderMeters`, the attention map or `vNotes`.

## What We're NOT Doing

- No seeded-defect eval PR, and no measure of how many defects a deck
  catches.
- No comparison across decks or builds. The baseline makes that possible
  later.
- Activity is not shown in the page. It is reported by the profiler only.
- No change to how review records are saved. That means:
  - no per-increment history for line marks;
  - no change to how `saving.js` handles `quota_exceeded`;
  - no new fields on review records.
- Dwell time does not refine the page's pace. The page's pace comes from
  records alone.
- The default planning rates are not recalibrated. They move into
  `ReviewPace` unchanged, and the baseline reports the measured pace beside
  them.
- No change to the explore-pr workspaces under `.accelerator/tmp/`.

## Implementation Approach

Every phase is test-first: each one lists its failing tests before its code.
The two new pure models carry the logic, each with a node suite, and the page
only wires them in. One implementation serves both the page and the profiler:
the profiler is a node script that requires the same modules.

Phases land in order 1 → 2 → 3 → 4 → 5, and each can be merged on its own:

- Phase 1 changes nothing the reviewer sees.
- Phase 2 inlines the model.
- Phase 3 depends on Phase 2's inlined model.
- Phase 4 depends only on Phase 1.
- Phase 5 depends on nothing here. It must land before plan 1b, whose
  measured rebuild uses it, and before plan 4's pilot.

### Sections each phase changes (for ordering landings with sibling plans)

| File | Phase | Sections |
|---|---|---|
| `scripts/build.py` | 1 | `assemble`: `model["layers"]` keeps `match` and `fallback` |
| `scripts/build.py` | 2 | `REVIEW_PACE_MODEL` constant; `with_page_models` entry |
| `scripts/build.py` | 3 | new `PATH_READS` registry, `CHAPTER_PARTS`, `sized_paths`, `path_warnings`; called from `assemble` and `check` |
| `scripts/build.py` | 4 | `REVIEW_ACTIVITY_MODEL` constant; `with_page_models` entry |
| `assets/page.html` | 2 | `vOverview` "Where you are"; `renderMeters` tooltip; attention map (`REVIEW_RATE`, `hoursFor`, `hoursLeft`, `vMap` budget sentence, `refreshMap`); `vNotes`/`after.notes` (copy records as JSON); `api()` gains `pace` |
| `assets/page.html` | 3 | `vOverview` "Ways through it" |
| `assets/page.html` | 4 | new `Activity` block after `Store`; hooks in `render`, `showFile`, the commit file selection, `openPeekFrom`, `after.tour`; `Store.init` starts `Activity`; `vNotes` export includes activity |
| `reference/content-model.md` | 3 | § `overview.json` |
| `reference/content-model.md` | 4 | § Review state: new "Activity" paragraph |
| `reference/page.md` | 1, 2, 3, 4, 5 | bundled-files rows; Overview and Attention map rows |
| `reference/re-running.md` | 4 | one step on declaring the `activity` rule |
| `SKILL.md` | 3 | step 8 `paths` bullet (line count unchanged) |
| `SKILL.md` | 4 | step 10 Hosted bullet, and one line in "Reading notes back" (line count unchanged) |
| `scripts/smoke.js` | 2, 3, 4 | `PACE_PROBE`, `PATH_TIMES_PROBE`, `ACTIVITY_PROBE`, each folded into `report` |
| `tests/test_build.py` | 1, 2, 4 | `PAGE_MODEL_SUITES`; both-layouts tests |
| `scripts/build_cost.py` | 5 | new |
| `tests/test_build_cost.py` | 5 | new |
| `evals/baselines/build-cost/` | 5 | new `baseline.json`, `README.md` (plan 1b's measured rebuild later adds `pr-258-rebuild.json`) |

The tour hook in Phase 4 lands against whichever `vChapter` is current when
it lands. It selects `[data-passage]` first and falls back to
`.stop[id^="stop-"]`, so it works before and after plan 3's rewrite.

---

## Phase 1: Pace model, profiler and the #250 baseline

### Overview

Add the pure pace model, a profiler built on it, and the #250 baseline. The
page does not change.

### Failing tests first

#### 1. `tests/review-pace.test.js` (new)

Each test builds records inline. A helper `at(minutes)` returns an ISO
timestamp relative to a fixed start.

- **Recognising the shape of the data:**
  - `a sitting ends where the reviewer stopped saving for more than
    45 minutes`: saves at 0, 10 and 70 minutes make two sittings, with
    10 minutes of active time.
  - `records exported from the store and records kept in the browser read
    the same`: `ReviewPace.recordsOf([{id, data, updatedAt, version}])` and
    `recordsOf({target: record})` yield the same records.
- **Placing and crediting lines:**
  - `a line is read once, by the first verdict that claims it`: a stop
    claims `new:1-40`, then a file verdict claims `new:1-100`; the file is
    credited with 60 lines.
  - `a stop's lines are placed by where it was read, not by the deck it is
    opened in`: a `stop:x` record with `where: "src/a.rs:5-9"` is placed at
    `src/a.rs` even when `claimOf('stop:x')` points elsewhere.
  - `a commit verdict's lines are placed in each file it claims`.
- **Timing the reading:**
  - `the time a verdict took runs from the previous verdict that read lines
    in the same sitting`: a finding triage in between does not restart the
    interval.
  - `the first verdict of a sitting has no measurable time and is counted as
    read but not paced`.
- **Keeping bulk out of the pace:**
  - `verdicts given together in one gesture are confirmed, not paced`: two
    records share one `updatedAt`.
  - `a verdict faster than the bulk cutoff is confirmed, not paced`: 200
    lines in 2 minutes is 6,000 lines/h.
  - `a verdict on a bulk passage is confirmed whatever its pace`: either
    `record.kind === 'bulk'` or `claimOf(target).by.confirms === true`.
- **Reporting the pace:**
  - `pace is reported for a layer only once it has 100 paced lines over
    10 minutes`.
  - `pace is total lines over total hours, not an average of rates`.
  - `the profile says how the pace moves with the bulk cutoff`:
    `sensitivity` holds a row for each of 1,500, 3,000 and 5,000 lines/h and
    for no cutoff.
- **Working out what is left:**
  - `hours left use the reviewer's pace for a layer where there is one, and
    the planning rate for the file's risk where there is not`.
  - `hours left keep inline tests at the low planning rate until the layer
    has a pace`: this preserves today's `hoursFor`.
  - `a path's minutes are its words at 200 a minute, 45 seconds a figure,
    its view minutes, and its lines at the reader's pace or the planning
    rate`.

#### 2. `tests/profile-review.test.js` (new)

Runs `scripts/profile_review.js` with `child_process.spawnSync` on fixtures
it writes to a temporary directory.

- `the profiler prints the review's sittings, its pace by layer and the
  lines confirmed in bulk`
- `the profiler writes the same profile as JSON when asked`
- `the profiler places a path the deck no longer lists by its layer's
  rules`
- `the profiler refuses records it cannot read, naming the file`: exits 2.
- `the #250 baseline profile is what the profiler makes of the #250
  records`: running it on `evals/baselines/pr-250/{content,reviews}.json`
  reproduces `profile.md`, and `profile.json` with `--json`, byte for byte.

#### 3. `tests/test_build.py`

- Add `"review-pace"` and `"profile-review"` to `PAGE_MODEL_SUITES`, so
  pytest runs both node suites.
- `test_layers_reach_the_page_with_the_rules_that_place_a_path`: after
  `assemble`, each layer in `model["layers"]` keeps `match`, and the
  fallback layer keeps `fallback: true`.

### Changes Required

#### 1. Pace model

**File**: `.claude/skills/explore-pr/assets/review-pace.js` (new)

This is a UMD module like `saving.js`. It is not inlined until Phase 2.

```js
(function (root) {
  'use strict';

  const SITTING_GAP_MS = 45 * 60 * 1000;
  const BULK_LINES_PER_HOUR = 3000;
  const MIN_PACED_LINES = 100;
  const MIN_PACED_MINUTES = 10;
  const PROSE_WORDS_PER_MINUTE = 200;
  const SECONDS_PER_FIGURE = 45;
  const PLANNING_RATES = { high: 200, medium: 400, low: 1000, skim: 5000 };
  const SENSITIVITY_CUTOFFS = [1500, 3000, 5000, Infinity];
  const HOUR_MS = 3600 * 1000;
  const CONFIRMING_KINDS = new Set(['bulk']);

  const recordsOf = exported => (Array.isArray(exported)
    ? exported.map(entry => entry.data || entry)
    : Object.values(exported || {})).filter(record => record && record.target && record.updatedAt);

  const SPAN = /^(.*?):(\d+)(?:-(\d+))?$/;
  function pathOf(record, claim) {
    const [prefix, rest] = [record.target.split(':', 1)[0], record.target.slice(record.target.indexOf(':') + 1)];
    if (prefix === 'file' || prefix === 'lines') return rest;
    const placed = SPAN.exec(record.where || '');
    if (placed) return placed[1];
    return claim ? claim.path : null;
  }

  function linesRead(record, claimOf) {
    const claim = claimOf(record.target);
    const keyed = (path, spans) => (spans || []).flatMap(span => expanded(span).map(line => `${path}|${line}`));
    const claimed = record.claimed || [];
    if (claimed.length && typeof claimed[0] === 'object') return claimed.flatMap(each => keyed(each.path, each.lines));
    const path = pathOf(record, claim);
    return path ? keyed(path, claimed.length ? claimed : record.lines) : [];
  }

  function sittings(records, gapMs = SITTING_GAP_MS) { … }
  function gestures(records, { claimOf, layerOf, cutoff = BULK_LINES_PER_HOUR }) { … }
  function profile(records, options) { … }
  function paceByLayer(profiled) { … }
  function hoursLeft(files, shareReadOf, pace) { … }
  function pathMinutes(size, pace) { … }

  const ReviewPace = {
    recordsOf, sittings, gestures, profile, paceByLayer, hoursLeft, pathMinutes,
    SITTING_GAP_MS, BULK_LINES_PER_HOUR, MIN_PACED_LINES, MIN_PACED_MINUTES,
    PROSE_WORDS_PER_MINUTE, SECONDS_PER_FIGURE, PLANNING_RATES, SENSITIVITY_CUTOFFS,
  };
  if (typeof module === 'object' && module.exports) module.exports = ReviewPace;
  else root.ReviewPace = ReviewPace;
})(typeof window !== 'undefined' ? window : globalThis);
```

Rules the functions implement. These are the contract the tests pin.

- **Records.** Only records with `updatedAt` count. Records are sorted by
  `updatedAt`, with `target` breaking ties.
- **Sittings.** A gap between consecutive saves of any kind longer than
  `SITTING_GAP_MS` starts a new sitting. A sitting's active time runs from its
  first save to its last.
- **Gestures.** Records with an identical `updatedAt` form one gesture.
  - Its *new lines* are the keys from `linesRead`, less every key an earlier
    gesture already read.
  - A gesture with no new lines does not time anything, but its save still
    bounds sittings.
- **Interval.** A gesture with new lines takes the time since the previous
  gesture with new lines in the same sitting, or else since the sitting's
  first save. An interval of 0 makes the gesture *untimed*.
- **Reading.** Each gesture with new lines is classified as:
  - **confirmed**, when any of these holds:
    - it holds more than one record;
    - any record's `kind` is in `CONFIRMING_KINDS`;
    - any record's `claimOf(target).by.confirms` is true;
    - its rate, new lines over interval in hours, exceeds `cutoff`;
  - else **untimed**, when its interval is 0;
  - else **paced**.
- **Splitting by layer.** A paced gesture's interval is split across layers
  in proportion to its new lines in each layer.
- **Pace per layer.** Paced lines over paced hours. It is reported only when
  the paced lines reach `MIN_PACED_LINES` and the paced time reaches
  `MIN_PACED_MINUTES`. Otherwise it is `null`.
- **`profile`.** Returns:
  - `sittings: [{from, to, saves, kinds}]`
  - `activeMs`
  - `byLayer: {[layer]: {read, paced, pacedMs, confirmed, untimed, linesPerHour}}`
  - `totals`, with the same fields as `byLayer`
  - `sensitivity: [{cutoff, pacedLines, pacedHours, linesPerHour}]`

  `linesPerHour` here is unrounded. Display rounds it.
- **`hoursLeft(files, shareReadOf, pace)`.**
  - For a file whose layer has a pace: `(add + del) / pace[layer]`.
  - Otherwise, today's `hoursFor`: production inline tests at
    `PLANNING_RATES.low` and the rest at `PLANNING_RATES[risk]`.
  - Each result is multiplied by `1 - shareReadOf(path)`.
- **`pathMinutes(size, pace)`.** The sum of:
  - `words / PROSE_WORDS_PER_MINUTE`
  - `figures * SECONDS_PER_FIGURE / 60`
  - `minutes`
  - for each `{layer, risk, n}` in `lines`: `60 * n / (pace[layer] || PLANNING_RATES[risk] || PLANNING_RATES.skim)`

`claimOf(target)` returns the `ReviewCoverage` reading claim for a target, or
`undefined`. `layerOf(path)` returns a layer id. Both are supplied by the
caller, so the model knows nothing of stops or passages.

#### 2. Layers keep their rules

**File**: `.claude/skills/explore-pr/scripts/build.py`
**Changes**: `assemble` passes each layer's `match` and `fallback` through,
so the page and the profiler can place any path.

```python
        "layers": [
            {
                key: layer[key]
                for key in ("id", "label", "match", "fallback")
                if key in layer
            }
            for layer in layers
        ],
```

The rules are written as regular expressions that both Python and JavaScript
accept (`DEFAULT_LAYERS` and every workspace in `.accelerator/tmp/` already
are).

#### 3. Profiler

**File**: `.claude/skills/explore-pr/scripts/profile_review.js` (new)

```js
#!/usr/bin/env node
'use strict';

const fs = require('node:fs');
const path = require('node:path');
const ReviewPace = require(path.join(__dirname, '..', 'assets', 'review-pace.js'));
const ReviewCoverage = require(path.join(__dirname, '..', 'assets', 'review-coverage.js'));

const USAGE = 'usage: profile_review.js <content.json> <records.json> [--activity <activity.json>] [--json]';

function layerPlacer(content) {
  const known = new Map((content.files || []).map(file => [file.path, file.layer]));
  const ruled = (content.layers || []).filter(layer => !layer.fallback);
  const fallback = (content.layers || []).find(layer => layer.fallback);
  return filePath => known.get(filePath)
    || (ruled.find(layer => (layer.match || []).some(rule => new RegExp(rule).test(filePath))) || {}).id
    || (fallback ? fallback.id : 'unplaced');
}

function claimLookup(content) {
  const claims = ReviewCoverage.readingClaimsIn(content);
  const byTarget = new Map(claims.map(claim => [claim.by.target, claim]));
  return target => byTarget.get(target);
}

function main(argv) { … }

if (require.main === module) process.exit(main(process.argv.slice(2)));
module.exports = { layerPlacer, claimLookup, markdownOf: profile => '…' };
```

The Markdown has these sections, in order:

1. **Summary:** records, sittings, active time, lines first read, paced,
   confirmed, untimed.
2. **Sittings:** a table of start, end, duration, saves and the main kinds.
3. **Pace by layer:** each layer's label, lines read, paced lines, paced
   hours, lines/h (or "not enough yet"), confirmed and untimed lines, and the
   planning rate the page would otherwise use.
4. **Bulk cutoff sensitivity:** one row per entry in
   `SENSITIVITY_CUTOFFS`.
5. **Confirmed gestures:** each gesture that held more than one record or
   more than 500 lines, with its time, record count and lines.

Phase 4 adds the activity sections. Times are printed in UTC so that the
golden files are stable.

#### 4. The #250 baseline

**Files**:
- `.claude/skills/explore-pr/evals/baselines/pr-250/reviews.json`
- `.claude/skills/explore-pr/evals/baselines/pr-250/content.json`
- `.claude/skills/explore-pr/evals/baselines/pr-250/profile.md`
- `.claude/skills/explore-pr/evals/baselines/pr-250/profile.json`

Make them from the repository root:

```bash
B=.claude/skills/explore-pr/evals/baselines/pr-250
W=.accelerator/tmp/explore-pr-250
mkdir -p "$B"
jq 'map(.data.note = "")' \
  /private/tmp/claude-501/s/585452356443/scratchpad/data/reviews.json \
  > "$B/reviews.json"
jq --slurpfile manifest "$W/explore.json" '{
  pr: {number: .pr.number, head: "673863a4977fea22624927968a7253264731e504"},
  layers: $manifest[0].layers,
  files: [.files[] | {path, layer, risk, add, del, testLines}]
}' "$W/hosted/content.json" > "$B/content.json"
node .claude/skills/explore-pr/scripts/profile_review.js \
  "$B/content.json" "$B/reviews.json" > "$B/profile.md"
node .claude/skills/explore-pr/scripts/profile_review.js \
  "$B/content.json" "$B/reviews.json" --json > "$B/profile.json"
```

The content has no chapters or ledger on purpose. The workspace was rebuilt
at a later head, so its stops would misplace the reviewed ones. The profiler
places every #250 line from the record itself.

Before committing, check the generated profile against the scratch analysis
at `/private/tmp/claude-501/s/585452356443/scratchpad/pr250-review-profile.md`:

- eight sittings;
- about 5 h 24 min active;
- the 26 Nov 00:43 gesture of nine records confirmed;
- the 14:53–15:00 sweep almost wholly confirmed;
- a paced pace in the 300–450 lines/h range.

A disagreement is a defect in the model. Fix the model; do not edit the
expected numbers.

#### 5. Documents

**File**: `.claude/skills/explore-pr/reference/page.md`
**Changes**: add these rows to the bundled-files table:
- `assets/review-pace.js`: "How fast the reviewer reads, from their own
  records: sittings, the lines read at a measurable pace and those confirmed
  in bulk, pace per layer, hours left and a path's minutes"
- `scripts/profile_review.js`: "A review's profile from its exported records:
  sittings, pace per layer, what was confirmed in bulk and how the pace moves
  with the bulk cutoff"
- `evals/baselines/`: "Profiles of finished reviews that later changes are
  judged against, with the records and content they were made from"

### Success Criteria

#### Automated Verification

- [x] `node --test .claude/skills/explore-pr/tests/review-pace.test.js .claude/skills/explore-pr/tests/profile-review.test.js` passes
- [x] `uv run --with pytest python -m pytest -q .claude/skills/explore-pr/tests` passes, including the two new suites in `PAGE_MODEL_SUITES` and the layers test
- [x] `node --test .claude/skills/explore-pr/tests/*.test.js` passes
- [x] `uvx ruff format --check .claude/skills/explore-pr` and `uvx ruff check .claude/skills/explore-pr` report nothing new
- [x] `evals/baselines/pr-250/reviews.json` contains no non-empty `note`: `jq '[.[] | select(.data.note != "")] | length'` prints `0`
- [ ] `mise run` exits 0 — it exits 1 on `docs:audit:check` alone, as
  `main` does: the ignore of GHSA-fc5q-39xc-vjpf in
  `docs-site/audit-ignores.toml` passed its review-by date of 2026-12-01.
  Every other task passes, `mise run check` among them

#### Manual Verification

- [x] `profile.md` reads clearly to someone who has not seen the model, and its figures agree with the scratch analysis as listed above
  — figures agree (8 sittings, 5 h 24 min, the 00:43 nine-record gesture
  confirmed, 98% of the 14:53–15:00 sweep confirmed, 382 lines/h); accepted
  by the user as reading clearly
- [x] The sensitivity table shows the pace across cutoffs, close to the research figures (≈310 / 380 / 435 lines/h, and ≈1,630 with no cutoff)

### Implementation notes

- Measured on the #250 baseline: 10,073 lines first read, 1,216 paced at
  382 lines/h, 8,827 confirmed, 30 untimed; sensitivity 310 / 382 / 435, and
  1,633 with no cutoff. Of the 3,986 lines the 14:53–15:00 sweep first read,
  3,918 were confirmed and 68 paced.
- `profile` also returns `gestures` (each with `at`, `records`, `targets`,
  `kinds`, `lines`, `byLayer`, `intervalMs`, `confirms` and `reading`), and
  each sitting carries its own `activeMs`. The profiler lists confirmed
  gestures from them. A gesture that read nothing new has `reading: null`.
- The rate cutoff applies only to a gesture with a measurable interval, so a
  sitting's first verdict is *untimed*, never *confirmed* by an infinite
  rate.
- Rates are computed as `lines * HOUR_MS / ms`, which keeps whole-number
  paces exact in the tests.
- `hoursLeft` returns the total hours over all files, and treats a file with
  no `risk` as `skim`, as `riskOf` does today.
- The profiler's JSON is the report the Markdown is rendered from:
  `{pr, records, sittings, activeMs, byLayer, totals, bulkCutoff,
  sensitivity, confirmedGestures}`. Each `byLayer` entry adds `label` and
  `planningRate`, the blended lines an hour the planning rates give the
  layer's listed files. The "no cutoff" row's `cutoff` is `null` in JSON.
- The profiler takes no `--activity` yet; Phase 4 adds it with the activity
  sections. It has no shebang, as the skill's other scripts are not
  executable.
- `content.json` is made exactly as the plan's `jq` says, so files with no
  `testLines` carry `null`; the model reads that as 0.
- `test_manifest_layers_replace_the_defaults` now expects `match` and
  `fallback` too. Layers keep their rules in the hosted `content.json`; the
  page reads only `id` and `label` until Phase 2.
- Deck data for #250 and #258 copied into this workspace's
  `.accelerator/tmp/`.
- The bare `mise run` was not run, by the coordinator's instruction.
- `profile.md` was accepted by the user as reading clearly.

---

## Phase 2: Pace and time left in the page

### Overview

Inline `ReviewPace`. Show the pace, bulk confirmations and time left in
**Where you are**, the Files meter tooltip and the attention map. Let
**Your notes** copy the records as JSON, so that a standalone deck can be
profiled too.

### Failing tests first

#### 1. `tests/test_build.py`

`test_both_layouts_carry_the_review_pace_model`: `ReviewPace` appears before
`window.APP` in the standalone page and in the hosted `index.html`. The test
follows the pattern at `test_build.py:203-230`.

#### 2. `tests/review-pace.test.js` additions

- `the reviewer's progress is put in words a person reads at a glance`:
  `ReviewPace.describe(profiled, pace)` returns, for example:

  ```js
  {
    activeText: '5 h 24 min over 8 sittings',
    paceRows: [{ layer, label, text: '380 lines an hour' | 'not enough yet' }],
    confirmedText: '8,857 lines confirmed in bulk, not counted in your pace',
  }
  ```

  Labels come from the layers passed in.
- `a duration reads in hours and minutes, and under an hour in minutes
  alone`

#### 3. `scripts/smoke.js`: `PACE_PROBE`

Folded into `report.pace` and `report.ok`. The probe:

1. Snapshots `store.docs`.
2. Injects three stop records into `store.docs`, with `updatedAt` 0, 20 and
   40 minutes ago, claiming the stops' own lines. It picks stops with at
   least 120 lines between them from `api.content`.
3. Injects two file records sharing one `updatedAt`.
4. Bumps `store.version` and calls `api.rerender()`.

It asserts that:

- **Where you are** shows a pace for the stops' layer;
- it names the lines confirmed in bulk;
- `[data-time-left]` is a number;
- the attention map's `[data-hours-left]` agrees with `api.pace().hoursLeft`
  to one decimal place;
- the Files meter's `title` names the time left;
- **Your notes**' "Copy records as JSON" textarea parses to an array holding
  every injected record.

Finally it restores the snapshot.

### Changes Required

#### 1. Build

**File**: `.claude/skills/explore-pr/scripts/build.py`
**Changes**: add `REVIEW_PACE_MODEL = ASSETS / "review-pace.js"` next to
`SAVING_MODEL`, and list it in `with_page_models` after `COVERAGE_MODEL`.

#### 2. Page

**File**: `.claude/skills/explore-pr/assets/page.html`

- **A memoised pace beside `recordedClaims`.** It is keyed on
  `Store.version`, like `claimsMemo`:

  ```js
  let paceMemo = { at: null, value: null };
  const claimOf = target => READING_CLAIM[target];
  function layerOf(path) {
    if (FILE[path]) return FILE[path].layer;
    const ruled = C.layers.find(layer => !layer.fallback && (layer.match || []).some(rule => new RegExp(rule).test(path)));
    return (ruled || C.layers.find(layer => layer.fallback) || {}).id;
  }
  function reviewPace() {
    if (paceMemo.at === Store.version) return paceMemo.value;
    const records = ReviewPace.recordsOf([...Store.docs.values()]);
    const profiled = ReviewPace.profile(records, { claimOf, layerOf });
    const pace = ReviewPace.paceByLayer(profiled);
    const hoursLeft = ReviewPace.hoursLeft(C.files, path => { const cov = coverageOf(path); return cov ? shareRead(cov) : 0; }, pace);
    paceMemo = { at: Store.version, value: { profiled, pace, hoursLeft, said: ReviewPace.describe(profiled, pace, C.layers) } };
    return paceMemo.value;
  }
  ```

  `FILE` is the existing path → file index. If it does not exist, build one
  in `index()`.
- **`vOverview`**, "Where you are" (`page.html:1684-1696`): after "Files
  reviewed", add a sub-table headed `<div class="eyebrow">Your pace</div>`
  with these rows:
  - **Time so far**: `said.activeText`
  - one row per layer: the layer's label and its `text`
  - **Confirmed in bulk**: `said.confirmedText`, shown only when non-zero
  - **Still to read**: `<span data-lines-left>` lines and
    `about <span data-time-left>…</span> h at your pace`. Where some layers
    still use planning rates, it adds "(planning rates for Tests, Records)".
- **`onStateChange`**: when `currentRoute === 'overview'`, refresh
  `[data-lines-left]`, `[data-time-left]` and the pace rows in place. It
  follows the pattern of `refreshMap`.
- **`renderMeters`**: the Files meter's `title` ends with
  `; about ${hours} h left at your pace`.
- **Attention map**:
  - Delete `REVIEW_RATE` and `hoursFor`. `hoursLeft()` becomes
    `reviewPace().hoursLeft`. `vMap`'s full-pass total uses
    `ReviewPace.PLANNING_RATES`.
  - The sentence ending "The rates are a planning device, not a measurement."
    becomes one of two:
    - when no layer has a pace: the same sentence as today;
    - otherwise: "At your own pace for {layers with a pace} and the planning
      rates for the rest, **N hours** are still to read."
- **`vNotes`**: after "As Markdown", add a section "As records". It holds a
  button `#copy-records` ("Copy records as JSON") and a read-only textarea
  `#records-json` containing
  `JSON.stringify([...Store.docs.values()].map(data => ({ id: Saving.idFor(data.target), data })), null, 1)`,
  which is the db export shape. `after.notes` wires the button like
  `#copy-notes`. `refreshNotes` refreshes the textarea.
- **`api()`**: add `pace: () => reviewPace()` for the smoke probe and custom
  views.

#### 3. Documents

**File**: `.claude/skills/explore-pr/reference/page.md`
- **Overview** row: "where you are, with your pace by layer from your own
  records, what you confirmed in bulk and the time left at your pace".
- **Attention map** row: "a review-time budget at your own pace where you
  have one, and planning rates where you do not".
- **Your notes** row: "Everything recorded, copyable as Markdown or as
  records to profile".
- `assets/review-pace.js` row: add "inlined into every build".
- `scripts/smoke.js` row: add "your pace and the time left following
  verdicts, bulk confirmations named apart, the records copyable as JSON".

### Success Criteria

#### Automated Verification

- [x] `uv run --with pytest python -m pytest -q .claude/skills/explore-pr/tests` passes, including `test_both_layouts_carry_the_review_pace_model`
- [x] `node --test .claude/skills/explore-pr/tests/*.test.js` passes
- [x] `uvx ruff format --check` and `uvx ruff check` on `.claude/skills/explore-pr` report nothing new
- [x] `python3 .claude/skills/explore-pr/scripts/build.py .accelerator/tmp/explore-pr-258` exits 0
- [x] `node .claude/skills/explore-pr/scripts/smoke.js .accelerator/tmp/explore-pr-258/explore-pr-258.html` reports `"ok": true` with `report.pace` passing
- [ ] `mise run` exits 0 — it exits 1 on `docs:audit:check` alone, as
  `main` does: the ignore of GHSA-fc5q-39xc-vjpf in
  `docs-site/audit-ignores.toml` passed its review-by date of 2026-12-01.
  Every other task passes, `mise run check` among them

#### Manual Verification

- [x] With #258's real records pasted into local storage (or via the hosted deck), **Where you are** shows a believable pace for Production Rust and "not enough yet" for the layers barely touched
  — checked with #250's records in #250's deck, as #258's live only in its
  hosted store: 5 h 24 min over 8 sittings, Production code and prompts at
  360 lines an hour, "not enough yet" for the other three layers, 8,827
  lines confirmed in bulk
- [x] The attention map's sentence names which layers use your pace, and its hours left fall as lines are marked
  — 8.42 h fell to 8.40 h on marking 20 lines
- [x] "Copy records as JSON" on a standalone deck produces a file the profiler reads
  — 264 records, the baseline's figures plus the one mark made in the check

### Implementation notes

- `ReviewPace.describe(profiled, pace, layers)` also returns `pacedLayers`
  and `plannedLayers`, the labels with and without a pace, or `null`. Both
  **Where you are** and the attention map's sentence use them. Labels are
  joined by commas alone, because labels such as "Docs and records" hold an
  "and". A pace shows to the nearest ten lines an hour; with nothing
  recorded, the time so far reads "nothing recorded yet".
- `ReviewPace.duration(ms)` is shared with the profiler, and drops "0 min"
  from whole hours ("2 h"). The #250 golden files are unchanged.
- **Deviation:** a record with no `status` now reads nothing. Notes alone
  and verdicts taken back carry `claimed` lines, and the page's coverage
  already ignores them. No #250 record is affected.
- The page memoises the pace on `Store.version` and the commit count, as
  `recordedClaims` is, since coverage, and so hours left, moves with both.
  The page's layer lookup is `layerOfPath`.
- The time left names "at the planning rates" while no layer has a pace,
  and "at your pace" once one has. The attention map keeps its full pass at
  the planning rates, then gives the time left in
  `[data-time-left-on-map]`, which `refreshMap` redraws.
- `render` now redraws the meters, so `api.rerender()` refreshes the Files
  meter's time left.
- `PACE_PROBE` swaps `store.docs` for its records, choosing the largest
  three non-overlapping stops in one layer and two files apart from them,
  then restores the snapshot.
- **Post-review fix:** a state change on the Overview redrew only the pace
  and the path times, never **Where you are**, the chapters' sign-off or
  the readiness counts. The page draws its first view before `Store.init`
  loads the records, so a deck opened or reloaded on the Overview, local or
  hosted, counted nothing until the reviewer left it and came back, while
  the meters were right. This was pre-existing, since the skill's first
  page. `refreshOverview` now redraws all four, and `OVERVIEW_PROBE` gives
  a verdict with the Overview shown and reads them. The page never reloads
  itself; each activity visit is a fresh load of it.
- The bare `mise run` was not run, by the coordinator's instruction.

---

## Phase 3: Path times from what each path reads

### Overview

Replace the model-written `paths[].time` with `reads`, which the build checks
and sizes. The page times each path at the reviewer's pace.

### Failing tests first

#### 1. `tests/test_paths.py` (new)

Builds a minimal workspace in `tmp_path`, as `test_build.py` does, and calls
`build.assemble`. The tests:

- `a path is sized by the words, figures and lines of what it reads`: a path
  reading `design` and `chapter:a` gets `size.words` equal to the words in
  the design article's prose and asides plus chapter `a`'s prose. Its
  `size.figures` counts their figures, and its `size.lines` holds
  `{layer, risk, n}` for chapter `a`'s stop lines.
- `reading a chapter's figures sizes its figures and opening prose
  alone`: `chapter:a:figures`.
- `reading a layer sizes its changed lines that no chapter already covers`:
  `layer:tests`.
- `a view is sized by the minutes the path gives it`:
  `{"ref": "view:sim", "minutes": 10}`.
- `the same reference read twice is sized once`.
- `a path that reads something nothing declares is a warning`, for each of
  `chapter:missing`, `layer:missing`, `view:missing` and `mystery`.
- `a view read without minutes is a warning`.
- `a path that says nothing of what it reads is a warning`.
- `a path that still gives a time is a warning: the page works it out`.
- `a new kind of reference can be registered without changing the
  sizing`: a test registers `PATH_READS["probe"]` and sees its size summed.

#### 2. `tests/review-pace.test.js` additions

- `a path's time reads in whole minutes under an hour and in quarter hours
  above`: `ReviewPace.pathTimeText(minutes)` gives
  `'about 25 minutes'` and `'about 1¼ hours'`.

#### 3. `scripts/smoke.js`: `PATH_TIMES_PROBE`

On the Overview, every "Ways through it" chip reads `about …`. Injecting
records with a fast pace (as in `PACE_PROBE`) shortens the chip of a path
that reads code lines.

### Changes Required

#### 1. Content model

**File**: `.claude/skills/explore-pr/reference/content-model.md`
**Changes**: § `overview.json` becomes:

```jsonc
{
  "figures": [ /* … */ ],
  "lede": "…",
  "whatChanges": "…",
  "paths": [{
    "title": "Merge decision",
    "body": "md, numbered steps through the page",
    "reads": ["design", "chapter:guard", "findings", "readiness",
              { "ref": "view:guard-explorer", "minutes": 10 }]
  }]
}
```

Followed by this prose:

> `reads` lists everything the path has the reviewer read, and the page
> times the path from it: prose at 200 words a minute, 45 seconds a figure,
> code at the reviewer's own pace or the planning rate until there is one.
> The kinds of reference are:
>
> - `design`: the article.
> - `chapter:<id>`: a chapter whole.
> - `chapter:<id>:figures`: its figures and opening prose alone.
> - `decisions`, `invariants`, `findings`, `ledger`, `readiness`: those
>   catalogues.
> - `layer:<id>`: the changed lines of a layer that no chapter covers.
> - `view:<id>`: a custom view, with the `minutes` it takes, since a view
>   has no words or lines to count.
>
> The build warns about a reference nothing declares and a path with no
> `reads`. Leave out `time`: the page works it out.

#### 2. Build

**File**: `.claude/skills/explore-pr/scripts/build.py`

```python
WORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9'’-]*")
NOT_PROSE = frozenset(
    ("id", "file", "side", "start", "end", "anchor", "where", "kind",
     "tone", "status", "risk", "severity", "level", "chapter", "carries",
     "refs", "findings", "pinnedBy", "lines", "focus")
)


@dataclass(frozen=True)
class PathSize:
    words: int = 0
    figures: int = 0
    minutes: float = 0
    lines: tuple[tuple[str, str, int], ...] = ()

    def __add__(self, other: "PathSize") -> "PathSize": ...
    def as_json(self) -> dict: ...


def words_in(value: object) -> int: ...
def figures_in(value: object) -> int: ...
def stop_lines(stops: list[dict], files: dict[str, dict]) -> PathSize: ...


def whole_chapter(model: dict, chapter: dict) -> PathSize: ...
def chapter_figures(model: dict, chapter: dict) -> PathSize: ...


CHAPTER_PARTS: dict[str, Callable[[dict, dict], PathSize]] = {
    "": whole_chapter,
    "figures": chapter_figures,
}


def chapter_read(model: dict, ident: str, _: dict) -> PathSize | str: ...
def layer_read(model: dict, ident: str, diff: dict) -> PathSize | str: ...
def view_read(model: dict, ident: str, entry: dict) -> PathSize | str: ...


PATH_READS: dict[str, Callable[[dict, str, object], PathSize | str]] = {
    "design": design_read,
    "chapter": chapter_read,
    "decisions": decisions_read,
    "invariants": invariants_read,
    "findings": findings_read,
    "ledger": ledger_read,
    "readiness": readiness_read,
    "layer": layer_read,
    "view": view_read,
}


def sized_paths(model: dict, diff: dict, view_ids: set[str]) -> list[str]:
    """Size each overview path from what it reads; return its warnings."""
```

- A reference is a string, or an object with `ref` and optional `minutes`. It
  splits at its first `:` into a kind and an id. `PATH_READS[kind]` returns a
  `PathSize`, or a string that becomes the warning
  `overview: path "<title>" reads <ref>: <problem>`.
- `chapter_read` splits its id at a further `:` and looks the part up in
  `CHAPTER_PARTS`. Plan 3 adds `"tests"` there and `"passage"` to
  `PATH_READS`.
- `layer_read` counts each changed line in the layer's files that no stop's
  `start`–`end` covers. It uses `ReviewCoverage`'s definition of a changed
  line, mirrored by `changed_numbers` (`build.py:1196`).
- `view_read` checks the id against the stems of the workspace's view files
  and the ids that view sources register (`registerView({ id: '<id>'`). A
  missing `minutes` is a warning.
- Each path gets `size` (from `PathSize.as_json()`, with lines as
  `[{layer, risk, n}]`). References are deduplicated before summing.
- These are warnings:
  - a path with no `reads`: `overview: path "<title>" names no reads; list
    what it has the reviewer read`;
  - a path with `time`: `overview: path "<title>" gives a time; the page
    works it out from reads`.

`assemble` calls `sized_paths` after `model["files"]` and the chapters are
in place, passing the view ids from `view_sources`. To do that, `main`'s
`view_sources` call moves before `assemble`, or `assemble` reads the views
itself; the second is less disruptive. Its warnings join `faults`.

#### 3. Page

**File**: `.claude/skills/explore-pr/assets/page.html`
**Changes**: in `vOverview`'s "Ways through it", the chip becomes:

```js
`<span class="chip plain c-info" data-path-time="${i}">${esc(pathTime(p))}</span>`
```

The helper:

```js
const pathTime = p => (p.size ? ReviewPace.pathTimeText(ReviewPace.pathMinutes(p.size, reviewPace().pace)) : '');
```

The same overview refresh as in Phase 2 updates `[data-path-time]`.

#### 4. Skill

**File**: `.claude/skills/explore-pr/SKILL.md`
**Changes**: step 8's `paths` bullet (lines 275-278) is replaced in place,
keeping its four lines:

```markdown
- `paths`: two or three ways through the page sized to the agreed goal,
  each with numbered steps that name the views, ending at Readiness where it
  helps, and `reads`, what each has read: the page times them. The first is
  always **understand the design**: Design, then each chapter's figures.
```

### Success Criteria

#### Automated Verification

- [x] `uv run --with pytest python -m pytest -q .claude/skills/explore-pr/tests` passes, including `tests/test_paths.py` and `test_the_skill_stays_short_enough_to_load_whole`
- [x] `node --test .claude/skills/explore-pr/tests/*.test.js` passes
- [x] `uvx ruff format --check` and `uvx ruff check` on `.claude/skills/explore-pr` report nothing new
  — run as `uv run ruff`
- [x] `python3 .claude/skills/explore-pr/scripts/build.py .accelerator/tmp/explore-pr-258` warns about every path's missing `reads` and leftover `time`. With `reads` added to a scratch copy of its `overview.json`, it exits 0.
- [x] The smoke check on that copy reports `"ok": true` with `report.pathTimes` passing
- [ ] `mise run` exits 0 — it exits 1 on `docs:audit:check` alone, as
  `main` does: the ignore of GHSA-fc5q-39xc-vjpf in
  `docs-site/audit-ignores.toml` passed its review-by date of 2026-12-01.
  Every other task passes, `mise run check` among them

#### Manual Verification

- [x] For #258's four paths, given `reads` that match their bodies, the times shown at planning rates are of the order the research found (the design path well under an hour; the line-level audit several hours), and they fall as a pace is measured
  — design 33 minutes, merge decision 3¾ hours, own the code 14¼ hours,
  line-level audit 32¾ hours, against the model's 30 minutes, 1, 2 and
  4–5 hours. The audit agrees with the research's ≈3 h 20 min of prose
  and the attention map's 25.7 h full pass at planning rates. With
  Production Rust at 380 lines an hour, owning falls to 11¼ hours and the
  audit to 27½; the smoke probe's 2,400 takes the audit to 17¼

### Implementation notes

- A reading kind is a function `(PathReading, PathReference) -> PathSize |
  str` in `PATH_READS`; a chapter part is `(PathReading, chapter) ->
  PathSize` in `CHAPTER_PARTS`. Each is a one-line registration, and a
  string returned becomes the warning. Kinds read whole are registered
  through `whole_only(size)`, which warns about an id given to them.
- `code_read_in(chapter)` is the one place that turns a chapter's stops
  into `CodeSpan`s. Whole-chapter sizing and `layer:<id>`'s "no chapter
  covers" both use it, so plan 3 switches stops to passages there alone.
- **Deviation:** `PathSize.lines` holds each line read
  (`LineRead(layer, risk, path, side, number)`) and sums by union, so a
  line that a stop, a ledger row and a design excerpt all show is counted
  once. Without it, #258's ownership path counted 3,195 lines for 2,849.
  `as_json` still gives `[{layer, risk, n}]`, sorted by layer and risk.
- A part read beside its whole chapter (`chapter:a:figures` with
  `chapter:a`) is counted as the whole; references are deduplicated by
  their text first.
- What each reference counts: the design is its summary, sign-off,
  section headings, prose, the headlines its asides name, its figures,
  the module map and its code excerpts' lines. A whole chapter is every
  text field but ids, locations and vocabulary (`NOT_PROSE`, which also
  leaves out figures, counted apart), its figures and its stops' lines.
  `chapter:<id>:figures` is its title, one-liner, purpose and mechanism
  and its own figures. `ledger` adds its rows' lines.
- The build drops a leftover `time` from the page's content as it warns,
  and gives no `size` to a path with no `reads`; the page then shows no
  chip for it. A view is known by its file's stem or the id it registers.
- `ReviewPace.pathTimeText` never says less than "about 1 minute", and
  says "about 1 hour" from 59½ minutes.
- The chips refresh through `refreshPathTimes`, called beside
  `refreshYourPace` in `onStateChange`.
- `PATH_TIMES_PROBE` marks 800 lines of one file in the layer where a
  2,400-lines-an-hour pace saves the most, 200 every five minutes, and
  checks the chip shows the new, shorter time.
- The #258 scratch copy with `reads` is
  `.accelerator/tmp/explore-pr-258-reads`. Its merge-decision path reads
  all of `findings` (4,626 words), though its body triages a filtered
  part.
- The bare `mise run` was not run, by the coordinator's instruction.

---

## Phase 4: Instrumentation of what is opened

### Overview

Record active time on each view and item, privately to the owner and without
getting in the way of review saving. The profiler reports dwell time and
"opened but not marked".

### Failing tests first

#### 1. `tests/review-activity.test.js` (new)

These test a pure reducer and its policies. Events are
`{type: 'open', route, item, at}`, `{type: 'input', at}`,
`{type: 'hidden', at}`, `{type: 'visible', at}` and `{type: 'close', at}`.

- **Counting active time:**
  - `time on an item runs from its opening to the next opening`.
  - `time stops counting two minutes after the reader's last input, and
    resumes at the next`.
  - `time while the page is hidden is not counted`.
  - `a glance shorter than five seconds is not kept`.
  - `reopening the item in hand does not split its span`.
- **Deciding when to write:**
  - `spans are written when one closes, at most once every thirty seconds,
    and at once when the page is hidden`: `ReviewActivity.whenToWrite`
    returns `{ now: true }` or `{ inMs }`.
- **Fitting the store:**
  - `a visit's spans roll over into a new document before one outgrows the
    store`: `documentsFor(visit, spans)` keeps each serialized body under
    `DOC_LIMIT_BYTES` (200 KiB) and names documents `<visit>`, `<visit>-2`
    and so on.
  - `recording stops for the visit once the deck holds a thousand activity
    documents`.
- **Handling refusals:**
  - `a busy or unreachable store is asked again at the next write; any
    other refusal stops recording for the visit`: `afterRefusal` returns
    `'try-later'` for `unavailable` and `resource_exhausted`, and `'stop'`
    otherwise.
- **Reading the spans back:**
  - `dwell is summed per item across visits and documents`.
  - `an item opened but given no verdict and no lines read is listed`:
    `openedNotMarked(dwell, records, renames)` honours `targetRenames`, so a
    `stop:x` span is matched by a `passage:x` verdict.

#### 2. `tests/profile-review.test.js` additions

- `with activity, the profile adds dwell by view and the items opened but
  not marked`
- `activity in the db export shape and in the browser's shape read the
  same`

#### 3. `tests/test_build.py`

- Add `"review-activity"` to `PAGE_MODEL_SUITES`.
- `test_both_layouts_carry_the_review_activity_model`.

#### 4. `tests/test_documents.py`

`test_the_hosted_deck_keeps_activity_to_its_owner`: `SKILL.md` step 10
declares `{"path": "activity", "read": "owner", "write": "owner"}`.

#### 5. `scripts/smoke.js`: `ACTIVITY_PROBE`

The probe installs a fake db, `{collection(name) → {doc(id) → {set}}, limit().get()}`,
that records writes per collection, and a fake `user` with an
`isOwner()` that can be switched. It asserts that:

- as owner, opening `#files`, selecting a file, peeking a decision and
  waiting past the minimum, then firing `pagehide`, writes spans to
  `activity` and never to `reviews`;
- not as owner, nothing is written;
- a `quota_exceeded` refusal on `activity` stops activity writes, leaves
  `#store-banner` unchanged, and lets a later review `put` save normally.

### Changes Required

#### 1. Activity model

**File**: `.claude/skills/explore-pr/assets/review-activity.js` (new)

```js
(function (root) {
  'use strict';

  const IDLE_MS = 2 * 60 * 1000;
  const MIN_SPAN_MS = 5000;
  const WRITE_EVERY_MS = 30000;
  const DOC_LIMIT_BYTES = 200 * 1024;
  const ACTIVITY_DOC_BUDGET = 1000;
  const TRY_LATER = new Set(['unavailable', 'resource_exhausted']);

  const started = at => ({ open: null, lastInputAt: at, visible: true, spans: [] });
  function next(state, event) { … }
  function whenToWrite(lastWriteAt, now, reason) { … }
  function documentsFor(visit, spans) { … }
  const afterRefusal = code => (TRY_LATER.has(code) ? 'try-later' : 'stop');
  function dwell(documents) { … }
  function openedNotMarked(itemDwell, records, renames) { … }

  const ReviewActivity = {
    started, next, whenToWrite, documentsFor, afterRefusal, dwell, openedNotMarked,
    IDLE_MS, MIN_SPAN_MS, WRITE_EVERY_MS, DOC_LIMIT_BYTES, ACTIVITY_DOC_BUDGET,
  };
  if (typeof module === 'object' && module.exports) module.exports = ReviewActivity;
  else root.ReviewActivity = ReviewActivity;
})(typeof window !== 'undefined' ? window : globalThis);
```

- **Spans** are `{route, item, from, activeMs}`. `item` is a review target
  where the thing opened takes a verdict, or `null` for the view itself:
  - `file:<path>`
  - `commitfile:<sha>:<path>`
  - `passage:<id>` or `stop:<id>`
  - `chapter:<id>` (the route `tour-<id>`)
  - `design:<id>`, `inv:<id>`, `finding:<id>`, `ledger:<id>`

  A peek at something that takes no verdict is `peek:<kind>:<id>`.
- **Active time** is credited only while the page is visible and the last
  input is under `IDLE_MS` old.
- **Visits.** A visit's id is
  `${new Date().toISOString()}~${random base-36}`. Every character is allowed
  in a store path segment.

#### 2. Page

**File**: `.claude/skills/explore-pr/assets/page.html`

- **An `Activity` object after `Store`,** with its own state, queue and
  refusal handling. It never calls `renderBanner` and never touches
  `Store.pending`. Its fields:

  ```js
  const Activity = {
    mode: 'off', db: null, visit: null, state: null, written: [], lastWriteAt: 0, timer: null, pendingWrite: false,
    key: () => `explore-pr:${C.pr.repo || ''}#${C.pr.number}:activity`,
    async start(db, user) { … },
    note(event) { … },
    async write(reason) { … },
  };
  ```

- **`start`:**
  - **db mode.** It records only when `await user.isOwner()` is `true`. It
    then checks the budget with
    `db.collection('activity').limit(ReviewActivity.ACTIVITY_DOC_BUDGET).get()`;
    a full page means off. If both pass, mode is `'db'`.
  - **Local mode.** It always records, into local storage under `key()`,
    keeping the visits. It stops when the serialized value passes 1 MiB.
  - **Recording begins.** It calls `note({ type: 'open', route: currentRoute, item: …, at: Date.now() })`.
- **Hooks into existing code:**
  - `Store.init` calls `Activity.start(db, user)` once it knows `db` and
    `user`, or `Activity.start(null, null)` in local mode.
  - `render` notes an `open` for the route, with `chapter:<id>` for a tour
    chapter.
  - `showFile` notes `file:<path>`.
  - The commit file selection (where `selectedCommitFile` is set from a
    reader's action, `page.html:2984-3033`) notes `commitfile:<sha>:<path>`.
  - `openPeekFrom` notes the peek's target, mapping a decision peek to
    `design:<id>`, an invariant to `inv:<id>` and a finding to `finding:<id>`.
  - **The tour hook.** `after.tour` starts one `IntersectionObserver` on
    `[data-passage], .stop[id^="stop-"]`. Whichever element holds most of
    the viewport for `MIN_SPAN_MS` is noted as `passage:<data-passage>` or
    `stop:<id>`. The hook lands against whichever `vChapter` is current.
    Before plan 3's phase 3, its essential passages carry `data-passage` on
    `.stop`; after it, segments carry `data-passage`.
  - The inputs `wheel`, `keydown`, `pointerdown` and `touchstart`, and
    `scroll` throttled to one a second, note `input`.
  - `visibilitychange` notes `hidden` or `visible`, and writes at once on
    hidden.
  - `pagehide` notes `close` and writes.
- **`write`:**
  - It builds `ReviewActivity.documentsFor(visit, spans)` and `set`s only
    the documents whose spans changed, one at a time and awaited.
  - On refusal, `afterRefusal`:
    - `'try-later'` keeps the spans for the next write;
    - `'stop'` turns `mode` to `'off'` for the visit.
  - It never sets a document whose spans have not changed.
- **`vNotes`**, "As records": the export becomes
  `{ reviews: [...], activity: [...] }`. In db mode the activity part comes
  from `db.collection('activity').get()` when the owner opens Your notes; in
  local mode, from local storage. The profiler accepts either a bare
  records array or this object.

#### 3. Profiler

**File**: `.claude/skills/explore-pr/scripts/profile_review.js`

- `--activity <file>` reads activity documents, either the db export
  `[{id, data}]` or local `[{visit, spans}]`. A records file holding
  `{reviews, activity}` supplies both.
- With activity, the Markdown gains three sections:
  - **Active time from activity**, by sitting, next to the save-based
    figure;
  - **Dwell by view**;
  - **Opened but not marked**: up to 50 items, longest dwell first, each
    with its label from the records or the content where one is known.
- With activity, the JSON gains `activity: {activeMs, byRoute, byItem, openedNotMarked}`.

#### 4. Skill and references

**File**: `.claude/skills/explore-pr/SKILL.md`
**Changes**: the step 10 Hosted bullet (lines 317-324, eight lines) is
replaced by seven lines:

```markdown
- **Hosted**: run `python3 {skill dir}/scripts/build.py {workspace} --hosted
  {workspace}/hosted`, then publish `{workspace}/hosted/index.html` with the
  Artifact tool, following its own rules, with `content.json`, `diff.json`
  and, when written, `commits.json` as supporting files and the capabilities
  `{"db": {"rules": [{"path": "", "read": "view", "write": "owner"},
  {"path": "activity", "read": "owner", "write": "owner"}]}, "user": {}}`.
  Prove the store with one probe record (write, list, delete); give the link.
```

The line saved goes to "Reading notes back", after "Typical follow-ups …":

```markdown
To see how the review went, run `scripts/profile_review.js` on those records.
```

**File**: `.claude/skills/explore-pr/reference/re-running.md`
**Changes**: a new step before republishing:

> A deck first published before activity was recorded needs the `activity`
> rule declared before its new page is published. Without the rule, what the
> reviewer opened would be readable by everyone who can view the deck.

**File**: `.claude/skills/explore-pr/reference/content-model.md`
**Changes**: § Review state gains an **Activity** paragraph:

> Hosted, the page records for its owner alone what is opened and for how
> long, in the `activity` collection: one document per visit (`<visit>`,
> then `<visit>-2` … as one fills), holding
> `{ visit, head, spans: [{ route, item, from, activeMs }] }`. Opened as a
> file, it keeps the same under `explore-pr:<repo>#<number>:activity`.
>
> - Only time while the page is visible and in use counts, and glances
>   under five seconds are dropped.
> - The page writes when a span ends, at most every thirty seconds, and
>   when it is hidden.
> - It stops at a thousand documents, or when the store refuses for any
>   reason but a busy moment.
> - It shows none of this. `scripts/profile_review.js` reports it.

**File**: `.claude/skills/explore-pr/reference/page.md`
**Changes**: add an `assets/review-activity.js` row. Extend the
`scripts/profile_review.js` row with "and, given the activity, the time on
each view and item and what was opened but not marked". Extend the
`scripts/smoke.js` row with "activity recorded for the owner alone, apart
from review saving".

### Success Criteria

#### Automated Verification

- [x] `uv run --with pytest python -m pytest -q .claude/skills/explore-pr/tests` passes, including the new suite, both-layouts test and documents test, with `SKILL.md` still at most 360 lines
- [x] `node --test .claude/skills/explore-pr/tests/*.test.js` passes
- [x] `uvx ruff format --check` and `uvx ruff check` on `.claude/skills/explore-pr` report nothing new
  — run as `uv run ruff`
- [x] The smoke check against a rebuilt #258 deck reports `"ok": true` with `report.activity` passing
  — against `.accelerator/tmp/explore-pr-258-reads`, the #258 copy with `reads`
- [x] The #250 golden test still passes: no activity means an unchanged profile
- [ ] `mise run` exits 0 — it exits 1 on `docs:audit:check` alone, as
  `main` does: the ignore of GHSA-fc5q-39xc-vjpf in
  `docs-site/audit-ignores.toml` passed its review-by date of 2026-12-01.
  Every other task passes, `mise run check` among them

#### Manual Verification

- [ ] On a hosted scratch deck with the rule declared, ten minutes of use leaves one or two `activity` documents readable with the db tools, and none for a second account with view access
  — hosted check: coordinator runs before PR. Locally, `ACTIVITY_PROBE`'s
  fake store takes spans for its owner in `activity` alone and nothing for
  a viewer, and a standalone deck keeps the visit in local storage
- [ ] Review saving behaves as before when the `activity` path is refused (simulate this by declaring `write: "admin"` on it for a non-owner test)
  — hosted check: coordinator runs before PR. Locally, a fake store
  refusing `activity` with `quota_exceeded` stops recording after one
  write, leaves `#store-banner` as it was, and still saves a review record
- [ ] The profiler's "opened but not marked" for that session names the items opened and left without a verdict
  — hosted check: coordinator runs before PR. Locally, a scripted session
  on the standalone #258 deck (two files, one given a verdict, a stop held
  in view, a decision peeked) copied from **Your notes** profiles as the
  stop, the unmarked file and the decision, and not the file with a
  verdict

### Implementation notes

- `ReviewActivity` adds three functions beside the plan's: `spansSoFar(state,
  at)` (closed spans plus the open one once it is past the glance minimum,
  so a hidden or closing page writes the span in hand), `visitId(now,
  random)` and `hasRoom(documentsHeld)`. `documentsFor(visit, spans, head)`
  takes the head, so each document is `{visit, head, spans}`.
- An `open`, and the page becoming visible, count as input. A span's `from`
  is ISO; `activeMs` is credited only while visible and within `IDLE_MS` of
  the last input.
- `openedNotMarked` counts a status on the item or either side of a rename
  as a verdict, and a `lines:<path>` record with lines (or
  `lines:commit:<sha>:<path>` for a commit's file) as a line read. `peek:`
  items and views alone are never listed. It knows no other route to
  reading, so a file read only through stops is still listed.
- **Deviation:** the tour hook notes the passage or stop holding most of the
  viewport as soon as it leads, and the chapter again when none does; the
  glance minimum then drops a lead under five seconds. Noting only after
  five seconds' lead, as planned, made a stop's own span start late, so a
  stop held for seven seconds was dropped as a glance.
- `Activity` is reachable as `window.ExplorePR.activity`, not through
  `api()`, for the smoke probe. It keeps `home` (`local` or `db`) apart from
  `mode`, so the owner can still export activity after recording stops.
  Activity is started from `Store.init` once `db` and `user` are known; a
  db write chain keeps writes one at a time. Peeks note their target and,
  on closing, the item under them. `render` notes the route with the file,
  commit file or chapter in hand.
- **Your notes** copies `{reviews, activity}`; `PACE_PROBE` now reads
  `reviews` from it. The profiler reads that object, a bare records file,
  or `--activity <file>`, and adds `activity: {activeMs, bySitting,
  outsideSittingsMs, byRoute, byItem, openedNotMarked}` only when there is
  some activity. Activity tables give seconds under a minute.
- `test_documents.py`'s `step()` now ends a step at any following heading,
  since step 10 is the last numbered one.
- The first full smoke run timed out once on a DevTools call while the
  node suites ran beside it; every run since, alone, reports `"ok": true`.
  `ACTIVITY_PROBE` adds about 45 seconds.
- The bare `mise run` was not run, by the coordinator's instruction.

---

## Phase 5: Measuring build cost

### Overview

Add the instrument that measures what a deck costs to build, before any
plan changes how decks are built. `scripts/build_cost.py` reproduces the
cost report's method as a tested script, and its output on four past builds
becomes the baseline. The skill's behaviour does not change.

Plan 1b's measured rebuild and plan 4's pilot both use it, so it lands
before either.

### Failing tests first

**File**: `.claude/skills/explore-pr/tests/test_build_cost.py` (new)

Fixtures are tiny synthetic transcripts written to `tmp_path`: a main
session `.jsonl`, a `subagents/` directory of `agent-*.jsonl` with
`.meta.json` descriptions, and a workspace with `content/files-a.json` and
`data/diff.json`.

- `usage is counted once per API message, however many lines repeat it`:
  two assistant lines with one `message.id` count once.
- `a turn's context is its input, cache writes and cache reads`.
- `each model is priced by its class`: `claude-opus-5-5` and
  `claude-fable-5-2` at Opus rates, `claude-sonnet-*` at Sonnet rates,
  `claude-haiku-*` at Haiku rates.
- `a subagent's role comes from its description`: "Design pass for PR 258"
  is `design`; "Tests pass B" is `tests`; "Reading pass A: pacing" is
  `reading`.
- `a pass's changed lines come from its bundle manifest, else its files
  summary`: `briefs/bundle-a.json` `changedLines`, which plan 1b's bundles
  write, wins over the sum of `add + del` for each path in
  `content/files-a.json`.
- `the cost per thousand changed lines is the pass's dollars over its lines
  in thousands`.
- `a window keeps only the messages inside it`: `--since` and `--until`.
- `the report is Markdown by default and the same figures as JSON with
  --json`.
- `a transcript that cannot be read is named and the script exits 2`.

### Changes Required

#### 1. Script

**File**: `.claude/skills/explore-pr/scripts/build_cost.py` (new)

```text
Usage: build_cost.py SESSION_JSONL [--workspace DIR] [--since ISO]
       [--until ISO] [--json]
```

```python
PRICES = {
    "opus": Price(input=15, cache_write=18.75, cache_read=1.50, output=75),
    "sonnet": Price(input=3, cache_write=3.75, cache_read=0.30, output=15),
    "haiku": Price(input=1, cache_write=1.25, cache_read=0.10, output=5),
}
PRICE_CLASS_OF = (
    ("opus", "opus"), ("fable", "opus"), ("sonnet", "sonnet"),
    ("haiku", "haiku"),
)
ROLE_OF = (("design", "design"), ("tests", "tests"), ("", "reading"))
PASS_ID = re.compile(r"\bpass\s+([A-Za-z0-9]+)\b", re.IGNORECASE)


@dataclass(frozen=True)
class Turn:
    model: str
    input: int
    cache_write: int
    cache_read: int
    output: int

    @property
    def context(self) -> int: ...
    def dollars(self) -> float: ...


@dataclass(frozen=True)
class Agent:
    name: str
    role: str
    pass_id: str | None
    turns: tuple[Turn, ...]

    def summary(self, changed_lines: int | None) -> dict: ...


def turns_in(transcript: Path, window: Window) -> tuple[Turn, ...]: ...
def agents_of(session: Path, window: Window) -> list[Agent]: ...
def changed_lines_of(workspace: Path, pass_id: str) -> int | None: ...
def report(agents: list[Agent], workspace: Path | None) -> dict: ...
def as_markdown(figures: dict) -> str: ...
```

- **Rows.** One row per agent, plus totals by role. Each row holds:
  - `role`, `model`, `turns`;
  - `meanContext`, `peakContext`;
  - `cacheRead`, `cacheWrite`, `output`, `dollars`;
  - `changedLines`, and `dollarsPerThousandLines` where the lines are known.
- **Prices.** These are the cost report's assumed list prices. Fable is
  priced as Opus class, as the report assumed.

#### 2. Baseline

**Files**: `.claude/skills/explore-pr/evals/baselines/build-cost/baseline.json`,
`.claude/skills/explore-pr/evals/baselines/build-cost/README.md` (new)

- **The runs.** Run the script on the transcripts of 258-1 (session
  `afe7c9ce`), 250-1 (`95bbc373`, its run window), 250-2 (`d2abc610`) and
  264-2 (`0fcd6e34`). Use the windows the cost report used, and
  `--workspace` on a copy of each workspace that still exists (#258, #250).
- **What is kept.** Figures only: no prompts, no paths outside the
  repository, no file contents.
- **The README** explains:
  - how the figures were made;
  - that a later workspace's `files-<pass>.json` makes changed lines
    approximate for the older runs;
  - the targets plan 1b is judged by: reading-pass dollars per 1,000
    changed lines down at least 50%, and passes averaging 25 turns or
    fewer.

#### 3. Documents

**File**: `.claude/skills/explore-pr/reference/page.md`
**Changes**: add a bundled-files row for `scripts/build_cost.py`: "What a
build cost, per pass, from the session's transcripts; used to judge changes
to how decks are built".

### Success Criteria

#### Automated Verification

- [x] `uv run --with pytest python -m pytest -q .claude/skills/explore-pr/tests/test_build_cost.py` passes
- [x] Every command under "Verification commands" passes — all but
  `mise run` (see below). `build.py` on `explore-pr-258` exits 1 with Phase 3's intended
  `reads` and `time` warnings, as that phase recorded; on
  `explore-pr-258-reads` it exits 0 and the smoke check reports
  `"ok": true`
- [x] `python3 .claude/skills/explore-pr/scripts/build_cost.py <258-1 session> --json` gives a total within 2% of the cost report's $151.7 for 258-1
  — $151.73; 250-1, 250-2 and 264-2 also round to the report's $162.7,
  $154.0 and $187.5

#### Manual Verification

- [x] `baseline.json` holds no prompt text or file contents
  — its only strings are run labels, session ids, windows, workspace
  names, models, roles, pass ids and the passes' short descriptions
- [x] The README's targets match the ones agreed for plan 1b
  — reading passes at most $2.79 per 1,000 changed lines against 258-1's
  $5.58, and 25 turns or fewer a pass against 59.3

### Implementation notes

- **Deviation:** `PASS_ID` is `\bpass\s+([A-Za-z]|[A-Za-z]?\d+)\b`, so
  "Design pass for PR 258" has no pass id, where the plan's pattern read
  "for". Pass ids are lower-cased, to match `files-<pass>.json` and
  `bundle-<pass>.json`.
- A subagent belongs to the window when the tool call that spawned it
  does, found in the main session or in another subagent's transcript, so
  nested agents follow their parent. All of its turns count. The main
  session's turns are windowed: `--since` inclusive, `--until` exclusive,
  naive times read as UTC. A subagent whose spawn cannot be found counts
  only with no window.
- Each row also carries `name`, `pass` and `input`. Each role total adds
  `agents` and `meanTurns`; its `changedLines` and
  `dollarsPerThousandLines` cover only the passes whose lines are known.
  The total's `changedLines` are the whole of `data/diff.json`. The JSON is
  `{agents, roles, total}`, unrounded.
- A transcript that is missing or has a line that is not JSON, and a model
  with no price class (`UnpricedModelError`), are named on stderr with
  exit 2.
- `baseline.json` is `{builds: {<run>: {pr, kind, session, window,
  workspace, agents, roles, total}}}`. Plan 1b's measured rebuild compares
  with `builds["258-1"].roles.reading`: $5.58 per 1,000 changed lines and
  59.3 turns a pass.
- The #250 workspace is from a later build with passes `a`, `b` and
  `records`, so 250-2's pass C has no lines and its reading figure covers A
  and B. #258's is at the later head `ff818d3e`. The README says so.
- The bare `mise run` was not run, by the coordinator's instruction.

---

## Testing Strategy

### Unit Tests

- **`review-pace.test.js`** covers:
  - sittings at the gap;
  - first-read credit across verdict kinds;
  - placement by `where` before content;
  - intervals that ignore saves claiming no lines;
  - untimed first gestures;
  - the three routes to *confirmed* (one gesture, the rate cutoff, a bulk
    passage);
  - the minimums;
  - total over total;
  - sensitivity;
  - hours left, with and without a pace;
  - path minutes and their wording;
  - both export shapes.
- **`review-activity.test.js`** covers:
  - span folding, idle and hidden time, and the glance minimum;
  - write timing, rollover and the budget;
  - refusals;
  - dwell, and opened-but-not-marked across renames.
- **`test_paths.py`** covers path sizing for every reference kind,
  deduplication, every warning, and registry extension.
- **`test_build_cost.py`** covers deduplication per API message, pricing by
  model class, roles, changed lines and windows.

### Integration Tests

- `profile-review.test.js` runs the CLI end to end, including the #250
  golden files.
- `test_build.py` checks that both layouts carry each new model and that
  layers keep their rules.
- The smoke probes `PACE_PROBE`, `PATH_TIMES_PROBE` and `ACTIVITY_PROBE` run
  against a real built deck.

### Manual Testing Steps

1. Rebuild #258's deck and open it standalone. Load #258's records into
   local storage, and check **Where you are**, the attention map and the
   Files meter tooltip.
2. Copy the records as JSON from **Your notes**, then run the profiler on
   them and on the deck's `hosted/content.json`.
3. Give #258's paths `reads` in a scratch copy, rebuild, and compare their
   times with the research's estimates.
4. On a hosted scratch deck with the `activity` rule, browse for ten
   minutes. Export the activity with the db tools and profile it.

## Performance Considerations

- `ReviewPace.profile` is linear in the lines claimed (≈10,000 on #250). It
  is memoised on `Store.version`, as `recordedClaims` is.
- Activity writes stay under 30 KiB a minute even at a span every five
  seconds, at most one write per 30 s per visit, and one document per visit
  in practice. A thousand-document budget leaves 24,000 documents for review
  records.
- The single `IntersectionObserver` on the tour replaces no existing
  observer and does no work on scroll.

## Migration Notes

- **Existing hosted decks** (such as #258's) must have the new `activity`
  rule declared before a page that records activity is published to them:
  declare the capabilities first, then publish. Published in the other order,
  the root rule's `read: "view"` would let every viewer read the owner's
  activity.
- **Existing workspaces** rebuilt after Phase 3 warn until their
  `overview.json` paths give `reads` and drop `time`. That is intended: the
  model-written time is what this replaces.
- Records written before this plan need no migration. Pace is derived from
  fields every record already has.

## Verification commands

Run from the repository root. The skill's suites are not part of `mise`, so
run them explicitly.

```bash
uv run --with pytest python -m pytest -q .claude/skills/explore-pr/tests
node --test .claude/skills/explore-pr/tests/*.test.js
uvx ruff format --check .claude/skills/explore-pr
uvx ruff check .claude/skills/explore-pr
python3 .claude/skills/explore-pr/scripts/build.py .accelerator/tmp/explore-pr-258
node .claude/skills/explore-pr/scripts/smoke.js .accelerator/tmp/explore-pr-258/explore-pr-258.html --shots /tmp/shots-258
mise run
```

## References

- Research: `meta/research/codebase/2026-12-04-explore-pr-review-deck-effectiveness.md`
  (proposals 5 and 13, "How a review runs")
- Build cost: the explore-pr cost report from the session transcripts
  (24 runs), `/private/tmp/claude-501/s/585452356443/scratchpad/explore-pr-costs.md`.
  `build_cost.py` reproduces its method. It moved here from
  `meta/plans/2026-12-05-explore-pr-quick-wins.md`, which uses it for its
  measured rebuild
- Scratch analysis of #250's records: `/private/tmp/claude-501/s/585452356443/scratchpad/pr250-review-profile.md`
  and its scripts `extract.py` and `analyse.py` beside it
- Saving model to follow: `.claude/skills/explore-pr/assets/saving.js`,
  `.claude/skills/explore-pr/tests/saving.test.js`
- Store and progress: `.claude/skills/explore-pr/assets/page.html:600-700`
  (Store), `:1252-1284` (totals, meters), `:1684-1699` (Where you are, Ways
  through it), `:1843-1881` (attention map budget), `:3369-3400` (Your notes)
- Build: `.claude/skills/explore-pr/scripts/build.py:364-370` (`layer_of`),
  `:521-604` (`assemble`), `:2330-2355` (`with_page_models`)
- Prior skill plans with the same verification set:
  `meta/plans/2026-11-22-explore-pr-file-navigator.md`
