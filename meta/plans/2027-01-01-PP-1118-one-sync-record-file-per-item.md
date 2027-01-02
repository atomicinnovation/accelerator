---
type: "plan"
id: "2027-01-01-PP-1118-one-sync-record-file-per-item"
title: "One Sync Record File Per Work Item Implementation Plan"
date: "2027-01-01T20:58:20+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "ready"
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
  unfinished for ever, and a damaged own file would look finished. Phase 3 asks
  for the changes that are left instead.
- `work rekey --discard` restores nothing. It refuses, and lists what has to be
  reverted (`rekey/run.rs:489`).
- `vcs_test_support::Hermetic` runs git and jj in throwaway repositories, apart
  from the user's configuration and from any repository around them. The tests
  of `work-adapters` already use it for both (`tests/rekey_run.rs:888`).

## Decisions

**D1. An older release and the new layout.** It reads and writes the old
document alone. It does not see, change or delete the files.

| Item synced by | Seen by an older release | Seen by the new release |
| --- | --- | --- |
| The new release, then an older one | An out-of-date entry, or none. Two equal sides are settled; two that differ are a conflict | Its own file, now out of date. The same two outcomes |
| An older release only | Correct | Correct, from the old document |
| The new release; then an older one removes or re-keys the entry | No entry | Its own file, under the old ID |

No item can become a second issue: an item with an `external_id` is never
created again. Nothing is pushed or pulled over a side that really changed, with
two rare exceptions:

- One side was set back to exactly the content of the out-of-date entry. It then
  looks unchanged, so the other side's content replaces it. A branch behind
  `main` has the same weakness today.
- An older release *adopts* another issue for an item that has its own file. The
  file survives and confirms the new link, so the new release pulls that issue
  over the item instead of reporting a conflict.

No code is added for either, since the new release cannot see what the older one
did. The changelog and the `sync-work-items` skill tell a team to **upgrade
together**, and not to adopt, re-key or finish an interrupted re-key with an
older release once `last-sync/` exists. The remedy is to empty the item's own
file, which then counts as no entry. Deleting it would bring an out-of-date entry of
the old document back into use.

**D2. The lock.** Nothing changes. Every `work` command that writes the record
holds the identity-run lock (`.accelerator/state/locks/identity-run.lockdir`).
`accelerator migrate` holds its own lock and can overlap a sync, as today. It
only records entries, so it never writes the old document. Readers take no lock.
They can see some of a run's new entries and not yet others, each of them whole.

**D3. A damaged own file** (conflict markers, a cut-off file, not UTF-8, not a
JSON object, no permission to read):

- The item has no entry, even when the old document holds one, since that one
  may be out of date.
- `work sync`, its preview and `work list` warn on stderr with the path.
- The next write of that item replaces the file. No copy is kept: both sides of
  a merge are in the repository's history.
- `work update --accept-rewrite` fails and names the path, as it does today for
  an unreadable document.
- A re-key stops and names a file that it cannot read as text, as it does for
  any other path.

If the folder or the old document cannot be read at all, a sync stops before it
writes anything, as today, and `work list` warns and shows every item as having
no entry.

**D4. A damaged old document.** It holds no entries, and a warning names it.
Nothing copies it aside any more, because nothing replaces it. The warning says
to restore it from the repository's history, or to delete it. Until then an
entry cannot be removed (D5).

**D5. An entry removed** (`remove`, and the last steps of `rename`). The entry
goes from the old document first, if it is there, and then the own file is
deleted. The old document is read just before it is written, and only that entry
is taken out of its JSON. In this order an out-of-date entry never comes back
into use: if the first step fails, the own file still counts. A removal of an
entry that is in neither place writes nothing.

- `remove` fails while the old document cannot be parsed, before it touches the
  own file. Otherwise restoring the document would bring the entry back, and
  after an adoption that entry would confirm the wrong issue. `rename` goes on,
  since nothing uses the old ID afterwards.
- A rename that fails half-way leaves the new file behind. The old ID keeps its
  entry, a repeat replaces the file, and `--discard` lists it.
- Accepted: one branch removes an entry that is only in the old document, and
  another syncs the same item into an own file. They merge without a conflict,
  and the entry is back. After an adoption this has the effect of D1's second
  exception. It ends with the old document.

**D6. Names without regard to case.** The file name is the ID in ASCII lower
case. `Baseline::get` and `judge` share one lookup, which tries the exact ID and
then ignores ASCII case. That covers the old document too. `set` and `remove` take out every spelling first, so an own
file wins also over an old document that holds two. A re-key of case alone
changes no file.

**D7. An ID that is not one plain file name.** Writing its entry fails with
`StoreError::UnsafePath`, which holds the ID. That is the item's `baseline-set`
failure. Other items go on. A name that is too long for the file system fails
in the same way, with the system's error and the path.

**D8. How the merge criteria are proved.** By one automated test (Phase 3) that
runs the sync engine for two branches, then merges and rebases them in a jj and
in a git repository, both through `Hermetic`. Nobody runs a merge by hand, and no
criterion waits for GitHub.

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
  both sides are unchanged, the record's bytes stay. Red today.
- `a_targeted_sync_of_an_unchanged_item_writes_nothing`.
- `an_edit_after_a_sync_that_wrote_nothing_is_reported`: the run's time is 100
  seconds after the file's (`run_with`, line 487), the file is edited at once,
  and the next preview says `locally-modified`. Red today; with the fixed time of
  the other tests it would pass already.
- `a_verdict_keeps_the_time_of_the_last_sync`.
- Replace `a_full_sync_advances_every_present_entry_watermark_to_the_run_epoch`
  by `a_full_sync_stamps_only_the_entries_it_records`.
- At lines 1215 and 1307, drop the assertions on `timestamp`. The test of a
  blanked conflict (1251) asserts that the entry's time stays.

**File**: `cli/work-adapters/tests/sync_create.rs`

- `an_unsynced_item_that_a_run_did_nothing_for_keeps_its_entry`, once for a draft
  under `--no-promote` and once under `--pull-only`. This answers PP-978.
- `a_re_run_reconciles_the_pulled_id_and_advances_its_watermark` becomes
  `…_and_leaves_its_entry`, and expects `1_000`.

**File**: `cli/work-adapters/src/sync/baseline_store.rs` (unit tests)

- `recording_an_entry_that_differs_only_in_time_writes_nothing`.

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

- [x] `mise run test:unit:cli --filter 'package(work-adapters) + package(accelerator-work)'`
- [x] `mise run cli:check`

#### Manual Verification

- None.

## Phase 2: Everything Goes Through the Store

### Overview

Prepares the change of layout. Users see no difference, except that `work list`
warns about a damaged document.

### Changes Required

#### 1. A shared stand-in for the tests

**File**: `cli/work-adapters/src/sync/test_support.rs`, behind the existing
`test-support` feature, so that unit, integration and `work-cli` tests import it

An in-memory record that implements `FileReader`, `DirReader`, `AtomicWrite` and
`FileRemove` over a map of paths. It can fail the nth change or a given path with
a given error. It replaces the private ones in `baseline_store.rs`,
`tests/sync_run.rs`, `tests/sync_run_real_client.rs`, `tests/sync_create.rs`,
`tests/sync_apply.rs`, `tests/sync_recipe_migration.rs` and `IntegrationState` in
`support/repo.rs`, where each only records writes. The `Spy` of `sync_create.rs`
keeps its own faults. Fakes that only wrap the disk (`tests/sync_realign.rs:31`,
`src/sync/created_baseline.rs:70`, `tests/sync_create.rs:2695`) become `RealFs`
and `FileCorpusStore`.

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
sync does (`run.rs:2500`).

Callers that pass an `AtomicWrite` pass a `SyncStore`: `creation.rs:699`,
`realign.rs:62` (`writer_at`), `migrate-cli/src/sync_baselines.rs:21`,
`work-cli/src/identity_workspace.rs:319`, `work-cli/src/rekey.rs:347`,
`work-cli/src/update.rs:289` and `425`. `CreationStore` (`creation.rs:77`) becomes
`SyncStore + ExclusiveCreate`, so that it can be passed as one. The readers of
`Creation` (`creation.rs:153`) and `realign_baselines` (`realign.rs:61`) become
`RecordReader`.

#### 3. `work list`

**File**: `cli/work-cli/src/list.rs`

- `classify_labels` (670) builds a `BaselineStore` and loads. The Sync column
  shows when the store `holds_a_record()`, a new method. What `load` reports goes
  into the listing's `warnings`, in the words that `work sync` uses, from one
  shared function. Red first: a document with conflict markers is named on
  stderr, and every item is still listed.
- `rewrites_on_push` (566) asks for the entry of each listed item, in place of
  going through `baseline.ids()`. `Baseline::ids` then has one caller, a test in
  `create.rs:1459`, which changes to `get`; `ids` goes.
- `resolve_states` takes the integration's folder, not the file's parent.

#### 4. The local check of an approval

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

- [x] `mise run test:unit:cli --filter 'package(work-adapters) + package(accelerator-work) + package(accelerator-migrate)'`
- [x] `mise run cli:check` and `mise run pup:check`
- [x] `uv run --frozen pytest .claude/skills/orchestrate-work/tests`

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
| `an_own_file_wins_over_the_old_document` | The own entry, also when the old document holds `PP-12` and `pp-12` |
| `an_entry_of_every_kind_is_read_from_either_place` | With a recipe, without, unknown recipe, marked; unknown keys survive a write |
| `recording_an_entry_that_differs_only_in_time_writes_nothing` | Neither over an own file nor over the old document |
| `a_damaged_own_file_hides_the_old_entry` | No entry for it, every other one intact, and the path reported; for markers, a cut-off file, an array, invalid UTF-8 and a read error |
| `recording_over_a_damaged_own_file_replaces_it` | A whole entry |
| `a_removal_reaches_both_places` | Neither holds it; every other value is equal, also one that is no object and one with an unknown key |
| `a_removal_that_cannot_change_the_old_document_keeps_the_own_file` | Error, file there; for a failed write, and for a document that cannot be parsed |
| `a_removal_reads_the_old_document_again` | An entry that was added meanwhile is still there |
| `a_rename_moves_an_entry_from_either_place` | Under the new ID only, values equal |
| `a_rename_goes_on_when_the_old_document_cannot_be_parsed` | The own file is under the new ID, the document's bytes are unchanged, no change is left |
| `a_rename_of_case_alone_writes_nothing` | No write, found under the new ID |
| `an_id_that_is_no_file_name_is_refused` | `""`, `.`, `..`, `a/b`, `/abs`; `UnsafePath` with the ID; nothing written |
| `a_verdict_reaches_an_own_file_in_either_case` | The verdict for `PP-12` is in `pp-12.json` |
| `a_settlement_that_fails_for_one_entry_saves_the_others` | The error names that path |
| `only_entry_files_are_read` | A real staged name (`.tmp-` and six characters), `note.md` and a folder `x.json` are skipped; the ID `.0001` is read back |

#### 2. The store

**File**: `cli/work-adapters/src/sync/baseline.rs`

- Test first: `an_entry_is_found_in_either_case`,
  `setting_an_entry_replaces_every_spelling_of_its_id`,
  `removing_an_entry_ignores_case`. Then `get`, `judge`, `set` and `remove` as
  in D6.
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

One function decides which entry counts, for the whole record and for one item:

```rust
pub fn load(&self) -> Result<(Baseline, Vec<Degradation>), StoreError> {
    self.entries_of(&self.ids_with_own_files()?)
}

fn entries_of<S: AsRef<str>>(
    &self,
    ids: &[S],
) -> Result<(Baseline, Vec<Degradation>), StoreError> {
    let own: Vec<(&str, OwnEntry)> = ids
        .iter()
        .map(|id| (id.as_ref(), self.own_entry(id.as_ref())))
        .collect();
    let (mut baseline, mut degradations) = self.old_document()?;
    for (id, own) in own {
        match own {
            OwnEntry::Absent => {}
            OwnEntry::Held(entry) => baseline.set(id, entry),
            OwnEntry::Damaged(path) => {
                baseline.remove(id);
                degradations.push(Degradation::EntryFileUnreadable { path });
            }
        }
    }
    Ok((baseline, degradations))
}
```

The own files are read before the old document, the reverse of a removal's
order, so a listing beside a removal never uses the old entry. A name counts
when it ends in `.json`. A reader's `None` means absent, so a folder or a file
that has just gone is skipped.

One function says what a removal changes, and a rename is one step more:

```rust
pub fn after_renaming(
    &self,
    old: &str,
    new: &str,
) -> Result<Vec<RecordChange>, StoreError> {
    if old.eq_ignore_ascii_case(new) {
        return Ok(Vec::new());
    }
    let (held, _) = self.entries_of(&[old])?;
    let mut changes = Vec::new();
    if let Some(entry) = held.get(old) {
        changes.push(RecordChange::written(self.entry_path(new)?, entry));
    }
    changes.extend(self.after_removing(old)?);
    Ok(changes)
}
```

A `RecordChange` is a path and the content that it will have, or none.
`after_removing` gives the old document without the entry, when it holds it, and
then the own file's absence, when there is one, damaged or not. An old document
that cannot be parsed holds no entry here and is left out; `remove` alone checks
for it first and refuses. `rename` and `remove` apply these lists in order, so
what the re-key predicts is what is written.

- `record`, `accept_rewrite` and `seed` ask `entries_of` for the one item. All of
  them, and `finalise_run`, write through one private `save`, which compares,
  finds the path and writes. `record` opens two files, so a run that records many
  items does not read the whole record for each.
- `finalise_run` applies blanks and verdicts in memory, saves each entry that
  differs, goes on after a failure, and returns `Result<(), Vec<StoreError>>`.
  `finalise_baseline` joins the texts into the one `baseline-set` line.
- Taking an entry out of the old document edits its `serde_json::Value`, so that
  nothing else in it is lost. `Baseline::render` and the `timestamp` field then
  have no use and go. Tests that need an old document build it from
  `Entry::render`, in `test_support.rs`.
- Goes: `unparseable_copy`, `load_for_writing`, `write_document`, `renamed`,
  `rendered_after_renaming`, and the two tests of the copy.

#### 3. The re-key

**File**: `cli/work-adapters/src/rekey/execute.rs`

The existing tests first, since they would pass without looking at the new
files. In `tests/support/mod.rs`, `Repo::new` seeds `PP-760` in both places with
different values, and `Repo::tree` collects `last-sync/` too. The loops that kill
a re-key at every write, over git and jj (`tests/rekey_run.rs`), then cover each
step of the rename; their two pinned counts change. New:

- `a_run_plan_that_names_only_the_old_document_is_resumed`, for a re-key that an
  older release began, with the entry in an own file;
- `discarding_a_re_key_stopped_inside_the_rename_lists_its_files`: refused, the
  new file under what to remove, the old document under what to restore.

`touched_by` (76) and `intended_by` (109) take the paths and the states from
`after_renaming`.

**File**: `cli/work-adapters/src/retirement.rs`

`retirement_outstanding` (537) asks whether `after_renaming` has a change left.
Tests: `a_finished_re_key_of_case_alone_is_not_outstanding`,
`a_damaged_file_under_the_old_id_is_outstanding`.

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

Nothing more to do: the shared function of Phase 2 names both kinds.

**File**: `cli/work-cli/src/update.rs:395`

`push_failure` drops the result of `remove` and always says that the entry was
cleared. Red first: when the old document cannot be written, or not be parsed,
the message says that the entry could not be cleared, names the path, and no
longer promises a conflict.

#### 5. Commands and migrations

Tests that read `last-sync.json` after a write read through the store: in
`cli/work-cli/src/{sync,update,create,list}.rs` and `test_support.rs`, and in
`cli/migrate-cli/tests/{migration_0008,migration_0012,full_registry_over_git}.rs`.
Checks that *no* record was written have to look into `last-sync/` too:
`baseline_exists` in `cli/work-cli/tests/cli_sync_targets.rs:63`,
`baseline_written` in `cli/work-cli/src/sync.rs:6123`, and
`cli/work-adapters/tests/sync_realign.rs:311`. New ones:

- each of `create --push`, `promote`, `update --push` and a targeted sync, with no
  record before: one file, no old document;
- `update --accept-rewrite` on an item that is only in the old document;
- a terminal failure of a push, and an adoption, with the entry in both places;
- migrations 0008 and 0012 over an old document: own files for the items that
  they rewrote, the old document unchanged, the same states after;
- `{number:04d}`, `{key}-{number:04d}`, and `{tracker}` with a Jira, a Linear and
  an `sc-` key: each entry read back; `PP-12` found as `pp-12`, one file;
- at the engine, three items, the second cannot be written, once because the write fails and
  once because its ID is `..`: one `baseline-set` failure that names the path or
  the ID, the other two saved;
- two items, the first one's own file holds conflict markers, and the old
  document has an entry for it: `work list`, `work sync --preview` and
  `work sync` name the path on stderr, and the second item's state is right. The
  first is a conflict when its sides differ, and gets a whole entry when they
  agree.

#### 6. The merge

**File**: `cli/work-adapters/tests/sync_record_merge.rs` (new)

The engine runs in memory, with the recording tracker, over an old document that
holds three neighbouring items, each with a verdict. It runs once for each of two
branches. The base and the two results are then written into a repository.

| Case | Conflicted paths |
| --- | --- |
| Two existing neighbours, one targeted run each | None; both entries load |
| Two new items with consecutive keys | None; both entries load |
| The same item, changed differently | That item's file alone |

Two tests, `branches_join_in_jj` and `branches_join_in_git`, run each case as a
merge and as a rebase, each time in a new repository in a subfolder of a
`Workbench`. Both read the conflicts through `InProcessProbe::status_report`, as
`vcs-adapters/tests/conflicts.rs` does. The clean cases use `git` and `jj`, which
fail on a non-zero exit. Only the third uses `git_allow_failure`, and the
expected path shows that the merge did run.

A third test needs no repository: the paths that each run changed are exactly
its item's file, for the targeted runs and for a whole-corpus run with one
changed item. `support::repo::Repo::sync` (576) takes the selection as a
parameter for this.

#### 7. Documents

**File**: `skills/work/sync-work-items/SKILL.md:454`

- The `baseline-set` bullet: the line names the file; it is
  `<work.integration>/last-sync/<id>.json` under
  `accelerator config path integrations`.
- One bullet for each new warning, with what to do.
- One short paragraph: everyone who syncs a repository upgrades together; an
  older release reads and writes `last-sync.json` alone. It can then report a
  conflict that is none, or take the other side of an item. Do not adopt or
  re-key with it once `last-sync/` exists. What to do: empty the item's own
  file.

**File**: `skills/work/list-work-items/SKILL.md:30` and `:150`

"when a sync record exists (`last-sync/`, or the older `last-sync.json`)".

**File**: `tests/unit/tasks/test_sync_work_items_skill_structure.py:411`

Red first: the section names `last-sync/<id>.json`, and the skill says "upgrade
together".

**File**: `CHANGELOG.md`, under `[Unreleased]`

- *Changed*: where entries go, that an unchanged item is left alone, and so that
  branches which sync different items no longer conflict.
- *Migrations*: nothing to run; `last-sync.json` stays and is still read; commit
  the new folder; upgrade together, with the effects and the advice of D1; a
  branch that changed `last-sync.json` before the upgrade merges as before. The
  existing entry "Everyone who syncs a repository should upgrade together" gets the new
  reason.

`README.md` and `docs-site/` do not name the record.

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:cli`
- [x] `mise run test:unit:tasks --filter sync_work_items`
- [x] `mise run check`, with `public-api:check` showing no drift
- [x] `rg last-sync.json cli --glob '!**/tests/**'` names the old document only
- [ ] `mise run` exits 0

#### Manual Verification

- None.

---

## Testing Strategy

Each phase starts with its red tests. The store's own tests carry the rules; the
engine, the commands and the migrations each prove that they go through it.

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
| 1 | 50 / 120 | 130 / 90 |
| 2 | 130 / 60 | 230 / 250 |
| 3 | 300 / 190 | 580 / 160 |

## References

- Work item:
  `meta/work/PP-1118-stop-sync-record-conflicts-between-branches-that-sync.md`
- Research:
  `meta/research/codebase/2027-01-01-PP-1118-one-sync-record-file-per-item.md`

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: Write an entry only when more than its time changes

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - move the time of every settled item at the end of a run, as before
  - move the time alone, in a file that is not committed
- **Why**: two branches that each sync cannot merge a time that both moved, and
  the time only saves a hash of a file that nobody touched.
- **Cost**: an unchanged item that was touched after its last recorded sync is
  hashed on every run.
- **Enforced at**:
  - `cli/work-adapters/src/sync/baseline.rs` — `pub fn records_the_same_sync_as(&self, other: &Self) -> bool {`
  - `cli/work-adapters/src/sync/baseline_store.rs` — `held.records_the_same_sync_as(&entry)`
- **Pinned by**:
  - `cli/work-adapters/tests/sync_run.rs::a_full_sync_of_unchanged_items_writes_nothing`
  - `cli/work-adapters/tests/sync_run.rs::an_edit_after_a_sync_that_wrote_nothing_is_reported`

### D2: An item without an entry has the time zero

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep the time of the whole document as the fallback
- **Why**: no run moves that time any more, and such an item is answered before
  its time is looked at.
- **Cost**: none.
- **Enforced at**: `cli/work-adapters/src/sync/fetch.rs` — `stamps.map_or(0, |stamps| stamps.local_synced_at)`
- **Pinned by**: `cli/work-adapters/tests/sync_fetch.rs::an_item_is_gated_on_the_time_of_its_own_entry`

### D3: An approval outlives an added or changed entry file, not a deleted one

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - ignore every path below `last-sync/`
  - keep `last-sync.json` as the only ignored path
- **Why**: a sync commit adds and changes entry files and nothing else there. A
  deletion, a deeper path or another tracker's entry is not what a sync commit
  makes, so it needs a look.
- **Cost**: a re-key between approval and merge asks for a new approval.
- **Enforced at**:
  - `.claude/skills/orchestrate-work/scripts/approved_diff.py` — `def is_sync_record(path: str, tracker: str) -> bool:`
  - `.claude/skills/orchestrate-work/scripts/diff_fingerprint.py` — `CONTENT_SHAPES = (["mode 100644"], ["new file mode 100644"])`
- **Pinned by**:
  - `.claude/skills/orchestrate-work/tests/test_approval.py::test_an_entry_of_the_sync_record_keeps_the_approval`
  - `.claude/skills/orchestrate-work/tests/test_approval.py::test_any_other_change_beside_the_entries_ends_the_approval`

### D4: One file for each item, beside the old document

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - one line for each item in one file
  - a migration that converts the old document
  - a merge driver
- **Why**: neighbouring lines still conflict, and new items take consecutive
  keys. Reading both places gives the outcome without a conversion that would
  conflict with every open branch.
- **Cost**: a few hundred small files, and two places to read until the old
  document goes.
- **Enforced at**:
  - `cli/work-adapters/src/sync/baseline.rs` — `pub fn entry_path(old_document: &Path, id: &str) -> Option<PathBuf> {`
  - `cli/work-adapters/src/sync/baseline_store.rs` — `fn entries_of<S: AsRef<str>>(`
- **Pinned by**:
  - `cli/work-adapters/tests/sync_record_merge.rs::branches_join_in_git`
  - `cli/work-adapters/tests/sync_record_merge.rs::branches_join_in_jj`

### D5: A damaged entry file hides the old entry

- **Decided in**: plan
- **Status**: active
- **Alternatives**: fall back to the entry in the old document
- **Why**: the old entry may be out of date, and an out-of-date entry can turn a
  conflict into an overwrite.
- **Cost**: the item is a conflict until somebody resolves it, even when the old
  entry was right.
- **Enforced at**: `cli/work-adapters/src/sync/baseline_store.rs` — `.push(Degradation::EntryFileUnreadable { path });`
- **Pinned by**:
  - `cli/work-adapters/src/sync/baseline_store.rs::a_damaged_own_file_hides_the_old_entry`
  - `cli/work-cli/src/sync.rs::a_damaged_entry_file_costs_its_own_item_alone`

### D6: A removal takes the old document first

- **Decided in**: plan
- **Status**: active
- **Alternatives**: delete the own file first
- **Why**: a removal that stops half-way then leaves the newer entry, never the
  older one alone.
- **Cost**: a removal fails while the old document cannot be parsed.
- **Enforced at**: `cli/work-adapters/src/sync/baseline_store.rs` — `Ok(without_the_entry`
- **Pinned by**: `cli/work-adapters/src/sync/baseline_store.rs::a_removal_that_stops_half_way_never_leaves_the_older_entry`

### D7: An entry is found in either letter case

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep the ID's case in the file name
- **Why**: two names that differ only in case are one file on some file systems
  and two on others.
- **Cost**: a lookup that misses goes through every entry.
- **Enforced at**: `cli/work-adapters/src/sync/baseline.rs` — `fn spelling_of(&self, id: &str) -> Option<&String> {`
- **Pinned by**: `cli/work-adapters/tests/sync_run.rs::an_entry_is_read_back_under_every_shape_of_id`

### D8: A re-key records only the files it changes

- **Decided in**: plan
- **Status**: active
- **Alternatives**: always record the old document
- **Why**: what the re-key predicts is then what it writes, so a resume tells
  its own writes from an edit, and a discard lists what to revert.
- **Cost**: each entry of a re-key reads the record twice.
- **Enforced at**:
  - `cli/work-adapters/src/rekey/execute.rs` — `fn record_changes_of(`
  - `cli/work-adapters/src/retirement.rs` — `let record_outstanding = ports.baseline.is_some_and(|record| {`
- **Pinned by**:
  - `cli/work-adapters/tests/rekey_run.rs::a_run_plan_that_names_only_the_old_document_is_resumed`
  - `cli/work-adapters/tests/rekey_run.rs::discarding_a_re_key_stopped_inside_the_rename_lists_its_files`

### D9: Accepting a rewrite fails only when no entry can be read

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: fail whenever the old document cannot be parsed
- **Why**: an own file that can be read is certain, whatever the old document
  holds.
- **Cost**: none.
- **Enforced at**: `cli/work-adapters/src/sync/baseline_store.rs` — `.find_map(|degradation| self.hiding_an_entry(degradation))`
- **Pinned by**:
  - `cli/work-adapters/src/sync/baseline_store.rs::accepting_where_a_damaged_file_may_hold_the_entry_names_it`
  - `cli/work-adapters/src/sync/baseline_store.rs::a_damaged_old_document_does_not_stop_accepting_from_an_own_file`

### D10: A refused write names the entry's file

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: pass on the store's error, which names the folder
- **Why**: every item's file is in one folder, so the folder does not say whose
  entry was lost.
- **Cost**: the message no longer shows the folder that has to be opened up as a
  path of its own.
- **Enforced at**: `cli/work-adapters/src/sync/baseline_store.rs` — `fn naming_the_file(path: &Path, error: StoreError) -> StoreError {`
- **Pinned by**: `cli/work-adapters/src/sync/baseline_store.rs::a_write_refused_for_its_folder_names_the_file`

### D11: Put the upgrade advice in the guide, not in the skills

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: change both skills as the plan says
- **Why**: a changed skill needs paid eval runs. The command decides when the
  Sync column shows, and its warnings say what to do, so the old text of
  `list-work-items` stays true enough. Only the remedy of a failed
  `baseline-set` in `sync-work-items` named the wrong file and folder.
- **Cost**: `list-work-items` still names `last-sync.json` alone, so one
  acceptance criterion stays open.
- **Enforced at**:
  - `skills/work/sync-work-items/SKILL.md` — `its file, `<work.integration>/last-sync/<id>.json` under`
  - `docs-site/src/content/docs/guides/sync-work-items.mdx` — `## The sync record`
- **Pinned by**: `tests/unit/tasks/test_sync_work_items_skill_structure.py::test_a_run_level_failure_names_the_baseline_file`
