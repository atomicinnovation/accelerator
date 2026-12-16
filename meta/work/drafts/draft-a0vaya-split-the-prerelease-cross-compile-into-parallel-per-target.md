---
type: "work-item"
id: "draft-a0vaya"
title: "Split the prerelease cross-compile into parallel per-target jobs"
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
tags: ["build-system", "ci", "performance", "prerelease", "cross-compile"]
last_updated: "2026-12-16T23:01:50+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# draft-a0vaya: Split the prerelease cross-compile into parallel per-target jobs

**Kind**: Story
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

The prerelease cross-compiles the whole `cli` workspace for four targets
one after another on one macOS runner, about 95 minutes. Build musl on
ubuntu and darwin on macOS in parallel, building only the shipped
binaries. Expected saving: about 95 to about 20–30 min.

## Context

Child of PP-1014, group "Merge to release". Research ranked-list
reference: [4]. See the epic for the targets, decision rule and
guardrails this item is judged by.

## Requirements

- The artefact gates (marker scan, magic bytes, static ELF, pins) run
  unchanged on the gathered set.

## Acceptance Criteria

Skeleton; detailed criteria are left to `/refine-work-item`.

- [ ] Prerelease execution falls, shown by the CI timing tool.
- [ ] Every artefact gate still runs on the gathered set.

## Open Questions

- None yet.

## Dependencies

- Blocked by: draft-69g05w, draft-bq6fn3, draft-0fgbcx, PR #301's merge; A
  writable Actions cache.
- Blocks: draft-777g22

## Drafting Notes

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
