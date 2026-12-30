---
type: "work-item"
id: "PP-1131"
external_id: "PP-1131"
aliases: ["draft-rxk6wy"]
title: "Follow the Project's Template Where Skills Expect Acceptance Criteria"
date: "2026-12-30T15:40:30+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "story"
priority: "low"
relates_to: ["work-item:PP-1130", "work-item:PP-1109"]
tags: ["skills", "work-management"]
last_updated: "2026-12-30T15:40:30+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1131: Follow the Project's Template Where Skills Expect Acceptance Criteria

**Kind**: Story
**Status**: Draft
**Priority**: Low
**Author**: Toby Clemson

## Summary

As a user whose project has its own work-item template, I want the skills that
create, extract and review work items to follow that template, so that they do
not ask for acceptance criteria, or report them missing, when the template has
no such section.

**Deferred.** 2026-12-30 (UTC): the user decided to create this follow-up of
PP-1115 and defer it. It stays a draft, not yet reviewed, until it is picked up.

## Context

PP-1115 makes the `accelerator work` commands, `/update-work-item` and
`/stress-test-work-item` work with any section that has check boxes. The owner's
reason, on 2026-12-30: "since work items use templates, we can't assume there
will always be acceptance criteria." Its plan lists every place that relies on
the section. These are the ones left for this item:

| Place | File | What it expects |
|---|---|---|
| `/create-work-item` | `skills/work/create-work-item/SKILL.md`, Step 3 and Quality Guidelines | Always drafts acceptance criteria. Step 4 forbids sections the template lacks, so they then have no place |
| `/extract-work-items` | `skills/work/extract-work-items/SKILL.md`, enrichment steps 3 and 4 and the guidelines | Always proposes acceptance criteria, with the same rule against further sections |
| Completeness review lens | `skills/review/lenses/completeness-lens/SKILL.md`, Core Responsibilities 1 and Key Evaluation Questions | Checks that the section exists and asks for at least two criteria, so it reports a fault without it |
| Output format of the work-item review | `skills/review/output-formats/work-item-review-output-format/SKILL.md`, the example finding | Shows the missing section as a critical fault |

The other places in that table are not part of this item:

| Place | File | Why not |
|---|---|---|
| `/refine-work-item`, decompose and sharpen | `skills/work/refine-work-item/SKILL.md` | PP-1130 covers them |
| `/advance-work-item`, steps W2 and W11 | `.claude/skills/advance-work-item/reference/steps.md` | PP-1109 changes them |
| The clarity, dependency, scope and testability lenses | `skills/review/lenses/*-lens/SKILL.md` | They name the section as an example; nothing fails |
| `/conduct-spike` | `skills/research/conduct-spike/SKILL.md` | The same |
| Two pages of the documentation site | `docs-site/src/content/docs/case-study.md` and `docs-site/src/content/docs/guides/plan-a-feature.mdx` | The same |

## Requirements

- `/create-work-item` and `/extract-work-items` take the sections to draft from
  the project's template. They propose acceptance criteria when the template has
  that section.
- When the template has another section that states what must be true of the
  finished work, they draft its content to the same standard: specific and
  testable.
- When the template has no such section, they say so once and do not add one.
- The completeness lens compares a work item with the project's template. It
  reports a section as missing only when the template has it, or when the item's
  kind needs that content and no section holds it.
- The lens still reports a work item that does not say, in any section, what
  "done" means, and it does not ask for a section by a fixed name.
- The example finding in the output format agrees with the lens.
- With the plugin's own template, the results of all four stay as they are.
- The affected skill and lens evals are re-run and recorded.

## Acceptance Criteria

- [ ] Given a template without an Acceptance Criteria section, when
  `/create-work-item` drafts an item, then the draft has only the template's
  sections, and the skill says that the template has no place for criteria.
- [ ] Given that template, when `/extract-work-items` enriches a candidate, then
  the same holds.
- [ ] Given a template whose section `## Definition of Done` has check boxes,
  when either skill drafts an item, then that section holds specific, testable
  items.
- [ ] Given a work item that follows a template without an Acceptance Criteria
  section and states elsewhere what "done" means, when the completeness lens
  reviews it, then no finding asks for that section.
- [ ] Given a work item that says nowhere what "done" means, when the lens
  reviews it, then it reports that, whatever the template.
- [ ] Given the plugin's own template and a work item without its Acceptance
  Criteria section, when the lens reviews it, then it still reports the section
  as missing.
- [ ] Given the review's output format, when its example is read, then it does
  not present a fixed section name as required of every work item.
- [ ] Given the existing evals of the two skills and the lens, when they are
  re-run, then they pass, and `benchmark.json` records the runs.

## Open Questions

- How does the completeness lens learn the project's template? The review skill
  could pass it, or the lens could read it. This can be settled in planning.

## Dependencies

- Blocked by: none. PP-1115 sets the wording for sections and checklists, so
  this is best done after it
- Blocks: none

## Assumptions

- A project may have a template with no statement of "done" at all. The lens
  still reports that, because a reader cannot tell when the work is finished.

## Technical Notes

- `/create-work-item` and `/extract-work-items` already load the project's
  template through `accelerator config template work-item`.
- The reference pages of the documentation site repeat the text of these skills
  and lenses, so they change with it.

## Drafting Notes

- The priority is low because nothing stops: the result reads wrongly, or a
  review gives a finding that does not apply.
- PP-1115 is named in the text only. Its file is not on `main` yet, so a
  frontmatter link would point to nothing.

## References

- Follow-up of: PP-1115, its plan's table under "The rule for done"
- Related: PP-1130, the companion follow-up for `/refine-work-item`
- Related: PP-1109, which changes `/advance-work-item`
