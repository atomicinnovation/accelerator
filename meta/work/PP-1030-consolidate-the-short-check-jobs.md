---
type: "work-item"
id: "PP-1030"
external_id: "PP-1030"
aliases: ["draft-d05re5"]
title: "Consolidate the short check jobs"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "task"
priority: "medium"
parent: "work-item:PP-1014"
blocked_by: ["work-item:PP-1020", "work-item:PP-1027", "work-item:PP-1015", "work-item:PP-1063"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "job-demand"]
last_updated: "2026-12-16T23:01:50+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1030: Consolidate the short check jobs

**Kind**: Task
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

Each pull-request run asks for 15 jobs against a 20-job organisation
limit. Consolidate the seven sub-2-minute check jobs into one or two jobs
with separate steps. Expected saving: less queueing, about 30–60 s setup
per removed job.

## Context

Child of PP-1014, group "Stage 1: tuning what exists". Research
ranked-list
reference: [14]. See the epic for the targets, decision rule and
guardrails this item is judged by.

## Requirements

- Keep separate steps; update `CI passed` and `test_workflows.py`.

## Acceptance Criteria

Skeleton; detailed criteria are left to `/refine-work-item`.

- [ ] Per-run job demand falls with every check still running.

## Open Questions

- None yet.

## Dependencies

- Blocked by: PP-1020, PP-1027, PP-1015
- Blocks: none
- Coupled: PP-1050 judges a `main` run on its `prerelease` and every job it
  needs. Merging check jobs the prerelease needs changes which jobs are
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
