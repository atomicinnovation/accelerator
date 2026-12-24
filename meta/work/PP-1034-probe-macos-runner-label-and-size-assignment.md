---
type: "work-item"
id: "PP-1034"
external_id: "PP-1034"
aliases: ["draft-m7ehee"]
title: "Probe macOS runner label and size assignment"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "spike"
priority: "low"
parent: "work-item:PP-1014"
blocked_by: ["work-item:PP-1020", "work-item:PP-1015"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "macos", "runners", "experiments"]
last_updated: "2026-12-21T10:09:46+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1034: Probe macOS runner label and size assignment

**Kind**: Spike
**Status**: Draft
**Priority**: Low
**Author**: Toby Clemson

## Summary

`macos-latest` comes with 3 or 5 CPUs; macOS integration takes a median of
30.7 min on 3 and 12.1 on 5. Find which label gets 5 CPUs and whether it
varies by time of day. Potential saving: 15+ min on macOS integration.

## Context

Child of PP-1014, group "Stage 1: tuning what exists". Research
ranked-list
reference: [15]. See the epic for the targets, decision rule and
guardrails this item is judged by.

## Requirements

- Stay on arm64 runners and free-plan labels.

## Acceptance Criteria

Skeleton; detailed criteria are left to `/refine-work-item`.

- [ ] The findings on label and size assignment are recorded in the
      ledger.

## Open Questions

- None yet.

## Dependencies

- Blocked by: PP-1020, PP-1015
- Blocks: none
- Changes no runner label in `main.yml` before PP-1027's baseline
  cut-off, so the baseline runs all ran on the labels it describes.

## Drafting Notes

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
