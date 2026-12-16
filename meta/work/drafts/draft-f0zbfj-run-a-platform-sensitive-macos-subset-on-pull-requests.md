---
type: "work-item"
id: "draft-f0zbfj"
title: "Run a platform-sensitive macOS subset on pull requests"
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
tags: ["build-system", "ci", "performance", "macos", "gate-change"]
last_updated: "2026-12-16T23:01:50+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# draft-f0zbfj: Run a platform-sensitive macOS subset on pull requests

**Kind**: Story
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

Run only the platform-sensitive macOS subset on pull requests, pushing
tests down from integration to unit level, with the full macOS set on
`main`. Expected saving: macOS integration from about 30 to about 8–10
min, freeing macOS slots.

**Gate change**: Running a subset of macOS tests on pull requests.
Proposed for the user's decision, never made unilaterally.

## Context

Child of PP-1014, group "Stage 2: restructuring jobs, builds and caches".
Research ranked-list
reference: [19]. See the epic for the targets, decision rule and
guardrails this item is judged by.

## Requirements

- Narrower than the rejected "macOS on `main` only".

## Acceptance Criteria

Skeleton; detailed criteria are left to `/refine-work-item`.

- [ ] Every baseline macOS test still runs on macOS, on pull requests or
      on `main`, unless an approved gate change removes it.
- [ ] The approved change is recorded in the ledger with its baseline
      mappings.

## Open Questions

- None yet.

## Dependencies

- Blocked by: draft-6vrc83, draft-69g05w, draft-bq6fn3, draft-0fgbcx
- Blocks: none

## Drafting Notes

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
