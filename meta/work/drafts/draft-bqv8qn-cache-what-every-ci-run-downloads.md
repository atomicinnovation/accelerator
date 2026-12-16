---
type: "work-item"
id: "draft-bqv8qn"
title: "Cache what every CI run downloads"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "task"
priority: "medium"
parent: "work-item:PP-1014"
blocked_by: ["work-item:draft-69g05w", "work-item:draft-bq6fn3", "work-item:draft-0fgbcx"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "caching"]
last_updated: "2026-12-16T23:01:50+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# draft-bqv8qn: Cache what every CI run downloads

**Kind**: Task
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

Cache Playwright browsers, npm, uv and the Rust toolchain, and key the
mise cache on tool pins rather than the whole `mise.toml`. Expected
saving: 0.5–1.5 min per affected job.

## Context

Child of PP-1014, group "Stage 1: tuning what exists". Research
ranked-list
reference: [12]. See the epic for the targets, decision rule and
guardrails this item is judged by.

## Requirements

- Route `RUSTUP_HOME` in E2E and visual regression.

## Acceptance Criteria

Skeleton; detailed criteria are left to `/refine-work-item`.

- [ ] Affected jobs no longer download these on a warm run, shown by the
      decision rule.

## Open Questions

- Refinement (epic): consider ordering it after the cache-plan decision,
  as it adds entries to an over-full store.

## Dependencies

- Blocked by: draft-69g05w, draft-bq6fn3, draft-0fgbcx, A writable Actions
  cache.
- Blocks: none

## Drafting Notes

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
