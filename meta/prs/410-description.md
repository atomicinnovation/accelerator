---
type: "pr-description"
id: "410"
title: "[PP-1129] Count the Mac VM keeper's time limit from before the job starts"
date: "2026-12-31T18:25:00+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1129"
parent: "work-item:PP-1129"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/410"
pr_number: 410
tags: ["ci", "macos", "tests", "reliability"]
revision: "2349a7d63f8480dbee25bd84f8463024ff5e13c0"
repository: "accelerator"
last_updated: "2026-12-31T19:04:15+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1129] Count the Mac VM keeper's time limit from before the job starts

## Summary

**This is the lowest of four stacked pull requests: this one, #407, #408 and
#409.** They merge together through the top one, #409, which holds the commits
of all four and whose base is `main`. Do not merge this one by itself.

`test_the_time_limit_goes_on_while_the_mac_sleeps` failed once on a hosted macOS
machine (run 53009047902) with "no answer in time". It then
failed in other runs, on macOS and on Ubuntu, and it can stop any pull request.

The test found a real fault. The keeper said "started" first and read its clock
for the time limit after that. When the clock moved in between, as it does when
the Mac sleeps, the job got a full new limit. The keeper now reads the clock
before the runner starts. For a test copy, it reads it before it says "ready".

**This changes `tasks/mac_vm`, so our own program gets a new SHA-256 sum.** See
below for what that means for step U4.

## Changes

- `tasks/mac_vm/keeper.py`:
  - The time limit counts from before the start.
  - The keeper reads the end of a VM first and the cause after it. In the other
    order, a network change or a stop could be logged as "the VM failed". The
    tests of these cases could fail in the same way.
- `tests/unit/tasks/mac_vm`:
  - Three new tests, one with two cases, force each bad order, so they fail
    every time without the fixes. The unstable test itself is unchanged.
  - The stand-in for Tart shows a process id only when it is whole.
  - A strange configuration no longer races a limit of 0.3 seconds.
  - The test with a second VM waits for looks at the network, not for 0.3
    seconds.
  - Another wait ends when its VM is gone, so it cannot go on for ever.
  - A configuration that another thread sends has 20 seconds, not one.
- The plan's Decision Log: D47 and D48.

## The SHA-256 sum of our own program

| Packed from commit | SHA-256 |
| --- | --- |
| `58f12b12`, as in #399 | `882ac558d5f522196201b23f192fd4d72dacf753d0d5d9c165c97e574838ce8f` |
| `c721de57`, this change before any rebase | `3c75d7d52bc6cb95d37abf4101d227c6ada76b5c3a964e2fa4d4ddadcb26ddc2` |

Step U4 packs the program of the workspace it runs in. From a workspace without
this change, the sum in #399 stays right. From one with it, the sum in this
table is the right one. A rebase changes it, because the archive names its commit.
`mise run mac-vm:fetch` prints the current one.

## Context

- Work item:
  `meta/work/PP-1129-serve-macos-test-jobs-from-the-maintainer-s-mac-in-one-job.md`
- Plan:
  `meta/plans/2026-12-30-PP-1129-serve-macos-test-jobs-from-one-job-virtual-machines.md`

## Testing

- [x] With a delay of 0.5 seconds before the first look at the clock, the old
      keeper fails the unstable test 3 times out of 3, with the same error. The
      new one passes it 3 times out of 3 with the same delay.
- [x] The folder's 1198 tests pass 10 times out of 10 beside a CPU burner on a
      machine with 16 cores: nine runs beside 32 busy processes, at a load of 89
      to 377, and the tenth partly beside four.
- [x] `mise run fix` and `mise run check` exit 0.
- [ ] The bare `mise run` was not run for this change alone. It runs at the top
      of the common stack.
- [ ] No live test: no VM has run with this change.

## Notes for Reviewers

- The fault needs a Mac that sleeps in a very short moment, for example when its
  lid is closed. No job could have met it yet, because no runner is registered.
- **How to undo it.** Revert this pull request. The unstable test then comes
  back.
