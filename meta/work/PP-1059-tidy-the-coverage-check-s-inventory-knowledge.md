---
type: "work-item"
id: "PP-1059"
external_id: "PP-1059"
aliases: ["draft-2w66ym"]
title: "Tidy the coverage check's inventory knowledge"
date: "2026-12-22T11:09:14+00:00"
author: "Toby Clemson"
producer: "accelerator-work"
status: "draft"
kind: "task"
priority: "low"
parent: "work-item:PP-1014"
relates_to: ["work-item:PP-1049", "work-item:PP-1057"]
source: "work-item:PP-1049"
tags: ["build-system", "ci", "measurement"]
last_updated: "2026-12-22T11:09:14+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1059: Tidy the coverage check's inventory knowledge

**Kind**: Task
**Status**: Draft
**Priority**: Low
**Author**: Toby Clemson

## Summary

Give the coverage check's knowledge of the baseline inventory one home
each, with no change to what `measure:check-coverage` reports. The review
of PR #327 (PP-1049) found inventory knowledge re-derived in several
modules; none of it changes the judgement, so it was left for a follow-up
rather than delaying the merge.

## Context

PP-1049 built `tasks/shared/baseline_coverage/` over the shared inventory
model `tasks/shared/ci_timing/baseline_inventory.py`. Its review
(`meta/reviews/prs/327-review-1.md`) raised the structural findings below.
The small, local findings were fixed in the PR.

## Requirements

- Move the inventory queries in `places.py` (`baseline_places`,
  `baseline_pipelines`, `place_of`) into the shared inventory model, and
  decide whether its `Place` should be the shared model's venue rather
  than a second model of the same idea.
- Share one checkout-history adapter and refusal between
  `baseline_coverage/wiring.py` and `baseline_inventory/wiring.py`.
- Give each piece of inventory knowledge written in more than one module a
  single home: the runs the inventory drew from (`coverage_document.py`,
  `observations.py`, partly `runs.py`), the order of places (`references.py`,
  `checks.py`, `coverage_document.py`), a reference's lane (a
  `TestReference.lane` in place of `LaneKey(leaf=..., os=...)` at each
  use), and the `_PIPELINES` phrase (`places.py`, `gate_changes.py`).
- Gather a ledger's malformed entries without appending to a list shared
  across a comprehension in `parse_gate_changes`.

## Acceptance Criteria

- [ ] Each requirement above is done, or declined with its reason recorded
      on this item.
- [ ] The coverage report and document golden fixtures are unchanged.

## Open Questions

- None yet.

## Dependencies

- Blocked by: none
- Blocks: none

## References

- Review: `meta/reviews/prs/327-review-1.md`
- Plan: `meta/plans/2026-12-21-PP-1049-check-coverage-against-the-baseline-inventory.md`
