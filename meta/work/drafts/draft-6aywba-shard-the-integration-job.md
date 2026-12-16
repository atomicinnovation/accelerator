---
type: "work-item"
id: "draft-6aywba"
title: "Shard the integration job"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "story"
priority: "medium"
parent: "work-item:PP-1014"
blocks: ["work-item:draft-1ph14y", "work-item:draft-512cjy"]
blocked_by: ["work-item:draft-r2yg4q", "work-item:draft-6vrc83", "work-item:draft-8dr057", "work-item:draft-69g05w", "work-item:draft-bq6fn3", "work-item:draft-0fgbcx"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "integration", "sharding"]
last_updated: "2026-12-16T23:01:50+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# draft-6aywba: Shard the integration job

**Kind**: Story
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

Split the integration job into shards (for example Rust-heavy, bootstrap,
Python) on ubuntu, and on macOS within the slot budget. Expected saving:
ubuntu integration after [3] from about 8–9 to about 4–5 min, at about
1.5–2 min setup per shard.

## Context

Child of PP-1014, group "Stage 1: tuning what exists". Research
ranked-list
reference: [7]. See the epic for the targets, decision rule and
guardrails this item is judged by.

## Requirements

- Stays within the free plan's 5 macOS and 20 total concurrent jobs.
- Moving leaves between OSes is out of scope; splitting jobs without
  changing which leaves run on which OS is not a gate change.

## Acceptance Criteria

Skeleton; detailed criteria are left to `/refine-work-item`.

- [ ] The integration critical path falls, shown by the decision rule.
- [ ] No lane's test count falls.

## Open Questions

- None yet.

## Dependencies

- Blocked by: draft-r2yg4q, draft-6vrc83, draft-8dr057, draft-69g05w,
  draft-bq6fn3, draft-0fgbcx
- Blocks: draft-1ph14y, draft-512cjy

## Drafting Notes

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
