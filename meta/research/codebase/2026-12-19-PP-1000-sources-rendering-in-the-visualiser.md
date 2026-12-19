---
type: "codebase-research"
id: "2026-12-19-PP-1000-sources-rendering-in-the-visualiser"
title: "Sources rendering in the visualiser (PP-1000)"
date: "2026-12-19T00:52:47+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1000"
parent: "work-item:PP-1000"
relates_to: ["codebase-research:2026-12-17-PP-1001-topic-research-set-page", "codebase-research:2026-12-12-PP-1002-derived-set-response-for-topic-research", "codebase-research:2026-11-24-PP-995-sources-parser-in-the-research-crate"]
topic: "Sources rendering in the visualiser (PP-1000)"
tags: ["research", "codebase", "visualiser", "research-views", "corpus", "set-page", "sources", "visual-regression"]
revision: "a935255da11eff23db5a65a291c980428348f167"
repository: "accelerator"
last_updated: "2026-12-19T00:52:47+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Sources rendering in the visualiser (PP-1000)

**Date**: 2026-12-19T00:52:47+00:00
**Author**: Toby Clemson
**Git Commit**: a935255da11eff23db5a65a291c980428348f167 (working copy on top of bookmark `PP-1001-topic-research-set-page`, 9924c262696f)
**Branch**: PP-1001-topic-research-set-page (jj workspace `visualisation-system`)
**Repository**: accelerator

## Research Question

Research the codebase for work item
`meta/work/PP-1000-sources-rendering-in-the-visualiser.md`. The design prototype
`meta/prototypes/2026-12-10-224350-claude-design-prototype/` defines the design,
and the implementation must match it. Its parts are `prototype-standalone.html`
and the `prototype-full/` directory.

PP-1000 builds on PP-1001, the topic-research set page. PP-1001 masked the
Sources region of view 6a and left report Sources unstyled, deferring both to
PP-1000.

## Summary

Every piece PP-1000 needs already exists. Nothing is wired together yet.

**The parser is ready.** `research::topic::sources_section::SourcesSection::parse`
in `cli/research/src/topic/sources_section.rs` returns one of three values:
- `Absent`;
- `DeclaredEmpty { span, unread }`;
- `Present { span, entries, unread }`.

It returns entries as `CitedSource`s, each carrying a `TierReading` that is
either `Parsed(TierText)` or `Rejected(String)`. It returns unread lines as
`UnreadLine { line, text }`, with each line's text exactly as written.
`research-views` already depends on `research`, so the story adds no crate edge.
Nothing outside `research` calls the parser yet.

**The pipeline to extend is the outline checklist's.** It runs through five files:
1. `TopicPresenter::bodies_needed` asks only for `outline.md`.
2. `Page::body_of` in `cli/research-views/src/topic_page.rs` gives every
   member except the outline `MemberBody::default()`.
3. `corpus::set::page::Block` has one variant, `Checklist`.
4. `set_page_wire.rs` mirrors that block as `{"kind": "checklist", …}`.
5. The frontend's `member-body.ts` drops any block that is not a checklist. Its
   lines then render as markdown, which is why Sources show as literal text today.

**Line numbering needs a conversion.** A replacement's span counts lines from 1
over the whole served file and includes both ends. The parser's `LineSpan` is
half-open and is counted over the same string. So `first_line = span.start()`
and `last_line = span.end() - 1`, provided the presenter passes the raw body with
its frontmatter. The parser and the frontend split lines by the same rule,
including CRLF.

**The prototype's component is the spec.** `SourcesSection`, `SourceEntry` and
`UnreadLines` in `prototype-full/src/view-research-set.jsx:477-543`, with the CSS
at `prototype-full/src/app.css:2236-2292`, fix the layout and the labels. The
prototype's own parser behaves like the real one on the 6a fixture. The real
fixture's 6a finding already holds every case view 6a needs, and the 6b finding
(`None found.`) already exists. No new fixture documents are needed.

**Three conventions shape the design.** The work item does not spell them out:
1. **Wording:** the set member API spec says every label about content is
   finished wording that the owning context chooses. "Sources", "No sources
   found.", "unrecognised tier", the marks and the unread-lines notice should
   therefore come from `research-views`, not the frontend.
2. **Server-contract test:** this frontend test forces the `Showcase` presenter
   in `frontend_contract.rs` to serve a `sources` block.
3. **Baselines:** each view has a light and a dark PNG.

## Detailed Findings

### 1. The reference design (definitive)

**Renderings** (`prototype-full/src/view-research-renderings.jsx:35-39`):

| View | Member | What it shows |
|---|---|---|
| 6a | `llm-agent-planning`, `findings/01-how-do-llm-agents-decompose-and-plan-multi-step-tasks-web.md` | All three tiers, retracted, withdrawn, an `also` of two tiers, two metadata keys, no venue, a rejected `tier-4`, and the collapsed notice for two unread lines |
| 6b | `findings/06-which-hardware-trains-agent-models-fastest-web.md` | "No sources found." |
| 6c | the 6a member, frozen with `sourcesOpen: true` | The notice expanded |

**Labels** (`view-research-set.jsx:113-116`, and the label table at
`view-research-renderings.jsx:81-87`):
- `sourcesEmpty: "No sources found."`
- `rejectedTier: "unrecognised tier"`
- `unread(n)`: "1 line in this section could not be read", or "N lines in this
  section could not be read"
- tier elements `tier-1`, `tier-2`, `tier-3`
- marks `retracted`, `withdrawn`, `also tier-N`

**Component structure** (`view-research-set.jsx:477-543`):
- **The section.** `<section className="ac-sources" aria-label="Sources">` holds
  `<h2 className="ac-md-h2">Sources</h2>`, then three parts:
  - a `<ul className="ac-sources__list">` of entries, when there are entries;
  - a `<p className="ac-sources__empty">`, when
    `entries.length === 0 && (state === "declared-empty" || unread.length === 0)`;
  - `UnreadLines`.

  This empty-state rule is the work item's state table exactly. An `absent`
  section renders `null`.
- **An entry.** `<li className="ac-source">` holds:
  - the title link `<a className="ac-link ac-source__title" target="_blank" rel="noopener noreferrer">`;
  - a `div.ac-source__line`, which holds:
    - either the tier elements or the rejected-tier element (both described below);
    - an optional `span.ac-source__venue`;
  - an optional `<dl className="ac-source__meta">`, whose rows are
    `<div className="ac-source__meta-row"><dt>key</dt><dd>value</dd></div>`.
- **The tier elements.** These are:
  - `span.ac-tier.ac-tier--{1|2|3}`, whose `title` is a tier meaning (see below);
  - `span.ac-smark--retracted`, when the source is retracted;
  - `span.ac-smark--withdrawn`, when it is withdrawn;
  - one `span.ac-smark--also` reading `also tier-N` for each `also` tier.

  The tier meanings are:
  - `tier-1`: "authoritative primary";
  - `tier-2`: "reputable secondary";
  - `tier-3`: "unvetted".
- **The rejected tier.** A `span.ac-tier-rejected` takes the place of the tier
  elements. It holds `__label` (the label "unrecognised tier") and `__text` (the
  tier text as written).
- **The unread lines.** `UnreadLines` is a native
  `<details className="ac-sources__unread" open={defaultOpen}>`. Its parts are:
  - a `<summary>` holding `Icon chevron-right size 12` and the notice text;
  - a `<pre className="ac-sources__lines">` with one span per line.
- **The placement.** `RsetBody` (`view-research-set.jsx:562-583`) renders the
  markdown before the section, then `<SourcesSection>`, then the markdown after
  it, in the same `.ac-md` container. Report, synthesis, level-note and finding
  bodies all go through this path, not findings alone.

**Styling** (`app.css:2236-2292`):
- **The list.** It has a 1px border, a 6px radius and the card background. Each
  entry has 11px/14px padding, a soft top border between entries, and 13.5px
  text.
- **The title** is weight 500.
- **The entry's line** is a flex row with wrap and a 6px gap.
- **The venue** is 12.5px muted text with a strong left border and 8px left
  padding.
- **The metadata** is a mono 11px grid with columns `auto 1fr`, on the sunken
  background, with a soft border and a 4px radius. `dt` is muted. `dd` uses
  `word-break: break-all`.
- **The tiers** (`.ac-tier`) are mono 10.5px, weight 500, with 2px/8px padding
  and a 4px radius, and a 6px dot `::before`:
  - `--1` is the accent colour on accent-faint, with a filled dot;
  - `--2` is ink on the sunken background, with a ring dot;
  - `--3` is muted on a transparent background at weight 400, with the dot at
    40% opacity.
- **The marks.** `.ac-smark` uses the same metrics. Retracted and withdrawn
  marks are `--rs-red` text on `-bg`, with a `-bd` border, at weight 500. An
  `also` mark is muted and transparent.
- **The rejected tier.** A split pill with an amber border. Its label is
  `--rs-amber` on `-bg`, and its text is ink at weight 500.
- **The empty state.** A dashed border with a 6px radius, on the sunken
  background, in muted 13px text.
- **The notice.**
  - The `summary` is flex, 8px/12px padding, 12.5px and muted, with the marker
    hidden. On hover it gets the hover background. `:focus-visible` shows a 2px
    accent outline.
  - The chevron turns 90° when the notice is open. Under reduced motion it does
    not animate.
  - The `pre` is mono 11.5px with `white-space: pre`, `overflow-x: auto` and a
    sunken background.

**Tokens.** The prototype's `--rs-red*` and `--rs-amber*` (`app.css:2022-2032`)
correspond to the app's existing `--ac-mark-red*` and `--ac-mark-amber*`
(`cli/visualiser/frontend/src/styles/global.css` 172-177, 454-459, 541-546;
`styles/tokens.ts` 118-126, 207-215). The design-gap analysis
(`meta/research/design-gaps/2026-12-11-current-app-vs-claude-design-prototype.md:73-84,262-271`)
records the same mapping.

**The tier look matches the existing mark vocabulary.** The three tier looks are
tone plus pip combinations the set page already renders through `Mark`:
- tier-1 is accent with a filled pip;
- tier-2 is neutral (or strong) with a hollow pip;
- tier-3 is quiet with a faded pip.

See `routes/library/set-page/Mark.module.css`, which has the `quiet` look at :35
and the `hollow`/`faded` pips at :93 and :97. The `tag` shape is "the tier-pill
family with 4px corners" (PP-1001 DL102). The tiers can therefore probably be
served as `PageMark`s with no new tokens. Confirm this against the export
visually.

### 2. The Sources parser (`cli/research`)

**API** (`src/topic/sources_section.rs`):
- `SourcesSection` (21-34): `Absent`, `DeclaredEmpty { span, unread }`, or
  `Present { span, entries, unread }`.
  - `Present` may hold no entries: a bare heading is `Present` with no entries
    and no unread lines.
  - The accessors are `entries()`, `unread()` and `span() -> Option<LineSpan>`
    (53-75).
- `CitedSource { title, url, tier: TierReading, venue: Option<String>, metadata: Vec<MetadataPair> }`
  (191-198).
- `MetadataPair { key, value }` (254-258). Pairs keep their written order, and a
  repeated key is kept.
- `TierReading::{Parsed(TierText), Rejected(String)}` (286-302).
  - `Rejected` holds the tier segment as written.
  - A missing tier puts the venue text into `Rejected`, with `venue: None`.
- `TierText` (`sources_section/tier_text.rs:13-119`) has `base() -> Tier`,
  `retracted()`, `withdrawn()` and `also() -> &[Tier]`.
  - `Display` gives the canonical tier text.
- `Tier` (`src/sources/record.rs:9-33`) is `One`, `Two` or `Three`. `Display`
  gives `tier-1`, `tier-2` or `tier-3`.
- `UnreadLine { line, text }` (304-308). The text is exact, with leading
  whitespace kept and one trailing `\r` stripped.
- `LineSpan` (310-336) runs from `start` (the heading line) to `end`, which is
  exclusive.
  - A bare heading's span is `(n, n+1)`.
  - At end of file, `end` is the line count plus one.
  - Trailing blank lines up to the next `## ` heading are inside the span.
  - `split(body)` exists, but a block replacement does not need it.

**Serialisation.** Nothing in the crate derives serde, and the crate has no serde
dependency. ADR-0081 forbids putting domain types on the wire, so they must be
mapped into `corpus::set::page` types.

**Grammar:**
- **Heading.** The first line exactly `## Sources` opens the section. It closes
  at the next line starting `# ` or `## `. `### Notes` stays inside the section
  as an unread line.
- **Line classification.** A blank line is skipped. A line exactly `None found.`
  declares the section empty. Any other line is tried in this order:
  1. an entry, `- [T](url) — tier[ — venue]`, separated by an em dash with a
     space either side;
  2. a metadata line, exactly two spaces, then `- `, then `key: value`, with the
     key matching `[a-z][a-z0-9_]*`;
  3. otherwise the line is unread.
- **Attaching metadata.** A metadata line attaches only to the entry just above
  it. Blank lines between them are allowed. Once an unread line or a
  `None found.` intervenes, later metadata lines are unread.
- **The section's state.**
  - With no entries and a `None found.` line, the section is `DeclaredEmpty`.
    Its unread lines are still collected.
  - Otherwise it is `Present`. Entries win over a `None found.` line.
- The work item writes the metadata lines as `doi: …`. That is shorthand: a line
  must read `  - doi: …` to parse, as the fixture does.

**Tests.** The parser's tests are `cli/research/tests/sources_section.rs` and
`tier_text.rs`. The crate's public API is pinned in
`cli/research/tests/fixtures/public-api.txt`.

### 3. The set page document model (`cli/corpus/src/set/page.rs`)

- **The port.** `SetPresenter { bodies_needed(&SetSnapshot) -> Vec<String>, present(&SetSnapshot, &Bodies) -> SetPageDocument }`
  (10-28).
  - `Bodies::body(path) -> Option<&BodyRead>` (53-79). `None` means the
    presenter did not ask for that path. Otherwise it is
    `BodyRead::{Read(String), Unreadable}`.
- **The member types.**
  - `MemberPresentation { path, title, marks, notes, body: MemberBody }`
    (220-227).
  - `MemberBody { replacements, unreadable }` (229-233).
  - `Replacement { first_line, last_line, block }` (235-243). The span is
    inclusive and counted from 1. Replacements must be ordered and must not
    overlap, but nothing validates this.
- **The block vocabulary.** `pub enum Block { Checklist(Checklist) }` (245-248).
  A `Sources(Sources)` variant plus plain structs is the deliberate widening that
  ADR-0081 calls for.
- **The shared types.** `Mark` (271-291), `Tone`, `Pip` and friends (293-400),
  and `Text`/`Span::{Plain, Code, Link}` (402-423). `Link` is a member link; it
  cannot carry an external URL.
- **Public API.** The crate's public API is pinned in
  `cli/corpus/tests/fixtures/public-api.txt`, which already lists `Block`,
  `Replacement` and the checklist types. A new variant changes this snapshot.
- **No serde.** This is decision D69/D91 of PP-1002.

### 4. The topic-research presenter (`cli/research-views`)

- **Dependencies.** `Cargo.toml:17-20` already lists `corpus`, `research`,
  `research-declarations` and `unicode-text`.
- **`TopicPresenter` (`src/topic_presenter.rs`).**
  - `bodies_needed` (27-33) returns only `OutlineText::path_to_read(&recognitions)`,
    the recognised `outline.md`.
  - `present` (35-49) passes the outline body to
    `TopicReading::of(…, outline, …)` and then to `topic_page`.
  - PP-1002's D81 has `bodies_needed` and `present` share a private `judged()`
    helper, so the two cannot disagree.
  - For Sources, `bodies_needed` must name every topic-research document that
    could hold Sources: the manifest, the brief, the outline, the findings, the
    level notes, the synthesis and the reports. `present` must then hand those
    bodies to the page builder.
- **`Page::body_of` (`src/topic_page.rs:442-467`).**
  - It gives the outline a checklist replacement (469-489), or an unreadable
    notice when the outline could not be read. Every other member gets
    `MemberBody::default()`.
  - It is the place to add a Sources replacement for each member.
  - Replacements must stay ordered by `first_line`. On the outline, a Sources
    section, if there is one, comes after the rounds.
- **The checklist's span.** `checklist()` maps `reading.round_lines`, an
  inclusive range from `research::topic::outline::Outline::parse` (lines counted
  with `str::lines()`), straight to `first_line` and `last_line`. PP-1002's D64
  is the precedent for this. For Sources the mapping is
  `first_line = span.start()`, `last_line = span.end() - 1`.
- **Level notes are members.** `level_note` (`topic_page.rs:339-366`) produces
  `Entry::link(&note.path)`, so a level note opens at its own URL and its body is
  composed like any other. The level-note fixtures carry `## Sources`; see
  `…/findings/01-…-web.levels/1.md:20`.
- **Guards in `research-views`.**
  - `tests/presents_without_rules.rs:168-193` bans layout literals such as
    `## …` and `.md` in production source. Heading detection must therefore stay
    in `research`, and this holds already. Any label must live in `wording.rs`.
  - `tests/wording.rs:416` (`every_label_reads_as_the_export_words_it`) checks
    each label against `tests/fixtures/labels.tsv`. Every new label needs a row
    there, copied from the export.
  - The cargo-pup rule `research_views_reads_no_world` (`cli/pup.ron:437-463`)
    allows `research`, `corpus` and std only.
    - It needs one `use` per item, because a grouped import resolves to an empty
      module name.
- **Tests that change.** Each of these needs updating:
  - `tests/topic_page.rs:636` destructures `|Block::Checklist(checklist)|` as an
    irrefutable pattern. It stops compiling once `Block` gains a variant.
  - `tests/topic_presenter.rs:77-85`
    (`the_presenter_asks_for_the_recognised_outline_only`) asserts
    `bodies_needed == ["outline.md"]`.
  - `tests/topic_presenter.rs:103-128`
    (`no_member_body_appears_in_the_topic_page`) appends `MARKER-MEMBER-n` to the
    end of every body that is not the outline, and asserts that the document's
    `Debug` output holds no marker.
    - When a body's Sources section runs to the end of the file, the marker
      becomes an unread line and appears in the document.
    - The test needs narrowing to text outside the Sources span. The rule that
      the document carries no prose from a body still holds.
- **Test support.** `tests/support/mod.rs` provides `document`, `snapshot`,
  `bodies_of`, `reading_with`, `page_of` and `member`. `tests/support/lap.rs`
  holds the `llm-agent-planning` fixture.

### 5. The wire (`cli/visualiser/server`)

- **Reading bodies.** `src/api/set_views.rs` handles this.
  - `bodies_of` (40-66) reads only paths that are documents of the set.
  - `body_at` (68-97) passes the raw bytes through as a `String`, with no
    newline normalisation, and records an etag for each body it reads.
  - Each member body's `etag` is attached in `set_page_wire.rs`, in
    `MemberPresentation::of` (276-290).
  - Once `bodies_needed` widens, every member that has Sources gets an etag
    automatically.
- **Serialising.** `src/api/set_page_wire.rs` handles this.
  - The block enum is
    `#[serde(tag = "kind", rename_all = "lowercase")] enum Block { Checklist(Checklist) }`
    (101-105).
  - The `From<page::Block>` conversion is an exhaustive match (302-310), so a
    new variant does not compile until it is mapped.
  - Every key is always present, with `None` written as `null`.
  - The unit test `a_member_body_writes_its_checklist_replacement` (692-779) and
    `SPEC_EXAMPLE` (441-489) pin the JSON. A Sources twin of each is needed.
- **End-to-end test** (`tests/api_topic_page.rs:511-562`).
  `the_checklist_replaces_the_lines_api_docs_serves` fetches `/api/docs`, checks
  the lines at `firstLine` and `lastLine`, and checks that the etags agree.
  - It is the pattern for the criterion that the served body holds every line of
    the Sources span.
  - It is also the pattern for the CRLF criterion. Nothing yet tests CRLF at the
    presenter, wire or API level.
- **Contract fixture** (`tests/frontend_contract.rs`). This test generates
  `frontend/src/api/testing/server-contract.json`.
  - Its `Showcase` presenter (215-340) emits every element, and holds one
    checklist replacement at 309-331. It must gain a `sources` block.
  - Refresh the fixture with `ACCELERATOR_REFRESH_FRONTEND_CONTRACT=1` (line 26).
- **ADR-0081 fence.** Two tests in
  `cli/corpus-adapters/tests/doc_type_declarations_are_single_source.rs` enforce
  it:
  - `visualiser_server_names_no_set_owning_context` (214-236);
  - `visualiser_server_depends_on_no_set_owning_context` (313-350).

  Two cargo-pup rules back them up: `views_assembles_only` (`cli/pup.ron:181-198`)
  and `research_views_reads_no_world`. The block must therefore be modelled
  entirely in `corpus`.

### 6. Frontend (`cli/visualiser/frontend/src`)

- **Types** (`api/types.ts:289-336`).
  - `PageMemberBody { replacements, unreadable, etag }`.
  - `PageReplacement { firstLine, lastLine, block }`.
  - `PAGE_BLOCK_KINDS = ["checklist"] as const` (314).
  - `PageBlock` is the open union
    `PageChecklistBlock | ({kind: string} & Record<string, unknown>)`.
  - `PageMark { tone, pip, text, detail, href }`.
  - The tones are listed in `PAGE_TONES`: neutral, quiet, strong, accent, green,
    amber, red, stage-1 to stage-5.
  - The pips are listed in `PAGE_PIPS`: filled, hollow, faded.
- **Composing the body** (`routes/library/set-page/member-body.ts`).
  - `BodyPart` (9-11) is the closed union `markdown | checklist`.
  - `appliedReplacementOf` (50-63) drops a replacement whose block is not a
    checklist, and one whose `lastLine` is past the line count.
  - `partsOf` (65-78) assumes replacements arrive ordered.
  - Frontmatter is stripped from the leading part only.
  - Reference-style link definitions are copied into every markdown part
    (91-115).
  - Etag agreement gates whether any replacement applies (35-40).
  - Tests that exercise the unknown-kind fallback use `{kind: "timeline"}`, not
    `sources`: `member-body.test.ts:190-199` and `SetPage.test.tsx:542-560`.
- **Rendering** (`MemberBody.tsx:67-105`).
  - Blocks are dispatched by a two-way ternary,
    `part.kind === "checklist" ? <ChecklistBlock/> : <MarkdownRenderer/>`. It
    must become a switch.
  - Parts are siblings inside `div.markdown`.
- **The checklist block as precedent** (`ChecklistBlock.tsx`).
  - It renders its own `<h2>` per group, inside a
    `<section aria-labelledby>`.
  - It copies MarkdownRenderer's h2 look in `ChecklistBlock.module.css:15-21`.
    That copy is needed because MarkdownRenderer's classes are module-scoped
    (`MarkdownRenderer.module.css:11-16`).
  - Chips are `Mark`s with `shape="tag"`.
  - Sources should follow the same pattern. The replaced span includes the
    `## Sources` line, so the block must render its own heading.
- **Marks** (`Mark.tsx`, with `markLookOf` in `tolerance.ts:43-51`).
  - Each look is selected by `data-look`, `data-shape` and `data-pip`.
  - The tokens are `--ac-mark-{green,amber,red}{,-bg,-bd}`.
  - A mark's `href` is a member link only.
- **Disclosures.** No `<details>` or `<summary>` exists anywhere in `src`, so
  the notice is the first.
  - `Icon` has `chevron-right` (`components/Icon/Icon.tsx:59-63`).
- **Guard tests to extend.**
  - `api/testing/server-contract.test.ts`:
    - It has key-set maps for each shape (172-192).
    - Its walker casts every block to `PageChecklistBlock` and iterates
      `groups` (316-330). It must branch on `kind`.
    - At 463-467, the block kinds served must equal `PAGE_BLOCK_KINDS`. Adding
      `"sources"` and serving one in `Showcase` therefore go together.
  - `styles/migration.test.ts`:
    - It forbids any hex, px, font-size or radius literal that is not in
      `EXCEPTIONS`, and the declared counts must match.
    - Every `var(--…)` must resolve against `tokens.ts`.
    - `color-mix` is allowed only in the locked forms.
    - The ratchet `AC5_FLOOR = 1852` must be raised to the new count.
    - `LOCAL_CUSTOM_PROPS` is the list of permitted file-local custom properties.
- **Boundary guard (PP-1001 D7/DL34).** Modules under `routes/library/set-page/`
  must not hard-code any status or label text that appears in the contract
  fixture's `topicPage`. Labels the presenter serves therefore cannot be written
  into the component.
- **Test helpers.**
  - `test/set-page.tsx` provides `renderInSet`, `memberHref`, `TOPIC_PAGE`,
    `serveBodies` and `renderAppAt`.
  - `member-body.test.ts` provides `numberedLines`, `replacing` and `bodyOf`.
  - `ChecklistBlock.test.tsx` builds blocks inline.

### 7. Wording ownership

The set member API spec (`meta/specs/2026-11-24-set-member-api.md:309-316`)
states that every label about the set's content is finished wording, chosen by
the owning context, and that the frontend composes no such label. The
renderer's own chrome is listed exhaustively:
- the removed state and the deletion toast;
- the not-found state;
- the link back to the set;
- a checklist item's ticked and unticked text.

The work item says the frontend renders "No sources found." and the notice
text. Read against the spec, those strings, along with "Sources",
"unrecognised tier", "retracted", "withdrawn", `also tier-N` and the tier
names, belong in `research-views/src/wording.rs` and `labels.tsv`, and the block
serves them. That also satisfies the work item's requirement that the frontend
"reads the payload alone and names no doc type".

### 8. Fixtures and visual regression

- **The fixture's 6a finding** is
  `cli/visualiser/server/tests/fixtures/meta/research/topics/llm-agent-planning/findings/01-how-do-llm-agents-decompose-and-plan-multi-step-tasks-web.md:28-40`.
  It matches the prototype's data. Under the real parser it yields these
  entries:
  1. tier-1 with venue, and metadata `doi` then `published`;
  2. tier-2 with venue;
  3. tier-3, retracted;
  4. tier-2, withdrawn;
  5. tier-3, also tier-2 and tier-1;
  6. tier-2 with no venue;
  7. the rejected `tier-4`.

  Its two unread lines are `See also the framework docs.` and `### Notes`. That
  is everything view 6a needs.
- **The fixture's 6b finding** is
  `…/llm-agent-planning/findings/06-which-hardware-trains-agent-models-fastest-web.md:20-22`,
  whose Sources read `None found.`
- **The spec.** `cli/visualiser/frontend/tests/visual-regression/set-page.spec.ts`
  is driven by its `VIEWS` table (28-98).
  - View 6a carries `masks: (page) => [sourcesOnwards(page)]` (66-72, helper at
    107-110). PP-1000 removes it.
  - It adds two views:
    - 6b, `none-found`, for member `findings/06-…-web.md`;
    - 6c, `unread-lines-expanded`, for the 6a member, with an `arrange` that
      clicks the notice's summary.
  - The test's try/finally restores the on-disk file whenever `arrange` is
    defined (145-148, 164-171), because view 8a deletes a file. Give the
    restore its own flag, or accept a harmless rewrite for 6c.
- **Baselines.** Each view is captured in light and dark, at 1440×900, with
  `maxDiffPixelRatio` 0.05. They are stored as
  `__screenshots__/set-page.spec.ts-snapshots/<view>-<theme>-visual-regression.png`.
- **Tasks.** Compare with `mise run test:e2e:visualiser:docker`, and update with
  `mise run test:e2e:visualiser:docker:update` (`mise.toml:579,587`).
  `--filter` is a Playwright grep.
- **Other views may change.** The synthesis and the report fixtures in the
  `llm-agent-planning*` sets have Sources sections. Views 4a, 4b, 4c and 5 open
  a synthesis or a report, so their baselines may differ wherever Sources fall
  inside the 900px viewport. The spec takes viewport shots, not full-page ones.
  Run the docker lane to find out, and re-baseline the views that differ.
- **An e2e test that must be rewritten.** `cli/visualiser/frontend/e2e/set-page.spec.ts:453-466`,
  "renders a member's Sources as a literal markdown list", asserts
  `Planning survey — tier-2 — blog.example`. It becomes the structured-rendering
  test. A separate check, against another doc type, keeps the markdown-list
  criterion.
- **Style probes.** `tests/resolved-styles/set-page-resolved-styles.spec.ts`
  measures computed styles on `DECOMPOSITION_WEB`. It is the place for tier and
  notice style checks.

## Code References

- `cli/research/src/topic/sources_section.rs:21-75` — `SourcesSection` and its accessors.
- `cli/research/src/topic/sources_section.rs:191-336` — `CitedSource`, `MetadataPair`, `TierReading`, `UnreadLine`, `LineSpan`.
- `cli/research/src/topic/sources_section/tier_text.rs:13-119` — `TierText`.
- `cli/research/src/sources/record.rs:9-33` — `Tier` and its `Display`.
- `cli/corpus/src/set/page.rs:235-269` — `Replacement`, `Block`, and the checklist types.
- `cli/research-views/src/topic_presenter.rs:27-49` — `bodies_needed` and `present`.
- `cli/research-views/src/topic_page.rs:442-489` — `body_of` and `checklist`.
- `cli/research-views/src/wording.rs` and `tests/fixtures/labels.tsv` — the labels.
- `cli/research-views/tests/topic_presenter.rs:77-128` — `bodies_needed` and the no-member-body tests.
- `cli/research-views/tests/topic_page.rs:618-649` — the checklist span test and the irrefutable pattern.
- `cli/visualiser/server/src/api/set_page_wire.rs:101-105,302-340,441-489,692-779` — the wire block, its conversion, `SPEC_EXAMPLE` and the unit test.
- `cli/visualiser/server/src/api/set_views.rs:19-97` — reading bodies and etags.
- `cli/visualiser/server/tests/api_topic_page.rs:511-562` — the served-lines test pattern.
- `cli/visualiser/server/tests/frontend_contract.rs:215-340` — the `Showcase` presenter.
- `cli/corpus-adapters/tests/doc_type_declarations_are_single_source.rs:214-350` — the ADR-0081 fence.
- `cli/visualiser/frontend/src/api/types.ts:289-336` — the page types and `PAGE_BLOCK_KINDS`.
- `cli/visualiser/frontend/src/routes/library/set-page/member-body.ts:9-78` — `BodyPart` and composition.
- `cli/visualiser/frontend/src/routes/library/set-page/MemberBody.tsx:67-105` — block dispatch.
- `cli/visualiser/frontend/src/routes/library/set-page/ChecklistBlock.tsx` and `.module.css:15-21` — the precedent block and its heading style.
- `cli/visualiser/frontend/src/routes/library/set-page/Mark.tsx` and `Mark.module.css` — mark looks and pips.
- `cli/visualiser/frontend/src/api/testing/server-contract.test.ts:172-192,316-330,463-467` — contract guards.
- `cli/visualiser/frontend/src/styles/migration.test.ts` — style gates.
- `cli/visualiser/frontend/tests/visual-regression/set-page.spec.ts:28-174` — the visual views, the mask and `arrange`.
- `cli/visualiser/frontend/e2e/set-page.spec.ts:453-466` — the literal-Sources e2e test to rewrite.
- `meta/prototypes/2026-12-10-224350-claude-design-prototype/prototype-full/src/view-research-set.jsx:113-116,477-583` — the design component and labels.
- `meta/prototypes/2026-12-10-224350-claude-design-prototype/prototype-full/src/app.css:2236-2292` — the design CSS.
- `meta/prototypes/2026-12-10-224350-claude-design-prototype/prototype-full/src/view-research-renderings.jsx:35-39,81-87` — views 6a, 6b and 6c, and the label table.

## Architecture Insights

- **The presenter decides and the renderer stays generic** (ADR-0081). The
  frontend never learns which doc type has Sources. A `sources` block in a
  member's replacements is the only opt-in, which satisfies the work item's
  requirement that no view names a doc type.
- **Lines are named, not carried.** The document holds no body prose. A
  replacement names the lines to replace, and the frontend fetches the body from
  `/api/docs`. The structured entries are the exception: their fields come from
  the body, which the no-member-body test must be narrowed to allow.
- **The vocabulary only widens, and does so on purpose.** A new block kind
  touches four places together: `corpus::set::page`, `set_page_wire.rs`,
  `types.ts` (`PAGE_BLOCK_KINDS`) and the spec. Several gates enforce this:
  - the exhaustive `From` match;
  - the public-api snapshots;
  - the rule that the served kinds equal `PAGE_BLOCK_KINDS`;
  - the key-set maps.
- **Rules live in `research`, wording in `research-views`.** `research-views`
  only maps the parser's types to page types and words them.
- **The tolerance fallback still applies.** An unknown block renders as its
  lines. The frontend's `appliedReplacementOf` is where `sources` becomes a
  known kind.

## Historical Context

- `meta/plans/2026-12-17-PP-1001-topic-research-set-page.md` — the set page.
  - Sources, their tier tokens, and views 6b and 6c were deferred to PP-1000.
  - DL108 is the 6a mask.
  - Phase 10 accepted "report sources unstyled".
  - Phase 7 (DL60-DL68) built the member-body composition.
  - D7/DL34 is the boundary guard.
  - Acceptance was against export commit `76103a7692d7`.
- `meta/plans/2026-12-12-PP-1002-topic-view-for-topic-research-sets.md` — the
  presenter, which sets these precedents:
  - the port;
  - the `kind`-tagged wire;
  - `Showcase`;
  - the `presents_without_rules` and `labels.tsv` tripwires;
  - D64 (inclusive ranges);
  - D81 (`bodies_needed` and `judged()`).
- `meta/plans/2026-11-24-PP-995-sources-parser-in-the-research-crate.md` — the
  parser's API, its half-open `LineSpan`, and its CRLF rule.
- `meta/decisions/ADR-0081-a-sets-owning-context-presents-it-as-a-set-page-document.md`
  — the fence, deliberate widening, and keeping the domain model off the wire.
- `meta/decisions/ADR-0026` (CSS tokens) — locked `color-mix` forms, and
  exceptions for off-scale literals.
- `meta/specs/2026-11-24-set-member-api.md` — the set member API spec. Three
  parts of it matter here:
  - lines 157-161 are a stale "Extension points" passage. It proposes an
    optional `sources` field on a document object, which contradicts the block
    decision, and needs replacing;
  - line 286 lists the `checklist` block only;
  - lines 309-316 are the Wording convention.
- `meta/work/PP-999-reference-design-for-the-topic-research-set-page.md` —
  approved on 2026-12-11. The export is at commit `76103a7692d7`, and PP-1000 was
  approved against `0fb0a0deb896`. View 6 is split: the finding and its level
  notes belong to PP-1001, and its Sources to PP-1000.
- `meta/research/design-gaps/2026-12-11-current-app-vs-claude-design-prototype.md:73-84,262-271`
  — the tier and mark tokens, and the component's behaviour.

## Related Research

- `meta/research/codebase/2026-12-17-PP-1001-topic-research-set-page.md`
- `meta/research/codebase/2026-12-12-PP-1002-derived-set-response-for-topic-research.md`
- `meta/research/codebase/2026-11-24-PP-995-sources-parser-in-the-research-crate.md`
- `meta/research/codebase/2026-11-24-PP-994-generic-set-model-indexing-and-api.md`
- `meta/research/codebase/2026-12-16-PP-998-set-member-routes-and-view.md`
- `meta/research/codebase/2026-10-24-PP-936-structured-source-metadata.md`
- `meta/research/codebase/2026-10-28-PP-892-deterministic-rule-for-citing-a-source-once.md`

## Open Questions

1. **The block's wire shape.** The work item's response criterion asks for
   "base `tier-3`, retracted true, withdrawn false, `also` tiers…, each as its
   own field". The Wording convention says the frontend composes no labels, so
   it may not compose "also tier-2" or "retracted" itself. One shape satisfies
   both: give each entry
   `tier: { base: Mark, retracted: Mark|null, withdrawn: Mark|null, also: Mark[] } | { rejected: { label, text } }`.
   - Each element is then its own field.
   - A present `retracted` mark means retracted.
   - The tiers map to existing tone and pip pairs: accent/filled, neutral/hollow,
     quiet/faded.
   - Retracted and withdrawn take `red`, `also` takes `quiet`, and the rejected
     label is `amber`.

   The alternative is plain booleans plus served label strings. The plan needs
   to pick one.
2. **Labels served or chrome.** The research recommends serving them from
   `wording.rs` and `labels.tsv`, as above. The work item implies the frontend
   words them. It needs the author's confirmation.
3. **The external title link.** `Span::Link` and `Mark.href` are member links
   only, so the block needs a `url` field.
   - The bodies are untrusted: compare the `untrustedTopicPage` fixture. The
     renderer must refuse unsafe schemes such as `javascript:`. Decide whether
     that happens in `research`, `research-views` or the frontend.
   - The design opens titles in a new tab, with `rel="noopener noreferrer"`.
4. **The tier hover title.** The design gives each tier element a `title`:
   "authoritative primary", "reputable secondary", "unvetted". The work item
   says nothing about it. If it is kept, it is served wording, for example as
   the mark's `detail`. Note, though, that `detail` renders a visible split
   segment today.
5. **Which documents' bodies are read.** `bodies_needed` widens to every
   topic-research document. That costs a body read for each member, the
   manifest included, on every set page request. Decide whether the manifest,
   which is a set root that the page may never open, is in scope. The work item
   says the root manifest counts as a topic-research document.
6. **Re-baselining beyond 6a, 6b and 6c.** Views 4a, 4b, 4c and 5 open
   documents with Sources, and may differ. The work item counts three baselines;
   by the suite's convention each is two PNGs, light and dark.
7. **The stale spec passage** (`set-member-api.md:157-161`) must be replaced,
   and line 286 extended, in the same change.

## Decisions made during research

These were made without the author:
- **Baselines.** "Three baselines" is read as three views, each captured light
  and dark, following the suite's convention.
- **Fixtures.** The committed `llm-agent-planning` fixtures for views 6a and 6b
  serve as they are. No new fixture documents are needed.
- **Labels.** The recommendation to serve labels from `research-views` follows
  the set member API spec's Wording convention. It is recorded as a
  recommendation (Open Question 2), not a settled decision.
- **The no-member-body test.** It must be narrowed rather than removed. Its
  rationale still holds for prose outside the Sources span.
