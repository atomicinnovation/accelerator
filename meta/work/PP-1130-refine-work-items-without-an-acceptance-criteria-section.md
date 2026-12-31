---
type: "work-item"
id: "PP-1130"
external_id: "PP-1130"
aliases: ["draft-cm9d5j"]
title: "Refine Work Items Without an Acceptance Criteria Section"
date: "2026-12-30T15:40:05+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "bug"
priority: "medium"
tags: ["skills", "work-management"]
last_updated: "2026-12-30T15:40:05+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1130: Refine Work Items Without an Acceptance Criteria Section

**Kind**: Bug
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

`/refine-work-item` depends on a section named `## Acceptance Criteria`. When a
work item has none, decompose writes the child items and then stops without
listing them in the parent, and sharpen has nothing to work on. A project sets
its own work-item template, so the section may not exist. The same area holds an
older fault: a bare ID can be written into a link field, and our own frontmatter
check then refuses the file.

**Deferred.** 2026-12-30 (UTC): the user decided to create this follow-up of
PP-1115 and defer it. It stays a draft, not yet reviewed, until it is picked up.

## Context

PP-1115 makes the `accelerator work` commands, `/update-work-item` and
`/stress-test-work-item` work with any section that has check boxes, whatever
its heading. The owner's reason, on 2026-12-30: "since work items use templates,
we can't assume there will always be acceptance criteria." PP-1115 leaves
`/refine-work-item` out, and its plan lists the two steps below as follow-ups.

### The missing section

| Step | File | What it expects |
|---|---|---|
| Decompose, step 3 of "On approval" | `skills/work/refine-work-item/SKILL.md`, 4a | Finds the end of the Requirements by the text `## Acceptance Criteria`. Unless that text is found exactly once, it leaves the parent unchanged, after the children are written |
| Decompose, append to existing `### Child work items` | the same | Uses the same text to find the end of the list |
| Decompose, child body | the same | Always writes Acceptance Criteria into each child |
| Sharpen | `skills/work/refine-work-item/SKILL.md`, 4c | Reads and edits only the Acceptance Criteria section |
| Description, menu and guidelines | the same | Speak of acceptance criteria only |

### The bare ID in a link field

A link field holds references such as `work-item:PP-7`. Three places write or
ask for the ID alone:

| Place | File | What happens |
|---|---|---|
| `accelerator work update` with `--append blocks=7` | `cli/work/src/update.rs`, `cli/work-cli/src/update.rs` | Writes `blocks: ["7"]` and exits 0. `--set parent=7` does the same for `parent` |
| `/update-work-item` with `add blocks 7` | `skills/work/update-work-item/SKILL.md`, 3.2 | Passes the value on as typed, for `blocks`, `blocked_by`, `derived_from` and `relates_to` |
| `/refine-work-item`, "Canonicalise parent field" | `skills/work/refine-work-item/SKILL.md`, Important Guidelines | Asks for `"0001"`, while "Populate frontmatter" in 4a of the same file asks for `"work-item:0001"` |

## Requirements

### Reproduction: the missing section

1. Take a work item with a Requirements section and no `## Acceptance Criteria`
   heading.
2. Run `/refine-work-item` on it, choose decompose, and approve the children.

- **Actual**: the skill's text has it write the children, then stop with "Could
  not locate a unique '## Acceptance Criteria' anchor". The parent does not list
  them.
- **Expected**: the parent's Requirements section ends with
  `### Child work items` and one line for each child, whatever section follows.

Choosing sharpen on the same item finds no section to read. The expected result
is that sharpen works on the item's checklists, or says that it has none.

### Reproduction: the bare ID

1. Run `accelerator work update <path> --append blocks=7`. It exits 0.
2. Run `accelerator corpus frontmatter validate --file <path>`.

- **Actual**: the check exits 1 with `BAD-LINKAGE-SHAPE — blocks: '7' is not a
  well-formed "doc-type:id" reference`.
- **Expected**: no command or skill of ours writes a link value that the check
  refuses.

### What to change

- Decompose finds the end of the Requirements section by the section itself: the
  next heading of its level or above, or the end of the file. It checks that it
  can update the parent before it writes any child.
- A child's body follows the project's template. It gets acceptance criteria
  only when the template has that section.
- Sharpen works on the work item's checklists, found with the listing that
  PP-1115 adds. It keeps every checklist item it does not reword byte for byte.
- A work-item ID given for `blocks`, `blocked_by`, `relates_to` or `parent` is
  written as `work-item:` followed by the canonical ID. A value that already
  has a document type is kept. A bare ID for `derived_from`, which can point to
  other document types, is refused with the form it needs.
- The "Canonicalise parent field" guideline agrees with 4a.
- The affected skill evals are re-run and recorded.

### Out of scope

- The `parent` rule of `/update-work-item`, which PP-1115 corrects.
- The other skills and lenses that expect acceptance criteria. PP-1131, a
  companion follow-up of PP-1115, covers them.
- Repairing link values already written in existing files.

## Acceptance Criteria

- [ ] Given a work item with Requirements and no `## Acceptance Criteria`
  heading, when decompose is approved, then its Requirements section ends with
  `### Child work items` and a line for each child, and the rest of the file is
  unchanged. The same holds when Requirements is the last section.
- [ ] Given that work item with a `### Child work items` list already, when
  decompose adds children, then their lines follow the last one in that list.
- [ ] Given a parent that cannot be updated, such as one without a Requirements
  section, when decompose is chosen, then the skill says so before it writes any
  child.
- [ ] Given a template without an Acceptance Criteria section, when decompose
  writes a child, then the child has only the template's sections.
- [ ] Given a work item whose only checklist is under another heading and holds
  one vague item, when sharpen runs, then it proposes a measurable rewrite of
  that item and changes nothing else. Given a work item without a checklist,
  then it says there is nothing to sharpen and makes no edit.
- [ ] Given `accelerator work update <path>` with a bare ID appended to
  `blocks`, `blocked_by` or `relates_to`, or set as `parent`, when it returns,
  then the file holds `work-item:<canonical ID>` and passes
  `accelerator corpus frontmatter validate`.
- [ ] Given a bare ID appended to `derived_from`, when the command returns, then
  it exits non-zero, names the form it needs, and the file is unchanged.
- [ ] Given `/update-work-item <ref> add blocks 7`, when the eval runs, then the
  preview and the written file show the `work-item:` form.
- [ ] Given `skills/work/refine-work-item/SKILL.md`, when it is read, then every
  instruction for `parent` asks for the `work-item:` form.

## Open Questions

None that block the work.

## Dependencies

- Blocked by: PP-1115, whose listing of checklists sharpen uses
- Blocks: none

## Assumptions

- The two faults stay in one item because both change `/refine-work-item`, and
  each change of that skill needs its evals run again.

## Technical Notes

- PP-1115's listing gives each checklist with its section and items. It does not
  exist on `main` yet.
- `add blocks 7` is a request to `/update-work-item`. The command's own form is
  `--append blocks=7`.
- Reproduced on 2026-12-30 with the released CLI 1.24.0-pre.139, in a scratch
  project. The decompose and sharpen faults were found by reading the skill.

## Drafting Notes

- Correcting the ID in the command, as well as in the skill, is a drafting
  choice: it protects every caller.
- Refusing a bare ID for `derived_from` is a drafting choice too, because the
  command cannot tell which document type is meant.
- PP-1115 is named in the text only. Its file is not on `main` yet, so a
  frontmatter link would point to nothing.

## References

- Follow-up of: PP-1115, its plan's table under "The rule for done"
