---
type: "work-item"
id: "PP-1043"
external_id: "PP-1043"
aliases: ["draft-ydjsy4"]
title: "Run the release-guard timing experiment (E1)"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "spike"
priority: "medium"
parent: "work-item:PP-1014"
blocks: ["work-item:PP-1022"]
blocked_by: ["work-item:PP-1020", "work-item:PP-1015", "work-item:PP-1062"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "release-guard", "experiments"]
last_updated: "2026-12-20T16:27:54+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1043: Run the release-guard timing experiment (E1)

**Kind**: Spike
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

Confirm where `test:integration:release-guard`'s time goes before [3] is
designed: run it with cargo output and `--timings` to see which units
rebuild, whether `target/release-guard` restores warm, and how much is
LTO.

## Context

Child of PP-1014, group "Stage 1: tuning what exists". Research
ranked-list
reference: E1 (gates [3]). See the epic for the targets, decision rule and
guardrails this item is judged by.

## Requirements

- Research questions: which units rebuild; is the release graph restored
  warm; what share is LTO.
- Run through the experiment harness, recorded in the ledger.

## Acceptance Criteria

Skeleton; detailed criteria are left to `/refine-work-item`.

- [ ] The findings are recorded in the ledger and on this item, enough to
      choose [3]'s design.

## Open Questions

- None yet.

## Dependencies

- Blocked by: PP-1020, PP-1015
- Blocks: PP-1022
- Inherits from PP-1015: once PP-1020 can compare, record the A/A
  experiment's comparison and decision as the ledger's first entry;
  if the decision rule accepts the A/A candidate, the harness is
  biased and no further experiment is judged until it is fixed.

## Drafting Notes

- Treated as a spike: it answers questions rather than changing CI.
  Blocked by the tool and harness because it is an experiment the harness
  runs.

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
