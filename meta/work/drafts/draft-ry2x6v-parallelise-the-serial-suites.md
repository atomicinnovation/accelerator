---
type: "work-item"
id: "draft-ry2x6v"
title: "Parallelise the serial suites"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "story"
priority: "medium"
parent: "work-item:PP-1014"
blocked_by: ["work-item:draft-6vrc83", "work-item:draft-69g05w", "work-item:draft-bq6fn3", "work-item:draft-0fgbcx"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "test-parallelism"]
last_updated: "2026-12-16T23:01:50+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# draft-ry2x6v: Parallelise the serial suites

**Kind**: Story
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

Once [3] lands, serial suites become critical: `skill-invocation` (122
sequential bootstrap calls), `conformance`, `entrypoint`,
`test:integration:tasks`, `test:unit:tasks`. Parallelise them with xdist
or thread pools. Expected saving: 2–5 min on lanes that become critical.

## Context

Child of PP-1014, group "Stage 1: tuning what exists". Research
ranked-list
reference: [8]. See the epic for the targets, decision rule and
guardrails this item is judged by.

## Requirements

- Only the suites that become critical after [3].

## Acceptance Criteria

Skeleton; detailed criteria are left to `/refine-work-item`.

- [ ] Each parallelised suite's time falls, shown by the decision rule.
- [ ] No lane's test count falls.

## Open Questions

- None yet.

## Dependencies

- Blocked by: draft-6vrc83, draft-69g05w, draft-bq6fn3, draft-0fgbcx
- Blocks: none

## Drafting Notes

- May expose flakes (PP-956 precedent).

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
