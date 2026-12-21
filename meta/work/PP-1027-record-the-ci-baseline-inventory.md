---
type: "work-item"
id: "PP-1027"
external_id: "PP-1027"
aliases: ["draft-bq6fn3"]
title: "Record the CI baseline inventory"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "task"
priority: "high"
parent: "work-item:PP-1014"
blocks: ["work-item:PP-1022", "work-item:PP-1021", "work-item:PP-1041", "work-item:PP-1024", "work-item:PP-1017", "work-item:PP-1028", "work-item:PP-1030", "work-item:PP-1038", "work-item:PP-1040", "work-item:PP-1016", "work-item:PP-1031", "work-item:PP-1025", "work-item:PP-1018", "work-item:PP-1032", "work-item:PP-1026", "work-item:PP-1042", "work-item:PP-1023", "work-item:PP-1035", "work-item:PP-1019", "work-item:PP-1036"]
blocked_by: ["work-item:PP-1020", "work-item:PP-1045", "work-item:PP-1050"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "measurement", "confidence"]
last_updated: "2026-12-16T23:01:50+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1027: Record the CI baseline inventory

**Kind**: Task
**Status**: Draft
**Priority**: High
**Author**: Toby Clemson

## Summary

Record, with the CI timing tool, every test and check by identity with the
platforms it runs on and per-lane test counts, from named pull-request and
`main` runs, before any improvement other than [1] and [2] merges.
Coverage and gate changes are judged against it.

## Context

Child of PP-1014, group "Tooling and preconditions". Research ranked-list
reference: research decision rule (gate inventory check). See the epic for
the targets, decision rule and
guardrails this item is judged by.

## Requirements

- Taken after the CPU-count workflow change merges.
- Names the pull-request and `main` runs it comes from.

## Acceptance Criteria

Skeleton; detailed criteria are left to `/refine-work-item`.

- [ ] The baseline inventory is recorded with the CI timing tool before
      any improvement other than [1] and [2] merges.
- [ ] It lists every test and check by identity, its platforms, and
      per-lane counts (a lane is one `mise run test:*` leaf on one OS).

## Open Questions

- None yet.

## Dependencies

- Blocked by: PP-1020; PP-1045 (CPU-count and test-reporter changes);
  PP-1050 (a `main` run qualifies on its prerelease)
- Blocks: PP-1022, PP-1021, PP-1041, PP-1024,
  PP-1017, PP-1028, PP-1030, PP-1038, PP-1040,
  PP-1016, PP-1031, PP-1025, PP-1018, PP-1032,
  PP-1026, PP-1042, PP-1023, PP-1035, PP-1019,
  PP-1036

## Drafting Notes

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
