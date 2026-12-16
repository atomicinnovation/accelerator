---
type: "work-item"
id: "draft-777g22"
title: "Start the release compile at merge"
date: "2026-12-16T23:01:51+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "story"
priority: "medium"
parent: "work-item:PP-1014"
blocked_by: ["work-item:draft-a0vaya", "work-item:draft-s07m7g", "work-item:draft-69g05w", "work-item:draft-bq6fn3", "work-item:draft-0fgbcx"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "prerelease", "release"]
last_updated: "2026-12-16T23:01:51+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# draft-777g22: Start the release compile at merge

**Kind**: Story
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

Start the release compile at merge, overlapped with the test gate; only
sign and publish need the gate. Expected saving: about 20–26 min off merge
to prerelease.

## Context

Child of PP-1014, group "Merge to release". Research ranked-list
reference: [5]. See the epic for the targets, decision rule and
guardrails this item is judged by.

## Requirements

- Needs the version known up front, or decoupled from the compile ([13]).

## Acceptance Criteria

Skeleton; detailed criteria are left to `/refine-work-item`.

- [ ] Merge to prerelease falls by overlapping the compile with the gate,
      shown by the CI timing tool.

## Open Questions

- None yet.

## Dependencies

- Blocked by: draft-a0vaya, draft-s07m7g, draft-69g05w, draft-bq6fn3,
  draft-0fgbcx, PR #301's merge.
- Blocks: none

## Drafting Notes

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
