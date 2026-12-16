---
type: "work-item"
id: "draft-gye7sz"
title: "Run the stage 3 CI improvement loop"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "task"
priority: "medium"
parent: "work-item:PP-1014"
blocked_by: ["work-item:draft-a0jznn", "work-item:draft-69g05w", "work-item:draft-bq6fn3", "work-item:draft-0fgbcx"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "improvement-loop"]
last_updated: "2026-12-16T23:01:50+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# draft-gye7sz: Run the stage 3 CI improvement loop

**Kind**: Task
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

Run the bounded improvement loop until both of stage 3's targets hold or
the user closes stage 3 below target.

## Context

Child of PP-1014, group "Stage 3: reusing known results". Research
ranked-list
reference: loop. See the epic for the targets, decision rule and
guardrails this item is judged by.

## Requirements

- Starts when the user starts it, after stage 2 closes.

## Acceptance Criteria

Skeleton; detailed criteria are left to `/refine-work-item`.

- [ ] Given 8 consecutive skipping runs, at least half changing Rust or
      frontend sources, the median is at most 5 minutes, and 8 consecutive
      full-suite runs stay under 8 minutes.
- [ ] Both figures and the share of pull requests that skip a suite are
      recorded with the CI timing tool, or the user closes the stage below
      target with the shortfall in the ledger.

## Open Questions

- None yet.

## Dependencies

- Blocked by: draft-a0jznn, draft-69g05w, draft-bq6fn3, draft-0fgbcx
- Blocks: none

## Drafting Notes

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
