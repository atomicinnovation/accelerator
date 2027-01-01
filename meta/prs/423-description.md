---
type: "pr-description"
id: "423"
title: "[PP-1125] Rehearse the merge approval in fourteen cases, and close the item"
date: "2027-01-01T16:02:27+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1125"
parent: "work-item:PP-1125"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/423"
pr_number: 423
tags: ["skills", "orchestration", "land-pr", "approval"]
revision: "d4fce57a"
repository: "accelerator"
last_updated: "2027-01-01T16:02:27+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1125] Rehearse the merge approval in fourteen cases, and close the item

## Summary

This is the last phase of PP-1125: a merge approval covers only the commit that
the user saw. The code merged in #407. Here the real scripts were rehearsed as
processes, with an outside push at every moment of a landing. All fourteen cases
hold, so the plan and the item are done.

No script changes. One document had a fault and is corrected.

## The rehearsal

| Case | Result |
| --- | --- |
| no push | the approved commit is merged |
| before the first question | the question names the new head |
| between the question and the answer | the approval holds the commit asked about; the watch ends with 9 |
| between the answer and the watch | 9 |
| while the watch waits for checks | 9 at the next poll |
| between the last check and the merge | the merge is refused; 9 |
| before the run's own rebase | the approval lapses, and the user is asked |
| between the run's push and the carry-over | the approval lapses, and the user is asked |
| while the carry-over reads the diff | the approval covers the run's commit; 9 for the next one |
| after a carry-over | 9 |
| between the lapse and the question | the question names the newest head |
| the run stops before the carry-over | 9, then the approval moves and the commit is merged |
| an outage at the carry-over | the record is unchanged; the next try works |
| `approved: true`, with the older version's watch still running | that watch ends with 8, and the user is asked |

Status 9 means that the head is not the approved commit. Each case merged
exactly one commit, the one that an approval covered.

- **Nothing reached GitHub or Linear.** `PATH` held only stand-ins for `gh` and
  `accelerator`, and Python. The system refused every network connection. The
  stand-ins recorded all 496 calls.
- **The driver sees a fault.** With the approved commit taken out of the watch,
  eight of the fourteen cases fail.

The driver and its results are not committed, as the plan says.

## Changes

- **`contributing.md`** of `orchestrate-work`: the sixth rule stood before the
  fifth. Markdown then swaps their numbers, and the sentence after the list
  named the wrong one as tested. The rules are in order now, and the text says
  where the sixth is tested.
- **A document test** holds every numbered list of these skills in order.
- **The plan and its validation** record the rehearsal and are complete.
- **PP-1125** is done, and Linear has it.

## Testing

- [x] The rehearsal holds in all fourteen cases.
- [x] Each document that the item lists was read against the scripts.
- [x] The new test failed on `contributing.md` before the correction.
- [x] The three suites of the skills pass with 922 tests, and the report's suite
  alone with 70.
- [x] `mise run fix` changes nothing, and `mise run check` and the bare
  `mise run` exit 0.
- [ ] A live run follows the same rules. PP-1103 is that trial.
