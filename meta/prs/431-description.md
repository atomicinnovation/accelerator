---
type: "pr-description"
id: "431"
title: "[PP-1117] Re-test a pull request before its merge when another item changed its files"
date: "2027-01-01T20:03:56+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1117"
parent: "work-item:PP-1117"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/431"
pr_number: 431
tags: ["skills", "orchestration", "land-pr", "ci"]
revision: "40295d84"
repository: "accelerator"
last_updated: "2027-01-01T20:03:56+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1117] Re-test a pull request before its merge when another item changed its files

## Summary

Two pull requests of one orchestration run can each pass CI and still break
`main` together, when both changed the same file and the second merges on a
result from before the first. #371 and #374 nearly did. The merge watch now
looks for that just before it merges, and sends the pull request back for an
update and a new CI run instead.

## Changes

- **Staleness check** (`watch_pr.py`, new `staleness.py`): the watch ends with the
  new status 10 when another item's pull request merged into the same base since
  this one's CI run was created and changed one of the same paths. It names the
  pull request and the paths.
- **Merge turn**: the watches of a run check and merge one at a time. The turn is
  a system lock, so it ends with its watch, also when the watch is killed.
- **At most two re-tests without the user** (new `retest.py`): after them the user
  chooses to re-test once more, merge as it stands, or pause the item.
- **Waiting for the user's merge**: `run_state.py landed` starts the watch again
  for each such item when another item lands. The user is told at once when a
  "ready" no longer holds.
- **Time limits**: every `gh` call of the watch has one. An answer that is no JSON
  counts as an outage and is tried again.
- **This repository** ignores `meta/` and `.accelerator/state/` in the comparison.

## Before an open run uses this

1. Stop each watch that was started from older scripts: it takes no turn.
2. Give each wait for the user's merge of an item's own pull request
   `"kind": "user-merge"` and, if the user was asked, the time as `asked_at`.

## Testing

- [x] The recorded case of #371 and #374 ends as stale and names both shared files
- [x] Tests of the skills: `land-pr` 219, `orchestrate-work` 830, `report-progress`
      70, all pass
- [x] 52 decisive lines broken one at a time: each break fails a test
- [x] `mise run fix` changes nothing; `mise run check` and the bare `mise run`
      exit 0. They ran before the last two moves onto `main`, which brought no
      change to these skills
- [x] All 26 criteria of PP-1117 hold
- [ ] A real run with two related pull requests, which is PP-1103

No trial could merge a real pull request: `gh` was replaced by a stand-in, apart
from read-only calls for the recorded case.

## Notes for Reviewers

- Start with `merge_in_turn` and `merge_or_report_ready` in `watch_pr.py`, then
  `reference/landing.md`.
- **Two gaps are accepted.** A watch killed during its merge frees the turn while
  that merge may still happen. A merge by hand in the seconds between the check
  and the merge call is missed.
- A re-test costs about 41 minutes of macOS runner time. None of the 45 pull
  requests merged before 30 December would have needed one.
