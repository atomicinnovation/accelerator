---
type: "work-item"
id: "PP-1140"
external_id: "PP-1140"
aliases: ["draft-s2c6rn"]
title: "Two tests fail now and then although the code they test is right"
date: "2026-12-31T19:59:00+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "done"
kind: "bug"
priority: "medium"
relates_to: ["work-item:PP-1024", "work-item:PP-1074"]
tags: ["tests", "design-automation", "flakes", "bug"]
last_updated: "2026-12-31T19:59:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1140: Two tests fail now and then although the code they test is right

**Kind**: Bug
**Status**: Done
**Priority**: Medium
**Author**: Toby Clemson

## Summary

Two tests fail now and then, and each failure costs a full
gate run. One reads a log file before the child has finished writing it. The
other works out a duration from two readings of a clock that the operating
system may slow down in between. In both the product behaves as promised and
the test asks the wrong question.

## Context

- `the_child_s_streams_are_redirected_to_the_bootstrap_log` in
  `cli/design-adapters/tests/spawn_properties.rs` runs in `test:unit:cli`. It
  failed twice in full gate runs.
- Four idle-time cases of
  `skills/design/inventory-design/scripts/playwright/lib/daemon-lifetime.test.js`
  run in `test:unit:design-automation`. They failed together in one gate run
  at a machine load of 178, with idle periods of 4992 to 4995 ms where the
  budget is 5000 ms:
  - "a daemon that stops with no traffic records start-up as its last
    activity"
  - "idle time counts from the last response"
  - "a late request is served and restarts the idle period"
  - "an overlapping request does not end the idle period early, and both
    ending lets the daemon go idle"

PP-1113 plans to replace the controllable waits of the same daemon suites with
injected time. It keeps the idle budgets as they are and does not change how an
idle period is measured, so it would not remove this fault. This item does
none of PP-1113's work.

## Requirements

### The bootstrap log test

Reproduction: run the test 40,000 times, 64 at a time, beside 64 busy
processes on 16 cores. It failed 34 times before the fix.

Actual behaviour: it sometimes fails, having read `out-marker` and not
`err-marker`.

Expected behaviour: it passes whenever the child writes both lines to the log.

Cause, in the test: the stub child writes the two lines with two separate
writes. `await_content` returns as soon as the file holds anything, so a read
that lands between the writes sees one line. The spawner is right: both streams
share one open file, so neither line can overwrite the other.

### The idle-time cases

Reproduction: run the four cases against a daemon whose system clock runs
0.2% slow, the rate of the correction described below. All four fail.

Actual behaviour: the idle period comes out a few milliseconds shorter than
the budget.

Expected behaviour: the idle period is measured on the clock the daemon keeps
its promise by.

Cause, in the test: the daemon decides that its budget is spent on the
monotonic clock, and checks that clock again when its timer fires, so it cannot
stop early. The test instead subtracts `last_activity_at_ms` from
`shutdown_began_at_ms`. Both are readings of the system clock, and the
operating system corrects a clock that is ahead by slowing it down for a while.
The same 5000 ms then spans fewer milliseconds of system time. The machine's
clock log shows such a correction, of 34.6 ms, less than a minute before the
failure was reported. A later correction, of 37.2 ms, was seen to take
8.5 ms off the system clock in its first four seconds, which is the size of
the shortfall. Load is not the cause.

The stop record, `server-stopped.json`, gives no way to ask the right question, since it holds the two
system-clock stamps and no measured duration.

### The fix must

- Make the log test wait for the line the child writes last.
- Have the stop record state, as `since_last_activity_ms`, the time from the
  last activity to the moment shutdown began, in milliseconds on the monotonic
  clock, and have the four cases assert on it.
- Keep the lower limit of the four cases at the full budget: no looser limit,
  no retry and no longer sleep.
- Leave the daemon's decision to stop unchanged.

## Acceptance Criteria

- [x] Given the log test as it was, when it runs 40,000 times, 64 at a time,
  beside 64 busy processes, then it fails at least once with `out-marker` read
  and `err-marker` missing; given the fix, when the same stress runs, then it
  never fails.
- [x] Given a daemon whose system clock runs 0.2% slow, when the four
  idle-time cases run as they were, then all four fail with an idle period
  below the budget; given the fix, when they run with the same clock, then all
  four pass.
- [x] Given the fix, when the four idle-time cases run at least 200 times with
  that clock and under the kind of load the failure was seen at, then no run
  fails.
- [x] Given the fix, when a daemon whose system clock runs at half speed goes
  idle, then a test that stays in the suite shows its `since_last_activity_ms`
  to be no shorter than its budget.
- [x] Given the fix, when its diff is read, then the four cases still require
  the full budget, no retry or longer sleep is added, and the code that decides
  when the daemon stops is unchanged.
- [x] Given the fix, when the `server-stopped.json` section of `PROTOCOL.md`
  is read, then it describes `since_last_activity_ms` and says that the two
  stamps can disagree with it.
- [x] Given the fix, when `mise run fix`, `mise run check` and the bare
  `mise run` run, then each exits 0 and `mise run fix` changes nothing.

## Open Questions

- None.

## Dependencies

- Blocked by: none.
- Blocks: none.

## Assumptions

- Nothing reads `server-stopped.json` by an exact set of fields: the executor
  only removes it and the test supervisor prints it whole, so a new field is
  safe.

## Technical Notes

- The slow clock can be injected with a module preloaded into the forked
  daemon through `NODE_OPTIONS`, so no test needs to touch the real clock.
- The test that stays in the suite uses half speed, not 0.2%, so that a late
  timer on a loaded machine cannot hide the clock's effect from it.
- Stress results. The load for the idle-time cases was 150 busy processes with
  16 runs at a time, for a machine load between 280 and 410:

  | Test | Runs | Failed before | Failed after |
  | --- | --- | --- | --- |
  | Log test, real load only | 40,000 | 34 | 0 |
  | Four idle-time cases, clock 0.2% slow | 200 | 200, all four cases each | 0 |
  | Four idle-time cases, real clock | 200 | 0 | not run |

  The last row shows that load alone does not cause the idle-time failures.
- With a daemon changed to stop 5 ms early, the fixed cases still fail, so
  they keep guarding the budget.
- Other assertions in the same file compare a system-clock stamp with a
  command's duration, less an allowance of 50 ms. A correction of the size
  seen stays well inside that, so they are left alone.

## Drafting Notes

- One item for both tests, because both fixes are small and both faults are
  the test's.
- The new field is a small product change made for diagnosis: a person reading
  the record has the same difficulty as the test.

## References

- Related: PP-1113, which plans injected time for the same daemon suites. It is
  not yet on `main`, so only the text of this item names it.
- Related: PP-1024, the story for recurring flakes.
- Related: PP-1074, which gave the stop record its two stamps.
