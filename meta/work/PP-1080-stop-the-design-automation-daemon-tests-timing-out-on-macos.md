---
type: "work-item"
id: "PP-1080"
external_id: "PP-1080"
aliases: ["draft-adaz61"]
title: "Stop the design-automation daemon tests timing out on macOS"
date: "2026-12-27T04:01:29+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "in-progress"
kind: "bug"
priority: "high"
parent: "work-item:PP-1024"
relates_to: ["work-item:PP-1074", "work-item:PP-1043", "work-item:PP-1022"]
tags: ["build-system", "ci", "flakes", "design-automation", "macos"]
last_updated: "2026-12-31T15:59:19+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1080: Stop the design-automation daemon tests timing out on macOS

**Kind**: Bug
**Status**: In Progress
**Priority**: High
**Author**: Toby Clemson

## Summary

Two `test:integration:design-automation` tests still fail on
`macos-latest` after PP-1074 (PR #345) fixed the
daemon's idle timer. They no longer drop their socket: each now runs
into `node --test`'s 30 s per-test timeout. A single failure fails the
integration job, so macOS integration jobs can still be lost to this
flake. This item makes any future timeout in these tests report which
phase it was waiting on, finds the cause, and fixes it when the cause
lies in the daemon or its tests.

## Context

**Terms.** *Daemon tests*: every test in
`skills/design/inventory-design/scripts/playwright/daemon-runtime.test.js`
and `.../playwright/test-run.js` that sends a command to a forked
Playwright daemon (`lib/daemon.js`). PP-1074 defines the daemon's idle
budget, wall-clock budget and `server-stopped.json`.

PP-1074 made the daemon count idle time from its last response and
never stop as idle while a request is in flight. That removed the
`socket hang up`, `daemon-stopping` and empty error results PP-1074
recorded. PP-1074's own post-merge observation criterion is still
open, awaiting macOS integration jobs after merge.

**Occurrence.** After PR #345 merged, one macOS integration job failed
this way, in a CI experiment run on `main`'s code at the merge of PR
#345 (`5f328b7c`), on a 3-CPU runner where the integration tasks ran
alongside release-guard's release builds:

| Run | Test | Symptom | Duration |
|---|---|---|---|
| 52048879165 | "links names the current page and resolves same-origin paths" (`daemon-runtime.test.js:149`) | `testTimeoutFailure`, "test timed out after 30000ms" | 30009.6 ms |
| 52048879165 | "navigate then snapshot returns the page as an ARIA snapshot" (`test-run.js:158`) | `testTimeoutFailure`, "test timed out after 30000ms" | 30012.6 ms |

`node --test` reported the two as cancelled; the lane's other 37 tests
passed. The same "navigate then snapshot" test failed before PP-1074
with `socket hang up`. Searched: every failed run of the repository
from PR #344's merge (2026-12-26 17:09 UTC) to 2026-12-27 03:11 UTC;
the four other failed runs had no design-automation failure. At least
17 macOS integration jobs ran in that window (the experiment's 16
landed repetitions and the failed one), so the rate seen is at most
one in 17. The run uploaded no artefacts: its log holds only
`node --test`'s output, not `server-stopped.json`. The run is a
repetition of PP-1043's CI experiment `e1-release-guard-macos-6` (a
repeated run of `main`'s `test-integration` job, used to time
release-guard), which this failure stopped; PP-1043's Findings give
the detail.

## Requirements

Reproduction, as observed in CI: on a 3-CPU `macos-latest` runner,
`test:integration:design-automation` runs alongside the other
integration lanes. Under that contention a daemon test's command does
not complete, and the test runs out its 30 s timeout.

Expected: each daemon test either gets its daemon's answer within its
timeout, or fails with an error that names the phase it was waiting
on.

Actual: the test is cancelled at 30 s with no record of what it was
waiting on.

Required, in order:

1. **Make a timeout diagnosable.** A daemon test whose command does
   not complete fails before its `node --test` timeout, naming the
   phase it was waiting on, one of: *start-up* (the forked daemon has
   not started listening), *cold start* (Chromium is launching),
   *command* (the daemon is running the browser command) or *reply*
   (the daemon has answered, and the answer has not reached the test).
   The daemon records when it sends each response, and the test tells
   *reply* from *command* by that record.
   It also prints the daemon's `server-stopped.json` if the daemon has
   stopped.
2. **Find the cause.** Establish from evidence which phase each of the
   two failed tests waited on, and why. Run 52048879165's log may not
   settle it; then the phase comes from a reproduction under induced
   contention, or from the first macOS failure after Requirement 1
   merges. The cause is recorded on this item.
3. **Fix it.** Change the daemon or the daemon tests so that the cause
   no longer fails the lane on macOS. Raising a test's `node --test`
   timeout, Requirement 1's diagnostic deadline, or the daemon's idle
   or wall-clock budget, is allowed only if the evidence shows the
   phase is slow under contention but progressing: every recorded
   duration of it is at least 5 s under the new budget. *Under
   contention* means on a 3-CPU `macos-latest` runner with the other
   integration lanes and release-guard's builds running, as in CI; such
   runs can be made through a pull request or the CI experiment harness
   PP-1043 used.

Out of scope:

- The idle-timer behaviour PP-1074 fixed, unless the evidence shows it
  is involved.
- Failures in other lanes of the integration job.
- Changing how lanes are scheduled, or the CI workflow. If the cause
  lies there, it is recorded here with Requirement 1 delivered, and the
  fix goes to a new item under PP-1024.

## Acceptance Criteria

- [x] For every daemon test, when a phase is made to hang, then the
      test fails before its `node --test` timeout naming that phase: a
      daemon that never listens gives start-up, a browser launch that
      never returns gives cold start, a command that never returns
      gives command, and a response the daemon records as sent but
      withholds gives reply. When the daemon stops during the wait,
      the failure output contains its `server-stopped.json`. The
      existing daemon tests pass with their assertions unchanged.
      *Evidence (2026-12-31):* `supervised-daemon-phases.test.js` has a case for
      a hang in each of the four phases, and one that finds the stop record in
      the diagnosis of a daemon that stopped. They pass in `main` run
      52837570202 (Linux 163562673704, macOS 163577202268). Pull request #350
      moved every daemon test to the supervised declaration with its assertions
      unchanged, and all 39 pass in each job listed under the last criterion.
- [ ] The phase each of the two failed tests waited on, and its cause,
      are recorded on this item, with evidence from run 52048879165,
      from a reproduction showing the same symptom, or from a later
      macOS failure carrying Requirement 1's output. If none of these
      settles it within 40 macOS `test-integration` jobs after
      Requirement 1 merges, "not reproduced" is recorded with the runs
      checked, and the rest of the item goes back to PP-1024.
- [ ] If the cause is a defect in the daemon or the daemon tests: a
      test that fails against the code before the fix, with the
      recorded phase named in its failure, passes after it, with
      timing bounds that do not depend on CPU speed (lower bounds from
      times the daemon records itself, upper bounds leaving at least
      5 s for contention).
- [ ] If the fix raises a budget: the item records the phase's
      durations under contention from at least 10 runs, each one
      completing, and the new budget exceeds the largest by at least
      5 s.
- [x] `mise run` exits 0.
      *Evidence (2026-12-31):* it exited 0 for #350 and #351. For #354 three
      tests of the local DNS resolver failed, on `main` as well. PP-1107's plan
      records an exit of 0 on code that holds all three pull requests.
- [x] Post-merge, recorded later, as a check that supports rather than
      proves the fix: the next 20 macOS `test-integration` jobs after
      merge (pull requests, `main` or CI experiments) show no failure
      of a daemon test, neither a timeout nor Requirement 1's named
      phase, other than a failure whose phase matches a cause handed to
      another item, which is listed and not counted; the runs checked
      are listed on this item.
      *Evidence (2026-12-31):* the first 20 finished jobs of pull requests and
      `main` after #354 merged passed. Each printed the warm-up line and passed
      all 39 daemon tests. See "The post-merge check" under Technical Notes.

## Open Questions

- Which phase did the two tests wait on, and do they share a cause?
  Requirement 2 answers this; if run 52048879165 cannot, Requirement 1
  ships first and the cause waits on a reproduction or the next macOS
  failure.

## Dependencies

- Blocked by: none. If the cause cannot be found without a new macOS
  failure, the item lands in two pull requests: Requirement 1, then
  Requirements 2 and 3 after a failure carrying its output.
- Blocks: none
- Related:
  - PP-1074, whose fix this follows. Its post-merge
    observation is judged on its own symptoms (`socket hang up`,
    `daemon-stopping`, empty error results); this item's recorded
    cause is added to it if it implicates the idle timer.
  - PP-1043, whose `e1-release-guard-macos-6` repetition the failure
    ruled out.
  - PP-1022, which may remove, move or shrink release-guard's macOS
    builds, the contention under which the failure appeared. If it
    lands first, the post-merge check notes it.
- External: GitHub-hosted `macos-latest` runners, for the post-merge
  check; they can be scarce and their image changes over time. Run
  52048879165's log expires under GitHub's retention; its excerpt is
  kept in Technical Notes.

## Assumptions

- The two timeouts share one cause, as both tests start a daemon and
  wait on a browser command under the same contention. If they differ,
  the one the evidence shows first is fixed here and the other moves to
  a sibling item under PP-1024.

## Technical Notes

- Both failed tests carry `{ timeout: 30000 }`.
- PP-1074 added `server-stopped.json` fields (shutdown start, last
  activity, idle budget, requests in flight) that show whether the
  daemon stopped during a test.
- Run 52048879165's log excerpt (`node --test` TAP): `not ok 2 - links
  names the current page and resolves same-origin paths`,
  `duration_ms: 30009.644125`, `location:
  …/daemon-runtime.test.js:149:1`, `failureType:
  'testTimeoutFailure'`; `not ok 25 - navigate then snapshot returns
  the page as an ARIA snapshot`, `duration_ms: 30012.634917`,
  `location: …/test-run.js:158:1`, `failureType:
  'testTimeoutFailure'`; totals `tests 39`, `pass 37`, `cancelled 2`.

### The post-merge check

Pull request #354 merged on 2026-12-28 at 00:56 UTC. These are the next 20
macOS `test-integration` jobs of pull requests and `main`, in the order in
which they started. All passed.

| # | Run | Job |
|---|---|---|
| 1 | 52205617859 | 161437311202 |
| 2 | 52217693601 | 161476059901 |
| 3 | 52219631873 | 161482343004 |
| 4 | 52225498939 | 161501046760 |
| 5 | 52227536253 (`main`) | 161507531038 |
| 6 | 52229706807 | 161514697896 |
| 7 | 52238986961 (`main`) | 161543864176 |
| 8 | 52281758795 | 161683609453 |
| 9 | 52288254054 | 161705073709 |
| 10 | 52295065038 (`main`), attempt 2 | 161739139097 |
| 11 | 52356925128, attempt 2 | 161954648059 |
| 12 | 52367808740 (`main`) | 161975899611 |
| 13 | 52368933037 | 161979899146 |
| 14 | 52357375576, attempt 4 | 161988804655 |
| 15 | 52378081926 | 162011238015 |
| 16 | 52395678104 | 162071352091 |
| 17 | 52395031255 (`main`) | 162068940131 |
| 18 | 52405734124, attempt 2 | 162115672402 |
| 19 | 52413245303 (`main`) | 162130231235 |
| 20 | 52498020914 | 162412778100 |

- The CI experiment `release-guard-canary-macos-3` ran ten more such jobs
  between numbers 7 and 8. All ten passed too, so counting them changes
  nothing.
- Three jobs in the window were cancelled and are not counted: 161679144468,
  161978031137 and 162407968834. None shows a failed daemon test.
- PP-1022's pull request #358, which changed release-guard's builds, merged
  inside the window, on 2026-12-28 at 12:28 UTC.
- The next failure came after the window, in run 52506185380. It is a cold
  start in the middle of the lane, which PP-1114 owns.

## Drafting Notes

- Kind is bug, as the tests fail on code that should pass. Priority is
  high, matching PP-1074, since each failure costs a macOS integration
  job.
- Parent is PP-1024 (recurring flakes), as for PP-1074.
- No blocks edges: PP-1043 is done and does not wait on this item.
- Requirement 1 comes first because the failure left no record of its
  phase; it also guards against a recurrence.
- The post-merge check counts 20 jobs: at the observed rate of at most
  one in 17 an unfixed lane could still pass it, so it supports the
  deterministic tests rather than replacing them.

## References

- Related: PP-1074 (`meta/work/PP-1074-stop-the-design-automation-daemon-runtime-tests-dropping.md`)
- Related: `meta/work/PP-1043-run-the-release-guard-timing-experiment-e1.md`,
  Findings, "macOS, 3-CPU (`e1-release-guard-macos-6`)"
- Ledger: `meta/measurements/PP-1014-experiment-ledger.md`,
  `e1-release-guard-macos-6`
- Run: https://github.com/atomicinnovation/accelerator/actions/runs/52048879165
