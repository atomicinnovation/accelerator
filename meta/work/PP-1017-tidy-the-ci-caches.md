---
type: "work-item"
id: "PP-1017"
external_id: "PP-1017"
aliases: ["draft-24edks"]
title: "Tidy the CI caches"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "task"
priority: "medium"
parent: "work-item:PP-1014"
blocked_by: ["work-item:PP-1039", "work-item:PP-1020", "work-item:PP-1027", "work-item:PP-1015"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "caching"]
last_updated: "2026-12-23T02:11:02+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1017: Tidy the CI caches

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

- Follow the cache plan the user confirmed on the epic:
  - save the Rust cache only on `main`; pull requests restore only
  - experiments save under their own key prefix, within a 20 GB quota
  - the stale `main` rust-cache entries are deleted once, now, under
    PP-1039
- The plan should cut cache storage from about $17 to about $6 a month.

## Acceptance Criteria

Skeleton; detailed criteria are left to `/refine-work-item`.

- [ ] Cache storage stays within its limit and `main`'s warm entries are
      no longer evicted.

## Open Questions

- None yet.

## Dependencies

- Blocked by: PP-1039, PP-1020, PP-1027, PP-1015; a writable Actions
  cache, which the user will keep by raising the organisation's budget
  when it is needed.
- Blocks: none
- Inherits from PP-1015: whichever of PP-1017, PP-1016 and PP-1028
  first opts in to saving runs PP-1015's live opt-in saving check, that
  every entry its runs save has a key under the experiments' prefix; a
  child that adds a cache mechanism extends PP-1015's guard cache rule
  and the harness's cache rewriting to cover it.
- Not blocked by PP-1063, unlike the epic's other improvements: its
  experiment is judged within the stratum by the epic's pooled rule from
  before PP-1063, because PP-1063's calibration may need this item to
  bring `main`'s Rust cache entries back, and its ledger entry must say so.

## Drafting Notes

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
