---
type: "plan"
id: "2026-12-12-PP-1002-topic-view-for-topic-research-sets"
title: "Topic View for Topic-Research Sets Implementation Plan"
date: "2026-12-12T15:22:47+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "done"
work_item_id: "work-item:PP-1002"
parent: "work-item:PP-1002"
derived_from: ["codebase-research:2026-12-12-PP-1002-derived-set-response-for-topic-research"]
relates_to: ["work-item:PP-1001", "work-item:PP-1000", "work-item:PP-994"]
tags: ["research", "visualiser", "research-crate", "topic-research"]
revision: "42d0013cb34816222f18c5fbf4dbdf55ed92fd72"
repository: "accelerator"
last_updated: "2026-12-14T21:36:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Topic View for Topic-Research Sets Implementation Plan

## Overview

The `research` crate gains a **topic reading**: the research domain's reading
of a topic-research set. It holds:
- the outline's rounds and items;
- the focus areas with their findings;
- each pair's state;
- the unmatched findings;
- the unrecognised members, each with its reason;
- each finding's level notes, in lineage order, and its depth;
- the brief's and the outline's standing;
- the manifest's standing, with the stale and reopened marks;
- the member the set opens on.

`research::topic::reading::TopicReading::of` composes the reading from small public
rules, and is tested directly against domain states. It stays in Rust and
never goes on the wire.

What the visualiser serves is a **set page document**: a set page's layout
and presentation as data, modelled in `corpus::set::page`. Topic research
presents its `topic` view, the **topic page**, which PP-868's work items
call the *derived set response*, through `research-views`, an adapter of the
research context, whose `topic_page` turns the topic reading into a
document with the approved export's wording. The visualiser serves any
set's views at `GET /api/sets/{type}/{setId}/views/{name}`, links them from
`set.views`, and the frontend renders every document with one generic
renderer (PP-1001). The server names no research crate: a `views`
assembly, like the `declarations` assembly, hands it every context's
presenters.

One naming strategy holds for every document: a document is recognised
only at its exact name, with a lower-case `.md` extension. The reading
recognises every member by it. `conduct` and the `ask`/`report` gate take
the brief and the outline through the same recognition. They judge
findings, level notes and reports by the same exact-name entry rules.

This replaces the work item's `GET /api/sets/{type}/{setId}/derived`. That
URL hung a research concept off a generic corpus resource, and it would
have worked for one set type only. It also replaces this plan's first
design, a research context inside the server serving the topic reading as
JSON at `/api/research/topics/{setId}` (D1).

## Current State Analysis

- **The member listing.** `GET /api/sets/:type/:set_id`
  (`cli/visualiser/server/src/api/mod.rs:48`, `api/sets.rs:90-131`) serves
  the root and the members. Each comes with its parsed frontmatter,
  `frontmatterState` and `setRelativePath`, and no body. The index holds
  frontmatter as `serde_json::Value`, converted from
  `corpus::value::FrontmatterValue` (`cli/visualiser/server/src/frontmatter.rs:54`).
- **The set shape.** A literal slot matches its stem exactly and its
  extension in any case (`cli/corpus/src/set/shape.rs:110-155`).
- **The server is type-blind.** ADR-0078 and two source scans
  (`cli/corpus-adapters/tests/doc_type_declarations_are_single_source.rs:93-165`)
  forbid naming topic research in `cli/visualiser/server/src`.
  `cli/visualiser/server/tests/generic_set_model.rs:36-51` serves a
  test-declared `SetPage` type that has no view.
- **The `research` rules today:**
  - `NormalisedQuestion::of` (`cli/research/src/topic/question.rs:25`)
    folds text through the `UnicodeText` port. Its only real
    implementation is in `research-adapters`.
  - `Outline::parse` (`cli/research/src/topic/outline.rs:29-41`) keeps
    neither an item's round nor its tick. Item `line`s count from the start
    of the text it is given, and `conduct` ticks at them.
  - `outline::Pair` (`:14-19`) is the planner's pair, keyed on the raw
    question.
  - `SetStatus::named` and `Lineage`'s `Ord` fit as they are.
  - `Freshness::assess` (`cli/research/src/topic/counts.rs:156`) compares
    against the round derived from the findings.
  - `CountField::key` (`:109-118`) spells the four count keys.
  - `is_finding_entry` and `is_report_entry`
    (`cli/research/src/topic/layout/entry.rs:12-38`) accept a `.md`
    extension in any case.
- **`research-adapters` today:**
  - `stored_count` (`cli/research-adapters/src/topic.rs:325-361`) reads a
    quoted whole number as a count.
  - The brief and outline readings (`:132-140`) read `brief.md` and
    `outline.md` by path, whatever their `kind`. A missing or malformed
    brief, or one with no `source_profiles`, gives `[DEFAULT_PROFILE]`.
  - `read_plan` (`:298-315`) feeds both `conduct` and the consultation
    gate.
  - The planner's level-note grammar (`:162-176`, `:523-528`) matches only
    the trees a writer could have allocated.
- **`conduct`'s planning command.** `topic outstanding` (`run_outstanding`,
  `cli/research-cli/src/topic_command.rs:287-383`) prints the plan, with
  its `warnings`, as JSON on stdout.
  - Its halting errors carry an `E_TOPIC_RESEARCH_*` code (`:639-657`).
  - The skill stops on a non-zero exit, and relays `E_*` lines through its
    failure table (`skills/research/research-topic/SKILL.md:350-352`,
    `:711`).
  - The skill's **Halting failures** table (`:737-749`) is only for
    profile-withholding halts, and a structure test pins it to one row.
- **The consultation gate.** `Consultation::judge`
  (`cli/research/src/topic/consultation.rs:68-99`) applies three gates.
  `consultable` (`cli/research-cli/src/consultable_command.rs:69-139`)
  prints snake_case JSON with absolute paths, keyed by `gate`. Two
  consumers read it strictly:
  - **The skill** (`SKILL.md:150-152`, `:908-971`) holds one verbatim
    template per gate. `tests/unit/tasks/test_research_structure.py:2408-2416`
    counts three of them.
  - **The eval harness** (`tasks/eval/ask_and_report/`) matches each line
    against `formats.REFUSALS` one line at a time.
    `tests/unit/tasks/test_ask_and_report_corpus.py:486-510` pins its
    scenario families and their 119 sessions, and `tasks/README.md:894` and
    `mise.toml` repeat the total.
- **The document kind tokens** are spelled in `ConductTemplate::kind`
  (`cli/research/src/conduct/template.rs:20-25`) and in
  `evidence::LEVEL_NOTE_KIND` (`cli/research/src/topic/evidence.rs:17`).
  The skill's templates write `kind` on every document, and exact
  lower-case names.
- **`research` is pure.** It has no serde and no YAML
  (`cli/pup.ron:101-117`).
- **The shape is in `research-declarations`:**
  `research_declarations::topic::SET`. `cli/research/tests/topic_set_shape.rs`
  checks one direction only.
- **The frontend contract.** `server-contract.test.ts` pins the exact keys
  of `SetSummary`, and `api_sets.rs:113-121` asserts the exact set object.
- **The server is a composition root.** `cli/visualiser/server` holds its
  library and `main.rs` in one crate, with `role = "composition-root"`.
  The crate lint (`tasks/lint/crate_dependencies.py`) lets a composition
  root depend on any crate but another root. An adapter depends on its own
  context and platform contexts, never on a root. The declarations
  assembly depends only on platform domains and declarations crates.
- **Frontmatter on the index.** An entry holds its frontmatter as
  `serde_json::Value`, made by `fv_to_json`
  (`cli/visualiser/server/src/frontmatter.rs:54`). Converting it back to a
  `FrontmatterValue` is lossy in two ways: a non-finite float (`.inf`,
  `.nan`) has become `null`, and a mapping has lost its order, because
  `serde_json` runs without `preserve_order`. (2026-12-14, Phase 10:
  only the order is lost; the corpus parser reads `.inf`, `.nan` and
  `1e999` as text, so no non-finite float arises.) Duplicate keys cannot arise:
  serde-saphyr's default duplicate-key policy is an error, so such a
  document reads as malformed.
- **Chip tones.** The frontend's `ChipVariant`
  (`frontend/src/components/Chip/Chip.tsx`) holds generic tones and a
  five-step `lifecycle-*` ramp, named today by the research statuses.
- **The approved design export** lives under
  `meta/prototypes/2026-12-10-224350-claude-design-prototype/prototype-full/src/`:
  - the labels and their consumers are in `view-research-set.jsx`;
  - the label index is in `view-research-renderings.jsx`;
  - the set model is in `research-set-model.jsx`;
  - views 7 and 9 draw on `data-research-sets.jsx`;
  - the styles are in `app.css`.

  The topic page's labels, chosen in `research-views`, must equal the
  export's.

## Desired End State

- **Set views.** `GET /api/sets/{type}/{setId}/views/{name}` returns a set
  page document, with no member body, derived per request. Topic
  research's view is `topic`. A set type presents at most one view, and the
  set page renders it.
- **The link.** `GET /api/sets/{type}/{setId}` carries `set.views`.
- **Where the rules live.** Every rule lives in `research`.
  `research-views` turns the topic reading into a document, and chooses only
  wording and tone. The visualiser serves documents without knowing whose
  they are. `research-adapters` shares stored counts, the brief's
  profiles, the frontmatter keys, the entry rules and the choice of the
  brief and outline (`RoundDocuments`).
- **One naming strategy.** Every document name is judged at its exact
  name with a lower-case `.md` extension. The reading applies it to every
  member. `conduct` and the gate apply it to the brief and the outline
  through recognition, and to findings, level notes and reports through
  the entry rules.
- **`conduct` and the gate.** When the brief or the outline is present but
  unrecognised:
  - `conduct` warns about the brief;
  - `conduct` exits with `E_TOPIC_RESEARCH_OUTLINE_NOT_READ` on the
    outline, before any spawn or manifest edit;
  - the gate refuses at a `documents` gate.
- **Misnamed extensions.** When a finding, level note or report is named
  right apart from its extension's case, `conduct` exits with
  `E_TOPIC_RESEARCH_MISNAMED_EXTENSION`, naming each entry and its remedy,
  before any spawn.
- **`unicode-text`** holds the NFKC fold and the hidden-character test.
- **The model and the port.** `corpus::set::page` holds the set page
  document and the `SetPresenter` port.
- **The assembly.** The `views` crate, with the `views-assembly` role,
  assembles every context's presenters. Only composition roots depend on
  it.
- **The fence.** No source under `cli/visualiser/server/src` names a
  research or design crate, with no exemption.
- **The contract test.** `cli/research/tests/topic_set_shape.rs` checks the
  layout, the shape and recognition in both directions.
- **Documentation.** ADR-0081 and ADR-0082 hold as accepted. These all
  describe what was built:
  - the spec;
  - the export;
  - PP-1002 and PP-1001;
  - the skill and the eval harness;
  - the research CLI reference (`docs-site/src/content/docs/research.md`);
  - `tasks/README.md` and `mise.toml`'s `eval:ask-and-report`
    description;
  - the CHANGELOG.
- `mise run` exits 0.

### The topic reading

`TopicReading` is a Rust value, never serialised. Its conventions:
- **Absence.** A brief or outline with no member present at its name is
  `None`. The synthesis is `None` unless a member is recognised as it, so
  a `synthesis.md` without `kind` is `None`. A missing or unreadable round
  is `None`.
- **Standings.** The manifest is trusted, with its status, its reopened
  mark and its round count, or untrusted, with its fault and the status it
  recorded. The brief and the outline are recognised or unrecognised; an
  unrecognised one carries its reason and its remedy; a recognised outline
  may be unreadable.
- **Every fact the page shows.** The reading carries each fact the topic page
  shows, read through `research`'s rules: the set's title, each report's
  coverage, each level note's lineage, level, question and follow-ups, and
  each member's own title, date and status. The page reads nothing from
  the members itself.
- **Title.** The trusted manifest's `title`, or else the set's id.
- **Coverage.** `answered` and `partial` are themselves; any other value
  is unrecognised, keeping its text; absent or `null` is none.
- **Level.** A level note's stamped `level`, or else its lineage's level.
- **Staleness.** It is `None` exactly when the manifest is untrusted. A
  fresh document has no causes.
- **Paths.** Every path is set-relative.
- **Pairs.** A **pair** is a focus area with one of its profiles. Each
  item lists the pairs for its own profiles. The summary counts each pair
  once.
- **Counts.** The summary's round count counts the distinct round numbers.
  A cause's manifest round count is the manifest's stored `round_count`.
  The set's finding count counts every recognised finding once, matched
  or unmatched (D83).
- **The outline's presence.** The outline is present (recognised or
  not), not yet outlined (absent, with no recognised finding), or
  missing beside findings (absent, with some) (D84).
- **Rounds.** A leading group with no round appears only when items come
  before the first heading.
- **A focus-area index** is zero-based, valid within one reading.
- **Unmatched findings** carry a question and no unassigned mark.
- **Depth.** A finding with no `depth` has depth 1.
- **The member the set opens on** is the one `primary` names. When
  `primary` is absent or names no member, it is the member at `brief.md`,
  whatever its recognition, or the manifest when there is none. Under an
  untrusted manifest it is the member at `brief.md`, or none.
- **Orders:**
  - rounds and items as written;
  - an item's pairs in its profiles' written order;
  - focus areas by first appearance;
  - a focus area's rounds as distinct numbers, ascending;
  - findings and finding paths by round, then by path, with a missing or
    unreadable round last;
  - causes with "behind rounds" first;
  - unmatched findings, reports and unrecognised members by path;
  - level notes by lineage.

### The topic page

`topic_page` lays the topic reading out as the approved export does
(`view-research-set.jsx`), with the export's `RSET_LABELS` wording:

- **`header`**: the topic reading's title; the status as a `stage-1` to
  `stage-5` mark in lifecycle order, or the set-error mark under an
  untrusted manifest; the reopened mark (`strong`); and "N rounds · M
  findings", omitted under an untrusted manifest. N is the trusted
  manifest's `round_count`, and M is the topic reading's finding count,
  which counts every recognised finding, matched and unmatched (D83).
- **`banner`**: under an untrusted manifest, an `error` notice titled "Set
  manifest unreadable", its body by fault and recorded status, linking to
  `manifest.md`. Otherwise `null`.
- **`defaultMember`**: the topic reading's member the set opens on.
- **Wording only.** An unrecognised brief's or outline's note words its
  remedy, which the topic reading carries; the page decides none.
- **`sections`**, in order:
  - **Set**: the manifest; then one place each for the brief, the outline
    and the synthesis. A place holds the document's link entry, or a note
    entry (`href: null`) in its place, which the renderer draws as the
    export draws its empty states:
    - the brief: its link; an unrecognised brief's note; or, with no
      brief, the note "No brief.md", noting that only web is researched
      and that the brief must be named exactly `brief.md`;
    - the outline: its link; its link followed by an unreadable note; an
      unrecognised outline's note; when the topic reading says the outline
      is missing beside findings, the note "No outline.md", noting that
      every finding is unmatched; or, when it says the set is not yet
      outlined, the export's "No outline yet" (D84);
    - the synthesis: its link with its stale mark, or "No synthesis yet".

    A note entry for an empty state has the state's title as its `label`
    and its body as its `notes`. A note for a document has no `label`, and
    its path in a `code` span.
  - **Findings**: a group per focus area, tagged `Q1`, `Q2`…, headed by
    its question and subheaded by its rounds, or with a `null`
    subheading when it was asked in no round. A group with no finding has
    the export's "not yet researched" as its `empty`. A finding's entry
    has no `label`, and the tokens profile (`emphasis`), depth and round
    (`muted`), each omitted when absent; the unassigned mark, a `quiet`
    mark; and its level notes as `while-open` children. A level note's
    entry is tagged by its lineage, labelled by its question, or else its
    own title, or else its file name (D76), with a level token and its
    follow-ups as `details`, or the note "no follow-ups". With no recognised finding, the section holds no groups,
    even under an outline, and its `empty` is the export's "No findings
    yet".
  - **Unmatched findings**, when there are any: its note, and each
    finding labelled by its question, or with a `null` label when it has
    none, with the tokens and the level-note children a finding's entry
    has.
  - **Reports**: each labelled by its question, or by the report's title
    when it has none, as the export does, with its coverage mark (`green`
    answered, `amber` partial, `neutral` with its own text when
    unrecognised), its stale mark, and the reopened note. With no report,
    the section's `empty` is the export's "No reports yet".
- **Stale marks.** A stale document shows one stale mark, whose detail is
  its first cause, as the export and the spec's example do.
  - **Unrecognised documents**, when there are any: each entry's `path`,
    with its reason as a note.
- **`members`**, each as the export's member header shows it:
  - its `title`: the member's own frontmatter `title`, or else its file
    name, as the export titles an open member;
  - every recognised member, the manifest included, with its kind as a
    `neutral` mark; the manifest's is worded from research's
    `MANIFEST_KIND` (D75);
  - every member with a date, unrecognised members included, with the
    first ten characters of its `date` text as a `neutral` mark, with no
    conversion, and none when the date is not text;
  - under a trusted manifest, every member with its own `status`, as a
    mark worded with that status and toned as the export's status badge
    tones it: a set status with its capitalised label on its `stage-N`
    tone, any other status `neutral` with its own text (D70, D80);
  - the synthesis with its stale mark, and each report with its stale and
    coverage marks and, in a reopened set, the reopened note;
  - each unrecognised member, with the split `red` mark "unrecognised"
    and its reason;
  - a readable outline with items, with one replacement: the lines from
    the start of its first group (its first leading item, or else its
    first round heading) to its last round heading or item, whichever
    comes later, become a checklist of every group, the leading group
    with no heading and an empty round with no items. It is summarised
    as "N rounds · M outline items · R of P pairs researched". An item is
    tagged by its focus area, checked when ticked, with "also asked in
    round…", from the item's `other_rounds`, as its meta; the renderer
    words the ticked state. Its chips
    are its pairs, each its profile with its state word as the mark's
    `detail` (D78): `accent` with a `filled` pip when researched, linking
    to its first finding; `neutral` with a `hollow` pip when outstanding;
    `quiet` with a `faded` pip when skipped;
  - an unreadable outline, with its unreadable notice, which is `neutral`
    and has no title (D77).

### Key Discoveries:

- **Composition.** The catalogue is composed at `server.rs:82-85`.
  `api::mount` takes the state. `ApiError::NotFound` gives the JSON error
  body, and top-level bodies are named `*Response`.
- **The catalogue.** Its key lookups are named `from_*`.
  `DocTypeCatalogue::new` (`cli/corpus/src/doc_type/catalogue.rs:119-142`)
  refuses structural conflicts. `cli/corpus/src/doc_type.rs:53-71` pairs
  one stand-in declaration with two types.
- **Naming.** "View" names only the served set view. The server already
  has `doc_type_view::SetView`, so the port is `SetPresenter` and the
  document `SetPageDocument`. The research domain's value is the topic
  *reading*, and `corpus::set::Presentation::SetPage` keeps its name.
- **`FakeUnicode`** folds `？` and `Ａ`.
- **The two `UnicodeTables` delegates**, in `research-adapters` and
  `research-views`, are duplicated deliberately. A technical library may
  not implement a domain port, and an edge between the two adapters is not
  worth two one-line methods. Everything else they share, the stored-value
  translator and the member builder, lives once in `research` (D11).
- **Test helpers.** The visualiser's shared test helpers live in
  `tests/common/mod.rs` with `#[allow(dead_code)]`. `research-cli`'s live
  in `tests/topic_project/mod.rs`.
- **TSV fixtures** open with `#` lines, put the inputs first, and escape
  invisible characters with glyphs.
- **The eval harness's** conducted gate splits its refusal into a one-line
  headline, item lines and a closing line (`formats.py:34-50`).

## What We're NOT Doing

- **No frontend renderer.** PP-1001 builds the generic set page
  renderer.
- **No topic reading on the wire.** Only the set page document is served. A
  consumer of the structured facts would be a separately named view, with
  a deliberate decision to widen the port.
- **`RoundPlan::of` changes only to carry the unread documents.** The
  planner keeps:
  - its own skip rule, which covers uninstalled profiles too;
  - its own readers for the manifest's `status` and a finding's fields.
- **No reading of installed profiles.**
- **No validation of findings** in the reading.
- **No change to the planner's level-note grammar**, beyond the exact
  `.md` rule.
- **No change to the corpus set shape.** It still admits any extension
  case, and recognition decides.
- **No change to how the gate reads the manifest and synthesis.** The
  gate's freshness check reads `manifest.md` and `synthesis.md` by path,
  whatever their `kind`. So a `synthesis.md` without `kind` is null in the
  reading but still counted for freshness. This is a known divergence, left
  for a follow-up.
- **No change to `synthesise`'s freshness.** It has no freshness check; it
  re-stamps the counts. The skill tells it to cite only findings with a
  lower-case `.md` extension (Phase 8 §8).
- **No change to the skill's own reading of `outline.md`.** Its `conduct`
  precondition names `outline.md`, which macOS resolves for an
  `Outline.md`. `conduct` then stops with
  `E_TOPIC_RESEARCH_OUTLINE_NOT_READ`, naming the rename (D9).
- **No view for design inventories.**
- **No stable focus-area identifiers** (PP-997), and no new finding states
  (PP-923).
- **No caching.**
- **No change to `Freshness::assess`.**
- **No change to the planner's depth and level readers.** The planner
  reads a finding's `depth` only from an integer stamp, and rejects a
  level note whose stamped `level` disagrees with its lineage. The
  reading also takes a quoted whole number as a depth, and shows such a
  level note at its stamped level. These are known divergences, left for
  a follow-up.
- **No edits to PP-1001** beyond aligning the passages this plan changes.

## Implementation Approach

Test first, everywhere. Each phase ends green under `mise run`, and is
mergeable on its own:

- **Phase 1** puts the decisions and the labels on record.
- **Phases 2–3** build `unicode-text` and `research-views`, and fence
  the server.
- **Phase 4** closes the layout-to-shape contract.
- **Phases 5–7** grow the research rules.
- **Phase 8** moves `conduct` and the gate onto them. This is
  user-visible, and has its own CHANGELOG entry.
- **Phase 9** composes the reading, adds the set page document, and lays
  the reading out as the topic page.
- **Phase 10** serves every set's views.

Every pinned-surface change ends with `mise run public-api:update`. The
diff must hold additions only, which is checked by reading it. An added
line can still break a caller: a new variant of an exhaustive enum, or a
new field of a struct built by literal. Each such addition is listed in
the phase, with its match and construction sites updated.

The rules for the edges, as settled during planning and review:

1. **The brief's profiles.** `BriefProfiles::read` reads them from the
   recognised brief only. A brief that is missing, malformed or
   unrecognised, or that names no `source_profiles`, lists only `web`. An
   empty list lists none.
2. **Stored counts.** `StoredCount::read`:
   - a whole or quoted whole number is a count;
   - absent or `null` is missing;
   - anything else is unreadable.

   A missing or unreadable count reads as 0.
3. **Round groups.**
   - A leading group with no round appears only when it holds items.
   - Each `## Round N` heading starts a group, in written order.
   - A heading naming no number starts no group.
   - No other heading ends a group, so a checkbox under a later
     `## Notes` joins the last round, as the planner already reads it.
   - `x` and `X` tick.
4. **Recognition.** Each kind lives at an exact name with a lower-case
   `.md` extension:
   - the brief, outline and synthesis at `brief.md`, `outline.md` and
     `synthesis.md`;
   - a finding at `findings/<name>.md` with `is_finding_entry`;
   - a level note at `findings/<name>.levels/<lineage>.md`, where
     `<name>.md` is a finding entry and `<lineage>` parses;
   - a report at any visible `<name>.md` directly in `reports/`.
5. **Unrecognised reasons.** A member whose kind is a member kind, but
   which does not sit where that kind lives, is one of:
   - **`misplaced`**: it sits outside its kind's directory (the top level,
     `findings/` or `reports/`);
   - **`misnamed`**: it sits inside that directory, at a name, extension
     or depth its kind does not accept;
   - **`orphaned`**: it is a level note whose `<name>` is no recognised
     finding's file name without its extension.

   With `unparseable`, `not-member-kind` and `no-kind`, there are six
   reasons.
6. **Missing fields.** A finding with no `source_profile` belongs to its
   focus area, answers no pair, and is marked unassigned. A finding with no
   `question` is unmatched.
7. **The comparison table** is `cli/research/tests/fixtures/question-comparisons.tsv`.
8. **`set.views` entries** come from the registered presenters. A set
   type presents at most one view for now, and the set page renders it
   (D13).
9. **The brief and the outline.**
   - **Presence.** A document is *present* when a top-level member's name
     equals its name in any letter case, so `outline.MD`, `Outline.md` and
     `OUTLINE.MD` are all present as the outline (D9). A missing document
     is never warned about or refused. `conduct` and the gate judge the
     top-level directory entries. The reading judges the set's indexed
     members, and the set shape does not admit a stem in another case, so
     there an `Outline.md` is absent.
   - **Several present members.** A document is unrecognised only when no
     present member is recognised as it. When several present members are
     unrecognised, the first by path is named. If another present member
     holds the document's exact name, it records that the exact name is
     taken, and its remedy is then to remove or merge, never to rename.
   - **Unrecognised documents.** A present but unrecognised document reads
     as absent, and the reading shows its standing as `unrecognised`.
   - **`conduct`.** It warns about an unrecognised brief, and exits with
     `E_TOPIC_RESEARCH_OUTLINE_NOT_READ` on an unrecognised outline before
     any spawn or manifest edit.
   - **The gate.** It refuses on either.
   - **Unreadable outlines.** A recognised outline that cannot be read
     leaves the rounds empty, and the reading marks it unreadable.
10. **Misnamed extensions stop `conduct`.** `MisnamedExtension::of` in
    `research` judges an entry that would be a finding, level note or
    report but for its extension's case:
    - Such an entry is never read and never written over.
    - Before any spawn, `conduct` exits with
      `E_TOPIC_RESEARCH_MISNAMED_EXTENSION`, naming each entry and its
      remedy.
    - An entry's lower-case name is *taken* when another entry in the
      same directory listing is named exactly it (D57). That is never a
      path probe, which would find the entry itself on macOS. When it is taken, the remedy is to
      remove the entry or merge it into the taken one, never to rename over
      it.
    - `conduct` finds level notes by the planner's grammar, which is
      enough, because a writer only writes under allocated stems.
    - The reading lists each entry as unrecognised: `misnamed` when its
      `kind` is the one its name implies, otherwise by its own reason.
    - The consultation gate reads around these entries. Only a `.MD`
      finding counted under the old rule surfaces, as a stale count.
      `conduct` is the one place they stop the workflow. This is a known
      divergence.

---

## Phase 1: Decisions on Record

### Overview

Record the decisions, the wire contract, the changed rules and the page's
labels before any code depends on them.

### Changes Required:

#### 1. ADR-0081

**File**: `meta/decisions/ADR-0081-a-sets-owning-context-presents-it-as-a-set-page-document.md`
**Changes**: Create it with `/accelerator:create-adr`. It has status
`proposed`, `parent: "work-item:PP-1002"` and
`relates_to: ["adr:ADR-0069", "adr:ADR-0077", "adr:ADR-0078", "adr:ADR-0080", "adr:ADR-0082"]`.
It states:
- **What a context presents.** A set's owning context presents a set as a
  set page document: the page's layout and presentation as data. The
  context owns the rules and the wording. The visualiser serves the
  document and renders it without knowing whose it is.
- **The model and the port.** Both live in `corpus::set::page`, beside
  `Presentation`, as ADR-0078 put presentation in the corpus. The port is
  `SetPresenter`, keyed by its declaration's identity. Identity is pointer
  equality, so the declaration must be a `static` paired once, and the
  catalogue refuses a declaration paired twice.
- **The views assembly.** A `views` crate, with a new `views-assembly`
  role, assembles every context's presenters, as the `declarations`
  assembly assembles declarations. It depends only on platform domains and
  adapters; only composition roots depend on it. This extends ADR-0069's
  role table, as ADR-0080 did.
- **Routes and links.** Every view is served at the generic route
  `GET /api/sets/{type}/{setId}/views/{name}`, and the set response
  advertises a set's views as `set.views: [{ name, href }]`.
- **Built-in set pages.** Every built-in set type presented as a set page
  has a registered view, which the views assembly's tests enforce. A
  declared set type with no view is still served, with `views: []`.
- **It keeps ADR-0078's consequence** that the visualiser holds no
  knowledge of any named doc type, now on its frontend renderer too. No
  source in the server names a research or design crate, and a source
  scan keeps it so.
- **The document holds no member body.** It names lines of a body to
  replace.
- **Only the document goes on the wire.** A context's domain model stays
  in Rust. A consumer of its structured facts would be a separately named
  view, with a deliberate decision to widen the port.
- **Alternatives rejected:**
  - a generic `/derived` URL;
  - an optional field on the set response;
  - facts spread onto members;
  - a research context inside the server, serving the topic reading as JSON
    at its own route;
  - a semantic view rendered by research-specific frontend components
    behind a generic slot;
  - the view's rules declared as data for the server to interpret.

#### 2. ADR-0082

**File**: `meta/decisions/ADR-0082-research-documents-are-recognised-only-at-their-exact-names.md`
**Changes**: Create it with `/accelerator:create-adr`. It has status
`proposed`, `parent: "work-item:PP-1002"` and
`relates_to: ["adr:ADR-0077", "adr:ADR-0078", "adr:ADR-0081"]`. It states:
- **The rule.** The research domain recognises a document only at its
  exact name with a lower-case `.md` extension. Recognition is shared by
  the topic reading, by `conduct` and by the consultation gate.
- **`conduct`** warns about an unrecognised brief. It stops on an
  unrecognised outline, and on a finding, level note or report whose
  extension is the wrong case, rather than read around it or overwrite
  it.
- **The gate** refuses at a documents gate on an unrecognised brief or
  outline. Its freshness check still reads the manifest and the synthesis
  by path, a known divergence.
- **The shape still admits any case.** ADR-0078's case-insensitive
  extension rule stands for the set shape. Recognition, not the shape,
  decides what the domain reads.
- **Alternatives rejected:**
  - reading any extension case, as the set shape admits;
  - each reader keeping its own naming rule.

#### 3. The set-member API spec

**File**: `meta/specs/2026-11-24-set-member-api.md`
**Changes**: Set `last_updated`, then:
- In the Purpose, add a clause naming set views, set page documents and
  ADR-0081.
- In the set object, add
  `views: { name: string; href: string }[]`, ordered by name, always
  present, and `[]` for a set type with no registered view. Its `href`
  carries the `setId` percent-encoded as one path segment.
- Replace the extension point for the derived set response with a "Set
  views" section. It holds:
  - the generic route, and its 400 and 404 cases with the JSON error body;
  - the set page document, with an example and every element: header,
    banner, default member, sections, groups, entries, members, line
    replacements, the checklist block, marks, notices and text;
  - the conventions: absence, wording, paths, tolerance, no body,
    derivation and snapshots;
  - that topic research presents one view, `topic`, whose contents are
    PP-1002's.

#### 4. The PP-1002 work item

**File**: `meta/work/PP-1002-derived-set-response-for-topic-research.md`
**Changes**: Amend the body and set `last_updated`. Keep the id, filename
and title. Earlier drafting notes stay as written.
- **Summary:**
  - The response is now the topic page: the set page document topic
    research presents as its `topic` view. `TopicReading::of` composes the
    topic reading, and `research-views`' `topic_page` lays it out.
  - "Five exported as they are, three written new" becomes "five rules
    reused, fourteen written new".
  - The story also moves `conduct` and the `ask`/`report` gate onto the
    same recognition.
- **Terms:**
  - An outline item may sit before the first heading.
  - A **pair** is a focus area with one of its profiles.
  - A member is **recognised** or **unrecognised**. These words replace
    "placed" and "unplaced" wherever they classify a member. "Place" stays
    for findings in focus areas.
  - Every document is recognised only at its exact name, with a
    lower-case `.md` extension.
- **The response.** The topic reading holds what the old response held, and
  also:
  - the manifest's standing: trusted, with its status and the reopened
    mark; or untrusted, naming the manifest, its fault and the status it
    recorded;
  - the brief's and the outline's standing;
  - stale causes;
  - the unrecognised reasons;
  - focus areas with their rounds, and each item's focus area;
  - the summary counts;
  - each pair's findings;
  - each finding's profile and depth, or an unmatched finding's question;
  - the unassigned-profile mark;
  - the member the set opens on;
  - the orders.

  The topic page lays this out as the approved export does, with the
  export's wording. Point to the spec for the document.
- **Rules moved from PP-1001:** the member the set opens on, with its
  fallbacks and its override under an untrusted manifest; an unstamped
  `depth` reading as 1; the page's title, the trusted manifest's `title`
  or else the set's id; and every label's wording.
- **The rules:** amend them in place, keeping every existing rule:
  - The pair-state default becomes "a brief that names no
    `source_profiles` lists only `web`".
  - In the layout table:
    - `findings/<stem>.md` becomes "a numbered finding entry";
    - `findings/<stem>.levels/<lineage>.md` becomes
      `findings/<name>.levels/<lineage>.md`;
    - every row requires a lower-case `.md` extension.
  - The outline rule separates "absent or unrecognised" from "cannot be
    read".
  - The four unplaced reasons become the six unrecognised reasons of rule
    5.
  - The set-level-error rule is reworded in terms of the untrusted
    standing.
  - Add edge rules 1–6, 9 and 10.
- **Where the rules live:**
  - The five reused rules are question comparison, the outline grammar,
    `SetStatus`, lineage ordering and an unstamped finding's depth.
  - The fourteen new rules are stored values, brief profiles, manifest
    standing, staleness, recognition, focus areas and finding places,
    pair states, the summary, the finding order, the member the set opens
    on, a level note's level, coverage, the set's title and the remedy
    for an unread document.
  - `TopicReading::of` and `RoundDocuments::of` compose them.
  - `research-views` lays the reading out, choosing only wording and tone.
  - Recognition decides the brief and the outline for the reading, `conduct`
    and the gate. `conduct` and the gate judge findings, level notes and
    reports by the same exact-name entry rules. The gate's freshness check
    still reads the manifest and synthesis by path.
- **The crate edge:**
  - The visualiser server depends on no research crate. `research-views`
    depends on `research`, `research-declarations`, `corpus` and
    `unicode-text`, and the `views` assembly gives its presenter to the
    server.
  - The contract test is `cli/research/tests/topic_set_shape.rs`.
  - The shape is `research_declarations::topic::SET`.
- **Acceptance criteria:**
  - Criteria 1–12 are verified on `TopicReading::of`, and through
    `topic_page` on what the topic page shows.
  - **Criterion 7's last clause** becomes "given a brief with no
    `source_profiles`, then only `web` is in the brief".
  - **Criterion 10** is restated in full. A set holds one well-placed
    member of each of the six kinds, plus nine more, each returned
    unrecognised with its own reason:
    - unparseable frontmatter: `unparseable`;
    - `kind: manifest` at `findings/m.md`: `not-member-kind`;
    - `kind: bogus`: `not-member-kind`;
    - frontmatter with no `kind`: `no-kind`;
    - no frontmatter: `no-kind`;
    - `kind: finding` under `reports/`: `misplaced`;
    - `kind: level-note` at `findings/n.md`: `misnamed`;
    - `reports/cost.MD`: `misnamed`;
    - a level note whose finding is absent: `orphaned`.
  - **Criterion 11** uses `<name>.levels/`.
  - **Criterion 12** becomes "the topic reading's manifest is untrusted,
    naming its fault and the status it recorded, with no staleness on the
    synthesis or any report; the topic page shows the set-level error
    banner and no status, stale or reopened mark".
  - **Criterion 13** is checked on the topic page.
  - **"Compiles each of the eight rules"** becomes "`research-views`
    calls `TopicReading::of`; each rule it composes is public in `research`
    and tested there".
  - **The contract-test criterion** names the research test and uses
    `<name>`.
  - **The last criterion** becomes "the visualiser server's source names
    no research crate, and `research-views` holds no parser for `## Round`
    headings or `profiles:` suffixes and no table of kinds and
    directories".
  - **New criterion: unread documents.** "Given a brief without `kind`,
    then `conduct` warns and researches only `web`. Given an outline
    without `kind`, then `conduct` exits with
    `E_TOPIC_RESEARCH_OUTLINE_NOT_READ` before any spawn or manifest edit.
    Given either, then `ask` and `report` are refused at the documents
    gate, naming the document and its reason. Given an `Outline.md`,
    then `conduct` exits naming the rename."
  - **New criterion: extension case.** "Given a finding, level note or
    report whose extension is not lower-case `.md`, then `conduct` exits
    with `E_TOPIC_RESEARCH_MISNAMED_EXTENSION` before any spawn, naming
    the rename, and `research topic counts` does not count it."
  - **New criteria moved from PP-1001:** the member the set opens on, the
    unstamped depth, and the topic page's labels equal to the export's.
  - **New criterion: the export's renderings.** The topic page documents
    for the fixtures of views 7 and 9 show what those renderings show.
- **Dependencies:** add `round` and `depth` to the on-disk fields, and
  change `<stem>.levels/<lineage>.md` to `<name>.levels/<lineage>.md`.
- **Assumptions:** the reading counts a finding without validating its
  schema.
- **Technical Notes:** the size line becomes "one new utility crate, two
  new crates for presenting sets, five rules reused and fourteen written
  new, and `conduct` and the gate moved onto recognition".
- **Open questions:** resolve the response-shape question, naming the
  spec.
- **References:** add the spec, ADR-0081 and ADR-0082.
- **Drafting notes:** add entries recording these decisions.

#### 5. The PP-1001 work item

**File**: `meta/work/PP-1001-topic-research-set-page.md`
**Changes**: Amend the passages this plan changes, and set `last_updated`.
Earlier drafting notes stay.
- **The page renders set page documents.** PP-1001 builds the generic set
  page renderer, and topic research's `topic` view is its first document.
  The page derives nothing and decides nothing: the default member, the
  override under a set-level error, the unstamped depth and every label
  move to PP-1002. PP-1001 keeps their criteria as what the page shows,
  verified end to end through PP-1002.
- **The renderer:** the shell, the sections, groups, entries, marks,
  notices, text and line replacements of the spec; the tolerance rules; a
  set-page type with no view showing its plain member listing; and no
  renderer code naming a doc type, a research status or a research label.
- **The pair definition** becomes "a focus area with one of its assigned
  profiles, listed under each item that asks it".
- **The brief rule:** "skips nothing" becomes "lists only `web`", and its
  criterion follows.
- **The set-level error** is an untrusted manifest. The page shows no
  status.
- **"Unplaced" becomes "unrecognised"** wherever it classifies a member,
  with the six reasons, and the labels criterion names the unreadable
  outline, the unrecognised outline and the unrecognised brief.
- **The brief and the outline.** Add requirements, each with a criterion:
  - an unreadable outline shows the unreadable-outline state;
  - an unrecognised outline shows the unrecognised-outline state, naming
    its reason;
  - in both cases, every finding is listed unmatched;
  - an unrecognised brief notes that only `web` is in the brief.
- **Supplied documents.** A criterion whose Given names a response is
  verified with a supplied set page document.
- **After review 2 (D13, D14):** the renderer renders the set's one
  view; it draws a note entry as the export draws an empty state; the
  page's chrome (removed, not-found, back to the set, the deletion toast
  and checkbox text) is the renderer's wording; and a criterion covers
  "No outline.md" beside findings and "No brief.md".
- **Open questions:** resolve "the shape of the derived set response".
- **Drafting notes:** add notes naming PP-1002, the spec and ADR-0081.

#### 6. The approved export

**Files**: under
`meta/prototypes/2026-12-10-224350-claude-design-prototype/prototype-full/src/`

**Every consumer of the renamed names** changes, across
`view-research-set.jsx`, `view-research-renderings.jsx`,
`research-set-model.jsx`, `data-research-sets.jsx` and `app.css`:
- `unplaced` becomes `unrecognisedMembers` (set) and `unrecognised` (a
  document's mark), including `doc.unplaced` and `set.unplaced`.
- `unplacedGroup` becomes `unrecognisedGroup: "Unrecognised documents"`,
  and `unplacedMark` becomes `unrecognisedMark: "unrecognised"`.
- `folder: "reports/"` becomes `directory: "reports"`.
- The CSS class `ac-rmark--unplaced` becomes `ac-rmark--unrecognised`.
- View 7's title becomes "Unrecognised and unmatched", and its description
  and data say "six unrecognised reasons".
- The label-index row titles say "Unrecognised".
- The `UnplacedReason` component becomes `UnrecognisedReason`.
- The model's header comment uses the new term.

**The labels** (`view-research-set.jsx`):
- `kindPhrase(kind)` gives a noun phrase for each kind: "a brief", "an
  outline", "a synthesis", "a finding", "a level note", "a report".
- Every `reasons` label is lower-case, like the existing ones.
- `misplaced`:
  `${kindPhrase(r.kind)} belongs in ${expectedDirectory(r.kind)}`.
  `expectedDirectory` gives "the set's top level", "findings/" or
  "reports/".
- `misnamed`:
  `name not accepted for ${kindPhrase(r.kind)}: expected ${expectedName(r.kind)}`.
  `expectedName` gives one of:
  - `brief.md`, `outline.md` or `synthesis.md`;
  - `NN-question-profile.md`;
  - `<finding>.levels/<lineage>.md`;
  - for a report, "a visible name ending in lower-case .md, directly in
    reports/".

  Every form names the lower-case `.md` extension.
- **Fallbacks.** Every lookup has a fallback for values the tolerance rule
  admits:
  - an unknown reason renders `not recognised (${r.code})`;
  - an unknown kind renders `a ${kind}`;
  - `expectedDirectory` of an unknown kind renders "its kind's place";
  - `expectedName` of an unknown kind renders "a name ending in
    lower-case .md".

  The label index gains a row for each fallback.
- `orphaned`: `no recognised finding at ${r.findingPath}`.
- Each of the following takes `(path, remedyLabel)`, where `remedyLabel`
  is `L.documentRemedies[r.code](r, document, exactNameTaken)`. That is a
  lookup separate from `L.reasons`, which mirrors `plan_wording`'s
  (document, reason) table, for example "has kind 'report'; set 'kind' to
  'brief'". Its fallback renders `code ${r.code}`:
  - `empty.outlineUnreadable(path)`: "`${path}` could not be read, so no
    finding can be matched to a question";
  - `empty.outlineUnrecognised(path, remedyLabel)`: "`${path}` is not
    recognised (${remedyLabel}), so no finding can be matched to a
    question";
  - `briefUnrecognised(path, remedyLabel)`: "`${path}` is not recognised
    (${remedyLabel}), so only web is researched".
  - The brief and outline labels never embed the generic `L.reasons`
    text, so the page and the CLI give one remedy.
- `setErrorBody`:
  - `bad-status` reads `e.recordedStatus`, and says "names no status"
    when it is `null`;
  - the `missing` variant goes.

**The label index** (`view-research-renderings.jsx`) gets rows for every
new and renamed label. Every row passes `directory`, `findingPath`,
`recordedStatus` and the outline's path.

**After review 2 (D14):** `empty.outlineMissing` ("No outline.md") and
`empty.briefMissing` ("No brief.md") are added, with label-index rows,
and shown in the outline's and the brief's places. The outline summary
counts each pair once, and the misnamed remedy under the document's own
kind names its cause, "is not named exactly {document}.md".

**The model** (`research-set-model.jsx`):
- emits the six reasons, `recordedStatus`, and the brief and outline
  standings;
- drops `missing`.

The export's labels are the wording `research-views` reproduces.

### Success Criteria:

#### Automated Verification:

- [x] Each document's frontmatter validates with `accelerator corpus frontmatter validate --file`: ADR-0081, ADR-0082, PP-1002 and PP-1001. The spec is out of scope: specs have no frontmatter schema, and `type: spec` is reported as `INVALID-TYPE` for every spec under `meta/specs/`.
- [x] `mise run check` exits 0

#### Manual Verification:

- [x] The author accepts ADR-0081 and ADR-0082, or asks for changes, before Phase 10 merges.
  - 2026-12-13: both are written as `proposed` and were revised under `review-adr`; acceptance waits on the author.
  - 2026-12-13: the author accepted both; each moved to `accepted` under `review-adr`, unchanged in content.
- [x] The export's design index, and views 7 and 9, render every label with no `undefined`, and the author approves the new wording.
  - 2026-12-13, verified: rendered headlessly in Chromium, the design index, views 7 and 9 and the three new fixture states (`brief-unrecognised`, `outline-unrecognised`, `outline-unreadable`) show no `undefined`, `NaN` or `[object`, and no console or page error; view 7 shows the six reasons and both groups.
  - Waiting on the author: approving the new wording.
  - 2026-12-13: review 2 added two labels to the export for this approval: `empty.outlineMissing` ("No outline.md") and `empty.briefMissing` ("No brief.md").
  - 2026-12-13: the author approved the wording, including the labels review 2 added ("No outline.md", "No brief.md" and the misnamed remedy's cause).
- [x] Outside their drafting notes, PP-1002 and PP-1001 read consistently with this plan.
  - 2026-12-13: an independent read found leftovers of the first design (a server dependency on `research`, the page reading `primary` and `depth`, a status-keyed chip ramp, the derived set response's name, missing orders and counting rules); each was fixed.
  - 2026-12-13: re-read after review 2's decisions D10 to D14; the leftover "view" for the topic reading, the rule count, the on-disk contract and the labels criterion were brought into line.

---

## Phase 2: The `unicode-text` Utility Crate

### Overview

Move the Unicode logic out of `research-adapters` into a technical library
with no network stack. Behaviour is unchanged.

### Changes Required:

#### 1. The crate

**File**: `cli/unicode-text/Cargo.toml`
**Changes**: A new member with:
- the inherited fields, and `[lints] workspace = true`;
- the role `technical-library`;
- `icu_normalizer` and `icu_properties` (`{ workspace = true }`).

**File**: `cli/unicode-text/src/lib.rs`

```rust
//! Unicode facts a text needs before it is compared or shown: its
//! compatibility form, and the characters that render as nothing.

use icu_normalizer::ComposingNormalizerBorrowed;
use icu_properties::props::DefaultIgnorableCodePoint;
use icu_properties::props::GeneralCategory;
use icu_properties::CodePointMapData;
use icu_properties::CodePointSetData;

#[must_use]
pub fn nfkc(text: &str) -> String {
    ComposingNormalizerBorrowed::new_nfkc()
        .normalize(text)
        .into_owned()
}

#[must_use]
pub fn renders_as_nothing_or_a_break(character: char) -> bool {
    matches!(
        CodePointMapData::<GeneralCategory>::new().get(character),
        GeneralCategory::Control
            | GeneralCategory::Format
            | GeneralCategory::PrivateUse
            | GeneralCategory::Unassigned
            | GeneralCategory::LineSeparator
            | GeneralCategory::ParagraphSeparator
    ) || CodePointSetData::new::<DefaultIgnorableCodePoint>()
        .contains(character)
}
```

**Tests first.** These move from
`cli/research-adapters/src/unicode_text.rs:41-78`:
- `every_refused_class_renders_as_nothing_or_a_break`
- `compatibility_forms_fold_to_their_plain_form`
- `a_combining_sequence_folds_to_its_composed_form`

#### 2. Registration

Follow `tasks/README.md` § "Registering a library crate":
- **Workspace.** Add the crate to `[workspace].members`, then run
  `cargo metadata --manifest-path cli/Cargo.toml --format-version 1`.
- **Role.** Add
  `"unicode-text": ("technical-library", None, None, None)` to
  `_EXPECTED_DECLARATIONS`.
- **Import rule.** Add a `cli/pup.ron` rule, `unicode_text_reads_no_world`,
  modelled on `markdown_transforms_text_only`. It denies `^std::process`,
  `^std::fs`, `^std::net`, `^reqwest`, `^hyper` and `^tokio`. Also add
  `unicode_text` to the command-runner alternation (`:658`).
- **Probe pair.** Add a probe pair to
  `tests/integration/pup/test_import_rule.py`, modelled on the markdown
  pair.
- **Public API.** Add `"unicode-text"` to `_PINNED_CRATES`, then run
  `mise run public-api:update`.

#### 3. `research-adapters` delegates

**File**: `cli/research-adapters/src/unicode_text.rs`

```rust
use research::topic::question::UnicodeText;

#[derive(Debug, Clone, Copy, Default)]
pub struct UnicodeTables;

impl UnicodeText for UnicodeTables {
    fn fold(&self, text: &str) -> String {
        unicode_text::nfkc(text)
    }

    fn is_hidden(&self, character: char) -> bool {
        unicode_text::renders_as_nothing_or_a_break(character)
    }
}
```

Keep `the_real_tables_refuse_a_halfwidth_dotted_host`. In
`cli/research-adapters/Cargo.toml`, add `unicode-text` and remove the ICU
crates.

### Success Criteria:

#### Automated Verification:

- [x] `mise run test:unit:cli --filter 'package(unicode-text) | package(research-adapters)'` passes
- [x] `mise run lint:crate-dependencies:check`, `mise run pup:check` and `mise run test:integration:pup` pass
- [x] `mise run test:unit:tasks`, `mise run public-api:check` and `mise run deny:check` pass
- [x] `mise run` exits 0
  - 2026-12-13: the first run failed only on `test:unit:cli`'s coverage floor (lines 85.81%), with all 9026 tests passing; after `cargo llvm-cov clean --workspace`, as the floor's message advises, the lane reached 94.54% and a second full run exited 0.

#### Manual Verification:

- [x] `research-adapters`' public surface is unchanged.
  - 2026-12-13: `pub mod unicode_text` still holds `pub struct UnicodeTables`, a unit struct deriving `Debug`, `Clone`, `Copy` and `Default` and implementing `UnicodeText`; only its doc comments and its ICU dependencies left.

---

## Phase 3: The `research-views` Crate and the Fence

### Overview

Topic research gets the adapter crate that will present its sets, and the
server is fenced so that it never names a research or design crate. The
server gains no dependency.

### Changes Required:

#### 1. The crate

**File**: `cli/research-views/Cargo.toml`
**Changes**: A new member with:
- the inherited fields, and `[lints] workspace = true`;
- `role = "adapter"` and `context = "research"`;
- `research` and `unicode-text`, which the delegate's tests demand.
  `research-declarations` and `corpus` join in Phase 9, with the tests
  that first need them.

Follow `tasks/README.md` § "Registering a library crate":
- **Workspace.** Add the crate to `[workspace].members`, then run
  `cargo metadata --manifest-path cli/Cargo.toml --format-version 1`.
- **Role.** Add
  `"research-views": ("adapter", "research", None, None)` to
  `_EXPECTED_DECLARATIONS`.
- **Import rule.** Add a `cli/pup.ron` rule,
  `research_views_reads_no_world`, modelled on
  `config_domain_imports_only_permitted`:
  - `allowed_only` permits `std`, `core`, `alloc`, `research`,
    `unicode_text` and `crate`, so the crate holds no serde;
  - `denied` holds `^std::(fs|process|net|env)(::|$)`, because the
    permitted `std` would otherwise admit them;
  - the crate writes one single-item `use` per import, since cargo-pup
    resolves a grouped import to an empty module name.
- **Command runner.** Add `research_views` to the alternation of
  `only_the_consent_policy_names_the_command_runner` (`cli/pup.ron:658`).
- **Probe pair.** Add a probe pair to
  `tests/integration/pup/test_import_rule.py`. Its violating probe imports
  `std::fs`.
- **Public API.** Classify `"research-views"` in `tasks/public_api.py`'s
  `_EXEMPT_MEMBERS` with the `_ADAPTER` reason, as every adapter is.

#### 2. The delegate

**File**: `cli/research-views/src/unicode_tables.rs`, with
`pub mod unicode_tables;` in `src/lib.rs`. It is the second
`UnicodeTables` delegate, beside `research-adapters`' own.

**Tests first**:
- `questions_differing_by_a_full_width_question_mark_compare_equal`
- `a_bidirectional_override_is_hidden`

#### 3. The fence

**File**: `cli/corpus-adapters/tests/doc_type_declarations_are_single_source.rs`

**Tests first**:
- `visualiser_server_names_no_set_owning_context`. No `.rs` file under
  `cli/visualiser/server/src` names a crate of a set-owning context: it
  matches neither
  `(^|[^A-Za-z0-9_])(research|design)(_declarations|_adapters|_views)?::`
  nor `(research|design)(_declarations|_adapters|_views)?\s+as\b`, nor
  `extern crate` of such a crate. There is no exemption. The scan read at
  least `lib.rs`, `server.rs` and `api/mod.rs`.
- `the_set_owning_context_scan_flags_a_seeded_path`. A seeded
  `use research_views::unicode_tables;`, a seeded
  `research::topic::reading::TopicReading::of`, a seeded
  `use research_views as presenting;` and a seeded
  `extern crate design_adapters;` are each flagged, and
  `work::id_scheme` is not.
- `visualiser_server_depends_on_no_set_owning_context`. The `[dependencies]`
  of `cli/visualiser/server/Cargo.toml` name no `research*` or `design*`
  crate. A self-check flags a seeded `research-views = { path = … }`.

### Success Criteria:

#### Automated Verification:

- [x] `mise run test:unit:cli --filter 'package(research-views)'` passes
- [x] `mise run test:unit:cli --filter 'package(corpus-adapters) & binary(doc_type_declarations_are_single_source)'` passes
- [x] `mise run lint:crate-dependencies:check`, `mise run pup:check`, `mise run test:integration:pup` and `mise run deny:check` pass
- [x] `mise run test:unit:tasks` and `mise run public-api:check` pass
- [x] `mise run` exits 0
  - 2026-12-13: exited 0 at the fence commit in 2754 s, slowed by a concurrent full run in another checkout; no coverage clean was needed.
  - 2026-12-13: the stack's stale `Cargo.lock` version lines were then corrected in every commit; the tip's tree came out byte-identical, so this run still stands.

---

## Phase 4: Layout and Shape, Both Ways

### Overview

Add the missing direction: every declared slot holds some path the layout
builds.

### Changes Required:

**File**: `cli/research/tests/topic_set_shape.rs`

**Test first.** To confirm the test bites, temporarily add a
`document("findings/*.json")` slot and watch the test fail, then revert.

```rust
fn alone(slot: &'static MemberSlot) -> &'static SetDeclaration {
    Box::leak(Box::new(SetDeclaration {
        shape: SetShape {
            root: SET.shape.root,
            member_slots: std::slice::from_ref(slot),
        },
        presentation: SET.presentation,
    }))
}

#[test]
fn every_slot_of_a_topic_set_holds_a_path_it_builds() -> Result<(), String> {
    let paths = every_built_path().ok_or("a path builder refused")?;
    for slot in SET.shape.member_slots {
        let matcher = SetMatcher::new(alone(slot))
            .map_err(|error| format!("{error:?}"))?;
        assert!(
            paths
                .iter()
                .any(|path| matcher.classify(path) == Some(SetPlace::Member(slot.kind))),
            "no built path fills {}",
            slot.pattern
        );
    }
    Ok(())
}
```

### Success Criteria:

#### Automated Verification:

- [x] `mise run test:unit:cli --filter 'package(research) & binary(topic_set_shape)'` passes
- [x] `mise run` exits 0
  - 2026-12-13: exited 0 in 3294 s, slowed by a rust-analyzer `cargo check --workspace` sharing `cli/target`, since stopped; no coverage clean was needed.

#### Manual Verification:

- [x] The temporary extra slot made the test fail, naming the slot.
  - 2026-12-13: with `document("findings/*.json")` added to `research_declarations::topic::SET`, the test failed with "no built path fills findings/*.json"; the slot was then reverted.

---

## Phase 5: Stored Values and Manifest Rules

### Overview

This phase covers stored values, the frontmatter keys, what a member reads,
the manifest's standing and per-document staleness.

### Changes Required:

#### 1. Stored values and keys

**File**: `cli/research/src/topic/frontmatter_key.rs` (new,
`pub mod frontmatter_key;`). It is a leaf module, holding `KIND`, `STATUS`,
`PRIMARY`, `ROUND_COUNT`, `ROUNDS_COVERED`, `FINDING_COUNT`,
`REPORT_COUNT`, `ROUND`, `QUESTION`, `SOURCE_PROFILE` and
`SOURCE_PROFILES`.

**Refactor, green throughout:** `CountField::key` returns these constants.

**File**: `cli/research/src/topic/stored.rs` (new, `pub mod stored;`)

**Tests first.** These restate the adapter's `stored_count` cases, with
their boundaries:
- `a_whole_number_is_a_count` (`0`, `u32::MAX`)
- `a_quoted_whole_number_is_a_count`
- `a_number_outside_a_count_is_unreadable` (`-1`, `u32::MAX + 1`)
- `text_that_is_not_a_whole_number_is_unreadable` (`" 2"`, `""`, `"two"`)
- `an_absent_or_null_count_is_missing`
- `a_scalar_or_structure_count_is_unreadable_naming_it`
- `only_text_is_text`
- `a_scalar_renders_as_its_text_and_a_structure_as_none`
- `an_empty_list_is_a_list_of_text`
- `each_structure_kind_has_its_name`

Green:

```rust
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum StructureKind {
    List,
    Mapping,
}

impl StructureKind {
    #[must_use]
    pub const fn name(self) -> &'static str { … }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum StoredValue {
    Absent,
    Null,
    Integer(i64),
    Text(String),
    Scalar(String),
    TextList(Vec<String>),
    Structure(StructureKind),
}

impl StoredValue {
    #[must_use]
    pub fn text(&self) -> Option<String> { … }

    #[must_use]
    pub fn rendered(&self) -> Option<String> { … }

    #[must_use]
    pub fn text_list(&self) -> Option<Vec<String>> { … }
}
```

In `cli/research/src/topic/counts.rs`, `StoredCount` gains
`#[derive(Default)]` with `#[default] Missing`, and
`pub fn read(value: &StoredValue) -> Self`.

#### 2. The translator, once, in `research`

The corpus's frontmatter values are translated into stored values in one
place, the research domain, for every adapter that reads a member.

**File**: `cli/research/Cargo.toml` adds `corpus` to `[dependencies]`, a
platform domain the crate lint lets a domain depend on, and keeps its
`[dev-dependencies]` entry for corpus's `test-support` feature.

**File**: `cli/pup.ron`: `research_domain_imports_only_permitted` permits
`^corpus::(value|frontmatter)(::|$)`, and the comment above the rule,
which lists each widening, gains why research reads corpus values.
`research` imports them through those module paths, not the crate-root
re-exports, which the narrowed permit refuses.

**File**: `tests/integration/pup/test_import_rule.py`: research's
`_DOMAIN_RULES` extras stay `("network", "research_declarations")`, so the
existing refusal of `use corpus::Extra;` keeps pinning that a crate-root
import is refused. A dedicated probe pair, like the `test_research_rule_*`
pair, uses a stub `corpus` declaring `pub mod value { pub struct Mapping; }`
and `pub mod store { pub struct Store; }`: `use corpus::value::Mapping;`
passes and `use corpus::store::Store;` is refused.

**File**: `cli/research/tests/fixtures/stored-values.tsv` (new). It has `#`
lines, then a `yaml	stored` header, then rows for:
- a whole number and a quoted whole number;
- `-1` and a number beyond `u32`;
- a float and a boolean;
- `null`;
- an empty list, a list of text and a mixed list;
- a mapping.

**Test first**: `every_stored_value_row_translates_as_its_table_says`, in
`cli/research/tests/stored_values.rs`, with a row-count guard. It wraps
each row's YAML as a document, `---\nvalue: <yaml>\n---\n`, reads it with
`corpus_adapters::document::parse`, looks up `value` itself, and compares
`StoredValue::from` of it. The missing-key rule is pinned by
`a_member_of_parsed_frontmatter_reads_each_key_and_a_missing_key_as_absent`. That is the path the adapters and
the server feed, which is why `research` takes `corpus-adapters` as a
`[dev-dependencies]` entry, unjudged by the crate lint.

**Green**: `impl From<&FrontmatterValue> for StoredValue` in `stored.rs`:
- `Null` is `Null`;
- an integer is `Integer`;
- a string is `Text`;
- a float or a boolean is `Scalar`;
- a sequence of strings, empty included, is `TextList`;
- any other sequence is `Structure(List)`;
- a mapping is `Structure(Mapping)`.

A missing key is `Absent`, decided where the key is looked up.

#### 3. `research-adapters` delegates

**File**: `cli/research-adapters/src/topic.rs`
**Changes**:
- `stored_count` reads through `StoredValue::from`, and returns
  `StoredCount::read`.
- Every key comes from `frontmatter_key`.
- The existing tests stay green.

#### 4. A member

**File**: `cli/research/src/topic/member.rs` (new, `pub mod member;`)

**Tests first**:
- `fields_read_each_key_through_its_rule`
- `a_null_or_structured_kind_is_no_kind`
- `a_scalar_kind_or_status_is_read_as_its_text`
- `a_question_source_profile_or_primary_is_read_only_from_text`
- `source_profiles_are_read_only_from_a_list_of_text`
- `a_member_with_parsed_frontmatter_has_fields`, and the same for
  `Malformed` and `Absent`
- `a_member_of_parsed_frontmatter_reads_each_key_and_a_missing_key_as_absent`
- `a_member_of_malformed_or_absent_frontmatter_has_no_fields`

Green:

```rust
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Member {
    pub path: String,
    pub frontmatter: Frontmatter,
}

impl Member {
    #[must_use]
    pub fn of(path: &str, frontmatter: &FrontmatterState) -> Self { … }

    #[must_use]
    pub fn fields(&self) -> Option<&Fields> { … }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Frontmatter {
    Parsed(Fields),
    Malformed,
    Absent,
}

#[derive(Debug, Clone, PartialEq, Eq, Default)]
pub struct Fields {
    pub kind: Option<String>,
    pub status: Option<String>,
    pub primary: Option<String>,
    pub round_count: StoredCount,
    pub rounds_covered: StoredCount,
    pub round: StoredCount,
    pub question: Option<String>,
    pub source_profile: Option<String>,
    pub source_profiles: Option<Vec<String>>,
}

impl Fields {
    #[must_use]
    pub fn read(value_at: impl Fn(&str) -> StoredValue) -> Self { … }
}
```

`Member::of` is the one builder of a member from the corpus's
`FrontmatterState`. It reads each key through `StoredValue::from`, with
a missing key as `Absent`. The topic reading and `conduct`'s round
documents build their members through it. The planner's finding and
level-note readers keep their own, as "What We're NOT Doing" says.

#### 5. Manifest standing and the reopened mark

**File**: `cli/research/src/topic/lifecycle.rs`

**Tests first**:
- `a_researching_set_whose_primary_is_the_synthesis_is_reopened`
- `a_researching_set_whose_primary_is_the_brief_is_not_reopened`
- `a_synthesised_or_complete_set_is_never_reopened`
- `a_manifest_with_unparseable_frontmatter_is_untrusted`
- `a_manifest_with_no_frontmatter_is_untrusted_naming_no_status`
- `a_manifest_naming_a_status_outside_the_five_is_untrusted_naming_it`
- `a_manifest_naming_no_status_is_untrusted`
- `a_trusted_manifest_reads_an_unreadable_or_missing_round_count_as_zero`
- `a_trusted_manifest_carries_its_primary`
- `each_standing_and_fault_has_its_name`

Green: the types below.
- `ManifestStanding::read(manifest: &Member)` reads the standing.
- `ManifestStanding` and `ManifestFault` each have a `const fn name`.
- `ManifestFault` has a `recorded_status()`.

The manifest's path sits on `ManifestReading`, outside the standing, because
the root is always present. The brief's and the outline's paths sit inside
their standings, because either may be absent.

```rust
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ManifestStanding {
    Trusted(Manifest),
    Untrusted(ManifestFault),
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Manifest {
    pub status: SetStatus,
    pub reopened: bool,
    pub round_count: u32,
    pub primary: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ManifestFault {
    Unparseable,
    BadStatus(Option<String>),
}

#[must_use]
pub fn is_reopened(status: SetStatus, primary: Option<&str>) -> bool {
    status == SetStatus::Researching && primary == Some(SYNTHESIS)
}
```

#### 6. Staleness

**File**: `cli/research/src/topic/staleness.rs` (new, `pub mod staleness;`)

**Tests first**:
- `a_synthesis_covering_fewer_rounds_than_the_manifest_is_behind`
- `a_synthesis_of_a_reopened_set_was_written_before_reopening`
- `a_synthesis_both_behind_and_reopened_carries_both_causes_behind_first`
- `a_report_is_stale_only_for_rounds`
- `a_missing_or_unreadable_rounds_covered_covers_no_round`
- `a_document_covering_every_round_of_an_unopened_set_is_fresh`
- `a_document_covering_more_rounds_than_the_manifest_is_fresh`
- `each_cause_has_its_name`

Green:
- `StaleCause::{BehindRounds { rounds_covered, manifest_round_count }, WrittenBeforeReopening}`,
  with `const fn name`.
- `Staleness { causes }`, with `of_synthesis`, `of_report` and
  `is_stale`.

### Success Criteria:

#### Automated Verification:

- [x] `mise run test:unit:cli --filter 'package(research) | package(research-adapters)'` passes
- [x] `mise run public-api:update`, and the diff holds additions only
  - 2026-12-14: `public-api:update` ran once for the first commit; each later commit regenerated research's snapshot with the task's own `cargo public-api` command for that crate alone. Only `research`'s snapshot changed, by 176 added lines.
- [x] `mise run public-api:check`, `mise run pup:check`, `mise run test:integration:pup` and `mise run lint:crate-dependencies:check` pass
  - 2026-12-14: `test:integration:pup` is not part of the default task, so it was run on its own: 172 passed.
- [x] `mise run` exits 0
  - 2026-12-14: exited 0 in 1250 s, with no other cargo process sharing `cli/target`; no coverage clean was needed.

#### Manual Verification:

- [x] The snapshot diff was read and holds no removed or changed line.
  - 2026-12-14: read at each commit and across the phase: 176 added lines, none removed or changed.

---

## Phase 6: Recognition

### Overview

This phase works out which kind each member is, or why it is unrecognised.
Recognition sits beside `layout`, not inside it, so `layout` stays a leaf.

### Changes Required:

#### 1. The kinds, the exact extension and the level-note entry

**File**: `cli/research/src/topic/layout/kind.rs` (new, `pub mod kind;` in
`layout.rs`):
- `TopicMemberKind`, with `ALL`, `const fn name` and `named`.
- `RoundDocument::{Brief, Outline}`, with:
  - `ALL` and `const fn kind(self) -> TopicMemberKind`;
  - `const fn name(self)`, which delegates to `kind().name()`;
  - `is_present_as(self, entry_name: &str) -> bool`. This is rule 9's
    presence rule, written once: the document's name in any letter case.

**Tests first**:
- `a_round_document_is_present_at_its_name_in_any_letter_case`:
  `outline.MD`, `Outline.md` and `OUTLINE.MD` yes; `outlines.md`,
  `outline.txt` and `.outline.md` no.
- `each_round_document_has_its_kind_and_name`

**File**: `cli/research/src/topic/layout/entry.rs`. The module doc gains
"and which paths under `findings/` it takes as a level note".

**Tests first**:
- `a_markdown_name_has_a_lower_case_md_extension`: `a.md` passes; `a.MD`,
  `a.Md` and `a.txt` fail.
- `a_level_note_entry_names_its_finding_and_lineage`
- `a_level_note_entry_needs_a_lower_case_md_extension`
- `a_level_note_entry_needs_a_finding_entry_name_and_a_lineage`

Green:
- `pub fn is_markdown_name(name: &str) -> bool` is the exact rule.
- `LevelNoteEntry { finding_basename, lineage }`, with
  `parse(under_findings)` and `finding_path()`, uses it.
- `MisnamedExtension` is defined here, once:

  ```rust
  #[derive(Debug, Clone, PartialEq, Eq)]
  pub enum ExtensionRemedy {
      RenameTo(String),
      RemoveOrMergeInto(String),
  }

  #[derive(Debug, Clone, PartialEq, Eq)]
  pub struct MisnamedExtension {
      path: String,
      remedy: ExtensionRemedy,
  }

  impl MisnamedExtension {
      #[must_use]
      pub fn of(directory: &str, name: &str, siblings: &[String]) -> Option<Self> { … }

      #[must_use]
      pub fn path(&self) -> &str { … }

      #[must_use]
      pub fn remedy(&self) -> &ExtensionRemedy { … }
  }
  ```

  - **When it applies.** `of` returns `Some` only when `name` fails
    `is_markdown_name` *and* the name with its extension lower-cased
    passes the entry rule for `directory`.
  - **`path`** is set-relative.
  - **The remedy.** It is `RemoveOrMergeInto` when another sibling is
    named exactly the target (D57), and `RenameTo` otherwise.
    Either names the target, the entry's name with its extension
    lower-cased, never its path.

**Tests first** for `MisnamedExtension::of`:
- `an_entry_right_but_for_its_extension_case_is_a_misnamed_extension`
  covers `07-a-web.MD`, `07-a-web.Md`, a level note `1.MD` and a report
  `cost.MD`.
- `a_name_that_would_not_be_an_entry_in_any_case_is_no_misnamed_extension`
  covers `notes.MD`, `.07-a-web.MD`, `.c.MD`, `07-a-web.levels/2-0.MD`
  and `07-a-web.md.invalid`. It also covers the exactly named
  `07-a-web.md`, `cost.md` and level note `1.md`.
- `a_misnamed_extension_whose_lower_case_name_is_taken_is_removed_or_merged`
  covers `07-a-web.MD` beside `07-a-web.md`.
- `a_misnamed_extension_s_lower_case_name_is_taken_only_by_an_exact_match`
  covers `07-a-web.MD` beside `07-a-web.Md`, each renamed, and
  `07-Hand Named.MD` beside `07-hand named.md`, renamed to
  `07-Hand Named.md` (D57).
- `is_finding_entry` and `is_report_entry` keep their behaviour until
  Phase 8. Until then, recognition applies `is_markdown_name` itself before
  the entry rules. That makes `findings/01-a-web.MD` and `reports/cost.MD`
  `Misnamed` in this phase.

**Refactor, green throughout:**
- `ConductTemplate::kind` returns `TopicMemberKind::…::name()`.
- `evidence` compares against `TopicMemberKind::LevelNote.name()`.
- `LEVEL_NOTE_KIND` goes.

#### 2. Recognition

**File**: `cli/research/src/topic/recognition.rs` (new,
`pub mod recognition;`)

**Tests first**:
- `each_kind_belongs_at_its_place_in_the_layout`
- `every_unrecognised_member_gets_its_own_reason`:
  - unparseable frontmatter gives `Unparseable`;
  - `kind: manifest` and `kind: bogus` give `NotAMemberKind`;
  - no `kind`, and no frontmatter, give `NoKind`;
  - `kind: finding` under `reports/` gives
    `Misplaced { Finding, Some("reports") }`;
  - `kind: report` at `brief.md` gives `Misplaced { Report, None }`;
  - `kind: outline` under `findings/` gives
    `Misplaced { Outline, Some("findings") }`.
- `a_name_its_kind_does_not_accept_is_misnamed`. Each of these gives
  `Misnamed { kind }`:
  - `kind: finding` at `findings/notes.md`;
  - `kind: level-note` at `findings/n.md`;
  - `findings/01-a-web.levels/2.md`;
  - `kind: outline` at `brief.md`;
  - `outline.MD` with `kind: outline`;
  - `findings/01-a-web.MD`;
  - `reports/cost.MD`.
- `a_level_note_whose_finding_is_absent_is_orphaned`
- `a_level_note_whose_finding_is_unrecognised_is_orphaned`
- `a_level_note_joins_a_finding_with_a_hand_written_name`
- `a_present_but_unrecognised_brief_or_outline_is_found`: covers
  `outline.MD` and `kind: brief` at `outline.md`.
- `a_missing_brief_or_outline_is_neither_recognised_nor_unrecognised`
- `a_recognised_outline_beside_a_misnamed_one_leaves_nothing_unrecognised_as_the_outline`
- `of_two_unrecognised_outlines_the_first_by_path_is_named`
- `level_notes_of_a_finding_are_in_lineage_order`
- `unrecognised_members_are_listed_by_path` (supplied in reverse order)
- `recognitions_keep_every_member_they_were_given`
- `each_reason_has_its_name`

Green:

```rust
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum UnrecognisedReason {
    Unparseable,
    NotAMemberKind { kind: String },
    NoKind,
    Misplaced { kind: TopicMemberKind, directory: Option<String> },
    Misnamed { kind: TopicMemberKind },
    Orphaned { finding_path: String },
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct UnrecognisedMember<'a> {
    pub member: &'a Member,
    pub reason: &'a UnrecognisedReason,
}

pub struct Recognitions { … }

impl Recognitions {
    #[must_use]
    pub fn of(members: &[Member]) -> Self { … }

    pub fn recognised(&self, kind: TopicMemberKind) -> impl Iterator<Item = &Member> { … }

    #[must_use]
    pub fn recognised_document(&self, document: RoundDocument) -> Option<&Member> { … }

    #[must_use]
    pub fn unrecognised_document(&self, document: RoundDocument) -> Option<UnrecognisedMember<'_>> { … }

    #[must_use]
    pub fn level_notes_of(&self, finding: &Member) -> Vec<&Member> { … }

    #[must_use]
    pub fn unrecognised(&self) -> Vec<UnrecognisedMember<'_>> { … }

    #[must_use]
    pub fn members(&self) -> &[Member] { … }
}
```

`UnrecognisedReason` gains `const fn name`.

`Recognitions::of` answers for the members it is given:
1. It judges each member by path and kind.
2. It marks orphans by rule 5.

`unrecognised_document(d)` returns a present member, by
`d.is_present_as`, only when no present member is recognised as `d`. When
several present members are unrecognised, it returns the first by path.

`members()` and `recognised(kind)` keep the order the members were given;
`unrecognised()` is sorted by path, and `level_notes_of` by lineage.

#### 3. Recognition against the path builders and the shape

**File**: `cli/research/tests/topic_set_shape.rs`

**Tests first**:
- `every_built_path_is_recognised_as_the_kind_it_was_built_as`.
  `every_built_path` becomes `every_built_member`, which pairs each path
  with its kind.
- `every_round_document_name_the_shape_admits_is_present`. It runs
  `RoundDocument::is_present_as` and `SET`'s matcher over the same
  candidate names (`outline.md`, `outline.MD`, `Outline.md`, `brief.Md`,
  `Brief.md`), and asserts that every name the shape admits is present.
- `a_stem_in_another_case_is_present_but_outside_the_shape`: `Outline.md`
  and `Brief.md` are present, and the shape admits neither.

### Success Criteria:

#### Automated Verification:

- [x] `mise run test:unit:cli --filter 'package(research)'` passes
  - 2026-12-14: 950 passed.
- [x] `mise run public-api:update`, and the diff holds additions only
  - 2026-12-14: each commit regenerated research's snapshot with the task's own `cargo public-api` command for that crate alone; `public-api:update` at the tip changed nothing. Only `research`'s snapshot changed, by 128 added lines.
- [x] `mise run` exits 0
  - 2026-12-14: exited 0 in 1136 s, changing no file, with no other cargo process sharing `cli/target`; no coverage clean was needed.

#### Manual Verification:

- [x] The snapshot diff was read and holds no removed or changed line.
  - 2026-12-14: read at each commit and across the phase: 128 added lines, none removed or changed.

---

## Phase 7: Outline, Focus Areas and Pairs

### Overview

Rounds and ticks; focus areas and finding places; the brief's profiles;
the finding order; pair states; the comparison table.

### Changes Required:

#### 1. Rounds and ticks

**File**: `cli/research/src/topic/outline.rs`

**Tests first**:
- `an_item_is_ticked_by_x_in_either_case`
- `an_item_belongs_to_the_round_heading_above_it`
- `items_before_any_round_heading_belong_to_no_round`
- `no_leading_group_appears_when_no_item_precedes_the_first_heading`
- `each_round_heading_starts_a_group_in_written_order`
- `a_heading_that_names_no_number_starts_no_group`
- `a_checkbox_under_a_later_heading_joins_the_last_round`

Green:
- `OutlineItem` gains private `round` and `ticked`, with accessors.
- `Outline` gains `rounds() -> impl Iterator<Item = OutlineRound<'_>>`.
- The existing tests stay green.

#### 2. Focus areas and finding places

**File**: `cli/research/src/topic/focus_area.rs` (new, `pub mod focus_area;`)

**Tests first**:
- `items_asking_one_question_form_one_focus_area` (rounds 3 then 1 give
  `[1, 3]`)
- `a_focus_area_asked_twice_in_one_round_lists_that_round_once`
- `focus_areas_are_in_order_of_first_appearance`
- `a_focus_area_lists_its_profiles_in_order_of_first_appearance`
- `a_focus_area_asked_only_before_any_heading_has_no_rounds`
- `every_outline_item_is_yielded_with_its_focus_area`
- `a_finding_belongs_to_the_focus_area_its_question_equals_after_folding`
- `a_finding_whose_question_no_item_asks_is_unmatched`
- `a_finding_asking_no_question_is_unmatched`
- `a_finding_naming_a_profile_its_focus_area_does_not_assign_is_unassigned`
- `a_finding_naming_no_profile_belongs_and_is_unassigned`
- `a_focus_area_places_findings_as_the_comparison_table_says` (with a
  row-count guard)

Green:

```rust
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub struct FocusAreaIndex(pub usize);

pub struct FocusArea { … }

impl FocusArea {
    #[must_use]
    pub fn question(&self) -> &str { … }

    #[must_use]
    pub fn rounds(&self) -> &[u32] { … }

    #[must_use]
    pub fn profiles(&self) -> &[String] { … }

    #[must_use]
    pub fn assigns(&self, profile: &str) -> bool { … }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum FindingPlace {
    InFocusArea { index: FocusAreaIndex, unassigned_profile: bool },
    Unmatched,
}

pub struct PlacedItem<'a> {
    pub item: &'a OutlineItem,
    pub focus_area: FocusAreaIndex,
}

pub struct PlacedRound<'a> {
    pub number: Option<u32>,
    pub items: Vec<PlacedItem<'a>>,
}

pub struct FocusAreas<'a> { … }

impl<'a> FocusAreas<'a> {
    #[must_use]
    pub fn of(outline: &'a Outline, unicode: &dyn UnicodeText) -> Self { … }

    pub fn rounds(&self) -> impl Iterator<Item = PlacedRound<'a>> + '_ { … }

    #[must_use]
    pub fn place(
        &self,
        question: Option<&str>,
        source_profile: Option<&str>,
        unicode: &dyn UnicodeText,
    ) -> FindingPlace { … }

    pub fn iter(&self) -> impl Iterator<Item = &FocusArea> { … }
}
```

`FocusAreas` borrows the outline it was built from and records each item's
index while grouping. `rounds()` yields each item with that index, so no
caller can pair the items with a different outline.

#### 3. The brief's profiles

**File**: `cli/research/src/topic/brief.rs` (new, `pub mod brief;`)

**Tests first**:
- `a_brief_naming_no_profiles_lists_only_the_default_profile`
- `an_empty_profile_list_lists_no_profile`
- `a_listed_profile_is_listed`

**Green**: `BriefProfiles`, with `read`, `lists` and `profiles`.

#### 4. The finding order

**File**: `cli/research/src/topic/finding_order.rs` (new,
`pub mod finding_order;`)

**Tests first**:
- `findings_read_by_round_then_path`
- `a_finding_without_a_readable_round_reads_last`

**Green**: `pub fn finding_order(a: &Member, b: &Member) -> Ordering`.

#### 5. Pair states

**File**: `cli/research/src/topic/pair_state.rs` (new, `pub mod pair_state;`)

`outline::Pair` stays the planner's pair, keyed on the raw question.
`FocusAreaPair` is the reading's pair, keyed on the focus area.

**Tests first**:
- `an_answered_pair_is_researched_even_when_the_brief_omits_its_profile`
- `an_unanswered_pair_whose_profile_the_brief_omits_is_skipped`
- `an_unanswered_pair_whose_profile_the_brief_lists_is_outstanding`
- `a_pair_lists_the_findings_that_answer_it_in_finding_order`
- `a_finding_naming_no_profile_answers_no_pair`
- `each_focus_area_has_one_pair_per_profile_in_written_order`
- `each_state_has_its_name`

Green:
- `PairState::{Researched, Outstanding, Skipped}`, with `const fn name`.
- `FocusAreaPair { focus_area, profile }`.
- `PairStates::of(&FocusAreas, &[(&Member, FindingPlace)], &BriefProfiles)`,
  with `state`, `findings` and `iter`.

A pair is:
- **researched** when some finding answers it;
- otherwise **skipped** when the brief does not list its profile;
- otherwise **outstanding**.

#### 6. The comparison table

**File**: `cli/research/tests/fixtures/question-comparisons.tsv`

```
# Whether two outline or finding questions compare equal after NFKC
# folding and whitespace collapsing. ␠ is a space. Every row must fold
# the same through FakeUnicode as through the real tables.
first	second	verdict
How do agents plan?	␠␠How do␠␠agents plan?	equal
Ａre plans revised?	Are plans revised?	equal
How do agents plan?	how do agents plan?	unequal
How do agents plan?	How do agents plan.	unequal
How do agents plan？	How do agents plan?	equal
```

**File**: `cli/research/src/topic/plan.rs` (tests module)

**Test first**: `a_finding_answers_an_item_exactly_when_the_comparison_table_says_their_questions_are_equal`.
It reads the table with `include_str!`, through `FakeUnicode`, and asserts
that the table holds exactly five rows.

### Success Criteria:

#### Automated Verification:

- [x] `mise run test:unit:cli --filter 'package(research)'` passes
  - 2026-12-14: 987 passed.
- [x] `mise run public-api:update`, and the diff holds additions only
  - 2026-12-14: each commit regenerated research's snapshot with the task's own `cargo public-api` command for that crate alone; `public-api:update` at the tip changed nothing. Only `research`'s snapshot changed, by 151 added lines.
- [x] `mise run` exits 0
  - 2026-12-14: exited 0 in 986 s, changing no file; no coverage clean was needed.

#### Manual Verification:

- [x] The snapshot diff was read and holds no removed or changed line.
  - 2026-12-14: read at each commit and across the phase: 151 added lines, none removed or changed. `Outline::highest_round` kept its `const fn` signature by keeping its stored field.

---

## Phase 8: `conduct` and the Consultation Gate Follow Recognition

### Overview

This is a user-visible change in four parts:
- `conduct` and `research topic counts` read findings and reports only
  with a lower-case `.md` extension.
- `conduct` stops on an entry whose extension case is wrong, rather than
  read around it or write over it.
- `conduct` and the `ask`/`report` gate choose the brief and the outline
  through `RoundDocuments`.
- When either is present but unrecognised, `conduct` warns about the brief
  and stops on the outline, and the gate refuses.

### Changes Required:

#### 1. The entry rules take an exact `.md`

**Files**: `cli/research/src/topic/layout/entry.rs` and `counts.rs`

**Tests first.** Each existing test is inverted:
- `entry.rs:50` becomes `a_finding_entry_needs_a_lower_case_md_extension`:
  `07-a-web.MD` is no finding entry.
- `entry.rs:68-72`
  (`a_finding_entry_names_its_stem_whatever_its_extension_s_case`) becomes
  `a_finding_entry_with_an_upper_case_extension_names_no_stem`.
- `a_report_entry_needs_a_lower_case_md_extension` is new.
- `counts.rs:352-357` (`a_markdown_extension_counts_in_any_case`) becomes
  `an_upper_case_extension_is_not_counted`.

**Green**:
- `is_finding_entry` and `is_report_entry` use `is_markdown_name`.
- Recognition drops its own `is_markdown_name` check from Phase 6, in
  `recognition.rs`'s `belongs_at` for findings and reports, and relies on
  the entry rules. The Phase 6 tests stay green.

#### 2. The round's documents

**File**: `cli/research/src/topic/round_documents.rs` (new,
`pub mod round_documents;`)

**Tests first**:
- `a_recognised_brief_and_outline_are_read_and_nothing_is_unread`
- `a_missing_brief_or_outline_reads_as_absent_and_nothing_is_unread`
- `an_unrecognised_brief_lists_only_web_and_is_unread_as_the_brief`
- `an_unrecognised_outline_plans_no_item_even_with_text_and_is_unread_as_the_outline`
- `outline_text_without_a_recognised_outline_is_ignored`
- `a_recognised_outline_without_text_is_unreadable`
- `a_recognised_outline_s_items_keep_their_line_in_the_whole_file`
- `an_unread_document_whose_exact_name_is_taken_is_to_be_removed_or_merged`:
  `outline.MD` with `kind: outline` beside `outline.md` with
  `kind: brief` is to be removed or merged into `outline.md`, while
  `outline.MD` alone is to be renamed; the same for the brief
- `each_reason_gives_its_document_remedy`, a table over (document,
  reason, exact name taken), one row per row of Phase 8 §7's wording
  table
- `each_standing_and_remedy_has_its_name`

Green:

```rust
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum DocumentRemedy {
    FixFrontmatter,
    AddKind,
    SetKind,
    RenameTo(String),
    RemoveOrMergeInto(String),
}

impl DocumentRemedy {
    #[must_use]
    pub fn of(document: RoundDocument, reason: &UnrecognisedReason, exact_name_taken: bool) -> Self { … }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct UnreadDocument {
    pub document: RoundDocument,
    pub path: String,
    pub reason: UnrecognisedReason,
    pub remedy: DocumentRemedy,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum OutlineText {
    Absent,
    Unreadable,
    Read(String),
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum OutlineStanding {
    Recognised { path: String, readable: bool },
    Unrecognised { path: String, reason: UnrecognisedReason, remedy: DocumentRemedy },
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum BriefStanding {
    Recognised { path: String },
    Unrecognised { path: String, reason: UnrecognisedReason, remedy: DocumentRemedy },
}

pub struct RoundDocuments { … }

impl RoundDocuments {
    #[must_use]
    pub fn of(recognitions: &Recognitions, outline: OutlineText) -> Self { … }

    #[must_use]
    pub fn brief_profiles(&self) -> &BriefProfiles { … }

    #[must_use]
    pub fn outline(&self) -> &Outline { … }

    #[must_use]
    pub fn brief_standing(&self) -> Option<&BriefStanding> { … }

    #[must_use]
    pub fn outline_standing(&self) -> Option<&OutlineStanding> { … }

    #[must_use]
    pub fn unread(&self) -> Vec<UnreadDocument> { … }
}
```

- **Outline text.** `OutlineText::Read` holds the whole file, so item lines
  count from its first line.
- **Unread documents.** `unread()` is derived from the two standings.
- **The remedy.** `DocumentRemedy::of` is the one place the fix for an
  unread document is chosen:
  - `FixFrontmatter` for `unparseable`;
  - `AddKind` for `no-kind`;
  - `SetKind` for `not-member-kind`, `misplaced`, `misnamed` under
    another kind, and `orphaned`, which a top-level brief or outline
    cannot be but the match still covers;
  - `RenameTo` for `misnamed` under its own kind when its exact name is
    free;
  - `RemoveOrMergeInto` when that name is taken.

  The exact name is taken when another present member holds it.
- **Names.** `BriefStanding`, `OutlineStanding` and `DocumentRemedy` each
  have a `const fn name`.

#### 3. The planner and when `conduct` stops

**File**: `cli/research/src/topic/plan.rs`

**Tests first**:
- `an_unread_outline_raises_no_unmatched_finding`
- `an_unread_brief_still_warns_unmatched_findings`
- `the_plan_carries_its_unread_documents`
- `an_unread_outline_stops_conduct`
- `an_unread_brief_does_not_stop_conduct`
- `a_misnamed_extension_stops_conduct_naming_each_rename`
- `misnamed_extensions_stop_conduct_before_an_unread_outline`
- `misnamed_extensions_are_stopped_in_set_relative_path_order`, with a
  level note and a finding whose path order differs from the order they
  are read in
- `nothing_stops_conduct_when_every_document_is_read`

Green:

`MisnamedExtension` comes from `layout::entry` (Phase 6).

```rust
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ConductStop {
    OutlineNotRead(UnreadDocument),
    MisnamedExtensions(Vec<MisnamedExtension>),
}

impl RoundInputs {
    #[must_use]
    pub fn stop(&self) -> Option<ConductStop> { … }
}
```

- `RoundInputs` gains `pub unread: Vec<UnreadDocument>` and
  `pub misnamed_extensions: Vec<MisnamedExtension>`. `RoundPlan` gains
  `pub unread`, which `RoundPlan::of` copies across.
- An unread document is a typed record, not a `Warning`.
- When the outline was not read, the planner raises no `UnmatchedFinding`.
- `stop()` is the rule from edge rules 9 and 10:
  - misnamed extensions first, sorted by set-relative path;
  - then an unread outline;
  - an unread brief never stops `conduct`.
- Every construction site gains the two empty fields.

#### 4. `research-adapters` reads only what it may

**File**: `cli/research-adapters/src/topic.rs`

**Tests first.** The first three pin today's behaviour:
- `a_missing_brief_lists_only_web`
- `a_brief_naming_no_profiles_lists_only_web`
- `a_brief_listing_no_profile_lists_none`
- `a_brief_without_its_kind_is_not_read_and_lists_only_web`
- `an_outline_without_its_kind_is_not_read`
- `an_upper_case_outline_extension_is_unread_as_misnamed`
- `an_outline_whose_stem_differs_in_case_is_absent`
  - 2026-12-14: built as
    `an_outline_whose_stem_differs_in_case_is_unread_as_misnamed`. Under
    D9 and ADR-0082 an `Outline.md` is present as the outline, and §5's
    `an_outline_whose_stem_differs_in_case_stops_conduct_naming_the_rename`
    stops `conduct` on it, so the name above predates D9.
- `a_stray_unreadable_top_level_file_is_not_read`
- `a_finding_with_an_upper_case_extension_is_a_misnamed_extension`
- `a_level_note_or_report_with_an_upper_case_extension_is_a_misnamed_extension`
- `a_misnamed_extension_whose_lower_case_twin_is_listed_is_to_be_removed_or_merged`
  (on the case-sensitive `StubFs`, so it runs on any host)
- `a_case_variant_outline_beside_a_taken_exact_name_is_to_be_removed_or_merged`:
  on `StubFs`, `Outline.md` with `kind: outline` beside `outline.md` with
  `kind: brief` is unread as the outline, with its exact name taken

Each test asserts that `unread` and `misnamed_extensions` are empty
wherever nothing is wrong.

Green:
- **The brief and the outline.** `read_round_inputs` lists the top-level
  entries and reads only those for which `RoundDocument::is_present_as`
  holds. It builds `Member`s through `Member::of`, forms
  `Recognitions::of`, keeps the whole text of the recognised outline, and
  takes `RoundDocuments::of`. `RoundInputs::source_profiles` takes
  `brief_profiles().profiles()`, and `RoundInputs::outline` its
  `outline()`.
- **Misnamed extensions.** `read_findings`, the planner's level-note walk
  and a new files-only listing of `reports/` call
  `MisnamedExtension::of(directory, name, siblings)` on each entry, passing
  the names from that same listing.
- **Read failures.** A read failure still propagates, so
  `consultable_fails_when_an_open_set_s_plan_cannot_be_read` stays green.
- **Fixtures.** Any fixture without `kind` gains it.

#### 5. `conduct` stops before any spawn

**File**: `cli/research-cli/src/topic_command.rs`

**Tests first** (in `cli/research-cli/tests/topic_outstanding.rs`, through
`tests/topic_project/mod.rs`). Each runs `--start` against a set with no
prior ledger, unless it says otherwise.
- `an_outline_without_its_kind_stops_conduct_before_the_run_starts`. It
  asserts:
  - a non-zero exit;
  - the line
    `E_TOPIC_RESEARCH_OUTLINE_NOT_READ: {set}/outline.md was not read: it names no kind; add 'kind: outline' to its frontmatter, then re-run conduct`;
  - no ledger file;
  - a set tree byte-identical to before.
- `a_finding_with_an_upper_case_extension_stops_conduct_before_the_run_starts`.
  The set holds only `findings/07-a-web.MD` beside `findings/07-a-openalex.md`,
  with no lower-case twin, so the test runs on macOS. It asserts:
  - the line
    `E_TOPIC_RESEARCH_MISNAMED_EXTENSION: {set}/findings/07-a-web.MD has an extension that is not lower-case .md and was not read; rename it to 07-a-web.md, then re-run conduct`;
  - no ledger;
  - an unchanged tree.
- `two_misnamed_extensions_are_named_in_one_line_in_path_order`. One sits
  under `findings/` and one under `reports/`, and one of the two names is
  taken. The line pins one remedy per entry, `; `-joined in path order,
  with absolute paths:
  `E_TOPIC_RESEARCH_MISNAMED_EXTENSION: entries whose extension is not lower-case .md were not read: {set}/findings/07-a-web.MD, rename it to 07-a-web.md; {set}/reports/cost.MD, remove it or merge it into cost.md; then re-run conduct`.
  - 2026-12-14: built with both entries renamed. A lower-case twin beside
    `cost.MD` cannot exist on a case-insensitive filesystem, so a CLI test
    planting one cannot run on macOS. The joined line with one remedy of
    each kind is pinned instead by `plan_wording`'s
    `the_misnamed_extension_line_is_worded_in_both_remedies`, and the taken
    name by `research-adapters`' StubFs test.
- `an_outline_whose_stem_differs_in_case_stops_conduct_naming_the_rename`
  plants `Outline.md` with `kind: outline`. It asserts the line
  `E_TOPIC_RESEARCH_OUTLINE_NOT_READ: {set}/Outline.md was not read: it is not named exactly outline.md; rename it to outline.md, then re-run conduct`,
  no ledger and an unchanged tree.
- `a_brief_whose_stem_differs_in_case_is_warned_in_the_plan` plants
  `Brief.md` with `kind: brief`, and asserts its warning and that only
  `web` is researched.
- `a_continued_run_stops_when_its_outline_loses_its_kind`. The run is
  continued with `--run`, and the stored ledger is byte-identical.
- `a_brief_without_its_kind_is_warned_in_the_plan`. The JSON `warnings`
  and the stderr relay of `printed_warnings` both hold
  `brief.md was not read: it names no kind, so only web is researched, and ask and report will refuse until it is fixed; add 'kind: brief' to its frontmatter`,
  and only `web` is researched.

Green:
- `planned` calls `inputs.stop()` straight after `read_round_inputs`, before
  any ledger work, and maps the result to the coded error.
- `plan_wording` adds an unread brief to the plan's `warnings` and to
  `printed_warnings`.

#### 6. The consultation gate

**File**: `cli/research/src/topic/consultation.rs`

**Tests first**:
- `a_plan_with_an_unread_document_is_refused_naming_it`
- `an_unread_document_is_refused_before_the_conducted_check`

Green:
- `Refusal` gains `DocumentsNotRead { unread }`.
- `judge` returns it straight after reading the plan, whenever
  `plan.unread` is not empty.
- The module doc names four gates: status, freshness, documents and
  conducted.

**File**: `cli/research-cli/src/consultable_command.rs`

**Test first** (in `topic_consultable.rs`, built with
`Project::multiround()` and `edit`):
`an_outline_without_its_kind_refuses_consultation`. It asserts the whole
verdict:

```json
{ "consultable": false, "gate": "documents",
  "unread": [ { "path": "<absolute path to outline.md>",
    "document": "outline", "code": "no-kind",
    "message": "outline.md was not read: it names no kind",
    "recovery": "add 'kind: outline' to its frontmatter" } ] }
```

A second test, `a_brief_and_outline_without_their_kind_refuse_with_both_in_order`,
asserts the whole verdict, with the brief before the outline.

A third, `a_finding_counted_under_the_old_extension_rule_is_refused_as_stale`,
plants `findings/10-x-web.MD` that the manifest's `finding_count`
includes, and asserts refusal at the freshness gate, as rule 10 says.

Each unread entry carries five fields:
- `path` is absolute, as the verdict's other paths are;
- `document` is `brief` or `outline`;
- `code` is the domain reason's `name()`. Reason codes keep the research
  domain's kebab-case names, which the reading and the CLI share, and the
  docs-site reference says so;
- `message` holds the prose, naming the document set-relatively;
- `recovery` holds the remedy as a lower-case clause, with values in
  single quotes, as the CLI quotes them. It joins its message, unlike
  `held_back`'s standalone `recoveries` sentences, and the docs-site
  reference notes the difference.

#### 7. Wording

**File**: `cli/research-cli/src/plan_wording.rs`

**Test first**: `each_document_and_reason_is_worded_with_its_fix`, a table
over unread documents. The cause is worded from the reason, and the fix
from the `DocumentRemedy` the document carries; `plan_wording` chooses
neither:

| Reason | Cause | Fix |
|---|---|---|
| unparseable | its frontmatter cannot be parsed | fix its frontmatter |
| no-kind | it names no kind | add 'kind: {document}' to its frontmatter |
| not-member-kind | it has kind '{kind}' | set 'kind' to '{document}' |
| misplaced | it has kind '{kind}' | set 'kind' to '{document}' |
| misnamed, own kind, exact name free | it is not named exactly {document}.md | rename it to {document}.md |
| misnamed, own kind, exact name taken | it is not named exactly {document}.md | remove it or merge it into {document}.md |
| misnamed, another kind | it has kind '{kind}' | set 'kind' to '{document}' |
| orphaned, unreachable for a brief or outline | it has kind 'level-note' | set 'kind' to '{document}' |

Each row is the literal output. The message is `{path} was not read:
{cause}`. Its `{path}` is absolute in a coded error, as the CLI's other
coded errors are, and set-relative in `conduct`'s warning and in the
gate's `message`. A second test, `the_misnamed_extension_line_is_worded_in_both_remedies`,
pins `E_TOPIC_RESEARCH_MISNAMED_EXTENSION` for `RenameTo` and for
`RemoveOrMergeInto`.

Only `conduct`'s brief warning carries a consequence: "so only `web` is
researched, and ask and report will refuse until it is fixed". The coded
error and the gate's message carry none.

#### 8. The skill, its evals and the research reference

**File**: `skills/research/research-topic/SKILL.md`

**Tests first** in `tests/unit/tasks/test_research_structure.py`:
- extend `test_consulting_takes_its_verdict_from_consultable` with
  `documents`, and expect a count of 4;
- `test_a_document_not_read_has_its_own_row`;
- `test_an_outline_not_read_has_its_own_row`;
- `test_a_misnamed_extension_has_its_own_row`;
- `test_the_unread_brief_row_matches_a_case_variant_brief`, with a
  `Brief.md` warning line;
- `test_the_skipped_pair_row_points_at_an_unread_brief`;
- `test_the_conduct_precondition_leaves_recognition_to_conduct`, which
  checks that the precondition sentence names no `kind`.

Changes:
- **The failure table** gains three rows:
  - rows keyed on `E_TOPIC_RESEARCH_OUTLINE_NOT_READ` and on
    `E_TOPIC_RESEARCH_MISNAMED_EXTENSION`, placed before the generic
    `E_*` row (`:711`), so they take precedence;
  - a row keyed on a warning holding both `was not read:` and `so only web
    is researched`, above the catch-all, so it also matches a `Brief.md`
    or `brief.MD` warning, which names the member's own path;
  - each giving its fix, both remedies included for the misnamed
    extension.

  The two row tests assert the placement.
- **The "a skipped pair" row** (`:733`) gains "or, when `brief.md` was not
  read, fix the brief first".
- **Halting failures** (`:737-749`) is untouched. Step 2's non-zero-exit
  rule covers both coded errors, and step 7 is not reached.
- **The `conduct` precondition** (`:142-144`) keeps "an `outline.md` with
  at least one focus area". It adds that whether the outline is recognised
  is `conduct`'s to judge, and that its coded error is relayed verbatim.
- **Gate count.** "Three gates in order" (`:150-152`, `:908-910`) becomes
  four: status, freshness, documents and conducted.
- **The documents gate's verbatim template** follows the conducted gate's
  split:

  ```text
  {verb} refused: {slug}'s {brief was|outline was|brief and outline were} not read.
  - {message}; {recovery}.
  Fix {it|them} as above, then {verb} {slug} {question} again.
  ```

  Each item line is filled from one `unread` entry's own `message` and
  `recovery`, as the verdict carries them. Its bullet states three rules:
  - there is one item line per `unread` entry;
  - the brief comes before the outline;
  - the headline names exactly the documents listed.

  A `formats` unit case renders all three headline forms, and rejects a
  mismatched "brief were". Agreement between the headline and its items
  is left to the judge, and the bullet says so.
- **`synthesise`** (`:753-756`) cites only findings named with a
  lower-case `.md` extension. A structure test pins the sentence.

**Files**: `tasks/eval/ask_and_report/`
- `formats.py`:
  - add `documents` to `RefusalGate` and `REFUSALS`;
  - add the formats `DOCUMENTS_REFUSAL`, `DOCUMENTS_ITEM` and
    `DOCUMENTS_AGAIN`.
- `scenarios.py`: add `documents` to `Gate`.
- `preflight.py`: add a `case "documents"` arm to `gate_of`.
- `layout.py`: `is_finding` tests an exact `name.endswith(".md")`, so it
  mirrors the CLI.

**Tests first** in `tests/`:
- a `gate_of` case;
- `test_every_judged_ask_format_appears_in_the_skill` covers the new
  lines, and `ASK_FORMATS` in `test_research_structure.py` gains
  `DOCUMENTS_ITEM` and `DOCUMENTS_AGAIN`;
- `test_the_shipped_scenarios_plan_every_acceptance_session` lists G5 and
  the new total;
- `test_ask_and_report_layout.py`: `findings/07-a-web.MD` moves into
  `test_anything_else_is_no_finding`;
- `tests/integration/eval-fixtures/test_reference_corpus.py:68-98`
  (`test_the_harness_takes_as_findings_what_the_cli_does`) also plants
  `findings/10-x-web.MD`, so the parity test can go red. It first asserts
  `verdict["consultable"] is True`, so a refusal is reported as a refusal.

Each G5 scenario has `times: 3`, so G5 adds 6 sessions and the total
becomes 125. The duration estimate grows in proportion. The new total
also goes into `tests/unit/tasks/test_ask_and_report_runs.py:130-131`,
`tasks/README.md:894` and `mise.toml`'s `eval:ask-and-report` description.

**File**: `skills/research/research-topic/evals/scenarios/g5-documents-gate.json`
(new, family `G5`, "The documents gate"). It follows the one-file-per-family
convention and holds `g5-outline-without-kind-ask` and
`g5-outline-without-kind-report`. Each expects the documents gate, with:
- `names`: `outline.md was not read`;
- `omits`: `is not fully conducted`, `synthesis is stale` and
  `needs synthesised or complete`.

**File**: `docs-site/src/content/docs/research.md`
**Changes**:
- `consultable`:
  - "three gates in order" (`:1188-1196`) becomes four, with the documents
    gate between freshness and conducted;
  - the `gate` sentence (`:1222`) adds `documents`;
  - a `documents` verdict example, with its `unread` fields, goes beside
    the others (`:1211-1219`).
- `outstanding`'s error table (`:1005-1020`) gains
  `E_TOPIC_RESEARCH_OUTLINE_NOT_READ` and
  `E_TOPIC_RESEARCH_MISNAMED_EXTENSION`.
- The `counts` rule (`:1118-1124`) says a lower-case `.md` extension,
  replacing "the extension in any case".
- `outstanding` (`:846-874`) says that an unrecognised brief is reported
  in `warnings` and on stderr, and that only `web` is then researched.
- The read-order paragraph (`:1237-1242`) says that, past the freshness
  gate, `consultable` reads the brief, the outline and the profiles, and
  the documents gate judges the brief and outline before the conducted
  gate.
- The `consultable` section says reason codes are the research domain's
  kebab-case names.
- Its stability sentence, "its JSON only ever gains fields" (`:1244`),
  adds that `gate` may gain values, each with its own fields, and that a
  consumer treats an unknown gate as a refusal.

#### 9. The CHANGELOG

**File**: `CHANGELOG.md`
**Changes**: Add one entry under `[Unreleased]` → `### Breaking`, in the
section's shape: one bold-led bullet with at most one nested level, each
command named in full.

- **Research documents are read only at their exact name, with a
  lower-case `.md` extension, and the brief and the outline only when
  each is recognised.**
  - `/accelerator:research-topic conduct` stops with
    `E_TOPIC_RESEARCH_MISNAMED_EXTENSION` when a finding, level note or
    report has another extension case, naming each entry and its remedy.
  - `accelerator research topic counts` no longer counts such a file, so
    a manifest count that included one reads as stale at the freshness
    checks of `finalise`, `ask` and `report`; `synthesise` re-stamps the
    counts without it.
  - For an unrecognised brief, `conduct` warns; for an unrecognised
    outline, it stops with `E_TOPIC_RESEARCH_OUTLINE_NOT_READ`; and
    `/accelerator:research-topic ask` and `report` are refused at a new
    documents gate.
  - A brief or outline whose stem differs in case (for example
    `Outline.md`), formerly read on macOS, is now misnamed: `conduct`
    warns or stops, and `ask` and `report` are refused, each naming the
    rename. On a case-sensitive filesystem the skill finds no
    `outline.md` and refuses `conduct` itself.

Also amend the unreleased `consultable` entry (`:746-749`) to name four
gates.

### Success Criteria:

#### Automated Verification:

- [x] `mise run test:unit:cli --filter 'package(research) | package(research-adapters) | package(research-cli)'` passes
  - 2026-12-14: `research-cli`'s package is named `accelerator-research`, so the filter was run as `package(research) | package(research-adapters) | package(accelerator-research)`: 1815 passed.
- [x] `mise run test:unit:tasks` passes
  - 2026-12-14: 6219 passed.
- [x] `mise run docs:check` passes
- [x] `mise run test:integration:eval-fixtures --filter test_the_harness_takes_as_findings_what_the_cli_does` passes
  - 2026-12-14: 3 passed, and failed with the harness's old any-case rule restored. The whole lane, which also runs every scenario's set-up and gate, G5 included, passed: 198.
- [x] `mise run public-api:update`, and the diff holds additions only
  - 2026-12-14: each commit regenerated research's snapshot with the task's own `cargo public-api` command for that crate alone; `public-api:check` passed in the full run. Only `research`'s snapshot changed, by 113 added lines.
- [x] `mise run` exits 0
  - 2026-12-14: exited 0 in 1102 s, with no other cargo process sharing `cli/target`; it reformatted one Python test string. That join and two over-width lines were then folded into the commits that introduced them, with the tip's tree unchanged, and each Phase 8 commit passes `cargo fmt --check`, ruff format and lint, the 80-column check and `cargo metadata --locked` on its own. After D57 superseded D30, `mise run` exited 0 again in 1204 s, changing no file. No coverage clean was needed.

#### Manual Verification:

- [x] The snapshot diff was read and holds no removed or changed line. `Refusal::DocumentsNotRead` and the new `RoundInputs` and `RoundPlan` fields have their match and construction sites updated, and the changed meaning of `is_finding_entry` and `is_report_entry`, which the diff cannot show, is pinned by the inverted tests of §1.
  - 2026-12-14: 113 added lines, none removed or changed. `consultable_command.rs` is the one match on `Refusal`; the `RoundPlan` literals in `window.rs` and `consultation.rs`'s tests, and the `RoundInputs` literals in `research-adapters` and `plan.rs`'s tests, gained the new fields.
- [x] On a copy of the eval sample with `kind` removed from `outline.md`, `conduct` stops with the coded error and no manifest edit, and `ask` is refused at the documents gate.
  - 2026-12-14: at the CLI, `topic outstanding --start` exited 1 with `E_TOPIC_RESEARCH_OUTLINE_NOT_READ` and left every file byte-identical, and `topic consultable` refused at the `documents` gate. Through the skill, driven headlessly with `claude -p` and the eval harness's flags (Claude Code 2.1.341): `/accelerator:research-topic conduct llm-agent-planning` relayed the coded line verbatim, spawned nothing and changed no file, `manifest.md` included; `/accelerator:research-topic ask llm-agent-planning How do LLM agents plan multi-step tasks?` printed the documents gate's three lines exactly as the template words them and changed no file. The live `mise run eval:ask-and-report` passed all 125 sessions in 881 s, G5's six among them, with none failed or errored.

---

## Phase 9: The Topic Reading, the Set Page Document and the Topic Page

### Overview

`TopicReading::of` composes the rules from Phases 5–8 and adds the summary,
the member the set opens on, each finding's depth, each level note's
level, each report's coverage and the set's title, so that it carries
every fact the topic page shows. `corpus` gains the
set page document and the `SetPresenter` port. `research-views` lays the
topic reading out as the topic page, with the export's wording.

### Changes Required:

#### 1. The summary

**File**: `cli/research/src/topic/reading/summary.rs` (new, `pub mod summary;`
in `reading.rs`)

**Tests first**:
- `the_summary_counts_a_pair_asked_in_two_rounds_once`. The export's
  outline summary was corrected to count each pair once (review 2), so
  goldens follow this rule.
- `the_summary_counts_distinct_round_numbers_and_every_item`, counting
  the number of every round heading, an empty round's included

**Green**: `OutlineSummary { round_count, item_count, pair_count,
researched_pair_count }`, with `of(&Outline, &PairStates)`.

#### 2. The member the set opens on, depth, level, coverage and title

**File**: `cli/research/src/topic/opening.rs` (new, `pub mod opening;`)

**Tests first**, each moved from a PP-1001 criterion:
- `a_set_opens_on_the_member_its_primary_names`
- `a_primary_naming_no_member_or_no_primary_opens_on_the_brief`
- `with_no_usable_primary_and_no_brief_the_set_opens_on_the_manifest`
- `an_untrusted_manifest_opens_on_the_brief_whatever_its_primary`
- `an_untrusted_manifest_without_a_brief_opens_on_no_member`
- `an_unrecognised_brief_md_is_still_opened_on`, under a trusted and
  under an untrusted manifest

- `a_primary_naming_the_manifest_opens_on_the_manifest`

**Green**: `opening_member(&ManifestStanding, members: &[Member],
root_path: &str) -> Option<String>`. It reads `primary` from the trusted
manifest, and opens on the member at `brief.md` whatever its
recognition, as PP-1002's rule says.

**File**: `cli/research/src/topic/tree.rs`. The research context already
has a depth: `tree::Depth`, which refuses 0, defaults to 1, and is read
through `levels()`. The reading reuses it rather than adding a second.

**Tests first**:
- `an_unstamped_depth_is_one`
- `a_stamped_depth_is_its_count`
- `an_unreadable_or_zero_depth_stamp_is_one`

**Green**: `Depth::of(StoredCount) -> Depth`: a stamped count of at least
1 is that depth, and anything else is the default.
- 2026-12-14: built as `Depth::of(&StoredCount)`, since a stored count is
  not `Copy`.

**File**: `cli/research/src/topic/level.rs` (new, `pub mod level;`)

**Tests first**:
- `an_unstamped_level_is_its_lineage_s_level`
- `a_stamped_level_is_its_count`, for a note whose stamp and lineage
  disagree
- `an_unreadable_or_zero_level_stamp_is_its_lineage_s_level`

**Green**: the domain newtype `Level`, read through `get()`, with
`Level::of(StoredCount, &Lineage) -> Level`.

**File**: `cli/research/src/topic/coverage.rs` (new, `pub mod coverage;`)

**Tests first**:
- `answered_and_partial_are_coverage`
- `any_other_value_is_unrecognised_keeping_its_text`, for `"bogus"`, a
  number, a boolean and a list, which keeps its structure kind's name
- `absent_or_null_coverage_is_none`
- `each_coverage_has_its_name`

**Green**: `Coverage::{Answered, Partial, Unrecognised(String)}`, with
`read(&StoredValue) -> Option<Coverage>` and `const fn name`.

**File**: `cli/research/src/topic/title.rs` (new, `pub mod title;`)

**Tests first**:
- `a_trusted_manifest_with_a_title_titles_the_set`
- `a_trusted_manifest_without_a_title_is_titled_by_the_set_id`
- `an_untrusted_manifest_is_titled_by_the_set_id_whatever_its_title`

**Green**: `set_title(&ManifestStanding, set_id: &str) -> String`, reading
the title the trusted manifest carries. `Manifest` gains
`title: Option<String>`, which `ManifestStanding::read` takes from the
manifest's `Fields`, so the scalar and blank rule lives once, in `Fields`.
`a_trusted_manifest_carries_its_title` sits beside
`a_trusted_manifest_carries_its_primary`.

**Files**: `cli/research/src/topic/frontmatter_key.rs` gains `DEPTH`,
`COVERAGE`, `LEVEL`, `FOLLOW_UPS`, `TITLE` and `DATE`.
`cli/research/src/topic/member.rs`'s `Fields` gains `depth: Depth`,
`level: StoredCount`, `coverage: Option<Coverage>`,
`follow_ups: Option<Vec<String>>`, `title: Option<String>` and
`date: Option<String>`, each read through its key and its rule. `Fields`
applies every rule that needs only the value, keeping the raw text
wherever a reason or fault must name it (`kind`, `status`); `level` stays
a stored count, because its rule needs the note's lineage. The title is
read through `StoredValue::rendered`, and the date as text. A blank
title, question or coverage is none, as the export reads them.
`fields_read_each_key_through_its_rule` is extended first, with
`a_follow_up_list_is_read_only_as_a_list_of_text`,
`a_blank_title_question_or_coverage_is_none_and_a_scalar_title_is_its_text`
and `a_date_is_read_only_from_text`. `research-adapters`' `topic.rs` still
spells `"depth"`, `"level"` and `"follow_ups"` itself, and takes them from
the new constants. `Frontmatter::Parsed` holds a `Box<Fields>` (D21), so a
test building parsed frontmatter by hand wraps its `Fields` in `Box::new`.

#### 3. The outline's round lines

**File**: `cli/research/src/topic/outline.rs`

**Tests first**:
- `the_round_lines_run_from_the_first_round_heading_to_the_last_item`,
  with an outline holding text before and after its rounds
- `the_round_lines_start_at_a_leading_item`, for leading items before
  round headings
- `an_outline_with_only_leading_items_has_round_lines`
- `leading_items_before_an_empty_round_heading_run_to_that_heading`, so
  the range never runs backwards
- `an_outline_without_items_has_no_round_lines`
- `a_trailing_empty_round_heading_is_inside_the_round_lines`
- `round_lines_count_a_crlf_line_once`

**Green**: `Outline::round_lines(&self) -> Option<RangeInclusive<usize>>`,
from the first line of the earliest group (its first leading item, or
else its first round heading) to its last round heading or item,
whichever comes later, counted from 1 in the text it was given. It is `Some` whenever any group holds an item.
`Outline`'s private round groups, which Phase 7 keeps by number and first
item, gain each heading's line.

#### 4. The reading

**File**: `cli/research/src/topic/reading.rs` (new, `pub mod reading;`)

```rust
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct TopicReading {
    pub title: String,
    pub manifest: ManifestReading,
    pub brief: Option<BriefStanding>,
    pub outline: Option<OutlineStanding>,
    pub outline_presence: OutlinePresence,
    pub summary: OutlineSummary,
    pub rounds: Vec<RoundReading>,
    pub round_lines: Option<RangeInclusive<usize>>,
    pub focus_areas: Vec<FocusAreaReading>,
    pub unmatched_findings: Vec<UnmatchedFindingReading>,
    pub finding_count: usize,
    pub unrecognised_members: Vec<UnrecognisedMemberReading>,
    pub synthesis: Option<SynthesisReading>,
    pub reports: Vec<ReportReading>,
    pub members: Vec<MemberReading>,
    pub opening_member: Option<String>,
}

pub struct ManifestReading { pub path: String, pub standing: ManifestStanding }
pub struct RoundReading { pub number: Option<u32>, pub items: Vec<ItemReading> }
pub struct ItemReading { pub question: String, pub ticked: bool, pub focus_area: FocusAreaIndex, pub other_rounds: Vec<u32>, pub pairs: Vec<PairReading> }
pub struct PairReading { pub profile: String, pub state: PairState, pub finding_paths: Vec<String> }
pub struct FocusAreaReading { pub question: String, pub rounds: Vec<u32>, pub findings: Vec<FocusAreaFindingReading> }
pub struct FindingReading { pub path: String, pub round: Option<u32>, pub profile: Option<String>, pub depth: Depth, pub level_notes: Vec<LevelNoteReading> }
pub struct FocusAreaFindingReading { pub finding: FindingReading, pub unassigned_profile: bool }
pub struct UnmatchedFindingReading { pub finding: FindingReading, pub question: Option<String> }
pub struct LevelNoteReading { pub path: String, pub lineage: Lineage, pub level: Level, pub question: Option<String>, pub follow_ups: Vec<String> }
pub struct UnrecognisedMemberReading { pub path: String, pub reason: UnrecognisedReason }
pub struct SynthesisReading { pub path: String, pub staleness: Option<Staleness> }
pub struct ReportReading { pub path: String, pub question: Option<String>, pub staleness: Option<Staleness>, pub coverage: Option<Coverage> }
pub struct MemberReading { pub path: String, pub kind: Option<TopicMemberKind>, pub title: Option<String>, pub date: Option<String>, pub status: Option<String> }

impl TopicReading {
    #[must_use]
    pub fn of(
        set_id: &str,
        root: &Member,
        recognitions: &Recognitions,
        outline: OutlineText,
        unicode: &dyn UnicodeText,
    ) -> Self { … }
}
```

A level note's `follow_ups` is empty when it names none, or names them as
anything but a list of text. `members` lists every member in path order,
with its kind when it is recognised, and its own title, date and status,
so the page reads no kind from where a path happens to sit and no field
from the snapshot. An item's `other_rounds` are its focus area's rounds
other than its own, ascending: all of them for an item in the leading
group.

`of` is a sequence of calls:
1. `ManifestStanding::read`, with the root's path, and `set_title`.
2. `RoundDocuments::of(recognitions, outline)`.
3. `FocusAreas::of`, then `FocusAreas::rounds`.
4. `FocusAreas::place` for each recognised finding, their count, and
   `OutlinePresence::of` from the outline's standing and that count.
5. `Recognitions::level_notes_of`, with `LevelNoteEntry::parse` of each
   note's path below `findings/` for its lineage, and `Level::of` for its
   level.
6. `PairStates::of`.
7. `OutlineSummary::of`, and `Outline::round_lines`.
8. `Staleness`, under a trusted manifest only, and each report's
   `coverage`.
9. `opening_member`, with `Recognitions::members`.
10. `finding_order`, and path order, since `Recognitions` keeps its members
    in the order it was given them.

**File**: `cli/research/src/lib.rs`: extend the crate summary by one
clause, "…and reading a topic-research set as its topic reading". Soften the
ports sentence to "implemented by adapters such as `research-adapters`".

**File**: `cli/research/src/topic.rs`: the module doc's derive sentence
gains "which kind each member is, and the set's topic reading".

**Tests first.** Each is a criterion at domain level:
- `a_reopened_set_mid_round_reads_as_criterion_one` (1)
- `a_synthesised_set_covering_every_round_marks_nothing` (2)
- `a_reopened_set_marks_the_synthesis_but_not_the_report` and
  `a_set_behind_by_a_round_marks_both` (3)
- `an_openalex_finding_under_a_web_only_item_belongs_and_is_unassigned` and
  `two_web_findings_for_one_question_both_belong` (4)
- `a_finding_with_an_unknown_field_is_recognised_as_any_other` (5)
- `each_profiles_separator_assigns_the_named_profiles` and
  `an_item_with_no_profiles_suffix_assigns_web` (6)
- `a_profile_the_brief_omits_is_skipped_until_a_finding_answers_it` and
  `a_brief_naming_no_profiles_skips_every_profile_but_web` (7)
- `a_question_asked_in_two_rounds_is_one_focus_area_researched_in_both`
  (8). Its two items have different profiles, and each lists exactly its
  own pairs. A second case writes `web, openalex` in round 1 and
  `openalex, web` in round 3, and each item's pairs follow its own
  written order.
- `a_set_without_an_outline_leaves_every_finding_unmatched` and
  `an_unreadable_outline_is_marked_and_leaves_every_finding_unmatched` (9)
- `an_unrecognised_outline_is_marked_with_its_reason_and_leaves_every_finding_unmatched`
- `an_unrecognised_brief_is_marked_and_lists_only_web`
- `the_nine_unrecognised_members_each_carry_their_reason` (10). An
  upper-case-extension finding, which would answer an outstanding pair,
  leaves the pair outstanding.
- `level_notes_are_listed_in_lineage_order` and
  `a_finding_without_level_notes_lists_none` (11)
- `a_level_note_carries_its_lineage_level_question_and_follow_ups`, with
  one note unstamped and one whose `follow_ups` is not a list of text
- `a_report_carries_its_question_and_coverage`, for a report with and
  without a question
- `every_member_is_listed_in_path_order_with_its_kind_title_date_and_status`
- `an_item_lists_the_other_rounds_its_question_is_asked_in`, with an item
  in the leading group
- `a_synthesis_md_without_kind_is_no_synthesis_and_is_listed_unrecognised`
- `the_reading_is_titled_by_its_title_rule`, under a trusted and an
  untrusted manifest
- `an_untrusted_manifest_drops_status_and_marks_and_keeps_everything_else`
  (12), run over both of the criterion's inputs: unclosed frontmatter,
  and `status: bogus` beside a readable `round_count: 3` and a synthesis
  at `rounds_covered: 2`, which must carry no staleness
- `an_unmatched_finding_carries_its_depth_and_level_notes`
- `the_reading_carries_the_outline_s_round_lines`
- `the_manifest_reading_names_the_root_path`
- `a_trusted_set_without_a_synthesis_has_none`
- `a_finding_with_an_unreadable_round_has_none_and_reads_last`
- `unmatched_findings_and_reports_are_listed_by_path` (supplied in reverse
  order)
- `findings_carry_their_profile_and_depth_and_unmatched_findings_their_question_and_profile`
- `the_reading_opens_on_the_member_its_opening_rule_gives`

#### 5. The set page document and the port

**File**: `cli/corpus/src/set/page.rs` (new, `pub mod page;` in
`set.rs`). Plain Rust types, with no serde, following the spec's "Set
views" section element for element:

```rust
pub trait SetPresenter: Send + Sync {
    fn declaration(&self) -> &'static SetDeclaration;
    fn name(&self) -> &'static str;
    fn bodies_needed(&self, set: &SetSnapshot) -> Vec<String>;
    fn present(&self, set: &SetSnapshot, bodies: &Bodies) -> SetPageDocument;
}

pub struct SetSnapshot { pub set_id: String, pub root: MemberRecord, pub members: Vec<MemberRecord> }
pub struct MemberRecord { pub path: String, pub title: String, pub frontmatter: FrontmatterState }
pub struct Bodies(Vec<(String, BodyRead)>);
pub enum BodyRead { Read(String), Unreadable }

pub struct SetPageDocument {
    pub header: PageHeader,
    pub banner: Option<Notice>,
    pub default_member: Option<String>,
    pub sections: Vec<Section>,
    pub members: Vec<MemberPresentation>,
}
pub struct PageHeader { pub title: String, pub marks: Vec<Mark>, pub meta: Option<Text> }
pub struct Section { pub title: String, pub count: Option<u32>, pub note: Option<Text>, pub empty: Option<EmptyState>, pub content: SectionContent }
pub enum SectionContent { Groups(Vec<Group>), Entries(Vec<Entry>) }
pub struct EmptyState { pub title: String, pub body: Text }
pub struct Group { pub tag: Option<String>, pub heading: String, pub subheading: Option<String>, pub empty: Option<Text>, pub entries: Vec<Entry> }
pub struct Entry { pub href: Option<String>, pub label: Option<Text>, pub path: Option<String>, pub tag: Option<String>, pub tokens: Vec<Token>, pub marks: Vec<Mark>, pub notes: Vec<Text>, pub details: Option<Details>, pub reveal: Reveal, pub children: Vec<Entry> }
pub struct Token { pub style: TokenStyle, pub text: String }
pub enum TokenStyle { Emphasis, Muted, Mono }
pub struct Details { pub heading: String, pub items: Vec<Text> }
pub enum Reveal { WhileOpen, Always }
pub struct MemberPresentation { pub path: String, pub title: Option<String>, pub marks: Vec<Mark>, pub notes: Vec<Text>, pub body: MemberBody }
pub struct MemberBody { pub replacements: Vec<Replacement>, pub unreadable: Option<Notice> }
pub struct Replacement { pub first_line: usize, pub last_line: usize, pub block: Block }
pub enum Block { Checklist(Checklist) }
pub struct Checklist { pub summary: Option<Text>, pub groups: Vec<ChecklistGroup> }
pub struct ChecklistGroup { pub heading: Option<String>, pub items: Vec<ChecklistItem> }
pub struct ChecklistItem { pub checked: bool, pub tag: Option<String>, pub text: Text, pub meta: Vec<Text>, pub chips: Vec<Mark> }
pub struct Mark { pub tone: Tone, pub pip: Option<Pip>, pub text: String, pub detail: Option<String>, pub href: Option<String> }
pub enum Tone { Neutral, Quiet, Strong, Accent, Green, Amber, Red, Stage(Stage) }
pub enum Pip { Filled, Hollow, Faded }
pub struct Notice { pub tone: NoticeTone, pub title: Option<String>, pub body: Text, pub link: Option<Link> }
pub enum NoticeTone { Neutral, Warn, Error }
pub struct Text(pub Vec<Span>);
pub enum Span { Plain(String), Code(String), Link(Link) }
pub struct Link { pub href: String, pub text: String }
```

`FrontmatterState` is `corpus::frontmatter`'s own, not a copy. The
snapshot owns it, so the server clones each member's mapping per request;
sets are small, so this is accepted. `Stage`
admits 1 to 5 only, the size of the renderer's ordinal palette. `Tone`,
`Pip`, `TokenStyle`, `Reveal` and `NoticeTone` each have a `const fn
name`, the spec's spelling. Wherever the spec says "text", the model
holds `Text`.

`Bodies` answers `body(&self, path) -> Option<&BodyRead>`: `None` for a
path the presenter did not ask for, and `Some(Unreadable)` for one that
could not be read. `bodies_needed` names member paths drawn from the
snapshot. The route reads only those that are members of the set.

`corpus::set::page` gains intent-named constructors as tests demand them,
such as `Entry::link`, `Entry::note` and `Mark::new(tone, text)`, so a
presenter need not spell out every field.

**Tests first**:
- `each_tone_pip_style_reveal_and_notice_tone_has_its_name`
- `a_stage_admits_one_to_five_only`
- `bodies_find_a_read_body_by_path`
- `bodies_tell_a_path_not_asked_for_from_an_unreadable_one`

Run `mise run public-api:update` for `corpus`.

#### 6. The topic page

**File**: `cli/research-views/Cargo.toml` gains `research-declarations`
and `corpus`, which `TopicPresenter` first needs.
`research_views_reads_no_world` permits `corpus` and
`research_declarations` too.

`TopicPresenter` builds each member from its `MemberRecord` with
`research`'s `Member::of(&record.path, &record.frontmatter)`, so
`research-views` translates no frontmatter itself.

**File**: `cli/research-views/src/wording.rs`: the export's `RSET_LABELS`,
each a function of the domain value it words. Names of documents and
directories come from `research`'s layout constants, never from literals.
An unrecognised brief's or outline's remedy label is worded from the
standing's reason and its `DocumentRemedy` together, as "{cause}; {fix}",
as `plan_wording` joins its Cause and Fix columns: the fix comes from the
remedy, and the reason supplies the cause and any `kind` it names.
`labels.tsv`'s remedy rows are the seven rows of Phase 8 §7's table, plus
an `orphaned` row the match covers, each holding the export's
`documentRemedies` text.
- 2026-12-14, from Phase 8: `plan_wording` lives in `accelerator-research`
  (`cli/research-cli`), a composition root `research-views` may not depend
  on, so `research-views` words the cause and the fix itself. The cause
  for `misnamed` depends on whether the reason's kind is the document's
  own, the same comparison `DocumentRemedy::of` makes: "it is not named
  exactly {document}.md" when it is, "it has kind '{kind}'" when it is not.
  `DocumentRemedy::name()` spells `fix-frontmatter`, `add-kind`,
  `set-kind`, `rename-to` and `remove-or-merge-into`.

**Test first**: `every_label_reads_as_the_export_words_it`, reading
`cli/research-views/tests/fixtures/labels.tsv`. Each row holds a label,
its inputs and the export's text, copied from the export's label index,
with a row-count guard and a row for each fallback. The test dispatches
each row's label through an exhaustive `match`, and asserts that the set
of label names in the table equals the set the dispatcher knows, so no
label goes without a row.
- 2026-12-14, decided with the author: the table holds no fallback row,
  since the domain's reason, kind and remedy types are exhaustive and no
  fallback can be reached (D71); the `orphaned` remedy row reads "has kind
  'level-note'; set 'kind' to '{document}'", as `plan_wording` words it,
  because the export has no such remedy (D72); and the table also holds
  the labels the export words inline in `view-research-set.jsx` (D74).

**File**: `cli/research-views/src/topic_page.rs`:
`topic_page(&TopicReading) -> SetPageDocument`, laid out as "The topic
page" describes. Every fact it shows comes from the topic reading, and it
decides nothing.

**File**: `cli/research-views/src/topic_presenter.rs`:
`TopicPresenter` implements `SetPresenter`:
- its `declaration` is `&research_declarations::topic::SET`, and its name
  `topic`;
- `bodies_needed` names the recognised outline, if any;
- `present` builds the members, `Recognitions::of`, the outline text from
  `bodies`, `TopicReading::of` with the snapshot's `set_id` and
  `UnicodeTables`, and `topic_page`;
- both methods take the members and their recognitions from one private
  helper, so they cannot judge the outline differently.

**Tests first**, each on the whole `SetPageDocument`:
- `criterion_one_lays_out_as_the_reference_design` (1)
- `an_untrusted_manifest_shows_the_banner_and_no_status_or_marks` (12),
  over both of the criterion's inputs, asserting the banner body for an
  unparseable manifest, a bad status with a value, and a bad status with
  none ("names no status")
- `the_nine_unrecognised_members_show_their_reasons` (10)
- `an_unrecognised_brief_and_outline_show_their_notes`
- `an_unreadable_outline_shows_its_notice`
- `a_readable_outline_replaces_its_round_lines_with_a_checklist`
- `level_notes_are_revealed_while_their_finding_is_open`
- `the_fixture_of_view_7_lays_out_as_the_rendering_shows`
- `the_fixture_of_view_9_lays_out_as_the_rendering_shows`
- `the_topic_page_places_findings_as_the_comparison_table_says` (14), with
  a row-count guard
- `the_presenter_asks_for_the_recognised_outline_only`

`labels.tsv` gains rows for the two notes the export now words for an
absent brief and an outline absent beside findings (`empty.briefMissing`
and `empty.outlineMissing`). Their wording falls under the author's
approval of the export's wording in Phase 1.

Each whole-page expectation is written inline as Rust, before the code
it tests, transcribed from the named export fixture and rendering
(`data-research-sets.jsx` and `view-research-renderings.jsx`). None is
captured from the code's own output, and none has a refresh switch.

**Tests first**, each asserting only the section, entry or mark it names:
- `a_report_covering_every_round_of_a_reopened_set_shows_no_stale_mark` (3)
- `each_stale_cause_has_its_detail`
- `a_skipped_pair_shows_a_quiet_chip_with_a_faded_pip` (7)
- `an_item_asked_in_two_rounds_notes_the_other_round` (8)
- `a_set_without_an_outline_or_findings_shows_no_outline_yet` (9)
- `a_set_with_findings_but_no_outline_notes_that_every_finding_is_unmatched`
- `a_set_without_a_brief_notes_that_only_web_is_researched`
- `an_unreadable_outline_s_notice_has_no_title`
- `a_finding_without_a_profile_or_round_omits_those_tokens`
- `a_focus_area_asked_in_no_round_has_no_subheading`
- `a_focus_area_without_findings_shows_not_yet_researched`
- `an_unmatched_finding_without_a_question_has_no_label`
- `a_report_without_a_question_is_labelled_by_its_title`
- `a_set_without_findings_or_reports_shows_their_empty_sections`, with an
  outline
- `a_member_s_date_is_the_first_ten_characters_of_its_stored_text`, with
  a `+01:00` timestamp just after midnight, and a non-text date that
  shows none
- `an_open_member_is_titled_by_its_title_or_its_file_name`, with view 7's
  malformed `findings/notes.md`
- `a_member_s_own_status_shows_only_under_a_trusted_manifest`
- `a_stale_document_shows_one_mark_detailed_by_its_first_cause`
- `an_outlined_set_without_findings_shows_no_findings_yet`
- `a_checklist_item_carries_its_ticked_state_and_no_ticked_label`
- `a_finding_stamped_depth_three_shows_depth_3` (21)
- `a_partial_report_shows_an_amber_coverage_mark`
- `an_unrecognised_coverage_shows_a_neutral_mark_with_its_text`
- `an_untrusted_manifest_is_titled_by_the_set_id`
- `an_untrusted_manifest_omits_the_header_meta`
- `empty_unmatched_and_unrecognised_sections_are_omitted`
- `a_set_without_a_synthesis_shows_the_synthesis_s_absence`
- `an_unrecognised_brief_whose_exact_name_is_taken_shows_the_remove_or_merge_remedy`
  - 2026-12-14, from Phase 8: the exact name is taken only by a member at
    exactly `brief.md` (D45), so the twin differs from it only in case,
    such as `brief.MD`. The two cannot coexist on macOS, so build the
    members in memory, not on disk.

**Test first**: `no_member_body_appears_in_the_topic_page` (13), driven
through `TopicPresenter::present`, with the outline's body supplied in
`Bodies`. Unique markers sit in the outline's prose outside its items
(before the first heading, between rounds and after the last item) and in
every other member's body. None appears in the `SetPageDocument`'s `Debug`
rendering. An item's question is shown by design, so no marker sits in an
item line.

**File**: `cli/research-views/tests/presents_without_rules.rs` (new):
- It reads every file under `cli/research-views/src/`, with its inline
  `#[cfg(test)]` modules stripped, as the crate's unit tests are inline
  like every other crate's. It asserts that `topic_page.rs`, `wording.rs`
  and `topic_presenter.rs` were among them, and a self-check shows a
  literal inside a `#[cfg(test)]` module is not flagged.
- No string literal in those files may contain the layout's text:
  `## Round`, `profiles:`, `findings/`, `reports/`, `.levels`,
  `manifest.md`, `brief.md`, `outline.md`, `synthesis.md` or `.md`. Nor
  may any literal equal a bare directory or kind token: `"findings"`,
  `"reports"`, or one of the six kinds' names. Nor may any literal equal
  a frontmatter key, nor any path go through `frontmatter_key::`, so the
  page reads no field itself. A self-check seeds `frontmatter_key::LEVEL`.
- The one exemption is an explicit allow-list of whole label strings in
  `wording.rs`, copied from the export, such as the report's expected
  name.
- A self-check passes every forbidden token through the matcher, together
  with a token inside a longer literal and a `format!` that splits a
  token.
- The scan is a tripwire. That `research-views` decides nothing rests on
  the topic reading carrying every fact the page shows.

### Success Criteria:

#### Automated Verification:

- [x] `mise run test:unit:cli --filter 'package(research) | package(research-views) | package(corpus)'` passes
  - 2026-12-14: 1490 passed.
- [x] `mise run lint:crate-dependencies:check`, `mise run pup:check` and `mise run test:integration:pup` pass
  - 2026-12-14: all three passed; `test:integration:pup` ran 174, with the
    `research_views_reads_no_world` permit probes for `corpus` and
    `research-declarations` first failing, then passing. `deny:check` also
    passed.
- [x] `mise run public-api:update`, and the diff holds additions only
  - 2026-12-14: each commit regenerated its crate's snapshot with the
    task's own `cargo public-api` command for that crate alone;
    `public-api:check` passed at the tip. `research` gained 256 lines and
    `corpus` 424, none removed or changed.
  - 2026-12-14, after the manual check moved two facts into the reading:
    `research` gained 19 more lines (`finding_count`, `outline_presence`
    and `OutlinePresence`), 275 in all, still none removed or changed.
- [x] `mise run` exits 0
  - 2026-12-14: the first full run failed only at `lint:cli:check`, on one `iter_on_single_items` finding in a `corpus::set::page` test, whose per-crate clippy output had been missed; the fix was folded into the commit that introduced it. The second run exited 0 in 1682 s, changing no file, with all 9324 `test:unit:cli` tests passing and lines at 94.69%; no coverage clean was needed. A rust-analyzer `cargo check --workspace` shared `cli/target` early in the phase, not during these runs.
  - 2026-12-14, after the move: `mise run` exited 0 again in 912 s,
    changing no file, with all 9332 `test:unit:cli` tests passing and
    lines at 94.69%; no rust-analyzer process was running.

#### Manual Verification:

- [x] The snapshot diff was read and holds no removed or changed line.
  - 2026-12-14: read at each commit and across the phase: `research` 256
    added lines and `corpus` 424, none removed or changed. `Manifest`
    gained `title` and `Fields` six fields; their literal construction
    sites, all in `research`'s own tests, were updated.
  - 2026-12-14: the move of two facts into the reading added 19 lines to
    `research`'s snapshot, none removed or changed. `TopicReading` is
    built by literal only in `reading.rs`.
- [x] `TopicReading::of` holds no rule of its own, and `topic_page` decides nothing but wording and tone.
  - 2026-12-14, for the author: `TopicReading::of` only calls the rules
    of Phases 5–9 and orders their results; `topic_page` words the
    reading, choosing tones and the export's empty states. It counts the
    findings for the header (focus areas' plus unmatched), and picks "No
    outline.md" over "No outline yet" when findings exist, both as the
    plan words them.
  - 2026-12-14: the author ruled that presentation may choose how to show
    a fact the reading carries but never work out a new one, and that
    both of these are facts. The reading now carries the set's
    `finding_count` (D83) and its `outline_presence`, one of `Present`,
    `NotYetOutlined` and `MissingBesideFindings` (D84), each decided and
    tested in `research`; `topic_page` only words them, and its output is
    unchanged, the fixtures of views 7 and 9 included. Two page tests
    hand it a reading whose count and presence disagree with its finding
    lists, so neither decision can return to the page unnoticed; a source
    scan for counting was judged too fragile to be worth having. With
    that, the reading holds no rule of its own beyond composing
    research's, and the page decides nothing but wording and tone.

---

## Phase 10: Serving Set Views

### Overview

This phase adds the `views` assembly, keeps each entry's parsed
frontmatter on the index, and serves every set's views generically, with
the `set.views` link.

### Changes Required:

#### 1. Finding a set type by its declaration

**File**: `cli/corpus/src/set/shape.rs`: add
`pub(crate) fn is_compiled_from(&self, declaration: &SetDeclaration) -> bool`.

**File**: `cli/corpus/src/doc_type/catalogue.rs`

**Tests first**:
- `a_set_type_is_found_from_its_declaration`
- `a_declaration_paired_with_no_type_finds_none`
- `an_equal_but_distinct_declaration_finds_none`
- `a_declaration_paired_with_two_set_types_is_refused`
- `a_non_set_type_paired_with_a_declaration_paired_twice_is_refused_as_not_a_set`
- `a_set_declared_twice_is_refused_before_a_declaration_paired_twice`

Green:
- `pub fn from_set_declaration(&self, declaration: &SetDeclaration) -> Option<DocTypeKey>`.
- `DeclarationPairedTwice` is checked after `NotASet` and
  `SetDeclaredTwice`.
- `wire_token_round_trips_for_every_built_in_type` gains a second stand-in
  static.
- Run `mise run public-api:update` for `corpus`.

#### 2. The views assembly

**File**: `tasks/lint/crate_dependencies.py`

**Tests first**, in `tests/unit/tasks/test_crate_dependencies.py`:
- `test_the_views_assembly_may_depend_on_platform_domains_and_adapters`
- `test_the_views_assembly_may_not_depend_on_a_composition_root_or_a_product_domain`
- `test_only_composition_roots_may_depend_on_the_views_assembly`
- `test_the_launcher_may_not_depend_on_the_views_assembly`
- `test_a_dev_dependency_on_the_views_assembly_is_not_judged`
- `test_the_views_assembly_carries_no_context`

Green: `Role.VIEWS_ASSEMBLY = "views-assembly"`, with the rules
`VIEWS_ASSEMBLY` ("the views assembly depends only on platform domains and
adapters") and `VIEWS_ASSEMBLY_REACH` ("only composition roots depend on
the views assembly"). `VIEWS_ASSEMBLY_REACH` tests
`source.role is Role.COMPOSITION_ROOT`, not `is_composition_root`, which
also admits the launcher.

**File**: `tasks/README.md`, § "Registering a library crate":
- The "A role declaration" bullet says that the views assembly carries no
  `context`, and only composition roots depend on it.
- A short "Presenting a set as a view" note sits beside the
  declarations-crate note. It names the steps for a context's presenter:
  - a `<context>-views` adapter crate, registered as above;
  - a dependency of `views` on it;
  - an entry in `views::presenters()`;
  - its crate in the `views_assembles_only` permit list;
  - the tests that fail when a step is missed.

**File**: `cli/views/Cargo.toml` (new), with `role = "views-assembly"`,
depending on `corpus` and `research-views`, and on `declarations` as a
`[dev-dependencies]` entry, which the crate lint does not judge. Register
it by every step of "Registering a library crate":
- the inherited fields and `[lints] workspace = true`;
- `[workspace].members`, then `cargo metadata`;
- the role `"views": ("views-assembly", None, None, None)` in
  `_EXPECTED_DECLARATIONS`;
- a pup rule, `views_assembles_only`, permitting `std`, `core`, `alloc`,
  `corpus`, `research_views` and `crate`, and denying
  `^std::(fs|process|net|env)(::|$)`;
- `views` in the command-runner alternation;
- a probe pair in `tests/integration/pup/test_import_rule.py`;
- `"views"` in `_PINNED_CRATES`, as the `declarations` assembly is, so its
  surface stays `presenters()`;
- `mise run deny:check`.

**File**: `cli/views/src/lib.rs`: `pub fn presenters() -> Vec<Arc<dyn SetPresenter>>`.
- 2026-12-14, from Phase 9: topic research's presenter is
  `research_views::topic_presenter::TopicPresenter`, a unit struct.
  `corpus::set::page::Bodies` is built with `collect()` from
  `(String, BodyRead)` pairs. `SetPresenter::declaration` has no rustdoc
  yet; this phase adds it.

**Tests first**:
- `every_built_in_set_page_type_has_a_presenter`: at least one type, topic
  research among them. On failure it names the type and the "Presenting a
  set as a view" note, and says that a type may be declared
  `entry-point` until it has a presenter.
- `each_presenter_pairs_with_one_catalogued_set_type`, through
  `declarations::catalogue()` and `from_set_declaration`. On failure it
  names the presenter, and says that `declaration()` must return the same
  `static` the declarations assembly registers, compared by address, as
  `research_declarations::topic::SET` is.
- `each_set_type_presents_at_most_one_view`. On failure it names the set
  type and its views, and says that a second view needs a decision on
  which view the set page renders.
- `presenter_names_are_dispatch_tokens`: each name matches
  `^[a-z][a-z0-9-]*$`, so it is a path segment as it stands. On failure it
  names the presenter.

`SetPresenter::declaration`'s rustdoc states the address identity once.

#### 3. The index keeps the parsed frontmatter

A `serde_json::Value` cannot be turned back into the `FrontmatterValue`
it came from: a non-finite float has become `null`, and a mapping has lost
its order. So the index keeps the original, and nothing converts JSON
back.

**File**: `cli/visualiser/server/src/frontmatter.rs`:
`FrontmatterState::Parsed` keeps the `corpus::value::Mapping`, in an
`Arc`, beside its JSON form. It is the one copy: an entry's parsed
frontmatter is read from its state, so the two cannot disagree.

**Tests first**:
- `an_entry_keeps_its_frontmatter_as_parsed`, with a `round_count: .inf`
  that stays a float and keys that keep their written order
- `a_malformed_or_absent_entry_keeps_no_parsed_frontmatter`
- 2026-12-14: the corpus parser never yields a non-finite float: `.inf`,
  `.Inf`, `.NaN` and `1e999` all read as text, so only the mapping's order
  is lost through JSON. The test pins the written order and a finite
  float (`round_count: 2.5`). `FrontmatterState::Parsed` holds a
  `ParsedFrontmatter`, the `Arc<Mapping>` and its JSON form built from it
  together, and an `IndexEntry` shares that `Arc` as
  `parsed_frontmatter`, `None` unless its state is parsed.

**File**: `cli/visualiser/server/src/set_snapshot.rs` (new): builds a
`SetSnapshot` from an `IndexedSet`, from each entry's parsed frontmatter,
with the set's id as the set response serves it.

**Tests first**: one per frontmatter state,
`a_snapshot_lists_the_root_and_every_member_document_but_no_asset`, and
`a_snapshot_carries_the_set_id_the_set_response_serves`.

#### 4. The registry

**File**: `cli/visualiser/server/src/set_presenters.rs` (new,
`pub mod set_presenters;` in `src/lib.rs`, in alphabetical order). The
registry is named for what it holds, so it is not read as a collection of
the server's `doc_type_view::SetView`.

**Tests first**, each with a presenter declared in the test:
- `a_set_type_with_a_registered_view_links_to_it`
- `a_set_type_without_a_view_links_to_none`
- `a_set_id_is_encoded_as_one_path_segment`
- `links_are_ordered_by_name`
- `a_view_is_found_by_its_set_type_and_name`
- `a_presenter_whose_declaration_is_not_catalogued_is_left_out`

Green: `SetPresenters::of` pairs each presenter with its set type once, when
the server is composed, and keeps them by type in name order. A presenter
whose declaration the catalogue lacks is left out, with a
`tracing::warn!` naming it. The queries take only the type.

```rust
#[derive(Debug, Clone, Serialize, PartialEq, Eq)]
pub struct ViewLink {
    pub name: &'static str,
    pub href: String,
}

pub struct SetPresenters(BTreeMap<DocTypeKey, Vec<Arc<dyn SetPresenter>>>);

impl SetPresenters {
    #[must_use]
    pub fn of(presenters: Vec<Arc<dyn SetPresenter>>, catalogue: &DocTypeCatalogue) -> Self { … }

    #[must_use]
    pub fn links_for(&self, kind: DocTypeKey, set_id: &str) -> Vec<ViewLink> { … }

    #[must_use]
    pub fn presenter_for(&self, kind: DocTypeKey, name: &str) -> Option<Arc<dyn SetPresenter>> { … }
}

#[must_use]
pub fn path_segment(text: &str) -> String { … }
```

#### 5. The route

**File**: `cli/visualiser/server/src/api/set_views.rs` (new).
`set_view_get` serves `GET /api/sets/:type/:set_id/views/:name`, returning
`Result<Json<SetPageDocumentResponse>, ApiError>`. It:
1. finds the set through `find_set(state, type_token, set_id)`, a helper
   extracted from `set_get` and shared by both handlers. It returns
   `ApiError::InvalidDocType` for an unknown wire token, and
   `ApiError::NotFound` naming the set for a type that is not a set type
   or a set that does not exist;
2. finds the presenter with `state.set_presenters.presenter_for`, or returns
   `ApiError::NotFound` naming the type and the view;
3. builds the `SetSnapshot`;
4. reads each body the presenter needs through `state.file_driver.read`.
   A failed read, or a body that is not UTF-8, is `Unreadable`, logged
   with `tracing::warn!`;
5. returns `Json(SetPageDocumentResponse::from(presenter.present(&snapshot, &bodies)))`.

Extracting `find_set` is a refactor under `api_sets.rs`, which stays
green.

**File**: `cli/visualiser/server/src/api/set_page_wire.rs` (new), with an
inline `#[cfg(test)] mod tests`, as the server's other modules have:
- **Serialisation.** Serde structs with
  `#[serde(rename_all = "camelCase")]`, one per element of the document.
  The top level is `SetPageDocumentResponse`. Every `Option` serialises as
  `null`.
- **Mappings the spec fixes:**
  - a section writes both `groups` and `entries`, the one its
    `SectionContent` does not hold as `null`;
  - a block is keyed by its kind, `{ "checklist": … }`;
  - a span is keyed by its kind, `{ "plain": … }`, `{ "code": … }` or
    `{ "link": { "href": …, "text": … } }`;
  - a member's `body` holds `replacements` and `unreadable`.
- **Names.** Every tone, pip, style, reveal and notice tone is written
  through its `corpus` `name()`.
- **Tests.** Each uses whole-object `json!` equality. Together they cover
  every element, every tone, pip, style, reveal and notice tone, a section
  of groups and one of entries, a note entry, nested `while-open`
  children, a replacement, an unreadable member, a notice with a title
  and one without (`"title": null`), and text with each span.
  `the_spec_example_serialises_as_written` builds the spec's example
  document and compares it with the example, transcribed inline.

#### 6. Wiring

- **`config.rs`:** `Config` gains
  `pub set_presenters: Option<Vec<Arc<dyn SetPresenter>>>`, the seam the
  tests use, as `doc_types` is.
- **`server.rs`:** `AppState` gains `pub set_presenters: Arc<SetPresenters>`, built
  from `cfg.set_presenters`, or else `views::presenters()`, against the
  composed catalogue.
  `api_topic_page.rs`, which sets no presenters, demands the default.
- **`api/mod.rs`:** `mount` adds the set view route.
- **`api/sets.rs`:** `SetSummary` gains `views: Vec<ViewLink>`.
- **`Cargo.toml`:** add `views`.

#### 7. Integration tests

**File**: `cli/visualiser/server/tests/common/mod.rs`. The set helpers
move here as `pub fn`s, each with `#[allow(dead_code)]`, with a new
`common::catalogue_of(types, sets)`, to which `catalogue_with` delegates,
and a presenter declared in the tests for the test-declared `SetPage`
type.

**File**: `cli/visualiser/server/tests/api_sets.rs`. Extend the expected
set object with the topic `views`, and add `"views": []` for an inventory
set. These are red until the change lands.

**File**: `cli/visualiser/server/tests/api_set_views.rs` (new), against the
test-declared type and presenter. Tests first:
- `the_set_response_links_a_set_to_its_view`: the set directory is
  `odd name %41`, and the test follows the href.
- `a_set_view_serves_the_presenters_document`
- `a_body_the_presenter_needs_is_read_after_the_snapshot`: the body is
  removed after the index snapshot is built, without rescanning, and the
  presenter is handed `Unreadable`.
- `no_member_body_appears_in_a_set_view`
- `a_body_that_is_not_utf_8_is_handed_over_unreadable`
- `a_change_on_disk_shows_in_the_next_request` (via `rescan_with_diff`)
- `an_unknown_type_is_a_bad_request`
- `a_type_that_is_not_a_set_type_is_not_found`
- `an_unknown_set_or_view_is_not_found`, asserting each JSON 404 body,
  whose message names the set for an unknown set and the view for an
  unknown view
- `a_catalogue_without_the_presenters_set_type_finds_no_view`

**File**: `cli/visualiser/server/tests/api_topic_page.rs` (new), through
`views::presenters()` and fixture sets on disk:
- `a_reopened_set_mid_round_serves_its_topic_page`: the golden contract.
- `an_untrusted_manifest_with_an_unreadable_outline_serves_its_banner`:
  the second golden contract. The outline is made unreadable by deleting
  it after `AppState::build`, without rescanning.
- `the_nine_unrecognised_members_are_served_with_their_reasons` (10).
  - Each case comes from a single file, and no two planted paths differ
    only by case: the well-placed report is `reports/scope.md` and the
    misnamed one is `reports/cost.MD`.
  - The test first asserts that the set's members equal the planted
    paths.
- `an_outline_with_an_upper_case_extension_is_served_unrecognised`
- `an_outline_whose_stem_differs_in_case_is_served_absent`
- `the_checklist_replaces_the_lines_api_docs_serves`: the outline has
  frontmatter and prose before its rounds. The test fetches it from
  `/api/docs/…`, and asserts that the replacement's first line is the
  first round heading and its last line the last item.

Both golden contracts are written inline, before the code, from the
export's fixtures, as Phase 9's are.

#### 8. The frontend contract

- **`frontend_contract.rs`:** plant two more topic sets. One is rich
  enough to serve every element: a trusted manifest, a readable outline
  with rounds, findings with level notes and follow-ups, a report and an
  unrecognised member. The other has an untrusted manifest and an
  unreadable outline, made unreadable by deleting it after
  `AppState::build`, without rescanning. The fixture gains each set's
  topic page, served by following the `href` of its `topic` view in
  `set.views`. A second state, built with the tests' declared type and
  presenter through `Config::doc_types` and `Config::set_presenters`,
  serves a document holding every element, span kind, tone, pip, style,
  reveal and notice tone, including the ones the topic page never emits.
- **`types.ts`:** add `views: ViewLink[]`,
  `export interface ViewLink { name: string; href: string }`, and the set
  page document's types, element for element. Each enumerated value
  (tone, pip, style, reveal, notice tone) is typed as an open union, such
  as `"neutral" | … | (string & {})`, and `Span` and `Block` each admit an
  unknown key, so the renderer must handle an unknown value. Their known
  variants are named types (`PlainSpan`, `CodeSpan`, `LinkSpan`,
  `ChecklistBlock`), so the contract test pins each variant's keys.
- **`server-contract.test.ts`:** assert `setSummaryKeys`, `viewLinkKeys`,
  `assetSet.set.views` equal to `[]`, and the key set of every element of
  the served documents, one assertion per element. Every element and
  every span kind appears at least once across them.
- **`server-contract.json`:** regenerate it with
  `ACCELERATOR_REFRESH_FRONTEND_CONTRACT=1 mise run test:integration:visualiser --filter the_frontend_contract_fixture_matches_what_the_server_serves`.

#### 9. The CHANGELOG

**File**: `CHANGELOG.md`, under `[Unreleased]` → `### Added`:
- Amend the unreleased `GET /api/sets/{type}/{setId}` entry (`:796`) to
  say that the set carries `views`: always present, ordered by name, and
  `[]` for a set type with no view.
- Add a bold-led entry in the same style for
  `GET /api/sets/{type}/{setId}/views/{name}`. It serves a set page
  document, with no member body, derived per request, and names its 400
  and 404 cases.

#### 10. The documents describe what was built

Bring the spec's "Set views" section, PP-1002 and PP-1001 into line with
the served document and the built page, wherever implementation changed
an element, a name or a state. ADR-0081 and ADR-0082 are accepted: a
divergence from what they decide needs the author, not an edit.
- 2026-12-14, from Phase 9:
  - the spec's example writes the status mark's text as `researching`;
    the page words it with the export's capitalised label, `Researching`,
    as the author decided (D70), so the example changes to match;
  - an entry's level-note label falls back to the note's title, then its
    file name (D76), and the unreadable outline's notice is `neutral`
    (D77); neither is in the spec's example, but the spec's prose may
    want them.

### Success Criteria:

#### Automated Verification:

- [x] `mise run test:unit:cli --filter 'package(corpus) | package(views)'` and `mise run public-api:check` pass
  - 2026-12-14: 360 passed; `public-api:check` passed in the full run.
    `corpus` gained 4 snapshot lines (`from_set_declaration` and
    `DeclarationPairedTwice`), and `views` was pinned with one function,
    `presenters()`, none removed or changed. `CatalogueError` gained a
    variant; nothing outside `corpus` matches it.
- [x] `mise run test:unit:tasks` and `mise run lint:crate-dependencies:check` pass
  - 2026-12-14: 6234 passed. The plan's
    `test_the_views_assembly_may_not_depend_on_a_composition_root_or_a_product_domain`
    is named `test_the_views_assembly_may_not_depend_on_a_root_or_a_product_domain`,
    since its `def` line would pass the 80 columns.
- [x] `mise run pup:check`, `mise run test:integration:pup` and `mise run deny:check` pass
  - 2026-12-14: `test:integration:pup` ran 178, with the
    `views_assembles_only` probes for a crate it does not assemble, the
    filesystem, and the permitted `corpus` and `research-views`.
- [x] `mise run test:unit:visualiser` and `mise run test:integration:visualiser` pass
- [x] `mise run test:unit:cli --filter 'package(corpus-adapters) & binary(doc_type_declarations_are_single_source)'` passes
  - 2026-12-14: 9 passed; the fence holds with no exemption.
- [x] `mise run test:unit:frontend`, `mise run server:check` and `mise run frontend:check` pass
  - 2026-12-14: 2812 frontend tests passed.
- [x] `mise run` exits 0
  - 2026-12-14: exited 0 in 2037 s, changing no file, with all 9343
    `test:unit:cli` tests passing and lines at 94.68%; no coverage clean
    was needed, and no rust-analyzer process was running.

#### Manual Verification:

- [x] Against the eval sample, follow the `href` of the set's view and check:
  - ten findings under their focus areas;
  - the level notes `1.md` and `2-1.md`, in that order, revealed under
    their finding;
  - the `synthesised` status mark;
  - no stale mark.
- [x] A design inventory's set response has `"views": []`.
- [x] After editing a finding's `question`, the finding moves to the unmatched findings.
  - 2026-12-14, verified by the implementer: the tip's dev server
    (`accelerator-visualiser serve`) ran on a copy of the eval project
    with a design inventory added, and was stopped afterwards.
    - The topic set's response linked
      `/api/sets/topic-research/llm-agent-planning/views/topic`. Following
      it served ten findings under six focus areas (Q1–Q6), the level
      notes `1.md` (level 1) then `2-1.md` (level 2) as `always` children
      of the `while-open` web finding of Q1, a `stage-4` "Synthesised"
      header mark, and no stale mark on any entry or member.
    - The inventory's set response carried `"views": []`, and
      `/api/sets/design-inventories/<id>/views/topic` answered 404 with
      `{"error":"design-inventories has no view topic"}`.
    - Editing the round-1 frameworks finding's `question` on disk moved it,
      on the next request, to the unmatched findings, labelled by its new
      question; Q2 showed "not yet researched", and its `web` chip turned
      outstanding.
    - No browser check was possible: the rendered set page is PP-1001's
      renderer, which is not built yet.
- [x] The spec's example matches a served document's shape.
- [x] Outside their drafting notes, the spec, PP-1002 and PP-1001 describe the served document and the built page, and any divergence from ADR-0081 or ADR-0082 was raised with the author.
  - 2026-12-14, verified by the implementer: the spec's example document
    was parsed from the spec and walked beside three served documents
    (the eval sample's topic view, and the contract fixture's rich and
    untrusted topic pages). Every object in the example (header, mark,
    section, group, entry and its children, token, details, member, body)
    has exactly the keys, and values of the types, the served objects
    have; the example's status mark reads "Researching" (D70), and
    `set_page_wire.rs::tests::the_spec_example_serialises_as_written`
    compares it whole.
  - 2026-12-14, verified by the implementer: the spec's "Set views"
    section, PP-1002 and PP-1001 were read against the code. PP-1002 now
    lists the reading's finding count and outline presence (D83, D84),
    words the level-note label fallback (D76) and the neutral, untitled
    unreadable-outline notice (D77), and names its code by symbol rather
    than drifted line numbers. PP-1001 describes the renderer it will
    build, against the served document, and needed no change. Nothing
    built departs from ADR-0081 or ADR-0082, so there was nothing to
    raise with the author.
## Testing Strategy

### Unit Tests:

- **`unicode-text`:** folding and the hidden classes.
- **`research`:** each rule in its own module, with the spelling of its
  names, and each criterion through `TopicReading::of`. Further tests cover:
  - the planner and the focus areas, against the comparison table;
  - recognition against the path builders and the shape;
  - the exact `.md` rule.
- **`research`:** one stored-value table for its one translator, and
  `Member::of` for every frontmatter state.
- **`research-adapters` and `research-cli`:**
  - `conduct` warns about the brief, stops on the outline, and stops with
    `E_TOPIC_RESEARCH_MISNAMED_EXTENSION` on a wrong-case finding, level
    note or report, naming each entry and its remedy;
  - the documents gate, with its whole verdict;
  - the wording, by document and reason.
- **`research-views`:** the delegate, the
  wording against the export's labels, and the topic page for each
  criterion and for views 7 and 9.
- **`corpus`:** the declaration lookup, the refusal of a declaration
  paired twice, and the set page document's names.
- **`views`:** every built-in set page type has a presenter.
- **Visualiser:** the parsed frontmatter on the index, the snapshot, the
  registry and the set page wire.
- **The crate lint:** the views assembly's role.
- **`tasks`:** the skill's structure, and the eval harness with its gate,
  formats and pinned sessions.

### Integration Tests:

- **HTTP, generic:** the link, a test-declared presenter's document, a
  body read after the snapshot, no member body, live re-derivation, the
  400 and the 404s.
- **HTTP, the topic page:** two golden contracts, criterion 10 and the
  case variants of the outline.
- **Source scans:** the naming boundary, the fence on the server and the
  absence of rules in `research-views`, each with a vacuity guard and a
  self-check.
- **The frontend contract fixture.**

### Manual Testing Steps:

1. Run the dev server over a project holding the eval sample.
2. Follow the `href` of the set's view from the set response.
3. Break the manifest's frontmatter. Expect the set-level error banner,
   and no status or stale mark.
4. Move a finding into `reports/`. Expect it under "Unrecognised
   documents", with the misplaced reason.
5. Remove `kind` from `outline.md`. Expect:
   - the page shows the unrecognised outline's note;
   - `conduct` stops with the coded error;
   - `ask` is refused at the documents gate.

## Performance Considerations

A request reads the index snapshot and the bodies its presenter names:
one file for the topic page. The derivation is linear in the number of
members. The index holds each entry's parsed frontmatter twice, as a
`Mapping` and as JSON; frontmatter is small, so this is accepted.
`conduct` now lists the set's top-level directory, and reads only the
entries present as the brief or the outline: usually two, and more only
when case variants coexist.

## Migration Notes

- **Additive changes.** The route and `set.views` are additive.
- **Breaking changes.** `conduct` and the gate now read a document only at
  its exact name, with a lower-case `.md` extension:
  - **Findings, level notes and reports.** If one is named `.MD`,
    `conduct` stops with `E_TOPIC_RESEARCH_MISNAMED_EXTENSION` and names
    the rename. `research topic counts` no longer counts it, so a manifest
    count that included it reads as stale at the freshness checks.
  - **The brief and the outline.** A brief or outline that is present but
    unrecognised (unparseable, no `kind`, the wrong `kind`, or `.MD`) is
    not read. `conduct` warns about the brief, and stops with
    `E_TOPIC_RESEARCH_OUTLINE_NOT_READ` on the outline. `ask` and `report`
    are refused at the documents gate.
  - **A case-variant stem.** A brief or outline whose stem differs in
    case, such as `Outline.md`, was read on macOS before. It is now
    misnamed: `conduct` warns about the brief or stops on the outline, and
    the gate refuses, each naming the rename. The visualiser's set shape
    does not admit it, so the topic page shows the document as absent. On
    a case-sensitive filesystem (Linux) the skill's `outline.md`
    precondition finds no outline, so the skill refuses `conduct` before
    the CLI can name the rename.
- **No effect on skill-written sets.** The skill's templates always write
  exact lower-case names with `kind`.
- **The CHANGELOG** records these changes under `### Breaking`.

## References

- Work items: `meta/work/PP-1002-derived-set-response-for-topic-research.md`, `meta/work/PP-1001-topic-research-set-page.md`
- Research: `meta/research/codebase/2026-12-12-PP-1002-derived-set-response-for-topic-research.md`
- Spec: `meta/specs/2026-11-24-set-member-api.md`
- ADR-0069, ADR-0077, ADR-0078, ADR-0080, and the accepted ADR-0081 and ADR-0082: `meta/decisions/`
- Approved export: `meta/prototypes/2026-12-10-224350-claude-design-prototype/prototype-full/src/`
- Planner, consultation and CLI: `cli/research/src/topic/plan.rs`, `consultation.rs`; `cli/research-cli/src/topic_command.rs`, `consultable_command.rs`, `plan_wording.rs`
- Readers: `cli/research-adapters/src/topic.rs`
- Eval harness: `tasks/eval/ask_and_report/`
- Reviews: `meta/reviews/plans/2026-12-12-PP-1002-topic-view-for-topic-research-sets-review-1.md` (the first design) and `-review-2.md` (the reworked design)

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: A set's owning context presents it as a set page document

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - a research context inside the server, serving the topic view as JSON
    at `/api/research/topics/{setId}`, as this plan first designed
  - a semantic view rendered by research-specific frontend components
    behind a generic slot
  - the view's rules declared as data for the server to interpret
- **Why**: the author asked that the visualiser, server and frontend,
  stay doc-type-agnostic. A document of layout and presentation keeps
  every rule and every label with research, and lets one generic route
  and one generic renderer serve any set type. Declared rules would only
  move research's rules into an interpreter.
- **Cost**: a generic renderer and its vocabulary to build and keep
  stable; the wording moves from the export into Rust; the vocabulary is
  first shaped by a single page.
- **Enforced at**:
  - `meta/specs/2026-11-24-set-member-api.md` — `type, and the frontend renders it with one generic renderer (ADR-0081).`
  - `meta/specs/2026-11-24-set-member-api.md` — `GET /api/sets/{type}/{setId}/views/{name}`
- **Pinned by**:
  - `cli/research-views/tests/topic_presenter.rs::the_fixture_of_view_7_lays_out_as_the_rendering_shows`
  - `cli/visualiser/server/tests/api_set_views.rs::a_set_view_serves_the_presenters_document`

### D2: The set page document and its port live in `corpus::set::page`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - a new platform crate for presentation
  - the visualiser crate, which an adapter may not depend on
- **Why**: ADR-0078 already put a set's `Presentation` in the corpus, and
  `corpus` is the platform domain both `research-views` and the server
  may reach. The model is plain Rust, so `corpus` stays free of serde.
- **Cost**: `corpus` grows a presentation vocabulary that only the
  visualiser renders.
- **Enforced at**: `meta/specs/2026-11-24-set-member-api.md` — `document's model and the port a context implements live in`
- **Pinned by**: `cli/corpus/src/set/page.rs::tests::each_tone_pip_style_reveal_and_notice_tone_has_its_name`

### D3: Only the set page document goes on the wire

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - serving the semantic topic view as JSON beside the document
  - serving it as a second, separately named view now
- **Why**: no consumer of the structured facts exists. `TopicView::of`
  stays in Rust, tested directly against domain states. A consumer would
  be added later as a separately named view, with a deliberate decision
  to widen the port.
- **Cost**: a future consumer of the facts needs that port widening
  first.
- **Enforced at**: `meta/specs/2026-11-24-set-member-api.md` — `topic reading itself is never served.`
- **Pinned by**: `cli/visualiser/server/tests/api_topic_page.rs::a_reopened_set_mid_round_serves_its_topic_page`

### D4: A set page document names lines of a body rather than carry it

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - carrying the outline's markdown in the document
  - letting the frontend find the outline's `## Round` sections itself
- **Why**: the response keeps its promise to hold no member body, and a
  body is still fetched as for any member. Finding rounds in the frontend
  would put a research rule there.
- **Cost**: a replacement may name lines that a body fetched after a
  change no longer holds; it is dropped until the next document arrives.
- **Enforced at**: `meta/specs/2026-11-24-set-member-api.md` — `- **No body.** The document holds no member body. A replacement names`
- **Pinned by**: `cli/research-views/tests/topic_presenter.rs::no_member_body_appears_in_the_topic_page`

### D5: The spec's frontmatter is not validated

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: adding a frontmatter schema type for specs
- **Why**: specs have no frontmatter schema, and every spec under
  `meta/specs/` is reported as `INVALID-TYPE`. The author ruled the check
  out of scope for this plan.
- **Cost**: a spec's frontmatter stays unchecked.
- **Enforced at**: no code; it scopes Phase 1's frontmatter check, as
  the note beside that checkbox says.
- **Pinned by**: none

### D6: A `views` assembly crate hands every context's presenters to the server

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - the server's `compose.rs` naming `research_views` itself, with the
    fence exempting that one file
  - splitting the server into an agnostic library and a thin root, which
    the crate lint forbids, since a root may not depend on a root
- **Why**: with an assembly the server's source names nothing from
  research, and the fence needs no exemption. It repeats the
  `declarations` assembly's pattern from ADR-0080.
- **Cost**: a new crate role in the crate lint, with its rules and tests,
  and one more crate to register.
- **Enforced at**:
  - `meta/work/PP-1002-derived-set-response-for-topic-research.md` — `` `views` assembly, a crate with its own `views-assembly` role, hands ``
  - `cli/views/src/lib.rs` — `pub fn presenters() -> Vec<Arc<dyn SetPresenter>> {`
- **Pinned by**:
  - `tests/unit/tasks/test_crate_dependencies.py::test_only_composition_roots_may_depend_on_the_views_assembly`
  - `cli/views/tests/presenters.rs::every_built_in_set_page_type_has_a_presenter`

### D7: The research naming rule is its own decision record

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: a consequence inside ADR-0081, as first drafted
- **Why**: recognition, `conduct` and the gate are internal to research,
  and stand however the visualiser presents a set. Kept apart, each ADR
  records one decision.
- **Cost**: two ADRs to review and accept instead of one.
- **Enforced at**: `meta/work/PP-1002-derived-set-response-for-topic-research.md` — `recorded in its own decision, ADR-0082.`
- **Pinned by**: none; a decision record.

### D8: The page's own decisions and its wording move into research

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: PP-1001's page deciding the member the set opens on,
  its override under a set-level error, and the unstamped depth, and
  holding the export's labels
- **Why**: a generic renderer cannot decide anything about topic
  research. The opening member and the depth are domain rules, so they
  live in `research`; the wording is presentation, so it lives in
  `research-views`.
- **Cost**: the export's labels are kept in Rust, and checked against the
  export by a table copied from its label index.
- **Enforced at**:
  - `meta/work/PP-1002-derived-set-response-for-topic-research.md` — `depth now live in`
  - `meta/work/PP-1002-derived-set-response-for-topic-research.md` — `- Give every mark, state and note the export's wording, chosen in`
- **Pinned by**:
  - `cli/research/src/topic/opening.rs::tests::a_set_opens_on_the_member_its_primary_names`
  - `cli/research/src/topic/tree.rs::tests::an_unstamped_depth_is_one`
  - `cli/research-views/tests/wording.rs::every_label_reads_as_the_export_words_it`

### D9: A brief or outline named in another letter case is present, and misnamed

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - presence by an exact stem with `.md` in any case, as this plan first
    had it, under which an `Outline.md` was absent with no warning, and
    on macOS was resolved by the skill while `conduct` planned nothing
  - recognising every name in any letter case, so `Outline.md` would be
    read as the outline
- **Why**: ADR-0082's drivers say no document is silently read around,
  and a breaking change is named and fixable. Treating a case-variant stem
  as present makes it unrecognised, as `misnamed`, so `conduct` warns
  about the brief or stops on the outline, and the gate refuses, each
  naming the rename. Reading it would make the result depend on the
  platform where `outline.md` and `Outline.md` can both exist. The
  synthesis is left out, since neither `conduct` nor the gate recognises
  it.
- **Cost**: the topic page still cannot see an `Outline.md`, because the
  set shape does not admit it, so the page shows the outline as absent
  while `conduct` names it.
- **Enforced at**:
  - `meta/work/PP-1002-derived-set-response-for-topic-research.md` — ``name in any letter case, so an `Outline.md` is present as the outline,``
  - `meta/decisions/ADR-0082-research-documents-are-recognised-only-at-their-exact-names.md` — ``top-level entry is named as it in any letter case, so `outline.MD` and``
  - `cli/research/src/topic/layout/kind.rs` — `entry_name.eq_ignore_ascii_case(self.file_name())`
- **Pinned by**:
  - `cli/research/src/topic/layout/kind.rs::tests::a_round_document_is_present_at_its_name_in_any_letter_case`
  - `cli/research/tests/topic_set_shape.rs::a_stem_in_another_case_is_present_but_outside_the_shape`
  - `cli/research-cli/tests/topic_outstanding.rs::an_outline_whose_stem_differs_in_case_stops_conduct_naming_the_rename`

### D10: The topic view carries every fact the topic page shows

- **Decided in**: review
- **Status**: active
- **Alternatives**: `research-views` reading `coverage`, `level`,
  `follow_ups` and the title from the members' frontmatter itself, with
  page-level tests for each tolerance, and choosing the remedy for an
  unread document in its own wording table beside `plan_wording`'s
- **Why**: review 2 found that those readings are domain rules: a
  report's coverage decides its mark, a level note's level falls back to
  its lineage, the title falls back to the set's id, and the remedy was
  decided twice, so the CLI and the page could drift. In `research` each
  is tested once, and `research-views` only words what the view carries.
- **Cost**: four more rules in `research` (coverage, a note's level, the
  set's title and `DocumentRemedy`), more fields on `Fields` and the view,
  and the set's id on the `SetPresenter` snapshot.
- **Enforced at**: `meta/work/PP-1002-derived-set-response-for-topic-research.md` — `set's title, and the remedy for an unread document.`
- **Pinned by**:
  - `cli/research/src/topic/round_documents.rs::tests::each_reason_gives_its_document_remedy`
  - `cli/research/src/topic/coverage.rs::tests::any_other_value_is_unrecognised_keeping_its_text`
  - `cli/research/src/topic/level.rs::tests::an_unstamped_level_is_its_lineage_s_level`
  - `cli/research/src/topic/title.rs::tests::a_trusted_manifest_without_a_title_is_titled_by_the_set_id`
  - `cli/research/tests/topic_reading.rs::every_member_is_listed_in_path_order_with_its_kind_title_date_and_status`
  - `cli/research-views/tests/presents_without_rules.rs::reading_a_frontmatter_key_is_flagged`

### D11: The stored-value translator and the member builder live once in `research`

- **Decided in**: review
- **Status**: active
- **Alternatives**:
  - a copy in each of `research-adapters` and `research-views`, kept in
    step by a shared table, as this plan first had it
  - `research-adapters` depending on `research-views` and reusing its copy
  - a new network-free research adapter holding both
- **Why**: review 2 found that the copies rested on a false premise: the
  crate lint lets an adapter depend on another adapter of its context.
  D10 made each copy read five more keys. The translator is a pure
  mapping, and `corpus` is a platform domain a domain may depend on, so
  `research` holds it once, tested by one table with one translator.
- **Cost**: `research` gains a dependency on `corpus` and a widened pup
  permit; the two-method `UnicodeTables` delegate is still kept twice.
- **Enforced at**:
  - `meta/work/PP-1002-derived-set-response-for-topic-research.md` — `` `research`. The topic reading, `conduct`'s round documents and every ``
  - `cli/research/src/topic/stored.rs` — `impl From<&FrontmatterValue> for StoredValue {`
  - `cli/research/src/topic/member.rs` — `pub fn of(path: &str, frontmatter: &FrontmatterState) -> Self {`
- **Pinned by**:
  - `cli/research/tests/stored_values.rs::every_stored_value_row_translates_as_its_table_says`
  - `cli/research/tests/stored_values.rs::a_member_of_parsed_frontmatter_reads_each_key_and_a_missing_key_as_absent`
  - `cli/research/src/topic/member.rs::tests::a_member_of_malformed_or_absent_frontmatter_has_no_fields`

### D12: "View" names only the served set view

- **Decided in**: review
- **Status**: active
- **Alternatives**:
  - keeping `TopicView` and its `*View` parts, and disambiguating in prose
  - keeping every name as first planned
- **Why**: review 2 found that "view" named the research domain's value,
  the served set view and the server's `SetView`, and that `SetPage`
  collided with `Presentation::SetPage`. The domain value is what the
  plan already called it, a reading: `TopicReading`, with `*Reading`
  parts. The document takes the spec's term, `SetPageDocument`, and an
  open member's presentation is `MemberPresentation`. A constructor
  `X::of` returns `X`, so `Depth` and `Level` became domain newtypes, and
  the rest became the free functions `opening_member`, `set_title` and
  `topic_page`. Renaming cost only prose before Phase 5.
- **Cost**: ADR-0081's and ADR-0082's prose was reworded to the new term,
  with neither decision changed. D1 to D11 keep the names they were
  written with.
- **Enforced at**: `meta/work/PP-1002-derived-set-response-for-topic-research.md` — `` `status: researching` with `primary: synthesis.md`. The **topic reading** ``
- **Pinned by**: `cli/research/tests/topic_reading.rs::a_reopened_set_mid_round_reads_as_criterion_one`

### D13: A set type presents at most one view, for now

- **Decided in**: review
- **Status**: active
- **Alternatives**:
  - `ViewLink` gaining `page: boolean`, declared by the presenter, which
    would amend ADR-0081's `set.views: [{ name, href }]`
  - a separate `set.page` naming the page's view, also an amendment
  - the set page rendering the first view by name, as first planned
- **Why**: review 2 found that, with views ordered by name, a later view
  whose name sorted first would silently become the set page. With one
  view per set type, enforced by a test, no view can take the page's place
  unannounced. A second view becomes the deliberate decision ADR-0081
  already anticipates, which can designate the page as it widens the
  port. Nothing changes on the wire, and no ADR changes.
- **Cost**: a second view for a set type needs that decision first.
- **Enforced at**:
  - `meta/specs/2026-11-24-set-member-api.md` — `one view, and the set page renders it; a second view needs a decision on`
  - `cli/views/tests/presenters.rs` — `names.len() <= 1,`
- **Pinned by**: `cli/views/tests/presenters.rs::each_set_type_presents_at_most_one_view`

### D14: Empty states are note entries, and the page's chrome is the renderer's

- **Decided in**: review
- **Status**: active
- **Alternatives**:
  - first-class slots: an `Entry.empty`, and a `chrome` block of generic
    labels on every document, which each presenter fills
  - the vocabulary as first planned, with invented notice titles and a
    renderer composing chrome against the Wording convention
- **Why**: review 2 found that the export's in-section empty states, its
  untitled unreadable-outline notice and the page's chrome had no
  element. The export draws an empty state and an unrecognised
  document's note in one box, `ac-rset__empty`, differing only in
  whether a title line is filled, so a note entry with an optional
  `label` reproduces both. `Notice.title` became optional. The removed and
  not-found states, the deletion toast, the link back to the set and the
  checkbox text belong to the page shell, not to any set's content, so
  the renderer words them as the export does. A missing outline beside
  findings and a missing brief got their own notes, so a case-variant
  `Outline.md` no longer reads as "No outline yet" once findings exist.
- **Cost**: the Wording convention no longer covers every label on the
  page; two new labels await the author's wording approval.
- **Enforced at**: `meta/specs/2026-11-24-set-member-api.md` — `approved export words it, from the set's title and the member's path:`
- **Pinned by**:
  - `cli/research-views/tests/topic_page.rs::a_set_with_findings_but_no_outline_notes_that_every_finding_is_unmatched`
  - `cli/research-views/tests/topic_page.rs::a_set_without_a_brief_notes_that_only_web_is_researched`
  - `cli/research-views/tests/topic_page.rs::an_unreadable_outline_s_notice_has_no_title`
  - `cli/research-views/tests/wording.rs::every_label_reads_as_the_export_words_it`

### D15: The Unicode facts live in a network-free technical library

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - `research-views` depending on `research-adapters` for its
    `UnicodeTables`, which the crate lint allows, but which brings
    reqwest, rustls, hickory-resolver, tokio and html5gum into the
    visualiser's binary
  - `research-views` folding over ICU itself, a second copy of the
    category set
- **Why**: the visualiser must compare questions exactly as `conduct`
  does, without a network stack. One library holds the fold and the
  hidden-character test once, and each adapter's `UnicodeTables` only
  delegates, since a technical library may not implement a domain port.
- **Cost**: one more crate to register, and the two-method delegate is
  kept in each adapter that needs it.
- **Enforced at**:
  - `cli/unicode-text/Cargo.toml` — `role = "technical-library"`
  - `cli/research-adapters/src/unicode_text.rs` — `unicode_text::nfkc(text)`
- **Pinned by**:
  - `cli/unicode-text/src/lib.rs::tests::compatibility_forms_fold_to_their_plain_form`
  - `tests/unit/tasks/test_crate_dependencies.py::test_the_shipped_declarations_match_the_expected_table`

### D16: `research-views` is a research adapter held to a permit list

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - presenting from `research-adapters`, which D15 rules out for the
    network stack it would bring into the visualiser
  - a deny-only rule, as `unicode_text_reads_no_world` is, which would
    admit serde, a YAML reader or any other crate
- **Why**: `research-views` only words what `research` decides. A permit
  list of the crates it presents with keeps it from growing a parser or
  a frontmatter reader of its own, and the deny keeps the filesystem,
  process, network and environment out of the permitted `std`.
- **Cost**: the crate writes one single-item `use` per import, and each
  crate it comes to need, such as `corpus` and `research_declarations`,
  widens the permit by hand.
- **Enforced at**:
  - `cli/research-views/Cargo.toml` — `context = "research"`
  - `cli/pup.ron` — `name: "research_views_reads_no_world",`
- **Pinned by**:
  - `tests/integration/pup/test_import_rule.py::test_research_views_rule_rejects_reading_the_filesystem`
  - `tests/integration/pup/test_import_rule.py::test_research_views_rule_rejects_a_crate_it_does_not_present_with`
  - `tests/unit/tasks/test_crate_dependencies.py::test_the_shipped_declarations_match_the_expected_table`

### D17: The visualiser server names no set-owning context, with no exemption

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - exempting the one file that composes the presenters, as D6's first
    alternative would have needed
  - fencing the server's `[dependencies]` only, which a dev-dependency or
    a renamed path could slip past in the source
- **Why**: ADR-0081 keeps ADR-0078's consequence that the visualiser holds
  no knowledge of any named doc type. With the `views` assembly handing
  it every presenter, nothing in the server needs to name a research or
  design crate, so a fence with no exemption can say so outright, in the
  source and in the manifest.
- **Cost**: a server change that wants a research type must go through
  the `views` assembly or `corpus::set::page`, never a direct import.
- **Enforced at**:
  - `cli/corpus-adapters/tests/doc_type_declarations_are_single_source.rs` — `fn visualiser_server_names_no_set_owning_context() {`
  - `cli/corpus-adapters/tests/doc_type_declarations_are_single_source.rs` — `fn visualiser_server_depends_on_no_set_owning_context() {`
- **Pinned by**:
  - `cli/corpus-adapters/tests/doc_type_declarations_are_single_source.rs::visualiser_server_names_no_set_owning_context`
  - `cli/corpus-adapters/tests/doc_type_declarations_are_single_source.rs::the_set_owning_context_scan_flags_a_seeded_path`
  - `cli/corpus-adapters/tests/doc_type_declarations_are_single_source.rs::visualiser_server_depends_on_no_set_owning_context`

### D18: The fence reads code outside comments and literals, test modules included

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - matching the plan's patterns against the raw text, which would flag a
    comment such as "the design as exported"
  - reading only production code, as the doc-type scans do, which would
    let a test module name a research crate
- **Why**: a crate is named in code, not in prose or a string, and the
  fence has no exemption, so a server test module is held to it too. The
  alias pattern gained the identifier boundary the path pattern has, so
  `redesign as` is not read as `design as`. The manifest check also reads
  a dependency's `package`, so a renamed dependency is caught.
- **Cost**: `cli-test-support` gains another reading of a source,
  `code_outside_comments_and_literals`, beside `production_code`.
- **Enforced at**:
  - `cli/cli-test-support/src/source_scan.rs` — `pub fn code_outside_comments_and_literals(source: &str) -> String {`
  - `cli/corpus-adapters/tests/doc_type_declarations_are_single_source.rs` — `code_outside_comments_and_literals(source)`
  - `cli/corpus-adapters/tests/doc_type_declarations_are_single_source.rs` — `.get("package")`
- **Pinned by**:
  - `cli/cli-test-support/tests/source_scan.rs::code_keeps_test_gated_items_and_blanks_comments_and_literals`
  - `cli/corpus-adapters/tests/doc_type_declarations_are_single_source.rs::the_set_owning_context_scan_flags_a_seeded_path`
  - `cli/corpus-adapters/tests/doc_type_declarations_are_single_source.rs::visualiser_server_depends_on_no_set_owning_context`

### D19: Each slot is matched alone against the built paths

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - `SetMatcher` reporting which slot a path filled, which would widen
    `corpus`'s public surface for one test
  - matching the built paths against the whole declaration, which cannot
    tell the slots apart, since every topic slot is a document
- **Why**: `SetMatcher::classify` answers only a member's kind, and the
  first slot to match wins. A declaration holding one slot answers whether
  that slot, and no other, holds a built path, so a slot no builder fills
  fails the test by its pattern.
- **Cost**: the test leaks one small declaration per slot, because a
  matcher takes only a `'static` declaration.
- **Enforced at**: `cli/research/tests/topic_set_shape.rs` — `fn alone(slot: &'static MemberSlot) -> &'static SetDeclaration {`
- **Pinned by**: `cli/research/tests/topic_set_shape.rs::every_slot_of_a_topic_set_holds_a_path_it_builds`

### D20: `research` reaches only corpus's value and frontmatter modules

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - permitting the whole of `corpus`, as the `work` and `migrate` rules do
  - permitting the crate-root re-exports, such as `corpus::Mapping`, too
- **Why**: `research` needs `corpus` only to translate a member's
  frontmatter into its own stored values. A permit for the whole crate
  would let the domain reach the store, the scanner and the doc-type
  catalogue, and a permit for the crate root could not tell a value
  re-export from anything else there.
- **Cost**: `research` imports corpus values by their module paths, never
  by the shorter re-exports.
- **Enforced at**: `cli/pup.ron` — `"^corpus::(value|frontmatter)(::|$)",`
- **Pinned by**:
  - `tests/integration/pup/test_import_rule.py::test_research_rule_permits_reading_a_corpus_value`
  - `tests/integration/pup/test_import_rule.py::test_research_rule_rejects_reaching_the_corpus_store`
  - `tests/integration/pup/test_import_rule.py::test_real_domain_rule_rejects_an_extra_allowance_not_its_own`

### D21: A member's parsed fields are boxed

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - `Frontmatter::Parsed(Fields)`, as the plan sketched it, with clippy's
    `large_enum_variant` lint expected away
- **Why**: `Fields` holds every key a member reads, so `Parsed` dwarfs
  `Malformed` and `Absent`, and the workspace denies clippy's warnings.
  Boxing satisfies the lint without an exemption, which this repository
  grants nowhere for that lint; `Member::fields` still lends a plain
  `&Fields`.
- **Cost**: one allocation per parsed member, and `Box::new` wherever a
  test builds parsed frontmatter by hand.
- **Enforced at**: `cli/research/src/topic/member.rs` — `Parsed(Box<Fields>),`
- **Pinned by**: `cli/research/src/topic/member.rs::tests::a_member_with_parsed_frontmatter_has_fields`

### D22: A set is reopened when it is researching with the synthesis as its primary

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - a `reopened` flag stamped in the manifest by a later `outline` or
    `conduct`
  - reading any `researching` set that has a synthesis as reopened
- **Why**: a reopened set already reads `status: researching` with
  `primary: synthesis.md`, as PP-1002 records, so the mark is derived
  from what the manifest holds and needs no new field for a writer to
  keep in step. A synthesis written in an earlier round is not enough:
  the primary is what says the set was closed and opened again.
- **Cost**: a manifest whose `primary` is moved off the synthesis by hand
  loses the reopened mark.
- **Enforced at**: `cli/research/src/topic/lifecycle.rs` — `status == SetStatus::Researching && primary == Some(SYNTHESIS)`
- **Pinned by**:
  - `cli/research/src/topic/lifecycle.rs::tests::a_researching_set_whose_primary_is_the_synthesis_is_reopened`
  - `cli/research/src/topic/lifecycle.rs::tests::a_researching_set_whose_primary_is_the_brief_is_not_reopened`
  - `cli/research/src/topic/lifecycle.rs::tests::a_synthesised_or_complete_set_is_never_reopened`

### D23: A manifest is untrusted for unparseable frontmatter or a status outside the five

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - trusting a readable `round_count` beside a bad `status`
  - reading a manifest with no frontmatter as unparseable rather than as
    recording no status
- **Why**: every other judgement the reading makes of the set, its
  status, its reopened mark and its documents' staleness, rests on the
  manifest's status, so a manifest that cannot name one of the five is
  not trusted for any of them. A manifest with no frontmatter parses, and
  simply records no status, so its fault names no status rather than
  calling it unparseable.
- **Cost**: a manifest with a mistyped status loses its counts and marks
  on the page until it is fixed.
- **Enforced at**: `cli/research/src/topic/lifecycle.rs` — `return Self::Untrusted(ManifestFault::BadStatus(None));`
- **Pinned by**:
  - `cli/research/src/topic/lifecycle.rs::tests::a_manifest_with_unparseable_frontmatter_is_untrusted`
  - `cli/research/src/topic/lifecycle.rs::tests::a_manifest_with_no_frontmatter_is_untrusted_naming_no_status`
  - `cli/research/src/topic/lifecycle.rs::tests::a_manifest_naming_a_status_outside_the_five_is_untrusted_naming_it`
  - `cli/research/src/topic/lifecycle.rs::tests::a_manifest_naming_no_status_is_untrusted`

### D24: A missing or unreadable stored count reads as 0 where a number is needed

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - untrusting the manifest when its `round_count` is unreadable
  - carrying the count's fault into every rule that needs the number
- **Why**: the manifest's trust rests on its status alone (D23), and a
  document that records no `rounds_covered` covers no round, as the
  freshness check already reads it. One reading of 0, in `StoredCount`,
  keeps every rule that needs a number from deciding it again.
- **Cost**: a manifest whose `round_count` is unreadable shows 0 rounds
  rather than a fault.
- **Enforced at**:
  - `cli/research/src/topic/counts.rs` — `pub const fn or_zero(&self) -> u32 {`
  - `cli/research/src/topic/lifecycle.rs` — `round_count: fields.round_count.or_zero(),`
  - `cli/research/src/topic/staleness.rs` — `let rounds_covered = rounds_covered.or_zero();`
- **Pinned by**:
  - `cli/research/src/topic/counts.rs::tests::a_missing_or_unreadable_count_reads_as_zero`
  - `cli/research/src/topic/lifecycle.rs::tests::a_trusted_manifest_reads_an_unreadable_or_missing_round_count_as_zero`
  - `cli/research/src/topic/staleness.rs::tests::a_missing_or_unreadable_rounds_covered_covers_no_round`

### D25: Staleness is judged only against a trusted manifest

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - working staleness out from a readable `round_count` beside a bad
    `status`
  - judging an untrusted manifest's documents as fresh
- **Why**: PP-1002 has an untrusted manifest leave the synthesis and every
  report with no staleness, which is distinct from reporting them as not
  stale. Taking a trusted `Manifest`, never a `ManifestStanding`, makes
  the type say so: there is no staleness to ask for under an untrusted
  manifest.
- **Cost**: a set whose manifest records a mistyped status shows no stale
  marks at all until it is fixed.
- **Enforced at**:
  - `cli/research/src/topic/staleness.rs` — `pub fn of_synthesis(`
  - `cli/research/src/topic/staleness.rs` — `pub fn of_report(`
- **Pinned by**:
  - `cli/research/src/topic/staleness.rs::tests::a_synthesis_covering_fewer_rounds_than_the_manifest_is_behind`
  - `cli/research/src/topic/staleness.rs::tests::a_document_covering_every_round_of_an_unopened_set_is_fresh`

### D26: A report is stale only for rounds, never for reopening

- **Decided in**: plan
- **Status**: active
- **Alternatives**: marking a report written before a set was reopened
  stale, as the synthesis is
- **Why**: a report answers one question from the findings it covered. A
  reopened set has not yet changed what those rounds found, so only a
  round the report does not cover makes it stale; the synthesis, which
  closes the set, is what reopening outdates.
- **Cost**: a report in a reopened set looks fresh until a new round is
  recorded.
- **Enforced at**: `cli/research/src/topic/staleness.rs` — `let causes = behind_rounds(manifest, rounds_covered)`
- **Pinned by**: `cli/research/src/topic/staleness.rs::tests::a_report_is_stale_only_for_rounds`

### D27: A document name is exact only with a lower-case `.md` extension

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - a `.md` extension in any case, as the entry rules accept today
  - a case-insensitive whole name, so `Outline.md` would be the outline
- **Why**: ADR-0082 recognises a research document only at its exact name.
  The skill's templates write lower-case names, and on a case-sensitive
  filesystem `a.md` and `a.MD` are two files, so accepting both would make
  what is read depend on the platform. One predicate holds the rule, for
  recognition now and for the entry rules in Phase 8.
- **Cost**: a hand-renamed `.MD` file stops being read, and is named as
  misnamed rather than silently counted.
- **Enforced at**: `cli/research/src/topic/layout/entry.rs` — `pub fn is_markdown_name(name: &str) -> bool {`
- **Pinned by**:
  - `cli/research/src/topic/layout/entry.rs::tests::a_markdown_name_has_a_lower_case_md_extension`
  - `cli/research/src/topic/layout/entry.rs::tests::a_level_note_entry_needs_a_lower_case_md_extension`

### D28: A level note joins any finding entry, not only an allocated stem

- **Decided in**: plan
- **Status**: active
- **Alternatives**: the planner's level-note grammar, which admits only the
  trees under a stem a writer could have allocated
- **Why**: rule 4 recognises a level note at
  `findings/<name>.levels/<lineage>.md` whenever `<name>.md` is a finding
  entry, so a hand-named finding's tree is shown with it rather than listed
  as unrecognised. The planner keeps its stricter grammar, since a writer
  only writes under allocated stems.
- **Cost**: the reading and the planner admit different level-note paths;
  a note under a hand-named finding is shown but never planned from.
- **Enforced at**: `cli/research/src/topic/layout/entry.rs` — `if !is_finding_entry(&format!("{finding_basename}.md"))`
- **Pinned by**:
  - `cli/research/src/topic/layout/entry.rs::tests::a_level_note_entry_joins_a_hand_named_finding`
  - `cli/research/src/topic/layout/entry.rs::tests::a_level_note_entry_needs_a_finding_entry_name_and_a_lineage`

### D29: A misnamed extension is judged against its own directory listing

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - probing the lower-case path on disk, which on a case-insensitive
    filesystem finds the entry itself
  - renaming over a lower-case twin, which would lose one of the two files
- **Why**: rule 10 stops `conduct` on an entry that would be a finding,
  level note or report but for its extension's case, rather than read
  around it or write over it. Whether its lower-case name is taken is
  answered from the names in the same listing, so the answer is the same on
  every filesystem, and a taken name is to be removed or merged, never
  renamed over. The remedy names the entry's lower-case name, which is what
  `conduct`'s message words.
- **Cost**: the caller must pass the whole listing beside each name.
- **Enforced at**: `cli/research/src/topic/layout/entry.rs` — `ExtensionRemedy::RemoveOrMergeInto(target)`
- **Pinned by**:
  - `cli/research/src/topic/layout/entry.rs::tests::an_entry_right_but_for_its_extension_case_is_a_misnamed_extension`
  - `cli/research/src/topic/layout/entry.rs::tests::a_name_that_would_not_be_an_entry_in_any_case_is_no_misnamed_extension`
  - `cli/research/src/topic/layout/entry.rs::tests::a_misnamed_extension_whose_lower_case_name_is_taken_is_removed_or_merged`

### D30: A misnamed extension's target is taken by a sibling equal to it in any case

- **Decided in**: implementation
- **Status**: superseded by D57
- **Alternatives**: reusing `TakenNames::hold`, which lower-cases only the
  listed names and so assumes the name it is asked about is already lower
  case, as a report slug always is
- **Why**: a finding entry may be hand-named with capitals, such as
  `07-Hand Named.MD`, whose target `07-Hand Named.md` would be held by a
  `07-hand named.md` on a case-insensitive filesystem. Lower-casing both
  sides says so, where `hold` would call the name free and suggest a rename
  that collides.
- **Cost**: on a case-sensitive filesystem such a pair is reported as
  taken although a rename would succeed.
- **Enforced at**: `cli/research/src/topic/layout/entry.rs` — `sibling != name && sibling.to_lowercase() == target.to_lowercase()`
- **Pinned by**: `cli/research/src/topic/layout/entry.rs::tests::a_hand_named_entry_s_lower_case_name_is_taken_in_any_case`

### D31: A member is recognised only when the kind it names belongs at its path

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - inferring a member's kind from where it sits, as the set shape
    classifies a path
  - trusting the kind a member names wherever it sits
- **Why**: ADR-0082 recognises a document only at its exact name, and the
  skill's templates write `kind` on every document. Requiring both means a
  stray file is never read as a document by accident of its name, and a
  document moved or renamed by hand is named as unrecognised rather than
  read at the wrong place. The manifest is the set's root, so its own kind
  is no member kind.
- **Cost**: a document whose `kind` is missing or mistyped is unrecognised
  even at its exact name, until its frontmatter is fixed.
- **Enforced at**: `cli/research/src/topic/recognition.rs` — `let kind = TopicMemberKind::named(named).ok_or_else(|| {`
- **Pinned by**:
  - `cli/research/src/topic/recognition.rs::tests::each_kind_belongs_at_its_place_in_the_layout`
  - `cli/research/src/topic/recognition.rs::tests::every_unrecognised_member_gets_its_own_reason`

### D32: Inside its kind's directory a member is misnamed, outside it misplaced

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - one reason for any member not where its kind lives
  - judging misplacement by the directory the member's name implies
    rather than the one its kind lives in
- **Why**: rule 5 splits the two because their remedies differ: a
  misplaced document is moved, or its `kind` corrected, while a misnamed
  one is renamed within its directory. The top level, `findings/` and
  `reports/` are the three homes, and a misplaced member carries the
  directory it was found in, `None` for the top level.
- **Cost**: a level note with an unparseable lineage and a finding at a
  wrong depth both read as misnamed, though neither is fixed by a rename of
  its extension alone.
- **Enforced at**: `cli/research/src/topic/recognition.rs` — `if directory == home_of(kind) {`
- **Pinned by**:
  - `cli/research/src/topic/recognition.rs::tests::a_name_its_kind_does_not_accept_is_misnamed`
  - `cli/research/src/topic/recognition.rs::tests::every_unrecognised_member_gets_its_own_reason`

### D33: A level note is orphaned unless its finding is recognised

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - recognising a level note by its own path alone, whatever its finding
  - joining a note to a finding present at its path whatever the
    finding's recognition
- **Why**: rule 5 shows a level note only under the finding it was
  composed for. A note whose finding is missing or itself unrecognised has
  no finding to be shown under, so it is listed as unrecognised, naming
  the finding path it needs, rather than dropped or shown loose.
- **Cost**: fixing an unrecognised finding also changes the standing of
  every note in its tree.
- **Enforced at**: `cli/research/src/topic/recognition.rs` — `(!findings.contains(finding_path.as_str()))`
- **Pinned by**:
  - `cli/research/src/topic/recognition.rs::tests::a_level_note_whose_finding_is_absent_is_orphaned`
  - `cli/research/src/topic/recognition.rs::tests::a_level_note_whose_finding_is_unrecognised_is_orphaned`
  - `cli/research/src/topic/recognition.rs::tests::a_level_note_joins_a_finding_with_a_hand_written_name`

### D34: A brief or outline is unrecognised only when no present member is recognised as it

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - naming every present but unrecognised member as the document
  - naming one whenever any present member is unrecognised, even beside
    the recognised document
- **Why**: rule 9 reads a document whenever one present member is
  recognised as it, so a misnamed twin beside the real outline does not
  stop `conduct` or the gate; the twin is still listed among the
  unrecognised members. When none is recognised, one member is named, the
  first by path, so the same set always names the same member.
- **Cost**: a second case-variant twin is named only once the first is
  fixed.
- **Enforced at**: `cli/research/src/topic/recognition.rs` — `if self.recognised_document(document).is_some() {`
- **Pinned by**:
  - `cli/research/src/topic/recognition.rs::tests::a_recognised_outline_beside_a_misnamed_one_leaves_nothing_unrecognised_as_the_outline`
  - `cli/research/src/topic/recognition.rs::tests::of_two_unrecognised_outlines_the_first_by_path_is_named`
  - `cli/research/src/topic/recognition.rs::tests::a_present_but_unrecognised_brief_or_outline_is_found`

### D35: Only a numbered round heading starts a group, and only items show a leading group

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - ending a round at any later heading, so a checkbox under `## Notes`
    would belong to no round
  - grouping items by round number, which would merge two headings that
    name the same round
  - always showing a leading group, empty or not
- **Why**: rule 3 keeps the planner's reading of an outline, where every
  checkbox is an item and only a `## Round N` heading names a round. A
  group per heading, in written order, keeps an empty round visible, and
  the leading group exists only to hold items written before the first
  heading.
- **Cost**: a checkbox written under a closing heading such as `## Notes`
  reads as an item of the last round.
- **Enforced at**:
  - `cli/research/src/topic/outline.rs` — `round = Some(number);`
  - `cli/research/src/topic/outline.rs` — `(group.number.is_some() || !items.is_empty()).then_some(`
- **Pinned by**:
  - `cli/research/src/topic/outline.rs::tests::a_checkbox_under_a_later_heading_joins_the_last_round`
  - `cli/research/src/topic/outline.rs::tests::a_heading_that_names_no_number_starts_no_group`
  - `cli/research/src/topic/outline.rs::tests::each_round_heading_starts_a_group_in_written_order`
  - `cli/research/src/topic/outline.rs::tests::no_leading_group_appears_when_no_item_precedes_the_first_heading`

### D36: Two questions are equal after folding and collapsing, with letter case kept

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - comparing questions as written
  - folding letter case as well, so "how do agents plan?" would ask the
    same as "How do agents plan?"
- **Why**: the planner already matches a finding to an outline item by
  NFKC folding and whitespace collapsing, and the topic reading must place
  findings exactly as `conduct` plans them. One table of comparisons,
  read by both, keeps them in step. Letter case and punctuation are kept,
  as `conduct` keeps them, so a finding whose question was retyped in
  another case is shown as unmatched, as `conduct` warns of it.
- **Cost**: a question retyped with a different letter case is a different
  focus area.
- **Enforced at**:
  - `cli/research/src/topic/question.rs` — `.fold(question)`
  - `cli/research/tests/fixtures/question-comparisons.tsv` — `How do agents plan?	how do agents plan?	unequal`
- **Pinned by**:
  - `cli/research/src/topic/plan.rs::tests::a_finding_answers_an_item_exactly_when_the_comparison_table_says_their_questions_are_equal`
  - `cli/research/src/topic/focus_area.rs::tests::a_focus_area_places_findings_as_the_comparison_table_says`

### D37: A finding asking no question is unmatched, and one naming no profile is unassigned

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - listing a finding with no `question` as unrecognised
  - leaving a finding with no `source_profile`, or one its focus area does
    not assign, out of its focus area
- **Why**: rule 6 keeps every recognised finding on the page. A finding
  that asks no question has no focus area to be shown under, so it is
  unmatched. One that asks a focus area's question belongs to it whatever
  profile it names, and the unassigned mark says it answers none of the
  focus area's pairs.
- **Cost**: a finding with a mistyped profile shows under its focus area
  while its pair still reads as outstanding.
- **Enforced at**:
  - `cli/research/src/topic/focus_area.rs` — `let Some(question) = question else {`
  - `cli/research/src/topic/focus_area.rs` — `unassigned_profile: !source_profile`
- **Pinned by**:
  - `cli/research/src/topic/focus_area.rs::tests::a_finding_asking_no_question_is_unmatched`
  - `cli/research/src/topic/focus_area.rs::tests::a_finding_naming_a_profile_its_focus_area_does_not_assign_is_unassigned`
  - `cli/research/src/topic/focus_area.rs::tests::a_finding_naming_no_profile_belongs_and_is_unassigned`

### D38: Profiles compare exactly as written, letter case included

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: comparing profile names in any letter case, so a
  finding stamped `Web` would answer a `web` pair
- **Why**: the planner compares a finding's `source_profile`, the brief's
  `source_profiles` and an item's profiles exactly, and a profile names a
  `<name>-profile` skill and the stem a finding is written under, both
  case-sensitive. Reading them any other way would show a pair as
  researched that `conduct` still plans.
- **Cost**: a hand-edited profile in another letter case is unassigned
  and answers no pair.
- **Enforced at**:
  - `cli/research/src/topic/focus_area.rs` — `self.profiles.iter().any(|assigned| assigned == profile)`
  - `cli/research/src/topic/brief.rs` — `self.0.iter().any(|listed| listed == profile)`
  - `cli/research/src/topic/pair_state.rs` — `== Some(pair.profile.as_str())`
- **Pinned by**:
  - `cli/research/src/topic/focus_area.rs::tests::a_focus_area_assigns_exactly_the_profiles_its_items_name`
  - `cli/research/src/topic/focus_area.rs::tests::a_finding_naming_a_profile_its_focus_area_does_not_assign_is_unassigned`
  - `cli/research/src/topic/brief.rs::tests::a_listed_profile_is_listed`
  - `cli/research/src/topic/pair_state.rs::tests::a_finding_naming_a_profile_in_another_letter_case_answers_no_pair`

### D39: Focus areas yield each outline item with the focus area recorded while grouping

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - a caller pairing `Outline::rounds` with the focus areas by position
  - a caller folding each item's question again to look its focus area up
- **Why**: `FocusAreas` borrows the outline it was built from and keeps
  each item's index as it groups them, so no caller can pair the items
  with a different outline, or fold a question differently from the
  grouping.
- **Cost**: the placed rounds are held beside the focus areas for the
  life of the outline's borrow.
- **Enforced at**: `cli/research/src/topic/focus_area.rs` — `focus_area: asked(&mut areas, item, unicode),`
- **Pinned by**: `cli/research/src/topic/focus_area.rs::tests::every_outline_item_is_yielded_with_its_focus_area`

### D40: A brief that is not recognised, or names no profiles, lists only the web

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - reading `source_profiles` from `brief.md` whatever its `kind`, as
    `research-adapters` reads it today
  - listing every profile when the brief names none
- **Why**: rule 1 reads the brief's profiles only from the recognised
  brief, so an unrecognised `brief.md` is read around exactly as `conduct`
  will read around it. A missing or silent brief researches only the
  default profile, as the planner already assumes; an explicit empty
  list is the author's choice to research nothing.
- **Cost**: a brief whose `kind` is missing or mistyped stops its listed
  profiles from being researched until it is fixed.
- **Enforced at**: `cli/research/src/topic/brief.rs` — `.unwrap_or_else(|| vec![DEFAULT_PROFILE.to_owned()]),`
- **Pinned by**:
  - `cli/research/src/topic/brief.rs::tests::a_brief_naming_no_profiles_lists_only_the_default_profile`
  - `cli/research/src/topic/brief.rs::tests::an_empty_profile_list_lists_no_profile`

### D41: Findings read by round, then path, with an unreadable round last

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - by path alone, which follows the allocated index rather than the
    round a finding was researched in
  - an unreadable round read as round 0, first
- **Why**: a focus area asked across rounds shows its findings in the
  order the rounds researched them, and path breaks a tie the same way
  every time. A finding whose round cannot be read has no place among the
  rounds, so it follows them rather than claiming the first.
- **Cost**: a finding whose `round` was lost moves to the end of its
  focus area.
- **Enforced at**: `cli/research/src/topic/finding_order.rs` — `enum RoundRank {`
- **Pinned by**:
  - `cli/research/src/topic/finding_order.rs::tests::findings_read_by_round_then_path`
  - `cli/research/src/topic/finding_order.rs::tests::a_finding_without_a_readable_round_reads_last`

### D42: A pair is researched once answered, else skipped when the brief omits its profile

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - skipping a pair whose profile the brief omits even when a finding
    answers it
  - judging skips by installed profiles too, as the planner does
- **Why**: a finding on disk is research done, whatever the brief now
  lists, so the page shows it rather than hiding it as skipped. Of the
  planner's two skip reasons only the brief's is visible from the set, so
  an unanswered pair whose profile the brief lists is outstanding.
- **Cost**: a pair whose profile is listed but not installed reads as
  outstanding on the page while `conduct` reports it skipped.
- **Enforced at**:
  - `cli/research/src/topic/pair_state.rs` — `let state = if !answering.is_empty() {`
  - `cli/research/src/topic/pair_state.rs` — `} else if brief.lists(&pair.profile) {`
- **Pinned by**:
  - `cli/research/src/topic/pair_state.rs::tests::an_answered_pair_is_researched_even_when_the_brief_omits_its_profile`
  - `cli/research/src/topic/pair_state.rs::tests::an_unanswered_pair_whose_profile_the_brief_omits_is_skipped`
  - `cli/research/src/topic/pair_state.rs::tests::an_unanswered_pair_whose_profile_the_brief_lists_is_outstanding`

### D43: The entry rules, and so the counts, take only a lower-case `.md` extension

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - keeping a `.md` extension in any case for the planner and the counts,
    while recognition alone is exact
- **Why**: ADR-0082 has every reader in the research domain read a set
  alike. With the entry rules on `is_markdown_name`, `conduct`,
  `research topic counts` and recognition agree on which files are
  findings and reports, and recognition no longer applies the rule itself.
- **Cost**: a manifest count that included a `.MD` finding reads as stale
  until `synthesise` re-stamps it.
- **Enforced at**: `cli/research/src/topic/layout/entry.rs` — `!name.starts_with('.') && is_markdown_name(name)`
- **Pinned by**:
  - `cli/research/src/topic/layout/entry.rs::tests::a_finding_entry_needs_a_lower_case_md_extension`
  - `cli/research/src/topic/layout/entry.rs::tests::a_report_entry_needs_a_lower_case_md_extension`
  - `cli/research/src/topic/layout/entry.rs::tests::a_finding_entry_with_an_upper_case_extension_names_no_stem`
  - `cli/research/src/topic/counts.rs::tests::an_upper_case_extension_is_not_counted`

### D44: An unread document's remedy follows from its reason, and a rename only from its own kind

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - `plan_wording` and `research-views` each choosing the fix in their own
    wording tables
  - renaming any misnamed document to the exact name, whatever kind it
    names
- **Why**: one choice in `research` keeps `conduct`, the gate and the topic
  page from drifting (D10). Only a document that names its own kind is
  fixed by a rename; one naming another kind is fixed by its `kind`, and a
  rename onto an exact name another member holds would lose a file, so it
  is to be removed or merged.
- **Cost**: `orphaned` has a row that a top-level brief or outline cannot
  reach.
- **Enforced at**: `cli/research/src/topic/round_documents.rs` — `if *kind == document.kind() =>`
- **Pinned by**:
  - `cli/research/src/topic/round_documents.rs::tests::each_reason_gives_its_document_remedy`
  - `cli/research/src/topic/round_documents.rs::tests::a_remedy_other_than_a_rename_is_the_same_whether_the_exact_name_is_taken`

### D45: A brief's or outline's exact name is taken only by a member named exactly so

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: comparing the other present members' names to the exact
  name in any letter case, as a misnamed extension's target is compared
  (D30)
- **Why**: two members present as the same document can coexist only on a
  case-sensitive filesystem, since present means equal to the name in any
  letter case, and there only a member at exactly `outline.md` or
  `brief.md` blocks a rename onto it. D30 compares in any case because a
  hand-named finding's target may itself hold capitals; the exact name of
  a brief or outline never does.
- **Cost**: none known; on a case-insensitive filesystem only one member
  is ever present, so the comparison is never reached there.
- **Enforced at**: `cli/research/src/topic/round_documents.rs` — `.any(|member| member.path == exact_name && member.path != path);`
- **Pinned by**: `cli/research/src/topic/round_documents.rs::tests::an_unread_document_whose_exact_name_is_taken_is_to_be_removed_or_merged`

### D46: Only a recognised outline's text is planned from, and a recognised outline without text is unreadable

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - parsing `outline.md`'s text whatever its recognition, as
    `research-adapters` read it before
  - reading a recognised outline with no text as an empty outline
- **Why**: rule 9 reads an unrecognised document as absent, so its items
  are never planned, and `conduct` stops on it rather than plan around it.
  A recognised outline whose text cannot be had is not the same as one
  with no items, so the reading can mark it unreadable.
- **Cost**: the outline's text is read even when it is then ignored.
- **Enforced at**: `cli/research/src/topic/round_documents.rs` — `|| (Outline::default(), false),`
- **Pinned by**:
  - `cli/research/src/topic/round_documents.rs::tests::an_unrecognised_outline_plans_no_item_even_with_text_and_is_unread_as_the_outline`
  - `cli/research/src/topic/round_documents.rs::tests::outline_text_without_a_recognised_outline_is_ignored`
  - `cli/research/src/topic/round_documents.rs::tests::a_recognised_outline_without_text_is_unreadable`

### D47: `conduct` stops on misnamed extensions first, in path order, then on an unread outline, never on an unread brief

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - stopping on an unread brief too
  - naming only the first misnamed extension, or naming them in the order
    they were read
  - planning around an unread outline, as an outline with no items
- **Why**: edge rules 9 and 10. A misnamed finding, level note or report
  could be written over by a writer that allocates its lower-case name, so
  it stops `conduct` whatever else holds, and every such entry is named in
  one stable order so one pass fixes them all. An unread outline leaves
  nothing to plan, so `conduct` stops rather than finish a round that
  researched nothing. An unread brief still leaves `web` to research, so it
  is warned about.
- **Cost**: a set with a misnamed extension and an unread outline names
  the outline only once the extensions are fixed.
- **Enforced at**: `cli/research/src/topic/plan.rs` — `misnamed.sort_by(|a, b| a.path().cmp(b.path()));`
- **Pinned by**:
  - `cli/research/src/topic/plan.rs::tests::misnamed_extensions_stop_conduct_before_an_unread_outline`
  - `cli/research/src/topic/plan.rs::tests::misnamed_extensions_are_stopped_in_set_relative_path_order`
  - `cli/research/src/topic/plan.rs::tests::an_unread_outline_stops_conduct`
  - `cli/research/src/topic/plan.rs::tests::an_unread_brief_does_not_stop_conduct`

### D48: An unread outline raises no unmatched finding

- **Decided in**: plan
- **Status**: active
- **Alternatives**: warning of every finding as unmatched against the
  empty outline an unread one reads as
- **Why**: with the outline unread, no finding could match, so the warnings
  would only repeat the unread outline once per finding. An unread brief
  leaves the outline's items intact, so its unmatched findings are still
  warned of.
- **Cost**: none known; the outline is named by the stop.
- **Enforced at**: `cli/research/src/topic/plan.rs` — `if self.inputs.unread_outline().is_none() {`
- **Pinned by**:
  - `cli/research/src/topic/plan.rs::tests::an_unread_outline_raises_no_unmatched_finding`
  - `cli/research/src/topic/plan.rs::tests::an_unread_brief_still_warns_unmatched_findings`

### D49: `conduct` lists the set's top level and reads only the entries present as the brief or the outline

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - reading `brief.md` and `outline.md` by path, as before, which on macOS
    also opens an `Outline.md` and can never see an `outline.MD` beside
    `outline.md`
  - reading every top-level file and recognising them all
- **Why**: rule 9 judges presence by the directory's own entries, so every
  filesystem gives the same answer, and reading only what is present as a
  round document keeps a stray or unreadable file from failing the plan.
  Misnamed extensions are found the same way, each against its own
  directory's listing (D29): `findings/`, each `.levels/` tree the
  planner's grammar admits, and the files in `reports/`.
- **Cost**: `conduct` lists the set's top level on every plan.
- **Enforced at**:
  - `cli/research-adapters/src/topic.rs` — `if !RoundDocument::ALL`
  - `cli/research-adapters/src/topic.rs` — `MisnamedExtension::of(FINDINGS, name, &entries.names)`
  - `cli/research-adapters/src/topic.rs` — `misnamed.extend(MisnamedExtension::of(&levels, name, &names));`
  - `cli/research-adapters/src/topic.rs` — `.filter_map(|name| MisnamedExtension::of(REPORTS, name, &files))`
- **Pinned by**:
  - `cli/research-adapters/src/topic.rs::tests::a_stray_unreadable_top_level_file_is_not_read`
  - `cli/research-adapters/src/topic.rs::tests::an_outline_whose_stem_differs_in_case_is_unread_as_misnamed`
  - `cli/research-adapters/src/topic.rs::tests::a_case_variant_outline_beside_a_taken_exact_name_is_to_be_removed_or_merged`
  - `cli/research-adapters/src/topic.rs::tests::a_level_note_or_report_with_an_upper_case_extension_is_a_misnamed_extension`
  - `cli/research-adapters/src/topic.rs::tests::a_misnamed_extension_whose_lower_case_twin_is_listed_is_to_be_removed_or_merged`

### D50: An unread document is worded from its reason and its remedy, at the path its reader names it by

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - `plan_wording` choosing the fix from the reason itself
  - one path form, absolute or set-relative, everywhere
- **Why**: the remedy is chosen once in `research` (D44), so the wording
  only words it. The coded error names the absolute path as the CLI's other
  coded errors do, while the warning and the gate's `message` name the
  document as the set knows it. Only `conduct`'s brief warning carries a
  consequence, since only there is the run going ahead without it.
- **Cost**: the same document reads with two path forms depending on where
  it is reported.
- **Enforced at**: `cli/research-cli/src/plan_wording.rs` — `pub fn unread_message(unread: &UnreadDocument, path: &str) -> String {`
- **Pinned by**:
  - `cli/research-cli/src/plan_wording.rs::tests::each_document_and_reason_is_worded_with_its_fix`
  - `cli/research-cli/src/plan_wording.rs::tests::the_misnamed_extension_line_is_worded_in_both_remedies`

### D51: `conduct` stops straight after reading the set, before any ledger work

- **Decided in**: plan
- **Status**: active
- **Alternatives**: stopping after the ledger is settled or written, as
  other run errors do
- **Why**: ADR-0082 has `conduct` stop before any spawn or manifest edit, and
  a stopped round must leave the set as it found it, so a started run writes
  no ledger and a continued one leaves its ledger byte-identical.
- **Cost**: a continued run's ledger is not settled against the set on a
  stopped plan.
- **Enforced at**: `cli/research-cli/src/topic_command.rs` — `if let Some(stop) = inputs.stop() {`
- **Pinned by**:
  - `cli/research-cli/tests/topic_outstanding.rs::an_outline_without_its_kind_stops_conduct_before_the_run_starts`
  - `cli/research-cli/tests/topic_outstanding.rs::a_finding_with_an_upper_case_extension_stops_conduct_before_the_run_starts`
  - `cli/research-cli/tests/topic_outstanding.rs::an_outline_whose_stem_differs_in_case_stops_conduct_naming_the_rename`
  - `cli/research-cli/tests/topic_outstanding.rs::a_continued_run_stops_when_its_outline_loses_its_kind`

### D52: An unread brief is warned of in the plan's `warnings` and on stderr

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a typed field on the plan's JSON for the skill to word
- **Why**: the skill already relays every warning through its failure
  table, so the brief needs no new field, and the warning says what the
  round does without the brief and how to fix it.
- **Cost**: the skill matches the warning's text to give it its own row.
- **Enforced at**: `cli/research-cli/src/topic_command.rs` — `.filter(|unread| unread.document == RoundDocument::Brief)`
- **Pinned by**:
  - `cli/research-cli/tests/topic_outstanding.rs::a_brief_without_its_kind_is_warned_in_the_plan`
  - `cli/research-cli/tests/topic_outstanding.rs::a_brief_whose_stem_differs_in_case_is_warned_in_the_plan`

### D53: The consultation gate refuses at a documents gate, between freshness and conducted, on any unread brief or outline

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - refusing only on an unread outline, as `conduct` stops only on it
  - folding unread documents into the conducted gate's refusal
- **Why**: `ask` and `report` answer from the whole set, and an unread
  brief changes which pairs the conducted gate would call skipped, so
  either document unread makes the conducted judgement unsound; it is
  judged first. Its own gate gives the skill one fixed template. Each
  entry carries the domain reason's kebab-case `code`, a set-relative
  `message` and a `recovery` clause, with an absolute `path` like the
  verdict's other paths.
- **Cost**: consumers of `consultable` meet a new `gate` value, which they
  must treat as a refusal.
- **Enforced at**:
  - `cli/research/src/topic/consultation.rs` — `if !plan.unread.is_empty() {`
  - `cli/research-cli/src/consultable_command.rs` — `"gate": "documents",`
- **Pinned by**:
  - `cli/research/src/topic/consultation.rs::tests::a_plan_with_an_unread_document_is_refused_naming_it`
  - `cli/research/src/topic/consultation.rs::tests::an_unread_document_is_refused_before_the_conducted_check`
  - `cli/research-cli/tests/topic_consultable.rs::an_outline_without_its_kind_refuses_consultation`
  - `cli/research-cli/tests/topic_consultable.rs::a_brief_and_outline_without_their_kind_refuse_with_both_in_order`

### D54: The eval harness takes a finding only with a lower-case `.md` extension, as the CLI does

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keeping the harness's any-case rule, so `--check-only`
  would judge a `.MD` file a finding the CLI no longer reads
- **Why**: the harness copies the CLI's finding rule so it can judge a
  session's snapshots without running the CLI, and an integration test pins
  the two together; planting a `.MD` finding there lets that test fail when
  they drift.
- **Cost**: none known.
- **Enforced at**: `tasks/eval/ask_and_report/layout.py` — `and name.endswith(".md")`
- **Pinned by**:
  - `tests/unit/tasks/test_ask_and_report_layout.py::test_anything_else_is_no_finding`
  - `tests/integration/eval-fixtures/test_reference_corpus.py::test_the_harness_takes_as_findings_what_the_cli_does`

### D55: The documents gate's refusal is a headline, one item line per unread document, and a closing line

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - one line naming every unread document and its fix
  - the skill wording each document's fix itself from the reason code
- **Why**: it follows the conducted gate's split, so the eval harness
  matches it a line at a time, and each item line is the verdict's own
  `message` and `recovery`, so the skill rewords nothing. The headline's
  alternation names the documents listed; agreement between the headline
  and its items is left to the judge.
- **Cost**: three more fixed lines in the skill, and six more eval sessions
  in a new G5 family.
- **Enforced at**:
  - `tasks/eval/ask_and_report/formats.py` — `DOCUMENTS_ITEM = "- {message}; {recovery}."`
  - `skills/research/research-topic/SKILL.md` — `{verb} refused: {slug}'s {brief was|outline was|brief and outline were} not read.`
- **Pinned by**:
  - `tests/unit/tasks/test_research_structure.py::test_consulting_takes_its_verdict_from_consultable`
  - `tests/unit/tasks/test_research_structure.py::test_every_judged_ask_format_appears_in_the_skill`
  - `tests/unit/tasks/test_ask_and_report_eval.py::test_the_documents_refusal_names_each_document_it_did_not_read`
  - `tests/unit/tasks/test_ask_and_report_eval.py::test_the_documents_refusal_rejects_a_headline_that_does_not_agree`
  - `tests/unit/tasks/test_ask_and_report_corpus.py::test_the_shipped_scenarios_plan_every_acceptance_session`

### D56: The skill relays both coded stops and the unread-brief warning through rows of their own

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - leaving both codes to the generic `E_*` row and the warning to the
    catch-all
  - adding the stops to **Halting failures**, which is only for halts that
    withhold profiles
- **Why**: each needs its own next step: the outline's fix, both remedies
  for a misnamed extension, and, for the brief, re-running `conduct` once
  it is fixed so its profiles' pairs are researched. The warning's row is
  keyed on two phrases every unread-brief warning holds, so it matches a
  `Brief.md` warning, which names the member's own path. The `conduct`
  precondition leaves recognition to the CLI, so the skill never judges a
  `kind` itself.
- **Cost**: the warning row depends on the CLI's wording of the warning.
- **Enforced at**:
  - `skills/research/research-topic/SKILL.md` — `` | `E_TOPIC_RESEARCH_OUTLINE_NOT_READ` | the line verbatim; ``
  - `skills/research/research-topic/SKILL.md` — `` | `E_TOPIC_RESEARCH_MISNAMED_EXTENSION` | the line verbatim; ``
  - `skills/research/research-topic/SKILL.md` — `` | a warning holding both `was not read:` and `so only web is researched` | ``
- **Pinned by**:
  - `tests/unit/tasks/test_research_structure.py::test_an_outline_not_read_has_its_own_row`
  - `tests/unit/tasks/test_research_structure.py::test_a_misnamed_extension_has_its_own_row`
  - `tests/unit/tasks/test_research_structure.py::test_a_document_not_read_has_its_own_row`
  - `tests/unit/tasks/test_research_structure.py::test_the_unread_brief_row_matches_a_case_variant_brief`
  - `tests/unit/tasks/test_research_structure.py::test_the_conduct_precondition_leaves_recognition_to_conduct`

### D57: A misnamed extension's target is taken only by a sibling named exactly so

- **Decided in**: implementation
- **Status**: active
- **Supersedes**: D30
- **Alternatives**:
  - comparing the target with the other siblings in any letter case, as D30
    did
- **Why**: two names that differ only in letter case can coexist only on a
  case-sensitive filesystem, and there only a sibling named exactly the
  target blocks a rename onto it. This is the rule D45 applies to the brief
  and the outline, so `conduct` judges every taken name alike. The author
  approved the change.
- **Cost**: where two case variants of one entry are both misnamed, such as
  `07-a-web.MD` beside `07-a-web.Md`, each is told to rename to
  `07-a-web.md`; after the first rename, `conduct` names the second as
  taken.
- **Enforced at**: `cli/research/src/topic/layout/entry.rs` — `let taken = siblings.contains(&target);`
- **Pinned by**:
  - `cli/research/src/topic/layout/entry.rs::tests::a_misnamed_extension_s_lower_case_name_is_taken_only_by_an_exact_match`
  - `cli/research/src/topic/layout/entry.rs::tests::a_hand_named_entry_s_lower_case_name_is_taken_by_its_exact_twin`
  - `cli/research/src/topic/layout/entry.rs::tests::a_misnamed_extension_whose_lower_case_name_is_taken_is_removed_or_merged`

### D58: A finding's depth is its stamped count, or the research context's default of 1

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - a second depth type for the reading
  - showing an unreadable or zero stamp as a fault on the page
- **Why**: the research context already has `tree::Depth`, which refuses 0
  and defaults to 1, so the reading reuses it. A finding written before
  depth was stamped was researched to depth 1, and a stamp that is no
  depth says nothing better.
- **Cost**: a mistyped `depth` shows as depth 1 rather than as an error.
- **Enforced at**: `cli/research/src/topic/tree.rs` — `pub fn of(stamp: &StoredCount) -> Self {`
- **Pinned by**:
  - `cli/research/src/topic/tree.rs::tests::an_unstamped_depth_is_one`
  - `cli/research/src/topic/tree.rs::tests::a_stamped_depth_is_its_count`
  - `cli/research/src/topic/tree.rs::tests::an_unreadable_or_zero_depth_stamp_is_one`

### D59: A report's coverage is answered, partial, or kept as the text it records

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - dropping any coverage other than the two the skill writes
  - matching `answered` and `partial` in any letter case
- **Why**: a report's coverage decides its mark, so it is a rule in
  `research` (D10), not a reading the page makes. A value the skill never
  writes is kept, so the page can show what the report recorded rather
  than hide it; a blank or absent value records nothing.
- **Cost**: a hand-typed `Answered` shows as an unrecognised coverage.
- **Enforced at**: `cli/research/src/topic/coverage.rs` — `other => Self::Unrecognised(other.to_owned()),`
- **Pinned by**:
  - `cli/research/src/topic/coverage.rs::tests::answered_and_partial_are_coverage`
  - `cli/research/src/topic/coverage.rs::tests::any_other_value_is_unrecognised_keeping_its_text`
  - `cli/research/src/topic/coverage.rs::tests::absent_or_null_coverage_is_none`

### D60: A level note's level is its stamp, or else its lineage's level

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - always the lineage's level, ignoring the stamp
  - refusing a note whose stamp and lineage disagree, as the planner does
- **Why**: the export shows a note at its stamped level, falling back to
  the lineage's first segment. Showing a disagreeing note at its stamp
  keeps it visible rather than hidden; the planner keeps its stricter
  reading, a known divergence.
- **Cost**: a note whose stamp disagrees with its lineage is shown at a
  level the planner would reject.
- **Enforced at**: `cli/research/src/topic/level.rs` — `StoredCount::Count(level) if *level > 0 => Self(*level),`
- **Pinned by**:
  - `cli/research/src/topic/level.rs::tests::an_unstamped_level_is_its_lineage_s_level`
  - `cli/research/src/topic/level.rs::tests::a_stamped_level_is_its_count`
  - `cli/research/src/topic/level.rs::tests::an_unreadable_or_zero_level_stamp_is_its_lineage_s_level`

### D61: A member's fields apply every value-only rule, and a blank title or question is none

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - keeping each new key as a raw stored value for the reading to judge
  - keeping a blank title or question as empty text
- **Why**: `Fields` is the one place a member's frontmatter is read, so a
  rule that needs only the value (a depth, a coverage, a list of
  follow-ups, a title, a date) is applied there once. A level stays a
  stored count, because its rule needs the note's lineage. A blank title,
  question or coverage says nothing, as the export reads them, so a
  finding with a blank question is unmatched rather than matched to an
  empty one.
- **Cost**: `Fields` grows six fields that only the topic reading reads.
- **Enforced at**:
  - `cli/research/src/topic/member.rs` — `depth: Depth::of(&StoredCount::read(&value_at(DEPTH))),`
  - `cli/research/src/topic/member.rs` — `fn unless_blank(text: Option<String>) -> Option<String> {`
- **Pinned by**:
  - `cli/research/src/topic/member.rs::tests::fields_read_each_key_through_its_rule`
  - `cli/research/src/topic/member.rs::tests::a_follow_up_list_is_read_only_as_a_list_of_text`
  - `cli/research/src/topic/member.rs::tests::a_blank_title_question_or_coverage_is_none_and_a_scalar_title_is_its_text`
  - `cli/research/src/topic/member.rs::tests::a_date_is_read_only_from_text`

### D62: A set is titled by its trusted manifest's title, or else its id

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - an untrusted manifest's title, when its frontmatter still parses
  - the set's id always, as the server's member listing shows it
- **Why**: PP-1002 moved the title rule from the page into `research`. A
  manifest that cannot be trusted for its status is not trusted for its
  title either (D23), and the id always names the set.
- **Cost**: a set whose manifest records a mistyped status loses its title
  on the page until it is fixed.
- **Enforced at**:
  - `cli/research/src/topic/title.rs` — `pub fn set_title(standing: &ManifestStanding, set_id: &str) -> String {`
  - `cli/research/src/topic/lifecycle.rs` — `title: fields.title.clone(),`
- **Pinned by**:
  - `cli/research/src/topic/title.rs::tests::a_trusted_manifest_with_a_title_titles_the_set`
  - `cli/research/src/topic/title.rs::tests::a_trusted_manifest_without_a_title_is_titled_by_the_set_id`
  - `cli/research/src/topic/title.rs::tests::an_untrusted_manifest_is_titled_by_the_set_id_whatever_its_title`
  - `cli/research/src/topic/lifecycle.rs::tests::a_trusted_manifest_carries_its_title`

### D63: A set opens on its primary, else its brief, else its manifest, and on the brief alone when untrusted

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - opening on the recognised brief only
  - opening on the manifest under an untrusted manifest
- **Why**: PP-1002 moved this rule from PP-1001's page into `research`. The
  member at `brief.md` is opened on whatever its recognition, because the
  page shows every member, and an unrecognised brief still says what the
  set is about. An untrusted manifest's `primary` is not trusted, and its
  banner already names the manifest.
- **Cost**: an untrusted set without a brief opens on no member, showing
  the banner alone.
- **Enforced at**: `cli/research/src/topic/opening.rs` — `ManifestStanding::Untrusted(_) => brief,`
- **Pinned by**:
  - `cli/research/src/topic/opening.rs::tests::a_set_opens_on_the_member_its_primary_names`
  - `cli/research/src/topic/opening.rs::tests::a_primary_naming_no_member_or_no_primary_opens_on_the_brief`
  - `cli/research/src/topic/opening.rs::tests::with_no_usable_primary_and_no_brief_the_set_opens_on_the_manifest`
  - `cli/research/src/topic/opening.rs::tests::an_untrusted_manifest_opens_on_the_brief_whatever_its_primary`
  - `cli/research/src/topic/opening.rs::tests::an_untrusted_manifest_without_a_brief_opens_on_no_member`
  - `cli/research/src/topic/opening.rs::tests::an_unrecognised_brief_md_is_still_opened_on`

### D64: The outline's round lines run from its first shown group to its last round heading or item

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - from the first round heading to the next non-round heading, as the
    export's `splitOutlineBody` cuts it
  - only the lines of items, leaving every heading in the body
- **Why**: the checklist that replaces these lines draws every group the
  reading has, the leading items and an empty round included, so the
  range must cover each of them, and nothing the outline writes after
  them. A checkbox under a later heading joins the last round (D35), so
  the range ends at the last item wherever it sits. With no item there is
  no checklist, so no range.
- **Cost**: prose between two rounds is replaced along with them.
- **Enforced at**: `cli/research/src/topic/outline.rs` — `pub fn round_lines(&self) -> Option<RangeInclusive<usize>> {`
- **Pinned by**:
  - `cli/research/src/topic/outline.rs::tests::the_round_lines_run_from_the_first_round_heading_to_the_last_item`
  - `cli/research/src/topic/outline.rs::tests::leading_items_before_an_empty_round_heading_run_to_that_heading`
  - `cli/research/src/topic/outline.rs::tests::a_trailing_empty_round_heading_is_inside_the_round_lines`
  - `cli/research/src/topic/outline.rs::tests::an_outline_without_items_has_no_round_lines`

### D65: An outline's summary counts distinct round numbers, every item, and every pair once

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - counting round headings, as the export first did, so two headings
    naming one round count twice
  - counting a pair once per item that asks it, as the export first did
- **Why**: review 2 corrected the export to count each pair once, since a
  focus area asked in two rounds is researched once per profile, and the
  round count names how many rounds the outline plans, an empty one
  included.
- **Cost**: an outline repeating a round heading shows fewer rounds than
  headings.
- **Enforced at**: `cli/research/src/topic/reading/summary.rs` — `outline.rounds().filter_map(|round| round.number).collect();`
- **Pinned by**:
  - `cli/research/src/topic/reading/summary.rs::tests::the_summary_counts_a_pair_asked_in_two_rounds_once`
  - `cli/research/src/topic/reading/summary.rs::tests::the_summary_counts_distinct_round_numbers_and_every_item`

### D66: The reading lists every member, the root included, with its own title, date and status

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - the page reading each member's title, date and status from the
    snapshot itself
  - listing only the recognised members
- **Why**: D10 has the reading carry every fact the page shows, so each
  open member's header is worded from the reading, never from the
  snapshot. Every member is listed, recognised or not, since the page
  opens on any of them, and a member's kind is the one recognition gives
  it, never one inferred from where its path sits.
- **Cost**: the root carries no kind in the reading, since the manifest is
  no member kind; the page words its kind mark itself.
- **Enforced at**: `cli/research/src/topic/reading.rs` — `kind: kinds.get(member.path.as_str()).copied(),`
- **Pinned by**: `cli/research/tests/topic_reading.rs::every_member_is_listed_in_path_order_with_its_kind_title_date_and_status`

### D67: An outline item names the other rounds its focus area is asked in, all of them for a leading item

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - the page working the other rounds out from the focus areas
  - leaving a leading item with no other rounds
- **Why**: the export notes under an item the other rounds its question is
  asked in. An item before any heading belongs to no round, so every round
  its focus area is asked in is another.
- **Cost**: none known.
- **Enforced at**: `cli/research/src/topic/reading.rs` — `.filter(|asked| Some(*asked) != item.round())`
- **Pinned by**: `cli/research/tests/topic_reading.rs::an_item_lists_the_other_rounds_its_question_is_asked_in`

### D68: Staleness is read under a trusted manifest only, and a level note's follow-ups only from a list of text

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - fresh staleness, with no causes, under an untrusted manifest
  - showing a follow-up value that is not a list of text as one follow-up
- **Why**: PP-1002's criterion 12 has an untrusted manifest leave the
  synthesis and every report with no staleness, distinct from fresh (D25).
  A level note's `follow_ups` is a list the composer writes; any other
  value names none the page could show as a question.
- **Cost**: a hand-written single follow-up shows as "no follow-ups".
- **Enforced at**: `cli/research/src/topic/reading.rs` — `.and_then(|fields| fields.follow_ups.clone())`
- **Pinned by**:
  - `cli/research/tests/topic_reading.rs::an_untrusted_manifest_drops_status_and_marks_and_keeps_everything_else`
  - `cli/research/tests/topic_reading.rs::a_level_note_carries_its_lineage_level_question_and_follow_ups`

### D69: A tone's stage is one of five ordinal steps, and bodies tell a path not asked for from an unreadable one

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - a stage holding any number, checked when it is served
  - one "no body" answer for a path never asked for and for one that could
    not be read
- **Why**: the renderer's ordinal palette has five steps, so the model
  admits no sixth. A presenter must tell an outline the route could not
  read, which the page marks unreadable, from a path it never asked for.
  The model stays plain Rust with no serde, beside `Presentation` (D2).
- **Cost**: a set type with more than five lifecycle steps needs the
  palette, and this type, widened.
- **Enforced at**:
  - `cli/corpus/src/set/page.rs` — `pub fn at(ordinal: usize) -> Option<Self> {`
  - `cli/corpus/src/set/page.rs` — `pub fn body(&self, path: &str) -> Option<&BodyRead> {`
- **Pinned by**:
  - `cli/corpus/src/set/page.rs::tests::a_stage_admits_one_to_five_only`
  - `cli/corpus/src/set/page.rs::tests::bodies_find_a_read_body_by_path`
  - `cli/corpus/src/set/page.rs::tests::bodies_tell_a_path_not_asked_for_from_an_unreadable_one`

### D70: A set status is worded with the export's capitalised label

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: the lower-case status name, as the spec's example
  document shows it
- **Why**: the export's `StatusBadge` and its label index ("Briefed,
  Outlined, Researching, Synthesised, Complete") capitalise it, and
  PP-1002 asks for the five statuses as the export words them. The author
  chose the export's labels; the spec's example is brought into line in
  Phase 10.
- **Cost**: the status text differs from the domain's status name, so a
  consumer reading the text cannot match it against `SetStatus::name`.
- **Enforced at**: `cli/research-views/src/wording.rs` — `SetStatus::Researching => "Researching",`
- **Pinned by**: `cli/research-views/tests/wording.rs::every_label_reads_as_the_export_words_it`

### D71: The label table holds no row for the export's fallbacks

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: wording functions taking reason, kind and remedy codes
  as text, so each of the export's fallbacks could be reached and tabled
- **Why**: the reason, kind and remedy types are exhaustive, so no unknown
  value can reach the wording, and the export's fallbacks (an unknown
  reason, kind, directory, name or remedy) are unreachable. Tolerating
  unknown values is the frontend renderer's concern, under the spec's
  tolerance rules. The author agreed.
- **Cost**: the plan's "a row for each fallback" is not met; the export's
  fallback labels are not reproduced.
- **Enforced at**: `cli/research-views/tests/wording.rs` — `const LABEL_ROWS: usize = 91;`
- **Pinned by**: `cli/research-views/tests/wording.rs::every_label_reads_as_the_export_words_it`

### D72: An orphaned brief or outline is worded as having kind 'level-note'

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: the export's actual output, its fallback
  `code orphaned`, since it has no `orphaned` remedy
- **Why**: `DocumentRemedy::of` gives `orphaned` the set-kind remedy, and
  `plan_wording` and D44 word its cause as "has kind 'level-note'". A
  top-level brief or outline can never be orphaned, so the row only keeps
  the exhaustive match worded alike; the author chose this wording.
- **Cost**: the row's text is not the export's, for a case no set reaches.
- **Enforced at**: `cli/research-views/src/wording.rs` — `UnrecognisedReason::Orphaned { .. } => {`
- **Pinned by**: `cli/research-views/tests/wording.rs::every_label_reads_as_the_export_words_it`

### D73: An unread document's remedy label words its cause from the reason and its fix from research's remedy

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - reusing `plan_wording`, which lives in a composition root
    `research-views` may not depend on
  - choosing the fix from the reason in `research-views`
- **Why**: research chooses the fix once (D44), so the page and the CLI
  give one remedy; the page only words it, as "{cause}; {fix}" in the
  export's phrasing. The cause for `misnamed` compares the reason's kind
  with the document's, the comparison `DocumentRemedy::of` makes.
- **Cost**: the cause's wording is kept twice, here and in
  `plan_wording`, in the two phrasings the export and the CLI use.
- **Enforced at**: `cli/research-views/src/wording.rs` — `fn cause(document: RoundDocument, reason: &UnrecognisedReason) -> String {`
- **Pinned by**: `cli/research-views/tests/wording.rs::every_label_reads_as_the_export_words_it`

### D74: The labels the export words inline are reproduced as the export shows them

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: leaving the section titles, the Set section's link
  labels, the focus-area tag and rounds, and the checklist heading to the
  renderer, or inventing wording for them
- **Why**: the export words these in `view-research-set.jsx` itself rather
  than in `RSET_LABELS`: "Set", "Findings", "Reports"; "Manifest",
  "Brief", "Outline", "Synthesis"; "Q1"; "round N" or "rounds a, b";
  "Round N"; and "N rounds · M findings". They describe the set's content,
  so the presenter words them; the author accepted them.
- **Cost**: the label table cites two export files rather than its label
  index alone.
- **Enforced at**: `cli/research-views/src/wording.rs` — `pub const MANIFEST_LABEL: &str = "Manifest";`
- **Pinned by**: `cli/research-views/tests/wording.rs::every_label_reads_as_the_export_words_it`

### D75: The manifest's kind mark is worded from research's manifest kind, on the member at the manifest's path

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: widening `MemberReading.kind` to a kind with a
  manifest variant
- **Why**: the page shows every recognised member's kind, the manifest's
  included, but the manifest is the set's root and no member kind, so
  `TopicMemberKind` has no place for it. Research names the token once, as
  `MANIFEST_KIND`, and the reading already says which member is the
  manifest; the page only words it. The author chose this over a wider
  reading.
- **Cost**: one more public constant in `research`, used only by the page.
- **Enforced at**:
  - `cli/research/src/topic/layout/kind.rs` — `pub const MANIFEST_KIND: &str = "manifest";`
  - `cli/research-views/src/topic_page.rs` — `Some(MANIFEST_KIND)`
- **Pinned by**:
  - `cli/research/src/topic/layout/kind.rs::tests::the_manifest_and_any_other_name_are_no_member_kind`
  - `cli/research-views/tests/topic_page.rs::criterion_one_lays_out_as_the_reference_design`

### D76: A level note is labelled by its question, else its title, else its file name

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - no label for a note without a question, as an unmatched finding has
  - the export's own label, the note's title or file name, never its
    question
- **Why**: the plan labels a note by its question, which the composer
  always writes. The author chose the export's own fallbacks after it, so
  a hand-written note still reads as something: its `title`, one of the
  fields the reading carries for the page (D10), then the last segment of
  its path, as the export titles an open member. A report falls back the
  same way.
- **Cost**: a note's label may come from three places.
- **Enforced at**: `cli/research-views/src/topic_page.rs` — `.unwrap_or_else(|| self.title_of(&note.path));`
- **Pinned by**:
  - `cli/research-views/tests/topic_page.rs::a_level_note_is_labelled_by_its_question`
  - `cli/research-views/tests/topic_page.rs::a_level_note_without_a_question_is_labelled_by_its_title`
  - `cli/research-views/tests/topic_page.rs::a_level_note_without_a_question_or_title_is_labelled_by_its_file_name`

### D77: The unreadable outline's notice is neutral and untitled

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: a `warn` or `error` notice, or a title invented for it
- **Why**: the export draws it in the same muted, dashed box as its empty
  states, with no title line (D14). The author chose `neutral`.
- **Cost**: an unreadable outline reads no louder than an empty state.
- **Enforced at**: `cli/research-views/src/topic_page.rs` — `tone: NoticeTone::Neutral,`
- **Pinned by**:
  - `cli/research-views/tests/topic_page.rs::an_unreadable_outline_shows_its_notice`
  - `cli/research-views/tests/topic_page.rs::an_unreadable_outline_s_notice_has_no_title`

### D78: A pair chip is its profile, with its state word as the mark's detail

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: the profile alone, leaving the state to the tone and
  pip
- **Why**: the export's pair shows its profile, then its state, as two
  parts of one chip, and PP-1002 asks for the state words as the export
  words them. A mark's `detail` is the spec's second part. The author
  accepted it.
- **Cost**: none known.
- **Enforced at**: `cli/research-views/src/topic_page.rs` — `detail: Some(wording::pair_state(pair.state).to_owned()),`
- **Pinned by**:
  - `cli/research-views/tests/topic_page.rs::criterion_one_lays_out_as_the_reference_design`
  - `cli/research-views/tests/topic_page.rs::a_skipped_pair_shows_a_quiet_chip_with_a_faded_pip`

### D79: The Findings and Reports counts are null when there are none, and a member's marks follow the export's order

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - a count of 0 beside an empty section
  - a member's marks in the order the plan lists them
- **Why**: the export passes `count || null`, so an empty section shows
  its empty state and no count, and its member header draws the
  unrecognised mark, the kind, the status, coverage, staleness and the
  date in that order. The author accepted both.
- **Cost**: none known.
- **Enforced at**:
  - `cli/research-views/src/topic_page.rs` — `fn counted(count: usize) -> Option<u32> {`
  - `cli/research-views/src/topic_page.rs` — `[unrecognised, kind, status]`
- **Pinned by**:
  - `cli/research-views/tests/topic_page.rs::a_set_without_findings_or_reports_shows_their_empty_sections`
  - `cli/research-views/tests/topic_page.rs::criterion_one_lays_out_as_the_reference_design`

### D80: A set status is toned by its place in the lifecycle, and any other member status is neutral

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: one tone for every status
- **Why**: the export's status badge puts the five set statuses on its
  lifecycle ramp, in lifecycle order, and shows any other status as a
  neutral chip with its own text. `stage-1` to `stage-5` follow
  `SetStatus::ALL`. The author accepted it.
- **Cost**: none known.
- **Enforced at**: `cli/research-views/src/topic_page.rs` — `.and_then(|at| Stage::at(at + 1));`
- **Pinned by**: `cli/research-views/tests/topic_page.rs::a_member_s_own_status_shows_only_under_a_trusted_manifest`

### D81: The presenter asks for the recognised outline's body alone, and reads an outline it was not handed as unreadable

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - asking for every member's body
  - reading an outline whose body is missing from the bodies as absent
- **Why**: the topic page replaces only the outline's rounds, so it needs
  one body, and an unrecognised outline is never read (D46). Both
  `bodies_needed` and `present` take the members and their recognitions
  from one helper, so they cannot judge the outline differently. A
  recognised outline whose body did not arrive is present but unread,
  which the page marks as unreadable, never as missing.
- **Cost**: none known.
- **Enforced at**:
  - `cli/research-views/src/topic_presenter.rs` — `fn judged(set: &SetSnapshot) -> (Member, Recognitions) {`
  - `cli/research-views/src/topic_presenter.rs` — `Some(BodyRead::Unreadable) | None => OutlineText::Unreadable,`
- **Pinned by**:
  - `cli/research-views/tests/topic_presenter.rs::the_presenter_asks_for_the_recognised_outline_only`
  - `cli/research-views/tests/topic_presenter.rs::an_outline_body_the_route_could_not_read_is_unreadable`

### D82: A source scan keeps layout text and frontmatter reads out of `research-views`, exempting only whole export labels

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - relying on review alone to keep rules out of the presenter
  - a scan over every literal, test modules included
- **Why**: PP-1002's last criterion has `research-views` hold no parser for
  round headings or profile suffixes and no table of kinds and
  directories. The scan reads the crate's production code, with its test
  modules stripped, and flags any literal holding layout text or naming a
  directory, a kind or a frontmatter key, a token split across a
  `format!` or a line continuation, and any path through
  `frontmatter_key::`. The only exemption is the whole label strings the
  export spells with layout text, listed once in `wording.rs`. It is a
  tripwire: that the page decides nothing rests on the reading carrying
  every fact it shows (D10).
- **Cost**: a label the export words with a file name must be composed
  from research's layout constants or listed in the exemption.
- **Enforced at**:
  - `cli/research-views/tests/presents_without_rules.rs` — `fn breaches(source: &str) -> Vec<String> {`
  - `cli/research-views/src/wording.rs` — `pub const EXPORTED_LAYOUT_LABELS: [&str; 3] =`
- **Pinned by**:
  - `cli/research-views/tests/presents_without_rules.rs::research_views_holds_no_layout_text_and_reads_no_frontmatter`
  - `cli/research-views/tests/presents_without_rules.rs::every_layout_token_and_bare_token_is_flagged`
  - `cli/research-views/tests/presents_without_rules.rs::a_format_that_splits_a_token_is_flagged`
  - `cli/research-views/tests/presents_without_rules.rs::a_literal_inside_a_test_module_is_not_flagged`

### D83: The reading carries the set's finding count, and the page only words it

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: `topic_page` adding the focus areas' findings to the
  unmatched ones itself, as it first did
- **Why**: the author ruled that presentation may choose how to show a
  fact the reading carries, but never work out a new one. How many
  findings the set holds is a fact, every recognised finding counted
  once, matched or unmatched, so `research` counts it and tests it; the
  header and the Findings section only word it.
- **Cost**: one more field on the reading, which its finding lists could
  also give.
- **Enforced at**:
  - `cli/research/src/topic/reading.rs` — `let finding_count = placed.len();`
  - `cli/research-views/src/topic_page.rs` — `let count = self.reading.finding_count;`
- **Pinned by**:
  - `cli/research/tests/topic_reading.rs::the_reading_counts_every_recognised_finding_matched_and_unmatched`
  - `cli/research-views/tests/topic_page.rs::the_page_words_the_finding_count_and_outline_presence_the_reading_carries`

### D84: The reading says whether the outline is present, not yet written, or missing beside findings

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: `topic_page` choosing "No outline.md" over "No outline
  yet" by looking for findings itself, as it first did
- **Why**: the author ruled that the page works out no fact. A set with no
  outline and no finding has simply not been outlined yet; one with
  findings but no outline has lost it, or never had it named right, and
  every finding is unmatched. That is a fact about the set, so `research`
  decides it, beside the outline's standing, and the page maps each
  state to its wording.
- **Cost**: `outline_presence` repeats, as `Present`, what an
  `outline` standing already says.
- **Enforced at**:
  - `cli/research/src/topic/reading/outline_presence.rs` — `(None, _) => Self::MissingBesideFindings,`
  - `cli/research-views/src/topic_page.rs` — `OutlinePresence::MissingBesideFindings => {`
- **Pinned by**:
  - `cli/research/src/topic/reading/outline_presence.rs::tests::a_set_with_no_outline_and_no_finding_is_not_yet_outlined`
  - `cli/research/src/topic/reading/outline_presence.rs::tests::a_set_with_findings_but_no_outline_is_missing_its_outline`
  - `cli/research/src/topic/reading/outline_presence.rs::tests::a_recognised_or_unrecognised_outline_is_present_whatever_the_findings`
  - `cli/research/tests/topic_reading.rs::the_reading_says_whether_the_outline_is_present_not_yet_written_or_missing`
  - `cli/research-views/tests/topic_page.rs::the_page_shows_the_outline_s_absence_as_the_reading_states_it`

### D85: A set type is found from its declaration by address, and a declaration pairs with one set type

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - finding a presenter's set type by comparing declarations' contents,
    which would need `PartialEq` on `SetDeclaration` and could pair a
    presenter with an equal declaration it does not own
  - a presenter naming its set type's wire token, a second identity to
    keep in step with the declaration
- **Why**: a presenter already returns the very `static` its context
  declares, so its address names one set type with no second identity.
  A declaration given for two set types would leave that lookup
  ambiguous, so the catalogue refuses it, after `NotASet` and
  `SetDeclaredTwice`, which name a plainer mistake.
- **Cost**: a test pairing a stand-in declaration with two types needs a
  second static; a presenter must return the registered `static` itself,
  never a copy.
- **Enforced at**:
  - `cli/corpus/src/set/shape.rs` — `std::ptr::eq(self.declaration, declaration)`
  - `cli/corpus/src/doc_type/catalogue.rs` — `refuse_declarations_paired_twice(&paired)?;`
- **Pinned by**:
  - `cli/corpus/src/doc_type/catalogue.rs::tests::an_equal_but_distinct_declaration_finds_none`
  - `cli/corpus/src/doc_type/catalogue.rs::tests::a_declaration_paired_with_two_set_types_is_refused`
  - `cli/corpus/src/doc_type/catalogue.rs::tests::a_set_declared_twice_is_refused_before_a_declaration_paired_twice`

### D86: The views assembly reaches platform domains and adapters, and only composition roots reach it

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - the declarations assembly's reach, which admits the launcher too
  - letting the views assembly reach declarations crates, so it could
    pair presenters with types itself
- **Why**: the assembly hands presenters to the one server that serves
  them; the launcher serves nothing, and keeping it out keeps every
  presenter's dependencies out of the launcher's binary. A presenter is
  an adapter of its context, and `corpus` holds the port, so nothing else
  is needed; the declarations assembly is a dev-dependency, which the
  lint does not judge, for the tests that pair each presenter with its
  catalogued type.
- **Cost**: a new role, with two rules, in the crate lint; the reach rule
  tests the role itself, since `is_composition_root` also admits the
  launcher.
- **Enforced at**: `tasks/lint/crate_dependencies.py` — `if source.role is Role.COMPOSITION_ROOT`
- **Pinned by**:
  - `tests/unit/tasks/test_crate_dependencies.py::test_the_views_assembly_may_depend_on_platform_domains_and_adapters`
  - `tests/unit/tasks/test_crate_dependencies.py::test_the_views_assembly_may_not_depend_on_a_root_or_a_product_domain`
  - `tests/unit/tasks/test_crate_dependencies.py::test_the_launcher_may_not_depend_on_the_views_assembly`

### D87: The index keeps each entry's frontmatter as the corpus parsed it

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - converting an entry's served JSON back to a `FrontmatterValue` for
    each set view, which loses the mapping's written order
  - keeping the entry's whole `FrontmatterState` in place of its served
    state text
- **Why**: a presenter reads members through `corpus`'s own frontmatter,
  and a JSON round trip cannot restore what it lost. The parsed mapping
  is built once, with its JSON form made from it, so the two cannot
  disagree, and the entry shares the same `Arc`.
- **Cost**: each parsed entry holds its frontmatter twice, as a `Mapping`
  and as JSON; frontmatter is small.
- **Confirmed**: by the author on 2026-12-14: the entry shares the parsed mapping as `Option<Arc<Mapping>>`.
- **Enforced at**:
  - `cli/visualiser/server/src/frontmatter.rs` — `pub struct ParsedFrontmatter {`
  - `cli/visualiser/server/src/indexer.rs` — `pub parsed_frontmatter: Option<Arc<corpus::value::Mapping>>,`
- **Pinned by**:
  - `cli/visualiser/server/src/indexer.rs::document_id_tests::an_entry_keeps_its_frontmatter_as_parsed`
  - `cli/visualiser/server/src/indexer.rs::document_id_tests::a_malformed_or_absent_entry_keeps_no_parsed_frontmatter`

### D88: Set presenters are paired with their set types once, at composition, and a view link escapes every byte but an unreserved one

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - finding each request's presenter by declaration, every time
  - escaping only the characters a path segment cannot hold, leaving
    `:`, `@` and the sub-delimiters as they are
  - failing composition on a presenter whose declaration is not
    catalogued
- **Why**: the catalogue does not change while the server runs, so the
  registry pairs each presenter with its type once and answers by type.
  Escaping all but `A–Z a–z 0–9 - . _ ~` keeps any set id, `/`, `?`, `#`
  and `%` included, one segment that the router decodes once. A presenter
  the catalogue lacks is a composition mistake the `views` tests catch;
  at runtime the server serves the rest, and warns.
- **Cost**: an `href` escapes characters a browser would accept as they
  are, so it reads less plainly.
- **Confirmed**: by the author on 2026-12-14: a view link escapes every byte but `A–Z a–z 0–9 - . _ ~`.
- **Enforced at**:
  - `cli/visualiser/server/src/set_presenters.rs` — `pub fn of(`
  - `cli/visualiser/server/src/set_presenters.rs` — `if byte.is_ascii_alphanumeric() || b"-._~".contains(&byte) {`
- **Pinned by**:
  - `cli/visualiser/server/src/set_presenters.rs::tests::a_set_id_is_encoded_as_one_path_segment`
  - `cli/visualiser/server/src/set_presenters.rs::tests::links_are_ordered_by_name`
  - `cli/visualiser/server/src/set_presenters.rs::tests::a_presenter_whose_declaration_is_not_catalogued_is_left_out`

### D89: A set response always links the set's views, from every context's presenters unless a test names its own

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - omitting `views` for a set type with no presenter
  - the server composing presenters itself, which would name a context
- **Why**: a consumer reads `set.views` without guarding its absence, and
  a set type with no view says so with `[]`. The server takes every
  presenter from the `views` assembly, so it names no context; a test
  seam on `Config`, as `doc_types` is, lets the suites serve a set type
  and presenter only they declare. `Config` derives `Debug`, so `corpus`
  gives `dyn SetPresenter` a `Debug` naming the view.
- **Cost**: every `Config` built by literal names `set_presenters`.
- **Enforced at**:
  - `cli/visualiser/server/src/api/sets.rs` — `views: state.set_presenters.links_for(kind, &context.set_id),`
  - `cli/visualiser/server/src/server.rs` — `cfg.set_presenters.clone().unwrap_or_else(views::presenters),`
- **Pinned by**:
  - `cli/visualiser/server/tests/api_sets.rs::set_returns_its_root_and_ten_members`
  - `cli/visualiser/server/tests/api_sets.rs::set_ids_name_the_set_by_its_roots_id`
  - `cli/corpus/src/set/page.rs::tests::a_presenter_debugs_as_the_view_it_presents`

### D90: A set view is found as its set is, reads only the set's own documents, and hands over any body it cannot read as unreadable

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - reading any path a presenter names below the set's directory
  - failing the request when a body cannot be read
  - a 404 body naming only the view
- **Why**: the route shares the set endpoint's lookup, so the two answer
  400 and 404 alike. A presenter names paths from the snapshot, and only
  the set's root and member documents are read, so a presenter cannot
  reach a file the set response does not list. A body removed or
  rewritten as invalid UTF-8 after the snapshot is the presenter's to
  show, as the topic page shows an unreadable outline. An unknown view's
  404 names the type and the view, as "`<type>` has no view `<name>`".
- **Cost**: a presenter cannot read a file outside its set's documents,
  and a failed read is only logged.
- **Confirmed**: by the author on 2026-12-14: an unknown view is a 404 with `{"error": "<type> has no view <name>"}`, and only the set's root and member document bodies are handed to a presenter.
- **Enforced at**:
  - `cli/visualiser/server/src/api/set_views.rs` — `if let Some(document) = documents.get(path.as_str()) {`
  - `cli/visualiser/server/src/api/set_views.rs` — `ApiError::NotFound(format!("{type_token} has no view {name}"))`
  - `cli/visualiser/server/src/api/sets.rs` — `pub(crate) async fn find_set(`
- **Pinned by**:
  - `cli/visualiser/server/tests/api_set_views.rs::a_set_view_serves_the_presenters_document`
  - `cli/visualiser/server/tests/api_set_views.rs::a_body_the_presenter_needs_is_read_after_the_snapshot`
  - `cli/visualiser/server/tests/api_set_views.rs::a_body_that_is_not_utf_8_is_handed_over_unreadable`
  - `cli/visualiser/server/tests/api_set_views.rs::an_unknown_set_or_view_is_not_found`

### D91: The set page wire writes every key, `null` for an absent value, and each enumerated value by its corpus name

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - serde derives on `corpus::set::page`, which would put serde in the
    corpus
  - omitting absent keys, or writing a section's unused list as `[]`
- **Why**: the spec makes every key present and an absent value `null`,
  so a renderer never guards a missing key; the corpus keeps its model
  free of serde, and the server's own wire structs map it element for
  element, writing each tone, pip, style, reveal and notice tone through
  its `name()`, so the spellings live once.
- **Cost**: a parallel set of wire structs to keep in step with the
  corpus model; an exhaustive conversion makes a new element a compile
  error here.
- **Enforced at**: `cli/visualiser/server/src/api/set_page_wire.rs` — `pub(crate) struct SetPageDocumentResponse {`
- **Pinned by**:
  - `cli/visualiser/server/src/api/set_page_wire.rs::tests::the_spec_example_serialises_as_written`
  - `cli/visualiser/server/src/api/set_page_wire.rs::tests::a_section_of_entries_writes_its_groups_as_null_and_a_note_entry`

### D92: The frontend types every enumerated value as an open union, and the contract pins every element's keys from served documents

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - closed unions of the values served today, which would let a renderer
    skip the tolerance rules
  - typing only the elements the topic page emits
- **Why**: the vocabulary only widens, and the spec gives each new value
  a fallback, so the type makes a renderer handle a value it does not
  know. The fixture serves a rich and an untrusted topic page, and a
  document from a test presenter holding every element, span kind, tone,
  pip, style, reveal and notice tone, so each element's keys are pinned
  from what the server serves. The text type is `PageText`, and the
  section, group and entry types carry a `Page` prefix, so none shadows
  the DOM's `Text` or reads as a generic component.
- **Cost**: the fixture grows by three documents, regenerated whenever
  the topic page's output changes.
- **Confirmed**: by the author on 2026-12-14: the frontend names the text, section, group and entry types `PageText`, `PageSection`, `PageGroup` and `PageEntry`.
- **Enforced at**:
  - `cli/visualiser/frontend/src/api/types.ts` — `export type Span = PlainSpan | CodeSpan | LinkSpan | Record<string, unknown>;`
  - `cli/visualiser/frontend/src/api/types.ts` — `export type PageText = Span[];`
  - `cli/visualiser/frontend/src/api/types.ts` — `export interface PageSection {`
  - `cli/visualiser/server/tests/frontend_contract.rs` — `struct Showcase;`
- **Pinned by**:
  - `cli/visualiser/frontend/src/api/testing/server-contract.test.ts::serves marks`
  - `cli/visualiser/server/tests/frontend_contract.rs::the_frontend_contract_fixture_matches_what_the_server_serves`
