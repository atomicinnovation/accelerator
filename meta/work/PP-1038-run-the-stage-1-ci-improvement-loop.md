---
type: "work-item"
id: "PP-1038"
external_id: "PP-1038"
aliases: ["draft-p2xpr8"]
title: "Run the stage 1 CI improvement loop"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "task"
priority: "medium"
parent: "work-item:PP-1014"
blocks: ["work-item:PP-1025"]
blocked_by: ["work-item:PP-1020", "work-item:PP-1027", "work-item:PP-1015", "work-item:PP-1063"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "improvement-loop"]
last_updated: "2026-12-17T09:24:43+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1038: Run the stage 1 CI improvement loop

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
- Follow the agent budget the user confirmed on the epic: at most 1
  macOS experiment job at a time, or 2 off-peak; at most 5 concurrent
  experiment jobs; at most 24 experiment runs a day and 2 in flight; at
  most 4 macOS job-hours a day; and the epic's pause rule. Off-peak is
  judged by the live queue, not the clock: no real run has been queued or
  in progress for the last 30 minutes.
- The gate changes in PP-1022 and PP-1024 are approved to be proposed and
  to proceed.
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

## Dependencies

- Blocked by: PP-1020, PP-1027, PP-1015
- Blocks: PP-1025

## Drafting Notes

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
