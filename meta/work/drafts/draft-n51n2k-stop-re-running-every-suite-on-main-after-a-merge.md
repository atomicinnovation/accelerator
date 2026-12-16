---
type: "work-item"
id: "draft-n51n2k"
title: "Stop re-running every suite on `main` after a merge"
date: "2026-12-16T23:01:51+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "story"
priority: "medium"
parent: "work-item:PP-1014"
blocked_by: ["work-item:draft-p2ry6x", "work-item:draft-69g05w", "work-item:draft-bq6fn3", "work-item:draft-0fgbcx"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "result-reuse", "prerelease"]
last_updated: "2026-12-16T23:01:51+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# draft-n51n2k: Stop re-running every suite on `main` after a merge

**Kind**: Story
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

After a merge, `main` re-runs every test and check (about 28 minutes).
Since merge commits stay and pull requests need not be up to date, use
per-suite input hashing against the pull request's green run, or overlap
the gate with the release compile, rather than a merge queue or tree
equality. Expected saving: about 26 min to about 1 min when results are
reused.

## Context

Child of PP-1014, group "Merge to release". Research ranked-list
reference: [6]. See the epic for the targets, decision rule and
guardrails this item is judged by.

## Requirements

- The input-hash variant shares [16]'s mechanism; the overlap variant is
  [5].

## Acceptance Criteria

Skeleton; detailed criteria are left to `/refine-work-item`.

- [ ] Merge to prerelease no longer pays for a full gate re-run on `main`,
      shown by the CI timing tool.

## Open Questions

- Refinement (epic): decide whether [6] keeps only the input-hash variant,
  leaving the overlap to [5], and whether the merge-to-prerelease target
  then waits on [16].

## Dependencies

- Blocked by: draft-p2ry6x, draft-69g05w, draft-bq6fn3, draft-0fgbcx
- Blocks: none

## Drafting Notes

- The epic's edge is an either-or: after [16] for the input-hash variant,
  or after [5] for the overlap variant. Only the ADR, which gates the
  input-hash variant explicitly, is recorded as a blocker until refinement
  picks a variant.

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
