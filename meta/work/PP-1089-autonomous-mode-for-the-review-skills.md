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

Both skills review through lenses, produce a verdict (REQUEST_CHANGES, COMMENT
or APPROVE) and then walk the user through findings with option prompts. A
coordinator running them in a subagent needs the fix-and-re-review loop to run
on its own and stop at a known verdict.

## Requirements

- `skills/work/review-work-item/SKILL.md` and
  `skills/planning/review-plan/SKILL.md` accept an autonomous mode with a target
  verdict (COMMENT or APPROVE) and a set of finding classes to escalate.
- In autonomous mode the skill applies fixes for non-escalated findings,
  re-runs the review, and repeats until the verdict meets the threshold or no
  further progress is made.
- Escalated findings are not fixed; they are reported for the user.
- No discrete-option (`AskUserQuestion`) prompts are shown in autonomous mode.
- The iteration count and per-iteration verdicts are recorded in the review
  artefact.

## Acceptance Criteria

- [ ] Given a target verdict of COMMENT, when the first review returns
      REQUEST_CHANGES with only non-escalated findings, then the skill applies
      fixes and re-reviews until the verdict is COMMENT or APPROVE.
- [ ] Given a finding in an escalated class, when the skill iterates, then that
      finding is left unfixed and listed as needing the user.
- [ ] Given an iteration that leaves the verdict and findings unchanged, when
      the skill detects no progress, then it stops and reports the threshold as
      unmet rather than looping.
- [ ] Given autonomous mode, when the skill runs end to end, then it makes no
      `AskUserQuestion` call.
- [ ] Given no autonomous mode, when the skill runs, then it behaves as it does
      today.

## Open Questions

- Is there a maximum iteration count, and what is it?
- What are the escalation classes (for example scope changes, requirement
  changes, contradictions with an ADR)?

## Dependencies

- Blocked by: none
- Blocks: none

## Assumptions

- Fixes are applied to the document under review only (the work item or the
  plan), never to code.

## Technical Notes

- The verdict thresholds already exist in both skills' verdict sections
  (`review-work-item` around line 285, `review-plan` around line 339).

## Drafting Notes

- Added a no-progress stop, which the source does not state, to keep an
  unattended loop bounded.
- Extracted from source documents without interactive enrichment.
  Acceptance criteria, dependencies, and kind may need refinement before
  promoting from `draft` to `ready`.

## References

- Source: `~/.local/share/accelerator/coordinator/skill-design/core-skill-improvements.md` (item 3)
