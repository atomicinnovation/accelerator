---
type: "plan"
id: "2027-01-01-PP-1118-one-sync-record-file-per-item"
title: "One Sync Record File Per Work Item Implementation Plan"
date: "2027-01-01T20:58:20+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:PP-1118"
parent: "work-item:PP-1118"
derived_from: ["codebase-research:2027-01-01-PP-1118-one-sync-record-file-per-item"]
tags: ["sync", "baseline", "cli", "merge-conflicts"]
revision: "e195b486edfc"
repository: "accelerator"
last_updated: "2027-01-01T20:58:20+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# One Sync Record File Per Work Item Implementation Plan

## Overview

The CLI will write each work item's sync entry to
`<integrations>/<tracker>/last-sync/<id>.json`, and will leave an entry alone
when only the time of its last sync would change. It goes on reading
`last-sync.json`, here *the old document*. Two branches that sync different
items then change different files and merge without a conflict.

There are three phases, each a commit series that is green alone and may merge
alone: the times stop moving; everything goes through the store; the store
writes files. The third one changes what users see.

## Current State Analysis

- `BaselineStore` (`cli/work-adapters/src/sync/baseline_store.rs`) is the only
  writer. Each change reads the whole document and replaces it.
- `finalise_run` moves `local_synced_at` of every settled item, and the
  document's `timestamp`, at the end of a run.
- `work list` reads the file itself (`cli/work-cli/src/list.rs:670-740`).
- `work rekey` predicts the record as one rendered document
  (`cli/work-adapters/src/rekey/execute.rs:131`).
- About 130 places in 17 test files name the file, build the store or parse the
  content.

## Desired End State

- After a sync of one item, its own file is the only file of the record that
  differs. After a sync with nothing to do, none does.
- No project has to do anything. An entry that is only in the old document
  counts as before.
- `mise run` exits 0, and the criteria of PP-1118 are ticked with the tests
  named below.

### Key Discoveries

- `record` already stores the start of the run as `local_synced_at`
  (`sync/apply.rs:1158`), so the time rule is mostly a deletion.
- `corpus::scan::DirReader` lists a folder, and `RealFs` implements it. `SyncStore`
  (`sync/files.rs`) joins `AtomicWrite` and `FileRemove`. No new port is needed.
- `pending_push::for_item` holds the check that an ID is one plain file name.
- `store::atomic_write` creates missing folders below its root, so the folder
  `last-sync/` needs no set-up.
- `retirement_outstanding` (`retirement.rs:537`) asks whether the old ID still
  has an entry. Once a lookup ignores case, a re-key of case alone would look
  unfinished for ever. Phase 3 handles it.
- The tests of `cli/` already run jj in throwaway repositories, through
  `vcs_test_support::Hermetic` (`tests/rekey_run.rs:901`).

## Decisions

**D1. An older release and the new layout.** It reads and writes the old
document alone. It does not see, change or delete the files.

| Item synced by | Seen by an older release | Seen by the new release |
| --- | --- | --- |
| The new release, then an older one | An out-of-date entry, or none. Two equal sides are settled; two that differ are a conflict | Its own file, now out of date. The same two outcomes |
| An older release only | Correct | Correct, from the old document |

Nothing is pushed or pulled over a side that really changed, with one rare
exception: one side was set back to exactly the content of the out-of-date
entry. It then looks unchanged, so the other side's content replaces it. A
pulled-over file is in the repository's history or is kept as a copy, as for
every pull. A branch behind `main` has the same weakness today. No code is added
for it. The changelog and the `sync-work-items` skill tell a team to **upgrade
together**, and say what happens otherwise.

**D2. The lock.** Nothing changes. Every command that writes holds the
identity-run lock (`.accelerator/state/locks/identity-run.lockdir`), so two
writers never meet, also not in the old document. Readers take no lock. They can
see some of a run's new entries and not yet others, each of them whole.

**D3. A damaged own file** (conflict markers, a cut-off file, not UTF-8, not a
JSON object, no permission to read):

- The item has no entry, even when the old document holds one, since that one
  may be out of date.
- `work sync`, its preview and `work list` warn on stderr with the path.
- The next write of that item replaces the file. No copy is kept: both sides of
  a merge are in the repository's history.
- `work update --accept-rewrite` fails and names the path, as it does today for
  an unreadable document.

**D4. A damaged old document.** It holds no entries, and a warning names it.
Nothing copies it aside any more, because nothing replaces it. The warning says
to restore it from the repository's history, or to delete it.

**D5. An entry removed** (`remove`, and the last steps of `rename`). The entry
goes from the old document first, if it is there, and then the own file is
deleted. The old document is read just before it is written. In this order an
out-of-date entry never comes back into use: if the first step fails, the own
file still counts. A removal of an entry that is in neither place writes
nothing.

**D6. Names without regard to case.** The file name is the ID in ASCII lower
case. `Baseline::get`, `set` and `remove` ignore ASCII case, which covers the old
document too. A re-key of case alone changes no file. An old document that
holds two IDs which differ only in case is not expected: `get` prefers the exact
one, and a removal takes both.

**D7. An ID that is not one plain file name.** Writing its entry fails with
`StoreError::UnsafePath`, which holds the ID. That is the item's `baseline-set`
failure. Other items go on.

**D8. How the merge criteria are proved.**

- *jj*: an automated test (Phase 3) runs the sync engine on two branches, then
  merges and rebases them.
- *git*: the maintainer runs the commands under Manual Testing once, before the
  pull request merges. Its result goes in the pull request's description. An
  agent runs no git.
- *GitHub*: not before the merge, as no criterion depends on it. The first two
  real pull requests that sync different items on the new release are looked at,
  read only, once the first has merged:
  `gh pr view <second> --json mergeable,mergeStateStatus`. The expected answer is
  `MERGEABLE`. The result goes in the closing note of PP-1118's follow-on.

**D9. One pull request or three.** One, with the phases as commits. Every merge
publishes a prerelease, and Phases 1 and 2 alone do not end a conflict. Each
phase can still merge alone if the last one is delayed.

## What We're NOT Doing

- No migration, no conversion, no refusal to sync. The follow-on that empties
  the old document is raised when PP-1118 closes.
- No change to what a sync decides, pushes, pulls or reports.
- No merge driver, and no change to `merge_state_file.py`.
- Nothing against the first whole-corpus sync that adds a verdict to up to 546
  entries once. That burst is accepted.
- No new lock.

## Phase 1: Leave the Times Alone

### Overview

A run no longer moves `local_synced_at` of an item that it did not record, nor
the document's `timestamp`. The layout stays.

### Changes Required

#### 1. Tests first

**File**: `cli/work-adapters/tests/sync_run.rs`

- `a_full_sync_of_unchanged_items_writes_nothing`: every entry holds a verdict,
  both sides are unchanged, the record's bytes and the write count stay. Red
  today.
- `a_targeted_sync_of_an_unchanged_item_writes_nothing`.
- `an_edit_after_a_sync_that_wrote_nothing_is_reported`: the file is edited
  after that sync, and the next preview says `locally-modified`.
- `a_verdict_keeps_the_time_of_the_last_sync`, and the same for a blanked local
  digest.
- Replace `a_full_sync_advances_every_present_entry_watermark_to_the_run_epoch`
  by `a_full_sync_stamps_only_the_entries_it_records`.
- At lines 1215 and 1307, drop the assertions on `timestamp`.

**File**: `cli/work-adapters/tests/sync_create.rs`

- `an_unsynced_item_that_a_run_did_nothing_for_keeps_its_entry`, once for a draft
  under `--no-promote` and once under `--pull-only`. This answers PP-978.
- `a_re_run_reconciles_the_pulled_id_and_advances_its_watermark` becomes
  `…_and_leaves_its_entry`, and expects `1_000`.

**File**: `cli/work-adapters/src/sync/baseline_store.rs` (unit tests)

- `recording_an_entry_that_differs_only_in_time_writes_nothing`.
- `settling_a_run_with_nothing_to_settle_writes_nothing`.

**Tests that go**: `finalise_advances_the_global_timestamp`
(`tests/sync_apply.rs:898`) and
`a_no_entry_item_falls_back_to_the_document_timestamp_for_its_gate`
(`tests/sync_fetch.rs:54`), whose first assertion moves to a test of its own.

#### 2. The store

**File**: `cli/work-adapters/src/sync/baseline_store.rs`

`RunSettlement` keeps `blank` and `judged`. `advance`, `run_start_epoch` and
`advance_document` go. `finalise_run` and `record` write only what differs:

```rust
if baseline.get(id).is_some_and(|held| held.records_the_same_sync_as(&entry)) {
    return Ok(baseline);
}
```

**File**: `cli/work-adapters/src/sync/baseline.rs`

- New: `Entry::records_the_same_sync_as(&self, other)`, equal but for
  `local_synced_at`. Two entries of an unknown recipe are compared as they are.
- Goes: `advance_watermark`, `set_timestamp`, `timestamp()`. The field stays,
  since the document is still rendered, and an old entry without a time of its
  own takes it.

**File**: `cli/work-adapters/src/sync/run.rs`

- Goes: `definitively_reconciled` (458), and the `reported`, `run_start_epoch`
  and `selection` parameters of `finalise_baseline` (341).

**File**: `cli/work-adapters/src/sync/fetch.rs`

- `domain_entry` (143) gives an item with no entry the time `0`. Nothing reads
  it: such an item is answered before its time is looked at.

#### 3. Comments in the domain

**File**: `cli/work/src/sync/classify.rs`

- `Subject::baseline_timestamp` says that an item with no entry takes the
  document's time. Drop that clause. The `work` crate's public API is unchanged.

### Success Criteria

#### Automated Verification

- [ ] `mise run test:unit:cli --filter 'package(work-adapters) + package(work-cli)'`
- [ ] `mise run cli:check`

#### Manual Verification

- None.

## Phase 2: Everything Goes Through the Store

### Overview

Prepares the change of layout. Users see one difference: an entry is found
without regard to the case of its ID.

### Changes Required

#### 1. A shared stand-in for the tests

**File**: `cli/work-adapters/tests/support/record.rs` (new)

An in-memory record that implements `FileReader`, `DirReader`, `AtomicWrite` and
`FileRemove` over a map of paths, and can fail the nth write or a given path.
It replaces the private ones in `baseline_store.rs`, `tests/sync_run.rs`,
`tests/sync_run_real_client.rs`, `tests/sync_create.rs`, `tests/sync_apply.rs`,
`tests/sync_recipe_migration.rs` and `IntegrationState` in `support/repo.rs`,
where each only records writes. Unit tests inside `src` reach it through the
existing `test-support` feature, so it lives in
`cli/work-adapters/src/sync/test_support.rs` and `support/record.rs` re-exports
it.

Assertions that parse the document (`Baseline::read(Some(&content))`) become one
helper, `entry_of(record, id)`, which loads through the store. This is most of
the changed test lines, and it keeps Phase 3 small.

#### 2. The store's ports

**File**: `cli/work-adapters/src/sync/baseline_store.rs`

```rust
pub trait RecordReader: FileReader + DirReader {}
impl<T: FileReader + DirReader + ?Sized> RecordReader for T {}

pub const fn new(
    old_document: PathBuf,
    reader: &'a dyn RecordReader,
    writer: &'a dyn SyncStore,
) -> Self
```

`record` returns the `Entry` that it wrote, no longer the whole `Baseline`.
`work-cli/src/update.rs:330-355` takes the entry for its notice, and loads the
record for `retire_confirmed`. When that load fails, it retires nothing, as the
sync does (`run.rs:2500`). `accept_rewrite` and `realign` need no change.

Callers that pass an `AtomicWrite` pass a `SyncStore`: `creation.rs:699`,
`realign.rs:62` (`writer_at`), `migrate-cli/src/sync_baselines.rs:21`,
`work-cli/src/identity_workspace.rs:319`, `work-cli/src/rekey.rs:347`,
`work-cli/src/update.rs:289` and `425`. Each already builds a
`FileCorpusStore`, which is one.

#### 3. Lookup without case

**File**: `cli/work-adapters/src/sync/baseline.rs`

Test first: `an_entry_is_found_in_either_case`, `setting_an_entry_in_another_case_replaces_it`,
`removing_an_entry_ignores_case`. `get` tries the exact ID, then a comparison
with `eq_ignore_ascii_case`. `set` keeps the key that is there.

#### 4. `work list`

**File**: `cli/work-cli/src/list.rs`

- `classify_labels` (670) builds a `BaselineStore` and loads. The Sync column
  shows when the store `holds_a_record()`, a new method.
- `rewrites_on_push` (566) asks for the entry of each listed item, in place of
  going through `baseline.ids()`. `Baseline::ids` then has one caller, a test in
  `create.rs:1459`, which changes to `get`; `ids` goes.
- `resolve_states` takes the integration's folder, not the file's parent.

#### 5. The local check of an approval

**Files**: `.claude/skills/orchestrate-work/scripts/approved_diff.py`,
`diff_fingerprint.py`, and `tests/test_approval.py`, `tests/test_diff_fingerprint.py`

Red first, in `test_approval.py`:

- an added and a changed `…/linear/last-sync/pp-1.json` keep the approval;
- a deleted one ends it;
- `…/linear/last-sync/note.md`, `…/linear/last-sync/a/b.json`,
  `…/linear/catalogue.json` and another tracker's entry file end it.

`differing_paths` takes `content_ignored: Callable[[str], bool]` in place of a
collection of paths. `approved_diff.py` gives it one function:

```python
def is_sync_record(path: str, tracker: str) -> bool:
    record = PurePosixPath(INTEGRATIONS, tracker, "last-sync")
    entry = PurePosixPath(path)
    return bool(tracker) and (
        entry == record.with_suffix(".json")
        or (entry.parent == record and entry.suffix == ".json")
    )
```

It lands before the layout changes, so no approval ends because of it. The
documents of these skills say "the tracker's sync record" and stay.

### Success Criteria

#### Automated Verification

- [ ] `mise run test:unit:cli --filter 'package(work-adapters) + package(work-cli) + package(migrate-cli)'`
- [ ] `mise run cli:check` and `mise run pup:check`
- [ ] `uv run --frozen pytest .claude/skills/orchestrate-work/tests`

#### Manual Verification

- None.

## Phase 3: One File for Each Item

### Overview

The store writes files and reads both places. The re-key follows, and the
documents say so.

### Changes Required

#### 1. Tests of the store first

**File**: `cli/work-adapters/src/sync/baseline_store.rs`

| Test | Expects |
| --- | --- |
| `an_entry_is_written_to_its_own_file` | `last-sync/pp-12.json`, one line, a newline at the end; no `last-sync.json` |
| `recording_an_entry_leaves_the_old_document_alone` | Its bytes are unchanged, and another item is still read from it |
| `an_own_file_wins_over_the_old_document` | The own entry |
| `an_entry_of_every_kind_is_read_from_either_place` | With a recipe, without, unknown recipe, marked; unknown keys survive a write |
| `an_entry_that_differs_from_the_old_document_only_in_time_gets_no_file` | No write |
| `a_damaged_own_file_hides_the_old_entry` | No entry for it, every other one intact, and the path reported; for markers, a cut-off file, an array, invalid UTF-8 and a read error |
| `recording_over_a_damaged_own_file_replaces_it` | A whole entry |
| `a_removal_reaches_both_places` | Neither holds it, every other entry is equal |
| `a_removal_that_cannot_change_the_old_document_keeps_the_own_file` | Error, file there |
| `a_removal_reads_the_old_document_again` | An entry that was added meanwhile is still there |
| `a_rename_moves_an_entry_from_either_place` | Under the new ID only, values equal |
| `a_rename_stopped_after_any_write_is_completed_by_a_repeat` | The same end state, for each of its steps |
| `a_rename_of_case_alone_writes_nothing` | No write, found under the new ID |
| `an_id_that_is_no_file_name_is_refused` | `""`, `.`, `..`, `a/b`, `/abs`; `UnsafePath` with the ID; nothing written |
| `a_settlement_that_fails_for_one_entry_saves_the_others` | The error names that path |
| `only_entry_files_are_read` | `.tmp-x.json`, `note.md` and a folder are skipped |

#### 2. The store

**File**: `cli/work-adapters/src/sync/baseline.rs`

- `path` stays, now documented as the old document. New: `entry_path(old_document,
  id) -> Option<PathBuf>`, which makes the ID lower case and applies the
  one-component check. That check moves out of `pending_push::for_item` into a
  helper that both use.
- `Entry::read(content) -> Option<Entry>` and `Entry::render`, from the existing
  `parse_entry` and `render_entry`. An own file without `local_synced_at` takes
  `0`.
- `Degradation` loses `None`. `EntryFileUnreadable { path }` is new. `load`
  returns `(Baseline, Vec<Degradation>)`, since both places can be damaged at
  once.

**File**: `cli/work-adapters/src/sync/baseline_store.rs`

```rust
pub fn load(&self) -> Result<(Baseline, Vec<Degradation>), StoreError> {
    let (mut baseline, mut degradations) = self.old_document()?;
    for (id, path) in self.entry_files()? {
        match self.entry_in(&path) {
            Some(entry) => baseline.set(&id, entry),
            None => {
                baseline.remove(&id);
                degradations.push(Degradation::EntryFileUnreadable { path });
            }
        }
    }
    Ok((baseline, degradations))
}

fn drop_entry(&self, id: &str) -> Result<(), StoreError> {
    let (mut old, _) = self.old_document()?;
    if old.get(id).is_some() {
        old.remove(id);
        self.writer.write(&self.old_document, old.render().as_bytes())?;
    }
    entry_path(&self.old_document, id)
        .map_or(Ok(()), |own| self.writer.remove(&own))
}
```

- `record`, `accept_rewrite`, `seed`: read the one entry that counts, write its
  own file. `record` opens at most two files, so a run that records many items
  does not read the whole record for each.
- `remove` is `drop_entry`. `rename` writes the new file, then drops the old ID;
  it returns at once when the two IDs are the same but for case. A damaged file
  under the old ID is dropped too.
- `finalise_run` goes on after a failure and returns all of them;
  `finalise_baseline` joins their texts into the one `baseline-set` line.
- `rendered_after_renaming` becomes `after_renaming(old, new) ->
  Vec<(PathBuf, Option<String>)>`: each path of the record that the rename
  changes, with the content that it will have, or none. `paths_of(old, new)`
  gives all three paths for the write set.
- Goes: `unparseable_copy`, `load_for_writing`, `write_document`, `renamed`, and
  the two tests of the copy.

#### 3. The re-key

**File**: `cli/work-adapters/src/rekey/execute.rs`

Red first in `tests/rekey_execute.rs` and `tests/rekey_run.rs`: the write set
names both entry files and the old document; the intended states are the new
file's digest and the old file's absence; a run stopped between the steps of the
rename resumes, and `--discard` brings back the record as it was.

`touched_by` (76) uses `paths_of`, `intended_by` (109) uses `after_renaming`.

**File**: `cli/work-adapters/src/retirement.rs`

`retirement_outstanding` (537): the entry is still old only when the two IDs
differ in more than case. Test: `a_finished_re_key_of_case_alone_is_not_outstanding`.

**File**: `cli/work/src/rekey/outcome.rs:358`

The remedy says "move its sync entry (`last-sync/<old ID>.json`, or its entry in
`last-sync.json`) from the old ID to the new". No public API changes in `work`.

#### 4. Reports

**File**: `cli/work-cli/src/sync.rs:2498-2523`

One warning for each degradation:

```text
warning: <path> could not be read; the item has no sync entry, so its two
sides are compared afresh. The next sync that settles it replaces the file
warning: <path> could not be parsed (<detail>); entries that are only there are
lost. Restore it from the repository's history, or delete it
```

`RunReport::baseline_degradation` becomes `baseline_degradations`.

**File**: `cli/work-cli/src/list.rs`

The same lines go into the listing's `warnings`, from one shared function.

#### 5. Commands and migrations

Tests that read `last-sync.json` after a write read through the store: in
`cli/work-cli/src/{sync,update,create,list}.rs` and `test_support.rs`, and in
`cli/migrate-cli/tests/{migration_0008,migration_0012,full_registry_over_git}.rs`.
New ones:

- each of `create --push`, `promote`, `update --push` and a targeted sync, with no
  record before: one file, no old document;
- `update --accept-rewrite` on an item that is only in the old document;
- a terminal failure of a push, and an adoption, with the entry in both places;
- migrations 0008 and 0012 over an old document: own files for the items that
  they rewrote, the old document unchanged, the same states after;
- `{number:04d}`, `{key}-{number:04d}`, and `{tracker}` with a Jira, a Linear and
  an `sc-` key: each entry read back; `PP-12` found as `pp-12`, one file;
- three items, the second write fails: one `baseline-set` failure with its path,
  the other two saved.

#### 6. The merge

**File**: `cli/work-adapters/tests/sync_record_merge.rs` (new)

A jj repository from `Hermetic`, with the record under an old document that holds
three neighbouring items. Two branches each run the engine with the recording
tracker. Cases: two existing neighbours; two new items with consecutive keys;
two whole-corpus runs, each with one changed item; the same item changed twice.
For each, a merge and a rebase. The first three: no conflict, and both entries
load. The last: the record's only path in conflict is that item's file. The
record's changed paths are also compared as sets, which needs no jj.

#### 7. Documents

**File**: `skills/work/sync-work-items/SKILL.md:454`

- The `baseline-set` bullet: the line names the file; it is
  `<work.integration>/last-sync/<id>.json` under
  `accelerator config path integrations`.
- One bullet for each new warning, with what to do.
- One sentence: everyone who syncs a repository upgrades together; an older
  release reads and writes `last-sync.json` alone, and can then report a
  conflict that is none, or take the other side of an item that was set back to
  an earlier state.

**File**: `skills/work/list-work-items/SKILL.md:30` and `:150`

"when a sync record exists (`last-sync/`, or the older `last-sync.json`)".

**File**: `tests/unit/tasks/test_sync_work_items_skill_structure.py:411`

Red first: the section names `last-sync/<id>.json`, and the skill says "upgrade
together".

**File**: `CHANGELOG.md`, under `[Unreleased]`

- *Changed*: where entries go, that an unchanged item is left alone, and so that
  branches which sync different items no longer conflict.
- *Migrations*: nothing to run; `last-sync.json` stays and is still read; commit
  the new folder; upgrade together, with the two effects of D1; a branch that
  changed `last-sync.json` before the upgrade merges as before. The existing
  entry "Everyone who syncs a repository should upgrade together" gets the new
  reason.

`README.md` and `docs-site/` do not name the record.

### Success Criteria

#### Automated Verification

- [ ] `mise run test:unit:cli`
- [ ] `mise run test:unit:tasks --filter sync_work_items`
- [ ] `mise run check`, with `public-api:check` showing no drift
- [ ] `rg last-sync.json cli --glob '!**/tests/**'` names the old document only
- [ ] `mise run` exits 0

#### Manual Verification

- [ ] The maintainer's `git merge`, below. Its output is in the description.

---

## Testing Strategy

Each phase starts with its red tests. The store's own tests carry the rules; the
engine, the commands and the migrations each prove that they go through it. Two
mutations are tried by hand in Phase 3, and a test must fail for each: the own
file no longer hides the old entry when damaged, and a removal deletes the own
file first.

### Manual Testing Steps

For the maintainer, in a new empty folder, with the two states that the merge
test leaves. `KEEP_MERGE_FIXTURE=<folder>` makes that test write the base and both
sides there as plain folders `base`, `a`, `b`, and run no git.

1. In a new repository, commit `base`. Commit `a` on a branch from it, and `b`
   on another branch from it.
2. `git merge` the second branch into the first. Expected: "Merge made by", no
   conflict, and both entry files there.
3. Repeat with the folders of the case "the same item changed twice". Expected:
   one conflict in the record, in that item's file.

## Performance Considerations

Reading 548 files takes about 17 ms, and a run loads the record five times.
Recording an item opens two files in place of rewriting 386 kB. After Phase 1, a
sync hashes every item each time. New workspaces do so today.

## Migration Notes

None to run. To undo the change, revert it: an older release goes on from the
old document, as in D1, and the new files are ignored.

The local check of an approval (Phase 2) has to be on `main` no later than the
release with Phase 3. In one pull request that is given.

PP-1122 drops its Phase 1 afterwards. Its `sync_record.py` reads the own file
first and then the old document.

## Size

| Phase | Production, added / removed | Tests, added / removed |
| --- | --- | --- |
| 1 | 50 / 120 | 150 / 90 |
| 2 | 130 / 70 | 250 / 250 |
| 3 | 290 / 130 | 550 / 120 |

## References

- Work item:
  `meta/work/PP-1118-stop-sync-record-conflicts-between-branches-that-sync.md`
- Research:
  `meta/research/codebase/2027-01-01-PP-1118-one-sync-record-file-per-item.md`
