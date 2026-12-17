---
type: "work-item"
id: "PP-1020"
external_id: "PP-1020"
aliases: ["draft-69g05w"]
title: "Build the CI timing tool"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "story"
priority: "high"
parent: "work-item:PP-1014"
blocks: ["work-item:PP-1027", "work-item:PP-1043", "work-item:PP-1022", "work-item:PP-1021", "work-item:PP-1041", "work-item:PP-1024", "work-item:PP-1017", "work-item:PP-1028", "work-item:PP-1030", "work-item:PP-1034", "work-item:PP-1038", "work-item:PP-1040", "work-item:PP-1016", "work-item:PP-1031", "work-item:PP-1025", "work-item:PP-1018", "work-item:PP-1032", "work-item:PP-1026", "work-item:PP-1042", "work-item:PP-1023", "work-item:PP-1035", "work-item:PP-1019", "work-item:PP-1036"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "measurement", "github-api"]
last_updated: "2026-12-16T23:01:50+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1020: Build the CI timing tool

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
- Blocks: PP-1027, PP-1043, PP-1022, PP-1021,
  PP-1041, PP-1024, PP-1017, PP-1028, PP-1030,
  PP-1034, PP-1038, PP-1040, PP-1016, PP-1031,
  PP-1025, PP-1018, PP-1032, PP-1026, PP-1042,
  PP-1023, PP-1035, PP-1019, PP-1036

## Drafting Notes

- Saving: none directly; the research names it E0, built first, and every
  improvement except [1] and [2] waits on it.

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
