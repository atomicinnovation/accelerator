---
type: "work-item"
id: "draft-m1ft5p"
title: "Make prerelease finalise survive `main` moving"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "bug"
priority: "high"
parent: "work-item:PP-1014"
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "prerelease", "release", "urgent"]
last_updated: "2026-12-16T23:01:50+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# draft-m1ft5p: Make prerelease finalise survive `main` moving

**Kind**: Bug
**Status**: Draft
**Priority**: High
**Author**: Toby Clemson

## Summary

7 of 29 recent prereleases failed at the push after about 90 minutes
because `main` had moved. Make finalise pull or rebase and retry before
pushing. Urgent; may merge before the CI timing tool. It also helps the
first prerelease through `publish` succeed so the repository-level secrets
can be deleted.

## Context

Child of PP-1014, group "Merge to release". Research ranked-list
reference: [2]. See the epic for the targets, decision rule and
guardrails this item is judged by.

## Requirements

- Expected: finalise publishes when `main` advances between build and
  push. Actual: the push is rejected and the prerelease is lost.

## Acceptance Criteria

Skeleton; detailed criteria are left to `/refine-work-item`.

- [ ] An automated test shows finalise still publishes when the target
      branch advances between build and push.
- [ ] No prerelease fails because `main` moved, over the merge-to-release
      loop's 8 qualifying merges.

## Open Questions

- None yet.

## Dependencies

- Blocked by: none
- Blocks: none

## Drafting Notes

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
