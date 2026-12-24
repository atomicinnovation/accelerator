---
type: "work-item"
id: "PP-1069"
external_id: "PP-1069"
aliases: ["draft-a5nnc7"]
title: "A stale write of the Linear sync state silently drops other items' baselines"
date: "2026-12-24T14:33:47+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "bug"
priority: "medium"
parent: "work-item:PP-167"
relates_to: ["work-item:PP-1046"]
tags: []
last_updated: "2026-12-24T14:33:47+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1069: A stale write of the Linear sync state silently drops other items' baselines

**Kind**: Bug
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

A write of `.accelerator/state/integrations/linear/last-sync.json` can replace
the file with a snapshot that predates entries other runs recorded, so the
baselines of items the writing run never touched vanish without any warning.
The next sync then sees those items as conflicts with no baseline, and keeping
either side needs a manual, evidence-gathering resolution per item.

## Context

Commit `b3ef8df03690` (2026-12-20, promoting PP-1045 and PP-1046) recorded
baselines for both items. Its descendant `e0a278a60260` (2026-12-21, promoting
PP-1047) added the PP-1047 entry, but its version of `last-sync.json` no longer
held the PP-1045 and PP-1046 entries that its own parent carried. Every later
commit inherited the loss.

On 2026-12-24 `accelerator work sync --push-only --target PP-1046` reported
`skip-conflict` for PP-1046, and the same for PP-1045, although Linear's
PP-1046 had not changed since its recorded `remote_updated_at`. Recovering it
meant reading the lost entry back out of history, comparing it against the
issue's `updatedAt` and resolving with `--resolve PP-1046=local`. PP-1045 could
not be recovered that way, because its Linear issue had moved on since the
lost baseline, so it still awaits a human.

The sync state is one JSON document that each run rewrites whole, and it is
committed alongside work items, so it travels through branches, workspaces and
rebases like any other file.

## Requirements

Reproduction (as observed):

1. Run a sync or promotion that records baselines for items A and B and commit
   the state.
2. From a state snapshot that predates A and B, run a promotion of item C and
   commit the state it writes.
3. Run `accelerator work sync --push-only --target A`.

Expected: the write in step 2 either keeps the A and B entries it did not
touch, or refuses (or loudly warns) because it would lose them; step 3 then
finds A's baseline.

Actual: the write in step 2 silently drops A and B; step 3 reports
`skip-conflict` for A, and `--resolve A=local` has no effect under
`--push-only`.

The fix must:

- detect or prevent a sync-state write that loses entries for items the
  writing run did not reconcile;
- leave intended removals (for example, an item the run deliberately
  retires or relinks) working as they do today.

## Acceptance Criteria

- [ ] Given a sync state on disk holding entries for A and B, when a run that
      reconciles only C writes the state, then the written state still holds
      the A and B entries unchanged.
- [ ] Given a run whose in-memory state was loaded before another run recorded
      entries for A and B, when it writes the state, then it either merges
      those entries in or refuses with an error naming A and B, and never
      writes a state lacking them silently.
- [ ] Given a run that deliberately removes C's entry, when it writes the
      state, then C's entry is gone and no warning or refusal is raised.
- [ ] Given a committed sync state whose entries are a strict subset of its
      parent commit's for items the change did not touch, when the repository
      check runs, then it fails naming the dropped entries.

## Open Questions

- How did `e0a278a60260` come to write a pre-`b3ef8df03690` snapshot: a run
  that loaded the state before the earlier commit landed in its working copy,
  a workspace whose working copy was stale, or a hand-resolved merge of the
  single-line JSON file?
- Is the right guard in the writer (merge against what is on disk at write
  time), in a repository check over committed history, or both?
- Should `--resolve <id>=local` be honoured under `--push-only`? Today a
  push-only conflict decides `skip-conflict` rather than prompting, so the
  order is silently ignored and the resolution needs a bidirectional run.

## Dependencies

- Blocked by: none
- Blocks: none

## Assumptions

- The loss happened in the writer's whole-file rewrite rather than in a VCS
  merge; if a merge dropped the entries, the fix belongs in how the file is
  serialised for merging (for example one entry per line) rather than in the
  writer.

## Technical Notes

- The sync state is written by the sync and promote runs in
  `cli/work-adapters/src/sync/` and `cli/work-cli/src/`; `decide` in
  `cli/work/src/sync/decide.rs` maps a push-only conflict to
  `Action::SkipConflict`, which is why `--resolve` is not consulted there.
- The file is a single line of JSON, so any concurrent change to it conflicts
  as a whole in a VCS merge.

## Drafting Notes

- Treated the item as a bug against the sync-state writer, with the ignored
  `--resolve` under `--push-only` captured as an open question rather than a
  requirement, since it is a separate usability gap the incident exposed.
- Placed it under PP-167, the open work item synchronisation epic, which holds
  earlier sync defects such as PP-880.
- Related it to PP-1046 because that item's lost baseline is where the defect
  surfaced.

## References

- Related: PP-1046, PP-1045, PP-1047
- Evidence: commits `b3ef8df03690` and `e0a278a60260`
