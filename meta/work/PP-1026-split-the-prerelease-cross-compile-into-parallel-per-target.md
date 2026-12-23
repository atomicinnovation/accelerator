---
type: "work-item"
id: "PP-1026"
external_id: "PP-1026"
aliases: ["draft-a0vaya"]
title: "Split the prerelease cross-compile into parallel per-target jobs"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "story"
priority: "medium"
parent: "work-item:PP-1014"
blocks: ["work-item:PP-1023"]
blocked_by: ["work-item:PP-1020", "work-item:PP-1027", "work-item:PP-1015", "work-item:PP-1046", "work-item:PP-1063"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "prerelease", "cross-compile"]
last_updated: "2026-12-17T09:08:33+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1026: Split the prerelease cross-compile into parallel per-target jobs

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

- Blocked by: PP-1020, PP-1027, PP-1015, PP-1046 (release
  estimate); a writable Actions cache.
- Blocks: PP-1023
- Coupled: PP-1050 judges a `main` run on its `prerelease` and every job it
  needs. Each per-target job the prerelease needs becomes judged, and renaming
  or splitting `prerelease` drops `main` runs to the whole-run judgement,
  where a run awaiting approval never qualifies. Keep a `prerelease` job whose
  needs closure is the merge target and runs green on `main`, or change
  qualification with it.

## Drafting Notes

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
