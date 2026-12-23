---
type: "work-item"
id: "PP-1018"
external_id: "PP-1018"
aliases: ["draft-512cjy"]
title: "Skip suites whose inputs a pull request did not change"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "story"
priority: "medium"
parent: "work-item:PP-1014"
blocked_by: ["work-item:PP-1021", "work-item:PP-1037", "work-item:PP-1020", "work-item:PP-1027", "work-item:PP-1015", "work-item:PP-1049", "work-item:PP-1063"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "result-reuse", "test-selection", "gate-change"]
last_updated: "2026-12-21T08:58:15+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1018: Skip suites whose inputs a pull request did not change

**Kind**: Story
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

Skip a suite whose inputs a pull request did not change, by path or input
hash, with the full set on `main` and a pull-request label that disables
skipping. Required for stage 3's 3–5 minute target; most suites would be
skipped on a typical pull request.

**Gate change**: Skipping suites on pull requests (L effort, ADR-level).
The user needs to be convinced: no implementation starts until a
persuasive evidence case has been presented to the user and accepted.

## Context

Child of PP-1014, group "Stage 3: reusing known results". Research
ranked-list
reference: [16]. See the epic for the targets, decision rule and
guardrails this item is judged by.

## Requirements

- Path-based skipping belongs in job- or task-level conditions;
  workflow-level path filters leave `CI passed` pending.
- Before any implementation, present the evidence case:
  - the measured saving on skipping and full-suite runs, from experiments
    under the decision rule
  - a mapping from each suite to the inputs that decide it, and from every
    baseline test to where it still runs, showing no coverage is lost on
    `main`
  - an analysis of past failures: which ones a skipping run would have
    missed, and how late `main` would have caught them

## Acceptance Criteria

Skeleton; detailed criteria are left to `/refine-work-item`.

- [ ] The user has accepted the evidence case before implementation
      starts.
- [ ] Skipping runs meet stage 3's target with full-suite runs still under
      8 minutes.
- [ ] The label makes every suite run.
- [ ] The full set still runs on `main`.

## Open Questions

- Refinement (epic): may become a child epic; its criteria include that
  the label makes every suite run.

## Dependencies

- Blocked by: PP-1021, PP-1037, PP-1020, PP-1027,
  PP-1015, PP-1049, whose coverage check gives the evidence case its
  mapping from every baseline test to where it still runs
- Blocks: none

## Drafting Notes

- Kept as a story for now; the epic leaves the move to a child epic to
  refinement.

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
