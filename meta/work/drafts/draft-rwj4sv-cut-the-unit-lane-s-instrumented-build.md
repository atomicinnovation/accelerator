---
type: "work-item"
id: "draft-rwj4sv"
title: "Cut the unit lane's instrumented build"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "story"
priority: "medium"
parent: "work-item:PP-1014"
blocked_by: ["work-item:draft-r2yg4q", "work-item:draft-69g05w", "work-item:draft-bq6fn3", "work-item:draft-0fgbcx"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "unit-tests", "linker", "coverage", "gate-change"]
last_updated: "2026-12-16T23:01:50+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# draft-rwj4sv: Cut the unit lane's instrumented build

**Kind**: Story
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

Fewer test binaries (494 link steps), a faster Linux linker, and the
frontend tests no longer waiting for the Rust lanes. Expected saving: 2–5
min ubuntu, 4–8 min macOS.

**Gate change**: Only the coverage-on-ubuntu-only option. Proposed for the
user's decision, never made unilaterally.

## Context

Child of PP-1014, group "Stage 2: restructuring jobs, builds and caches".
Research ranked-list
reference: [9]. See the epic for the targets, decision rule and
guardrails this item is judged by.

## Requirements

- Coverage on ubuntu only, with macOS running plain nextest, is a gate
  change and revisits PP-955's requirement.

## Acceptance Criteria

Skeleton; detailed criteria are left to `/refine-work-item`.

- [ ] The unit lane's time falls, shown by the decision rule.
- [ ] No lane's test count falls except through an approved gate change.

## Open Questions

- Refinement (epic): to be split into the build work and the coverage gate
  change.
- PP-955 requires coverage on both platforms; the user decides on both
  items.

## Dependencies

- Blocked by: draft-r2yg4q, draft-69g05w, draft-bq6fn3, draft-0fgbcx
- Blocks: none

## Drafting Notes

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
