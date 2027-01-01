---
type: "plan-validation"
id: "2027-01-01-PP-1118-one-sync-record-file-per-item-validation"
title: "Validation Report: One Sync Record File Per Work Item Implementation Plan"
date: "2027-01-01T23:14:40+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "partial"
target: "plan:2027-01-01-PP-1118-one-sync-record-file-per-item"
tags: ["sync", "baseline", "cli", "merge-conflicts"]
last_updated: "2027-01-01T23:14:40+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: One Sync Record File Per Work Item

### Implementation Status

✓ Phase 1: Leave the Times Alone - Fully implemented
✓ Phase 2: Everything Goes Through the Store - Fully implemented
⚠️ Phase 3: One File for Each Item - Implemented but for the text of
`list-work-items` (see below)

### Automated Verification Results

On the branch on top of `eea62fb3`:

✓ `mise run fix` and `mise run check` exit 0 and leave no change
✗ Bare `mise run` exits 1 for one test alone, the guard that `sync-work-items` had
its evals run again after its text changed
✓ The CLI's tests: 9,367 passes, two skipped
✓ The local skill's tests: 755 passes

### Proof of the Merge

Two branches each ran the sync engine, and were then merged and rebased in real git
and jj repositories.

| Case | Conflicted |
| --- | --- |
| Two neighbouring items | Nothing |
| Two new items with consecutive keys | Nothing |
| The same item, changed differently | That item's file alone |

The same tests fail over the old layout, in git and in jj.

### Checks Made Apart from the Tests

On a copy of this repository's record (548 entries) and its work items, with a
stand-in tracker:

- every entry is read with all its values;
- a targeted sync of PP-998, and one of PP-999, each changed one file, and the two
  results merged and rebased in git and jj without a conflict;
- a first sync of the whole corpus wrote 546 files, left the old document as it was,
  and sent nothing to the tracker; a second one changed no file;
- a rename took one entry out of the old document and left the other 547 equal.

### Breakages Tried

31 changes to the deciding lines. The tests catch 30. The other one gives an item
without an entry another time, which nothing reads.

### Deviations from the Plan

- `a_finished_re_key_of_case_alone_is_not_outstanding` cannot hold: the corpus part of
  such a re-key always counts as unfinished, whatever the record says.
  `a_re_key_of_case_alone_changes_no_file_of_the_record` takes its place.
- A refused write names the entry's file, not only its folder.
- `--accept-rewrite` goes on when the old document is damaged and the item's own file
  can be read.

- Both skills were to name the new folder and the upgrade advice. A changed skill needs
  paid eval runs, so `list-work-items` keeps its text, `sync-work-items` changes in one
  remedy, and the sync guide holds the rest. One acceptance criterion stays open for
  this.

### Potential Issues

- **An older fault in re-keys of case alone.** Retiring such an item a second time
  deletes its file. No command plans such a re-key, since each one compares IDs
  without regard to case, so only a run plan or a retirement record changed by hand
  can ask for it. It was so before this change, and it needs a small work item of its
  own.
- A team that mixes releases can meet the effects named under D1 and D5. They are in
  the changelog and the sync guide.

### Still Open

- At least one eval run of `sync-work-items`, which needs the maintainer's word.
- The first prerelease after the merge writes the first entry files here.
