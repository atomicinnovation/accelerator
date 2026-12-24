---
type: "work-item"
id: "PP-1025"
external_id: "PP-1025"
aliases: ["draft-a0jznn"]
title: "Run the stage 2 CI improvement loop"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "task"
priority: "medium"
parent: "work-item:PP-1014"
blocks: ["work-item:PP-1032"]
blocked_by: ["work-item:PP-1038", "work-item:PP-1020", "work-item:PP-1027", "work-item:PP-1015", "work-item:PP-1063"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "improvement-loop"]
last_updated: "2026-12-17T09:24:43+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1025: Run the stage 2 CI improvement loop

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
- Follow the agent budget the user confirmed on the epic: at most 1
  macOS experiment job at a time, or 2 off-peak; at most 5 concurrent
  experiment jobs; at most 24 experiment runs a day and 2 in flight; at
  most 4 macOS job-hours a day; and the epic's pause rule. Off-peak is
  judged by the live queue, not the clock: no real run has been queued or
  in progress for the last 30 minutes.
- PP-1031's gate change needs a persuasive evidence case accepted by the
  user before it is implemented, and coverage on ubuntu only is not
  proposed now.

## Acceptance Criteria

Skeleton; detailed criteria are left to `/refine-work-item`.

- [ ] Stage 2's criterion is met, or the user closes the stage below
      target with the shortfall in the ledger.
- [ ] Stage 2 is recorded with the CI timing tool when met.

## Open Questions

- None yet.

## Dependencies

- Blocked by: PP-1038, PP-1020, PP-1027, PP-1015
- Blocks: PP-1032

## Drafting Notes

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
