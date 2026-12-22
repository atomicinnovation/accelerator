---
type: "work-item"
id: "PP-1057"
external_id: "PP-1057"
aliases: ["draft-rp218d"]
title: "Tidy the baseline inventory generator's internals"
date: "2026-12-22T10:17:40+00:00"
author: "Toby Clemson"
producer: "accelerator-work"
status: "draft"
kind: "task"
priority: "low"
parent: "work-item:PP-1014"
relates_to: ["work-item:PP-1051"]
source: "work-item:PP-1051"
tags: ["build-system", "ci", "measurement"]
last_updated: "2026-12-22T10:17:40+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1057: Tidy the baseline inventory generator's internals

**Kind**: Task
**Status**: Draft
**Priority**: Low
**Author**: Toby Clemson

## Summary

Make the baseline inventory generator's internals easier to read and to
change, with no change to what it writes. The review of PR #326 (PP-1051)
found these structural points; none changes the committed inventory, its
index or its format, so they were left for a follow-up rather than delaying
the merge.

## Context

PP-1051 built the shared baseline inventory model
(`tasks/shared/ci_timing/baseline_inventory.py`) and its offline generator
(`tasks/shared/baseline_inventory/`, `measure:baseline-inventory`). Its
review (`meta/reviews/prs/326-review-1.md`) raised the items below as minor
or suggestion findings. The format-affecting findings were fixed in the PR
before format 1 shipped.

## Requirements

- Give each private domain constant copied between modules one public home:
  `_OS_ORDER`, `_STEP_DID_NOT_RUN`, `_SUCCEEDED` and the "{leaf} on {os}"
  lane wording.
- Decide which wall time a critical path reports in one place;
  `figures._wall` and `index_document._wall` both decide it today.
- Enforce lane vouching directly rather than as a side effect of
  recomputing each lane's references
  (`tests_and_lanes.refuse_unvouched_lanes`).
- Move the shell tokeniser and the percent-encoding text codec out of the
  shared contract module into modules of their own, and give the contract
  module and the generator package names that do not collide
  (`ci_timing/baseline_inventory.py` and `baseline_inventory/`).
- Give `jobs_not_run`, `regeneration` and `index_document` focused test
  modules of their own, including a test of `_ListedRun.not_run`'s reason
  precedence.
- Consider a cheap tripwire for drift between the committed inventory and
  the record-building code in `tasks/shared/ci_timing/`, such as recording
  the record format version in the index, in place of the manual
  `--check` rerun the README asks for.
- Consider pairing `measure:baseline-inventory` with a
  `measure:baseline-inventory:check` task in place of the `--check` flag,
  as other checks in `mise.toml` are paired, keeping it fenced out of
  `check`, `default` and every workflow.

## Acceptance Criteria

- [ ] Each requirement above is done, or declined with its reason recorded
      on this item.
- [ ] The committed fixture regenerates byte for byte and both format
      digests are unchanged.

## Open Questions

- None yet.

## Dependencies

- Blocked by: none
- Blocks: none

## References

- Review: `meta/reviews/prs/326-review-1.md`
- Plan: `meta/plans/2026-12-21-PP-1051-build-the-baseline-inventory-model-and-generator.md`
