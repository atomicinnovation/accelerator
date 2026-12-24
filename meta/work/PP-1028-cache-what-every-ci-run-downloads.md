---
type: "work-item"
id: "PP-1028"
external_id: "PP-1028"
aliases: ["draft-bqv8qn"]
title: "Cache what every CI run downloads"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "task"
priority: "medium"
parent: "work-item:PP-1014"
blocked_by: ["work-item:PP-1020", "work-item:PP-1027", "work-item:PP-1015", "work-item:PP-1063"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "caching"]
last_updated: "2026-12-20T16:27:54+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1028: Cache what every CI run downloads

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

- Refinement (epic): consider ordering it after PP-1017's cache hygiene,
  as it adds entries to an over-full store. The cache plan is confirmed.

## Dependencies

- Blocked by: PP-1020, PP-1027, PP-1015; a writable Actions cache, which
  the user will keep by raising the organisation's budget when it is
  needed.
- Blocks: none
- Inherits from PP-1015: whichever of PP-1017, PP-1016 and PP-1028
  first opts in to saving runs PP-1015's live opt-in saving check, that
  every entry its runs save has a key under the experiments' prefix; a
  child that adds a cache mechanism extends PP-1015's guard cache rule
  and the harness's cache rewriting to cover it.

## Drafting Notes

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
