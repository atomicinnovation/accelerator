---
type: "work-item"
id: "PP-1001"
external_id: "PP-1001"
aliases: ["draft-tjp8ry"]
title: "Topic-Research Set Page"
date: "2026-11-23T16:12:42+00:00"
author: "Toby Clemson"
producer: "refine-work-item"
status: "ready"
kind: "story"
priority: "high"
parent: "work-item:PP-868"
blocked_by: ["work-item:PP-994", "work-item:PP-999", "work-item:PP-998", "work-item:PP-1002"]
tags: ["research", "visualiser"]
last_updated: "2026-12-17T00:00:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
blocks: ["work-item:PP-1000"]
relates_to: ["work-item:PP-923", "work-item:PP-997"]
---
# PP-1001: Topic-Research Set Page

**Kind**: Story
**Status**: Ready
**Priority**: High
**Author**: Toby Clemson

## Summary

As someone reading topic research, I want to open a research set in the
visualiser and read every document in it, so that I can follow a subject from
its brief to its reports without leaving the visualiser.

A set-level page represents a whole research set — the manifest, the brief,
the outline, its findings and their level notes, the synthesis, and any
reports — and navigates into each, replacing the shared `LibraryDocView` for
topic-research entries. The page is a generic set page renderer: it renders
a set page document, the page's layout and presentation as data, which the
set's owning context presents and the server serves without knowing the
set's type (ADR-0081). Topic research's `topic` view, which PP-1002 lays
out and words, is its first document. It is the visible work that closes
PP-22.

## Context

Child of PP-868 — Topic-Research Set Detail Page. It is one of PP-868's
eight children, built on the set model (PP-994), the member routes
(PP-998), and the topic page (PP-1002). Rendering each
document's Sources is a separate story, PP-1000.

Today the visualiser renders a set's `manifest.md` alone, through the shared
`LibraryDocView`, and no other document in the set can be reached.

A set holds seven document kinds (`manifest`, `brief`, `outline`, `finding`,
`level-note`, `synthesis`, `report`) and its manifest moves through five
statuses (`briefed`, `outlined`, `researching`, `synthesised`, `complete`).
A **reopened** set has no status of its own: it reads `status: researching`
with `primary: synthesis.md`. This is the one definition of reopened used
below.

Member routes (PP-998) leave a member rendering as a plain document at its own URL
through `LibraryDocView`, with a breadcrumb to its set. This story replaces
that for topic research with the set page: persistent set navigation beside
one member shown at a time, at that member's URL. The set's own URL shows
the document's default member. Opening a finding means navigating to it.

Terms used below. The **root** is the manifest, and a **member** is any
other document in the set; the manifest is readable like a member, and the
rules for "the document being read" cover it too. An **outline item** is
one checkbox line under one `## Round N` heading, or before the first
heading: it owns a question, a
checkbox state, and assigned profiles. A **focus area** is a question,
together with every outline item that asks it; one asked in two rounds is
one focus area with two outline items, shown under each round that asks
it. Two outline items ask the same question when their questions are equal
under the comparison that places findings, given below. A **pair** is a
focus area with one of its assigned profiles, listed under each item that
asks it. A finding answers every pair of its focus
area that names its profile, in whichever round, so a round-1 `web` finding
shows `web` as researched on a round-3 item asking the same question. A level note's **lineage** is its
filename stem: its level, then its position under each ancestor, such as
`3-2-1` for the first follow-up of `2-2`. Lineage order compares the
level first and then the positions as numbers, so every level-2 note
precedes every level-3 note, and `2-2` precedes `3-1-1`. A level note's `follow_ups` is the list of questions it
raised.

The page is built against the reference design that PP-999 produces
and the author approves. Its views are listed in that task's Requirements.

## Requirements

### Navigation

- A topic-research library entry opens the set page, whose navigation links
  to `manifest.md`, `brief.md`, `outline.md`, each finding, `synthesis.md`,
  and each report. A finding's level notes are linked beneath that
  finding's navigation entry while it, or one of its level notes, is the
  open document; no other finding's level notes are shown.
- Open the set's own URL on the document's default member, or on no
  member when it names none. PP-1002 decides it: the member `primary`
  names, then `brief.md`, then the manifest, and under a set-level error
  the brief or none.
- Show any document of the set when its URL is loaded directly, with the set
  navigation present.
- Show a not-found state, with the set navigation present, for a member URL
  that names no document.

### Set status

- Show the set's status.
- Render a set in every status: a `briefed` set has no outline, an `outlined`
  set has no findings, and a set may have no synthesis and no reports.
- Mark the synthesis stale when its `rounds_covered` is below the manifest's
  `round_count`, or when the set is reopened.
- Show a set-level error state when `manifest.md` has unparseable
  frontmatter or a `status` outside the five, with the set's members still
  listed. The manifest is then untrusted, and the topic page shows no
  status and no stale or reopened mark. The document's banner shows the
  error state, above whichever member is open. A member URL loaded
  directly still shows that member, with the error state beside it.
- Show every mark and state of the set's content with the text the
  document gives. PP-1002 words it as the approved export does; the page
  composes no such label. The page's own chrome, as the spec's Wording
  convention lists it (the removed and not-found states, the deletion
  toast, the link back to the set, and a checklist item's ticked and
  unticked text), is the renderer's, worded as the approved export words
  it.

### Outline and focus areas

- Show the outline by round (`## Round N`), each outline item with its
  checkbox state.
- Show each outline item's assigned profiles as PP-1002 reads them from
  its `— profiles: …` suffix (absent means `web`), accepting `—`, `–`,
  and `--` alike before `profiles:`.
- Show each of an outline item's assigned profiles in one of three states:
  researched (a finding answers the pair), outstanding (no finding yet), or
  skipped (not in the brief's `source_profiles`). A finding wins: a profile
  the brief omits but that has a finding is researched. A brief with no
  `source_profiles` lists only `web`.
- Place findings as the topic page places them, through the
  planner's rule in `cli/research` and not a rule of the visualiser's own,
  at two levels. A finding **belongs to a focus area**
  when its question equals the focus area's after Unicode compatibility
  folding and whitespace collapsing. A finding **answers a pair** when it
  belongs to the focus area and its `source_profile` is the pair's profile.
  Both read frontmatter, not filenames, so legacy `<nn>-<slug>.md` findings
  are placed too.
- Show every finding that belongs to a focus area under it, labelled by its
  profile, including one whose profile no outline item of that focus area
  assigns, and all of them when several answer one pair.
- List a finding that belongs to no focus area in an unmatched group. When
  `outline.md` is missing, unreadable or unrecognised, every finding is
  unmatched.
- When the topic page marks the outline unreadable, show the
  unreadable-outline state in place of the outline, and list every finding
  unmatched.
- When the topic page marks the outline unrecognised, show the
  unrecognised-outline state in place of the outline, naming its path and
  its reason, and list every finding unmatched.
- When the topic page marks the brief unrecognised, show in the brief's
  place in the Set section the note naming its reason, that only `web`
  is in the brief.
- Show each note entry the document gives in a place of a section as the
  approved export shows its empty states, its label as a title above its
  notes: the topic page uses them for "No outline yet", "No synthesis
  yet", "No outline.md" beside findings, "No brief.md", and the notes of
  an unrecognised brief or outline.
- Show each finding's depth as the document gives it. PP-1002 reads an
  unstamped `depth` as 1.
- Show a finding whose frontmatter carries a field or value the page does
  not know, other than `kind`, as readable.

### Level notes

- Reach a finding's level notes from that finding, ordered by lineage, each
  showing its `level` and `follow_ups`.
- Request only the open document's body. No level note's body is requested
  until that note is opened; a note's frontmatter may arrive with the set's
  listing.

### Reports

- Show each report's `question`, and mark a report stale when its
  `rounds_covered` is below the manifest's `round_count`. For a report,
  stale means only this.
- While the set is reopened, mark every report "may be out of date: the set
  has been reopened". A report that is also stale shows both marks.
- Show each report's `coverage` (`answered` or `partial`) as a label on
  its entry in the navigation. A `partial` report's Gaps section is part
  of the report and is rendered there when the report is the open member.

### Visual regression

- Add twelve visual-regression baselines, one for each of the reference
  design's views 1, 2, 3, 4a, 4b, 4c, 5, 6a, 7, 8a, 8b, and 9. Views 6b and 6c
  are Sources states and belong to PP-1000. View 6a's Sources region is
  masked; PP-1000, which lands after this page, replaces that baseline
  with one that shows the region.

### Sources

- Show a member's Sources as literal markdown. PP-1000, which lands after
  this page, adds its Sources component to this page's member view, and
  PP-1000's own criteria cover that.

### The renderer

- Render the set page document the set's view serves, as the spec's
  "Set views" section describes it
  (`meta/specs/2026-11-24-set-member-api.md`): the header, the banner, the
  default member, the sections with their groups and entries, each
  member's marks, notes, line replacements and unreadable notice, the
  checklist block, marks with their tones, pips, details and links,
  notices, and text with each span.
- Reveal an entry's `while-open` children only while it, or one of its
  descendants, is the open member, and mark the entry whose `href` is the
  open member as active.
- Apply a member's line replacements to the body fetched from
  `/api/docs`, rendering the rest as markdown, and drop a replacement
  whose lines the body no longer holds.
- Follow every rule of the spec's Tolerance convention, for an unknown
  mark or notice tone, pip, style, reveal, span or block, and a section
  holding neither groups nor entries. Ignore keys it does not know.
- Render a set-page type with no view as its plain member listing.
- Derive nothing and decide nothing. The rules stated in the other
  sections describe what topic research's document shows; PP-1002 owns
  them, and the page shows the result.
- Choose the set page for a doc type by reading its presentation
  declaration, never its name. No renderer code names a doc type, a
  research status or a research label.

### Unrecognised members

- List a member the topic page does not recognise in an **unrecognised**
  group with its path and its reason, one of six:
  - `unparseable`: its frontmatter could not be parsed;
  - `not-member-kind`: its `kind` is not one of the six member kinds,
    which includes `kind: manifest` on a document that is not the root;
  - `no-kind`: it has no `kind`, which includes a document with no
    frontmatter at all;
  - `misplaced`: its `kind` belongs in another directory (a
    `kind: finding` under `reports/`, for example);
  - `misnamed`: it sits in its kind's directory at a name, extension or
    depth its kind does not accept (a `reports/cost.MD`, for example);
  - `orphaned`: it is a level note with no recognised finding.
- Link each entry in the unrecognised group to its member's URL. An
  unrecognised member can still be read: opening it shows its body, titled
  as the plain member view titles it (its own title, or its filename when
  its frontmatter is malformed or absent), with its reason beside it. Only
  its place in the set is unknown.
- Never fail the page for an unrecognised member.

### Live change

- Update the navigation without a reload as members are added or removed,
  raising no toast.
- Update what the page shows from the set page document without a
  reload, by re-requesting it when a change event arrives: the status
  and stale marks when the manifest changes, checkbox states when the
  outline changes, and a profile's state when its finding arrives.
- When the document being read changes on disk, show the new content and
  raise the visualiser's external-edit toast, without moving the reader's
  position.
- When the document being read is removed, stay on its URL and show a
  removed state linking back to the set, in place of the plain view's
  not-found state. The toast that says the document was deleted still
  appears.

### Design gaps

- Close every gap that the design gap analysis
  `meta/research/design-gaps/2026-12-11-current-app-vs-claude-design-prototype.md`
  records, except the Sources gaps, which belong to PP-1000. This covers its
  token, component, screen, net-new and removed-feature drift, whether or not
  a requirement above names the gap. The drift that the 2026-09-10 analysis
  records and this analysis does not restate is out of scope.

### Design decisions

- The author confirmed on 2026-12-17: with no brief under a set-level
  error the document area shows the error state alone; the reader's place
  is kept by content, not scroll offset; the deletion toast still appears
  beside the removed state; and the reopened mark also shows beside the
  status.
- A set member shows no document aside (Related artifacts, File, Cluster),
  as the reference design gives. The lifecycle cluster page and the
  existing document not-found state stay.
- A set declaration declares its `statusRamp`, and `/api/types` carries it.
  The lifecycle chip reads the declared ramp; no per-type scale map
  remains in the frontend.
- The deletion toast reads "Document deleted" across the whole app, not
  only on the set page.
- The sidebar shows a zero count. The tab title is
  "Accelerator · Visualiser" and is set on every route change.
- Each of the twelve visual-regression views has a light and a dark
  baseline.

## Acceptance Criteria

- [ ] Given a set with a brief, an outline, findings, level notes, a synthesis,
      and reports, when its library entry is opened, then the set navigation
      links to the manifest, the brief, the outline, each finding, the
      synthesis, and each report, and to no level note; when a finding is
      opened, then its level notes are linked; when one of its level notes
      is loaded directly, then that finding's level notes are linked.
- [ ] Given `primary: synthesis.md`, then the page opens on the synthesis;
      given `primary: brief.md`, on the brief; given a `primary` naming a
      missing file, or no `primary`, on the brief.
- [ ] Given a `briefed` set, then the page shows its status and its brief, and
      shows for the outline, findings, synthesis, and reports the empty state
      the reference design gives each, without error; given an `outlined`
      set, then it also shows the outline.
- [ ] Given a set in each of the five statuses, then the page shows that
      status's label.
- [ ] Given a set with `status: researching` and `primary: synthesis.md`, then
      the synthesis is marked stale; given a synthesis with `rounds_covered: 2`
      and a manifest with `round_count: 3`, then it is marked stale; given
      `status: synthesised` and equal counts, then it is not.
- [ ] Given a set whose `manifest.md` has unclosed frontmatter, or has
      `status: bogus` with `primary: synthesis.md` and a `synthesis.md`
      present, when its library entry is opened, then the page shows
      a set-level error state naming the manifest, still lists the set's
      members, and has the brief as the open document; given the same set
      with no `brief.md`, then no document is open and the document area
      shows the set-level error state alone; given a finding's URL loaded
      directly in that set, then the finding shows with the error state
      beside it.
- [ ] Given an outline with `## Round 1` and `## Round 2`, then the page shows
      each round's outline items under its round, each with its own checkbox
      state.
- [ ] Given a focus area with `web` and `openalex` findings and an outline
      item assigning `web`, `openalex`, and `arxiv`, in a set whose brief
      lists all three profiles, then the page shows one focus area with both
      findings labelled by profile and `arxiv` as outstanding.
- [ ] Given the same outline item in a set whose brief's `source_profiles`
      omits `arxiv`, then `arxiv` shows as skipped, not outstanding; given
      that set also holds an `arxiv` finding for the question, then `arxiv`
      shows as researched.
- [ ] Given a finding for `openalex` whose question matches an outline item
      assigning only `web`, then the finding shows under that focus area,
      labelled `openalex`.
- [ ] Given outline items suffixed `— profiles: web, arxiv`,
      `– profiles: web, arxiv`, and `-- profiles: web, arxiv`, then each is
      read as assigning `web` and `arxiv`; given an item with no suffix, then
      it is read as assigning `web`.
- [ ] Given an outline item asking a question, and two findings with that
      `question` frontmatter but differing `<nn>` prefixes, then the page shows them under one focus area; given a
      legacy `<nn>-<slug>.md` finding, then it shows under its question's
      focus area.
- [ ] Given a finding whose `question` differs from an outline item's only by
      whitespace or Unicode compatibility form, then it shows under that
      item's focus area; given one that differs by case, or by a punctuation
      mark that compatibility folding does not unify, such as a trailing
      `?` against none, then it does not.
- [ ] Given the same question asked in rounds 1 and 3, ticked in round 1 and
      unticked in round 3, then the page shows one focus area under both
      rounds, with the same findings and each round's own checkbox state.
- [ ] Given a finding whose question no outline item asks, then the page
      lists it in an unmatched group, and the finding stays readable.
- [ ] Given two findings answering one question for one profile, then the
      page shows both under that focus area.
- [ ] Given a finding with `depth: 3`, then the page shows depth 3; given a
      finding with no `depth`, then it shows depth 1.
- [ ] Given a finding with level notes `1`, `2-1`, `2-2`, and `3-1-1`,
      then the finding links to all four in that order, each showing its
      `level` and its `follow_ups`; given a finding with no `.levels/` directory, then it
      shows no level notes.
- [ ] Given a report with `rounds_covered: 2` in a set whose manifest has
      `round_count: 3`, then the page lists the report under its question
      and marks it stale; at `rounds_covered: 3` it is not marked.
- [ ] Given a set with `status: researching`, `primary: synthesis.md`, and one
      or more reports, then each report shows
      "may be out of date: the set has been reopened"; given
      `status: synthesised` or `complete`, then no report shows it; given a
      reopened set and a report whose `rounds_covered` is below
      `round_count`, then that report shows both that mark and the stale
      mark.
- [ ] Given a report with `coverage: partial` and a Gaps section, then its
      navigation entry shows `partial`, and when the report is opened its
      Gaps section is rendered in the report; given `coverage: answered`,
      then its entry shows `answered`.
- [ ] Given a member at `findings/x.md` with unparseable frontmatter, then
      the page lists it in the unrecognised group with its path and that
      reason, as a link; when the link is followed, then the page shows the
      member's body, titled `x.md`, with the reason beside it; and every
      other document in the set opens as it does without that member.
- [ ] Given a member whose `kind` is not one of the six member kinds,
      `kind: manifest` among them, then it is listed in the unrecognised
      group with that reason; given a member with no `kind`, or with no
      frontmatter at all, with the no-`kind` reason; given a
      `kind: finding` document under `reports/`, with the misplaced
      reason; given a `reports/cost.MD`, with the misnamed reason; given a
      level note whose finding is absent, with the orphaned reason. The six
      reasons read differently, and each reason is the one the topic page
      gives.
- [ ] Given a topic page marking the outline unreadable, then the page
      shows the unreadable-outline state and lists every finding in the
      unmatched group.
- [ ] Given a topic page marking the outline unrecognised, then the page
      shows the unrecognised-outline state naming the outline's path and
      its reason, and lists every finding in the unmatched group.
- [ ] Given a topic page marking the brief unrecognised, then the page
      notes, naming its reason, that only `web` is in the brief.
- [ ] Given a set with findings and no `outline.md`, then the page shows
      "No outline.md", noting that every finding is unmatched; given a set
      with no `brief.md`, then it shows "No brief.md", noting that only
      `web` is researched.
- [ ] Given the document being read changes on disk, then the new content
      appears without a reload, the "External edit detected" toast appears
      naming that document's path, and the reader's place is kept: given
      the reader has scrolled to a heading in the lower half of the document
      and a paragraph is inserted above it on disk, then that heading is
      still within the viewport after the update.
- [ ] Given the document being read is removed from disk, then the page
      stays on its URL and shows a removed state linking back to the set,
      and the toast naming its path says it was deleted.
- [ ] Given documents are added to an open set, then the navigation shows
      them without a reload, and when their links have appeared no toast
      has appeared; given a member that is not being read is removed, then
      it leaves the navigation without a reload, and when its link has gone
      no toast has appeared.
- [ ] Given the URL of the manifest, the brief, the outline, a finding, a
      level note, the synthesis, or a report, when it is loaded directly,
      then the set page shows that document with the set navigation present;
      given a member URL that names no document, then the page shows a
      not-found state with the set navigation present.
- [ ] Given an open set with `arxiv` outstanding for an outline item, when an
      `arxiv` finding for that question is added, then `arxiv` shows as
      researched without a reload; given the manifest's `status` changes on
      disk, then the shown status and stale marks change without a reload;
      given the manifest's `round_count` rises above a report's
      `rounds_covered`, then that report is marked stale without a reload;
      given an outline item is ticked on disk, then its checkbox state
      changes without a reload.
- [ ] Given a brief with no `source_profiles`, then every profile but
      `web` shows as skipped, unless a finding answers it; given a missing `outline.md` in a set with findings, then
      every finding is listed in the unmatched group; given no usable
      `primary` and no `brief.md`, then the page opens on the manifest.
- [ ] Given a finding with an extra field `state: superseded`, and one with
      an unrecognised `source_profile` value, then each shows under its
      focus area and its body is readable.
- [ ] Twelve visual-regression baselines exist, one for each of the
      reference design's views 1, 2, 3, 4a, 4b, 4c, 5, 6a, 7, 8a, 8b, and 9;
      view 6a's has its Sources region masked. The author has accepted
      each against
      the export, recorded as a dated line in this work item's Drafting
      Notes with the commit of the approved export.
- [ ] Given a finding whose Sources hold `— tier-2 — blog.example`, open in
      the set page, then its Sources section renders as a markdown list
      with that entry text as written.
- [ ] Given a set page document a test supplies that contradicts the
      set's files on each derived item (a pair skipped, a finding unmatched,
      a finding under a focus area whose question it does not match, a
      member unrecognised, level notes out of lineage order, a status other
      than the manifest's, a synthesis and a report stale where the counts
      are equal, a `synthesised` set marked reopened, and a default member
      other than `primary` names), then the page shows the document's
      version of each.
- [ ] Test level: a criterion whose Given names a document is verified
      with a supplied set page document. A criterion whose Given names
      files or frontmatter is verified end to end, against a fixture set on
      disk through the real server, and so also exercises PP-1002.
- [ ] Given a supplied document holding every element of the spec's set
      page document, then the page renders each; given one with an unknown
      mark or notice tone, pip, style, reveal, span or block, or a section
      with neither groups nor entries, then the page renders it by the
      tolerance rules.
- [ ] Given a supplied document whose outline member replaces lines 5 to
      9 with a checklist, then the page renders the checklist in their
      place and the other lines as markdown; given a body that no longer
      holds line 9, then the page renders the body plainly.
- [ ] Given a doc type declared only in test code with the set-page
      presentation and a view a test presents, then its library entry opens
      the set page and renders that view; given such a type with no view,
      then the page lists its members plainly; given one declared with the
      entry-point presentation, then it does not open the set page. Outside
      tests, no renderer code contains a doc type token, a research status
      or a research label.
- [ ] The page's marks and states each carry the text the document gives,
      which for topic research equals the approved export's: the five statuses, stale, the reopened mark,
      researched, outstanding, skipped, unrecognised and its six reasons,
      unmatched, the set-level error, the unreadable outline, the
      unrecognised outline, the unrecognised brief, the missing outline
      beside findings and the missing brief. The removed and not-found
      states, the deletion toast, the link back to the set and a checklist
      item's ticked and unticked text are the renderer's own wording, and
      equal the approved export's.
- [ ] Given a set of 60 findings, 600 level notes, and 10 reports, when the
      set page opens, then it requests no level note's body until that
      note is opened, and it makes the same number of requests as it does
      for a set of one finding and one level note.

- [ ] Every gap that the 2026-12-11 design gap analysis records, other than
      the Sources gaps, is closed: the running visualiser matches the
      approved export
      (`meta/prototypes/2026-12-10-224350-claude-design-prototype/`) for
      that gap.

## Open Questions

- It inherits three more, each owned elsewhere: the
  member API shape (PP-994), the member route shape (PP-998), and the
  shape of the derived set response (PP-1002). The last is resolved: it is
  the topic page, a set page document, specified in
  `meta/specs/2026-11-24-set-member-api.md` under "Set views".

## Dependencies

- Blocked by: PP-998, set member routes and view, for a URL per
  member, the member view this page replaces for topic research, and the
  lookup of the member being read.
- Blocked by: PP-994, the set model, for the member API (members with
  parsed frontmatter, a malformed or absent mark, and set-relative paths,
  even under a malformed root), the presentation declaration, and change
  events carrying a member's path.
- Blocks: PP-1000, Sources rendering, which wires its Sources component
  into this page's member view and takes views 6a, 6b, and 6c here. Until
  it lands, a member's Sources read as literal text.
- Blocked by: PP-1002, for the topic page (the set page document topic
  research presents as its `topic` view), the generic route
  `GET /api/sets/{type}/{setId}/views/{name}` with `set.views`, the
  `corpus::set::page` model and the `views` assembly.
- Three upstream open questions are settled before this story is planned:
  the member API shape (PP-994), the member route shape (PP-998), and the
  shape of the derived set response (PP-1002).
- Blocked by: PP-999, the reference design, approved before this page is
  planned. Labels and view numbers are taken from its export at the
  approved commit, which PP-999 commits under `meta/prototypes/`. Closing
  this story also needs the author's acceptance of each baseline.
- Through PP-1000, this story blocks the closure of PP-868 and PP-22.
- Transitive, through PP-998: PP-996, whose slug-based link builder forms
  the set and member links this page's navigation uses.
- On-disk contract: the page reads no research frontmatter field.
  Everything it shows beyond each member's title, frontmatter and body
  comes from the set page document, so the on-disk contract is
  PP-1002's.
- Related, still draft: PP-923 may add finding states. This page shows a
  finding in a state it does not know as readable. Rendering new states
  distinctly would be wording and tone in the topic page (PP-1002), a
  follow-up to raise when PP-923 settles them; PP-923 does not yet record
  it.
- Follow-up, not a blocker: PP-997 (stable focus-area identifiers)
  replaces the question-text join with an explicit identifier. The join
  lives in PP-1002's topic reading, so the page, a generic renderer, does
  not change.

## Assumptions

- Quarantined files and the run ledger are not shown, so an invalid finding
  and an interrupted `conduct` run are invisible on the page.
- A reworded outline question shows its earlier findings as unmatched, as
  `conduct` sees them, until focus areas carry identifiers.
- A report cannot record same-round additions, so every report on a reopened
  set is marked as possibly out of date, including one written after the
  reopen.
- The fixture size of 60 findings, 600 level notes, and 10 reports is a
  guess, not a measurement of a real set. It is there to show that the
  number of requests on open does not grow with the set.
- "Skipped" is a profile the brief's `source_profiles` omits. The planner
  also skips a profile that is not installed; the topic page cannot show
  that.
- The manifest is readable as a document as well as driving the set's
  status and default.

## Technical Notes

**Size**: L — a generic set page renderer, which renders twelve of the
design's fourteen renderings from topic research's documents, with live
update and a visual-regression baseline for each of the twelve. The
server and `research`-crate work it once held, and the topic page's
layout and wording, are PP-1002.

- Delivery order: the renderer's shell first (navigation from the
  document's sections, the default member, the banner, member marks and
  notes, `while-open` children, removed and not-found states, live
  update); then line replacements and the checklist, for the outline.

- `LibraryDocView` resolves a document from the type listing by `type` and
  `fileSlug` (`frontend/src/routes/library/LibraryDocView.tsx:62-85`); the
  set page replaces it for every set-page type, topic research first.
- The external-edit toast fires when a change event's path equals the active
  document's path (`frontend/src/api/use-external-edit-toast.ts:32-55`),
  which depends on `useActiveDocRelPath` resolving a member route.
- The `lifecycle-*` chip ramp exists
  (`frontend/src/components/Chip/Chip.tsx`); the renderer maps the tones
  `stage-1` to `stage-5` onto it, never a status name.
- No outline, tree, or table-of-contents component exists; `Sidebar`,
  `RelatedArtifacts`, and `LifecycleClusterView` are the nearest.
- Visual-regression specs live in `frontend/tests/visual-regression/`, and
  `frontend/tests/lib/detail-route-slugs.ts` lists the detail routes they
  cover. A full sample set with level notes and reports is at
  `skills/research/research-topic/evals/project/meta/research/topics/llm-agent-planning/`.

## Drafting Notes

- Decomposed from PP-868 on 2026-11-23 after its stress test agreed the
  split.
- Level notes are reached from their finding rather than listed at set level,
  to keep the set page to one row per finding.
- The external-edit criterion names the toast, tightened during
  decomposition. The tier criteria moved to PP-1000.
- A second review on 2026-11-23 defined outline item and focus area,
  separated belonging to a focus area from answering a pair, settled on one
  definition of reopened, and added live update of derived state. The drafting agent's
  calls in it: the manifest is the last fallback when no brief exists, a missing
  outline makes every finding unmatched, and a document with no frontmatter
  is listed as having no `kind`. All of the drafting agent's calls on this
  item were confirmed by the author on 2026-11-23.
- A review on 2026-11-23 added the terms in Context and several small rules
  that were the drafting agent's calls: a finding outranks "skipped", a finding for an
  unassigned profile shows under its focus area, checkbox state is per
  outline item, a stale report on a reopened set shows both marks, an
  unparseable manifest still lists members, and the manifest is navigable.
  It also restored the parent's criterion that changed content appears
  without a reload.
- Sources rendering was split into its own story on 2026-11-23, at the
  author's direction: it needs only the parser, and applies to a document
  wherever it is shown. The reference design still shows tiered sources, so
  the two are designed together.
- The reference design was lifted into its own task, PP-999, on 2026-11-23
  at the author's direction; its approval is recorded there.
- Kept whole on 2026-11-23, at the author's direction, against a review
  suggestion to split the outline join from a flat-findings shell: the
  design is approved as one, and a flat shell is interim UI nobody designed.
- A fourth review on 2026-11-23 added criteria for the presentation
  declaration, the set-level error with no brief and at a member URL, level
  notes linked from an open level note, and a `round_count` change; gave
  the question table stated outcomes; spelled out the server-response
  fixture; made the view 6 baseline follow landing order; and recorded the
  on-disk contract, PP-996, and the shared table as dependencies. Two of
  its rules are the drafting agent's calls, not yet confirmed by the
  author: with no brief under a set-level error the document area shows
  the error state alone, and the reader's place is kept by content, not by
  scroll offset.
- The unreadable group was renamed unplaced on 2026-11-23, at the author's
  direction: such a member can be opened and read, and only its place in
  the set is unknown. The server classifies it, and the kind-and-directory
  rule is a fifth `research` export.
- The server and `research`-crate slice was split into its own story,
  PP-1002, on 2026-11-23, at the author's direction: the derived set
  response, the five exports, the crate edge, and the table of question
  comparisons moved there. This page renders the response and derives
  nothing. The earlier decision stands that the page shell and the outline
  stay together.
- The landing order was fixed on 2026-11-23, at the author's direction:
  this page lands before PP-1000 and blocks it. The page shows Sources as
  literal markdown and masks view 6a's Sources region; PP-1000 does the
  rest.
- A re-review on 2026-11-23 found rules restated here that PP-1002
  owns. The item now says which criteria run against a supplied response
  and which end to end, widens the non-derivation criterion to every
  derived item, and lists the three things the page decides itself. The
  question table and the server-response fixture named in earlier notes
  moved to PP-1002.
- On 2026-12-10, at the author's direction, the level-note criterion
  moved from `2-10` to `3-1-1`, following view 6a's tree, which
  `conduct` can write; and lineage was defined as a level followed by
  positions, ordered level first, as `research::topic::layout::lineage`
  orders it.
- On 2026-12-12, PP-1002's planning renamed the derived set response the
  topic view, at `GET /api/research/topics/{setId}` and linked from
  `set.views`, specified in `meta/specs/2026-11-24-set-member-api.md`.
  The passages it changed were aligned here: a pair is a focus area with
  one of its profiles; a brief naming no `source_profiles` lists only
  `web`; the set-level error is an untrusted manifest standing; unplaced
  members became unrecognised, with six reasons; and the unreadable
  outline, the unrecognised outline and the unrecognised brief each gained
  a requirement and a criterion. Earlier notes keep their old terms.
- On 2026-12-13, at the author's direction, so that the visualiser stays
  doc-type-agnostic: the page became a generic renderer of set page
  documents (ADR-0081), with topic research's `topic` view as its first
  document, served at `GET /api/sets/{type}/{setId}/views/{name}`. The
  three things the page decided (the default member, its override under a
  set-level error, and the unstamped depth) and every label's wording
  moved to PP-1002. The domain requirements stay as what a reader sees on
  topic research's page, verified end to end.

- On 2026-12-13, after PP-1002's plan review: the renderer renders the
  set's one view, since a set type presents at most one; it draws a note
  entry as the export draws an empty state; the page's chrome (removed,
  not-found, back to the set, the deletion toast and checkbox text) is the
  renderer's wording; it follows every tolerance rule of the spec; and
  criteria cover "No outline.md" beside findings and "No brief.md".

- On 2026-12-18, the author accepted the set page's twelve
  visual-regression views, light and dark, against the approved export
  (commit `76103a7692d7`), with the remaining differences recorded in the
  plan's Phase 10 notes.

## References

- Parent: PP-868, under the epic PP-22 (the topic-research skillset)
- Blocked by: PP-994, PP-998, PP-999, PP-1002 (the topic page)
- Transitive prerequisite: PP-996 (set links built from the slug)
- Follow-up: PP-997 (stable focus-area identifiers)
- Blocks: PP-1000 (Sources rendering)
- Related: PP-995 (Sources
  parser), PP-862, PP-863, PP-864, PP-865, PP-867, PP-892, PP-936, PP-923
- Set contract: `skills/research/research-topic/SKILL.md`
- Spec: `meta/specs/2026-11-24-set-member-api.md`, "Set views"
- Decision: ADR-0081, a set's owning context presents it as a set page
  document
