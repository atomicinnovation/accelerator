---
type: "work-item"
id: "draft-8dr057"
title: "Fix recurring flakes and schedule time-driven checks"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "story"
priority: "high"
parent: "work-item:PP-1014"
blocks: ["work-item:draft-6aywba"]
blocked_by: ["work-item:draft-69g05w", "work-item:draft-bq6fn3", "work-item:draft-0fgbcx"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "flakes", "policy-checks", "gate-change"]
last_updated: "2026-12-16T23:01:50+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# draft-8dr057: Fix recurring flakes and schedule time-driven checks

**Kind**: Story
**Status**: Draft
**Priority**: High
**Author**: Toby Clemson

## Summary

Flakes and time-driven policy checks (npm audit, RUSTSEC, review-by dates)
failed about 200 pull-request jobs in three months unrelated to the
change. Fix the recurring flakes the research names, and move the
time-driven checks to a schedule plus `main`.

**Gate change**: Moving time-driven policy checks to a schedule plus
`main`. Proposed for the user's decision, never made unilaterally.

## Context

Child of PP-1014, group "Stage 1: tuning what exists". Research
ranked-list
reference: [10]. See the epic for the targets, decision rule and
guardrails this item is judged by.

## Requirements

- Flakes: Vitest RPC, `fetch_doi`/`arxiv_pacing`, design-automation ARIA,
  lexer-differential control, `test_build_runner` reap, entrypoint cold
  cache, Playwright install.
- Policy checks move to a schedule plus `main` (gate change).

## Acceptance Criteria

Skeleton; detailed criteria are left to `/refine-work-item`.

- [ ] Over the 30 days before the epic closes, no pull-request job fails
      because of a time-driven policy check or a named recurring flake,
      except where the user declined the gate change (epic criterion).

## Open Questions

- Refinement (epic): to be split into the flake fixes and the gate change.
- Deferred from the epic: the procedure that attributes a failure to a
  flake or a time-driven check, and the minimum number of pull-request
  runs the 30-day window needs.

## Dependencies

- Blocked by: draft-69g05w, draft-bq6fn3, draft-0fgbcx
- Blocks: draft-6aywba

## Drafting Notes

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
