---
type: "codebase-research"
id: "2027-01-01-PP-1118-one-sync-record-file-per-item"
title: "One Sync Record File Per Work Item"
date: "2027-01-01T20:53:05+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1118"
parent: "work-item:PP-1118"
topic: "Storing the tracker sync record as one file per work item, and what the change has to touch"
tags: ["research", "codebase", "sync", "baseline", "merge-conflicts"]
revision: "e195b486edfc"
repository: "accelerator"
last_updated: "2027-01-01T20:53:05+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# One Sync Record File Per Work Item

**Date**: 2027-01-01 (UTC)
**Author**: Toby Clemson
**Git Commit**: e195b486edfc (`main`)
**Repository**: accelerator

## Research Question

How can the sync record (`<integrations>/<tracker>/last-sync.json`) become one
file per work item, so that branches which sync different items never conflict:
what reads and writes it, what has to change, what happens to existing projects
and mixed releases, and what is the smallest change that gives the outcome?

## Summary

- **The change is small in production code.** One module writes the record
  (`BaselineStore`), and one function names the file (`baseline::path`). The
  cost is in tests: about 130 places in 17 test files name the file, build the
  store or parse its content.
- **No migration is needed.** If the CLI reads both places, the item's own file
  first and the old document second, and adds or updates entries only in own
  files, the old document stops changing on the day of the upgrade. The
  conflicts end there. Nothing has to be converted and nothing has to be
  refused.
- **Converting is worse than not converting.** In a trial, a branch that
  converts the whole record conflicts with every open branch that syncs. An
  additive write conflicts with none of them, not even with a branch written by
  an older release.
- **Three things need care**: the time rule (`local_synced_at`), without which
  a whole-corpus sync still conflicts with everything; the re-key, which
  predicts the record as one rendered document; and removals, which must reach
  both places.
- **Estimate**: three phases; roughly 450 lines added and 250 removed in
  production code, and 700 added and 300 removed in tests. Size M.

## Detailed Findings

### The trials

All ran in throwaway jj repositories on the real record of `main` (548
entries). "Per line" has one line per entry and no `timestamp`. "Both places" is
the recommended layout: the old document as it is, plus one file for each entry
that changed. Merge and rebase gave the same result in every case.

| Two branches | Today | Per line | Per file | Both places |
| --- | --- | --- | --- | --- |
| Items far apart | conflict | clean | clean | clean |
| Neighbouring items | conflict | conflict | clean | clean |
| Two new items, consecutive keys | conflict | conflict | clean | clean |
| One changed, a new one beside it | conflict | conflict | clean | clean |
| One removed, its neighbour changed | conflict | conflict | clean | not run |
| Whole-corpus sync as it works now, one item | conflict | conflict | conflict | conflict |
| The same under the new time rule | conflict | clean | clean | clean |
| Two whole-corpus syncs under the new rule | conflict | clean | clean | clean |
| The same item, different entries | conflict | conflict | conflict, its file | conflict, its file |
| The same item, equal entries | clean | clean | clean | clean |

**Real pull requests.** For each pair of pull requests that merged one after
the other, the entries that each really changed were put on two branches from
one base and merged:

| Pairs | Number | Conflict today | Conflict with a file per item |
| --- | --- | --- | --- |
| All | 37 | 34 | 5 |
| With no item in common | 29 | 29 | 0 |
| With an item in common | 8 | 5 | 5, each in the shared items' files only |

**Mixed releases and conversion:**

| Branch A | Branch B | Result |
| --- | --- | --- |
| Older release syncs item 1 | New release syncs item 2 | clean |
| Older release syncs item 1 | New release syncs item 1 | clean; the own file counts |
| Older release syncs item 1 | Older release syncs item 2 | conflict, as today |
| Converts the whole record | New release syncs item 2 | conflict in item 2's file |
| Converts the whole record | Older release syncs item 2 | conflict in the old document |
| Converts the whole record | Converts it and syncs item 2 | conflict in item 2's file |

**git and GitHub.** git was not run. git merges path by path, so two branches
that add or change files of different names have nothing to conflict on. The one
exception is its rename detection, which looks for a partner only when a file is
deleted. Here that is a re-key: the entry moves unchanged, and git would apply
the other branch's change of it to the new name, which is what is wanted. Two
entries of different items are not similar enough to be paired, since nearly all
of an entry is digests. The first two pull requests after the release show it
on GitHub at no cost.

### Who writes the record

`BaselineStore` (`cli/work-adapters/src/sync/baseline_store.rs:28`) is the only
writer. Each change reads the whole document, changes it in memory and replaces
it atomically.

| Call | Line | Used by |
| --- | --- | --- |
| `record` | 124 | `sync/apply.rs:1152`, `sync/created_baseline.rs:42` (create, promote), `work-cli/src/update.rs` (push), `sync/realign.rs:121` |
| `accept_rewrite` | 151 | `sync/rewrite_acceptance.rs:82` |
| `remove` | 197 | `sync/apply.rs:1491` (adoption), `work-cli/src/update.rs:396` (a push that failed for good) |
| `rename` | 209 | `retirement.rs:339` (re-key and promotion) |
| `rendered_after_renaming` | 220 | `rekey/execute.rs:132` |
| `finalise_run` | 260 | `sync/run.rs:360`, the end of every run |

Both removals mean something: afterwards the item must count as having no
entry, so that the next sync compares its two sides afresh. An entry left in the
old document would undo that. So a removal has to edit the old document when it
holds the item. That is rare, and the code for it exists.

### Who reads it

- `BaselineStore::load`, at five places in `sync/run.rs` (2366, 2507, 2569,
  2673, 2691), in `sync/identity_settlement.rs:448` and in `sync/realign.rs:109`.
- `work list`, past the store: `work-cli/src/list.rs:670-740` checks that the
  file exists, reads it, and uses its parent folder to find the repository. It
  should go through the store.
- `work sync` warns about an unreadable record in
  `work-cli/src/sync.rs:2498-2523`.
- `rekey/execute.rs:85` lists the file among the paths a re-key touches.
- Nothing in `cli/visualiser` or `hooks` reads it.

### The time rule

`finalise_baseline` (`sync/run.rs:341`) sets `local_synced_at` of every settled
item to the start of the run, and a whole-corpus run sets the document's
`timestamp`. Pull request #364 held such a sync: 502 entries changed, 4 of them
in more than the time.

The time has one reader, `local_change` in `cli/work/src/sync/classify.rs`: a
file not modified since then is taken as unchanged without hashing it. An older
value therefore only means more hashing, never a missed edit. An item with no
entry is answered before the time is looked at, so the document's `timestamp`
decides nothing for it either.

`record` already stores the start of the run for an entry that it writes
(`sync/apply.rs:1158`). So the rule is a deletion: `advance`,
`advance_document`, `run_start_epoch` and `definitively_reconciled`
(`sync/run.rs:458`) all go, and `finalise_run` keeps the blanked digests and the
verdicts. `record` also compares, and writes nothing when the new entry equals
the old one but for the time. This settles PP-978 and the main part of PP-965.

Cost: after a plain sync, every item is hashed again each time. That is what
happens today in every new workspace, where all files are newer than the
record.

### Reading two places

`load` can build the same in-memory `Baseline` as now: parse the old document
with the existing parser, then lay the files of `last-sync/` over it. Everything
after `load` stays. Entries of every kind survive, since each is parsed by the
existing `parse_entry`, including the older ones that take a missing
`local_synced_at` from the document.

The own file wins without comparing times. Comparing them would be wrong:
`work update --push` and a promotion store `0`, so the entry they just wrote
would lose to an older one.

When an older and a newer release both sync one item, one of them compares with
an entry that is out of date. Both sides then look changed. If they agree, the
item is settled and its entry rewritten. If they differ, it is reported as a
conflict, and nothing is overwritten. One rare case is worse: when one side was
set back to exactly the content of the out-of-date entry, the other side's
content is taken. A branch behind `main` has the same weakness today.

An unreadable own file must hide the old entry, not fall back to it, for the
same reason.

### Lost entries and duplicate issues

An item that has its `external_id` and no entry is never created again. It goes
through `recover` (`classify.rs`): synced when both sides agree, a conflict
otherwise. So no fault of the record can lead to a duplicate in the tracker.

### File names

- The writable patterns allow ASCII letters, digits, `.`, `_` and `-` in an ID
  (`skills/config/configure/SKILL.md`), and `{tracker}` gives `PP-1`, `ENG-1` or
  `sc-1`. All are plain file names. The longest here is 12 characters with the
  extension, and the 548 IDs stay distinct in lower case.
- A hand-written ID can be anything. `pending_push::for_item`
  (`sync/pending_push.rs`) already holds the check that is needed: the ID must
  be exactly one plain path component. The store that writes also refuses any
  path outside its root (`work-cli/src/sync/stores.rs`).
- Letter case: on macOS `PP-12.json` and `pp-12.json` are one file, on Linux two.
  Elsewhere the CLI compares IDs without case
  (`work/src/retirement.rs:341`). A lower-case file name gives the same result on
  both, at the price of names that look a little different from the IDs.
- An entry stays on one line. With one key per line, two versions of an entry
  could merge into a mixture that describes neither.

### Atomic writes and locks

- `store::atomic_write` stages a file beside the target, syncs it, renames it
  and syncs the folder. It creates missing folders below its root. Each entry
  file gets this as it is. The staged files are named `.tmp-*`, which
  `.accelerator/.gitignore` covers; `load` must read only `*.json` names that do
  not start with a dot.
- There is no `sync.lock`. Every writing command holds the identity-run lock
  (`.accelerator/state/locks/identity-run.lockdir`), so two of them never write
  at once. Readers take no lock. They may see some of a run's entries and not
  others, each whole.
- A run that fails to write one entry can go on with the next. Today a failure
  loses the whole document's change.

### The re-key

`rekey/execute.rs` records each path it is about to write with the digest it
will have, so that an interrupted re-key can be finished or undone. For the
record it asks for the whole rendered document. With own files that becomes:
the old file absent, the new one with the entry's content, and the old document
without the entry when it held one. A rename is then up to three steps in place
of one: write the new file, take the entry out of the old document, delete the old
file. In that order a kill leaves the entry under both IDs, and a repeat
completes it. A removal goes in the same order, so that an out-of-date entry in
the old document never comes back into use. It is
the last step of a retirement, so nothing after it can fail. A re-key that
changes only letter case must not delete the file it just wrote; it has nothing to do at all.

### Migrations

Twelve exist. `realign_baselines` runs inside 0008 and 0012 through the
`SyncBaselines` port. It loads and records through the store, so it works
without a change and writes own files. Its tests read the old file and have to
be changed.

A new migration is a type in `cli/migrate/src/migrations/`, registered in
`registry.rs`, with a case in `migrate-cli/tests/full_registry_over_git.rs`. A
later one that empties the old document would be about 50 lines: for each
tracker, write a file for each entry that has none, then delete the document.

### Ignore rules

`.accelerator/.gitignore` ignores `pending-push/`, `conflicts/` and `adopted/`
below each tracker, and `.tmp-*`. The tracker's own file ignores `viewer.json`,
`.refresh-meta.json` and `.lock/`. None matches `last-sync/`, so it is
committed with no change.

### Speed and size

| | One document | 548 files |
| --- | --- | --- |
| Read and parse, warm (Python) | 0.8 ms | 17 ms |
| Space on disk | 386 kB | 2.2 MB |

A run loads the record five times, so at most about 0.1 s more, next to network
requests. It gets part of that back: today each item synced rewrites 386 kB with
a sync to disk. The files appear one at a time, so the full number is reached
slowly or never.

### One burst to expect

546 of the 548 entries hold no verdict on their last push (`rewritten_on_push`
is absent). A whole-corpus sync that reads the bodies stores a verdict for each
settled item, which is a real change of the entry. In the new layout, that can
be up to 546 new files in one pull request, once. A verdict leaves
`local_synced_at` alone, so two branches that both do it write equal files and
merge cleanly. A branch that syncs one of those items meanwhile can conflict in
that item's file.
Syncs here name their items with `--target`, so it may never happen. It was not
tried, since it needs the tracker.

### The local skills

- `.claude/skills/orchestrate-work/scripts/approved_diff.py:26` names
  `last-sync.json` as the path that may change without ending an approval. It
  compares with a set of paths; it needs a rule for the folder as well. If this
  does not reach `main` before the release is used, every sync after an approval
  ends it. About 20 lines and 4 tests.
- `.claude/skills/land-pr/scripts/merge_state_file.py` merges two versions of
  the document. It stays for branches of older releases.
- The skills `sync-work-items` (line 456) and `list-work-items` (lines 30 and
  150) name the file in their text.
  `tests/unit/tasks/test_sync_work_items_skill_structure.py:415` pins the first.

### What PP-1122's plan can drop

From its own section "If the Record Becomes One File for Each Item":

- Phase 1, the merge by entry, with its appendix and criteria 1 and 2: about 130
  lines of scripts and 220 of tests, one phase of nine.
- The rehearsal of a conflict on the record in Phase 6.
- In Phases 2 and 3, the check that no other entry differs becomes "no other
  file of the record changed", and carrying an entry becomes copying a file.
- The cost to other open pull requests: N CI runs for N ready items, in place of
  up to N(N+1)/2.

Its plan must allow for both places: until an item is synced by the new release,
its entry is in the old document only.

## Options

| Option | For | Against | Cost |
| --- | --- | --- | --- |
| **A. Read both places, write own files** (recommended) | Ends the conflicts at the upgrade. No day on which all must upgrade. Nothing to run | Two places until the follow-on. One more read path | M |
| B. A migration, and a refusal to sync before it | One format after it | One pull request of about 550 files that conflicts with every open branch. Everybody stops until it is merged. Rules for interrupted runs, for both formats present and for folding them | L to XL: about twice A |
| C. Convert at the first write | One format, no command to run | Every branch converts by itself, and two such branches conflict on each item either changed | M |

Smaller choices inside A:

| Choice | Recommendation | Other way |
| --- | --- | --- |
| File name | `last-sync/<id in lower case>.json` | The ID as written, with a search for a variant in another case |
| Which place wins | The own file | The later time; wrong for entries stored with `0` |
| An unreadable own file | No entry, a warning, replaced at the next write | Copy it aside as today's document is. The repository's history has both sides |
| One pull request or two | One. The time rule is a commit of its own | The time rule first. It gains little alone |

## Phases

1. **Leave the times alone.** Delete the advance of the watermark and of the
   document's time. Compare before writing. About 60 lines added, 120 removed;
   tests about 200.
2. **Own files beside the old document.** Path and name of an entry, `load`
   over both places, writes and removals per entry, failures per entry, the
   warning, `work list` through the store. About 300 lines added, 100 removed;
   tests about 600, most of them fixtures.
3. **The re-key, the documents and the local check.** The paths and contents a
   re-key predicts, the two skills, the changelog, `approved_diff.py`. About 90
   lines added, 30 removed; tests about 200. Then the check by hand in a jj
   repository.

`BaselineStore::new` takes a reader and a writer. It needs a listing of a folder
and a removal too. `SyncStore` (`sync/files.rs`) already joins writing and
removal. About 60 places build the store, most in tests, so a helper for tests
should come first.

## Architecture Insights

- The record has changed its shape before without a migration: `digest_recipe`
  and `local_synced_at` were both added by reading the older form and writing
  the newer one. Option A follows that.
- The store is a real boundary: with `work list` moved behind it, nothing
  outside the adapter knows how the record is laid out.

## Historical Context

- `meta/reviews/work/draft-qjbs7m-stop-sync-record-conflicts-between-branches-that-sync-review-1.md`
  reviewed the earlier version, which was option B.
- `meta/decisions/ADR-0044-remote-work-item-identity-in-external-id.md`: the
  link to an issue is in the work item, not in the record.

## Open Questions

- Whether the follow-on that empties the old document is worth doing at all. It
  buys one format and the removal of about 60 lines. It should wait until no
  open branch changes the document.
- Whether the burst of verdicts should be avoided. Recommended: accept it.
