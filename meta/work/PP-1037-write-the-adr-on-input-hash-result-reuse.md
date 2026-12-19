---
type: "work-item"
id: "PP-1037"
external_id: "PP-1037"
aliases: ["draft-p2ry6x"]
title: "Write the ADR on input-hash result reuse"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "task"
priority: "medium"
parent: "work-item:PP-1014"
blocks: ["work-item:PP-1018", "work-item:PP-1035"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "adr", "result-reuse"]
last_updated: "2026-12-16T23:01:50+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1037: Write the ADR on input-hash result reuse

**Kind**: Task
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

Decide, as an ADR, how CI reuses a known result by hashing a suite's
declared inputs. It gates [16] and the input-hash variant of [6].

## Context

Child of PP-1014, group "Stage 3: reusing known results". Research
ranked-list
reference: [16] / [6]. See the epic for the targets, decision rule and
guardrails this item is judged by.

## Requirements

- Covers undeclared inputs and false skips, with the full run on `main` as
  the mitigation.
- Merge commits stay; pull requests need not be up to date with `main`.

## Acceptance Criteria

Skeleton; detailed criteria are left to `/refine-work-item`.

- [ ] An ADR on input-hash result reuse is written and decided by the
      user.

## Open Questions

- None yet.

## Dependencies

- Blocked by: none
- Blocks: PP-1018, PP-1035

## Drafting Notes

- A task to write the ADR, not a spike: the epic names the ADR as its
  deliverable.

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
