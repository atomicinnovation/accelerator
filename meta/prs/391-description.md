---
type: "pr-description"
id: "391"
title: "[PP-1115] List, tick and move acceptance criteria from the CLI"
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
revision: "845bd8a05e573860965e28d4ebfd21f6179f19fa"
repository: "accelerator"
last_updated: "2026-12-30T14:31:39+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1115] List, tick and move acceptance criteria from the CLI

## Summary

`accelerator work` can now list, tick, untick and move the acceptance criteria of a work item, so these changes no longer need a hand edit. A request applies as a whole or is refused with the file unchanged; a move that fails has its own table below. This is phases 1 and 2 of PP-1115. No skill uses the commands yet: `/update-work-item` and `/stress-test-work-item` change in phases 3 and 4, in a later pull request, and PP-1115 stays open until then.

**Stacked on #390.** This branch sits on the head of #390, the top of a stack of eleven pull requests. The base is `main`, so this page also shows the commits and files of the lower pull requests until they merge. To read this change alone, compare with `7d033d77`.

## Changes

- **`work criteria <path>`** lists the criteria as JSON, each with its number, text and box. It writes nothing.
- **`work update <path> --criteria <file>`** ticks, unticks and moves criteria, together with any field changes in the same call. The JSON file names each criterion by number, by part of its text, or by its entry in the listing. A listed criterion is followed by its text if its number has changed since. If its text is gone, its box differs, or several criteria share the text at other numbers, the request is refused.
- **A tick changes one byte.** The frontmatter keeps its exact form unless a field changes.
- **A move** puts the criterion, with its box and every line it holds, after the last criterion of an existing follow-up item. Both results are read back before the first write, so a criterion that would nest under another, or fall inside an open code fence, is refused. The refusal names the criterion as the unchanged files hold it.
- **An item named by a symbolic link to its file is refused**, for a tick and for a move, and the message names the real file. A write would replace the link and never reach that file. A linked directory still works.
- **Remedies give their steps in order**, because a move or a deletion renumbers what follows: tick before you move, and delete copies from the highest number down.
- **Fixed: `work update` accepts a bare file name.** It failed with `I/O error on ''`, and with `--push` only after the remote issue was updated.
- **Where it lives.** The rules are in `cli/work/src/criteria.rs`, reading Markdown in `cli/work-adapters/src/criteria.rs`, and the two-file write in `cli/work-adapters/src/item_changes.rs`. `work-cli` gains `serde` as a direct dependency, to refuse a request that repeats a key.
- **`meta/`**: the work item, research, plan and reviews. Criteria 1 to 10 are ticked. The review is in `meta/reviews/prs/391-review-1.md`, and decisions D20 to D27 in the plan record what it changed. In `last-sync.json` only PP-1115's entry is added.

## Context

- Work item: `meta/work/PP-1115-tick-and-move-acceptance-criteria-and-lift-the-stress-test.md`
- Plan, with its decision log: `meta/plans/2026-12-30-PP-1115-tick-and-move-acceptance-criteria-and-lift-stress-test-edit-limits.md`
- PP-1109's last phase waits for the skill changes, not for this pull request alone.

## Testing

Run on this branch after the review changes:

- [x] The command's tests: `mise run test:unit:cli --filter 'package(=accelerator-work)'` (871 passed)
- [x] The rules, the Markdown reader and the two-file write: `mise run test:unit:cli --filter 'package(=work) or package(=work-adapters)'` (1723 passed)
- [x] `mise run cli:check`, `mise run pup:check` and `mise run public-api:check`
- [x] `mise run fix && mise run check`, then the bare `mise run`, exit 0 and change no file. Only this description was committed after that run
- [x] The six faults that no test caught before, put back one at a time: each now fails a test. One of them stops reading the source back after a move
- [x] A sweep over scratch copies of all 521 items in `meta/work`. In the 486 with criteria, every open criterion was ticked and then unticked, which restored the same bytes. Then each item was emptied into a follow-up, one criterion at a time. No move was refused and no line was lost
- [ ] This pull request's CI run

No skill eval was run. No `SKILL.md` or `evals.json` changes here.

## Notes for Reviewers

**What each file holds when a move fails.** The follow-up is written first, then the source. An undo puts the source back first and stops at the first file it cannot restore. The table calls a file "original" when it is as it was before the move, and "moved" when it holds what the move wrote.

| What happens | Source | Follow-up | Reported as |
|---|---|---|---|
| Refused before any write | original | original | the refusal's own code |
| A write fails and is undone | original | original | `E_MOVE_UNDONE`, exit 1 |
| A write fails and the follow-up cannot be put back | original | moved: the criterion is in both | `E_MOVE_RESTORE_INCOMPLETE`, exit 4 |
| The source is replaced, its directory cannot be synced, and it cannot be put back | moved: the criterion is gone | moved: it holds the only copy | `E_MOVE_RESTORE_INCOMPLETE`, exit 4 |
| The source is put back, but that write cannot be synced | original, perhaps not after a crash | moved: the criterion is in both | `E_MOVE_RESTORE_INCOMPLETE`, exit 4 |
| Another program replaces or removes the follow-up between the two writes | original | as that program left it, perhaps with a copy | `E_FOLLOW_UP_CHANGED`, exit 4 |
| The process is stopped between the two writes | original | moved: the criterion is in both | nothing; the next attempt gives `E_CRITERION_DUPLICATE`, exit 4 |

If another program changes or deletes a file before the undo reaches it, the undo leaves that file as found and says so. The incomplete message names each file, says what was found in it and why putting it back failed, and tells the user to check that one file holds the criterion before deleting it from the other. The tests produce these failures with a faulty store, and check the messages separately. Only the undone case also runs through the built binary.

**Where to look first.**

- `write_move` and `undo` in `item_changes.rs`. The order there is what keeps a criterion from being lost.
- `move_to_follow_up` in `update.rs`: the checks before the locks, and the locks on both files in one fixed order.

**Known limits.**

- `--criteria` cannot be used with `--push`. Push the item in a second call.
- After an interrupted move, the user removes the second copy by hand. The message says which copies to delete, and in what order.
- The locks hold back other `accelerator` commands, not an editor or the visualiser, whose status change takes no file lock. The follow-up is read again just before the source is written, which narrows that gap but does not close it: a save in the last moment could still lose the criterion. The visualiser needs its own fix.
- A field change without `--criteria` still replaces a symbolic link, as before.
- A process killed while it takes or frees a lock can leave an empty lock directory, which the next command cannot reclaim. The user removes it by hand. This predates the change.
- An item that starts with a byte order mark is read as having no frontmatter. This predates the change, and a move refuses such a follow-up.
- Criterion 9 now says that both files are as they were when the writes can be undone. The Requirements already named that exception.

**Merging.** Merge this after #390. A push to `main` then brings only this branch's own commits.
