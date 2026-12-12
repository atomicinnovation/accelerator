---
type: "plan"
id: "2026-12-12-PP-1002-topic-view-for-topic-research-sets"
title: "Topic View for Topic-Research Sets Implementation Plan"
date: "2026-12-12T15:22:47+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "ready"
work_item_id: "work-item:PP-1002"
parent: "work-item:PP-1002"
derived_from: ["codebase-research:2026-12-12-PP-1002-derived-set-response-for-topic-research"]
relates_to: ["work-item:PP-1001", "work-item:PP-1000", "work-item:PP-994"]
tags: ["research", "visualiser", "research-crate", "topic-research"]
revision: "42d0013cb34816222f18c5fbf4dbdf55ed92fd72"
repository: "accelerator"
last_updated: "2026-12-12T21:15:08+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Topic View for Topic-Research Sets Implementation Plan

## Overview

The `research` crate gains a **topic view**: the research domain's reading
of a topic-research set. PP-868's work items call it the *derived set
response*. It holds:
- the outline's rounds and items;
- the focus areas with their findings;
- each pair's state;
- the unmatched findings;
- the unrecognised members, each with its reason;
- each finding's level notes, in lineage order;
- the brief's and the outline's standing;
- the manifest's standing, with the stale and reopened marks.

`research::topic::view::TopicView::of` composes the view from small public
rules. The visualiser serves it at `GET /api/research/topics/{setId}`,
links to it from the set response's `set.views`, and translates in both
directions without deciding anything itself.

One naming strategy holds for every document: a document is recognised
only at its exact name, with a lower-case `.md` extension. The view
recognises every member by it. `conduct` and the `ask`/`report` gate take
the brief and the outline through the same recognition. They judge
findings, level notes and reports by the same exact-name entry rules.

This replaces the work item's `GET /api/sets/{type}/{setId}/derived`. That
URL hung a research concept off a generic corpus resource, and it would have
worked for one set type only.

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
- **The approved design export** lives under
  `meta/prototypes/2026-12-10-224350-claude-design-prototype/prototype-full/src/`:
  - the labels and their consumers are in `view-research-set.jsx`;
  - the label index is in `view-research-renderings.jsx`;
  - the set model is in `research-set-model.jsx`;
  - views 7 and 9 draw on `data-research-sets.jsx`;
  - the styles are in `app.css`.

  PP-1001's labels must equal the export's.

## Desired End State

- **The topic view.** `GET /api/research/topics/{setId}` returns the topic
  view as JSON, with no document body, derived per request.
- **The link.** `GET /api/sets/{type}/{setId}` carries `set.views`.
- **Where the rules live.** Every rule lives in `research`. The
  visualiser's research context only translates. `research-adapters`
  shares stored counts, the brief's profiles, the frontmatter keys, the
  entry rules and the choice of the brief and outline (`RoundDocuments`).
- **One naming strategy.** Every document name is judged at its exact
  name with a lower-case `.md` extension. The view applies it to every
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
  `E_TOPIC_RESEARCH_MISNAMED_EXTENSION`, naming each entry and its remedy, before any
  spawn.
- **`unicode-text`** holds the NFKC fold and the hidden-character test.
- **The fence.** Only `cli/visualiser/server/src/research_context/` names
  `research` or `research_declarations`.
- **The contract test.** `cli/research/tests/topic_set_shape.rs` checks the
  layout, the shape and recognition in both directions.
- **Documentation.** These all describe what was built:
  - ADR-0081 and the spec;
  - the export;
  - PP-1002 and PP-1001;
  - the skill and the eval harness;
  - the research CLI reference (`docs-site/src/content/docs/research.md`);
  - the CHANGELOG.
- `mise run` exits 0.

### The wire shape

A trusted manifest, for the set of work-item criterion 1:

```json
{
  "manifest": { "standing": "trusted", "setRelativePath": "manifest.md",
    "status": "researching", "reopened": true },
  "brief": { "standing": "recognised", "setRelativePath": "brief.md" },
  "outline": { "standing": "recognised", "setRelativePath": "outline.md",
    "readable": true },
  "summary": { "roundCount": 1, "itemCount": 2, "pairCount": 4,
    "researchedPairCount": 2 },
  "rounds": [
    { "round": 1, "items": [
      { "question": "How do agents plan?", "ticked": true,
        "focusAreaIndex": 0,
        "pairs": [
          { "profile": "web", "state": "researched",
            "findingPaths": ["findings/01-how-do-agents-plan-web.md"] },
          { "profile": "openalex", "state": "researched",
            "findingPaths": ["findings/01-how-do-agents-plan-openalex.md"] } ] },
      { "question": "What fails?", "ticked": false, "focusAreaIndex": 1,
        "pairs": [
          { "profile": "web", "state": "outstanding", "findingPaths": [] },
          { "profile": "openalex", "state": "outstanding",
            "findingPaths": [] } ] }
    ] }
  ],
  "focusAreas": [
    { "question": "How do agents plan?", "rounds": [1],
      "findings": [
        { "setRelativePath": "findings/01-how-do-agents-plan-openalex.md",
          "round": 1, "profile": "openalex", "unassignedProfile": false,
          "levelNotes": [] },
        { "setRelativePath": "findings/01-how-do-agents-plan-web.md",
          "round": 1, "profile": "web", "unassignedProfile": false,
          "levelNotes": ["findings/01-how-do-agents-plan-web.levels/1.md"] } ] },
    { "question": "What fails?", "rounds": [1], "findings": [] }
  ],
  "unmatchedFindings": [
    { "setRelativePath": "findings/02-why-x-web.md", "round": 1,
      "question": "Why X?", "levelNotes": [] }
  ],
  "unrecognisedMembers": [],
  "synthesis": { "setRelativePath": "synthesis.md",
    "staleness": { "stale": true, "causes": [
      { "code": "behind-rounds", "roundsCovered": 1,
        "manifestRoundCount": 2 },
      { "code": "written-before-reopening" } ] } },
  "reports": [
    { "setRelativePath": "reports/cost.md",
      "staleness": { "stale": true, "causes": [
        { "code": "behind-rounds", "roundsCovered": 1,
          "manifestRoundCount": 2 } ] } }
  ]
}
```

An untrusted manifest:

```json
"manifest": { "standing": "untrusted", "setRelativePath": "manifest.md",
  "code": "unparseable", "recordedStatus": null }
"manifest": { "standing": "untrusted", "setRelativePath": "manifest.md",
  "code": "bad-status", "recordedStatus": "bogus" }
```

Under an untrusted manifest, every `staleness` is `null`.

The brief and the outline:

```json
"brief": null
"brief": { "standing": "unrecognised", "setRelativePath": "brief.md",
  "reason": { "code": "no-kind" }, "exactNameTaken": false }
"outline": { "standing": "recognised", "setRelativePath": "outline.md",
  "readable": false }
"outline": { "standing": "unrecognised", "setRelativePath": "outline.MD",
  "reason": { "code": "misnamed", "kind": "outline" },
  "exactNameTaken": false }
```

`null` means that no member is present at the document's name. A member
is present at the name when its stem matches exactly and its extension
matches in any case, which is what the set shape admits. There are three
other cases:
- an unrecognised brief lists only `web`;
- an unreadable or unrecognised outline leaves the rounds and focus areas
  empty, and every finding unmatched;
- an unrecognised brief or outline is also listed in
  `unrecognisedMembers`.

Unrecognised members:

```json
{ "setRelativePath": "findings/x.md", "reason": { "code": "unparseable" } }
{ "setRelativePath": "findings/m.md",
  "reason": { "code": "not-member-kind", "kind": "manifest" } }
{ "setRelativePath": "findings/y.md", "reason": { "code": "no-kind" } }
{ "setRelativePath": "reports/f.md",
  "reason": { "code": "misplaced", "kind": "finding",
    "directory": "reports" } }
{ "setRelativePath": "findings/notes.md",
  "reason": { "code": "misnamed", "kind": "finding" } }
{ "setRelativePath": "reports/cost.MD",
  "reason": { "code": "misnamed", "kind": "report" } }
{ "setRelativePath": "findings/09-gone-web.levels/1.md",
  "reason": { "code": "orphaned",
    "findingPath": "findings/09-gone-web.md" } }
```

The conventions:
- **Absence.** Every key of a shape is always present. An absent value is
  `null`.
- **Status.** `status` appears only on a trusted manifest. An untrusted
  manifest carries `recordedStatus`.
- **Staleness.** `staleness` is `null` exactly when the manifest is
  untrusted. A fresh document has `{ "stale": false, "causes": [] }`.
- **Paths.** Every path is set-relative and never percent-encoded. It joins
  onto `root.setRelativePath` or `members[].setRelativePath`.
- **`directory`.** This is a misplaced member's parent path, or `null` at
  the top level.
- **Tags.** Every tagged value uses `code`. The manifest, the brief and the
  outline use `standing` instead.
- **Pairs.** A **pair** is a focus area with one of its profiles. Each
  item lists the pairs for its own profiles. `pairCount` counts each pair
  once.
- **Counts.** `summary.roundCount` counts the distinct round numbers. A
  cause's `manifestRoundCount` is the manifest's stored `round_count`.
- **Rounds.** The `rounds` array holds a leading `"round": null` group
  only when items come before the first heading.
- **`focusAreaIndex`** is a zero-based index into `focusAreas`, valid
  within one response.
- **Unmatched findings** carry a `question` and no `unassignedProfile`.
- **Orders:**
  - rounds and items as written;
  - an item's pairs in its profiles' written order;
  - focus areas by first appearance;
  - a focus area's `rounds` as distinct numbers, ascending;
  - findings and `findingPaths` by round, then by path, with a missing or
    unreadable round last;
  - causes with `behind-rounds` first;
  - unmatched findings, reports and unrecognised members by path;
  - level notes by lineage.
- **Tolerance.** Consumers must tolerate values they do not know of
  `state`, `code`, `status`, `standing`, `kind` and `views[].name`, and
  keys they do not know.
- **Snapshots.** The set response and the topic view are separate
  snapshots.

### Key Discoveries:

- **Composition.** The catalogue is composed at `server.rs:82-85`.
  `api::mount` takes the state. `ApiError::NotFound` gives the JSON error
  body, and top-level bodies are named `*Response`.
- **The catalogue.** Its key lookups are named `from_*`.
  `DocTypeCatalogue::new` (`cli/corpus/src/doc_type/catalogue.rs:119-142`)
  refuses structural conflicts. `cli/corpus/src/doc_type.rs:53-71` pairs
  one stand-in declaration with two types.
- **Naming.** `doc_type_view::SetView` already exists, so the registry's
  trait is `ContextView`.
- **`FakeUnicode`** folds `？` and `Ａ`.
- **The two `UnicodeTables` delegates** are duplicated deliberately. A
  technical library may not implement a domain port.
- **Test helpers.** The visualiser's shared test helpers live in
  `tests/common/mod.rs` with `#[allow(dead_code)]`. `research-cli`'s live
  in `tests/topic_project/mod.rs`.
- **TSV fixtures** open with `#` lines, put the inputs first, and escape
  invisible characters with glyphs.
- **The eval harness's** conducted gate splits its refusal into a one-line
  headline, item lines and a closing line (`formats.py:34-50`).

## What We're NOT Doing

- **No frontend rendering** of the topic view. PP-1001 does that.
- **`RoundPlan::of` changes only to carry the unread documents.** The
  planner keeps:
  - its own skip rule, which covers uninstalled profiles too;
  - its own readers for the manifest's `status` and a finding's fields.
- **No reading of installed profiles.**
- **No validation of findings** in the view.
- **No change to the planner's level-note grammar**, beyond the exact
  `.md` rule.
- **No change to the corpus set shape.** It still admits any extension
  case, and recognition decides.
- **No change to how the gate reads the manifest and synthesis.** The
  gate's freshness check reads `manifest.md` and `synthesis.md` by path,
  whatever their `kind`. So a `synthesis.md` without `kind` is null in the
  view but still counted for freshness. This is a known divergence, left
  for a follow-up.
- **No change to `synthesise`'s freshness.** It has no freshness check; it
  re-stamps the counts. The skill tells it to cite only findings with a
  lower-case `.md` extension (Phase 8 §8).
- **No change to the skill's own reading of `outline.md`.** On macOS, an
  `Outline.md` is absent to the CLI but resolvable by the skill's literal
  path, so `conduct` plans nothing. This is an accepted limitation for a
  hand-renamed outline.
- **No view for design inventories.**
- **No stable focus-area identifiers** (PP-997), and no new finding states
  (PP-923).
- **No caching.**
- **No change to `Freshness::assess`.**
- **No edits to PP-1001** beyond aligning the passages this plan changes.

## Implementation Approach

Test first, everywhere. Each phase ends green under `mise run`, and is
mergeable on its own:

- **Phase 1** puts the decisions and the labels on record.
- **Phases 2–3** build the crate edge and fence the research context.
- **Phase 4** closes the layout-to-shape contract.
- **Phases 5–7** grow the research rules.
- **Phase 8** moves `conduct` and the gate onto them. This is
  user-visible, and has its own CHANGELOG entry.
- **Phase 9** composes the view.
- **Phase 10** serves it.

Every pinned-surface change ends with `mise run public-api:update`. The
diff must hold additions only, which is checked by reading it.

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
8. **`set.views` entries** come from the registered view.
9. **The brief and the outline.**
   - **Presence.** A document is *present* when a top-level member's stem
     equals its stem and its extension is `.md` in any case. A missing
     document is never warned about or refused.
   - **Several present members.** A document is unrecognised only when no
     present member is recognised as it. When several present members are
     unrecognised, the first by path is named. If another present member
     holds the document's exact name, it records that the exact name is
     taken, and its remedy is then to remove or merge, never to rename.
   - **Unrecognised documents.** A present but unrecognised document reads
     as absent, and the view shows its standing as `unrecognised`.
   - **`conduct`.** It warns about an unrecognised brief, and exits with
     `E_TOPIC_RESEARCH_OUTLINE_NOT_READ` on an unrecognised outline before
     any spawn or manifest edit.
   - **The gate.** It refuses on either.
   - **Unreadable outlines.** A recognised outline that cannot be read
     leaves the rounds empty, and the view marks it unreadable.
10. **Misnamed extensions stop `conduct`.** `MisnamedExtension::of` in
    `research` judges an entry that would be a finding, level note or
    report but for its extension's case:
    - Such an entry is never read and never written over.
    - Before any spawn, `conduct` exits with
      `E_TOPIC_RESEARCH_MISNAMED_EXTENSION`, naming each entry and its
      remedy.
    - An entry's lower-case name is *taken* when another entry in the
      same directory listing lower-cases to it, as `TakenNames::hold`
      already judges. That is never a path probe, which would find the
      entry itself on macOS. When it is taken, the remedy is to remove the
      entry or merge it into the taken one, never to rename over it.
    - `conduct` finds level notes by the planner's grammar, which is
      enough, because a writer only writes under allocated stems.
    - The view lists each entry as unrecognised: `misnamed` when its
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

**File**: `meta/decisions/ADR-0081-the-visualiser-hosts-a-contexts-view-of-a-set.md`
**Changes**: Create it with `/accelerator:create-adr`. It has status
`proposed`, `parent: "work-item:PP-1002"` and
`relates_to: ["adr:ADR-0077", "adr:ADR-0078", "adr:ADR-0080"]`. It states:
- **What the visualiser may host.** It may host a bounded context's view
  of a set. The context owns the model and the rules, and the visualiser
  translates them.
- **How a view is registered.** A view is registered as a `ContextView`
  beside the catalogue, keyed by its declaration's identity. Identity is
  pointer equality, so the declaration must be a `static` paired once. The
  catalogue refuses a declaration paired twice.
- **Routes.** A view serves its own route under its context's namespace.
- **Advertising views.** The set response advertises views as
  `set.views: [{ name, href }]`.
- **Built-in set pages.** Every built-in set type presented as a set page
  has a registered view, and an integration test enforces this. A declared
  set type with no view is still served, with `views: []`.
- **Refining ADR-0078.** It refines ADR-0078's consequence that "the
  visualiser holds no knowledge of any named doc type". The one exception
  is a context module, `src/research_context/`, which a source scan
  fences.
- **Consequence: one naming rule for research documents.** The research
  domain's recognition is shared by the view, by `conduct` and by the
  consultation gate. It recognises a document only at its exact name with
  a lower-case `.md` extension. `conduct` warns about an unrecognised
  brief. It stops on an unrecognised outline, and on a finding, level note
  or report whose extension is the wrong case, rather than read around it
  or overwrite it.
- **Alternatives rejected:**
  - a generic `/derived` URL;
  - an optional field on the set response;
  - facts spread onto members.

#### 2. The set-member API spec

**File**: `meta/specs/2026-11-24-set-member-api.md`
**Changes**: Set `last_updated`, then:
- In the Purpose, add a clause naming the topic view and ADR-0081.
- In the set object (`:39-43`, `:74`), add
  `views: { name: string; href: string }[]`, ordered by name, always
  present, and `[]` for a set type with no registered view. Its `href`
  carries the `setId` percent-encoded as one path segment.
- Replace the extension point (`:132-134`) with a "Topic view" section. It
  opens "the topic view (called the derived set response in PP-868's work
  items)". It holds:
  - the route;
  - the 404 cases, with the JSON error body;
  - the response, with every variant above;
  - a field list with value sets and nullability;
  - the conventions;
  - the six reasons and the recognition rules;
  - that the response holds no body and is derived per request;
  - that the outline is read after the snapshot;
  - where member bodies are fetched.

#### 3. The PP-1002 work item

**File**: `meta/work/PP-1002-derived-set-response-for-topic-research.md`
**Changes**: Amend the body and set `last_updated`. Keep the id, filename
and title. Earlier drafting notes stay as written.
- **Summary:**
  - The response is now called the topic view. It is served at
    `GET /api/research/topics/{setId}`, linked from `set.views`, and
    composed by `TopicView::of`.
  - "Five exported as they are, three written new" becomes "four rules
    reused, nine written new".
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
- **The response:**
  - "The set's status, or in its place a set-level error" becomes "the
    manifest's standing: trusted, with its status and the reopened mark; or
    untrusted, naming the manifest, its fault and the status it recorded".
  - It adds:
    - the brief's and the outline's standing;
    - stale causes;
    - the unrecognised reasons;
    - focus areas with their rounds, and each item's focus-area index;
    - the summary counts;
    - each pair's finding paths;
    - each finding's profile, or an unmatched finding's question;
    - the unassigned-profile mark;
    - the orders.
  - Point to the spec for the details.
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
  - The set-level-error rule (`:132-140`) is reworded in terms of the
    untrusted standing.
  - Add edge rules 1–6, 9 and 10.
- **Where the rules live:**
  - The four reused rules are question comparison, the outline grammar,
    `SetStatus` and lineage ordering.
  - The nine new rules are stored values, brief profiles, manifest
    standing, staleness, recognition, focus areas and finding places, pair
    states, the summary and the reading order.
  - `TopicView::of` and `RoundDocuments::of` compose them.
  - Recognition decides the brief and the outline for the view, `conduct`
    and the gate. `conduct` and the gate judge findings, level notes and
    reports by the same exact-name entry rules. The gate's freshness check
    still reads the manifest and synthesis by path.
- **The crate edge:**
  - The contract test is `cli/research/tests/topic_set_shape.rs`.
  - The shape is `research_declarations::topic::SET`.
  - The visualiser's research context, alone, depends on `research`,
    `research-declarations` and `unicode-text`.
- **Acceptance criteria:**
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
  - **Criterion 12** becomes "carries an untrusted manifest standing naming
    the manifest and its fault, with `recordedStatus` null or the
    unrecognised value, and `staleness` null on the synthesis and every
    report".
  - **"Compiles each of the eight rules"** becomes "calls `TopicView::of`;
    each rule it composes is public in `research` and tested there".
  - **The contract-test criterion** names the research test and uses
    `<name>`.
  - **The last criterion** becomes "the visualiser's research context holds
    no parser for `## Round` headings or `profiles:` suffixes, no table of
    kinds and directories, and no condition on a domain value".
  - **New criterion: unread documents.** "Given a brief without `kind`,
    then `conduct` warns and researches only `web`. Given an outline
    without `kind`, then `conduct` exits with
    `E_TOPIC_RESEARCH_OUTLINE_NOT_READ` before any spawn or manifest edit.
    Given either, then `ask` and `report` are refused at the documents
    gate, naming the document and its reason."
  - **New criterion: extension case.** "Given a finding, level note or
    report whose extension is not lower-case `.md`, then `conduct` exits
    with `E_TOPIC_RESEARCH_MISNAMED_EXTENSION` before any spawn, naming
    the rename, and `research topic counts` does not count it."
- **Dependencies:** add `round` to the on-disk fields, and change
  `<stem>.levels/<lineage>.md` (`:277`) to `<name>.levels/<lineage>.md`.
- **Assumptions:** the view counts a finding without validating its
  schema.
- **Technical Notes:** the size line becomes "one new utility crate,
  three dependencies for the visualiser's research context, four rules
  reused and nine written new, and `conduct` and the gate moved onto
  recognition".
- **Open questions:** resolve the response-shape question, naming the
  spec.
- **References:** add the spec and ADR-0081.
- **Drafting notes:** add a 2026-12-12 entry recording these decisions.

#### 4. The PP-1001 work item

**File**: `meta/work/PP-1001-topic-research-set-page.md`
**Changes**: Amend only the passages this plan changes, and set
`last_updated`. Earlier drafting notes stay.
- **The pair definition** (`:73-75`) becomes "a focus area with one of its
  assigned profiles, listed under each item that asks it".
- **The brief rule:** "skips nothing" (`:130-131`) becomes "lists only
  `web`", and the criterion at `:355` follows.
- **The set-level error** (`:114`) is an untrusted manifest standing, with
  no staleness. The page shows no status.
- **"Unplaced" becomes "unrecognised"** wherever it classifies a member:
  `:184-187`, `:200-214`, `:317`, `:322-327`, `:371-374`, `:387-390` and
  `:472`.
  - The section lists the six reasons.
  - The labels criterion names "unrecognised and its six reasons", the
    unreadable outline, the unrecognised outline and the unrecognised
    brief.
- **The brief and the outline.** Add requirements, each with a criterion:
  - an unreadable outline shows the unreadable-outline state;
  - an unrecognised outline shows the unrecognised-outline state, naming
    its reason;
  - in both cases, every finding is listed unmatched;
  - an unrecognised brief notes that only `web` is in the brief.
- **Open questions:** resolve "the shape of the derived set response"
  (`:403-405`).
- **Drafting notes:** add a note naming PP-1002 and the spec.

#### 5. The approved export

**Files**: under
`meta/prototypes/2026-12-10-224350-claude-design-prototype/prototype-full/src/`

**Every consumer of the renamed names** changes, across
`view-research-set.jsx`, `view-research-renderings.jsx`,
`research-set-model.jsx`, `data-research-sets.jsx` and `app.css`:
- `unplaced` becomes `unrecognisedMembers` (set) and `unrecognised` (a
  document's mark), including `doc.unplaced` (`view-research-set.jsx:125`,
  `:520-526`) and `set.unplaced` (`:382-385`).
- `unplacedGroup` becomes `unrecognisedGroup: "Unrecognised documents"`,
  and `unplacedMark` becomes `unrecognisedMark: "unrecognised"`.
- `folder: "reports/"` becomes `directory: "reports"`.
- The CSS class `ac-rmark--unplaced` (`app.css:2172`) becomes
  `ac-rmark--unrecognised`.
- View 7's title (`view-research-renderings.jsx:40`) becomes "Unrecognised
  and unmatched".
- View 7's description and data (`view-research-renderings.jsx:41`,
  `data-research-sets.jsx:754`) say "six unrecognised reasons".
- The label-index row titles (`view-research-renderings.jsx:106-111`) say
  "Unrecognised".
- The `UnplacedReason` component (`view-research-set.jsx:124`) becomes
  `UnrecognisedReason`.
- The model's header comment (`research-set-model.jsx:6`) uses the new
  term.

**The labels** (`view-research-set.jsx:28-61`):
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

**The label index** (`view-research-renderings.jsx:106-138`) gets rows for
every new and renamed label. Every row passes `directory`, `findingPath`,
`recordedStatus` and the outline's path.

**The model** (`research-set-model.jsx:178-295`):
- emits the six reasons, `recordedStatus`, and the brief and outline
  standings;
- drops `missing`.

### Success Criteria:

#### Automated Verification:

- [ ] Each document's frontmatter validates with `accelerator corpus frontmatter validate --file`: ADR-0081, PP-1002, PP-1001 and the spec
- [ ] `mise run check` exits 0

#### Manual Verification:

- [ ] The author accepts ADR-0081, or asks for changes, before Phase 10 merges.
- [ ] The export's design index, and views 7 and 9, render every label with no `undefined`, and the author approves the new wording.
- [ ] Outside their drafting notes, PP-1002 and PP-1001 read consistently with this plan.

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

- [ ] `mise run test:unit:cli --filter 'package(unicode-text) | package(research-adapters)'` passes
- [ ] `mise run lint:crate-dependencies:check`, `mise run pup:check` and `mise run test:integration:pup` pass
- [ ] `mise run test:unit:tasks`, `mise run public-api:check` and `mise run deny:check` pass
- [ ] `mise run` exits 0

#### Manual Verification:

- [ ] `research-adapters`' public surface is unchanged.

---

## Phase 3: The Crate Edge and the Research Context

### Overview

The visualiser depends on `research` and `unicode-text` inside one fenced
module, `src/research_context/`.

### Changes Required:

#### 1. Dependencies

**File**: `cli/visualiser/server/Cargo.toml`
**Changes**: Add `research = { path = "../../research" }` and
`unicode-text = { path = "../../unicode-text" }`. Sync the lockfile with
`cargo metadata`.

#### 2. The fence

**File**: `cli/visualiser/server/tests/research_context_is_fenced.rs` (new)

**Tests first**:
- `the_research_context_fence_admits_research_only_in_its_module`. Outside
  `src/research_context.rs` and `src/research_context/`, no `.rs` file under
  `src/` matches `(^|[^A-Za-z0-9_])research(_declarations)?::`. The scan
  read at least `lib.rs`, `server.rs` and `api/mod.rs`.
- `the_research_context_fence_flags_a_research_path`.

#### 3. The visualiser's delegate

**File**: `cli/visualiser/server/src/research_context/unicode_tables.rs`,
with `src/research_context.rs` and `pub mod research_context;` in
`src/lib.rs`.

**Tests first**:
- `questions_differing_by_a_full_width_question_mark_compare_equal`
- `a_bidirectional_override_is_hidden`

### Success Criteria:

#### Automated Verification:

- [ ] `mise run test:unit:visualiser` passes
- [ ] `mise run test:integration:visualiser --filter the_research_context_fence` passes
- [ ] `mise run lint:crate-dependencies:check` and `mise run deny:check` pass
- [ ] `mise run notices:check` passes, or `mise run notices:update` adds only the ICU entries
- [ ] `mise run server:check` passes
- [ ] `mise run` exits 0

#### Manual Verification:

- [ ] The release binary grows by the ICU data alone. Compare `mise run build:server:release` before and after.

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

- [ ] `mise run test:unit:cli --filter 'package(research) & binary(topic_set_shape)'` passes
- [ ] `mise run` exits 0

#### Manual Verification:

- [ ] The temporary extra slot made the test fail, naming the slot.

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

#### 2. `research-adapters` delegates

**File**: `cli/research-adapters/src/topic.rs`
**Changes**:
- `stored_count` maps a `FrontmatterValue` to a `StoredValue`, and
  returns `StoredCount::read`.
- Every key comes from `frontmatter_key`.
- The existing tests stay green.

#### 3. One table, two translators

**File**: `cli/research/tests/fixtures/stored-values.tsv` (new). It has `#`
lines, then a `yaml	stored` header, then rows for:
- a whole number and a quoted whole number;
- `-1` and a number beyond `u32`;
- a float and a boolean;
- `null`;
- an empty list, a list of text and a mixed list;
- a mapping.

**Test first**: `every_stored_value_row_translates_as_its_table_says`, in
the `research-adapters` tests, with a row-count guard.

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

Green:

```rust
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Member {
    pub path: String,
    pub frontmatter: Frontmatter,
}

impl Member {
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

#### 5. Manifest standing and the reopened mark

**File**: `cli/research/src/topic/lifecycle.rs`

**Tests first**:
- `a_researching_set_whose_primary_is_the_synthesis_is_reopened`
- `a_researching_set_whose_primary_is_the_brief_is_not_reopened`
- `a_synthesised_or_complete_set_is_never_reopened`
- `a_manifest_with_unparseable_frontmatter_is_untrusted`
- `a_manifest_naming_a_status_outside_the_five_is_untrusted_naming_it`
- `a_manifest_naming_no_status_is_untrusted`
- `a_trusted_manifest_reads_an_unreadable_or_missing_round_count_as_zero`
- `each_standing_and_fault_has_its_name`

Green: the types below.
- `ManifestStanding::read(manifest: &Member)` reads the standing.
- `ManifestStanding` and `ManifestFault` each have a `const fn name`.
- `ManifestFault` has a `recorded_status()`.

The manifest's path sits on `ManifestView`, outside the standing, because
the root is always present. The brief's and the outline's paths sit inside
their standings, because either may be absent.

```rust
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ManifestStanding {
    Trusted(Manifest),
    Untrusted(ManifestFault),
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Manifest {
    pub status: SetStatus,
    pub reopened: bool,
    pub round_count: u32,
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

- [ ] `mise run test:unit:cli --filter 'package(research) | package(research-adapters)'` passes
- [ ] `mise run public-api:update`, and the diff holds additions only
- [ ] `mise run public-api:check` and `mise run pup:check` pass
- [ ] `mise run` exits 0

#### Manual Verification:

- [ ] The snapshot diff was read and holds no removed or changed line.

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
    presence rule, written once: an exact stem, with `.md` in any case.

**Tests first**:
- `a_round_document_is_named_by_any_extension_case_of_its_stem`:
  `outline.MD` yes, `Outline.md` no.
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
  `parse(under_findings)`, uses it.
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
  - **The remedy.** It is `RemoveOrMergeInto` when any other sibling
    lower-cases to the target, and `RenameTo` otherwise.

**Tests first** for `MisnamedExtension::of`:
- `an_entry_right_but_for_its_extension_case_is_a_misnamed_extension`
  covers `07-a-web.MD`, `07-a-web.Md`, a level note `1.MD` and a report
  `cost.MD`.
- `a_name_that_would_not_be_an_entry_in_any_case_is_no_misnamed_extension`
  covers `notes.MD`, `.07-a-web.MD`, `.c.MD`, `07-a-web.levels/2-0.MD`
  and `07-a-web.md.invalid`. It also covers the exactly named
  `07-a-web.md`, `cost.md` and level note `1.md`.
- `a_misnamed_extension_whose_lower_case_name_is_taken_is_removed_or_merged`
  covers `07-a-web.MD` beside `07-a-web.md`, and `07-a-web.MD` beside
  `07-a-web.Md` (each the other's twin).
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
}
```

`UnrecognisedReason` gains `const fn name`.

`Recognitions::of` answers for the members it is given:
1. It judges each member by path and kind.
2. It marks orphans by rule 5.

`unrecognised_document(d)` returns a present member, by
`d.is_present_as`, only when no present member is recognised as `d`. When
several present members are unrecognised, it returns the first by path.

#### 3. Recognition against the path builders and the shape

**File**: `cli/research/tests/topic_set_shape.rs`

**Tests first**:
- `every_built_path_is_recognised_as_the_kind_it_was_built_as`.
  `every_built_path` becomes `every_built_member`, which pairs each path
  with its kind.
- `every_name_rule_nine_counts_as_present_is_a_member_of_the_shape`. It
  runs `RoundDocument::is_present_as` and `SET`'s matcher over the same
  candidate names (`outline.md`, `outline.MD`, `Outline.md`, `brief.Md`),
  and asserts they agree on every one.

### Success Criteria:

#### Automated Verification:

- [ ] `mise run test:unit:cli --filter 'package(research)'` passes
- [ ] `mise run public-api:update`, and the diff holds additions only
- [ ] `mise run` exits 0

#### Manual Verification:

- [ ] The snapshot diff was read and holds no removed or changed line.

---

## Phase 7: Outline, Focus Areas and Pairs

### Overview

Rounds and ticks; focus areas and finding places; the brief's profiles;
the reading order; pair states; the comparison table.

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

#### 4. The reading order

**File**: `cli/research/src/topic/reading_order.rs` (new,
`pub mod reading_order;`)

**Tests first**:
- `findings_read_by_round_then_path`
- `a_finding_without_a_readable_round_reads_last`

**Green**: `pub fn reading_order(a: &Member, b: &Member) -> Ordering`.

#### 5. Pair states

**File**: `cli/research/src/topic/pair_state.rs` (new, `pub mod pair_state;`)

`outline::Pair` stays the planner's pair, keyed on the raw question.
`FocusAreaPair` is the view's pair, keyed on the focus area.

**Tests first**:
- `an_answered_pair_is_researched_even_when_the_brief_omits_its_profile`
- `an_unanswered_pair_whose_profile_the_brief_omits_is_skipped`
- `an_unanswered_pair_whose_profile_the_brief_lists_is_outstanding`
- `a_pair_lists_the_findings_that_answer_it_in_reading_order`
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

- [ ] `mise run test:unit:cli --filter 'package(research)'` passes
- [ ] `mise run public-api:update`, and the diff holds additions only
- [ ] `mise run` exits 0

#### Manual Verification:

- [ ] The snapshot diff was read and holds no removed or changed line.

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
- Recognition drops its own `is_markdown_name` check from Phase 6 and
  relies on the entry rules. The Phase 6 tests stay green.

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
- `each_standing_has_its_name`

Green:

```rust
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct UnreadDocument {
    pub document: RoundDocument,
    pub path: String,
    pub reason: UnrecognisedReason,
    pub exact_name_taken: bool,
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
    Unrecognised { path: String, reason: UnrecognisedReason, exact_name_taken: bool },
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum BriefStanding {
    Recognised { path: String },
    Unrecognised { path: String, reason: UnrecognisedReason, exact_name_taken: bool },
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
- **Standing names.** `BriefStanding` and `OutlineStanding` each have a
  `const fn name`.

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
- `a_stray_unreadable_top_level_file_is_not_read`
- `a_finding_with_an_upper_case_extension_is_a_misnamed_extension`
- `a_level_note_or_report_with_an_upper_case_extension_is_a_misnamed_extension`
- `a_misnamed_extension_whose_lower_case_twin_is_listed_is_to_be_removed_or_merged`
  (on the case-sensitive `StubFs`, so it runs on any host)

Each test asserts that `unread` and `misnamed_extensions` are empty
wherever nothing is wrong.

Green:
- **The brief and the outline.** `read_round_inputs` lists the top-level
  entries and reads only those for which `RoundDocument::is_present_as`
  holds. It builds `Member`s through `Fields::read`, forms
  `Recognitions::of`, keeps the whole text of the recognised outline, and
  takes `RoundDocuments::of`.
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
- `an_outline_whose_stem_differs_in_case_plans_nothing_and_does_not_stop`
  plants `Outline.md`. It pins the target behaviour of the accepted macOS
  divergence: no items are planned, and nothing stops.
- `a_continued_run_stops_when_its_outline_loses_its_kind`. The run is
  continued with `--run`, and the stored ledger is byte-identical.
- `a_brief_without_its_kind_is_warned_in_the_plan`. The JSON `warnings`
  and the stderr relay of `printed_warnings` both hold
  `brief.md was not read: it names no kind, so only web is researched; add 'kind: brief' to its frontmatter`,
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

Each unread entry carries five fields:
- `path` is absolute, as the verdict's other paths are;
- `document` is `brief` or `outline`;
- `code` is the domain reason's `name()`. Reason codes keep the research
  domain's kebab-case names, which the view and the CLI share, and the
  docs-site reference says so;
- `message` holds the prose;
- `recovery` holds the remedy as a lower-case clause, with values in
  single quotes, as the CLI quotes them. It joins its message, unlike
  `held_back`'s standalone `recoveries` sentences, and the docs-site
  reference notes the difference.

#### 7. Wording

**File**: `cli/research-cli/src/plan_wording.rs`

**Test first**: `each_document_and_reason_is_worded_with_its_fix`, a table
over (document, reason):

| Reason | Cause | Fix |
|---|---|---|
| unparseable | its frontmatter cannot be parsed | fix its frontmatter |
| no-kind | it names no kind | add 'kind: {document}' to its frontmatter |
| not-member-kind | it has kind '{kind}' | set 'kind' to '{document}' |
| misplaced | it has kind '{kind}' | set 'kind' to '{document}' |
| misnamed, own kind, exact name free | it is named {name} | rename it to {document}.md |
| misnamed, own kind, exact name taken | it is named {name} | remove it or merge it into {document}.md |
| misnamed, another kind | it has kind '{kind}' | set 'kind' to '{document}' |

Each row is the literal output. The message is `{path} was not read:
{cause}`. A second test, `the_misnamed_extension_line_is_worded_in_both_remedies`,
pins `E_TOPIC_RESEARCH_MISNAMED_EXTENSION` for `RenameTo` and for
`RemoveOrMergeInto`.

Only `conduct`'s brief warning carries a consequence: "so only `web` is
researched". The coded error and the gate's message carry none.

#### 8. The skill, its evals and the research reference

**File**: `skills/research/research-topic/SKILL.md`

**Tests first** in `tests/unit/tasks/test_research_structure.py`:
- extend `test_consulting_takes_its_verdict_from_consultable` with
  `documents`, and expect a count of 4;
- `test_a_document_not_read_has_its_own_row`;
- `test_an_outline_not_read_has_its_own_row`;
- `test_a_misnamed_extension_has_its_own_row`;
- `test_the_skipped_pair_row_points_at_an_unread_brief`;
- `test_the_conduct_precondition_leaves_recognition_to_conduct`, which
  checks that the precondition sentence names no `kind`.

Changes:
- **The failure table** gains three rows:
  - rows keyed on `E_TOPIC_RESEARCH_OUTLINE_NOT_READ` and on
    `E_TOPIC_RESEARCH_MISNAMED_EXTENSION`, placed before the generic
    `E_*` row (`:711`), so they take precedence;
  - a row keyed on `brief.md was not read`, above the catch-all;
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
  - {path}: {cause}; {recovery}.
  Fix {it|them} as above, then {verb} {slug} {question} again.
  ```

  Its bullet states three rules:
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

#### 9. The CHANGELOG

**File**: `CHANGELOG.md`
**Changes**: Add one entry under `[Unreleased]` → `### Breaking`:

**Research documents are read only at their exact name, with a lower-case
`.md` extension, and the brief and the outline only when each is
recognised:**
- **Upper-case extensions.**
  - `conduct` stops with `E_TOPIC_RESEARCH_MISNAMED_EXTENSION`, naming each entry and its
    remedy, when a finding, level note or report has another extension
    case.
  - `research topic counts` no longer counts such a file, so a manifest
    count that included one reads as stale at the freshness checks of
    `finalise`, `ask` and `report`. `synthesise` re-stamps the counts
    without it.
- **An unrecognised brief or outline.**
  - `conduct` warns about the brief.
  - `conduct` stops with `E_TOPIC_RESEARCH_OUTLINE_NOT_READ` on the outline.
  - `ask` and `report` are refused at a new documents gate.
- **A case-variant stem.** A brief or outline whose stem differs in case
  (for example `Outline.md`), formerly read on macOS, is now absent, with
  no warning.

Also amend the unreleased `consultable` entry (`:746-749`) to name four
gates.

### Success Criteria:

#### Automated Verification:

- [ ] `mise run test:unit:cli --filter 'package(research) | package(research-adapters) | package(research-cli)'` passes
- [ ] `mise run test:unit:tasks` passes
- [ ] `mise run docs:check` passes
- [ ] `mise run test:integration:eval-fixtures --filter test_the_harness_takes_as_findings_what_the_cli_does` passes
- [ ] `mise run public-api:update`, and the diff holds additions only
- [ ] `mise run` exits 0

#### Manual Verification:

- [ ] The snapshot diff was read and holds no removed or changed line.
- [ ] On a copy of the eval sample with `kind` removed from `outline.md`, `conduct` stops with the coded error and no manifest edit, and `ask` is refused at the documents gate.

---

## Phase 9: The Topic View

### Overview

`TopicView::of` composes the rules from Phases 5–8, and adds the summary.

### Changes Required:

#### 1. The summary

**File**: `cli/research/src/topic/view/summary.rs` (new, `pub mod summary;`
in `view.rs`)

**Tests first**:
- `the_summary_counts_a_pair_asked_in_two_rounds_once`
- `the_summary_counts_distinct_round_numbers_and_every_item`

**Green**: `OutlineSummary { round_count, item_count, pair_count,
researched_pair_count }`, with `of(&Outline, &PairStates)`.

#### 2. The view

**File**: `cli/research/src/topic/view.rs` (new, `pub mod view;`)

```rust
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct TopicView {
    pub manifest: ManifestView,
    pub brief: Option<BriefStanding>,
    pub outline: Option<OutlineStanding>,
    pub summary: OutlineSummary,
    pub rounds: Vec<RoundView>,
    pub focus_areas: Vec<FocusAreaView>,
    pub unmatched_findings: Vec<UnmatchedFindingView>,
    pub unrecognised_members: Vec<UnrecognisedMemberView>,
    pub synthesis: Option<DocumentView>,
    pub reports: Vec<DocumentView>,
}

pub struct ManifestView { pub path: String, pub standing: ManifestStanding }
pub struct RoundView { pub number: Option<u32>, pub items: Vec<ItemView> }
pub struct ItemView { pub question: String, pub ticked: bool, pub focus_area: FocusAreaIndex, pub pairs: Vec<PairView> }
pub struct PairView { pub profile: String, pub state: PairState, pub finding_paths: Vec<String> }
pub struct FocusAreaView { pub question: String, pub rounds: Vec<u32>, pub findings: Vec<FindingView> }
pub struct FindingView { pub path: String, pub round: Option<u32>, pub profile: Option<String>, pub unassigned_profile: bool, pub level_notes: Vec<String> }
pub struct UnmatchedFindingView { pub path: String, pub round: Option<u32>, pub question: Option<String>, pub level_notes: Vec<String> }
pub struct UnrecognisedMemberView { pub path: String, pub reason: UnrecognisedReason }
pub struct DocumentView { pub path: String, pub staleness: Option<Staleness> }

impl TopicView {
    #[must_use]
    pub fn of(
        root: &Member,
        recognitions: &Recognitions,
        outline: OutlineText,
        unicode: &dyn UnicodeText,
    ) -> Self { … }
}
```

`of` is a sequence of calls:
1. `ManifestStanding::read`, with the root's path.
2. `RoundDocuments::of(recognitions, outline)`.
3. `FocusAreas::of`, then `FocusAreas::rounds`.
4. `FocusAreas::place` for each recognised finding.
5. `Recognitions::level_notes_of`.
6. `PairStates::of`.
7. `OutlineSummary::of`.
8. `Staleness`, under a trusted manifest only.
9. `reading_order`, and path order.

**File**: `cli/research/src/lib.rs`: extend the crate summary by one
clause, "…and reading a topic-research set as its topic view". Soften the
ports sentence to "implemented by adapters such as `research-adapters`".

**File**: `cli/research/src/topic.rs`: the module doc's derive sentence
gains "which kind each member is, and the set's topic view".

**Tests first.** Each is a criterion at domain level:
- `a_reopened_set_mid_round_reads_as_criterion_one` (1)
- `a_synthesised_set_covering_every_round_marks_nothing` (2)
- `a_reopened_set_marks_the_synthesis_but_not_the_report` and
  `a_set_behind_by_a_round_marks_both` (3)
- `an_openalex_finding_under_a_web_only_item_belongs_and_is_unassigned` and
  `two_web_findings_for_one_question_both_belong` (4)
- `a_finding_with_an_unknown_field_is_recognised_as_any_other` (5)
- `each_profiles_separator_assigns_the_named_profiles` (6)
- `a_profile_the_brief_omits_is_skipped_until_a_finding_answers_it` and
  `a_brief_naming_no_profiles_skips_every_profile_but_web` (7)
- `a_question_asked_in_two_rounds_is_one_focus_area_researched_in_both`
  (8). Its two items have different profiles, and each lists exactly its
  own pairs.
- `a_set_without_an_outline_leaves_every_finding_unmatched` and
  `an_unreadable_outline_is_marked_and_leaves_every_finding_unmatched` (9)
- `an_unrecognised_outline_is_marked_with_its_reason_and_leaves_every_finding_unmatched`
- `an_unrecognised_brief_is_marked_and_lists_only_web`
- `the_nine_unrecognised_members_each_carry_their_reason` (10). An
  upper-case-extension finding, which would answer an outstanding pair,
  leaves the pair outstanding.
- `level_notes_are_listed_in_lineage_order` and
  `a_finding_without_level_notes_lists_none` (11)
- `an_untrusted_manifest_drops_status_and_marks_and_keeps_everything_else`
  (12)
- `the_manifest_view_names_the_root_path`
- `a_trusted_set_without_a_synthesis_has_none`
- `a_finding_with_an_unreadable_round_has_none_and_reads_last`
- `unmatched_findings_and_reports_are_listed_by_path` (supplied in reverse
  order)
- `findings_carry_their_profile_and_unmatched_findings_their_question`

### Success Criteria:

#### Automated Verification:

- [ ] `mise run test:unit:cli --filter 'package(research)'` passes
- [ ] `mise run public-api:update`, and the diff holds additions only
- [ ] `mise run` exits 0

#### Manual Verification:

- [ ] The snapshot diff was read and holds no removed or changed line.
- [ ] `TopicView::of` holds no rule of its own.

---

## Phase 10: Serving the Topic View

### Overview

This phase adds the type-blind registry of context views, the `set.views`
link, and the research topic route.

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

Green:
- `pub fn from_set_declaration(&self, declaration: &SetDeclaration) -> Option<DocTypeKey>`.
- `DeclarationPairedTwice` is checked after `NotASet` and
  `SetDeclaredTwice`.
- `wire_token_round_trips_for_every_built_in_type` gains a second stand-in
  static.
- Run `mise run public-api:update` for `corpus`.

#### 2. The registry

**File**: `cli/visualiser/server/src/context_views.rs` (new,
`pub mod context_views;` in `src/lib.rs`, in alphabetical order)

**Tests first**:
- `a_set_type_with_a_registered_view_links_to_it`
- `a_set_type_without_a_view_links_to_none`
- `a_set_id_is_encoded_as_one_path_segment`
- `links_are_ordered_by_name`

Green:

```rust
pub trait ContextView: Send + Sync {
    fn declaration(&self) -> &'static SetDeclaration;
    fn name(&self) -> &'static str;
    fn href(&self, encoded_set_id: &str) -> String;
    fn routes(&self) -> Router<Arc<AppState>>;
}

#[derive(Debug, Clone, Serialize, PartialEq, Eq)]
pub struct ViewLink {
    pub name: &'static str,
    pub href: String,
}

pub struct ContextViews(Vec<Arc<dyn ContextView>>);

impl ContextViews {
    #[must_use]
    pub fn of(views: Vec<Arc<dyn ContextView>>) -> Self { … }

    #[must_use]
    pub fn links_for(&self, catalogue: &DocTypeCatalogue, kind: DocTypeKey, set_id: &str) -> Vec<ViewLink> { … }

    #[must_use]
    pub fn routes(&self) -> Router<Arc<AppState>> { … }
}

#[must_use]
pub fn path_segment(text: &str) -> String { … }
```

#### 3. The topic view module

**File**: `cli/visualiser/server/src/research_context/topic_view.rs` (new,
`pub mod topic_view;` in `research_context.rs`, beside `unicode_tables`).
It declares `mod reading;` and `mod wire;` (both private). Each of those
declares `#[cfg(test)] mod tests;`.

```rust
const TOPICS: &str = "/api/research/topics";

pub struct ResearchTopicView;

impl ContextView for ResearchTopicView {
    fn declaration(&self) -> &'static SetDeclaration {
        &research_declarations::topic::SET
    }

    fn name(&self) -> &'static str {
        "topic"
    }

    fn href(&self, encoded_set_id: &str) -> String {
        format!("{TOPICS}/{encoded_set_id}")
    }

    fn routes(&self) -> Router<Arc<AppState>> {
        Router::new().route(&format!("{TOPICS}/:set_id"), get(topic_get))
    }
}
```

**File**: `cli/visualiser/server/src/research_context.rs`: add
`pub fn views() -> Vec<Arc<dyn ContextView>>`.

`topic_get` returns `Result<Json<TopicViewResponse>, ApiError>`. It:
1. finds the set type with
   `state.doc_types.from_set_declaration(ResearchTopicView.declaration())`,
   or returns `ApiError::NotFound`;
2. reads the set with `state.indexer.indexed_set(kind, &set_id)`, or
   returns `ApiError::NotFound`;
3. builds `Recognitions::of(&reading::members_of(&set))`;
4. reads the outline:
   - `Absent` when no outline is recognised;
   - otherwise the whole file through `state.file_driver.read`, as `Read`;
   - a failed read is `Unreadable`, logged with `tracing::warn!`;
5. calls `TopicView::of(&reading::member_of(&set.root), &recognitions, outline, &UnicodeTables)`;
6. returns `Json(wire::TopicViewResponse::from(view))`.

**File**: `…/topic_view/reading.rs`, with its tests in `reading/tests.rs`:
- `member_of` maps `frontmatterState`, building the fields through
  `Fields::read`.
- `stored_value(json)` maps:
  - absent to `Absent`, and `null` to `Null`;
  - an `i64` integer to `Integer`;
  - a string to `Text`;
  - another number, or a boolean, to `Scalar`;
  - an array of strings, empty included, to `TextList`;
  - any other array to `Structure(List)`;
  - an object to `Structure(Mapping)`.
- Tests first:
  - `every_stored_value_row_translates_as_its_table_says`, through
    `corpus` and `fv_to_json`, with a row-count guard;
  - one test per frontmatter state.

**File**: `…/topic_view/wire.rs`, with its tests in `wire/tests.rs`:
- **Serialisation.** Serde structs with
  `#[serde(rename_all = "camelCase")]`. The top level is
  `TopicViewResponse`. Every `Option` serialises as `null`.
- **Tags.** Every tag is read through a domain `name()`.
- **Tests.** Each uses whole-object `json!` equality. They cover:
  - the six reasons;
  - each stale cause, fault, pair state and standing;
  - both standings of the brief and of the outline;
  - an untrusted manifest;
  - a trusted fresh document;
  - a top-level misplaced member;
  - a leading group;
  - an absent synthesis, brief and outline;
  - an unmatched finding.

#### 4. Wiring

- **`server.rs`:** `AppState` gains `pub context_views: Arc<ContextViews>`,
  built from `crate::research_context::views()`.
- **`api/mod.rs`:** `mount(state)` merges `state.context_views.routes()`.
- **`api/sets.rs`:** `SetSummary` gains `views: Vec<ViewLink>`.
- **`Cargo.toml`:** add `research-declarations`.

#### 5. Integration tests

**File**: `cli/visualiser/server/tests/common/mod.rs`. The set helpers
move here as `pub fn`s, each with `#[allow(dead_code)]`.

**File**: `cli/visualiser/server/tests/api_sets.rs`. Extend the expected
set object with the topic `views`, and add `"views": []` for an inventory
set. These are red until the change lands.

**File**: `cli/visualiser/server/tests/api_topic_view.rs` (new). Tests
first:
- `the_set_response_links_a_topic_research_set_to_its_topic_view`: the set
  directory is `odd name %41`, and the test follows the href.
- `a_reopened_set_mid_round_serves_criterion_one`: the golden contract.
- `an_untrusted_manifest_with_an_unreadable_outline_serves_its_nulls`: the
  second golden contract. The outline is made unreadable by removing
  `outline.md` after the index snapshot is built, without rescanning. The
  read is then `NotFound` on every platform. The test asserts
  `"readable": false` beside empty rounds.
- `an_untrusted_manifest_serves_an_untrusted_standing_and_null_staleness`
  (12)
- `the_nine_unrecognised_members_are_served_with_their_reasons` (10, all
  six reasons).
  - Each case comes from a single file, and no two planted paths differ
    only by case: the well-placed report is `reports/scope.md` and the
    misnamed one is `reports/cost.MD`.
  - The test first asserts that the set's members equal the planted
    paths.
- `an_outline_with_an_upper_case_extension_is_served_unrecognised`
- `an_outline_whose_stem_differs_in_case_is_served_absent`
- `no_member_body_appears_in_the_topic_view` (13)
- `the_topic_view_places_findings_as_the_comparison_table_says` (14, with
  a row-count guard)
- `a_change_on_disk_shows_in_the_next_request` (via `rescan_with_diff`)
- `an_unknown_topic_is_not_found` and
  `a_catalogue_without_topic_research_finds_no_topic`. The latter builds a
  catalogue of design inventories only, through a new
  `common::catalogue_of(types, sets)`, to which `catalogue_with`
  delegates. It asserts the JSON 404 body.
- `every_built_in_set_page_type_has_a_view`: at least one type, topic
  research among them. On failure it names the type and where to register
  the view.

**File**: `cli/visualiser/server/tests/research_context_holds_no_rules.rs`
(new):
- It reads every non-`tests.rs` file under `src/research_context/`, and
  asserts that `topic_view.rs`, `reading.rs` and `wire.rs` were among them.
- None of those files may contain the following. The text and the codes
  are matched as quoted string literals, and the constants as whole
  identifiers:
  - the layout's text: `"## Round"`, `"profiles:"`, `"findings/"`,
    `"reports/"`, `"level-note"`, `"manifest.md"`, `"brief.md"`,
    `"outline.md"`, `".md"`, `"synthesis.md"`;
  - any reason, standing, fault, cause or pair-state code;
  - the constants `OUTLINE`, `FINDINGS`, `REPORTS`, `LEVELS_SUFFIX`,
    `MANIFEST`, `BRIEF` and `SYNTHESIS`.
- A self-check passes every forbidden token through the matcher. A
  negative check passes identifiers such as `unrecognised_members` and
  `researched_pair_count` without flagging them.

#### 6. The frontend contract

- **`types.ts`:** add `views: ViewLink[]` and
  `export interface ViewLink { name: string; href: string }`.
- **`server-contract.test.ts`:** assert `setSummaryKeys`, `viewLinkKeys`,
  and `assetSet.set.views` equal to `[]`.
- **`server-contract.json`:** regenerate it with
  `ACCELERATOR_REFRESH_FRONTEND_CONTRACT=1 mise run test:integration:visualiser --filter the_frontend_contract_fixture_matches_what_the_server_serves`.

#### 7. The CHANGELOG

**File**: `CHANGELOG.md`: under `[Unreleased]` → `### Added`, add
`GET /api/research/topics/{setId}` and `set.views`.

### Success Criteria:

#### Automated Verification:

- [ ] `mise run test:unit:cli --filter 'package(corpus)'` and `mise run public-api:check` pass
- [ ] `mise run test:unit:visualiser` and `mise run test:integration:visualiser` pass
- [ ] `mise run test:unit:cli --filter 'package(corpus-adapters) & binary(doc_type_declarations_are_single_source)'` passes
- [ ] `mise run test:unit:frontend`, `mise run server:check` and `mise run frontend:check` pass
- [ ] `mise run` exits 0

#### Manual Verification:

- [ ] Against the eval sample, follow `set.views[0].href` and check:
  - ten findings under their focus areas;
  - the level notes `1.md` and `2-1.md`, in that order;
  - a trusted `synthesised` manifest;
  - no stale document.
- [ ] A design inventory's set response has `"views": []`.
- [ ] After editing a finding's `question`, the finding moves to the unmatched findings.
- [ ] The spec's example matches the golden response.
- [ ] ADR-0081 is accepted.

---

## Testing Strategy

### Unit Tests:

- **`unicode-text`:** folding and the hidden classes.
- **`research`:** each rule in its own module, with the spelling of its
  names, and each criterion through `TopicView::of`. Further tests cover:
  - the planner and the focus areas, against the comparison table;
  - recognition against the path builders and the shape;
  - the exact `.md` rule.
- **`research-adapters` and the visualiser:** one stored-value table for
  both translators.
- **`research-adapters` and `research-cli`:**
  - `conduct` warns about the brief, stops on the outline, and skips
    wrong-case extensions on findings, level notes and reports;
  - the documents gate, with its whole verdict;
  - the wording, by document and reason.
- **`corpus`:** the declaration lookup, and the refusal of a declaration
  paired twice.
- **Visualiser:** the delegate, the registry and both translations.
- **`tasks`:** the skill's structure, and the eval harness with its gate,
  formats and pinned sessions.

### Integration Tests:

- **HTTP:**
  - the link;
  - two golden contracts;
  - criteria 10, 12, 13 and 14;
  - case variants of the outline;
  - live re-derivation;
  - the 404s;
  - built-in set pages.
- **Source scans:** the naming boundary, the fence and the absence of
  rules, each with a vacuity guard and a self-check.
- **The frontend contract fixture.**

### Manual Testing Steps:

1. Run the dev server over a project holding the eval sample.
2. Follow `set.views[0].href` from the set response.
3. Break the manifest's frontmatter. Expect an untrusted standing and null
   staleness.
4. Move a finding into `reports/`. Expect it to show as `misplaced`.
5. Remove `kind` from `outline.md`. Expect:
   - the view shows the outline as `unrecognised`;
   - `conduct` stops with the coded error;
   - `ask` is refused at the documents gate.

## Performance Considerations

A request reads the index snapshot and one file. The derivation is linear
in the number of members. `conduct` reads at most two top-level files, as
it does today.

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
    case, such as `Outline.md`, was read on macOS before. It is now absent,
    with no warning.
- **No effect on skill-written sets.** The skill's templates always write
  exact lower-case names with `kind`.
- **The CHANGELOG** records these changes under `### Breaking`.

## References

- Work items: `meta/work/PP-1002-derived-set-response-for-topic-research.md`, `meta/work/PP-1001-topic-research-set-page.md`
- Research: `meta/research/codebase/2026-12-12-PP-1002-derived-set-response-for-topic-research.md`
- Spec: `meta/specs/2026-11-24-set-member-api.md`
- ADR-0077, ADR-0078, ADR-0080: `meta/decisions/`
- Approved export: `meta/prototypes/2026-12-10-224350-claude-design-prototype/prototype-full/src/`
- Planner, consultation and CLI: `cli/research/src/topic/plan.rs`, `consultation.rs`; `cli/research-cli/src/topic_command.rs`, `consultable_command.rs`, `plan_wording.rs`
- Readers: `cli/research-adapters/src/topic.rs`
- Eval harness: `tasks/eval/ask_and_report/`
- Review: `meta/reviews/plans/2026-12-12-PP-1002-topic-view-for-topic-research-sets-review-1.md`

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.
