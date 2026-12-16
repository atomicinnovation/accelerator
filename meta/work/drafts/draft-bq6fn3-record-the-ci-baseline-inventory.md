---
type: "work-item"
id: "draft-bq6fn3"
title: "Record the CI baseline inventory"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "task"
priority: "high"
parent: "work-item:PP-1014"
blocks: ["work-item:draft-6vrc83", "work-item:draft-6aywba", "work-item:draft-ry2x6v", "work-item:draft-8dr057", "work-item:draft-24edks", "work-item:draft-bqv8qn", "work-item:draft-d05re5", "work-item:draft-p2xpr8", "work-item:draft-rwj4sv", "work-item:draft-1ph14y", "work-item:draft-f0zbfj", "work-item:draft-a0jznn", "work-item:draft-512cjy", "work-item:draft-gye7sz", "work-item:draft-a0vaya", "work-item:draft-s07m7g", "work-item:draft-777g22", "work-item:draft-n51n2k", "work-item:draft-5s06ee", "work-item:draft-nep66z"]
blocked_by: ["work-item:draft-69g05w"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "measurement", "confidence"]
last_updated: "2026-12-16T23:01:50+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# draft-bq6fn3: Record the CI baseline inventory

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

- Blocked by: draft-69g05w
- Blocks: draft-6vrc83, draft-6aywba, draft-ry2x6v, draft-8dr057,
  draft-24edks, draft-bqv8qn, draft-d05re5, draft-p2xpr8, draft-rwj4sv,
  draft-1ph14y, draft-f0zbfj, draft-a0jznn, draft-512cjy, draft-gye7sz,
  draft-a0vaya, draft-s07m7g, draft-777g22, draft-n51n2k, draft-5s06ee,
  draft-nep66z

## Drafting Notes

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
