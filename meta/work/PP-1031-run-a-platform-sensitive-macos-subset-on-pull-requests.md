---
type: "work-item"
id: "PP-1031"
external_id: "PP-1031"
aliases: ["draft-f0zbfj"]
title: "Run a platform-sensitive macOS subset on pull requests"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "story"
priority: "medium"
parent: "work-item:PP-1014"
blocked_by: ["work-item:PP-1022", "work-item:PP-1020", "work-item:PP-1027", "work-item:PP-1015", "work-item:PP-1049", "work-item:PP-1063"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "macos", "gate-change"]
last_updated: "2026-12-21T08:58:15+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1031: Run a platform-sensitive macOS subset on pull requests

**Kind**: Story
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

Run only the platform-sensitive macOS subset on pull requests, pushing
tests down from integration to unit level, with the full macOS set on
`main`. Expected saving: macOS integration from about 30 to about 8–10
min, freeing macOS slots.

**Gate change**: Running a subset of macOS tests on pull requests. The
user needs to be convinced: no implementation starts until a persuasive
evidence case has been presented to the user and accepted.

## Context

Child of PP-1014, group "Stage 2: restructuring jobs, builds and caches".
Research ranked-list
reference: [19]. See the epic for the targets, decision rule and
guardrails this item is judged by.

## Requirements

- Narrower than the rejected "macOS on `main` only".
- Before any implementation, present the evidence case:
  - the measured saving on macOS integration and on the critical path,
    from experiments under the decision rule
  - a mapping from every baseline macOS test to where it still runs, on
    pull requests, at unit level or on `main`, showing no macOS coverage
    is lost
  - an analysis of past macOS-only failures: which ones the subset would
    have missed on a pull request, and how late `main` would have caught
    them

## Acceptance Criteria

Skeleton; detailed criteria are left to `/refine-work-item`.

- [ ] The user has accepted the evidence case before implementation
      starts.
- [ ] Every baseline macOS test still runs on macOS, on pull requests or
      on `main`, unless an approved gate change removes it.
- [ ] The approved change is recorded in the ledger with its baseline
      mappings.

## Open Questions

- None yet.

## Dependencies

- Blocked by: PP-1022, PP-1020, PP-1027, PP-1015, PP-1049, whose
  coverage check gives the evidence case its mapping from every baseline
  test to where it still runs
- Blocks: none

## Drafting Notes

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
