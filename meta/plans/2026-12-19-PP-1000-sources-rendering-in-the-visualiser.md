---
type: "plan"
id: "2026-12-19-PP-1000-sources-rendering-in-the-visualiser"
title: "Sources Rendering in the Visualiser Implementation Plan"
date: "2026-12-19T01:02:02+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:PP-1000"
parent: "work-item:PP-1000"
derived_from: ["codebase-research:2026-12-19-PP-1000-sources-rendering-in-the-visualiser"]
relates_to: ["plan:2026-12-17-PP-1001-topic-research-set-page", "plan:2026-12-12-PP-1002-topic-view-for-topic-research-sets", "plan:2026-11-24-PP-995-sources-parser-in-the-research-crate"]
tags: ["visualiser", "frontend", "server", "set-page", "topic-research", "sources", "research-views", "corpus"]
revision: "b48347f1146120e5d82e14b42975aa7bd88c71b9"
repository: "accelerator"
last_updated: "2026-12-19T01:02:02+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Sources Rendering in the Visualiser Implementation Plan

## Overview

Replace the literal `## Sources` markdown of every topic-research document
shown on the set page with structured rendering. The topic-research
presenter (`research-views`) parses each document body with
`research::topic::sources_section::SourcesSection::parse`, words every
label, and places a new `sources` block over the section's lines as a
member body replacement. The set page vocabulary (`corpus::set::page`),
its wire form, the set member API spec and the frontend's page types widen
together to carry the block. One new frontend component, `SourcesBlock`,
renders it exactly as view 6 of the approved export draws it. Views 6a,
6b and 6c are baselined in light and dark; every other view whose
screenshot changes is re-baselined.

## Current State Analysis

All the parts exist; none is connected (see the research document for
file:line detail):

- The parser is done and pure: `SourcesSection::{Absent, DeclaredEmpty,
  Present}` with entries (`CitedSource`), unread lines (`UnreadLine`) and a
  half-open `LineSpan` counted over the string passed in
  (`cli/research/src/topic/sources_section.rs:21-336`). Nothing outside
  `research` calls it.
- `TopicPresenter::bodies_needed` asks for the recognised `outline.md`
  only (`cli/research-views/src/topic_presenter.rs:27-33`), and
  `Page::body_of` gives every member but the outline
  `MemberBody::default()` (`cli/research-views/src/topic_page.rs:442-467`).
- `corpus::set::page::Block` has one variant, `Checklist`
  (`cli/corpus/src/set/page.rs:245-248`); the wire mirrors it with an
  exhaustive `From` (`cli/visualiser/server/src/api/set_page_wire.rs:101-105,
  302-310`); `PAGE_BLOCK_KINDS = ["checklist"]`
  (`cli/visualiser/frontend/src/api/types.ts:314`).
- The frontend drops any block that is not a checklist
  (`routes/library/set-page/member-body.ts:50-63`), so a member's Sources
  render as their literal lines today, and the e2e test
  `renders a member's Sources as a literal markdown list`
  (`frontend/e2e/set-page.spec.ts:453-466`) pins that.
- `Mark` renders a non-null `detail` as a visible split segment
  (`routes/library/set-page/Mark.tsx:30-62`); the spec defines `detail` as
  "a second part, shown split from `text`"
  (`meta/specs/2026-11-24-set-member-api.md`).
- View 6a's baseline masks the Sources heading and everything after it
  (`frontend/tests/visual-regression/set-page.spec.ts:66-72,107-110`,
  PP-1001 DL108). Views 6b and 6c do not exist.
- The spec's "Extension points" passage
  (`meta/specs/2026-11-24-set-member-api.md:157-161`) proposes a `sources`
  field on a document object, contradicting the block decision.

## Desired End State

- `GET /api/sets/topic-research/{setId}/views/topic` serves, for every
  readable topic-research document (manifest, brief, outline, findings,
  level notes, synthesis, reports, unrecognised members) whose body holds a
  Sources section, one `sources` replacement spanning exactly that
  section's lines, ordered with any checklist replacement by `firstLine`.
- Every word the block shows is served: the heading, each tier, mark and
  `also` label, each tier's meaning, the unrecognised-tier label, the
  empty state and the unread-lines notice. The frontend composes none.
- A title carries a URL only when the written URL is `http` or `https`.
- The set page renders the block in place, between the markdown before
  and after it, as the export's view 6 draws it; no other doc type's
  Sources change.
- Baselines 6a (unmasked), 6b and 6c exist in light and dark and were
  accepted by the author against the export at the approved commit; views
  4a, 4b, 4c, 5 and any other view whose screenshot changes are
  re-baselined.
- `mise run` exits 0.

### Key Discoveries

- `research-views` already depends on `research` and `corpus`; no crate
  edge is added, and ADR-0081's fence
  (`cli/corpus-adapters/tests/doc_type_declarations_are_single_source.rs:214-350`,
  `cli/pup.ron:181-198,437-463`) stays intact because the block is modelled
  entirely in `corpus`.
- Span mapping: `first_line = span.start()`, `last_line = span.end() - 1`,
  provided the presenter parses the raw body, frontmatter included, which
  is exactly what `set_views.rs::body_at` hands over (no newline
  normalisation). The parser and the frontend split lines by the same rule,
  CRLF included.
- `tests/presents_without_rules.rs` bans layout literals in
  `research-views` production code, so heading detection stays in
  `research`; every label goes in `wording.rs` with a row in
  `tests/fixtures/labels.tsv` (`LABEL_ROWS` in `tests/wording.rs:24`).
- The tier looks are existing mark looks in the tag shape:
  tier-1 `accent` + `filled`, tier-2 `strong` + `hollow`, tier-3 `quiet` +
  `faded`; retracted and withdrawn `red`; `also` `quiet`
  (`routes/library/set-page/Mark.module.css`).
- The boundary guard (`frontend/src/api/testing/library-addressing-boundary.ts`)
  forbids set-page modules from hard-coding label text served in the
  contract's `topicPage`; serving Sources wording there makes it bite on
  the new component.
- `tests/topic_page.rs:636` destructures `|Block::Checklist(c)|`
  irrefutably, `checklist_items` (`tests/topic_page.rs:772-778`) matches
  a single `Block::Checklist` arm on the outline's `replacements.first()`,
  and `set_page_wire.rs`'s `From<page::Block>` is exhaustive, so a new
  variant cannot land without all three being updated.
- `corpus::set::page::Bodies` has no public iteration, only
  `body(path)`; `MemberSources` is therefore built by looking up known
  paths (D7).

## Settled Decisions

From the coordinator, on the research document's open questions:

- **S1 — the server composes all Sources wording.** Each tier element,
  the retracted and withdrawn states and each `also` tier is served as a
  `PageMark`; "Sources", "No sources found.", "unrecognised tier" and the
  unread-lines notice come from `research-views` (`wording.rs`,
  `labels.tsv`). This **deliberately departs** from the work item's
  suggestion of booleans with frontend-written labels: the set member API
  spec's Wording convention says every label about the set's content is
  finished wording chosen by the owning context, and PP-1001's boundary
  guard enforces that no set-page module writes such a label. A served
  mark still makes each element its own field: a present `retracted` mark
  is "retracted true", `null` is "withdrawn false".
- **S2 — title links are `http`/`https` only.** Member bodies are
  untrusted; the server serves a URL only for those schemes, and any other
  title renders as plain text.
- **S3 — tier hover text is kept**, as the prototype shows, carried in the
  base tier mark's existing `detail` field.
- **S4 — `bodies_needed` widens as required**; every visual view whose
  screenshot changes (4a, 4b, 4c, 5 as well as 6a–6c) is re-baselined; the
  stale "Extension points" text in `set-member-api.md` is replaced.

Decisions made while planning (structural or mechanical):

- **D1 — the block's shape.** `{ kind: "sources", heading, entries,
  emptyState, unread }`:
  - `heading`: string;
  - `entries`: each `{ title, url, tier, venue, metadata }`, where `url`
    is a string or `null` (S2), `venue` a string or `null`, `metadata` a
    list of `{ key, value }` in written order, and `tier` is either
    `{ kind: "tiered", base, retracted, withdrawn, also }` (marks; the
    two states `null` when unmarked; `also` a list) or
    `{ kind: "rejected", label, text }` (the served label and the tier
    text as written);
  - `emptyState`: the empty-state wording, or `null` when it is not
    shown;
  - `unread`: `{ summary, lines }` with the lines exactly as written, or
    `null` when there are none.

  The rejected tier's discriminant is `"rejected"`, the parser's own term
  (`TierReading::Rejected`), not `"unrecognised"`: that word is already
  served wording (the unrecognised member's mark), and the boundary guard
  would fail a set-page module that dispatches on it. One name is used in
  every layer: `SourceTier::{Tiered(TieredSource), Rejected(RejectedTier)}`
  in `corpus`, `PageTieredSource` / `PageRejectedTier` in TypeScript,
  `RejectedTier` as the component; only the served label reads
  "unrecognised tier".

  `emptyState` and `unread.summary` are plain strings, not `Text`: they
  are fixed wording that never carries code or links, as `heading` is.
  `emptyState` is not the page vocabulary's `EmptyState { title, body }`
  either: the export draws one line, with no title.

  The named `retracted`, `withdrawn` and `also` slots are a deliberate
  widening of ADR-0081's generic vocabulary with the cited-source grammar
  the work item asks for field by field; a second adopter with other
  states would widen the block again.
- **D2 — the state table is applied once, on the server.** `research-views`
  decides what shows: no block for an absent section; `emptyState` is set
  when there are no entries and the section is declared empty or has no
  unread lines; `unread` is set when there are unread lines. The renderer
  draws what is non-null. The response therefore reports "absent" as no
  block and "declared empty" as a block with no entries and the empty
  state; no separate `state` field is served, because the renderer would
  never read it. A bare heading serves the same block as `None found.`,
  since both render identically; the work item's "reports the section
  declared empty" is met by `emptyState` being set, and the spec says the
  response reports state only as far as the rendering needs it.
- **D3 — the URL check lives in the page model.** `corpus::set::page`
  gains `WebAddress`, constructible only from an `http://` or `https://`
  URL (scheme case-insensitive). `SourceEntry::url` is
  `Option<WebAddress>`, so no presenter can serve another scheme.
- **D4 — `detail` on a tier is hover text, decided by placement.** `Mark`
  gains `detailShown: "split" | "hover"` (default `"split"`); the Sources
  block asks for `"hover"`, which renders `detail` as the mark's `title`
  and no segment. So that screen-reader users read the meaning in
  reading order, `SourceTierMarks` places a visually hidden sibling right
  after the base mark holding `detail`; the mark's own text stays the
  served label. `DrawnMark` resolves the mode once, at its top, into the
  label node and the `title`. This mirrors PP-1001 DL102 (the renderer chooses the
  shape by where a mark sits). The spec's mark definition gains that one
  sentence.
- **D5 — the rejected tier is its own element**, `RejectedTier`, not a
  `Mark`: the export draws an amber label beside ink text at weight 500,
  which no mark look draws.
- **D6 — tier-2 uses the `strong` look.** The export's tier-2 is ink on
  the sunken background with a `--ac-stroke` border; `strong` has the
  `--ac-stroke-strong` border. The one-pixel border tone is left for the
  author's acceptance rather than adding a tone for it.
- **D7 — the presenter parses, the page lays out.** `TopicPresenter::present`
  builds `MemberSources::read_from(set, bodies)` and passes it to
  `topic_page(&reading, &sources)`; `research` is not changed.
  `MemberSources` is a `BTreeMap` from set-relative path to
  `SourcesSection`, keyed by the same document paths `bodies_needed`
  returns (one function, `documents_of(set)`, gives both), each looked up
  with `Bodies::body(path)` and parsed when it is `BodyRead::Read`; so
  `corpus`'s `Bodies` gains no iterator and the keys match the members'
  paths by construction. The test helper `page_of` calls the same
  `MemberSources::read_from`. Sources spans live beside the reading
  rather than in it, unlike the checklist's `round_lines`, deliberately:
  it leaves `research` unchanged.
- **D8 — `bodies_needed` asks for every document of the set**: the root
  manifest and every member, recognised or not (`documents_of(set)`). It
  no longer goes through `OutlineText::path_to_read`; `present` still
  reads the outline through `OutlineText::read`.
- **D9 — an outline's checklist wins an overlap.** Two replacements
  overlap when `a.first_line <= b.last_line && b.first_line <=
  a.last_line`. One named function in `topic_page.rs`,
  `without_overlaps(candidates)`, takes a member's candidate replacements
  in priority order (checklist, then Sources), drops any that overlaps
  one already kept, and orders the rest by `first_line`. A dropped
  Sources section's lines render as they would without it: those inside
  the checklist's span are the checklist's, and any outside (a partial
  overlap, such as `## Sources` written above the leading items) stay
  literal markdown.
- **D10 — an unreadable body gets no Sources block**; the outline's
  unreadable notice is unchanged, and other members keep no notice.
- **D11 — the contract fixture serves Sources in `topicPage` and
  `untrustedTopicPage`.** The rich finding gains a Sources section with
  every element, and the untrusted finding entries whose URLs are
  `javascript:void0` and `data:text/html,x` (no parenthesis or
  whitespace, so the parser reads each line as an entry and the URL
  reaches `WebAddress::parse`), so the boundary guard and the scheme rule
  are both exercised against what the server serves.
- **D12 — the visual spec's file restore gets its own flag.** View 8a
  marks itself `restoresRecoveryFinding: true`; `arrange` no longer
  implies a restore, so 6c's `arrange` (open the notice) does not rewrite
  the mutable finding.
- **D13 — view 6c frames the expanded notice.** Its `arrange` clicks the
  notice's summary, asserts the expanded lines are visible, and always
  scrolls the expanded `pre` into view within the document pane, waiting
  for the scroll to settle; 6a and 6b open at the document's top, as the
  export does, and 6b's `arrange` asserts the empty state is visible.
- **D14 — "three baselines" means three views**, each captured light and
  dark, per the suite's convention.
- **D15 — an unknown tier kind falls the whole block back.** The
  frontend's known-block guard admits a `sources` block only when every
  entry's `tier.kind` is known; otherwise the replacement renders as the
  lines it replaces, as an unknown block does. No content is lost, and
  the spec's Tolerance list gains that bullet.
- **D16 — a source title opens in a new tab**, as the export draws it,
  with `rel="noopener noreferrer"`. This deliberately departs from
  markdown links, which open in place. As defence in depth beside
  `WebAddress`, `SourceEntry` draws a link only when `isWebAddress(url)`
  holds, a named predicate beside the page types in `api/types.ts` that
  mirrors `WebAddress`'s rule (a case-insensitive literal `http://` or
  `https://` prefix), and otherwise draws the title as text. No "opens in
  a new tab" cue is drawn, matching the export; that omission is
  deliberate.
- **D17 — the no-overlap rule stays presenter-local.** `without_overlaps`
  lives in `research-views` beside the only presenter that serves two
  block kinds; `corpus`'s `Replacement` invariant is unchanged. A second
  presenter that serves two kinds should move the rule into
  `corpus::set::page` rather than copy it.
- **D18 — a `## Sources` line inside a code fence is not special.** The
  parser is fence-unaware and is not changed, so a body that quotes the
  grammar inside a fence gets a `sources` replacement that cuts the
  fence. This is a known limitation, pinned by a test.
- **D19 — a member's body etag is served only with its replacements.**
  `set_views.rs::bodies_of` records an etag for every body it reads, so
  once every document is read (D8) every member would carry one, and the
  frontend's settle-and-hold path would engage for members it never
  rewrites. The etag exists to vouch for replacement line numbers, so
  `SetPageDocumentResponse::of` attaches it only to a member whose body
  has at least one replacement; any other member keeps `etag: null`, as
  today.

## What We're NOT Doing

- Changing the Sources grammar, the parser or any `research` type.
- Structured Sources for any doc type other than topic research, or in
  `LibraryDocView`.
- Validating or rewriting URLs beyond the scheme rule (no normalisation,
  no link checking).
- A "copy line" or any interaction on unread lines beyond the disclosure.
- A body-read cache: every set page request reads every document body
  (noted under Performance).
- Signalling citing-once breaches (`tier-1 (retracted)` renders like any
  other parsed tier).
- Fence-aware Sources detection (D18).

## Implementation Approach

Four phases. Phase 1 widens the vocabulary in the four places that must
move together (corpus, wire, frontend types, spec) and proves it with the
`Showcase` presenter; no real page serves the block yet. Phase 2 makes the
topic presenter serve it; the frontend still falls back to the literal
lines for an unknown-to-it block, so nothing visible changes. Phase 3
builds the `SourcesBlock` component in isolation. Phase 4 connects the
block to member-body composition, which is the only step that changes
screenshots, and takes the baselines.

Every phase is red-green-refactor: each change below starts from the
named failing test.

### Repository gates every phase keeps

- **Style gates.** `src/styles/migration.test.ts` bans `font-size` and
  `border-radius` literals, admits px literals only as counted, reasoned
  `EXCEPTIONS`, requires every `var(--…)` to resolve against `tokens.ts`,
  allows `color-mix` only in its locked forms, and ratchets `AC5_FLOOR`.
  Phase 3 uses `--size-*`, `--sp-*`, `--radius-*` tokens wherever the
  export's value has one and adds each remaining value (11px/14px entry
  padding, 6px pip, 2px focus outline offset, …) as an `EXCEPTIONS` entry
  citing its prototype selector, updating `AC5_FLOOR` in the same
  change.
- **Public API snapshots.** Changing `corpus`'s public items needs
  `mise run public-api:update`, then `mise run public-api:check`.
- **Line width 80; comments only as a last resort**, never citing a work
  item, phase or decision number.
- **Filters.** `test:unit:cli --filter` is a nextest filterset;
  `test:unit:visualiser` / `test:integration:visualiser --filter` a libtest
  substring; `test:unit:frontend --filter` a Vitest `-t` regex;
  `test:e2e:visualiser*` `--filter` a Playwright grep. Each phase's gate
  still runs its whole lanes.

### Phase dependencies and parallelism

```
Phase 1 ─┬─ Phase 2 ─┐
         └─ Phase 3 ─┴─ Phase 4
```

- **Phase 1** first: everything reads its types.
- **Phases 2 and 3** run in parallel after Phase 1; they touch disjoint
  crates and files (Phase 2: `research-views`, the server's etag rule,
  contract fixture and API tests, the boundary guard; Phase 3: new set-page component files,
  `Mark`, styles).
- **Phase 4** needs Phases 2 and 3: it wires the component into the
  member body and takes baselines against what Phase 2 serves.

Each phase is independently mergeable: after 1, the vocabulary exists but
is served only by `Showcase`; after 2, the real page serves blocks the
frontend renders as their original lines; after 3, a tested component
exists unused; after 4, the feature is live.

---

## Phase 1: A Sources Block in the Set Page Vocabulary

### Overview

Add `Block::Sources` and its types to `corpus::set::page`, serialise it,
type it in the frontend, serve one from `Showcase`, and rewrite the spec.

### Tests first (red)

1. `cli/corpus` unit tests (in `page.rs`'s `tests` module, or
   `cli/corpus/tests/set_page.rs` if one exists for page types):
   - `a_web_address_is_http_or_https` — `WebAddress::parse` accepts
     `https://a.example/x`, `HTTP://A.EXAMPLE`; refuses `javascript:alert(1)`,
     `data:text/html,x`, `mailto:a@b`, `//a.example`, `ftp://a.example`,
     `https:a.example`, the empty string, and the forms browsers normalise
     before reading a scheme: `" https://a.example"`,
     `"\u{0}javascript:x"`, `"ht\ttps://a.example"`, `"java\tscript:x"`
     and `"https:\\\\a.example"`. The rule is a literal, case-insensitive
     `http://` or `https://` prefix on the untrimmed input.
   - `a_web_address_reads_as_written` — `as_str()` returns the input
     unchanged.
2. `set_page_wire.rs` unit tests:
   - `a_member_body_writes_its_sources_replacement` — the Sources twin of
     `a_member_body_writes_its_checklist_replacement`, pinning the exact
     JSON of a block holding a tiered entry (all three mark slots and two
     `also`), a rejected entry, a `null` URL, a `null` venue, two
     metadata pairs, `emptyState: null` and an `unread` notice; and a
     second block with no entries, `emptyState` set and `unread: null`.
   - Extend `SPEC_EXAMPLE` (`set_page_wire.rs:441-489`) with a `sources`
     replacement, copied character for character into the spec's JSON
     example, so the spec's example and the serialiser agree.
3. `frontend_contract.rs`: `Showcase` (215-340) gains a member whose body
   carries a `sources` replacement with every element (as above), and a
   second member whose `sources` block shows the empty state. Regenerating
   the fixture without the frontend change fails
   `server-contract.test.ts` (served kinds ≠ `PAGE_BLOCK_KINDS`).
4. `frontend/src/api/testing/server-contract.test.ts`: key-set maps
   (172-192) for `PageSourcesBlock`, `PageSourceEntry`,
   `PageTieredSource`, `PageRejectedTier`, `PageSourceMetadataPair`,
   `PageUnreadLines`; the walker (316-330) branches on `block.kind`
   instead of casting every block to a checklist, walks a sources
   block's marks through the existing mark checks, and collects its
   tiers; `serves every known value of each open enumeration, and no
   other` (445-468) gains `distinct(served tier kinds)` equal to
   `PAGE_SOURCE_TIER_KINDS`.
5. `cli/research-views/tests/topic_page.rs:636` and `checklist_items`
   (772-778) — the irrefutable `|Block::Checklist(checklist)|` and the
   single-arm match become refutable, and `checklist_items` finds the
   checklist by kind (`find_map` over the replacements) rather than
   taking `first()` (they stop compiling first, which is the red).

### Changes Required

#### 1. Page model

**File**: `cli/corpus/src/set/page.rs`

```rust
pub enum Block {
    Checklist(Checklist),
    Sources(Sources),
}

pub struct Sources {
    pub heading: String,
    pub entries: Vec<SourceEntry>,
    pub empty_state: Option<String>,
    pub unread: Option<UnreadLines>,
}

pub struct SourceEntry {
    pub title: String,
    pub url: Option<WebAddress>,
    pub tier: SourceTier,
    pub venue: Option<String>,
    pub metadata: Vec<SourceMetadataPair>,
}

pub enum SourceTier {
    Tiered(TieredSource),
    Rejected(RejectedTier),
}

pub struct TieredSource {
    pub base: Mark,
    pub retracted: Option<Mark>,
    pub withdrawn: Option<Mark>,
    pub also: Vec<Mark>,
}

pub struct RejectedTier {
    pub label: String,
    pub text: String,
}

pub struct SourceMetadataPair {
    pub key: String,
    pub value: String,
}

pub struct UnreadLines {
    pub summary: String,
    pub lines: Vec<String>,
}

pub struct WebAddress(String);

impl WebAddress {
    #[must_use]
    pub fn parse(written: &str) -> Option<Self> { … }

    #[must_use]
    pub fn as_str(&self) -> &str { … }
}
```

All derive `Debug, Clone, PartialEq, Eq`, as the checklist types do. No
serde (PP-1002 D69/D91).

Update `cli/corpus/tests/fixtures/public-api.txt` with
`mise run public-api:update`.

#### 2. Wire

**File**: `cli/visualiser/server/src/api/set_page_wire.rs`

- `Block` gains `Sources(Sources)`; `#[serde(tag = "kind", rename_all =
  "lowercase")]` yields `"sources"`.
- Wire structs mirror D1 with every key present; `SourceTier` is
  `#[serde(tag = "kind", rename_all = "lowercase")]` with `Tiered` and
  `Rejected`; `empty_state` serialises as `emptyState`, following the
  wire's camelCase keys; `url` serialises `WebAddress::as_str` or
  `null`.
- `From` conversions for each, reusing `Mark::from` and `all`.

#### 3. Frontend types

**File**: `cli/visualiser/frontend/src/api/types.ts`

```ts
export const PAGE_BLOCK_KINDS = ["checklist", "sources"] as const;
export type PageBlock =
  | PageChecklistBlock
  | PageSourcesBlock
  | ({ kind: string } & Record<string, unknown>);

export interface PageSourcesBlock {
  kind: "sources";
  heading: string;
  entries: PageSourceEntry[];
  emptyState: string | null;
  unread: PageUnreadLines | null;
}

export interface PageSourceEntry {
  title: string;
  url: string | null;
  tier: PageSourceTier;
  venue: string | null;
  metadata: PageSourceMetadataPair[];
}

export const PAGE_SOURCE_TIER_KINDS = ["tiered", "rejected"] as const;
export type PageSourceTier =
  | PageTieredSource
  | PageRejectedTier
  | ({ kind: string } & Record<string, unknown>);

export interface PageTieredSource {
  kind: "tiered";
  base: PageMark;
  retracted: PageMark | null;
  withdrawn: PageMark | null;
  also: PageMark[];
}

export interface PageRejectedTier {
  kind: "rejected";
  label: string;
  text: string;
}

export interface PageSourceMetadataPair {
  key: string;
  value: string;
}

export interface PageUnreadLines {
  summary: string;
  lines: string[];
}
```

`member-body.ts` is unchanged: a sources block still falls back to its
lines until Phase 4.

#### 4. Spec

**File**: `meta/specs/2026-11-24-set-member-api.md`

- Replace the "Extension points" passage (157-161): structured sources are
  a `sources` block in a member's `body.replacements` on a set view; the
  document object carries no `sources` field.
- Extend "A block" (around 286) with the `sources` shape of D1, including:
  `url` is `http`/`https` only, otherwise `null`; `emptyState` and
  `unread` are non-null only when shown; the response reports a
  section's state only as far as the rendering needs it (D2); unread
  lines are exactly as written and are never rendered as markdown.
- Add the same `sources` replacement as `SPEC_EXAMPLE` to the JSON
  example document (188-237), character for character.
- Extend "A mark": `detail` is shown split from `text`, except on a
  source's tier, where it is the tier's hover text.
- Extend "Tolerance" (322-332): a `sources` block holding a tier of an
  unknown `kind` renders as the lines it would replace (D15).

#### 5. Contract fixture

Regenerate `frontend/src/api/testing/server-contract.json` with
`ACCELERATOR_REFRESH_FRONTEND_CONTRACT=1` and the visualiser unit lane.

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:cli --filter 'package(corpus) | package(research-views)'` passes
- [x] `mise run test:unit:visualiser --filter set_page_wire` and `mise run test:integration:visualiser --filter frontend_contract` pass
- [x] `mise run test:unit:frontend --filter 'server contract'` passes
- [x] `mise run public-api:check` passes after `public-api:update`
- [x] `mise run pup:check` passes (no new crate edge)
- [x] `mise run check` exits 0

#### Manual Verification

- [x] The regenerated contract fixture's diff holds only `everyElement`'s
      new sources blocks
- [x] The spec reads as one consistent description of the block

#### Deviations

- `SourceTier::Tiered` boxes its `TieredSource`, in `corpus` and on the
  wire (D3).
- The spec's JSON example gives `synthesis.md` a `sources` replacement
  and, since a replacement implies a body was read, an illustrative etag
  (`sha256-1f2e3d4c`); `the_spec_example_serialises_as_written` serves
  the example with that etag.
- `Showcase` serves its two sources blocks on members it invents
  (`entries/thursday.md`, `entries/friday.md`), as it already does for
  its unreadable members.

---

## Phase 2: The Topic Presenter Serves Sources

### Overview

Word every Sources label, parse every topic-research body, and place a
`sources` replacement over each Sources section.

### Tests first (red)

`cli/research-views/tests/wording.rs` and `tests/fixtures/labels.tsv`
(rows copied from `view-research-set.jsx:113-116,477-543` and
`view-research-renderings.jsx:81-87`; raise `LABEL_ROWS`):

| label | inputs | text |
|---|---|---|
| sources-heading | | Sources |
| sources-empty | | No sources found. |
| rejected-tier | | unrecognised tier |
| retracted | | retracted |
| withdrawn | | withdrawn |
| tier | n=1 / n=2 / n=3 | tier-1 / tier-2 / tier-3 |
| also-tier | n=1 / n=2 / n=3 | also tier-1 / also tier-2 / also tier-3 |
| tier-meaning | n=1 / n=2 / n=3 | authoritative primary / reputable secondary / unvetted |
| unread-lines | n=1 / n=2 | 1 line in this section could not be read / 2 lines in this section could not be read |

`cli/research-views/tests/topic_page.rs` (new tests, each building files
with the existing `support` helpers and `page_of`, which now also parses
Sources):

- `every_kind_of_topic_research_document_serves_its_sources` — a finding,
  level note, synthesis, report, brief, the manifest, the outline and two
  unrecognised members (a finding saved under `reports/` and a file with
  no frontmatter), each with `— tier-N — venue` entries, each get one
  `sources` replacement.
- `a_sources_heading_inside_a_code_fence_is_still_a_section` — pins D18:
  a report quoting `## Sources` inside a fence is served a `sources`
  replacement starting on that line.
- `a_tier_is_served_as_marks` — table over `tier-1`, `tier-2`, `tier-3`:
  base mark text, tone, pip, tag-free (`href: None`), `detail` the tier's
  meaning; no state marks, no `also`.
- `retracted_and_withdrawn_are_marks` — `tier-3 (retracted)`,
  `tier-3 (withdrawn)`, `tier-3 (retracted; withdrawn; also tier-1)`
  (four elements), `tier-1 (retracted)` (same as tier-3 apart from the
  base).
- `also_tiers_are_marks_in_written_order` — `tier-3 (also tier-2, tier-1)`.
- `the_work_item_s_composite_source_is_served_field_by_field` —
  `— tier-3 (retracted; also tier-2, tier-1) — Example Blog`: base
  `tier-3`, retracted present, withdrawn `None`, also `tier-2` then
  `tier-1`, venue `Example Blog`, title, URL and metadata in order.
- `a_rejected_tier_is_served_as_written` — `tier-4` and
  `tier-3 (unknown)`: the presenter maps `TierReading::Rejected` to
  `SourceTier::Rejected` with the served label and the text whole;
  title, URL and venue still served; three entries in order.
- `a_missing_venue_is_none`; `a_source_listed_twice_is_served_twice`;
  `metadata_is_served_in_written_order` (`doi` then `accessed`; the next
  entry has none).
- `only_web_addresses_are_served` — `https`, `http`, `javascript:void0`,
  `data:text/html,x`, relative: each line is first asserted to be served
  as an entry with its title, then the last three serve `url: None`.
- `the_state_table` — the seven rows of the work item's table: absent → no
  sources replacement; `None found.` → empty, no unread; `None found.` +
  prose → empty + unread; entries → entries only; entries + prose →
  entries + unread; prose only → unread, no empty; bare heading → empty.
- `unread_lines_are_served_exactly` — `### Notes` and `  - doi: 10.1/x`
  (two leading spaces kept), the summary "2 lines in this section could
  not be read"; one line reads "1 line …".
- `the_sources_replacement_spans_the_section` — Sources between
  `## Findings` and `## Appendix`: `first_line` is the heading's line,
  `last_line` the line before `## Appendix`; at end of file, the last
  line; the same with CRLF line endings.
- `an_outline_orders_its_checklist_and_sources` — Sources after the
  rounds: two replacements, checklist first; Sources before the rounds:
  two replacements, Sources first; Sources between two rounds: the
  checklist only; Sources heading above leading items whose span
  partially overlaps the checklist: the checklist only (D9).
- `without_overlaps` (unit, in `topic_page.rs`'s tests module) — spans
  that touch without sharing a line keep both; spans sharing exactly one
  line keep the earlier-priority one; the result is ordered by
  `first_line` whatever the priority order.
- `an_unreadable_body_serves_no_sources` (D10).

`cli/research-views/tests/topic_presenter.rs`:

- Replace `the_presenter_asks_for_the_recognised_outline_only` with
  `the_presenter_asks_for_every_document_of_the_set` (root and every
  member, with the outline recognised or not).
- Narrow `no_member_body_appears_in_the_topic_page`: the marker goes into
  each non-outline body outside its Sources span (after the frontmatter,
  before any section), so the rule "no prose from a body" still holds for
  everything but the served source fields.
- `the_presenter_serves_the_sources_of_the_bodies_it_read` — through
  `TopicPresenter.present` with `bodies_of(&files)`.

`cli/visualiser/server/tests/api_topic_page.rs` (after
`the_checklist_replaces_the_lines_api_docs_serves`, 511-562):

- `the_sources_replace_the_lines_api_docs_serves` — a finding with
  `## Findings`, `## Sources`, `## Appendix`: the lines of `/api/docs` at
  `firstLine..=lastLine` are exactly the Sources section; the lines
  before and after hold both other sections; the etags agree.
- `crlf_sources_count_lines_as_api_docs_serves_them` — the same body
  with CRLF endings; the served body keeps `\r\n`.
- `a_member_without_replacements_serves_no_etag` — a finding with no
  Sources section is served `etag: null` and no replacements, while a
  finding with one is served its `/api/docs` etag (D19).
- Existing expectations that change: the whole-member JSON built by
  `member` (177-185) and the literal at 322 gain the `sources`
  replacement and etag of any fixture member whose body holds a Sources
  section; `the_checklist_replaces_the_lines_api_docs_serves`'s
  synthesis keeps `etag: null` (561) only while its body has no Sources
  section, so its fixture body is checked and the assertion follows
  D19.
- `a_set_page_member_s_rejected_tier_and_unread_lines_are_served` — the
  JSON fields for `tier-4` and a prose line.
- `the_decomposition_finding_serves_its_whole_sources_block` — on the
  `llm-agent-planning` fixture, the 6a finding's block holds seven
  entries, one of them rejected, and two unread lines.

`frontend/src/api/testing/server-contract.test.ts`:

- `no untrusted source serves a link other than http or https` — over
  `contract.untrustedTopicPage`, the two untrusted entries are served
  with their titles and `url: null`, and every served `url` begins
  `http://` or `https://`.

`frontend/src/api/testing/library-addressing-boundary.ts` (and its test):
the label collector from `topicPage` also gathers a sources block's
`heading`, `emptyState`, `unread.summary`, each mark's `text` and
`detail`, and a rejected tier's `label`, so a set-page module that
hard-codes any of them fails; its test asserts this for
`"No sources found."` in particular. Its test also proves a module
dispatching on `"tiered"` and `"rejected"` passes, since neither is
served wording.

### Changes Required

#### 1. Wording

**File**: `cli/research-views/src/wording.rs`

```rust
pub const SOURCES_HEADING: &str = "Sources";
pub const SOURCES_EMPTY: &str = "No sources found.";
pub const REJECTED_TIER: &str = "unrecognised tier";
pub const RETRACTED: &str = "retracted";
pub const WITHDRAWN: &str = "withdrawn";

#[must_use]
pub const fn tier_label(tier: Tier) -> &'static str { … }

#[must_use]
pub fn also_tier(tier: Tier) -> String {
    format!("also {}", tier_label(tier))
}

#[must_use]
pub const fn tier_meaning(tier: Tier) -> &'static str { … }

#[must_use]
pub fn unread_lines(count: usize) -> String { … }
```

`Tier` is `research::sources::record::Tier` (one `use` per item, per the
cargo-pup rule). `tier_label` matches on `Tier` and returns
`"tier-1"`/`"tier-2"`/`"tier-3"`, as `status_label` does, rather than
borrowing the grammar's `Display`.

#### 2. Presenter

**File**: `cli/research-views/src/topic_presenter.rs`

- `bodies_needed`: `member_sources::documents_of(set)`, the root's path
  and every member's path (D8).
- `present`: build `MemberSources::read_from(set, bodies)`, then
  `topic_page(&reading, &sources)`.

**File**: `cli/research-views/src/member_sources.rs` (new)

Owns `documents_of(set)`. `MemberSources` wraps a
`BTreeMap<String, SourcesSection>`, built by `read_from(set, bodies)`
over `documents_of(set)` with `bodies.body(path)` (D7), and answers
`section(path) -> Option<&SourcesSection>`. Add it to
`lib.rs` and to `presents_without_rules.rs`'s scanned files.

#### 3. Page

**File**: `cli/research-views/src/topic_page.rs`

- `topic_page(reading, sources)`; `Page` keeps both.
- `outline_path()`: the recognised outline's path, worked out once and
  used by both the unreadable-outline guard and `checklist_of`.
- `body_of(path)`: keeps the unreadable-outline notice as its own guard,
  then passes the candidates `[self.checklist_of(path),
  self.sources_replacement(path)]` (flattened) through
  `without_overlaps` (D9, D17).
- `sources_replacement(path) -> Option<Replacement>`: `None` for
  `Absent`; otherwise `first_line = span.start()`,
  `last_line = span.end() - 1`, `block: Block::Sources(sources_block(section))`.
- `sources_block` applies D2's rule; `source_entry` maps a `CitedSource`
  and dispatches on its `TierReading`: `Rejected` becomes
  `SourceTier::Rejected` with `wording::REJECTED_TIER` and the text as
  written, `Parsed` goes to `tiered_source`, which maps the `TierText`:
  - base: `Mark { pip: Some(pip), detail:
    Some(wording::tier_meaning(base).to_owned()), ..Mark::new(tone,
    wording::tier_label(base)) }` with tier-1 `Accent`/`Filled`, tier-2
    `Strong`/`Hollow`, tier-3 `Quiet`/`Faded`;
  - `retracted`/`withdrawn`: `Mark::new(Tone::Red, …)` when set;
  - `also`: `Mark::new(Tone::Quiet, &wording::also_tier(tier))` each.
- `url: WebAddress::parse(&source.url)`.

**File**: `cli/research-views/tests/support/mod.rs`

`page_of` builds its `MemberSources` with the presenter's own
`MemberSources::read_from(set, &bodies_of(files))`, so the tests run the
same composition the presenter does.

#### 4. Etags (D19)

**File**: `cli/visualiser/server/src/api/set_page_wire.rs`

`SetPageDocumentResponse::of` looks up a member's etag only when its
body has replacements; `set_page_wire.rs`'s unit tests gain the twin of
`a_member_without_replacements_serves_no_etag` at the wire level, and
the existing doc comment on `body_etags` is updated to state the
rule.

#### 5. Contract fixture (D11)

**File**: `cli/visualiser/server/tests/frontend_contract.rs`

- `topic_sets()`: the rich finding's body gains a Sources section with a
  tier-1 entry with metadata, a `tier-3 (retracted; also tier-2)` entry, a
  `tier-2 (withdrawn)` entry with no venue, a `tier-4` entry and one
  prose line; a report's body gains a `## Sources` section reading
  `None found.`, so `topicPage` serves the empty-state wording and the
  boundary guard sees it; the untrusted finding's body gains
  `- [x](javascript:void0) — tier-2 — v` and
  `- [y](data:text/html,x) — tier-2 — v` (D11).
- Regenerate the fixture.

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:cli --filter 'package(research-views)'` passes
- [x] `mise run test:integration:visualiser --filter api_topic_page` and `--filter frontend_contract` pass
- [x] `mise run test:unit:frontend --filter 'boundary|server contract'` passes
- [x] `mise run pup:check` passes
- [x] `mise run test:e2e:visualiser:docker` passes with no baseline change
      (the frontend still renders the lines)
- [x] `mise run check` exits 0

#### Manual Verification

- [x] `curl` the `llm-agent-planning` topic view and read the 6a
      finding's block against the export's view 6a
- [x] The performance measurement (see Performance Considerations) is
      taken and its figures recorded in the work item's Drafting Notes

#### Deviations

- The libtest `--filter` matches test names, not files, so
  `--filter api_topic_page` selects nothing; the `api_topic_page` and
  `frontend_contract` binaries were run with
  `cargo test -p accelerator-visualiser --test <name>`, and both
  visualiser lanes were run whole.
- `Page` resolves the recognised outline once through `outline_path()`
  and `unreadable_outline()`; `checklist_of(path)` and
  `sources_replacement(path)` are the candidates `without_overlaps`
  takes.
- `without_overlaps`'s unit tests are three named tests in
  `topic_page.rs`'s `tests` module, one per rule.
- The spec's `etag` sentence now says a member with no replacements is
  served `null` whether or not its body was read.
- The plan's D19, S1, the tier looks with D6 and S3, D7, D9 with D17,
  D18, D8 and the guard's widening are logged as D4 to D11.
- The manual `curl` of the fixture's 6a finding serves seven entries
  (all three tiers, retracted, withdrawn, two `also` tiers, two metadata
  keys, one with no venue, a rejected `tier-4`) and two unread lines,
  as the export's view 6a shows; 19 of the set's 21 members carry a
  sources block.

---

## Phase 3: The Sources Component

### Overview

Build `SourcesBlock` and its parts to match `view-research-set.jsx:477-543`
and `app.css:2236-2292`, tested in isolation.

### Tests first (red)

`frontend/src/routes/library/set-page/SourcesBlock.test.tsx`
(`describe("SourcesBlock")`), each block built inline:

- renders the served heading as an `h2` naming the section (accessible
  name from `aria-labelledby`);
- renders one list item per entry, in order, duplicates included;
- the title is a link to `url`, opening in a new tab with
  `rel="noopener noreferrer"`; a `null` URL renders the title as text and
  no link; a served `url` of `javascript:alert(1)` renders no anchor and
  one of `HTTP://A.EXAMPLE` renders a link (D16), with `isWebAddress`
  unit-tested over the same accepted and refused inputs as
  `WebAddress::parse`;
- a title, venue, metadata value and rejected tier text holding
  `<img src=x onerror=alert(1)>` and `[x](javascript:alert(1))` each
  render as that literal text, with no `img` and no extra anchor;
- a tiered entry renders the base, retracted, withdrawn and each `also`
  as separate elements whose whole text is the served label, in that
  order; no element's text holds `(`, `;` or `)`;
- the base tier's served `detail` is its `title` attribute and the text
  of a visually hidden node right after it, and not visible text; the
  mark's own text is the served label alone;
- a rejected tier renders the served label and the text as written
  in one element, and no tier mark;
- a venue renders as its own element; a `null` venue renders none;
- metadata renders as a `dl` of key/value pairs in order; none renders no
  `dl`;
- `emptyState` renders as the empty state; `null` renders none;
- `unread` renders a collapsed `details` whose summary is the served
  text, whose lines are hidden until expanded, and which, expanded, shows
  each line exactly (leading spaces kept) inside a `pre` whose
  `textContent` is the lines joined and ended by `\n`, with no heading or
  list element rendered from them; `null` renders no notice;
- with entries, `emptyState` and `unread` all set, the parts appear in
  document order: heading, list, empty state, notice.

`Mark.test.tsx`: `detailShown="hover"` puts `detail` in `title` and
renders no detail segment and no `data-split`; the default stays
split.

`styles/migration.test.ts` fails until the new CSS's literals are
registered.

### Changes Required

#### 1. Components

**Files**: `cli/visualiser/frontend/src/routes/library/set-page/`

- `SourcesBlock.tsx` + `SourcesBlock.module.css`: `<section
  aria-labelledby>` with `<h2>` (the checklist heading's look, copied as
  `ChecklistBlock.module.css:15-21` copies it), the `ul` of `SourceEntry`,
  the empty state `p`, and `UnreadLinesNotice`.
- `SourceEntry`: title via `InlineLink` (`target="_blank"`,
  `rel="noopener noreferrer"`) when the served `url` begins `http://` or
  `https://` (D16), otherwise a `span` of the same weight; the line row
  with the tier and venue; the metadata `dl` (`display: contents` rows).
- `SourceTierMarks`: `Mark` with `shape="tag"` for each served mark; the
  base with `detailShown="hover"`. Dispatches on `tier.kind` between
  `tiered` and `rejected`; an unknown kind never reaches it (D15).
- `RejectedTier`: the split amber element of `app.css` (label on
  `--ac-mark-amber-bg` in `--ac-mark-amber`, text in `--ac-fg` at weight
  500, `--ac-mark-amber-bd` border and divider).
- `UnreadLinesNotice`: native `<details>`/`<summary>` with `Icon
  name="chevron-right" size={12}` turning 90° when open (no transition
  under `prefers-reduced-motion`), hidden marker, hover background,
  2px accent `:focus-visible` outline, and a `pre` with one `span` per
  line, each ending in `\n` as the export's does (`white-space: pre`,
  `overflow-x: auto`, sunken background).

No component holds a label literal; every word comes from the block.

#### 2. Mark

**File**: `routes/library/set-page/Mark.tsx`

`detailShown?: "split" | "hover"` (D4), resolved once at the top of
`DrawnMark` into the label node and the `title`.

#### 3. Style gates

`styles/migration.test.ts`: `EXCEPTIONS` entries for each off-scale
literal, each reason citing the prototype selector (e.g.
`prototype app.css .ac-source padding`) as the existing entries do,
`AC5_FLOOR` raised, any file-local custom property in
`LOCAL_CUSTOM_PROPS`.

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:frontend --filter 'SourcesBlock|Mark|migration'` passes, then the whole lane
- [x] `mise run frontend:check` exits 0
- [x] `mise run check` exits 0

#### Manual Verification

- [x] None beyond review: the component is not yet reachable in the app

---

## Phase 4: Sources on the Set Page, and Their Baselines

### Overview

Compose `sources` blocks into a member's body, render them through
`SourcesBlock`, replace the literal-Sources e2e test, unmask 6a, add 6b
and 6c, and re-baseline every view that changes.

### Tests first (red)

- `member-body.test.ts`: a `sources` replacement becomes a
  `{ kind: "sources", block }` part between the markdown before and after
  it; a checklist and a sources replacement on one body both apply in
  order; a CRLF body whose sources replacement runs to a last line with
  no line ending gives the preceding markdown then the sources part and
  nothing after; a sources block holding a tier of unknown kind renders
  as its lines (D15); the unknown-kind fallback test keeps
  `{kind: "timeline"}`; a stale etag applies neither.
- `MemberBody.test.tsx` / `SetPage.test.tsx`:
  - a member whose page document carries a `sources` block renders one
    Sources heading, the structured entries between the sections before
    and after, and no literal entry text;
  - a page document for a set type other than topic research, carrying a
    `sources` block (as the test supplies it), renders through the same
    component.
- `frontend/e2e/set-page.spec.ts`: the `planning` set's `PLAN_WEB`
  finding gains, through `.finding({ body })`, a Sources section holding
  its existing `Planning survey — tier-2 — blog.example` entry, a
  `- [Retracted survey](https://b.example/) — tier-3 (retracted; also
  tier-1) — b.example` entry and two prose lines; the set-page tests
  that read `PLAN_WEB` assert nothing about its Sources text, so none
  changes. Rewrite `renders a member's Sources as a literal markdown
  list` as `renders a member's Sources as structured entries` — loaded
  at `PLAN_WEB`'s own URL, the second entry shows the tier, mark and
  `also` as separate elements, none holds `(`, `;` or `)`, the text
  `tier-3 (retracted; also tier-1)` appears nowhere, and no markdown list
  renders the section. Add `the unread lines open on request` — the two
  prose lines hidden, then shown in order after the summary is clicked.
  Add `a non-topic document's Sources stay a markdown list` — a
  codebase-research document written into `FIXTURE_META_DIR` and
  holding
  `- [T](https://a.example/) — tier-1 — venue` under `## Sources`; the
  test polls `/api/docs?type=codebase-research` until its `relPath` is
  listed, as `writeTopicSet` polls, views it at its library URL, asserts
  that text renders as a list item and no tier element, and removes the
  file in a `finally`, which is its only cleanup.
- `tests/resolved-styles/set-page-resolved-styles.spec.ts`: on
  `DECOMPOSITION_WEB`, tier-1/2/3 colour, background and pip; the red
  marks; the rejected tier's two halves; the summary's focus outline and
  the `pre`'s `white-space`; on
  `findings/06-which-hardware-trains-agent-models-fastest-web.md`, the
  empty state's dashed border.
- `tests/visual-regression/set-page.spec.ts`: 6a without `masks`; 6b
  `none-found` on `findings/06-which-hardware-trains-agent-models-fastest-web.md`;
  6c `unread-lines-expanded` on the 6a member with `arrange` opening the
  notice (D13); 8a `restoresRecoveryFinding: true` (D12). Remove
  `sourcesOnwards`.

### Changes Required

#### 1. Composition

**File**: `routes/library/set-page/member-body.ts`

```ts
export type BodyPart =
  | { kind: "markdown"; text: string }
  | { kind: "checklist"; block: PageChecklistBlock }
  | { kind: "sources"; block: KnownSourcesBlock };
```

`tolerance.ts` gains `knownSourcesBlockOf(block)`, beside the other
open-enumeration resolvers, returning a `KnownSourcesBlock` (every tier
narrowed to `PageTieredSource | PageRejectedTier`) or `null` when any
tier's kind is unknown (D15); `tolerance.test.ts` covers both.
`BodyPart`'s sources arm and `SourcesBlock` take `KnownSourcesBlock`, so
`SourceTierMarks` switches exhaustively with no default.
`ChecklistReplacement` becomes `RenderableReplacement`, holding a
`PageChecklistBlock | KnownSourcesBlock`. `appliedReplacementOf` admits
a block through `renderableBlockOf`, which dispatches on `block.kind`
(the checklist as today, a sources block through
`knownSourcesBlockOf`). `partsOf` builds each part with `partOf(block)`,
which switches on `block.kind` and returns the matching `BodyPart`
variant, so the union narrows without a cast.

#### 2. Rendering

**File**: `routes/library/set-page/MemberBody.tsx`

The two-way ternary (67-105) becomes a `switch (part.kind)` with
`ChecklistBlock`, `SourcesBlock` and `MarkdownRenderer` arms.

#### 3. Baselines

- `mise run test:e2e:visualiser:docker:update` regenerates 6a, adds
  6b/6c, and re-baselines 4a, 4b, 4c, 5 and any other view whose
  screenshot changes; review each diff before keeping it.
- The author accepts 6a, 6b and 6c (light and dark) against the export's
  views at the approved commit; record a dated line in the work item's
  Drafting Notes naming the views and the export commit.

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:frontend` passes
- [x] `mise run test:e2e:visualiser --filter 'set page'` passes
- [x] `mise run test:e2e:visualiser:docker` passes against the new baselines
- [x] `mise run check` exits 0
- [ ] `mise run` exits 0

#### Manual Verification

- [ ] 6a, 6b and 6c match the export's views, light and dark; the author
      has accepted each and the Drafting Notes line is written
- [x] Hovering a tier shows its meaning; the notice opens and closes by
      mouse and keyboard
- [x] A report and the synthesis show their Sources structured
- [x] A non-topic document's Sources are unchanged in the library view

---

## Testing Strategy

### Unit Tests

- `corpus`: the web-address rule.
- `research-views`: wording rows; every acceptance criterion about what
  the response holds (tiers, marks, `also`, rejected tiers, venue,
  metadata, duplicates, state table, unread lines, spans, CRLF, URL
  scheme, outline ordering).
- Wire: exact JSON of a sources block; `SPEC_EXAMPLE`.
- Frontend: contract key sets, boundary guard, `SourcesBlock`, `Mark`,
  composition.

### Integration Tests

- `api_topic_page.rs`: served spans against `/api/docs`, LF and CRLF,
  etag agreement.
- `frontend_contract.rs`: `Showcase`, `topicPage`, `untrustedTopicPage`.
- Playwright e2e: structured rendering at a member URL, the non-topic
  markdown case, the notice.
- Visual regression: 6a, 6b, 6c plus re-baselined views.

### Manual Testing Steps

1. Run the dev server on the fixture tree, open
   `llm-agent-planning/findings/01-…-web.md`: compare against view 6a.
2. Expand the notice: compare against 6c; check the two lines' exact text.
3. Open `findings/06-…-web.md`: compare against 6b.
4. Open the synthesis and a report: Sources are structured in place.
5. Tab to the notice's summary: focus ring shows; Enter toggles it.

## Performance Considerations

Every topic view request now reads and hashes every document body of
the set, one after another, and parses each for Sources; the parser is
linear in body length. That is N reads where `/api/docs` reads one, and
the open set view is refetched on every topic-research doc-changed event
(`use-doc-events.ts` invalidates the doc type's set prefix in 50ms
batches), so during a research run the cost recurs with each write. The
fixture sets have tens of members and a deep run reaches low hundreds;
the cost is linear and expected to be acceptable. The response also
carries every member's block although one member is shown; the server's
compression layer reduces the transfer. A cache, concurrent reads and
per-member replacements are out of scope; the manual measurement below
gives a baseline for deciding on them later.

Manual measurement (Phase 2): time the topic view request and record
its uncompressed and compressed size for a synthetic set of 150 members,
each with a ten-entry Sources section, and note the figures in the work
item's Drafting Notes.

## Migration Notes

None: no stored data changes. The set member API widens additively; a
renderer that does not know `sources` already falls back to the lines.

## References

- Work item: `meta/work/PP-1000-sources-rendering-in-the-visualiser.md`
- Research: `meta/research/codebase/2026-12-19-PP-1000-sources-rendering-in-the-visualiser.md`
- Design: `meta/prototypes/2026-12-10-224350-claude-design-prototype/prototype-full/src/view-research-set.jsx:113-116,477-583`,
  `prototype-full/src/app.css:2236-2292`,
  `prototype-full/src/view-research-renderings.jsx:35-39,81-87`
- Set page plan: `meta/plans/2026-12-17-PP-1001-topic-research-set-page.md`
  (DL102 tag shape, DL108 the 6a mask, boundary guard)
- Topic view plan: `meta/plans/2026-12-12-PP-1002-topic-view-for-topic-research-sets.md`
  (D64 inclusive spans, D81 `judged()`)
- Parser plan: `meta/plans/2026-11-24-PP-995-sources-parser-in-the-research-crate.md`
- ADR-0081: `meta/decisions/ADR-0081-a-sets-owning-context-presents-it-as-a-set-page-document.md`
- Spec: `meta/specs/2026-11-24-set-member-api.md`

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: A web address is a literal http or https prefix on the untrimmed input

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - parse the URL and accept any scheme a browser treats as navigable
  - trim and normalise the input before reading its scheme
- **Why**: member bodies are untrusted; a browser strips leading control
  characters, whitespace and tabs before reading a scheme, so only a
  literal prefix on the input as written leaves nothing to smuggle another
  scheme through. Making the type the only way to hold a source's URL
  means no presenter can serve another scheme.
- **Cost**: an address written with a leading space or a scheme-relative
  `//` form is served without a link.
- **Enforced at**: `cli/corpus/src/set/page.rs` — `const SCHEMES: [&'static str; 2] = ["http://", "https://"];`
- **Pinned by**: `cli/corpus/src/set/page.rs::tests::a_web_address_is_http_or_https`

### D2: A sources block carries the cited-source grammar field by field

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - a `sources` field on a document object, as the spec's old extension
    point proposed
  - booleans for retracted and withdrawn, with the frontend wording them
  - a served `state` field naming absent, declared empty or listed
- **Why**: a block in a member's replacements reuses the set page's
  line-replacement mechanism; marks keep every label served wording;
  `emptyState` and `unread` are set only when shown, so the renderer
  draws what is non-null. The rejected tier is discriminated as
  `rejected`, the parser's own term, because `unrecognised` is already
  served wording the boundary guard would refuse to see dispatched on.
- **Cost**: the named `retracted`, `withdrawn` and `also` slots widen the
  generic vocabulary with one grammar's states; a second adopter with
  other states widens the block again.
- **Enforced at**:
  - `cli/corpus/src/set/page.rs` — `pub struct Sources {`
  - `cli/visualiser/server/src/api/set_page_wire.rs` — `struct Sources {`
  - `cli/visualiser/frontend/src/api/types.ts` — `export interface PageSourcesBlock {`
- **Pinned by**:
  - `cli/visualiser/server/src/api/set_page_wire.rs::tests::a_member_body_writes_its_sources_replacement`
  - `cli/visualiser/server/src/api/set_page_wire.rs::tests::the_spec_example_serialises_as_written`
  - `cli/visualiser/frontend/src/api/testing/server-contract.test.ts::serves every known value of each open enumeration, and no other`

### D3: A tiered source is boxed inside its tier

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - `SourceTier::Tiered(TieredSource)` unboxed, as the plan sketched,
    with `clippy::large_enum_variant` allowed
- **Why**: a tiered source holds three marks and a list, over 250 bytes
  beside a rejected tier's 48, and the server's clippy lint refuses the
  difference; boxing follows the research crate's
  `Parsed(Box<Fields>)`.
- **Cost**: a presenter writes `SourceTier::Tiered(Box::new(…))`.
- **Enforced at**:
  - `cli/corpus/src/set/page.rs` — `Tiered(Box<TieredSource>),`
  - `cli/visualiser/server/src/api/set_page_wire.rs` — `Tiered(Box<TieredSource>),`
- **Pinned by**: `cli/visualiser/server/src/api/set_page_wire.rs::tests::a_member_body_writes_its_sources_replacement`

### D4: A member's body etag is served only with its replacements

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - serve the etag of every body the view read
  - stop reading bodies the presenter will not rewrite
- **Why**: the etag vouches for replacement line numbers; once every
  document's body is read, serving it for every member would engage the
  renderer's settle-and-hold path for members it never rewrites.
- **Cost**: a renderer cannot tell from the set page whether an
  unrewritten member's body has changed since the view was read.
- **Enforced at**: `cli/visualiser/server/src/api/set_page_wire.rs` — `let etag = if member.body.replacements.is_empty() {`
- **Pinned by**:
  - `cli/visualiser/server/src/api/set_page_wire.rs::tests::a_member_without_replacements_serves_no_etag`
  - `cli/visualiser/server/tests/api_topic_page.rs::a_member_without_replacements_serves_no_etag`

### D5: The topic presenter words every Sources label

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - serve booleans for retracted and withdrawn and let the frontend word
    them, as the work item suggested
  - word tiers with the grammar's own `Display`
- **Why**: the set member API's wording convention gives every label about
  a set's content to its owning context, and the boundary guard refuses a
  set-page module that writes one; matching on the tier keeps the shown
  label independent of the grammar's spelling.
- **Cost**: a tier added to the grammar needs a label and a meaning here.
- **Enforced at**:
  - `cli/research-views/src/wording.rs` — `pub const SOURCES_HEADING: &str = "Sources";`
  - `cli/research-views/src/wording.rs` — `pub const fn tier_label(tier: Tier) -> &'static str {`
- **Pinned by**: `cli/research-views/tests/wording.rs::every_label_reads_as_the_export_words_it`

### D6: A tier is an existing mark look, its meaning carried as the mark's detail

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - new tones drawn to the export's exact tier-2 border
  - a separate field for a tier's meaning
- **Why**: tier-1 `accent`/`filled`, tier-2 `strong`/`hollow` and tier-3
  `quiet`/`faded` are the export's looks bar tier-2's one-pixel border
  tone, left for the author's acceptance; `detail` already carries a
  mark's second part.
- **Cost**: tier-2's border is `--ac-stroke-strong`, not the export's
  `--ac-stroke`.
- **Enforced at**: `cli/research-views/src/topic_page.rs` — `Tier::Two => (Tone::Strong, Pip::Hollow),`
- **Pinned by**: `cli/research-views/tests/topic_page.rs::a_tier_is_served_as_marks`

### D7: Sources sections are parsed beside the topic reading

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - carry each member's Sources span in the topic reading, as the
    outline's round lines are
- **Why**: `research` stays unchanged; `MemberSources` is keyed by the same
  document paths the presenter asks bodies for, so its keys match the
  members' paths by construction.
- **Cost**: the page takes two inputs where it took one.
- **Enforced at**: `cli/research-views/src/member_sources.rs` — `pub struct MemberSources(BTreeMap<String, SourcesSection>);`
- **Pinned by**: `cli/research-views/tests/topic_page.rs::every_kind_of_topic_research_document_serves_its_sources`

### D8: An outline's checklist wins an overlap with its Sources, by a presenter-local rule

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - let a Sources section cut the checklist
  - move the no-overlap rule into `corpus::set::page`
- **Why**: the checklist is the outline's reason to be rewritten; a
  Sources section's lines outside it stay literal markdown. Only this
  presenter serves two block kinds, so the rule stays beside it until a
  second one does.
- **Cost**: a Sources section written among the rounds renders as
  markdown.
- **Enforced at**: `cli/research-views/src/topic_page.rs` — `fn without_overlaps(`
- **Pinned by**:
  - `cli/research-views/tests/topic_page.rs::an_outline_orders_its_checklist_and_sources`
  - `cli/research-views/src/topic_page.rs::tests::of_spans_sharing_one_line_the_earlier_candidate_is_kept`

### D9: A Sources heading inside a code fence is still a section

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - make Sources detection fence-aware
- **Why**: the parser is fence-unaware and `research` is not changed.
- **Cost**: a body quoting the grammar in a fence has the fence cut by a
  `sources` replacement.
- **Enforced at**: `cli/research-views/src/topic_page.rs` — `let span = section.span()?;`
- **Pinned by**: `cli/research-views/tests/topic_page.rs::a_sources_heading_inside_a_code_fence_is_still_a_section`

### D10: The topic presenter asks for the body of every document of the set

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - ask only for the recognised members whose kind carries Sources
  - keep asking for the outline alone and serve Sources from another
    route
- **Why**: every topic-research document, recognised or not and the
  manifest included, may list Sources; one list of document paths keys
  both the bodies asked for and the sections parsed.
- **Cost**: each topic view request reads, hashes and parses every body of
  the set, one after another, and is refetched on every doc-changed event
  of the type.
- **Enforced at**: `cli/research-views/src/topic_presenter.rs` — `documents_of(set)`
- **Pinned by**:
  - `cli/research-views/tests/topic_presenter.rs::the_presenter_asks_for_every_document_of_the_set`
  - `cli/visualiser/server/tests/api_topic_page.rs::the_sources_replace_the_lines_api_docs_serves`

### D11: The boundary guard bans the Sources wording the topic page serves

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - list the Sources labels in the guard by hand
- **Why**: the contract fixture's topic pages serve every Sources label,
  including an empty state and an unread-lines notice, so the guard reads
  them from what the server serves and a set-page module that writes one
  fails; the tier kinds `tiered` and `rejected` are no served wording, so
  dispatching on them passes.
- **Cost**: a Sources label the fixture does not serve, such as the
  two-line notice, is not banned.
- **Enforced at**:
  - `cli/visualiser/frontend/src/api/testing/library-addressing-boundary.ts` — `function sourcesLabelsOf(block: PageSourcesBlock): string[] {`
  - `cli/visualiser/server/tests/frontend_contract.rs` — `fn citing(document: &str, sources: &str) -> String {`
- **Pinned by**:
  - `cli/visualiser/frontend/src/api/testing/library-addressing-boundary.test.ts::reports a set-page module writing the sources empty state`
  - `cli/visualiser/frontend/src/api/testing/server-contract.test.ts::no untrusted source serves a link other than http or https`

### D12: A tier's meaning is the mark's hover text, beside a hidden copy

- **Decided in**: plan
- **Status**: active
- **Alternatives**: draw `detail` as the mark's split segment, as other
  marks do
- **Why**: the export shows a tier's meaning only on hover; a visually
  hidden sibling keeps it in reading order for screen readers.
- **Cost**: `Mark` gains a `detailShown` mode.
- **Enforced at**: `cli/visualiser/frontend/src/routes/library/set-page/Mark.tsx` — `export type DetailShown = "split" | "hover";`
- **Pinned by**: `Mark.test.tsx`, `SourcesBlock.test.tsx::SourcesBlock`

### D13: The frontend links a source title only for a web address

- **Decided in**: plan
- **Status**: active
- **Alternatives**: trust the server's `WebAddress` alone
- **Why**: defence in depth for untrusted member bodies; the predicate
  mirrors `WebAddress`'s rule and shares its test inputs.
- **Cost**: the rule is written in two languages.
- **Enforced at**: `cli/visualiser/frontend/src/api/types.ts` — `export function isWebAddress(url: string): boolean {`
- **Pinned by**: `isWebAddress` tests, `SourcesBlock.test.tsx::SourcesBlock`

### D14: The tier sources types are declared before their resolver

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: have `SourcesBlock` take `PageSourcesBlock` with a
  default arm
- **Why**: the component's tier switch can be exhaustive now; the
  wiring phase adds `knownSourcesBlockOf` beside these types.
- **Cost**: until the wiring phase, nothing produces them.
- **Enforced at**: `cli/visualiser/frontend/src/routes/library/set-page/tolerance.ts` — `export type KnownSourceTier = PageTieredSource | PageRejectedTier;`
- **Pinned by**: `SourcesBlock.test.tsx::SourcesBlock`

### D15: A source entry's 13.5px size is a named type-scale step

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: round to `--size-130` or `--size-140`
- **Why**: font-size literals are banned, and the scale's naming already
  admits half steps.
- **Cost**: one more token.
- **Enforced at**: `cli/visualiser/frontend/src/styles/tokens.ts` — `"size-135": "13.5px",`
- **Pinned by**: `styles/global.test.ts` (parity)

### D16: A sources block with a tier of unknown kind renders as its lines

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - drop only the entry whose tier is unknown
  - draw the unknown tier as plain text
- **Why**: falling the whole replacement back to the lines it replaces
  loses no content, as an unknown block already does, and lets the tier
  switch stay exhaustive.
- **Cost**: one unknown tier hides the structure of every other entry in
  that section.
- **Enforced at**:
  - `cli/visualiser/frontend/src/routes/library/set-page/tolerance.ts` — `return entries.every(isKnownSourceEntry) ? { ...block, entries } : null;`
  - `cli/visualiser/frontend/src/routes/library/set-page/member-body.ts` — `if (isSources(block)) return knownSourcesBlockOf(block);`
- **Pinned by**:
  - `cli/visualiser/frontend/src/routes/library/set-page/tolerance.test.ts::does not know a block with any tier of an unknown kind`
  - `cli/visualiser/frontend/src/routes/library/set-page/member-body.test.ts::keeps the lines of a sources block holding a tier of unknown kind`

### D17: A visual view restores the recovery finding only when it says so

- **Decided in**: plan
- **Status**: active
- **Alternatives**: restore the file around every view that arranges
  itself, as before
- **Why**: views 6b and 6c now arrange themselves without touching disk;
  tying the restore to `arrange` would rewrite the mutable finding for
  them.
- **Cost**: a view that changes a file on disk must also mark itself.
- **Enforced at**: `cli/visualiser/frontend/tests/visual-regression/set-page.spec.ts` — `restoresRecoveryFinding?: true;`
- **Pinned by**: `tests/visual-regression/set-page.spec.ts::view 8a document-removed`

### D18: View 6c frames the expanded unread lines once the scroll settles

- **Decided in**: plan
- **Status**: active
- **Alternatives**: capture 6c at the document's top, as 6a and 6b are
- **Why**: the notice sits at the end of a long finding, below the first
  screen, so a capture at the top would not show what the view is for.
  The notice is opened by a dispatched click and the nearest scrolling
  ancestor is scrolled by hand, because Playwright's own click and
  `scrollIntoView` also scroll the overflow-hidden app shell, shifting
  the top bar and sidebars off the capture.
- **Cost**: 6c's framing depends on the finding's length.
- **Enforced at**: `cli/visualiser/frontend/tests/visual-regression/set-page.spec.ts` — `async function openTheUnreadLines(page: Page): Promise<void> {`
- **Pinned by**: `tests/visual-regression/set-page.spec.ts::view 6c unread-lines-expanded`
