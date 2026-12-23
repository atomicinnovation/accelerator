---
type: "work-item"
id: "PP-1024"
external_id: "PP-1024"
aliases: ["draft-8dr057"]
title: "Fix recurring flakes and schedule time-driven checks"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "story"
priority: "high"
parent: "work-item:PP-1014"
blocks: ["work-item:PP-1021"]
blocked_by: ["work-item:PP-1020", "work-item:PP-1027", "work-item:PP-1015", "work-item:PP-1049", "work-item:PP-1063"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "flakes", "policy-checks", "gate-change"]
last_updated: "2026-12-21T08:58:15+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1024: Fix recurring flakes and schedule time-driven checks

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
`main`. The user is confident in this gate change and has approved it to
be proposed and to proceed. The concrete change is still recorded in the
ledger with its evidence.

## Context

Child of PP-1014, group "Stage 1: tuning what exists". Research
ranked-list
reference: [10]. See the epic for the targets, decision rule and
guardrails this item is judged by.

## Requirements

- Flakes: Vitest RPC, `fetch_doi`/`arxiv_pacing`, design-automation ARIA,
  lexer-differential control, `test_build_runner` reap, entrypoint cold
  cache, Playwright install.
- The "lexer-differential control" and "entrypoint cold cache" flakes may
  be the uplift-gap failure that PP-1047 fixed: a lane running a dev
  binary from `cli/target/debug/` while a concurrent build uplifts it. No
  CI log cited by the PP-1014 research shows "No such file or directory"
  for a `cli/target/debug/` binary: the research cites no log for either
  flake, and the cited runs with failed attempts (49722960117 attempt 1,
  49655686661 attempt 1, 49856472226 attempt 1) failed only in unit and
  E2E jobs. PP-1029 has archived no copies. Both stay on this list, marked
  as possibly that failure.
- Policy checks move to a schedule plus `main` (gate change, approved to
  propose and proceed).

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

- Blocked by: PP-1020, PP-1027, PP-1015, PP-1049
- Blocks: PP-1021

## Drafting Notes

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
