---
type: "work-item"
id: "PP-1086"
external_id: "PP-1086"
aliases: ["draft-0gxap0"]
title: "Journal Document Type, Starting With the Decision Journal"
date: "2026-12-28T18:11:42+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "story"
priority: "medium"
relates_to: ["work-item:PP-1092", "work-item:PP-1090", "work-item:PP-1088", "work-item:PP-1089"]
tags: []
last_updated: "2026-12-28T18:11:42+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1086: Journal Document Type, Starting With the Decision Journal

**Kind**: Story
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

As a user running a long orchestration or programme of work, I want a
formal **journal** document type, starting with a **decision journal**, so
that every decision taken during the run — by me or by the coordinator — is
recorded in one dated, append-only place I can audit later.

A journal lives in `meta/journals/` and carries a `kind` in its
frontmatter; `decision` is the first kind.

## Context

Long-running orchestration delegates many skill runs, and decisions are
taken along the way: which option a stress-test took, why a review was
accepted, when the user was or was not consulted. Today those decisions are
scattered across work items, plan decision logs, PR descriptions and
conversation, or lost when the context is compacted.

Neither existing type fits:

- **ADRs** (`meta/decisions/`) record a single architectural decision with
  its own lifecycle (proposed, accepted, superseded) and are immutable once
  accepted. A decision journal is a running, chronological record of many
  small operational decisions, most of which are not architectural.
- **Notes** (`meta/notes/`) are short-form, free-standing observations.
  Recording decisions as notes blurs what notes mean and loses the value of
  a single structured, ordered record.

The other orchestration follow-ups need such a record:
PP-1092 requires that decisions a skill takes itself are recorded, and
PP-1090 requires that a delegated run's result block names the files
its output was written to.

## Requirements

- Add a `journals` path key with default `meta/journals`, alongside the
  other document path keys, resolvable through `accelerator config` and the
  paths skill.
- Add a `journal` document type to the CLI corpus, so journals are
  discovered, typed and indexed like the other document types.
- Add a template under `templates/` (`templates/journal.md`) in the same
  shape as the other document templates, with a configurable
  `templates.journal` key.
- Define the journal frontmatter schema: the common identity fields
  (`type: "journal"`, `id`, `title`, `date`, `author`, `producer`, `status`,
  `last_updated`, `last_updated_by`, `schema_version`), a required `kind`
  drawn from a vocabulary whose first member is `decision`, and the typed
  linkage slots (`parent`, `relates_to`) so a journal can point at the
  orchestration run, programme, work items or plans it belongs to.
- Define the decision journal's entry shape. Each entry carries:
  - the date and time it was recorded;
  - the decision taken;
  - the options considered;
  - who decided — `user`, `coordinator`, or `skill:<name>` for a decision a
    delegated skill took itself;
  - the reason.
- A decision journal is append-only: entries are added at the end and
  existing entries are never edited or removed.
- Wire the type into frontmatter validation, so
  `accelerator corpus frontmatter validate` accepts a well-formed journal
  and rejects one with a missing or unknown `kind`.
- Document the type: what a journal is, how it differs from ADRs and notes,
  where it lives and how a decision entry is written.

## Acceptance Criteria

- [ ] Given no configuration, when `accelerator config` resolves paths,
      then `journals` resolves to `meta/journals`.
- [ ] Given `paths.journals` is set, when paths are resolved, then the
      configured directory is used.
- [ ] Given a document in the journals directory with `type: "journal"`
      and `kind: "decision"`, when the corpus is scanned, then it is
      recognised as a journal of kind `decision`.
- [ ] Given a journal written from `templates/journal.md` with every field
      filled, when `accelerator corpus frontmatter validate` runs on it,
      then it exits 0.
- [ ] Given a journal with no `kind`, or with a `kind` outside the
      vocabulary, when it is validated, then validation exits non-zero and
      names the `kind` field.
- [ ] Given a decision journal, when an entry is added, then it carries a
      date and time, the decision, the options considered, who decided
      (`user`, `coordinator` or `skill:<name>`) and the reason, and it
      appears after every earlier entry.
- [ ] Given the documentation, when a reader looks up where to record a
      run's decisions, then it names the decision journal and states when
      to use an ADR or a note instead.

## Open Questions

- Is a skill to create or append to a journal (for example
  `/accelerator:journal` or `create-journal` plus an append verb) part of
  this item, or a follow-up? Coordinators can append by hand at first, but
  a CLI verb would make "append-only" enforceable.
- Should append-only be enforced (by a CLI append command or a validation
  rule over history), or is it a documented convention?
- What is a journal's `status` vocabulary — for example `open` and
  `closed` when the run it records ends?
- Is there one journal per orchestration run, per programme, or per work
  item, and how is its `id` and filename formed?
- Should the visualiser show journals, and the sync skills ignore them?

## Dependencies

- Blocked by: none.
- Blocks: none hard. PP-1092, PP-1090, PP-1088 and PP-1089 would use
  the decision journal as the place decisions are recorded and named.

## Assumptions

- A journal is a new top-level document type, not a `kind` of note or ADR;
  if it were folded into notes, the schema and directory work here would
  not be needed.
- `kind` is required, and `decision` is its only value for now; other
  kinds (for example a run log) come later.
- Entries live in the body of one journal document, not as one file per
  entry.

## Technical Notes

Places to change, following how notes, ADRs and work items are defined:

- `cli/corpus/src/doc_type.rs` — the `DocTypeKey` enum (`Notes`,
  `Decisions`, ...) with its path key, linkage type name and display name;
  add `Journals` / `"journals"` / `"journal"`.
- `cli/config/src/catalogue.rs` — the linkage-type to path-key table
  (`("note", "notes")`, `("adr", "decisions")`) and `TEMPLATE_KEYS`
  (`"templates.note"`); add `("journal", "journals")` and
  `"templates.journal"`.
- `cli/launcher/src/config_command/core/init.rs` — the directories `init`
  creates and their defaults (`("notes", "meta/notes")`); add
  `("journals", "meta/journals")`.
- `cli/corpus/src/frontmatter_validation/schema.rs` — one `SchemaRow` per
  `(type, kind)`; the `note` row and the `topic-research` rows keyed by
  `kind` (`manifest`, `brief`, ...) are the models. The work-item row
  carries `kind` as a required extra instead.
- `cli/corpus/src/frontmatter_validation/template_shape.rs` — the list of
  template-backed types that includes `"note"`.
- `cli/corpus/src/linkage.rs` — the allowed typed-linkage edges (for
  example `("work-item", "source", "note")`), if work items may link to
  journals.
- `cli/corpus-adapters/src/doc_type.rs` — the adapter side of the doc
  type table.
- `templates/note.md` and `templates/adr.md` — the template shape to
  follow for `templates/journal.md`.
- `skills/config/paths/SKILL.md` — the documented path keys.
- `skills/notes/create-note/` and `skills/decisions/create-adr/` — models
  for a journal skill, if one is in scope.
- `cli/visualiser/server/src/indexer.rs` and `clusters.rs` — doc-type
  indexing, if journals are to appear in the visualiser.
- `docs-site/src/content/docs/guides/capture-a-decision.mdx` — the guide
  that should point to the decision journal alongside ADRs.
- Adding a path key may need a migration under `cli/migrate/` if existing
  repositories must gain the directory.

## Drafting Notes

- Treated the orchestration coordinator and the user as the two deciders,
  as the item brief names them; no other actors.
- Kept the skill to create or append to a journal as an open question
  rather than a requirement, since the brief marks it "possibly".
- Chose `templates.journal` and `templates/journal.md` as the names, after
  `templates.note` and `templates/note.md`.
- Linked the item to PP-1092, PP-1090, PP-1088 and PP-1089 as
  `relates_to`, not as blockers: each can be done without the journal, but
  would record into it.
- Searched `meta/work` for an existing item on journals or decision logs;
  none covers this (mentions of "journal" are academic journals, and
  "decision log" refers to plans' own sections).

## References

- Related: PP-1092 (decision-involvement setting), PP-1090
  (short result block for delegated runs), PP-1088 (delegated mode for
  the stress-test skills), PP-1089 (autonomous mode for the review
  skills)
- Models: `templates/note.md`, `templates/adr.md`,
  `cli/corpus/src/frontmatter_validation/schema.rs`
