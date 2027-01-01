---
type: "plan-review"
id: "2027-01-01-PP-1118-one-sync-record-file-per-item-review-1"
title: "Plan Review: One Sync Record File Per Work Item Implementation Plan"
date: "2027-01-01T21:10:36+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
parent: "plan:2027-01-01-PP-1118-one-sync-record-file-per-item"
target: "plan:2027-01-01-PP-1118-one-sync-record-file-per-item"
reviewer: "Toby Clemson"
verdict: "APPROVE"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "compatibility", "safety"]
review_number: 1
review_pass: 3
tags: ["sync", "baseline", "cli", "merge-conflicts"]
last_updated: "2027-01-01T21:10:36+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: One Sync Record File Per Work Item Implementation Plan

**Verdict:** REVISE

The layout is sound: the own file wins, an interrupted write or removal never
brings an old entry back, and no order of events creates a second issue in the
tracker. Ten major findings remain. One is a wrong outcome of the new release
itself, one is a risk with mixed releases that the plan does not state, and the
rest are duplicated rules, steps that cannot be done as written, and tests that
would prove less than they claim.

The lenses were chosen without asking, as the run allows no questions. Security,
performance, usability, documentation, standards, database and portability were
left out. Path escape was covered under correctness and safety.

### Cross-Cutting Themes

- **A removal over a damaged old document** (flagged by: correctness, safety) —
  it reports success, and the plan's own advice then brings the entry back.
- **Removals by an older release** (flagged by: compatibility, safety) — they
  reach the old document only.
- **The proof of the merge** (flagged by: test coverage, safety, code quality) —
  `Hermetic` runs git as well as jj, so no manual step is needed.
- **Own file against two spellings of an ID** (flagged by: correctness,
  compatibility).

### Findings

#### Critical

None.

#### Major

- 🟡 **Correctness, Safety**: A removal over a damaged old document lets the
  entry come back
  **Location**: D4, D5, Phase 3 section 2
  `drop_entry` sees no entry, deletes the own file and succeeds. Once the
  document is restored, the entry counts again. After an adoption it confirms the
  new link, and the sync pulls the other issue over the item.
- 🟡 **Compatibility, Safety**: D1 leaves out removals by an older release
  **Location**: D1, Phase 3 section 7
  After an adoption by an older release, the own file survives and confirms the
  new link, with the same result.
- 🟡 **Architecture**: Which entry counts is decided in two places
  **Location**: Phase 3 section 2
  `load` has one rule, and "the one entry that counts" a second one.
- 🟡 **Architecture**: The re-key's prediction and the rename are separate code
  **Location**: Phase 3 sections 2 and 3
  Today both share `renamed`. If they drift, a resume takes the run's own write
  for somebody else's edit.
- 🟡 **Architecture**: A `CreationStore` cannot be passed as a `SyncStore`
  **Location**: Phase 2 section 2
- 🟡 **Test Coverage**: The merge is proved by git only by hand
  **Location**: D8, Phase 3 section 6
- 🟡 **Test Coverage**: The filters name packages that do not exist
  **Location**: Phases 1 and 2, verification
  They are `accelerator-work` and `accelerator-migrate`.
- 🟡 **Test Coverage**: Helpers that know only `last-sync.json` pass without
  looking at the new files
  **Location**: Phase 3 sections 3 and 5
  `Repo::tree` in the kill tests of the re-key, and three "no record" checks.
- 🟡 **Test Coverage, Safety**: The `--discard` test expects a restore that does
  not exist
  **Location**: Phase 3 section 3
- 🟡 **Test Coverage**: Two criteria about a run's report have only store tests
  **Location**: Phase 3 sections 4 and 5
  Conflict markers in an own file, and an ID that is no file name.

#### Minor

- 🔵 **Correctness, Compatibility**: The own file loses when the old document
  holds two spellings of the ID
  **Location**: D6
- 🔵 **Correctness, Safety**: A file that has just gone, or a folder, counts as
  damaged
  **Location**: Phase 3 section 2
- 🔵 **Correctness**: A damaged file under the old ID is left behind by a resumed
  re-key
  **Location**: Phase 3 section 3
- 🔵 **Correctness, Safety, Architecture**: A rename that fails half-way leaves
  the new file after a rollback
  **Location**: D5
- 🔵 **Correctness, Compatibility**: The rule for the names of entry files is not
  stated; skipping every leading dot would lose valid IDs
  **Location**: Phase 3 section 1
- 🔵 **Safety**: `work update` says that the entry was cleared when it was not
  **Location**: Phase 3 section 4
- 🔵 **Safety**: `accelerator migrate` does not hold the identity-run lock
  **Location**: D2
- 🔵 **Safety**: A removal drops values that this build does not model
  **Location**: D5
- 🔵 **Safety**: A listing beside a removal can use the old entry
  **Location**: Phase 3 section 2
- 🔵 **Safety**: A folder that cannot be listed is not covered
  **Location**: D3
- 🔵 **Compatibility**: An older release can finish an interrupted re-key without
  moving the entry
  **Location**: D1
- 🔵 **Architecture**: Looking up without case in Phase 2 makes a re-key of case
  alone look unfinished until Phase 3
  **Location**: Phase 2 section 3
- 🔵 **Architecture, Test Coverage**: The list of readers and fakes to change is
  incomplete
  **Location**: Phase 2 sections 1 and 2
- 🔵 **Code Quality**: The type for several errors, and the one place for "write
  only what differs", are not stated
  **Location**: Phase 3 section 2
- 🔵 **Code Quality**: The stand-in for tests has two homes
  **Location**: Phase 2 section 1
- 🔵 **Test Coverage**: The test of an edit after a sync passes already, because
  the run's time is fixed in the past
  **Location**: Phase 1 section 1
- 🔵 **Test Coverage**: Disjoint sets do not show that a run changed only its own
  item's file
  **Location**: Phase 3 section 6

#### Suggestions

- 🔵 **Test Coverage**: Four checks repeat others or count writes
  **Location**: Phase 1 section 1, Testing Strategy

### Strengths

- ✅ The own file wins without comparing times, which would fail for entries
  stored with `0`.
- ✅ Leaving `local_synced_at` alone can only cost a hash. It cannot hide an
  edit.
- ✅ A lost or damaged entry leads to a comparison of both sides, never to a push
  or a pull.
- ✅ The plan removes the time rule instead of adding conditions to it.
- ✅ `work list` goes behind the store, so the layout is known in one module.
- ✅ No migration and no change of a public API is needed.

### Recommended Changes

1. **Refuse a removal while the old document cannot be parsed** (addresses: the
   first finding).
2. **State removals by an older release in D1, and the advice in the documents**
   (addresses: the second finding, and the interrupted re-key).
3. **One function for the entry that counts, one list of changes for removal and
   rename** (addresses: both architecture findings about duplicated rules, the
   damaged file under the old ID, and the re-key of case alone).
4. **One merge test over git and jj** (addresses: the merge proof).
5. **Correct the steps and tests that cannot work or prove nothing** (addresses:
   the other major findings).

## Per-Lens Results

### Architecture

**Summary**: The direction is sound and the layers are respected. Two rules are
written twice, and one change of a port does not compile as described.

**Findings**: three major (two places decide which entry counts; prediction
apart from the rename; `CreationStore`), two minor (readers not listed; Phase 2
not safe alone), one suggestion (the file left by a failed rename).

### Code Quality

**Summary**: Mostly deletion and reuse, tests first, no needless comments. Three
phases are reasonable: merging them would save no code.

**Findings**: three minor (error type; one `save`; two homes for the stand-in),
one suggestion (`KEEP_MERGE_FIXTURE` is permanent code for one check).

### Test Coverage

**Summary**: Most criteria map to a test of an outcome, and the cited tests are
where the plan says.

**Findings**: five major (git proof, filters, blind helpers, `--discard`, two
criteria without a command test), three minor, one suggestion.

### Correctness

**Summary**: The order of writes is right for every kill. One case gives a wrong
outcome.

**Findings**: one major (removal over a damaged document), five minor.

### Compatibility

**Summary**: Sync, push and the migrations are sound across releases. A re-key
that an older release began can be finished by the new one.

**Findings**: one major (D1), three minor.

### Safety

**Summary**: The layout is safe where it matters most. A failed entry write after
a push cannot cause a second push.

**Findings**: one major (removal over a damaged document), seven minor, two
suggestions.

## Re-Review (Pass 2) — 2027-01-01

**Verdict:** REVISE

### Previously Identified Issues

- ✅ All ten major findings — Resolved
- ✅ All minor findings — Resolved. The file that a failed rename leaves is
  accepted and stated in D5.
- ✅ The suggested cuts — Applied

### New Issues Introduced

- 🟡 **Correctness, Code Quality**: `Baseline::judge` still matches the exact ID —
  own files are keyed in lower case, so a verdict for `PP-12` would be dropped
  without an error. The pass before had missed it too.
- 🔵 **Safety, Architecture**: Where a removal refuses a damaged old document is
  not stated — placed in the shared function, it would also stop every re-key.

### Assessment

Both are local. Each needs a sentence and a test.

## Re-Review (Pass 3) — 2027-01-01

**Verdict:** APPROVE

### Previously Identified Issues

- ✅ **Correctness, Code Quality**: `Baseline::judge` — Resolved. It shares the
  lookup of `get`, with a test that reads the verdict back from the file. No
  other access to the entries by ID is left outside D6.
- ✅ **Safety, Architecture**: The place of the refusal — Resolved. `remove` alone
  refuses, and a test shows that a rename goes on.

### New Issues Introduced

None.

### Assessment

This pass checked the two corrections against the code, without new reviewers.
The plan is ready. Two risks are accepted and stated in it: an older release
that adopts an issue (D1), and a removal on one branch beside a sync of the same
item on another while its entry is only in the old document (D5).

---
*Review generated by /accelerator:review-plan*
