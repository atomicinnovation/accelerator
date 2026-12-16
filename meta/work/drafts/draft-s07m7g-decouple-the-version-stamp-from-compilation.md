---
type: "work-item"
id: "draft-s07m7g"
title: "Decouple the version stamp from compilation"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "story"
priority: "medium"
parent: "work-item:PP-1014"
blocks: ["work-item:draft-777g22"]
blocked_by: ["work-item:draft-69g05w", "work-item:draft-bq6fn3", "work-item:draft-0fgbcx"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "release", "versioning"]
last_updated: "2026-12-16T23:01:50+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# draft-s07m7g: Decouple the version stamp from compilation

**Kind**: Story
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

A version bump recompiles every workspace crate, and the release runs the
prerelease's full build twice (an estimated 3–4 hours). Decouple the stamp
so the release reuses the prerelease build. Expected saving: release from
about 3–4 h to about the prerelease time.

## Context

Child of PP-1014, group "Merge to release". Research ranked-list
reference: [13]. See the epic for the targets, decision rule and
guardrails this item is judged by.

## Requirements

- Keep the launcher's version and commit assertions.

## Acceptance Criteria

Skeleton; detailed criteria are left to `/refine-work-item`.

- [ ] A version bump no longer recompiles the workspace.
- [ ] The release reuses the prerelease build, reflected in the release
      estimate.

## Open Questions

- Refinement (epic): may become a child epic.
- How is the stamp decoupled — a leaf crate or link time — and can the
  post-stable prerelease reuse the stable build?

## Dependencies

- Blocked by: draft-69g05w, draft-bq6fn3, draft-0fgbcx, PR #301's merge.
- Blocks: draft-777g22

## Drafting Notes

- Kept as a story; the design question could make it a spike first. Effort
  L, confidence low-medium in the research.

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
