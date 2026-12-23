---
type: "work-item"
id: "PP-1042"
external_id: "PP-1042"
aliases: ["draft-s07m7g"]
title: "Decouple the version stamp from compilation"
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
tags: ["build-system", "ci", "performance", "release", "versioning"]
last_updated: "2026-12-17T09:24:43+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1042: Decouple the version stamp from compilation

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

- Put the version into one small leaf crate, so a version bump rebuilds
  only that crate and the link step.
- Keep the launcher's compile-time version and commit assertions.
- Let the post-stable prerelease reuse the stable build when only the
  version crate changes.
- First, as a spike-style step, measure the saving of the leaf-crate
  design.

## Acceptance Criteria

Skeleton; detailed criteria are left to `/refine-work-item`.

- [ ] The saving of the leaf-crate design is measured before it is built.
- [ ] A version bump no longer recompiles the workspace.
- [ ] The release reuses the prerelease build, reflected in the release
      estimate.

## Open Questions

- Refinement (epic): may become a child epic.

## Dependencies

- Blocked by: PP-1020, PP-1027, PP-1015, PP-1046 (release
  estimate).
- Blocks: PP-1023
- Coupled: PP-1050 judges a `main` run on its `prerelease` and every job it
  needs. A stamping job the prerelease newly needs becomes judged, and
  renaming or splitting `prerelease` drops `main` runs to the whole-run
  judgement, where a run awaiting approval never qualifies. Keep a
  `prerelease` job whose needs closure is the merge target and runs green on
  `main`, or change qualification with it.

## Drafting Notes

- Kept as a story; the design question could make it a spike first. Effort
  L, confidence low-medium in the research.
- The user chose the leaf-crate design and a measured first step, so the
  spike is that step rather than a separate item.

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
