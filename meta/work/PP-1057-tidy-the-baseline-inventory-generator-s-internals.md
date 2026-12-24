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
last_updated: "2026-12-23T00:31:48+00:00"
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

The review of PR #329 (PP-1027, `meta/reviews/prs/329-review-1.md`) added
these structural points, also left for this follow-up:

- Give the run checks one argument in place of the four-argument
  `RunsCheck` signature (`verification.py`), a data clump that many checks
  only partly use and that `window_rules._RuleEvidence` already bundles.
- Make the merged-marker lookup public on `RecordedChoices` in place of
  rebuilding it in three places (`window.py`), and make "does the run's
  ancestry contain the marker" a `RunAncestry` query in place of the
  comprehension in `window.py` and `window_rules.py`.
- Take the live `CommitAncestry` port out of `CopiedRuns`, so that
  `refuse_earlier_opening_runs` no longer queries git from what reads as a
  pure check.
- Drop the stored `file` field of each `test_files` entry, which is fully
  derived from the leaf and the inventory's name, yet must match exactly.
  This changes the inventory's format, so it needs a new
  `INVENTORY_FORMAT_VERSION` once format 2 is merged.
- Split `saved_evidence.py` into the copies root's layout, the
  listing-request grammar and the listings' value types (`ListingScope`,
  `DateRange`, `PullRequest`), so that `window.py` and
  `index_document.py` no longer depend on the I/O module for value types.
- Naming and shape: `InventoryTexts` and `texts()` carry bytes, not text;
  `write_inventory_texts` takes an inventory path whose name it ignores;
  `inventory_texts` pairs leaves with files by zipping against a dict's
  insertion order; `window.py` indexes a positional `(fix, name, merge)`
  tuple as `each[2]` and names a `CommitAncestry` `port`;
  `window_rules._RuleEvidence` is bound to `facts` and holds a field named
  `evidence`, which clashes with `SavedEvidence`; and
  `index_document._improvement` also renders the cut-off, the listings and
  the slices.
- Present the recorded-choices format in `tasks/README.md` as a field
  table in place of one long paragraph.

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
- Review: `meta/reviews/prs/329-review-1.md`
- Plan: `meta/plans/2026-12-21-PP-1051-build-the-baseline-inventory-model-and-generator.md`
