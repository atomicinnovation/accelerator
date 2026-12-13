---
type: "plan-review"
id: "2026-12-12-PP-1002-topic-view-for-topic-research-sets-review-2"
title: "Plan Review: Topic View for Topic-Research Sets Implementation Plan"
date: "2026-12-13T09:43:33+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-12-PP-1002-topic-view-for-topic-research-sets"
relates_to: ["plan-review:2026-12-12-PP-1002-topic-view-for-topic-research-sets-review-1"]
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "correctness", "test-coverage", "code-quality", "standards", "compatibility", "documentation", "usability"]
review_number: 2
review_pass: 3
tags: ["research", "visualiser", "research-crate", "topic-research"]
last_updated: "2026-12-13T14:00:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Topic View for Topic-Research Sets Implementation Plan

**Verdict:** REVISE

This is the first review of the reworked design: a set's owning context
presents a set page document through `SetPresenter`, `research-views`
lays out the topic page, a `views` assembly hands presenters to the
server, and one generic route serves every view. The structure holds and
the phase order is sound. Phase 3's `research-views` can stand before
Phase 9, because it needs only the `UnicodeText` port, and every type
`TopicView::of` composes exists by Phase 9. The weaknesses sit at the
join between the topic view, the page vocabulary and "The topic page":
- `TopicPage::of` would still read and interpret domain frontmatter;
- the Rust model does not match the spec's wire shape;
- several things the export shows have no element in the vocabulary;
- the frontend contract fixture never serves a document;
- crate registration departs from the README checklist.

Review 1 approved the first design. Its findings on the edge rules,
recognition and the CLI's coded errors were addressed then, and none
recurs here. Every finding below is new to the reworked design or to D9.

### Cross-Cutting Themes

- **The topic page reads domain facts the topic view does not carry**
  (flagged by: architecture, code-quality, correctness). `TopicPage::of`
  reads `coverage`, `level`, `follow_ups` and `date` from the raw
  snapshot. It would have to derive level-note lineage and an unstamped
  level itself, and it lacks an unmatched finding's profile and the set
  id for the title fallback. This contradicts "every rule lives in
  research", and the `presents_without_rules` scan does not catch it.
- **The set page model departs from the spec's wire shape** (flagged by:
  standards, compatibility, documentation, code-quality, usability,
  correctness, architecture). The departures:
  - `MemberPage` flattens `body`;
  - `SectionContent` is an enum, where the spec has two nullable keys;
  - `Group.empty` is a `String`, where the spec says text;
  - several element types are not defined.

  The plan claims "element for element".
- **The remedy and the wording are kept twice** (flagged by:
  architecture, usability). The (document, reason) remedy is decided in
  `plan_wording.rs` and again in `research-views`' `wording.rs`, with
  nothing comparing the two.
- **Which view the set page renders** (flagged by: usability,
  compatibility, documentation). PP-1001 renders `set.views[0]`, which is
  ordered by name, so a view added later could silently become the page.
- **The frontend contract fixture never serves a document** (flagged by:
  test-coverage, compatibility).
- **Crate registration** (flagged by: standards, architecture,
  documentation). The plan:
  - skips the command-runner alternation for `research_views` and
    `views`;
  - pins an adapter's public API against the convention;
  - leaves a gap in the pup rule, whose allow-list admits `std::fs`;
  - points at a README role table that does not exist.
- **'View' names three things** (flagged by: code-quality, usability,
  documentation): `TopicView`, the served `topic` view, and the server's
  `SetView`. `SetPage` also collides with `Presentation::SetPage`.
- **The documents gate's verdict cannot fill the skill's template**
  (flagged by: usability, compatibility). The item line needs `{cause}`,
  which the verdict lacks, and G5's `names` cannot match the rendered
  text.

### Tradeoff Analysis

- **Duplication vs coupling**: the plan duplicates the `UnicodeTables`
  delegate and the stored-value translator so that `research-views` does
  not pull in `research-adapters`' network stack. Code quality notes that
  the crate lint allows an adapter to depend on another adapter of its
  own context, so `research-adapters` could depend on `research-views`
  instead. The tradeoff is real: the reverse edge makes the CLI's adapter
  depend on the presentation adapter.
- **Server goldens vs agnosticism**: architecture would keep the topic
  goldens out of the visualiser's suite. Test coverage wants them, as
  PP-1002's end-to-end criteria. Keep them, since they are the only
  through-HTTP proof of the topic page.

### Findings

#### Critical

None.

#### Major

- 🟡 **Architecture / Code Quality / Correctness**: The topic page
  interprets domain frontmatter the topic view never models
  **Location**: Phase 9 §6 (`TopicPage::of`); Desired End State
  The page reads `coverage`, `level`, `follow_ups` and `date` raw, and
  would re-derive lineage and the unstamped level, against "decides
  nothing".
- 🟡 **Architecture / Usability**: The remedy for an unread document is
  decided twice, outside the domain
  **Location**: Phase 8 §7; Phase 9 §6 `wording.rs`; Phase 1 §6
- 🟡 **Code Quality**: The duplicated delegates and translators rest on a
  premise the crate lint does not hold
  **Location**: Key Discoveries; Phase 3 §2; Phase 9 §6
- 🟡 **Code Quality / Usability / Documentation**: 'Topic view' names both
  the unserved domain value and the served `topic` view; `SetPage`
  collides with `Presentation::SetPage`
  **Location**: Overview; Phase 9 §4–§5
- 🟡 **Code Quality**: `MemberFrontmatter` re-declares
  `corpus::frontmatter::FrontmatterState`
  **Location**: Phase 9 §5
- 🟡 **Standards / Compatibility / Documentation**: The corpus model does
  not match the spec's wire shape
  **Location**: Phase 9 §5; Phase 10 §5
- 🟡 **Usability / Compatibility**: Which view the set page renders
  depends on name order
  **Location**: Phase 10 §4; spec
- 🟡 **Usability / Correctness / Documentation**: The vocabulary cannot
  hold the export's in-section empty states, and the absent and
  case-variant outline states are not listed
  **Location**: Desired End State: The topic page; Phase 9 §5
- 🟡 **Usability**: The vocabulary has no slots for renderer chrome that
  PP-1001 says the document supplies
  **Location**: Phase 9 §5; Phase 1 §5
- 🟡 **Correctness**: The outline replacement mishandles items before the
  first round heading
  **Location**: Desired End State: The topic page; Phase 9 §3
- 🟡 **Correctness**: Unmatched findings lack a profile, and the page
  omits their tokens and level notes
  **Location**: Phase 9 §4
- 🟡 **Correctness**: The header title cannot reproduce the export's
  set-id fallback
  **Location**: Desired End State: The topic page; Phase 9 §5
- 🟡 **Usability / Compatibility**: The gate's `unread` entries lack the
  `cause` the template needs, and G5's `names` cannot match
  **Location**: Phase 8 §6, §8
- 🟡 **Usability**: The case-variant `Outline.md` shows the misleading
  "No outline yet"
  **Location**: Phase 9 §6; D9
- 🟡 **Usability**: Adding a view for a new context has no documented path
  **Location**: Phase 10 §2
- 🟡 **Architecture / Correctness**: The pup rule cannot keep
  `research-views` off the filesystem, network or processes
  **Location**: Phase 3 §1
- 🟡 **Standards / Architecture**: The command-runner alternation step is
  missing for `research_views` and `views`
  **Location**: Phase 3 §1; Phase 10 §2
- 🟡 **Standards / Documentation / Architecture**: Pinning the
  `research-views` adapter breaks the public-API classification
  **Location**: Phase 3 §1; Phase 10 §2
- 🟡 **Documentation**: The Testing Strategy says `conduct` skips
  wrong-case extensions, where the design stops on them
  **Location**: Testing Strategy
- 🟡 **Documentation / Standards**: Phase 10 asks for a `tasks/README.md`
  role table that does not exist
  **Location**: Phase 10 §2
- 🟡 **Test Coverage / Compatibility**: The frontend contract fixture
  never serves a set page document
  **Location**: Phase 10 §8
- 🟡 **Test Coverage**: There is no seam to inject the test-declared
  presenter into the server
  **Location**: Phase 10 §6–§7
- 🟡 **Test Coverage**: Many `TopicPage::of` branches are pinned only by
  whole-page goldens
  **Location**: Phase 9 §6
- 🟡 **Test Coverage**: The golden tests do not say where their expected
  values come from
  **Location**: Phase 9 §6; Phase 10 §7
- 🟡 **Test Coverage**: The criterion-13 test can pass vacuously
  **Location**: Phase 9 §6
- 🟡 **Test Coverage**: Nothing tests how `exact_name_taken` is derived
  for the brief and outline
  **Location**: Phases 6 and 8
- 🟡 **Compatibility**: The tolerance rules do not cover every value the
  vocabulary may widen
  **Location**: spec; Phase 10 §8

#### Minor

- 🔵 **Architecture**: The views assembly's catalogue tests need
  `declarations` as a dev-dependency (Phase 10 §2)
- 🔵 **Architecture / Test Coverage**: "Only composition roots" is
  ambiguous about the launcher (Phase 10 §2)
- 🔵 **Architecture / Test Coverage**: The fence has evasions and no
  dependency-level check (Phase 3 §3)
- 🔵 **Architecture / Test Coverage**: `research-views` declares
  dependencies six phases before a test needs them (Phase 3)
- 🔵 **Architecture / Code Quality**: An unpaired presenter is dropped
  silently, per request, rather than resolved once at composition
  (Phase 10 §4)
- 🔵 **Code Quality / Usability**: The route repeats `set_get`'s lookup,
  and its 404s cannot be told apart (Phase 10 §5)
- 🔵 **Code Quality**: The two-phase body protocol is implicit
  (Phase 9 §5–§6)
- 🔵 **Code Quality**: `IndexEntry` gains a third, independently set
  frontmatter field (Phase 10 §3)
- 🔵 **Code Quality**: `FindingView` and `UnmatchedFindingView` repeat
  four fields (Phase 9 §4)
- 🔵 **Correctness**: Level notes are bare paths (Phase 9 §4)
- 🔵 **Correctness**: Which round count the header uses is unspecified
  (The topic page)
- 🔵 **Correctness**: "The brief" in the opening rule is ambiguous
  (Phase 9 §2)
- 🔵 **Correctness**: Items under later non-round headings join the last
  round (Phases 7, 9)
- 🔵 **Correctness**: The Absence convention is wrong for an unrecognised
  synthesis (The topic view)
- 🔵 **Standards**: The crate-lint test names lack `test_` (Phase 10 §2)
- 🔵 **Standards**: Phase 10 never runs `test:integration:pup`
- 🔵 **Documentation**: The ADR status wording is stale (References;
  Phase 10 manual)
- 🔵 **Documentation**: "PP-1001's labels must equal the export's"
  predates D8 (Current State)
- 🔵 **Documentation**: "`conduct` reads at most two top-level files"
  predates D9 (Performance)
- 🔵 **Documentation**: No step brings the spec and the work items up to
  date after the build (Desired End State)
- 🔵 **Documentation**: The unassigned mark is listed as a token but
  given a mark tone (The topic page)
- 🔵 **Usability**: The brief warning does not say that `ask` and `report`
  will refuse (Phase 8 §7)
- 🔵 **Usability**: The pointer-identity trap's failure message is
  unspecified (Phase 10 §2)
- 🔵 **Usability**: The gate silently reads around misnamed extensions,
  which ADR-0082 does not record (edge rule 10; ADR-0082)
- 🔵 **Usability / Code Quality**: The Rust page model is verbose to
  build (Phase 9 §5)
- 🔵 **Test Coverage**: Criterion 12's two inputs and banner faults are
  not separated (Phase 9)
- 🔵 **Test Coverage**: The "no rules" scan matches only exact literals
  (Phase 9 §6)
- 🔵 **Test Coverage**: The replacement lines are never checked against
  `/api/docs` (Phase 10 §7)
- 🔵 **Test Coverage**: A row-count guard does not ensure every label has
  a row (Phase 9 §6)
- 🔵 **Test Coverage**: Some view fields and orders have no named test
  (Phase 9 §4)
- 🔵 **Test Coverage**: Spec and lint edges have no tests (Phase 10)
- 🔵 **Compatibility**: A case-variant outline gets the coded error only
  on macOS (Phase 8)
- 🔵 **Compatibility**: The line-numbering contract does not define line
  endings (Phase 9 §3; spec)
- 🔵 **Compatibility**: An additions-only API diff does not show a change
  is non-breaking (Implementation Approach)

#### Suggestions

- 🔵 **Code Quality**: `X::of` returning another type breaks the crate's
  convention (Phase 9)
- 🔵 **Code Quality**: The no-rules scan conflicts with the wording rule
  (Phase 9 §6)
- 🔵 **Architecture**: The topic goldens in the server suite couple it to
  research wording (Phase 10 §7)
- 🔵 **Standards**: Sibling `tests.rs` files depart from the server's
  inline convention
- 🔵 **Standards / Documentation**: Fold `set.views` into the unreleased
  set-endpoint CHANGELOG entry
- 🔵 **Standards**: The twin delegates live in differently named modules
- 🔵 **Usability**: View names go into URLs unchecked
- 🔵 **Usability**: A new built-in set-page type cannot ship on the plain
  listing
- 🔵 **Documentation**: D3's anchor does not state its decision
- 🔵 **Documentation**: Spec gaps: the two `href` conventions and the
  section `count`
- 🔵 **Compatibility**: The spec promises `set.views` before the server
  serves it
- 🔵 **Test Coverage**: The stale-count divergence is not tested at the
  gate

### Strengths

- ✅ The phase order is sound: the rules (5–8) come before composition
  (9) and serving (10). Phase 3's crate needs only what exists by then,
  and each crate edge is legal under the crate lint.
- ✅ A clean functional core with an imperative shell: `TopicView::of`,
  `TopicPage::of` and `present` are pure. The server alone reads the
  snapshot and bodies, and a failed read degrades to `Unreadable`.
- ✅ The views assembly reuses ADR-0080's pattern, so the fence needs no
  exemption.
- ✅ One recognition model serves the view, `conduct` and the gate, and
  its known divergences are stated openly and alike in the plan,
  ADR-0082, PP-1002 and the Migration Notes.
- ✅ The CLI failures are actionable. Each names the path, the cause and
  the exact fix. The remedy switches to remove-or-merge using the same
  directory listing, and `conduct` stops before any spawn, with
  byte-identical tree assertions.
- ✅ Every success-criteria command and `--filter` is valid for its lane,
  and every Decision Log anchor matches exactly one line.
- ✅ `set.views`, the exact-key Rust test, `types.ts` and the fixture
  change together in Phase 10, so each phase merges on its own.
- ✅ The domain names are rich (`RoundDocument`, `BriefStanding`,
  `ConductStop`, `ExtensionRemedy`, `PairState`), and invalid states are
  mostly unrepresentable.
- ✅ The code snippets in Phases 3, 9 and 10 hold no explanatory
  comments.

### Recommended Changes

1. **Make the topic page a function of the topic view** (addresses: the
   topic page interprets domain frontmatter; level notes are bare paths;
   the remedy is decided twice; the header title fallback). This needs
   the author's decision.
2. **Align the corpus model with the spec**, define every element type,
   state each wire mapping, and serialise the spec's example in a wire
   test (addresses: the model departs from the wire shape; the tolerance
   rules; line endings).
3. **Close the vocabulary's gaps** for in-section empty states, notices
   without a title and renderer chrome (addresses: the empty states; the
   chrome slots; the misleading "No outline yet"). This needs the
   author's decision.
4. **Say which view the set page renders** (addresses: name order). This
   needs the author's decision.
5. **Fix crate registration**: the alternation, the adapter exemption,
   the pup `denied` list, the dev-dependency, the launcher, the README
   bullet and a "presenting a set as a view" note, and
   `test:integration:pup` (addresses: the registration findings).
6. **Fix the test plan**: the contract fixture, the presenter seam,
   focused page tests, golden provenance, criterion 13 through the
   presenter, `exact_name_taken`, criterion 12, hardened scans, the
   `/api/docs` line check, label exhaustiveness, and the route and lint
   edges.
7. **Fix the correctness gaps**: the replacement range over the leading
   group, the unmatched profile and its children, the header count, the
   opening fallback, and the absence convention.
8. **Fix the documents gate's template** so it renders from fields the
   verdict carries, and align G5.
9. **Refresh stale prose**: the Testing Strategy, the ADR status,
   Current State, Performance, the unassigned mark, the CHANGELOG fold,
   and a closing documentation step.

## Per-Lens Results

### Architecture

**Summary**: The design holds together structurally. The visualiser
stays agnostic behind a `SetPresenter` port in `corpus`, a views assembly
repeats the declarations-assembly precedent, and `TopicView::of` and
`TopicPage::of` form a pure core. Phase ordering is sound. The gaps are
these:
- rules leak into adapters: display frontmatter, and remedies decided
  twice;
- the pup rule cannot enforce the purity it claims;
- the crate registration departs from the README checklist.

**Strengths**: a functional core with an imperative shell; the views
assembly reuses ADR-0080; `research-views` avoids `research-adapters`'
network stack; pointer identity is backed by a catalogue refusal; one
recognition model; the phase order respects every crate edge.

**Findings**:
- 🟡 major/high: **`research-views` interprets domain frontmatter that
  research never models** (Phase 9 §6). `coverage` decides a tone, and
  `level` and `follow_ups` become tokens and details, but none is in
  `TopicView`, `frontmatter_key`, `StoredValue` or `Fields`. Model them in
  research: a `Coverage` rule, and a `LevelNoteView`.
- 🟡 major/medium: **The remedy for an unread document is decided twice,
  outside the domain** (Phase 8 §7, Phase 9 §6). Add a domain
  `DocumentRemedy`, computed once, and have both adapters word only the
  variant.
- 🟡 major/high: **The pup rule cannot keep `research-views` off the
  filesystem, network or processes** (Phase 3 §1). An allow-list that
  includes `std` admits `std::fs`. Pair it with
  `denied: ["^std::(fs|process|net|env)(::|$)"]`, and note grouped
  imports.
- 🔵 minor/high: **Crate registration departs from the checklist**. It
  needs the alternation for `research_views` and `views`, the `_ADAPTER`
  exemption for `research-views`, `views` pinned like `declarations`, and
  a spelled-out `views_assembles_only`.
- 🔵 minor/medium: **The views assembly's tests need `declarations` as a
  dev-dependency**, or the lint goes red.
- 🔵 minor/medium: **"Only composition roots" is ambiguous about the
  launcher**. `is_composition_root` includes the launcher.
- 🔵 minor/medium: **The fence is a source-text scan hard-coded to two
  names**. Back it with a manifest-level dependency check.
- 🔵 minor/medium: **`research-views` is created six phases early**. Move
  its creation to Phase 9, or at least its unused dependencies.
- 🔵 minor/medium: **An unpaired presenter is dropped at request time**.
  Resolve it at composition.
- 🔵 suggestion: **Small incoherences in the generic vocabulary** against
  the spec: `body` nesting, `Group.empty`, `Stage` fixed at five, and
  undefined types.
- 🔵 suggestion/low: **The topic goldens in the server suite couple it to
  research wording.**

### Correctness

**Summary**: The Phase 2–10 ordering holds up. Every type `TopicView::of`
composes exists by Phase 9. The weak point is the join between the topic
view, the page vocabulary and "The topic page".

**Strengths**: the phase order is sound; presence and the shape are
reconciled explicitly; `DeclarationPairedTwice` is ordered correctly; the
body reads and line numbering match `/api/docs`; the edge rules pin
their boundaries.

**Findings**:
- 🟡 major/high: **The outline replacement starts at the first round
  heading**, so items in the leading group render twice, or not at all,
  or give an inverted range. Run it from the first line of the earliest
  group.
- 🟡 major/high: **Unmatched findings lack a profile**, and the page omits
  their tokens and level notes, unlike view 7.
- 🟡 major/medium: **The header title cannot reproduce the export's
  set-id fallback**. The snapshot carries no set id.
- 🟡 major/medium: **The Set section's empty states cannot be
  represented**, and the absent-outline case is not listed.
- 🔵 minor/medium: **Level notes are bare paths**. Lineage and the level
  fallback need a rule outside the view.
- 🔵 minor/medium: **Which round count the header uses is unspecified**.
  The export uses the manifest's.
- 🔵 minor/medium: **"The brief" in the opening rule is ambiguous**.
  PP-1002 says `brief.md`.
- 🔵 minor/medium: **Items under later non-round headings join the last
  round**, and the replacement swallows the prose before them.
- 🔵 minor/high: **The Absence convention is wrong for a present but
  unrecognised synthesis.**
- 🔵 minor/high: **An allow-list with `std` does not stop I/O**. This
  duplicates the architecture finding.
- 🔵 minor/medium: **Some Phase 9 types disagree with the spec**:
  `Group.empty`, `Notice.title`, and undefined types.

### Test Coverage

**Summary**: The plan is test-first throughout, and every PP-1002
criterion is reachable from a named test. Every command and filter is
valid. The weak points are in Phases 9 and 10:
- the contract fixture;
- the presenter injection seam;
- the golden-only page coverage and its provenance;
- `exact_name_taken`;
- the scan strength;
- the replacement line numbers.

**Strengths**: every command resolves; the tests are named per behaviour,
with strong CLI effects; the shared tables have guards; the scans have
vacuity guards; Phase 4 proves its test bites; the case-sensitive
`StubFs`; whole-object wire tests.

**Findings**:
- 🟡 major/high: **The frontend contract fixture never serves a set page
  document**. Edit `frontend_contract.rs`.
- 🟡 major/medium: **There is no way to inject the test-declared
  presenter**. Add a config seam.
- 🟡 major/medium: **Many `TopicPage::of` branches are pinned only by
  whole-page goldens**. Add focused tests.
- 🟡 major/medium: **The goldens do not say where their expected values
  come from**. Transcribe them inline, before implementation, with no
  refresh switch, and automate the spec check.
- 🟡 major/medium: **The criterion-13 test can pass vacuously, or clash
  with the checklist**. Drive it through `present`.
- 🟡 major/medium: **Nothing tests how `exact_name_taken` is derived for
  the brief and outline.**
- 🔵 minor/medium: **Criterion 12's inputs and banner faults are not
  separated**, and no test covers a manifest with no frontmatter.
- 🔵 minor/high: **The "no rules" scan matches only exact literals.**
- 🔵 minor/medium: **The fence has evasions** (`as`, `extern crate`) and
  no dependency check.
- 🔵 minor/medium: **The replacement lines are never checked against
  `/api/docs`.**
- 🔵 minor/medium: **A row-count guard does not ensure every label has a
  row.**
- 🔵 minor/medium: **Some view fields and orders have no named test**:
  the item pair order, an unmatched finding's children, `round_lines`,
  and the no-suffix case.
- 🔵 minor/medium: **Spec and lint edges have no tests**: a non-set type,
  the catalogue error order, the launcher, and a dev-dependency.
- 🔵 suggestion: **Phase 3 adds dependencies before any test needs
  them.**
- 🔵 suggestion/low: **The stale-count divergence is not tested at the
  gate.**

### Code Quality

**Summary**: The domain is broken into small, named, separately tested
rules, and the snippets hold no comments. The risks are in the new
vocabulary and in duplication:
- 'view' is overloaded;
- the name `SetPage` collides;
- `MemberFrontmatter` re-declares an existing enum;
- the duplication rests on a premise the lint does not hold;
- the route and registry have quality gaps;
- the topic page reads raw frontmatter.

**Strengths**: `TopicView::of` is a plain sequence of rules; the port
inverts the dependency cleanly; the domain names are rich; there are no
comments; invalid states are unrepresentable; there is no lossy JSON
round trip; unreadable bodies are logged.

**Findings**:
- 🟡 major/high: **The duplicated delegates and translators rest on a
  premise the crate lint does not hold**. `_shares_adapters` allows an
  adapter to depend on an adapter of its own context.
- 🟡 major/high: **`MemberFrontmatter` re-declares `FrontmatterState`.**
- 🟡 major/high: **'Topic view' names two different things**. Consider
  `TopicReading`.
- 🟡 major/medium: **`SetPage` collides with `Presentation::SetPage`, and
  `MemberPage` is not a page.**
- 🟡 major/medium: **The topic page reaches past the topic view into raw
  frontmatter.**
- 🔵 minor/high: **The route repeats `set_get`'s lookup, and its 404s
  cannot say which lookup failed.**
- 🔵 minor/medium: **`SetViews` re-resolves presenters on every call.**
- 🔵 minor/medium: **The two-phase body protocol is implicit**, and the
  presenter recomputes recognition.
- 🔵 minor/medium: **`IndexEntry` gains a third frontmatter field.**
- 🔵 minor/medium: **The page model is inconsistent and does not map
  element for element.**
- 🔵 minor/high: **`FindingView` and `UnmatchedFindingView` repeat four
  fields.**
- 🔵 suggestion: **`X::of` constructors return other types.**
- 🔵 suggestion/low: **The no-rules scan is easy to evade, and conflicts
  with the wording rule.**

### Standards

**Summary**: The plan mostly follows convention: axum `:param`,
`*Response`, `ApiError`, `from_*`, valid filters, and all eleven anchors
match. The gaps are in crate registration and in the claim that the model
follows the spec element for element.

**Strengths**: the anchors match; the route syntax; the handler and error
shape; catalogue naming; the declaration tuples; the filters; the
CHANGELOG placement; no comments.

**Findings**:
- 🟡 major/high: **The command-runner alternation step is missing for
  `research_views` and `views`.**
- 🟡 major/high: **Pinning the `research-views` adapter breaks the
  public-API classification.**
- 🟡 major/medium: **The corpus model does not match the spec's wire
  shape.**
- 🔵 minor/high: **The `tasks/README.md` role table does not exist.**
- 🔵 minor/high: **The crate-lint test names lack `test_`**, and
  `ASSEMBLY` becomes ambiguous.
- 🔵 minor/high: **Phase 10 never runs `test:integration:pup`.**
- 🔵 suggestion: **Sibling `tests.rs` files depart from the inline
  convention.**
- 🔵 suggestion: **Fold `set.views` into the existing unreleased
  entry.**
- 🔵 suggestion/low: **The twin delegates live in differently named
  modules.**

### Compatibility

**Summary**: The visualiser changes are additive, and every phase merges
on its own. The breaking research changes list their consumers. The
risks sit in the newly published document:
- the shape mismatches;
- a fixture that never serves a document;
- thin tolerance rules;
- view selection by name;
- a gate verdict that cannot fill its template.

**Strengths**: the exact-key tests change together; the route does not
conflict; the taken-name check is OS-independent; the consumers are
listed; no new dependency.

**Findings**:
- 🟡 major/high: **The frontend contract fixture never serves a set page
  document.**
- 🟡 major/high: **The corpus types differ from the spec's wire shape.**
- 🟡 major/high: **The documents-gate verdict does not carry what the
  skill template and G5 need.**
- 🟡 major/medium: **Choosing the "first view" by name order breaks when
  a second view is added.**
- 🟡 major/medium: **The tolerance rules do not cover every widenable
  value**: span kind, `reveal`, notice tone, and section content.
- 🔵 minor/medium: **A case-variant outline gets the coded error only on
  macOS.**
- 🔵 minor/medium: **The line-numbering contract does not define line
  endings.**
- 🔵 minor/medium: **An additions-only diff does not show a change is
  non-breaking.**
- 🔵 suggestion/low: **The spec promises `set.views` before the server
  serves it.**

### Documentation

**Summary**: The user-facing documentation steps are concrete and
accurate, and the anchors match. Text from the first design survives in
these places:
- the Testing Strategy says "skips";
- the ADR status wording is stale;
- the README role table does not exist;
- the empty states are missing from "The topic page".

**Strengths**: the anchors check out; the line references are accurate;
the divergences are stated consistently; the spec is complete enough to
write a renderer from; the CHANGELOG separates the breaking change from
the additive one.

**Findings**:
- 🟡 major/high: **The Testing Strategy says `conduct` skips wrong-case
  extensions.**
- 🟡 major/high: **Phase 10 asks for an update to a role table that does
  not exist**, and the Documentation list omits `tasks/README.md`.
- 🟡 major/medium: **The topic page layout leaves out the absent brief
  and outline, and the empty states.**
- 🔵 minor/high: **The ADR status wording is stale**: "once written", the
  Phase 10 acceptance check, and Phase 1 "proposed".
- 🔵 minor/high: **"PP-1001's labels must equal the export's" predates
  D8.**
- 🔵 minor/medium: **"`conduct` reads at most two top-level files"
  predates D9.**
- 🔵 minor/medium: **The Rust model differs from the spec's JSON, and the
  mapping is not stated**: `body`, sections, and keyed blocks and spans.
- 🔵 minor/high: **Pinning `research-views` contradicts the README.**
- 🔵 minor/medium: **No step brings the spec and the work items up to
  date after the build.**
- 🔵 minor/medium: **The unassigned mark is listed as a token but given a
  mark tone.**
- 🔵 suggestion: **'View' means three things.**
- 🔵 suggestion/low: **Spec gaps**: which view, the `href` conventions,
  and `count`.
- 🔵 suggestion: **Fold the route into the unreleased entry.**
- 🔵 suggestion/low: **D3's anchor does not state its decision.**

### Usability

**Summary**: The CLI error experience is strong. The weak spots are the
seams between surfaces:
- the gate JSON lacks `cause`;
- the page and the CLI word remedies differently;
- "No outline yet" misleads in the case-variant story;
- the vocabulary lacks chrome slots;
- adding a view has no checklist;
- the page is chosen as `views[0]`.

**Strengths**: actionable coded errors; remedies judged from the listing;
nothing changes on a stop; a whole-object gate verdict; graceful
tolerance; `set.views` always present; a helpful failure message for the
presenter test.

**Findings**:
- 🟡 major/high: **The gate's `unread` entries lack the `cause` field the
  template needs.**
- 🟡 major/medium: **The page and the CLI keep their remedy wording in two
  hand-kept tables, with different vocabularies.**
- 🟡 major/medium: **A case-variant `Outline.md` shows "No outline
  yet".**
- 🟡 major/medium: **The page vocabulary has no slots for the labels
  PP-1001 says the document supplies.**
- 🟡 major/high: **Adding a view for a new context has no single
  documented path.**
- 🟡 major/medium: **The page users see depends on view names sorting.**
- 🔵 minor/medium: **The brief warning does not say that `ask` and
  `report` will refuse.**
- 🔵 minor/medium: **The pointer-identity trap's test failure message is
  unspecified.**
- 🔵 minor/medium: **The route's 404s cannot be told apart.**
- 🔵 minor/medium: **The Rust page model is verbose, and drifts from the
  spec.**
- 🔵 minor/medium: **'View' means three things.**
- 🔵 minor/low: **The gate silently reads around misnamed extensions**,
  which ADR-0082 does not record.
- 🔵 suggestion: **View names go into URLs unchecked.**
- 🔵 suggestion/low: **A new built-in set-page type cannot ship on the
  plain listing.**

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-13T12:30:00+00:00

**Verdict:** REVISE

Between the passes, the author decided the five design findings (D10 to
D14 in the plan's Decision Log), and every other pass-1 finding was fixed
in the plan, the spec, PP-1002, PP-1001 and the export. The decisions:
- the topic reading carries every fact the page shows;
- one translator and member builder, in `research`;
- `TopicReading`, `SetPageDocument` and `MemberPresentation`;
- at most one view per set type;
- empty states as note entries, an optional notice title, and the
  renderer's chrome.

All eight lenses ran again.

### Previously Identified Issues

- 🟡 **Architecture / Code Quality / Correctness**: The topic page interprets domain frontmatter — Partially resolved (a report's question was still missing)
- 🟡 **Architecture / Usability**: The remedy is decided twice — Resolved (D10)
- 🟡 **Code Quality**: The duplicated delegates and translators — Resolved (D11)
- 🟡 **Code Quality / Usability / Documentation**: 'View' names three things — Partially resolved (four test names, five PP-1002 lines and one ADR-0081 line remained)
- 🟡 **Code Quality**: `MemberFrontmatter` re-declares `FrontmatterState` — Resolved
- 🟡 **Standards / Compatibility / Documentation**: The model departs from the wire shape — Resolved
- 🟡 **Usability / Compatibility**: Which view the set page renders — Resolved (D13)
- 🟡 **Usability / Correctness / Documentation**: The vocabulary gaps and empty states — Resolved (D14)
- 🟡 **Correctness**: The outline replacement and leading items — Resolved
- 🟡 **Correctness**: Unmatched findings lack a profile — Resolved
- 🟡 **Correctness**: The header title's set-id fallback — Resolved
- 🟡 **Usability / Compatibility**: The gate verdict and the template — Resolved
- 🟡 **Usability**: The misleading "No outline yet" — Partially resolved (resolved once findings exist; a never-conducted set still shows it)
- 🟡 **Usability**: No documented path to add a view — Resolved
- 🟡 **Architecture / Correctness**: The pup rule's `std` allow-list — Resolved
- 🟡 **Standards / Architecture**: The command-runner alternation — Resolved
- 🟡 **Standards / Documentation / Architecture**: The adapter's public-API pin — Resolved
- 🟡 **Documentation**: The Testing Strategy said "skips" — Resolved
- 🟡 **Documentation / Standards**: The README role table — Resolved
- 🟡 **Test Coverage / Compatibility**: The contract fixture served no document — Resolved
- 🟡 **Test Coverage**: No presenter seam — Resolved
- 🟡 **Test Coverage**: Page branches pinned only by goldens — Resolved
- 🟡 **Test Coverage**: The golden provenance — Resolved
- 🟡 **Test Coverage**: The vacuous criterion-13 test — Resolved
- 🟡 **Test Coverage**: `exact_name_taken` untested — Resolved
- 🟡 **Compatibility**: The tolerance rules incomplete — Partially resolved (PP-1001 and the keyed-span wording lagged)
- 🔵 The minor findings: all resolved, apart from three suggestions accepted as they stand (the topic goldens stay in the server suite, the spec names `set.views` before Phase 10, the twin delegates' module names).

### New Issues Introduced

- 🟡 **Architecture**: A new `Depth` duplicated the existing `tree::Depth`, with different tolerances.
- 🟡 **Code Quality / Correctness**: A report's reading had no question, which the page labels it by.
- 🟡 **Documentation**: D12's rename was applied incompletely, in test names, PP-1002 and ADR-0081.
- 🔵 About thirty minor findings and suggestions:
  - Phase 1's text lagged D10 to D14;
  - `opening_member` lacked the member slice;
  - `DocumentRemedy`'s `Orphaned` arm;
  - empty trailing rounds;
  - absent values on the page;
  - the ticked label duplicated by renderer chrome;
  - the `SetViews` name;
  - the index's two parsed copies;
  - the scan's test modules and key constants;
  - the contract's every-element claim;
  - the unreadable-outline fixtures;
  - boundary tests for the new rules;
  - Phase 5's pup probe and import paths;
  - PP-1001's tolerance list and brief note;
  - PP-1002's on-disk contract;
  - the CHANGELOG entry's shape;
  - the docs-site stability promise;
  - the misnamed cause wording;
  - the planner divergences on depth and level;
  - the crossed D3 and D12 anchors.

### Assessment

Three new majors keep the verdict at REVISE, but none is a design change.
Each applies a decision already taken (D10, D12), or reuses a model the
research context already has. Every finding was fixed in commit
`892b4374`, apart from three suggestions left on purpose:
- one `NameRemedy` type shared by `ExtensionRemedy` and `DocumentRemedy`,
  which name fixes to different subjects;
- one value for "unread" and "unrecognised", since the planner's unread
  record and the reading's standing serve different consumers;
- renaming the existing `ASSEMBLY` rules.

A third pass follows.

## Re-Review (Pass 3) — 2026-12-13T14:00:00+00:00

**Verdict:** COMMENT

All eight lenses ran again over the fixes from pass 2 (commit
`892b4374`). None raised a critical or major finding, and several said
the plan has converged.

### Previously Identified Issues

- 🟡 **Architecture**: A new `Depth` duplicated `tree::Depth` — Resolved (the reading reuses `tree::Depth` through `Depth::of`, and the planner's stricter readers are recorded as a known divergence)
- 🟡 **Code Quality / Correctness**: A report's reading had no question — Resolved (`ReportReading.question`, with the title fallback)
- 🟡 **Documentation**: D12's rename was applied incompletely — Resolved
- 🔵 The pass-2 minors are all resolved, apart from three partly resolved:
  - Phase 5's pup probe did not fit the harness;
  - absent values on the page (blank questions and coverage);
  - the drafting-note trail.

  All three were fixed after this pass.

### New Issues Introduced

None at major or critical. There were about twenty minors and suggestions:
- The page still differed from the export in places:
  - the member headers' title, kind, date and status;
  - stale marks with two causes;
  - an outlined set with no findings;
  - the outline summary's pair count;
  - the misnamed remedy, which lacked its cause.
- The reading did not carry everything the page reads:
  - each member's date and status;
  - an item's other rounds.
- The remedy labels were keyed by variant alone.
- The title rule had no single home, and the depth rule was applied
  twice.
- The scan exempted `"title"` and `"date"`.
- The research pup probe did not fit `_DOMAIN_RULES`.
- The skill's brief row missed a case-variant brief.
- The spec did not type an empty state's body.
- The open `Span` and `Block` unions defeat the key pin.
- Tests were missing for an unrecognised synthesis and a non-text date.
- The stored-values lookup seam was unclear.
- The drafting notes lagged.

### Assessment

The plan is acceptable: COMMENT. Every minor finding of this pass was
fixed in commit `d3f20873`, by aligning the plan and the export with the
approved design or by completing D10's reach into the reading. Suggestions
left as they stand:
- moving `tree::Depth` into a leaf module, accepting `member.rs`'s
  dependency on `tree`;
- a rustdoc note distinguishing `Level` from a lineage's level;
- naming the letter case in the misnamed cause, since "not named exactly"
  already covers it and is used everywhere;
- the earlier deliberate suggestions from pass 2.

No design decision is outstanding. The author still owes the Phase 1
approval of the export's wording, which now includes the labels this
review added.

