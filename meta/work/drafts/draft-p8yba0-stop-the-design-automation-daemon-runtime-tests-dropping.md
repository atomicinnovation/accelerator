---
type: "work-item"
id: "draft-p8yba0"
title: "Stop the design-automation daemon runtime tests dropping their socket on macOS"
date: "2026-12-26T13:01:57+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "bug"
priority: "high"
parent: "work-item:PP-1024"
relates_to: ["work-item:PP-1043", "work-item:PP-1022"]
tags: ["build-system", "ci", "flakes", "design-automation", "macos"]
last_updated: "2026-12-26T13:01:57+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# draft-p8yba0: Stop the design-automation daemon runtime tests dropping their socket on macOS

**Kind**: Bug
**Status**: Draft
**Priority**: High
**Author**: Toby Clemson

## Summary

`test:integration:design-automation` fails intermittently on
`macos-latest`. A daemon runtime test's request gets `socket hang up`
(`ECONNRESET`), a `daemon-stopping` envelope, or an empty error result,
and which subtest fails changes from run to run. Every failure seen so far
matches the Playwright daemon shutting itself down as idle while a request
is still running. Fix the daemon so it never treats itself as idle during a
request, and show that the suite is reliable on macOS.

## Context

The suite is two `node --test` files run together by
`test:integration:design-automation`:
`skills/design/inventory-design/scripts/playwright/test-run.js` and
`skills/design/inventory-design/scripts/playwright/daemon-runtime.test.js`.
Each test forks its own daemon (`lib/daemon.js`), which starts Chromium on
the first browser command.

Occurrences found between 2026-12-22 and 2026-12-26: **4 failed runs, 5
failed subtests**. All are on `macos-latest`. None were found on Ubuntu.

| Run | Trigger | Subtest | Symptom | Duration | Daemon idle budget |
|---|---|---|---|---|---|
| 51201569990 | `main` push, 2026-12-22 | navigate then snapshot returns the page as an ARIA snapshot | `navRes.ok` is `undefined` | 10.6 s | 10 s |
| 51609594601 | `main` push, 2026-12-24 | navigate then snapshot returns the page as an ARIA snapshot | `socket hang up` | 16.8 s | 10 s |
| 51609594601 | `main` push, 2026-12-24 | snapshot answers promptly for a document without a body | `daemon-stopping` envelope | 12.3 s | 10 s |
| 51867993066 | experiment `e1-release-guard-macos-3`, candidate rep 2 | navigate then snapshot returns the page as an ARIA snapshot | `socket hang up` | 14.0 s | 10 s |
| 51947104194 | experiment `e1-release-guard-macos-5`, baseline rep 1 | a header declared without a location warns and strips | `socket hang up` | 23.8 s | 20 s |

How these were counted: the failed `Main` workflow runs since 2026-12-10,
read with `gh`. The five most recent macOS integration-job failures outside
the experiments were read in full. Two of them are the `main` runs above.
The other three, all on pull requests, failed for unrelated reasons (an
eval-fixtures lane, a stale `Cargo.lock`). About 24 older macOS
integration-job failures, on pull requests between 2026-12-18 and
2026-12-22, were not read. Attempts that passed on a re-run do not show
up in a list of failed runs. So the true count is higher than 4.

Two other failures in the same suite were already known: "two navigations
on one daemon are judged under their own allowances" and "screenshot writes
a non-empty PNG to the output root". PP-1024 calls this suite's flake the
"design-automation ARIA" flake.

Impact:

- The CI experiment harness fails a whole experiment when any repetition
  fails. This flake lost two of the PP-1043 (E1) macOS experiments in two
  days (`e1-release-guard-macos-3` and `-5`). A different flake lost a
  third (`-4`).
- PP-1022's macOS experiment runs the same integration job, so this flake
  will stop it the same way.
- Pull requests and `main` need re-runs, and each re-run costs a macOS
  integration job.

## Requirements

Reproduction (as observed in CI):

1. Run the `integration` job on `macos-latest`, a 3-CPU runner. In that job
   `test:integration:design-automation` runs alongside other lanes such as
   `test:integration:release-guard` (a cargo build), `dev`,
   `eval-fixtures`, `tasks` and `conformance`.
2. A test forks a daemon with `ACCELERATOR_PLAYWRIGHT_IDLE_MS` set to
   10000 (`test-run.js`) or 20000 (`daemon-runtime.test.js`). It then sends
   a command that starts Chromium or navigates.
3. Under CPU contention, that command, or the sequence of commands, is
   still running when the idle budget runs out, counted from when the
   request arrived.

Expected: the daemon answers every request it has accepted. It shuts down
as idle only after the idle budget has passed with no request running.

Actual: the idle timer fires while the request is still running.
`shutdown('idle')` closes the browser and the server, and the process exits
within 3 s. The request in flight then sees one of three things: an empty
error result, a dropped connection (`socket hang up`), or, for a request
that arrives just after, a `daemon-stopping` envelope.

Required:

- Confirm the root cause from evidence, not from timing alone. Do this
  either by reproducing it deterministically, or by recording the daemon's
  stop reason in a failing CI run. If the evidence points somewhere else
  (port reuse, two daemons running at once, Chromium start-up crashing the
  daemon), fix that cause instead and record what was found.
- Fix the daemon so it never shuts down as idle while a request is
  running, and so its idle period counts from when its last response
  finished. The production idle shutdown must keep working.
- Show the reason when a runtime test fails because its daemon stopped. A
  failure message has to tell "the daemon stopped (with its reason)" apart
  from "the daemon answered wrongly".
- Show that the lane is reliable on macOS with a repeatable mechanism that
  uses CI capacity sparingly.

Out of scope:

- Other flakes, including the e2e dark-theme teardown timeout, unless the
  same fix removes them.
- Changing the CI experiment harness's rule that a failed repetition fails
  the whole experiment.

## Acceptance Criteria

- [ ] Given a daemon whose idle budget is shorter than a request it is
      serving, when that request finishes, then the client receives the
      request's own response, not a dropped connection or a
      `daemon-stopping` envelope. A regression test checks this
      deterministically: it uses a short idle budget and a command that
      outlasts it, such as an `evaluate` awaiting a promise that resolves
      after the budget. The test fails against the current `lib/daemon.js`
      and passes after the fix.
- [ ] Given a daemon that has answered its last request, when the idle
      budget then passes with no request arriving, then it stops with
      `server-stopped.json` reason `idle`. The existing idle-shutdown
      test still passes.
- [ ] Given a daemon whose idle budget has nearly run out, when a new
      request arrives and outlasts what remained of the budget, then the
      daemon serves it to completion. The idle period starts again from
      that response.
- [ ] The root cause is written in this work item's Technical Notes, or in
      the fix's description, with the evidence behind it: the
      deterministic reproduction, or the daemon stop reason from a failing
      run.
- [ ] When a runtime test fails because its daemon stopped, the test output
      includes the daemon's stop reason from `server-stopped.json`. The
      check: kill a daemon mid-request and read the failure message.
- [ ] `test:integration:design-automation` runs 30 times on `macos-latest`
      with zero failures. The runs happen while the lane competes for CPU
      as it does in the `integration` job: either inside that job, or
      alongside an equivalent load. The mechanism is repeatable from a
      documented command (for example `ci-experiment:push` aimed at a job
      that runs the lane, or a repeat option on the lane run within one
      job). It uses no more than 4 macOS jobs in total. The commit, run
      IDs and pass count are recorded on this work item.
- [ ] Before the fix, the same mechanism reproduces the failure at least
      once, or the regression test above reproduces it deterministically.
      This shows that the 30 clean runs are evidence of the fix and not of
      a run that could not trigger the failure.
- [ ] `mise run` exits 0.

## Open Questions

- Should the tests keep a short idle budget once the daemon is fixed?
  A short budget keeps the idle-shutdown path exercised. A longer one only
  hides the problem. The fix should not depend on raising it.

## Dependencies

- Blocked by: none
- Blocks: the macOS experiment of PP-1022, and any further macOS
  repetitions of PP-1043

## Assumptions

- The idle timer is the root cause. Every failure ran past its daemon's
  idle budget, and one failure returned `daemon-stopping`, which only the
  shutdown path produces. Of the four shutdown reasons, `sigint` is never
  sent here, `sigterm` is sent only in each test's `finally`, and the
  wall-clock budget is 300 s. That leaves `idle`. If evidence contradicts
  this, the Requirements say to fix the real cause.
- Fixing the daemon, rather than only raising the tests' idle budgets, is
  in scope. Production has the same defect: an operation that runs longer
  than `ACCELERATOR_PLAYWRIGHT_IDLE_MS` would lose its daemon. That can
  happen when `ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_MS` is set above the idle
  budget, or when a cold Chromium start, which the wall clock does not
  count, is slow.

## Technical Notes

- `lib/daemon.js` calls `resetIdle()` once, when a request body finishes
  arriving. Nothing resets or pauses the timer when the response is sent.
  So `IDLE_MS` counts from when the request arrived, and a request that
  outlasts it is shut down underneath itself.
- `shutdown()` removes the server files, closes the browser and calls
  `server.close()`. A 3 s timer then forces `process.exit`. Closing the
  browser makes the running navigate return an error. If the process
  exits before the response is written, the client sees a dropped
  connection.
- One possible shape for the fix: count requests in flight, and only arm
  the idle timer when the count drops to zero after a response. Leave the
  timer unarmed while any request is running.
- The cold start is slow because `ensurePage()` starts Chromium inside the
  first browser command, and the integration job runs several lanes at
  once on a 3-CPU runner. Passing daemon tests there often take 10–13 s.
- `node --test` runs the two suite files in parallel, so two daemons and
  two Chromium instances compete for CPU as well.
- The daemon's stderr is forwarded with a `[daemon]` prefix in
  `test-run.js`, but none of it appeared in the failed CI logs. Find out
  where it goes when meeting the stop-reason criterion.
- "Two navigations on one daemon…" (40 s timeout, two navigations, one to
  an unreachable link-local host) may fail by the same mechanism. Check
  whether it does, but it is not required here.

## Drafting Notes

- The brief said this flake killed three macOS experiments. The ledger
  records two lost to this flake (`e1-release-guard-macos-3` and `-5`) and
  one (`-4`) lost to a `build:server:dev` "cannot execute binary file"
  failure. The item says two, plus a third lost to a different flake.
- The bar of 30 clean runs is a judgement call. If a contended lane run
  fails about 10% of the time, which is roughly what the E1 macOS
  repetitions saw, then 30 clean runs by chance has a probability of about
  4%. A cap of 4 macOS jobs keeps the cost bounded.
- The "repeatable mechanism" is left open between the experiment harness
  and a repeat option within one job, as long as it is documented and
  stays under the job cap.
- The occurrence count is a lower bound, for the reasons given in Context.

## References

- Parent: PP-1024
- Related: PP-1043, PP-1022
- CI runs: 51201569990, 51609594601, 51867993066, 51947104194
