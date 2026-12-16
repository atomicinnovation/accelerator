---
type: "work-item"
id: "draft-p2xpr8"
title: "Run the stage 1 CI improvement loop"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "task"
priority: "medium"
parent: "work-item:PP-1014"
blocks: ["work-item:draft-a0jznn"]
blocked_by: ["work-item:draft-69g05w", "work-item:draft-bq6fn3", "work-item:draft-0fgbcx"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "improvement-loop"]
last_updated: "2026-12-16T23:01:50+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# draft-p2xpr8: Run the stage 1 CI improvement loop

**Kind**: Task
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

Run the bounded improvement loop (measure, pick, test, decide, re-measure)
until stage 1's target holds or the user closes stage 1 below target: the
median of 8 consecutive full-suite runs under 12 minutes of execution
time.

## Context

Child of PP-1014, group "Stage 1: tuning what exists". Research
ranked-list
reference: loop. See the epic for the targets, decision rule and
guardrails this item is judged by.

## Requirements

- Document the loop, guardrails, budget and stopping rules where agents
  read them.
- Record each iteration in the experiment ledger.

## Acceptance Criteria

Skeleton; detailed criteria are left to `/refine-work-item`.

- [ ] Stage 1's criterion is met, or the user closes the stage below
      target with the shortfall in the ledger.
- [ ] Stage 1 is recorded with the CI timing tool when met.
- [ ] The loop is documented where agents read it.

## Open Questions

- Deferred from the epic: the tolerance within which a post-merge
  comparison confirms a prediction, where the loop is documented for
  agents, how unsupervised running, guardrails and budget are verified,
  which run of 8 the stage is judged on, and whether it must still hold
  when the epic closes.
- Confirm the proposed agent budget, including off-peak.

## Dependencies

- Blocked by: draft-69g05w, draft-bq6fn3, draft-0fgbcx
- Blocks: draft-a0jznn

## Drafting Notes

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
