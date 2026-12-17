---
type: "plan"
id: "2026-12-17-PP-1001-topic-research-set-page"
title: "Topic-Research Set Page Implementation Plan"
date: "2026-12-17T09:48:53+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:PP-1001"
parent: "work-item:PP-1001"
derived_from: ["codebase-research:2026-12-17-PP-1001-topic-research-set-page"]
relates_to: ["design-gap:2026-12-11-current-app-vs-claude-design-prototype"]
tags: ["visualiser", "frontend", "server", "set-page", "topic-research", "design-gaps"]
revision: "8dc4db70cc0dc561860ee8cfb2c0d7dafcd08674"
repository: "accelerator"
last_updated: "2026-12-17T09:48:53+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Topic-Research Set Page Implementation Plan

## Overview

Build the visualiser's generic **set page renderer**: a page that renders a
set page document (ADR-0081) served at
`GET /api/sets/{type}/{setId}/views/{name}`, with persistent set navigation
beside one open member at that member's URL. Topic research's `topic` view
(PP-1002) is its first document. The renderer replaces `LibraryDocView` for
every doc type whose set declaration presents as `set-page`, derives
nothing, and names no doc type, research status or research label.

Alongside the renderer, close every gap in
`meta/research/design-gaps/2026-12-11-current-app-vs-claude-design-prototype.md`
except the Sources gaps (PP-1000): the blended lifecycle chip and a declared
`statusRamp`, status on the landing card and in search results, breadcrumb
truncation, the tab title, the sidebar zero count, the "Document deleted"
toast, one link system and its design-system demo, the set page's mark
tokens and scrolling. Twelve visual-regression views, each in light and
dark, pin the result against the approved export
`meta/prototypes/2026-12-10-224350-claude-design-prototype/`.

## Current State Analysis

Every blocker (PP-994, PP-996, PP-998, PP-999, PP-1002) is done, so the
server already serves everything the renderer reads:

- `GET /api/sets/{type}/{setId}` returns `{ set, root, members }` with
  `set.views` (`cli/visualiser/server/src/api/sets.rs:127-165`).
- `GET /api/sets/{type}/{setId}/views/topic` returns the topic page with
  every label worded (`cli/research-views/src/topic_page.rs`,
  `cli/research-views/src/wording.rs`); the wire form has every key present
  (`cli/visualiser/server/src/api/set_page_wire.rs`).
- The frontend has the document's types (`frontend/src/api/types.ts:215-400`)
  and a contract fixture holding `topicPage`, `untrustedTopicPage` and
  `everyElement` (`frontend/src/api/testing/server-contract.json`), used today
  only by `server-contract.test.ts`.

What the frontend lacks:

- no view fetcher, query key, hook or component; nothing reads
  `presentation`. `LibraryDocLayout.tsx:5-8` renders `<Outlet/>` (member) or
  `LibraryDocView` (set URL); `setMemberRoute` renders `LibraryDocView`
  (`router.ts:118-128`).
- `useActiveDocRelPath` (`api/use-active-doc-relpath.ts`) resolves the
  root on a set URL, so on a set page opened at its default member the
  external-edit toast would watch the manifest instead of the member read.
- A content 404 becomes "Document not found"; the shared toast doubles as
  the deletion toast with "External edit detected … deleted while you were
  looking at it." (`api/use-external-edit-toast.ts`).

Design-gap state (verified against this branch):

- `Chip.module.css:59-83` paints the raw `--ac-lifecycle-*` colour; the
  tokens live in three hand-mirrored blocks of `styles/global.css`
  (:158-166, :432-439, :510-515) and in `styles/tokens.ts`;
  `styles/lifecycle-chip.test.ts` gates the raw fills.
- `api/status-variant.ts:75-100` holds `CHIP_SCALE` (a per-type map) and
  `LIFECYCLE_TO_VARIANT` (research status names). No `statusRamp` exists in
  `cli/corpus/src/set.rs:21-52`, `cli/research-declarations/src/topic.rs`,
  `cli/visualiser/server/src/doc_type_view.rs:37-70` or `types.ts:126-133`.
  The collection table and filter facets already route the doc type into
  `chipVariantFor` (`LibraryTypeView.tsx:117`, `FilterPill.tsx:167-172`).
- Landing card `latest` is `{title, slug, modifiedAt}`
  (`indexer/aggregates.rs:31-48`, `api/library.rs:45-59`, `types.ts:673-677`);
  search rows carry no status (`api/search.rs:29-39`, `fetch.ts:272-300`).
- Breadcrumb content is already set-aware (`Library › type › setId ›
  member path`, set id a link); `Breadcrumbs.module.css` has no
  truncation, 12px text and a `›` text separator.
- `index.html:6` titles the tab "Accelerator Visualiser"; nothing sets
  `document.title`.
- `Sidebar.tsx:112-114` omits a zero count.
- No `a:hover` reset and no shared link class; `FrontmatterTable.module.css`
  recolours links on hover; `MarkdownRenderer` has no `a` override; the dev
  page has one "Link" demo (`DevDesignSystem.tsx:842-850`).
- `RootLayout.module.css` `.main { overflow-y: scroll }`.

Two places where the gap document is out of date, so this plan follows the
code and the served document: "Unplaced documents" with four reasons is now
"Unrecognised documents" with six (PP-1002); member routes and set-aware
crumbs already exist (PP-998).

## Desired End State

- A topic-research library entry opens the set page at the set's URL on the
  document's `defaultMember`; every member URL shows that member beside the
  set navigation; an unknown member path shows "No document at this path".
- The page renders the whole set page document vocabulary, follows every
  tolerance rule, applies line replacements (the outline's checklist), and
  updates live: navigation and marks from the re-requested view, the open
  body with its place kept, the removed state and the "Document deleted"
  toast on deletion.
- A set-page type with no view lists its members plainly; an `entry-point`
  type keeps `LibraryDocView`.
- Every in-scope design gap is closed (see the mapping table below).
- `mise run` (the bare default task) exits 0; twelve light and twelve dark
  baselines exist under
  `frontend/tests/visual-regression/__screenshots__/set-page.spec.ts-snapshots/`,
  and the author's acceptance is recorded in the work item.

### Key Discoveries

- Nesting the view query under `["set", type, setId]` makes the existing
  `setPrefix(docType)` invalidation in `api/use-doc-events.ts:89-117`
  refetch the view on every change event of the set's doc type — live
  derived state needs no new SSE wiring.
- SSE events carry a project-relative `path` and no set identity
  (`change_broadcast.rs:105-171`); a member's project path is
  `set.directory + "/" + setRelativePath`.
- `fetchDocContent` returns the `ETag` header quoted; `body.etag` is
  unquoted (spec "Set views", body etag rule).
- The set-agnostic guard (`api/testing/library-addressing-boundary.ts`) is a
  substring check over an opt-in filename list duplicated in its test; it
  catches doc-type names only.
- `frontend/src/test/doc-types.ts` declares the `notes` test set as
  `set-page`, so `LibraryDocView.test.tsx`'s set-member tests would start
  routing to the set page once dispatch lands.
- The existing `prompt-caching-economics` fixture set
  (`server/tests/fixtures/meta/research/topics/`) is named by
  `e2e/set-member-routes.spec.ts`, `e2e/library-links.spec.ts`,
  `tests/lib/detail-route-slugs.ts`, `LibraryTypeView.test.tsx` and
  `server/src/indexer.rs`.

## Settled Decisions

From the work item's "Design decisions" (not re-opened here):

- With no brief under a set-level error, the document area shows the error
  banner alone. The reader's place on an external edit is kept by content,
  not scroll offset. The deletion toast still appears beside the removed
  state. The reopened mark shows beside the status.
- A set member shows no aside (Related artifacts, File, Cluster). The
  lifecycle cluster page and the existing document not-found state stay.
- A set declaration declares its `statusRamp`; `/api/types` carries it; the
  lifecycle chip reads it; no per-type scale map remains in the frontend.
- The deletion toast reads "Document deleted" app-wide.
- The sidebar shows a zero count. The tab title is
  "Accelerator · Visualiser", set on every route change.
- Each of the twelve views has a light and a dark baseline.

Decisions made while planning (structural or mechanical):

- **D1 — the ramp is the ordered list of statuses.** `statusRamp` is
  `string[] | null`: the statuses in ramp order. A status's position
  (1-based) picks chip variant `lifecycle-stage-N`; a status off the ramp,
  or a position beyond 5, is `neutral`. This is what lets the frontend drop
  `LIFECYCLE_TO_VARIANT` and name no research status. The prototype's
  `statusRamp: "lifecycle"` plus a frontend status list would keep research
  statuses in frontend code.
- **D2 — chip variants are named by stage**, `lifecycle-stage-1` to
  `lifecycle-stage-5`, replacing `lifecycle-briefed` … `lifecycle-complete`.
  The document's `stage-N` mark tones map onto the same variants. The
  `--ac-lifecycle-<status>` CSS tokens keep their names, because the token
  layer already matches the prototype's.
- **D3 — the collection table keeps its raw `Chip`.** It already shows the
  ramp; moving it onto `StatusBadge` would sentence-case every type's
  status column, a change the gap does not ask for.
- **D4 — only a listed document's search row carries a status.** A set
  member's row carries `status: null`. The prototype searches manifests
  only, and a member's `status` uses a different vocabulary from its set's
  ramp.
- **D5 — the landing card and search row render a `StatusBadge` only when
  the type declares a ramp and the status is non-null.** Every other card
  and row is unchanged.
- **D6 — mark tokens are named by tone, not by research:**
  `--ac-mark-{green,amber,red}` with `-bg` and `-bd` variants, in all three
  theme blocks and `tokens.ts`, values from prototype `app.css:2020-2033`.
- **D7 — the renderer lives in one directory,**
  `frontend/src/routes/library/set-page/`, and the boundary guard treats
  every module under it as set-agnostic (a directory rule replaces adding
  each filename to the duplicated opt-in list). The guard also gains a
  rule banning, as quoted string literals, every status in the contract
  fixture's declared `statusRamp`s and every label text in its
  `topicPage` and `untrustedTopicPage`.
- **D8 — generic accessible names.** The navigation is
  `nav[aria-label="Set navigation"]`, and a nested child list is labelled by
  its parent entry (`aria-labelledby`), instead of the prototype's research
  wording "Research set" and "Level notes".
- **D9 — the set page member header has no Open-in-editor or Copy-path
  buttons**, matching the export (the aside's removal is settled; the
  header actions follow the same design).
- **D10 — the open member on the set URL is the view's `defaultMember`**,
  and the URL stays the set's own (no redirect), as export views 1, 4a, 5
  and 9 show. `useActiveDocRelPath` resolves that member, so external-edit
  and deletion toasts watch the member being read.
- **D11 — a malformed-frontmatter member renders its file raw in a
  `<pre>`** (export view 7), keyed off the set response's
  `frontmatterState`, which is generic.
- **D12 — toasts gain a `warn` kind**, used by the deletion toast (export
  view 8a).
- **D13 — fixtures.** End-to-end scenarios that mutate or need bespoke sets
  write them at runtime through a typed builder and remove them in
  `finally`. Visual-regression sets are committed static fixtures that
  mirror the prototype's `data-research-sets.jsx`, under the prototype's
  ids, except view 2's: `prompt-caching-economics` is taken by an existing
  fixture, so view 2's outlined set is `prompt-caching-economics-outlined`.
  The `llm-agent-planning` variants for views 4c, 5, 7 and 9 are separate
  sets suffixed `-complete`, `-reopened`, `-unrecognised` and
  `-set-error`.

## Design Gap Mapping

| Gap (2026-12-11 analysis) | Closed by |
|---|---|
| Token: lifecycle chip blend (fill/edge mix tokens) | Phase 1 |
| Token: set-page mark colours (`--rs-*`, here `--ac-mark-*`) | Phase 5 |
| Token: source tier tokens | PP-1000 (out of scope) |
| Component: StatusBadge reach, `statusRamp` declaration | Phase 1 (declaration, collection table, facets, document headers); Phase 6 (set header and member marks via `stage-N` tones) |
| Component: landing card status | Phase 2 |
| Component: search result status | Phase 2 |
| Component: breadcrumb truncation, 13px, chevron | Phase 3 |
| Component: link system (`a:hover` reset, shared link class) | Phase 4 |
| Component: design-system Links demo | Phase 4 |
| Component: sidebar zero count | Phase 3 |
| Screen: dispatch by set declaration | Phase 6 |
| Screen: member routes, collection rows → set | Already closed (PP-998) |
| Screen: tab title on every route change | Phase 3 |
| Screen: set page scrolling | Phase 6 |
| Net-new: Set Navigation | Phase 6 |
| Net-new: Set Header | Phase 6 |
| Net-new: Findings Navigation | Phases 5 and 6 |
| Net-new: Level-Note List | Phases 5 and 6 |
| Net-new: Report Marks | Phases 5 and 6 |
| Net-new: Outline View | Phase 7 |
| Net-new: Set State Panels (not-found, set-level error) | Phase 6 |
| Net-new: Set State Panels (removed, "Document deleted" toast) | Phase 3 (toast), Phase 8 (removed state) |
| Net-new: Unplaced (now Unrecognised) Document View | Phase 6 |
| Net-new: Sources | PP-1000 (out of scope) |
| Net-new: renderings index and `?state=` tooling | Not built: acceptance reference only (Phase 10) |
| Removed: document aside on set members | Phase 6 (dropped on the set page) |
| Removed: lifecycle cluster page | Kept (settled) |
| Removed: document not-found state | Kept (settled); the set page's member not-found sits beside it (Phase 6) |

## What We're NOT Doing

- Sources rendering, its tier tokens, and views 6b and 6c (PP-1000).
  View 6a's Sources region is masked.
- Drift recorded only in the 2026-09-10 analysis (kanban lanes, templates
  gallery, token naming).
- The prototype's renderings index (`#/design/topic-research`), the
  `?state=` query, design crumbs, rendering tab titles and the pinned demo
  toast.
- Any derivation in the renderer: placement, staleness, reopened, default
  member, depth, wording. All of it is PP-1002's.
- Per-route tab titles for sets or members.
- Removing the lifecycle cluster page or the document not-found state.
- PP-998's handed-on follow-ups (terminal error on body refetch, duplicated
  `isVanished`/`isMissingDocument`).
- Finding states from PP-923, and focus-area identifiers from PP-997.

## Implementation Approach

Shell-wide gaps land first as small, independently mergeable phases; the
renderer then grows from primitives (pure components over the document
vocabulary, tested with supplied documents) to the page (routing, data,
layout, states), then line replacements and live change, and finally the
end-to-end and visual verification that runs topic research's real view
through the real server.

Every phase is written red-green-refactor: each listed test is written
first and seen to fail, then the minimum code makes it pass, then the code
is refactored under the tests. Criteria whose Given names a document are
verified with a supplied set page document (Vitest); criteria whose Given
names files or frontmatter are verified end to end (Playwright against the
real server).

### Phase dependencies and parallelism

```
Phase 1 ──┬── Phase 2 ─────────────────────────────┐
          └── Phase 5 ── Phase 6 ──┬── Phase 7 ──┐  │
Phase 3 ───────────────────────────│─────────────┼──┼── Phase 9 ── Phase 10
Phase 4 ───────────────────────────└── Phase 8 ──┘  │
```

- **Independent from the start:** Phases 1, 3 and 4. They touch disjoint
  files and can run in parallel workspaces.
- **After Phase 1:** Phases 2 and 5, in parallel with each other (and with
  3 and 4 if those are still running).
- **After Phase 5:** Phase 6.
- **After Phase 6:** Phases 7 and 8, in parallel. Both touch the member
  view (`MemberView.tsx`); Phase 7 changes how its body is composed and
  Phase 8 how it reacts to loss and change, so expect a small merge in that
  file.
- **Phase 9** needs Phases 3, 7 and 8. **Phase 10** needs every other
  phase, because its baselines capture the shell chrome, links and chips.

---

## Phase 1: Declared Lifecycle Status Ramp and Blended Chip

### Overview

Declare a set type's status ramp in its set declaration, serve it on
`/api/types`, and colour the lifecycle chip from it with the prototype's
oklab blend. Removes `CHIP_SCALE` and `LIFECYCLE_TO_VARIANT`.

### Changes Required

#### 1. Rust declaration and wire

**File**: `cli/corpus/src/set.rs`
**Changes**: add a `StatusRamp` value and a `status_ramp` field.

```rust
#[derive(Debug)]
pub struct SetDeclaration {
    pub shape: SetShape,
    pub presentation: Presentation,
    pub status_ramp: Option<StatusRamp>,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct StatusRamp(&'static [&'static str]);

impl StatusRamp {
    #[must_use]
    pub const fn of(statuses: &'static [&'static str]) -> Self {
        Self(statuses)
    }

    #[must_use]
    pub const fn statuses(self) -> &'static [&'static str] {
        self.0
    }
}
```

Every other `SetDeclaration` literal (design inventories in
`cli/design-declarations/src/inventory.rs`, and test stand-ins in
`corpus/src/doc_type.rs`, `corpus/src/resolve.rs`,
`research/tests/topic_set_shape.rs` and elsewhere — `rg "SetDeclaration \{"`
lists them) gains `status_ramp: None`. `SetMatcher` exposes
`status_ramp()`.

**File**: `cli/research-declarations/src/topic.rs`
**Changes**: `status_ramp: Some(StatusRamp::of(&["briefed", "outlined",
"researching", "synthesised", "complete"]))`.

**File**: `cli/research/src/topic/lifecycle.rs` (tests)
**Changes**: a test that `research_declarations::topic::SET.status_ramp`'s
statuses equal `SetStatus::ALL` names in order, so the ramp cannot drift
from the domain.

**File**: `cli/visualiser/server/src/doc_type_view.rs`
**Changes**: `SetView` gains `status_ramp: Option<Vec<&'static str>>`
(serialised `statusRamp`, `null` when absent).

**File**: `cli/visualiser/frontend/src/api/testing/server-contract.json`
**Changes**: regenerate with `ACCELERATOR_REFRESH_FRONTEND_CONTRACT=1`.

Public API snapshots for `corpus` change: `mise run public-api:update`.

#### 2. Frontend ramp reading

**File**: `cli/visualiser/frontend/src/api/types.ts`
**Changes**: `DocTypeSet` gains `statusRamp: string[] | null`.

**File**: `cli/visualiser/frontend/src/api/status-variant.ts`
**Changes**: replace `LIFECYCLE_TO_VARIANT`, `lifecycleToVariant`,
`CHIP_SCALE` and `chipVariantFor(type, status)` with:

```ts
const LIFECYCLE_STAGE_VARIANTS = [
  "lifecycle-stage-1",
  "lifecycle-stage-2",
  "lifecycle-stage-3",
  "lifecycle-stage-4",
  "lifecycle-stage-5",
] as const satisfies readonly ChipVariant[];

export function lifecycleStageVariant(stage: number): ChipVariant {
  return LIFECYCLE_STAGE_VARIANTS[stage - 1] ?? "neutral";
}

export function statusChipVariant(
  statusRamp: readonly string[] | null,
  status: unknown,
): ChipVariant {
  if (statusRamp === null) return statusToVariant(status);
  const stage =
    statusRamp.findIndex((step) => normaliseValue(step) === normaliseValue(status)) + 1;
  return stage === 0 ? "neutral" : lifecycleStageVariant(stage);
}
```

**File**: `cli/visualiser/frontend/src/api/use-status-ramp.ts` (new)
**Changes**: `useStatusRamp(type): readonly string[] | null`, reading
`useSetDeclarations()`; `null` while pending or unreadable.

**Files**: `routes/library/LibraryTypeView.tsx`,
`routes/library/LibraryDocView.tsx`
**Changes**: call `statusChipVariant(useStatusRamp(type), value)` where they
call `chipVariantFor` today.

**File**: `cli/visualiser/frontend/src/components/StatusBadge/StatusBadge.tsx`
**Changes**: accept an optional `statusRamp`; when given, the variant is
`statusChipVariant(statusRamp, value)`.

**File**: `cli/visualiser/frontend/src/test/doc-types.ts`
**Changes**: test declarations gain `statusRamp: null`; add a
`declareSetWithRamp` helper for ramp tests using a test-only status list.

#### 3. Blended chip

**File**: `cli/visualiser/frontend/src/components/Chip/Chip.tsx`,
`Chip.module.css`
**Changes**: rename the five variants (D2) and blend:

```css
.chip[data-variant='lifecycle-stage-1'] {
  color: var(--ac-lifecycle-fg);
  background: color-mix(in oklab, var(--ac-lifecycle-briefed) var(--ac-lifecycle-fill-mix), var(--ac-bg-raised));
  border-color: color-mix(in oklab, var(--ac-lifecycle-briefed) var(--ac-lifecycle-edge-mix), var(--ac-lifecycle-fg));
}
```

and likewise for stages 2–5 over `outlined`, `researching`, `synthesised`,
`complete`.

**File**: `cli/visualiser/frontend/src/styles/global.css`, `styles/tokens.ts`
**Changes**: `--ac-lifecycle-fill-mix: 32%` / `--ac-lifecycle-edge-mix: 90%`
(light); `36%` / `74%` in the `[data-theme="dark"]` block and the
prefers-color-scheme mirror.

**File**: `cli/visualiser/frontend/src/styles/contrast.ts`
**Changes**: an `oklabMix(stage, percent, base)` resolver and
`oklabLightness(hex)`, so the gate can resolve the blended colour.

### Tests first (red)

- `cli/corpus`: a `SetMatcher` built from a declaration with a ramp
  exposes it; one without reports `None`.
- `cli/research`: the declared ramp equals `SetStatus::ALL` in order.
- `cli/visualiser/server`: `GET /api/types` gives topic research
  `statusRamp: ["briefed", …, "complete"]` and design inventories
  `statusRamp: null` (extend the existing types API test);
  `frontend_contract.rs` fails until the fixture is refreshed.
- `status-variant.test.ts`: `statusChipVariant(["a","b","c"], "b")` is
  `lifecycle-stage-2`; an off-ramp status is `neutral`; a sixth position is
  `neutral`; `null` ramp falls back to the semantic lexicon (`done` →
  `green`); casing and separators normalise. Remove the drift-fixture test
  against `LIFECYCLE_TO_VARIANT`.
- `StatusBadge.test.tsx`: with a ramp the badge takes the stage variant;
  without, unchanged.
- `LibraryTypeView.test.tsx` / `FilterPill` tests: a type declared with a
  test ramp colours its status column and facets by stage; a type with no
  ramp keeps the semantic colours.
- `LibraryDocView.test.tsx`: the header chip of a ramp type takes the stage
  variant.
- `lifecycle-chip.test.ts`: rewrite the gate around the blended background:
  for each theme and stage, text contrast of `--ac-lifecycle-fg` on the
  blend is at least 4.5:1; light blends' oklab lightness steps down from
  ≈0.979 (stage 1) to ≈0.912 (stage 5) and is strictly monotonic; dark
  blends are strictly monotonic in the opposite direction.
- `Chip.test.tsx`: the five `lifecycle-stage-N` variants render with
  `data-variant`; `global.test.ts` asserts the two mix tokens exist in all
  three blocks with their values.

### Success Criteria

#### Automated Verification

- [ ] `mise run test:unit:cli --filter 'test(status_ramp) | test(ramp)'` passes
- [ ] `mise run test:unit:visualiser` and `mise run test:integration:visualiser` pass
- [ ] `mise run test:unit:frontend` passes
- [ ] `mise run public-api:check` passes after `public-api:update`
- [ ] `mise run check` exits 0
- [ ] `rg -n "CHIP_SCALE|LIFECYCLE_TO_VARIANT|lifecycle-briefed'" cli/visualiser/frontend/src` finds nothing

#### Manual Verification

- [ ] A topic-research collection table and its status filter show the
      blended teal ramp, light and dark, matching the export's chips.
- [ ] Other doc types' status chips are unchanged.

---

## Phase 2: Status on the Library Landing Card and in Search Results

**Depends on Phase 1.** Can run in parallel with Phases 3, 4 and 5.

### Overview

Carry the latest document's status on the landing card and each listed
search result's status, and show the ramp chip for types that declare a
ramp.

### Changes Required

#### 1. Server

**File**: `cli/visualiser/server/src/indexer/aggregates.rs`
**Changes**: `LatestPreview` gains `status: Option<String>`, read from the
entry's frontmatter `status` (the same field the status facet reads,
`aggregates.rs:62-70`).

**File**: `cli/visualiser/server/src/api/library.rs`
**Changes**: `LatestPreviewWire` gains `status: Option<String>`.

**File**: `cli/visualiser/server/src/api/search.rs`
**Changes**: `SearchResultRow` gains `status: Option<String>`; `project`
fills it from the entry's frontmatter `status` when `!entry.is_member()`,
otherwise `None` (D4).

#### 2. Frontend

**File**: `cli/visualiser/frontend/src/api/types.ts`, `api/fetch.ts`
**Changes**: `LatestPreview.status: string | null`; `SearchResult.status:
string | null`, normalised to `null` when an older server omits it.

**File**: `cli/visualiser/frontend/src/routes/library/LibraryOverviewHub.tsx`
**Changes**: `HubCard` renders
`<StatusBadge value={latest.status} statusRamp={ramp} />` under the
"latest ·" line when `useStatusRamp(docType.id)` is non-null and
`latest.status` is non-null (D5).

**File**: `cli/visualiser/frontend/src/components/Sidebar/SearchResultsPanel.tsx`
**Changes**: the same rule beneath each row's sub-line.

### Tests first (red)

- Server unit: `LatestPreview::from_entry` carries a root's `status`, and
  `None` when absent.
- Server integration: `/api/library` gives topic research's `latest.status`
  from its manifest; `/api/search` gives a manifest row its status and a
  finding row `status: null`.
- `fetch.test.ts`: a search row without `status` normalises to `null`.
- `LibraryOverviewHub.test.tsx`: a ramp type's card shows the stage chip
  with the sentence-cased status; a non-ramp type's card shows no chip even
  with a status; a ramp type with `latest.status: null` shows none.
- `SearchResultsPanel.test.tsx`: the same three cases for rows.

### Success Criteria

#### Automated Verification

- [ ] `mise run test:unit:visualiser` and `mise run test:integration:visualiser` pass
- [ ] `mise run test:unit:frontend --filter 'LibraryOverviewHub|SearchResultsPanel|fetch'` passes
- [ ] `mise run check` exits 0

#### Manual Verification

- [ ] The library landing shows a ramp chip on the Topic research card
      only; sidebar search for a set title shows its chip on the manifest
      row only.

---

## Phase 3: Shell Chrome — Breadcrumbs, Tab Title, Zero Count, Deletion Toast

**Independent.** Can run in parallel with Phases 1, 2, 4 and 5.

### Overview

Four small shell gaps that every page shares.

### Changes Required

#### 1. Breadcrumb truncation

**File**: `cli/visualiser/frontend/src/components/Breadcrumbs/Breadcrumbs.tsx`,
`Breadcrumbs.module.css`
**Changes**: each crumb carries `title={crumb}`; the separator becomes the
chevron icon (`Icon name="chevron-right" size={12}`, `aria-hidden`); 13px
text; truncation per prototype `app.css:155-165`:

```css
.breadcrumbs { min-width: 0; overflow: hidden; }
.list { min-width: 0; overflow: hidden; white-space: nowrap; font-size: 13px; }
.crumb { flex: 0 1 auto; min-width: 2.5em; max-width: 240px; overflow: hidden; }
.crumb:last-child { flex-shrink: 100; max-width: none; }
.link, .current { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.sep { flex: none; }
```

**File**: `cli/visualiser/frontend/src/components/Topbar/Topbar.module.css`,
`Topbar.tsx`
**Changes**: the brand, divider, origin pill, SSE indicator and toggle
group take `flex: none`; the breadcrumb slot takes `min-width: 0`.

#### 2. Tab title

**File**: `cli/visualiser/frontend/index.html`
**Changes**: `<title>Accelerator · Visualiser</title>`.

**File**: `cli/visualiser/frontend/src/components/RootLayout/use-tab-title.ts` (new), `RootLayout.tsx`
**Changes**: `useTabTitle()` subscribes to the router's resolved location
and sets `document.title = APP_TAB_TITLE` on every change.

#### 3. Sidebar zero count

**File**: `cli/visualiser/frontend/src/components/Sidebar/Sidebar.tsx`
**Changes**: render the count whenever `dt.count` is a number, including 0.

#### 4. "Document deleted" toast, app-wide

**File**: `cli/visualiser/frontend/src/api/use-toast.ts`,
`components/Toaster/*`
**Changes**: `ToastKind` gains `"warn"`, styled with a `--ac-warn` left
rule and icon colour (prototype `app.css:1398-1401`), announced politely.

**File**: `cli/visualiser/frontend/src/api/use-external-edit-toast.ts`
**Changes**: a `deleted` event for the active document raises
`{ heading: "Document deleted", message: "`<path>` was deleted from disk.",
kind: "warn" }`; `created` and `edited` keep "External edit detected".

```ts
export const DOCUMENT_DELETED_HEADING = "Document deleted";

export function documentDeletedMessage(relPath: string): string {
  return `\`${relPath}\` was deleted from disk.`;
}
```

### Tests first (red)

- `Breadcrumbs.test.tsx`: every crumb has a `title` equal to its text;
  separators are the chevron icon and hidden from assistive tech.
- A Playwright check in `e2e/navigation.spec.ts`: at a 900px viewport, a
  member URL with a 70-character path keeps the theme toggle inside the
  viewport and the last crumb's `scrollWidth > clientWidth`.
- `RootLayout.test.tsx`: after navigating between two routes,
  `document.title` is "Accelerator · Visualiser"; a test that sets another
  title before navigating sees it restored.
- `Sidebar.test.tsx`: flip the existing zero-count test — a type with
  `count: 0` shows `0`.
- `use-external-edit-toast.test.tsx` and `RootLayout.externalEdit.test.tsx`:
  a `deleted` event on the active document raises "Document deleted" with
  "`<path>` was deleted from disk." and kind `warn`; an `edited` event still
  raises "External edit detected".
- `Toaster.test.tsx`: a `warn` toast renders with `data-kind="warn"` in the
  polite region.

### Success Criteria

#### Automated Verification

- [ ] `mise run test:unit:frontend --filter 'Breadcrumbs|RootLayout|Sidebar|external-edit|Toaster'` passes
- [ ] `mise run test:e2e:visualiser --filter navigation` passes
- [ ] `mise run check` exits 0

#### Manual Verification

- [ ] On a narrow window a long member URL truncates crumbs with
      ellipses, last crumb first, and the controls never leave the top bar.
- [ ] The browser tab reads "Accelerator · Visualiser" on every route.

---

## Phase 4: One Link System and the Design-System Links Demo

**Independent.** Can run in parallel with Phases 1, 2, 3 and 5.

### Overview

Cancel hover underlines globally, add a shared inline-link look, and bring
wikilinks, frontmatter links and the remaining underlining links onto it.

### Changes Required

**File**: `cli/visualiser/frontend/src/styles/links.global.css` (new,
imported where `wiki-links.global.css` is)
**Changes**: the reset and the inline link class (prototype
`app.css:964-985`):

```css
a:hover { text-decoration: none; }
.ac-link, .wiki-link {
  color: var(--ac-accent);
  text-decoration: none;
  border-bottom: 1px dashed currentColor;
  border-radius: 2px;
  transition: background 120ms ease;
}
.ac-link:hover, .wiki-link:hover { background: var(--ac-accent-faint); }
.ac-link:focus-visible, .wiki-link:focus-visible {
  outline: 2px solid var(--ac-accent);
  outline-offset: 2px;
}
@media (prefers-reduced-motion: reduce) {
  .ac-link, .wiki-link { transition: none; }
}
```

**File**: `components/MarkdownRenderer/wiki-link-plugin.ts`
**Changes**: a resolved wikilink's `hProperties.className` includes
`wiki-link`.

**File**: `components/FrontmatterTable/FrontmatterTable.module.css`,
`FrontmatterTable.tsx`
**Changes**: value links take `ac-link`; drop the `--ac-accent-2` hover
recolour.

**Files**: `lifecycle/LifecycleClusterView.module.css`,
`DevDesignSystem/DevDesignSystem.module.css`
**Changes**: remove the hover underlines.

**File**: `components/DevDesignSystem/DevDesignSystem.tsx`
**Changes**: "Link" becomes "Links": an inline link (`ac-link`), a
wikilink, the ds-link button, a row link ("Row link" / "whole row is the
target · hover surface"), a command link ("‹ Command link") and the
caption "No link is underlined on hover." (prototype `view-dev.jsx:591-610`).

### Tests first (red)

- `wiki-link-plugin.test.ts`: a resolved wikilink carries `wiki-link`.
- `FrontmatterTable.test.tsx`: a value link carries `ac-link`.
- `global.test.ts` (or a new `links.global.test.ts` reading the CSS): `a:hover`
  sets `text-decoration: none`; no `*.module.css` declares
  `text-decoration: underline` under `:hover`.
- `DevDesignSystem.test.tsx`: a "Links" heading, the inline, row and command
  links and the caption exist; update the `[data-btn]` count.
- `e2e/dev-design-system.spec.ts`: hovering the inline link gives a
  computed `text-decoration-line` of `none` and an `accent-faint`
  background.

### Success Criteria

#### Automated Verification

- [ ] `mise run test:unit:frontend --filter 'wiki-link|FrontmatterTable|DevDesignSystem|global'` passes
- [ ] `mise run test:e2e:visualiser --filter dev-design-system` passes
- [ ] `mise run check` exits 0

#### Manual Verification

- [ ] No link anywhere underlines on hover; wikilinks and frontmatter links
      share the dashed look, tint and focus ring.

---

## Phase 5: Set Page Document Primitives

**Depends on Phase 1** (for `lifecycleStageVariant`). Can run in parallel
with Phases 2, 3 and 4.

### Overview

Pure components for the set page document's vocabulary, each following
the spec's Tolerance convention, tested with supplied documents. Nothing is
routed yet.

### Changes Required

#### 1. Tolerance

**File**: `cli/visualiser/frontend/src/routes/library/set-page/tolerance.ts` (new)

```ts
export function markToneOf(tone: unknown): KnownMarkTone;
export function noticeToneOf(tone: unknown): KnownNoticeTone;
export function pipOf(pip: unknown): KnownPip | null;
export function tokenStyleOf(style: unknown): KnownTokenStyle | "plain";
export function revealOf(reveal: unknown): "while-open" | "always";
export function spansOf(text: unknown): ReadableSpan[];
export function sectionContentOf(section: PageSection): SectionContent;
```

`spansOf` reads a bare string span as plain text, an object span as its
`text` when that is a string, and drops anything else; `code` spans are
monospace and `link` spans link to a member. `SectionContent` is
`{ holds: "groups" | "entries" | "nothing" }`, "nothing" when both are
`null` or absent.

#### 2. Components

All under `routes/library/set-page/`, each with a `*.module.css` built from
prototype `app.css:2013-2333`:

- `PageText.tsx` — renders `Text`; a link span links to the member's route,
  built with `libraryLink` from the set's type, set id and set-relative
  path.
- `Mark.tsx` — tone → look: `neutral`, `quiet`, `strong`, `accent`, `green`,
  `amber`, `red` use the mark looks over `--ac-mark-*` tokens; `stage-N`
  renders `<Chip variant={lifecycleStageVariant(N)}>`. A `pip` draws a
  filled, ring or faded dot before the text; a `detail` renders the
  split look (`text | detail`); an `href` makes the mark a link. Every mark
  is 22px high at 10.5px (prototype :2323-2332).
- `Notice.tsx` — tone `neutral` | `warn` | `error` with a 3px left rule;
  `role="alert"` for `error`, `role="status"` otherwise; optional title,
  body text, optional link.
- `NavigationEntry.tsx` — a link entry (`href` non-null) is a row link with
  label, right-aligned mono `path`, `tag`, tokens, marks, notes and
  `details` (heading plus dash list); `aria-current="page"` when its href is
  the open member. A note entry (`href` null) is the boxed empty card, label
  as title above its notes. Children render when `reveal` is `always`, or
  `while-open` and the entry or a descendant is open; the child list is
  labelled by its parent (D8).
- `NavigationGroup.tsx` — tag, heading, subheading, entries or `empty`.
- `NavigationSection.tsx` — mono uppercase `h2`, count when non-null, note,
  then groups, entries, or the `empty` card.
- `isOpenWithin(entry, openPath)` in `navigation-entry.ts` decides
  `while-open` reveal and is unit-tested on its own.

#### 3. Tokens

**File**: `styles/global.css` (three blocks), `styles/tokens.ts`
**Changes**: `--ac-mark-green`, `--ac-mark-green-bg`, `--ac-mark-green-bd`,
and the same for `amber` and `red`, light and dark values from prototype
`app.css:2020-2033` (D6).

#### 4. Guard

**File**: `api/testing/library-addressing-boundary.ts` and its test
**Changes**: every module under `/routes/library/set-page/` is set-agnostic
(D7); add the rule banning quoted literals of every ramp status and every
label text found in the contract's `topicPage` and `untrustedTopicPage`
(mark texts, section and group titles, notice titles, empty-state titles).

### Tests first (red)

- `tolerance.test.ts`: each fallback in the spec's Tolerance list — an
  unknown mark tone and notice tone are `neutral`; an unknown pip is none;
  an unknown style is plain; an unknown reveal is `always`; a string span,
  an object span with string `text`, and an object span without are read
  as the spec says; a section with neither groups nor entries holds
  nothing.
- `Mark.test.tsx`: every known tone yields its look; `stage-3` renders the
  `lifecycle-stage-3` chip; `pip: "filled"` draws a filled dot; `detail`
  renders both parts; `href` renders a link to the member route.
- `Notice.test.tsx`: `error` is an alert, `warn` and `neutral` are status;
  title, body and link render.
- `NavigationEntry.test.tsx`: active entry has `aria-current="page"`; a
  `while-open` child shows only while the entry or a descendant is open;
  an `always` child always shows; a note entry renders as a card with its
  label above its notes; details render as a headed list.
- `NavigationSection.test.tsx`: count shown when non-null and hidden when
  `null`; a section with neither groups nor entries shows its `empty`.
- `every-element.test.tsx`: render every section of the contract's
  `everyElement` document and assert each element, tone, pip, style,
  reveal and notice tone appears; render a mutated copy with an unknown
  tone, pip, style, reveal, span and a sectionless section and assert the
  tolerance outcomes.
- `library-addressing-boundary.test.ts`: a set-page module containing
  `"researching"` or `"Unmatched findings"` breaches the guard; the same
  module without them passes; a set-page module is set-agnostic without
  being listed by filename.
- `global.test.ts`: the nine mark tokens exist in all three theme blocks.

### Success Criteria

#### Automated Verification

- [ ] `mise run test:unit:frontend --filter 'set-page|boundary|global'` passes
- [ ] `mise run check` exits 0

#### Manual Verification

- [ ] None beyond review; the primitives are not yet reachable.

---

## Phase 6: The Set Page

**Depends on Phase 5.**

### Overview

Route set-page types to the renderer, fetch the set and its view, lay out
the navigation beside the open member with the export's scrolling, and
render the header, banner, default member, member view, not-found state,
set-level error, unrecognised member and plain listing.

### Changes Required

#### 1. Data

**File**: `cli/visualiser/frontend/src/api/query-keys.ts`

```ts
setView: (type: DocTypeKey, setId: string, name: string) =>
  ["set", type, setId, "view", name] as const,
```

**File**: `cli/visualiser/frontend/src/api/fetch.ts`
**Changes**: `fetchSetView(href: string): Promise<SetPageDocument>` over
`set.views[0].href`; a non-2xx is a `FetchError`.

**File**: `cli/visualiser/frontend/src/api/use-set-page.ts` (new)
**Changes**: `useSetPage(address)` resolves the root through the same
listing-plus-declaration step `useLibraryDocument` uses (extract
`useListedDocumentStep` and `useSetMemberStep` into a shared module rather
than duplicate them), fetches the set, then its one view when
`set.views` is non-empty. It returns:

```ts
export type SetPageLookup =
  | { status: "resolving" }
  | { status: "unreadable"; error: unknown }
  | { status: "missing"; missing: MissingDocument }
  | { status: "listing"; set: SetResponse; openPath: string | null }
  | { status: "presented"; set: SetResponse; page: SetPageDocument; openPath: string | null };
```

`openPath` is the address's member path, or the page's `defaultMember` on
the set's own URL (`manifest.md` addresses the root).

**File**: `cli/visualiser/frontend/src/api/use-active-doc-relpath.ts`
**Changes**: for a `set-page` type, the active document is
`set.directory/openPath` from `useSetPage` (D10); otherwise unchanged.

#### 2. Dispatch

**File**: `cli/visualiser/frontend/src/routes/library/LibraryDocLayout.tsx`
**Changes**: when `setDeclarationOf(type)?.presentation === "set-page"`,
render `<SetPage />` for both the set URL and member URLs (no `<Outlet/>`);
otherwise keep today's behaviour. While declarations are pending, render
the loading page.

**File**: `cli/visualiser/frontend/src/test/doc-types.ts`,
`LibraryDocView.test.tsx`
**Changes**: the plain-member tests declare their `notes` set as
`entry-point`, so they keep testing `LibraryDocView`; add a
`declareSetPage(type, view)` helper that serves a supplied view through a
`fetchSetView` spy.

#### 3. Page

All under `routes/library/set-page/`:

- `SetPage.tsx` — the grid `304px minmax(0,1fr)` (336px at ≥1536px),
  `height: 100%`; the navigation pane (`overflow-y: auto`, hidden
  scrollbar, `padding: 16px 8px 40px`, 13px, sidebar background) and the
  document pane (`overflow-y: auto; scrollbar-gutter: stable`, inner column
  `max-width: 820px; padding: 28px 40px 80px`). The document pane resets
  `scrollTop` to 0 when `openPath` changes. It renders the banner above
  whatever is open.
- `SetHeader.tsx` — `EyebrowLabel` glyph and type label, the title as a
  link to the set URL, `header.marks` in a status row, `header.meta`.
- `SetNavigation.tsx` — `nav[aria-label="Set navigation"]` holding the
  header and `sections` through `NavigationSection`.
- `MemberView.tsx` — `article`: mono path line `{set.id}/{path}`, `h1` title
  (the member presentation's `title`, else the set response's `title`, else
  the file name), marks row, notes, then: `body.unreadable` as a `Notice`;
  else a malformed-frontmatter member's raw file in a `<pre>` (D11); else
  `FrontmatterTable` and the markdown body with its frontmatter stripped.
  No aside and no header actions (settled; D9). A member absent from
  `members[]` presents the same way with no marks or notes.
- `MemberNotFound.tsx` — `Notice`-styled state, tone neutral, `role=status`:
  "No document at this path" / "`{set.id}` has no member at `{path}`.", and
  the command link "‹ Back to {header.title}" to the set URL.
- `PlainMemberListing.tsx` — for `views: []`: a navigation of the root and
  every document member by `setRelativePath`, no derived marks.

**File**: `components/RootLayout/RootLayout.module.css`
**Changes**: `.main` gains `scrollbar-gutter: stable`;
`.main:has(> [data-set-page]) { overflow: hidden; scrollbar-gutter: auto; }`.
`data-scroll-root` stays on `main` for every other page.

### Tests first (red)

Component tests (supplied documents, through the real router with
`renderAt`):

- Dispatch: a test-only type declared `set-page` with a supplied view
  opens the set page at its set URL and at a member URL; a `set-page` type
  with `views: []` shows the plain member listing; an `entry-point` type
  renders `LibraryDocView`.
- Navigation: given `topicPage`, the navigation shows each section's title,
  count and entries in order; level-note children are absent until their
  finding is open, present when the finding or one of its notes is open.
- Default member: the set URL opens `defaultMember`; given
  `defaultMember: null` and a banner, the document area holds the banner
  alone.
- Not-found: a member URL naming no member shows the not-found state with
  the navigation present and the back link.
- Banner: given `untrustedTopicPage`, the error banner is an alert above
  the open member, and above a member opened directly.
- Member view: marks and notes of the open member render in its header;
  a member with `unreadable` shows that notice instead of its body; a
  member absent from `members[]` shows its body plainly; a malformed member
  shows its raw file in `<pre>` titled by its file name; no Related
  artifacts, File or Cluster section exists.
- Non-derivation: a supplied document contradicting the files on every
  derived item listed in the work item (a pair skipped, a finding
  unmatched, a finding under a non-matching focus area, a member
  unrecognised, level notes out of lineage order, a status other than the
  manifest's, stale where counts are equal, a `synthesised` set marked
  reopened, a default member other than `primary`) shows the document's
  version of each.
- `use-active-doc-relpath.test.tsx`: on a set-page type's set URL the
  active path is the default member's project path.
- Scrolling: `RootLayout.test.tsx` asserts `main` holds the set page
  marker while the set page is mounted (the CSS `:has()` rule itself is
  covered by Phase 10's capture and Phase 9's scroll assertion).
- Update `e2e/set-member-routes.spec.ts` to the set page's headings where
  the topic-research set now renders through it.

### Success Criteria

#### Automated Verification

- [ ] `mise run test:unit:frontend --filter 'set-page|LibraryDocView|LibraryDocLayout|active-doc|query-keys|fetch'` passes
- [ ] `mise run test:e2e:visualiser --filter set-member-routes` passes
- [ ] `mise run check` exits 0

#### Manual Verification

- [ ] Opening a topic-research set from the library shows the navigation
      beside the default member, with only the document pane scrolling.
- [ ] A design inventory still opens in `LibraryDocView`.

---

## Phase 7: Line Replacements and the Outline Checklist

**Depends on Phase 6.** Can run in parallel with Phase 8.

### Overview

Apply a member's line replacements to the body fetched from `/api/docs`,
render the checklist block in their place and the rest as markdown, and
fall back as the spec and the work item require.

### Changes Required

**File**: `routes/library/set-page/member-body.ts` (new)

```ts
export type BodyPart =
  | { kind: "markdown"; text: string }
  | { kind: "checklist"; block: PageChecklistBlock };

export function composeMemberBody(
  fetched: { content: string; etag: string },
  body: PageMemberBody,
): BodyPart[];
```

Rules, in order: split the content into lines (a `\r` before `\n` belongs
to the line ending); if `body.etag` is non-null and differs from the
fetched etag with its quotes removed, return the whole content as markdown;
drop a replacement whose `lastLine` exceeds the line count; a replacement
whose block kind is unknown keeps its lines as markdown; then strip the
frontmatter from the leading markdown part.

**File**: `routes/library/set-page/ChecklistBlock.tsx` (new)
**Changes**: the summary bar, then per group an `h2` heading and a card
list; each item a 17px tick box (`aria-hidden` span, check icon when
`checked`), `tag`, its text, the renderer's own "ticked" / "unticked", each
`meta` text, and its `chips` as marks (pair chips: pip dot, divider before
`detail`, a link when `href`).

**File**: `routes/library/set-page/MemberView.tsx`
**Changes**: render `composeMemberBody` parts in order.

### Tests first (red)

- `member-body.test.ts`: a replacement of lines 5–9 yields markdown,
  checklist, markdown with the right lines; a body without line 9 yields
  plain markdown; a differing etag yields plain markdown; a quoted fetched
  etag equal to the unquoted `body.etag` applies replacements; CRLF line
  endings count lines correctly; an unknown block keeps its lines; the
  frontmatter is stripped only from the leading part.
- `ChecklistBlock.test.tsx`: summary, group headings, ticked and unticked
  text, tags, meta and chips render; a chip with `href` links to its
  member; the tick box is hidden from assistive tech.
- `SetPage` component test: given `topicPage`, opening `outline.md` shows the
  checklist in place of its round lines and the rest of the outline as
  markdown.

### Success Criteria

#### Automated Verification

- [ ] `mise run test:unit:frontend --filter 'member-body|ChecklistBlock|SetPage'` passes
- [ ] `mise run check` exits 0

#### Manual Verification

- [ ] An outline renders by round with tick boxes and pair chips that link
      to their findings.

---

## Phase 8: Live Change on the Set Page

**Depends on Phase 6.** Can run in parallel with Phase 7.

### Overview

The removed state, the reader's place kept by content on an external edit,
and navigation that follows additions and removals without a toast. The
view and set re-request on change events already (Key Discoveries).

### Changes Required

**File**: `routes/library/set-page/use-member-presence.ts` (new)
**Changes**: tracks whether the open path has been seen as a member since
it was opened, resetting when `openPath` changes:

```ts
export type MemberPresence = "present" | "removed" | "never-found";
export function useMemberPresence(openPath: string | null, isMember: boolean, bodyGone: boolean): MemberPresence;
```

`removed` when the path was present and is now absent from the set
response or its body fetch is gone from the server; `never-found` when it
was never present.

**File**: `routes/library/set-page/MemberRemoved.tsx` (new)
**Changes**: warn state, `role=status`: "Document removed" /
"`{path}` was deleted from disk while you were reading it.", with
"‹ Back to {header.title}". The URL is unchanged; the navigation (from the
re-requested view) no longer lists the member and marks nothing active.

**File**: `routes/library/set-page/use-reading-place.ts` (new)

```ts
export function useReadingPlace(pane: RefObject<HTMLElement>, content: string | undefined): void;
```

On scroll it records the topmost visible block of the document pane (a
heading, paragraph, list item or table) by its text and its offset from the
pane's top; after `content` changes it finds the block with the same text
and restores that offset, leaving `scrollTop` alone when none matches.

### Tests first (red)

- `use-member-presence.test.ts`: present → removed when the member leaves
  the set response; present → removed when its body 404s; an unknown path
  is never-found; a new open path resets the state.
- `SetPage` component test: when the open member's body starts returning
  404 and the set response drops it, the removed state shows with its back
  link and the URL is unchanged; the navigation no longer lists it.
- `RootLayout.externalEdit.test.tsx`: a `deleted` event for a set page's
  open default member raises "Document deleted" naming its path; a
  `created` or `deleted` event for another member raises no toast.
- `use-reading-place.test.tsx` (jsdom with stubbed layout boxes): with a
  heading recorded as topmost at offset 12, inserting a paragraph above it
  restores the pane so the heading is again at offset 12.

### Success Criteria

#### Automated Verification

- [ ] `mise run test:unit:frontend --filter 'member-presence|reading-place|SetPage|externalEdit'` passes
- [ ] `mise run check` exits 0

#### Manual Verification

- [ ] Editing the open member on disk updates it in place, raises
      "External edit detected", and keeps the heading being read in view.
- [ ] Deleting it shows "Document removed" and the "Document deleted"
      toast.

---

## Phase 9: End-to-End Verification on Sets On Disk

**Depends on Phases 3, 7 and 8.**

### Overview

Verify every criterion whose Given names files or frontmatter against
sets on disk through the real server, so they exercise PP-1002's topic view
too.

### Changes Required

**File**: `cli/visualiser/frontend/e2e/topic-sets.ts` (new)
**Changes**: a typed builder and lifecycle for sets written under the
served fixture root (D13):

```ts
export interface TopicSetOnDisk {
  id: string;
  files: Record<string, string>;
}

export function topicSet(id: string): TopicSetBuilder;
export async function writeTopicSet(request: APIRequestContext, set: TopicSetOnDisk): Promise<void>;
export async function removeTopicSet(set: TopicSetOnDisk): Promise<void>;
```

`TopicSetBuilder` offers `manifest({status, primary, roundCount})`,
`brief({sourceProfiles})`, `outline(rounds)`, `finding({question, profile,
round, depth, levels})`, `levelNote(...)`, `synthesis({roundsCovered})`,
`report({question, coverage, roundsCovered, gaps})` and `raw(path, text)`.
`writeTopicSet` waits until `GET /api/sets/topic-research/{id}` answers 200.
Each spec writes its sets in `beforeAll` and removes them in `afterAll`,
with unique ids.

**File**: `cli/visualiser/frontend/e2e/set-page.spec.ts` (new), and
`e2e/set-page-live.spec.ts` (new)
**Changes**: one test per work-item criterion verified end to end:

- navigation links and level-note reveal (finding open; level note loaded
  directly); `primary` defaults (synthesis, brief, missing → brief; no
  brief → manifest);
- each of the five statuses' labels; briefed and outlined empty states;
  stale synthesis (reopened, counts below, equal counts not stale);
- set-level error: unclosed frontmatter and `status: bogus` with the brief
  open; no brief → banner alone; a finding URL → finding with the banner;
- outline rounds and per-item checkbox state; researched, outstanding and
  skipped pairs; the brief without `source_profiles`; the unassigned
  profile; the three profile-suffix dashes and the default `web`; two
  findings one question; legacy `<nn>-<slug>.md`; whitespace and
  compatibility folding versus case and trailing `?`; a question asked in
  rounds 1 and 3; unmatched findings; depth 3 and unstamped depth 1; level
  notes `1`, `2-1`, `2-2`, `3-1-1` in order with level and follow-ups; no
  `.levels/`;
- report stale, reopened note, both marks, coverage labels and a partial
  report's Gaps section;
- unrecognised members with each of the six reasons, as links that open
  the body titled as the plain view titles it; the unreadable and
  unrecognised outline; the unrecognised brief; "No outline.md" and
  "No brief.md";
- an extra `state: superseded` and an unknown `source_profile`;
- Sources rendered as a literal markdown list
  (`— tier-2 — blog.example`);
- every member kind loaded directly; an unknown member path.

Live (in `set-page-live.spec.ts`, each restoring its files in `finally`,
waiting on `activity-live-badge` as `e2e/library-links.spec.ts` does):

- adding an `arxiv` finding turns `arxiv` researched; a manifest `status`
  change and a `round_count` rise update the status and stale marks; ticking
  an outline item updates its box — all without a reload;
- adding documents and removing a member not being read updates the
  navigation with no toast in either toast region;
- editing the open member: new content appears, "External edit detected"
  names its path, and a heading in the lower half stays inside the document
  pane's viewport after a paragraph is inserted above it;
- deleting the open member: the URL is unchanged, the removed state links
  back, and "Document deleted" names its path.

**File**: `cli/visualiser/frontend/e2e/set-page-requests.spec.ts` (new)
**Changes**: writes a set of 60 findings, 600 level notes and 10 reports
and a set of one finding and one level note; counts `page.on("request")`
URLs under `/api/` except `/api/events` from navigation until the open
member's heading shows; asserts no level-note body was requested and the
two counts are equal; opening one level note then requests that note's
body.

### Tests first (red)

The specs above are the tests; each is written and seen to fail against a
build without the phase's dependencies (or with the assertion inverted
where the behaviour already exists), then passes against Phases 3–8.

### Success Criteria

#### Automated Verification

- [ ] `mise run test:e2e:visualiser --filter set-page` passes
- [ ] `mise run test:e2e:visualiser` passes as a whole (no other spec
      broken by the runtime sets)
- [ ] `mise run check` exits 0

#### Manual Verification

- [ ] None beyond the specs.

---

## Phase 10: Visual-Regression Baselines and Acceptance

**Depends on every other phase.**

### Overview

Commit the static sets that mirror the prototype's renderings, capture the
twelve views in light and dark, and record the author's acceptance against
the approved export.

### Changes Required

**Directory**: `cli/visualiser/server/tests/fixtures/meta/research/topics/`
**Changes**: committed sets mirroring
`prototype-full/src/data-research-sets.jsx` (D13):
`sse-vs-websocket-transports` (view 1), `prompt-caching-economics-outlined`
(2), `agentic-eval-harnesses` (3), `llm-agent-planning` (4a, 4b, 6a, 8a,
8b), `llm-agent-planning-complete` (4c), `llm-agent-planning-reopened` (5),
`llm-agent-planning-unrecognised` (7), `llm-agent-planning-set-error` (9).
Update any count assertion over the fixture corpus that the new sets move
(`server/src/indexer.rs`, `LibraryTypeView.test.tsx`, e2e count checks),
and exempt the deliberately malformed members of the `-unrecognised` and
`-set-error` sets from any corpus-wide validity test.

**File**: `cli/visualiser/frontend/tests/visual-regression/set-page.spec.ts` (new)
**Changes**: one test per view and theme at 1440×900, following
`library-doc-view.spec.ts` (theme, no "Loading…", fonts ready,
`maxDiffPixelRatio: 0.05`, `relativeTimeMask`). View 6a masks the Sources
heading and everything after it in the article. View 8a opens the finding,
deletes it from disk, waits for the removed state and the toast, captures,
and restores the file in `finally`. View 8b loads
`findings/07-how-do-agents-share-plans-across-sessions-web.md`.

**File**: `cli/visualiser/frontend/tests/lib/detail-route-slugs.ts`
**Changes**: the topic-research detail route still finds an `<article>`
(the member view is one).

Regenerate every baseline the new sets or the shell phases changed
(sidebar counts, crumbs, chips, links):
`mise run test:e2e:visualiser:docker:update`.

### Tests first (red)

The spec is written before the fixture sets, fails for lack of them, then
the sets are added and the baselines generated.

### Success Criteria

#### Automated Verification

- [ ] `mise run test:e2e:visualiser:docker` passes with 24 new baselines
      under `set-page.spec.ts-snapshots/`
- [ ] `mise run` (the bare default task) exits 0

#### Manual Verification

- [ ] The author compares each of the twelve views, light and dark, with
      the approved export
      (`meta/prototypes/2026-12-10-224350-claude-design-prototype/prototype-standalone.html`,
      renderings 1–9) and the in-scope gaps' shell surfaces, and the
      acceptance is recorded as a dated line in the work item's Drafting
      Notes naming the approved export's commit (`76103a7692d7`).

---

## Testing Strategy

### Unit and component tests (Vitest)

- Pure functions: `statusChipVariant`, tolerance readers, `isOpenWithin`,
  `composeMemberBody`, `useMemberPresence`, `useReadingPlace`.
- Components with supplied documents from `server-contract.json`
  (`topicPage`, `untrustedTopicPage`, `everyElement`) and test-only
  set types, through the real router (`renderAt`, `createMemoryHistory`),
  with `vi.spyOn(fetchModule, …)` as the existing suites do.
- The boundary guard over every renderer module.

### Server and Rust tests

- `statusRamp` on the declaration and on `/api/types`; the ramp equals the
  research domain's statuses; `latest.status` and search-row `status`.
- The frontend contract fixture refreshed and checked by
  `frontend_contract.rs`.

### End-to-end (Playwright)

- Every file-or-frontmatter criterion against sets on disk, live change
  with SSE, and the request-count scenario (Phase 9).

### Visual regression

- Twelve views × light and dark (Phase 10).

### Manual Testing Steps

1. `mise run dev`, open Library → Topic research → `llm-agent-planning`;
   check the navigation, header and synthesis against export view 4a.
2. Open a finding with level notes, then a level note; check the notes
   appear only under that finding.
3. Open the outline; check the checklist against export view 3.
4. Edit and then delete the open member on disk; check the toasts and the
   removed state.
5. Narrow the window on a long member URL; check the crumbs truncate.

## Performance Considerations

- The view, set response and open body are each one request; level-note
  bodies are never requested until opened. The request-count spec pins
  this.
- Every change event of the doc type refetches the open set's view and set
  response; the existing 50ms invalidation batch bounds bursts.

## Migration Notes

- `/api/types`, `/api/library` and `/api/search` gain fields; the frontend
  normalises their absence from an older server to `null`.
- Chip variant names change (D2); no persisted data names them.

## References

- Work item: `meta/work/PP-1001-topic-research-set-page.md`
- Research: `meta/research/codebase/2026-12-17-PP-1001-topic-research-set-page.md`
- Design gaps: `meta/research/design-gaps/2026-12-11-current-app-vs-claude-design-prototype.md`
- Prototype: `meta/prototypes/2026-12-10-224350-claude-design-prototype/prototype-full/src/view-research-set.jsx`,
  `src/app.css:2013-2333`, `src/view-research-renderings.jsx:17-166`
- Spec: `meta/specs/2026-11-24-set-member-api.md`, "Set views"
- Decision: ADR-0081; ADR-0078
- Related plans: `meta/plans/2026-12-16-PP-998-set-member-routes-and-view.md`,
  `meta/plans/2026-12-12-PP-1002-topic-view-for-topic-research-sets.md`
