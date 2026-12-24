---
type: "codebase-research"
id: "2026-12-17-PP-1001-topic-research-set-page"
title: "What PP-1001's set page renderer and the 2026-12-11 design gaps build on"
date: "2026-12-17T09:31:04+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1001"
parent: "work-item:PP-1001"
topic: "What PP-1001's set page renderer and the 2026-12-11 design gaps build on"
tags: ["research", "codebase", "visualiser", "frontend", "set-page", "topic-research", "design-gaps"]
revision: "fb97a50e580016f4f7c963c66cce7dfe28f8275c"
repository: "accelerator"
last_updated: "2026-12-17T09:31:04+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# What PP-1001's set page renderer and the 2026-12-11 design gaps build on

**Date**: 2026-12-17 09:31 UTC
**Author**: Toby Clemson
**Git Commit**: fb97a50e580016f4f7c963c66cce7dfe28f8275c
**Branch**: visualisation-system workspace (detached jj working copy)
**Repository**: accelerator

## Research Question

What does the plan for PP-1001 (`meta/work/PP-1001-topic-research-set-page.md`)
need to know to build the generic set page renderer, meet the work item's own
requirements, and close every gap in
`meta/research/design-gaps/2026-12-11-current-app-vs-claude-design-prototype.md`
except the Sources gaps (PP-1000)? The approved reference is the export at
`meta/prototypes/2026-12-10-224350-claude-design-prototype/`. Drift that only
the 2026-09-10 gap analysis records is out of scope.

## Summary

Every blocker (PP-994, PP-996, PP-998, PP-999, PP-1002) is done. The server
already serves everything the renderer reads. `GET /api/sets/{type}/{setId}`
returns the set, its root and its members, with `set.views`. `GET
/api/sets/{type}/{setId}/views/topic` returns topic research's set page
document, with every label already worded. The frontend has TypeScript types
for that document (`api/types.ts:215-400`) and a contract fixture holding a rich
topic page, an untrusted one and an every-element showcase. It has **no fetcher,
query key, hook or component** for views yet. Nothing in the frontend reads
`presentation`. Today the set root and every member render through
`LibraryDocView`, chosen in `LibraryDocLayout`.

The renderer is therefore almost wholly frontend work, in five parts:

- a view fetcher and query;
- dispatch on `presentation === "set-page"`;
- the page (nav, header, banner, member view with line replacements and the
  checklist, state panels);
- live update;
- the visual and test harness.

The design gaps add shell-wide work, some of which crosses into the server:

- the lifecycle chip colour blend;
- `--rs-*` mark tokens;
- a `statusRamp` declaration, which **exists nowhere today**;
- status on the landing card's `latest` and on search rows, which are absent
  from the wire;
- breadcrumb truncation;
- a shared link class;
- the dev page's Links demo;
- the tab title;
- a sidebar zero count;
- set-page scrolling.

Three of the gap analysis's "Removed features" each need a decision before
anything is removed: the aside, the lifecycle cluster page, and the document
not-found state. So do the sidebar zero count and the tab title. No document
in `meta/` records an answer.

## Detailed Findings

### 1. The contract the renderer consumes

The source is the spec `meta/specs/2026-11-24-set-member-api.md`, "Set views",
lines 157–342, and ADR-0081.

**Routes**

- `GET /api/sets/{type}/{setId}` (`cli/visualiser/server/src/api/sets.rs:127-165`)
  returns `{ set: {type, id, directory, presentation, views: [{name, href}]}, root, members }`.
  - Members are sorted by `setRelativePath` and carry no bodies. A document
    member has `title`, `frontmatter`, `frontmatterState` and `etag`.
  - `views[].href` is an API path, with `setId` percent-encoded.
- `GET /api/sets/{type}/{setId}/views/{name}` (`set_views.rs:19-37`). It answers
  `404 {error}` when there is no view by that name.
- `GET /api/docs/{directory}/{setRelativePath}` serves bodies, with a
  **quoted** `ETag` header.
- `GET /api/types`: each entry has
  `set: {root, documentSlots, assetSlots, presentation} | null`. There is **no
  `statusRamp`**: a grep of `cli/` finds none.

**The set page document**

The model is `cli/corpus/src/set/page.rs`. The wire form is
`cli/visualiser/server/src/api/set_page_wire.rs`, which has no
`skip_serializing_if`, so every key is always present and holds `null` when
absent. Its shape:

```
{ header: {title, marks: Mark[], meta: Text|null},
  banner: Notice|null,
  defaultMember: string|null,
  sections: [{ title, count|null, note: Text|null,
               empty: {title, body: Text}|null,
               groups: Group[]|null, entries: Entry[]|null }],
  members: [{ path, title|null, marks: Mark[], notes: Text[],
              body: { replacements: [{firstLine, lastLine, block}],
                      unreadable: Notice|null, etag: string|null } }] }
Group  = {tag|null, heading, subheading|null, empty: Text|null, entries}
Entry  = {href|null, label: Text|null, path|null, tag|null,
          tokens: [{style: emphasis|muted|mono, text}], marks, notes: Text[],
          details: {heading, items: Text[]}|null,
          reveal: while-open|always, children: Entry[]}
Mark   = {tone, pip: filled|hollow|faded|null, text, detail|null, href|null}
         tone ∈ neutral quiet strong accent green amber red stage-1..stage-5
Notice = {tone: neutral|warn|error, title|null, body: Text, link: {href,text}|null}
Text   = Span[];  Span = {kind: plain|code, text} | {kind: link, href, text}
Block  = {kind: "checklist", summary: Text|null,
          groups: [{heading|null, items: [{checked, tag|null, text: Text,
                     meta: Text[], chips: Mark[]}]}]}
```

The frontend types are in `cli/visualiser/frontend/src/api/types.ts:215-400`,
named `PageText`, `PageSection`, `PageGroup` and `PageEntry`. The open enums
are declared as const arrays: `PAGE_TONES`, `PAGE_PIPS` and the rest. These
types are used only by `api/testing/server-contract.test.ts`.

**Conventions the renderer must follow** (spec lines 301–342)

- **Paths.** Every `href` and `path` in the document is set-relative and not
  percent-encoded. Encode only when building `/api/docs` URLs or routes.
- **Tolerance** (lines 316–329). An unknown tone renders as `neutral`. An
  unknown pip renders as none. An unknown style renders as plain. An unknown
  reveal renders as `always`.
  - Spans: a span that is a bare string renders as that string. An object span
    renders as its `text` when that is a string, and as nothing otherwise.
  - A section holding neither groups nor entries shows its `empty`.
  - A replacement with an unknown block renders as the lines it would replace.
  - Unknown keys are ignored.
- **Wording** (lines 303–310). The renderer's own chrome covers the removed
  state, the deletion toast, the not-found state, the link back to the set,
  and ticked/unticked. Its wording follows the approved export (see §3).
- **Body etag** (lines 276–279). If the fetched body's etag differs from
  `body.etag`, show the body **without** replacements. `fetchDocContent`
  (`api/fetch.ts:182-195`) returns the header quoted; `body.etag` is unquoted.
  PP-1001's own criterion adds that a replacement whose lines the body no
  longer holds is dropped. Implement both rules.
- **An `error` notice** is announced with `role="alert"`.
- **Plain member view.** A member absent from `members[]` presents as the plain
  member view.
- **Snapshots** (lines 335–342). The set response and the view are separate
  snapshots and may briefly disagree. Re-request the view on any change event
  for the set.
- **One view per set type** (ADR-0081 L113–119). Render the single
  `set.views` entry. With `views: []`, list the members plainly.
- **PP-1000.** Its Sources will arrive as a new block kind inside
  `body.replacements` (PP-1000 work item, :116–128, :240–243). Until then the
  unknown-block rule renders Sources as literal markdown. The spec's older
  "Extension points" passage, which describes a `sources` field (:151–155), is
  stale.

**SSE** (`change_broadcast.rs:105-171`)

The payload is
`{type: "doc-changed", action: created|edited|deleted, docType, path, etag?, timestamp}`.
- `path` is project-relative.
- There is **no `setId` or `setRelativePath`**. The renderer must match events
  by the `set.directory` prefix.
- `etag` is absent both for deletions and for assets, so a missing etag does
  not alone mean a deletion.

### 2. What the topic view emits (PP-1002, `cli/research-views/src/topic_page.rs`)

**Header** (86–108)

- The title is the manifest `title`, or the set id when the manifest is
  untrusted.
- Marks:
  - a status mark with tone `stage-1`…`stage-5`, worded "Briefed" … "Complete"
    (`wording.rs:83-91`);
  - a `strong` "reopened" mark;
  - under a set-level error, a `red` "set error in manifest.md" mark instead.
- `meta` reads "N rounds · M findings". It is `null` under a set-level error.

**Banner** (110–125)

There is a banner only when the manifest is untrusted. It has `tone: error`,
title "Set manifest unreadable", one of three bodies (`wording.rs:65-80`), and
the link "Open manifest.md".

**Default member** (`research/src/topic/opening.rs:8-26`)

- Trusted manifest: `primary` if it names a member, otherwise `brief.md`,
  otherwise the manifest.
- Untrusted manifest: `brief.md`, or `null`.

**Sections, in order** (127–138)

1. **Set.** Entries only, no count. Labelled links "Manifest", "Brief",
   "Outline" and "Synthesis", each with `path`.
   - Note entries mark what is absent: "No brief.md", "No outline yet",
     "No outline.md", "No synthesis yet", and the notes for an unrecognised
     brief or outline and for an unreadable outline.
   - A stale synthesis carries an `amber` "stale" mark, whose `detail` is
     "covers X of Y rounds" or "written before reopening".
2. **Findings.** One group per focus area: tag `Q1`, heading the question,
   subheading "round 1" or "rounds 1, 2".
   - A group with no findings has `empty` "not yet researched".
   - Each finding entry has `reveal: while-open`, a profile token (`emphasis`),
     "depth N" and "round N" tokens (`muted`), and the `quiet` mark "unassigned
     profile".
   - Its children are level notes with `reveal: always`. A level note has tag =
     lineage, a "level N" token, `details` {heading "follow-ups"} or the note
     "no follow-ups", and label = its question.
   - `count` is `null` when there are none, and the section's `empty` is then
     "No findings yet".
   - Edge case: an untrusted outline can give `count: 3`, `groups: []` and
     `empty: null` together (`api_topic_page.rs:268`).
3. **Unmatched findings.** Present only when there are any. It has a count
   and the note "question not in the outline".
4. **Reports.** Label = the question. Coverage marks are `green` "answered" or
   `amber` "partial", followed by an `amber` stale mark. A reopened set adds
   the note "may be out of date: the set has been reopened". With no reports,
   `empty` is "No reports yet".
5. **Unrecognised documents.** Present only when there are any. Each entry has
   `href` and `path`, plus a reason note (`wording.rs:224-258`).

**Members** (400–440)

- The member set is the manifest plus every member.
- `title` is the frontmatter title, or the file name.
- Marks, in order:
  1. a role mark: the kind, or `red` "unrecognised" with the reason as `detail`;
  2. a status mark, only when the manifest is trusted;
  3. coverage;
  4. stale;
  5. a date.
- Reports carry the reopened note.

**Outline** (442–489)

- One replacement over the round lines, holding a checklist.
- Summary: "N rounds · M outline items · R of P pairs researched".
- One group per round, headed "Round N".
- Each item has `tag` "Qn", `meta` "also asked in round(s) …", and one chip per
  profile, with `detail` researched / outstanding / skipped:
  - researched: `accent`, `filled`, `href` to the finding;
  - outstanding: `neutral`, `hollow`;
  - skipped: `quiet`, `faded`.
- An unreadable outline gives `unreadable` a notice with tone `neutral` and no
  title.
- `body.etag` is filled only for bodies the view read, which today means only
  the outline.

PP-1002 renamed "unplaced" to "unrecognised" with six reasons after the export
was approved, and edited the export to match (PP-1002 plan :805–842). The
2026-12-10 inventory and the gap analysis still say "Unplaced documents" and
list four reasons. Follow the export's source and the served document.

### 3. The approved prototype

All paths are under `meta/prototypes/2026-12-10-224350-claude-design-prototype/prototype-full/`.

**Files**

- `src/view-research-set.jsx`: the page, and every label in `RSET_LABELS`
  (:29–117).
- `src/research-set-model.jsx`: the prototype's own derivation. This is
  PP-1002's job in production; use it as a reference only.
- `src/view-research-renderings.jsx`: the renderings index (:17–50) and the
  label table (:87–166).
- `src/app.css`: the set-page CSS at 2013–2333.

**Renderings** (views; open member in brackets)

| View | Set | Open member | Shows |
|---|---|---|---|
| 1 | briefed | brief | empty cards for the outline, synthesis, findings and reports |
| 2 | outlined | outline | checklist, every pair outstanding |
| 3 | researching | outline | ticked round 1; arxiv skipped; unassigned profile; "rounds 1, 2" |
| 4a | synthesised | synthesis | report marks: answered, partial, stale split |
| 4b | — | partial report | header chips `report`, Complete, `partial`, date; Gaps in the body |
| 4c | complete | synthesis | — |
| 5 | reopened | synthesis | reopened mark; synthesis "stale \| written before reopening"; report notes; "not yet researched" |
| 6a | — | finding | level notes `1`, `2-1`, `2-2`, `3-1-1`; Sources region (masked) |
| 7 | — | `findings/notes.md` | unmatched group, six unrecognised entries, raw `<pre>` body |
| 8a | — | removed finding | warn state "Document removed"; toast "Document deleted"; nav "9 findings" |
| 8b | — | missing path | neutral state "No document at this path" |
| 9 | set-level error | brief | error banner above the brief; title = set id; no meta |

Views 6b and 6c are Sources renderings and belong to PP-1000.

**Layout and scrolling** (`app.css`)

- `.ac-main:has(> .ac-rset){overflow:hidden;scrollbar-gutter:auto}` (:2019).
- `.ac-rset` is a grid: `304px minmax(0,1fr)`, or `336px` at ≥1536px. It has
  `height:100%`.
- The nav is `overflow-y:auto` with its scrollbar hidden, `padding:16px 8px
  40px`, 13px text, on the `--ac-bg-sidebar` background.
- The doc pane is `overflow-y:auto; scrollbar-gutter:stable`. Its inner
  column is `max-width:820px; padding:28px 40px 80px`.
- The doc pane resets to `scrollTop = 0` when the member changes
  (`view-research-set.jsx:662`). This is a member *change*, not a content
  edit. PP-1001 still requires the reader's place to be kept on an external
  edit.

**Anatomy**

- Header: eyebrow (16px glyph, "Topic research", mono 10.5px uppercase), title
  link (Sora 600 16px), status row, meta (mono 11px).
- Sections: `h2` mono 10.5px uppercase, with the count right-aligned and hidden
  when zero.
- Rows: `a.ac-rset__item` with `aria-current="page"` when active. The active
  row has the `accent-faint` background, `accent` text and weight 500. The
  filename sits right in mono 11px.
- Focus areas: `Qn` + question at 12.5px, rounds line indented 34px, findings
  list padded 24px.
- Level notes: `ul[aria-label="Level notes"]` with a 1px `stroke-strong` left
  rule; lineage in mono; follow-ups as a list with a dash drawn by `::before`.
- Empty cards: dashed border, sunken background, Sora 12.5px title.
- Document head: path line in mono 11px, `h1` Sora 600 28px, chips row.
- State panels: a 3px left rule in the tone colour. The removed and not-found
  states are `role=status`; the error state is `role=alert`. The back link is
  "‹ Back to {set title}".
- Outline: a summary bar, then per round an `h2` and a card list. An item is a
  17px tick box, `Qn`, the question, "ticked"/"unticked", "also asked in round
  N", and pair chips. Each pair chip has a dot drawn by `::before` (filled,
  ring or faded) and a divider before the state.
- Size: every chip, mark and pill in the set page is forced to `height:22px;
  line-height:20px; font-size:10.5px` (:2323–2332).

**Mark colours.** `--rs-green`, `--rs-amber` and `--rs-red`, each with `-bg` and
`-bd` variants, light and dark, scoped to `.ac-rset` (:2020–2033).

**Mapping to document tones.** Mark tones map onto the prototype's classes:

| Document tone | Prototype class |
|---|---|
| `green` | `--cov-answered` |
| `amber` | `--stale` / `--cov-partial` |
| `red` | `--unrecognised` / `--error` |
| `strong` | `--reopened` |
| `quiet` | `--unassigned` |
| `stage-N` | lifecycle chip |

Pair chips map as `accent`/`filled` → researched, `neutral`/`hollow` →
outstanding, and `quiet`/`faded` → skipped.

**Renderer chrome wording** (the renderer's own)

- "Document removed" / "{path} was deleted from disk while you were reading
  it."
- Toast: "Document deleted" / "{path} was deleted from disk."
- "No document at this path" / "{set id} has no member at {path}."
- "Back to {set title}".
- "ticked" / "unticked".

### 4. The frontend today (`cli/visualiser/frontend/src/`)

**Routing** (`router.ts`)

- `/library/$type/$documentId` renders `LibraryDocLayout` (:118–122).
- Its splat child `/library/$type/$documentId/$` is `setMemberRoute`, with crumb
  `_splat || NO_CRUMB` (:124–128).
- `LibraryDocLayout.tsx:5-8` renders `<Outlet/>` for a set member and
  `<LibraryDocView/>` otherwise. This is the dispatch point for `set-page`.
- `useLibraryAddress()` (`api/use-library-address.ts`) returns either
  `listed-document` or `set-member {setId, memberPath}`.
- A set type resolves only by its root's `id` (PP-998 D2).

**Lookup**

- `useLibraryDocument(address)` (`api/use-library-document.ts:56-194`) returns
  `resolving`, `missing{page|document|path|member}`, `unreadable`, or
  `found{document: DocumentBeingRead}`.
- It uses `fetchDocs`, `useSetDeclarations()` and `fetchSet` under
  `queryKeys.set(type, setId)`.
- `resolveSetMemberAddress` (`library-document-address.ts:117-127`) never
  addresses assets.

**LibraryDocView** (`routes/library/LibraryDocView.tsx`)

- Header: `Page` with `EyebrowLabel`, title, and `FrontmatterChips` coloured by
  `chipVariantFor(type, status)`.
- Aside:
  - Related artifacts;
  - File (relPath, etag, size);
  - Cluster.
- Body:
  - a malformed-frontmatter banner;
  - `FrontmatterTable`;
  - `MarkdownRenderer(stripFrontmatter(content))`.
- A content 404 becomes `DocumentMissing`. This is how a deletion while reading
  turns into "Document not found" today. PP-1001 replaces that with the removed
  state for set pages.
- The member not-found state already says "We couldn't find the document
  `<memberPath>` in the set {title}." and has "Back to set"
  (`recovery/NotFoundSurface.tsx:45-81`). PP-998 D17 reworded it.

**Data and SSE**

- Query keys (`api/query-keys.ts:44-76`):
  - `set(type, setId)` = `["set", type, setId]`;
  - `setPrefix(type)` = `["set", type]`;
  - `docContent(relPath)`.
- Every `doc-changed` event already invalidates `setPrefix(docType)` and
  `docContent(path)` (`api/use-doc-events.ts:89-117`, batched over 50ms). A
  view key nested under `["set", type, setId, …]` would therefore refetch
  live with no new wiring.
- `useExternalEditToast` (`api/use-external-edit-toast.ts:32-55`) fires when the
  event path equals `useActiveDocRelPath()`. It shows "External edit detected"
  / "`<relPath>` was created|updated|deleted while you were looking at it."
- The same hook is today's deletion toast. The export's deletion toast reads
  "Document deleted" / "{path} was deleted from disk.", so the renderer must
  either reword it or raise its own.
- `useActiveDocRelPath` resolves a member route, so member toasts already work
  (`RootLayout.externalEdit.test.tsx:401-441`).

**Status chips**

- `api/status-variant.ts:75-100`: `CHIP_SCALE: Record<DocTypeKey, …>` names
  topic research as the only lifecycle-scale type.
- `chipVariantFor` is used by:
  - the collection table, which renders a raw `Chip` with no sentence case
    (`LibraryTypeView.tsx:116,283`);
  - the filter facets, where the doc type already reaches the chip
    (`LibraryTypeView.tsx:229`, `FilterPill.tsx:170`);
  - document and member headers.
- `StatusBadge` takes only `{value, variant?}`.

**Layout**

- `RootLayout.module.css:24-39`: `.main { overflow-y: scroll }` is
  `<main data-scroll-root>`.
- `Page.module.css` caps the width at `--ac-content-max-width`.

**Set-agnostic guard**

- The guard is `api/testing/library-addressing-boundary.ts`.
- `SET_DOC_TYPE_NAMES` comes from the contract fixture's set types.
- `SET_AGNOSTIC_MODULE_FILENAMES` is an **opt-in** list of 10 files, and is
  duplicated in `api/testing/library-addressing-boundary.test.ts:102-119`.
- Every new renderer module must be added in both places, and each filename
  must be unique.
- The check is a substring test. It would catch "topic-research" or
  "TopicResearch", but not status names or labels. PP-1001's "no research
  status or label" rule needs a wider banned list, which could take the
  statuses and labels from the contract's topic pages.
- `status-variant.ts` is exempt.

### 5. Design gaps in scope, current state, and what closing each needs

| Gap (2026-12-11 analysis) | Current production | Needed |
|---|---|---|
| Lifecycle chip blend | `Chip.module.css:59-83` paints the raw stage colour. Tokens are in three hand-mirrored blocks of `styles/global.css` (:158–166, :432–439, :510–515) and in `styles/tokens.ts`. `styles/lifecycle-chip.test.ts:36-64` asserts the raw fills. | Add `--ac-lifecycle-fill-mix` (32%/36%) and `--ac-lifecycle-edge-mix` (90%/74%) to all three blocks. Apply the oklab `color-mix` to background and border. Rework the accessibility gate around the blended colour. |
| `--rs-*` mark tokens | None. | Add 9 tokens per theme (light, `[data-theme=dark]`, and the prefers-color-scheme mirror), scoped to the set page. Sources tier tokens are PP-1000's. |
| StatusBadge reach and `statusRamp` | `CHIP_SCALE` is a per-type map. There is no `statusRamp` on the wire (`corpus/src/set.rs:21-52`, `doc_type_view.rs:37-70`, `types.ts:126-133`). Filter facets are already routed. | Add `statusRamp` to the set declaration: Rust `SetDeclaration`, `research-declarations/src/topic.rs`, `SetView`, TS `DocTypeSet`, and the contract fixture. Key the scale off `setDeclarationOf(type)?.statusRamp`. Move the collection table onto `StatusBadge`. The set header and member marks on the set page come from the document's `stage-N` tones, not from `StatusBadge`. |
| Landing card status | `LibraryOverviewHub.tsx:55-82`. `latest` is `{title, slug, modifiedAt}`: server `aggregates.rs:31-48`, wire `library.rs:45-59`, TS `types.ts:673-677`. | Carry `status` from root frontmatter through all three layers. Render the chip for ramp types only. |
| Search status | `SearchResultsPanel.tsx:68-101`. Row: `search.rs:29-39`, TS `fetch.ts:272-300`. | Add `status` to the row. Render the chip for ramp types. Decide what a set member's row shows (in the prototype only manifests are searched). |
| Breadcrumb | The content `Library › type › setId › member path` already exists, and the set-id crumb is already a link. `Breadcrumbs.module.css` has no truncation. In the Topbar only the brand and divider are `flex-shrink:0`. | Container `min-width:0; overflow:hidden; nowrap`. Per-crumb ellipsis with a `title`. Earlier crumbs `max-width:240px`. Last crumb `flex-shrink:100; max-width:none`. Origin pill, SSE indicator and toggles `flex:none`. The prototype uses 13px and a chevron separator (`app.css:155-165`, `app-shell.jsx:122-163`). |
| Link system | There is no base `a` reset and no `.ac-link`. Wikilinks render as bare `<a>`, because `MarkdownRenderer` has no `a` override. `FrontmatterTable.module.css:32-46` changes colour on hover. `LifecycleClusterView.module.css:4-13` and `DevDesignSystem.module.css:306-308` underline on hover. | Add a global `a:hover` reset and a shared global link class: accent, 1px dashed rule, `accent-faint` hover, 2px focus ring, `transition:none` under reduced motion (prototype `app.css:964-985`). Apply it to wikilinks, through an `a` component or `hProperties`, and to frontmatter links. Remove the hover underlines. |
| Dev Links demo | "Link" demo at `DevDesignSystem.tsx:842-850`. Its test counts 7 `[data-btn]` (`DevDesignSystem.test.tsx:312-315`). | Rename it "Links" and show inline, row and command links plus the caption "No link is underlined on hover." (`view-dev.jsx:591-610`). Update the count. |
| Sidebar zero count | `Sidebar.tsx:112-114` omits a count of 0, and `Sidebar.test.tsx:335-342` locks that in. | Needs a decision. To show 0, change the guard to a null check and flip the test. |
| Tab title | `index.html:6` is "Accelerator Visualiser", and nothing sets `document.title`. | The prototype only renames to "Accelerator · Visualiser" and gives members no title of their own. Needs a decision on per-route titles. |
| Set page scrolling | `.main { overflow-y: scroll }`. | Give `.main` `scrollbar-gutter: stable` (equivalent). While the set page is mounted, turn off main scrolling through `:has()` or a route class. The nav and doc pane scroll separately. The scroll-spy root (`data-scroll-root`) stays valid for other pages. |
| Dispatch by declaration | Nothing reads `presentation`. | In `LibraryDocLayout`, branch on `setDeclarationOf(type)?.presentation === "set-page"` for both the set URL and member URLs. `entry-point` keeps `LibraryDocView`. |
| Member routes, collection rows → set | Done in PP-998. `libraryLink` sends a root to the set URL. | None. |
| Net-new set page features | Absent. | The renderer, per §1–§3. |
| Renderings index and `?state=` tooling | Absent. | Not built into the app; it serves as the acceptance reference only (gap analysis :273–279). |
| Removed: aside, cluster page, doc not-found | All present. | Needs a decision; see Open Questions. |

### 6. Test harness

**Visual regression**

- Specs are in `frontend/tests/visual-regression/` and run only in Docker
  (`playwright.docker.config.ts:18-40`).
- Baselines are stored as `__screenshots__/<spec>-snapshots/<id>-visual-regression.png`.
- Template: `library-doc-view.spec.ts`. It sets a 1440×900 viewport, applies
  the theme, waits for "Loading…" to go and for `document.fonts.ready`, then
  takes the screenshot with `maxDiffPixelRatio: 0.05` and
  `mask: [relativeTimeMask(page)]` (`tests/lib/helpers.ts:7-8`).
- Run with `mise run test:e2e:visualiser:docker` to compare and
  `mise run test:e2e:visualiser:docker:update` to update; both take `--filter`.
- Every existing spec takes both light and dark.
- The prototype's panes scroll internally, so a capture shows only the
  viewport (inventory :865–868).

**End-to-end**

- The server is `e2e/start-server.mjs`. It serves
  `cli/visualiser/server/tests/fixtures/meta` in place, with no copy.
- The topic-research fixture sets there are thin:
  - `prompt-caching-economics` has a manifest, one finding and one report, and
    names a `synthesis.md` it does not have;
  - three more sets hold only a manifest.
- None of them has a brief, an outline, level notes or a synthesis.
- `e2e/fixture-snapshot.ts:23-33` restores only manifests, inventories and work
  items. Members a spec adds or deletes need `try/finally` clean-up or a wider
  snapshot.
- Good sources for new fixture sets:
  - `skills/research/research-topic/evals/project/meta/research/topics/llm-agent-planning/`
    (PP-1002's handed-on browser check expects ten findings under six focus
    areas, level notes `1.md` then `2-1.md`, "Synthesised" and no stale mark);
  - the tempdir sets in `cli/visualiser/server/tests/api_topic_page.rs` and
    `frontend_contract.rs`.
- The 60/600/10 request-count fixture does not exist. It must be generated
  under the fixture root and removed afterwards, because the server serves only
  that root.
- There is no Playwright request-counting precedent. Use `page.on("request")`
  filtered to `/api/` and excluding the long-lived `/api/events`.
- SSE mutation pattern: `e2e/library-links.spec.ts:93-129` waits on
  `activity-live-badge`, then appends and restores the file. Toasts appear in
  `toaster-region-polite` and `toaster-region-assertive`.
- Scroll assertions can follow `e2e/dev-design-system.spec.ts`. The set page's
  scroll container is the doc pane, not `[data-scroll-root]`.

**Component tests**

- Component tests use `vi.spyOn(fetchModule, …)`; there is no MSW.
- The closest template is `LibraryDocView.test.tsx:1029-1330` (set member URL).
  It uses `declareSet` (`test/doc-types.ts`), `notesSet` builders
  (`test/notes-set.ts`), `serveBodies`, and `renderAt` with the real
  `routerOptions` and `createMemoryHistory`.
- SSE injection: `RootLayout.externalEdit.test.tsx:78-154,367-388`.
- Supplied documents for renderer tests: `api/testing/server-contract.json`.
  - `topicPage` starts at about line 795, and the untrusted page at about 1540.
  - `everyElement` (about line 70) holds every element, tone, pip, style,
    reveal and notice tone.
  - Regenerate it with `ACCELERATOR_REFRESH_FRONTEND_CONTRACT=1`.
- The test-only set type `notes` lets tests avoid naming real types. A
  `set-page` test type with a test-supplied view serves the presentation
  criterion.
- `tests/lib/detail-route-slugs.ts:34,45-61` maps topic research to
  `prompt-caching-economics`, and expects an `<article>` on the detail route.
  The prototype's member is `article.ac-rset__article`, which keeps that.

## Code References

- `cli/visualiser/frontend/src/router.ts:118-128`: document and set member routes.
- `cli/visualiser/frontend/src/routes/library/LibraryDocLayout.tsx:5-8`: the dispatch point.
- `cli/visualiser/frontend/src/routes/library/LibraryDocView.tsx:146-283`: the plain view (header, aside, body).
- `cli/visualiser/frontend/src/api/use-library-document.ts:56-194`: document lookup.
- `cli/visualiser/frontend/src/api/types.ts:126-133,190-226,215-400`: `DocTypeSet`, `SetResponse`, `SetPageDocument`.
- `cli/visualiser/frontend/src/api/fetch.ts:172-195`: `fetchSet`, `fetchDocContent` (quoted etag).
- `cli/visualiser/frontend/src/api/query-keys.ts:44-76`, `api/use-doc-events.ts:89-117`: keys and invalidation.
- `cli/visualiser/frontend/src/api/use-external-edit-toast.ts:14-55`: the edit and deletion toast.
- `cli/visualiser/frontend/src/api/status-variant.ts:60-100`: `CHIP_SCALE`, `chipVariantFor`.
- `cli/visualiser/frontend/src/api/testing/library-addressing-boundary.ts:36-103`: the set-agnostic guard.
- `cli/visualiser/frontend/src/components/Chip/Chip.module.css:54-83`, `styles/global.css:158-166,432-439,510-515`, `styles/lifecycle-chip.test.ts`.
- `cli/visualiser/frontend/src/components/Breadcrumbs/Breadcrumbs.tsx:25-87`, `Topbar/Topbar.tsx:9-28`.
- `cli/visualiser/frontend/src/components/RootLayout/RootLayout.module.css:24-39`.
- `cli/visualiser/frontend/src/components/Sidebar/Sidebar.tsx:112-114`, `Sidebar/SearchResultsPanel.tsx:68-101`.
- `cli/visualiser/frontend/src/routes/library/LibraryOverviewHub.tsx:55-82`.
- `cli/visualiser/frontend/src/components/MarkdownRenderer/MarkdownRenderer.tsx:110-234`, `wiki-link-plugin.ts:116-125`.
- `cli/visualiser/frontend/src/components/DevDesignSystem/DevDesignSystem.tsx:842-850`.
- `cli/corpus/src/set/page.rs`, `cli/visualiser/server/src/api/set_page_wire.rs`: the document model and wire form.
- `cli/research-views/src/topic_page.rs`, `cli/research-views/src/wording.rs`: the topic view's layout and wording.
- `cli/corpus/src/set.rs:21-52`, `cli/research-declarations/src/topic.rs:20-33`, `cli/visualiser/server/src/doc_type_view.rs:37-70`: the set declaration (no status ramp).
- `cli/visualiser/server/src/api/search.rs:29-104`, `api/library.rs:45-59`, `indexer/aggregates.rs:31-48`: search rows and latest preview (no status).
- `cli/visualiser/server/src/change_broadcast.rs:105-171`: SSE payload (no set identity).
- `meta/prototypes/2026-12-10-224350-claude-design-prototype/prototype-full/src/view-research-set.jsx`, `src/app.css:2013-2333`, `src/view-research-renderings.jsx:17-166`.

## Architecture Insights

- **No derivation in the renderer.** ADR-0081 moves every decision, label and
  tone into the owning context. The renderer maps tones to looks
  (`stage-N` → lifecycle chip, `amber` → stale look, and so on) and never names
  a status. Its only domain-free decisions are which entry is active, when
  `while-open` children show, line replacement, and the tolerance fallbacks.
- **Live update is mostly wiring.** Nesting the view query under
  `["set", type, setId]` means the existing `setPrefix` invalidation refetches
  the view, the set response and the open body on any event of that doc type.
- **The interim behaviours PP-1001 replaces** are LibraryDocView rendering set
  members, a deletion turning into "Document not found", and the external-edit
  toast doubling as the deletion toast. PP-998 kept the plain view as the
  fallback for other set types and for `views: []`.
- **Some shell gaps cross into Rust.** `statusRamp`, landing `latest.status` and
  search `status` each need a server and wire change, plus a contract fixture
  refresh, within a story otherwise framed as frontend.

## Historical Context

- `meta/plans/2026-12-16-PP-998-set-member-routes-and-view.md` and its
  validation: member routes, `useLibraryAddress`, `useLibraryDocument`, the
  set-aware `libraryLink`, and decisions D2–D17. The validation hands on two
  follow-ups: a terminal error on body refetch, and duplicated
  `isVanished`/`isMissingDocument`.
- `meta/plans/2026-12-12-PP-1002-topic-view-for-topic-research-sets.md`:
  "No frontend renderer" (:396); the frontend types and the contract fixture
  (:3309–3331); decisions on one view, note-entry empty states and renderer
  chrome (D13–D14), and on tones and counts (D70, D77–D80, D83).
- `meta/work/PP-999-reference-design-for-the-topic-research-set-page.md`
  (:256–295): the export (commit `76103a7692d7`) was approved on 2026-12-11.
  Labels come from the export's index. A later view change needs a new task.
- `meta/work/PP-1000-sources-rendering-in-the-visualiser.md`: Sources arrive
  as a block in `body.replacements`. PP-1000 takes over view 6a's baseline and
  adds 6b and 6c.
- `meta/prs/293-description.md:120-123`: the aside, the cluster page and the
  not-found state were left "as questions for planning, not removals".
- `meta/decisions/ADR-0078-doc-types-as-declared-data.md`: presentation is
  declared, and production code must not name built-in doc types.

## Related Research

- `meta/research/design-gaps/2026-12-11-current-app-vs-claude-design-prototype.md`
- `meta/research/design-inventories/2026-12-10-225206-claude-design-prototype/inventory.md`
- `meta/research/design-inventories/2026-12-11-012924-current-app/inventory.md`

## Open Questions

1. **Removed features (gap analysis :287–309).**
   - The set page has no aside, so a member loses Related artifacts, File and
     Cluster.
   - The lifecycle cluster page is absent from the prototype.
   - The prototype has no document not-found state.

   Recommendation: follow the design for set members (no aside), and keep the
   cluster page and the plain not-found state. The prototype carried those
   views over unchanged and did not design their removal.
2. **Sidebar zero count.** Show 0, as the prototype does, or keep omitting it?
3. **Tab title.** Recommendation: rename to "Accelerator · Visualiser" and set
   it on route change. Does a set or member route carry its own title? The
   prototype gives none.
4. **`statusRamp`.** Add a declared `statusRamp` to the set declaration (a wire
   change), as the gap asks, or keep `CHIP_SCALE`? The gap and ADR-0078's
   "declare, don't name" point to the declaration.
5. **Deletion toast wording.** The export says "Document deleted" / "{path} was
   deleted from disk." Today's shared toast says "External edit detected …
   deleted while you were looking at it." The wording convention makes the
   export's wording the renderer's. Should the shared toast be reworded only
   for set-page members, or app-wide?
6. **Baselines.** Should each of the twelve views get a light and a dark
   baseline, as every existing spec does, or light only?
7. **The set-agnostic guard.** The "no research status or label" rule needs the
   banned list widened beyond doc-type names, for example from the contract
   fixture's topic pages.
8. **The four calls in PP-1001's own Open Questions** await the author:
   - with no brief under a set error, the error shows alone;
   - the reader's place is kept by content;
   - the deletion toast still appears with the removed state;
   - the reopened mark shows beside the status.
