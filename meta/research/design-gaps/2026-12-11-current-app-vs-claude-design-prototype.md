---
type: "design-gap"
id: "2026-12-11-current-app-vs-claude-design-prototype"
title: "Design Gap Analysis: current-app → claude-design-prototype"
date: "2026-12-11T09:17:58+00:00"
author: "Toby Clemson"
producer: "analyse-design-gaps"
status: "draft"
relates_to: ["design-inventory:2026-12-11-012924-current-app", "design-inventory:2026-12-10-225206-claude-design-prototype"]
current_inventory: "/Users/tobyclemson/Code/organisations/atomic/company/accelerator/workspaces/visualisation-system/meta/research/design-inventories/2026-12-11-012924-current-app/inventory.md"
target_inventory: "/Users/tobyclemson/Code/organisations/atomic/company/accelerator/workspaces/visualisation-system/meta/research/design-inventories/2026-12-10-225206-claude-design-prototype/inventory.md"
tags: ["design", "gap-analysis"]
last_updated: "2026-12-11T09:17:58+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Design Gap Analysis: current-app → claude-design-prototype

## Overview

This gap compares the shipped Accelerator Visualiser (current-app, sequence 4, a
runtime crawl of the released binary `v1.24.0-pre.122` at
`http://127.0.0.1:64061`) against the claude-design-prototype (sequence 4,
revision `84a16564`, a runtime crawl of the PP-999 standalone export at
`http://localhost:8765/prototype-standalone.html`). Both were crawled on
2026-12-10/11 with the same executor family, and both took screenshots by a
standalone script because of PP-875, so their observations are directly
comparable. The prototype's established views (library, collections, kanban,
lifecycle, document viewer, search) are carried over unchanged from sequence 3,
and the drift in those views was recorded in
`2026-09-10-current-app-vs-claude-design-prototype.md`. That drift persists
(kanban lanes, templates gallery, token naming) and is not restated here. This
analysis covers what the PP-999 export adds: the topic-research set page, the
Sources component, the lifecycle status ramp, and a set of shell-wide changes.

Three inputs inform it. The two inventories are the primary evidence. The
prototype author's changelog of every change made outside the set-page files
(router and shell, `data.jsx`, `ui.jsx`, `view-library.jsx`, `search.jsx`,
`app-shell.jsx`, `view-dev.jsx`, `app.css`) is recorded as authoritative for
items neither crawl could observe: crumb truncation, the link system, the tab
title, the scrollbar gutter. Where the current side of such an item is stated,
it was read from this branch's frontend source (`cli/visualiser/frontend/src/`)
and is marked as such, because the current crawl ran against the release binary,
not this branch. Two coverage limits shape what can be asserted. The current
repository holds no topic-research sets, so no topic-research document, set page
or lifecycle chip was ever rendered on the current side. The prototype's
renderings are fixed sample data, so set behaviour is specified by fourteen
frozen states rather than by a live corpus. We need to treat each paragraph
below as a candidate driver for a discrete work item, most of which fall under
PP-1001 (set page) and PP-1000 (Sources).

## Token Drift

The token layers have converged. The six `--ac-lifecycle-*` ramp colours exist
in both with identical light and dark values, and the semantic `--ac-*` layer
matches in light theme. The drift is in how the ramp is applied, and in two new
token families that only the set page uses.

The lifecycle chips paint the ramp colour at full strength in the current app,
which uses each stage colour directly as both background and border. The target
blends it: background
`color-mix(in oklab, <stage> var(--ac-lifecycle-fill-mix), var(--ac-bg-raised))`
and border
`color-mix(in oklab, <stage> var(--ac-lifecycle-edge-mix), var(--ac-lifecycle-fg))`,
with `--ac-lifecycle-fill-mix` at `32%` light and `36%` dark, and
`--ac-lifecycle-edge-mix` at `90%` light and `74%` dark. The resulting light
backgrounds step down in oklab lightness from `0.979` (briefed) to `0.912`
(complete). We need to add the two mix tokens to both theme layers and move the
five `lifecycle-*` chip variants onto the blended background and border, keeping
`--ac-lifecycle-fg` as the text colour and the existing pill shape.

The set page introduces scoped mark colours that have no counterpart in the
current app: `--rs-green` (`#23704a` on `rgba(46,139,87,0.08)`, dark `#79D9A6`)
for answered, `--rs-amber` (`#8a5a12` on `rgba(217,143,46,0.1)`, dark `#E4B76E`)
for stale, partial and unrecognised tier, and `--rs-red` (`#a83536` on
`rgba(203,70,71,0.07)` with border `rgba(203,70,71,0.28)`, dark `#F2A9A9` on
`rgba(242,169,169,0.08)`) for retracted and withdrawn. The three source tiers
(`.ac-tier--1..3`) differ in label, marker and weight as well as colour: tier-1
indigo on accent-faint at 500, tier-2 ink on sunken at 500, tier-3 muted on
transparent at 400, all Fira Code 10.5px, radius 4px, padding `0 8px`. We need
to add these mark and tier tokens to both themes, scoped to the set page and the
Sources component, so the marks flip with the theme like the rest of the
`--ac-*` layer.

## Component Drift

These components exist on both sides but the target changes their shape or their
reach. Most of the changes come from the changelog, because they live in shared
chrome that neither crawl exercised with topic-research data.

Users need the lifecycle status chip wherever a topic-research status is shown,
not only in the collection table. The target's `StatusBadge` takes an optional
doc type and renders the teal ramp when that type declares
`statusRamp: "lifecycle"`, so the chip appears in the collection table, in the
status filter's facets, in the set header and every member's document header, on
the library landing card, and in search results. Calls without a doc type, and
every other status, look exactly as before. This branch's frontend already
chooses the chip scale by doc type (`CHIP_SCALE` in `api/status-variant.ts`), so
the remaining work is reach: we need to route the doc type into the status
filter facets and the set and member headers, and key the scale choice off the
registry's `statusRamp` declaration rather than a per-type map.

The library landing card gains a status chip. The current card shows the glyph,
label, count and a "latest · <title>" line. The target adds the latest
document's status chip, but only for doc types that declare a status ramp, so
today only Topic research; every other card is unchanged. We need to add the
latest document's status to the landing card's data and render it as a lifecycle
chip on ramp types only.

Search results gain a status. The current result row carries a doc-type glyph,
highlighted title, type label and path, and no status. In the target each result
carries its status, and topic-research results show the teal chip while every
other type's result looks the same. The system must return each search result's
status from the search endpoint so the panel can render the chip for ramp types.

The top-bar breadcrumb changes in content and in how it fits. The current
breadcrumb shows raw URL segments in Inter 12px with no truncation. The target
reads `Library › topic-research › <set id> › <set-relative path>` on a set
member, with the set id a clickable crumb back to the set, and never wraps: each
crumb shortens with an ellipsis and shows its full text on hover, the last crumb
shrinks first (`flex-shrink: 100`), earlier crumbs cap at 240px, and the brand,
status indicator and toggles never shrink. We need to give the breadcrumb
set-aware crumbs and the truncation rules, because a member path such as
`findings/03-how-do-agents-recover-from-failed-steps-web.md` otherwise pushes
the top bar's controls off screen.

Implement Link styles as one system across the app. The target cancels every
hover underline (`a:hover { text-decoration: none; }`, overriding the
underline-on-hover rule in its `tokens.css`) and adds an `.ac-link` class that
gives any text link the wikilink look: accent text over a 1px dashed rule, a
pale `--ac-accent-faint` background tint on hover, a 2px accent focus ring, and
no transition under reduced motion. Wikilinks and frontmatter links take the
same hover tint and focus ring. In this branch's source, frontmatter links
already have the dashed rule but recolour to `--ac-accent-2` on hover, and the
lifecycle cluster view's eyebrow link underlines on hover. We need to introduce
the shared link class and bring frontmatter links, rendered wikilinks and the
remaining underlining links onto it.

The design-system page's link demo grows from one kind to three. The current dev
page has a single "Link" demo (`DevDesignSystem.tsx`). The target's "Links" demo
shows an inline link, a row link and a command link. We need to replace the demo
so the page documents all three link kinds the app now uses.

The sidebar shows a zero count. In the current sidebar, Topic research has no
count element when it has no documents, while the target lists every type with
its count, including Notes at 0. We need to confirm whether a zero count should
be shown rather than omitted, and align the sidebar with that decision.

## Screen Drift

These are differences in routing and page behaviour that apply on screens both
sides have.

The system must choose a document's page from its doc type's set declaration
rather than its name. In the target, the doc-type registry declares
`set: { presentation: "set-page", root: "manifest.md", statusRamp: "lifecycle" }`
for topic research and `{ presentation: "entry-point" }` for design inventories;
a `set-page` type opens the set page, and every other type, design inventories
included, keeps the document viewer. The current app renders a design inventory
as one plain document, which matches `entry-point`, but has no dispatch for
`set-page`. We need to read the declaration from the set model (PP-994) and
route on it, so a later set type opts in by declaration alone.

The system must address set members below the set. The target reads everything
after the set id as a set-relative member path, at any depth
(`#/library/topic-research/<set id>/findings/<file>.md`, with `manifest.md`
reaching the root), writes it back when a route becomes a URL, and opens a
set-page row from the collection at the set's own URL. The current app has no
route beneath a document. We need to add member routes (PP-998) and make
collection rows for set-page types link to the set rather than to a document.

The browser tab title must follow the route. The target sets `document.title` on
every route change and keeps "Accelerator · Visualiser" for ordinary pages,
although the live set page never gives a member its own title. In this branch's
frontend source nothing sets the title on navigation. We need to decide whether
set and member routes should carry their own title, then set the title on every
route change.

The set page changes how the main pane scrolls. The target reserves the
scrollbar gutter on `.ac-main` on every page (`scrollbar-gutter: stable`), which
this branch already achieves with `overflow-y: scroll`. On the set page, though,
the main pane stops scrolling (`overflow: hidden`, gutter `auto`) and the set
navigation and the open document scroll separately, with the document pane
reserving its own gutter. We need to let the set page take over scrolling from
the main pane so the navigation stays in place while a long member is read.

## Net-New Features

These capabilities exist only in the target. Nearly all belong to the
topic-research set page (PP-1001) and the Sources component (PP-1000).

Implement Set Navigation to open a topic-research set as persistent navigation
beside one open member. The set route opens the `primary` member (the synthesis
on a synthesised set); the navigation is a 304px
`nav[aria-label="Research set"]` in the sidebar tone, and the open member sits
to its right with `aria-current="page"` on its entry. The set page has no
right-hand aside. The navigation holds a `SET` section (Manifest, Brief,
Outline, Synthesis, each with its filename right-aligned in mono),
`FINDINGS <count>`, `REPORTS <count>`, and, when present,
`Unmatched findings <count>` and `Unplaced documents <count>`. A missing
document becomes an inline empty-state card: No outline yet, No findings yet, No
synthesis yet, No reports yet, each with a one-line body. This depends on the
set member API (PP-994), member routes (PP-998) and the derived set response
(PP-1002).

Implement the Set Header to show the set's identity and lifecycle state above
its navigation. It holds the `TOPIC RESEARCH` eyebrow with glyph, the set title,
a status row with the lifecycle chip, the `reopened` mark beside it when the set
has been reopened, and the meta line `N rounds · N findings`. Under a set-level
error the chip is replaced by `set error in manifest.md`, the title falls back
to the set id, and the meta line is dropped.

Implement Findings Navigation to place each finding under its focus area. Each
focus area shows `Q<n>`, its question, and `round N` or `rounds 1, 2`; each
finding beneath it shows a profile chip (`web`, `openalex`, `arxiv`), `depth N`
and `round N`. A finding whose profile no outline item of its focus area assigns
carries `unassigned profile`, and a focus area with no findings reads
`not yet researched`. Findings whose question is not in the outline go to the
Unmatched findings group with the note `question not in the outline`.

Implement the Level-Note List to reach a finding's level notes from that
finding. Under the open finding only, a left-ruled
`ul[aria-label="Level notes"]` lists notes in lineage order (`1`, `2-1`, `2-2`,
`3-1-1`). Each item shows its lineage in mono, `level N`, the note's question,
and either `follow-ups` with a dash list or `no follow-ups` in italics, and
links to the note's member URL.

Implement Report Marks to show whether each report and the synthesis still hold.
A report is titled by its `question` and marked `answered` (green) or `partial`
(amber); a split mark `stale | covers N of M rounds` flags a report written
before later rounds; while the set is reopened every report also reads
`may be out of date: the set has been reopened`, and the synthesis reads
`stale | written before reopening`. The open document's header repeats its marks
beside its chips, and a partial report's Gaps section renders within it.

Implement the Outline View to show research progress in the outline member's
document area. A summary bar reads
`N rounds · N outline items · N of M pairs researched`; each round has a
`Round N` heading; each outline item shows a visual tick (a text span, not a
form control), `Q<n>`, its question, `ticked` or `unticked`, optionally
`also asked in round N`, and one pair chip per assigned profile:
`<profile> | researched` (linking to its finding), `outstanding`, or `skipped`.

Implement Set State Panels to explain a member that cannot be shown. A member
deleted while open shows `Document removed` /
`<path> was deleted from disk while you were reading it.` with
`Back to <set title>`, raises a warn toast `Document deleted`, and drops out of
the navigation. A path with no member shows `No document at this path` /
`<set id> has no member at <path>.` with a back link. A manifest whose
frontmatter cannot be parsed shows a `role=alert` panel
`Set manifest unreadable` with `Open manifest.md`, while every member stays
listed.

Implement the Unplaced Document View to open a member the set model could not
place. It takes its filename as title when its frontmatter is malformed, carries
a split mark `unplaced | <reason>` with one of the reasons
`frontmatter could not be parsed`, `kind "<kind>" is not a member kind`,
`no kind declared`, or `kind "<kind>" does not belong in <folder>/`, and shows
its body as raw preformatted text, frontmatter included.

Implement Sources to render a topic-research document's literal `## Sources`
section as structured entries in place (PP-1000, on the PP-995 parser). Each
entry shows its title as a link opening in a new tab, then a tier element with a
hover title naming the tier, any marks (`retracted`, `withdrawn`,
`also tier-N`), the venue, and an optional mono key/value metadata block. A
rejected tier renders as `unrecognised tier` beside the text as written
(`tier-4`), and no `(`, `)` or `;` from the tier text reaches a rendered entry.
Lines that could not be read sit in a collapsed `<details>`,
`N lines in this section could not be read`, which expands to a `<pre>` of the
lines as written; an empty section reads `No sources found.`.

The renderings index (`#/design/topic-research` and fourteen fixed renderings)
and its scaffolding are design tooling: the `?state=` query that pins sample
data, the design crumbs `Design › topic-research`, rendering tab titles, the
empty sidebar search and the suppressed demo toast on design routes, and the
pinned toast in rendering 8a. We need to confirm that none of this is built into
the app, and that the renderings and their label table serve only as the
acceptance reference for PP-1001 and PP-1000.

## Removed Features

These capabilities exist in the current app and are absent from the target. Each
may be deliberate or a gap in the prototype, so each needs confirmation before
anything is removed.

Topic-research documents lose the document viewer's aside. In the current app
every document, topic research included, would open with Related artifacts, File
(path, etag, size) and Cluster in a right-hand aside. The target's set page has
no aside, so a topic-research member shows none of these. We need to confirm
whether related artifacts, file metadata and cluster membership are deliberately
dropped for set members, or should move into the set navigation or the member's
header.

The lifecycle cluster page is not in the target. The current app routes
`/lifecycle/<slug>` to a page showing one cluster's pipeline and a timeline of
its artifacts with "No <stage> yet" placeholders, reached from the lifecycle
overview and from a document's Cluster link. The target's route table lists only
`#/lifecycle`. We need to confirm with stakeholders whether the cluster page is
out of the prototype's scope or intended for removal.

The document not-found state is not in the target. The current app shows
"Document not found" with "Back to library" and "Back to <type> list" for an
unknown document, and redirects an unknown type to the library. The target
renders an unknown id as a fallback document and an unknown type as an empty
collection titled with the slug, while its set page does define
`No document at this path` for an unknown member. We need to confirm that the
current not-found state stays, and that the set page's member not-found state is
meant to sit alongside it rather than replace it.

## Suggested Sequencing

We need to do the lifecycle chip work first, because every later surface renders
it: the two mix tokens and the blended chip, then the doc-type-driven
`StatusBadge` reaching the filter, landing card and search (the last needs the
search endpoint to carry status). Routing comes next: dispatch by set
declaration, member routes, set-aware breadcrumbs with truncation, and the tab
title. Those give the set page somewhere to live. The set page itself then
builds outward from Set Navigation and the Set Header, through findings, level
notes, the outline view and report marks, to the state panels and the unplaced
view, each testable against its numbered rendering. Sources can proceed in
parallel once the document response carries the parsed section, since it renders
inside any topic-research member. The link system and the design-system Links
demo are independent and can land at any point. The removed-feature
confirmations, especially the aside, should be settled before Set Navigation is
built, because the answer may change what the navigation must carry.

## References

We need to keep both inventory paths below current if either source is
re-inventoried, as this analysis is only as fresh as the inventories it reads.

- Current inventory:
  `meta/research/design-inventories/2026-12-11-012924-current-app/inventory.md`
  (directory `2026-12-11-012924-current-app`, sequence 4)
- Target inventory:
  `meta/research/design-inventories/2026-12-10-225206-claude-design-prototype/inventory.md`
  (directory `2026-12-10-225206-claude-design-prototype`, sequence 4)
- Resolver warnings: none; each source-id resolved to a single non-superseded
  inventory.
- Prototype source form:
  `meta/prototypes/2026-12-10-224350-claude-design-prototype/prototype-full/`
- Prototype author's changelog of changes outside the set-page files, supplied
  with this analysis.
- Previous gap:
  `meta/research/design-gaps/2026-09-10-current-app-vs-claude-design-prototype.md`
- Work items: PP-999, PP-1001, PP-1000, PP-1002, PP-998, PP-995, PP-994, PP-875
