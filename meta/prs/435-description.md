---
type: "pr-description"
id: "435"
title: "[PP-1118] Keep one sync record file for each work item"
date: "2027-01-02T01:44:40+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1118"
parent: "work-item:PP-1118"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/435"
pr_number: 435
tags: ["sync", "baseline", "cli", "merge-conflicts"]
revision: "7a0d36041cd5bd1893142c6fbd4410b4a5ab1a23"
repository: "accelerator"
last_updated: "2027-01-02T01:44:40+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1118] Keep one sync record file for each work item

**Do not merge: the maintainer reviews this with a deck, and it merges only
after an explicit yes.**

## Summary

Branches that sync different work items no longer conflict in the tracker sync
record. Each item's entry is now a file of its own,
`<integrations>/<tracker>/last-sync/<id>.json`, and a sync leaves an entry alone
when only the time of the sync would change. The CLI still reads the old
`last-sync.json`, so no project has to migrate.

## Changes

Each commit is green alone, but for one guard. From the first commit that
changes `sync-work-items` until the eval commit, it asks for an eval run.

| Commit | What changes |
|---|---|
| Leave a sync entry alone when only its time would change | A run with nothing to do writes nothing |
| Let an entry file of the sync record keep an approval | `approved_diff.py` allows an added or changed entry file of the active tracker; a deleted one still ends the approval |
| Read and write the sync record through its store alone | `work list` names a damaged record on stderr |
| Keep one sync record file for each work item | The new layout, the re-key, the reports |
| Say where sync entries go and to upgrade together | Changelog and skills |
| Put the upgrade advice for the sync record in the guide | Takes back the skill changes but for one remedy in `sync-work-items` |
| Empty a doubted sync entry file instead of deleting it | The guide and the changelog |
| Test the sync record beside a removal and when it cannot be read | Four gaps in the tests |
| Drop needless code and doubled tests of the sync record | No change in behaviour |
| Evaluate how /sync-work-items relays an unsaved sync entry | A new eval, its result and the skill's new digest |

What a user notices:

- After syncing one item, one small file has changed.
- The first sync of a whole corpus adds many files once. In this repository it
  would add 546, because 546 entries do not say yet whether the tracker kept
  their last push.
- `work sync` and `work list` name a damaged entry file. Only that item loses
  its entry.
- A user who doubts an entry empties its file. Deleting the file would bring an
  out-of-date entry of `last-sync.json` back into use.
- `work update --push` says so when a push may have been applied and the item's
  entry could not be cleared.

## Context

- Work item:
  `meta/work/PP-1118-stop-sync-record-conflicts-between-branches-that-sync.md`
- Plan: `meta/plans/2027-01-01-PP-1118-one-sync-record-file-per-item.md`

## Testing

- [x] `mise run check` exits 0 with the eval commit in
- [x] The eval of the changed text of `sync-work-items` has run: 4 of 4
  expectations pass, for 0.29 USD. The guard that asked for it passes now
- [ ] The bare `mise run` has not run again since the eval. Before it, that
  guard was the one test that failed
- [x] The code is reviewed. The review corrected the advice for a doubted entry
  (empty its file, do not delete it), closed four gaps in the tests, and removed
  needless code and doubled tests
- [x] Merges and rebases of two synced branches, in real git and jj
  repositories: two neighbours and two new items join without a conflict, and
  the same item changed twice conflicts in its own file alone. Over the old
  layout these tests fail
- [x] A re-key killed at every write, alone and over git and jj, ends in the
  same state
- [x] Every step of a removal and of a rename fails once, and the item never
  falls back to its older entry
- [x] 51 mutations of the deciding lines. 45 were caught at once and 4 by tests
  added for them. Two change nothing: the time of an item without an entry is
  never read, and the letter case of a listed file did not matter, so that code
  is gone
- [x] A copy of this repository's record (548 entries) with a stand-in tracker:
  every entry is carried over whole, a second sync changes no file, and two
  synced neighbours merge and rebase in git and jj
- [ ] This pull request's CI

## Notes for Reviewers

- **Everyone who syncs should upgrade together.** An older release does not see
  the new files. Two effects are accepted and written in the changelog and the
  sync guide, with no code for them. After an older release adopts an issue, a
  conflict can stay hidden and the issue replaces the item's text. An entry that
  is only in `last-sync.json` can come back when one branch removed it and
  another still had it.
- **Start with `baseline_store.rs`.** `entries_of` decides which entry counts,
  and `after_removing` and `after_renaming` decide the order of the writes.
- **An older fault, not changed here.** Retiring an item a second time, when
  only the letter case of its ID changes, deletes its file. No command plans
  such a re-key, since each one compares IDs without regard to case. A small
  work item can close it.
- **One criterion is open.** `list-work-items` still names `last-sync.json`
  alone.
- The old `last-sync.json` goes away in a follow-on.
