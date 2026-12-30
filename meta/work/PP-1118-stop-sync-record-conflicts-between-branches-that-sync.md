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
relates_to: ["work-item:PP-1093", "work-item:PP-978", "work-item:PP-1005", "work-item:PP-1103", "work-item:PP-963", "work-item:PP-876"]
tags: ["sync", "baseline", "migration"]
last_updated: "2026-12-30T10:52:03+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
blocks: ["work-item:PP-919", "work-item:PP-965", "work-item:PP-1069"]
---
# PP-1118: Stop Sync Record Conflicts Between Branches That Sync Different Items

**Kind**: Story
**Status**: Draft
**Priority**: High
**Author**: Toby Clemson

## Summary

As a maintainer with several pull requests open at once, I want branches that
sync different work items to merge without a conflict in the tracker sync
record, so that merging one pull request no longer forces a hand rebase of
every other one.

The sync record is `<integrations>/<tracker>/last-sync.json`, one per tracker
(Jira, Linear and Shortcut). This story changes how it is stored, in the CLI,
and provides the migration for existing records. A follow-on task applies it to
this repository.

**Deferred.** 2026-12-30 (UTC): the user decided to defer this item. Until it
is built, each pull request carries its own update of `last-sync.json` and the
conflicts are accepted, so that no duplicate work items appear in Linear. It
stays a draft.

## Context

The record holds one entry per work item: digests of its local and remote
content at its last sync, and the times. The code calls the record the
*baseline*. The CLI writes it as a single line of JSON and it is committed
beside the work items, so any two branches that each sync an item change the
same line and conflict. In this repository it holds 508 entries.

Below, the **old format** is that single JSON document, and the **new format**
is the one this item introduces.

On 2026-12-30 Toby Clemson decided to change the format, in the words "one line
for each item". Experiments on this repository's real record, in throwaway jj
0.43.0 repositories, then showed that one line per item does not reach the
goal. Merge and rebase gave the same result in every case:

| Two branches | Line per item, no timestamp | File per item |
| --- | --- | --- |
| Change two items far apart | clean | clean |
| Change two neighbouring items | conflict | clean |
| Add two neighbouring items | conflict | clean |
| Change one, add one beside it | conflict | clean |
| Remove one, change its neighbour | conflict | clean |
| Whole-corpus sync as it works now, change one item | conflict | conflict |
| Change the same item (must conflict) | conflict | conflict |

New items take consecutive keys, so adding neighbours is the usual case.
Blank lines between entries, or one JSON field per line, clear some of these
cases, but adding two neighbours still conflicts. Technical Notes gives the
method.

A *whole-corpus* sync is `work sync` with no `--target`. A *targeted* sync names
its items with `--target`. An *unsynced* item is one with no
`external_id`. It normally has no entry, but the format allows a leftover one,
and PP-978 asks what a run does with it. Two kinds of value make branches
collide whatever items they are about:

- **The document `timestamp`.** Only a whole-corpus sync moves it. A targeted
  sync leaves it alone. With one line per item, two branches that both move it
  conflict even when the items they changed are far apart.
- **Each entry's `local_synced_at`**, the time of the item's last sync, which
  PP-965 and PP-978 call its watermark. A run moves it for every item that
  matches the tracker at its end, whether or not the run changed it. Two recent
  whole-corpus syncs in this repository each rewrote about 500 entries in which
  nothing else had changed. No layout can merge that with another
  branch's change to one of those entries.

## Requirements

**Outcome**

- Two branches that sync different items merge and rebase with no conflict in
  the sync record, in jj, in git and in GitHub's own merge, with no merge
  driver and no per-clone setup.
- Two branches that change the same item's entry differently still conflict,
  and the conflict covers that item's entry only.
- The record holds no value shared between items. In particular the document
  `timestamp` goes.
- A run leaves an item's entry untouched when the only thing that would change
  is its `local_synced_at`. This holds for unsynced items too, so it settles
  PP-978 with "it does not move". It awaits confirmation (Open Questions, 2).
- The outcome holds for Jira, Linear and Shortcut, for a `paths.integrations`
  override, and for IDs under each `work.id_pattern` token: `{number}`,
  `{key}` and `{tracker}`. Two different IDs never share an entry. IDs that
  differ only in letter case count as the same ID, as elsewhere in the CLI. No
  ID can lead to a write outside the record.
- Each item's entry is a file of its own, in a directory for each tracker under
  `<integrations>/<tracker>/`. The plan chooses the names, which do not include
  `last-sync.json`. This is option 1 of Open Question 1, and all of the
  requirements and criteria are written for it.

**Readers and writers**

These read or write the record and move to the new format:

- the sync engine, `work list`, `work create --push`, `work promote`,
  `work update --push` and `work rekey`;
- the `sync-work-items` and `list-work-items` skills, which name the file, and
  the test that pins that text;
- the test fixtures that write or read `last-sync.json`.

Reading commands still read the old format as well (see Mixed versions). Only
*realignment* still writes it. Migrations 0008 and 0012 rewrite work
items and then realign the record, updating the digests of the items they
rewrote. Realignment updates each format that is present. It treats each format
separately, and touches only an entry that matched the item before the rewrite,
as today.

**Writing safely**

- Every write is atomic for each entry: after a failure or a kill at any
  point, each item has its whole old entry or its whole new one.
- A write touches only the entries of the items it is about.
- An entry that cannot be read, such as one holding conflict markers after a
  merge, affects that item alone. As for an unreadable record today, the item
  counts as having no entry, a warning names the entry's path, and the
  unreadable content is copied aside before a write replaces it. The old record
  is not used in its place.
- When one entry cannot be written, the run still writes the others.
- A run that cannot save the record reports it as today, as a `baseline-set`
  failure on stderr, naming the path.

**Migration**

- A new migration, run by `accelerator migrate`, converts every tracker's
  record. It keeps every entry and every value in it. That includes entries
  carrying a rewrite mark (the note that the tracker stored a pushed body
  differently), entries with fields this build does not know, entries whose
  `digest_recipe` (the version of the digest method) is unknown, and older
  entries with no recipe.
- There is one exception: an entry whose `local_synced_at` is absent, null or
  not a whole number of seconds takes the document's `timestamp`, or `0` where
  that is unusable too. That is how it is read today.
- It checks every tracker's record before it writes anything. One that is not
  a JSON object, or that holds an entry which is not one, stops the migration,
  which names the file and changes nothing for any tracker. So does one with
  two IDs that differ only in letter case, or an ID that is `..` or holds a
  path separator, and the message names the IDs.
- It removes an old-format record only once the new one is complete. It
  finishes the job when run again after an interruption, and does nothing on a
  migrated record.

**Mixed versions**

A *writing command* below is `work sync` without `--preview`,
`work create --push`, `work promote`, `work update --push`, or `work rekey`
without `--preview`. A *reading command* is `work list` or either `--preview`.
The rule goes by the command, not by whether anything would change.
`accelerator migrate` is neither. The rules look at the record of the configured
tracker (`work.integration`) alone.

- **No record yet.** The first write creates the new format.
- **Old format only.** A reading command works as before. A writing command
  refuses before it contacts the tracker or writes a file, and names the
  commands to run. These are the *migrate commands*: `accelerator migrate`,
  after `accelerator migrate --unapply` if the migration is recorded as
  applied. That happens when an older CLI starts a record in a repository that
  was migrated before it had one.
- **Both formats.** The migration was interrupted, a branch from before it was
  merged, or someone synced with an older CLI, which starts a fresh old-format
  record. The rules do not depend on which. A reading command uses the new
  record alone and warns on stderr naming both paths. A writing command refuses
  as above, naming both paths and the migrate commands.
- **Recovery.** Whenever the migration finds both formats, it folds the old
  record into the new one. Entries only in the old record are added. Where the
  two are equal, or differ only in `local_synced_at`, the new one stays. Where
  any item differs in another way, the migration names those items, changes
  nothing, and says how to keep either side. An unreadable entry in the new
  record also stops it with nothing changed. The message names the entry's path
  and says to delete it, after which the old record's entry is used if there is
  one. After an interruption every entry
  is equal, so the fold finishes the job. It ships in the first release,
  because without it a repository in this state could not sync.
- An older CLI cannot damage a new-format record.
- The changelog says what an older CLI does with a migrated repository, that
  everyone upgrades the plugin before a repository is migrated, and what to do
  with a branch that was open across the migration.

**Delivery**

The work has three stages:

1. The rule on `local_synced_at`. It works on the old format too, so it can be
   planned and merged before the layout is decided.
2. The new store, with its readers and writers.
3. The migration, the rules for mixed versions, the changelog and the two
   skills the plugin ships (`sync-work-items` and `list-work-items`).

- Every merge to `main` publishes a prerelease, so stages 2 and 3 reach `main`
  in one merge. The refusals must never be out without the migration.
- Before that merge, Toby Clemson confirms that every workspace and agent
  session that syncs this repository is held on the version before it.
- *The release* below is the prerelease that merge publishes. This story closes
  with it, and does not wait for a stable release.
- A follow-on task migrates this repository's record and updates `land-pr`. It
  has to wait for the release, and it is the step that ends the conflicts here,
  so it takes the same priority. It is raised when stages 2 and 3 are planned.

**Out of scope**

- Running the migration on this repository, and teaching the new format to
  `land-pr`, a skill local to this repository that merges the old one with
  `merge_state_file.py` (the follow-on task).
- What a sync decides, pushes, pulls or reports.
- A merge helper or merge driver (PP-1093), which stays deferred.
- The check over committed history that PP-1069 asks for.
- `catalogue.json` and the other files under `<integrations>`.

## Acceptance Criteria

*Combined* means a jj merge, a jj rebase, a git merge and a git rebase, each
with no merge driver configured, of two branches from one migrated base. Under
Merging, every item a branch syncs has a content change, so its entry differs
from the base.

**Merging**

- [ ] Given two branches that each sync a different existing item, once with
      the two far apart and once with them next to each other in ID order,
      when they are combined, then there is no conflict and both new entries
      are present.
- [ ] Given two branches that each add an item, with consecutive keys such as
      `PP-1113` and `PP-1114`, when they are combined, then there is no
      conflict and both entries are present.
- [ ] Given a branch that changes one item's entry, and in a second case
      removes it, and a branch that adds or changes the item next to it, when
      they are combined, then there is no conflict and both changes are
      present.
- [ ] Given two branches that change the same item's entry differently, when
      they are combined, then there is a conflict, it covers that item's entry
      only, and every other entry is intact.
- [ ] Given two open pull requests in a scratch GitHub repository that each
      add an item with consecutive keys, when the first is merged, then GitHub
      reports the second as mergeable. This is checked once by hand.

**Writing**

- [ ] Given no local or remote change to any item since the last sync, when a
      whole-corpus sync runs, and in a second case a targeted sync of one item,
      then no file of the sync record changes.
- [ ] Given one branch with a whole-corpus sync in which only item A changed
      and another with a targeted sync of item B, when they are combined, then
      there is no conflict and both new entries are present.
- [ ] Given a branch with a whole-corpus sync in which only item A changed, and
      another with a whole-corpus sync at a different time in which only item B
      changed, when they are combined, then there is no conflict and both new
      entries are present.
- [ ] Given an item in `drafts/` with a leftover entry, when a run with
      `--no-promote` finishes, then its `local_synced_at` has not moved. The
      same holds for an item outside `drafts/` with no `external_id` and a
      leftover entry, in a run with `--pull-only`.
- [ ] Given the old format, with stage 1 merged alone, and no local or remote
      change, when a whole-corpus sync runs, then every entry is unchanged and
      at most the document `timestamp` differs. The tests in stage 1's pull
      request show this. The first criterion above replaces it at stage 2.
- [ ] Given a new-format record in which one entry holds conflict markers, and
      in a second case is truncated, when `work list`, `work sync --preview`
      and `work sync` run, then the item counts as having no entry, stderr
      names the entry's path, every other item has the state and entry it
      would have had. Given that the item's local and remote content are
      equal, so that `work sync` writes it a new entry, then stderr also names
      a copy that holds the unreadable content byte for byte, and the next
      `work sync --preview` does not read that copy as an entry.
- [ ] Given an item that a whole-corpus sync left untouched, when it is then
      edited locally, then the next `work sync --preview` reports the local
      change. When its file is only touched, with the same content, then a
      whole-corpus sync changes no file of the record.
- [ ] Given a new-format record, and in a second case no record at all, when
      `work create --push`, `work promote`, `work update --push` and a targeted
      `work sync` each run on one item, then that item's entry is in the new
      format, every other entry is byte for byte unchanged and no
      `last-sync.json` exists.
- [ ] Given a run that writes three entries, of which the second write fails,
      when the record is read again, then the first and third entries are the
      new ones and the second is the old one, and the run reported
      `baseline-set` with the second's path.
- [ ] Given a process killed between staging an entry and putting it in place,
      when the record is read again, then every entry is wholly old or wholly
      new.
- [ ] Given a synced item, when `work rekey` gives it a new ID, then its entry
      is under the new ID with its values unchanged and none is under the old
      ID. When a step fails after the entry has moved and the re-key rolls
      back, then the record is as it was. When the process is
      killed while it moves the entry, then the entry is under at least one of
      the two IDs, and running `work rekey` again leaves it under the new one
      only.
- [ ] Given IDs under `{number:04d}`, `{key}-{number:04d}` and `{tracker}`
      (with a Jira, a Linear and an `sc-` Shortcut key), when their items are
      synced, then each entry is read back under its own ID.
- [ ] Given an entry written under `PP-12`, when its item is synced as `pp-12`,
      then the same entry is used and only one exists, on macOS and on Linux.
      Given items `PP-1` and `PP-01`, then each has its own entry. If the plan
      encodes IDs to make file names, then an ID and another that equals its
      encoded form also have their own.
- [ ] Given an item whose ID holds a path separator or is `..`, when each
      writing command runs on it, or `work rekey` would give an item such an
      ID, then the item is reported as failed, naming the ID, and nothing is
      written for it.

**Migration**

- [ ] Given an old-format record for each of Jira, Linear and Shortcut, under
      the default integrations path and under a `paths.integrations` override,
      when `accelerator migrate` runs, then every entry is present with every
      value unchanged, except that a missing, null or non-integer
      `local_synced_at` now holds the document's timestamp, or `0` where that
      is missing or not a whole number, and no old-format file is left.
- [ ] Given an old-format record holding an entry with a rewrite mark, one
      with an unknown field, one under an unknown digest recipe and one with no
      recipe, when it is migrated, then `work sync --preview` reports the same
      state for every item as it did before.
- [ ] Given a migration stopped after some entries are written, after all are
      written but before the old file is removed, after one tracker of two is
      done, and before the migration is recorded as applied, when
      `accelerator migrate` runs again with no force flag, then each result
      equals that of an uninterrupted run.
- [ ] Given a migrated record and no old-format one, when the migration is run
      again after `--unapply`, then it changes no file of the record.
- [ ] Given a valid Jira record and a Linear record that holds conflict
      markers, and in further cases is truncated, is a JSON array, or holds an
      entry that is not an object, when `accelerator migrate` runs, then it
      fails naming the Linear file and no tracker's record changes. The same
      holds, naming the IDs too, for a Linear record that holds both `PP-12`
      and `pp-12`, one that holds `..` and one that holds `a/b`.
- [ ] Given an old-format repository with migrations 0008 and 0012 also
      pending, and a synced item that each of them rewrites, when
      `accelerator migrate` runs, then those items are still reported as
      synced after it, and an item with a local edit from before the run is
      still reported as locally changed. The same holds when 0008, and in
      a second case 0012, is unapplied and runs over a new-format record. With
      both formats present, each updates a synced item's entry in both.

**Mixed versions**

- [ ] Given only an old-format record, when each reading command runs, then it
      gives each item the state, or for `work rekey --preview` the mapping,
      that the newest prerelease published before stage 2 gives it for the same
      fixture.
- [ ] Given only an old-format record, when each writing command listed above
      runs, then it exits non-zero naming the migrate commands that fit, with
      the migration recorded as applied and in a second case not, sends the
      tracker nothing and changes no file. Running those commands clears the
      refusal.
- [ ] Given both formats, with the migration recorded as applied and in a second
      case not, when each writing command runs, then it exits non-zero naming
      both paths and the migrate commands that fit the case, sends the
      tracker nothing and changes no file. Each reading command reports
      from the new record alone and warns naming both paths.
- [ ] Given a migrated Jira record and an old-format Linear one, when Jira is
      the configured tracker, then every command works with no refusal or
      warning. When Linear is, then the rules for the old format apply.
- [ ] Given both formats, when the recovery is followed, then entries only in
      the old record are added, entries differing only in `local_synced_at`
      keep the new value, and the old file is gone.
- [ ] Given both formats and an item that differs in another way, when the
      migration runs, then it names the item and changes nothing. When its
      steps for keeping the old side, and in a second case the new side, are
      followed, then the record holds the chosen entry and every other one, the
      old file is gone and `work sync` no longer refuses.
- [ ] Given both formats and an unreadable entry in the new record, when the
      migration runs, then it names the entry's path and changes nothing. When
      its steps are followed, then the item has the old record's entry, or none
      if the old record has none, and the old file is gone.
- [ ] Given a migrated record, when the newest prerelease published before
      stage 2 runs `work sync` over the whole corpus with one item changed,
      then it writes a fresh `last-sync.json` and every byte of the new-format
      record is unchanged. That release's version and what it did are
      recorded, and the changelog says the same.
- [ ] Given a branch that synced an item before the migration, when the
      changelog's steps for such a branch are followed after the migration has
      merged, then only the new format remains and it holds that branch's
      entry.
- [ ] The changelog says that everyone upgrades the plugin before a repository
      is migrated.
- [ ] The `sync-work-items` and `list-work-items` skills name the new location
      and mention `last-sync.json` only as the old format.

Three checks are made once by hand: GitHub, the older release, and the
changelog's steps for an open branch. Their results go in the description of
the pull request that delivers stages 2 and 3.

## Open Questions

Both are for Toby Clemson and have been put to him. The first blocks planning
of stages 2 and 3. The second blocks nothing: this story follows the
recommendation unless he says otherwise.

1. **Which layout?** His words, "one line for each item", do not meet the
   outcome, because neighbouring items still conflict.
   - **Option 1: one small file per item**, in a directory per tracker. It
     merged cleanly in every experiment where the branches changed different
     items. The whole-corpus row in the table needs the rule in question 2 as
     well. It puts about 500 small files in the repository, and each pull
     request shows one file per item it syncs.
   - **Option 2: one line per item, no timestamp.** One file, easy to read,
     and fine for items far apart. New items added side by side still
     conflict, which is the usual case, so the merge criteria would have to
     be weakened.
   - **Option 3: one line per item, plus a merge helper.** The helper would
     settle the neighbouring case on a developer's machine, but GitHub does
     not run custom merge drivers, so its merge button would still be blocked.
     It also brings back PP-1093, which was deferred.

   Recommendation: option 1.
2. **May a run leave `local_synced_at` alone on an unchanged item?** The
   recommendation is yes. If not, whole-corpus syncs go on conflicting with
   every other branch that syncs, in any layout, and these criteria under
   Writing go: a whole-corpus sync with nothing changed, the whole-corpus and
   targeted pair, the pair of whole-corpus syncs, the unsynced items, the file
   that is only touched, and the one for stage 1 alone.

## Dependencies

- Blocked by: Toby Clemson's decision on the layout (Open Question 1), which
  gates stages 2 and 3.
- Not blocking: his answer to Open Question 2. Stage 1, closing PP-978 and
  amending PP-965 rest on it. If he answers no after stage 1 has merged, that
  stage is reverted.
- Order of the stages: stage 1 merges, then PP-965, then stages 2 and 3.
- Due when stage 1 is planned: amend PP-965's criterion, and record this story
  as a blocker on PP-965 and PP-1069. Due when stages 2 and 3 are planned:
  raise the follow-on task, which takes over the order below; add to PP-919
  what its entry below asks; note the order on PP-963, and the hold on versions
  on PP-1103 if its trial has not ended; and settle how a workspace is held on
  a plugin version. Due when the story closes: close
  PP-978 and reassess PP-1093, PP-1069 and PP-1005.
- Gate on merging stages 2 and 3: every workspace and agent session that syncs
  this repository, any running PP-1103 trial included, is held on the version
  before. Toby Clemson confirms it.
- Blocks:
  - The follow-on task that migrates this repository's record, not yet raised.
    Its order is below.
  - PP-919, which removes support for entries with no digest recipe. After it,
    the migration and its fold must still be able to read and carry such an
    entry. That lasts until the migration itself is retired, not only until
    this story closes. Its criteria also name `last-sync.json`, which has to
    change.
  - PP-965, which decides when a run may move `local_synced_at`. Its criterion
    that a settled item takes the run's start "as today" has to allow for this
    story's rule, and the two change the same function. It waits for stage 1.
  - PP-1069, a stale whole-file write that drops entries. Writing only the
    entries concerned removes the way that happens in the CLI. PP-1069 waits
    for this story, and then comes down to its check over committed history,
    for the new format.
- Order for the follow-on task. From the moment a workspace runs the new
  release, no writing command works in this repository until its record is
  migrated, so the upgrade and the migration belong together:
  1. The release is out. Workspaces here use the prerelease channel, so the hold
     on their version goes on until step 4.
  2. The batch pull request with the waiting sync entries (PP-1096, PP-1103,
     PP-1104, PP-1106, PP-1107, PP-1109 and PP-1111 to PP-1114) has merged, so
     that they are migrated with the rest. It has no number yet.
  3. PP-1103, the trial of the orchestration skills, has not started or has
     ended. It syncs drafts as it runs, and asks that those skills, `land-pr`
     among them, do not change during it.
  4. Toby Clemson confirms, by the installed plugin version, that every
     workspace and agent session that syncs this repository has upgraded.
  5. The migrated record and the `land-pr` change merge together the same day,
     with `work sync --preview` reporting the same states just before and just
     after. Branches still open then follow the changelog's steps.
- Coordinates with:
  - PP-978, whose question and two test cases this item takes over. PP-978 can
    be closed with it.
  - PP-963, the epic that holds PP-965 and PP-978. Its story list changes when
    PP-978 closes. Its stories that restructure the engine start after stage 2
    merges, or allow for the new store.
  - PP-876, field mapping in both directions, which adds fields to the same
    entries. Whichever lands second takes on the other's shape of entry.
  - PP-1093, the deferred merge helper. It is worth reassessing once this story
    ships. Option 3 would make it a prerequisite instead.
  - PP-1005, on what an older release drops when it rewrites an entry. An
    older CLI never writes a new-format entry, so this may remove its need.
- External: GitHub's merge, which cannot run a custom merge driver. The checks
  made by hand need a scratch GitHub repository, the older release from the
  plugin's published releases, and a stand-in for the tracker, so that the older
  release never syncs with the live one. The implementer sets them up.

## Assumptions

- Leaving `local_synced_at` alone on an unchanged item is treated as part of
  how the record is stored, not as sync behaviour. The value only lets a run
  skip hashing a file not modified since. An older value costs a hash and
  cannot hide an edit. Open Question 2 asks for confirmation.
- Refusing to sync over an old-format record is preferred to syncing in both
  formats. It asks one extra step of anyone who upgrades, and keeps the
  old-format writer to the realignment that earlier migrations need.

## Technical Notes

- `cli/work-adapters/src/sync/baseline.rs` holds the document, its parser and
  renderer, and `path`, the one place that names the file. `BaselineStore` in
  `baseline_store.rs` is the only writer. It reads and rewrites the whole
  document for each change, and `finalise_run` moves the shared values.
- `fetch.rs` (`domain_entry`) uses the document timestamp for an item with no
  entry. `local_change` in `cli/work/src/sync/classify.rs` answers for such an
  item before it looks at the timestamp, so dropping it changes no result.
- `work rekey` predicts the record's content as one rendered document
  (`rendered_after_renaming`, used in `rekey/execute.rs`), and an item's
  retirement renames its entry as one step. Both assume a single file. With
  one file per item, a rename is a create and a delete.
- `realign_baselines` in `sync/realign.rs` runs inside migrations 0008 and
  0012 through the `SyncBaselines` port.
- `accelerator migrate` refuses a dirty tree, except for its own partial
  output, and records each migration in
  `.accelerator/state/migrations-applied`.
- Released CLIs, by reading their code: one that finds no `last-sync.json`
  takes the record as empty and writes a new old-format one. One that finds a
  `last-sync.json` it cannot parse as a JSON object copies it to
  `last-sync.unparseable.json` and replaces it. The new format must therefore
  not use that file name for other content.
- Method of the experiments: for each layout, a throwaway jj repository held a
  base commit with the 508 real entries in that layout and two commits on it,
  one for each branch. The two were combined by a merge commit, and separately
  by rebasing one onto the other, and the result was checked for conflicts and
  for the expected content.
- In a further experiment with one file per item, two branches that each ran
  the migration merged cleanly, except for an item changed on one of them,
  which conflicted in its own file. Running the migration on an open branch
  before merging is therefore a workable step for the changelog.

## Drafting Notes

- The outcome is the firm requirement. The layout is written provisionally as
  option 1, until Open Question 1 is answered, because the layout Toby Clemson
  named does not deliver the outcome.
- git was not run for the experiments. Git and GitHub are therefore checked by
  the acceptance criteria. Git also treats changes to touching lines as a
  conflict.
- High priority, because the user first asked for it to be finished in the
  session in which the user decided on the format change. The user deferred it
  later, on 2026-12-30 (UTC), as the Summary records, so the priority does not
  mean that it should be picked up now.
- Kept as one story although it is large. A format change without its
  migration and its refusals would leave repositories broken, so stages 2 and 3
  are released together. Stage 1 can go out alone.
- Moved this repository's own migration to a follow-on task, because it waits
  on a release, on everyone upgrading and on PP-1103, and would keep finished
  work open.
- Left PP-1093 deferred and separate. This item removes most of its need.

## References

- Related: PP-167, PP-1093, PP-1069, PP-919, PP-978, PP-1005, PP-965, PP-1103
- Migration guide: `skills/config/migrate/SKILL.md`
- ID patterns: `skills/config/configure/SKILL.md`
