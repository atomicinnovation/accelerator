---
type: "plan"
id: "2026-12-26-draft-p8yba0-design-automation-daemon-idle-timer"
title: "Design-Automation Daemon Idle Timer Implementation Plan"
date: "2026-12-26T15:01:57+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:draft-p8yba0"
parent: "work-item:draft-p8yba0"
derived_from: ["codebase-research:2026-12-26-draft-p8yba0-design-automation-daemon-idle-timer"]
tags: ["design-automation", "playwright-daemon", "idle-timer", "flakes"]
revision: "67c3dcce100667fa0735e933f2f8c50316d2ec9b"
repository: "accelerator"
last_updated: "2026-12-26T15:01:57+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Design-Automation Daemon Idle Timer Implementation Plan

## Overview

The Playwright daemon (`lib/daemon.js`) shuts itself down as idle while a
command is still running, because its idle timer counts from when a request
arrives and nothing stops it firing mid-command. On contended macOS CI runners
this drops runtime tests' sockets. This plan first makes the daemon record why
and when it stopped (shutdown time, last activity, idle budget, requests in
flight), then fixes the idle timer so it is disarmed while any request is in
flight and counts from the last response, proven by four deterministic tests
that are shown failing against the phase-1 daemon first.

All paths below are relative to the repository root;
`PLAYWRIGHT` stands for `skills/design/inventory-design/scripts/playwright`.

## Current State Analysis

- `PLAYWRIGHT/lib/daemon.js:151-154` `resetIdle()` re-arms the idle timer. It
  is called at start-up (`:617`) and when an authenticated request's body
  finishes arriving (`:552`). Nothing touches the timer when a response is
  written, so a command longer than `ACCELERATOR_PLAYWRIGHT_IDLE_MS` triggers
  `shutdown('idle')` mid-command.
- `shutdown()` (`:126-147`) writes `server-stopped.json` through
  `writeServerStopped(stateDir, reason, extra)` (`PLAYWRIGHT/lib/state.js:43-46`,
  `{ protocol: 1, reason, stopped_at, ...extra }`), removes the server files,
  closes the browser and forces `process.exit` after 3 s. The record carries no
  timing or in-flight information.
- Every response goes through one Node `ServerResponse` per request: the normal
  `respond()` (`:589`), the raw 400 for invalid JSON (`:554-560`) and the
  wall-clock backstop's `respond()` (`:190`). The 403 refusal happens before
  the body is read and does not reset idle today.
- The launcher never parses `server-stopped.json`; it only removes a previous
  daemon's record before spawning (`cli/design-adapters/src/state.rs:122-124`,
  called from `cli/design/src/executor/launch.rs:108-109`).
- The unit lane forks the real daemon against fake `playwright-core` trees
  selected by `ACCELERATOR_PLAYWRIGHT_NS_ROOT`
  (`PLAYWRIGHT/lib/daemon.test.js:87-111`, `PLAYWRIGHT/lib/__fixtures__/`). No
  fake implements `page.evaluate`.
- Unit-lane floors: `_EXPECTED_DESIGN_AUTOMATION_SUITES = 11` and
  `_EXPECTED_DESIGN_AUTOMATION_CASES = 114` (`tasks/test/unit.py:122,126`).

## Desired End State

- The daemon never stops as `idle` while a request is in flight; the idle
  timer is armed with the full budget at start-up and whenever the last request
  in flight has been answered; a request arriving in an idle period is served
  and restarts it. Wall-clock, signal and `daemon-stop` shutdowns are unchanged.
- `server-stopped.json` additionally carries `shutdown_began_at_ms`,
  `last_activity_at_ms`, `idle_ms` and `requests_in_flight`.
- A new unit-lane suite `PLAYWRIGHT/lib/daemon-lifetime.test.js` proves both,
  against a new fake browser, with no dependency on Chromium's speed.
- `mise run` exits 0.

Verify with `mise run test:unit:design-automation`,
`mise run test:integration:design-automation` and the bare `mise run`.

### Key Discoveries:

- A response's `close` event fires exactly once per response whichever path
  wrote it, and also when a client disconnects early, so it is the single
  place to mark a request finished.
- The backstop writes its response before calling `shutdown('wall-clock')`, so
  that response's `close` arrives after `shutdownInitiated` is set: arming the
  idle timer must be skipped once shutdown has begun.
- Lower bounds measured between two daemon-recorded times can only be delayed
  by contention, never brought forward, so they do not flake.
- `node --test` runs files concurrently; tests in one file run sequentially
  unless a suite opts into concurrency. Each timing test owns its daemon, so the
  new suite can run its tests concurrently.

## What We're NOT Doing

- No change to wall-clock, signal or `daemon-stop` shutdown behaviour.
- No change to the suite files' idle budgets (10 s and 20 s).
- No change to the launcher's code (`cli/design-adapters`, `cli/design`).
- No repeat workflow, CI load campaigns, shared request helper, outbound-request
  checker or stderr probe (dropped from the work item).
- No handling of overlapping requests beyond counting them; the protocol stays
  single-flight.

## Implementation Approach

Strict red-green-refactor. Phase 1 adds the stop diagnostics (with the request
bookkeeping they need) without changing when the daemon stops; it is
independently mergeable and gives phase 2's timing tests the recorded times
they measure. Phase 2 writes the four timing tests first, runs them against the
phase-1 daemon to record their failures, then changes only the idle-timer
wiring in `daemon.js`.

The new fake browser, `playwright-that-evaluates-in-node`, launches after an
optional delay (`FAKE_PLAYWRIGHT_LAUNCH_MS`) and evaluates each expression in
Node, so a test sends
`new Promise(resolve => setTimeout(() => resolve('done'), 5000))` to get a
command that takes 5000 ms. When `FAKE_PLAYWRIGHT_LOG` is set it appends
`evaluate` as each evaluation starts, so a test can tell a request is in
flight without guessing a delay.

## Phase 1: Record why and when the daemon stopped

### Overview

The daemon tracks how many requests are in flight and when it last answered,
and records them, with when shutdown began and its idle budget, in
`server-stopped.json`. Idle behaviour is unchanged.

### Changes Required:

#### 1. The fake browser

**File**: `PLAYWRIGHT/lib/__fixtures__/playwright-that-evaluates-in-node/node_modules/playwright-core/index.mjs`
(and a `package.json` with `"version": "0.0.0-fixture"`, as the other fakes)

```js
import { appendFileSync } from 'node:fs';
import { setTimeout as sleep } from 'node:timers/promises';

function record(event) {
  if (process.env.FAKE_PLAYWRIGHT_LOG) {
    appendFileSync(process.env.FAKE_PLAYWRIGHT_LOG, `${event}\n`);
  }
}

const cdpSession = {
  on: () => {},
  send: async method =>
    method === 'Page.getFrameTree'
      ? { frameTree: { frame: { id: 'main-frame' } } }
      : {},
};

export const chromium = {
  launch: async () => {
    await sleep(Number(process.env.FAKE_PLAYWRIGHT_LAUNCH_MS ?? 0));
    const page = {
      evaluate: async expression => {
        record('evaluate');
        return (0, eval)(expression);
      },
    };
    const context = {
      newPage: async () => page,
      newCDPSession: async () => cdpSession,
    };
    page.context = () => context;
    return { newContext: async () => context, close: async () => {} };
  },
};
```

#### 2. Tests first (red)

**File**: `PLAYWRIGHT/lib/daemon-lifetime.test.js` (new). Its own small
harness, mirroring `lib/daemon.test.js`: `withTmpDir`, `forkDaemon(dir, env)`
(identity handoff on fd 4, `ACCELERATOR_PLAYWRIGHT_NS_ROOT` pointed at the new
fake), `send(url, body)` with the test token, `waitForInfo`, and
`waitForStopRecord(dir, ms)` that polls for and parses `server-stopped.json`.
An `evaluation(ms, value)` helper builds the delayed-promise expression. Tests
sit in a `describe` with `{ concurrency: true }`.

- **"a signal stop records the request it interrupted"**: idle budget
  120000 ms; send an `evaluate` taking 4000 ms without awaiting it; poll
  `FAKE_PLAYWRIGHT_LOG` until it contains `evaluate`; send SIGTERM; read the
  record. Expect `reason` `sigterm`, `requests_in_flight` 1, `idle_ms` 120000,
  `last_activity_at_ms` before the client sent the `evaluate`, and
  `shutdown_began_at_ms` no earlier than the signal was sent and no more than
  5000 ms after.
- **"a daemon that stops with no traffic records start-up as its last
  activity"**: idle budget 2000 ms, no requests. Expect `reason` `idle`,
  `requests_in_flight` 0, `idle_ms` 2000, `last_activity_at_ms` between the
  client forking the daemon and seeing `server-info.json`, and
  `shutdown_began_at_ms − last_activity_at_ms` between 1950 and 7000.
- **"an answered command is the daemon's last activity"**: idle budget
  120000 ms; an `evaluate` taking 3000 ms is answered; then SIGTERM. Expect
  `last_activity_at_ms` at least 2950 ms after the client sent the command and
  no more than 5000 ms after it received the response.

Run `mise run test:unit:design-automation --filter 'records|last activity'` and
record the failures (the new fields are absent).

#### 3. The daemon (green)

**File**: `PLAYWRIGHT/lib/daemon.js`

- New state beside `idleTimer`: `let requestsInFlight = 0;` and
  `let lastActivityAt;`, set to `Date.now()` in the `listen` callback before
  `writeServerInfo`.
- Two small functions named for the domain:

```js
function requestArrived(res) {
  requestsInFlight += 1;
  res.once('close', requestAnswered);
}

function requestAnswered() {
  requestsInFlight -= 1;
  lastActivityAt = Date.now();
}
```

- In the body's `end` handler, call `requestArrived(res)` beside the existing
  `resetIdle()`.
- In `shutdown()`, take `const shutdownBeganAt = Date.now();` first and record:

```js
writeServerStopped(stateDir, reason, {
  ...extra,
  shutdown_began_at_ms: shutdownBeganAt,
  last_activity_at_ms: lastActivityAt,
  idle_ms: IDLE_MS,
  requests_in_flight: requestsInFlight,
});
```

#### 4. The launcher's fixture

**File**: `cli/design-adapters/src/state.rs` (test
`clearing_the_stop_reason_removes_a_previous_daemon_s_record`)
**Changes**: the fixture body becomes a record in today's shape with the new
fields (`protocol`, `reason: "idle"`, `stopped_at`, `shutdown_began_at_ms`,
`last_activity_at_ms`, `idle_ms`, `requests_in_flight`). This is a
characterisation change; the removal does not read the file, so it stays green.

#### 5. Lane floors

**File**: `tasks/test/unit.py`: `_EXPECTED_DESIGN_AUTOMATION_SUITES` 11 → 12,
`_EXPECTED_DESIGN_AUTOMATION_CASES` 114 → 117.

### Success Criteria:

#### Automated Verification:

- [ ] The three new tests fail before the daemon change and pass after it:
      `mise run test:unit:design-automation --filter 'records|last activity'`
- [ ] Unit lane passes: `mise run test:unit:design-automation`
- [ ] Integration lane passes: `mise run test:integration:design-automation`
- [ ] Launcher test passes:
      `mise run test:unit:cli --filter 'test(clearing_the_stop_reason_removes_a_previous_daemon_s_record)'`
- [ ] Build-system checks pass: `mise run build-system:check`

#### Manual Verification:

- [ ] None.

---

## Phase 2: Count idle time from the last response

### Overview

Write the four timing tests, show them failing against the phase-1 daemon,
then disarm the idle timer while any request is in flight and arm it afresh
when the last one is answered.

### Changes Required:

#### 1. Tests first (red)

**File**: `PLAYWRIGHT/lib/daemon-lifetime.test.js`, in the same concurrent
`describe`. A **warm-up** is an `evaluate` of `'0'` so the browser is
already launched. Timestamps: a client time used as a lower bound is taken just
before the action; one used as an upper bound just after the observation.

- **"a cold start that outlasts the idle budget is answered"**: idle budget
  2000 ms, `FAKE_PLAYWRIGHT_LAUNCH_MS` 6000, no warm-up; an `evaluate` of
  `'"answered"'` returns `result` `answered`.
- **"a command that outlasts the idle budget is answered"**: idle budget
  2000 ms; warm-up; an `evaluate` taking 5000 ms returns its own `result`.
- **"idle time counts from the last response"**: idle budget 2000 ms; warm-up;
  an `evaluate` taking 4000 ms is answered; wait up to 12000 ms for the record.
  Expect `reason` `idle`, `requests_in_flight` 0, `idle_ms` 2000,
  `last_activity_at_ms` at least 3950 ms after the client sent the timed
  command, and `shutdown_began_at_ms − last_activity_at_ms` between 1950 and
  7000.
- **"a late request is served and restarts the idle period"**: idle budget
  3000 ms; warm-up; 500 ms after its response, an `evaluate` taking 6000 ms
  returns its own `result`; wait up to 13000 ms for the record. Expect
  `reason` `idle`, `last_activity_at_ms` at least 5950 ms after the client sent
  the late command, and `shutdown_began_at_ms − last_activity_at_ms` between
  2950 and 8000.

Run
`mise run test:unit:design-automation --filter 'outlasts|counts from|late request'`
against the phase-1 daemon and record each test's failing assertion (expected:
a dropped connection or a missing `result`, because the daemon stopped as idle
mid-command).

#### 2. The fix (green)

**File**: `PLAYWRIGHT/lib/daemon.js`

- Rename `resetIdle` to `armIdleTimer` (it arms a fresh, full budget) and add
  `disarmIdleTimer()`.
- `requestArrived(res)` also calls `disarmIdleTimer()`; the `resetIdle()` call
  in the body's `end` handler is removed.
- `requestAnswered()` arms the timer once nothing is in flight:

```js
function requestAnswered() {
  requestsInFlight -= 1;
  lastActivityAt = Date.now();
  if (requestsInFlight === 0 && !shutdownInitiated) armIdleTimer();
}
```

- Start-up keeps arming the timer after `listen`.

#### 3. Documentation

**File**: `skills/design/inventory-design/PROTOCOL.md:696`: the
`ACCELERATOR_PLAYWRIGHT_IDLE_MS` meaning gains "Counted from the daemon's last
response; never fires while a command is running."

#### 4. Lane floor

**File**: `tasks/test/unit.py`: `_EXPECTED_DESIGN_AUTOMATION_CASES` 117 → 121.

### Success Criteria:

#### Automated Verification:

- [ ] The four tests fail against the phase-1 daemon and pass after the fix:
      `mise run test:unit:design-automation --filter 'outlasts|counts from|late request'`
- [ ] Unit lane passes, with the existing idle and daemon-stop tests unchanged:
      `mise run test:unit:design-automation`
- [ ] Integration lane passes, with the existing idle, backstop, cold-start and
      daemon-stop tests unchanged: `mise run test:integration:design-automation`
- [ ] `mise run build-system:check`
- [ ] Corpus check:
      `mise run test:unit:cli --filter 'test(this_repositorys_own_corpus_is_clean)'`
- [ ] `mise run` exits 0

#### Manual Verification:

- [ ] After merge, the next qualifying macOS `test:integration` jobs show no
      daemon `socket hang up`, `daemon-stopping` or premature idle stop
      (recorded on the work item later; does not block the merge).

---

## Testing Strategy

### Unit Tests:

- The seven tests in `PLAYWRIGHT/lib/daemon-lifetime.test.js` fork the real
  daemon against a fake browser, so they exercise the real timers, HTTP server
  and shutdown without Chromium.
- Edge cases covered: a cold start longer than the budget (in flight before
  the browser exists), a command longer than the budget, a late request after
  an idle gap, a signal mid-request (in-flight count 1), no traffic at all.

### Integration Tests:

- The existing runtime suites (`test-run.js`, `daemon-runtime.test.js`) run
  unchanged against real Chromium; their idle, backstop, cold-start and
  daemon-stop tests guard the unchanged shutdowns.

### Manual Testing Steps:

1. None beyond the post-merge observation.

## Performance Considerations

The new suite adds about 15 s of wall time to the unit lane, run concurrently
within the file and alongside the other files.

## Migration Notes

`server-stopped.json` gains fields only; nothing reads it but tests. Daemons
already running keep their old behaviour until they exit.

## References

- Original work item: `meta/work/drafts/draft-p8yba0-stop-the-design-automation-daemon-runtime-tests-dropping.md`
- Related codebase research: `meta/research/codebase/2026-12-26-draft-p8yba0-design-automation-daemon-idle-timer.md`
- Similar implementation: `PLAYWRIGHT/lib/daemon.test.js:465-495` (forking the daemon against a fake browser)
