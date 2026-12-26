---
type: "work-item"
id: "PP-1074"
external_id: "PP-1074"
aliases: ["draft-p8yba0"]
title: "Stop the design-automation daemon runtime tests dropping their socket on macOS"
date: "2026-12-26T13:01:57+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "in-progress"
kind: "bug"
priority: "high"
parent: "work-item:PP-1024"
blocks: ["work-item:PP-1043"]
relates_to: ["work-item:PP-1043", "work-item:PP-1022"]
tags: ["build-system", "ci", "flakes", "design-automation", "macos"]
last_updated: "2026-12-26T15:52:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1074: Stop the design-automation daemon runtime tests dropping their socket on macOS

**Kind**: Bug
**Status**: In Progress
**Priority**: High
**Author**: Toby Clemson

## Summary

`test:integration:design-automation` fails intermittently on `macos-latest`. The
subtest that fails changes from one CI run to the next, and its request gets
`socket hang up` (`ECONNRESET`), a `daemon-stopping` envelope, or an empty error
result. Every failure seen so far matches the Playwright daemon
(`lib/daemon.js`) shutting itself down as idle while a request was still
running: its idle timer counts from when a request arrives, not from when the
daemon last answered, and nothing stops it firing mid-request.

This item fixes the daemon's idle timer, proves the fix with deterministic
tests that fail against today's daemon, and records enough in
`server-stopped.json` to diagnose any future idle stop.

## Context

**Terms.**

- *The suite*: the two `node --test` files that
  `test:integration:design-automation` runs together:
  `skills/design/inventory-design/scripts/playwright/test-run.js` and
  `skills/design/inventory-design/scripts/playwright/daemon-runtime.test.js`.
  Most of their tests fork their own daemon, which starts Chromium on the first
  browser command.
- *Production*: the daemon as the `inventory-design` skill uses it, through the
  launcher in `cli/design-adapters` and `cli/design`.
- *Envelope*: the JSON body the daemon answers with. An error envelope has an
  `error` code, such as `daemon-stopping` for a request that arrives while the
  daemon is shutting down.
- *`server-stopped.json`*: written by the daemon into its state directory as
  it shuts down. It records the shutdown reason: `idle`, `sigterm`, `sigint`,
  `daemon-stop` or `wall-clock`.
- *Idle budget* (`ACCELERATOR_PLAYWRIGHT_IDLE_MS`): how long the daemon waits
  without work before shutting down as `idle`. Production uses 600 s,
  `test-run.js` 10 s and `daemon-runtime.test.js` 20 s.
- *Wall-clock budget* (`ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_MS`): a limit on each
  blocking operation, 300 s by default. An operation that runs past it is
  answered with `wall-clock-exceeded`, and the daemon then shuts down as
  `wall-clock`. It starts counting only once Chromium is ready, so a cold start
  is not counted.
- A request is *in flight* from when its body has finished arriving until its
  response has been written. The daemon's *last activity* is when it last
  wrote a response, or when it started listening if it has not answered one.

**Occurrences.** Between 2026-12-22 and 2026-12-26 there were **4 failed
runs with 5 failed subtests**, all on `macos-latest`. None were found on
Ubuntu. "Duration" is the subtest's duration as `node --test` reports it.

| Run | Trigger | Subtest | Symptom | Duration | Idle budget |
|---|---|---|---|---|---|
| 51201569990 | `main` push, 2026-12-22 | navigate then snapshot returns the page as an ARIA snapshot | empty error result (`navRes.ok` is `undefined`) | 10.6 s | 10 s |
| 51609594601 | `main` push, 2026-12-24 | navigate then snapshot returns the page as an ARIA snapshot | `socket hang up` | 16.8 s | 10 s |
| 51609594601 | `main` push, 2026-12-24 | snapshot answers promptly for a document without a body | `daemon-stopping` envelope | 12.3 s | 10 s |
| 51867993066 | E1 experiment `e1-release-guard-macos-3`, candidate rep 2 | navigate then snapshot returns the page as an ARIA snapshot | `socket hang up` | 14.0 s | 10 s |
| 51947104194 | E1 experiment `e1-release-guard-macos-5`, baseline rep 1 | a header declared without a location warns and strips | `socket hang up` | 23.8 s | 20 s |

This is a lower bound: only the 100 most recent failed runs since 2026-12-18
were listed, and an attempt that passed on re-run does not appear.

**Impact.** The E1 macOS experiments for PP-1043 lost two experiments to this
flake in two days (`e1-release-guard-macos-3` and `-5`), and further ones repeat
the same integration job. PP-1022 waits on PP-1043. Pull requests and `main`
need re-runs, each costing a macOS integration job.

## Requirements

Reproduction, as observed in CI: on the 3-CPU `macos-latest` runner,
`test:integration:design-automation` runs alongside other lanes. A runtime test
forks a daemon with a 10 s or 20 s idle budget and sends a command that starts
Chromium or navigates. Under contention that command is still running when the
idle budget runs out, counted from when the request arrived.

The defect does not depend on the platform: any request that outlasts the idle
budget triggers it, in production too (a slow cold start, or a wall-clock
budget set above the idle budget). macOS CI exposes it because a cold start
under contention takes longer than 10 s.

Actual: the idle timer fires during the request. `shutdown('idle')` closes the
browser and the server, and the process exits within 3 s. The request in flight
gets an empty error result or a dropped connection. A request that arrives just
after gets a `daemon-stopping` envelope.

Required:

1. **The idle-timer fix in `lib/daemon.js`.**
   - The daemon never shuts down as `idle` while a request is in flight.
   - Idle time counts from the daemon's last activity: the timer is armed
     afresh, with the full budget, when the last request in flight has been
     answered (and, as today, when the daemon starts listening).
   - A request that arrives during an idle period is served, and its response
     starts a new idle period.
   - Wall-clock and signal (`sigterm`, `sigint`) and `daemon-stop` shutdowns
     behave exactly as today.
   - The short idle budgets the suite files use stay as they are; the fix must
     not depend on raising them.
2. **Diagnostic fields in `server-stopped.json`.** Alongside the existing
   fields, the daemon records, as epoch milliseconds from `Date.now()` where a
   time: when shutdown began, its last activity, its idle budget, and how many
   requests were in flight when shutdown began. The deterministic timing tests
   below read these.
3. **The launcher keeps working with the new file.** The launcher in
   `cli/design-adapters` handles `server-stopped.json` only by removing a
   previous daemon's file before it spawns a new one; it never parses it. That
   handling must keep working with the new fields.

Out of scope:

- Changing any shutdown other than `idle`.
- Failures in which the daemon answers and the answer is wrong.
- Failures in other lanes or steps of the integration job.
- The two already-known failures in the same suite ("two navigations on one
  daemon are judged under their own allowances" and "screenshot writes a
  non-empty PNG to the output root"); they stay with PP-1024 unless the
  post-merge observation shows them as premature idle stops.

## Acceptance Criteria

**Deterministic tests.** Each fails against the pre-fix daemon before the fix
is written (red first), with the failure recorded on this item, and passes
after it. The tests do not depend on CPU speed: lower bounds come from times the
daemon records itself, which contention can only delay, and upper bounds leave
at least 5000 ms for contention.

- [x] **A cold start that outlasts the budget is answered.** With a 2000 ms
      idle budget and a browser whose launch takes 6000 ms, the first browser
      command, sent with no warm-up, gets its own successful response.
- [x] **An in-flight command that outlasts the budget is answered.** With a
      2000 ms idle budget, after a warm-up, a command that takes 5000 ms gets
      its own successful response.
- [x] **Idle counts from the last response.** With a 2000 ms idle budget and
      nothing else arriving after a command is answered, the daemon stops with
      reason `idle` between 1950 ms and 7000 ms after the last activity it
      recorded in `server-stopped.json`, and records 0 requests in flight.
- [x] **A late request restarts the idle period.** With a 3000 ms idle budget,
      a command sent 500 ms after the previous response, and taking longer than
      the budget, gets its own successful response; the daemon then stops with
      reason `idle` no earlier than 2950 ms after the last activity it recorded,
      and that recorded last activity is no earlier than the late command's
      sending.

**Diagnostics and compatibility.**

- [x] `server-stopped.json` records when shutdown began, the last activity,
      the idle budget and the in-flight count, alongside the existing
      `protocol`, `reason` and `stopped_at` fields.
- [x] The launcher in `cli/design-adapters` still clears a previous daemon's
      `server-stopped.json` that carries the new fields.
- [x] The existing idle, wall-clock and signal tests pass with their
      assertions unchanged: "idle shutdown: no traffic → server-stopped.json
      with reason: idle", "an operation that hangs past the backstop returns a
      complete envelope", "the Chromium cold start is not charged to the first
      operation budget" and "daemon-stop: writes server-stopped.json and
      removes state files" in `test-run.js`, and "idle timer shuts down daemon
      and writes server-stopped.json" and "daemon-stop writes
      server-stopped.json and removes state files" in `lib/daemon.test.js`.

**Done**

- [x] `mise run` exits 0.

**Post-merge observation** (recorded later; does not block the merge)

- [ ] The next qualifying macOS `test:integration` jobs after merge (on pull
      requests, `main` or CI experiments) show no daemon `socket hang up`,
      `daemon-stopping` or other premature idle stop in
      `test:integration:design-automation`. The runs checked are listed on
      this item.
      *Open: awaiting the first macOS integration jobs after merge.*

**Evidence**

- *Red first.* The four deterministic tests live in
  `skills/design/inventory-design/scripts/playwright/lib/daemon-lifetime.test.js`,
  forking the real daemon against a fake browser
  (`lib/__fixtures__/playwright-that-evaluates-in-node`) whose launch can be
  delayed and whose evaluations take as long as asked. Against the daemon with
  the diagnostic fields but not the fix,
  `mise run test:unit:design-automation --filter 'outlasts|counts from|late request|overlapping'`
  failed all five: the cold start (6000 ms launch, 2000 ms budget) with
  `socket hang up` (`ECONNRESET`); the 5000 ms command, the idle-from-last-
  response and late-request tests, and an overlapping-request test each with
  `internal-error: Target page, context or browser has been closed` instead of
  their `result`. All pass after the fix.
- *Diagnostics.* The record's fields were shown absent first
  (`requests_in_flight`, `last_activity_at_ms` undefined) by
  `mise run test:unit:design-automation --filter 'records|last activity|still lets'`.
- *Checks.* Unit lane `# pass 128`; integration lane `# pass 39`; the
  launcher's `clearing_the_stop_reason_removes_a_previous_daemon_s_record`
  passes with a record in the new shape; the bare `mise run` exits 0.
- *A finding along the way.* Two runtime tests that allow a navigation through
  to the dead link-local address had passed only because the idle timer killed
  the daemon mid-navigation; they now give that navigation a 5000 ms wall-clock
  budget. One of them, "two navigations on one daemon are judged under their
  own allowances", is one of the two already-known failures in the suite, so
  the idle stop is its likely cause too; the post-merge observation should
  say whether it has stopped.
- Plan: `meta/plans/2026-12-26-draft-p8yba0-design-automation-daemon-idle-timer.md`;
  validation:
  `meta/validations/2026-12-26-draft-p8yba0-design-automation-daemon-idle-timer-validation.md`.

## Dependencies

- Blocked by: none. It changes only the daemon, its tests, and additive fields
  in `server-stopped.json`.
- Blocks: further `e1-release-guard-macos-<n>` experiments for PP-1043.
  PP-1043's Ubuntu work is not blocked. The block lifts once this item is
  merged; the post-merge observation confirms it.
- Related: PP-1022, which waits on PP-1043.

## Assumptions

- The idle timer is the root cause. Every failing subtest ran longer than its
  daemon's idle budget, and one returned `daemon-stopping`, which only the
  shutdown path produces. Of the shutdown reasons, `sigint` is never sent in
  tests, `sigterm` only in each test's teardown, and no subtest came near the
  300 s wall-clock budget. That leaves `idle`.
- The daemon itself should be fixed, not just the tests' idle budgets raised,
  because production has the same defect.

## Technical Notes

- `lib/daemon.js` calls `resetIdle()` at start-up and when a request body
  finishes arriving. Nothing resets or pauses the timer when a response is
  sent.
- `shutdown()` removes the server files, closes the browser and calls
  `server.close()`. A 3 s timer then forces `process.exit`. Closing the browser
  makes the running command return an error; if the process exits before the
  response is written, the connection drops.
- One possible fix: count the requests in flight, and arm the idle timer only
  when that count falls to zero after a response.
- The daemon protocol is single-flight, but counting requests in flight keeps
  the fix correct even if requests overlapped.

## Decisions

- **2026-12-26: trimmed to the fix.** An earlier draft also called for a
  committed `workflow_dispatch` repeat workflow, two 40-run CI load campaigns
  (a pre-fix baseline and a post-fix campaign) with their classification
  rules, a shared stop-reason request helper with an outbound-request checker,
  a daemon-stderr probe, and a two-merge split. They were dropped: the
  deterministic tests carry the claim that the fix is correct, and the
  campaigns cost many macOS jobs to add only supporting evidence. They are
  replaced by the post-merge observation of ordinary macOS integration jobs,
  and the work lands as one pull request.
- **The launcher criterion follows the code.** The earlier draft assumed the
  launcher parses `server-stopped.json`. It only removes it before a spawn, so
  the criterion is that this removal still works with the new fields.

## Follow-ups

- **An idle-lifetime object with an injected clock.** The idle rule is closure
  state over `performance.now()` and `setTimeout`, so it can be tested only by
  forking the daemon and waiting. The re-check that re-arms a timer firing
  before the budget is spent runs only when libuv's loop time lags, and a step
  in the system clock cannot be reproduced at all. Extracting the rule behind
  a clock seam would pin both directly.
- **Concurrent cold starts launch two browsers.** Two browser commands that
  arrive before the first `ensurePage` finishes each find no page and each
  launch Chromium; the second overwrites `browser`, and the first browser is
  never closed. The per-request allowance and auth-header state has the same
  single-flight assumption. Serialising browser acquisition, or dispatch,
  would remove both.
- **An unknown command acquires the browser without a backstop.** It is not in
  `BLOCKING_OPS`, yet it reaches `ensurePage` before it is refused, so a
  browser that wedges after launch holds it in flight with no bound. Refusing
  it before acquiring the browser would close the gap.

## References

- Parent: `meta/work/PP-1024-fix-recurring-flakes-and-schedule-time-driven-checks.md`
- Related: `meta/work/PP-1043-run-the-release-guard-timing-experiment-e1.md`,
  `meta/work/PP-1022-redesign-or-remove-release-guard.md`
- Review: `meta/reviews/work/draft-p8yba0-stop-the-design-automation-daemon-runtime-tests-dropping-review-1.md`
- CI runs: https://github.com/atomicinnovation/accelerator/actions/runs/51201569990,
  https://github.com/atomicinnovation/accelerator/actions/runs/51609594601,
  https://github.com/atomicinnovation/accelerator/actions/runs/51867993066,
  https://github.com/atomicinnovation/accelerator/actions/runs/51947104194
