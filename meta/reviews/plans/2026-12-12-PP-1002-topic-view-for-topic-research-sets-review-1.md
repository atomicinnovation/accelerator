---
type: "plan-review"
id: "2026-12-12-PP-1002-topic-view-for-topic-research-sets-review-1"
title: "Plan Review: Topic View for Topic-Research Sets Implementation Plan"
date: "2026-12-12T16:08:42+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-12-PP-1002-topic-view-for-topic-research-sets"
reviewer: "Toby Clemson"
verdict: "APPROVE"
lenses: ["architecture", "correctness", "test-coverage", "code-quality", "standards", "compatibility", "usability", "documentation"]
review_number: 1
review_pass: 8
tags: ["research", "visualiser", "research-crate", "topic-research"]
last_updated: "2026-12-12T21:15:08+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Topic View for Topic-Research Sets Implementation Plan

**Verdict:** REVISE

The plan's structure is sound and well sequenced. It records the decision
first, then builds the crate edge, closes the contract both ways, and grows
pure `research` rules bottom-up behind a translation-only server module. Every
rule is tested first, and the work-item criteria map onto domain and HTTP
tests. The weaknesses are at the edges. The frontmatter translation is
written a second time in the visualiser and already disagrees with
`conduct`'s reader. The wire shape, which PP-1001 is told to read from the
spec, never reaches the spec, and its trust, null and naming conventions are
underspecified. `TopicView::of` carries rules of its own despite its stated
invariant. And several boundaries (an unreadable outline, rule 6, the
placement table against the path builders, the no-rules scan against the
module's own tests) are not pinned.

### Cross-Cutting Themes

- **Two translators of one on-disk contract** (flagged by: architecture,
  compatibility, correctness) — `reading.rs` reads counts as JSON integers
  only. `research-adapters` reads `"3"` as `Count(3)` and `null` as
  `Missing`. The topic view and `conduct` would therefore give opposite stale
  marks for the same files.
- **The wire shape is not a contract yet** (flagged by: usability,
  compatibility, documentation, standards) — The spec is not given the
  shape. Null versus absent is unstated. Trust is spread across optional
  keys. Paths are not called `setRelativePath`. Discriminators and count
  names are mixed. Nothing pins the full JSON.
- **The "rules only in `research`" invariant is not held**
  (flagged by: code-quality, architecture) — `TopicView::of` holds the
  answered, summary, order and unassigned rules. The handler decides which
  member is the outline. Nothing stops `research::` imports outside
  `topic_view*`.
- **"Pair" and "skipped" are used in two senses** (flagged by: code-quality,
  usability, documentation) — `summary.pairs` counts (focus area, profile)
  while the glossary's pair is (item, profile). And "skipped" differs from
  the planner's.
- **The no-rules source scan defeats itself** (flagged by: test-coverage,
  correctness) — it scans files that hold unit tests with realistic fixtures,
  and it has no guard against passing over nothing.
- **ADR-0081 qualifies ADR-0078 silently** (flagged by: architecture,
  documentation, standards).
- **The route template is written twice** (flagged by: code-quality,
  architecture, usability).
- **The existing `api_sets.rs` exact assertion will break** (flagged by:
  compatibility, test-coverage).

### Tradeoff Analysis

- **API discoverability vs context isolation**: standards wants the handler
  under `src/api/`, where every endpoint lives. Architecture wants the
  research context kept in one module that a scan can fence. The registry's
  merge in `api::mount` already serves as the index. Keep the isolation.
- **Fewer duplicated adapters vs fewer crates**: two identical
  `UnicodeTables` delegates against a new shared adapter crate. Keep the
  duplication, since it is two short delegates, and record it as deliberate.

### Findings

#### Major

- 🟡 **Architecture + Compatibility + Correctness**: Count translation
  diverges from the reader `conduct` uses
  **Location**: Phase 9 §3 `reading.rs`; Phase 5 §1
  A quoted `"3"` or a `null` count reads differently in the view and in
  `conduct`, so stale marks disagree. The key names are also duplicated.
- 🟡 **Usability + Compatibility + Documentation**: The wire shape never
  reaches the spec and is pinned by no contract
  **Location**: Phase 1 §2; Phase 9 §3 `wire.rs`
  PP-1001 is told to read the shape from the spec, but the spec is given
  only the URL and the 404s.
- 🟡 **Code Quality**: `TopicView::of` carries rules of its own
  **Location**: Phase 8, How `of` composes
  The answered, unassigned, summary and order rules, and the outline
  choice, live in the composer.
- 🟡 **Code Quality + Correctness + Test Coverage**: An outline read
  failure is swallowed into "everything unmatched"
  **Location**: Phase 9 §3 `topic_get` step 3
  An I/O failure gives a plausible but wrong view, with no log and no
  signal.
- 🟡 **Code Quality**: "Skipped" gains a second, divergent meaning
  **Location**: Phase 7 §3
  The planner reads an absent `source_profiles` as `["web"]`
  (`research-adapters/src/topic.rs:135-140`), while the view skips nothing.
- 🟡 **Architecture + Documentation + Standards**: The research-context
  boundary is not enforced, and ADR-0078's consequence is amended without
  saying so
  **Location**: Phase 1 §1; Phase 9 §5
  `unicode_tables.rs` already sits outside `topic_view*`, and no scan
  forbids `research::` elsewhere.
- 🟡 **Usability**: Trust is flattened into scattered optional keys
  **Location**: The wire shape
  `status?`, `reopened?`, `setError?` and per-document `stale?` carry no
  type-level link to each other.
- 🟡 **Usability + Documentation + Standards**: `summary.pairs` and
  `summary.rounds` contradict the domain terms
  **Location**: Phase 8 step 8
  The counts disagree with the arrays beside them and with the glossary.
- 🟡 **Test Coverage + Correctness**: The no-rules scan collides with the
  module's own unit tests
  **Location**: Phase 9 §5
  Realistic fixtures contain `"findings/"` and `"level-note"`, and the scan
  has no vacuity guard and no self-check.
- 🟡 **Test Coverage**: Edge rule 6 has no test
  **Location**: Phase 8 tests
  No test covers a finding with no `source_profile`, or one with no
  `question`.
- 🟡 **Test Coverage**: The placement layout table is not tied to the path
  builders
  **Location**: Phases 4 and 6
  The layout is described a third time, and nothing checks it against what
  `conduct` writes.
- 🟡 **Documentation**: No CHANGELOG entry
  **Location**: Phase 9
  `[Unreleased]` records every visualiser API addition.
- 🟡 **Documentation**: The work-item amendment leaves contradicting
  passages
  **Location**: Phase 1 §3
  These are "five exported, three new", "export … freshness", the size
  line, and the outline-item term.
- 🟡 **Documentation**: The rename to "topic view" orphans "derived set
  response" references
  **Location**: Overview; Phase 1 §2
  PP-1001 uses the old term about 15 times.
- 🟡 **Standards**: The new `SetView` trait collides with the existing
  `doc_type_view::SetView`
  **Location**: Phase 9 §2
- 🟡 **Standards + Usability + Compatibility**: Paths are named `path` and
  `document` instead of `setRelativePath`
  **Location**: The wire shape

#### Minor

- 🔵 **Correctness**: Top-level names are matched case-sensitively, while
  the shape admits `outline.MD` — Phase 6, Phase 9 §3
- 🔵 **Correctness + Usability**: `unassignedProfile` is undefined for
  unmatched findings — Phase 8 step 5
- 🔵 **Correctness + Code Quality**: The level-note join key ("stem") is
  ambiguous, and its path grammar is encoded a third time — Phase 6
- 🔵 **Correctness**: Round grouping leaves the empty leading group,
  duplicate headings and un-numbered headings unspecified — Phase 7 §1,
  Phase 8 step 8
- 🔵 **Correctness**: The view's "researched" ignores `conduct`'s finding
  validation — Phase 8 step 7
- 🔵 **Compatibility + Usability + Standards**: Null versus absent is
  unspecified — The wire shape
- 🔵 **Compatibility**: PP-923 and PP-997 would break the closed enums and
  the positional `focusArea` — The wire shape
- 🔵 **Compatibility + Test Coverage**: The `api_sets.rs` exact set
  assertion will break — Phase 9 §4
- 🔵 **Usability + Standards**: Tagged unions use different discriminator
  keys — The wire shape
- 🔵 **Usability + Code Quality + Architecture**: The route template is
  written twice, and lookup is left to each view — Phase 9 §2–3
- 🔵 **Architecture**: The handler decides which member is the outline —
  Phase 9 §3
- 🔵 **Architecture**: Identity by pointer equality is an unrecorded rule —
  Phase 9 §1
- 🔵 **Architecture**: `every_set_page_type_has_a_view` adds an unrecorded
  rule — Phase 9 §5
- 🔵 **Code Quality + Standards**: Kind tokens are spelled twice or three
  times, and `DocumentKind` contradicts "member kind" — Phase 6
- 🔵 **Code Quality + Architecture**: `Fields` is a union bag — Phase 5 §1
- 🔵 **Code Quality**: Trust is represented twice (`staleness: Option`) —
  Phase 8
- 🔵 **Standards**: `folder: "reports/"` departs from `directory` —
  The wire shape
- 🔵 **Standards**: `summary.rounds` is a count where `rounds` is a list
  elsewhere — The wire shape
- 🔵 **Standards**: The frontend `type` departs from the `interface`
  convention and from the Rust name — Phase 9 §6
- 🔵 **Standards**: The contract test does not pin the view-link keys —
  Phase 9 §6
- 🔵 **Standards**: The handler sits outside `src/api/` — Phase 9 §3
- 🔵 **Test Coverage**: The summary counts rest on one test — Phase 8
- 🔵 **Test Coverage**: A missing brief, a malformed brief and an
  unreadable outline are untested — Phase 8, Phase 9
- 🔵 **Test Coverage**: No test follows an encoded href back to its route —
  Phase 9
- 🔵 **Test Coverage**: Staleness and ordering boundaries are only partly
  pinned — Phase 5 §3, Phase 8
- 🔵 **Test Coverage**: Wire tokens and count boundaries are not
  enumerated — Phase 9 §3
- 🔵 **Test Coverage**: The live re-derivation test could be timing
  dependent — Phase 9 §5
- 🔵 **Documentation**: ADR-0081 should name the ADR-0078 consequence it
  narrows — Phase 1 §1
- 🔵 **Documentation**: The spec is not re-checked against what Phase 9
  serves — Phase 9

#### Suggestions

- 🔵 **Code Quality + Usability**: A positional `usize` serves as the
  focus-area identity
- 🔵 **Code Quality + Architecture**: There are two identical
  `UnicodeTables` delegates
- 🔵 **Usability**: The view-required invariant's failure should say what
  to do
- 🔵 **Compatibility**: The spec should say that the two resources are
  separate snapshots
- 🔵 **Compatibility**: Return 404s through `ApiError::NotFound`
- 🔵 **Correctness**: A null `kind` and a non-string `status` get
  misleading reasons
- 🔵 **Correctness**: The outline is read after the index snapshot (a
  race)
- 🔵 **Test Coverage**: The view's grouping should read the comparison
  table too
- 🔵 **Standards**: The comparison TSV departs from the fixture
  conventions
- 🔵 **Standards**: ADR-0081 should formally link ADR-0078
- 🔵 **Documentation**: Update the `research` crate's scope doc

### Strengths

- ✅ The core is functional and the shell imperative. `TopicView::of` is
  pure over plain values and the `UnicodeText` port. I/O and serde stay in
  the visualiser, and `research` stays serde-free.
- ✅ Pulling the NFKC fold into a `unicode-text` technical library keeps
  reqwest, rustls and hickory out of the server binary.
- ✅ The view is hosted under the research namespace and advertised
  through `set.views`, rather than at a generic `/derived` URL. ADR-0081
  records the alternatives before any code depends on them.
- ✅ Keying views on declaration identity keeps the generic handlers
  type-blind and the existing naming scans green.
- ✅ Phase 4 closes the layout-to-shape contract in both directions, with a
  deliberate mutation check.
- ✅ The domain vocabulary is strong: `ManifestStanding`, `ManifestFault`,
  `StaleCause`, `UnplacedReason` and `PairState` make states explicit.
- ✅ One comparison table feeds both the planner's test and the HTTP test,
  and a row count stops it shrinking silently.
- ✅ `set.views` is purely additive. The frontend type, the exact-key test
  and the fixture change together. Every pinned surface is held to
  additions only.
- ✅ Each phase follows the dependency order and can merge on its own. The
  library-crate checklist is covered in full.

### Recommended Changes

1. **Share the frontmatter-reading rule** (addresses: count translation
   diverges). This is for the user to decide.
2. **Write the full wire shape into the spec, and pin it with a golden
   test** (addresses: wire shape not in spec, null versus absent, spec not
   re-checked).
3. **Decide the wire's trust, null and naming conventions** (addresses:
   trust flattened, `setRelativePath`, discriminators, `folder`, summary
   names, `unassignedProfile`, positional `focusArea`). This is for the
   user to decide.
4. **Extract the composer's embedded rules into named `research` rules**,
   and let `research` say which member is the outline (addresses:
   `TopicView::of` carries rules, the handler decides the outline).
5. **Decide how an unreadable outline is surfaced** (addresses: outline
   read failure swallowed). This is for the user to decide.
6. **Decide what a brief with no `source_profiles` means** (addresses:
   "skipped" divergent meaning). This is for the user to decide.
7. **Fence the research context in the server, and record the ADR-0078
   refinement** (addresses: boundary not enforced, the `every_set_page`
   rule, pointer identity).
8. **Fix the no-rules scan, and add the missing tests** (addresses: the
   scan collides, rule 6, placement against the builders, summary, brief
   and outline states, href round trip, staleness and ordering boundaries,
   wire tokens, deterministic live test, `api_sets.rs`).
9. **Rename for clarity**: `SetView` → `ContextView`, `DocumentKind` →
   `TopicMemberKind` as the single source of the kind tokens, and give the
   route template one source.
10. **Documentation**: a CHANGELOG entry, a complete work-item amendment, a
    terminology bridge, ADR `relates_to`, and the crate scope doc.

## Per-Lens Results

### Architecture

**Summary**: The structure is sound and hexagonal. The rules sit in pure
`research`, the visualiser translates, the ICU fold is a technical library,
and views are keyed by declaration identity. The weaknesses are at the
edges: the frontmatter translation is duplicated and already drifting, the
research-context claim is unenforced, and the body selection, the identity
mechanism and the URL template are each decided outside their owner.

**Strengths**: functional core and imperative shell; the `unicode-text`
extraction; the research-namespace URL and the ADR alternatives; identity
keying; the two-way contract test; dependency-ordered phases; named
tradeoffs.

**Findings**:
- 🟡 major / high — *Phase 9 §3, Phase 5 §1* — **The on-disk frontmatter
  contract gets a second translator that already disagrees with the first.**
  `research-adapters`' `stored_count` reads `"3"` as `Count(3)` and `null`
  as `Missing`. `reading.rs` would read them as `Unreadable` and `Missing`.
  The key names are duplicated too. Suggestion: move the coercion and the
  key names into `research` (for example a `StoredValue` scalar plus
  `StoredCount::read`).
- 🟡 major / medium — *Phase 1 §1, Phase 9 §5* — **The research-context
  claim is not enforced, and ADR-0078 is amended silently.** Move
  `UnicodeTables` under `topic_view/`. Add a scan that forbids `research::`
  and `research_declarations::` outside `topic_view*` (allowing only the
  wiring in `server.rs`). ADR-0081 should state that it refines ADR-0078.
- 🔵 minor / medium — *Phase 9 §3, Phase 8 step 3* — **The handler decides
  which member is the outline.** Let `research` say which body it needs,
  through `Placements::outline_path()` or a body-reading port.
- 🔵 minor / medium — *Phase 9 §1* — **Pointer identity holds only for
  statics paired once.** Record this in ADR-0081, and consider having
  `DocTypeCatalogue::new` refuse a duplicate pairing.
- 🔵 minor / medium — *Phase 9 §3* — **The URL template is written twice.**
  Derive both from one const, or have the test follow the href.
- 🔵 minor / low — *Phase 9 §5* — **`every_set_page_type_has_a_view` adds a
  rule that is not recorded.** Record it in ADR-0081, or narrow the test.
- 🔵 suggestion / medium — *Phase 5 §1* — **`Fields` flattens every kind's
  frontmatter.** Note it as the translation boundary.
- 🔵 suggestion / low — *Phases 2–3* — **Two identical `UnicodeTables`.**
  Record the duplication as deliberate.

### Correctness

**Summary**: The logic is mostly sound. The trust enum keeps absence
distinct, pair state is a pure function and consistent across rounds, and
identity lookup works on the real static. The main risk is the count
translation. Several boundary rules are underspecified.

**Strengths**: the trust enum; pair state consistent per (focus area,
profile); the identity lookup resolves; both fixture paths resolve to one
file; the Phase 4 per-slot isolation; the `Lineage` order and parse.

**Findings**:
- 🟡 major / high — *Phase 9 §3, rule 2* — **The count reading differs
  from `conduct`'s.** `"3"` reads as 0, so the synthesis is wrongly
  `behind-rounds`. Share the rule, or match the adapter's semantics.
- 🟡 major / medium — *Phase 9 §5* — **The no-rules scan conflicts with the
  unit tests in the same files.** Skip `#[cfg(test)]`, or move the tests.
- 🔵 minor / high — *Phase 6, Phase 9 §3* — **Top-level documents are
  matched exactly, while the shape admits any extension case.** As a
  result, `outline.MD` is misplaced and every finding is unmatched.
- 🔵 minor / high — *Phase 8 step 5* — **`unassignedProfile` is undefined
  for unmatched findings.**
- 🔵 minor / medium — *Phases 6, 8* — **The "stem" used to join level notes
  is ambiguous.** Define it as the finding's file name without its Markdown
  extension, and test `07-Hand Named.md`.
- 🔵 minor / medium — *Phase 7 §1, Phase 8* — **Empty leading group,
  duplicate and un-numbered headings.** Emit the leading group only when it
  has items, define `summary.rounds`, and test each case.
- 🔵 minor / medium — *What We're NOT Doing, Phase 8 step 7* — **"Researched"
  ignores `conduct`'s validation.** Record it as an accepted divergence.
- 🔵 suggestion / medium — *Phase 9 §3* — **A null `kind` and a non-string
  `status` get misleading reasons.** Map a null `kind` to absent, and carry a
  non-string `status` as its text.
- 🔵 suggestion / low — *Phase 9 §3* — **The outline is read after the
  snapshot.** Accept the race in the spec, and distinguish "unreadable" from
  "absent".

### Test Coverage

**Summary**: The plan is strongly test-driven, and its criteria map onto
domain and HTTP tests. The gaps: the no-rules scan defeats itself, rule 6
has no test, placement is not tied to the builders, and several boundaries
are unpinned.

**Strengths**: criteria tested at two levels; the Phase 4 mutation check;
the identity test against an equal static; the row-count guard on the
table; the HTTP contract guards; the frontend contract red-first.

**Findings**:
- 🟡 major / high — *Phase 9 §5* — **The scan collides with the unit tests,
  and has no vacuity guard and no self-check.** Scan non-test code, assert
  that the expected files were read, and seed an offence.
- 🟡 major / high — *Phase 8, rule 6* — **No test for a finding without a
  profile or without a question.**
- 🟡 major / medium — *Phases 4, 6* — **The placement table is not tied to
  the path builders.** Pair each built path with its kind, and assert it is
  `Placed`.
- 🔵 minor / high — *Phase 9 §4* — **The `api_sets.rs` exact assertion will
  break.** Extend it with `views`.
- 🔵 minor / medium — *Phase 8 step 8* — **The summary counts rest on one
  test.**
- 🔵 minor / medium — *Phases 8, 9* — **A missing brief, a malformed brief
  and an unreadable outline are untested.**
- 🔵 minor / medium — *Phase 9* — **No test follows an encoded href.** Test
  an odd set-directory name end to end, plus `path_segment` cases for
  `-._~` and `é`.
- 🔵 minor / medium — *Phases 5, 8* — **Staleness and ordering boundaries.**
  Cover covered > round_count, the exact cause order, the missing-round
  finding coming last, and a set with no synthesis.
- 🔵 minor / medium — *Phase 9 §3* — **Wire tokens and count boundaries.**
  Add a golden test, and count cases `0`, `u32::MAX`, `u32::MAX + 1`, `-1`,
  `2.0`, `"2"`, `null`, absent.
- 🔵 minor / low — *Phase 9 §5* — **The live test may be timing
  dependent.** Use `rescan_with_diff`.
- 🔵 suggestion / medium — *Phase 7 §4* — **The view's grouping should read
  the table too.** Note the `FakeUnicode` constraint.

### Code Quality

**Summary**: Testability is good: pure rules, an injected port and a
fakeable trait. The main problems are the composer holding rules of its
own, a swallowed outline failure, and terms spelled or meant two ways.

**Strengths**: pure, independently testable rules; the `unicode-text`
extraction; translation-only server modules; a strong domain vocabulary;
`StoredCount` reused; the shared comparison table.

**Findings**:
- 🟡 major / high — *Phase 8* — **`TopicView::of` carries rules of its
  own.** Name and home them: answered-by on `Finding::answers`,
  `OutlineSummary::of`, a finding order.
- 🟡 major / high — *Phase 9 §3* — **An outline read failure is swallowed.**
  Log it at least. Better, surface an unreadable-outline state.
- 🟡 major / medium — *Phase 7 §3* — **"Skipped" has two meanings in one
  crate.**
- 🔵 minor / medium — *Phase 6* — **A third level-note grammar, and "stem"
  is overloaded.**
- 🔵 minor / high — *Phase 6* — **The kind tokens are spelled twice.** Make
  `DocumentKind` the source.
- 🔵 minor / medium — *Phase 5 §1* — **`Fields` is a union bag.**
- 🔵 minor / medium — *Phase 8* — **Trust is represented twice.**
- 🔵 minor / high — *Phase 9 §3* — **The route path is spelled twice.**
- 🔵 suggestion / low — **A bare `usize` serves as the focus-area
  identity.**
- 🔵 suggestion / low — **Two identical `UnicodeTables`.**

### Standards

**Summary**: The plan follows the checklists, the task names and the module
layout closely. The real problems are naming: a type-name collision, and a
wire vocabulary that departs from the set-member API.

**Strengths**: the library-crate checklist is complete; `unicode-text` and
the pup rule follow the naming; `DocumentKind` mirrors `SetStatus`;
camelCase keys and kebab-case values; the route syntax and test names; the
docs are updated before the code.

**Findings**:
- 🟡 major / high — *Phase 9 §2* — **`SetView` collides with
  `doc_type_view::SetView`.** Use a name such as `ContextView`.
- 🟡 major / high — *The wire shape* — **`path` and `document` instead of
  `setRelativePath`.**
- 🔵 minor / high — **Two discriminator keys are used.**
- 🔵 minor / high — **`folder: "reports/"` instead of `directory:
  "reports"`.**
- 🔵 minor / medium — **`summary.rounds` is a count.** Use `*Count`.
- 🔵 minor / high — *Phase 9 §6* — **A `type` where the file uses
  `interface`, and a Rust/TS name mismatch.**
- 🔵 minor / high — *Phase 9 §6* — **The view-link keys are not pinned.**
- 🔵 minor / medium — *Phase 9 §3* — **The handler sits outside
  `src/api/`.**
- 🔵 minor / medium — *Phase 6* — **`DocumentKind` contradicts "member
  kind", and the kind tokens are spelled in three places.**
- 🔵 suggestion / medium — *Phase 7 §4* — **The TSV departs from the
  fixture conventions** (`#` header, inputs first, escape glyphs).
- 🔵 suggestion / medium — **Null versus omitted is unstated.**
- 🔵 suggestion / low — *Phase 1 §1* — **ADR-0081 `relates_to` ADR-0078.**

### Compatibility

**Summary**: The plan is safe for the existing API: `set.views` is
additive, the contract test moves in step, and the snapshots change by
additions only. The weak spots are the new contract's specification, and
the count reading, which disagrees with `conduct`.

**Strengths**: the additive `set.views` with its frontend contract; a new
resource at a new URL; additions-only snapshots; the Unicode move preserves
the public surface; the axum syntax and encoding agree with the spec;
`deny` and `notices` gate the ICU edge.

**Findings**:
- 🟡 major / high — *Phase 9 §3* — **The count translation diverges from
  `conduct`'s reader.**
- 🟡 major / medium — *Phase 1 §2, Phase 9 §3* — **The wire shape is
  recorded only in the plan and pinned by no contract.** Make it normative
  in the spec, and add a golden test.
- 🔵 minor / high — **Null versus absent is unspecified.**
- 🔵 minor / high — **`path` instead of `setRelativePath`.**
- 🔵 minor / medium — **PP-923 and PP-997 would break the closed enums and
  the positional index.** State the tolerance rules in the spec.
- 🔵 minor / high — *Phase 9* — **The `api_sets.rs` exact assertion will
  break.**
- 🔵 suggestion / medium — **The spec should say the two responses are
  separate snapshots.**
- 🔵 suggestion / medium — **Use `ApiError::NotFound` for the 404s.**

### Usability

**Summary**: The view is easy to consume. It provides a ready-made href,
stated orders and machine-readable reasons. The rough edges are in the
contract: the spec lacks the shape, trust is flattened, the summary names
mislead, and the vocabulary drifts. For people writing a new view, the URL
is stated twice and the lookup is left to each view.

**Strengths**: the pre-encoded href; tagged reasons that carry their
parameters; every order stated; no bodies, with references by set-relative
path; per-request derivation.

**Findings**:
- 🟡 major / high — *Phase 1 §2* — **The wire shape never reaches the
  spec.**
- 🟡 major / medium — *The wire shape* — **Trust is flattened into
  scattered optional keys.** Use a discriminated `manifest` union, and
  `staleness: {…} | null`.
- 🟡 major / high — *Phase 8 step 8* — **`summary.pairs` and
  `summary.rounds` contradict the domain terms.**
- 🔵 minor / high — **`path` vs `setRelativePath`.**
- 🔵 minor / high — **Absence is encoded both as omission and as null.**
- 🔵 minor / high — **The discriminator names differ.**
- 🔵 minor / medium — **`unassignedProfile` on unmatched findings is
  undefined.**
- 🔵 minor / medium — *Phase 9 §2* — **`SetView` states its URL twice and
  leaves the lookup to each view.**
- 🔵 suggestion / medium — **The view-required failure message should say
  what to do.**
- 🔵 suggestion / low — **`focusArea` reads like an object.** Use
  `focusAreaIndex`.

### Documentation

**Summary**: The plan documents its decisions first. The gaps: the spec
omits the wire shape, there is no CHANGELOG entry, the work-item amendment
leaves contradictions, and the rename orphans references.

**Strengths**: the ADR with its alternatives, written before the code;
accurate spec line references; a crate-level doc for `unicode-text`, with
names that absorb what a comment would have said; a worked wire example; a
manual consistency check of the work item.

**Findings**:
- 🟡 major / high — *Phase 1 §2* — **The spec omits the wire shape.**
- 🟡 major / high — *Phase 9* — **No CHANGELOG entry.**
- 🟡 major / high — *Phase 1 §3* — **The work-item amendment leaves
  contradicting passages.**
- 🟡 major / medium — *Overview, Phase 1 §2* — **The rename orphans "derived
  set response".** Add a terminology bridge.
- 🔵 minor / medium — *Phase 1 §1* — **ADR-0081 should name the ADR-0078
  consequence it narrows.**
- 🔵 minor / medium — **"Pair" is used in two senses.**
- 🔵 minor / medium — *Phase 9* — **The spec is never re-checked against
  what Phase 9 serves.**
- 🔵 suggestion / medium — *Phase 8* — **Update the `research` crate's scope
  doc.**

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-12T17:49:18+00:00

**Verdict:** REVISE

### Previously Identified Issues

- 🟡 **Architecture + Compatibility + Correctness**: Count translation
  diverges from `conduct`'s reader — Resolved (`StoredCount::read` is
  shared; text fields remain partly separate, see new issues)
- 🟡 **Usability + Compatibility + Documentation**: Wire shape not in the
  spec — Resolved
- 🟡 **Code Quality**: `TopicView::of` carries rules of its own — Partially
  resolved (pair derivation still in the composer)
- 🟡 **Code Quality + Correctness + Test Coverage**: Outline read failure
  swallowed — Resolved
- 🟡 **Code Quality**: "Skipped" has two meanings — Resolved
- 🟡 **Architecture + Documentation + Standards**: Research context
  unfenced; ADR-0078 refined silently — Resolved
- 🟡 **Usability**: Trust flattened into optional keys — Resolved
- 🟡 **Usability + Documentation + Standards**: `summary.pairs`/`rounds`
  contradict the domain — Resolved (`roundCount` now clashes elsewhere, see
  new issues)
- 🟡 **Test Coverage + Correctness**: No-rules scan collides with tests —
  Resolved
- 🟡 **Test Coverage**: Edge rule 6 untested — Resolved
- 🟡 **Test Coverage**: Placement not tied to builders — Resolved
- 🟡 **Documentation**: No CHANGELOG entry — Resolved
- 🟡 **Documentation**: Work-item amendment leaves contradictions —
  Partially resolved
- 🟡 **Documentation**: Rename orphans references — Resolved
- 🟡 **Standards**: `SetView` name collision — Resolved
- 🟡 **Standards + Usability + Compatibility**: `path` vs `setRelativePath`
  — Resolved
- 🔵 Minor and suggestion findings: 37 resolved; partially resolved are
  declaration identity (recorded, not enforced), the view's set lookup, the
  level-note grammar (second grammar in `research-adapters`), focus-area
  `rounds` and pair-findings orders, the `StoredValue::Other` text rule, and
  the tolerance rule

### New Issues Introduced

- 🟡 **Usability + Documentation**: PP-1001 keeps the "skips nothing" rule,
  its criterion, the old pair definition and "no status" under an error,
  all of which the served view now contradicts
- 🟡 **Documentation**: "Replace the rules with the nine edge rules" would
  drop the work item's core domain rules
- 🟡 **Code Quality**: Pair derivation stays in the composer on a
  tuple-keyed map, beside an unrelated `outline::Pair`
- 🟡 **Test Coverage**: Null-versus-absent wire tests pass when a key is
  missing
- 🔵 **Correctness + Architecture + Compatibility + Standards**: The
  untrusted manifest's `setRelativePath` has no source in the domain view
- 🔵 **Correctness**: Case-insensitive placement lets two members fill one
  singleton place
- 🔵 **Correctness**: The view reads the brief only when placed; the
  planner reads `brief.md` by path
- 🔵 **Correctness**: `StoredValue::Other` mixes scalar text with shape
  descriptions
- 🔵 **Code Quality + Architecture + Correctness**: `OutlineText` can
  contradict the placements
- 🔵 **Usability + Standards + Compatibility**: `roundCount` names two
  quantities
- 🔵 **Standards + Compatibility + Code Quality**: Wire codes have no source
  in the domain
- 🔵 **Code Quality + Compatibility + Correctness**: `member::key`
  duplicates `CountField::key` and lacks two counts
- 🔵 **Code Quality + Architecture**: `research-adapters` keeps its own
  text readers despite "one translation boundary"
- 🔵 **Code Quality**: Public `Placement::of` can contradict
  `Placements::of`
- 🔵 **Standards**: The fence verification filter selects no tests
- 🔵 **Standards**: `level_note_path` module sits beside the writer's
  `is_level_note_path`
- 🔵 **Standards**: `findings` holds two shapes; `UnplacedMember` breaks the
  `*View` suffix
- 🔵 **Usability + Documentation + Compatibility**: Several array orders
  unstated
- 🔵 **Test Coverage**: `skipped` and fresh staleness unpinned on the wire;
  path-order tests cannot go red; set-page test can pass vacuously; thin
  adapter net for the brief refactor; self-check covers one token
- 🔵 **Documentation**: Criterion 12 wording, rule counts, spec Purpose and
  references
- 🔵 **Architecture**: `BriefProfiles` lives in `pair_state`

### Assessment

The five design decisions are carried through and 16 of 16 first-pass
majors are resolved or partly resolved. Four new majors remain, two of them
documentation scope (PP-1001, the rules section), one structural (pair
derivation) and one test strength (null assertions), so the verdict stays
REVISE. Three findings need the author's decision: editing PP-1001, reading
the brief and outline by path or by placement, and duplicate singleton
members. The rest are mechanical and will be applied before pass 3.

## Re-Review (Pass 3) — 2026-12-12T18:20:27+00:00

**Verdict:** COMMENT

Author decisions applied before this pass: PP-1001 amended (6);
recognition is the authority for the view and `conduct`, with
"recognised/unrecognised" as the umbrella term and
`Warning::DocumentNotRead` for `conduct` (7); case-insensitive matching
with exact lower-case `.md` winning and a `duplicate` reason (8).

### Previously Identified Issues

- 🟡 **Usability + Documentation**: PP-1001 contradicts the served view —
  Partially resolved (four-reason and label passages, and the
  unreadable-outline state, remain)
- 🟡 **Documentation**: Rules section replaced rather than amended —
  Resolved
- 🟡 **Code Quality**: Pair derivation in the composer — Resolved
  (`PairStates`, `FocusAreaPair`)
- 🟡 **Test Coverage**: Null-versus-absent wire tests — Resolved
  (whole-object equality, second golden contract)
- 🔵 Untrusted manifest path source, duplicate singletons, brief read by
  recognition, `StoredValue` split, `roundCount` clash, wire codes' source,
  key duplication, array orders, tolerance, fence filter, `*View` naming,
  criterion 12, rule counts, spec Purpose — Resolved
- 🔵 `OutlineText` against recognition; `research-adapters`' own text
  readers; per-member recognition entry point; staleness-cause order —
  Partially resolved

### New Issues Introduced

- 🟡 **Correctness**: An unread outline empties the plan that
  `consultable` judges, so a set passes the `ask`/`report` gate with
  `highest_round: null` and the warning is dropped
- 🔵 **Architecture + Code Quality + Correctness + Compatibility +
  Usability + Test Coverage**: `conduct` judges the fixed lower-case paths
  alone rather than through `Recognitions::of`, so `outline.MD` diverges on
  case-sensitive filesystems
- 🔵 **Code Quality + Correctness + Test Coverage**: A missing brief or
  outline would be warned as unread; `UnreadDocument` is undeclared
- 🔵 **Architecture**: The read-only-when-recognised policy sits in the
  adapter; the `conduct` change rides inside Phase 7, apart from its
  CHANGELOG entry
- 🔵 **Usability**: The not-read warning states no consequence and the
  downstream warnings point to the wrong fix; `misplaced` cannot explain a
  misnamed finding or an orphaned level note; the untrusted `status` key
  holds a raw value; `duplicate` does not name the winner; findings carry
  no profile or question
- 🔵 **Documentation + Standards + Compatibility**: `conduct` change filed
  under Added and understated; "placed → recognised" rewrite catches
  finding placement; PP-1002's set-level-error rule and on-disk field list
- 🔵 **Compatibility**: `DeclarationPairedTwice` breaks existing corpus
  tests that share a stand-in declaration
- 🔵 **Standards**: ADR-0081 lacks `parent`; release-size check names the
  dev build; integration-test helpers are private to `api_sets.rs`;
  `LevelNoteEntry` parses a path; lookup naming (`from_*`); `unrecognised`
  key; `StoredCount::read` location
- 🔵 **Test Coverage**: Composer edges (an item's own profiles, a losing
  duplicate finding), an unreadable finding round, and an end-to-end
  `conduct` warning test

### Assessment

Two majors remain, below the threshold of three, so the verdict is
COMMENT: the plan is acceptable to implement. The design is coherent
across all eight lenses, and every pass-1 and pass-2 major is resolved
except the PP-1001 alignment, which is narrower now. The remaining
majors are the `consultable` gate under an unread outline and PP-1001's
four-reason labels; both, and most minors, should be addressed before
implementation begins.

## Re-Review (Pass 4) — 2026-12-12T20:05:52+00:00

**Verdict:** REVISE

Author decisions applied before this pass: the consultation gate refuses
when the brief or outline is present but unrecognised (9); `misplaced`
splits into `misplaced`, `misnamed` and `orphaned` (10); the approved
export and PP-1001 move to "Unrecognised" with new labels (11).

### Previously Identified Issues

- 🟡 **Correctness**: An unread outline opens the consultation gate —
  Resolved (`Refusal::DocumentsNotRead`)
- 🟡 **Usability + Documentation**: PP-1001's four-reason labels —
  Partially resolved (the export's index and model files still use the
  old names)
- 🔵 `conduct` judging fixed paths, missing documents warned, the
  undeclared `UnreadDocument`, the adapter-held policy, the bundled
  `conduct` phase, the CHANGELOG section, the "placed" rewrite, PP-1002's
  error rule, the corpus stand-in test, ADR `parent`, the release build,
  shared test helpers, `from_*` naming, the `unrecognised` key,
  `StoredCount::read` location, composer edges, the unreadable round, the
  end-to-end warning, the warning's consequence, `recordedStatus`,
  `duplicateOf`, finding profile and question — Resolved
- 🔵 `OutlineText` against recognition; the `conduct` CHANGELOG section
  (now argued to belong under Breaking); a level note directly under
  `findings/` — Partially resolved

### New Issues Introduced

- 🟡 **Test Coverage + Compatibility**: The on-disk `duplicate` case cannot
  be written on macOS's case-insensitive volume, so the criterion-10 HTTP
  test fails locally and on the macOS CI leg
- 🟡 **Documentation + Compatibility + Standards + Usability +
  Architecture**: The new consultation refusal has no `gate` token,
  payload, skill template or eval-harness support, and "three gates" goes
  stale
- 🟡 **Documentation**: The export's label rename stops at one file; its
  label index and model keep `unplaced` and `folder`
- 🔵 **Compatibility**: An unread outline lets `conduct` reopen a finished
  set without work (author decision 12: halt)
- 🔵 **Code Quality + Architecture + Correctness**: `UnreadDocument` does
  not say which document it is; the selection of the brief and outline is
  composed twice; unread facts stored twice; `unrecognised_at` takes any
  kind; `Recognitions` in `layout` forms a module cycle; an item's focus
  area found through a fallible lookup
- 🔵 **Correctness**: Plan warnings are not printed on stderr; reading
  every top-level entry widens failures; a top-level kind at another
  top-level name is labelled falsely; an outline whose stem differs in
  case is dropped silently
- 🔵 **Usability**: The page cannot say an outline or brief is present but
  unrecognised; the set-error labels read `status`; new labels are not
  actionable
- 🔵 **Documentation + Standards**: PP-1002 lacks a criterion for the
  `conduct` and gate change; the PP-1001 passage list misses passages; the
  CHANGELOG section; `small_set` is private; moved helpers need
  `#[allow(dead_code)]`; `TopicViewWire` naming
- 🔵 **Test Coverage**: The orphaned rule's "unrecognised finding" half;
  two `RoundDocuments` conditions cannot go red; the scan forbids only some
  codes; no row-count guard in the visualiser's table tests; no empty-list
  row

### Assessment

Every earlier major is resolved. Three new majors remain, all of them
specification gaps rather than design faults: a test that cannot run on
macOS, the new gate's output contract, and the export's other files.
One behaviour decision was taken (an unread outline halts `conduct`), and
the rest are mechanical.

## Re-Review (Pass 5) — 2026-12-12T20:17:18+00:00

**Verdict:** REVISE

Author decision applied before this pass: an unread outline halts
`conduct` before any spawn or manifest edit; an unread brief stays a
warning (12).

### Previously Identified Issues

- 🟡 **Test Coverage + Compatibility**: On-disk duplicate cannot be
  written on macOS — Resolved (proven at domain and wire level)
- 🟡 **Documentation + Compatibility**: Documents gate contract
  unspecified — Partially resolved (token, payload and harness planned;
  the template breaks the harness's one-line convention)
- 🟡 **Documentation**: Export rename stops at one file — Partially
  resolved (index and model named; other consumers in those files, view 7
  and 9 data, and a CSS class remain)
- 🔵 Pass-4 minors: `UnreadDocument` names its document, one composition
  of the brief and outline, typed per-document lookups, recognition beside
  `layout`, only brief and outline read, upper-case-only copies tested,
  `misnamed` for a wrong top-level name, case-variant outline unread,
  CHANGELOG under Breaking, PP-1002 criterion, PP-1001 passages, shared
  helpers, `TopicViewResponse` — Resolved. Unread facts stored twice and
  the positional item lookup — Partially resolved

### New Issues Introduced

- 🟡 **Standards (+ Compatibility)**: The two-line documents refusal
  template cannot be matched by the eval harness's one-line judge, and
  repeats per document
- 🟡 **Compatibility (+ Architecture, Correctness, Usability,
  Documentation, Standards)**: The outline halt is filed in the skill's
  Halting failures table, which a structure test pins to one row and which
  leads to step 7's manifest edit; it has no `E_TOPIC_RESEARCH_*` code
- 🟡 **Test Coverage**: A case-variant brief or outline (`Outline.md`) is
  present under rule 9 but never a member under the set shape, so the view
  and `conduct` disagree; related, `outline.MD` is now read on Linux while
  the skill edits literal `outline.md`
- 🔵 **Usability + Correctness + Test Coverage**: The fix for `misnamed`
  depends on whether the kind is the document's own; the misplaced label
  points the wrong way at the top level
- 🔵 **Standards + Compatibility + Usability**: The documents verdict uses
  a camelCase, set-relative key in a snake_case, absolute-path CLI
- 🔵 **Standards + Test Coverage + Compatibility**: The eval harness and
  skill structure tests pin family counts and the three-gate count
- 🔵 **Architecture + Code Quality**: `counts`/`member` module cycle; the
  adapter re-encodes the presence rule; `RoundDocuments` stores unread
  facts twice; a halting condition modelled as a warning; `RoundDocument`
  token spelling; standings lack `name()`; positional `of_item`
- 🔵 **Architecture**: ADR-0081's "every set-page type has a view" is
  broader than the generic set model allows
- 🔵 **Correctness**: The two callers pass different outline text
- 🔵 **Documentation**: Criterion 10 amendment miscounts; `:277`
- 🔵 **Test Coverage**: Rule 10's "first by path" fallback; halting test
  `--start` and continued runs
- 🔵 **Standards**: `fixture-size` is unrelated; three modules lack
  `pub mod`

### Assessment

The plan is close. Two of the three majors are mechanical (the harness's
one-line template convention and where the halt is documented); the
third is a design seam between case-insensitive brief and outline
recognition and the skill's literal paths, which needs the author's
decision.

## Re-Review (Pass 6) — 2026-12-12T20:51:18+00:00

**Verdict:** COMMENT

Author decision applied before this pass: one naming strategy for every
document — recognised only at its exact name with a lower-case `.md`
extension; `duplicate` removed; `conduct`'s entry rules follow (13).

### Previously Identified Issues

- 🟡 **Standards**: Two-line documents template — Resolved (headline,
  items, closing line)
- 🟡 **Compatibility**: Outline halt filed in Halting failures — Resolved
  (`E_TOPIC_RESEARCH_OUTLINE_NOT_READ`, failure-table row)
- 🟡 **Test Coverage**: Case-variant brief or outline between shape and
  rule 9 — Resolved (presence is what the shape admits)
- 🔵 Pass-5 minors: misnamed fix by kind, misplaced label, snake_case
  verdict, pinned counts, module cycle, presence rule in the adapter,
  unread stored twice, halt as a warning, token spelling, standings'
  names, ADR-0081 scope, outline text, criterion 10, `fixture-size`,
  `pub mod` — Resolved. Positional item lookup and the presence rule's
  home — Partially resolved

### New Issues Introduced

- 🟡 **Compatibility + Documentation**: `docs-site/src/content/docs/research.md`
  still documents three gates, no `E_TOPIC_RESEARCH_OUTLINE_NOT_READ`,
  and "extension in any case" for `counts`
- 🟡 **Correctness**: A finding named `.MD` that `conduct` now ignores no
  longer holds its stem, so the planner can re-plan and, on macOS,
  overwrite it
- 🔵 **Compatibility + Correctness + Test Coverage + Documentation**: The
  entry-rule change also moves `counts`, freshness and `finding_stem`;
  named tests are mismapped; the CHANGELOG omits it; the eval harness's
  copied finding rule and its parity test
- 🔵 **Architecture + Code Quality**: The presence rule has two homes in
  `research`; the outline-halt policy sits in the CLI; `FocusAreas::rounds`
  re-walks a passed outline; "one authority" is overstated for findings,
  reports, manifest and synthesis at the gate
- 🔵 **Correctness**: Phase 6's misnamed tests need the exact rule before
  Phase 8; two present members at one document's name have no selection
  rule; `Outline.md` on macOS
- 🔵 **Usability**: The `conduct` precondition can pre-empt the coded
  error; labels built from raw kind tokens; uneven brief and outline
  labels; verdict key names
- 🔵 **Standards + Test Coverage**: G5 split across two files; `RefusalGate`
  lives in `formats.py`; error line style; Phase 10 `mod` lines; the
  criterion-10 HTTP fixture can collide by case; unreadable-outline
  mechanism; the no-rules scan's literal matching
- 🔵 **Documentation**: View 7's title and label-index row titles; the
  outline consequence wording; ADR coverage of the recognition decision

### Assessment

Two majors remain, below the threshold, so the verdict is COMMENT. One is
a missing documentation surface; the other is a behaviour gap opened by
decision 13 for misnamed findings, which needs the author's decision. The
author asked to continue until no majors remain.

## Re-Review (Pass 7) — 2026-12-12T21:03:48+00:00

**Verdict:** COMMENT — no major findings remain

Author decision applied before this pass: a finding, level note or report
whose `.md` extension is not lower-case makes `conduct` stop before any
spawn with `E_TOPIC_RESEARCH_MISNAMED_EXTENSION`, naming the rename (14).

### Previously Identified Issues

- 🟡 **Compatibility + Documentation**: docs-site research reference —
  Resolved
- 🟡 **Correctness**: An ignored `.MD` finding can be re-planned and
  overwritten — Resolved (`ConductStop::MisnamedExtensions`, checked before
  any ledger work)
- 🔵 Every pass-6 minor across all eight lenses — Resolved (presence rule
  in one home, stop policy in `research`, `FocusAreas` borrows its
  outline, accurate "one authority" wording, entry-rule ripple listed,
  eval harness rule mirrored, G5 one file, `RefusalGate` placement, error
  line style, verdict keys, labels, fixtures, scan literals, `mod` lines)

### New Issues Introduced

No major issues. Minor findings and suggestions:

- 🔵 **Architecture + Code Quality**: The misnamed-extension rule and its
  rename live in the adapter, not `research`; the gate's plan does not
  carry misnamed extensions
- 🔵 **Correctness**: The rename recovery would overwrite a lower-case twin
  on Linux; rule 10's view parity is overstated, and level-note and report
  detection scope is underspecified
- 🔵 **Compatibility**: `synthesise` reads findings by its own listing;
  the CHANGELOG lists it among freshness checks
- 🔵 **Usability + Standards**: The brief warning line is unpinned; the
  misnamed-extension line lacks a cause and a multi-entry form; the
  documents headline's "was" with two documents; labels lack fallbacks for
  unknown codes; the page and the CLI give opposite remedies for a
  top-level document of another kind; recovery style; kebab-case codes in
  the CLI
- 🔵 **Test Coverage**: `catalogue_with` cannot omit topic research; no
  negative boundaries for misnamed-extension detection; `stop()`
  precedence and multi-entry wording untested; the documents gate tested
  only for the outline; the parity test hides a refusal
- 🔵 **Documentation**: ADR-0081's consequence overstates when `conduct`
  stops; PP-1002 omits rule 10; docs-site's `outstanding` warning and
  read-order paragraph; the `topic` module doc; the spec's empty `views`
- 🔵 **Standards**: the eval-fixtures lane missing from Phase 8's checks;
  `stored::Shape` reuses an overloaded term

### Assessment

Seven passes and fourteen author decisions brought the plan from sixteen
majors to none. Every lens now reports a sound design with only minor
wording, scope and test-strength refinements remaining, which are applied
below without changing behaviour.

### Minor findings applied after Pass 7

These do not change behaviour. They are applied to the plan without a
further pass.
- **The misnamed-extension rule.** It moves into `research` as
  `MisnamedExtension::of`, with positive and negative boundary tests. It
  records whether the lower-case name is taken, in which case the remedy
  is to remove or merge, never to rename over it.
- **Detection scope.** Level notes are detected by the planner's grammar,
  and reports through a files-only listing.
- **Rule 10's view parity** is worded precisely, and the gate's not
  refusing on misnamed extensions is recorded.
- **Coded lines.** The coded line gains its cause, absolute paths and a
  joined multi-entry form. The brief warning line is pinned. Recoveries
  quote values.
- **The documents headline** agrees in number ("was" or "were"), and its
  composition rules are stated.
- **Tests** cover `stop()` precedence, the multi-entry line and the
  two-document verdict.
- **`synthesise`** cites only lower-case `.md` findings, and the CHANGELOG
  no longer lists it among the freshness checks.
- **Labels.** The labels fall back on unknown codes and kinds. The brief
  and outline labels render the document's own remedy.
- **Documentation:**
  - ADR-0081's consequence matches the stop rules;
  - PP-1002 gains rule 10;
  - the spec's `views` is always present;
  - the docs-site reference covers the `outstanding` warning, the read
    order and the kebab-case codes;
  - the `topic` module doc and the ports sentence are updated.
- **Smaller fixes:**
  - `common::catalogue_of` is added;
  - the parity test asserts the verdict is open;
  - the eval-fixtures lane joins Phase 8's checks;
  - `Shape` becomes `StructureKind`.

Left as suggestions: `RoundInputs` holding `RoundDocuments` whole,
`FocusAreas` keeping its Unicode port, a named `PlacedFinding`, and
`stop()` returning every stop at once.

## Re-Review (Pass 8, confirming) — 2026-12-12T21:12:25+00:00

**Verdict:** COMMENT. All eight lenses confirm that no major finding
remains.

### Previously Identified Issues

- 🔵 The pass-7 minors applied after that pass are confirmed resolved, by
  their own lenses, with these exceptions, each now fixed:
  - `MisnamedExtension`'s shape;
  - how a taken name is detected;
  - the twin guard for the brief and outline;
  - the `reasonLabel` contract.

### New Issues Introduced

No major issues. Several lenses independently found minor issues in the
post-pass-7 edits:

- 🔵 **Architecture + Code Quality + Standards + Correctness + Test
  Coverage + Compatibility**: `MisnamedExtension` was defined twice with
  incompatible shapes; its "taken" fact had no defined source (a path
  probe would misjudge macOS); its order and its remove-or-merge wording
  were unpinned
- 🔵 **Correctness + Usability**: The brief and outline rename remedy
  could still overwrite a lower-case twin; `of` lacked an exact-name guard
  and a negative test; the freshness claim in rule 10 overstated the gate
- 🔵 **Usability + Code Quality + Documentation**: `reasonLabel` was
  defined as the generic label but required to be document-specific;
  fallbacks for `expectedDirectory` and `expectedName`; label casing;
  report naming; the brief's consequence wording; quoting in the wording
  table; path style across coded lines; "naming the rename" left beside
  the remove-or-merge remedy
- 🔵 **Standards + Usability**: new failure-table rows lacked precedence
  over the generic `E_*` row; the documents template repeated "was not
  read"; G5's `times` and the new session total unstated
- 🔵 **Documentation**: the Testing Strategy said "skips"; a dangling
  "decisions 12 and 14"; "five fields" listed three; PP-1002's size line

### Fixes Applied After Pass 8

None of these change behaviour:

- **`MisnamedExtension`.** It has one home in `layout::entry`, with
  private fields, a set-relative `path` and an `ExtensionRemedy`
  (`RenameTo` or `RemoveOrMergeInto`).
  - `of(directory, name, siblings)` applies only when the name fails
    `is_markdown_name` and its lower-cased form passes the entry rule.
  - "Taken" means another listed sibling lower-cases to the target, never
    a path probe.
  - Exact names, the taken twin and the `.MD`/`.Md` pair are all tested.
  - `stop()` sorts by set-relative path.
- **Coded lines.** They use absolute paths. The multi-entry line, with one
  remedy per entry, and both remedies are pinned. "An extension that is
  not lower-case .md" replaces "upper-case".
- **The brief and outline.** `UnreadDocument` and the unrecognised
  standings carry `exact_name_taken` / `exactNameTaken`, so neither the
  CLI nor the page tells a user to rename over an existing file.
- **Wording.** The table gains a cause column, and every row is literal
  output. The page uses a separate `L.documentRemedies` lookup that
  mirrors it.
- **Labels.** They are lower-case, with fallbacks for every lookup, and
  the report's expected name states visibility and depth.
- **The failure table.** The coded rows precede the generic `E_*` row, and
  the brief row is keyed on `brief.md was not read`.
- **The documents template.** Items render `{path}: {cause};
  {recovery}`, and the closing line is an imperative. All three headline
  forms and one negative case are tested.
- **Smaller fixes:**
  - G5 has `times: 3` per scenario, for a total of 125;
  - rule 10's gate bullet is restated as a known divergence;
  - "naming the rename" becomes "each entry and its remedy" everywhere;
  - the Testing Strategy, the cross-reference to rules 9 and 10, the five
    verdict fields and PP-1002's size line are fixed;
  - a research-cli test pins the `Outline.md` target behaviour.

### Assessment

Two consecutive passes report no major finding from any lens. The plan is
ready to implement. The fixes after Pass 8 are precision edits to rules
the reviewers proposed in exact form.

## Verdict Changed — 2026-12-12T21:15:08+00:00

**Verdict:** APPROVE

The author approves the plan after the confirming Pass 8, in which no
lens reported a major finding, and after the fixes applied after that
pass. The plan's status is set to `ready`.
