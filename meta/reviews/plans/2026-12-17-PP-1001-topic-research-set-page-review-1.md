---
type: "plan-review"
id: "2026-12-17-PP-1001-topic-research-set-page-review-1"
title: "Plan Review: Topic-Research Set Page Implementation Plan"
date: "2026-12-17T10:24:18+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-17-PP-1001-topic-research-set-page"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "standards", "usability", "compatibility"]
review_number: 1
review_pass: 7
tags: ["visualiser", "frontend", "set-page", "topic-research"]
last_updated: "2026-12-17T11:20:58+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Topic-Research Set Page Implementation Plan

**Verdict:** REVISE

The plan is well structured. The renderer lives in one guarded directory,
and pure composition (`statusChipVariant`, the tolerance readers,
`composeMemberBody`) is kept apart from the I/O hooks. Live update reuses the
existing invalidation through the nested query key, and the ramp is declared
by its owning context. Several phases, though, would fail the repository's
existing gates if merged as written:

- the CSS literal and `color-mix` conventions;
- Vitest filters that do not select the new tests;
- e2e and resolved-styles specs that the dispatch breaks;
- visual baselines that drift in the shell phases.

A small set of state rules would also give wrong results: the set URL's open
member follows a re-derived `defaultMember`, the reading-place hook restores
across members, and the empty-section, line-count and frontmatter-strip rules
are underspecified. The e2e fixture lifecycle also sits outside the harness's
snapshot and restore.

### Cross-Cutting Themes

- **Open member on the set URL is volatile** (flagged by: architecture,
  correctness, code-quality). `openPath` tracks each re-requested view's
  `defaultMember`. Deleting the default member, or editing `primary`, swaps
  the document instead of showing the removed state. What the document area
  shows is decided in four places, with no single domain type.
- **Existing CSS gates** (flagged by: standards, compatibility).
  `migration.test.ts` bans font-size and border-radius literals and uncounted
  px literals, and allows only two `color-mix` families. Every phase that adds
  CSS breaks it.
- **Filters that select nothing, or the wrong tests** (flagged by: standards,
  test-coverage). `test:unit:frontend --filter` is a Vitest `-t` test-name
  regex. File-stem filters such as `set-page`, `member-body`, `external-edit`
  and `boundary` do not match the describe titles.
- **e2e fixture lifecycle** (flagged by: architecture, test-coverage,
  usability, correctness). Runtime sets, and the member files that view 8a and
  the live specs delete, are outside `fixture-snapshot.ts`. An interrupted run
  pollutes the committed fixture root. `writeTopicSet`'s readiness check is
  too weak.
- **Guard scope** (flagged by: architecture, code-quality, standards,
  test-coverage, usability). The directory rule misses the renderer's `api/`
  modules and `status-variant.ts`. It ignores JSX text, can pass vacuously, and
  has no failure wording.
- **`null` ramp means both pending and none** (flagged by: code-quality,
  usability, correctness, compatibility). Chips flash semantic colours before
  the ramp loads, and an absent key throws.
- **StatusBadge gains an overlapping prop** (flagged by: code-quality,
  standards).
- **Five-stage limit enforced only by the consumer** (flagged by:
  architecture, usability).
- **Reading place keyed only by text** (flagged by: usability, correctness).
- **Spec not updated for the new wire fields** (flagged by: architecture,
  compatibility).

### Tradeoff Analysis

- **Fidelity vs repository conventions**: the export's literal sizes
  (304px, 820px, 17px) conflict with the token-only CSS gates. The
  recommendation is to use the existing tokens where they match, and to list
  each remaining off-scale value as a counted, reasoned exception.
- **Whole-page failure vs partial degradation**: usability prefers to fall
  back to the plain listing when the view fails. The recommendation is to
  reuse the existing unreadable state and invent no new renderer wording,
  since the spec lists the renderer's own chrome exhaustively.

### Findings

#### Major

- 🟡 **Architecture + Correctness**: The open member on the set URL follows
  a re-derived `defaultMember`, which defeats the removed state.
  **Location**: Phase 6 §1, D10, Phase 8.
  Deleting the default member, or editing `primary`, while on the set URL
  silently shows another member.
- 🟡 **Correctness**: The section empty state ignores the empty arrays the
  topic page sends.
  **Location**: Phase 5 §1 `sectionContentOf`.
  `groups: []` and `entries: []` with `empty` set must show the empty card.
- 🟡 **Correctness**: Line counting leaves the trailing newline undefined.
  **Location**: Phase 7 `member-body.ts`.
  The server counts with Rust `str::lines()`, and a naive split is one too
  high.
- 🟡 **Correctness**: The etag-mismatch fallback skips the frontmatter
  strip.
  **Location**: Phase 7 rules order.
- 🟡 **Correctness + Usability**: The reading-place restore can override the
  scroll reset when switching members, and it matches duplicate blocks.
  **Location**: Phase 8 `use-reading-place.ts`.
- 🟡 **Usability**: The outline checklist falls back to raw markdown on every
  live outline change.
  **Location**: Phase 7 with Phase 8.
  The view and body refetches finish at different times.
- 🟡 **Usability + Code Quality**: "Declarations pending" and "no ramp" are
  both `null`.
  **Location**: Phase 1 §2 `useStatusRamp`.
- 🟡 **Usability**: Plain markdown links in member bodies get no link-system
  styling.
  **Location**: Phase 4.
- 🟡 **Standards + Compatibility**: The planned CSS breaks the
  `migration.test.ts` gates (literals and the `color-mix` convention).
  **Location**: Phases 1, 3–7.
- 🟡 **Standards + Test Coverage**: The test filters name files, but the
  lanes filter by test title.
  **Location**: Phases 2–8 Success Criteria.
- 🟡 **Standards**: The new unscoped `links.global.css` contradicts the
  "only global file" convention.
  **Location**: Phase 4.
- 🟡 **Architecture + Test Coverage + Usability**: Runtime sets and deleted
  member files are outside the fixture snapshot and restore.
  **Location**: D13, Phase 9, Phase 10 view 8a.
- 🟡 **Architecture**: Phase 8 depends on Phase 3, but the graph omits it.
  **Location**: Phase dependencies.
- 🟡 **Code Quality**: There is no single domain type for what the document
  area shows.
  **Location**: Phase 6 §1, Phase 8.
- 🟡 **Code Quality**: `SetPage.tsx` risks becoming a god component.
  **Location**: Phase 6 §3, Phases 7–8.
- 🟡 **Test Coverage**: The e2e specs are written after the behaviour exists,
  so they cannot be red first.
  **Location**: Phase 9.
- 🟡 **Test Coverage**: The document-named criteria for the unreadable or
  unrecognised outline and the unrecognised brief have no supplied-document
  test.
  **Location**: Phase 6 tests.
- 🟡 **Test Coverage**: Set-page scrolling depends on a Phase 9 assertion
  that Phase 9 never lists.
  **Location**: Phase 6 tests.
- 🟡 **Test Coverage**: Set and view fetch failures, a missing set and the
  loading state are untested.
  **Location**: Phase 6.
- 🟡 **Compatibility**: The dispatch breaks the resolved-styles eyebrow spec,
  `fixture-coverage` and `library-links`.
  **Location**: Phase 6.
- 🟡 **Compatibility**: Existing visual baselines drift in the shell phases
  but are regenerated only in Phase 10.
  **Location**: Phases 2, 3, 4, 6.

#### Minor

- 🔵 **Code Quality + Standards**: `StatusBadge` gains a second variant prop
  (Phase 1 §2).
- 🔵 **Architecture + Code Quality + Standards + Test Coverage +
  Usability**: The guard misses `api/` modules and JSX text, can pass
  vacuously, and has no failure wording (Phase 5 §4).
- 🔵 **Architecture + Usability**: The five-stage ramp limit is unenforced
  where the ramp is declared (Phase 1 §1).
- 🔵 **Architecture + Compatibility**: The spec and contract fixture do not
  pin the new wire fields, and the exact-object server tests are unlisted
  (Phases 1–2).
- 🔵 **Architecture**: Two parallel document lookups, and an unstated step
  generalisation (Phase 6 §1).
- 🔵 **Correctness + Compatibility**: The absence normalisation is promised
  but unspecified, `statusChipVariant` throws on `undefined`, and the endpoint
  is `/api/library/structure` (Migration Notes).
- 🔵 **Correctness**: `LibraryTypeView` already has a local
  `statusChipVariant` closure (Phase 1 §2).
- 🔵 **Correctness**: The member-presence transitions are underspecified
  (Phase 8).
- 🔵 **Correctness**: The active path is undefined for a null `openPath` and
  for non-presented states (Phase 6 §1).
- 🔵 **Correctness**: The open member of a no-view set-page type is undefined
  (Phase 6 `listing`).
- 🔵 **Correctness + Test Coverage**: The `writeTopicSet` readiness check is
  too weak, and the request-count window is too short (Phase 9).
- 🔵 **Standards**: The warn toast lacks the severity prefix and icon
  (Phase 3 §4).
- 🔵 **Standards + Code Quality**: The member links rely on a `libraryLink`
  signature that does not exist (Phase 5 §2).
- 🔵 **Standards**: The mix tokens have no stated home in `tokens.ts`
  (Phase 1 §3).
- 🔵 **Standards**: The checklist omits the export's per-round section and
  chip-list labelling (Phase 7).
- 🔵 **Standards**: Comments made stale by Phase 1 are not removed.
- 🔵 **Usability**: The test helpers each replace the whole types list
  (Phases 1, 6).
- 🔵 **Usability**: Merging wikilinks with `.ac-link` loses the export's
  monospace look (Phase 4).
- 🔵 **Usability**: A failing view takes down the whole page (Phase 6).
- 🔵 **Code Quality**: `useMemberPresence` takes two positional booleans
  (Phase 8).
- 🔵 **Test Coverage**: The blended-chip gate does not check the
  stage-to-token mapping, and `oklabMix` has no known-value tests (Phase 1).
- 🔵 **Test Coverage**: The renderer's chrome wording is not asserted
  exactly (Phases 6–8).
- 🔵 **Test Coverage**: The page-level tolerance check omits the unknown
  block and the unknown notice tone (Phase 5).
- 🔵 **Test Coverage**: Hook edge cases are untested (Phases 6, 8).
- 🔵 **Compatibility**: The status-vocab JSON fixture is left with no
  consumer (Phase 1).

#### Suggestions

- 🔵 **Code Quality**: Five copies of the blend rule. Write it once over a
  per-stage custom property.
- 🔵 **Code Quality**: The tolerance readers should return the data they
  describe.
- 🔵 **Code Quality**: Derive the view's query key and its fetch from one
  value.
- 🔵 **Architecture**: Pin the view key's invalidation in
  `use-doc-events.test.ts`.
- 🔵 **Usability**: Scroll the active navigation entry into view on first
  mount.
- 🔵 **Correctness**: Markdown parts are rendered separately, so reference
  links that span a replacement break.
- 🔵 **Compatibility**: Name the browser baseline for `color-mix`, `:has()`
  and `scrollbar-gutter`.
- 🔵 **Standards**: Several snippets exceed 80 columns.

### Strengths

- ✅ The renderer sits in one directory, a directory rule guards it, and the
  server stays type-blind.
- ✅ The declared `statusRamp` replaces `CHIP_SCALE` and
  `LIFECYCLE_TO_VARIANT`, and a Rust test pins it to `SetStatus::ALL`.
- ✅ The view query is nested under `["set", type, setId]`, so live update
  reuses the existing invalidation.
- ✅ Pure logic (`statusChipVariant`, the tolerance readers, `isOpenWithin`,
  `composeMemberBody`) is unit-tested directly.
- ✅ Each criterion's test level is stated, and a non-derivation test guards
  against the renderer deriving state.
- ✅ The generic accessible names keep research wording out of the renderer.
- ✅ The wire changes are additive and nullable, and the public API snapshot
  update is named.
- ✅ The renderer's own wording matches the export's labels word for word.

### Recommended Changes

1. **Latch the set URL's open member for the visit, and model the document
   area once** (addresses: re-derived `defaultMember`, no single domain type,
   god component, null `openPath`, no-view open member). Add an `OpenDocument`
   union computed in one pure function. Split `SetPageLayout` from
   `DocumentArea`.
2. **Fix the composition rules** (addresses: empty arrays, trailing newline,
   strip on fallback, checklist flicker). Hold the last agreed composition
   while either query is fetching.
3. **Key the reading place by path, and specify the presence transitions**
   (addresses: reading place, presence, positional booleans).
4. **Conform the CSS to `migration.test.ts`** (addresses: CSS gates). Use
   tokens, counted exceptions, and an oklab lifecycle-blend family added red
   first.
5. **Rewrite every Vitest filter as a test-name regex** (addresses: filters).
6. **Restructure the link system** (addresses: global file, markdown links,
   wikilink mono). Put the `a` reset in `global.css`, `.wiki-link` in
   `wiki-links.global.css`, and an `InlineLink` module used by
   `MarkdownRenderer` and `FrontmatterTable`.
7. **Move the e2e fixture lifecycle into the harness, and write the e2e specs
   in the phase that implements them** (addresses: fixture lifecycle, red
   first, readiness, scrolling assertion).
8. **Make the ramp three-state and keep `StatusBadge`'s single `variant`
   contract** (addresses: null ramp, overlapping prop, normalisation, the
   closure clash).
9. **Widen the guard** (addresses: guard scope).
10. **Add the missing tests, the updates to existing specs and baselines, the
    spec edits, and the dependency edge** (addresses: the remaining findings).

## Per-Lens Results

### Architecture

**Summary**: The structure is sound, with a type-blind server, pure
composition, reused invalidation and a ramp owned by its declaring context.
The main risk is D10's binding of the set URL's open member to re-derived
state, plus a dependency gap, the guard's scope, the boundary between two
lookups, the e2e fixture lifecycle and the spec contract.

**Strengths**:

- The navigation is rendered at the layout level, so it does not remount.
- The nested view key reuses `setPrefix` invalidation.
- The ramp is declared in `research-declarations`, served, and pinned.
- The functional core is separated from the imperative shell.
- `StatusBadge` takes the ramp as a value.
- The renderer follows `set.views[].href`.

**Findings**:

- major, medium: Phase 6 §1, D10, Phase 8. The open member follows a
  re-derived `defaultMember`. Latch it for the visit, and add tests for
  deleting the default member on the set URL.
- major, high: Phase dependencies. Phase 8 needs Phase 3's toast.
- major, high: D13, Phase 9, Phase 10. Runtime sets and deleted files are
  outside the snapshot and restore. Make the lifecycle part of the harness.
- minor, high: D7, Phase 5. The guard misses `api/` modules and
  `status-variant.ts`.
- minor, medium: Phase 6 §1. Two parallel lookups. Make
  `useActiveDocRelPath` the single seam, and generalise the set step by "set
  to read".
- minor, medium: D1. The five-stage limit is implicit. Assert it at
  declaration.
- minor, high: Phases 1–2. The spec is not updated for `statusRamp`,
  `latest.status` or search `status`.
- suggestion, medium: Key Discoveries. Pin `setView` invalidation in
  `use-doc-events.test.ts`.

### Code Quality

**Summary**: The plan is well structured for maintainability. The risks
concentrate in the set page's state model, spread over several places, and in
`SetPage.tsx` accruing responsibilities across three phases.

**Strengths**:

- The declared ramp replaces a per-type map.
- The lookup steps are extracted, not duplicated.
- There is one tolerance module.
- `composeMemberBody` is pure.
- The directory rule replaces the filename list.
- The nested query key is reused.

**Findings**:

- major, high: Phase 6 §1, Phase 8. There is no single domain type for what
  the document area shows. Add an `OpenDocument` union.
- major, medium: Phase 6 §3. `SetPage.tsx` is a god component. Split it into
  `SetPageLayout` and `DocumentArea`.
- minor, high: Phase 1 §2. `StatusBadge` gets two variant props.
- minor, high: Phase 5 §4. The directory rule misses the `api/` hooks.
- minor, medium: Phase 5 §2. Each primitive builds member links. Provide one
  member-link capability.
- minor, medium: Phase 8. `useMemberPresence` takes positional booleans.
- minor, medium: Phase 1 §2. `null` from `useStatusRamp` is overloaded.
- suggestion: Phase 1 §3. Five copies of the blend.
- suggestion: Phase 5 §1. The tolerance readers should carry data.
- suggestion: Phase 6 §1. The view key and fetch come from different fields.

### Test Coverage

**Summary**: Almost every criterion maps to a test at the right level. The
weak points are filters that do not select the new tests, e2e specs that
cannot be red first, a scrolling assertion that does not exist, untested error
paths, and runtime fixture cleanup.

**Strengths**:

- Explicit test levels.
- A non-derivation test.
- Pure logic tested directly.
- A Rust ramp pin.
- A request-count spec.
- Live-badge waits.

**Findings**:

- major, high: Phases 3–8. The Vitest filters name files. Rewrite them
  against the describe titles.
- major, high: Phase 9. The e2e specs cannot be red first. Move the builder
  into Phase 6 and write each spec in its implementing phase.
- major, medium: Phase 6. There are no supplied-document tests for the
  unreadable or unrecognised outline or the unrecognised brief.
- major, high: Phase 6. The scrolling assertion does not exist. Add a
  Playwright scroll test.
- major, medium: Phase 6. Fetch failures, a missing set and the loading
  state are untested.
- major, medium: Phases 9–10. Runtime sets escape the snapshot.
- minor, medium: Phase 9. The request-count readiness and window are
  under-specified.
- minor, high: Phase 1. The gate does not check the stage-to-token mapping,
  and `oklabMix` has no known-value tests.
- minor, medium: Phases 6–8. The chrome wording is not asserted exactly.
- minor, medium: Phase 5. The guard can pass vacuously.
- minor, medium: Phase 5. The page-level tolerance check omits the unknown
  block and the unknown notice tone.
- minor, medium: Phases 6, 8. Hook edge cases are untested.
- minor, medium: Phases 1–2. Normalisation of the missing fields is
  untested.

### Correctness

**Summary**: The ramp mapping and the etag unquoting are correct. The empty
state, line count and frontmatter-strip rules are wrong or underspecified, and
the set URL's open member and the reading place are unstable under live
change.

**Strengths**:

- The `statusChipVariant` boundaries are safe.
- The etag unquoting matches `docs.rs:103`.
- The research → research-declarations dependency exists.
- The nested key is invalidated.
- `resolveSetMemberAddress` handles the root and assets.
- The `:has(>)` rule matches the route tree.

**Findings**:

- major, high: Phase 5 §1. Empty arrays must show `empty`
  (`topic_page.rs:216-288`).
- major, high: Phase 7. The trailing newline must follow `str::lines()`.
- major, high: Phase 7. Strip the frontmatter on every path.
- major, medium: Phase 6 §1 with Phase 8. Latch the default member.
- major, medium: Phase 8. Key the reading place by path, and match by
  occurrence.
- minor, medium: Phase 8. Give the full presence transition table.
- minor, medium: Phase 6 §1. The active path is `undefined` unless a member
  is open.
- minor, medium: Phase 1 §2. Absent `statusRamp` throws. Normalise it.
- minor, high: Phase 1 §2. The `LibraryTypeView` local closure clashes.
- minor, medium: Phase 6. The `listing` open member should default to the
  root.
- minor, medium: Phase 9. `writeTopicSet` readiness.
- suggestion, low: Phase 7. Reference links across parts.

### Standards

**Summary**: The plan follows most conventions and takes accessibility
seriously. It breaks the CSS literal gates, uses filters that do not match the
test titles, and adds a second unscoped global stylesheet.

**Strengths**:

- Directory layout.
- Token parity.
- Accessibility designed in.
- Generic names.
- Real `mise` tasks.

**Findings**:

- major, high: Phases 1, 3–7. The CSS literal gates.
- major, high: Phases 2–8. The filters.
- major, high: Phase 4. The second global stylesheet.
- minor, high: Phase 1. `StatusBadge` gets a second prop.
- minor, high: Phase 3. The warn toast's prefix and icon.
- minor, medium: Phase 5. The `libraryLink` signature, and `LibraryLinkTo`.
- minor, high: Phases 5–6. The guard misses `api/` modules.
- minor, medium: Phase 1. A home for the mix tokens.
- minor, high: Phase 7. Section and chip-list labelling.
- minor, high: Phase 1. Stale comments.
- suggestion: Snippet width.

### Usability

**Summary**: The plan follows the export closely and opts later set types in
by declaration. The weak points are in live and transitional states (checklist
flicker, reading place across members, chip colour flash), runtime fixtures
with no crash protection, the guard's gaps, helpers that do not compose, and a
view failure that takes down the page.

**Strengths**:

- Zero-configuration opt-in.
- The directory rule.
- Generic accessible names.
- Export wording.
- `writeTopicSet` waits.
- The ramp drift test.

**Findings**:

- major, high: Phase 4. Markdown body links are unstyled.
- major, medium: Phases 7–8. The checklist flickers.
- major, medium: Phases 6, 8. The reading place overrides the scroll reset.
- major, high: Phase 1. The chip colours flash.
- major, high: Phase 9. Runtime sets have no crash protection.
- minor, high: Phase 5. The guard misses JSX text and has no failure
  wording.
- minor, medium: Phase 6. A view failure takes down the page.
- minor, high: Phases 1, 6. The helpers do not compose.
- minor, medium: Phase 1. A sixth stage goes silently neutral.
- minor, medium: Phase 4. Wikilinks lose the mono look.
- suggestion, low: Phase 6. Scroll the active entry into view.

### Compatibility

**Summary**: The wire changes are additive, and every consumer is internal.
The risks are existing gates the plan does not mention (`migration.test.ts`,
the resolved-styles specs, the full-page baselines), unspecified
normalisation, the unupdated spec and fixture, and an orphaned vocab fixture.

**Strengths**:

- Additive, nullable fields.
- The public API snapshot is scoped to `corpus`.
- `SetDeclaration` literals are found with `rg`.
- The variant rename is safe.
- The contract fixture is refreshed.
- The etag rule is right.

**Findings**:

- major, high: Phases 1, 3–6. `migration.test.ts`, including the
  `color-mix` convention.
- major, medium: Phase 6. `detail-eyebrow-resolved-colours`,
  `fixture-coverage` and `library-links` break.
- major, medium: Phases 2–4. The baselines drift before Phase 10.
- minor, high: Migration Notes. The normalisation and the endpoint name.
- minor, high: Phases 1–2. The spec, the contract fixture, and the
  `declared_doc_types.rs` and `api_types.rs` exact-object tests.
- minor, medium: Phase 1. The status-vocab fixture is orphaned.
- suggestion, low: The browser floor and fallback declarations.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-17

**Verdict:** REVISE

### Previously Identified Issues

- 🟡 **Architecture + Correctness**: The open member on the set URL follows
  a re-derived `defaultMember`. Partially resolved: the latch was added,
  but it could be seeded from a cached view, and the Back link looped (see
  below).
- 🟡 **Correctness**: The section empty state ignores empty arrays.
  Resolved.
- 🟡 **Correctness**: Line counting leaves the trailing newline undefined.
  Resolved (the rule matches `Outline::parse`).
- 🟡 **Correctness**: The etag-mismatch fallback skips the frontmatter
  strip. Resolved.
- 🟡 **Correctness + Usability**: The reading place overrides the scroll
  reset. Resolved.
- 🟡 **Usability**: The checklist flickers on a live outline change.
  Resolved (but the held composition was not scoped to its member; see
  below).
- 🟡 **Usability + Code Quality**: `null` means both pending and none.
  Resolved.
- 🟡 **Usability**: Markdown body links are unstyled. Resolved.
- 🟡 **Standards + Compatibility**: The CSS breaks the
  `migration.test.ts` gates. Resolved.
- 🟡 **Standards + Test Coverage**: The test filters name files. Resolved.
- 🟡 **Standards**: A second unscoped global stylesheet. Resolved.
- 🟡 **Architecture + Test Coverage + Usability**: The runtime fixture
  lifecycle. Resolved, apart from the restore contract and the Docker lane
  (see below).
- 🟡 **Architecture**: The Phase 8 → Phase 3 dependency. Resolved.
- 🟡 **Code Quality**: No single domain type. Resolved (D16).
- 🟡 **Code Quality**: The `SetPage.tsx` god component. Resolved.
- 🟡 **Test Coverage**: The e2e specs cannot be red first. Resolved.
- 🟡 **Test Coverage**: No supplied-document outline or brief states.
  Resolved.
- 🟡 **Test Coverage**: The scrolling assertion is missing. Resolved.
- 🟡 **Test Coverage**: Fetch failures and the loading state. Partially
  resolved (the `resolving` state was untested).
- 🟡 **Compatibility**: The resolved-styles, `fixture-coverage` and
  `library-links` specs break. Resolved.
- 🟡 **Compatibility**: The baselines drift before Phase 10. Resolved.
- 🔵 All the minor findings are resolved except: hook edge cases (partially
  resolved), the `setMemberLink` signature (partially resolved), and the
  spec's `latest.status` (partially resolved).
- 🔵 **Usability**: Scroll the active entry into view. Not adopted: the
  export does not do it, and the gap analysis does not ask for it.

### New Issues Introduced

- 🟡 **Architecture + Code Quality + Correctness**: The stateful inputs to
  `OpenDocument` are computed twice, in two component trees, because the
  toast's `useActiveDocRelPath` sits outside `SetPage`.
- 🟡 **Correctness**: The latch and the presence state are seeded from
  stale cached queries (`staleTime: Infinity`).
- 🟡 **Correctness**: On the set URL, the removed state's Back link leads
  back to itself.
- 🟡 **Correctness**: `useMemberBody`'s held composition is not scoped to
  the open member.
- 🟡 **Compatibility**: View 8a deletes a server fixture from a Docker
  container that cannot reach it.
- 🔵 **Correctness**: The presence table contradicts `openDocumentOf` for
  an unseen path, and `listedInSet` does not say whether it includes the
  root.
- 🔵 **Compatibility**: `restoreFixtures` rejects snapshot entries for
  files that have since been deleted.
- 🔵 **Usability**: A pending ramp flashes every type's chips neutral.
- 🔵 **Usability**: A failing view refetch would blank a live page.
- 🔵 **Standards**: The link-system test asserts a false invariant
  (`code-syntax.global.css` exists).
- 🔵 **Standards + Test Coverage**: Phase 5's guard test names modules
  that later phases create.
- 🔵 **Standards**: The mark height reuses a type-scale token.
- 🔵 **Code Quality**: The open-path rule is buried inside
  `openDocumentOf`.
- 🔵 **Test Coverage**: `useMemberBody` is tested in only one refetch
  order.

### Assessment

The revision resolved nearly all of the pass-1 findings. The new majors
come from the state the latch introduced, from the Docker lane, and from
the held composition. All of them were fixed mechanically in this pass:

- one owner for `OpenDocument`, published through an `OpenSetMember`
  context;
- a latch keyed by location key and seeded only from fresh data;
- presence that counts only fresh observations and includes the root;
- a held composition scoped to its path;
- a Docker lane that mounts the fixture root, with snapshot and restore;
- a recursive restore contract;
- status chips withheld while the ramp is pending;
- D17 keeping the last page when a refetch fails;
- exact guard registration per phase;
- the corrected `setMemberLink` signature and global-stylesheet invariant.

A third pass verifies them.

## Re-Review (Pass 3) — 2026-12-17

**Verdict:** REVISE

### Previously Identified Issues

- 🟡 **Architecture + Code Quality + Correctness**: `OpenDocument`'s
  inputs are computed twice. Resolved (`OpenSetMember`, with `SetPage` as
  the only owner).
- 🟡 **Correctness**: The latch and presence are seeded from stale cache.
  Partially resolved: freshness was gated, but nothing triggered a fresh
  fetch, and the anchor for "opened" was ambiguous.
- 🟡 **Correctness**: The Back link loops on the set URL. Still present:
  TanStack Router mints no new location key for a same-URL navigation.
- 🟡 **Correctness**: `useMemberBody`'s held composition is not scoped to
  its path. Resolved.
- 🟡 **Compatibility**: View 8a in the Docker lane. Partially resolved:
  the mount was added, but the host global setup cannot run in the
  container.
- 🔵 All the minor findings from pass 2 are resolved: the presence table,
  the restore contract, the pending-chip flash, D17 on refetch, the
  global-stylesheet invariant, the guard's phasing, the mark height,
  `openPathOf`, the refetch orders, and the spec's `latest.status`.

### New Issues Introduced

- 🟡 **Architecture**: Freshness was anchored to "page opened" while the
  latch was anchored to the location key, and `SetPage` is not remounted
  across sets.
- 🟡 **Test Coverage**: No test showed that cached data cannot seed
  member presence.
- 🟡 **Compatibility**: The host lane's `global-setup.ts` cannot run
  inside the container as written.
- 🔵 **Code Quality + Test Coverage**: The loading state and `pending`
  sat outside the `OpenDocument` and open-path types.
- 🔵 **Code Quality**: One freshness flag had three meanings, and body
  freshness was a hidden input.
- 🔵 **Architecture**: `OpenSetMember`'s `undefined` was ambiguous.
- 🔵 **Architecture + Compatibility**: The Docker mount was wider than
  needed, and restored files were root-owned on Linux.
- 🔵 **Test Coverage**: Clearing `OpenSetMember` on navigation was
  untested.
- 🔵 **Correctness**: Nothing triggered the fresh fetch, and a failed
  first refetch hung on loading.
- 🔵 **Usability**: The presenters could not express a withheld chip, and
  a facet option would lose its label.
- Standards: no findings.

### Assessment

The pass-2 machinery held together. Its edges are fixed in this pass:

- one **set page visit** anchor (`useSetPageVisit`), started by a new
  location key or `restart()`, which invalidates the set and view queries;
  freshness is `isFreshFor(visit, query)`, per source (`setFresh`,
  `viewFresh`, and `freshForVisit` in the presence observation);
- `BackToSet` restarts the visit when it targets the current URL;
- a failed first refetch is `unreadable`;
- `{ shows: "loading" }` and a tagged `openPathOf` result;
- a tagged `OpenSetMember` value, with a test for clearing it on
  navigation;
- the withheld-chip presenter contract;
- a Docker lane that mounts only `llm-agent-planning`, runs as the
  invoking user on Linux, and has its own setup and teardown through
  `guardFixtures` and `releaseFixtures`.

A fourth pass verifies them.

## Re-Review (Pass 4) — 2026-12-17

**Verdict:** REVISE

### Previously Identified Issues

- 🟡 **Correctness**: The Back link loops on the set URL. Resolved
  (`BackToSet` restarts the visit; TanStack's same-URL behaviour was
  confirmed).
- 🟡 **Architecture**: Two anchors for a visit. Resolved (one
  `useSetPageVisit`).
- 🟡 **Test Coverage**: No test that cached data cannot seed presence.
  Resolved.
- 🟡 **Compatibility**: The host global setup in Docker. Resolved (a
  separate Docker setup and teardown).
- 🔵 All the minor findings from pass 3 are resolved except one: body
  freshness was still a hidden input (partially resolved).
- Standards: clean in pass 3, so not re-run.

### New Issues Introduced

- 🟡 **Architecture + Code Quality + Usability**: `isFreshFor` drops to
  false on every refetch, but it gates the whole document area to
  `loading`. The open member blanks on every live change, which defeats
  `useReadingPlace`, the held composition and D17.
- 🟡 **Architecture + Usability**: A visit starts on every location key,
  so every member click inside the set refetches the set and view and
  flashes `loading`.
- 🟡 **Correctness + Test Coverage**: The member body is never refetched
  for a visit, so a revisited member stays on `loading`.
- 🟡 **Correctness**: `isFreshFor` ignores failed requests. A 404 body (an
  unknown member path) or a failed set refetch never settles.
- 🟡 **Correctness**: The root's link went to the set URL, which shows the
  default member, so the manifest could not be opened. **Fixed in this
  pass**: on a set page the root uses the member route
  `{setId}/manifest.md`.
- 🟡 **Compatibility**: `--user` breaks the container's `npm ci` on Linux.
  **Fixed in this pass**: the container stays root, and teardown chowns
  the restored files to the host uid and gid.
- 🔵 **Compatibility**: The Docker snapshot file was unnamed and not
  gitignored. **Fixed** (`.e2e-docker-fixture-snapshot.json`).
- 🔵 **Code Quality**: `openDocumentOf` repeats presence's rule; the
  `LatchedDefault` union is only partly specified; `useSetPageVisit` does
  not name the queries it invalidates; the open-document chain should
  move into one hook.
- 🔵 **Test Coverage**: The freshness tests depend on the clock.
- 🔵 **Correctness**: When `startedAt` advances is unspecified.
- 🔵 **Usability**: A revisit can replace a good cached page with the
  unreadable state.

### Assessment

The plan is not converging in one area. Since pass 2, each fix to the
set-URL default-member latch and its stale-cache guard has produced new
majors in the same machinery: the latch and presence, then the visit
anchor, then freshness semantics. The rest of the plan has converged.
Every other lens finding is resolved, or was fixed mechanically in this
pass.

The remaining design question is escalated to the author rather than
patched a fifth time. Should the guard against stale cached data rely on
TanStack's invalidation state, with SSE invalidating the set, view and
body queries on change, instead of a visit clock? Or should D10 be
revisited, so that the set URL redirects to its default member's URL?

## Re-Review (Pass 5) — 2026-12-17

**Verdict:** REVISE

Before this pass the author chose option A (recorded as D18): cached data
is trusted unless TanStack Query has invalidated it, which replaces the
visit clock. Lenses re-run: architecture, code quality, test coverage,
correctness, usability and compatibility.

### Previously Identified Issues

- 🟡 **Architecture + Code Quality + Usability**: The document area showed
  loading on every refetch. Resolved: pages render from cache whatever
  its standing.
- 🟡 **Architecture + Usability**: Every member click refetched the set.
  Resolved: no invalidation is tied to navigation.
- 🟡 **Correctness + Test Coverage**: A revisited member hung on loading.
  Resolved.
- 🟡 **Correctness**: Failed requests never settled. Resolved: `failed`
  counts as settled.
- 🔵 **Code Quality**: The open-document chain was scattered, the
  `LatchedDefault` union was partly specified, and `openDocumentOf`
  repeated presence's rule. Resolved (`useOpenDocument`, a closed union,
  `sightingOf`).
- 🔵 **Test Coverage**: Tests depended on the clock. Resolved (the clock
  is gone).
- 🔵 **Usability**: A revisit replaced a good cached page with an error.
  Resolved.

### New Issues Introduced

All were fixed in this pass:

- 🟡 **Architecture + Correctness**: The open document was identified by
  its path within the set, and the latch and presence were reset in
  effects. That carried state across sets that share a path and flashed
  wrong states. **Fixed**: everything is keyed by `openMember` (the
  project path), the latch records its `SetKey`, and both are derived
  during render.
- 🟡 **Usability + Correctness**: A body request that failed with nothing
  cached had no defined state. **Fixed**: the unreadable state shows in
  the body area, and a failed refetch keeps the cached body.
- 🟡 **Compatibility + Correctness**: `isStale` is false for a disabled
  query. **Fixed**: `current` also requires the query to be enabled and
  its status to be `success`.
- 🟡 **Test Coverage**: The test clients used `staleTime: 0`. **Fixed**:
  a `createQueryClient` factory is used by every set-page test.
- 🔵 Fixed: `missing` came from a stale docs listing; errored-refetch,
  in-retry and latched-but-failed tests were missing; the listing default
  sat in the latch; `listsMember` is now one predicate; D16 is marked as
  the end state; release has its own `SetUrl` context; D18 now names the
  set URL's wait; the back label on a set with no view; whole-set
  deletion is pinned; Phase 10 takes a fixture scope.

### Assessment

Option A resolved every pass-4 finding about the visit clock. The new
issues are refinements of that model, not further oscillation, and each
was fixed in place. A further pass should confirm that the plan now
converges.

## Re-Review (Pass 6) — 2026-12-17

**Verdict:** REVISE

### Previously Identified Issues

- 🟡 **Architecture + Correctness**: State was keyed by the path within
  the set, and resets ran in effects. Resolved.
- 🟡 **Usability + Correctness**: A failed body had no defined state.
  Resolved, though the fix brought in a nested page (see below).
- 🟡 **Compatibility + Correctness**: `isStale` is false for disabled
  queries. Resolved.
- 🟡 **Test Coverage**: The test client did not use production's
  `staleTime`. Resolved.
- 🔵 All the pass-5 minor findings are resolved. Compatibility is now
  clean.

### New Issues Introduced

All were fixed in this pass:

- 🟡 **Usability**: The unreadable state reused inside the set page was a
  full page nested in the column. **Fixed**: an inline error `Notice`
  with `LoadErrorSurface`'s sentence and `BackToSet`. The full page is
  kept only for the whole-page lookup.
- 🟡 **Correctness**: A latched `none` blanked the document area after a
  set-level error was repaired. **Fixed**: a `null` default never
  latches.
- 🟡 **Architecture**: The reading place watched the raw body rather than
  the held composition. **Fixed**: it watches what the pane renders, and
  the second of Phases 7 and 8 to land wires and tests it.
- 🟡 **Test Coverage**: The presence keying test could not fail, and
  Phase 6 asserted outcomes that only arrive in Phase 8. **Fixed**: there
  are now discriminating keying cases, and the Phase 8 page-level cases
  moved to Phase 8.
- 🔵 Also fixed: whole-set deletion flashing the removed state (a set 404
  now means `missing`); retry by reopening; one path for the toast and the
  removed state; `openMember` and `watchedMember` defined; the
  adjust-state-while-rendering pattern named, with `StrictMode` cases;
  `useMemberBody`'s page union; the scroll-reset stub; the failed-refetch
  composition tests; the set-id label and teardown ownership tests; the
  `useLibraryDocument` `enabled` option; the misplaced Phase 5 test moved;
  the `StatusBadge` comment deleted.

### Assessment

The findings keep shrinking in scope. They are now edge cases of the
option-A model, not structural problems, and no further design question
needs the author. One more pass will check for convergence.

## Re-Review (Pass 7) — 2026-12-17

**Verdict:** COMMENT

Lenses re-run: architecture, code quality, correctness, test coverage and
usability. Compatibility was clean in pass 6.

### Previously Identified Issues

- 🟡 **Usability**: The nested full-page error. Resolved.
- 🟡 **Correctness**: A latched `none` blanked the document area.
  Resolved.
- 🟡 **Architecture**: The reading place watched the raw body. Resolved.
- 🟡 **Test Coverage**: The keying test could not fail, and Phase 6
  asserted Phase 8 outcomes. Resolved.
- 🔵 All the pass-6 minor findings are resolved.

### New Issues Introduced

There are no major findings. The minor findings and suggestions were
fixed in this pass:

- 🔵 **Usability**: "‹ Back to …" did nothing on the set URL's error
  notice. It now also requests a failed view or body again. The inline
  notice carries `LoadErrorSurface`'s title.
- 🔵 **Correctness**: A `null` default flashed loading on every refetch.
  It now opens nothing whatever the standing. A failed set refetch with a
  current body counts as listed.
- 🔵 **Architecture + Code Quality**: The pane's scroll had two owners.
  One `useDocumentPanePlace` hook now owns the reset and the reading
  place, reading the pane through a `DocumentPane` context, and
  `DocumentArea` owns `useMemberBody`. The published member now has one
  name (`watchedMember`), published in a layout effect.
- 🔵 **Code Quality**: The `SetUrl` readers are split; `MemberBody` is
  extracted; the closure is renamed `statusChipUnlessPending`.
- 🔵 **Test Coverage**: A shared `stubScrollBox` helper; the
  held-composition test is listed in both Phases 7 and 8; the removed
  state asserts the full project path; there is a `LibraryDocView`
  pending-chip case.
- Not changed: the not-found state keeps the set-relative path. Its
  wording is the spec's, and the difference is deliberate.

### Assessment

The plan has converged. No lens raises a major finding, and the D18 model
holds in every scenario the correctness lens walked. The plan is ready
for implementation.
