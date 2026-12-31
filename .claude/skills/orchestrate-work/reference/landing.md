# Landing an item

What the coordinator does around the watch of an item's own pull request. Terms
are defined in `glossary.md`.

## The approval of a pull request

It is asked for once, before the watch, when a checkpoint is due there or the
user chose PR review.

1. **On `approval <key>`**, have the question prepared, with the links to the
   pull request and the review deck. Set `needs_user`, `questions` and the
   status `paused` in one `set`, and ask. Go on as "Checkpoints"
   (`involvement-levels.md`) says.
2. **On the go-ahead**, record the approval in `items/<key>/approved` before you
   let the item continue: the full ID of the commit that the user saw, as
   `commit` and as `seen`, and the time of the answer, as `at`. Any other value
   is no approval. While an approval stands, no checkpoint is due after a landing
   stage. `/land-pr` unsets it before it changes anything the user has seen.
3. **When the user withdraws an approval**, or asks you not to merge one pull
   request yet, in one `set`, set the item's `open_decision`, and its `approved`
   to `false`: an interruption between two writes would keep the approval.

## The watch's exit status

For 0, the watch's last line picks the row: the user may have merged.

| Status | Meaning | What you do |
|---|---|---|
| 0, `merged` | merged | Set the item's `next` to `W13` (or `W14`) and its status to `landed`, in one `set`. |
| 0, `ready to merge` | ready | Add a wait until the pull request is merged or closed, with the user as unblocker, set the item `blocked`, then ask the user to merge, by the decision protocol. The wait records this question: set no `open_decision`. On any answer but the merge, remove the wait first. |
| 1, 2, 6 | checks failing, merge refused, changes requested | Dispatch `repair`. |
| 3 | behind or in conflict with its base | Dispatch `update`. |
| 4 | closed | In one `set`, set `open_decision`, the status `blocked` and `approved` to `false`, then ask the user. |
| 5 | timed out | Report the item as slow and start the watch again. |
| 7 | the watch itself failed | Start the watch again once. If it fails again, set `open_decision` and the status `failed` in one `set`, and ask the user, with its last line. |
| 8 | the record withholds the merge | If the item is still `running` at `L7`, set it `ready`. Tick. |
| 9 | the head is not the approved commit | Tick. |
