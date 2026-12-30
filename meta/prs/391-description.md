---
type: "pr-description"
id: "391"
title: "[PP-1115] List, tick and move checklist items from the CLI"
date: "2026-12-30T13:25:30+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1115"
parent: "work-item:PP-1115"
relates_to: ["work-item:PP-1109"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/391"
pr_number: 391
tags: ["work-cli", "work-items"]
revision: "43261315338029523b626db3dda43a74c163a823"
repository: "accelerator"
last_updated: "2026-12-30T19:51:24+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1115] List, tick and move checklist items from the CLI

## Summary

`accelerator work` can now list the checklists of a work item, and tick, untick and move their items, so these changes no longer need a hand edit. A checklist is any section with check boxes, named in kebab case after its heading; no section of a particular name is needed. A request applies as a whole or is refused with the file unchanged; a move that fails has its own table below. These are phases 1, 2, 2a and 2b of PP-1115. No skill uses the commands yet: `/update-work-item` and `/stress-test-work-item` change in phases 3 and 4, in later pull requests, and PP-1115 stays open until then.

**The history holds two designs.** The first commits built the commands for one section, `## Acceptance Criteria`. The user then asked for any section with check boxes. The later commits turn the code to that, and `work criteria` and `--criteria` are gone. Read the final state first.

**Stacked on #390.** This branch sits on the head of #390, the top of a stack of eleven pull requests. The base is `main`, so this page also shows the commits and files of the lower pull requests until they merge. To read this change alone, compare with `7d033d77`.

## Changes

- **`work checklists <path>`** lists each section with check boxes as JSON: its reference, such as `acceptance-criteria`, its headings, and its items with number, text and box. `--section` lists one section, also without a box. It writes nothing.
- **A reference** is the shortest that names one section alone, with the headings above in front where needed, as in `release/before-merge`. A section that no reference names alone is listed with `null` and cannot be changed until its heading gets a name of its own.
- **`work update <path> --checklists <file>`** ticks, unticks and moves items, together with any field changes in the same call. The JSON file names each item by its section, and by number, by part of its text, or by its entry in the listing. One request can name items of several sections. A listed item is followed by its text if its number has changed since. If its text is gone from the section, its box differs, or several items share the text at other numbers, the request is refused.
- **A tick changes one byte.** The frontmatter keeps its exact form unless a field changes.
- **A move** puts the item, with its box and every line it holds, after the last item of the section that the request names in an existing follow-up. No section is created. Both results are read back whole before the first write. A change that would nest one item under another, put it inside an open code fence, or make or lose a heading is refused, and the refusal names that item or heading.
- **A work item named by a symbolic link to its file is refused**, for a tick and for a move, and the message names the real file. A write would replace the link and never reach that file. A linked directory still works.
- **Remedies give their steps in order**, because a move or a deletion renumbers what follows: tick before you move, and delete copies from the highest number down.
- **Fixed: `work update` accepts a bare file name.** It failed with `I/O error on ''`, and with `--push` only after the remote issue was updated.
- **Where it lives.** What a section and a reference are is in `cli/corpus/src/checklists.rs`, reading them from Markdown in `cli/corpus-adapters/src/checklists.rs`. The rules of a change are in `cli/work/src/checklists.rs`, and the two-file write in `cli/work-adapters/src/item_changes.rs`. `work-cli` gains `serde` as a direct dependency, to refuse a request that repeats a key.
- **`meta/`**: the work item, research, plan and reviews. The plan's decision log explains the choices, D34 to D52 those of the second design. Under phase 2b it names the successor of each test that went with the first design. In `last-sync.json` only PP-1115's entry is added.

## Context

- Work item: `meta/work/PP-1115-tick-and-move-acceptance-criteria-and-lift-the-stress-test.md`
- Plan, with its decision log: `meta/plans/2026-12-30-PP-1115-tick-and-move-acceptance-criteria-and-lift-stress-test-edit-limits.md`
- PP-1109's last phase waits for the skill changes, not for this pull request alone.

## Testing

Run on this branch after the last code change:

- [x] The five crates that change: `mise run test:unit:cli --filter 'package(=accelerator-work) or package(=work) or package(=work-adapters) or package(=corpus) or package(=corpus-adapters)'` (3150 passed)
- [x] `mise run cli:check`, `mise run pup:check` and `mise run public-api:check`
- [x] `mise run fix && mise run check`, then the bare `mise run`, exit 0 and change no file. Only the plan and this description were committed after that run
- [x] The six faults that no test caught in the first review, and fifteen more, put into the code one at a time: each fails a test
- [x] A sweep over scratch copies of all 521 work items in `meta/work`. All 4,451 items with a box, in 524 checklists, were ticked and unticked. Each first change was one byte, and the second restored the file, but for 23 boxes written `[X]`, which come back as `[x]`. Then the items of every section, with a box or without, were moved into a follow-up one at a time: 19,567 moves. No line was lost, and nothing changed outside the section
- [x] 48 moves of that sweep were refused, and changed nothing. In 46 of them the list stands directly under prose and starts with `1.`, so that without its first item the next one would become prose. In 2 the follow-up already held the same text. None of the 48 has a box
- [x] 305 moves killed at random moments. The item was never in neither file, and no file was half written. In every case that was tried again, the move finished after following its message
- [x] 15 rounds of 12 moves at once in opposite directions: every move finished and nothing was lost
- [ ] This pull request's CI run

No skill eval was run. No `SKILL.md` or `evals.json` changes here.

## Notes for Reviewers

**What each file holds when a move fails.** The follow-up is written first, then the source. An undo puts the source back first and stops at the first file it cannot restore. The table calls a file "original" when it is as it was before the move, and "moved" when it holds what the move wrote.

| What happens | Source | Follow-up | Reported as |
|---|---|---|---|
| Refused before any write | original | original | the refusal's own code |
| A write fails and is undone | original | original | `E_MOVE_UNDONE`, exit 1 |
| A write fails and the follow-up cannot be put back | original | moved: the item is in both | `E_MOVE_RESTORE_INCOMPLETE`, exit 4 |
| The source is replaced, its directory cannot be synced, and it cannot be put back | moved: the item is gone | moved: it holds the only copy | `E_MOVE_RESTORE_INCOMPLETE`, exit 4 |
| The source is put back, but that write cannot be synced | original, perhaps not after a crash | moved: the item is in both | `E_MOVE_RESTORE_INCOMPLETE`, exit 4 |
| Another program replaces or removes the follow-up between the two writes | original | as that program left it, perhaps with a copy | `E_FOLLOW_UP_CHANGED`, exit 4 |
| The process is stopped between the two writes | original | moved: the item is in both | nothing; the next attempt gives `E_CHECKLIST_ITEM_DUPLICATE`, exit 4 |

If another program changes or deletes a file before the undo reaches it, the undo leaves that file as found and says so. The incomplete message names each file, says what was found in it and why putting it back failed, and tells the user to check that one file holds the item before deleting it from the other. The tests produce these failures with a faulty store, and check the messages separately. Only the undone case also runs through the built binary.

**Where to look first.**

- `EditedDocument::replace` and `read_back` in `cli/work/src/checklists.rs`. They work out where each item and heading must lie after an edit, and compare that with a fresh reading.
- `write_move` and `undo` in `item_changes.rs`. The order there is what keeps an item from being lost.
- `move_to_follow_up` in `update.rs`: the checks before the locks, and the locks on both files in one fixed order.

**Known limits.**

- `--checklists` cannot be used with `--push`. Push the work item in a second call.
- After an interrupted move, the user removes the second copy by hand. The message says which copies to delete, and in what order.
- The locks hold back other `accelerator` commands, not an editor or the visualiser, whose status change takes no file lock. The follow-up is read again just before the source is written, which narrows that gap but does not close it: a save in the last moment could still lose the item. The visualiser needs its own fix.
- A field change without `--checklists` still replaces a symbolic link, as before.
- A process killed while it takes or frees a lock can leave an empty lock directory, which the next command cannot reclaim. The user removes it by hand. This predates the change.
- A work item that starts with a byte order mark is read as having no frontmatter. This predates the change, and a move refuses such a follow-up.
- A copy that an interrupted move left is noticed only when the move is repeated into the same section. Nothing is lost, but the item then stands twice in the follow-up.
- A box in a nested list belongs to the item around it. It has no entry in the listing and cannot be ticked by itself.

**Merging.** Merge this after #390. A push to `main` then brings only this branch's own commits.
