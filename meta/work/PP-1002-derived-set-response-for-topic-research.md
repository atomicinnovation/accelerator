---
type: "work-item"
id: "PP-1002"
external_id: "PP-1002"
aliases: ["draft-a228cz"]
title: "Derived Set Response for Topic Research"
date: "2026-11-23T23:08:45+00:00"
author: "Toby Clemson"
producer: "refine-work-item"
status: "done"
kind: "story"
priority: "high"
parent: "work-item:PP-868"
blocks: ["work-item:PP-1001", "work-item:PP-1000"]
blocked_by: ["work-item:PP-994"]
relates_to: ["work-item:PP-995", "work-item:PP-997", "work-item:PP-923"]
tags: ["research", "visualiser"]
last_updated: "2026-12-15T21:30:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1002: Derived Set Response for Topic Research

**Kind**: Story
**Status**: Done
**Priority**: High
**Author**: Toby Clemson

## Summary

As a maintainer of the visualiser, I want topic research to present what
a topic-research set page shows beyond its member listing, through the
`research` crate, so that the visualiser serves and renders it without
knowing the set's type and writes no rule of its own.

The story adds the rules the response needs (five rules reused,
fourteen written new in the `research` crate), and one response: the **topic
page**, the set page document topic research presents as its `topic`
view, called the derived set response in PP-868's work items.
`TopicReading::of` composes the topic reading: the research domain's
reading of the set, which stays in Rust. `topic_page`, in the new
`research-views` adapter, lays it out as the page, with the approved
export's wording. The visualiser serves it at
`GET /api/sets/{type}/{setId}/views/{name}` and links it from
`set.views`, without knowing the set's type. The story also moves
`conduct` and the `ask`/`report` gate onto the same recognition, so every
reader judges a document's name alike. It has no UI. The generic set page
renderer (PP-1001) renders what it returns.

## Context

Child of PP-868 — Topic-Research Set Detail Page. Split from the
topic-research set page (PP-1001) on 2026-11-23, at the author's direction:
the response contract and the crate edge can be reviewed, landed, and
reverted apart from the page, as the set model was split from member routes
at the member API.

The set model (PP-994) indexes a set's members and serves them, each
document with its parsed frontmatter and its set-relative path. It derives
nothing from them. A set page needs more: which findings answer which
outline item, what state each profile is in, whether the synthesis is
stale. The `research` crate already holds those rules, for the planner
that the `conduct` verb runs.

Terms, as PP-1001 defines them. A set holds seven document kinds:
`manifest`, `brief`, `outline`, `finding`, `level-note`, `synthesis`, and
`report`. The **root** is the document `manifest.md`; a **member** is any
other document, so there are six member kinds. The manifest's `status` is
one of five: `briefed`, `outlined`, `researching`, `synthesised`,
`complete`. An **outline item** is one checkbox line
under one `## Round N` heading, or before the first heading, with a
question, a checkbox state, and assigned profiles. A **focus area** is a
question together with every outline item that asks it. A **pair** is a
focus area with one of its profiles. A member is **recognised** as one of
the six member kinds, or **unrecognised**, with a reason. Every document is
recognised only at its exact name, with a lower-case `.md` extension. A
level note's **lineage** is its filename stem:
its level, then its position under each ancestor, such as `3-2-1` for
the first follow-up of `2-2`. A **reopened** set reads
`status: researching` with `primary: synthesis.md`. The **topic reading**
is the research domain's reading of a set, kept in Rust; the served
`topic` **view** is the topic page laid out from it.

## Requirements

### The response

- Serve, for one topic-research set, the topic page beside the member
  listing, as its `topic` view at
  `GET /api/sets/{type}/{setId}/views/{name}`, and link to it from the set
  response's `set.views`. The topic reading it lays out holds:
  - the outline's rounds, each with its outline items in written order, and
    each item's question, checkbox state, assigned profiles and focus-area
    index;
  - the focus areas, each with its rounds and the findings that belong to
    it;
  - each pair's state: researched, outstanding, or skipped, with the paths
    of the findings that answer it;
  - each finding's profile, depth and unassigned-profile mark, or an
    unmatched finding's question;
  - the unmatched findings;
  - the unrecognised members, each with its reason;
  - each finding's level notes in lineage order;
  - the manifest's standing: trusted, with its status and the reopened
    mark; or untrusted, naming the manifest, its fault and the status it
    recorded;
  - the brief's and the outline's standing;
  - the summary counts: rounds, items, pairs and researched pairs;
  - the set's finding count, every recognised finding counted once,
    matched or unmatched, and whether the outline is present, not yet
    written, or missing beside findings;
  - the stale mark on the synthesis and on each report, with its causes;
  - the member the set opens on;
  - every list in the order the rules below state.
- Lay the topic reading out as the approved export lays out the set page:
  the header with the status and reopened marks, the set-level error
  banner, the navigation's Set, Findings, Unmatched findings, Reports and
  Unrecognised documents sections, each member's marks and notes, and
  the outline's rounds as a checklist in place of their lines. A level
  note is labelled by its question, or else its title, or else its file
  name, and an unreadable outline's notice is neutral and untitled, as the
  export draws them. The set page document is specified in
  `meta/specs/2026-11-24-set-member-api.md`, under "Set views".
- Give every mark, state and note the export's wording, chosen in
  `research-views`. The page composes no label of its own.
- Carry no document body in the response.
- Derive every item above in `research`, and the layout in
  `research-views`, for the server to serve. The frontend derives and
  decides none of them.
- Derive the response from the member index as it stands when the request
  arrives, and cache nothing across requests. PP-1001 re-requests it when
  a change event arrives; that is how derived state updates live.

### The rules

- Read an outline item's `— profiles: …` suffix (absent means `web`) as its
  assigned profiles, accepting `—`, `–`, and `--` alike before `profiles:`.
- Place findings through the planner's rule, at two levels. A finding
  **belongs to a focus area** when its question equals the focus area's
  after Unicode compatibility folding (NFKC) and whitespace collapsing. A
  finding **answers a pair** when it belongs to the focus area and its
  `source_profile` is the pair's profile. Both read frontmatter, not
  filenames. Group outline items into focus areas by the same comparison.
- Give a pair's state as researched when a finding answers it, in whichever
  round; otherwise skipped when the brief's `source_profiles` omits the
  profile; otherwise outstanding. A brief that names no `source_profiles`
  lists only `web`.
- List a finding that belongs to no focus area as unmatched. When the
  outline is absent or unrecognised, every finding is unmatched, and the
  outline's standing says which. When a recognised outline cannot be read,
  every finding is unmatched too, and the outline is marked unreadable.
- Place a finding that carries a field or value this story does not know,
  other than `kind`, as any other finding.
- Recognise each member by this layout. Every row requires a lower-case
  `.md` extension:

  | Kind         | Recognised at                                     |
  |--------------|---------------------------------------------------|
  | `brief`      | `brief.md` in the set directory                   |
  | `outline`    | `outline.md` in the set directory                 |
  | `synthesis`  | `synthesis.md` in the set directory               |
  | `finding`    | `findings/<name>.md`, a numbered finding entry    |
  | `level-note` | `findings/<name>.levels/<lineage>.md`             |
  | `report`     | any visible `<name>.md` directly in `reports/`    |

  A level note's `<name>.md` must be a finding entry, and its `<lineage>`
  must parse.
- List a member as unrecognised, with one of six reasons:
  - `unparseable`: its frontmatter could not be parsed;
  - `not-member-kind`: its `kind` is not one of the six member kinds,
    which includes `kind: manifest` on a document that is not the root
    document;
  - `no-kind`: it has no `kind`, which includes a document with no
    frontmatter at all;
  - `misplaced`: its `kind` is a member kind, but it sits outside that
    kind's directory (the top level, `findings/` or `reports/`);
  - `misnamed`: it sits inside its kind's directory, at a name, extension
    or depth its kind does not accept;
  - `orphaned`: it is a level note whose `<name>` is no recognised
    finding's file name without its extension.
- Order a finding's level notes by lineage: by level first, then by
  position, compared as numbers, so every level-2 note precedes every
  level-3 note, and `2-2` precedes `3-1-1`.
- Order everything else as follows:
  - rounds and outline items as written, and an item's pairs in its
    profiles' written order;
  - focus areas by first appearance, and a focus area's rounds as
    distinct numbers, ascending;
  - findings, and the findings that answer a pair, by round, then by
    path, with a missing or unreadable round last;
  - stale causes with "behind rounds" first;
  - unmatched findings, reports and unrecognised members by path.
- Count the summary's rounds as distinct round numbers, every outline
  item once, and every pair once, however many items ask its question.
- Mark the synthesis stale when its `rounds_covered` is below the
  manifest's `round_count`, or when the set is reopened. Mark a report
  stale when its `rounds_covered` is below `round_count`, and for no other
  reason.
- Read the manifest as untrusted, naming it, its fault and the status it
  recorded, when `manifest.md` has unparseable frontmatter or a `status`
  outside the five. An untrusted manifest carries no status and no
  reopened mark, and the synthesis and every report have no staleness,
  which is distinct from reporting them as not stale or not reopened. Staleness is not worked out from a readable `round_count`
  beside a bad `status`. Everything else is derived as usual: rounds and
  outline items, focus areas and their findings, pair states, unmatched
  findings, unrecognised members, and level notes.

### The edges

- **The brief's profiles.** Read them from the recognised brief only. A
  brief that is missing, malformed or unrecognised, or that names no
  `source_profiles`, lists only `web`. An empty list lists none.
- **Stored counts.** A whole or quoted whole number is a count; absent or
  `null` is missing; anything else is unreadable. A missing or unreadable
  count reads as 0.
- **Round groups.** A leading group with no round appears only when it
  holds items. Each `## Round N` heading starts a group, in written order.
  A heading naming no number starts no group. `x` and `X` tick.
- **Missing fields.** A finding with no `source_profile` belongs to its
  focus area, answers no pair, and is marked unassigned. A finding with no
  `question` is unmatched.
- **The brief and the outline.**
  - A document is *present* when a top-level entry's name equals its
    name in any letter case, so an `Outline.md` is present as the outline,
    and misnamed. A missing document is never warned about or refused.
    The set shape does not admit a stem in another case, so the topic page,
    which sees only the set's members, shows such a document as absent.
  - A document is unrecognised only when no present member is recognised
    as it. When several present members are unrecognised, the first by
    path is named. If another present member holds the document's exact
    name, the exact name is taken, and the remedy is to remove or merge,
    never to rename.
  - A present but unrecognised document reads as absent, and the reading
    shows its standing as unrecognised.
  - `conduct` warns about an unrecognised brief, and exits with
    `E_TOPIC_RESEARCH_OUTLINE_NOT_READ` on an unrecognised outline before
    any spawn or manifest edit. The `ask`/`report` gate refuses on either.
  - A recognised outline that cannot be read leaves the rounds empty, and
    the reading marks it unreadable.
- **Misnamed extensions stop `conduct`.** An entry that would be a finding,
  level note or report but for its extension's case is never read and
  never written over. Before any spawn, `conduct` exits with
  `E_TOPIC_RESEARCH_MISNAMED_EXTENSION`, naming each entry and its remedy:
  rename it, or, when another entry in the same directory listing is
  already named exactly its lower-case name, remove it or merge it into
  that one. The reading
  lists each such entry as unrecognised: `misnamed` when its `kind` is the
  one its name implies, otherwise by its own reason. The consultation gate
  reads around these entries: only a `.MD` finding the old rule counted
  surfaces there, as a stale count. `conduct` is the one place they stop
  the workflow.

### Rules moved from the page

These were PP-1001's, decided on the page. The title, the opening member
and the depth now live in `research`, and the wording in `research-views`,
so the page decides nothing:

- Open the set on the member named by `manifest.md`'s `primary`. When
  `primary` is absent or names no member, open on `brief.md`; when
  `brief.md` is missing too, on the manifest. Under an untrusted manifest,
  open on the brief whatever `primary` names, or on no member when there
  is no brief.
- Read an unstamped `depth` as 1.
- Title the page with the trusted manifest's `title`, or else the set's
  id.
- Word every mark and state as the approved export does.

### Where the rules live

Every rule above lives in the `research` crate. `research-views` calls
`TopicReading::of`, lays its result out with `topic_page`, and chooses
only wording and tone. It reads nothing from the members itself: the
topic reading carries every fact the page shows, including each report's
coverage, each level note's level and follow-ups, each member's own
title, date and status, and the remedy for an unread brief or outline.
The visualiser serves the document without knowing whose it is.

- Reuse five rules that exist: the planner's question comparison, the
  outline grammar, `SetStatus`, lineage ordering, and an unstamped
  finding's depth of 1 (`tree::Depth`).
- Write fourteen rules new in `research`, and make them public: stored
  values, brief profiles, manifest standing, staleness, recognition, focus
  areas and finding places, pair states, the summary, the finding order,
  the member the set opens on, a level note's level, coverage, the
  set's title, and the remedy for an unread document.
- `TopicReading::of` and `RoundDocuments::of` compose them.
- The stored-value translator and the member builder live once in
  `research`. The topic reading, `conduct`'s round documents and every
  count go through them; the planner's finding and level-note readers
  keep their own.
- Recognition decides the brief and the outline for the reading, `conduct`
  and the gate. `conduct` and the gate judge findings, level notes and
  reports by the same exact-name entry rules. The gate's freshness check
  still reads the manifest and synthesis by path.

### The crate edge

- The visualiser server depends on no research crate, and a source scan
  keeps it so. `research-views`, an adapter of the research context,
  depends on `research`, `research-declarations`, `corpus` and
  `unicode-text`, and implements `corpus::set::page::SetPresenter`. The
  `views` assembly, a crate with its own `views-assembly` role, hands
  every context's presenters to the server, as the `declarations`
  assembly hands it every declaration.
- Add a table of question comparisons beside the planner's tests, read by
  the planner's test and by `research-views`' test.
- Add a contract test, `cli/research/tests/topic_set_shape.rs`, checking
  in both directions that every path kind `research::topic::layout` can
  produce fits a slot in the topic-research set shape,
  `research_declarations::topic::SET`, and is recognised as its kind. The
  layout and the shape describe the same files and nothing else ties them
  together.

## Acceptance Criteria

Criteria 1–12 are verified on `TopicReading::of`, and through
`topic_page` on what the topic page shows.

- [x] Given a `researching` set with `primary: synthesis.md`,
      `round_count: 2`, one round of two outline items each assigning `web`
      and `openalex`, a `web` and an `openalex` finding for the first
      item's question, one finding whose question no item asks, a synthesis
      and one report each with `rounds_covered: 1`, then the topic reading holds
      the round; both items with their checkbox states; `web` and
      `openalex` researched on the first item and outstanding on the
      second; the two findings under the first item's focus area; the third
      finding as unmatched; the set's status; the set as reopened; and the
      synthesis and the report each as stale.
- [x] Given that set with `status: synthesised` and every `rounds_covered`
      equal to `round_count`, then the topic reading marks nothing stale and
      does not mark the set reopened.
- [x] Given a reopened set whose synthesis and report each have
      `rounds_covered` equal to `round_count`, then the synthesis is stale,
      the report is not, and the set is reopened; given a `synthesised` set
      with `round_count: 3` whose synthesis and report each have
      `rounds_covered: 2`, then both are stale and the set is not reopened.
- [x] Given an `openalex` finding whose question matches an outline item
      assigning only `web`, then the topic reading holds it under that focus
      area, not as unmatched, and `web` is outstanding; given two `web`
      findings for one question, then both are held under the focus area.
- [x] Given a finding with an extra field `state: superseded`, then it is
      placed under its focus area as any other finding.
- [x] Given outline items suffixed `— profiles: web, arxiv`,
      `– profiles: web, arxiv`, and `-- profiles: web, arxiv`, then each is
      returned assigning `web` and `arxiv`; given an item with no suffix,
      then it is returned assigning `web`.
- [x] Given an outline item assigning `web`, `openalex`, and `arxiv`, with
      `web` and `openalex` findings, in a set whose brief's
      `source_profiles` omits `arxiv`, then `arxiv` is returned skipped;
      given that set also holds an `arxiv` finding for the question, then
      researched; given a brief with no `source_profiles`, then only `web`
      is in the brief.
- [x] Given the same question asked in rounds 1 and 3, then the topic reading
      holds one focus area naming both outline items, and a round-1 `web`
      finding makes `web` researched on both.
- [x] Given a set with findings and no `outline.md`, then every finding is
      returned unmatched.
- [x] Given a set holding one well-placed member of each of the six kinds,
      and also a member with unparseable frontmatter, one with
      `kind: manifest` at `findings/m.md`, one with `kind: bogus`, one with
      frontmatter and no `kind`, one with no frontmatter, a `kind: finding`
      document under `reports/`, a `kind: level-note` document at
      `findings/n.md`, a `reports/cost.MD`, and a level note whose finding
      is absent, then each of those nine is returned unrecognised with its
      own reason — respectively `unparseable`, `not-member-kind`,
      `not-member-kind`, `no-kind`, `no-kind`, `misplaced`, `misnamed`,
      `misnamed` and `orphaned` — and none of the six well-placed members
      is.
- [x] Given a finding with level notes `1`, `2-1`, `2-2`, `3-1-1`, and
      `3-2-1`, then the topic reading lists them in that order, every level-2
      note before any level-3 note; given a finding with no
      `<name>.levels/` directory, then it lists none.
- [x] Given a set whose `manifest.md` has unclosed frontmatter, or a
      `status: bogus` beside `round_count: 3` and a synthesis with
      `rounds_covered: 2`, then in each case the topic reading's manifest is
      untrusted, naming its fault and the status it recorded, with no
      staleness on the synthesis or any report; the topic page shows the
      set-level error banner naming the manifest, and no status, stale or
      reopened mark; and both still hold the outline's rounds, the focus
      areas, the pair states, the unmatched findings, the unrecognised
      members, and the level notes.
- [x] Given members whose bodies each hold a marker string unique to that
      member, then no marker appears in the topic page.
- [x] This story adds a table of question comparisons beside the planner's
      tests. Each row holds two questions and whether they compare equal:
      a whitespace-only difference and a compatibility-form difference,
      equal; a case difference and a punctuation difference, not equal; and
      a compatibility-form punctuation mark, such as a full-width `？`
      against `?`, equal. The planner's test and `research-views`' test
      both read that one file and assert its stated values, and the topic
      page places a finding under a focus area exactly when the row says
      its question and the focus area's compare equal.
- [x] `research-views` calls `TopicReading::of`; each rule it composes is
      public in `research` and tested there, and that crate's public-API
      snapshot diff holds additions only. The dependency lint passes with
      the `views` assembly between the visualiser server and
      `research-views`.
- [x] Given each path kind `research::topic::layout` can produce —
      `brief.md`, `outline.md`, `synthesis.md`, `findings/<name>.md`,
      `findings/<name>.levels/<lineage>.md`, and `reports/<name>.md` — then
      each fits a document slot in `research_declarations::topic::SET` and
      is recognised as its kind, and the contract test
      `cli/research/tests/topic_set_shape.rs` fails when either the layout
      or the shape drops one.
- [x] The visualiser server's source names no research crate, and
      `research-views` holds no parser for `## Round` headings or
      `profiles:` suffixes and no table of kinds and directories.
- [x] Given a brief without `kind`, then `conduct` warns and researches
      only `web`. Given an outline without `kind`, then `conduct` exits
      with `E_TOPIC_RESEARCH_OUTLINE_NOT_READ` before any spawn or
      manifest edit. Given either, then `ask` and `report` are refused at
      the documents gate, naming the document and its reason. Given an
      `Outline.md` with `kind: outline` and no `outline.md`, then `conduct`
      exits with `E_TOPIC_RESEARCH_OUTLINE_NOT_READ`, naming the rename to
      `outline.md`.
- [x] Given a finding, level note or report whose extension is not
      lower-case `.md`, then `conduct` exits with
      `E_TOPIC_RESEARCH_MISNAMED_EXTENSION` before any spawn, naming the
      rename, and `research topic counts` does not count it.
- [x] Given `primary: synthesis.md`, then the topic page opens on the
      synthesis; given `primary: brief.md`, on the brief; given a
      `primary` naming a missing file, or no `primary`, on the brief; given
      no usable `primary` and no `brief.md`, on the manifest; given an
      untrusted manifest with `primary: synthesis.md`, on the brief, and
      with no `brief.md`, on no member.
- [x] Given a finding with `depth: 3`, then the topic page shows depth 3;
      given a finding with no `depth`, then it shows depth 1.
- [x] Every mark, state and note on the topic page reads as the approved
      export words it: the five statuses, stale and its causes, the
      reopened mark, researched, outstanding, skipped, unrecognised and its
      six reasons, unmatched, the set-level error, the unreadable outline,
      the unrecognised outline, the unrecognised brief, "No outline.md"
      beside findings, and "No brief.md".
- [x] Given the fixture sets of the export's views 7 and 9, then the topic
      page shows what those renderings show.

## Open Questions

- Resolved on 2026-12-13 — the response's shape (planning-time): its
  endpoint and fields. The topic page is a set page document, served at
  `GET /api/sets/{type}/{setId}/views/{name}` and linked from
  `set.views`, as specified in `meta/specs/2026-11-24-set-member-api.md`
  under "Set views". PP-1001 renders it.

## Dependencies

- Blocked by: PP-994, the set model, for the member index (each document's
  parsed frontmatter, its malformed or absent mark, and its set-relative
  path, even under a malformed root) and for the member API shape this
  response sits beside. The server reads the bodies a presenter names,
  here `outline.md`'s, through the file driver the document endpoint uses,
  and the index keeps each document's parsed frontmatter for the
  presenter.
- Planning order: planned once PP-994's member API shape is settled and
  its ADR accepted. This story's response shape is its first deliverable
  and releases PP-1001's planning.
- Blocks: PP-1001, the generic set page renderer, which renders the
  topic page; and PP-1000, Sources rendering, which reaches the Sources
  parser through the research context's presenter, since the server names
  no research crate.
- Shared file: the Sources parser (PP-995) changes the same `research`
  public-API snapshot; whichever lands later regenerates it.
- On-disk contract: the rules read what the research-topic skill and its
  outputters write, per the set contract in
  `skills/research/research-topic/SKILL.md`: the directory layout,
  `## Round N` headings and the `— profiles:` suffix in `outline.md`,
  `<name>.levels/<lineage>.md` level notes, and the frontmatter fields
  `kind`, `status`, `primary`, `round_count`, `rounds_covered`,
  `source_profiles`, `source_profile`, `question`, `round`, `depth`,
  `coverage`, `level`, `follow_ups`, and each member's `title`, `date` and
  `status`. A change to any of them must be matched here.
- Follow-up, not a blocker: PP-997 (stable focus-area identifiers) replaces
  the question-text join with an explicit identifier, and with it retires
  or rewrites the table of question comparisons and its criterion.
- Related, still draft: PP-923 may add finding states and change how
  findings relate to focus areas. A change to that relation must be
  matched in this response's placement rules.

## Assumptions

- "Skipped" is a profile the brief's `source_profiles` omits. The planner
  also skips a profile that is not installed; the topic reading cannot see
  that.
- A reworded outline question leaves its earlier findings unmatched, as
  `conduct` sees them, until focus areas carry identifiers.
- Quarantined files and the run ledger are dot-prefixed, so the set model
  never indexes them and this response never names them.
- The reading counts a finding without validating its schema.

## Technical Notes

**Size**: L — one new utility crate, two new crates for presenting sets,
five rules reused and fourteen written new, the topic page laid out with
the export's wording, and `conduct` and the gate moved onto recognition.

- Lineage ordering is in `cli/research/src/topic/layout/lineage.rs`, and
  the directory names `findings` and `reports` in
  `cli/research/src/topic/layout.rs`. The planner's outstanding and
  skipped pairs are in `cli/research/src/topic/plan.rs`; its "skipped"
  also covers uninstalled profiles, which is why pair state is written
  new. No reopened mark and no placement rule were found in the crate.
  These were read from file names and signatures, not from the logic.

- The visualiser server depends on no research crate, and must not
  (ADR-0081). The `views` assembly, with the `views-assembly` role in
  `tasks/lint/crate_dependencies.py`, is the only route from a presenter to
  the server.
- The planner's join: `NormalisedQuestion::of` in
  `cli/research/src/topic/question.rs`, `Finding::answers` in
  `cli/research/src/topic/evidence.rs`, and `Warning::UnmatchedFinding`
  in `cli/research/src/topic/plan.rs`.
- The outline grammar is parsed in `cli/research/src/topic/outline.rs`; set
  status is `SetStatus` in `cli/research/src/topic/lifecycle.rs`; freshness
  is derived by `Freshness::assess` in `cli/research/src/topic/counts.rs`.
- The public-API snapshot is `cli/research/tests/fixtures/public-api.txt`.
- A full sample set with level notes and reports is at
  `skills/research/research-topic/evals/project/meta/research/topics/llm-agent-planning/`.

## Drafting Notes

- Split from PP-1001 on 2026-11-23, at the author's direction, after a
  review of PP-1001 noted that the server and crate slice has no UI and so
  escapes the objection to an interim page shell.
- The requirements and criteria here were PP-1001's Server section and the
  rules it stated for the page, restated on the response. PP-1001 keeps
  each as a criterion on what the page shows.
- A review on 2026-11-23 found the draft sized on "five exports of rules
  that exist" while requiring rules outside them. The author settled it:
  every rule lives in `research`, three of them written new by this story,
  which grew from M to L. The layout table was drafted from the set
  contract and PP-1001's wording and is to be checked at planning. The
  review also separated the staleness cases, added placement criteria, and
  stated that the response is derived per request. The author also
  settled the response under a set-level error: whatever reads the
  manifest is absent, for both error inputs.
- This story owns the crate edge outright. Before the split it fell to
  PP-1001 or PP-1000, whichever landed first.
- Decisions on 2026-11-24, at the author's direction: this story carries
  the contract test between `research::topic::layout` and PP-994's
  topic-research set shape, as the first story whose crate depends on
  both; it still shares the `research` public-API snapshot with PP-995,
  which adds `research::topic::sources_section`.
- On 2026-12-10, at the author's direction, the level-note ordering
  criterion was fixed. It listed a note `2`, which is not a lineage,
  since a level-2 note names one position, and `2-10`, which `conduct`
  cannot write, since a level-1 note keeps at most four follow-ups. It
  now orders a tree `conduct` can write, and the rule states that
  lineage order takes the level first, as
  `research::topic::layout::lineage` does.
- On 2026-12-12, at the author's direction during planning and its review
  (`meta/plans/2026-12-12-PP-1002-topic-view-for-topic-research-sets.md`):
  the response became the topic view, served at
  `GET /api/research/topics/{setId}` under the research context's own
  namespace and linked from `set.views`, rather than at
  `GET /api/sets/{type}/{setId}/derived`, which hung a research concept off
  a generic corpus resource and would have worked for one set type only
  (ADR-0081). "Placed" and "unplaced" became "recognised" and
  "unrecognised", and the four reasons became six, adding `misnamed` and
  `orphaned`. Every document is recognised only at its exact name with a
  lower-case `.md` extension, and `conduct` and the `ask`/`report` gate
  moved onto that recognition. The set-level error became an untrusted
  manifest standing, and the response gained the brief's and outline's
  standing, stale causes, the summary counts, each pair's finding paths
  and the stated orders. A brief naming no `source_profiles` now lists
  only `web`. The rules were recounted as four reused and nine written new,
  and the contract test moved to the `research` crate.
- On 2026-12-13, at the author's direction, so that the visualiser's
  server and frontend stay doc-type-agnostic: the topic view no longer
  goes on the wire, and no research context lives in the server. Topic
  research presents its sets as set page documents, the page's layout and
  presentation as data, through `corpus::set::page::SetPresenter`,
  implemented in a new `research-views` adapter and handed to the server
  by a new `views` assembly. The visualiser serves every view at
  `GET /api/sets/{type}/{setId}/views/{name}`, and PP-1001 renders every
  document with one generic renderer (ADR-0081). The member the set opens
  on, the unstamped depth and every label's wording moved here from
  PP-1001, so the rules came to eleven written new. The naming rule was
  recorded in its own decision, ADR-0082.
- On 2026-12-13, after the plan's second review, at the author's
  decision: the topic view carries every fact the topic page shows, so
  `research-views` reads nothing from the members but their titles and
  dates. Coverage, a level note's level, the set's title and the remedy
  for an unread brief or outline became rules in `research`, and the
  rules came to fifteen written new. The remedy is chosen once, and the
  CLI and the page only word it.
- On 2026-12-13, at the author's decision on the plan's second review:
  the stored-value translator and the member builder moved into
  `research`, which now depends on `corpus` for its value types, so the
  CLI's adapter and `research-views` no longer each keep a copy.
- On 2026-12-13, at the author's decisions on the plan's second review:
  the domain value is the topic reading, and "view" names only the served
  set view; a set type presents at most one view; and the page's empty
  states are note entries, a notice may have no title, and the page's
  chrome (removed, not-found, back to the set, the deletion toast and
  checkbox text) is the renderer's wording. The export gained "No
  outline.md" beside findings and "No brief.md", under the wording
  approval still owed.
- On 2026-12-15, the author approved the export's wording, including "No
  outline.md" beside findings and "No brief.md".
- On 2026-12-13, after the plan's third review pass: an unstamped
  finding's depth reuses the existing `tree::Depth`, so the rules came to
  five reused and fourteen written new. The topic reading also carries
  each member's own title, date and status, and the page reads no field
  itself. The export's outline summary now counts each pair once, and its
  misnamed remedy names its cause.

## References

- Parent: PP-868, under the epic PP-22
- Blocked by: PP-994 (set model)
- Blocks: PP-1001 (set page), PP-1000 (Sources rendering)
- Related: PP-995 (Sources parser), PP-997 (stable focus-area
  identifiers), PP-923
- Set contract: `skills/research/research-topic/SKILL.md`
- Spec: `meta/specs/2026-11-24-set-member-api.md`, "Set views"
- Decisions: ADR-0081, a set's owning context presents it as a set page
  document; ADR-0082, research documents are recognised only at their
  exact names
