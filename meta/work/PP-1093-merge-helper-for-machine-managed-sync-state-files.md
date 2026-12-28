---
type: "work-item"
id: "PP-1093"
external_id: "PP-1093"
aliases: ["draft-qfeeh6"]
title: "Merge Helper for Machine-Managed Sync State Files"
date: "2026-12-28T18:09:17+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "story"
priority: "medium"
parent: "work-item:PP-167"
relates_to: ["work-item:PP-1069"]
tags: []
last_updated: "2026-12-28T18:09:17+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1093: Merge Helper for Machine-Managed Sync State Files

**Kind**: Story
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

Provide a merge helper (or VCS merge driver) for the tracker sync records, so
that when two PRs both change them the second PR merges without a hand rebase
and no item's entry is lost.

## Context

The tracker sync state, for example
`.accelerator/state/integrations/linear/last-sync.json`, is one line of JSON
holding an entry per item, committed alongside work items. Any two branches
that each sync or promote an item change that single line, so every second PR
conflicts on the whole file and needs a hand rebase. Hand-resolving a
single-line JSON document is error-prone, and PP-1069 records baselines
silently lost from this file.

## Requirements

- Merge two sides' sync-state files entry by entry: keep entries added on
  either side, take a changed entry from the side that changed it, and report a
  true conflict only when both sides changed the same item's entry
  differently.
- Work for git, and for jj where it resolves through the same mechanism, with
  setup that a repository can enable (for example via `.gitattributes` and a
  CLI subcommand).
- Cover every tracked machine-managed sync record under
  `.accelerator/state/integrations/` (at least `last-sync.json`).

## Acceptance Criteria

- [ ] Given a base state and two branches that each add a different item's
      entry, when they are merged with the helper, then the result holds both
      entries and no conflict is reported.
- [ ] Given two branches that change different items' entries, when merged,
      then each change is kept.
- [ ] Given two branches that change the same item's entry differently, when
      merged, then the helper reports a conflict naming that item and writes no
      silently chosen value.
- [ ] Given one branch removes an item's entry the other did not touch, when
      merged, then the entry is removed.
- [ ] Given the documented setup applied to a clone, when the second of two
      PRs that both sync items has its branch updated onto the first, then the
      sync-state file merges with no manual edit.

## Open Questions

- Is a merge driver enough, or should the file instead be serialised one entry
  per line (or one file per item) so ordinary line merges succeed? GitHub's
  mergeability check and merge button never run custom merge drivers, and a
  driver needs per-clone `git config`, so only a re-serialisation would let
  the second PR merge on GitHub without a local branch update.
- How should the top-level `timestamp` field be merged (for example, the later
  of the two)?
- Does jj honour git merge drivers, or does it need its own resolution path?

## Dependencies

- Blocked by: none
- Blocks: none

## Assumptions

- "Tracker sync records" means the committed files under
  `.accelerator/state/integrations/<tracker>/`, not the gitignored ones
  (`viewer.json`, `.refresh-meta.json`, `.lock/`).

## Technical Notes

- The sync state is written by the sync and promote runs in
  `cli/work-adapters/src/sync/` and `cli/work-cli/src/`.
- PP-1069 covers the writer dropping entries; this item covers VCS merges of
  the file. Either fix alone leaves the other path open.

## Drafting Notes

- Related this to PP-1069 and placed it under PP-167 (Work Item
  Synchronisation Enhancements) rather than treating it as a duplicate: PP-1069
  is about a stale write, not about merging.
- Extracted from source documents without interactive enrichment.
  Acceptance criteria, dependencies, and kind may need refinement before
  promoting from `draft` to `ready`.

## References

- Source: `~/.local/share/accelerator/coordinator/skill-design/core-skill-improvements.md` (item 8)
- Related: PP-1069, PP-167
