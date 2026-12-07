---
type: "plan"
id: "2026-12-05-explore-pr-context-in-place-and-tests-by-pins"
title: "explore-pr Context in Place and Tests Read by What They Pin Implementation Plan"
date: "2026-12-05T12:40:10+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
derived_from: ["codebase-research:2026-12-04-explore-pr-review-deck-effectiveness"]
relates_to: ["plan:2026-12-05-explore-pr-reading-plan", "plan:2026-12-05-explore-pr-review-pace", "plan:2026-12-05-decision-log-reviewable-by-construction", "plan:2026-12-05-explore-pr-streamed-deck-and-asking"]
tags: ["explore-pr", "skills", "code-review", "symbol-index", "tests"]
revision: "4cccc97fbd6be96af3dce13ce6a2e24af5777bc0"
repository: "accelerator"
last_updated: "2026-12-05T17:00:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# explore-pr Context in Place and Tests Read by What They Pin Implementation Plan

## Overview

This plan covers proposals 2 and 8 of the research.

The reviewer reads every changed line. They said a snippet fails them when
they need two things: the surrounding file, and the definitions of what the
snippet names. Sibling plan 3 already turns the tour into whole-file frames
with folds. This plan adds everything around those frames:

- **Context in place.**
  - Open the enclosing function or block of a passage, or the whole file,
    in one action, in place.
  - Peek any identifier to its definition, whether in a changed file or an
    unchanged one, and see where the PR uses it.
- **Tests read by what they pin.** Tests are 46% of #258's lines.
  - Each chapter's tests part opens with a pin map: what its tests pin, and
    what nothing pins.
  - Test passages are headed by what they pin.
  - Helpers and fixtures are explained once, where they are first used.
  - In a family of near-identical tests, every case after the first has
    its differing tokens marked and its shared skeleton dimmed. The margin
    note carries a table of the cases.

No line is hidden, folded away or skipped by this plan.

### Decisions agreed with the user

| Decision | Agreed |
|---|---|
| Symbol index | A stdlib regex heuristic behind a small `Declarations` reader. It covers Rust, Python, JS/TS, Go and shell. Block extents come from braces (skipping strings and comments) or from Python indentation. No ctags and no tree-sitter |
| Definitions in unchanged files | A local read of the head commit, capped. It must work in git, in jj colocated and in jj not colocated. It skips with a message when the head is not local |
| Families | Both kinds. The build **detects** families at a token similarity of at least 0.7 against the first case. A pass may **declare** a looser family with `family: true`, which the build verifies at a call-sequence ratio of at least 0.6, warning and naming each case that fails |
| Family display | In every case after the first, the differing tokens are marked and the shared skeleton is dimmed. Nothing is folded, and there is no table-only toggle |
| Pin grouping | A pin map at the head of each tests part. The passes are guided to order tests by what they pin, and the page draws a pin heading where the first pin changes. The build does not reorder |
| Helpers and fixtures | Found deterministically and shown once, at their first use in reading order. The explanation is the note of the passage that owns the helper |
| Unpinned items | Page flags in the tests part, the Tests catalogue, the Invariants filter and the Readiness invariants gate. They are not build warnings |
| "Used by" | Worked out lazily in the page from `diff.json`, as uses in the PR's changed files |
| Verdicts for a family | One `passage:<id>` verdict, which claims every case's lines |
| Phasing | Six phases in the order below, each mergeable on its own |

## Current State Analysis

All paths below are relative to `.claude/skills/explore-pr/`. `P` means
`assets/page.html` and `B` means `scripts/build.py`.

- **Code rows are built once per file.** `rowsOf(path)` (P:938-959)
  highlights each hunk's head and base text with `hlLines` and caches rows
  on `D[path]._rows`. Since `extract_diff.py` keeps every source file whole
  (`scripts/extract_diff.py:19,93`), every source file has one hunk.
  `codeSlice` (P:984-994), All files' `filePane` (P:2622-2659), design
  excerpts and plan 3's frames all draw from these rows.
- **A click in a code cell does nothing.**
  - Clicking `td.ln` marks lines (P:1172-1186).
  - `td.src` has no click handler, only text selection.
- **Peeks are generic.**
  - `PEEK_CARDS` (P:2812-2820) maps a kind to a card.
  - `peekContent` (P:2821-2827) adds a foot whose "Open in …" link reads
    `ITEM_HOMES[kind]` (P:1526-1534).
  - `openPeekFrom` (P:2865-2885) opens any `a[data-peek="kind:id"]`, as a
    popover on a wide screen and inline on a phone.
  - `placeInline` (P:2841-2845) appends the card into the nearest `li` or
    `td`. Inside a code table that would land in `td.src`, a `white-space:
    pre` cell.
- **The page loads two data files.** `boot` (P:3438-3460) loads
  `content.json`, then `diff.json`. The standalone build inlines both as
  `__EXPLORE_CONTENT` and `__EXPLORE_DIFF` (B:2374-2400). The hosted build
  writes them beside `index.html` (B:2403-2426).
- **Declarations are already found by a regex.** `criteria_map.py:45-48`
  matches `fn`, `def`, `func` and `function`. No skill script reads a local
  revision: `export_trees.py` fetches through `gh api`, and `head/` and
  `base/` hold only changed files.
- **Tests are named, not grouped.**
  - A chapter's `tests` list and each invariant's `pinnedBy` name tests as
    `path::name` (`reference/content-model.md:443-471`).
  - `Catalogue.tests` (`assets/catalogue.js:13-32`) lists every test named,
    with what names it.
  - The Tests view (P:2216-2225) shows criteria and that list.
  - The Invariants "Pinned" filter reads only `pinnedBy` (P:2190), and so
    does the readiness invariants gate (`assets/readiness.js:57-59`).
- **Plan 3 brings the structure this plan builds on**
  (`meta/plans/2026-12-05-explore-pr-reading-plan.md`):
  - phase 2 validates `pins` and emits `number`, `part` and `owns`;
  - phase 3 adds frames (`frameHtml`, `segmentHtml`, `marginNoteHtml`),
    the "Tests that pin it" heading, `tr.gap[data-unfold]` folds,
    `tr.gap[data-elsewhere]`, `registerPassageExtra`, `registerFrameExtra`
    and `api.passages`/`passageAt`/`frameOf`;
  - phase 4 draws All files as frames;
  - phase 5 adds `fixture` claims with `loadedBy`;
  - phase 6 adds `scripts/passages.py` and `data/passage-candidates.json`.
- **Plan 1b moves the tests part to its own pass.** A Sonnet
  tests-and-records pass writes `content/tests-<chapter>.json` as
  `{chapter, passages, tests}`, which the build appends as the chapter's
  tests part. It has its own brief, `reference/tests-pass-brief.md`, and a
  compact contract, `reference/contract/chapter.schema.json`. Plan 1b also
  marks moved rows inside `rowsOf`.
- **How the skill is tested.**
  - pytest and `node --test` under `tests/`.
  - `tests/test_build.py:234-249` lists each page model's node suite in
    `PAGE_MODEL_SUITES`.
  - `scripts/smoke.js` folds each probe into `report.ok` (smoke.js:1401).
  - `SKILL.md` is at its 360-line cap (`tests/test_documents.py:44`).

## Desired End State

- **Symbols.**
  - Every build writes a symbol index: the declarations in every changed
    file on both sides, with their block extents, plus the definitions
    outside the changed files that the PR's added lines call.
  - The standalone page inlines it, and the hosted layout writes
    `symbols.json`. The build notes it when it exceeds 300 KB.
- **Peek to definition.**
  - Every identifier with a known definition is a quiet link in every code
    row the page draws: tour frames, All files and design excerpts. Only a
    call-, type- or path-shaped use is linked, and never a name bound
    locally in the enclosing block, so a local `step` does not link to
    `fn step`.
  - Activating one opens a peek holding:
    - the definition's first lines;
    - where it lives, marked "unchanged by the PR" when it is outside the
      changed files;
    - "Open at definition";
    - "Used in this PR (n)" with links to each use: code uses in files of
      the definition's language, never prose, strings or comments, so
      `CHANGELOG.md` does not count as a use of `paced`.
  - Each frame head lists the identifiers its changed lines use, as peek
    links reachable from the keyboard.
- **Enclosing block and whole file.**
  - A passage whose enclosing function or block is partly folded offers
    "Open enclosing `fn serve`". It unfolds that block in place and
    outlines it.
  - Every frame head offers "Whole file", which unfolds the whole frame.
- **Tests by pins.**
  - Each chapter's tests part opens with a pin map. Every invariant,
    decision, abstraction, risk and criterion the chapter declares or pins
    is listed with its verdict mark and the test passages that pin it.
    Those nothing pins are flagged.
  - A pin heading opens each run of test passages that share a first pin.
  - The Tests catalogue gains "What the tests pin", with an "unpinned"
    filter.
  - The Invariants filter and the Readiness invariants gate count a
    passage's `pins` as pinning.
- **Helpers and fixtures once.** The first test passage in reading order
  that uses a helper or loads a fixture carries a "First used here" strip:
  a definition peek, plus the note of the passage that owns the helper.
- **Families.**
  - A test passage whose tests form a family carries emitted `cases` and
    `familyTable`. The table has a column per place the cases differ from
    the first, whether a token is replaced, added or dropped, and a case
    with nothing at a place shows "—".
  - In each case after the first, the page marks the differing tokens and
    dims the shared skeleton. The margin note carries the cases table.
  - A declared family that fails verification is a build warning naming
    the case.

Verify with "Verification commands": the smoke check against the fixture
deck and a copy of #258, and `mise run`.

### Key Discoveries

- **Measured on #258.**
  - Changed source files hold 34,490 head lines and about 2,800
    declarations. Compact, these come to about 125 KB, plus perhaps 20% for
    the base side.
  - Some identifiers on added lines are called (`name(`, `name!(`) or are
    type-shaped (`CamelCase`), and no changed file defines them. These
    resolve to 95 definitions in 73 unchanged files, keeping at most three
    definitions per name. Excerpts up to each block's end come to about
    20 KB.
  - Taking every identifier instead gives 4,453 definitions in 1,137
    files. The call- and type-shaped restriction is what keeps the export
    bounded.
- **Measured families on #258.** Adjacent test bodies at a token similarity
  of at least 0.7 form 39 families of three or more. They cover about 1,444
  of 13,154 test-function lines. One example is `fetch_doi.rs:474-556`:
  four ticket-mismatch cases that differ in the seeded binding and the
  expected error. Families are one lever among three. Pin grouping and
  helpers explained once carry most of proposal 8's gain.
- **This repository's own workspace is the hard case.**
  `cli/vcs/src/mode.rs:47-62` says jj wins when a jj workspace exists. A
  checkout is `jj-colocated` only when git's root is the same directory.
  - This workspace is a jj secondary workspace nested inside a git
    checkout, so its mode is `Jj`.
  - A bare `git` here talks to the *parent* repository.
  - `git ls-tree <rev>` and `git grep <rev>` take paths relative to the
    current directory, so from a nested directory they silently return
    nothing.
  - A git reader must use `git -C <toplevel>`, `--full-tree` and `:(top)`
    pathspecs. A jj reader must run from `jj root` with `root-glob:`
    filesets.
- **jj reads a whole revision in one call.** jj 0.43's
  `jj file show -r <rev> -T '<header template>' 'root-glob:**/*.rs' …`
  prints every matching file, each preceded by a rendered header. At #258's
  head, 1,724 `.rs` and `.py` files (16 MB) came back in about 0.2 s. No
  process per file is needed.
- **The `accelerator vcs` CLI cannot read a revision.** It has `detect`,
  `status`, `log`, `root` and `guard`. The export script therefore detects
  the mode itself, by the same rule as `mode.rs`.
- **Inline peeks need a code case.** On a phone, `placeInline` appends the
  card to the nearest `td`. From a code link, the card must go in a new
  `tr` after the row instead.
- **Scripts import their siblings.** `recover_head.py` imports `build`, and
  `export_commits.py` imports `export_trees`. So `build.py` may import
  `symbols` and `test_families` the same way.

## What We're NOT Doing

- No ctags, tree-sitter, language server or type inference. A name with
  several definitions shows them all, ranked, up to five.
- No identifier links in By commit's rows (`commitRowsHtml`). That view
  keeps its own rows.
- No folding of family cases and no table-only view. Every line stays
  shown.
- No reordering of passages by the build. Ordering by pin is guidance to
  the passes.
- No per-case verdicts. A family is one passage with one verdict.
- No new readiness gate. The invariants gate's notion of "pinned" widens.
- No build warning for an item nothing pins. That is a property of the PR,
  shown in the page.
- No `accelerator vcs` subcommand. The export script reads revisions
  itself.
- No change to how `export_trees.py` fetches, and no extra files in `head/`
  or `base/`. Outside definitions travel as excerpts.
- No rewrite of existing workspaces under `.accelerator/tmp/`.

## Implementation Approach

- **Test-first.** Each phase lists its failing tests first:
  - pytest for the Python modules and the build;
  - a `node:test` suite for each pure page model, in the UMD form of
    `assets/saving.js`, registered in `PAGE_MODEL_SUITES` and
    `with_page_models`;
  - a smoke probe folded into `report.ok`.
- **Pure logic in models.** The Python modules `scripts/symbols.py`,
  `scripts/export_definitions.py` and `scripts/test_families.py` own the
  language heuristics and the family alignment. The page models
  `assets/symbol-index.js` and `assets/test-pins.js` own lookup, ranking,
  uses, pin maps and first uses. `page.html` only draws.
- **Fixture deck.** Plan 3's `tests/fixtures/plan-deck/` grows:
  - a Rust file with an `impl` and a function a test calls;
  - a test file with a helper and a four-case family;
  - a fixture file;
  - an invariant that nothing pins.
- **Code style.** No comments in code. Names follow the domain: symbol,
  declaration, definition, use, enclosing block, pin, pin map, first use,
  helper, fixture, family, case, skeleton, difference. Lines stay within 80
  columns.

### Landing order

| Phase | Lands after | Why |
|---|---|---|
| 1 Symbol index and peek to definition | nothing | touches `rowsOf` with one call, the peek machinery and `boot` |
| 2 Definitions outside the changed files | phase 1 | merges into the index |
| 3 Enclosing block and whole file | phase 1; plan 3 phase 3 (All files once plan 3 phase 4 lands) | `registerPassageExtra`, `registerFrameExtra`, frames and folds |
| 4 Tests grouped by what they pin | plan 3 phases 2 and 3; plan 1b's tests pass phase, for its brief | `pins`, `part` and the tests part heading; `tests-pass-brief.md` |
| 5 Helpers and fixtures explained once | phases 1 and 4; plan 3 phase 5 for `loadedBy` (optional) | uses the symbol index and pin order |
| 6 Test families | phases 1 and 4; plan 3 phase 6 for candidates (optional); plan 1b's contract phase | test declarations; the tests part; `chapter.schema.json` |

### Sections each phase changes (for ordering landings with sibling plans)

| File | Phase | Sections | Shared with |
|---|---|---|---|
| `scripts/symbols.py` | 1 | new | none |
| `scripts/build.py` | 1 | new section "Symbols": `SYMBOLS_BUDGET`, `symbol_index`, `symbols_note`; `standalone` and `hosted` gain `symbols=` (as `commits=`); `main` (index, note, hosted file list); `with_page_models` (`SYMBOL_INDEX_MODEL`) | 1a, 3, 4 and 5 add `with_page_models` constants: independent lines |
| `scripts/build.py` | 2 | `symbol_index` reads `data/outside-definitions.json` | none |
| `scripts/build.py` | 4 | new `pinned_in`, `tests_held`; `assemble` takes the symbol index and emits `pinnedIn` on declared items and criteria and `testsHeld` on test passages, after plan 3's `readingPlan`; `main` builds the index before `assemble` | plan 3 phase 2 `assemble`; plan 4 phase 2 `assemble`: adjacent insertions |
| `scripts/build.py` | 6 | new section "Families": `family_of`, `family_warnings`; `assemble` emits `cases` and `familyTable` on test passages; `check` gains `family_warnings`; `TEXT_FIELDS`/`VOCABULARY` untouched (`family` is a boolean) | plan 3 `check`; plan 4 phase 3 `check`; plan 5 phase 4 `check`: one call each |
| `scripts/export_definitions.py` | 2 | new | none |
| `scripts/test_families.py` | 6 | new | none |
| `scripts/passages.py` | 6 | each test candidate gains `family` (`"detected"` when its tests form one) | plan 3 phase 6 owns the script |
| `assets/symbol-index.js` | 1, 2, 3 | new (1); `of` merges `outside`, `usesOf` takes a definition (2); `enclosing` (3) | none |
| `assets/test-pins.js` | 4, 5 | new (4); `firstUses` (5) | none |
| `assets/catalogue.js` | 4 | `tests()` names `passage:<id>` | plan 4 phase 3 `of()` (decisions gain `log`): different function |
| `assets/readiness.js` | 4 | `invariants` gate: "pinned" reads `pinnedIn` too | plan 4 phase 3 adds `decisionLogGate` and a `gates()` entry; plan 5 phase 1 edits the `chapters` gate: different gates |
| `assets/page.html` | 1 | `rowsOf` (one call, `SymbolIndex.linkIdentifiers`, beside plan 1b's moved-row mark); `PEEK_CARDS` (`symbol`); `peekContent` (takes the link; symbol foot); `openPeekFrom` (passes the link); `placeInline` (code-row case); `boot` (loads `symbols.json` beside `diff.json`); `api()` (`symbols`); CSS `.sym` | plan 1b `rowsOf`/`rowHtml`; plan 5 phase 2 `boot`; plan 1a phase 4 `openPeekFrom` (activity hook): one line each |
| `assets/page.html` | 2 | the symbol card: `symbolCard`, `definitionExcerpt`, `definitionFoot`, new `outsideExcerpt` and `symbolPlace` | none |
| `assets/page.html` | 3 | extras registered after `window.ExplorePR`: `enclosing`, `whole-file`, `definitions`; CSS `.enclosing-outline` | plan 5 phase 4 registers `ask` there: independent |
| `assets/page.html` | 4 | `vChapter` tests part: `pinMapHtml` after the "Tests that pin it" heading; `frameHtml`: `pinHeadingHtml` before a tests-part segment whose first pin changes; `vTests` ("What the tests pin"); `vInvariants` `pinned`; `BLANK_FILTERS.tests` | plan 3 phase 3 owns `vChapter`/`frameHtml`; plan 5 phase 1 adds a pending branch at the top of `vChapter`: different places |
| `assets/page.html` | 5 | `firstUses` passage extra registration | none |
| `assets/page.html` | 6 | `cases` passage extra registration; `markFamilies` in `after.tour` and after `filePane`; CSS `.family-diff`, `.family-skeleton` | plan 1a phase 4 and plan 3 phase 3 edit `after.tour`: one call |
| `reference/content-model.md` | 1, 2 | new section "Symbols and context" (after "Anchors"); workspace tree (`data/outside-definitions.json`) | plan 4 adds "The decision log" after "Anchors": place this one after it |
| `reference/content-model.md` | 4, 5, 6 | "The reading plan" (plan 3): new paragraphs "What the tests pin", "First used here", "Families"; the chapter schema's passage `family` | plan 3 phases 2 and 6 |
| `reference/contract/chapter.schema.json` | 6 | `family` already described by plan 1b; add the emitted-field note if absent | plan 1b |
| `reference/re-running.md` | 2 | "When the head has moved", step 2 | none |
| `reference/tests-pass-brief.md` | 4, 6 | order by pins, helpers first (4); `family: true` and when to declare it (6) | plan 1b owns the brief |
| `reference/reading-pass-brief.md` | 4 | one sentence: test passages are ordered by what they pin | plans 3 (6), 4 (2), 5 (3) |
| `reference/page.md` | 1–6 | Guided tour, All files, Tests and Invariants rows; bundled-files rows | 1a, 3, 4, 5 add rows |
| `SKILL.md` | 1 | step 10 Hosted: "with `content.json`, `diff.json` and, when it was written, `commits.json`" becomes "with every `.json` file the build names" (same lines) | plans 1a (phase 4) and 5 (phases 3, 5) edit the same bullet |
| `SKILL.md` | 2 | step 4: one command line; the paragraph after the block reflowed to save one line (`:196-199`); net zero | plan 3 phase 6 and plan 4 phase 2 add step-4 lines and edit that paragraph |
| `scripts/smoke.js` | 2 | `SYMBOLS_PROBE` passes `usesOf` the link's first definition | none |
| `scripts/smoke.js` | 1, 3, 4, 5, 6 | `SYMBOLS_PROBE`, `CONTEXT_PROBE`, `PINS_PROBE`, `FIRST_USES_PROBE`, `FAMILIES_PROBE`, each folded into `report.ok` | 1a, 3, 5 add probes |
| `tests/conftest.py` | 1 | `script` puts `scripts/` on `sys.path` so `build` can import its siblings | none |
| `tests/test_build.py` | 1, 4 | `PAGE_MODEL_SUITES` (`symbol-index`, `test-pins`); both-layouts tests | 1a, 3, 4, 5 add suites |
| `tests/fixtures/plan-deck/` | 1, 4, 5, 6 | grows as described above | plan 3 owns it |

## Interfaces this plan defines

### 1. The symbol index (`symbols.json`, `window.__EXPLORE_SYMBOLS`)

```jsonc
{
  "files": ["cli/research/src/sources/serving.rs", "…"],
  "declarations": [
    [0, "new", 121, 160, "function", "serve", "Service"],
    [3, "new", 836, 851, "test", "public_pool_calls_start_…", ""]
  ],
  "outside": [{
    "path": "cli/research/src/project.rs", "line": 40, "end": 58,
    "kind": "function", "name": "new", "qualifier": "Project",
    "text": "pub fn new() -> Self {\n…"
  }],
  "dropped": { "outside": 0, "old": 0 }
}
```

- **A declaration** is `[file index, side, line, end, kind, name,
  qualifier]`.
  - `end` is the last line of its block. A declaration with no body has
    `end` equal to `line`.
  - `kind` is one of `function`, `type`, `trait`, `constant`, `module`,
    `macro`, `class` or `test`.
  - `qualifier` is the enclosing `impl`/`trait` type or Python class, or
    `""`.
- **`outside`** is written in phase 2: definitions in files the PR does not
  change, each with its excerpt `text`.
- **`dropped`** says what the 300 KB budget left out. Outside excerpt
  texts go first, then base-side declarations. The build notes it.

### 2. `SymbolIndex` (`assets/symbol-index.js`)

```js
const SymbolIndex = {
  of(raw) { ... },
  definitionsOf(index, name, from) { ... },
  usesOf(index, diff, definition) { ... },
  enclosing(index, path, side, start, end) { ... },
  linkIdentifiers(index, html, path, side) { ... },
  usedIn(index, diff, path, keys) { ... },
};
```

- **`definitionsOf(index, name, from)`.** `from` is
  `{ path, side, qualifier }`. It returns at most five definitions,
  ranked:
  1. a matching qualifier (`Type::new(` at the use);
  2. the same file;
  3. the longest shared directory prefix;
  4. changed files before outside ones.
- **`usesOf(index, diff, definition)`.** It returns
  `{ total, uses: [{ path, line }], sharedBy }`, at most 50 uses. It scans
  head lines of changed files **in the definition's language** (by the
  `Declarations` reader's suffix families), at word boundaries, **outside
  strings and comments** (the reader's lexer, already used for block ends),
  leaves out the declaration lines, and is memoised per definition. Prose
  files such as `CHANGELOG.md` and the Markdown under `skills/` are never
  scanned. A line counts only when a use on it **can be that definition**:
  - a definition with a qualifier (a method in an `impl` or class) counts
    path-qualified uses `Qualifier::name` or `Qualifier.name` (and
    `Self::name` inside a declaration of that qualifier), plus method calls
    `.name(` in a file that holds no other definition of the name, unless
    it holds this one;
  - a free function or a type counts bare uses in a file that holds no other
    unqualified definition of the name, unless it holds this one, and paths
    through its module (`module::name`, where `module` is a directory or the
    stem of its file); a use through a value (`.name`) counts only when no
    definition of the name has a qualifier;
  - `sharedBy` is how many head-side or outside definitions share the name,
    and the card says "name shared by k definitions" when it is above one.

  *Deviation, approved by the coordinator during phase 2:* phase 1 counted
  every use of the bare name, so `new` showed 702 uses on #258.
- **`enclosing(index, path, side, start, end)`.** It returns the smallest
  declaration block with `line ≤ start` and `end ≥ end`, or `null`.
- **`linkIdentifiers(index, html, path, side)`.** It rewrites highlighted
  HTML. It wraps an identifier that has a definition in
  `<a class="sym" data-peek="symbol:<name>" tabindex="-1">` only when the
  use is **shaped like what it links to**:
  - call-shaped (`name(`, `.name(`, `name!(`) for a function or method;
  - type-shaped (an upper-case initial) for a type, trait or enum;
  - path-qualified (`Type::name`, `module::name`) for either.

  It never links a name bound in the enclosing block: a `let` binding, a
  parameter, a closure argument or a pattern binding, read from the
  `Declarations` reader's block extents. So `step` the local variable is
  plain text, while `step(` still links to `fn step`. It never touches
  text inside tags, or inside `hljs-string` or `hljs-comment` spans.
- **`usedIn(index, diff, path, keys)`.** It returns the names with a
  definition used on the given changed line keys, in first-use order.

### 3. Fields this plan adds to passages and declared items

| Field | On | Authored or emitted | Meaning |
|---|---|---|---|
| `family` | test passage | authored, `true` | The pass declares the passage's tests a family; the build verifies it |
| `cases` | test passage | emitted | `[{ name, line, end, likeness, differs: [[line, from, to]] }]`, first case first; `differs` is in head lines and character columns |
| `familyTable` | test passage | emitted | `{ columns: ["SeededTicket::absent(&…, 20, 10)"], rows: [{ name, values: ["doi_binding(PROCEEDINGS)"] }] }`; a column per place a case differs from the first (replaced, added or dropped tokens), `"—"` where a case has nothing there; absent only above six columns |
| `familyKind` | test passage | emitted | `detected` or `declared` |
| `pinnedIn` | invariant, decision, abstraction, risk, criterion | emitted | ids of the test passages whose `pins` name it |
| `testsHeld` | test passage | emitted | `[{ name, line }]`: the test declarations inside its span, from the symbol index |

### 4. Page extras this plan registers

| Id | Through | Draws |
|---|---|---|
| `enclosing` | `registerPassageExtra` | "Open enclosing `<kind> <name>`" when that block is partly folded |
| `whole-file` | `registerFrameExtra` | "Whole file" or "Fold to passages" |
| `definitions` | `registerFrameExtra` | a disclosure listing the symbols the frame's changed lines use, as peek links |
| `first-uses` | `registerPassageExtra` | "First used here": helpers and fixtures |
| `cases` | `registerPassageExtra` | the cases table, or "N cases; differences from the first marked" |

---

## Phase 1: Symbol index and peek to definition

### Overview

The build indexes the declarations in every changed file, on both sides.
The page turns every identifier with a known definition into a quiet peek
link. The card shows the definition, where it lives, and where the PR uses
it. This phase needs nothing from plan 3: it works on today's stops, All
files and design excerpts, and it carries over to frames because they draw
from `rowsOf`.

### Failing tests first

#### 1. `tests/test_symbols.py` (new)

- **Declarations.**
  - `a rust function, struct, enum, trait, type alias, const, static, mod and
    macro_rules are declarations of their kinds`
  - `a function inside an impl block is qualified by the implemented type`:
    `impl Service { pub fn serve(` → `("serve", "Service")`, and
    `impl Port for Service {` qualifies by `Service`.
  - `a python def inside a class is qualified by the class, and a top-level
    def is not`
  - `javascript and typescript function, class, const arrow functions,
    interface and type are declarations`
  - `go func with a receiver is qualified by the receiver's type`
  - `a shell function is a declaration`
  - `a rust #[test] function, a python test_ def and a javascript test( or
    it( call are tests`
  - `a declaration inside a string or a comment is not one`
- **Block extents.**
  - `a brace block ends at its matching brace, skipping braces in strings,
    raw strings, char literals and comments`
  - `a lifetime such as 'a is not a char literal`
  - `a python block ends before the first non-blank line indented no
    deeper than its def`
  - `a declaration with no body ends on its own line`: `type X = Y;`,
    `const N: u32 = 3;`
  - `an unbalanced file still yields every declaration, each ending on its
    own line where no match is found`
- **The index.**
  - `the index lists each changed file once and each declaration by file
    index`
  - `declarations of the base side are indexed for files the PR changes or
    deletes`
  - `a binary file and a file kept in part are not indexed`: `full: false`
    in `diff.json`.

#### 2. `tests/test_build.py`

- `test_the_build_writes_the_symbol_index_beside_the_diff`: `hosted` writes
  `symbols.json`, and `standalone` inlines `window.__EXPLORE_SYMBOLS`.
- `test_an_index_over_the_budget_drops_base_declarations_and_says_so`: with
  `SYMBOLS_BUDGET` patched low, `dropped.old > 0` and a `Note` names it.
- Add `"symbol-index"` to `PAGE_MODEL_SUITES`.
- `test_both_layouts_carry_the_page_models_the_reviewer_works_through`
  gains `SymbolIndex`.

#### 3. `tests/symbol-index.test.js` (new)

- `definitions are ranked by qualifier, then file, then directory`
- `a name with more than five definitions shows the best five`
- `uses of a name leave out its declaration lines and stop at fifty`
- `uses in prose files, strings and comments are not counted`: a
  `CHANGELOG.md` line and a Rust comment both naming `paced` add nothing
  to `usesOf(…, "paced")`.
- `identifiers are linked outside tags, strings and comments only`: input
  is `hljs` output for a Rust line holding a string with the same name.
- `an identifier with no definition is left as text`
- `a local binding that shares a function's name is not linked`: in
  `let step = 3; step(…)`, the first `step` is text and the second links.
- `a lower-case name in value position is not linked to a type or
  function`: only call-, type- and path-shaped uses link.
- `the names a set of changed lines uses come in order of first use`

#### 4. `scripts/smoke.js`, new `SYMBOLS_PROBE`

Run against the fixture deck:
- an identifier in a tour code row is an `a.sym`, and activating it opens a
  `.peek` holding the definition's lines;
- "Used in this PR" lists at least one use, and its link opens the file at
  that line;
- at phone width the card opens in a `tr` after the row, and nothing
  scrolls sideways;
- clicking a line number still marks the line, and selecting text in a row
  opens no peek.

### Changes required

#### 1. Declarations

**File**: `scripts/symbols.py` (new)

```python
@dataclass(frozen=True)
class Declaration:
    line: int
    end: int
    kind: str
    name: str
    qualifier: str


@dataclass(frozen=True)
class Language:
    suffixes: tuple[str, ...]
    declarations: tuple[tuple[re.Pattern, str], ...]
    qualifiers: tuple[re.Pattern, ...]
    tests: tuple[re.Pattern, ...]
    blocks: Callable[[list[str], int], int]


LANGUAGES = (RUST, PYTHON, SCRIPT, GO, SHELL)


def language_of(path: str) -> Language | None: ...
def declarations(path: str, lines: list[str]) -> list[Declaration]: ...
def brace_block_end(lines: list[str], start: int) -> int: ...
def indented_block_end(lines: list[str], start: int) -> int: ...
def index(diff: dict) -> dict: ...
```

- `brace_block_end` scans characters with a small state machine: code,
  line comment, block comment, string, raw string (`r#"…"#`) and char
  literal, where `'a` followed by an identifier character and no closing
  quote is a lifetime.
- Qualification keeps a stack of open `impl`/`trait`/`class` blocks with
  their extents.
- `index(diff)` reads each entry's head and base text from its hunks, as
  `head_text` does (B:2028). It returns the `files`/`declarations` shape
  above. It skips entries with `binary` or `full: false`.

#### 2. Build

**File**: `scripts/build.py`, new section "Symbols" after "Anchors"

```python
SYMBOLS_BUDGET = 300_000


def symbol_index(diff: dict, outside: list[dict]) -> dict: ...
def within_budget(index: dict) -> dict: ...
def symbols_note(index: dict) -> list[Note]: ...
```

- `main` builds the index after `assemble`, from `diff.json` (and, from
  phase 2, `data/outside-definitions.json`). It adds `symbols_note` to the
  notes.
- `standalone` and `hosted` take `symbols=` as they take `commits=`.
  `hosted` writes `symbols.json`, and its summary line names every file it
  wrote.
- `with_page_models` adds `SYMBOL_INDEX_MODEL`.

**File**: `tests/conftest.py`: `script` inserts `SCRIPTS` at the front of
`sys.path` before loading, so `build` can import `symbols`.

#### 3. Page model

**File**: `assets/symbol-index.js` (new), as in Interface 2, without
`enclosing` until phase 3.

#### 4. Page

**File**: `assets/page.html`

- **`boot`.** After `D` loads, `S = SymbolIndex.of(window.__EXPLORE_SYMBOLS
  || await fetchJson('symbols.json', { files: [], declarations: [] }))`. A
  missing file is an empty index, so older hosted decks still work.
- **`rowsOf`.** It wraps each side's highlighted lines once:
  `SymbolIndex.linkIdentifiers(S, html, path, side)`. This sits beside plan
  1b's moved-row mark. It is the only line of `rowsOf` this plan changes.
- **`PEEK_CARDS.symbol(name, link)`** draws `symbolCard`:
  - the ranked definitions, each with its path and line;
  - the first twelve lines, from `codeSlice` for a changed file, or
    highlighted `text` for an outside one;
  - a "+N more lines" note;
  - "Used in this PR (n)", a list of `locBtn`s.
- **`peekContent(kind, id, link)`** passes `link` to the card. For
  `symbol`, the foot holds Close and "Open at definition"
  (`data-open`/`data-line`). `openPeekFrom` passes its `link`.
- **`placeInline`.** A link inside `.code` gets the card in a new
  `<tr class="anno peek-row"><td colspan="4">` after its row.
- **CSS `.sym`.** It inherits its colour, with a dotted underline on hover
  and focus only.
- **`api()`** gains `symbols: () => S`.

#### 5. Documents

- **`reference/content-model.md`**, new section "Symbols and context":
  - what is indexed;
  - which languages and kinds;
  - that it is built, never authored;
  - the budget.
- **`reference/page.md`.** Guided tour and All files rows mention peeking
  an identifier. Bundled-files rows cover `symbol-index.js` and
  `scripts/symbols.py`.
- **`SKILL.md` step 10 Hosted.** The supporting-file list becomes "every
  `.json` file the build names" (same lines).

### Success criteria

#### Automated verification

- [x] Every command under "Verification commands" passes, including
  `test_symbols.py` and `symbol-index.test.js` through
  `PAGE_MODEL_SUITES`. (`mise run check` passed; the bare `mise run` is
  left to the coordinator.)
- [x] The smoke check against the fixture deck reports `"ok": true` with
  `symbols` holding. (Run against the #258 copy: the fixture deck does not
  exist yet.)
- [x] Building a copy of `.accelerator/tmp/explore-pr-258` writes a
  `symbols.json` under 300 KB with no `dropped`. The standalone page grows
  by less than 5%. (192,913 bytes; the page grows by about 3%.)

#### Manual verification

- [x] In #258's `engine` chapter, `serve`, `Service` and `RequestKey` peek
  to their definitions, and `Project::new` shows the qualified one first.
  (See the notes: the engine chapter's `serve(` calls a parameter and
  rightly stays text, `Service` and `Project::new` were checked in the
  `services` and `proof` chapters, and no passage shows `RequestKey`.)
- [x] Peeking never moves the page, and Esc returns focus to the code.
- [x] Code rows look the same until hovered.

### Implementation notes

- **Base declarations kept only where they matter.** Indexing every base
  declaration put #258's index at 314 KB, over budget. A base declaration
  is now indexed only where the head has no twin of it (same kind, name and
  qualifier in that file) or where its block holds a removed line. That
  brings #258 to 193 KB with nothing dropped. Removed rows still find their
  enclosing block and any removed definition.
- **The index carries its lexicons.** `symbols.json` gains `languages`:
  each language's suffixes, comments and quotes. `SymbolIndex` lexes
  strings and comments for `usesOf` and `usedIn` from it, so the language
  rules live only in `symbols.py`. `outside` is `[]` and `dropped.outside`
  is 0 until phase 2.
- **Bindings, reconciled with the listed test.** A parameter, a closure
  argument or a `let` bound to a closure never links, even when called: on
  #258, `serve(&attempts)` in `served_when` calls a parameter, and linked to
  an unrelated `fn serve` before this. Other locals (`let`, loop variables,
  patterns) link only where called, as the test `let step = 3; step(…)`
  requires.
- **Ranking.** A definition on the use's side ranks right after the
  qualifier match, so a removed `Unavailable::new` in the use's own file
  ranks after the head's one.
- **Links carry their site.** Each `a.sym` has `data-from="<file>:<side>:
  <qualifier>"`; `SymbolIndex.useSite` reads it for `definitionsOf`.
  `linkIdentifiers` takes a file side's highlighted lines as an array.
- **Page.** `.code tr.anno td` became `.code tr.anno > td`, so a peek's
  code inside a code row keeps its code font and spacing. `closePeek`
  removes the `tr.peek-row`. A click on `a.sym` while text is selected
  opens nothing. `peekContent` gained a `peekFoot` helper; the rest is as
  planned. `boot` gained the one `symbols.json` line plus `fetchJson` and
  `NO_SYMBOLS` defined just before it.
- **Smoke.** `SYMBOLS_PROBE` runs wide, and `symbolsPhoneProbe(chapter)`
  runs at phone width; both fold into `report.ok` as `symbols`.
- **`usesOf` counts by name.** It follows the rule as written (word
  boundaries in code), so `new` counts 702 uses on #258 whatever its
  qualifier. Phase 2 replaces this with uses that can be the definition.
- **Not run.** The fixture deck (plan 3's) does not exist yet, so the
  smoke ran against the #258 copy only. A hosted check over a local HTTP
  server (with and without `symbols.json`) was refused by the permission
  classifier; `fetchJson` falls back to an empty index on any failure.

---

## Phase 2: Definitions outside the changed files

### Overview

A step-4 script reads the head commit from the local repository through jj
or git. It writes the definitions of names that the PR's added lines call,
or name as types, and that no changed file defines. The build merges them
into the index, and the card marks them "unchanged by the PR". When the
head is not local, the script says so and writes nothing.

### Failing tests first

#### 1. `tests/test_export_definitions.py` (new)

Each test builds a small repository in `tmp_path` with a changed file that
calls `Project::new()` and uses `Clock`, and an unchanged file declaring
both. It is skipped when the tool it needs is missing.

- **Finding the checkout.**
  - `a git checkout is read through git`
  - `a jj repository that is not colocated is read through jj`: `jj git init
    --no-colocate`
  - `a colocated jj repository is read through jj`: `jj git init
    --colocate`
  - `a jj workspace nested inside an unrelated git checkout is read through
    jj, not the outer git`: the outer git repository holds a different
    `project.rs`, and the export must not see it.
  - `run from a subdirectory, the git reader still sees the whole tree`
  - `with neither jj nor git the export says so and writes nothing`: exits
    0.
  - `a head the repository does not hold is named, with how to fetch it,
    and nothing is written`
- **What is exported.**
  - `a called name and a type-shaped name no changed file defines are
    exported with their excerpt`
  - `a name a changed file defines is not exported`
  - `a plain lowercase identifier that is never called is not exported`
  - `a name with more than three definitions outside is left out and
    counted as ambiguous`
  - `a definition is only exported from a file of the same language as its
    use`
  - `an excerpt stops at its block's end or at forty lines`
  - `files under the workspace's tmp directory, vendor and node_modules are
    never read`

#### 2. `tests/test_build.py`

- `test_outside_definitions_join_the_index_with_their_excerpts`
- `test_outside_excerpts_are_dropped_first_when_the_index_is_over_budget`

#### 3. `tests/symbol-index.test.js`

- `a changed definition ranks before an outside one`
- `an outside definition carries its excerpt`

#### 4. `tests/test_documents.py`

- `test_the_extract_step_exports_the_definitions_the_change_uses`: step 4
  names `export_definitions.py`, and `SKILL.md` stays within 360 lines.

### Changes required

#### 1. Reading a revision

**File**: `scripts/export_definitions.py` (new)

```text
Usage: export_definitions.py WORKSPACE
Writes WORKSPACE/data/outside-definitions.json.
```

```python
class Checkout(Protocol):
    def holds(self, revision: str) -> bool: ...
    def sources(
        self, revision: str, suffixes: Iterable[str]
    ) -> Iterator[tuple[str, str]]: ...


class JjCheckout:
    root: Path


class GitCheckout:
    toplevel: Path


def checkout_at(start: Path) -> Checkout | None: ...
def wanted_names(diff: dict) -> dict[str, set[str]]: ...
def outside_definitions(
    checkout: Checkout, head: str, diff: dict, skipped: list[str]
) -> list[dict]: ...
```

- **`checkout_at(start)`** follows `cli/vcs/src/mode.rs`. If `jj root`
  succeeds, it returns a `JjCheckout` at that root, whether colocated or
  not. Otherwise, if `git rev-parse --show-toplevel` succeeds, it returns a
  `GitCheckout`. Otherwise it returns `None`.
- **`JjCheckout`.**
  - `holds` runs `jj log --ignore-working-copy -r <head> --no-graph -T
    commit_id`.
  - `sources` runs one `jj file show --ignore-working-copy -r <head> -T
    '"\0\0explore-pr " ++ path ++ "\n"' 'root-glob:**/*.rs' …` from the
    root, and splits on the header.
- **`GitCheckout`.**
  - `holds` runs `git -C <toplevel> cat-file -e <head>^{commit}`.
  - `sources` runs `git -C <toplevel> ls-tree -r --full-tree --name-only
    <head>`, then streams the matching paths through one
    `git cat-file --batch`.
- **Never read** paths matching `SKIPPED_DIRECTORIES` (`.git`, `.jj`,
  `node_modules`, `target`, `.venv`, `vendor`) or the configured tmp
  directory.
- **`wanted_names`** gathers, per language, names on **added** lines that
  are called (`name(`, `name!(`) or type-shaped (`CamelCase`), minus the
  names a changed file declares.
- **`outside_definitions`** uses `symbols.declarations` on each source
  text:
  - it keeps declarations of wanted names in files the PR does not change,
    at most three per name;
  - it records ambiguous names in `skipped`;
  - it cuts each excerpt at its block's end or 40 lines.
- **Output.** `{ "head": "<sha>", "definitions": [...], "ambiguous":
  [...] }`. The script prints one line: counts, or the reason it skipped.

#### 2. Build

`symbol_index` reads `data/outside-definitions.json` when its `head` equals
`pr.head`. When the head has moved since, it adds a `Note`: "outside
definitions are from `<sha>`; re-run `export_definitions.py`". The stale
file is not used.

#### 3. Page

`symbolCard` marks an outside definition "unchanged by the PR". It shows
its excerpt highlighted, and links "on GitHub ↗" with `ghLink(path, line,
end)` in place of "Open at definition".

#### 4. Documents

- **`SKILL.md` step 4.** After the `export_trees.py` line, add
  `python3 {skill dir}/scripts/export_definitions.py {workspace}`. Reflow
  "Skip the last two commands when there is no review or no criterion map;
  the criteria map resolves tests in the head tree, so a test the PR does
  not touch stays unresolved." into one fewer line, so the change is net
  zero.
- **`reference/content-model.md`.** The workspace tree gains
  `data/outside-definitions.json`. "Symbols and context" gains a paragraph
  on what reaches outside the changed files, how jj and git are read, and
  what is skipped.
- **`reference/page.md`.** A bundled-files row for
  `scripts/export_definitions.py`.
- **`reference/re-running.md`.** The step that re-exports trees after a
  head move also re-runs `export_definitions.py`.

### Success criteria

#### Automated verification

- [x] Every command under "Verification commands" passes. The jj and git
  cases run wherever jj and git are installed: both are pinned in
  `mise.toml`, so CI runs them. (All 18 export cases ran, none skipped;
  `mise run check` and `test:unit:tasks` passed; the fixture deck does not
  exist yet, and the bare `mise run` is left to the coordinator.)
- [x] From this repository's workspace (jj, not colocated, nested inside a
  git checkout), `python3 .claude/skills/explore-pr/scripts/export_definitions.py
  <copy of explore-pr-258>` exports about 95 definitions for #258's head
  in under 5 seconds. (44 definitions in 36 files in 2.9 s: fewer than
  95 by design, see the notes. The index is 207 KB with nothing dropped.)

#### Manual verification

- [ ] In #258's `doi` tests, `Project::new` and `MockHTTPServer::start` peek
  to excerpts marked "unchanged by the PR". (Not meetable: #258 changes
  both files that define them. `Lock` in the `services` chapter peeks
  instead to `cli/design/src/executor/ports.rs:61`, marked, with its
  excerpt and "on GitHub ↗".)
- [x] With the head commit not local, the script names it and suggests
  `jj git fetch` or `git fetch`, and the build still exits 0.

### Implementation notes

- **The script takes the head.** `export_definitions.py WORKSPACE HEAD`:
  step 4 runs before `explore.json` holds `pr.head`, so step 4 passes
  `{head sha}`. It runs from the repository root and finds the checkout
  from the current directory.
- **What a use wants.** Measured on #258, name-only matching linked
  `.len()` to `FileTable::len` and `#[derive(` to `fn derive`. So:
  - a method call through a value (`.name(`) and a Rust attribute want
    nothing, and a declaration's own name is not a use;
  - a bare call wants a free function, class or type; `Type::name(` wants
    that qualifier; `module::name(` wants a free function in a file under
    that module; `name!(` wants a macro; a `CamelCase` name wants a type,
    trait or class;
  - a name counts as defined by a changed file only with the same
    qualifier, so `Project::new` is still wanted when another `new` changed.

  On #258 this gives 44 definitions in 36 files, not about 95, and 1
  ambiguous name (`Deadline`).
- **Checkouts.** `Checkout` has `root` and `fetch_command` for both
  readers; the missing-head message suggests the reader's own fetch.
  `Reading` holds the suffixes and the workspace's tmp directory (the
  workspace's parent, when it is inside the checkout). `outside_definitions`
  takes the workspace, not a `skipped` list, and returns
  `OutsideDefinitions(definitions, ambiguous)`.
- **Budget.** Over 300 KB the build empties the outside excerpts first
  (`dropped.outside` counts them; the definitions still link and open on
  GitHub), then drops base declarations. Each cut has its own note.
- **Page.** `SymbolIndex.of` merges `outside` as definitions with
  `changed: false` and `text`. `usesOf` takes a definition (see Interface
  2). The card shows an outside definition's path with "unchanged by the
  PR" in place of a file button, its first twelve lines highlighted, and
  "on GitHub ↗" in the foot. A shared name adds "`new`: name shared by 34
  definitions; counting only the uses that can be this one". On #258,
  `Project::new` now counts 137 uses, not 702.
- **Not meetable.** #258 changes the files that define `Project::new`
  and `MockHTTPServer::start`; the manual check used `Lock` instead.
- **Not run.** The fixture deck does not exist yet. Hosted check:
  coordinator runs before PR. The bare `mise run` is the coordinator's.

---

## Phase 3: Enclosing block and whole file, in place

### Overview

On plan 3's frames, a passage can open its enclosing function or block in
place, and a frame can unfold to the whole file. Each frame head lists the
symbols its changed lines use, which gives a keyboard path to every
definition.

### Failing tests first

#### 1. `tests/symbol-index.test.js`

- `the enclosing block of a passage is the smallest declaration that
  contains it`
- `a passage spanning two functions is enclosed by the impl that holds
  both`
- `a passage at the top level has no enclosing block`
- `a passage on the base side looks in base declarations`

#### 2. `scripts/smoke.js`, new `CONTEXT_PROBE`

Run against the fixture deck, whose test passage covers the middle of a
function:
- the passage's margin note offers "Open enclosing", and activating it
  leaves no `tr.gap` inside that block's lines and outlines them;
- the offer is absent on a passage whose block is already shown whole;
- "Whole file" leaves no fold in the frame, and "Fold to passages" restores
  the folds;
- the frame's definitions list holds a peek link for each linked symbol in
  its changed rows, and Tab reaches it;
- after unfolding, a verdict still claims only the passage's own lines.

### Changes required

#### 1. Page model

`SymbolIndex.enclosing`, as in Interface 2.

#### 2. Page

**File**: `assets/page.html`, after `window.ExplorePR`

```js
ExplorePR.registerPassageExtra({
  id: 'enclosing',
  render: (passage, api) => enclosingOffer(passage, api),
  mount: (element, passage, api) => onUnfoldEnclosing(element, passage, api),
});
ExplorePR.registerFrameExtra({ id: 'whole-file', render: wholeFileToggle });
ExplorePR.registerFrameExtra({ id: 'definitions', render: definitionsList });
```

- **`enclosingOffer`** reads the enclosing block from `SymbolIndex` with the
  passage's `file`, `side`, `start` and `end`. It returns nothing when there
  is no block, or when no `tr.gap` in the frame falls inside it.
- **`unfoldWithin(frame, first, last)`** replays each
  `button[data-unfold]` whose range intersects the block. It goes through
  the same handler the fold uses (P:2791-2799), so coverage is refreshed.
  It adds `.enclosing-outline` to the block's rows for three seconds and
  scrolls the block's first row below the top bar.
- **`wholeFileToggle`** unfolds every fold in the frame. Pressed again, it
  redraws the frame through plan 3's `frameHtml`.
- **`definitionsList`** is a `<details>` headed "Names used here (n)". Its
  items are `a[data-peek="symbol:…"]`, in first-use order, from
  `SymbolIndex.usedIn` over the frame's changed keys.

#### 3. Documents

- **`reference/page.md`.** The Guided tour and All files rows gain "open
  the enclosing block, the whole file, or any name's definition in place".
- **`reference/content-model.md`, "Symbols and context".** One sentence on
  enclosing blocks.

### Success criteria

#### Automated verification

- [x] Every command under "Verification commands" passes. (With `uv run
  ruff`; `mise run check` and `test:unit:tasks` passed; the bare `mise run`
  is the coordinator's.)
- [x] The smoke check against the fixture deck reports `"ok": true` with
  `context` holding, both in the tour and, once plan 3's phase 4 has
  landed, in All files. (The tour holds on the fixture deck and the #258
  copy. All files holds on both since the integration onto plan 3's
  PR #285: `context.files`.)

#### Manual verification

- [x] On a rebuilt #258 copy, a passage in the middle of `serve` opens the
  whole of `serve` in one action, and nothing outside it unfolds. (No #258
  passage sits in `serve`. `doi-s8`, lines 406–439 inside `fn
  source_call` at 343–441, opens the whole function in one click, in
  14 ms, and nothing outside it unfolds.)
- [x] The definitions list in a 1,275-line test file's frame opens and
  closes without lag. (Checked on #258's largest test frame,
  `test_research_structure.py` at 3,991 lines: it opens in under 1 ms and
  closes in 17 ms.)

### Implementation notes

- **Rebased onto plan 3's phase 3.** The conflicts kept both sides:
  `rowsOf` links identifiers, and frames draw from `rowsOf`, so frame rows
  link too. `boot` sets `S` before `fillPendingFrames`. The symbol probes
  looked for links in `.stop` code, so they now look in `.segment` code.
  `symbols` holds on the fixture deck and the #258 copy.
- **Deviation: `impl` blocks are indexed.** A Rust `impl` was never a
  declaration, so nothing could enclose two of its methods. The index now
  holds each `impl` as `[file, side, line, end, "impl", "<Type>", ""]`.
  `SymbolIndex.of` keeps it out of `definitions`, so it never links or
  peeks. `symbols.declarations` is unchanged, so the export is unaffected;
  only `symbols.index` adds the blocks (`impl_blocks`,
  `blocks_and_declarations`).
- **Deviation: only the block unfolds.** Replaying whole folds would
  unfold lines outside the block. `unfoldGap(button, from, to)` unfolds
  only the rows in `[from, to)`, and leaves a fold or an elsewhere run on
  each side. The plain unfold handler calls it with the whole range.
- **Page.** The offer reads "Open enclosing `<kind> <name>`", using the
  index's kind (`function bytes`, `impl Service`) rather than a language
  keyword. It is drawn when a fold or elsewhere segment of
  `frameSegments(frame)` crosses the block's rows. Opening releases the
  landing's held scroll before it scrolls, or the hold scrolls the block
  away again. "Whole file" is drawn only on a frame with a fold. "Fold to
  passages" redraws the frame through `frameHtml`, then remounts the
  extras. "Names used here" reads the changed rows that the frame's
  passages own (from `OWNERS`). Its links carry `data-from="<file>:new:"`.
- **Fixture.** `src/record.rs` gains a checksum inside `fn bytes`, read
  by `disk-p7`, so the deck holds a mid-function passage with folds inside
  its block. It still builds with no warning and no note.
- **For later phases.** `frameSegments(frame)`, `unfoldGap`,
  `enclosingBlock(passage)` (with `span` in row indices) and
  `blockRowSpan(rows, block)` are in `page.html`.
- **Seen, not changed.**
  - `definitionsOf` does not rank by the use's shape. On the fixture, the
    call `store(` in `tests/store.rs` ranks `module store` before `fn
    store`.
  - A declaration's own name links to itself.
  - Unfolding changed lines that no passage owns into a tour interlude
    draws plan 3's "Mark N lines below read" link there.
- **Not run.** All files has no frames until plan 3's phase 4, so the
  extras could not be checked there.
- **Post-phase fixes.** The three defects above, each test-first.
  - **Ranking by the use's shape.** A link's `data-from` is now
    `<file>:<side>:<qualifier>:<shape>`, and `useSite` returns `shape`
    (`call`, `type`, `macro` or `""`). `definitionsOf` ranks the kinds a
    shape asks for first (`function` and `test` for a call, `type`,
    `trait` and `class` for a type-shaped use, `macro` for `name!(`), then
    the existing tiers. An upper-case call such as `Clock(` is type-shaped.
    The fixture's `store(` now peeks to `fn store`. "Names used here" links
    carry no shape, so they rank by the old tiers alone.
  - **A declaration's own name is text.** `linkableIn` skips the first
    occurrence of each name the index declares on that line and side
    (`impl` blocks aside, so `impl Store` still links `Store`). This holds
    in code rows and in `usedIn`. Tests that placed a fictional
    declaration on the line of its use now place it elsewhere.
  - **No mark link in the tour.** `refreshLineMarks` leaves out rows in
    `.reading` as well as `.segment`, so unfolding a fold, an elsewhere
    run, the enclosing block or the whole file in the tour draws no "Mark
    N lines below read". All files keeps it. The defect also hit elsewhere
    runs, not only lines in no passage. `CONTEXT_PROBE` gains
    `tourDrawsNoMarkRun` (it unfolds every tour fold holding changed
    lines) and `wholeFileDrawsNoMarkRun`; both fold into `context`.
  - **Checked.** The skill suites, ruff and `mise run check` pass. The
    smoke reports `ok: true` with `symbols`, `context` and `frames`
    holding on the fixture deck (7 changed lines unfolded in the tour, no
    mark link) and on the #258 copy (1,058 unfolded, no mark link).
  - **An offer over a block already shown whole.** Found on plan 1b's
    trial deck, at `pacing-p19`–`p21` in `impl PacedCall`, not at
    `services-p5` as phase 4 recorded (that block is folded, so its offer
    is right). The offer counted any fold whose rows crossed the block's
    row span, and a head-side block's span also holds the removed rows
    interleaved with it. Those were folded as read in a base-side passage
    elsewhere, so every head line was shown and the offer still drew.
    `foldsLinesOf(block, rows)` now counts a fold only when it folds a row
    with a line on the block's side, for the offer and for opening alike.
    The fixture's `path_of` gains an assert (`disk-p9`) and a rewritten
    last line (`disk-p10`), whose removed half `retire-p2` reads on the
    base side; `context.absentWhenShown` failed there first. The trial
    deck's `context` now holds.

### Integration onto plans 1a, 4 and 3

Plan 3's phase 3 (`svqpqlkn`) moved onto plans 1a (#281) and 4 (#283), and
this lane followed it. It was resolved commit by commit, oldest first.

- **What conflicted.**
  - `page.html`: `api()` keeps plan 1a's `pace` beside `symbols`. The
    `linkIdentifiers` call in `rowsOf`, the `boot` line that loads
    `symbols.json` and the passage and frame extras merged cleanly.
  - `smoke.js`: `report.ok` holds `symbolsHold` and `contextHolds`, with
    `tourDrawsNoMarkRun` and `wholeFileDrawsNoMarkRun`, beside plan 1a's
    activity, pace, path-time and overview probes.
  - `SKILL.md`: Deliver names every `.json` file the build lists, under
    plan 1a's `activity` rule. The extract step keeps plan 4's "review,
    criteria and log commands".
  - `content-model.md`: "Symbols and context" follows plan 4's "The
    decision log". The layout lists `decision-log.json`, then
    `outside-definitions.json`.
  - `page.md`: plan 1a's Attention map row, and this plan's tour sentences.
    `symbols.py` follows `decision_log.py`. The smoke row adds the peek
    after plan 1a's checks.
  - `test_documents.py`: plan 1a's activity-rule test and this plan's
    extract-step test both stay.
  - `build.py` and `test_build.py` merged cleanly once the earlier
    commits were resolved.
- **Reconciled.** The `export_definitions.py` line took `SKILL.md` to 361
  lines, failing both length tests. Step 7's paragraph is rewrapped to
  bring it back to 360.
- **Checks.** The skill suites (565 pytest, 424 node) and both ruff checks
  pass. `mise run check` fails only `deny:check`, on the yanked
  `pin-project-lite`; every other sub-check passes. The fixture deck and a
  #258 copy given path `reads` build with 0 warnings. On #258, smoke
  reports `"ok": true` with `symbols`, `context`, `frames`, `placement`,
  `activity`, `pathTimes`, `overview` and the readiness gates holding.
- **Left open.** At `svqpqlkn`, the activity probe scrolls to the first
  passage, which a taller segment below it can outsize. On the fixture
  deck `passageNoted` fails, as it does at `svqpqlkn` without this lane.
  Plan 3's "Reconcile the reading plan with the pace and decision-log
  work" makes the probe hold the tallest segment. With that change
  applied, the fixture deck reports `"ok": true`. The same commit lets
  `pace` hold on #258, where it skips until then.

### Integration onto plan 3's reading plan

This lane moved from plan 3's phase 3 onto `explore-pr-reading-plan`
(plan 3's PR #285, phases 4–6) and was resolved commit by commit, oldest
first.

- **What conflicted.**
  - `build.py`: the symbol index's budget follows plan 3's "Bulk
    regions" section.
  - `page.html`: `frameSegments(frame, view)` takes plan 3's legs
    (`legsIn(frame)`) and, in All files, its `shown` rows, and
    `frameSegmentsHtml` draws from it. The mark-run rule leaves out rows
    anywhere in `.reading`, so the tour draws no "Mark N lines below
    read" in segments or interludes, and All files keeps it everywhere.
  - Fixture deck: plan 3's `disk-p7` reads the plan's review, so this
    plan's mid-function passage in `src/record.rs` is now `disk-p8`. The
    deck builds with 0 warnings and plan 3's one note; every changed line
    has one passage, and nothing reaches across.
  - `smoke.js`: `report.ok` holds both sides' probes. `page.md` and
    `test_documents.py` keep both sides' sentences and tests.
- **Reconciled, test-first.** `CONTEXT_PROBE` gains `files`: in All
  files it opens an enclosing block, unfolds and refolds the whole file,
  peeks from "Names used here" and from the code, and checks no offer is
  drawn over a block already shown. "Fold to passages" redrew an All
  files frame as the tour's; it now redraws the file's frame. Passage
  and frame extras get the view as a third `render` argument, so the
  offer and "Whole file" read the folds of the view that draws them.
- **Checks.** The skill suites (642 pytest, 454 node) and both ruff
  checks pass, and so does `mise run check`, `deny:check` included. The
  fixture deck and a #258 copy given path `reads` build with 0
  warnings, and smoke reports `"ok": true` on both, with `symbols`,
  `context` (tour and All files), `frames`, `filesPlan`, `regions`
  (fixture), `placement`, `activity` and the readiness gates holding; on
  #258, `pace`, `pathTimes` and `overview` hold too.
- **Seen, not changed.** A bulk passage's leg can draw an "Open
  enclosing" offer, but its mount reads the whole passage, which has no
  `file`, so the click would open nothing. No deck has such a leg.

### Integration onto plan 1b's quick wins

This lane moved from plan 3's reading plan onto `explore-pr-quick-wins`
(plan 1b's PR #286). Twenty-five commits conflicted and were resolved
oldest first, keeping both sides; no commit was reordered or abandoned.

- **What conflicted.**
  - `build.py`: `import symbols` joins plan 1b's `sys.path` line and
    `wording` import; `MOVED_LINES_MODEL` and `SYMBOL_INDEX_MODEL` stand
    side by side, in the constants and in `with_page_models`; the symbol
    index's budget follows plan 1b's word budgets.
  - `test_build.py`: `moved-lines` and `symbol-index` in
    `PAGE_MODEL_SUITES`, `MovedLines` and `SymbolIndex` in the layouts test.
  - `page.html` merged cleanly: `rowsOf` calls
    `SymbolIndex.linkIdentifiers` and then marks moved rows before caching.
  - `smoke.js`: `report.ok` holds `mergedFindingsHold` and `movesHold`
    beside `symbolsHold`, `contextHolds` and `contextHoldsInFiles`.
  - `page.md`: the tour and All files rows say both that moved lines are
    drawn as moved and that identifiers peek; the bundled-files table lists
    `moved-lines.js` and `symbol-index.js`, `pass_bundle.py` and
    `symbols.py`, and `export_definitions.py` between the two export rows;
    the smoke row names both plans' checks.
  - `test_documents.py`: plan 1b's brief and contract tests and this
    plan's extract-step test all stay.
- **Reconciled, test-first** ("Reconcile identifier peeks with the quick
  wins"). Plan 1b's `test_the_example_builds` failed: its example replaces
  the fixture's `disk` chapter, which dropped this plan's `disk-p8` and
  left `src/record.rs:19-20` in no passage. The test's deck now keeps the
  replaced chapter's passages on files the example does not name, ahead
  of the example's own.
- **Checks.** The skill suites (785 pytest, 469 node) and both ruff checks
  pass. The fixture deck and a #258 copy (path `reads`, depth `standard`,
  diff re-extracted for moves, R1-24 a duplicate of R1-08) build with 0
  warnings, and smoke reports `"ok": true` on both: `symbols`, `context`
  (tour and All files), `frames` and `filesPlan` on both; `regions` on the
  fixture (#258 has no bulk passage); `moves` (303 lines moved) and
  `mergedFindings` (R1-08 leads) on #258, where `pace`, `pathTimes`,
  `overview`, `activity` and the readiness gates hold too.

---

## Phase 4: Tests grouped by what they pin

### Overview

Each chapter's tests part opens with a pin map. It lists:
- what the chapter's tests pin;
- what the chapter declares that nothing pins;
- each item's verdict mark;
- the passages that pin each item.

A pin heading opens each run of test passages that share a first pin.
"Pinned" now means a `pinnedBy` test, a test passage's `pins`, or a
resolved criterion test, everywhere the page asks.

### Failing tests first

#### 1. `tests/test_build.py` (or `tests/test_reading_plan.py`, if plan 3's phase 2 created it)

- `test_each_item_a_test_passage_pins_lists_that_passage_in_pinned_in`
- `test_a_criterion_pinned_as_ac_n_lists_its_passages`
- `test_an_item_nothing_pins_has_an_empty_pinned_in`
- `test_tests_part_passages_from_a_tests_file_pin_like_any_other`: a
  `content/tests-<chapter>.json` from plan 1b's pass gives the same
  `pinnedIn`.

#### 2. `tests/test-pins.test.js` (new)

- `the pin map lists the chapter's declared items and those its test
  passages pin, in declaration order`
- `an item is pinned by pinnedBy, by pinnedIn or by a resolved criterion
  test`
- `the pin map flags each item nothing pins`
- `a pin heading starts where a test passage's first pin differs from the
  previous one's`

#### 3. `tests/readiness.test.js`

- `an invariant a test passage pins is pinned for the invariants gate`

#### 4. `tests/catalogue.test.js`

- `a test held by a test passage is named by that passage`

#### 5. `scripts/smoke.js`, new `PINS_PROBE`

Run against the fixture deck:
- the tests part opens with a `.pin-map`, each item a peek link with its
  mark, and the unpinned invariant flagged;
- a verdict given in the pin map shows on the invariant in Invariants;
- a `.pin-heading` sits before the first passage of each pin run;
- the Tests view's "What the tests pin" section lists the unpinned
  invariant under "Unpinned".

### Changes required

#### 1. Build

**File**: `scripts/build.py`

```python
def pinned_in(chapters: list[dict], design: dict, acs: list) -> dict: ...
def tests_held(passage: dict, index: dict) -> list[dict]: ...
```

`assemble` runs these after plan 3's reading plan.
- `pinned_in` writes `pinnedIn` on each declared invariant, decision,
  abstraction and risk, and on each criterion, from every test passage's
  `pins`.
- `tests_held` writes `testsHeld` on each test passage, from the
  `symbols.declarations` of kind `test` inside its span. `main` already
  holds the index from phase 1, so `assemble` takes it as an argument.

Add to the failing tests above:
`test_a_test_passage_holds_the_tests_declared_in_its_span`.

#### 2. Page model

**File**: `assets/test-pins.js` (new)

```js
const TestPins = {
  isPinned(item) { ... },
  pinMap(chapter, content) { ... },
  pinRuns(testPassages) { ... },
};
```

- `pinMap` returns `[{ kind, id, label, pinned, passages, tests }]`.
- `pinRuns` returns `[{ pin, passages }]` in reading order.

**File**: `assets/readiness.js`. The invariants gate's "unpinned" test
reads `pinnedIn` as well as `pinnedBy`. It counts a pin through either.

**File**: `assets/catalogue.js`. `tests()` adds `passage:<id>` to the
`namedBy` of each test in that passage's `testsHeld`.

#### 3. Page

**File**: `assets/page.html`

- **`vChapter`.** After plan 3's "Tests that pin it" heading, `pinMapHtml`
  draws a compact table with these columns:
  - the item, a `peekLink` with its mark;
  - its kind;
  - the passages that pin it, as `passageLink`s with their read marks;
  - the named tests.

  The unpinned rows are flagged "nothing pins this".
- **`frameHtml`.** In the tests part, `pinHeadingHtml(item)` goes before a
  segment whose passage's first pin differs from the previous test
  passage's. The heading is a `div.pin-heading` holding the item's
  `peekLink`, and it spans the frame's width.
- **`vTests`.** A first section, "What the tests pin", draws
  `TestPins.pinMap` across all chapters. A filter `BLANK_FILTERS.tests =
  { pinned: '' }` offers any, pinned and unpinned.
- **`vInvariants`.** The `pinned` predicate (P:2190) is
  `TestPins.isPinned`.
- **`with_page_models`** adds `TEST_PINS_MODEL`.

#### 4. Documents

- **`reference/content-model.md`, "The reading plan".** A paragraph "What
  the tests pin": `pinnedIn` is emitted; what counts as pinned; the pin map
  and headings; that ordering is the pass's.
- **`reference/tests-pass-brief.md` (plan 1b).** "Order the test passages
  by the first item each pins, in the order the chapter declares them.
  Put a passage that defines helpers before the first passage that uses
  them."
- **`reference/reading-pass-brief.md`.** One sentence pointing to the
  same ordering, for decks built without the tests pass.
- **`reference/page.md`.** The Guided tour, Tests and Invariants rows.

### Success criteria

#### Automated verification

- [x] Every command under "Verification commands" passes, including
  `test-pins.test.js`, `readiness.test.js` and `catalogue.test.js`. All
  but the bare `mise run`, which the coordinator runs once per plan.
  (Confirmed before the PR: see "Before the PR".)
- [x] The smoke check against the fixture deck reports `"ok": true` with
  `pins` holding.

#### Manual verification

- [x] On the fixture deck, reading the tests part from its pin map lets a
  reader say, before reading any test, which invariants the chapter's
  tests are meant to prove and which they do not.
- [x] The Readiness invariants gate reads the same on #258's copy as
  before, since its invariants all have `pinnedBy`. On the fixture deck it
  moves to met when the unpinned invariant gains a pinning passage.

### Implementation notes

- **Build.** `with_pinned_in` (the plan's `pinned_in`, named like
  `with_tests_held` and `with_logged_lines`, since it writes in place)
  emits `pinnedIn` on every declared item with an id and on every
  criterion, `[]` when nothing pins it. `with_tests_held` emits
  `testsHeld` only on tests-part passages that hold a test declaration;
  bulk passages are skipped. Both run right after `numbered`, which sets
  `part`.
- **Interface change.** `assemble(workspace, index=None)`: `main` now reads
  the manifest and diff, builds the symbol index (with the outside
  definitions, from the manifest's head) and passes it in. Without an
  index, as in `--check`, `compare_passes.py` and the tests, `assemble`
  indexes the diff itself, so plan 1b's drift test sees `testsHeld`.
- **Contract.** `chapter.schema.json` marks `testsHeld` on a passage and
  `pinnedIn` on an abstraction, decision, invariant and risk `readOnly`.
  A new drift test checks the declared items the example's chapter emits,
  as plan 1b's checks its passages.
- **Page model.** `TestPins` adds `deckPinMap(content)`, the whole deck's
  map for the Tests view: every chapter's items once, then the design's
  and every criterion. `pinMap` lists the chapter's decisions,
  abstractions, invariants and risks (with ids) in that order, then what
  its test passages pin from elsewhere; `passages` is the item's
  `pinnedIn`, and `tests` its `pinnedBy` and resolved criterion hits. In
  `pinRuns` a passage with no pins joins the run before it, so a routine
  passage never breaks a run. `readiness.js` keeps its own one-line
  `isPinned` (`pinnedBy` or `pinnedIn`) rather than depend on `TestPins`.
- **Page.** The pin map is a `.pin-map` table after "Tests that pin it":
  item (a peek link with its mark, where the kind takes a verdict),
  kind, the passages that pin it and the named tests, with "nothing pins
  this" on unpinned rows. A criterion links to Tests. A `.pin-heading`
  (`data-pin`) goes before the first segment of each pin run, in the tour
  only. An invariant's row in Invariants names the passages that pin it
  beside its `pinnedBy`, and "nothing pins this" otherwise.
  `Catalogue.tests` names `passage:<id>`, drawn as a passage link.
- **Also changed.** `ReviewSections` offers Tests when any passage has
  `pins`, since the fixture deck names no test otherwise.
- **Fixture.** `disk` declares `disk-i2`, carried by `disk-p8` and pinned
  by nothing. Plan 1b's contract test keeps the replaced chapter's
  passages on files the example does not name, so this needed no change
  there.
- **Checked.** The skill suites (792 pytest, 480 node), both ruff checks
  and `mise run check` pass. The fixture deck builds with 0 warnings and
  smoke reports `"ok": true`, with `pins` holding: the map, the flag on
  `disk-i2`, three pin headings, a verdict given in the map showing in
  Invariants, and Tests filtered to "unpinned". The invariants gate on the
  #258 copy reads "11 doubtful or unpinned" before and after (its
  chapters are stops); on the fixture it goes from 2 to 1, and to met
  when a copy's `disk-t3` also pins `disk-i2`.
- **The trial deck.** A read-only copy of plan 1b's
  `explore-pr-258-trial` (tests parts from real passes) builds with only
  its known deck-cap warning. 250 test passages; 133 hold 290 tests
  between them. 87 of 130 declared items are pinned, all 22 invariants
  included; 28 abstractions are not. The passes already group tests by
  first pin (`engine` 43 passages in 9 runs, `proof` 81 in 32). Smoke
  holds `pins` (8 headings in `services`) and fails only
  `context.absentWhenShown`, on `services-p5` in `impl ScratchDir`
  (`scratch.rs:28-195`). The same failure occurs with the page at the
  integration commit, so phase 3's offer, or its probe, misreads that
  frame; it is not changed here.

---

## Phase 5: Helpers and fixtures explained once

### Overview

The first test passage in reading order that uses a helper, or loads a
fixture, carries a "First used here" strip. Each entry is a definition peek
plus the note (or title) of the passage that owns the helper's lines. A
fixture links to its passage or bulk region. Nothing is authored.

### Failing tests first

#### 1. `tests/test-pins.test.js`

- `a helper is a non-test declaration in a test-layer file that a test
  passage uses`
- `a helper is first used by the earliest test passage in reading order
  whose changed lines call it`
- `a helper used only by its own passage is not listed`
- `a fixture is a changed non-source file under a tests directory whose
  basename a test passage names`
- `a fixture claim's loadedBy marks the passage holding that test as its
  first use when it comes earlier`
- `the explanation of a helper is the note of the passage that owns its
  declaration line, or that passage's title`
- `a helper declared in a file no passage owns has no explanation but is
  still listed`

#### 2. `scripts/smoke.js`, new `FIRST_USES_PROBE`

Run against the fixture deck:
- the first test passage using the helper carries a `.first-uses` strip
  naming it, and later passages do not;
- the helper's entry opens a symbol peek, and its explanation is the owning
  passage's note;
- the fixture entry links to the fixture's passage.

### Changes required

#### 1. Page model

**File**: `assets/test-pins.js`

```js
TestPins.firstUses(passages, symbols, diff, { layerOf, fixtureClaims })
```

It returns `Map<passageId, [{ kind: 'helper' | 'fixture', name, path,
line, explainedBy }]>`.

- `layerOf` uses the layers the page already has.
- `fixtureClaims` reads plan 3's bulk passages with `claim.kind ===
  'fixture'`, when present.

#### 2. Page

**File**: `assets/page.html`

```js
ExplorePR.registerPassageExtra({ id: 'first-uses', render: firstUsesStrip });
```

`firstUsesStrip` draws "First used here". Each helper is a symbol
`peekLink` followed by its explanation (`md`, inline) and a link to the
owning passage. Each fixture is a `passageLink`.

#### 3. Documents

- **`reference/content-model.md`.** A paragraph "First used here".
- **`reference/tests-pass-brief.md`.** "A helper's note is shown where it
  is first used, so write it for that reader: what the helper sets up or
  asserts, not how."
- **`reference/page.md`.** The Guided tour row.

### Success criteria

#### Automated verification

- [x] Every command under "Verification commands" passes. (With `uv run
  ruff`, plus `mise run check`; the bare `mise run` is the coordinator's.)
- [x] The smoke check against the fixture deck reports `"ok": true` with
  `firstUses` holding.

#### Manual verification

- [x] On a rebuilt #258 copy, `assert_printed`, `doi_metadata` and
  `proceedings_server` appear once each, at the first `fetch_doi.rs` test
  passage that uses them. (On plan 1b's trial deck, the first with real
  tests parts: all three at `proof-t55`, the passage after `proof-t54`, the
  routine helper block that declares them.)

### Implementation notes

- **Model.** `TestPins.firstUses(passages, symbols, diff, { layerOf })`
  returns `Map<passageId, [{ kind, name, path, line, explainedBy,
  explanation }]>`, in reading order; a helper also carries `qualifier`,
  `declaration` and `doc`. A use is a name `SymbolIndex.usedIn` finds on a
  test passage's owned head lines, whose top-ranked definition is a helper:
  a head-side declaration in a `tests`-layer file other than a test, an
  `impl` or a module, outside definitions included. A passage that owns the
  helper's declaration is not a use. A fixture is a changed `tests`-layer
  file in no language the index reads, first used by the earliest test
  passage that names its basename or holds a test its `fixture` claim's
  `loadedBy` names. `TestPins` reads `SymbolIndex` at call time (`window`
  in the page, `require` in node).
- **Deviation: `fixtureClaims` is not an option.** The model reads the
  `fixture` claims from the passages it is given.
- **Decision, test-first: a routine owner.** On plan 1b's trial, 246 of 297
  entries have no note to show, mostly helpers in routine blocks. When the
  owning passage is routine (or there is none), the entry shows the
  helper's declaration line as code and its doc comment from the code
  (`///`, `//`, `#` or a block comment above, past attributes and
  decorators; a Python docstring below), rather than the peek alone. The
  peek already holds the definition; the strip says what it is without a
  click.
- **Deviation: helper blocks need no pins.** The tests-pass brief now says
  a block of shared helpers is `supporting`, with a note for the reader at
  first use. But plan 3's rule warned on any non-routine test passage with
  no `pins`, so a pass would have marked it routine again. The build now
  emits `helpersHeld`, `[{ name, line }]`, on a test passage that holds no
  test but declares helpers, in a language whose tests the index finds
  (so an unmarked Rust test, or a JS file, still needs pins), and such a
  passage needs none. `helpersHeld` is `readOnly` in `chapter.schema.json`;
  `tests_declared` and `tests_held` became `declared_of` and `held_in`.
- **Page.** A `first-uses` passage extra, drawn in the tour only: "First
  used here", each helper a symbol peek link (its `data-from` names the
  helper's file, so it ranks first), then the explanation as inline
  Markdown and a link to the owning passage; each fixture its file name,
  its passage's note and a link to it. `api().firstUses()` gives the map.
- **Fixture.** `tests/support.rs` (new) declares `load`, with a doc
  comment, in routine `disk-h1`, and `record` in supporting `disk-h2`, read
  before the tests. `disk-t1` and `disk-t3` carry the strips. Plan 1b's
  contract test now places the replaced chapter's kept tests-layer passages
  before the example's tests, not ahead of its production part.
- **Smoke.** `FIRST_USES_PROBE` (`firstUses`) checks the strips are at
  first use only and list what the model finds, the helper peeks and shows
  its owner's note, the routine helper shows its declaration and doc
  comment, and the fixture links to its passage.
- **Seen, not changed.** On the trial deck, short helper names such as
  `open`, `now` and `queue` in a shared `tests/common/mod.rs` also take
  method calls of the same name as uses, as the symbol index links them;
  `services-t2`'s strip lists 14 helpers.
- **Checked.** The skill suites (794 pytest, 489 node), both ruff checks
  and `mise run check` pass. The fixture deck builds with 0 warnings and
  smoke reports `"ok": true` with `firstUses`, `context` and `pins`
  holding. On the trial deck copy the full smoke's only failing check was
  `firstUses.helperPeeks`, because the card shortens the path the probe
  looked for; the probe now looks for `<file>:<line>`, and `firstUses`
  holds there (109 strips, 284 helpers, 13 fixtures).

---

## Phase 6: Test families

### Overview

The build finds the tests in each test passage. It aligns every case after
the first against the first. It emits `cases`, with the tokens that differ,
and `familyTable`, with a column per place the cases differ, whether a
token is replaced, added or dropped. A family is
**detected** when each case's token similarity to the first is at least
0.7. A pass may **declare** a looser one with `family: true`. The build
verifies it at a call-sequence ratio of at least 0.6, and warns, naming
each case that fails. In each case after the first, the page marks the
differing tokens and dims the skeleton, and the margin note carries the
cases table.

### Failing tests first

#### 1. `tests/test_families.py` (new)

- **Cases and alignment.**
  - `the cases of a passage are the test declarations inside its span, in
    order`
  - `two tests that differ only in a string literal are a detected family
    whose table has one column`
  - `the column heading is the first case's line with each differing token
    shown as an ellipsis`
  - `the differences of a case are the character spans of its tokens that
    differ from the first case, in head lines`
  - `a case with a line added is still a family, and its table gives the
    other cases "—" in that line's column`
  - `a token dropped from a later case is a column in which that case shows
    "—"`
  - `a family needing more than six columns has no table, and its
    differences are still marked`
  - `tests whose likeness to the first case is below 0.7 are not a detected
    family`
- **Declared families.**
  - `a declared family whose calls match the first case's at 0.6 or more is
    verified`
  - `a declared family with a case whose calls match below 0.6 is a warning
    naming that case and its ratio`
  - `a declared family with fewer than two tests is a warning`
  - `family set on a passage that is not a test passage is a warning`
- **Families on #258.** `the families found in fetch_doi.rs 474-556 have
  four cases and a table`. This uses a trimmed copy of that span as a
  fixture under `tests/fixtures/families/`.

#### 2. `tests/test_build.py`

- `test_a_test_passage_that_forms_a_family_carries_cases_and_its_kind`
- `test_family_warnings_fail_the_build`

#### 3. `tests/test_passages_script.py` (plan 3's phase 6, when landed)

- `a test candidate whose tests form a family is marked as one`

#### 4. `scripts/smoke.js`, new `FAMILIES_PROBE`

Run against the fixture deck's four-case family:
- the margin note holds a `.cases` table with four rows;
- in cases two to four, the differing tokens are `.family-diff`, the other
  tokens of those rows are `.family-skeleton`, and every row is still
  shown;
- case one has no marks;
- one `Read` claims every case's lines in All files.

### Changes required

#### 1. Families

**File**: `scripts/test_families.py` (new)

```python
DETECTED_LIKENESS = 0.7
DECLARED_CALL_LIKENESS = 0.6


@dataclass(frozen=True)
class Case:
    name: str
    line: int
    end: int
    tokens: list[Token]


@dataclass(frozen=True)
class Family:
    kind: str
    cases: list[dict]
    table: dict | None


def cases_in(passage: dict, lines: list[str], index: dict) -> list[Case]: ...
def likeness(first: Case, other: Case) -> float: ...
def call_likeness(first: Case, other: Case) -> float: ...
def differences(first: Case, other: Case) -> list[list[int]]: ...
def table_of(cases: list[Case]) -> dict | None: ...
def family_of(passage: dict, lines: list[str], index: dict) -> Family | None: ...
def family_problems(passage: dict, lines: list[str], index: dict) -> list[str]: ...
```

- **Tokens** are strings, numbers, identifiers, `::`, `->`, `=>` and single
  punctuation. Each carries its line and columns. The test's name and
  signature line are excluded.
- **`likeness`** is `SequenceMatcher(None, a, b, autojunk=False).ratio()`
  over token texts.
- **`call_likeness`** is the same ratio over the sequence of called names.
- **`table_of`** aligns each case against the first by its opcodes:
  `replace`, `insert` and `delete` all make holes. Holes are merged across
  cases into columns, and adjacent holes on one line of the first case
  make one column, headed by that line with `…` at each hole. An `insert`
  with no line in the first case is headed by the first-case line it
  follows, prefixed `+`. A case with nothing at a column shows "—". It
  returns `None` only when the family needs more than
  `MAX_TABLE_COLUMNS = 6` columns; the marked differences still show.
- **`family_of`** returns:
  - `declared` when `family` is `true` and verification holds;
  - `detected` when the passage is not declared and every case reaches
    `DETECTED_LIKENESS`;
  - otherwise `None`.

#### 2. Build

**File**: `scripts/build.py`, new section "Families"

- `assemble` emits `cases`, `familyTable` and `familyKind` on each test
  passage `family_of` accepts, from the head text and the symbol index.
- `check` gains `family_warnings(model, diff, index)`:
  - `passage engine-p11: declared family: case a_slot_is_kept_on_error
    shares 41% of the first case's calls; split it out or drop family`
  - `passage engine-p11: declared family holds 1 test; drop family`
  - `passage engine-p3: family is only for test passages`

**File**: `scripts/passages.py` (plan 3). When it has landed, a test
candidate whose span forms a detected family gains `"family":
"detected"`.

#### 3. Page

**File**: `assets/page.html`

```js
ExplorePR.registerPassageExtra({ id: 'cases', render: casesNote });
```

- **`casesNote`** draws `familyTable` as a `table.data.cases`: the case
  name as a line link, then one cell per column, "—" where the case has
  nothing there. Without a table (more than six columns) it draws "`N`
  cases; what differs from the first is marked".
- **`markFamilies(scope)`** runs from `after.tour` and after `filePane`.
  For each passage with `cases`, it walks each later case's rows by
  `data-n`:
  - it wraps the `differs` character spans in `span.family-diff`, on the
    rows' text with the highlighting kept;
  - it adds `family-skeleton` to the row, which dims everything but
    `.family-diff`.
- **CSS.**
  - `.family-skeleton td.src` has opacity 0.55, back to 1 on hover.
  - `.family-diff` has an accent background with the text at full
    contrast.

#### 4. Documents

- **`reference/content-model.md`, "The reading plan".** A paragraph
  "Families":
  - detected and declared;
  - the two thresholds;
  - what is emitted;
  - one verdict per family;
  - that no line is hidden.
- **`reference/contract/chapter.schema.json` (plan 1b).** `family` is a
  boolean on a passage. `cases`, `familyTable` and `familyKind` are
  emitted, never authored.
- **`reference/tests-pass-brief.md` (plan 1b).** "Make a family of
  near-identical tests one passage. Declare `family: true` when the cases
  share their calls but differ in more than literals; the build checks it."
- **`reference/page.md`.** The Guided tour row.

### Success criteria

#### Automated verification

- [x] Every command under "Verification commands" passes, including
  `test_families.py`. (With `uv run ruff`, plus `mise run check`; the bare
  `mise run` is the coordinator's.)
- [x] The smoke check against the fixture deck reports `"ok": true` with
  `families` holding.
- [x] On a copy of #258 whose `fetch_doi.rs:474-556` is one test passage,
  the build emits four cases with a table and exits 0.

#### Manual verification

- [ ] On that copy, reading the four mismatch cases takes one full read of
  the first and a glance at the marked tokens of the rest. Every line is
  still on the page. (Every line is drawn and the smoke holds; how it reads
  is the user's judgement, left open.)
- [x] A deliberately mixed declared family names the odd case in its
  warning. (The trial deck's `proof-t62`, whose first test is not a
  mismatch case: each of the other cases is named with its share.)

### Implementation notes

- **First, helper matching (phase 5's risk).** `SymbolIndex` gains
  `occurrencesIn` (each linkable use with its `qualifier`, `shape` and how
  it is reached, from `occurrenceAt`) and `callsAsItself`. `usedIn` is now
  the names of `occurrencesIn`. `TestPins.firstUses` ranks by the use's
  `qualifier` and `shape`, and counts a free helper only where it is
  called bare (`open(`) or through its own module (`support::open(`), never
  `.open(`, `x.open(` or `File::open(`. A helper with a qualifier keeps the
  `usesOf` rule (`canBe`). On plan 1b's trial deck `services-t2` drops from
  14 helpers to 12: `queue`, `request`, `of` and `join` go; `Scratch::new`
  and `RecordingClock::new` now resolve to their own types. The remaining
  `open` and `now` there are methods of test types (`Scratch::open`,
  `RecordingClock::now`) reached by `.open(`/`.now(`; at
  `services.rs:90` the `.open(` is `Deadline::open`, which the index does
  not hold, so a method helper still takes a same-named method call. The
  full smoke on the trial deck then reported `"ok": true` (101 strips).
- **Families.** `scripts/test_families.py` as planned, with these
  decisions:
  - **Alignment is two-level.** Whole lines are aligned first (a line is
    its tuple of tokens), then the tokens of replaced lines. Token-only
    alignment slid an added line across a line boundary
    (`); store.put(record(7`).
  - **Tokens** are the plan's, with strings split per line and comments
    dropped, from the `symbols` lexers. Keywords before `(` (`assert`,
    `in`, `if`, …) are not calls.
  - **The table.** A hole is a non-equal opcode in first-case tokens. Holes
    sharing a first-case line merge into one column; an added line is its
    own column (`+ <line it follows>`) unless it falls inside another
    column's span. A column over several lines is headed by its first line
    and `…`; a line left with nothing but holes is headed by the line
    before it (`run.stderr, …`). A row's value is the case's source over
    the column's span, "—" when empty. The first case is a row too.
  - **Deviation: a declared family is verified by likeness too.** A case
    holds if it shares 0.6 of the first case's calls *or* is 0.7 alike to
    it, so declaring a family the build would detect never warns.
  - `family_of`/`family_problems` take `(passage, lines, index)`;
    `cases_in`, `likeness`, `call_likeness`, `differences` and `table_of`
    are as planned.
- **Build.** `with_tests_described` (`with_tests_held`, `with_families`,
  then `family_warnings`) runs in `assemble`, not `check`, since only
  `assemble` holds the index. `cases`, `familyTable` and `familyKind` are
  `readOnly` in `chapter.schema.json` and left out of word counts
  (`NOT_PROSE`). `passages.py` marks a test candidate `family: "detected"`.
  The build tests live in `test_reading_plan.py`, beside its helpers.
- **Page.** A `cases` passage extra: in the tour, the table (`table.data
  .cases`, cells clamped to three lines, the case name a line link); in All
  files, whose margin is too narrow for it, "N cases; what differs from the
  first is marked". Its `mount` runs `markFamilies` on the frame, and
  `unfoldGap` runs it again on new rows. In each later case, from the line
  after its declaration, every text piece is wrapped `.family-diff` or
  `.family-dim` (opacity 0.55, back on hover), and the row is
  `.family-skeleton`; the name line stays undimmed.
- **Fixture.** `tests/ids.rs`, four cases in 16 lines, as `disk-t4`
  (pins `disk-i1`). `MAP_PROBE` now reads the hours left from
  `api.pace()` rather than the one-decimal text: with the new file the
  rounded figure stayed at 0.1 after reading `tests/store.rs`.
- **#258.** A copy of plan 1b's trial deck (`explore-pr-258-family`) with
  `proof-t62` split at 474, depth `deep` and the `family` flags the build
  rejects dropped builds with 0 warnings; `proof-t62b` is a family of four
  cases with a four-column table. 14 families in all, 8 detected.
- **For the coordinator.** On the trial deck as the passes wrote it, the
  build now gives 26 declared-family warnings in 15 passages: five declare
  a single parametrised test, the rest join cases that share under 60% of
  their calls. The tests-pass brief now says to declare `family: true` only
  when cases share their calls; decks written under the old brief need
  their flags dropped. `testsHeld`, `helpersHeld` and `pinnedIn` are still
  counted as words (seen, not changed).
- **Checked.** The skill suites (814 pytest, 491 node), both ruff checks
  and `mise run check` pass. Smoke reports `"ok": true` on the fixture deck
  (`families` on `disk-t4`, `firstUses`, `pins`, `map`) and on the #258
  family copy (every probe; `families` on its first tabled family).
- **Comment audit.** Over `explore-pr-quick-wins..@`: two docstrings
  trimmed (`symbol_index`, `tokens_of`); no comment named a plan, phase or
  work item. The page's section banners follow the file's convention and
  were kept.
- **After the phase: the user's decisions.**
  - **The cases table is a kit matrix above the family's code.** The margin
    table was hard to read beside the code and unlike review decks' matrix
    figures. `TestPins.familyMatrix(passage)` turns `familyTable` into a
    `matrix` spec (`id` `family-<passage>`, a row per case linked to
    `file:line`, the existing headings as code, "—" toned `none`); the tour
    draws it through `figureHtml`, the path chapters and the design article
    use, as a `.family-figure` spanning the segment above the margin note
    and code. Test names break at underscores; row headers are at least
    13rem wide. The margin note keeps one line, "`N` cases; what differs
    from the first is marked, table above" (no ", table above" in All files
    or above `MAX_TABLE_COLUMNS`). A chapter with a tabled family is a
    figure view, so the smoke's kit checks cover the matrix.
    `FAMILIES_PROBE` checks the matrix's rows, columns and case links.
  - **A declared family that does not hold is ignored, with a `note:`.**
    `test_families.unverified_family` gives the reasons (fewer than two
    tests; a case sharing too few calls and too unlike the first), which
    the build emits as notes; the tests read as ordinary ones.
    `family_problems(passage)` keeps `family` on a non-test passage a
    warning. Plan 1b's trial deck now builds with 0 warnings and 26 notes,
    exit 0.
  - **Emitted fields are not prose.** `testsHeld`, `helpersHeld` and
    `pinnedIn` joined `NOT_PROSE`, beside `cases`, `familyTable` and
    `familyKind`.
  - **Checked.** The skill suites (817 pytest, 494 node) and both ruff
    checks pass. Smoke reports `"ok": true` on the fixture deck, the #258
    family copy and the trial deck, and the kit's checks find no problem
    in any family matrix. `mise run check` fails only `deny:check`, on
    RUSTSEC-2026-0649 and -0650 against `serde_json` 1.0.151 in
    `cli/Cargo.lock`, advisories published since phase 6 and untouched
    here; every other task passes (`--continue-on-error`).
- **2026-12-07: a family reads as a verified summary over a diff (design
  F).**
  - **Decision.** F replaces the kit matrix. The user found the matrix's
    columns of code places hard to read, and wanted to be told how and why
    the tests differ. This supersedes the "Family display" row of the
    decisions table: a later case's shared lines are now folded.
  - **Summary.** A tests pass may write `familySummary`, `{ outcomes?,
    columns?, byTest: { <test>: { outcome, summary?, cells? } } }`, every
    value from the code in backticks (`byTest`, not `tests`, because the
    build types any `tests` field as a list). The build emits
    `familyView`: `outcomes` when the cases expect more than one outcome,
    else `scenarios`. The tour draws groups by outcome (chip with its
    found count, case count, meaning, each case's summary) or a table
    (case, the columns, then "Expects"); a case's name goes to its code.
  - **Token matching.** Each quoted value and outcome must occur in its
    case's body as a contiguous run of `test_families` tokens, each token
    split again by the token pattern so strings yield their words:
    `hold_service_ticket` after `project.`, `live` after `::`, `graphs` in
    quotes, `fetch arxiv`, `10.1145/3448016.3457556` and `differing: doi`
    are found; `hold`, `fetch_arxiv` and the mistyped `42-9f1c2b` are not.
    A value its case lacks is a `note:` and a ✗ chip; the family stays.
    Notes too for a summary of no family, a test the family lacks and
    cells that do not match the columns. Each case emits `values`, `{
    text, at }`; pointing at a ✓ chip lights its `at` spans.
  - **In every case.** `everyCase`: the first case's lines that are whole
    statements (brackets balanced, not continued, not opening a block) and
    appear, stripped, in every case.
  - **Diff against the first case.** Each later case emits `head` (the
    lines after the case before, up to its declaration), `runs` (its
    body's lines aligned with the first's by stripped text, `same` or
    `differs`) and `firstDiffers`. The tour heads each later case with its
    name and outcome chip only (the per-case summary is not repeated, per
    the user), which goes back up to its group or row; shows each
    `differs` run beside the first case's lines (`1st` rows, not `data-n`
    rows); folds each `same` run, naming the values it holds; and offers
    "Show the whole test". The segment is one column: note and control,
    summary, strip, code. All files is unchanged: every line, differing
    tokens marked.
  - **Coverage.** A later case's `head` lines and `same` lines are echoes
    of the first case's (the head of its declaration line).
    `ReviewCoverage.withEchoes` reads an echo whenever any recorded claim
    reads its source, so marking or verdicting the first case reads the
    folds, and opening a fold changes nothing. `ReviewPace.gestures` counts
    no echo as a line read, `hoursLeft` and the lines left leave echoes
    out, and the build's way-through sizes (`code_read_by`) drop them.
  - **Word budgets.** `familySummary` is prose: it counts towards the
    deck's words and a way through's time, not the passage's note budget,
    which keeps to its 20 words. `cases`, `everyCase`, `familyView` and
    `familyKind` are `readOnly` and `NOT_PROSE`.
  - **Removed.** `familyTable`, `table_of` and its column machinery,
    `TestPins.familyMatrix` and the matrix figure. SKILL.md is unchanged.
  - **Deviation.** A case's removed rows, rare in a family, are drawn
    after its later case rather than in place.
  - **Checked.** The skill suites (853 pytest, 509 node), both `uv run
    ruff` checks and `mise run check` pass. Smoke reports `"ok": true` on
    the fixture deck (`disk-t4`, scenarios) and on
    `.accelerator/tmp/explore-pr-258-F`, a copy of the #258 family deck
    whose `proof-t62b` (`fetch_doi.rs` 474–557) carries a summary: built
    with 0 warnings and 0 notes, every quoted value found, outcomes view;
    every family check holds in both. The real page's rendering is at
    `.accelerator/tmp/family-F-real.png`; the differing tokens were too
    faint on added rows at first and now take an accent-tinted mark, as
    in the mockup. Comment audit: one docstring trimmed to its rule, one
    assertion naming the removed `familyTable` dropped.
- **2026-12-08: fixes from the user's check of the hosted #258 deck.**
  - **Opening a definition did not land on its line.** `after.files`
    scrolled the line into view and cleared `pendingOpen`, so `land()`,
    which runs after every view's hook, saw nothing pending and scrolled
    to the top. Every "open at line" link was affected, not only peeks.
    **Pre-existing** since `ytyoxklx` "Open linked items in place…"
    (2026-11-22), before plans 2 and 3. `land()` now owns it
    (`landOnOpenedLine`): the line is centred under `holdScroll`, as
    `landOnItem` lands items. A definition in an unchanged stretch was
    already unfolded by `openedNear`; one the PR leaves alone keeps its
    GitHub link to `#L<line>-L<end>`, since the page holds no such file.
  - **Landing highlights last.** `showLanded(element, className)` adds
    the class until the next `pointerdown` or `keydown` (not a wheel, so
    the reader can scroll around it); the row's tint then fades through
    the existing `.flash` transition. It replaces the timed removals of
    `landOnItem`, the next-unread jump and a family case's goto; the 900
    ms `flashRow` feedback and the 3 s enclosing outline are left as
    they were.
  - **Peeks scrolled needlessly.** The popover was measured with
    `offsetHeight`, rounded, and held to it, so a 300.4px card was cut
    to 300px. `PeekPlacement.place` now returns `maxHeight` only for a
    card taller than the screen; the page measures with
    `getBoundingClientRect`.
  - **Family values toggle.** Each ✓ value chip is a `button` with
    `aria-pressed`: choosing it marks its tokens `.chosen` until chosen
    again, without scrolling. **One value per family at a time**:
    choosing another moves the light, which keeps the code readable and
    conflicts with nothing. Hover still previews (`.lit`). A case
    heading's outcome chip stays a link to its group and shows `.chosen`
    when its value is.
  - **Checked.** Smoke failed first on the old fixture build
    (`definitionLands`, `landingStaysLit`, `valueToggles`, six
    `needlessScrolls`), then reports `"ok": true` on the fixture deck and
    on the rebuilt `explore-pr-258-F` (`foldedDefinitionLands` and
    `outsideLinksItsLine` there too). 853 pytest, 510 node, both `uv run
    ruff` checks and `mise run check` pass. Screenshots:
    `.accelerator/tmp/fix-peek-short.png`, `fix-landing.png`,
    `fix-family-toggle.png`. The hosted output was copied to the
    miscellaneous workspace's `hosted-check-2`. The comment audit found
    no comment to change.

---

## Before the PR

- **The bare `mise run`** exited 0 on its first run at `pnnkxmrk`, with
  load averages up to 232. It changed nothing in the working copy: no
  formatter fix, no fixture left mutated.
- **The skill suites** pass at the same commit: 853 pytest, 509 node, and
  both `uv run ruff` checks.
- **#258's family deck** (`.accelerator/tmp/explore-pr-258-F`) now carries
  `data/outside-definitions.json`: `export_definitions.py` at head
  `ff818d3e` exported 44 definitions, one ambiguous name left out. Its
  standalone and hosted builds give 0 warnings and 0 notes. The smoke
  reports `"ok": true`, with `symbols`, `peek` and `families` holding on
  `proof-t62b`.
- **Left for the user, on the hosted page.** The peek in place (passage
  1.18's `Lock`, unchanged by the PR; 7.69's `Project::new`) and how
  `fetch_doi.rs` 474–557 reads as a family (passage 7.69). The phase 6
  reading criterion stays open until then.

## Verification commands

Run these from the repository root.

```bash
uv run --with pytest python -m pytest -q .claude/skills/explore-pr/tests
node --test .claude/skills/explore-pr/tests/*.test.js
uvx ruff format --check .claude/skills/explore-pr
uvx ruff check .claude/skills/explore-pr
python3 .claude/skills/explore-pr/scripts/build.py .claude/skills/explore-pr/tests/fixtures/plan-deck --out <dir>/plan-deck.html
node .claude/skills/explore-pr/scripts/smoke.js <dir>/plan-deck.html --shots <dir>/shots
mise run
```

The smoke check needs Chrome or Chromium and Node 22. Run it against the
fixture deck and a copy of `.accelerator/tmp/explore-pr-258`, never the
workspace itself.

## Testing Strategy

### Unit tests

- **Python.** `test_symbols.py` covers each language's declarations,
  qualification, tests and block ends. `test_export_definitions.py` covers
  the three checkout modes, the nested workspace, the missing head and the
  export bounds. `test_families.py` covers cases, likeness, differences,
  tables, detection and verification.
- **Page models.** `symbol-index` (ranking, uses, linking, enclosing) and
  `test-pins` (pin map, pin runs, tests in a passage, first uses), plus the
  additions to `readiness` and `catalogue`.
- **Edge cases:**
  - a Rust raw string holding `{`;
  - a lifetime;
  - a Python decorator above a `def`;
  - a passage on the base side;
  - a deleted file's declarations;
  - a name defined in both a changed and an unchanged file;
  - a family whose first case is the shortest;
  - a declared family in a tests file written by plan 1b's pass;
  - an outside-definitions file from an earlier head.

### Integration tests

- The fixture deck builds with exit 0 at every phase, and its probes hold.
- The #258 copy builds with exit 0. Its index stays under budget, and its
  outside export completes in this repository's nested jj workspace.

### Manual testing steps

1. Open the fixture deck's first chapter. Peek a name in a test to its
   helper, open "Used in this PR", and follow one use.
2. Open the enclosing function of a mid-function passage, then "Whole
   file", then fold back.
3. Read the tests part from its pin map. Give the unpinned invariant a
   verdict from the map, and check Readiness.
4. Read the four-case family, and check that one `Read` marks every case
   read in All files.
5. Delete `data/outside-definitions.json` and rebuild. Names from unchanged
   files are now plain text, and nothing else changes.

## Performance Considerations

- **Build.** Indexing is linear in the changed lines: #258's 34,490 head
  lines take well under a second. Family alignment runs only on test
  passages, with `autojunk=False`, over test bodies of tens of lines.
- **Export.** One `jj file show` or `git cat-file --batch` read over the
  source suffixes in play: about 0.2 s and 16 MB at #258's head. Matching
  in Python is linear in those bytes.
- **Page size.** The index is capped at 300 KB. At about 150 KB, #258 adds
  about 2% to a 6.8 MB page, and nothing to `content.json`'s first load.
- **Page time.**
  - Identifiers are linked once per file, as `rowsOf` caches its rows.
  - `usesOf` scans on demand and is memoised per name.
  - Family marks touch only the rows of later cases in the open chapter.

## Migration Notes

- **Existing decks** build unchanged. Without `symbols.json`, a hosted page
  shows no links and nothing breaks.
- **Hosted republish.** Upload `symbols.json` with the other `.json`
  files, which the build's summary line names.
- **Head moves.** The index is rebuilt with each build. A stale
  `outside-definitions.json` is ignored with a note until
  `export_definitions.py` is run again (re-running.md).
- **Verdicts.** None change. A family's verdict is its passage's verdict.

## References

- Research: `meta/research/codebase/2026-12-04-explore-pr-review-deck-effectiveness.md`,
  proposals 2 and 8.
- Plan 3: `meta/plans/2026-12-05-explore-pr-reading-plan.md`. Interfaces
  §4 Tests, §5 Page extension points; phases 2, 3, 4, 5 and 6.
- Plan 1a: `meta/plans/2026-12-05-explore-pr-review-pace.md`.
- Plan 4: `meta/plans/2026-12-05-decision-log-reviewable-by-construction.md`.
  Its phase 3 changes `readiness.js` and `catalogue.js`.
- Plan 5: `meta/plans/2026-12-05-explore-pr-streamed-deck-and-asking.md`.
  Its phase 2 changes `boot`, and its phase 4 adds the `ask` extra.
- VCS modes: `cli/vcs/src/mode.rs:47-62`.
- Peeks: `assets/page.html:2804-2900`. Rows: `assets/page.html:938-994`.
- Declaration regex precedent: `scripts/criteria_map.py:45-48`.
- Measurement scripts (throwaway):
  `/private/tmp/claude-501/s/585452356443/scratchpad/plan2/`.
