---
type: "work-item"
id: "PP-1019"
external_id: "PP-1019"
aliases: ["draft-5s06ee"]
title: "Upload less at prerelease finalise"
date: "2026-12-16T23:01:51+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "story"
priority: "medium"
parent: "work-item:PP-1014"
blocked_by: ["work-item:PP-1020", "work-item:PP-1027", "work-item:PP-1015", "work-item:PP-1046", "work-item:PP-1063"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "prerelease", "release-assets"]
last_updated: "2026-12-17T09:24:43+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1019: Upload less at prerelease finalise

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

- Per-pin publishing is a distribution design change, approached as the
  user accepted:
  1. First find every reader of the release asset layout.
  2. Publish the runtime tarballs as a separate release per pin, with each
     prerelease pointing at it.
  3. Keep the old layout readable until every reader has moved.

## Acceptance Criteria

Skeleton; detailed criteria are left to `/refine-work-item`.

- [ ] Every reader of the release asset layout is listed.
- [ ] Each runtime pin is published once, as its own release, and each
      prerelease points at it.
- [ ] The old layout stays readable until every listed reader has moved.
- [ ] Finalise upload time falls, shown by the CI timing tool.

## Open Questions

- None yet.

## Dependencies

- Blocked by: PP-1020, PP-1027, PP-1015, PP-1046 (release
  estimate).
- Blocks: none
- Coupled: PP-1050 judges a `main` run on its `prerelease` and every job it
  needs. A job the prerelease newly needs to upload less becomes judged, and
  renaming or splitting `prerelease` drops `main` runs to the whole-run
  judgement, where a run awaiting approval never qualifies. Keep a
  `prerelease` job whose needs closure is the merge target and runs green on
  `main`, or change qualification with it.

## Drafting Notes

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
