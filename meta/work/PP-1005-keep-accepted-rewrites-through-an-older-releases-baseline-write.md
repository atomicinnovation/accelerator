---
type: "work-item"
id: "PP-1005"
external_id: "PP-1005"
aliases: ["draft-a36xw0"]
title: "Keep accepted rewrites through an older release's baseline write"
date: "2026-11-24T22:29:18+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "story"
priority: "medium"
relates_to: ["work-item:PP-906"]
tags: []
last_updated: "2026-12-24T12:00:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1005: Keep accepted rewrites through an older release's baseline write

**Kind**: Story
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

As someone who syncs work items with teammates on different releases, I want
an older release's baseline write to leave what this release recorded in
place, so that a rewrite I accepted does not have to be accepted again.

The audit this item first asked for is no longer needed: PR #264 made the
ordinary `work sync` do it. What is left is the loss that sync cannot repair.

## Context

Two gaps came out of the first review of PR #264 (PP-906): marks an older
release drops, and issues Linear rewrote before the upgrade. The second
review closed both. A baseline entry now records that the tracker kept the
last push's meaning (`"rewritten_on_push": false`), and an entry that
records nothing is read and judged by the next `work sync`. An older release
drops the key when it writes the entry, so its loss leads to a new
judgement.

Two things are still lost on such a write, because no read of the tracker
can recover them:

- **Acceptances.** A rewrite accepted with `--accept-rewrite` warns again
  until it is accepted again.
- **Unknown keys** a later release added to the entry.

A release before PP-906 carries an entry whose `digest_recipe` it does not
support unchanged (`Entry::Unsupported`), so an entry written under a new
recipe would keep its mark, its acceptance and its unknown keys through that
release's writes. The cost is that the older release cannot classify the
item: it reports `unsupported-recipe` and neither reads nor writes it until
it is upgraded. That option was not weighed when the mark was designed.

## Requirements

- Decide whether an entry that holds an accepted rewrite, or every entry,
  is written under a new digest recipe, against leaving the loss as the
  CHANGELOG describes it. Record the decision and its reason.
- If a new recipe is chosen, this release still reads recipe 1, and the
  CHANGELOG says that a teammate on an older release sees
  `unsupported-recipe` until they upgrade.

## Acceptance Criteria

- [ ] The decision is recorded, with the number of releases still in use
  that would be locked out of the affected items.
- [ ] If a new recipe is chosen: given an entry with an accepted rewrite,
  when a release before PP-906 writes the baseline, then the entry is
  byte-identical afterwards.
- [ ] If a new recipe is chosen: given a recipe-1 baseline, when this release
  syncs, then no item is re-pushed or reported as changed.

## Open Questions

- Is an accepted rewrite common enough for the lock-out to be worth it?
- Should this item be closed instead, once every teammate has upgraded?

## Dependencies

- Blocked by: PP-906 (the `rewritten_on_push` record).

## Assumptions

- The first sync after the upgrade makes one request per linked item, about
  465 on the `PP` corpus. Later syncs read only what changed.

## Drafting Notes

- Re-scoped and renamed on 2026-12-24. It was "Audit Linear issues for
  rewrites left unmarked", an opt-in `work sync --audit-rewrites`.

## References

- Related: PP-906
- PR #264 second review: D-01, P-mark-07, R1-01, R1-04 and R1-14
- `meta/reviews/prs/264-review-1.md`
