---
type: "plan"
id: "2026-12-26-draft-p8yba0-design-automation-daemon-idle-timer"
title: "Design-Automation Daemon Idle Timer Implementation Plan"
date: "2026-12-26T15:01:57+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "ready"
work_item_id: "work-item:draft-p8yba0"
parent: "work-item:draft-p8yba0"
derived_from: ["codebase-research:2026-12-26-draft-p8yba0-design-automation-daemon-idle-timer"]
tags: ["design-automation", "playwright-daemon", "idle-timer", "flakes"]
revision: "67c3dcce100667fa0735e933f2f8c50316d2ec9b"
repository: "accelerator"
last_updated: "2026-12-26T15:10:00+00:00"
last_updated_by: "Toby Clemson"
reviewer: "Toby Clemson"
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
flight and counts from the last request's end, proven by deterministic tests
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
  `_EXPECTED_DESIGN_AUTOMATION_CASES = 114` (`tasks/test/unit.py:122,126`);
  the lane actually reports `# pass 118` today.
- `PROTOCOL.md:696` justifies the idle budget as bounding the in-memory
  lifetime of an auth-bearing browser context, and does not describe
  `server-stopped.json`'s fields.

## Desired End State

- A request is *in flight* from when the daemon accepts it (after
  authentication) until it ends: its response has been written or its client
  has gone. The daemon never stops as `idle` while a request is in flight; the
  idle timer runs the full budget from the daemon's last activity (start-up, or
  the end of the last request), by the daemon's own clock; a request arriving
  in an idle period is served and restarts it. Wall-clock, signal and
  `daemon-stop` shutdowns are unchanged.
- `server-stopped.json` additionally carries `shutdown_began_at_ms`,
  `last_activity_at_ms`, `idle_ms` and `requests_in_flight`, documented in
  `PROTOCOL.md`.
- A new unit-lane suite `PLAYWRIGHT/lib/daemon-lifetime.test.js` proves both,
  against a new fake browser, with no dependency on Chromium's speed.
- `mise run` exits 0.

Verify with `mise run test:unit:design-automation`,
`mise run test:integration:design-automation` and the bare `mise run`.

### Key Discoveries:

- A response's `close` event fires exactly once per response whichever path
  wrote it, and also when a client disconnects (verified on the pinned Node
  22: `close` fires after a completed response with `writableFinished`
  true). Registering for it at the top of the request handler, before any
  body is read, means it cannot already have fired.
- Node's `setTimeout` measures from libuv's cached loop time, which can lag
  `Date.now()`, so a timer armed for the full budget can fire slightly before
  the budget has passed by `Date.now()`. Arming for the *remaining* budget and
  re-checking on firing makes "idle counts from last activity" hold by the
  daemon's own clock, which is what the stop record measures.
- Lower bounds measured between two daemon-recorded times can then only be
  delayed by contention, never brought forward.
- With a fake browser whose `close()` does nothing, a phase-1 idle stop leaves
  an in-flight evaluation running until the forced exit at budget + 3000 ms,
  which is when the 5000 ms and 6000 ms commands finish. A fake `close()` that
  rejects pending evaluations, as Playwright does ("Target page, context or
  browser has been closed"), makes the red runs deterministic.
- `shutdown()` is idempotent and clears the idle timer itself, so arming the
  timer after shutdown has begun (as the backstop's response `close` would) has
  no observable effect; no guard is needed.
- `node --test` runs files concurrently; tests in one file run sequentially
  unless a suite opts into concurrency. Each test owns its daemon, so the new
  suite runs its tests concurrently.

## What We're NOT Doing

- No change to wall-clock, signal or `daemon-stop` shutdown behaviour.
- No change to the suite files' idle budgets (10 s and 20 s).
- No change to the launcher's code (`cli/design-adapters`, `cli/design`).
- No repeat workflow, CI load campaigns, shared stop-reason request helper,
  outbound-request checker or stderr probe (dropped from the work item).
- No new bound on browser acquisition. After the fix the idle budget no longer
  limits a running command: a blocking command is bounded by the wall-clock
  budget and browser acquisition by Playwright's own launch timeout, as they
  already are once the idle timer is not the thing ending them. Documented in
  `PROTOCOL.md`.
- No extraction of an idle-lifetime module or a shared test harness: both
  would widen a deliberately trimmed change and touch existing suites. The idle
  logic stays as domain-named functions in `daemon.js`'s idle-timer section,
  and the new suite owns a small harness, as each existing suite does.

## Implementation Approach

Strict red-green-refactor. Phase 1 adds the stop diagnostics (with the request
bookkeeping they need) without changing when the daemon stops; it is
independently mergeable and gives phase 2's tests the recorded times they
measure. Phase 2 writes its tests first, runs them against the phase-1 daemon
to record their failures, then changes only the idle-timer wiring in
`daemon.js`.

The new fake browser, `playwright-that-evaluates-in-node`, launches after an
optional delay (`FAKE_PLAYWRIGHT_LAUNCH_MS`) and evaluates each expression in
Node, so a test sends
`new Promise(resolve => setTimeout(() => resolve('done'), 5000))` to get a
command that takes 5000 ms. When `FAKE_PLAYWRIGHT_LOG` is set it appends
`evaluate` as each evaluation starts, so a test can tell a request is in
flight without guessing a delay (a test waits for the log to show as many
`evaluate` lines as it has sent evaluations). Closing its browser rejects any evaluation
still running.

Test conventions for the new suite:

- Named allowances: `TIMER_GRANULARITY_MS = 50` (lower bounds that involve a
  client time, or the phase-1 timer) and
  `CONTENTION_ALLOWANCE_MS = 5000` (upper bounds); every bound is built from
  the test's own budget or command duration, e.g.
  `budget - TIMER_GRANULARITY_MS` to `budget + CONTENTION_ALLOWANCE_MS`.
  Once phase 2 arms for the remaining budget, a bound between two
  daemon-recorded times starts at exactly `budget`.
- A client time used as a lower bound is taken just before the action it
  marks; one used as an upper bound just after the observation. Comparisons
  are inclusive.
- Every test declares a `timeout` covering its waits plus the contention
  allowance.

## Phase 1: Record why and when the daemon stopped

### Overview

The daemon tracks how many requests are in flight and when it last had
activity, and records them, with when shutdown began and its idle budget, in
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
    const browserClosed = Promise.withResolvers();
    browserClosed.promise.catch(() => {});
    const page = {
      evaluate: async expression => {
        record('evaluate');
        return Promise.race([(0, eval)(expression), browserClosed.promise]);
      },
    };
    const context = {
      newPage: async () => page,
      newCDPSession: async () => cdpSession,
    };
    page.context = () => context;
    return {
      newContext: async () => context,
      close: async () =>
        browserClosed.reject(
          new Error('Target page, context or browser has been closed')
        ),
    };
  },
};
```


#### 2. Tests first (red)

**File**: `PLAYWRIGHT/lib/daemon-lifetime.test.js` (new). Its own small
harness, mirroring `lib/daemon.test.js`: `withTmpDir`, `forkDaemon(dir, env)`
(identity handoff on fd 4, `ACCELERATOR_PLAYWRIGHT_NS_ROOT` pointed at the new
fake), `send(url, body)` with the test token, `waitForInfo`,
`waitForStopRecord(dir, ms)` that polls for and parses `server-stopped.json`,
and `evaluation(ms, value)` that builds the delayed-promise expression. Tests
sit in one `describe` with `{ concurrency: true }`.

- **"a signal stop records the request it interrupted"**: idle budget
  120000 ms; keep `const interrupted = send(evaluation(4000)).catch(error => error)`;
  poll `FAKE_PLAYWRIGHT_LOG` until it contains `evaluate`; send SIGTERM; read
  the record; `await interrupted` before the test ends. Expect `reason`
  `sigterm`, `requests_in_flight` 1, `idle_ms` 120000, `last_activity_at_ms`
  no later than the client sent the `evaluate`, and `shutdown_began_at_ms`
  from the signal's sending to `CONTENTION_ALLOWANCE_MS` after it.
- **"a daemon that stops with no traffic records start-up as its last
  activity"**: idle budget 2000 ms, no requests. Expect `reason` `idle`,
  `requests_in_flight` 0, `idle_ms` 2000, `last_activity_at_ms` from the
  client forking the daemon to it seeing `server-info.json`, and
  `shutdown_began_at_ms − last_activity_at_ms` from
  `budget - TIMER_GRANULARITY_MS` to `budget + CONTENTION_ALLOWANCE_MS`.
  Once phase 2 arms for the remaining budget, a bound between two
  daemon-recorded times starts at exactly `budget`.
- **"an answered command is the daemon's last activity"**: idle budget
  120000 ms; an `evaluate` taking 3000 ms is answered; then SIGTERM. Expect
  `last_activity_at_ms` from `3000 - TIMER_GRANULARITY_MS` after the client
  sent the command to `CONTENTION_ALLOWANCE_MS` after it received the response.

- **"an invalid request still lets the daemon go idle"**: idle budget 2000 ms;
  send a body that is not JSON and receive its 400; the record appears within
  `budget + CONTENTION_ALLOWANCE_MS` of that answer with `reason` `idle` and
  `requests_in_flight` 0.
- **"a client that abandons a running command still lets the daemon go
  idle"**: idle budget 2000 ms, `ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_MS` left at
  its default; send an `evaluate` that never resolves
  (`new Promise(() => {})`), wait for the log to show it evaluating, then
  destroy the client request; the record appears within
  `budget + CONTENTION_ALLOWANCE_MS` of the destroy with `reason` `idle` and
  `requests_in_flight` 0.

Run `mise run test:unit:design-automation --filter 'records|last activity|still lets'`
and record the failures (the new fields are absent). The last two stay in the
suite as guards on phase 2's arming rule.

#### 3. The daemon (green)

**File**: `PLAYWRIGHT/lib/daemon.js`

- New state beside `idleTimer`: `let requestsInFlight = 0;` and
  `let lastActivityAt;`, set to `Date.now()` in the `listen` callback before
  `writeServerInfo`.
- Two functions named for the domain:

```js
function requestArrived(res) {
  requestsInFlight += 1;
  res.once('close', requestEnded);
}

function requestEnded() {
  requestsInFlight -= 1;
  lastActivityAt = Date.now();
}
```

- `requestArrived(res)` is called at the top of the `createServer` callback,
  straight after a successful `authenticate(req)` and before the body is read.
  The existing `resetIdle()` in the body's `end` handler stays.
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

#### 4. Documentation

**File**: `skills/design/inventory-design/PROTOCOL.md`: a short
`server-stopped.json` subsection beside the state-directory description,
listing every field: `protocol`; `reason` (`idle`, `sigterm`, `sigint`,
`daemon-stop`, `wall-clock`); `stopped_at` (ISO 8601, for people);
`shutdown_began_at_ms` and `last_activity_at_ms` (epoch milliseconds);
`idle_ms` (the idle budget, a duration); `requests_in_flight`; and, for
`wall-clock` only, `op` and `wall_clock_ms`. It says the launcher removes a
previous daemon's record before a spawn and never reads it.

#### 5. The launcher's fixture

**File**: `cli/design-adapters/src/state.rs` (test
`clearing_the_stop_reason_removes_a_previous_daemon_s_record`)
**Changes**: the fixture body becomes a record carrying the new fields, as the
work item's compatibility criterion asks. This is a characterisation change:
the removal does not read the file, so it stays green, and the body only
illustrates a current record.

#### 6. Lane floors

**File**: `tasks/test/unit.py`: `_EXPECTED_DESIGN_AUTOMATION_SUITES` 11 → 12;
`_EXPECTED_DESIGN_AUTOMATION_CASES` set to the `# pass` count the unfiltered
lane reports after this phase (118 + 5 = 123).

### Success Criteria:

#### Automated Verification:

- [x] The five new tests fail before the daemon change and pass after it:
      `mise run test:unit:design-automation --filter 'records|last activity|still lets'`
- [x] Unit lane passes: `mise run test:unit:design-automation`
- [x] Integration lane passes: `mise run test:integration:design-automation`
- [x] Launcher test passes:
      `mise run test:unit:cli --filter 'test(clearing_the_stop_reason_removes_a_previous_daemon_s_record)'`
- [x] Build-system checks pass: `mise run build-system:check`

#### Manual Verification:

- [x] None.

---

## Phase 2: Count idle time from the last activity

### Overview

Write the timing and bookkeeping tests, show them failing against the phase-1
daemon, then disarm the idle timer while any request is in flight and arm it
for the remaining budget when the last one ends.

### Changes Required:

#### 1. Tests first (red)

**File**: `PLAYWRIGHT/lib/daemon-lifetime.test.js`, in the same concurrent
`describe`. A **warm-up** is an `evaluate` of `'0'`, so the browser is already
launched.

- **"a cold start that outlasts the idle budget is answered"**: idle budget
  2000 ms, `FAKE_PLAYWRIGHT_LAUNCH_MS` 6000, no warm-up; an `evaluate` of
  `'"answered"'` returns `result` `answered`.
- **"a command that outlasts the idle budget is answered"**: idle budget
  2000 ms; warm-up; an `evaluate` taking 5000 ms returns its own `result`.
- **"idle time counts from the last response"**: idle budget 2000 ms; warm-up;
  an `evaluate` taking 4000 ms is answered; wait up to
  `budget + 2 * CONTENTION_ALLOWANCE_MS` after its response for the record. Expect `reason` `idle`,
  `requests_in_flight` 0, `idle_ms` 2000, `last_activity_at_ms` at least
  `4000 - TIMER_GRANULARITY_MS` after the client sent the timed command, and
  `shutdown_began_at_ms − last_activity_at_ms` from `budget` to
  `budget + CONTENTION_ALLOWANCE_MS` (2000–7000, inside the work item's
  1950–7000).
- **"a late request is served and restarts the idle period"**: idle budget
  3000 ms; warm-up; 500 ms after its response, an `evaluate` taking 6000 ms
  returns its own `result`; wait up to
  `budget + 2 * CONTENTION_ALLOWANCE_MS` after its response for the record. Expect `reason` `idle`, `last_activity_at_ms` at least
  `6000 - TIMER_GRANULARITY_MS` after the client sent the late command, and
  `shutdown_began_at_ms − last_activity_at_ms` from `budget` to
  `budget + CONTENTION_ALLOWANCE_MS` (3000–8000).
- **"an overlapping request does not end the idle period early"**: idle budget
  2000 ms; warm-up; start an `evaluate` taking 5000 ms and, once the log shows
  it evaluating, send a second `evaluate` of `'0'` and await its answer. The
  long one still returns its own `result`: the short one's end must not arm
  the timer while the long one is in flight.
Run
`mise run test:unit:design-automation --filter 'outlasts|counts from|late request|overlapping'`
against the phase-1 daemon and record each test's failing assertion. Expected:
each fails because the daemon stopped as idle mid-command (`internal-error`
from the closed browser instead of `result`, or a dropped connection for the
cold start, whose red run relies on the forced exit, about 5000 ms after
arrival, preceding the 6000 ms launch).

#### 2. The fix (green)

**File**: `PLAYWRIGHT/lib/daemon.js`, idle-timer section:

```js
function idleBudgetRemaining() {
  return IDLE_MS - (Date.now() - lastActivityAt);
}

function armIdleTimer() {
  clearTimeout(idleTimer);
  idleTimer = setTimeout(stopIfIdleBudgetSpent, idleBudgetRemaining()).unref();
}

function disarmIdleTimer() {
  clearTimeout(idleTimer);
  idleTimer = null;
}

function stopIfIdleBudgetSpent() {
  if (idleBudgetRemaining() > 0) armIdleTimer();
  else shutdown('idle');
}
```

- `resetIdle` is removed, along with its call in the body's `end` handler.
- `requestArrived(res)` also calls `disarmIdleTimer()`.
- `requestEnded()` ends with `if (requestsInFlight === 0) armIdleTimer();`.
- Start-up calls `armIdleTimer()` where it called `resetIdle()`.

#### 3. Documentation

**File**: `skills/design/inventory-design/PROTOCOL.md:696`: the
`ACCELERATOR_PLAYWRIGHT_IDLE_MS` meaning says the budget is counted from the
daemon's last activity (start-up or the end of the last request) and never runs
while a command is in flight; while a command runs, the wall-clock budget bounds
it, browser acquisition is bounded by Playwright's own launch timeout, and a
request counts as in flight from authentication, so receiving its body is
bounded by the HTTP server's request timeout.

#### 4. Lane floor

**File**: `tasks/test/unit.py`: `_EXPECTED_DESIGN_AUTOMATION_CASES` set to the
reported `# pass` count (123 + 5 = 128).

### Success Criteria:

#### Automated Verification:

- [x] The new tests are run against the phase-1 daemon first, with the failures
      recorded, and all pass after the fix:
      `mise run test:unit:design-automation --filter 'outlasts|counts from|late request|overlapping'`
- [x] Unit lane passes, with the existing idle and daemon-stop tests unchanged:
      `mise run test:unit:design-automation`
- [x] Integration lane passes, with the existing idle, backstop, cold-start and
      daemon-stop tests unchanged: `mise run test:integration:design-automation`
- [x] `mise run build-system:check`
- [x] Corpus check:
      `mise run test:unit:cli --filter 'test(this_repositorys_own_corpus_is_clean)'`
- [ ] `mise run` exits 0

#### Manual Verification:

- [ ] After merge, the next qualifying macOS `test:integration` jobs show no
      daemon `socket hang up`, `daemon-stopping` or premature idle stop
      (recorded on the work item later; does not block the merge).

---

## Testing Strategy

### Unit Tests:

- The ten tests in `PLAYWRIGHT/lib/daemon-lifetime.test.js` fork the real
  daemon against a fake browser, so they exercise the real timers, HTTP server
  and shutdown without Chromium.
- Edge cases covered: a cold start longer than the budget (in flight before
  the browser exists), a command longer than the budget, a late request after
  an idle gap, overlapping requests, an invalid request, an abandoned request,
  a signal mid-request (in-flight count 1), no traffic at all.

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
- Plan review: `meta/reviews/plans/2026-12-26-draft-p8yba0-design-automation-daemon-idle-timer-review-1.md`
- Similar implementation: `PLAYWRIGHT/lib/daemon.test.js:465-495` (forking the daemon against a fake browser)

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: Prove the daemon's lifetime against a fake browser that evaluates in Node

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - real Chromium in the integration suites, with a wrapper that delays launch
  - a fake whose `close()` leaves running evaluations alone
- **Why**: a command then takes exactly as long as the test asks, so the
  timings never depend on Chromium's speed under CI contention; rejecting
  running evaluations on close, as Playwright does, makes an idle stop
  mid-command fail deterministically instead of racing the forced exit.
- **Cost**: the tests do not exercise real Chromium; the unchanged integration
  suites still do.
- **Enforced at**:
  - `skills/design/inventory-design/scripts/playwright/lib/__fixtures__/playwright-that-evaluates-in-node/node_modules/playwright-core/index.mjs` — `return Promise.race([(0, eval)(expression), browserClosed.promise]);`
  - `skills/design/inventory-design/scripts/playwright/lib/daemon-lifetime.test.js` — `const BROWSER_THAT_EVALUATES_IN_NODE = resolve(`
- **Pinned by**: `skills/design/inventory-design/scripts/playwright/lib/daemon-lifetime.test.js::a signal stop records the request it interrupted`

### D2: A request is in flight from authentication until its response closes

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - from when its body has finished arriving
  - until the handler finishes, whether or not the client is still there
- **Why**: registering for the response's `close` before any body is read
  means the event cannot already have fired, and `close` is the one event
  every ending shares: the normal answer, the invalid-JSON 400, the wall-clock
  backstop and a client that goes away. Unauthenticated requests stay outside
  the count, so they cannot keep the daemon alive.
- **Cost**: a client that abandons a running command ends its request while
  the browser may still be working on it.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/daemon.js` — `res.once('close', requestEnded);`
- **Pinned by**:
  - `skills/design/inventory-design/scripts/playwright/lib/daemon-lifetime.test.js::an invalid request still lets the daemon go idle`
  - `skills/design/inventory-design/scripts/playwright/lib/daemon-lifetime.test.js::a client that abandons a running command still lets the daemon go idle`

### D3: Record shutdown and activity times as epoch milliseconds beside `stopped_at`

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - ISO 8601 strings like `stopped_at`
  - a nested diagnostics object
- **Why**: tests and diagnosticians subtract these times; flat `_ms` fields
  follow the existing `wall_clock_ms` and keep `server-stopped.json` additive.
- **Cost**: `stopped_at` and `shutdown_began_at_ms` describe nearly the same
  moment in two formats; PROTOCOL.md says which is for people.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/daemon.js` — `shutdown_began_at_ms: shutdownBeganAt,`
- **Pinned by**: `skills/design/inventory-design/scripts/playwright/lib/daemon-lifetime.test.js::a daemon that stops with no traffic records start-up as its last activity`

### D4: The new suite owns a small daemon harness

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a shared harness module imported by every daemon suite
- **Why**: extracting one would touch existing suites a trimmed change has no
  reason to touch; each existing suite already owns its harness.
- **Cost**: one more copy of the fork-and-handoff plumbing to keep in step.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/daemon-lifetime.test.js` — `async function withDaemon({ idleMs, env = {} }, exercise) {`
- **Pinned by**: `skills/design/inventory-design/scripts/playwright/lib/daemon-lifetime.test.js::an answered command is the daemon's last activity`

### D5: The launcher's stop-record fixture carries the new fields

- **Decided in**: plan
- **Status**: active
- **Alternatives**: leave the old one-field fixture
- **Why**: shows the launcher still removes a record in the shape the daemon
  now writes; the removal never reads the file.
- **Cost**: a Rust fixture that illustrates a JavaScript-owned record.
- **Enforced at**: `cli/design-adapters/src/state.rs` — `"requests_in_flight":0}"#,`
- **Pinned by**: `cli/design-adapters/src/state.rs::clearing_the_stop_reason_removes_a_previous_daemon_s_record`

### D6: Disarm the idle timer while any request is in flight; arm it when the last one ends

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - keep resetting on arrival and raise the tests' idle budgets
  - a single busy flag instead of a count
- **Why**: the defect is the daemon's, and production has it too; counting
  keeps the rule correct if requests ever overlap, which a flag would not.
- **Cost**: the idle budget no longer bounds a running command; the wall clock,
  Playwright's launch timeout and the HTTP request timeout do (PROTOCOL.md).
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/daemon.js` — `if (requestsInFlight === 0) armIdleTimer();`
- **Pinned by**:
  - `skills/design/inventory-design/scripts/playwright/lib/daemon-lifetime.test.js::a command that outlasts the idle budget is answered`
  - `skills/design/inventory-design/scripts/playwright/lib/daemon-lifetime.test.js::an overlapping request does not end the idle period early`

### D7: Arm the idle timer for the budget remaining since last activity, and re-check on firing

- **Decided in**: plan
- **Status**: active
- **Alternatives**: `setTimeout` for the full budget at each arming
- **Why**: Node measures timers from libuv's cached loop time, which can lag
  `Date.now()`, so a full-budget timer can fire just before the budget has
  passed by the clock the stop record uses; re-checking makes "idle counts
  from last activity" exact.
- **Cost**: two small functions instead of one `setTimeout`.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/daemon.js` — `if (idleBudgetRemaining() > 0) armIdleTimer();`
- **Pinned by**: `skills/design/inventory-design/scripts/playwright/lib/daemon-lifetime.test.js::idle time counts from the last response`

### D8: No shutdown guard on arming the idle timer

- **Decided in**: plan
- **Status**: active
- **Alternatives**: skip arming once shutdown has begun
- **Why**: `shutdown()` is idempotent and clears the idle timer, and the
  process exits within 3 s, so a timer armed by a response that closes during
  shutdown has no observable effect; no test could demand the guard.
- **Cost**: an idle timer may sit armed during shutdown.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/daemon.js` — `function requestEnded() {`
- **Pinned by**: `skills/design/inventory-design/scripts/playwright/test-run.js::an operation that hangs past the backstop returns a complete envelope`

### D9: Runtime tests that navigate to a dead link-local host run with a short wall clock

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - point them at an address that refuses connections at once
  - raise their test timeouts past the default 300 s wall clock
- **Why**: on some hosts a connection to the link-local address neither
  completes nor fails, so the navigation they allow through ends only on its
  own timeout. They passed only because the idle timer killed the daemon
  mid-navigation; once a running command is no longer an idle stop, a
  5000 ms wall-clock budget gives the navigation a timeout that is the
  test's own. The same idle kill is the likely source of the known
  intermittent failure of the two-navigations test.
- **Cost**: these tests now depend on the wall clock bounding `goto`.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/daemon-runtime.test.js` — `const GIVE_UP_ON_A_DEAD_HOST_QUICKLY = { ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_MS: '5000' };`
- **Pinned by**: `skills/design/inventory-design/scripts/playwright/daemon-runtime.test.js::two navigations on one daemon are judged under their own allowances`
