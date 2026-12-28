---
type: "work-item"
id: "PP-1022"
external_id: "PP-1022"
aliases: ["draft-6vrc83"]
title: "Redesign or remove release-guard"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "story"
priority: "high"
parent: "work-item:PP-1014"
blocks: ["work-item:PP-1021", "work-item:PP-1041", "work-item:PP-1031"]
blocked_by: ["work-item:PP-1039", "work-item:PP-1043", "work-item:PP-1020", "work-item:PP-1027", "work-item:PP-1015", "work-item:PP-1049", "work-item:PP-1063", "work-item:draft-scdk7m"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "release-guard", "gate-change"]
last_updated: "2026-12-27T04:30:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1022: Redesign or remove release-guard

**Kind**: Story
**Status**: Draft
**Priority**: High
**Author**: Toby Clemson

## Summary

Inside both integration jobs, release-guard's two LTO release builds set
the job's length, yet it caught nothing in three months. Redesign or
remove it so pull requests do not pay for them, for example a minimal
canary crate plus per-package release checks. Its low risk relies on the
prerelease's real marker scan staying. Expected saving: 8–11 min ubuntu,
8–16 min macOS on the integration critical path.

**Gate change**: Redesigning or removing release-guard; moving it to
`main` and nightly is also a gate change. The user is confident in this
gate change and has approved it to be proposed and to proceed once the
timing experiment (PP-1043) has run. The concrete design is still
recorded in the ledger with its evidence.

## Context

Child of PP-1014, group "Stage 1: tuning what exists". Research
ranked-list
reference: [3]. See the epic for the targets, decision rule and
guardrails this item is judged by.

## Requirements

- Options from the research: (a) make it visible first; (b) a canary crate
  under the same release profile and marker mechanism plus per-package
  `cargo check --release`; (c) share one release target dir with
  fixture-size; (d) its own parallel job.
- The prerelease's real marker scan stays.

## Acceptance Criteria

Skeleton; detailed criteria are left to `/refine-work-item`.

- [ ] Pull requests no longer pay for two LTO release builds, shown by the
      decision rule.
- [ ] Any gate change is approved by the user and recorded in the ledger
      with what replaces it and the baseline tests it covers.

## Open Questions

- None yet.

## Dependencies

- Blocked by: PP-1039, PP-1043, PP-1020, PP-1027,
  PP-1015, PP-1049, draft-scdk7m (its next macOS slug)
- Blocks: PP-1021, PP-1041, PP-1031

## Drafting Notes

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
- Timing experiment findings (E1): `meta/work/PP-1043-run-the-release-guard-timing-experiment-e1.md`,
  Findings, "After PR #335" (where the lane's time goes, what it costs
  each pull request in runner time, and the job's distance from the
  critical path, which bear on options (b) and (d)), and "Thin LTO,
  before PR #335 (history)", "PP-1022's options (a)–(d)"
