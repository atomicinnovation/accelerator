---
type: "design-inventory"
id: "2026-12-10-225206-claude-design-prototype"
title: "Design Inventory: claude-design-prototype"
date: "2026-12-10T22:52:06+00:00"
author: "Toby Clemson"
producer: "inventory-design"
status: "draft"
parent: "work-item:PP-999"
source: "claude-design-prototype"
source_kind: "prototype"
source_location: "http://localhost:8765/prototype-standalone.html"
crawler: "runtime"
sequence: 4
screenshots_incomplete: false
tags: ["design", "inventory", "claude-design-prototype"]
revision: "84a165645400e2ce30d7d1768fcc265e441f7e1b"
repository: "accelerator"
last_updated: "2026-12-10T22:52:06+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Design Inventory: claude-design-prototype

## Overview

Runtime crawl of the Accelerator Visualiser design prototype as exported for
PP-999: the self-contained standalone page committed at
`meta/prototypes/2026-12-10-224350-claude-design-prototype/prototype-standalone.html`,
served locally at `http://localhost:8765/prototype-standalone.html` and entered
at `#/library`. The prototype is a hash-routed React SPA visualising the plugin's
`meta/` corpus.

This export adds the **topic-research set page**, its **Sources component**, and
an index of **fourteen fixed renderings** at `#/design/topic-research`, the
reference design for PP-1001 (set page) and PP-1000 (Sources rendering). The
established views (library, collections, kanban, lifecycle, document viewer,
search) are carried over from sequence 3 and were re-crawled.

**Scope covered**: 31 captures — 12 of the established views (two in dark
theme), the renderings index and all fourteen renderings (6a also in dark), and
the live set page reached from the library (light, dark, and a member route).
No route was auth-walled; no crawl bound fired.

**Methodology**: `runtime`. Three browser analysers read text, structure and
computed styles through the Playwright executor; screenshots were then taken
with a standalone script on the same vendored Playwright and Chromium, because
the executor refuses every screenshot (see Crawl Notes). Token deltas were
cross-checked against the export's source form in `prototype-full/`:
`assets/tokens.css` is byte-identical to sequence 3, and `src/app.css` only adds
custom properties.

**Known gaps**: no `click`/`type` in the executor, so interactions were read from
`href`s or driven by the screenshot script; the SSE external-edit toast does not
fire (only rendering 8a's frozen deletion toast was seen); Fira Code is still
not bundled, so mono text falls back to `ui-monospace`.

## Design System

The two token layers are unchanged from sequence 3 except for the additions
marked **new** below: a topic-research lifecycle ramp and the set page's own
mark colours.

The prototype ships **two token layers**. Layer 1 is primitives plus light
aliases in `assets/tokens.css` (`--atomic-*`, `--fg-*`, `--bg-*`, `--size-*`,
`--sp-*`, `--radius-*`, `--shadow-*`, `--font-*`). Layer 2 is the semantic app
layer in `app.css` (`--ac-*`), which the chrome and components actually
reference and the **only layer that flips by theme**.

### Tokens

#### Colour — semantic `--ac-*` (light / dark)

| Token | Light | Dark |
|-------|-------|------|
| `--ac-bg` | `#FBFCFE` | `#0A111B` |
| `--ac-bg-raised` | `#FFFFFF` | `#0E0F19` |
| `--ac-bg-sunken` | `#F4F6FA` | `#070B12` |
| `--ac-bg-chrome` | `#FFFFFF` | `#0E0F19` |
| `--ac-bg-sidebar` | `#F7F8FB` | `#0B121C` |
| `--ac-bg-card` | `#FFFFFF` | `#131524` |
| `--ac-bg-hover` | `rgba(32,34,49,0.04)` | `rgba(255,255,255,0.04)` |
| `--ac-bg-active` | `rgba(89,95,200,0.09)` | `rgba(89,95,200,0.22)` |
| `--ac-fg` | `#14161F` | `#E7E9F2` |
| `--ac-fg-strong` | `#0A111B` | `#FFFFFF` |
| `--ac-fg-muted` | `#5F6378` | `#A0A5B8` |
| `--ac-fg-faint` | `#8B90A3` | `#6C7088` |
| `--ac-stroke` | `rgba(32,34,49,0.10)` | `rgba(255,255,255,0.08)` |
| `--ac-stroke-soft` | `rgba(32,34,49,0.06)` | `rgba(255,255,255,0.04)` |
| `--ac-stroke-strong` | `rgba(32,34,49,0.18)` | `rgba(255,255,255,0.16)` |
| `--ac-accent` | `#595FC8` | `#8A90E8` |
| `--ac-accent-2` | `#CB4647` | `#E86A6B` |
| `--ac-accent-tint` | `rgba(89,95,200,0.12)` | `rgba(138,144,232,0.18)` |
| `--ac-accent-faint` | `rgba(89,95,200,0.06)` | `rgba(138,144,232,0.08)` |
| `--ac-ok` | `#2E8B57` | inherited (chips use `rgb(121,217,166)`) |
| `--ac-warn` | `#D98F2E` | inherited (chips use `rgb(228,183,110)`) |
| `--ac-err` | `#CB4647` | inherited |
| `--ac-violet` | `#7B5CD9` | inherited |

`--ac-ok/warn/err/violet` are not redefined in the dark block (they carry over);
dark-tuned chips/badges get their own rgba values.

#### Colour — primitive `--atomic-*` (theme-independent, `tokens.css :root`)

| Token | Value | Category |
|-------|-------|----------|
| `--atomic-night` | `#0E0F19` | brand core |
| `--atomic-night-2` | `#0A111B` | brand core |
| `--atomic-night-3` | `#171925` | brand core |
| `--atomic-night-4` | `#1D2131` | brand core |
| `--atomic-ink` | `#202231` | brand core |
| `--atomic-ink-2` | `#2C2E41` | brand core |
| `--atomic-red` | `#CB4647` | brand |
| `--atomic-red-2` | `#DF5758` | brand |
| `--atomic-red-3` | `#E24E53` | brand |
| `--atomic-indigo` | `#595FC8` | brand |
| `--atomic-indigo-2` | `#323062` | brand |
| `--atomic-indigo-tint` | `#C1C5FF` | brand |
| `--atomic-medium-purple` (`--atomic-violet`) | `#965DD9` | extended |
| `--atomic-cream-can` | `#F5C25F` | extended |
| `--atomic-steel-blue` | `#4295A5` | extended |
| `--atomic-pastel-green` | `#6BE58B` | extended |
| `--atomic-river-bed` | `#4A545F` | extended |
| `--atomic-aquamarine` | `#73E4E2` | extended |
| `--atomic-tradewind` (`--atomic-teal`) | `#52B0AA` | extended |
| `--atomic-geyser` | `#D3DBE0` | extended |
| `--atomic-malibu` (`--atomic-sky`) | `#72CBF5` | extended |
| `--atomic-link-water` | `#DDECF4` | extended |
| `--atomic-marigold` | `#F9DE6F` | extended |
| `--atomic-white` | `#FFFFFF` | neutral |
| `--atomic-bone` | `#FBFCFE` | neutral |
| `--atomic-mist` | `#D9D9D9` | neutral |
| `--atomic-ash` | `#D3DBE0` | neutral |
| `--atomic-smoke` | `#C7C9D8` | neutral |
| `--atomic-slate` | `#5F6378` | neutral |
| `--atomic-slate-2` | `#4A545F` | neutral |
| `--atomic-overlay-ink` | `rgba(23,25,37,0.56)` | utility |
| `--atomic-stroke-light` | `rgba(255,255,255,0.35)` | utility |
| `--atomic-shadow-soft` | `rgba(0,0,0,0.08)` | utility |

Light aliases map these to roles: `--fg-1=night`, `--fg-2=slate`,
`--fg-3=slate-2`, `--bg-1=white`, `--bg-2=bone`, `--accent=red`,
`--accent-2=indigo`, `--stroke=ash`.

#### Colour — per-doc-type glyph accents (landing cards, light theme; inline)

Each doc type has a distinct hue (`color` on a tinted `background`, 34px glyph
box, 5px padding):

| Type | Glyph fg | Glyph bg |
|------|----------|----------|
| Work items | `rgb(188,66,36)` | `rgb(252,236,232)` |
| Work item reviews | `rgb(188,36,87)` | `rgb(252,232,239)` |
| Design inventories | `rgb(36,176,188)` | `rgb(232,251,252)` |
| Design gaps | `rgb(99,188,36)` | `rgb(241,252,232)` |
| Topic research | `rgb(28,146,51)` | `rgb(232,252,236)` |
| Codebase research | `rgb(188,107,36)` | `rgb(252,242,232)` |
| Plans | `rgb(36,87,188)` | `rgb(232,239,252)` |
| Plan reviews | `rgb(87,36,188)` | `rgb(239,232,252)` |
| Validations | `rgb(36,188,138)` | `rgb(232,252,246)` |
| PR descriptions | `rgb(36,138,188)` | `rgb(232,246,252)` |
| PR reviews | `rgb(138,36,188)` | `rgb(246,232,252)` |
| Root cause analyses | `rgb(188,36,163)` | `rgb(252,232,249)` |
| Decisions | `rgb(188,36,49)` | `rgb(252,232,234)` |
| Notes (empty) | `rgb(188,163,36)` | `rgb(252,249,232)` |

In dark theme glyphs recolour via `color-mix(in oklab, currentcolor 14%,
transparent)` background and `color-mix(... 70%, white)` foreground. Phase-group
labels (DEFINE/DISCOVER/BUILD/SHIP/OPERATE/REMEMBER) carry no accent — muted mono
uppercase text.

#### Colour — status and kind

| Token / class | Value | Meaning |
|---------------|-------|---------|
| `.ac-chip--neutral` | text `rgb(95,99,120)`, bg white | Draft / Todo |
| `.ac-chip--green` | text `rgb(46,139,87)`, bg `rgba(46,139,87,0.08)` | Accepted / Done |
| `.ac-chip--indigo` | text `rgb(89,95,200)`, bg `rgba(89,95,200,0.06)` | Proposed / In progress |
| `.ac-kindbadge` STORY | `rgb(89,95,200)` (indigo) | work-item kind |
| `.ac-kindbadge` BUG | `rgb(203,70,71)` (red) | work-item kind |
| `.ac-kindbadge` TASK | `rgb(95,99,120)` (neutral) | work-item kind |
| `.ac-kindbadge` SPIKE | `rgb(180,118,31)` on `rgba(217,143,46,0.12)` (amber) | work-item kind |
| `.ac-kindbadge` EPIC | `rgb(123,92,217)` (violet) | work-item kind |

#### Typography

| Role | Family | Notes |
|------|--------|-------|
| Display | `"Sora", system-ui, sans-serif` | headings, brand, card titles |
| Body | `"Inter", system-ui, sans-serif` | body, breadcrumb |
| Mono | `"Fira Code", ui-monospace, monospace` | eyebrows, counts, metadata, code |

Only Sora (weight 100–800) and Inter (100–900 + italic) are `@font-face`-bundled
variable fonts (`font-display: swap`). Fira Code is not bundled — mono falls
back to system `ui-monospace`.

Font-size scale (`--size-*`): hero `68`, h1 `48`, h2 `36`, h3 `28`, h4 `26`,
lg `22`, body `20`, md `18`, sm `16`, xs `14`, xxs `12` (px). Component styles
frequently override smaller (page h1 28px, card title 16px, nav item 13px,
eyebrows/counts 10.5–11px).

Weights: body base `300`; h1/h2 `600`; h3/h4 `700`; brand-name `600`. Line
heights (`--lh-*`): tight `1.05`, snug `1.2`, normal `1.5`, loose `1.6`.
Letter-spacing: `--tracking-caps 0.12em` (uppercase eyebrows/labels), headings
`-0.01em`, brand-sub `0.18em`.

#### Spacing, radius, shadow, motion

| Category | Values |
|----------|--------|
| Spacing (`--sp-1..11`) | `4, 8, 12, 16, 24, 32, 40, 48, 64, 80, 124` (px) |
| Radius (`--radius-*`) | `sm 4`, `md 8`, `lg 12`, `pill 999` (px); landing cards use 6px, chips 999px |
| Shadow (primitive) | `--shadow-card 6px 12px 85px rgba(0,0,0,0.08)`; `--shadow-card-lg 12px 24px 120px rgba(0,0,0,0.12)`; `--shadow-crisp 0 1px 2px / 0 4px 12px` |
| Shadow (semantic) | `--ac-shadow-soft` (search panel); `--ac-shadow-lift` (toast) — both deepen in dark |
| Motion | no duration/easing tokens; inline transitions 120–160ms; keyframes `ac-pulse` (2.4s LIVE dot), `ac-toast-in`, `ac-search-pop`, `ac-filter-in`, `ac-search-bar`, `ds-marquee` |

The top bar, sidebar and landing cards render **flat** (no box-shadow;
separation via 1px strokes).

#### Colour — topic-research lifecycle ramp (**new**, `app.css` `--ac-lifecycle-*`)

One teal hue whose fill deepens from `briefed` to `complete`, so lightness
carries the five-state set lifecycle. Used for every topic-research document's
status chip, the set's and each member's, chosen by doc type, not by status
value.

| Token | Light | Dark |
|-------|-------|------|
| `--ac-lifecycle-fg` (chip text) | `#0d3d47` | `#d5eff4` |
| `--ac-lifecycle-briefed` | `#d9eef2` | `#183035` |
| `--ac-lifecycle-outlined` | `#bae0e8` | `#20444b` |
| `--ac-lifecycle-researching` | `#96d2de` | `#285862` |
| `--ac-lifecycle-synthesised` | `#72c4d5` | `#2f6d79` |
| `--ac-lifecycle-complete` | `#4cb7cd` | `#368291` |
| `--ac-lifecycle-fill-mix` | `32%` | `36%` |
| `--ac-lifecycle-edge-mix` | `90%` | `74%` |

Chips `.ac-chip--lc-<status>`: background
`color-mix(in oklab, <stage> var(--ac-lifecycle-fill-mix), var(--ac-bg-raised))`,
1px border `color-mix(in oklab, <stage> var(--ac-lifecycle-edge-mix), var(--ac-lifecycle-fg))`,
text `--ac-lifecycle-fg`. Computed light backgrounds step down in oklab
lightness: briefed `0.979`, outlined `0.962`, researching `0.945`, synthesised
`0.928`, complete `0.912`. Light values were read live; dark values are the
declared rules.

#### Colour — set page marks (**new**, scoped to `.ac-rset`)

| Mark | Light | Dark |
|------|-------|------|
| `--rs-green` (answered) | `#23704a` on `rgba(46,139,87,0.08)` | `#79D9A6` |
| `--rs-amber` (stale, partial, unrecognised tier) | `#8a5a12` on `rgba(217,143,46,0.1)` | `#E4B76E` |
| `--rs-red` (retracted, withdrawn) | `#a83536` on `rgba(203,70,71,0.07)`, border `rgba(203,70,71,0.28)` | `#F2A9A9` on `rgba(242,169,169,0.08)` |
| Reopened mark | `--ac-fg` on `rgb(244,246,250)` | — |
| Unassigned profile | `rgb(95,99,120)` | — |
| Pair: researched / outstanding / skipped | `rgb(89,95,200)` / `rgb(20,22,31)` / `rgb(95,99,120)` | — |

#### Colour — source tiers (**new**, `.ac-tier--1..3`)

Each tier differs in its label text, its marker (filled dot, ring, grey dot) and
its weight, not in colour alone. All tier and mark elements: Fira Code 10.5px,
radius 4px, padding `0 8px`.

| Element | Text | Background | Border | Weight |
|---------|------|------------|--------|--------|
| `tier-1` | `rgb(89,95,200)` | `rgba(89,95,200,0.06)` | `rgba(89,95,200,0.12)` | 500 |
| `tier-2` | `rgb(20,22,31)` | `rgb(244,246,250)` | `rgba(32,34,49,0.1)` | 500 |
| `tier-3` | `rgb(95,99,120)` | transparent | `rgba(32,34,49,0.1)` | 400 |
| `retracted` / `withdrawn` | `rgb(168,53,54)` | `rgba(203,70,71,0.07)` | `rgba(203,70,71,0.28)` | 500 |
| `also tier-N` | `rgb(95,99,120)` | transparent | `rgba(32,34,49,0.1)` | 400 |
| Rejected tier label | `rgb(138,90,18)` | `rgba(217,143,46,0.1)` | wrapper `rgba(217,143,46,0.34)` | 400 |

Source title Inter 13.5px/500 in `--ac-accent`; venue Inter 12.5px muted;
metadata keys and values Fira Code 11px; Sources heading Sora 18px/600.

### Layout Primitives

| Primitive | Value |
|-----------|-------|
| App shell | CSS grid `256px 1fr` × `48px 1fr`; areas `topbar` / `sidebar` / `main` |
| Sidebar | 256px, `--ac-bg-sidebar`, right 1px stroke, padding `16px 0 24px`, scrollbar hidden |
| Top bar | 48px, `--ac-bg-chrome`, bottom 1px stroke, padding `0 16px`, 13px base |
| Content container | `.ac-page` `max-width:1200px; margin:0 auto; padding:28px 40px 80px` (`--wide` variant drops the cap) |
| Landing grid | `repeat(auto-fill, minmax(280px, 1fr)); gap:12px` (≈3 columns at 1024px), per-phase sections |
| z-index | toaster + filter popover `50`, tweaks `60`, marquee `5`; toaster `position:fixed` bottom-right |
| Breakpoints | up `1536px`; down `1100px`, `900px`, `820px` |
| Set page (**new**) | inside `main`: set navigation `nav[aria-label="Research set"]` 304px wide (x 256–560 at 1280px), full height, `--ac-bg-sidebar`-toned `rgb(247,248,251)`; open document `article` to its right (from x 600). No right-hand aside on the set page; the shared document viewer keeps its RELATED / FILE / CLUSTER aside |

## Component Catalogue

### Top bar (`.ac-topbar`)

- **Variants / props**: brand lockup ("Accelerator" / "VISUALISER"), breadcrumb
  trail (current segment `strong`), SSE connection indicator, two toggle buttons.
- **Used on screens**: all routes.
- **Source**: `.ac-topbar__brand`, `.ac-topbar__crumbs`, `.ac-topbar__status`,
  `.ac-topbar__toggles > .ac-topbar__btn`.

### SSE connection indicator (`.ac-topbar__status`)

- **States**: connected — `.dot` `--ac-ok` `rgb(46,139,87)` + 3px glow ring
  `box-shadow 0 0 0 3px rgba(46,139,87,0.18)`; disconnected — `.dot.off`
  `--ac-fg-faint`, no ring (defined but never active during the crawl).
- **Used on screens**: all routes (text `127.0.0.1:<port> · SSE`).

### Theme / font toggles (`.ac-topbar__btn`)

- **Variants / props**: 32px square, radius 4px; `.is-active` → accent-faint bg +
  accent fg. Toggle theme flips `documentElement[data-theme]` light↔dark
  (rebinds only the `--ac-*` layer); Toggle monospaced fonts flips
  `[data-font]` display↔mono (reassigns `--ac-font-display`/`-body` to Fira Code).
- **Used on screens**: all routes.

### Sidebar navigation (`.ac-sidebar` / `.ac-nav`)

- **Variants / props**: LIBRARY button; phase groups (DEFINE, DISCOVER, BUILD,
  SHIP, OPERATE, REMEMBER) of `.ac-nav__item` rows with live-pulse + count;
  VIEWS group (Kanban, Lifecycle); ACTIVITY/LIVE feed; META group (Templates);
  version footer. Item states: default muted → hover → `.is-active` accent-faint.
- **Used on screens**: all routes.
- **Observed counts**: Work items 14, Work item reviews 11, Design inventories 4,
  Design gaps 3, Topic research 4, Codebase research 12, Plans 18, Plan reviews
  22, Validations 7, PR descriptions 6, PR reviews 8, Root cause analyses 4,
  Decisions 9, Notes 0, Templates 6.

### Activity / live feed (`.ac-activity`)

- **Variants / props**: `.ac-activity__item` rows = 22px glyph + action line +
  mono filename · relative time; an animated `.ac-pulse` accent dot marks LIVE.
- **Used on screens**: all routes (sidebar).

### Library type card (`.ac-lcard`)

- **Variants / props**: populated (glyph + title + count + `latest ·` line) and
  `--empty` (dashed hatch, desaturated glyph, "EMPTY" pill, "0" dot). Hover →
  stroke-strong + bg-hover. 2-col grid (34px glyph + content), radius 6px.
- **Used on screens**: `library-landing`. (Also the row unit on `lifecycle`.)

### Collection table (`.ac-libtable`)

- **Variants / props**: columns ID/Date · Title · Status · Slug · Modified; each
  `<tr>` is `cursor:pointer` (opens the document). Data differs by type (date-id
  vs work-item-id; absolute vs relative modified; status vocabulary). No per-row
  type badge or count.
- **Used on screens**: `collection-plans`, `collection-work` (every populated
  `#/library/<slug>`).

### Sort control (`.ac-sort-btn`)

- **Variants / props**: "Recently modified" button → single-select listbox
  {Recently modified, Oldest first, Title A→Z, Title Z→A, ID ascending}.
- **Used on screens**: populated collections.

### Filter control (`.ac-filter__pop`)

- **Variants / props**: "Filter" button → multi-facet popover; STATUS checkbox
  group with facet counts, CLUSTER SLUG group with a "Filter slugs…" search input
  above a scrollable checkbox list. Popover radius 6px, `--ac-shadow-soft`.
- **Used on screens**: populated collections.

### Empty / fallback page (`.ac-empty-page`)

- **Variants / props**: real empty (human type label h1, bespoke type blurb) vs
  unknown-slug fallback (raw slug h1, generic "Documents of this type live
  here."). Both carry a mono path eyebrow and the live-indexer hint. No sort/filter.
- **Used on screens**: `collection-notes-empty`, `collection-unknown-fallback`.

### Kanban board + card (`.ac-kanban` / `.ac-kcol` / `.ac-kcard`)

- **Variants / props**: 3 neutral status columns (Todo, In progress, Done) — status
  is conveyed by column position, not colour. Card (`draggable="true"`) = kind
  badge + work-item id + title + slug + `N linked` + relative time + a 7-dot
  hexchain progress row. Column radius 6px, card radius 4px / padding 12px.
- **Used on screens**: `kanban`.

### Lifecycle card + hexchain (`.ac-lcycle .ac-lcard` / `.ac-hexchain`)

- **Variants / props**: flat rows (one per work unit), each = title + slug +
  status chip + `N artifacts` + a 7-stage hexagon chain with `reached/total`
  count. Stages (fixed inline hues): Work item `rgb(197,38,38)`, Research
  `rgb(197,112,38)`, Plan `rgb(38,91,197)`, Plan review `rgb(91,38,197)`,
  Validation `rgb(38,197,144)`, PR description `rgb(38,144,197)`, PR review
  `rgb(144,38,197)`. Reached stages carry class `on`.
- **Used on screens**: `lifecycle` (hexchain progress dots also on kanban cards).

### View toggles (`.ac-tweaks__seg`)

- **Variants / props**: segmented control {Updated, Completeness}; active button
  class `on` → indigo text/border + `rgba(89,95,200,0.06)` fill. Reorders the same
  cards in place (Completeness sorts reached/total descending).
- **Used on screens**: `lifecycle`.

### Document viewer

- **Variants / props**: breadcrumb, eyebrow, title h1, meta row (status badge,
  date, author), `Open in editor` + `Copy link` ghost buttons, frontmatter block,
  typed body sections (for a Decision: Context / Decision / Consequences / Sketch
  with highlighted code / Links), inline cross-links (`<a href="#">` + JS onClick,
  `--ac-accent`), plus RELATED ARTIFACTS, FILE (path · etag · size) and CLUSTER
  panels. RELATED ARTIFACTS cards are onClick DIVs (radius 4px, padding 8px 10px),
  each with a type-accent label and an `(inferred)` tag; CLUSTER shows a collapsed
  expand button.
- **Used on screens**: `document-viewer` (`#/library/<slug>/<doc-id>`).

### Global search overlay (`.ac-search__panel`)

- **Variants / props**: searchbox "Search meta documents" + `Clear search`
  (Esc). Query opens an anchored dropdown `role=listbox` of `role=option` rows —
  **flat, relevance-ranked, not grouped under type headers**; each row leads with a
  type label then title then `Type · path`, matched substring `.ac-search__mark`
  (`--ac-accent-tint`). Meta bar shows `N matches · <query>` with `↵`/`esc` hints.
  Panel bg `--ac-bg-raised`, `--ac-shadow-soft`, radius 6px. Stylesheet also
  defines loading (`.ac-search__loadbar`) and empty (`.ac-search__empty-*`) states
  (not triggered).
- **Used on screens**: overlays all routes; captured on the library landing.

### Toaster (`.ac-toaster` / `.ac-toast`)

- **Variants / props**: fixed bottom-right mount, z-index 50, `ac-toast-in`
  animation; toast bg `--ac-bg-card`, `--ac-shadow-lift`, radius 5px. The
  external-edit toast ("A reviewer agent updated … Query invalidated." + dismiss)
  is SSE-driven and did not fire during the crawl.
- **Used on screens**: all routes (mount always present).

### Topic-research set page (`.ac-rset`) — **new**

- **Variants / props**: replaces the document viewer for topic-research entries
  (chosen by the doc type's `set.presentation: "set-page"`; design inventories
  declare `"entry-point"` and keep the viewer). Persistent set navigation beside
  one open member. The open member carries `aria-current="page"`; the breadcrumb
  reads `Library › topic-research › <set id> › <set-relative path>`.
- **Used on screens**: all `rendering-*` captures, `set-page-live*`.
- **Source**: `prototype-full/src/view-research-set.jsx`, model in
  `src/research-set-model.jsx`, fixtures in `src/data-research-sets.jsx`.

### Set navigation header (`.ac-rset__head`) — **new**

- **Variants / props**: eyebrow `TOPIC RESEARCH` with glyph; set title; status
  row holding the lifecycle status chip, the `reopened` mark beside it when the
  set is reopened, or `set error in manifest.md` in place of the chip under a
  set-level error (the title then falls back to the set id); meta line
  `N rounds · N findings` (absent under a set-level error).
- **Used on screens**: every set page capture.

### Set navigation sections (`.ac-rset__section`) — **new**

- **Variants / props**: `SET` (Manifest, Brief, Outline, Synthesis, each with
  its filename right-aligned in mono), `FINDINGS <count>`, `REPORTS <count>`,
  and, when present, `Unmatched findings <count>` and `Unplaced documents <count>`.
  A missing document becomes an inline empty-state card
  (`.ac-rset__empty`, title + one-line body).
- **Used on screens**: every set page capture.

### Finding row (`.ac-rset__focus`, `.ac-rset__finding`) — **new**

- **Variants / props**: grouped by focus area: `Q<n>` index, question text,
  `round N` / `rounds 1, 2` line; one sub-row per finding with a profile chip
  (`web`, `openalex`, `arxiv`), `depth N` and `round N`. A finding whose profile
  no outline item of its focus area assigns gets an `unassigned profile` mark.
  A focus area with no findings reads `not yet researched`. One row per finding;
  level notes appear only under the open finding.
- **Used on screens**: rendering-3, 4a–9, set-page-live.

### Level-note list (`ul[aria-label="Level notes"]`, `.ac-rset__levels`) — **new**

- **Variants / props**: under the open finding, a left-ruled list in lineage
  order (level first: `1`, `2-1`, `2-2`, `3-1-1`). Each item: lineage in mono,
  `level N`, the note's question, then `follow-ups` with a dash list, or
  `no follow-ups` in italics. Each item links to its note's member URL.
- **Used on screens**: rendering-6a, 6c, set-page-live (Q1 web).

### Report row and marks (`.ac-rmark`) — **new**

- **Variants / props**: entry titled by the report's `question`, then marks:
  `answered` (green) or `partial` (amber); split mark `stale | covers N of M rounds`
  (`.ac-rmark--split`); `may be out of date: the set has been reopened` while
  reopened. The synthesis row takes `stale | written before reopening`. The
  open document's header repeats the marks beside its chips.
- **Used on screens**: rendering-4a, 4b, 4c, 5, 6a.

### Outline view (`.ac-outline`, `.ac-oitem`, `.ac-pair`) — **new**

- **Variants / props**: rendered in the outline member's document area. Summary
  bar `N rounds · N outline items · N of M pairs researched`; a `Round N`
  heading per round; each outline item has a visual tick box (a text span
  `.ac-oitem__tick`, not a form control), `Q<n>`, question, `ticked`/`unticked`,
  optional `also asked in round N`, and one pair chip per assigned profile:
  `<profile> | researched` (links to its finding), `outstanding`, or `skipped`.
- **Used on screens**: rendering-2, rendering-3.

### State panels (`.ac-rset__state`) — **new**

- **Variants / props**: in the document area. Removed (`role=status`, warn):
  `Document removed` / `<path> was deleted from disk while you were reading it.`
  + `Back to <set title>`. Not found (`role=status`, neutral):
  `No document at this path` / `<set id> has no member at <path>.` + back link.
  Set-level error (`role=alert`, error): `Set manifest unreadable` /
  `manifest.md has frontmatter that could not be parsed, so this set has no status. Every member is still listed.`
  + `Open manifest.md`.
- **Used on screens**: rendering-8a, 8b, 9.

### Unplaced document view — **new**

- **Variants / props**: an unplaced member opens with its filename as title
  (when its frontmatter is malformed), a split mark `unplaced | <reason>`, and
  its body as raw preformatted text, frontmatter included.
- **Used on screens**: rendering-7.

### Sources component (`.ac-sources`) — **new**

- **Variants / props**: replaces a topic-research document's literal
  `## Sources` section in place, under one Sources heading. Each entry
  (`.ac-source__line`): title as a link (opens in a new tab), a row of tier
  element (`.ac-tier--1..3`, hover title naming the tier), mark elements
  (`.ac-smark--retracted`, `--withdrawn`, `--also`), and venue; an optional
  metadata block (`.ac-source__meta`, key/value rows in mono). A rejected tier
  renders as a two-part element: label `unrecognised tier` + the text as written
  (`tier-4`). Below the entries, a `<details>` disclosure
  `N lines in this section could not be read` (collapsed by default) that
  expands to a `<pre>` of the lines as written. The empty state reads
  `No sources found.`. No `(`, `)` or `;` from the tier text appears in a
  rendered entry.
- **Used on screens**: rendering-4b, 6a, 6b, 6c, set-page-live*.

### Renderings index and label table (`.ac-rindex`, `.ac-rlabels`) — **new**

- **Variants / props**: eyebrow `DESIGN · TOPIC RESEARCH`, heading
  `Topic-research set page — fourteen fixed renderings`; cards per rendering
  (number, title, description, route), groupings 4, 6 and 8 as headings with
  lettered sub-entries; a `Labels` table (MARK OR STATE / TEXT / RENDERINGS) in
  two parts, *Fixed by the brief* and *Worded in this design*.
- **Used on screens**: rendering-index.

## Screen Inventory

### library-landing — `#/library`

- **Purpose**: phase-grouped hub of every `meta/` doc type.
- **Components used**: top bar, sidebar, library type cards, activity feed.
- **States observed**: success. Notes card shows "No documents yet.". Card
  counts are sample data and disagree with their collections (Plans 18 vs 7
  rows, Work items 14 vs 12), as in sequence 3.
- **Screenshot**: `screenshots/library-landing.png` (light),
  `screenshots/library-landing-dark.png` (dark).

### collection-plans — `#/library/plans`

- **Purpose**: one doc type's collection table.
- **Components used**: collection table, sort control, filter control.
- **States observed**: success — "7 documents", Draft and Accepted rows.
- **Screenshot**: `screenshots/collection-plans.png`.

### collection-work — `#/library/work`

- **Purpose**: work-item collection.
- **States observed**: success — "12 documents", In progress and Todo; mixed ID
  prefixes (PROJ-, META-, ENG-, bare numbers).
- **Screenshot**: `screenshots/collection-work.png`.

### collection-notes-empty — `#/library/notes`

- **Purpose**: empty collection.
- **States observed**: empty — "No notes yet.".
- **Screenshot**: `screenshots/collection-notes-empty.png`.

### collection-unknown-fallback — `#/library/<unknown-slug>`

- **Purpose**: an unknown type slug.
- **States observed**: renders as an empty collection titled with the slug
  (glyph `DOE`, "No does-not-exist yet."); no not-found state.
- **Screenshot**: `screenshots/collection-unknown-fallback.png`.

### collection-topic-research — `#/library/topic-research`

- **Purpose**: the topic-research sets.
- **Components used**: collection table with lifecycle status chips.
- **States observed**: success — "5 documents": LLM Agent Planning and Model
  Context Protocol (Synthesised), Agentic Evaluation Harnesses (Researching),
  Prompt Caching Economics (Outlined), SSE vs WebSocket Transports (Briefed). No
  set in the listing is Complete.
- **Key interactions**: a row opens the set page at `#/library/topic-research/<set id>`.
- **Screenshot**: `screenshots/collection-topic-research.png`,
  `screenshots/collection-topic-research-dark.png`.

### kanban — `#/kanban`

- **Purpose**: work items by status.
- **States observed**: success — Todo 5, In progress 3, Done 4; "live" badge.
- **Screenshot**: `screenshots/kanban.png`.

### lifecycle — `#/lifecycle`

- **Purpose**: per-work-unit pipeline progress.
- **States observed**: success — 7-stage pipeline with scores such as 5/7.
- **Screenshot**: `screenshots/lifecycle.png`.

### document-viewer — `#/library/<type>/<doc-id>`

- **Purpose**: the shared document viewer for every doc type except topic
  research.
- **States observed**: success. Opened by clicking the first row of
  `#/library/plans` (`#/library/plans/2026-04-17`). An analyser found that
  unknown ids under `#/library/plans/` all render the same fallback Decision,
  and reported the H1 appearing twice.
- **Screenshot**: `screenshots/document-viewer.png`.

### search-overlay — global

- **Purpose**: corpus search.
- **States observed**: success — "20 matches · review". The prototype opens with
  the query `review` pre-filled (its `initialSearch` default), so the panel also
  shows on the live set page captures.
- **Screenshot**: `screenshots/search-overlay.png`.

### rendering-index — `#/design/topic-research`

- **Purpose**: the index of fourteen fixed renderings and their label table.
- **Components used**: renderings index, label table.
- **States observed**: success. Entries: 1. Briefed set; 2. Outlined set;
  3. Researching set, mid-round; 4. Synthesised set (4a. Synthesis open;
  4b. Partial report open; 4c. Complete set); 5. Reopened set; 6. Finding with
  level notes and tiered sources (6a. Finding with level notes; 6b. None found;
  6c. Unread lines expanded); 7. Unplaced and unmatched; 8. Removed document
  (8a. Document removed; 8b. Member not found); 9. Set-level error.
- **Labels worded in this design** (verbatim): reopened; stale; covers N of M
  rounds; written before reopening; Unplaced documents; unplaced; frontmatter
  could not be parsed; kind "<kind>" is not a member kind; no kind declared;
  kind "<kind>" does not belong in <folder>/; Unmatched findings; question not
  in the outline; unassigned profile; depth N; round N; not yet researched;
  level N; follow-ups; no follow-ups; ticked; unticked; also asked in round N;
  the outline summary; No outline yet / No findings yet / No synthesis yet /
  No reports yet (each with a one-line body); Document removed; Document
  deleted; No document at this path; Back to <set title>; set error in
  manifest.md; Set manifest unreadable; Open manifest.md; and the set-level
  error body for an unknown status (used by no rendering).
- **Screenshot**: `screenshots/rendering-index.png`.

### rendering-1 — `#/design/topic-research/1` — Briefed set

- **Purpose**: a `briefed` set, SSE vs WebSocket Transports.
- **States observed**: chip Briefed, "0 rounds · 0 findings"; brief open; empty
  states No outline yet, No synthesis yet, No findings yet, No reports yet.
- **Screenshot**: `screenshots/rendering-1.png`.

### rendering-2 — `#/design/topic-research/2` — Outlined set

- **Purpose**: an `outlined` set, Prompt Caching Economics.
- **States observed**: chip Outlined, "1 round · 0 findings"; outline open,
  "1 round · 4 outline items · 0 of 6 pairs researched"; four unticked items,
  every pair outstanding.
- **Screenshot**: `screenshots/rendering-2.png`.

### rendering-3 — `#/design/topic-research/3` — Researching set, mid-round

- **Purpose**: a set mid-round, Agentic Evaluation Harnesses.
- **States observed**: chip Researching, "2 rounds · 5 findings"; outline open,
  "2 rounds · 4 outline items · 5 of 8 pairs researched". Round 1: Q1 ticked
  (web, openalex researched), Q2 ticked, "also asked in round 2" (web
  researched). Round 2: Q2 unticked, "also asked in round 1" (web researched,
  arxiv skipped); Q3 unticked (web researched, openalex outstanding, arxiv
  skipped). Findings show depth 1, 2 and 3; Q2's openalex finding carries
  "unassigned profile".
- **Screenshot**: `screenshots/rendering-3.png`.

### rendering-4a — `#/design/topic-research/4a` — Synthesis open

- **Purpose**: a `synthesised` set, LLM Agent Planning, at its default member.
- **States observed**: chip Synthesised, "3 rounds · 10 findings"; synthesis
  open; reports: "How do LLM agents plan multi-step tasks?" answered; "What
  limits agent context windows?" answered + stale "covers 2 of 3 rounds";
  "Which GPUs train agent models fastest?" partial.
- **Screenshot**: `screenshots/rendering-4a.png`.

### rendering-4b — `#/design/topic-research/4b` — Partial report open

- **States observed**: as 4a, with the partial report open; its Gaps section
  renders within the report (two gaps).
- **Screenshot**: `screenshots/rendering-4b.png`.

### rendering-4c — `#/design/topic-research/4c` — Complete set

- **States observed**: identical to 4a except the status chip, Complete
  (`.ac-chip--lc-complete`) for Synthesised.
- **Screenshot**: `screenshots/rendering-4c.png`.

### rendering-5 — `#/design/topic-research/5` — Reopened set

- **States observed**: chip Researching + `reopened`, "4 rounds · 10 findings";
  synthesis stale "written before reopening"; a round-4 focus area "not yet
  researched"; every report "may be out of date: the set has been reopened",
  and "What limits agent context windows?" also stale "covers 3 of 4 rounds".
- **Screenshot**: `screenshots/rendering-5.png`.

### rendering-6a — `#/design/topic-research/6a` — Finding with level notes

- **States observed**: the Q1 web finding (depth 3) open; level notes `1`,
  `2-1`, `2-2`, `3-1-1` with levels and follow-ups; seven sources: tier-1 with
  metadata (doi, published), tier-2, tier-3 retracted, tier-2 withdrawn, tier-3
  also tier-2 also tier-1, tier-2 with no venue, unrecognised tier `tier-4`;
  collapsed notice "2 lines in this section could not be read".
- **Screenshot**: `screenshots/rendering-6a.png`, `screenshots/rendering-6a-dark.png`.

### rendering-6b — `#/design/topic-research/6b` — None found

- **States observed**: the Q6 web finding open; Sources empty state
  "No sources found.".
- **Screenshot**: `screenshots/rendering-6b.png`.

### rendering-6c — `#/design/topic-research/6c` — Unread lines expanded

- **States observed**: as 6a with the notice open, showing
  `See also the framework docs.` and `### Notes` as raw text, no heading
  rendered.
- **Screenshot**: `screenshots/rendering-6c.png`.

### rendering-7 — `#/design/topic-research/7` — Unplaced and unmatched

- **States observed**: Unmatched findings 1 ("Do agents plan better with
  tool-use traces?", web, depth 1, round 3, note "question not in the
  outline"); Unplaced documents 4: `findings/m.md` (kind "manifest" is not a
  member kind), `findings/notes.md` (frontmatter could not be parsed, open),
  `findings/scratch.md` (no kind declared),
  `reports/02-which-agent-frameworks-document-a-planning-api-web.md` (kind
  "finding" does not belong in reports/).
- **Screenshot**: `screenshots/rendering-7.png`.

### rendering-8a — `#/design/topic-research/8a` — Document removed

- **States observed**: removed state for
  `findings/03-how-do-agents-recover-from-failed-steps-web.md` with
  "Back to Research Topic: LLM Agent Planning"; warn toast "Document deleted";
  the removed finding has left the navigation ("9 findings").
- **Screenshot**: `screenshots/rendering-8a.png`.

### rendering-8b — `#/design/topic-research/8b` — Member not found

- **States observed**: not-found state for
  `findings/07-how-do-agents-share-plans-across-sessions-web.md`; no toast.
- **Screenshot**: `screenshots/rendering-8b.png`.

### rendering-9 — `#/design/topic-research/9` — Set-level error

- **States observed**: no status chip; `set error in manifest.md` in its place;
  title falls back to `llm-agent-planning`; brief open beside the
  "Set manifest unreadable" alert; members still listed.
- **Screenshot**: `screenshots/rendering-9.png`.

### set-page-live — `#/library/topic-research/llm-agent-planning`

- **Purpose**: the set page reached from the library, not frozen.
- **States observed**: opens on the synthesis (`primary`); a finding link goes to
  `#/library/topic-research/llm-agent-planning/findings/03-how-do-agents-recover-from-failed-steps-web.md`,
  which becomes `aria-current`. `document.title` stays "Accelerator · Visualiser"
  on member routes.
- **Screenshot**: `screenshots/set-page-live.png`,
  `screenshots/set-page-live-finding.png`, `screenshots/set-page-live-dark.png`.

## Feature Catalogue

### corpus-browsing

- **Capability**: browse every `meta/` doc type from a phase-grouped hub and
  drill into per-type collections.
- **Surfaces on**: library-landing, all collection screens.
- **Depends on**: the file indexer over `meta/`; per-type counts.

### document-viewing

- **Capability**: read a single document with frontmatter, typed body, related
  artifacts, file metadata and cluster.
- **Surfaces on**: document-viewer.
- **Depends on**: the resolved document and its relations.

### research-set-navigation (**new**)

- **Capability**: open a topic-research set as persistent navigation beside one
  member, each member at its own URL, defaulting to `primary`.
- **Surfaces on**: set-page-live, every rendering.
- **Depends on**: the set member API (PP-994), member routes (PP-998), the
  derived set response (PP-1002), and a doc type's `set.presentation`.

### research-set-state (**new**)

- **Capability**: show the set's lifecycle status, staleness, the reopened mark,
  report coverage, and the removed, not-found and set-level error states.
- **Surfaces on**: rendering-1 to 9.
- **Depends on**: the derived set response.

### outline-progress (**new**)

- **Capability**: show the outline by round with each item's tick and each
  pair's state, and place findings under focus areas, with unmatched and
  unplaced groups.
- **Surfaces on**: rendering-2, 3, 7.
- **Depends on**: the derived set response's rounds, focus areas and pair states.

### level-note-tree (**new**)

- **Capability**: reach a finding's level notes, in lineage order, from that
  finding.
- **Surfaces on**: rendering-6a, 6c, set-page-live.
- **Depends on**: level-note members and lineage ordering.

### structured-sources (**new**)

- **Capability**: render a topic-research document's Sources as entries with
  separate tier, mark, venue and metadata elements, plus rejected tiers, an
  unread-lines notice and an empty state.
- **Surfaces on**: rendering-4b, 6a, 6b, 6c, set-page-live.
- **Depends on**: the Sources parser (PP-995) served on the document response
  (PP-1000).

### design-renderings-index (**new**)

- **Capability**: open each of the fourteen fixed renderings on its own from an
  index, with the label table the stories cite.
- **Surfaces on**: rendering-index.
- **Depends on**: nothing outside the prototype.

### global-search, kanban-board, lifecycle-overview, collection-sort-filter, live-updates (SSE), theming

Unchanged from sequence 3. Theming now also flips the lifecycle ramp and the set
page's mark colours.

## Information Architecture

```mermaid
graph TD
  L["#/library (landing)"]
  L --> COL["#/library/&lt;type&gt; (collections)"]
  L --> K["#/kanban"]
  L --> LC["#/lifecycle"]
  COL --> DOC["#/library/&lt;type&gt;/&lt;doc-id&gt; (document viewer)"]
  COL --> SET["#/library/topic-research/&lt;set id&gt; (set page, opens primary)"]
  SET --> MEM["#/library/topic-research/&lt;set id&gt;/&lt;set-relative path&gt; (member)"]
  MEM --> SET
  IDX["#/design/topic-research (renderings index)"] --> R["#/design/topic-research/&lt;n&gt; (fixed rendering)"]
```

Route table: the 15 collection routes and the kanban and lifecycle views of
sequence 3 are unchanged. New: the set page at
`#/library/topic-research/<set id>`; member routes beneath it by set-relative
path, any depth (`manifest.md` reaches the root); the renderings index; and
fourteen rendering routes, `1, 2, 3, 4a, 4b, 4c, 5, 6a, 6b, 6c, 7, 8a, 8b, 9`.
The renderings index is not linked from the sidebar.

## Crawl Notes

- **Source location.** The crawl was asked to use the IDE's built-in server URL
  for the export. That server answers the headless browser with
  `404 Not Found`, as it only serves the IDE's own browser session. The same
  committed file was served instead from `127.0.0.1:8765` with Python's
  `http.server`, scoped to the export directory. The URL's query string, which
  carried a session token, is omitted here.
- **Screenshots bypassed the executor.** Every executor `screenshot` failed with
  `screenshot-output-root-unset`. The launcher spawns the daemon with
  `env_clear` and an allowlist of `PATH`, `HOME` and `TMPDIR` plus four runtime
  variables (`cli/design-adapters/src/process.rs`,
  `cli/design-cli/src/executor.rs` `runtime_environment`), so
  `ACCELERATOR_INVENTORY_OUTPUT_ROOT` cannot reach it, even when set by the
  operator. This is PP-875, which no longer has a manual workaround. The
  screenshots were taken, at the author's direction, by a standalone script on
  the same vendored `playwright-core` and `chrome-headless-shell`, one fresh
  page per screen at 1440px wide.
- **Full-page capture.** The app scrolls inside its own panes, so Playwright's
  `fullPage` stops at the viewport. Each capture's viewport height was set to
  its tallest scrolling pane (1,377–4,217px), so the images show every pane in
  full.
- **Dark theme.** No `click` in the executor, so dark captures set
  `data-theme="dark"` on `<html>` before the screenshot, as the toggle does.
- **Console.** The screenshot script recorded no console error or page error on
  any of the 31 captures.
- **Shared browser.** The three analysers shared one daemon page and saw each
  other's navigations; each paired every navigate with an immediate read and
  checked `location.hash`.
- **Label table against renderings.** The index's label table gives the outline
  summary as "2 rounds · 4 outline items · 5 of 9 pairs researched" for
  renderings 2 and 3; rendering 2 shows "1 round · 4 outline items · 0 of 6
  pairs researched" and rendering 3 "… 5 of 8 pairs researched".
- **Header counts.** In rendering 7 the header reads "3 rounds · 10 findings"
  while the Findings section counts 11, as the unmatched finding is counted
  there.
- **Unread lines.** Rendering 6c's unread lines carry no leading spaces, so
  keeping leading spaces is not exercised by the design.
- **URL scrubbing.** The document viewer's route carried a `?slug=` suffix,
  dropped above.
- **Executor viewport.** The executor's page is fixed at 1280×720; the
  analysers' layout coordinates are at that width.

## References

- Source: `http://localhost:8765/prototype-standalone.html`, serving
  `meta/prototypes/2026-12-10-224350-claude-design-prototype/prototype-standalone.html`
- Source form: `meta/prototypes/2026-12-10-224350-claude-design-prototype/prototype-full/`
- Previous inventory (sequence 3):
  `meta/research/design-inventories/2026-09-10-174311-claude-design-prototype/inventory.md`
- Design brief: `meta/prompts/PP-999-prototype-update.md`
- Work items: PP-999 (reference design), PP-1001 (set page), PP-1000 (Sources
  rendering), PP-875 (screenshot output root)
