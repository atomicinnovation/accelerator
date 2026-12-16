---
type: "work-item"
id: "draft-5s06ee"
title: "Upload less at prerelease finalise"
date: "2026-12-16T23:01:51+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "story"
priority: "medium"
parent: "work-item:PP-1014"
blocked_by: ["work-item:draft-69g05w", "work-item:draft-bq6fn3", "work-item:draft-0fgbcx"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "prerelease", "release-assets"]
last_updated: "2026-12-16T23:01:51+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# draft-5s06ee: Upload less at prerelease finalise

**Kind**: Story
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

Finalise uploads about 1.2 GB of release assets in 7–9 minutes. Upload in
parallel, and publish the runtime tarballs once per pin. Expected saving:
7–9 to about 1–3 min.

## Context

Child of PP-1014, group "Merge to release". Research ranked-list
reference: [18]. See the epic for the targets, decision rule and
guardrails this item is judged by.

## Requirements

- Per-pin publishing is a distribution design change.

## Acceptance Criteria

Skeleton; detailed criteria are left to `/refine-work-item`.

- [ ] Finalise upload time falls, shown by the CI timing tool.

## Open Questions

- Should the runtime tarballs be published once per pin, and what consumes
  the release assets' current layout?

## Dependencies

- Blocked by: draft-69g05w, draft-bq6fn3, draft-0fgbcx, PR #301's merge.
- Blocks: none

## Drafting Notes

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
