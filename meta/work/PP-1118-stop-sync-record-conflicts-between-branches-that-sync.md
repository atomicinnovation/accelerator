---
type: "work-item"
id: "PP-1118"
external_id: "PP-1118"
aliases: ["draft-qjbs7m"]
title: "Stop Sync Record Conflicts Between Branches That Sync Different Items"
date: "2026-12-30T06:43:12+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "story"
priority: "high"
parent: "work-item:PP-167"
relates_to: ["work-item:PP-1093", "work-item:PP-978", "work-item:PP-1005", "work-item:PP-963", "work-item:PP-876", "work-item:PP-919", "work-item:PP-965"]
tags: ["sync", "baseline", "migration"]
last_updated: "2027-01-01T20:48:57+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
blocks: ["work-item:PP-1069"]
---
# PP-1118: Stop Sync Record Conflicts Between Branches That Sync Different Items

**Kind**: Story
**Status**: Draft
**Priority**: High
**Author**: Toby Clemson

## Summary

As a maintainer with several pull requests open at once, I want branches that
sync different work items to merge without a conflict in the tracker sync
record, so that merging one pull request no longer forces a hand rebase and a
new CI run on every other one.

The sync record is `<integrations>/<tracker>/last-sync.json`, one per tracker
(Jira, Linear and Shortcut). From this story on, the CLI writes each item's
entry to a file of its own and leaves an entry alone when nothing but its time
would change. It goes on reading the old document, so no project has to
migrate.

## Context

The record holds one *entry* per work item: digests of its local and remote
content at its last sync, and the times. It is committed beside the work items.
The CLI writes it as one line of JSON, here called the *old document*, so any
two branches that each sync an item change the same line and conflict.

On 2027-01-01 this repository's record held 548 entries in 386 kB. Pull
requests #420, #423, #424, #426, #431 and #432 each conflicted in this file
within two days. Each time the branch had to be restacked, which costs a full
CI run. The conflicts carry no information: of the last 44
merged pull requests that changed the record, 43 changed between 1 and 15
entries.

Two things make branches collide:

- **The layout.** One line per item is not enough. Trials on the real record
  showed that changes to neighbouring lines still conflict, and new items take
  consecutive keys, so neighbours are the usual case. One file per item merged
  and rebased cleanly in every trial with different items.
- **Times that move without a change.** A *whole-corpus* sync (`work sync` with
  no `--target`) moves the document's `timestamp`, and a run moves
  `local_synced_at`, the time of an item's last sync, for every item that
  matches the tracker. One such sync rewrote 498 entries in which nothing else
  had changed. No layout can merge that with another branch's change.

The maintainer decided on 2027-01-01 to do this story before PP-1122.

## Requirements

**Layout**

- Each entry is a file of its own in a directory per tracker,
  `<integrations>/<tracker>/last-sync/<id>.json`, holding one line of JSON with
  the same keys as today. The record holds no value shared between items.
- Two IDs that differ only in letter case name the same file, on every file
  system. An ID that is not one plain file name is refused when its entry would
  be written, so that no ID can lead to a write outside the record.

**Writing**

- A write touches only the files of the items it is about, and is atomic for
  each.
- An entry is left as it is when only its `local_synced_at` would change.
- When one entry cannot be written, the run still writes the others, and
  reports a `baseline-set` failure that names the path, as today.
- An entry file that cannot be read, such as one holding conflict markers,
  counts as no entry for that item alone. A warning names its path, and the
  next write of that item replaces it.

**The old document**

- The CLI reads both. An item's own file wins. Without one, its entry in the
  old document counts.
- No command adds or updates an entry in the old document. An entry leaves it
  only when that entry is removed: a re-key, an adoption, or a push that failed
  and may have been applied.
- No command refuses to run because an old document is present, and none
  converts it.

**What follows the new place**

- Everything that reads or writes the record: `work sync`, `work list`,
  `work create --push`, `work promote`, `work update --push`,
  `work update --accept-rewrite`, `work rekey`, and the realignment that
  migrations 0008 and 0012 run.
- The text of the `sync-work-items` and `list-work-items` skills.
- `approved_diff.py`, which this repository's local skills use. It names
  `last-sync.json` as the one path that may change without ending an approval,
  and has to allow the new directory too.
- The changelog, which says where entries now go, and that an older release
  reads and writes the old document alone. Until everyone has upgraded, an item
  synced by both releases can be reported as in conflict when it is not.

**Out of scope**

- Moving the entries that are still in the old document, and dropping the code
  that reads it: a follow-on, described under Dependencies.
- What a sync decides, pushes, pulls or reports.
- A merge helper or merge driver (PP-1093).
- The check over committed history that PP-1069 asks for.

## Acceptance Criteria

**Merging**

- [ ] Given two runs that start from the same record and each sync a different
      item (two existing ones, and in a second case two new ones with
      consecutive keys), when both have finished, then the sets of record files
      they changed have no path in common.
- [ ] Given the results of those runs on two branches of a jj repository, when
      they are merged, and in a second case one is rebased onto the other, then
      there is no conflict and both entries are present. Given instead two runs
      that change the same item's entry differently, then the conflict is in
      that item's file alone. This is checked once by hand with the built CLI,
      and the result goes in the pull request's description.

**Writing**

- [ ] Given a record in which every entry holds a verdict on its last push, and
      no local or remote change since the last sync, when a whole-corpus sync
      runs, and in a second case a targeted one, then no file of the record
      changes.
- [ ] Given a whole-corpus sync in which one item changed, when it finishes,
      then that item's file is the only file of the record that changed.
- [ ] Given an item whose entry a sync left untouched, when the item is edited
      afterwards, then `work sync --preview` reports the local change.
- [ ] Given an unsynced item with a leftover entry, when a run finishes that did
      nothing for it, then its entry is unchanged.
- [ ] Given no record at all, when `work create --push`, `work promote`,
      `work update --push` and a targeted `work sync` each run on one item, then
      its entry is in its own file and there is no `last-sync.json`.
- [ ] Given a run that writes three entries, of which the second write fails,
      then the first and third are saved, the second is as it was, and the run
      reports `baseline-set` with the second's path.
- [ ] Given an entry file that holds conflict markers, when `work list`,
      `work sync --preview` and `work sync` run, then stderr names its path and
      every other item has the state it would have had. When that item's two
      sides agree, then `work sync` writes it a whole entry.
- [ ] Given a synced item, when `work rekey` gives it a new ID, then its entry
      is under the new ID with its values unchanged, and none is under the old
      ID. When the process is killed while the entry moves, then running
      `work rekey` again ends in the same state.
- [ ] Given IDs under `{number:04d}`, `{key}-{number:04d}` and `{tracker}` (a
      Jira, a Linear and an `sc-` key), when their items are synced, then each
      entry is read back under its own ID. An entry written under `PP-12` is
      used for `pp-12`, and only one file exists.
- [ ] Given an item whose ID is `..` or holds a path separator, when its entry
      would be written, then the write fails naming the ID, and no file is
      written for it.

**The old document**

- [ ] Given only an old document, when `work list` and `work sync --preview`
      run, then each item has the state the CLI gave it before this story, for
      entries of every kind: with a digest recipe, without one, under an unknown
      one, and with a rewrite mark.
- [ ] Given an old document that holds entries for items A and B, when A is
      synced with a change, then A's entry is in its own file, the old document
      is byte for byte unchanged, and B is still judged by its entry there.
- [ ] Given an entry for an item in both places that differ, then the item is
      judged by its own file.
- [ ] Given an item whose entry is in the old document, and in a second case in
      both places, when its entry is removed (by a re-key, an adoption, or a
      push that failed and may have been applied), then neither place holds one
      under that ID, and every other entry is unchanged.
- [ ] Given an old document and migrations 0008 and 0012 pending, when
      `accelerator migrate` rewrites a synced item, then the item is still
      reported as synced, and an item with an earlier local edit is still
      reported as changed.

**Documents and local skills**

- [ ] The two skills name the new directory, and name `last-sync.json` only as
      the old document. The changelog says what Requirements asks of it.
- [ ] Given an approved pull request, when a later commit changes only files of
      the record, in either place, then `approved_diff.py` names no path that
      the approval does not cover.

## Open Questions

None. The coordinator of the run answered the two that stood here, on the
maintainer's behalf, on 2027-01-01:

1. Which layout? One file per item in a directory per tracker. One line per
   item leaves neighbouring items in conflict, and GitHub runs no merge driver
   that could repair it.
2. May a run leave `local_synced_at` alone on an unchanged item? Yes. The time
   only lets a run skip hashing a file that was not touched since. An older
   time costs a hash and cannot hide an edit.

## Dependencies

- Blocked by: none.
- Blocks:
  - PP-1122, the sync just before a merge. Its plan drops its first phase, the
    merge of two records, once this has shipped. Its file is not on `main` yet,
    so the frontmatter does not name it.
  - PP-1069, a stale whole-file write that drops entries. That can no longer
    happen in the CLI, so only its check over committed history remains.
- Takes over, to close when this story closes:
  - PP-978, whose question is answered by "it does not move".
  - PP-965, which decides when a run may move `local_synced_at`. No run moves it
    on an item that it did not record.
- A follow-on, not yet raised: a migration that moves the entries still in the
  old document to files and deletes it, and then the end of the code that reads
  it. Nothing depends on it. It is raised when this story closes, and waits
  until no open branch changes the old document.
- Coordinates with:
  - PP-919, which removes support for entries with no digest recipe. Its
    criteria name `last-sync.json`.
  - PP-876, field mapping in both directions, which adds keys to an entry.
    Whichever lands second takes on the other's shape.
  - PP-1093, the deferred merge helper, and PP-1005, on what an older release
    drops when it rewrites an entry. This story may remove the need for both.
- Upgrade: the workspaces that sync this repository should take the release soon
  after each other. Two branches whose workspaces are still on an older release
  go on conflicting with each other, and with no one else.

## Assumptions

- git, and with it GitHub's merge, never reports a conflict between files of
  different names that two branches add or change. No trial ran git.
- A few hundred small files are acceptable in the repository. They appear one
  by one, as items are synced.

## Technical Notes

**Size**: M — one store module and its callers in `cli/work-adapters` and
`cli/work-cli`, no migration, and many tests that name the file.

- `cli/work-adapters/src/sync/baseline.rs` holds the document, its parser and
  renderer, and `path`, the one place that names the file. `BaselineStore` in
  `baseline_store.rs` is the only writer. Its `finalise_run` moves the times.
- `work rekey` predicts the record's content as one rendered document
  (`rendered_after_renaming`, used in `rekey/execute.rs`). With one file per
  item a rename is a create and a delete.
- `realign_baselines` in `sync/realign.rs` goes through the same store.
- The entry stays on one line, so that two versions of it can never merge into
  a mixture of both.
- An item that has its `external_id` and no entry never becomes a second issue
  in the tracker. It is reported as synced when both sides agree, and as a
  conflict otherwise.
- The first whole-corpus sync that judges old pushes may write many entries
  once: 546 of the 548 entries hold no verdict yet.

## Drafting Notes

- The earlier version of this item had a migration, a refusal to write while an
  old document exists, and rules for folding the two. They were taken out on
  2027-01-01. Reading both places gives the outcome as soon as the CLI is
  upgraded, without a day on which everyone must upgrade together, and without
  one pull request of about 550 files that conflicts with every open branch.
- High priority, because each conflict costs a restack and a CI run.

## References

- Related: PP-167, PP-1093, PP-1069, PP-919, PP-978, PP-1005, PP-965, PP-1122
- Review: `meta/reviews/work/draft-qjbs7m-stop-sync-record-conflicts-between-branches-that-sync-review-1.md`
- ID patterns: `skills/config/configure/SKILL.md`
