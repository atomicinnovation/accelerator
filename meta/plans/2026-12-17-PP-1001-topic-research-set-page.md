---
type: "plan"
id: "2026-12-17-PP-1001-topic-research-set-page"
title: "Topic-Research Set Page Implementation Plan"
date: "2026-12-17T09:48:53+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "done"
work_item_id: "work-item:PP-1001"
parent: "work-item:PP-1001"
derived_from: ["codebase-research:2026-12-17-PP-1001-topic-research-set-page"]
relates_to: ["design-gap:2026-12-11-current-app-vs-claude-design-prototype"]
tags: ["visualiser", "frontend", "server", "set-page", "topic-research", "design-gaps"]
revision: "8dc4db70cc0dc561860ee8cfb2c0d7dafcd08674"
repository: "accelerator"
last_updated: "2026-12-18T00:26:33+00:00"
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
  and deletion toasts watch the member being read. The default member is
  **latched while the reader stays on the set URL**: it is taken from the
  first view that is current (see D18) and held until the reader opens a
  member URL or another set, or the latch is released. A re-requested view
  naming another default (the open member deleted, `primary` edited) never
  swaps the document under the reader; the removed state shows instead.
  A link to the set URL followed while on the set URL ("‹ Back to …" and
  the header title) calls the latch's `release()` (TanStack Router does not
  mint a new location for a same-URL navigation), so the next current view
  latches again and the current default opens.
- **D11 — a malformed-frontmatter member renders its file raw in a
  `<pre>`** (export view 7), keyed off the set response's
  `frontmatterState`, which is generic.
- **D12 — toasts gain a `warn` kind**, used by the deletion toast (export
  view 8a).
- **D13 — fixtures.** End-to-end scenarios that mutate or need bespoke sets
  write them at runtime through a typed builder, under ids prefixed
  `e2e-runtime-`, and remove them in `afterAll`. The harness owns the
  lifecycle so an interrupted run cannot leave them behind: global setup
  and teardown delete every `research/topics/e2e-runtime-*` directory, the
  fixture snapshot covers every file of the committed topic-research sets
  (so a member a live spec or view 8a deletes is restored), and the prefix
  is gitignored. Visual-regression sets are committed static fixtures that
  mirror the prototype's `data-research-sets.jsx`, under the prototype's
  ids, except view 2's: `prompt-caching-economics` is taken by an existing
  fixture, so view 2's outlined set is `prompt-caching-economics-outlined`.
  The `llm-agent-planning` variants for views 4c, 5, 7 and 9 are separate
  sets suffixed `-complete`, `-reopened`, `-unrecognised` and
  `-set-error`.

Decisions made in plan review (structural or mechanical):

- **D14 — the status ramp is read in three states.** `useStatusRamp(type)`
  returns `{ status: "pending" } | { status: "declared"; ramp } |
  { status: "none" }`. While it is pending a status chip is withheld, so no
  type's chip shows a colour it will not keep. `StatusBadge` keeps its
  single `variant` prop; callers pass `statusChipVariant(reading, status)`,
  which takes only a known reading. A declared ramp holds at most five
  statuses (`MAX_RAMP_STAGES`), asserted where it is declared.
- **D15 — one link system without a second unscoped stylesheet.** The
  `a:hover` reset goes in `global.css`; the plugin-emitted `.wiki-link`
  rules go in the existing `wiki-links.global.css`, keeping the export's
  monospace wikilink; the inline-link look is a CSS module behind an
  `InlineLink` component, which `MarkdownRenderer` uses for every markdown
  link (an `a` override) and `FrontmatterTable` for its value links.
- **D16 — one domain type for the document area.** Pure
  `openPathOf(lookup, latchedDefault)` and
  `openDocumentOf(lookup, openPath, presence)` in `api/open-document.ts`
  give it. `openPathOf` returns `{ open: "pending" } | { open: "path";
  path } | { open: "none" } | { open: "unreadable" }`; `openDocumentOf`
  returns `OpenDocument = { shows: "loading" } | { shows: "member"; path }
  | { shows: "no-member-at"; path } | { shows: "removed"; path } |
  { shows: "unreadable" } | { shows: "nothing" }`, so `DocumentArea`'s
  switch is exhaustive. This is the end state: Phase 6 builds
  `openDocumentOf(lookup, openPath)` without `removed`, and Phase 8 adds
  the presence argument and `removed` under its own failing tests. (The existing `api/document-being-read.ts`
  describes a resolved document's metadata, a different question.)
  `SetPage` alone computes it, through one hook, `useOpenDocument(address)`,
  which composes the lookup, the latch, the body query and the presence;
  it publishes through an `OpenSetMember`
  context that `RootLayout` provides above both the outlet and the toasts:
  `{ setPage: "absent" } | { setPage: "mounted"; watchedMember: string |
  null }`. `useActiveDocRelPath` defers to it whenever a set page is
  mounted, without consulting declarations itself. So the document area
  and the toasts can never disagree. The lookup's `missing`
  status means only that the set itself is absent. A set-page type with no
  view opens its root on the set URL.
- **D7 addendum — the renderer's data modules are guarded too.**
  `api/use-set-page.ts`, `api/open-document.ts`,
  `api/use-open-document.ts`, `api/cache-standing.ts`,
  `api/use-default-member-latch.ts`,
  `api/use-member-presence.ts`, `api/open-set-member.tsx`,
  `api/use-status-ramp.ts`, `api/status-variant.ts` and the extracted
  `api/library-document-steps.ts` join the set-agnostic filename list, and the status and label rule
  applies to that list as well as to the directory. Modules that exist by
  Phase 5 join the list there; each later one joins it in the phase that
  creates it, with a guard test that it is scanned.
- **D17 — a failing view degrades to the existing unreadable state.** A
  set response that loads but whose view request fails renders the error
  state `LibraryDocView` already shows for an unreadable document, so the
  renderer gains no wording the spec does not list. This applies when the
  query holds no page document to show; a refetch that fails over a cached
  page keeps that page on screen, as TanStack Query keeps data on error.
  On the set URL, a failed view request while the default is still
  unlatched shows the failure in the document area beside the cached
  navigation, since no default can be trusted. Inside the set page (the
  document area and a member's body area) the failure is an inline
  `Notice` of tone `error` titled with `LoadErrorSurface`'s own title,
  "Something went wrong loading this document", carrying its sentence,
  "We couldn't load this document right now.", with `BackToSet`; the
  full-page `LoadErrorSurface` is kept for the whole-page `unreadable`
  lookup, so no page nests inside another. A failed query is invalidated,
  so opening the member or the set URL again requests it afresh.

Decisions made by the author after plan review:

- **D18 — cached data is trusted unless it is invalidated** (the author's
  option A, replacing a visit clock). Server-sent events invalidate the
  set, view and body queries on every change of their files, and a
  reconnect resyncs everything, so with the client's `staleTime: Infinity`
  a cached query is untrustworthy exactly while it is invalidated. A
  query's **cache standing** (`standingOf`, `api/cache-standing.ts`) is
  `current` (enabled, fetched data, not invalidated), `failed` (its latest
  request failed and none is in flight) or `awaiting` (anything else). A
  standing other than `awaiting` is **settled**. The set page renders from
  cache straight away: moving between members and live refetches never
  show loading. The one wait is the set URL's default while its view is
  invalidated, since an invalidated default cannot be trusted: arriving at
  the set URL then shows loading until the view is current. Only a
  `current` view latches the default member; not-found and removed show
  only from settled set and body standings, a failed request counting as
  settled. No visit clock, freshness timestamps or navigation-triggered
  invalidation exist. Accepted trade-off: correctness rests on SSE
  invalidation, the assumption the whole app already makes.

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
real server). End-to-end specs are the outer acceptance loop: each
criterion's spec is written in the phase that implements it, and is seen
to fail against the `LibraryDocView` rendering it replaces before that
phase's code is written. Phase 6 builds the runtime fixture harness for
them.

### Repository gates every phase keeps

- **Style gates.** `src/styles/migration.test.ts` bans `font-size` and
  `border-radius` literals, allows px/rem/em literals only as counted,
  reasoned `EXCEPTIONS`, allows `color-mix` only in its declared families,
  requires every `var(--…)` to resolve to a declared token or a registered
  file-local property, and ratchets `AC5_FLOOR`. Every CSS snippet below
  uses tokens (`--size-*`, `--sp-*`, `--radius-*`, layout tokens) where the
  export's value has one; each remaining off-scale value (for example the
  304px and 336px navigation widths, the 820px column, the 17px tick box,
  the 3px notice rule) is an `EXCEPTIONS` entry citing the prototype line.
  Each phase that adds CSS updates `EXCEPTIONS`, `LOCAL_CUSTOM_PROPS` and
  `AC5_FLOOR` in the same change.
- **Filters.** `mise run test:unit:frontend --filter` is a Vitest `-t`
  test-name regex, not a file pattern; `test:e2e:visualiser --filter` is a
  Playwright `--grep`, which also matches the spec's file name. Every new
  test file opens with a `describe` named after its subject (the component,
  hook or function), and each phase's filter lists those names and the
  existing describe titles it changes. Each phase's gate still runs the
  whole unit lane.
- **Baselines.** Any phase that changes shared chrome (2, 3, 4 and 6)
  regenerates the affected existing baselines with
  `mise run test:e2e:visualiser:docker:update` and reviews the diffs in the
  same change, so `mise run test:e2e:visualiser:docker` stays green after
  every phase.

### Phase dependencies and parallelism

```
Phase 1 ─┬─ Phase 2 ─────────────────────────────────────────┐
         └─ Phase 5 ─ Phase 6 ─┬─ Phase 7 ─────────┐         │
                               └─ Phase 8 ─┐       ├─ Phase 9 ┼─ Phase 10
Phase 3 ─────────────────────────┴─────────┴───────┘         │
Phase 4 ─────────────────────────────────────────────────────┘
```

(Phase 3 feeds Phases 8 and 9; Phases 2 and 4 feed Phase 10.)

- **Independent from the start:** Phases 1, 3 and 4. They touch disjoint
  files and can run in parallel workspaces.
- **After Phase 1:** Phases 2 and 5, in parallel with each other (and with
  3 and 4 if those are still running).
- **After Phase 5:** Phase 6.
- **After Phase 6:** Phase 7. **After Phases 3 and 6:** Phase 8, which
  asserts Phase 3's "Document deleted" toast on the set page. Phases 7 and
  8 can run in parallel; they touch separate files (Phase 7 the member's
  body composition, Phase 8 `DocumentArea` and its hooks).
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
**Changes**: add a `StatusRamp` value and a `status_ramp` field. A ramp
longer than the chip's five stages fails to compile.

```rust
pub const MAX_RAMP_STAGES: usize = 5;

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
        assert!(
            statuses.len() <= MAX_RAMP_STAGES,
            "a status ramp has at most MAX_RAMP_STAGES statuses",
        );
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
statuses equal `SetStatus::ALL` names in order, and equal the
topic-research schema row's `status_vocab`, so no status vocabulary can
drift from the one the chip reads.

**Files**: `cli/corpus/tests/fixtures/topic-research-status-vocab.json` and
its guard in `corpus/src/frontmatter_validation/schema.rs`
**Changes**: retired. Their only reader was the frontend drift test this
phase removes; the research test above replaces the link.

**File**: `cli/visualiser/server/src/doc_type_view.rs`
**Changes**: `SetView` gains `status_ramp: Option<Vec<&'static str>>`
(serialised `statusRamp`, `null` when absent).

**File**: `cli/visualiser/frontend/src/api/testing/server-contract.json`
**Changes**: regenerate with `ACCELERATOR_REFRESH_FRONTEND_CONTRACT=1`.

**File**: `meta/specs/2026-11-24-set-member-api.md`, "Doc types response"
**Changes**: `set` gains `statusRamp: string[] | null` — the statuses in
ramp order, at most five, `null` when the type declares no ramp.

Public API snapshots for `corpus` change: `mise run public-api:update`.

#### 2. Frontend ramp reading

**File**: `cli/visualiser/frontend/src/api/types.ts`, `api/fetch.ts`
**Changes**: `DocTypeSet` gains `statusRamp: string[] | null`; `fetchTypes`
normalises an absent `statusRamp` to `null`.

**File**: `cli/visualiser/frontend/src/api/use-status-ramp.ts` (new)
**Changes**: the three-state reading (D14), from `useSetDeclarations()`:

```ts
export type KnownStatusRamp =
  | { status: "declared"; ramp: readonly string[] }
  | { status: "none" };

export type StatusRampReading = { status: "pending" } | KnownStatusRamp;

export function useStatusRamp(type: DocTypeKey): StatusRampReading;
```

An unreadable `/api/types` reads as `none`.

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
  reading: KnownStatusRamp,
  status: unknown,
): ChipVariant {
  switch (reading.status) {
    case "none":
      return statusToVariant(status);
    case "declared":
      return lifecycleStageVariant(stageOf(reading.ramp, status));
  }
}

function stageOf(ramp: readonly string[], status: unknown): number {
  const wanted = normaliseValue(status);
  return ramp.findIndex((step) => normaliseValue(step) === wanted) + 1;
}
```

Remove the comments that described the retired map and the drift fixture.

**Files**: `routes/library/LibraryTypeView.tsx`,
`routes/library/LibraryDocView.tsx`
**Changes**: where they call `chipVariantFor` today, read
`useStatusRamp(type)`; while it is pending render no status chip,
otherwise call `statusChipVariant(reading, value)`. The presenters take
the withheld state explicitly: `FilterPill`'s `statusVariantFor` may
return `null`, meaning the option shows its label as plain text with no
chip (it never falls back to the semantic lexicon), and
`FrontmatterChips` omits its status chip when given no variant while the
ramp is pending. The table cell and header keep their place. In `LibraryTypeView` the existing local
closure named `statusChipVariant` is renamed `statusChipUnlessPending`,
returning `ChipVariant | null`, so it cannot shadow the import and its
name says it can withhold a chip.

**File**: `cli/visualiser/frontend/src/components/StatusBadge/StatusBadge.tsx`
**Changes**: none to its props: callers keep passing `variant` (D14). Its
doc comment, which names topic research and restates the props, is
deleted.

**File**: `cli/visualiser/frontend/src/test/doc-types.ts`
**Changes**: one composable entry point replaces the single-type mock:
`declareSets({ [type]: declaration, … })` mocks `fetchTypes` with every
type given, and `declareSet(type, declaration)` becomes a call to it.
`TOPIC_RESEARCH_SET` and other test declarations gain `statusRamp: null`;
a `withTestRamp(declaration)` helper adds a test-only status list.

#### 3. Blended chip

**File**: `cli/visualiser/frontend/src/components/Chip/Chip.tsx`,
`Chip.module.css`
**Changes**: rename the five variants (D2). Each stage names its colour;
the blend is written once:

```css
.chip[data-variant='lifecycle-stage-1'] {
  --chip-lifecycle-stage: var(--ac-lifecycle-briefed);
}

.chip[data-variant^='lifecycle-stage-'] {
  color: var(--ac-lifecycle-fg);
  background: color-mix(
    in oklab,
    var(--chip-lifecycle-stage) var(--ac-lifecycle-fill-mix),
    var(--ac-bg-raised)
  );
  border-color: color-mix(
    in oklab,
    var(--chip-lifecycle-stage) var(--ac-lifecycle-edge-mix),
    var(--ac-lifecycle-fg)
  );
}
```

and stages 2–5 name `outlined`, `researching`, `synthesised`, `complete`.
Remove the comment that says the lifecycle fills use no `color-mix`.

**File**: `cli/visualiser/frontend/src/styles/global.css`, `styles/tokens.ts`
**Changes**: `--ac-lifecycle-fill-mix: 32%` / `--ac-lifecycle-edge-mix: 90%`
(light); `36%` / `74%` in the `[data-theme="dark"]` block and the
prefers-color-scheme mirror. In `tokens.ts` they go in a new
`LIGHT_LIFECYCLE_MIX_TOKENS` / `DARK_LIFECYCLE_MIX_TOKENS` pair, outside
the hex colour maps.

**File**: `cli/visualiser/frontend/src/styles/migration.test.ts`
**Changes**: the `color-mix() convention` gate gains a lifecycle-blend
family (`in oklab`, `var(--chip-lifecycle-stage)` at one of the two mix
tokens over `--ac-bg-raised` or `--ac-lifecycle-fg`); the declared-token
set includes the mix-token maps; `chip-lifecycle-stage` is registered in
`LOCAL_CUSTOM_PROPS` for `Chip.module.css`; `AC5_FLOOR` moves to the
observed count.

**File**: `cli/visualiser/frontend/src/styles/contrast.ts`
**Changes**: an `oklabMix(stage, percent, base)` resolver and
`oklabLightness(hex)`, so the gate can resolve the blended colour.

### Tests first (red)

- `cli/corpus`: a `SetMatcher` built from a declaration with a ramp
  exposes it; one without reports `None`; `StatusRamp::of` with six
  statuses panics (a `#[should_panic]` test of the non-const call).
- `cli/research`: the declared ramp equals `SetStatus::ALL` in order and
  the schema row's `status_vocab`.
- `cli/visualiser/server`: `GET /api/types` gives topic research
  `statusRamp: ["briefed", …, "complete"]` and design inventories
  `statusRamp: null` — update the exact-object assertions in
  `tests/declared_doc_types.rs` and `tests/api_types.rs`;
  `frontend_contract.rs` fails until the fixture is refreshed.
- `fetch.test.ts` (`fetchTypes`): a set declaration without `statusRamp`
  normalises to `null`.
- `use-status-ramp.test.tsx` (`useStatusRamp`): pending while declarations
  load; `declared` with the ramp; `none` for a type without one and when
  `/api/types` fails.
- `status-variant.test.ts` (`statusChipVariant`): a declared
  `["a","b","c"]` gives `lifecycle-stage-2` for `"b"`; an off-ramp status
  is `neutral`; a sixth position is `neutral`; `none` falls back to the
  semantic lexicon (`done` → `green`); casing and separators normalise.
  Remove the
  drift-fixture test against `LIFECYCLE_TO_VARIANT`.
- `LibraryTypeView.test.tsx` and `FilterPill.test.tsx`: a type declared
  with a test ramp colours its status column and facets by stage; a type
  with no ramp keeps the semantic colours; while declarations are pending
  no status chip renders, for a ramp type or any other, and each status
  facet option still shows its label text.
- `LibraryDocView.test.tsx`: the header chip of a ramp type takes the stage
  variant; while `fetchTypes` is unresolved the header has no status chip,
  and it appears with the stage variant once the ramp is declared.
- `contrast.test.ts` (`oklabMix`, `oklabLightness`): known values — the 0%
  and 100% endpoints, and stage 1 at 32% over `--ac-bg-raised` equal to the
  value the prototype's browser computes.
- `lifecycle-chip.test.ts`: rewrite the gate around the blended background:
  for each theme and stage, text contrast of `--ac-lifecycle-fg` on the
  blend is at least 4.5:1; light blends' oklab lightness steps down from
  ≈0.979 (stage 1) to ≈0.912 (stage 5) and is strictly monotonic; dark
  blends are strictly monotonic in the opposite direction. It also parses
  `Chip.module.css` and asserts `lifecycle-stage-N` names the Nth ramp
  token and the shared rule uses both mix tokens.
- `migration.test.ts`: the lifecycle-blend family is accepted and any
  other `in oklab` mix is still rejected.
- `Chip.test.tsx`: the five `lifecycle-stage-N` variants render with
  `data-variant`; `global.test.ts` asserts the two mix tokens exist in all
  three blocks with their values and match the `tokens.ts` maps.

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:cli --filter 'test(status_ramp) | test(ramp)'` passes
- [x] `mise run test:unit:visualiser` and `mise run test:integration:visualiser` pass
- [x] `mise run test:unit:frontend` passes (inner loop:
      `--filter 'statusChipVariant|useStatusRamp|fetchTypes|oklab|lifecycle|Chip|LibraryTypeView|FilterPill|LibraryDocView|color-mix|tokens'`)
- [x] `mise run public-api:check` passes after `public-api:update`
- [x] `mise run test:e2e:visualiser:docker` passes (the topic-research
      collection's chips change only where a baseline shows them)
- [x] `mise run check` exits 0
- [x] `rg -n "CHIP_SCALE|LIFECYCLE_TO_VARIANT|lifecycle-briefed'" cli/visualiser/frontend/src` finds nothing

#### Manual Verification

- [x] A topic-research collection table and its status filter show the
      blended teal ramp, light and dark, matching the export's chips.
- [x] Other doc types' status chips are unchanged.

#### Progress

Implemented. Deviations from the steps above:

- `useStatusRamp` takes `DocTypeKey | undefined`, reading an absent type
  as no ramp, because `LibraryTypeView` calls it before it knows its type
  is valid (Decision Log DL6).
- `FrontmatterChips` takes `statusVariant: null` as its withheld state, the
  same `null` `FilterPill`'s `statusVariantFor` returns.
- The unused `hslFromHex` and its golden tests are removed with the old
  lifecycle gate; `StatusRamp::of` carries a `# Panics` section that
  clippy's `missing_panics_doc` requires.
- The variant rename shipped with the ramp reading on plain fills, and the
  oklab blend followed in its own commit.
- No baseline showed a lifecycle chip, so no baseline changed.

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

**File**: `cli/visualiser/server/tests/frontend_contract.rs`,
`frontend/src/api/testing/server-contract.json`,
`server-contract.test.ts`
**Changes**: the contract gains a `/api/library/structure` sample and a
`/api/search` sample; `server-contract.test.ts` pins the key sets of
`LatestPreview` and `SearchResult` as it does `DocTypeSet`'s.

**File**: `meta/specs/2026-11-24-set-member-api.md`, "Members in other
responses"
**Changes**: a search row carries `status`, `null` for a set member (D4);
a set type's `latest` on `/api/library/structure` carries its root's
frontmatter `status`, `null` when absent.

#### 2. Frontend

**File**: `cli/visualiser/frontend/src/api/types.ts`, `api/fetch.ts`
**Changes**: `LatestPreview.status: string | null`, normalised in
`fetchLibraryStructure`; `SearchResult.status: string | null`, normalised
in `fetchSearch`; each `null` when an older server omits it.

**File**: `cli/visualiser/frontend/src/routes/library/LibraryOverviewHub.tsx`
**Changes**: when `useStatusRamp(docType.id)` is `declared` and
`latest.status` is non-null (D5), `HubCard` renders
`<StatusBadge value={latest.status} variant={statusChipVariant(reading,
latest.status)} />` under the "latest ·" line.

**File**: `cli/visualiser/frontend/src/components/Sidebar/SearchResultsPanel.tsx`
**Changes**: the same rule beneath each row's sub-line.

### Tests first (red)

- Server unit: `LatestPreview::from_entry` carries a root's `status`, and
  `None` when absent.
- Server integration: `/api/library/structure` gives topic research's
  `latest.status` from its manifest; `/api/search` gives a manifest row its
  status and a finding row `status: null`.
- `server-contract.test.ts`: the `LatestPreview` and `SearchResult` key
  sets match the served samples.
- `fetch.test.ts`: a search row and a `latest` without `status` normalise
  to `null`.
- `LibraryOverviewHub.test.tsx`: a ramp type's card shows the stage chip
  with the sentence-cased status; a non-ramp type's card shows no chip even
  with a status; a ramp type with `latest.status: null` shows none; a ramp
  type shows no chip while declarations are pending.
- `SearchResultsPanel.test.tsx`: the same four cases for rows.

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:visualiser` and `mise run test:integration:visualiser` pass
- [x] `mise run test:unit:frontend` passes (inner loop:
      `--filter 'LibraryOverviewHub|SearchResultsPanel|fetchLibraryStructure|fetchSearch|server contract'`)
- [x] Affected baselines (the library landing in `tokens.spec.ts`)
      regenerated and reviewed; `mise run test:e2e:visualiser:docker` passes
- [x] `mise run check` exits 0

#### Manual Verification

- [x] The library landing shows a ramp chip on the Topic research card
      only; sidebar search for a set title shows its chip on the manifest
      row only.

#### Progress

Implemented. Deviations from the steps above:

- The status is read once, by `IndexEntry::status()`, which the status
  facet now uses too.
- The D5 rule lives in one component, `RampStatusBadge`, that both the
  landing card and the search row render, rather than being repeated in
  each.
- The frontend contract test pins every file's modification time, since
  the library structure sample carries the seeded documents' `modifiedAt`.
- The chip sits 6px under the "latest ·" line and 3px under a search
  row's sub-line, as the prototype places it; each margin is an
  `EXCEPTIONS` entry. `AC5_FLOOR` is unchanged.
- The library landing baselines (light and dark) differ by under the
  spec's 5% tolerance, so a plain update kept them; they were deleted and
  regenerated so they show the chip.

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
text (`--size-130`); truncation per prototype `app.css:155-165`:

```css
.breadcrumbs {
  min-width: 0;
  overflow: hidden;
}

.list {
  min-width: 0;
  overflow: hidden;
  white-space: nowrap;
  font-size: var(--size-130);
}

.crumb {
  flex: 0 1 auto;
  min-width: 2.5em;
  max-width: 240px;
  overflow: hidden;
}

.crumb:last-child {
  flex-shrink: 100;
  max-width: none;
}

.link,
.current {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.sep {
  flex: none;
}
```

`2.5em` and `240px` are counted `EXCEPTIONS` entries citing the prototype.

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
rule and icon colour (prototype `app.css:1398-1401`), drawn with the
`alert` icon as the export's toast is, announced politely, and given the
visually hidden severity prefix `"Warning: "` in `SEVERITY_PREFIX`, so its
severity does not rest on colour.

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

- `Breadcrumbs.test.tsx`, in a new `describe("Breadcrumbs truncation")`:
  every crumb has a `title` equal to its text; separators are the chevron
  icon and hidden from assistive tech.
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
- `Toaster.test.tsx`: a `warn` toast renders with `data-kind="warn"` and
  the `alert` icon in the polite region, and reads "Warning: Document
  deleted" to assistive tech.

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:frontend` passes (inner loop:
      `--filter 'Breadcrumbs truncation|RootLayout|Sidebar|useExternalEditToast|externalEditMessage|external-edit|Toaster'`)
- [x] `mise run test:e2e:visualiser --filter navigation` passes
- [x] Every existing baseline showing the top bar or sidebar (crumbs, zero
      counts) regenerated and reviewed; `mise run test:e2e:visualiser:docker`
      passes
- [x] `mise run check` exits 0

#### Manual Verification

- [x] On a narrow window a long member URL truncates crumbs with
      ellipses, last crumb first, and the controls never leave the top bar.
- [x] The browser tab reads "Accelerator · Visualiser" on every route.

#### Implementation Notes

- **The last crumb takes the remaining width** (`flex: 1 1 0`) instead of
  the prototype's `flex-shrink: 100`. With proportional shrinking every
  earlier crumb lost a fraction of a pixel and showed an ellipsis
  ("Libra…") while the last crumb was still wide; now earlier crumbs keep
  their full text until the last has shrunk to its 2.5em floor. The
  navigation spec pins it: at 900px the "Library" and set-id crumbs are
  not truncated.
- **The breadcrumb sits in a `crumbs` slot** in `Topbar.tsx`
  (`flex: 0 1 auto; min-width: 0`, hidden when empty); every other top-bar
  child takes `flex: none` through `.topbar > *`, so `Brand`, `OriginPill`
  and `SseIndicator` needed no change.
- **The crumb `title` sits on the `<li>`**, so hovering the separator or
  the text shows the full crumb.
- **The sidebar always renders its count.** `LibraryDocType.count` is a
  required number, so "whenever it is a number" is every type; the old
  "count missing" test, whose helper turned a missing count into 0, was
  removed.
- **`externalEditMessage` takes only `created` or `edited`**
  (`Exclude<ActionKind, "deleted">`); a deletion goes through
  `documentDeletedMessage`, so the old "was deleted while you were looking
  at it" wording cannot be produced.
- **The warn toast's alert icon is drawn inline in `ToastIcon`**, with the
  `Icon` registry's `alert` geometry, following the other kinds' inline
  SVGs (they carry the `toaster-icon` test id `Icon` does not accept).
- **`useTabTitle` subscribes to the router's `onResolved` event** and also
  titles the tab on mount.
- **`AC5_FLOOR` was not bumped**: the observed count (1626) was already
  well above the committed floor (1533), and leaving the line alone keeps
  the parallel phases' merges clean.
- **No baseline needed regenerating**: every existing visual-regression
  spec passed against the changed chrome within its `maxDiffPixelRatio`,
  so `--update-snapshots` would rewrite nothing.

---

## Phase 4: One Link System and the Design-System Links Demo

**Independent.** Can run in parallel with Phases 1, 2, 3 and 5.

### Overview

Cancel hover underlines globally, give every inline text link one look
(D15), and bring wikilinks, frontmatter links, markdown body links and the
remaining underlining links onto it. The export's two link kinds are the
inline link (`.ac-link`) and the row link; a command link is a top-bar
button (prototype `app.css:968-985`).

### Changes Required

**File**: `cli/visualiser/frontend/src/styles/global.css`
**Changes**: the element reset (prototype `app.css:108-111`):

```css
a:hover {
  text-decoration: none;
}
```

**File**: `cli/visualiser/frontend/src/components/InlineLink/InlineLink.tsx`,
`InlineLink.module.css` (new)
**Changes**: `InlineLink` renders a router link for an in-app target and
an `<a>` otherwise, with the inline look:

```css
.inlineLink {
  color: var(--ac-accent);
  text-decoration: none;
  border-bottom: 1px dashed currentColor;
  border-radius: var(--radius-2);
  transition: background 120ms ease;
}

.inlineLink:hover {
  background: var(--ac-accent-faint);
}

.inlineLink:focus-visible {
  outline: 2px solid var(--ac-accent);
  outline-offset: 2px;
}

@media (prefers-reduced-motion: reduce) {
  .inlineLink {
    transition: none;
  }
}
```

The `1px` and `2px` widths follow the existing focus-ring and wikilink
rules' counted `EXCEPTIONS`.

**File**: `cli/visualiser/frontend/src/styles/wiki-links.global.css`
**Changes**: the resolved `.wiki-link` takes the same colour, dashed rule,
hover tint, focus ring and reduced-motion rule, plus the export's own
wikilink look: monospace at `0.92em` with `0 2px` padding (prototype
`app.css:964`). No new unscoped stylesheet is added.

**File**: `components/MarkdownRenderer/wiki-link-plugin.ts`
**Changes**: a resolved wikilink's `hProperties.className` includes
`wiki-link`.

**File**: `components/MarkdownRenderer/MarkdownRenderer.tsx`
**Changes**: an `a` component override renders every non-wikilink
markdown link as `InlineLink`.

**File**: `components/FrontmatterTable/FrontmatterTable.module.css`,
`FrontmatterTable.tsx`
**Changes**: value links render as `InlineLink`; drop the `--ac-accent-2`
hover recolour and the module's own link rules.

**Files**: `lifecycle/LifecycleClusterView.module.css`,
`DevDesignSystem/DevDesignSystem.module.css`
**Changes**: remove the hover underlines.

**File**: `components/DevDesignSystem/DevDesignSystem.tsx`
**Changes**: "Link" becomes "Links": an inline link (`InlineLink`), a
wikilink, the ds-link button, a row link ("Row link" / "whole row is the
target · hover surface"), a command link ("‹ Command link") and the
caption "No link is underlined on hover." (prototype `view-dev.jsx:591-610`).

### Tests first (red)

- `InlineLink.test.tsx` (`InlineLink`): an in-app target renders a router
  link, an external one an `<a>`; both carry the inline-link class.
- `wiki-link-plugin.test.ts`: a resolved wikilink carries `wiki-link`.
- `MarkdownRenderer.test.tsx`: a `[text](url)` link renders as
  `InlineLink`; a wikilink keeps `wiki-link` and no inline-link class.
- `FrontmatterTable.test.tsx`: a value link renders as `InlineLink`.
- `global.test.ts`, in a new `describe("link system")`: `a:hover` sets
  `text-decoration: none`; no `*.module.css` declares
  `text-decoration: underline` under `:hover`; the `*.global.css` files
  are exactly `global.css`, `code-syntax.global.css` and
  `wiki-links.global.css`, so no new unscoped stylesheet appears.
- `DevDesignSystem.test.tsx`: a "Links" heading, the inline, row and command
  links and the caption exist; update the `[data-btn]` count.
- `e2e/dev-design-system.spec.ts`: hovering the inline link gives a
  computed `text-decoration-line` of `none` and an `accent-faint`
  background.
- `e2e/wiki-links.spec.ts`: hovering a markdown body link in a document
  gives the same computed look.

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:frontend` passes (inner loop:
      `--filter 'InlineLink|remarkWikiLinks|MarkdownRenderer|FrontmatterTable|DevDesignSystem|link system|AC4|color-mix'`)
- [x] `mise run test:e2e:visualiser --filter 'dev-design-system|wiki-links'` passes
- [x] Every existing baseline that shows a link (document views,
      frontmatter, lifecycle cluster) regenerated and reviewed;
      `mise run test:e2e:visualiser:docker` passes
- [x] `mise run check` exits 0

#### Manual Verification

- [x] No link anywhere underlines on hover; markdown body links,
      wikilinks and frontmatter links share the dashed look, tint and focus
      ring, and wikilinks stay monospace.

#### Implementation Notes

Deviations and decisions made while implementing this phase. They belong
in the plan's Decision Log, which is added when the phases are merged (this
phase edits only its own section, to keep the parallel merge clean).

- **In-app target**: `InlineLink` treats an `href` starting with a single
  `/` as in-app (a router `Link`); anything else, including `//host`,
  relative paths and `#hash`, renders a plain `<a>`. Enforced at
  `components/InlineLink/InlineLink.tsx` — `function isInAppTarget(href:
  string): boolean {`; pinned by `InlineLink.test.tsx`.
- **Wikilinks stay plain anchors.** The markdown `a` override keeps a
  resolved wikilink (class `WIKI_LINK_CLASS`, now exported from the
  plugin) as an `<a>` styled by `wiki-links.global.css`, so its own
  monospace look is not mixed with the inline link class.
- **Frontmatter value links route in-app**, so `FrontmatterTable`'s
  linkify tests now render inside a test router.
- **The wikilink look is guarded by comparison**: a `link system` test
  requires `.wiki-link`'s rest, hover and focus declarations to include
  `InlineLink`'s, so the two cannot drift.
- **`0.92em` wikilink size** is the first `FONT_SIZE_LITERAL_EXCEPTIONS`
  entry; the exception lookup now keys files by their `src/`-relative
  path, as `EXCEPTIONS` does.
- **Links demo**: `[data-btn]` now marks only buttons (six); the links
  live under `data-testid="ds-links"`. The row link reuses the demo's
  related-row text styles with `Glyph` at 24px (the component's nearest
  size to the export's 22px); the command link is the demo's bordered
  topbar button as an anchor.
- **Body-link fixture**: `notes/2026-02-01-second-note.md` gains a
  markdown link to the first plan, for the `wiki-links` hover spec; no
  visual-regression view shows that note.
- **`AC5_FLOOR` not bumped**: the floor (1533) already sits well below
  the observed count (1629 before this phase), and every parallel phase
  bumping the same line would conflict at merge; bump it once after the
  merge.
- **Baselines**: `test:e2e:visualiser:docker:update` rewrote only the two
  code-syntax `diff` baselines (a 1px height shift from the taller Links
  demo). The document, frontmatter and lifecycle baselines that show a
  link still pass within their `maxDiffPixelRatio: 0.05` budget, so the
  update task (which rewrites only failing snapshots) left them as they
  were; Phase 10's baselines capture the new link look.
- **Manual verification** was run as a throwaway Playwright probe against
  the e2e server: wikilink, frontmatter and body links all compute
  `text-decoration-line: none`, a dashed accent rule, the accent-faint
  tint on hover and a 2px accent focus ring; wikilinks compute Fira Code
  at 0.92em; the lifecycle eyebrow link no longer underlines.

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
**Changes**: readers that return what they read, so no caller re-parses:

```ts
export type MarkLook =
  | { look: "neutral" | "quiet" | "strong" | "accent" }
  | { look: "green" | "amber" | "red" }
  | { look: "stage"; stage: number };

export type SectionContent =
  | { holds: "groups"; groups: PageGroup[] }
  | { holds: "entries"; entries: PageEntry[] }
  | { holds: "nothing" };

export function markLookOf(tone: unknown): MarkLook;
export function noticeToneOf(tone: unknown): KnownNoticeTone;
export function pipOf(pip: unknown): KnownPip | null;
export function tokenStyleOf(style: unknown): KnownTokenStyle | "plain";
export function revealOf(reveal: unknown): "while-open" | "always";
export function spansOf(text: unknown): ReadableSpan[];
export function sectionContentOf(section: PageSection): SectionContent;
export function groupHoldsEntries(group: PageGroup): boolean;
```

`spansOf` reads a bare string span as plain text, an object span as its
`text` when that is a string, and drops anything else; `code` spans are
monospace and `link` spans link to a member. A section holds nothing when
both `groups` and `entries` are `null` or absent, or when the list it
holds is empty — the topic page sends a zero-finding Findings section as
`groups: []` and a report-less Reports section as `entries: []`, each with
its `empty` (`topic_page.rs:216-288`). A group with `entries: []` shows its
`empty` the same way.

#### 2. Member links

**File**: `cli/visualiser/frontend/src/api/library-document-address.ts`
**Changes**: `setMemberLink(type, setId, setRelativePath): SetMemberLink`
gives every set-relative path, the root's included, the member route
(`/library/$type/$documentId/$`): on a set page the set's own URL opens
the default member, so the manifest must be reachable at
`{setId}/manifest.md`, which `resolveSetMemberAddress` already resolves as
the root. It is the only place a document's set-relative `href` becomes a
route; entry-point types keep `libraryLink`'s listed route for their
root.

**File**: `routes/library/set-page/set-member-links.tsx` (new)
**Changes**: a `SetMemberLinks` context the page provides with
`linkToMember(path)`, so primitives take a set-relative path and render
it through `LibraryLinkTo`, and tests supply a stub.

#### 3. Components

All under `routes/library/set-page/`, each with a `*.module.css` built from
prototype `app.css:2013-2333` under the style gates (Implementation
Approach): font sizes from `--size-*` (marks are set at `--size-105`),
spacing from `--sp-*`, radii from `--radius-*`, and each remaining
off-scale box dimension (the marks' 22px height among them) a counted
exception.

- `PageText.tsx` — renders `Text`; a link span is a member link.
- `Mark.tsx` — `markLookOf(tone)`: the named looks use the mark looks over
  `--ac-mark-*` tokens; a stage renders
  `<Chip variant={lifecycleStageVariant(stage)}>`. A `pip` draws a filled,
  hollow or faded dot before the text; a `detail` renders the split look
  (`text | detail`); an `href` makes the mark a member link.
- `Notice.tsx` — tone `neutral` | `warn` | `error` with a left rule;
  `role="alert"` for `error`, `role="status"` otherwise; optional title,
  body text, optional member link.
- `NavigationEntry.tsx` — a link entry (`href` non-null) is a row link with
  label, right-aligned mono `path`, `tag`, tokens, marks, notes and
  `details` (heading plus dash list); `aria-current="page"` when its href is
  the open member. A note entry (`href` null) is the boxed empty card, label
  as title above its notes. Children render when `reveal` is `always`, or
  `while-open` and the entry or a descendant is open; the child list is
  labelled by its parent (D8).
- `NavigationGroup.tsx` — tag, heading, subheading, entries or `empty`.
- `NavigationSection.tsx` — mono uppercase `h2`, count when non-null, note,
  then what `sectionContentOf` says it holds, or the `empty` card.
- `isOpenWithin(entry, openPath)` in `navigation-entry.ts` decides
  `while-open` reveal and is unit-tested on its own.

#### 4. Tokens

**File**: `styles/global.css` (three blocks), `styles/tokens.ts`
**Changes**: `--ac-mark-green`, `--ac-mark-green-bg`, `--ac-mark-green-bd`,
and the same for `amber` and `red`, light and dark values from prototype
`app.css:2020-2033` (D6), in `LIGHT_COLOR_TOKENS` / `DARK_COLOR_TOKENS`.

#### 5. Guard

**File**: `api/testing/library-addressing-boundary.ts` and its test
**Changes**:

- every module under `/routes/library/set-page/` is set-agnostic (D7),
  as are the `api/` modules the D7 addendum lists;
- a rule banning, in every set-agnostic module, each status of the
  contract fixture's declared `statusRamp`s and each label text of its
  `topicPage` and `untrustedTopicPage` (mark texts, section and group
  titles, notice titles, empty-state titles), whether quoted as a string
  literal or written as JSX text (`>label<`, whitespace allowed);
- each breach names the label, where it came from and the remedy, for
  example "`set-page/SetHeader.tsx` writes the label 'Unmatched findings'
  from the contract's topicPage; set page text must come from the served
  document".

### Tests first (red)

- `tolerance.test.ts` (`markLookOf`, `noticeToneOf`, `pipOf`,
  `tokenStyleOf`, `revealOf`, `spansOf`, `sectionContentOf`): each
  fallback in the spec's Tolerance list — an unknown mark tone and notice
  tone are `neutral`; `stage-3` is stage 3 and `stage-9` neutral; an
  unknown pip is none; an unknown style is plain; an unknown reveal is
  `always`; a string span, an object span with string `text`, and an
  object span without are read as the spec says; a section with neither
  key, with `groups: []`, or with `entries: []` holds nothing.
- `setMemberLink` in `library-document-address.test.tsx`: a set-relative
  path becomes the member route, and so does the root's path, which
  resolves back to the root.
- `Mark.test.tsx` (`Mark`): every known tone yields its look; `stage-3`
  renders the `lifecycle-stage-3` chip; `pip: "filled"` draws a filled
  dot; `detail` renders both parts; `href` renders a link to the member
  route.
- `Notice.test.tsx` (`Notice`): `error` is an alert, `warn` and `neutral`
  are status; title, body and link render.
- `NavigationEntry.test.tsx` (`NavigationEntry`, `isOpenWithin`): active
  entry has `aria-current="page"`; a `while-open` child shows only while
  the entry or a descendant is open; an `always` child always shows; a
  note entry renders as a card with its label above its notes; details
  render as a headed list.
- `NavigationSection.test.tsx` (`NavigationSection`): count shown when
  non-null and hidden when `null`; a section with neither key, with
  `groups: []` or with `entries: []` shows its `empty`; a group with
  `entries: []` shows its `empty`.
- `every-element.test.tsx` (`every element`): render every section of the
  contract's `everyElement` document and assert each element, tone, pip,
  style, reveal and notice tone appears; render a mutated copy with an
  unknown mark tone, notice tone, pip, style, reveal, span and a
  sectionless section and assert the tolerance outcomes.
- `library-addressing-boundary.test.ts` (`libraryAddressingViolations`):
  a set-page module quoting `"researching"`, or writing
  `<h2>Unmatched findings</h2>`, breaches with the worded message; the
  same module without them passes; a set-page module is set-agnostic
  without being listed by filename; the derived ban list holds the five
  ramp statuses and "Unmatched findings".
- `api/library-addressing-boundary.test.ts` (`library addressing
  boundary`): the scanned sources include `Mark.tsx`, `tolerance.ts`,
  `status-variant.ts` and `use-status-ramp.ts`, and each is set-agnostic.
  Phases 6 and 8 extend this test for the modules they create.
- `global.test.ts`: the nine mark tokens exist in all three theme blocks
  and in `tokens.ts`.

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:frontend` passes (inner loop:
      `--filter 'markLookOf|noticeToneOf|pipOf|tokenStyleOf|revealOf|spansOf|sectionContentOf|setMemberLink|Mark|Notice|NavigationEntry|isOpenWithin|NavigationSection|every element|libraryAddressingViolations|library addressing boundary|AC4|color-mix|tokens'`)
- [x] `mise run check` exits 0

#### Manual Verification

- [x] None beyond review; the primitives are not yet reachable.

#### Implementation Notes

Deviations and decisions made while implementing this phase; the ones a
reasonable engineer could have made differently are DL30–DL35 in the
Decision Log.

- **Mark looks** (DL31): `quiet`, `strong` and `accent` take the export's
  unassigned, reopened and researched-pair looks; a stage renders
  `Chip`, wrapped so the set page's 22px badge height applies to it.
  `Mark.module.css` joins the pill-radius allow-list.
- **No nested anchors** (DL32): an `InsideLink` context, provided by a
  navigation entry's link, makes `PageText` render a link span as text
  and `Mark` drop its own link, so `everyElement`'s linked marks and
  link-span labels inside a link entry stay valid HTML.
- **Entry layout** (DL33): a tagged entry leads with its tag and tokens,
  then its label; an untagged one leads with label and path, then tokens.
  Note entries and a section's `empty` share one `NoteCard`.
- **`Notice`** takes optional `children` after its link, for Phase 6's
  chrome states (`BackToSet`). Its warn and error fills use the status
  `color-mix` family at 8% over `--ac-bg` (the export's translucent 6%
  fills are not an allowed `color-mix` family), and its radius is
  `--radius-6` (the export's 5px has no radius token). Neutral shows the
  `doc` icon, warn and error `alert`.
- **Guard** (DL34, DL35): the ban list also takes a note entry's plain
  label (a note entry is how a section shows an empty state) and every
  checklist chip's text. `status-variant.ts` may write `complete`, which
  its shared lexicon colours for every rampless type. The `api/` modules
  are listed by basename (`/status-variant.ts`), as the guard's other
  filenames are.
- **Tests**: `src/test/set-page.tsx` gives `renderInSet` and
  `memberHref` over a stub `SetMemberLinks`; `PageText.test.tsx` was
  added. `every-element.test.tsx` was written after the primitives it
  composes and passed on its first run.
- **`AC5_FLOOR` not bumped**: the coordinator bumps it after the merge.

---

## Phase 6: The Set Page

**Depends on Phase 5.**

### Overview

Route set-page types to the renderer, fetch the set and its view, lay out
the navigation beside the open member with the export's scrolling, and
render the header, banner, default member, member view, not-found state,
set-level error, unrecognised member and plain listing. Build the runtime
fixture harness, and write the end-to-end specs for every file-level
criterion this phase implements.

### Changes Required

#### 1. Data

**File**: `cli/visualiser/frontend/src/api/query-keys.ts`

```ts
setView: (type: DocTypeKey, setId: string, view: SetView) =>
  ["set", type, setId, "view", view.name] as const,
```

**File**: `cli/visualiser/frontend/src/api/fetch.ts`
**Changes**: `fetchSetView(view: SetView): Promise<SetPageDocument>` over
`view.href`; a non-2xx is a `FetchError`. `pageViewOf(set)` names the
rule that a set type's first view is its page, so the key and the request
come from one value.

**File**: `cli/visualiser/frontend/src/api/query-client.ts`
**Changes**: `createQueryClient(overrides?)` builds a client with the
production defaults (`staleTime: Infinity`, `retry: 1`), and the app's
`queryClient` is `createQueryClient()`. Every set-page test builds its
client through it, overriding only `retry` and `retryDelay`, so tests and
production agree on what a stale query is.

**File**: `cli/visualiser/frontend/src/api/library-document-steps.ts` (new)
**Changes**: `useListedDocumentStep` and `useSetMemberStep` move here from
`use-library-document.ts`, which imports them. The set step is
parameterised by the set to read rather than by address kind, so it also
reads the set on the set's own URL. The listed step reports the docs
listing's standing, so a set absent from the listing is `missing` only
once the listing is settled, and still resolving while it is awaiting.

**File**: `cli/visualiser/frontend/src/api/cache-standing.ts` (new)
**Changes**: how far a cached query can be trusted (D18):

```ts
export type CacheStanding = "current" | "awaiting" | "failed";

export function standingOf(
  query: Pick<
    UseQueryResult,
    "isEnabled" | "isStale" | "status" | "fetchStatus"
  >,
): CacheStanding;

export function isSettled(standing: CacheStanding): boolean;
```

`current` when the query is enabled, its status is `success` and it is
not stale, which under the client's `staleTime: Infinity` means its data
is not invalidated (TanStack reports every disabled query as not stale,
hence the other two conditions); `failed` when its status is `error` and
no fetch is in flight; `awaiting` otherwise. `isSettled` is every
standing but `awaiting`.

**File**: `cli/visualiser/frontend/src/api/use-set-page.ts` (new)
**Changes**: `useSetPage(address)` resolves the root through those
steps, fetches the set, then its page view when `set.views` is non-empty:

```ts
export type SetPageLookup =
  | { status: "resolving" }
  | { status: "unreadable"; error: unknown }
  | { status: "missing"; missing: MissingDocument }
  | {
      status: "listing";
      set: SetResponse;
      memberPath: string | null;
      setStanding: CacheStanding;
    }
  | {
      status: "presented";
      set: SetResponse;
      page: SetPageDocument;
      memberPath: string | null;
      setStanding: CacheStanding;
      pageStanding: CacheStanding;
    };
```

`memberPath` is the address's member path, or `null` on the set's own URL.
`missing` means the set itself is absent. Each standing is `standingOf`
its query. Cached data is returned straight away, whatever its standing,
so neither navigating within the set nor a live refetch shows loading. A
set or view request that fails with no cached data makes the lookup
`unreadable`; a failed refetch over cached data keeps it (D17), except
that a set request answering 404 (`isGoneFromServer`) makes the lookup
`missing` at once, so deleting the whole set never passes through the
removed state.

**File**: `cli/visualiser/frontend/src/api/use-default-member-latch.ts` (new)
**Changes**: the default member the set URL opens (D10):

```ts
export type LatchedDefault =
  | { latched: "pending" }
  | { latched: "member"; set: SetKey; path: string }
  | { latched: "none" };

export interface DefaultMemberLatch {
  latchedDefault: LatchedDefault;
  release: () => void;
}

export function useDefaultMemberLatch(
  lookup: SetPageLookup,
): DefaultMemberLatch;
```

`SetKey` is the set's type and id, taken from the address. In the
`presented` state it latches the page's `defaultMember` the first time a
`current` page names one, and holds it while the lookup stays on the same
set's own URL. A `null` default never latches: while the page is current
and names none the latch reads `none`, so a repaired set-level error
opens its new default as soon as the refetched page names it. A non-null
`memberPath`, another set, or `release()` lets it go, and the next current
page latches again. The outcome is derived during render, never in an
effect: a latch taken for another set reads as `pending`, and an
unlatched default with a `current` page returns that page's default in the
same render, so no render pairs one set's default with another's lookup.
Every other lookup state reads as `pending`. The held value is React
state keyed by `SetKey`, the next value computed purely from it and the
current lookup and set during render only when it differs (the
adjust-state-while-rendering pattern), never a ref written in render.

**File**: `cli/visualiser/frontend/src/api/open-document.ts` (new)
**Changes**: `listsMember(set, path)`, true when the path is the set
response's root (`manifest.md` included) or one of its document members,
is the one membership rule every caller uses. Two pure functions (D16).
`openPathOf(lookup, latchedDefault)` gives `{ open: "path"; path }` for
the member path, else, in the `listing` state, for the root's
`setRelativePath`, else for the latched default, whatever the page
standing; `{ open: "none" }` when the latched default is `none`, or,
with nothing latched, while the cached page names no default whatever
its standing (a `null` default swaps no document, so it never waits);
`{ open: "unreadable" }` while the default is unlatched and
`pageStanding` is `failed`; and `{ open: "pending" }` while it is
otherwise unlatched. `openDocumentOf(lookup, openPath)` shows `loading`
for a pending path; `unreadable` for an unreadable one; `member` when the
cached set response `listsMember` the path, whatever its standing;
`no-member-at` when it does not and the set standing is settled, and
`loading` before that; and `nothing` for no open path.

**File**: `cli/visualiser/frontend/src/api/use-open-document.ts` (new)
**Changes**: `useOpenDocument(address)` composes the chain once: lookup,
latch, open path, the member's body query, (Phase 8) presence, then
`openDocumentOf`. It returns `{ lookup, openDocument, openMember, body,
watchedMember, releaseDefault }`. `openMember` is the project path
(`set.directory/path`) of `openPathOf`'s `{ open: "path" }`, whether or
not that path turns out to be a member, else `null`; `watchedMember` is
`openMember` while `OpenDocument` shows `member` (and, from Phase 8,
`removed`), else `null`, and is what `SetPage` publishes. `body` is the
body query's `{ content, etag, standing }`. It alone owns the body
query. Everything
that resets when the reader moves to another member (presence, the
document pane's scroll reset, the reading place, the held body
composition) is keyed by `openMember`, never by the set-relative path,
because every topic set shares paths such as `brief.md` and `SetPage`
stays mounted across sets. `SetPage` is its only caller.

**File**: `cli/visualiser/frontend/src/api/open-set-member.tsx` (new)
**Changes**: the `OpenSetMember` context (D16). `RootLayout` provides it
above the outlet and the toasts, holding `{ setPage: "absent" }` by
default. `SetPage` calls `usePublishOpenSetMember(watchedMember)` with
whatever `useOpenDocument` gives, and the hook publishes
`{ setPage: "mounted"; watchedMember }` in a layout effect, so the toasts
never watch another document after the first paint; it restores `absent`
on unmount. `useOpenSetMember()` reads it.

**File**: `cli/visualiser/frontend/src/api/use-active-doc-relpath.ts`
**Changes**: when `useOpenSetMember()` is `mounted`, the active document
is its `watchedMember` (or `undefined` for `null`), so it is exactly the
member the document area shows (or, from Phase 8, the removed one). When
it is `absent`, the hook behaves as today. It never computes a set page's
open member and never consults declarations for this. `useLibraryDocument`
gains an `enabled` option, false while a set page is mounted, which
disables its queries. Its lookup shares the set page's query keys, so
before the publication lands it makes no request the set page does not
make itself.

#### 2. Dispatch

**File**: `cli/visualiser/frontend/src/routes/library/LibraryDocLayout.tsx`
**Changes**: when `setDeclarationOf(type)?.presentation === "set-page"`,
render `<SetPage />` for both the set URL and member URLs (no `<Outlet/>`);
otherwise keep today's behaviour. While declarations are pending, render
the loading page.

**File**: `cli/visualiser/frontend/src/test/doc-types.ts`,
`LibraryDocView.test.tsx`
**Changes**: the plain-member tests declare their `notes` set as
`entry-point` through `declareSets`, so they keep testing
`LibraryDocView`; add `serveSetView(type, setId, view)`, which serves a
supplied view through a `fetchSetView` spy and composes with
`declareSets`.

#### 3. Page

All under `routes/library/set-page/`, styled under the style gates:

- `SetPage.tsx` — reads `useOpenDocument(address)`; publishes the open
  member through `OpenSetMember`; provides `SetMemberLinks` and a
  `SetUrl` context holding the set URL, the back-link label and
  `releaseDefault`; renders `SetPageLayout`
  with `SetNavigation` and `DocumentArea`. `resolving` renders the loading
  page; `unreadable` the error state `LibraryDocView` shows for an
  unreadable document (D17); `missing` the existing document not-found
  state, including when the whole set is deleted while a member is open
  (the settled design keeps that state).
- `SetPageLayout.tsx` — the grid `304px minmax(0,1fr)` (336px at
  ≥1536px), `height: 100%`, marked `data-set-page`; the navigation pane
  (`overflow-y: auto`, hidden scrollbar, sidebar background) and the
  document pane (`overflow-y: auto; scrollbar-gutter: stable`, inner
  column `max-width: 820px`), paddings from `--sp-*`. It provides the
  document pane's element through a `DocumentPane` context.
  `useDocumentPanePlace(openMember)`, which `DocumentArea` calls, owns the
  pane's scroll: it resets `scrollTop` to 0 when `openMember` changes
  (Phase 8 adds the reading place to the same hook).
- `DocumentArea.tsx` — renders the banner (a `Notice`) above whatever
  `OpenDocument` shows, switching exhaustively: `loading` → the loading
  state; `member` → `MemberView`; `no-member-at` → `MemberNotFound`;
  `unreadable` → the inline unreadable `Notice` (D17); `nothing` → the
  banner alone.
- `SetHeader.tsx` — `EyebrowLabel` glyph and type label inside a
  `data-slot="eyebrow"` wrapper (the slot the resolved-styles eyebrow spec
  reads), the title as a `SetUrlLink`, `header.marks` in a status
  row, `header.meta`.
- `SetNavigation.tsx` — `nav[aria-label="Set navigation"]` holding the
  header and `sections` through `NavigationSection`.
- `MemberView.tsx` — `article`: mono path line `{set.id}/{path}`, `h1` title
  (the member presentation's `title`, else the set response's `title`, else
  the file name), marks row, notes, then `MemberBody`. No aside and no
  header actions (settled; D9). A member absent from `members[]` presents
  the same way with no marks or notes.
- `MemberBody.tsx` — the body area, switching over a closed union of its
  states: `body.unreadable` as a `Notice`; a malformed-frontmatter
  member's raw file in a `<pre>` (D11); loading, while `useOpenDocument`'s
  `body` is `awaiting` with nothing cached; the inline unreadable `Notice`
  (D17) for a failed body request with nothing cached; else
  `FrontmatterTable` and the markdown body with its frontmatter stripped.
  A failed refetch over a cached body keeps that body.
- `MemberNotFound.tsx` — `Notice`-styled state, tone neutral, `role=status`:
  "No document at this path" / "`{set.id}` has no member at `{path}`.", and
  `BackToSet`.
- `SetUrlLink.tsx` — a link to the set URL, reading only the URL and
  `releaseDefault` from `SetUrl`; followed while the set URL is the
  current URL, it calls `releaseDefault` (D10), which also requests a
  failed view or open body again, so "‹ Back to …" on an unreadable
  notice retries.
- `BackToSet.tsx` — the command link "‹ Back to {label}", a `SetUrlLink`,
  reading the label from `SetUrl`.
  The label is the page's `header.title`; on a set with no view, the set
  response's `title`, else the set id.
- `PlainMemberListing.tsx` — for `views: []`: a navigation of the root and
  every document member by `setRelativePath`, no derived marks; the set URL
  opens the root.

**File**: `components/RootLayout/RootLayout.module.css`
**Changes**: `.main` gains `scrollbar-gutter: stable`;
`.main:has(> [data-set-page]) { overflow: hidden; scrollbar-gutter: auto; }`.
`data-scroll-root` stays on `main` for every other page.

#### 4. Runtime fixture harness

**File**: `cli/visualiser/frontend/e2e/topic-sets.ts` (new)
**Changes**: a typed builder and lifecycle for sets written under the
served fixture root (D13):

```ts
export interface TopicSetOnDisk {
  id: RuntimeSetId;
  files: Record<string, string>;
}

export function topicSet(name: string): TopicSetBuilder;
export async function writeTopicSet(
  request: APIRequestContext,
  set: TopicSetOnDisk,
): Promise<void>;
export async function removeTopicSet(set: TopicSetOnDisk): Promise<void>;
```

`topicSet(name)` mints `e2e-runtime-<name>-<unique suffix>`.
`TopicSetBuilder` offers `manifest({status, primary, roundCount})`,
`brief({sourceProfiles})`, `outline(rounds)`, `finding({question, profile,
round, depth, levels})`, `levelNote(...)`, `synthesis({roundsCovered})`,
`report({question, coverage, roundsCovered, gaps})` and `raw(path, text)`.
`writeTopicSet` writes the members, then the manifest, and waits until
`GET /api/sets/topic-research/{id}` lists every written path. Specs write
their sets in `beforeAll` and remove them in `afterAll`; a spec that
deletes or edits a file restores it in `finally`.

**Files**: `e2e/fixture-snapshot.ts`, `e2e/global-setup.ts`,
`e2e/global-teardown.ts`, `cli/visualiser/frontend/.gitignore`
**Changes**: setup and teardown delete every
`research/topics/e2e-runtime-*` directory before anything else; the
snapshot walks every committed topic-research set recursively, so it
covers every file, not only the manifest. The restore contract changes: a
snapshot key under a committed topic-research set is restored even when
the file is absent, recreating its directories, instead of being rejected
as unknown. The prefix is gitignored.

#### 5. End-to-end specs for this phase

**File**: `cli/visualiser/frontend/e2e/set-page.spec.ts` (new)
**Changes**: one test per work-item criterion that names files or
frontmatter and that this phase renders:

- navigation links and level-note reveal (finding open; level note loaded
  directly); `primary` defaults (synthesis, brief, missing → brief; no
  brief → manifest);
- each of the five statuses' labels; briefed and outlined empty states;
  stale synthesis (reopened, counts below, equal counts not stale);
- set-level error: unclosed frontmatter and `status: bogus` with the brief
  open; no brief → banner alone; a finding URL → finding with the banner;
- findings under focus areas: two findings one question; legacy
  `<nn>-<slug>.md`; whitespace and compatibility folding versus case and
  trailing `?`; a question asked in rounds 1 and 3; the unassigned
  profile; unmatched findings; depth 3 and unstamped depth 1; level notes
  `1`, `2-1`, `2-2`, `3-1-1` in order with level and follow-ups; no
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
- every member kind loaded directly; an unknown member path;
- scrolling: on a long member, scrolling the document pane leaves
  `main.scrollTop` at 0 and the navigation pane unmoved; opening another
  member puts the document pane back at the top.

**Files**: `e2e/set-member-routes.spec.ts`, `e2e/library-links.spec.ts`,
`tests/resolved-styles/fixture-coverage.spec.ts`
**Changes**: assert what the topic-research set URL and member URLs now
show (the default member's heading, the set navigation) instead of the
plain view. `tests/resolved-styles/detail-eyebrow-resolved-colours.spec.ts`
stays unchanged and passes through `SetHeader`'s eyebrow slot.

### Tests first (red)

Component tests (supplied documents, through the real router with
`renderAt`, on a client from `createQueryClient({ retry: false })` so the
cache behaves as in production):

- Dispatch (`SetPage dispatch`): a test-only type declared `set-page` with
  a supplied view opens the set page at its set URL and at a member URL; a
  `set-page` type with `views: []` shows the plain member listing with its
  root open; an `entry-point` type renders `LibraryDocView`; pending
  declarations render the loading page, not `LibraryDocView`; on a
  `views: []` type an unknown member path shows "No document at this
  path" with "‹ Back to {title}" naming the set response's title, and
  with the title `null` "‹ Back to {set id}".
- Failure (`SetPage failure`): an unknown set id shows the existing
  document not-found state; a failing set response, and a set response
  whose view request answers 500, show the unreadable error state with the
  top bar and sidebar intact; on the set URL after the default has
  latched, a view refetch answering 500 keeps the navigation and the open
  default on screen; arriving at the set URL with a cached view that a
  change event invalidated while the reader was away, whose refetch
  answers 500, keeps the cached navigation and shows the inline
  unreadable notice, with its title and sentence, and "‹ Back to …" in
  the document area, not loading, and following "‹ Back to …" requests
  the view again and opens its default once it answers; a cached docs
  listing,
  invalidated and lacking a newly created set, shows the loading page and
  then that set, never the not-found state; a set request answering 404
  over a cached set shows the existing document not-found state; an open
  member whose body request answers 500 with nothing cached shows the
  inline unreadable notice in the body area, not loading, with exactly
  one `h1` on the page, and opening another member and then that one
  again requests its body afresh; one whose body refetch answers 500
  keeps the cached body.
- Navigation (`SetPage navigation`): given `topicPage`, the navigation
  shows each section's title, count and entries in order; level-note
  children are absent until their finding is open, present when the
  finding or one of its notes is open; with the brief as default,
  following the Manifest entry, and the banner's manifest link, opens the
  manifest with its entry marked current.
- Default member: the set URL opens `defaultMember`; given
  `defaultMember: null` and a banner, the document area holds the banner
  alone; when a re-requested view names another default, the open member
  does not change; given a cached view, invalidated as a change event
  leaves it, naming a default since deleted, the page opens the refetched
  view's default and never shows not-found; following the
  header title on the set URL after the view's default changed opens the
  new default.
- `cache-standing.test.tsx` (`standingOf`, against a real client from
  `createQueryClient({ retryDelay: 0 })`, fresh per test, keeping
  production's `staleTime` and `retry`): a fetched query is `current`; an
  invalidated one is `awaiting` while it refetches and `current` after; a
  request answering 404 or 500, with or without cached data, is
  `awaiting` between its first failure and its retry and `failed` once
  the retry is spent; a failed query invalidated again is `awaiting` while
  it refetches; a disabled query with no data, and a disabled query with
  invalidated data, are `awaiting`; `isSettled` holds for `current` and
  `failed` only.
- `use-default-member-latch.test.tsx` (`useDefaultMemberLatch`): it latches
  a current page's default and holds it across a re-requested view naming
  another; it stays `pending` while the page is invalidated and latches
  once the refetch lands; a current page naming no default reads `none`
  without latching, and a later current page naming one opens it;
  `release()`, a member
  path and another set each let it go and the next current page latches;
  the first render on another set's lookup never carries the old set's
  default; returning from a member URL to the set URL with a current page
  gives that page's default in the first render; a `resolving` lookup is
  `pending`; each case also holds under `StrictMode`.
- `open-document.test.ts` (`listsMember`, `openPathOf`, `openDocumentOf`):
  the root, `manifest.md` and each document member are listed and an
  unrecognised path is not; the member path wins over the default; in the
  `listing` state the root's path opens; with nothing latched, a cached
  page naming no default gives `{ open: "none" }` whether it is current
  or awaiting; a latched default with a `failed`
  page standing still opens its path; an unlatched default is `{ open: "pending" }` and
  shows `{ shows: "loading" }`, or `{ open: "unreadable" }` and
  `{ shows: "unreadable" }` when the page standing is `failed`; a path
  the cached set response lists shows `member` whatever the set standing;
  `manifest.md` shows the root as a member; an unlisted path shows
  `loading` while the set standing is `awaiting`, and `no-member-at` once
  it is `current` or `failed`; no open path shows `nothing`.
- Cache (`SetPage cache`): opening another member of the set requests no
  set response or view and never shows the loading state; a change event
  for another member of the set keeps the open member on screen while the
  set and view refetch; navigating set A, then set B, then set A without
  unmounting opens A's default, not B's; moving from A's `brief.md` to
  B's `brief.md`, with the pane's scroll box stubbed by a shared
  `stubScrollBox(element, box)` helper in `src/test/` (Phase 8 reuses it)
  and scrolled down, resets the document
  pane to 0 and never shows A's body under B; revisiting a member whose body is
  cached shows it at once with no request; a revisited member whose body
  a change event invalidated while away shows the cached body, then the
  refetched one.
- Loading (`SetPage dispatch`): while the first set or view request is in
  flight, with nothing cached, the loading page shows, and neither "No
  document at this path" nor `LibraryDocView` renders.
- Not-found: a member URL naming no member shows "No document at this
  path" and "`{set.id}` has no member at `{path}`." with the navigation
  present and "‹ Back to {header.title}" linking to the set URL.
- Banner: given `untrustedTopicPage`, the error banner is an alert above
  the open member, and above a member opened directly.
- Outline and brief states: supplied copies of `topicPage` marking the
  outline unreadable, the outline unrecognised, and the brief unrecognised
  show the note card in the outline's or brief's place with its path and
  reason text, and every finding in the unmatched group.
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
- `fetch.test.ts` (`fetchSetView`): a non-2xx is a `FetchError`.
- `use-active-doc-relpath.test.tsx` (`useActiveDocRelPath`): on a set-page
  type's set URL the active path is the default member's project path; on
  a member URL, that member's; `defaultMember: null` and an unknown member
  path give `undefined`; an entry-point type is unchanged; after the
  view's default changes and `SetPage` remounts, the active path still
  equals the member the document area shows; while a set page is mounted
  no docs or set request is made on the hook's behalf.
- `RootLayout.externalEdit.test.tsx` (`external-edit toast for a set
  member`): after leaving a set member for an entry-point document, a
  `deleted` event for the old member's path raises no toast and the active
  path is the new document's.
- `api/library-addressing-boundary.test.ts` (`library addressing
  boundary`): the scanned sources include `SetPage.tsx` and each `api/`
  module this phase creates, and each is set-agnostic.
- `use-doc-events.test.ts` (`dispatchSseEvent`): a change event of a set's
  doc type invalidates `queryKeys.setView(type, setId, view)`.
- Scrolling: `RootLayout.test.tsx` asserts `main` holds the set page
  marker while the set page is mounted; the end-to-end scrolling test
  above covers the CSS.
- The end-to-end specs listed above, each seen to fail against the plain
  `LibraryDocView` rendering first.

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:frontend` passes (inner loop:
      `--filter 'SetPage|standingOf|useDefaultMemberLatch|listsMember|openPathOf|openDocumentOf|fetchSetView|useActiveDocRelPath|dispatchSseEvent|queryKeys|LibraryDocView|RootLayout|external-edit toast for a set member|library addressing boundary'`)
- [x] `mise run test:e2e:visualiser` passes as a whole (the new set-page
      spec, the updated specs, and the resolved-styles project)
- [x] `e2e/fixture-snapshot.test.ts` covers deleting leftover
      `e2e-runtime-*` sets, and restoring a member file deleted after a
      snapshot taken while it existed, in a nested directory
- [x] Every existing baseline the main pane's scrollbar gutter changes
      regenerated and reviewed; `mise run test:e2e:visualiser:docker` passes
- [x] `mise run check` exits 0

#### Manual Verification

- [x] Opening a topic-research set from the library shows the navigation
      beside the default member, with only the document pane scrolling.
- [x] A design inventory still opens in `LibraryDocView`.

#### Implementation Notes

Decisions a reasonable engineer could have made differently are DL40–DL52
in the Decision Log.

- Data: `createQueryClient`, `standingOf`/`isSettled`, `fetchSetView`,
  `pageViewOf`, `queryKeys.setView`, the extracted
  `library-document-steps.ts` (the listed step reports its standing; the
  set step answers `vanished` for a 404 before any cached data),
  `useSetPage`, `useDefaultMemberLatch`, `listsMember`/`openPathOf`/
  `openDocumentOf`, `OpenSetMember` with `useActiveDocRelPath` deferring
  to it, `useLibraryDocument`'s `enabled` option, `useOpenDocument`.
- Dispatch in `LibraryDocLayout`; the page (`SetPage`, `SetPageLayout`,
  `DocumentArea`, `SetHeader`, `SetNavigation`, `MemberView`,
  `MemberBody`, `MemberNotFound`, `UnreadableDocument`, `SetUrlLink`,
  `BackToSet`, `PlainMemberListing`), `.main:has(> [data-set-page])`.
- Component tests: `SetPage.test.tsx` (dispatch, layout, navigation,
  header, not-found, banner, member view, non-derivation, outline and
  brief states) and `SetPage.cache.test.tsx` (failure, default member,
  cache); `useActiveDocRelPath beside the set page`; `external-edit toast
  for a set member`; the boundary guard over every new module.
- Fixture lifecycle: `removeRuntimeSets` in global setup and teardown, the
  snapshot covering every file of a committed topic-research set and
  recreating a deleted one, the `e2e-runtime-*` prefix gitignored (in the
  root `.gitignore`, since the fixture root lies outside the frontend).
- Runtime fixture harness: `e2e/topic-sets.ts` (`topicSet` builder,
  `writeTopicSet`, `writeSetFile`, `removeTopicSet`), its builder pinned by
  `e2e/topic-sets.test.ts` under Vitest.
- `e2e/set-page.spec.ts`: 35 tests over every scenario of Changes
  Required §5, each seen to fail (all 35) with the dispatch to `SetPage`
  disabled, then pass with it.
- `set-member-routes.spec.ts` and `library-links.spec.ts` assert the set
  navigation on topic-research URLs; `fixture-coverage.spec.ts` names each
  detail route's layout (DL51).
- Verification: `mise run test:e2e:visualiser` passes as a whole (404
  tests); `mise run check` exits 0; both manual checks done on the dev
  stack against a temporary set written under `meta/research/topics/` and
  removed afterwards (the dev server only saw the new directory after
  `mise run dev:restart`, and was restarted again once it was removed).

Deviations:

- `.main` keeps `overflow-y: scroll` and gains no `scrollbar-gutter`
  (DL48).
- `Notice` is named by its title (DL49), so the states and banner are
  found by name.
- The test helper is `serveSetViews({ [href]: page })` rather than
  `serveSetView(type, setId, view)`; the set fixtures for set-page tests
  are `pagedNotesSet`/`plainNotesSet`/`presentedSet` in `src/test/`.
- The open body is exposed as `body.fetched` (`{ content, etag }` or
  `undefined`) with `body.standing`.
- `stubScrollBox` was not needed: jsdom keeps an assigned `scrollTop`, so
  the scroll-reset test assigns it directly. Phase 8 adds the helper if
  its reading-place tests need layout boxes.
- `releaseDefault` also invalidates every failed query under the set's key
  and the open body's key, so "‹ Back to …" retries.
- `SetPage.cache.test.tsx` and the `useActiveDocRelPath`/toast tests
  passed on their first run: the behaviour they pin was built under
  `SetPage.test.tsx` and the hook tests.
- `AC5_FLOOR` not bumped; no test required it.
- `TopicSetBuilder.finding` numbers findings by question in the order they
  are added and takes an optional `body`; `levelNote` takes the `.levels`
  directory, so an orphaned note is written with `raw`. A file can be
  bytes, for the unreadable (non-UTF-8) outline.
- The `misnamed` example is `findings/cost.md` (a finding without its
  number): a nested `reports/drafts/cost.md` is not listed by the set at
  all, so it cannot show a reason.
- The served view titles a manifest with no `title` by its file name and
  heads the set with its id, so `library-links.spec.ts` checks a research
  set's activity row by the set navigation's title (DL52), not a
  humanised heading.

---

## Phase 7: Line Replacements and the Outline Checklist

**Depends on Phase 6.** Can run in parallel with Phase 8.

### Overview

Apply a member's line replacements to the body fetched from `/api/docs`,
render the checklist block in their place and the rest as markdown, and
fall back as the spec and the work item require. Write the end-to-end
specs for the outline.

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

Rules, in order:

1. Split the content into lines as Rust's `str::lines()` does, the rule
   the server counts by: a line ends at `\n`, a `\r` just before it
   belongs to the line ending, and the empty remainder after a final `\n`
   is not a line.
2. If `body.etag` is non-null and differs from the fetched etag with its
   quotes removed, the whole content is one markdown part.
3. Otherwise drop a replacement whose `lastLine` exceeds the line count;
   a replacement whose block kind is unknown keeps its lines as markdown;
   the rest become checklist parts between markdown parts.
4. On every path, strip the frontmatter from the leading markdown part.

Each markdown part renders as its own markdown document, so a link
reference definition resolves only within its part; outline bodies use
inline links, and this is accepted.

**File**: `routes/library/set-page/use-member-body.ts` (new)
**Changes**: `useMemberBody(openMember, body, page)` composes the body
`useOpenDocument` owns; it fetches nothing. `page` is `{ page: "none" }`
on a set with no view, which gives plain markdown with its frontmatter
stripped, or `{ page: "presented"; presentation; pageStanding }`. While the
body or the view is `awaiting`, it keeps the last composition whose etags
agreed for the same `openMember`, so a live edit never shows the
checklist collapsing into raw markdown; it falls back to plain markdown
only once both are settled (`isSettled`) and still disagree. A change of
`openMember` discards the held composition: the new member shows the
loading state until its own body arrives, and its first composition
follows the rules above without waiting for the view. A failed body
request with nothing cached yields the unreadable outcome `MemberView`
shows (Phase 6); a failed refetch keeps the cached body's composition.

**File**: `routes/library/set-page/ChecklistBlock.tsx` (new)
**Changes**: the summary bar, then per group a `section` labelled by its
`h2` heading (when the heading is non-null) holding a card list; each item
a tick box (`aria-hidden` span, check icon when `checked`), `tag`, its
text, the renderer's own "ticked" / "unticked" (prototype
`view-research-set.jsx:109-110`), each `meta` text, and its `chips` as
marks in a list labelled by the item's text (`aria-labelledby`, D8). Pair
chips draw a pip dot, a divider before `detail`, and a member link when
`href` is set.

**File**: `routes/library/set-page/DocumentArea.tsx`, `MemberBody.tsx`
**Changes**: `DocumentArea` calls `useMemberBody` and passes its parts to
`MemberBody`, which renders them in order. `useMemberBody` keeps the same
parts reference while a composition is held.

**File**: `cli/visualiser/frontend/e2e/set-page.spec.ts`
**Changes**: outline tests, each seen to fail before this phase's code:
outline rounds and per-item checkbox state; researched, outstanding and
skipped pairs; the brief without `source_profiles`; the three
profile-suffix dashes and the default `web`; a pair chip linking to its
finding.

### Tests first (red)

- `member-body.test.ts` (`composeMemberBody`): a replacement of lines 5–9
  yields markdown, checklist, markdown with the right lines; an 8-line body
  ending in `\n` drops a 5–9 replacement and the same body with 9 lines
  keeps it; a differing etag yields plain markdown with its frontmatter
  stripped; a quoted fetched etag equal to the unquoted `body.etag` applies
  replacements; CRLF line endings count lines correctly; an unknown block
  keeps its lines; the frontmatter is stripped only from the leading part.
- `use-member-body.test.tsx` (`useMemberBody`): when the body is refetched
  before the view, and when the view is refetched before the body, the
  checklist is present at every render; when both settle with different
  etags, plain markdown shows; on first load with disagreeing etags, plain
  markdown shows with its frontmatter stripped; switching from the outline
  to a finding while the view refetches never shows the checklist under
  the finding; moving from one set's `outline.md` to another set's never
  shows the first set's checklist; a failed body with nothing cached
  yields the unreadable outcome; with a held checklist, a body refetch
  that fails keeps the checklist, and a view refetch that fails while the
  etags still agree keeps it too; `{ page: "none" }` gives plain markdown
  with its frontmatter stripped.
- `ChecklistBlock.test.tsx` (`ChecklistBlock`): summary, group headings,
  the exact texts "ticked" and "unticked", tags, meta and chips render;
  each group is a region named by its heading; each item's chips are a
  list named by its text; a chip with `href` links to its member; the tick
  box is hidden from assistive tech.
- `SetPage` component test (`SetPage outline`): given `topicPage`, opening
  `outline.md` shows the checklist in place of its round lines and the rest
  of the outline as markdown; a replacement with an unknown block kind
  leaves its lines rendered as markdown on the page.
- `SetPage live change`, written here if Phase 8 has landed: editing the
  outline while the view refetches keeps the heading being read at its
  offset once the held composition swaps.

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:frontend` passes (inner loop:
      `--filter 'composeMemberBody|useMemberBody|ChecklistBlock|SetPage outline|SetPage live change'`)
- [x] `mise run test:e2e:visualiser --filter set-page` passes
- [x] `mise run check` exits 0

#### Manual Verification

- [x] An outline renders by round with tick boxes and pair chips that link
      to their findings.

#### Implementation Notes

Decisions a reasonable engineer could have made differently are DL60–DL68
in the Decision Log.

- `member-body.ts`: `composeMemberBody` and `etagsAgree`, splitting lines
  as `str::lines()` does and keeping each line's ending in its markdown
  part, so CRLF bodies count and render as served.
- `use-member-body.ts`: `useMemberBody` returns a `ComposedBody`
  (`awaiting`, `unreadable`, or `parts` with the composed file's
  `content`, which a malformed member's raw view shows), and
  `memberBodyPageOf(lookup, presentation)` builds its `page` argument.
- `ChecklistBlock.tsx` draws the export's outline (`.ac-outline`,
  `.ac-oitem`); its chips are `Mark`s, which already draw the pip, the
  divider before `detail` and the member link.
- `DocumentArea` calls `useMemberBody` once, above the keyed
  `MemberView`, and passes the composition through `MemberView` to
  `MemberBody`, which renders the parts in order; Phase 8 can hand the
  same value to `useDocumentPanePlace`.
- `e2e/set-page.spec.ts` gains `set page outline` (six tests); the five
  this section lists were each seen to fail with the replacements
  disabled, then pass. `TopicSetBuilder.outline` takes an item's `dash`.
- Verification: the whole unit lane (3501 tests), `test:e2e:visualiser
  --filter set-page` (41 tests) and `mise run check` pass; the manual
  check was done on the dev stack against a temporary set under
  `meta/research/topics/`, removed afterwards.

Deviations:

- The `SetPage live change` test is not written here: Phase 8 had not
  landed in this workspace, so it falls to Phase 8.
- The `useMemberBody` test for a failing body refetch keeps the view's
  etag unchanged: with the view re-requested under another etag, both
  standings are settled (a failed request counts as settled) and the body
  shows plainly, as the rule above says.
- The tick box takes `--radius-4`, not the export's 5px (DL67).
- A linked mark drew the browser's underline; `Mark`'s link now resets it
  (DL68), pinned by a sixth outline test.
- `AC5_FLOOR` not bumped; no test required it.

Integration with Phase 8 (landed second here):

- [x] `DocumentArea` hands `useDocumentPanePlace` the composition's
      parts (DL80).
- [x] `SetPage live change` pins the held outline composition: the
      heading being read keeps its offset once the view's refetch swaps
      the edited outline in.
- [x] The live e2e spec checks the `arxiv` pair turning researched and an
      outline item's tick box updating.

---

## Phase 8: Live Change on the Set Page

**Depends on Phases 3 and 6.** Can run in parallel with Phase 7.

### Overview

The removed state, the reader's place kept by content on an external edit,
and navigation that follows additions and removals without a toast. The
view and set re-request on change events already (Key Discoveries). Write
the live end-to-end specs.

### Changes Required

**File**: `cli/visualiser/frontend/src/api/use-member-presence.ts` (new)
**Changes**: tracks the open path's presence from settled sightings
(D18):

```ts
export type MemberSighting = "unsettled" | "listed" | "unlisted";

export interface MemberEvidence {
  setStanding: CacheStanding;
  listedInSet: boolean;
  bodyStanding: CacheStanding;
  bodyGoneFromServer: boolean;
}

export function sightingOf(evidence: MemberEvidence): MemberSighting;

export type MemberPresence = "unseen" | "present" | "absent" | "removed";

export function useMemberPresence(
  openMember: string | null,
  sighting: MemberSighting,
): MemberPresence;
```

`listedInSet` is `listsMember` (Phase 6); `bodyGoneFromServer` comes from the existing
`isGoneFromServer` on the body query's error. `sightingOf` gives
`listed` when the set standing is `failed` and the body is `current`,
since the set response cannot be trusted over a body the server just
served; otherwise `unlisted` once the set standing is settled and the
path is unlisted, or
once both standings are settled and the body is gone; `listed` once both
are settled, the path listed and the body not gone; and `unsettled`
otherwise. An `unsettled` sighting changes nothing, so invalidated cache
never moves presence. Presence is keyed by `openMember`, the project
path, and derived during render: a presence stored for another open
member reads as `unseen`, and the current sighting's transition applies
in the same render, so no render shows one member's presence for
another. As with the latch, it is React state keyed by `openMember`,
updated during render only when it differs, never a ref written in
render. Transitions:

| From | Sighting | To |
|---|---|---|
| any | open member changes, or is `null` | `unseen` |
| `unseen` | `listed` | `present` |
| `unseen` | `unlisted` | `absent` |
| `present` | `unlisted` | `removed` |
| `absent` or `removed` | `listed` | `present` |

So a member saved by delete-and-rename returns to `present`, and a path
that was never a member is `absent`, never `removed`.

**File**: `cli/visualiser/frontend/src/api/open-document.ts`
**Changes**: `openDocumentOf(lookup, openPath, presence)` reads presence
alone for an open path: `removed` shows `removed`; `absent` shows
`no-member-at`; `present` shows `member`; `unseen` shows `member` when the
cached set response `listsMember` the path, and `loading` otherwise. The set
standing rule from Phase 6 moves into `sightingOf`. `useOpenDocument`
feeds `sightingOf` into the presence. `SetPage` keeps publishing a
`removed` path through `OpenSetMember`, so the toasts keep watching it.

**File**: `routes/library/set-page/MemberRemoved.tsx` (new)
**Changes**: warn state, `role=status`: "Document removed" /
"`{path}` was deleted from disk while you were reading it.", with
"‹ Back to {label}" (`BackToSet`). `{path}` is the removed member's
project path, the same string the "Document deleted" toast names, so one
deletion never shows under two paths; the export's view 8a shows the
set-relative path in both, a text-only difference accepted for the
baseline. `DocumentArea` renders it for
`removed`. The
URL is unchanged; the navigation (from the re-requested view) no longer
lists the member and marks nothing active.

**File**: `routes/library/set-page/use-document-pane-place.ts`
**Changes**: the hook from Phase 6 gains the reading place, so one hook
owns the pane's scroll:

```ts
export function useDocumentPanePlace(
  openMember: string | null,
  renderedBody: RenderedBody,
): void;
```

`RenderedBody` is the body content before Phase 7 and `useMemberBody`'s
parts after it, compared by reference. On scroll it records, for the current `openMember`, the topmost visible block
of the document pane (a heading, paragraph, list item or table) by its
text, its occurrence index among blocks with that text, and its offset from
the pane's top. When `renderedBody` changes under the same `openMember`,
from one defined value to another, it finds that occurrence of the same
text and restores the offset, leaving `scrollTop` alone when none
matches. A change of `openMember` clears the record and resets the pane
to the top. `DocumentArea` passes what the pane renders, so a held
composition restores when it swaps, not when the raw body arrives.
Whichever of Phases 7 and 8 lands second passes `useMemberBody`'s parts
and writes the `SetPage live change` test listed in both phases.

**File**: `cli/visualiser/frontend/e2e/set-page-live.spec.ts` (new)
**Changes**: live tests, each restoring its files in `finally` and waiting
on `activity-live-badge` as `e2e/library-links.spec.ts` does:

- adding an `arxiv` finding turns `arxiv` researched; a manifest `status`
  change and a `round_count` rise update the status and stale marks;
  ticking an outline item updates its box — all without a reload;
- adding documents and removing a member not being read updates the
  navigation with no toast in either toast region;
- editing the open member: new content appears, "External edit detected"
  names its path, and a heading in the lower half stays inside the document
  pane's viewport after a paragraph is inserted above it;
- deleting the open member at its member URL, and deleting the default
  member while it is open on the set URL: the URL is unchanged, the removed
  state links back, and "Document deleted" names its path.

### Tests first (red)

- `use-member-presence.test.ts` (`sightingOf`, `useMemberPresence`):
  each combination of standings, listing and body gone gives its sighting,
  a `failed` standing counting as settled, and a `failed` set standing
  with a `current` body giving `listed`; each row of the transition
  table, including removed → present when the member reappears, absent →
  present when it is created, and `null` open member → `unseen`; an
  `unsettled` sighting leaves every presence unchanged; a body standing
  `awaiting` over a prior 404 is `unsettled`; the first render after the
  open member changes from a `removed` one to a listed one is `present`,
  never `removed`; from a `removed` member, moving to another with an
  `unsettled` sighting gives `unseen` and with an `unlisted` sighting
  gives `absent`; the same two cases hold between members that share a
  set-relative path in different sets; each case also holds under
  `StrictMode`.
- `open-document.test.ts` (`openDocumentOf`): `removed` presence shows
  `removed`; `absent` shows `no-member-at`; `present` shows `member`;
  `unseen` shows `member` for a path the cached set response lists and
  `loading` for one it does not; `manifest.md` is listed.
- `use-active-doc-relpath.test.tsx` (`useActiveDocRelPath`): a `removed`
  member's path is still the active path.
- `api/library-addressing-boundary.test.ts` (`library addressing
  boundary`): `use-member-presence.ts` is scanned and set-agnostic.
- `SetPage` component test (`SetPage live change`): when the open member's
  body starts returning 404 and the set response drops it, "Document
  removed" and "`{path}` was deleted from disk while you were reading it."
  show with "‹ Back to {header.title}", `{path}` being the full project
  path the toast names, and the URL is unchanged; the
  navigation no longer lists it; on the set URL, when the default member is
  removed and the re-requested view names another default, the removed
  state shows rather than the new default, and following "‹ Back to …"
  (the same URL, so it releases the latch) then opens the new default;
  given a cached set response that lists a member, invalidated by its
  deletion, opening its member URL shows "No document at this path" once
  the set refetches, with no removed state and no toast; while the set
  and view refetch after an edit to another member, the open member stays
  on screen and never shows loading; with A's `brief.md` removed while
  open, opening B's `brief.md` shows B's body with no removed state;
  arriving at the set URL with a cached view, invalidated after its
  default was deleted, opens the refetched default with no removed state
  and no toast; on the set URL of a set with a set-level error and no
  brief, repairing the manifest so the refetched view names a default
  opens that default; deleting the whole set while a member is open shows
  the document not-found state and the removed state never renders, with
  the set and body 404s answered before the docs listing refetch.
- `RootLayout.externalEdit.test.tsx` (`external-edit toast for a set
  member`): a `deleted` event for a set page's open default member raises
  "Document deleted" naming its path; a `created` or `deleted` event for
  another member raises no toast.
- `use-document-pane-place.test.tsx` (`useDocumentPanePlace`, jsdom with
  layout boxes stubbed by `stubScrollBox`): with a heading recorded as topmost at offset 12,
  inserting a paragraph above it restores the pane so the heading is again
  at offset 12; with two headings of the same text, the recorded
  occurrence is restored; when no block matches, `scrollTop` is unchanged;
  when `openMember` changes to a member sharing that heading, nothing is
  restored and the pane is at the top.
- `SetPage live change`, written in whichever of Phases 7 and 8 lands
  second: editing the outline while the view refetches keeps the heading
  being read at its offset once the held composition swaps.
- The live end-to-end specs above, each seen to fail before this phase's
  code.

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:frontend` passes (inner loop:
      `--filter 'sightingOf|useMemberPresence|openDocumentOf|useActiveDocRelPath|useDocumentPanePlace|SetPage live change|external-edit toast for a set member|library addressing boundary'`)
- [x] `mise run test:e2e:visualiser --filter set-page-live` passes
- [x] `mise run check` exits 0

#### Manual Verification

- [x] Editing the open member on disk updates it in place, raises
      "External edit detected", and keeps the heading being read in view.
- [x] Deleting it shows "Document removed" and the "Document deleted"
      toast.

#### Implementation Notes

Decisions a reasonable engineer could have made differently are DL70–DL73
in the Decision Log.

- `api/use-member-presence.ts`: `sightingOf` and `useMemberPresence`,
  registered as set-agnostic in the boundary guard.
- `openDocumentOf(lookup, openPath, presence)`, with `projectPathOf(set,
  path)` naming the one project-path rule; `useOpenDocument` feeds the
  sighting into the presence and watches a `removed` member.
- `MemberRemoved` (a `warn` `Notice` named "Document removed") rendered by
  `DocumentArea` for `removed`.
- `use-document-pane-place.ts` holds `useDocumentPanePlace(openMember,
  renderedBody)`; `document-pane.tsx` keeps only the pane's context. The
  layout-box helper is `src/test/stub-scroll-box.ts`.
- Component tests: `use-member-presence.test.ts`,
  `use-document-pane-place.test.tsx`, `SetPage.live.test.tsx` (`SetPage
  live change`), the new `openDocumentOf` cases, `useActiveDocRelPath`'s
  removed member, and the set-URL cases of `external-edit toast for a set
  member`. The cache test's in-memory server moved to
  `src/test/set-page.tsx` (`serveTopicSets`) for both cache and live tests.
- `e2e/set-page-live.spec.ts`: five tests; the two removed-state tests
  and the reading-place test fail against the code before this phase and
  pass with it. `mise run test:e2e:visualiser --filter
  'set-page|set-member-routes|library-links'` (50 tests) also passes.
- Manual checks done on the dev stack with a temporary set under
  `meta/research/topics/`, removed afterwards.

Deviations:

- Phase 7 had not landed here, so `DocumentArea` passes the fetched body
  (`reading.body.fetched`) as `RenderedBody` (typed `object | undefined`),
  and the `SetPage live change` test of a held outline composition is
  left to Phase 7's merge, which passes `useMemberBody`'s parts.
- The e2e assertions that need Phase 7's checklist (an `arxiv` pair chip
  turning researched, an outline item's tick box updating) are left to
  Phase 7's merge; the derived-state test checks what this phase renders
  instead: the new finding's navigation entry, the header's finding count,
  the status label and the synthesis `stale` mark.
- The derived-state and navigation e2e tests pass against Phase 6's code
  too: live navigation and marks already came from the view's
  invalidation (Key Discoveries), so only the removed-state and
  reading-place tests could be seen to fail first.
- The specs wait on the top bar's "SSE connection: open" indicator rather
  than `activity-live-badge`, which renders only on the library landing.
- The reading-place spec turns Chromium's own scroll anchoring off on the
  document pane (DL73).
- The navigation's "marks nothing active" is checked by its open marker
  (`data-open`); the router still marks the set title and the removed
  member's link (while a view still lists it) as the current URL.
- Several unit tests passed on first run (the toast tests on the set URL,
  and the live tests that pin Phase 6 behaviour); they pin behaviour the
  presence work must keep.
- `AC5_FLOOR` not bumped; no test required it.

Integration with Phase 7:

- [x] `DocumentArea` calls `useMemberBody` once above the keyed
      `MemberView`, renders the removed state, and passes the composed
      parts to `useDocumentPanePlace` (DL80); the rebase conflicts in it
      were the two phases' imports and the hook's argument.
- [x] `SetPage live change` gains the held outline composition test, red
      against `reading.body.fetched` (the heading moved by one block) and
      green with the parts.
- [x] `e2e/set-page-live.spec.ts` gains `turns a pair researched and
      ticks an item on the open outline without a reload`.
- [x] `mise run test:unit:frontend` (3562 tests), `E2E_HEALTH_PORT=19687
      mise run test:e2e:visualiser` (416 passed, 1 skipped) and `mise run
      check` pass.

Integration deviations:

- The new live e2e test passed on its first run: with both phases in
  place there is no code left for it to demand, and it was not run
  against either phase alone.
- `serveTopicSets` serves a body with its own etag when given one, so a
  test can edit a member under a new etag.

---

## Phase 9: Request Count and Whole-Suite Verification

**Depends on Phases 3, 7 and 8.**

### Overview

The file-level criteria are specified in the phases that implement them
(6, 7 and 8). This phase adds the one criterion that needs the whole page
in place, the request count, and confirms that no other spec is broken by
the runtime sets.

### Changes Required

**File**: `cli/visualiser/frontend/e2e/set-page-requests.spec.ts` (new)
**Changes**: writes a set of 60 findings, 600 level notes and 10 reports
and a set of one finding and one level note, through `writeTopicSet`
(which waits until every written member is listed), then waits until the
activity feed has been quiet for a second. From navigation it counts
`page.on("request")` URLs under `/api/` except `/api/events`, until the
open member's heading shows and the network is idle. It asserts no
level-note body was requested and the two counts are equal; opening one
level note then requests that note's body.

### Tests first (red)

The spec is written before Phases 6–8 are merged into this workspace's
base, and fails there because the set page does not exist; it passes once
they are.

### Success Criteria

#### Automated Verification

- [x] `mise run test:e2e:visualiser --filter set-page-requests` passes
- [x] `mise run test:e2e:visualiser` passes as a whole, twice in a row
      (no run leaves `e2e-runtime-*` sets or a deleted member behind):
      418 passed, 1 skipped, both runs
- [x] `mise run check` exits 0

#### Manual Verification

- [x] None beyond the specs.

Implemented. Deviations:

- The spec passed on its first run: Phases 6–8 were already in this
  workspace, so it was never seen red against a base without the set
  page. To check it measures something, its counted URLs were printed
  once (eleven per set: the shell's requests, the set response, the view
  and the open member's body), and the network wait was swapped once for
  Playwright's `networkidle`, which never settles (DL91).
- Both sets also hold a manifest and a brief, so each opens on the same
  default member, the brief; the minimal set's other members are one
  finding and one level note.
- The one skipped test is `legacy-schema.spec.ts` "PATCH from Other
  (non-configured status) to a configured column succeeds". It skips
  itself when `/api/docs?type=work-items` lists no
  `tests/fixtures/meta/work/0003-third-work-item.md`; the server serves
  that file as `meta/work/0003-third-work-item.md`, so the lookup never
  matches and the test never runs. The stale path predates this plan (it
  is on `main`) and is left for a separate fix.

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
and restores the file in `finally`. The visual-regression lane runs in a
container that mounts only the frontend, by a least-privilege design,
while the server on the host serves the fixture root. This phase widens
it by exactly one directory, the set view 8a mutates:

- `docker_visual_command` (`tasks/test/e2e.py`) also mounts
  `cli/visualiser/server/tests/fixtures/meta/research/topics/llm-agent-planning`
  read-write and passes its container path in an environment variable,
  with the host's uid and gid in two more. The container still runs as
  root, which its `npm ci` bootstrap needs. Its docstring records the one
  widened mount. A `tasks/` test pins the mount and the variables.
- `e2e/fixture-snapshot.ts` gains `guardFixtures(scope, snapshotFile)`
  and `releaseFixtures(scope, snapshotFile)`, the snapshot and restore
  step taking a fixture scope: `{ fixtures: "meta-root"; directory }`,
  whose editable files are today's (`work`, the topic-research and
  design-inventory sets), or `{ fixtures: "set"; directory }`, one set
  directory whose every file is editable and restored even when absent.
  The host lane's global setup and teardown pass the meta root and keep
  their port probe and `BASE_URL` publishing. `fixture-snapshot.test.ts`
  guards and releases a lone set directory and recreates a nested member
  deleted after the snapshot.
- `e2e/docker-global-setup.ts` and `e2e/docker-global-teardown.ts` (new),
  wired into `playwright.docker.config.ts`, read the mount path through the
  config's `required()` helper and only guard and release that directory,
  with their own snapshot file, `.e2e-docker-fixture-snapshot.json`
  (gitignored in the same change). After restoring, teardown gives every
  file and directory under the mount back to the host's uid and gid, so a
  recreated file is never left root-owned; a unit test with the ownership
  change injected asserts every restored path is handed back. They
  neither read `.e2e-port` nor change `BASE_URL`, and a test pins that. View 8b loads
`findings/07-how-do-agents-share-plans-across-sessions-web.md`.

**File**: `cli/visualiser/frontend/tests/lib/detail-route-slugs.ts`
**Changes**: the topic-research detail route still finds an `<article>`
(the member view is one).

Regenerate the baselines the new committed sets change (sidebar and
collection counts) and capture the new ones:
`mise run test:e2e:visualiser:docker:update`. The shell phases have
already regenerated theirs.

### Tests first (red)

The spec is written before the fixture sets, fails for lack of them, then
the sets are added and the baselines generated.

### Success Criteria

#### Automated Verification

- [x] `mise run test:e2e:visualiser:docker` passes with 24 new baselines
      under `set-page.spec.ts-snapshots/`: 249 passed (no existing
      baseline moved)
- [x] `mise run` (the bare default task) exits 0 — run at validation on
      2026-12-18: `test:unit:frontend` 3571 passed, `test:unit:cli` 9361
      passed, `test:e2e:visualiser` 423 passed and 1 skipped, and no file
      reformatted. The first run failed `test:integration:research`
      because `cli/target/debug/accelerator-research` was missing while
      `test:unit:cli` rebuilt it, a race between the two lanes; the rerun
      passed

#### Manual Verification

- [x] Each of the twelve views, light and dark, compared by the
      implementing agent with the export's rendering of the same view at
      1440×900; the differences that were bugs against the design were
      fixed (DL101–DL104) and the remaining ones are listed below
- [x] The author compares each of the twelve views, light and dark, with
      the approved export
      (`meta/prototypes/2026-12-10-224350-claude-design-prototype/prototype-standalone.html`,
      renderings 1–9) and the in-scope gaps' shell surfaces, and the
      acceptance is recorded as a dated line in the work item's Drafting
      Notes naming the approved export's commit (`76103a7692d7`).

Implemented apart from the author's acceptance. Deviations:

- The sets were generated once from the export's
  `data-research-sets.jsx` and committed as static files; each
  variant's `id` and `slug` are its directory name (DL100). No count
  assertion outside `indexer.rs` moved, and no corpus-wide validity test
  reads the fixture root, so none needed an exemption.
- The Docker lane reads its environment through `e2e/required-environment.ts`,
  the config's `required()` moved out so the global setup and teardown
  share it without loading the config.
- `detail-route-slugs.ts` needed no change.
- Comparing the views against the export found four differences that were
  bugs against the design, each fixed before the baselines were taken:
  the set header's eyebrow (DL101), pair chips drawn as pills (DL102),
  level notes drawn at full entry size (DL103) and the set-level error's
  link on its own line at 16px (DL104).
- Remaining differences, judged acceptable: the shell's sidebar width,
  counts, unread dots and Activity section (out of scope); the
  frontmatter table's alphabetical keys and the markdown body's measure
  and bold weight (the existing document view); findings ordered by round
  then path and the outline summary counting a pair once (PP-1002's
  rules); report sources unstyled and view 6a's Sources masked (PP-1000);
  "unrecognised" for the export's "unplaced" (the plan's rename); the
  removed state's project path and the text chevron on "‹ Back to …" (the
  plan's wording).
- The navigation pane hides its scrollbar, as the design does: an accepted
  trade-off, since the pane still scrolls by wheel and touch, and each
  entry is a link that scrolls into view as the keyboard reaches it.
- `AC5_FLOOR` bumped to the observed 1852.

---

## Testing Strategy

### Unit and component tests (Vitest)

- Pure functions and hooks: `statusChipVariant`, `useStatusRamp`, the
  tolerance readers, `isOpenWithin`, `setMemberLink`, `openDocumentOf`,
  `standingOf`, `useDefaultMemberLatch`, `listsMember`, `openPathOf`,
  `composeMemberBody`,
  `useMemberBody`,
  `sightingOf`, `useMemberPresence`, `useDocumentPanePlace`.
- Components with supplied documents from `server-contract.json`
  (`topicPage`, `untrustedTopicPage`, `everyElement`) and test-only
  set types, through the real router (`renderAt`, `createMemoryHistory`),
  with `vi.spyOn(fetchModule, …)` as the existing suites do. Set-page
  tests build their client with `createQueryClient`, overriding only
  `retry` and `retryDelay`, because D18 rests on production's
  `staleTime: Infinity`.
- The boundary guard over every renderer module, including the `api/`
  modules the D7 addendum lists.
- The style gates in `migration.test.ts`, extended for the lifecycle
  blend.

### Server and Rust tests

- `statusRamp` on the declaration and on `/api/types`; at most five
  statuses; the ramp equals the research domain's statuses and the schema
  row's vocabulary; `latest.status` and search-row `status`.
- The frontend contract fixture refreshed and checked by
  `frontend_contract.rs`, now with library-structure and search samples.

### End-to-end (Playwright)

- Every file-or-frontmatter criterion against sets on disk, written in
  the phase that implements it (6, 7 and 8), live change with SSE
  (Phase 8), and the request-count scenario (Phase 9). Runtime sets are
  `e2e-runtime-*` and the harness removes them; the snapshot restores
  every committed topic-research file.

### Visual regression

- Twelve views × light and dark (Phase 10); existing baselines
  regenerated in each shell phase that changes them.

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

- `/api/types`, `/api/library/structure` and `/api/search` gain fields;
  `fetchTypes`, `fetchLibraryStructure` and `fetchSearch` normalise their
  absence from an older server to `null`, each with a test. The spec
  records all three.
- The topic-research status-vocab JSON fixture and its guard are retired
  (Phase 1).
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

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### DL1: A set declaration declares its status ramp as its statuses in order

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - a named ramp (`statusRamp: "lifecycle"`) with the status list kept in
    the frontend
  - a per-type chip scale map in the frontend
- **Why**: the frontend can then colour a chip by a status's position and
  name no research status; the research crate pins the declared ramp to its
  own status vocabulary so the two cannot drift.
- **Cost**: a ramp longer than the chip's five stages cannot be declared;
  a longer lifecycle needs more chip stages first.
- **Enforced at**:
  - `cli/corpus/src/set.rs` — `pub struct StatusRamp(&'static [&'static str]);`
  - `cli/research-declarations/src/topic.rs` — `status_ramp: Some(StatusRamp::of(&[`
- **Pinned by**:
  - `cli/corpus/src/set/shape.rs::a_status_ramp_longer_than_the_chip_stages_is_refused`
  - `cli/research/src/topic/lifecycle.rs::the_declared_status_ramp_is_every_status_in_order`
  - `cli/research/src/topic/lifecycle.rs::the_declared_status_ramp_is_the_manifests_status_vocabulary`

### DL2: A doc type's status ramp is served on `/api/types`, absent read as none

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a separate endpoint for status ramps
- **Why**: the lifecycle chip already reads `/api/types` for set
  declarations; a server that predates ramps omits the field, and the
  frontend reads that as declaring no ramp so its chips keep the semantic
  colours.
- **Cost**: every `/api/types` response carries the ramp, even where no
  chip is shown.
- **Enforced at**:
  - `cli/visualiser/server/src/doc_type_view.rs` — `pub status_ramp: Option<Vec<&'static str>>,`
  - `cli/visualiser/frontend/src/api/fetch.ts` — `? { ...type.set, statusRamp: type.set.statusRamp ?? null }`
- **Pinned by**:
  - `cli/visualiser/server/tests/api_types.rs::a_topic_research_type_carries_its_set_shape_presentation_and_status_ramp`
  - `cli/visualiser/frontend/src/api/fetch.test.ts::fetchTypes reads a set from a server that predates status ramps as declaring none`

### DL3: A status's position on the declared ramp picks a stage-named chip variant

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - variants named by research status (`lifecycle-briefed` …)
  - a per-type chip scale map in the frontend
- **Why**: the frontend names no research status; a status off the ramp,
  or a position beyond the fifth stage, is neutral, and a type with no ramp
  keeps the shared semantic lexicon.
- **Cost**: a ramp's chips are coloured by order alone, so two types'
  ramps cannot give one status a colour of its own.
- **Enforced at**:
  - `cli/visualiser/frontend/src/api/status-variant.ts` — `const LIFECYCLE_STAGE_VARIANTS = [`
  - `cli/visualiser/frontend/src/components/Chip/Chip.tsx` — `| "lifecycle-stage-1"`
- **Pinned by**: `cli/visualiser/frontend/src/api/status-variant.test.ts::statusChipVariant`

### DL4: A status chip is withheld while the status ramp is pending

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - colour by the semantic lexicon until the ramp arrives
  - make `StatusBadge` read the ramp itself
- **Why**: no chip shows a colour it will not keep. The table cell and
  facet option keep their text; the document header omits its status chip.
  An unreadable `/api/types` reads as no ramp, so a failure never withholds
  chips for good.
- **Cost**: every type's status chips appear a moment after the rest of a
  collection on a cold load.
- **Enforced at**:
  - `cli/visualiser/frontend/src/api/use-status-ramp.ts` — `export type StatusRampReading = { status: "pending" } | KnownStatusRamp;`
  - `cli/visualiser/frontend/src/routes/library/LibraryTypeView.tsx` — `const statusChipUnlessPending = (value: unknown): ChipVariant | null =>`
  - `cli/visualiser/frontend/src/components/FilterPill/FilterPill.tsx` — `export type StatusVariantFor = (status: unknown) => ChipVariant | null;`
  - `cli/visualiser/frontend/src/components/FrontmatterChips/FrontmatterChips.tsx` — `props.statusVariant === null`
- **Pinned by**:
  - `cli/visualiser/frontend/src/api/use-status-ramp.test.tsx::useStatusRamp`
  - `cli/visualiser/frontend/src/routes/library/LibraryTypeView.test.tsx::withholds every status chip while the declarations are pending`
  - `cli/visualiser/frontend/src/routes/library/LibraryDocView.test.tsx::shows no status chip until the ramp is declared`

### DL5: The collection table keeps its raw chip

- **Decided in**: plan
- **Status**: active
- **Alternatives**: render the status column through `StatusBadge`
- **Why**: `StatusBadge` sentence-cases its label, which would change every
  type's status column when only its colours were asked for.
- **Cost**: the table and the document header render status through two
  components.
- **Enforced at**: `cli/visualiser/frontend/src/routes/library/LibraryTypeView.tsx` — `return <Chip variant={variant}>{status}</Chip>;`
- **Pinned by**: `cli/visualiser/frontend/src/routes/library/LibraryTypeView.test.tsx::colours the status column by its stage on a declared ramp`

### DL6: A view with no known doc type reads no status ramp

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: `useStatusRamp(type: DocTypeKey)` as the plan typed it,
  with the collection view splitting into a component per known type
- **Why**: the collection view calls its hooks before it knows its type is
  valid; taking `undefined` and reading it as no ramp keeps the hook call
  unconditional.
- **Cost**: the hook's signature admits a type that is not there.
- **Enforced at**: `cli/visualiser/frontend/src/api/use-status-ramp.ts` — `export function useStatusRamp(type: DocTypeKey | undefined): StatusRampReading {`
- **Pinned by**: `cli/visualiser/frontend/src/api/use-status-ramp.test.tsx::reads none for a type that is not a set`

### DL7: The topic-research status-vocabulary fixture is retired

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep the JSON fixture and its Rust guard
- **Why**: its only reader was the frontend drift test against the retired
  status map; the research crate now pins the declared ramp to the schema
  row's vocabulary directly (DL1).
- **Cost**: none beyond losing a cross-language file the frontend no longer
  reads.
- **Enforced at**: `cli/research/src/topic/lifecycle.rs` — `fn the_declared_status_ramp_is_the_manifests_status_vocabulary() {`
- **Pinned by**: `cli/research/src/topic/lifecycle.rs::the_declared_status_ramp_is_the_manifests_status_vocabulary`

### DL8: The lifecycle chip blends its stage colour in oklab by per-theme mix tokens

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - paint the raw `--ac-lifecycle-*` colour as fill and edge
  - five precomputed hex fills per theme
- **Why**: it is the prototype's chip: each stage names its colour once
  through a file-local `--chip-lifecycle-stage`, one shared rule mixes it
  over the raised surface (fill) and the chip text (edge), and the mix
  tokens sit apart from the hex colour maps in `tokens.ts`.
- **Cost**: the style gate admits a third `color-mix` family, and the
  accessibility gate needs an oklab resolver to check the blended fill.
- **Enforced at**:
  - `cli/visualiser/frontend/src/components/Chip/Chip.module.css` — `.chip[data-variant^='lifecycle-stage-'] {`
  - `cli/visualiser/frontend/src/styles/tokens.ts` — `export const LIGHT_LIFECYCLE_MIX_TOKENS = {`
  - `cli/visualiser/frontend/src/styles/migration.test.ts` — `const LIFECYCLE_BLEND_COLOR_MIX_RE =`
- **Pinned by**:
  - `cli/visualiser/frontend/src/styles/lifecycle-chip.test.ts::lifecycle chip stylesheet`
  - `cli/visualiser/frontend/src/styles/global.test.ts::lifecycle chip mix tokens`
  - `cli/visualiser/frontend/src/styles/migration.test.ts::rejects any other oklab mix`

### DL9: The chip's accessibility gate checks text on the blended fill

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep the 3:1 text contrast and saturation bounds on the
  raw ramp colours
- **Why**: the blend is what a reader sees; on it the text clears 4.5:1 in
  both themes, and the blends' oklab lightness steps strictly across the
  stages (down in light, up in dark).
- **Cost**: the gate depends on `oklabMix` matching the browser's
  `color-mix`, which its own tests pin to values Chromium computes.
- **Enforced at**: `cli/visualiser/frontend/src/styles/contrast.ts` — `export function oklabMix(stage: string, percent: number, base: string): string {`
- **Pinned by**:
  - `cli/visualiser/frontend/src/styles/lifecycle-chip.test.ts::lifecycle chip blend lightness`
  - `cli/visualiser/frontend/src/styles/contrast.test.ts::oklabMix`

### DL20: Only a listed document's search row carries a status

- **Decided in**: plan
- **Status**: active
- **Alternatives**: carry every row's frontmatter `status`, members' too
- **Why**: a member's `status` is in a vocabulary of its own, not its set's
  ramp, so a chip coloured by the ramp would mislead; the prototype
  searches manifests only.
- **Cost**: a member row shows no status even when its frontmatter has one.
- **Enforced at**: `cli/visualiser/server/src/api/search.rs` — `fn listed_status_of(entry: &IndexEntry) -> Option<String> {`
- **Pinned by**:
  - `cli/visualiser/server/src/api/search.rs::a_set_members_row_carries_no_status`
  - `cli/visualiser/server/tests/api_search.rs::a_manifests_row_carries_its_status_and_a_findings_row_none`

### DL21: A landing card's and a search row's status is read as none from a server that omits it

- **Decided in**: plan
- **Status**: active
- **Alternatives**: make the frontend's `status` optional
- **Why**: the frontend reads every other field an older server omits as
  `null` at the fetch boundary, so the components meet one shape.
- **Cost**: none beyond the normalisation.
- **Enforced at**:
  - `cli/visualiser/frontend/src/api/fetch.ts` — `latest: raw.latest && { ...raw.latest, status: raw.latest.status ?? null },`
  - `cli/visualiser/frontend/src/api/fetch.ts` — `    status: raw.status ?? null,`
- **Pinned by**:
  - `cli/visualiser/frontend/src/api/fetch.test.ts::fetchLibraryStructure reads a latest document from a server that predates statuses as having none`
  - `cli/visualiser/frontend/src/api/fetch.test.ts::fetchSearch reads a row from a server that predates statuses as having none`

### DL22: A landing card or search row shows a status chip only for a declared ramp and a status

- **Decided in**: plan
- **Status**: active
- **Alternatives**: show every status through the semantic lexicon
- **Why**: the gap asks for the ramp chip on ramp types while every other
  card and row looks as it did; a pending ramp withholds the chip like
  every other status chip.
- **Cost**: a type without a ramp shows no status on its card or rows even
  when its documents have one.
- **Enforced at**: `cli/visualiser/frontend/src/components/StatusBadge/RampStatusBadge.tsx` — `if (reading.status !== "declared" || status === null) return null;`
- **Pinned by**:
  - `cli/visualiser/frontend/src/routes/library/LibraryOverviewHub.test.tsx::LibraryOverviewHub status on a card`
  - `cli/visualiser/frontend/src/components/Sidebar/SearchResultsPanel.test.tsx::SearchResultsPanel status on a row`

### DL30: Set page mark colours are global tokens named by tone

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - the prototype's `--rs-*` properties scoped to the set page's root
  - tokens named by research meaning (stale, coverage, unrecognised)
- **Why**: the served document names marks by tone, not by meaning, so the
  renderer can name no research concept; as global tokens they sit in the
  hand-mirrored theme blocks and `tokens.ts` the parity tests already guard.
- **Cost**: nine more tokens in each of the three theme blocks, used only
  by the set page.
- **Enforced at**:
  - `cli/visualiser/frontend/src/styles/global.css` — `--ac-mark-green:     #23704a;`
  - `cli/visualiser/frontend/src/styles/tokens.ts` — `"ac-mark-green": "#23704a",`
- **Pinned by**: `cli/visualiser/frontend/src/styles/global.test.ts::set page mark tokens`

### DL31: A mark's tone picks one of the prototype's mark looks, and a stage the lifecycle chip

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - draw every tone through `Chip`, adding variants for `quiet` and
    `strong`
  - colour `green`, `amber` and `red` marks by the semantic status tones
    (`--ac-ok`, `--ac-warn`, `--ac-err`)
- **Why**: the prototype draws marks as their own pill (`.ac-rmark`), with
  tinted fills lighter than the status chips; `quiet` takes its
  unassigned look, `strong` its reopened look, `accent` its researched
  pair look, and the three tints the mark tokens (DL30). Only a stage is
  a lifecycle status, so only it is the lifecycle chip.
- **Cost**: a second pill beside `Chip`, admitted to the pill-radius
  allow-list.
- **Enforced at**:
  - `cli/visualiser/frontend/src/routes/library/set-page/Mark.tsx` — `if (look.look === "stage") {`
  - `cli/visualiser/frontend/src/routes/library/set-page/Mark.module.css` — `.mark[data-look='strong'] {`
  - `cli/visualiser/frontend/src/styles/migration.test.ts` — `// A set page mark is drawn in a tone the served document names, which`
- **Pinned by**: `cli/visualiser/frontend/src/routes/library/set-page/Mark.test.tsx::Mark`

### DL32: Inside a navigation link, a link span or linked mark renders unlinked

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - render every link and let anchors nest
  - lift inner links out beside the entry's own link
- **Why**: an anchor inside an anchor is invalid HTML, and the entry's own
  link already opens a member; the inner text and the mark's look stay.
- **Cost**: a link the document puts inside a link entry cannot be
  followed on its own.
- **Enforced at**:
  - `cli/visualiser/frontend/src/routes/library/set-page/inside-link.tsx` — `export function useIsInsideLink(): boolean {`
  - `cli/visualiser/frontend/src/routes/library/set-page/PageText.tsx` — `if (insideLink) return span.text;`
  - `cli/visualiser/frontend/src/routes/library/set-page/Mark.tsx` — `return mark.href === null || insideLink ? (`
- **Pinned by**:
  - `cli/visualiser/frontend/src/routes/library/set-page/PageText.test.tsx::PageText inside a link`
  - `cli/visualiser/frontend/src/routes/library/set-page/Mark.test.tsx::Mark inside a link`

### DL33: A navigation entry's tag heads its token line, above its label

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: one fixed order for every entry (label, then tag and
  tokens)
- **Why**: the export puts a level note's lineage and level above its
  question, and an unmatched finding's question above its profile and
  depth; an entry with a tag leads with it, one without leads with its
  label, which covers both without the renderer knowing either kind.
- **Cost**: an entry's layout turns on whether its tag is present.
- **Enforced at**: `cli/visualiser/frontend/src/routes/library/set-page/NavigationEntry.tsx` — `const headedByTag = entry.tag !== null;`
- **Pinned by**: `cli/visualiser/frontend/src/routes/library/set-page/NavigationEntry.test.tsx::NavigationEntry`

### DL34: Every module of the set page directory is set-agnostic, and writes no served wording

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - add each set-page module to the opt-in filename list, duplicated in
    its test
  - ban only doc-type names, as the guard did before
- **Why**: a new renderer module is guarded the moment it exists; the
  served document owns every label, so a status from a declared ramp or a
  label from the contract's topic pages, quoted or written as JSX text,
  means the renderer composed wording it must read.
- **Cost**: the ban list is only as wide as the contract fixture's topic
  pages; a label they do not carry is not caught.
- **Enforced at**:
  - `cli/visualiser/frontend/src/api/testing/library-addressing-boundary.ts` — `const SET_AGNOSTIC_DIRECTORY = "/routes/library/set-page/";`
  - `cli/visualiser/frontend/src/api/testing/library-addressing-boundary.ts` — `export const SET_PAGE_WORDING: SetPageWord[] = [`
- **Pinned by**:
  - `cli/visualiser/frontend/src/api/testing/library-addressing-boundary.test.ts::set page wording in set-agnostic modules`
  - `cli/visualiser/frontend/src/api/library-addressing-boundary.test.ts::library addressing boundary`

### DL35: The shared status lexicon may colour `complete`, a ramp status every type shares

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - leave `status-variant.ts` off the set-agnostic list
  - drop from the ban list every status the shared lexicon colours
  - remove `complete` from the shared lexicon
- **Why**: `status-variant.ts` joins the set-agnostic list (D7 addendum),
  and its shared lexicon colours `complete` for every type with no ramp,
  plans among them; the allowance is named, holds in that one module, and
  still bans every other ramp status there and `complete` everywhere else.
- **Cost**: the lexicon could name `complete` for a research reason
  unnoticed.
- **Enforced at**: `cli/visualiser/frontend/src/api/testing/library-addressing-boundary.ts` — `const STATUSES_EVERY_TYPE_SHARES = ["complete"];`
- **Pinned by**: `cli/visualiser/frontend/src/api/testing/library-addressing-boundary.test.ts::lets the shared status lexicon colour a ramp status every type shares`

### DL40: A cached query is trusted unless it is invalidated

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - a visit clock that distrusts cache older than the reader's arrival
  - invalidate the set page's queries on every navigation
- **Why**: server-sent events invalidate every query whose files change and
  a reconnect resyncs everything, so under `staleTime: Infinity` a cached
  query is untrustworthy exactly while it is invalidated; the page then
  renders from cache at once and waits only where a default member could
  be swapped.
- **Cost**: correctness rests on SSE invalidation, the assumption the
  whole app already makes.
- **Enforced at**:
  - `cli/visualiser/frontend/src/api/cache-standing.ts` — `if (query.isEnabled && query.status === "success" && !query.isStale) {`
  - `cli/visualiser/frontend/src/api/query-client.ts` — `export function createQueryClient(overrides: QueryOverrides = {}): QueryClient {`
- **Pinned by**: `cli/visualiser/frontend/src/api/cache-standing.test.tsx::standingOf`

### DL41: What the document area shows is one domain value, computed by two pure functions

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - let the document area and the toasts each work out the open member
  - branch on loose booleans in the components
- **Why**: `openPathOf` decides which path is open (the member path, a set
  with no view's root, or the latched default) and `openDocumentOf` what
  that path shows, so the document area switches exhaustively and the
  toasts read the same answer. A path the cached set lists shows at once;
  an unlisted one shows not-found only once the set standing is settled.
- **Cost**: two small types to learn before the components read.
- **Enforced at**:
  - `cli/visualiser/frontend/src/api/open-document.ts` — `export function openPathOf(`
  - `cli/visualiser/frontend/src/api/open-document.ts` — `export function openDocumentOf(`
  - `cli/visualiser/frontend/src/api/open-document.ts` — `export function listsMember(set: SetResponse, path: string): boolean {`
- **Pinned by**: `cli/visualiser/frontend/src/api/open-document.test.ts::openDocumentOf`

### DL42: A failing view degrades to the unreadable state; a failing refetch keeps the cached page

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - word a view failure of the renderer's own
  - drop cached data whenever a refetch fails
- **Why**: the renderer gains no wording the spec does not list, and
  TanStack Query keeps data on error, so a reader never loses a page to a
  transient failure. A set answering 404 is missing at once, even over a
  cached set, so deleting a whole set never passes through a removed
  state; a set absent from a listing that is still refetching resolves
  rather than reading as missing.
- **Cost**: a page kept over a failed refetch may be out of date until the
  next change event.
- **Enforced at**:
  - `cli/visualiser/frontend/src/api/use-set-page.ts` — `if (query.isError) return { status: "unreadable", error: query.error };`
  - `cli/visualiser/frontend/src/api/library-document-steps.ts` — `if (query.isError && isGoneFromServer(query.error)) {`
  - `cli/visualiser/frontend/src/api/use-set-page.ts` — `return isSettled(listed.standing)`
- **Pinned by**: `cli/visualiser/frontend/src/api/use-set-page.test.tsx::useSetPage`

### DL43: The set URL's default member is latched from the first current view, derived during render

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - follow every re-requested view's default
  - redirect the set URL to its default member's URL
  - hold the latch in a ref, or set it in an effect
- **Why**: a re-requested view naming another default (the open member
  deleted, `primary` edited) must never swap the document under the
  reader; the URL stays the set's own, as the export shows. Computing the
  next held value during render, and storing it only when it differs,
  means no render pairs one set's default with another set's lookup, and
  it holds under `StrictMode`. A `null` default never latches, so a
  repaired set opens its new default at once.
- **Cost**: following a link to the set URL while on it has to release the
  latch explicitly, because the router mints no new location.
- **Enforced at**:
  - `cli/visualiser/frontend/src/api/use-default-member-latch.ts` — `const next = nextHeldDefault(held, lookup);`
  - `cli/visualiser/frontend/src/api/use-default-member-latch.ts` — `if (held !== null && isHeldFor(held, lookup)) return held;`
- **Pinned by**: `cli/visualiser/frontend/src/api/use-default-member-latch.test.tsx::useDefaultMemberLatch`

### DL44: A mounted set page publishes the member it shows, and the active document defers to it

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - let `useActiveDocRelPath` work out a set page's open member itself
  - consult the set declarations in `useActiveDocRelPath`
- **Why**: only the set page knows which member its document area shows
  (the latched default, not-found, loading), so the toasts read exactly
  that; while it is mounted the hook's own lookup is disabled and makes no
  request on its behalf. Published in a layout effect, so no toast watches
  another document after the first paint.
- **Cost**: the root layout holds one more provider above the outlet and
  the toasts.
- **Enforced at**:
  - `cli/visualiser/frontend/src/api/open-set-member.tsx` — `export function usePublishOpenSetMember(watchedMember: string | null): void {`
  - `cli/visualiser/frontend/src/api/use-active-doc-relpath.ts` — `if (setPageMounted) return openSetMember.watchedMember ?? undefined;`
  - `cli/visualiser/frontend/src/components/RootLayout/RootLayout.tsx` — `<OpenSetMemberProvider>`
- **Pinned by**: `cli/visualiser/frontend/src/api/use-active-doc-relpath.test.tsx::useActiveDocRelPath while a set page is mounted`

### DL45: A set-page type's set URL and member URLs both render the set page

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - route the set page through the member route's outlet only
  - render the plain document view until the view loads
- **Why**: the set page shows the navigation beside one open member at
  every URL of the set, the set URL included; an entry-point type keeps
  the plain document view, and pending declarations show the loading page
  so neither view flashes before the other.
- **Cost**: dispatch waits on `/api/types` for every library document.
- **Enforced at**: `cli/visualiser/frontend/src/routes/library/LibraryDocLayout.tsx` — `if (presentation === "set-page") return <SetPage />;`
- **Pinned by**: `cli/visualiser/frontend/src/routes/library/set-page/SetPage.test.tsx::SetPage dispatch`

### DL46: The set page uses generic accessible names and shows no aside or header actions

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - the prototype's research wording ("Research set", "Level notes")
  - keep the document view's aside and Open-in-editor / Copy-path buttons
- **Why**: the renderer names no doc type or research concept, and the
  export's set member shows neither the aside nor the header actions.
- **Cost**: a set member loses the related-artifacts and file panels the
  plain document view offers.
- **Enforced at**:
  - `cli/visualiser/frontend/src/routes/library/set-page/SetNavigation.tsx` — `<nav aria-label="Set navigation">`
  - `cli/visualiser/frontend/src/routes/library/set-page/MemberView.tsx` — `{presentation?.title || member?.title || fileNameOf(path)}`
- **Pinned by**: `cli/visualiser/frontend/src/routes/library/set-page/SetPage.test.tsx::SetPage member view`

### DL47: A malformed-frontmatter member renders its file raw

- **Decided in**: plan
- **Status**: active
- **Alternatives**: the document view's warning banner over a markdown body
- **Why**: export view 7 shows the raw file, and the set response's
  `frontmatterState` is generic, so the renderer names no research case.
- **Cost**: a malformed member's markdown is not rendered.
- **Enforced at**: `cli/visualiser/frontend/src/routes/library/set-page/MemberBody.tsx` — `return <pre className={styles.raw}>{state.content}</pre>;`
- **Pinned by**: `cli/visualiser/frontend/src/routes/library/set-page/SetPage.test.tsx::SetPage member view`

### DL48: Only the set page's own panes scroll; main keeps its reserved gutter elsewhere

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: as the plan wrote, give `.main` `scrollbar-gutter: stable`
  and reset it to `auto` beside the set page
- **Why**: `.main` already declares `overflow-y: scroll`, which reserves the
  gutter on every page; adding `scrollbar-gutter` would change nothing
  there, and `overflow: hidden` alone removes the gutter beside the set
  page. No existing baseline changes.
- **Cost**: none beyond departing from the plan's CSS.
- **Enforced at**:
  - `cli/visualiser/frontend/src/components/RootLayout/RootLayout.module.css` — `.main:has(> [data-set-page]) {`
  - `cli/visualiser/frontend/src/routes/library/set-page/SetPageLayout.module.css` — `scrollbar-gutter: stable;`
- **Pinned by**:
  - `cli/visualiser/frontend/src/components/RootLayout/RootLayout.test.tsx::stops main scrolling while it holds a set page, whose panes scroll instead`
  - `cli/visualiser/frontend/src/routes/library/set-page/SetPage.test.tsx::SetPage layout`

### DL49: A set page notice is named by its title

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: leave the status and alert regions unnamed
- **Why**: a reader of assistive tech hears which state the document area
  is in ("No document at this path", the banner's title), and the tests
  find each notice by that name; the role is written out per branch so
  the lint can check the label is supported.
- **Cost**: two near-identical branches in `Notice`.
- **Enforced at**: `cli/visualiser/frontend/src/routes/library/set-page/Notice.tsx` — `const labelledBy = notice.title === null ? undefined : titleId;`
- **Pinned by**: `cli/visualiser/frontend/src/routes/library/set-page/Notice.test.tsx::is named by its title`

### DL50: End-to-end specs write their own topic-research sets and wait for the set listing to hold them

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - commit one fixture set per scenario under the served fixture root
  - write files and wait a fixed time for the watcher
- **Why**: each scenario needs a set whose files contradict or omit
  something, and committed fixtures would be read by every other spec;
  waiting on `GET /api/sets/topic-research/{id}` to list every written
  path waits exactly as long as the watcher takes.
- **Cost**: every describe block pays a watcher round trip in `beforeAll`,
  and a set the server never lists fails the block after 15 seconds.
- **Enforced at**: `cli/visualiser/frontend/e2e/topic-sets.ts` — `.toEqual(expect.arrayContaining(paths));`
- **Pinned by**: `cli/visualiser/frontend/e2e/set-page.spec.ts::set page navigation`

### DL51: The fixture-coverage spec names the layout each detail route renders

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: keep the renders-an-article flag, which the set page's
  member view still satisfies
- **Why**: a topic-research set URL now renders the set page, and the
  flag could not tell it from the document view; naming the layout lets
  the spec assert the set navigation beside the open member.
- **Cost**: a new doc type must be given a layout by hand.
- **Enforced at**: `cli/visualiser/frontend/tests/lib/detail-route-slugs.ts` — `export const DETAIL_ROUTE_LAYOUT: Record<DocTypeKey, DetailRouteLayout> = {`
- **Pinned by**: `cli/visualiser/frontend/tests/resolved-styles/fixture-coverage.spec.ts::detail route renders for topic-research`

### DL52: A topic-research set's activity row is checked by the set navigation's title

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: assert the open member's heading, as for a plain document
- **Why**: the set page titles the open member from the served view, and a
  manifest with neither a `title` nor a leading H1 is titled by its file
  name, so the heading no longer names the set; the navigation header's
  title, the view's `header.title`, does.
- **Cost**: the spec pins the served header title, the set id for these
  fixtures, rather than the humanised name the library card shows.
- **Enforced at**: `cli/visualiser/frontend/e2e/library-links.spec.ts` — `function setNavigationTitled(title: string): (page: Page) => Locator {`
- **Pinned by**: `cli/visualiser/frontend/e2e/library-links.spec.ts::activity rows for edited research sets each open their own set`

### DL60: A member's line replacements apply only to the body whose etag the view counted lines in

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - apply the replacements to whatever body is fetched
  - wait for both requests to agree before showing the body
- **Why**: the replacements name line numbers of one version of the file;
  applied to another they would cut the wrong lines. Shown plainly, the
  body is still correct, and the next view corrects it.
- **Cost**: until the view is re-requested after an edit, the member shows
  its raw markdown where its checklist would be.
- **Enforced at**: `cli/visualiser/frontend/src/routes/library/set-page/member-body.ts` — `const replacements = etagsAgree(fetched, body)`
- **Pinned by**: `cli/visualiser/frontend/src/routes/library/set-page/member-body.test.ts::composeMemberBody`

### DL61: A view that read no body for a member still has its replacements applied

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: treat a `null` etag as disagreeing, so the body shows
  plainly
- **Why**: the spec's rule is "a renderer whose fetched body has another
  etag", and `null` names no etag; a replacement whose lines the body no
  longer holds is still dropped by the line count.
- **Cost**: a replacement from a view that never read the body may land on
  lines that have changed.
- **Enforced at**: `cli/visualiser/frontend/src/routes/library/set-page/member-body.ts` — `return body.etag === null || body.etag === unquoted(fetched.etag);`
- **Pinned by**: `cli/visualiser/frontend/src/routes/library/set-page/member-body.test.ts::applies the replacements when the view read no body`

### DL62: Each markdown part of a composed body renders as its own markdown document

- **Decided in**: plan
- **Status**: active
- **Alternatives**: render the whole body as one markdown document with
  placeholders the checklist replaces
- **Why**: a block in place of lines is simplest to show between separately
  rendered parts, and outline bodies use inline links.
- **Cost**: a link reference definition resolves only within its own part.
- **Enforced at**: `cli/visualiser/frontend/src/routes/library/set-page/MemberBody.tsx` — `part.kind === "checklist" ? (`
- **Pinned by**: `cli/visualiser/frontend/src/routes/library/set-page/SetPage.test.tsx::SetPage outline`

### DL63: While the body or the view is refetching, the member keeps its last agreeing composition

- **Decided in**: plan
- **Status**: active
- **Alternatives**: show plain markdown whenever the two etags disagree
- **Why**: a live edit refetches the body and the view separately, so the
  etags disagree between the two answers; holding the last agreeing
  composition for the same open member stops the checklist collapsing
  into raw markdown and back. Only once both are settled and still
  disagree does the body show plainly, a failed request counting as
  settled.
- **Cost**: for the moment between the two answers, the reader sees the
  body as it was before the edit.
- **Enforced at**: `cli/visualiser/frontend/src/routes/library/set-page/use-member-body.ts` — `return heldForMember !== null && stillSettling`
- **Pinned by**: `cli/visualiser/frontend/src/routes/library/set-page/use-member-body.test.tsx::useMemberBody`

### DL64: The held composition is state adjusted during render, keyed by the open member's project path

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - a ref written during render
  - rely on `MemberView`'s `key` to discard it
- **Why**: every topic set shares paths such as `outline.md`, and the hook
  runs above the keyed member view, so only the project path keeps one
  set's checklist from showing under another's; state adjusted while
  rendering holds under `StrictMode` without an effect's late frame.
- **Cost**: storing a newly agreeing composition costs one extra render.
- **Enforced at**: `cli/visualiser/frontend/src/routes/library/set-page/use-member-body.ts` — `const heldForMember = held?.openMember === openMember ? held : null;`
- **Pinned by**: `cli/visualiser/frontend/src/routes/library/set-page/use-member-body.test.tsx::never shows one set's checklist under another set's outline`

### DL65: A checklist item's ticked and unticked text is the renderer's own wording

- **Decided in**: plan
- **Status**: active
- **Alternatives**: have the view word it, as it words every other label
- **Why**: the spec's Wording convention lists it among the page's own
  chrome, worded as the approved export words it.
- **Cost**: the renderer holds two words of its own.
- **Enforced at**: `cli/visualiser/frontend/src/routes/library/set-page/ChecklistBlock.tsx` — `<span>{item.checked ? "ticked" : "unticked"}</span>`
- **Pinned by**: `cli/visualiser/frontend/src/routes/library/set-page/ChecklistBlock.test.tsx::words each item as ticked or unticked`

### DL66: A checklist item's chips are a list named by the item's text, and each group a region named by its heading

- **Decided in**: plan
- **Status**: active
- **Alternatives**: the prototype's research wording ("Profiles")
- **Why**: the renderer names no research concept, and the item's own text
  tells the chips of one item from another's.
- **Cost**: an item asked in two rounds names two lists alike.
- **Enforced at**:
  - `cli/visualiser/frontend/src/routes/library/set-page/ChecklistBlock.tsx` — `<ul className={styles.chips} aria-labelledby={textId}>`
  - `cli/visualiser/frontend/src/routes/library/set-page/ChecklistBlock.tsx` — `<section className={styles.group} aria-labelledby={labelledBy}>`
- **Pinned by**: `cli/visualiser/frontend/src/routes/library/set-page/ChecklistBlock.test.tsx::ChecklistBlock`

### DL67: The checklist's tick box takes the 4px radius token, not the export's 5px

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: add a `--radius-5` token, or a counted exception
- **Why**: the style gates ban radius literals, and no 5px radius token
  exists; one pixel on a 17px box is not worth a new token.
- **Cost**: a one-pixel difference from the export's box corners.
- **Enforced at**: `cli/visualiser/frontend/src/routes/library/set-page/ChecklistBlock.module.css` — `.tickBox {`
- **Pinned by**: none; the outline's visual-regression baseline will show it

### DL68: A linked mark resets its own underline, not every link's

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: reset `a { text-decoration: none }` app-wide, as the
  prototype's stylesheet does
- **Why**: a checklist's pair chips are the first marks shown as links,
  and the browser underlined them; the app's link system keeps its other
  links' decoration, so the reset belongs to the mark.
- **Cost**: any other component wrapping content in a link resets its own
  underline too.
- **Enforced at**: `cli/visualiser/frontend/src/routes/library/set-page/Mark.module.css` — `text-decoration: none;`
- **Pinned by**: `cli/visualiser/frontend/e2e/set-page.spec.ts::draws a linked pair without an underline`

### DL70: The open member's presence moves only on settled sightings, keyed by its project path

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - read removal straight from a 404 on the body, or from the set response
  - key presence by the set-relative path
  - hold presence in a ref, or update it in an effect
- **Why**: an invalidated cache never moves presence, so a refetch cannot
  flash a removed state; only a member seen present can become removed, so
  a path that never was a member reads absent, and one saved by
  delete-and-rename returns to present. A body the server just served
  outranks a failed set request. Every topic set shares paths such as
  `brief.md`, so presence is keyed by the project path; derived during
  render, no render shows one member's presence for another.
- **Cost**: a member removed and its set request failing reads present
  until the set answers again.
- **Enforced at**:
  - `cli/visualiser/frontend/src/api/use-member-presence.ts` — `if (setStanding === "failed" && bodyStanding === "current") return "listed";`
  - `cli/visualiser/frontend/src/api/use-member-presence.ts` — `const from = held?.openMember === openMember ? held.presence : "unseen";`
- **Pinned by**: `cli/visualiser/frontend/src/api/use-member-presence.test.ts::useMemberPresence`

### DL71: The document area reads an open path's presence alone, and a removed member stays watched

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - keep reading the cached set response and its standing for every path
  - stop watching a removed member, so its toasts end with the removal
- **Why**: one rule then decides member, not-found and removed, so a
  refetch never flashes not-found over a member being read; an unseen path
  shows the member at once when the cached set lists it, so moving within
  a set never shows loading. The removed state and the "Document deleted"
  toast name the same project path, so one deletion never shows under two
  paths, and the toasts keep watching a member that may be recreated.
- **Cost**: the removed state names the project path where the export's
  view 8a shows the set-relative one.
- **Enforced at**:
  - `cli/visualiser/frontend/src/api/open-document.ts` — `return isListedInCache(lookup, path)`
  - `cli/visualiser/frontend/src/api/use-open-document.ts` — `return openDocument.shows === "member" || openDocument.shows === "removed";`
  - `cli/visualiser/frontend/src/routes/library/set-page/DocumentArea.tsx` — `<MemberRemoved projectPath={projectPathOf(set, openDocument.path)} />`
- **Pinned by**: `cli/visualiser/frontend/src/routes/library/set-page/SetPage.live.test.tsx::SetPage live change`

### DL72: The reader's place is the topmost visible block, found again by its text and occurrence

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - keep the pane's `scrollTop` across an edit
  - anchor on a block's position in the document rather than its text
- **Why**: an external edit inserts or removes content above the reader,
  so a kept offset drifts; the block being read, found by its text and its
  occurrence among blocks with that text, survives edits elsewhere. When
  no block matches the pane is left alone rather than jumping. The body is
  compared by reference, so a composition held across a refetch restores
  only when what the pane renders swaps.
- **Cost**: a block whose own text was edited is not found, and the pane
  stays where it was.
- **Enforced at**:
  - `cli/visualiser/frontend/src/routes/library/set-page/use-document-pane-place.ts` — `const READING_BLOCKS = "h1, h2, h3, h4, h5, h6, p, li, table";`
  - `cli/visualiser/frontend/src/routes/library/set-page/use-document-pane-place.ts` — `function returnTo(pane: HTMLElement, place: ReadingPlace): void {`
  - `cli/visualiser/frontend/src/routes/library/set-page/DocumentArea.tsx` — `useDocumentPanePlace(reading.openMember, partsOf(body));`
- **Pinned by**: `cli/visualiser/frontend/src/routes/library/set-page/use-document-pane-place.test.tsx::useDocumentPanePlace`

### DL73: The live reading-place spec turns the browser's own scroll anchoring off

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - let Chromium's scroll anchoring keep the place, as it does unaided
  - turn scroll anchoring off in the app, so only the app keeps the place
- **Why**: Chromium's `overflow-anchor` already keeps the heading in view
  when a paragraph is inserted above it, so the spec passed without the
  app keeping the place at all; not every browser anchors, and anchoring
  can lose its node when the markdown re-renders. With anchoring off in
  the spec alone, it fails without the app's reading place and passes
  with it, and the app still gains the browser's anchoring where it
  exists.
- **Cost**: the spec checks the page under a style it does not ship with.
- **Enforced at**: `cli/visualiser/frontend/e2e/set-page-live.spec.ts` — `async function withoutNativeScrollAnchoring(page: Page): Promise<void> {`
- **Pinned by**: `cli/visualiser/frontend/e2e/set-page-live.spec.ts::updates the open member in place, toasts its path and keeps the heading being read in view`

### DL80: The reading place follows the composed parts, and nothing while no parts are shown

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - hand the hook the whole composed body, `awaiting` and `unreadable`
    included
  - keep handing it the fetched body
- **Why**: the fetched body changes when the raw file arrives, while a
  held composition keeps the pane unchanged, so the place was restored
  too early and the swap moved the reader; the parts keep one reference
  while held and change only when what the pane renders does. An
  `awaiting` or `unreadable` composition is a fresh value each render
  and renders no body, so it reads as no body, which the hook already
  never restores to or from.
- **Cost**: a member moving from unreadable back to parts keeps no place,
  as on its first load.
- **Enforced at**: `cli/visualiser/frontend/src/routes/library/set-page/DocumentArea.tsx` — `useDocumentPanePlace(reading.openMember, partsOf(body));`
- **Pinned by**: `cli/visualiser/frontend/src/routes/library/set-page/SetPage.live.test.tsx::keeps the heading being read at its offset when an outline edited during the view's refetch swaps in`

### DL90: The set page's request count is pinned by comparison with a minimal set

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - assert a fixed number of requests for the large set
  - assert only that no level-note body is requested
- **Why**: a fixed number breaks whenever the shell gains or loses a
  request unrelated to the set page; comparing a set of hundreds of
  members with one of two pins only what scales with the set, and every
  request under `/api/` except the event stream counts, so a request per
  member anywhere on the page is caught.
- **Cost**: a request the set page makes once whatever the set's size
  goes unnoticed.
- **Enforced at**: `cli/visualiser/frontend/e2e/set-page-requests.spec.ts` — `expect(largeRequests.urls.length).toBe(minimalRequests.urls.length);`
- **Pinned by**: `cli/visualiser/frontend/e2e/set-page-requests.spec.ts::a set of hundreds of members opens with the requests of a set of two`

### DL91: The request-count spec judges the network idle by its own count of served-data requests

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - Playwright's `waitForLoadState("networkidle")`
- **Why**: the page's event stream stays open for as long as the page
  does, so `networkidle` never settles on the set page (tried: it times
  out); the spec instead waits until none of the requests it counts is in
  flight and none has settled for 500ms.
- **Cost**: a request started more than 500ms after the last one settles
  is missed by the count.
- **Enforced at**: `cli/visualiser/frontend/e2e/set-page-requests.spec.ts` — `class ServedDataRequests {`
- **Pinned by**: `cli/visualiser/frontend/e2e/set-page-requests.spec.ts::a set of hundreds of members opens with the requests of a set of two`

### DL100: The rendering sets are the prototype's files, renamed only where their directory differs

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - write the sets by hand in the builder's shape
  - keep the prototype's `id` and `slug` in every variant
- **Why**: generated once from `data-research-sets.jsx`, every member is
  byte for byte what the prototype parses, so a difference in a rendering
  is the app's; each variant's `id` and `slug` become its directory name
  so no two sets share a lifecycle slug, while titles stay the
  prototype's so the headers match.
- **Cost**: four sets share the title "Research Topic: LLM Agent
  Planning" in the library listing.
- **Enforced at**: `cli/visualiser/server/tests/fixtures/meta/research/topics/llm-agent-planning-reopened/manifest.md` — `slug: "llm-agent-planning-reopened"`
- **Pinned by**: `cli/visualiser/server/src/indexer.rs::topic_research_indexes_its_root_and_slotted_members`

### DL101: The set header's eyebrow takes the page eyebrow's recipe

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - the export's own eyebrow: 10.5px in the muted colour
- **Why**: the export draws the set header's eyebrow in mono caps, as
  every page eyebrow is drawn; the app already settles that recipe at
  11px in the faint colour, and one eyebrow across pages keeps it.
- **Cost**: the set eyebrow is half a pixel larger and a step fainter
  than the export's.
- **Enforced at**: `cli/visualiser/frontend/src/routes/library/set-page/SetHeader.module.css` — `color: var(--ac-fg-faint);`
- **Pinned by**: `cli/visualiser/frontend/tests/resolved-styles/set-page-resolved-styles.spec.ts::the set header's eyebrow shares the page eyebrow's recipe`

### DL102: A checklist draws its pairs as tags; every other mark stays a pill

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - a pair look carried by the view
  - every mark drawn as a pill, as Phase 5 left it
- **Why**: the export draws status-like marks as pills and pairs in the
  tier-pill family with 4px corners; which family a mark belongs to is
  where the renderer places it, not what the view says of it, so the
  checklist asks `Mark` for the tag shape.
- **Cost**: a future place for tag-shaped marks has to ask for the shape
  too.
- **Enforced at**:
  - `cli/visualiser/frontend/src/routes/library/set-page/ChecklistBlock.tsx` — `<Mark mark={chip} shape="tag" />`
  - `cli/visualiser/frontend/src/routes/library/set-page/Mark.module.css` — `.mark[data-shape='tag'],`
- **Pinned by**:
  - `cli/visualiser/frontend/src/routes/library/set-page/ChecklistBlock.test.tsx::draws its chips as tags, not as status pills`
  - `cli/visualiser/frontend/tests/resolved-styles/set-page-resolved-styles.spec.ts::an outline's pair is drawn as a tag with square corners`

### DL103: An entry nested under another is drawn compact, as the export draws a level note

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - a level-note look carried by the view
  - nested entries drawn as their parents are, as Phase 6 left them
- **Why**: the only entries the view nests are a finding's level notes,
  which the export draws tighter, their question at 12px in the body
  colour and "no follow-ups" in italics; drawing by nesting keeps the
  renderer free of member kinds.
- **Cost**: any entry a later view nests is drawn as a level note is.
- **Enforced at**: `cli/visualiser/frontend/src/routes/library/set-page/NavigationEntry.module.css` — `.children .label {`
- **Pinned by**:
  - `cli/visualiser/frontend/tests/resolved-styles/set-page-resolved-styles.spec.ts::a level note reads its question small in the body colour`
  - `cli/visualiser/frontend/tests/resolved-styles/set-page-resolved-styles.spec.ts::a level note with no follow-ups says so in italics`

### DL104: A notice's link runs on from its body's last sentence

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - the link on a line of its own below the body, as Phase 6 drew it
- **Why**: the export's set-level error ends its sentence with "Open
  manifest.md" in the body's own size; a separate line drew it larger
  than the sentence it belongs to.
- **Cost**: none beyond the layout.
- **Enforced at**: `cli/visualiser/frontend/src/routes/library/set-page/Notice.tsx` — `<NoticeLink link={notice.link} />`
- **Pinned by**:
  - `cli/visualiser/frontend/src/routes/library/set-page/Notice.test.tsx::runs its link on from its body's last sentence`
  - `cli/visualiser/frontend/tests/resolved-styles/set-page-resolved-styles.spec.ts::a set-level error's link reads at its sentence's size`

### DL105: The visual-regression container mounts one fixture set read-write

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - mount the whole fixture root
  - delete the member through the host before the container captures
- **Why**: view 8a deletes the open finding while the page shows it, and
  only the container's spec knows when the page is open; mounting just
  `llm-agent-planning` keeps the container's reach to the one directory
  it changes.
- **Cost**: the container, running as root, can write that set; teardown
  must restore it and hand it back to the host's uid and gid.
- **Enforced at**: `tasks/test/e2e.py` — `"-v", f"{MUTABLE_FIXTURE_SET}:{MUTABLE_SET_MOUNT}",`
- **Pinned by**: `tests/unit/tasks/test_e2e_docker.py::TestDockerVisualCommand::test_mounts_the_set_a_view_deletes_from_read_write`

### DL106: A fixture guard names its scope: the meta root, or one set directory

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - a second snapshot module for the Docker lane
- **Why**: the host lane guards the editable files of the whole meta
  root, the Docker lane only the one set it may change; one guard taking
  the scope keeps a single snapshot and restore step, and a set scope
  restores every file of the set even when it is gone.
- **Cost**: none beyond the scope argument.
- **Enforced at**: `cli/visualiser/frontend/e2e/fixture-snapshot.ts` — `export function guardFixtures(scope: FixtureScope, snapshotFile: string): void {`
- **Pinned by**: `cli/visualiser/frontend/e2e/fixture-snapshot.test.ts::guardFixtures and releaseFixtures for a lone set directory > restores every file of the set, recreating a nested member deleted after the guard`

### DL107: The Docker lane guards only its mounted set and hands it back to the host's owner

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - reuse the host lane's setup, which reads `.e2e-port` and publishes
    `BASE_URL`
  - run the container as the host's user
- **Why**: inside the container only the mounted set exists and the
  origin is fixed by the invoke task; the container runs as root for
  `npm ci`, so a file it recreates would otherwise stay root-owned on the
  host.
- **Cost**: the guard's snapshot file is the Docker lane's own,
  `.e2e-docker-fixture-snapshot.json`.
- **Enforced at**:
  - `cli/visualiser/frontend/e2e/docker-global-teardown.ts` — `for (const path of pathsWithin(set.directory)) changeOwner(path, uid, gid);`
  - `cli/visualiser/frontend/playwright.docker.config.ts` — `globalSetup: "./e2e/docker-global-setup.ts",`
- **Pinned by**:
  - `cli/visualiser/frontend/e2e/docker-global-fixtures.test.ts::the Docker lane's guard over its mutable set > recreates a member a view deleted, and hands every path back to the host`
  - `cli/visualiser/frontend/e2e/docker-global-fixtures.test.ts::the Docker lane's guard over its mutable set > leaves the origin alone and needs no port file`

### DL108: View 6a masks its Sources heading and everything after it

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - capture 6a's Sources as the app draws them today
- **Why**: Sources rendering is PP-1000's; a baseline of today's plain
  list would fail the moment PP-1000 lands without saying anything about
  the set page.
- **Cost**: the baseline says nothing about the finding's Sources until
  PP-1000 replaces the mask.
- **Enforced at**: `cli/visualiser/frontend/tests/visual-regression/set-page.spec.ts` — `masks: (page) => [sourcesOnwards(page)],`
- **Pinned by**: `cli/visualiser/frontend/tests/visual-regression/set-page.spec.ts::view 6a finding-with-level-notes (light)`
