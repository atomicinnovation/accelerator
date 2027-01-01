---
type: "pr-description"
id: "422"
title: "[PP-1113] Keep a daemon's slow start-up out of the tests' deadlines"
date: "2027-01-01T15:14:42+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1113"
parent: "work-item:PP-1113"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/422"
pr_number: 422
tags: ["design-automation", "daemon", "tests", "flakes"]
revision: "970e016a"
repository: "accelerator"
last_updated: "2027-01-01T15:14:42+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1113] Keep a daemon's slow start-up out of the tests' deadlines

## Summary

On 1 January 2027 a macOS unit job
([run 53068072378](https://github.com/atomicinnovation/accelerator/actions/runs/53068072378))
failed 19 of 292 design-automation cases. Nothing hung. The daemons took 5.8 to
6.9 s to start and receive their first command, and that counts towards a case's
6 s deadline, so cases that test something else ran out of time.

Those cases now run on a clock that stands still while a daemon starts. Their
deadline measures only what they test. No deadline, bound or allowance changes,
and no case is skipped, retried or loosened.

This is phases 1 to 4 of PP-1113's plan, so the item stays open. Later phases
use the same seams to make the suites faster.

## What changes for a case

| A case's daemon… | Before | Now |
|---|---|---|
| starts in 1 s | passes | passes |
| takes 7 s to start | fails at 6 s, named `start-up` | passes |
| never starts | fails at 6 s, named `start-up` | fails at 10 s, named `start-up` |
| starts, then its command hangs | fails 6 s after the case began | fails at 6 s, start-up not counted |

Cases that test start-up itself keep the real clock.

## Changes

- **Daemon**: its two grace periods can be shortened through the environment:
  3 s to exit after a stop, and 2 s past a command's time limit. They cannot be
  lengthened. The launcher does not pass these variables on, so a real crawl
  behaves as before. `PROTOCOL.md` lists them as test seams.
- **Supervisor** (test code only): it takes a clock and a shorter SIGKILL grace
  as options. Without them it uses the real timers and 5 s, as today.
- **Test fixture**: `superviseApartFromStartUp` and `rejectionApartFromStartUp`
  stop the clock while any daemon starts, for at most 10 s of real time.
- **Cases**: 52 cases in the six `supervised-daemon*` suites use them. Each
  case's own timeout grows by those 10 s for each daemon it starts in turn.
- **The lane's floors**: 29 suites and 348 cases.
- **`tasks/README.md`**: how to write such a case.

## Can the stopped clock hide a fault?

Faults were put into the supervisor and the daemon in throwaway copies. Each
number is how many cases failed.

| Fault | Before | Now |
|---|---|---|
| no deadline is checked while an answer is pending | 28 | 29 |
| a passed deadline stops no daemon | 8 | 9 |
| the daemon's time limit answers but does not stop it | 1 | 1 |
| every answer arrives 7 s late | 23 | 24 |
| a daemon freezes for 8 s once it has started | 61 | 62 |
| a daemon never starts | 81 | 90 |
| a daemon starts 9 s late | 80 | 35 |

- Every case that caught one of the first six faults before still catches it.
- The last row is the intended change. The suites that start a daemon without
  the supervisor still fail for a start-up that slow.
- Three more faults, tried only on the new code, are caught too: no SIGKILL, a
  deadline 8 s late, and a daemon that never forces its exit.

## Testing

Each row ran the supervised suites in a throwaway copy, on macOS.

| Trial | Before | After |
|---|---|---|
| Every daemon starts 6.2 s late | 43 of 62 cases fail | 1 of 75 fails |
| Every daemon is stopped as it is forked | | all 52 cases fail after 10.0 to 10.5 s, and no daemon is left |
| 20 runs beside 16 busy processes | | 75 of 75 pass each time |

- The row before covers four suites. The row after adds the two suites of #418
  and #421 (8 cases) and 5 new cases.
- The one failure was a new test that gave its daemon too little time. The
  review corrected it, and it passes when every daemon starts 6.5 s late.
- All 19 cases that failed in the macOS job are among those that pass.

- [x] Unit lane: 348 pass. Runtime lane: 40 pass.
- [x] `mise run fix` changes nothing, and `mise run check` and the bare
      `mise run` exit 0
- [ ] The unit jobs of this pull request on Ubuntu and macOS

## Notes for Reviewers

- Start with `standingStillForStartUps` in
  `lib/__fixtures__/supervised-daemons.js`; the changes to the cases only call
  it.
- One case of the set that must keep real time also takes the clock, for its
  start-up only: "a daemon stopped during a launch that never returns loses the
  connection before the deadline". It failed in the run above.
- Three cases about a daemon wedged in its shutdown keep the real clock until
  phase 6. They pass when their daemon never starts, as they did before.
- The suites that start a daemon without the supervisor still allow it 6 s. None
  of them failed in that run.
- The unit lane takes about 3 s longer, 26.5 s. Phase 6 shortens the suite that
  sets its time.
