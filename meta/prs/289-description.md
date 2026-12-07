---
type: "pr-description"
id: "289"
title: "Open a passage's context in place, and read tests by what they pin"
date: "2026-12-07T23:31:45+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/289"
pr_number: 289
tags: ["explore-pr", "skills", "code-review", "symbol-index", "tests"]
revision: "1adef2872f739b2a94f775eec42f6fc48a82e028"
repository: "accelerator"
last_updated: "2026-12-07T23:31:45+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Open a passage's context in place, and read tests by what they pin

## Summary

This PR implements plan 2, "explore-pr Context in Place and Tests Read by
What They Pin": proposals 2 and 8 of the deck-effectiveness research. The
reviewer said a snippet fails them when they need the surrounding file or
the definitions of what it names, and tests are 46% of #258's lines. So:

- **Context in place.** Every identifier with a known definition peeks to
  it, in a changed file or an unchanged one, with the PR's uses of it. A
  passage opens its enclosing function or block, or the whole file, where
  it stands.
- **Tests read by what they pin.** Each chapter's tests part opens with a
  pin map, runs of tests are headed by what they pin, and helpers and
  fixtures are explained once, where they are first used.
- **Test families** read as a summary the build verifies against the code,
  then a diff of each later case against the first.

It also fixes a landing bug from 2026-11-22: opening a file at a line sent
the page back to the top.

Stacked on #286 (`main` ← #287 ← #275 ← #276 ← #278 ← #281 ← #283 ← #285 ←
#286 ← this).

## Changes

- **The symbol index** (phase 1):
  - New `scripts/symbols.py` finds the declarations in every changed file
    on both sides, with their block extents, by a stdlib regex heuristic
    for Rust, Python, JS/TS, Go and shell. Braces (skipping strings and
    comments) or Python indentation give a block's end. There is no ctags
    or tree-sitter.
  - Each build writes the index: inlined in the standalone page, as
    `symbols.json` beside a hosted one. It is capped at 300 KB, with a
    note for each cut. #258's comes to 207 KB with nothing dropped. A base
    declaration is kept only where the head has no twin of it or its block
    holds a removed line.
  - New `assets/symbol-index.js` links identifiers in every code row the
    page draws (`rowsOf`): tour frames, All files and design excerpts. Only
    call-, type- and path-shaped uses link, never a parameter, closure
    argument or a declaration's own name. Definitions are ranked by the
    use's qualifier and shape, so `store(` peeks to `fn store`, not
    `module store`.
  - The peek holds the definition's first lines, where it lives, "Open at
    definition" and "Used in this PR (n)": code uses in files of its
    language, never prose, strings or comments. On a phone the card goes in
    a row after the code row.
- **Definitions outside the changed files** (phase 2):
  - New `scripts/export_definitions.py WORKSPACE HEAD`, run at step 4,
    reads the head commit locally through jj (`jj file show`, one call) or
    git (`git cat-file --batch`). It works in git, jj colocated, jj not
    colocated and a jj workspace nested in a git checkout. When the head is
    not local it names it, suggests the reader's own fetch, and the build
    still exits 0.
  - It exports what the PR's added lines call or name as types that no
    changed file defines with that qualifier: `.name(` and Rust attributes
    want nothing, `Type::name(` wants that qualifier, `name!(` a macro.
    On #258: 44 definitions in 36 files in 2.9 s, one ambiguous name left
    out.
  - Such a definition's card says "unchanged by the PR", shows its first
    twelve lines and links to it on GitHub. A shared name counts only the
    uses that can be this definition: `Project::new` counts 137 uses on
    #258, not 702.
- **Enclosing block and whole file** (phase 3):
  - A passage whose enclosing function or block is partly folded offers
    "Open enclosing `<kind> <name>`". It unfolds that block alone, leaving
    folds on either side, and outlines it. Rust `impl` blocks are indexed
    for this, but never link or peek.
  - Every frame with a fold offers "Whole file", which turns to "Fold to
    passages" once open. "Names used here" lists the identifiers its changed lines use, as peek
    links reachable from the keyboard. All of these work in All files too.
  - Unfolding in the tour no longer draws "Mark N lines below read".
- **Tests by pins** (phase 4):
  - The build emits `pinnedIn` on every declared item and criterion, and
    `testsHeld` on test passages (`assemble` now takes the symbol index).
  - Each tests part opens with a pin map: every item the chapter declares
    or its tests pin, with its verdict mark and the passages and tests
    that pin it, flagging what nothing pins. A pin heading opens each run
    of passages sharing a first pin.
  - The Tests view gains "What the tests pin", with an "unpinned" filter.
    The Invariants filter and the Readiness invariants gate count a
    passage's `pins` as pinning.
  - Both briefs tell passes to order tests by their first pin. The build
    does not reorder.
- **Helpers and fixtures once** (phase 5):
  - New `assets/test-pins.js` finds, for each helper and fixture, the
    first test passage in reading order that uses it, which carries a
    "First used here" strip: a definition peek plus the note of the
    passage that owns the helper. Where that owner is routine, the strip
    shows the helper's declaration line and doc comment instead.
  - A free helper counts only where called bare or through its own module,
    never as `.open(` or `File::open(`.
  - A block of shared helpers is `supporting` and needs no `pins`; the
    build emits `helpersHeld` on it.
- **Test families** (phase 6, then design F):
  - New `scripts/test_families.py` finds the cases in a test passage and
    detects a family at a token likeness of at least 0.7 to the first case.
    A pass may declare a looser one with `family: true`; each case must
    share 0.6 of the first case's calls or be 0.7 alike. A declared family
    that does not hold is ignored with a `note:`.
  - **Design F, chosen by the user over the earlier kit-matrix display.**
    A tests pass may write `familySummary`. The build emits `familyView`:
    groups by outcome (chip, case count, meaning, each case's summary) when
    the cases expect more than one outcome, else a scenario table.
  - **Every quoted value is verified** by token matching: it must occur in
    its case's body as a contiguous run of tokens. A value its case lacks
    is a `note:` and a ✗ chip. Each ✓ chip toggles a light on its tokens in
    the code.
  - An "In every case" strip lists the first case's whole statements that
    every case shares.
  - Each later case is a diff against the first: its differing runs beside
    the first case's lines, its shared runs folded with the values they
    hold named, and "Show the whole test".
  - **Folded lines count as read through the first case.**
    `ReviewCoverage.withEchoes` reads a later case's shared and head lines
    whenever a claim reads their source. Pace and hours left leave these
    echoes out, as do the build's way-through sizes.
  - `familySummary` is prose that counts towards the deck's words, not the
    note's 20. `cases`, `everyCase`, `familyView` and `familyKind` are
    `readOnly` in the contract and not counted. All files is unchanged:
    every line, differing tokens marked.
- **Fixes from the user's hosted check of #258** (2026-12-08):
  - **Landing on a line.** Every "open at line" link, not only peeks,
    scrolled to its line and then back to the top. This was pre-existing
    since 2026-11-22, before plans 2 and 3. `land()` now centres the line.
    A landing's highlight stays until the next click or key press.
  - **Peek scrollbars.** A popover held to its rounded height was cut by a
    fraction of a pixel and scrolled. Only a card taller than the screen
    is now limited.
  - **Family value toggle**, as above: one value per family is lit at a
    time, and pointing still previews.
- **Fixture and smoke.** The plan deck gains a mid-function passage, shared
  helpers, a fixture, an unpinned invariant and a four-case family.
  `scripts/smoke.js` gains `symbols`, `context`, `pins`, `firstUses` and
  `families` probes, all folded into `report.ok`.
- **Plan record**:
  `meta/plans/2026-12-05-explore-pr-context-in-place-and-tests-by-pins.md`
  records each phase, its deviations, the integrations onto plans 1a, 4, 3
  and 1b, the design F decision, the hosted-check fixes and the checks.

## Context

- Plan: `meta/plans/2026-12-05-explore-pr-context-in-place-and-tests-by-pins.md`
  (proposals 2 and 8 of
  `meta/research/codebase/2026-12-04-explore-pr-review-deck-effectiveness.md`).
- It comes fifth of the six explore-pr plans in #278 (order 1a, 4, 3, 1b,
  2, 5). It builds on plan 3's frames, folds, passage extras and `pins`,
  and on plan 1b's tests pass and compact contract.

### Decisions the user made, recorded in the plan

- **A regex symbol index**, with no ctags or tree-sitter, and **a local
  read of the head** for definitions in unchanged files, skipped with a
  message when the head is not local.
- **Families both detected and declared.** A declared family that does
  not hold is ignored with a note, not a warning.
- **Pin grouping is guidance**: a pin map and headings, no reordering, and
  no build warning for an item nothing pins.
- **One verdict per family**, on its passage.
- **Design F for families**, after phase 6. The user found the kit
  matrix's columns of code places hard to read, and wanted to be told how
  and why the tests differ. This supersedes the plan's "nothing is folded"
  decision: a later case's shared lines are folded, and count as read
  through the first case.
- **The family summary is not repeated per case**: a later case is headed
  by its name and outcome chip only.

## Testing

- [x] **The full `mise run` exits 0** end to end (582 s), at the pre-PR
  record before the hosted-check fixes, changing nothing in the working
  copy.
- [x] After the hosted-check fixes: the skill's suites pass (853 pytest
  tests, 510 Node tests), `uv run ruff check` and `uv run ruff format
  --check` are clean, and `mise run check` passes.
- [x] Smoke reports `"ok": true` on the fixture deck and on a #258 family
  deck (`explore-pr-258-F`, standalone and hosted, 0 warnings and 0
  notes), with `symbols`, `peek`, `context`, `pins`, `firstUses` and
  `families` holding. The new landing, peek-height and toggle checks
  failed first on the old build.
- [x] **The hosted check passed.** The user confirmed the peeks in place
  (including a definition unchanged by the PR), landing on a line, and
  the family view of `fetch_doi.rs` 474–557 on the hosted #258 deck on
  claude.ai.
- [x] On #258: the index is 207 KB, nothing dropped; `doi-s8` opens all of
  `fn source_call` in one click and nothing outside it; the largest test
  frame's definitions list opens in under 1 ms; `assert_printed`,
  `doi_metadata` and `proceedings_server` each show once, at first use.
- [x] The readiness invariants gate reads the same on #258 before and
  after, and on the fixture moves to met once its unpinned invariant is
  pinned.
- [x] A mixed declared family names each odd case and its share.
- [ ] **Not meetable as written:** that `Project::new` and
  `MockHTTPServer::start` peek as "unchanged by the PR" on #258, which
  changes both files that define them. `Lock`, in `ports.rs`, was checked
  instead.
- [ ] **Left unticked in the plan:** phase 6's reading criterion, one full
  read of the first mismatch case and a glance at the rest. It was written
  for the earlier display. The user has since checked the design F family
  view on the hosted deck, but the plan's box was not updated.

## Notes for Reviewers

- **Existing decks keep working.** Without `symbols.json` a hosted page
  shows no links. Without `outside-definitions.json` only changed files'
  definitions link, and a stale one is ignored with a note until
  `export_definitions.py` runs again (`re-running.md`). No verdict
  changes. A hosted republish uploads every `.json` file the build's
  summary line names (SKILL.md step 10).
- **Decks written under the old tests-pass brief** may declare families
  that do not hold. They now build with notes, not warnings: 26 on plan
  1b's trial deck, which builds with 0 warnings.
- **The landing fix touches every "open at line" link**, not only peeks.
  Landing highlights now last until the reader's next click or key, in
  place of timed removals.
- Deviations from the plan, each recorded in its implementation notes:
  - A declared family holds by likeness too, so declaring a family the
    build would detect never warns.
  - Only the enclosing block unfolds, not every fold it crosses.
  - `fixtureClaims` is read from the passages, not passed in.
  - A family case's removed rows, rare, are drawn after the case rather
    than in place.
- **Seen, not changed:**
  - A bulk passage's leg could draw an "Open enclosing" offer that opens
    nothing. No deck has such a leg.
  - A method helper still takes a same-named method call the index does
    not hold (`.open(` at `services.rs:90`, which is `Deadline::open`).

https://claude.ai/code/session_01HEhrwTattup35z74DCxH8L
