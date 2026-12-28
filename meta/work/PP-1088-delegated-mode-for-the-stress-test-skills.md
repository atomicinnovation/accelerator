---
type: "work-item"
id: "PP-1088"
external_id: "PP-1088"
aliases: ["draft-answ8g"]
title: "Delegated Mode for the Stress-Test Skills"
date: "2026-12-28T18:09:17+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "story"
priority: "medium"
tags: []
last_updated: "2026-12-28T18:09:17+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1088: Delegated Mode for the Stress-Test Skills

**Kind**: Story
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

Let `stress-test-work-item` and `stress-test-plan` run without a user present:
answer from evidence the classes of question a delegation policy allows, write
the rest to a questions file and stop, then continue in a later run from an
answers file.

## Context

Both skills grill the user one question at a time through `AskUserQuestion`.
A coordinator running them in a subagent cannot answer those prompts, so today
it either blocks or the brief tells the agent to "decide automatically", which
loses the record of what was decided and why.

## Requirements

- Both `skills/work/stress-test-work-item/SKILL.md` and
  `skills/planning/stress-test-plan/SKILL.md` accept a delegation policy naming
  which classes of question the agent may answer from evidence (for example,
  codebase facts, existing conventions) and which it must escalate.
- In delegated mode the skill never calls `AskUserQuestion`; questions outside
  the policy are written to a questions file at a predictable path and the run
  stops.
- A later run given the answers file reads it and continues from where the
  first run stopped.
- Every answer the agent gave from evidence is recorded in the work item's or
  plan's assumptions, with the evidence it relied on.

## Acceptance Criteria

- [ ] Given a delegation policy that allows codebase-fact questions, when the
      skill meets such a question, then it answers it without prompting and
      records the answer and its evidence as an assumption in the target
      document.
- [ ] Given a question outside the policy, when the skill runs delegated, then
      no `AskUserQuestion` call is made, the question is written to the
      questions file, and the run stops reporting that the user is needed.
- [ ] Given a questions file and a matching answers file, when the skill is run
      again, then it applies each answer, does not re-ask answered questions,
      and continues the stress test.
- [ ] Given no delegation policy, when the skill runs, then it behaves exactly
      as it does today.

## Open Questions

- What are the named classes of question, and are they shared with the review
  skills' escalation classes and the decision-involvement setting?
- Where do the questions and answers files live: beside the target document,
  or under the tmp directory?

## Dependencies

- Blocked by: none
- Blocks: none

## Assumptions

- The questions/answers files are transient working files, not new corpus
  document types.

## Technical Notes

- Both skills currently present a two-option `AskUserQuestion` per question
  (`stress-test-plan` step at line ~166, `stress-test-work-item` at ~158).

## Drafting Notes

- Treated the policy as a per-run input; it may end up subsumed by the
  decision-involvement setting.
- Extracted from source documents without interactive enrichment.
  Acceptance criteria, dependencies, and kind may need refinement before
  promoting from `draft` to `ready`.

## References

- Source: `~/.local/share/accelerator/coordinator/skill-design/core-skill-improvements.md` (item 2)
