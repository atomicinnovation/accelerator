---
type: "design-inventory"
id: "2026-12-11-012924-current-app"
title: "Design Inventory: current-app"
date: "2026-12-11T01:29:24+00:00"
author: "Toby Clemson"
producer: "inventory-design"
status: "draft"
source: "current-app"
source_kind: "running-app"
source_location: "http://127.0.0.1:64061"
crawler: "runtime"
sequence: 4
screenshots_incomplete: false
tags: ["design", "inventory", "current-app"]
revision: "f6b2f8ef69d4bf613330f599eb683e2419f9c616"
repository: "accelerator"
last_updated: "2026-12-11T01:29:24+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Design Inventory: current-app

## Overview

Runtime crawl of the Accelerator Visualiser as served by `/accelerator:visualise`
at `http://127.0.0.1:64061`, over this repository's `meta/` corpus. The server is
the **released plugin binary `v1.24.0-pre.122`** (shown in the sidebar foot),
not a build of this branch: the set model (PP-994) and the `id`-based links
(PP-996) that this branch carries are not in it. The inventory therefore
describes the shipped app that the topic-research set page (PP-1001) and Sources
rendering (PP-1000) will extend.

**Scope covered**: 12 screens across the library hub, a collection, the empty
topic-research collection, templates (gallery and detail), three document views
(plan, work item, design inventory), the not-found document state, kanban, and
lifecycle (overview and one cluster), plus dark-theme and search captures — 15
screenshots in all. No route was auth-walled and no crawl bound fired.

**Methodology**: `runtime`. A browser locator enumerated routes and a browser
analyser read structure, text and computed styles through the Playwright
executor. Screenshots were taken by a standalone script on the same vendored
Playwright and Chromium, because the executor refuses every screenshot (see
Crawl Notes).

**Known gaps**: this repository holds **no topic-research sets**, so
`/library/topic-research` shows only its empty state and no topic-research
document or lifecycle chip was reached; the SSE external-edit toast did not fire;
no screen showed a toast.

## Design System

All tokens come from one stylesheet (`assets/index-DTWGnXtl.css`). The app layer
has 75 `--ac-*` custom properties on `:root`; sizes, spacing, radii and brand
colours are unprefixed primitives.

### Tokens

#### Colour — semantic `--ac-*` (light)

| Token | Value | Category |
|-------|-------|----------|
| `--ac-bg` | `rgb(251,252,254)` | background |
| `--ac-bg-raised`, `--ac-bg-card`, `--ac-bg-chrome` | `#fff` | background |
| `--ac-bg-sidebar` | `#f7f8fb` | background |
| `--ac-bg-sunken` | `#f4f6fa` | background |
| `--ac-bg-hover` | `rgba(32,34,49,.04)` | background |
| `--ac-bg-active` | `rgba(89,95,200,.09)` | background |
| `--ac-fg` | `#14161f` | foreground |
| `--ac-fg-strong` | `rgb(10,17,27)` | foreground |
| `--ac-fg-muted` | `rgb(95,99,120)` | foreground |
| `--ac-fg-faint` | `#8b90a3` | foreground |
| `--ac-stroke` / `-soft` / `-strong` | `rgba(32,34,49,.1)` / `.06` / `.18` | stroke |
| `--ac-accent` | `rgb(89,95,200)` | accent |
| `--ac-accent-2` | `rgb(203,70,71)` | accent |
| `--ac-accent-tint` / `-faint` | `rgba(89,95,200,.12)` / `.06` | accent |
| `--ac-ok` / `--ac-warn` / `--ac-err` / `--ac-violet` | `#2e8b57` / `#d98f2e` / `rgb(203,70,71)` / `#7b5cd9` | status |
| `--ac-font-body` / `-display` / `-mono` | `"Inter"` / `"Sora"` / `"Fira Code", ui-monospace, monospace` | font |
| `--ac-content-max` / narrow / prose | `1200px` / `600px` / `72ch` | layout |
| `--ac-topbar-h` | `48px` | layout |
| `--ac-shadow-soft` | `0 1px 2px rgba(10,17,27,.04), 0 8px 28px rgba(10,17,27,.06)` | shadow |
| `--ac-shadow-lift` | `0 2px 4px rgba(10,17,27,.06), 0 20px 60px rgba(10,17,27,.1)` | shadow |
| `--ac-empty-page-hue` | set per empty card (132 topic research, 220 not-found) | empty state |

#### Colour — per-doc-type (`--ac-doc-*`, `--ac-doc-bg-*`, 14 each)

Examples: work items `#af4b2f` on `#fbe9e2`; plans `#3256b6` on `#e3ecf6`;
decisions `#ad3437`; design inventories `#2e7e8a`; **topic research `#1c9233`
on `#dcf1e0`**. In dark theme every `--ac-doc-*` becomes white and every
`--ac-doc-bg-*` `#1d2030`, so the per-type hue is dropped.

#### Colour — lifecycle stages (`--ac-stage-*`, 8)

work-items `#c52828`, codebase-research `#c56327`, plans `#2762c5`, plan-reviews
`#662cc5`, validations `#208a52`, pr-descriptions `#2796c5`, pr-reviews
`#952cc5`, decisions `#c5273f`; lightened in dark (e.g. work-items `#e26060`).

#### Colour — topic-research lifecycle ramp (`--ac-lifecycle-*`, 6)

| Token | Light | Dark |
|-------|-------|------|
| `--ac-lifecycle-fg` | `#0d3d47` | `#d5eff4` |
| `--ac-lifecycle-briefed` | `#d9eef2` | `#183035` |
| `--ac-lifecycle-outlined` | `#bae0e8` | `#20444b` |
| `--ac-lifecycle-researching` | `#96d2de` | `#285862` |
| `--ac-lifecycle-synthesised` | `#72c4d5` | `#2f6d79` |
| `--ac-lifecycle-complete` | `#4cb7cd` | `#368291` |

Chips `data-variant="lifecycle-<status>"` take text `--ac-lifecycle-fg` and use
the stage colour directly as background and border. No screen rendered one: the
corpus has no topic-research documents.

#### Colour — status chips (computed)

| Status | Variant | Text | Background | Border |
|--------|---------|------|------------|--------|
| draft | neutral | `rgb(95,99,120)` | `#fff` | `rgba(32,34,49,.1)` |
| ready, in-progress | indigo | `rgb(89,95,200)` | `rgba(89,95,200,.06)` | `rgba(89,95,200,.12)` |
| done | green | `rgb(46,139,87)` | `color-mix` 8% on bg | `color-mix` 30% |
| abandoned, superseded | red | `rgb(203,70,71)` | `color-mix` 8% on bg | `color-mix` 30% |
| (none) | — | plain Inter 13px "—" | none | none |

`ready` and `in-progress` render identically. Kind badges
(`[data-tone]`, Fira 9.5px/600 caps, radius 4px): Bug red, Story indigo, Task
neutral, Spike amber, Epic violet.

#### Typography

| Element | Family | Size / weight |
|---------|--------|---------------|
| body | Inter | 16px, `#14161f` |
| page h1 | Sora | 28px/600, tracking −0.28px |
| page eyebrow, hub phase h2 | Fira Code | 11px caps, tracking 0.12em |
| markdown h1 / h2 | Sora | 28px/600 / 18px/600 |
| markdown p | Inter | 14.5px, line-height 1.65 |
| inline code | Fira Code | 11.5px on `#f4f6fa`, radius 3px |
| sidebar nav item | Inter | 13px/400, muted; active 500 in accent |
| sidebar group heading | Fira Code | 9.5px caps |
| collection header / cells | Fira Code 10.5px caps / Inter 13px/500 title, Fira 11.5–12px others | |
| markdown table th / td | Sora 11.5px/600 on `#f4f6fa` / Inter 14.5px | |
| chips | Fira Code | 10.5px/500, padding 2px 8px, radius 999px |

#### Spacing, radius, shadow (unprefixed primitives)

| Category | Values |
|----------|--------|
| `--size-*` (19 steps) | 9.5, 10, 10.5, 11, 11.5, 12, 12.5, 13, 14, 14.5, 16, 18, 20, 22, 26, 28, 36, 48, 68 (px) |
| `--sp-1..11` | 4, 8, 12, 16, 24, 32, 40, 48, 64, 80, 124 (px) |
| `--radius-*` | 0, 1, 2, 3, 4, 6, 8, 12, `pill` 999px, `full` 50% |
| `--lh-*` | 1.05, 1.2, 1.5, 1.6, 1.65; `--tracking-caps` 0.12em |
| Other families | `--atomic-*` brand palette (~35), `--code-*` (7), `--tk-*` syntax colours (28), `--shadow-card`, `--shadow-card-lg`, `--shadow-crisp` |

Dark theme: 66 declarations under both `[data-theme="dark"]` and
`@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) }`;
`--ac-bg` becomes `rgb(10,17,27)`, `--ac-fg` `#e7e9f2`, `--ac-accent` `#8a90e8`.

### Layout Primitives

| Primitive | Value |
|-----------|-------|
| App shell | column flex: 48px top bar, then a row flex of sidebar and `main` |
| Top bar | 48px, white, 1px bottom stroke, 12px side padding |
| Sidebar | 256px, `#f7f8fb`, 1px right stroke, padding 16px 12px |
| Main | flex 1, `overflow-y: scroll` |
| Page | `section` max-width 1200px, padding `0 40px 48px`; header block `24px 0 16px` |
| Library hub grid | 3 columns (~307px), gap 12px |
| Document view | grid areas `"body aside"`, columns `624px 280px`, gap `24px 40px` (at 1280px) |
| Kanban | 4 columns of 240px, gap 16px, plus a full-width Other lane |

## Component Catalogue

### Top bar

- **Variants / props**: brand "Accelerator" (Sora 16px/600) + "VISUALISER";
  breadcrumb of raw URL segments (Inter 12px); server-origin pill; "SSE"
  indicator; Dark theme and Mono font toggles (32×32, radius 8px).
- **Used on screens**: all.

### Sidebar navigation

- **Variants / props**: search box (231×35, radius 4px); LIBRARY with phase
  groups DEFINE, DISCOVER, BUILD, SHIP, OPERATE, REMEMBER, each type with a
  count; VIEWS (Kanban, Lifecycle); ACTIVITY LIVE ("No recent activity"); META
  (Templates); version button `v1.24.0-pre.122`. Active link: accent text, 500,
  `rgba(89,95,200,.06)` background. Topic research has no count element.
- **Used on screens**: all.

### Search results panel

- **Variants / props**: anchored under the search box; header "N matches ·
  <query>" with `↵`/`esc` hints; rows with doc-type glyph, highlighted title,
  type label in its colour and path.
- **Used on screens**: search-overlay.

### Library hub card

- **Variants / props**: white link card (radius 6px, 1px stroke, padding
  14px 16px), 24px glyph frame in the type's `--ac-doc-bg-*` / `--ac-doc-*`,
  label, count, "latest · <title>". Empty variant (`_cardEmpty`): hatched
  background, "0", "no docs yet" (topic research).
- **Used on screens**: library-hub.

### Collection table

- **Variants / props**: count line, "Recently modified" sort and "Filter"
  buttons; ARIA table of `div`s, each row an `<a>` grid (`120 348 120 174 110`px):
  ID/DATE, TITLE, STATUS chip, SLUG, MODIFIED. No pagination (421 rows).
- **Used on screens**: collection.

### Empty-page card

- **Variants / props**: `role=status`, dashed `--ac-stroke-strong` border,
  radius 12px, radial wash from `--ac-empty-page-hue`; 96px illustrated glyph,
  mono path eyebrow in the type's colour, h2 (Sora 22px/600), lede, foot note.
  The not-found variant uses hue 220 and ghost buttons.
- **Used on screens**: collection-topic-research-empty, doc-not-found.

### Templates gallery and detail

- **Variants / props**: list of 20 templates, each with glyph, `name.md`, three
  tier pills (default › user › config: `active` / `absent`) and a chevron. The
  detail keeps the list (selected row tinted, `aria-current`) and adds
  "TIERS · <name>.md": three tier cards (config override, user override, plugin
  default) beside a preview pane with a sha256 header and highlighted source.
  Seven topic-research templates exist: brief, finding, level-note, manifest,
  outline, report, synthesis.
- **Used on screens**: templates-gallery, template-detail.

### Document view

- **Variants / props**: eyebrow (type), h1, chips (status, date, author),
  "Open in editor" (disabled, with hint, when no editor is configured), "Copy
  path"; body: frontmatter `dl` (Fira 11.5px) then rendered markdown (tables,
  code blocks); aside (1px left border): Related artifacts (rows tagged
  `(inferred)` or `(declared)`), File (path, etag, size), Cluster link. A
  design inventory renders here as one plain document, with no set or member
  navigation.
- **Used on screens**: doc-detail-plan, doc-detail-work-item,
  doc-detail-inventory.

### Kanban board

- **Variants / props**: columns Draft, Ready, In progress, Done (sunken
  background, radius 6px, count pill) and a full-width Other lane explaining
  its rule; cards (`div.ac-kcard`, white, radius 4px) with kind badge, ID, title,
  slug, seven stage dots and mtime; `aria-roledescription="sortable"`.
- **Used on screens**: kanban-board.

### Lifecycle cluster card and stage chain

- **Variants / props**: "Sort clusters" toggle (Updated / Completeness);
  cards with title (Sora 16px/600), slug, status, artifact count and a 7-stage
  chain of 26px tiles (active solid stage colour, inactive 14% mix) with an
  `n/7` count. Cluster page: back link, status line, pipeline chain, and a
  timeline `ol` with one card per present artifact and "No <stage> yet"
  placeholders.
- **Used on screens**: lifecycle-overview, lifecycle-cluster.

### Chip

- **Variants / props**: `data-variant` neutral, indigo, green, amber, red,
  violet, and `lifecycle-{briefed,outlined,researching,synthesised,complete}`;
  sizes default (10.5px) and md (11.5px).
- **Used on screens**: collection, document views, kanban.

## Screen Inventory

### library-hub — `/library`

- **Purpose**: phase-grouped hub of every doc type (`/` redirects here).
- **Components used**: top bar, sidebar, library hub card.
- **States observed**: success; topic research shows the empty card variant.
  Counts: work items 421, work item reviews 198, design inventories 7, design
  gaps 4, topic research 0, codebase research 225, plans 252, plan reviews
  229, validations 119, PR descriptions 199, PR reviews 40, root cause
  analyses 5, decisions 80, notes 23.
- **Screenshot**: `screenshots/library-hub.png`, `screenshots/library-hub-dark.png`.

### collection — `/library/work-items`

- **Purpose**: one doc type's documents.
- **Components used**: collection table, chip, sort and filter buttons.
- **States observed**: success — "421 documents".
- **Screenshot**: `screenshots/collection.png` (cut at 6,000px).

### collection-topic-research-empty — `/library/topic-research`

- **Purpose**: the topic-research collection with no sets.
- **Components used**: empty-page card.
- **States observed**: empty — "No topic research sets yet.", path
  `meta/research/topics/`, a note that new files are picked up live.
- **Screenshot**: `screenshots/collection-topic-research-empty.png`.

### templates-gallery — `/library/templates`

- **Purpose**: list the 20 templates and which tier each resolves from.
- **States observed**: success; every template at the plugin default.
- **Screenshot**: `screenshots/templates-gallery.png`.

### template-detail — `/library/templates/topic-research-finding`

- **Purpose**: one template's tiers and resolved source.
- **States observed**: success.
- **Screenshot**: `screenshots/template-detail.png`.

### doc-detail-plan — `/library/plans/PP-994-generic-set-model-indexing-and-api`

- **Purpose**: read a plan.
- **States observed**: success — status Done, 7 related artifacts.
- **Screenshot**: `screenshots/doc-detail-plan.png` (cut at 6,000px).

### doc-detail-work-item — `/library/work-items/PP-1001-topic-research-set-page`

- **Purpose**: read a work item.
- **States observed**: success — status Ready, 3 declared related artifacts.
- **Screenshot**: `screenshots/doc-detail-work-item.png`,
  `screenshots/doc-detail-work-item-dark.png` (both cut at 6,000px).

### doc-detail-inventory — `/library/design-inventories/225206-claude-design-prototype`

- **Purpose**: read a design inventory, a directory doc type.
- **States observed**: success — rendered as a single document; screenshots in
  its directory are not shown.
- **Screenshot**: `screenshots/doc-detail-inventory.png` (cut at 6,000px).

### doc-not-found — `/library/plans/does-not-exist`

- **Purpose**: a document route naming no document.
- **States observed**: not-found — "Document not found", "We couldn't find a
  document with the slug `does-not-exist` in this library.", "Back to library",
  "Back to plan list".
- **Screenshot**: `screenshots/doc-not-found.png`.

### kanban-board — `/kanban`

- **Purpose**: work items by status.
- **States observed**: success — Draft 178, Ready 11, In progress 7, Done 217,
  Other 8; "421 total".
- **Screenshot**: `screenshots/kanban-board.png` (cut at 6,000px).

### lifecycle-overview — `/lifecycle`

- **Purpose**: progress of every cluster through seven stages.
- **States observed**: success — 691 cluster cards, sorted by Updated.
- **Screenshot**: `screenshots/lifecycle-overview.png` (cut at 6,000px).

### lifecycle-cluster — `/lifecycle/topic-research-set-page`

- **Purpose**: one cluster's artifacts by stage.
- **States observed**: success — 1 of 7 stages; one work-item card and six
  placeholders.
- **Screenshot**: `screenshots/lifecycle-cluster.png`.

### search-overlay — sidebar search

- **Purpose**: search the corpus.
- **States observed**: success — "4 matches · topic research" (two work items,
  two plans).
- **Screenshot**: `screenshots/search-overlay.png`.

## Feature Catalogue

### artifact-library-browsing

- **Capability**: browse every doc type from a phase-grouped hub and its
  collections.
- **Surfaces on**: library-hub, collection, collection-topic-research-empty.
- **Depends on**: the indexer over `meta/`; per-type counts.

### document-reading

- **Capability**: read one document with frontmatter, rendered markdown,
  related artifacts, file metadata and cluster.
- **Surfaces on**: doc-detail-*, doc-not-found.
- **Depends on**: the document endpoint and inferred or declared relations.

### corpus-search

- **Capability**: search titles and paths across the corpus from the sidebar.
- **Surfaces on**: all screens; captured on search-overlay.
- **Depends on**: the search index.

### kanban-status-board

- **Capability**: work items by status, with drag to change status on disk.
- **Surfaces on**: kanban-board.
- **Depends on**: work-item `status`; the write-back channel.

### lifecycle-overview

- **Capability**: clusters' progress through seven stages, and one cluster's
  timeline.
- **Surfaces on**: lifecycle-overview, lifecycle-cluster.
- **Depends on**: clustering by slug and linkage.

### templates-gallery

- **Capability**: show which tier each template resolves from, and its source.
- **Surfaces on**: templates-gallery, template-detail.
- **Depends on**: the three-tier template resolver.

### live-activity-feed

- **Capability**: an SSE-driven activity feed and live updates.
- **Surfaces on**: sidebar (empty: "No recent activity").
- **Depends on**: the SSE endpoint.

### theme-and-font-toggles

- **Capability**: light/dark theme and display/mono font.
- **Surfaces on**: all screens (top bar).
- **Depends on**: `data-theme`, `data-font` and the `--ac-*` layer.

## Information Architecture

```mermaid
graph TD
  ROOT["/"] --> L["/library (hub)"]
  L --> COL["/library/&lt;type&gt; (14 collections)"]
  L --> T["/library/templates"]
  T --> TD["/library/templates/&lt;name&gt;"]
  COL --> DOC["/library/&lt;type&gt;/&lt;slug&gt; (document view)"]
  L --> K["/kanban"]
  L --> LC["/lifecycle"]
  LC --> LCC["/lifecycle/&lt;slug&gt;"]
  K --> DOC
  DOC --> LCC
```

Collections: work-items, work-item-reviews, design-inventories, design-gaps,
topic-research, codebase-research, plans, plan-reviews, validations,
pr-descriptions, pr-reviews, root-cause-analyses, decisions, notes. A document
is addressed by a slug derived from its filename: design inventories drop the
date prefix (`/library/design-inventories/225206-claude-design-prototype`), and
the full directory name shows "Document not found". There is no route beneath a
document, and no set page.

## Crawl Notes

- **Released binary, not this branch.** `/accelerator:visualise` downloaded the
  plugin's release binary `v1.24.0-pre.122`. This branch's set model (PP-994),
  `id`-based library URLs (PP-996) and member routes (PP-998, unbuilt) are not
  in it, so URLs and the design inventory's document view reflect the release.
- **No topic-research sets.** `meta/research/topics/` does not exist in this
  repository, so no topic-research document, set page or lifecycle chip could
  be observed.
- **Screenshots bypassed the executor.** Every executor `screenshot` is refused
  with `screenshot-output-root-unset` (PP-875: the daemon spawn's `env_clear`
  drops `ACCELERATOR_INVENTORY_OUTPUT_ROOT`). At the author's direction the 15
  screenshots were taken by a standalone script on the same vendored
  `playwright-core` and `chrome-headless-shell`, one fresh page per screen at
  1440px wide, with the viewport grown to the tallest scrolling pane and capped
  at 6,000px. Six long pages are cut at the cap (collection, the three document
  views, kanban, lifecycle overview). Dark captures used the app's own "Dark
  theme" toggle. The script recorded no console or page error on any capture.
- **Viewport.** The analyser read layout at the executor's fixed 1280×720.
- **Unknown routes.** `/library/does-not-exist` redirects to `/library` with no
  message; `/library/plans/does-not-exist` shows the not-found state.
- **Defects observed by the analyser** (1280px wide):
  - the kanban board overflows sideways (`scrollWidth` 1008 > `clientWidth`
    944), pushing the Done column past the viewport;
  - a 10-column markdown table in the inventory view is clipped by 25px
    (`overflow-x: hidden`);
  - the template preview uses the dark-palette `--tk-*` syntax colours on the
    light preview pane, and code blocks compute to the UA `monospace` rather
    than `--ac-font-mono`;
  - the work item's aside reports its cluster with "3 artifacts", while the
    cluster page lists 1; the cluster's timeline steps carry the class
    `undefined`;
  - stage label "PR descriptions" is plural where others are singular, and
    placeholders read "No pr descriptions yet";
  - the breadcrumb shows raw URL segments; the markdown body repeats the title
    as a second `h1`;
  - one work item (PP-875) links by its slug without its ID, unlike its
    neighbours;
  - 19 plans have no status and show a plain "—".
- **Prototype comparison.** The prototype's lifecycle chips mix the stage
  colour into the background (`--ac-lifecycle-fill-mix`, `-edge-mix`); this app
  uses the stage colour directly. The token values are otherwise the same.
- **URL scrubbing.** No route carried a query string.

## References

- Source: `http://127.0.0.1:64061` (release `v1.24.0-pre.122`)
- Previous inventory (sequence 3):
  `meta/research/design-inventories/2026-09-10-184815-current-app/inventory.md`
- Target design: `meta/research/design-inventories/2026-12-10-225206-claude-design-prototype/inventory.md`
- Work items: PP-1001, PP-1000, PP-994, PP-996, PP-998, PP-875
