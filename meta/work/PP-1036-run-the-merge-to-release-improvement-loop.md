---
type: "work-item"
id: "PP-1036"
external_id: "PP-1036"
aliases: ["draft-nep66z"]
title: "Run the merge-to-release improvement loop"
date: "2026-12-16T23:01:51+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "task"
priority: "medium"
parent: "work-item:PP-1014"
blocked_by: ["work-item:PP-1020", "work-item:PP-1027", "work-item:PP-1015", "work-item:PP-1046", "work-item:PP-1063"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "improvement-loop", "prerelease", "release"]
last_updated: "2026-12-17T09:24:43+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1036: Run the merge-to-release improvement loop

**Kind**: Task
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

Run the bounded improvement loop until the merge-to-prerelease and
prerelease race criteria hold over 8 qualifying merges, or the user closes
it below target. The release estimate is recorded but does not hold the
loop open.

## Context

Child of PP-1014, group "Merge to release". Research ranked-list
reference: loop. See the epic for the targets, decision rule and
guardrails this item is judged by.

## Requirements

- Record the release estimate, and a release's measured time if one runs.
- Follow the agent budget the user confirmed on the epic: at most 1
  macOS experiment job at a time, or 2 off-peak; at most 5 concurrent
  experiment jobs; at most 24 experiment runs a day and 2 in flight; at
  most 4 macOS job-hours a day; and the epic's pause rule. Off-peak is
  judged by the live queue, not the clock: no real run has been queued or
  in progress for the last 30 minutes.

## Acceptance Criteria

Skeleton; detailed criteria are left to `/refine-work-item`.

- [ ] Given 8 consecutive qualifying merges, the median from merge push to
      published prerelease is under 20 minutes of execution time, or the
      user closes the loop below target with the shortfall in the ledger.
- [ ] No prerelease between the first and last of those merges fails
      because `main` moved.
- [ ] The estimated release time is recorded and compared with the 10–15
      minute aim.

## Open Questions

- Refinement (epic): whether it runs alongside a stage loop, and how the
  two share the budget.

## Dependencies

- Blocked by: PP-1020, PP-1027, PP-1015, PP-1046 (release
  estimate)
- Blocks: none

## Drafting Notes

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
