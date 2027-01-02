---
type: "work-item"
id: "PP-1089"
external_id: "PP-1089"
aliases: ["draft-dhpar9"]
title: "Autonomous Mode for the Review Skills"
date: "2026-12-28T18:09:17+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "story"
priority: "medium"
relates_to: ["work-item:PP-1088", "work-item:PP-1092"]
tags: []
last_updated: "2026-12-28T18:09:17+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1089: Autonomous Mode for the Review Skills

**Kind**: Story
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

Let `review-work-item` and `review-plan` fix their findings automatically and
iterate until a stated verdict threshold (COMMENT or APPROVE) is reached,
escalating only stated classes of finding and never presenting discrete-option
prompts.

## Context

Both skills review through lenses, produce a verdict (REVISE, COMMENT or
APPROVE) and then walk the user through findings with option prompts. A
coordinator running them in a subagent needs the fix-and-re-review loop to run
on its own and stop at a known verdict.

## Requirements

- `skills/work/review-work-item/SKILL.md` and
  `skills/planning/review-plan/SKILL.md` accept an autonomous mode with a target
  verdict (COMMENT or APPROVE) and a set of finding classes to escalate.
- In autonomous mode the skill applies fixes for non-escalated findings,
  re-runs the review, and repeats until the verdict meets the threshold, no
  further progress is made, or a maximum number of iterations is reached.
- No progress means an iteration that does not reduce the number of
  non-escalated findings at or above the revise severity; escalated findings
  that alone keep the verdict below the threshold also end the loop.
- Escalated findings are not fixed; they are reported for the user.
- No discrete-option (`AskUserQuestion`) prompts are shown in autonomous mode.
- The iteration count and per-iteration verdicts are recorded in the review
  artefact.

## Acceptance Criteria

- [ ] Given a target verdict of COMMENT, when the first review returns
      REVISE with only non-escalated findings, then the skill applies
      fixes and re-reviews until the verdict is COMMENT or APPROVE.
- [ ] Given a finding in an escalated class, when the skill iterates, then that
      finding is left unfixed and listed as needing the user.
- [ ] Given an iteration that does not reduce the non-escalated findings at or
      above the revise severity, when the skill detects no progress, then it
      stops and reports the threshold as unmet rather than looping.
- [ ] Given the maximum number of iterations is reached, when the threshold is
      still unmet, then the skill stops and reports it as unmet.
- [ ] Given autonomous mode, when the skill runs end to end, then it makes no
      `AskUserQuestion` call.
- [ ] Given no autonomous mode, when the skill runs, then it behaves as it does
      today.

## Open Questions

- What is the maximum iteration count, and is it configurable?
- What are the escalation classes (for example scope changes, requirement
  changes, contradictions with an ADR), and are they shared with PP-1088's
  delegation policy and PP-1092's involvement levels?

## Dependencies

- Blocked by: none
- Blocks: none

## Assumptions

- Fixes are applied to the document under review only (the work item or the
  plan), never to code.

## Technical Notes

- The verdict thresholds already exist in both skills' verdict sections
  (`review-work-item` around line 285, `review-plan` around line 339).
- `/review-plan` never marks a plan `ready`, so a reviewed plan still says
  `draft`. `create-plan` writes `draft` and `validate-plan` writes `done`; no
  skill writes the `ready` that `templates/plan.md` lists. Nothing depends on
  it, but it misleads a reader. Settle it when this item changes `/review-plan`.

## Drafting Notes

- Added a no-progress stop, which the source does not state, to keep an
  unattended loop bounded.
- Extracted from source documents without interactive enrichment.
  Acceptance criteria, dependencies, and kind may need refinement before
  promoting from `draft` to `ready`.

## References

- Source: `~/.local/share/accelerator/coordinator/skill-design/core-skill-improvements.md` (item 3)
