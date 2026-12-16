---
type: "work-item"
id: "draft-69g05w"
title: "Build the CI timing tool"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "story"
priority: "high"
parent: "work-item:PP-1014"
blocks: ["work-item:draft-bq6fn3", "work-item:draft-ydjsy4", "work-item:draft-6vrc83", "work-item:draft-6aywba", "work-item:draft-ry2x6v", "work-item:draft-8dr057", "work-item:draft-24edks", "work-item:draft-bqv8qn", "work-item:draft-d05re5", "work-item:draft-m7ehee", "work-item:draft-p2xpr8", "work-item:draft-rwj4sv", "work-item:draft-1ph14y", "work-item:draft-f0zbfj", "work-item:draft-a0jznn", "work-item:draft-512cjy", "work-item:draft-gye7sz", "work-item:draft-a0vaya", "work-item:draft-s07m7g", "work-item:draft-777g22", "work-item:draft-n51n2k", "work-item:draft-5s06ee", "work-item:draft-nep66z"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "measurement", "github-api"]
last_updated: "2026-12-16T23:01:50+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# draft-69g05w: Build the CI timing tool

**Kind**: Story
**Status**: Draft
**Priority**: High
**Author**: Toby Clemson

## Summary

An offline tool that reads a CI run through the GitHub API and records the
figures every PP-1014 decision is judged on, and compares a baseline set
of runs with a candidate set within an OS and runner-size stratum. Today
no tool pulls CI timings; figures were taken by hand.

## Context

Child of PP-1014, group "Tooling and preconditions". Research ranked-list
reference: E0. See the epic for the targets, decision rule and
guardrails this item is judged by.

## Requirements

- Per job: queue and execution time, steps, runner OS and CPU count.
- Per task: durations and third-party crate compile counts.
- Per lane: identities and count of the tests run.
- Per failed job: the failing task or test and its cause matched against
  named signatures (rejected push, policy check).
- Rust-cache key and hit state; critical path to `CI passed` and from
  merge to prerelease.
- Reuses `tasks/shared/build_measurement/` (timeline parsers, comparison
  logic) where it fits; costs no CI minutes.
- Its one workflow change: every job reports its CPU count, merged before
  the baseline inventory is recorded.
- Estimates the release time from the prerelease's step medians.

## Acceptance Criteria

Skeleton; detailed criteria are left to `/refine-work-item`.

- [ ] The tool produces a record from a run ID and compares baseline and
      candidate sets within an OS and runner-size stratum (epic criterion:
      CI timing tool).
- [ ] It reproduces every reference figure in the research's "Reference
      runs" appendix: durations within 5%, counts exactly.
- [ ] It produces the release-time estimate the epic's release criterion
      describes.
- [ ] Every job reports its CPU count.

## Open Questions

- Refinement (epic): it includes the release estimate and the accuracy
  check, and maps each reference figure to a tool output.
- Which GitHub token does it use? The user provisions one scoped no wider
  than the guardrails allow.

## Dependencies

- Blocked by: none
- Blocks: draft-bq6fn3, draft-ydjsy4, draft-6vrc83, draft-6aywba,
  draft-ry2x6v, draft-8dr057, draft-24edks, draft-bqv8qn, draft-d05re5,
  draft-m7ehee, draft-p2xpr8, draft-rwj4sv, draft-1ph14y, draft-f0zbfj,
  draft-a0jznn, draft-512cjy, draft-gye7sz, draft-a0vaya, draft-s07m7g,
  draft-777g22, draft-n51n2k, draft-5s06ee, draft-nep66z

## Drafting Notes

- Saving: none directly; the research names it E0, built first, and every
  improvement except [1] and [2] waits on it.

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
