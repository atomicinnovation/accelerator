---
type: "work-item"
id: "PP-1023"
external_id: "PP-1023"
aliases: ["draft-777g22"]
title: "Start the release compile at merge"
date: "2026-12-16T23:01:51+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "story"
priority: "medium"
parent: "work-item:PP-1014"
blocked_by: ["work-item:PP-1026", "work-item:PP-1042", "work-item:PP-1020", "work-item:PP-1027", "work-item:PP-1015", "work-item:PP-1046", "work-item:PP-1063"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "prerelease", "release"]
last_updated: "2026-12-17T09:08:33+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1023: Start the release compile at merge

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

- Blocked by: PP-1026, PP-1042, PP-1020, PP-1027,
  PP-1015, PP-1046 (release estimate).
- Blocks: none
- Coupled: PP-1050 judges a `main` run on its `prerelease` and every job it
  needs. A release compile started in a job the prerelease needs becomes
  judged, and renaming or splitting `prerelease` drops `main` runs to the
  whole-run judgement, where a run awaiting approval never qualifies. Keep a
  `prerelease` job whose needs closure is the merge target and runs green on
  `main`, or change qualification with it.

## Drafting Notes

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
