---
type: "work-item"
id: "draft-a0jznn"
title: "Run the stage 2 CI improvement loop"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "task"
priority: "medium"
parent: "work-item:PP-1014"
blocks: ["work-item:draft-gye7sz"]
blocked_by: ["work-item:draft-p2xpr8", "work-item:draft-69g05w", "work-item:draft-bq6fn3", "work-item:draft-0fgbcx"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "improvement-loop"]
last_updated: "2026-12-16T23:01:50+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# draft-a0jznn: Run the stage 2 CI improvement loop

**Kind**: Task
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

Run the bounded improvement loop until stage 2's target holds or the user
closes stage 2 below target: the median of 8 consecutive full-suite runs
under 8 minutes of execution time.

## Context

Child of PP-1014, group "Stage 2: restructuring jobs, builds and caches".
Research ranked-list
reference: loop. See the epic for the targets, decision rule and
guardrails this item is judged by.

## Requirements

- Starts when the user starts it, after stage 1 closes.

## Acceptance Criteria

Skeleton; detailed criteria are left to `/refine-work-item`.

- [ ] Stage 2's criterion is met, or the user closes the stage below
      target with the shortfall in the ledger.
- [ ] Stage 2 is recorded with the CI timing tool when met.

## Open Questions

- None yet.

## Dependencies

- Blocked by: draft-p2xpr8, draft-69g05w, draft-bq6fn3, draft-0fgbcx
- Blocks: draft-gye7sz

## Drafting Notes

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
