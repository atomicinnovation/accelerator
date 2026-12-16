---
type: "work-item"
id: "draft-24edks"
title: "Tidy the CI caches"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "task"
priority: "medium"
parent: "work-item:PP-1014"
blocked_by: ["work-item:draft-r2yg4q", "work-item:draft-69g05w", "work-item:draft-bq6fn3", "work-item:draft-0fgbcx"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "caching"]
last_updated: "2026-12-16T23:01:50+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# draft-24edks: Tidy the CI caches

**Kind**: Task
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

Cache storage is 270.7 GB against a 250 GB limit, so `main`'s warm entries
are evicted. Limit pull-request saves, share keys where builds coincide,
and drop redundant entries such as release-guard's workspace entry. Saving
is indirect but needed for [1] to last.

## Context

Child of PP-1014, group "Stage 1: tuning what exists". Research
ranked-list
reference: [11]. See the epic for the targets, decision rule and
guardrails this item is judged by.

## Requirements

- Follow the confirmed cache plan.

## Acceptance Criteria

Skeleton; detailed criteria are left to `/refine-work-item`.

- [ ] Cache storage stays within its limit and `main`'s warm entries are
      no longer evicted.

## Open Questions

- None yet.

## Dependencies

- Blocked by: draft-r2yg4q, draft-69g05w, draft-bq6fn3, draft-0fgbcx, The
  confirmed cache plan (epic open question); A writable Actions cache.
- Blocks: none

## Drafting Notes

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
