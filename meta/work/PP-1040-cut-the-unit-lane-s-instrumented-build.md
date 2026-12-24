---
type: "work-item"
id: "PP-1040"
external_id: "PP-1040"
aliases: ["draft-rwj4sv"]
title: "Cut the unit lane's instrumented build"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "story"
priority: "medium"
parent: "work-item:PP-1014"
blocked_by: ["work-item:PP-1039", "work-item:PP-1020", "work-item:PP-1027", "work-item:PP-1015", "work-item:PP-1063"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "unit-tests", "linker", "coverage", "gate-change"]
last_updated: "2026-12-17T09:24:43+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1040: Cut the unit lane's instrumented build

**Kind**: Story
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

Fewer test binaries (494 link steps), a faster Linux linker, and the
frontend tests no longer waiting for the Rust lanes. Expected saving: 2–5
min ubuntu, 4–8 min macOS.

**Gate change**: Only the coverage-on-ubuntu-only option, which the user
judged could work in future but is not proposed now.

## Context

Child of PP-1014, group "Stage 2: restructuring jobs, builds and caches".
Research ranked-list
reference: [9]. See the epic for the targets, decision rule and
guardrails this item is judged by.

## Requirements

- Coverage on ubuntu only, with macOS running plain nextest, is out of
  scope for now. It stays a future option: a gate change that conflicts
  with PP-955's requirement of coverage on both platforms.

## Acceptance Criteria

Skeleton; detailed criteria are left to `/refine-work-item`.

- [ ] The unit lane's time falls, shown by the decision rule.
- [ ] No lane's test count falls except through an approved gate change.

## Open Questions

- None yet.

## Dependencies

- Blocked by: PP-1039, PP-1020, PP-1027, PP-1015
- Blocks: none

## Drafting Notes

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
