---
type: "work-item"
id: "PP-1134"
external_id: "PP-1134"
aliases: ["draft-q24hs9"]
title: "Take the Item's File Lock When the Visualiser Changes a Status"
date: "2026-12-30T16:18:36+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "bug"
priority: "medium"
relates_to: ["work-item:PP-1103"]
tags: ["visualiser", "work-management"]
last_updated: "2026-12-30T16:18:36+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1134: Take the Item's File Lock When the Visualiser Changes a Status

**Kind**: Bug
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

The visualiser server changes a work item's status without the file lock that
the `accelerator` commands take. When the server and a command write the same
item at the same moment, the later write replaces the earlier one, and nobody is
told. A ticked box, a moved checklist item or a status change can disappear.

**Deferred.** 2026-12-30 (UTC): the user decided to create this item and defer
it (decision D54, option B). It stays a draft, not reviewed, until it is picked
up. Until then the loss stays possible whenever a card is moved on the board
while a command writes the same item. The trial of the orchestration skills
(PP-1103) runs with this limit.

## Context

Found by reading the code in the review of PR #391 (PP-1115). It has never been
seen or reproduced.

| Writer | What guards the write |
|---|---|
| `accelerator work update`, and each pull of `accelerator work sync` | The lock directory `<item>.md.lockdir`, held from the read to the write |
| Status change in the visualiser | A lock inside the server's own process, and a check that the file still matches the version the page read (its etag) |

The etag check does not close the gap. The server reads the file, checks it,
then writes the whole file from the bytes it read. A command can write between
the read and the write. The server's lock does not stop a command, and the
command's lock does not stop the server.

Either side can lose:

- **The command's change is lost.** The server reads the item, the command
  writes it, then the server writes its older copy with the new status.
- **The status change is lost.** The command reads the item, the server writes
  the new status, then the command writes its older copy with its own change.

The gap is normally a few milliseconds. It is longer for
`accelerator work update --push`, which reads the item, waits for the tracker,
and only then writes it. A status change made during that wait is lost.

PP-1115 adds a command that moves checklist items from one work item to another
(PR #391, not merged on 2026-12-30). It writes the receiving item first, then
removes the text from the first item. If the server replaces the receiving item
in between, the text can disappear from both. PP-1115 reads the receiving item
again just before it writes the first one. That narrows the gap but cannot close
it.

## Requirements

### Reproduction

Not reproduced. These orders of events follow from the code:

1. The server reads an item for a status change, and its etag check passes.
2. `accelerator work update` changes the same item and exits 0.
3. The server writes its copy.

- **Actual**: the item has the new status and has lost the command's change. The
  command and the page both report success.
- **Expected**: both changes are in the file, or the one that lost is told.

A test can show the fault without a race: hold `<item>.md.lockdir`, then ask the
server for a status change. Today the server writes at once.

### What to change

- The server takes the item's file lock before it reads the item, and holds it
  through the etag check and the write.
- It waits for the lock for a short time only, well under the server's request
  limit of 30 seconds. The lock's own default wait is 5 minutes.
- When the wait runs out, nothing is written. The page says that another program
  is using the item and that the change was not saved.
- The existing lock inside the server stays. It keeps two requests to one server
  in order.

### Out of scope

- Editors and other programs that take no lock.
- A lock directory left empty by a process killed while it took or freed the
  lock. No command can reclaim one today; the user removes it by hand.

## Acceptance Criteria

- [ ] Given another process holds the item's lock for longer than the wait
  limit, when a status change is requested, then the file is unchanged byte for
  byte, and the response is an error other than 412.
- [ ] Given that error, when the board shows it, then the message says that
  another program is using the item and that the change was not saved, and the
  card returns to its column.
- [ ] Given another process holds the lock, changes the item and releases it
  within the wait limit, when the waiting status change goes on, then it gets
  the existing 412 answer and the other process's change is still in the file.
- [ ] Given the server holds the lock for a status change, when
  `accelerator work update` changes another field of the item, then the command
  waits and the file ends with both changes.
- [ ] Given a status change that succeeds, fails the etag check or cannot be
  applied, when the response is sent, then no lock directory is left.
- [ ] Given the wait limit, when it is compared with the server's request limit,
  then it is shorter.

## Open Questions

None that block the work.

## Dependencies

- Blocked by: none
- Blocks: none. PP-1103 runs without it

## Assumptions

- A short wait and then an error is better than a long wait, because a person is
  looking at the page.

## Technical Notes

- Expected size, an estimate: about 20 lines in the server and two or three
  tests, plus the page's message.
- Server: `write_frontmatter` in `cli/visualiser/server/src/file_driver.rs`. It
  calls `acquire_write_lock` (a mutex for each path), `read_and_check_etag` and
  `commit_write`. `commit_write` uses the store's plain `write`, which takes no
  lock.
- Lock: `cli/store/src/lock.rs`. The commands reach it through `LockdirLock` and
  `LockName::ForFile` in the `corpus-adapters` and `corpus` crates. The server
  already depends on both crates. `LockdirLock::with_options` sets the wait
  limit.
- The store's `replace_locked` is not enough. It locks the write only, not the
  read and the etag check before it.
- Waiting for the lock blocks its thread, so it belongs in `spawn_blocking`. The
  write runs there already and goes on when a request is cancelled. The lock
  must be held until that write ends.
- Page: the server's errors are mapped in
  `cli/visualiser/server/src/api/mod.rs`. A lock timeout would now become a 500
  and the general text "The work item could not be saved. Try again in a
  moment." The messages are in `cli/visualiser/frontend/src/api/move-error-copy.ts`.

## Drafting Notes

- The priority is medium: the loss is silent, but it needs two writes to one
  item at nearly the same moment, and it has never been seen.
- PP-1115 is named in the text only. Its file is not on this branch, so a
  frontmatter link would point to nothing.

## References

- Related: PP-1103, the trial that runs with this limit
- Found in: the review of PR #391, `meta/reviews/prs/391-review-1.md` on that
  pull request's branch
