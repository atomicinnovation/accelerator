---
type: "plan"
id: "2026-12-29-PP-1113-replace-the-controllable-real-waits-with-injected-time"
title: "Replace the Controllable Real Waits in the Design-Automation Unit Suites with Injected Time Implementation Plan"
date: "2026-12-29T23:35:04+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:PP-1113"
parent: "work-item:PP-1113"
derived_from: ["codebase-research:2026-12-29-PP-1113-daemon-durations-and-injection-seams"]
tags: ["build-system", "design-automation", "tests", "node-test", "test-timing"]
revision: "2f436fd22ba83918d5daad2b381d19d0daa05749"
repository: "accelerator"
last_updated: "2026-12-29T23:35:04+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Replace the Controllable Real Waits in the Design-Automation Unit Suites with Injected Time Implementation Plan

## Overview

The daemon reads two new grace durations from its environment, and the
test supervisor takes a SIGKILL grace and a timer clock as options. Each
has today's value as its default, capped there, so production behaviour
does not change. The controllable cases of PP-1113 then move to injected
time, test-first, one suite group per phase. A named set of real-timing
cases keeps its real durations.

**This plan is written against PP-1107's post-split layout** (the
`opt-design-automation` workspace, change `pvvwzkqrmpqx`), which is not
yet merged. Implementation starts only once PP-1107 is on `main`
(Phase 1). Line numbers below are from that layout and will move; case
names are the stable referents.

Paths: `P` = `skills/design/inventory-design/scripts/playwright`, `L` =
`P/lib`.

## Current State Analysis

From `meta/research/codebase/2026-12-29-PP-1113-daemon-durations-and-injection-seams.md`:

- **The daemon hard-codes two durations.** The forced exit after
  shutdown is a bare `3000` (`L/daemon.js:226`). The backstop's
  `WALL_CLOCK_GRACE_MS = 2000` (`:37`, armed at `:320`) is also copied
  by hand into `L/__fixtures__/forked-daemon.js:16`.
- **The daemon is configurable only through its environment.**
  `startDaemon({ stateDir })` (`:148`) takes no durations. `budgetFrom`
  (`:105-117`) validates and clamps env budgets, and its tests are at
  `L/daemon.test.js:617-659`.
- **The supervisor hard-codes `SIGKILL_GRACE_MS = 5000`**
  (`P/supervised-daemon.js:15`), armed by a raw `setTimeout` in
  `ForkedDaemon.stop` (`:168`) after `#settle` has cleared the
  supervision's timers. Every other timer goes through
  `#after`/`#every`/`#clear` (`:285-304`). The only clock reading,
  `Date.now()` in `#diagnose` (`:349`), is compared with the daemon's
  real stamps.
- **Every `ACCELERATOR_PLAYWRIGHT_*` variable in `daemon.js` must be in
  `PROTOCOL.md`'s Environment Variables table** (`L/daemon.test.js:364-369`).
  The launcher forwards only IDLE, WALL_CLOCK and BROWSER_ACQUISITION
  (`cli/design-adapters/src/process.rs:56-63`).
- **Three of Requirement 3's cases have no cut that leaves the
  acquisition budget intact.** That budget is their only guard on an
  earlier phase, and PP-1113 treats it as a margin:
  - "a page setup that wedges is answered by the acquisition budget…"
  - "a wedged page setup is answered as timed out in page setup…"
  - "a command whose browser acquisition timed out reports no cold
    start"

  Under PP-1113's Requirement 3 rule they are re-classified
  margin-bound (Phase 1).

## Desired End State

- `ACCELERATOR_PLAYWRIGHT_SHUTDOWN_GRACE_MS` (default and ceiling 3000)
  and `ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_GRACE_MS` (default and ceiling
  2000) are read through `budgetFrom` and documented in `PROTOCOL.md`.
  Their effective values are recorded: the shutdown grace in
  `server-stopped.json` beside `idle_ms`, the wall-clock grace in
  `server-info.json` beside `wall_clock_ms`.
- `superviseDaemons` accepts `sigkillGraceMs` (default and ceiling
  5000; anything that is not a positive integer throws before a fork)
  and `clock` (default: the global timers). Both reach `ForkedDaemon`.
- 18 cases plus `daemon.test.js`'s pause and four Requirement 4 items
  are converted, and three cases are re-classified margin-bound. Each
  conversion has a recorded red run under a named mutation.
- The named real-timing set and every shared fixture default are
  unchanged.
- The lane runs at least 231 cases across at least the suite floor, and
  skips none.
- The verification notes carry the before and after measurements, the
  CI runs and the 20 local runs.

Verify with `mise run test:unit:design-automation`, the per-suite
timings in "Verification notes", and `mise run`.

### Key Discoveries:

- `budgetFrom` with `ceilingMs` equal to `defaultMs` expresses "may only
  shorten" with no new code path (`L/daemon.js:105-117`).
- `daemon-test-declaration.js` spreads its config into
  `superviseDaemons` before setting `deadlineMs` (`P/daemon-test-declaration.js:16-24`),
  so `suite.js`'s config can carry `sigkillGraceMs` without touching the
  hung-command deadline.
- `forkedDaemon`'s per-case `extraEnv` wins over its defaults
  (`L/__fixtures__/forked-daemon.js:105-123`), and
  `supervisionAgainstTheFakeBrowser` spreads per-case options last
  (`L/__fixtures__/supervised-daemons.js:18-27`). Per-case injection
  needs no fixture default.
- A process-wide `mock.timers` would freeze concurrent siblings. The
  clock is per supervision.

## What We're NOT Doing

- Changing any production default, or the launcher's
  `DAEMON_ENV_ALLOWLIST`.
- Shortening `DEADLINE_MS`, an idle budget, `CONTENTION_ALLOWANCE_MS`,
  `DIAGNOSIS_ALLOWANCE_MS`, or an acquisition budget that is the only
  guard on an earlier phase.
- Touching the named real-timing set (PP-1113 Requirement 5) or any
  shared fixture default. That includes `forked-daemon.js`'s
  `WALL_CLOCK_GRACE_MS` copy, which the real-timing backstop cases use.
- Making `START_UP_POLL_MS` injectable.
- The integration lane, the lane's concurrency and suite layout.

## Implementation Approach

- **Production seams first, each red then green, behind defaults:**
  the daemon (Phase 2), then the supervisor (Phase 3).
- **Then one phase per suite group** (Phases 4–7). For each converted
  case:
  1. Record its before-duration (Phase 1 baseline).
  2. Change only its injected values or its wait.
  3. Run it green.
  4. Apply the named mutation to production code and see it fail.
  5. Record that run, then revert the mutation.

  Each phase ends with the lane green and `mise run check` clean.
- **Every phase is its own revertible change.** Phases 4–7 depend only
  on Phases 2–3.
- **Measurement procedure** (PP-1107's):
  - Machine: one Mac, node from `mise`, started only when the
    one-minute load average is below 16; record the load.
  - Suite run alone: `node --test --test-reporter=tap
    lib/<suite>.test.js`, run from `P`, three times; take the median
    wall time and each case's median TAP `duration_ms`.
  - Lane: `mise run test:unit:design-automation`.

## Phase 1: Rebase, re-check and baseline

### Overview

Start from the `main` that contains PP-1107, confirm the case lists
still hold, and measure.

### Changes Required:

#### 1. Rebase and re-check

- Rebase this work onto `main@origin` once PP-1107 has merged. The
  PP-1113 frontmatter reference to PP-1107 then resolves:
  `accelerator corpus frontmatter validate --file meta/work/PP-1113-*.md`
  exits 0.
- Compare PP-1113's Requirements 3–5 with PP-1107's merged
  classification and verification notes. Also check that PP-1080 has
  changed no duration, deadline, bound or supervisor timing since
  2026-12-29. Record any difference. A case that PP-1107 converted or
  re-classified is removed or re-examined here.

#### 2. Re-classification under the acquisition-budget margin

Record in "Verification notes → Classification" that these three cases
are margin-bound. Each one's only shortenable wait is a
browser-acquisition budget that alone guards an earlier phase:

- "a page setup that wedges is answered by the acquisition budget, and
  the wall clock, started once the page is ready, never fires": 4000 ms
  guards import and launch reaching page setup.
- "a wedged page setup is answered as timed out in page setup, its
  browser closed, and the next command launches afresh": the shared
  `budget = 1000` guards import and launch.
- "a command whose browser acquisition timed out reports no cold
  start": 500 ms guards the load before the launch. Below it, the
  timeout fires in loading and the case passes on another path.

#### 3. Baseline

Use the measurement procedure for `daemon-lifetime`,
`daemon-browser-acquisition`, `supervised-daemon`,
`supervised-daemon-phases`, `daemon-test-declaration` and `daemon`. Run
each suite alone three times, then run the lane once, keeping its TAP at
`meta/measurements/<date>-PP-1113-baseline-lane-all.tap`. Record every
converted case's median `duration_ms`.

### Success Criteria:

#### Automated Verification:

- [ ] `accelerator corpus frontmatter validate --file meta/work/PP-1113-replace-the-controllable-real-waits-in-the-design.md` exits 0
- [ ] `mise run test:unit:design-automation` passes with at least 231 cases

#### Manual Verification:

- [ ] Verification notes record the re-check, the three re-classifications and the baseline, each with its commit

---

## Phase 2: The daemon's graces from its environment

### Overview

Two env-injected graces, capped at their defaults, recorded where a
test can read them, and documented.

### Changes Required:

#### 1. Failing tests first (`L/daemon.test.js`)

Beside the `budgetFrom` tests, add tests of a new export
`shutdownGracesFrom(env, warn)`:

```js
function gracesReading(env) {
  const warnings = [];
  const graces = shutdownGracesFrom(env, message => warnings.push(message));
  return { graces, warnings };
}

test("a daemon's graces are three seconds to stop and two past its wall clock unless shortened", () => {
  assert.deepEqual(gracesReading({}), {
    graces: { shutdownGraceMs: 3000, wallClockGraceMs: 2000 },
    warnings: [],
  });
});

test("a daemon's graces can be shortened", () => {
  assert.deepEqual(
    gracesReading({
      ACCELERATOR_PLAYWRIGHT_SHUTDOWN_GRACE_MS: '300',
      ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_GRACE_MS: '200',
    }).graces,
    { shutdownGraceMs: 300, wallClockGraceMs: 200 }
  );
});

test("a daemon's graces cannot be lengthened past their defaults", () => {
  assert.deepEqual(
    gracesReading({
      ACCELERATOR_PLAYWRIGHT_SHUTDOWN_GRACE_MS: '3001',
      ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_GRACE_MS: '2001',
    }),
    {
      graces: { shutdownGraceMs: 3000, wallClockGraceMs: 2000 },
      warnings: [
        'inventory-design: ACCELERATOR_PLAYWRIGHT_SHUTDOWN_GRACE_MS=3001 exceeds ceiling; clamped to 3000ms',
        'inventory-design: ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_GRACE_MS=2001 exceeds ceiling; clamped to 2000ms',
      ],
    }
  );
});

test("a daemon's grace that is not a positive whole number falls back to its default, with a warning", () => {
  for (const raw of ['0', '-5', 'abc', '1.5']) {
    assert.deepEqual(
      gracesReading({ ACCELERATOR_PLAYWRIGHT_SHUTDOWN_GRACE_MS: raw }),
      {
        graces: { shutdownGraceMs: 3000, wallClockGraceMs: 2000 },
        warnings: [
          `inventory-design: ACCELERATOR_PLAYWRIGHT_SHUTDOWN_GRACE_MS=${raw} is not a positive integer; using 3000ms`,
        ],
      },
      `for ${JSON.stringify(raw)}`
    );
  }
});
```

Add wiring tests that fork the daemon through `run.js` as the file's
other forking tests do:

- **"a stopped daemon records the shutdown grace it ran with"**: start
  with `ACCELERATOR_PLAYWRIGHT_SHUTDOWN_GRACE_MS=300`, stop it with
  SIGTERM, and `assert.equal(stopped.shutdown_grace_ms, 300)`. Then do
  the same with the variable unset and assert `3000`.
- **"a daemon publishes the wall-clock grace it runs with"**: `server-info.json`'s
  `wall_clock_grace_ms` is 200 with the variable injected, and 2000
  without it.

Run all of them: red (the export does not exist; the fields are absent).

#### 2. Production (`L/daemon.js`)

- Delete the module-level `WALL_CLOCK_GRACE_MS`. Add the default
  constants `SHUTDOWN_GRACE_DEFAULT_MS = 3000` and
  `WALL_CLOCK_GRACE_DEFAULT_MS = 2000`, plus the exported
  `shutdownGracesFrom`:

```js
export function shutdownGracesFrom(env, warn) {
  const graceFrom = (name, defaultMs) =>
    budgetFrom(env[name], { defaultMs, ceilingMs: defaultMs, name, warn });
  return {
    shutdownGraceMs: graceFrom('ACCELERATOR_PLAYWRIGHT_SHUTDOWN_GRACE_MS', SHUTDOWN_GRACE_DEFAULT_MS),
    wallClockGraceMs: graceFrom('ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_GRACE_MS', WALL_CLOCK_GRACE_DEFAULT_MS),
  };
}
```

- In `startDaemon`, beside `browserAcquisitionMs`:
  `const { shutdownGraceMs, wallClockGraceMs } = shutdownGracesFrom(process.env, warn);`.
  - `shutdown` passes `shutdown_grace_ms: shutdownGraceMs` to
    `writeServerStopped`, and its forced exit becomes
    `setTimeout(…, shutdownGraceMs).unref()`.
  - `armWallClock` arms `WALL_CLOCK_MS + wallClockGraceMs`.
  - `server-info.json` gains `wall_clock_grace_ms: wallClockGraceMs`.

#### 3. Protocol (`skills/design/inventory-design/PROTOCOL.md`)

- Add both variables to "Environment Variables", in the shape question
  Q4 of the pass-back file settles. By default the "Set by" column reads
  `tests`, and the Meaning says the variable can only shorten its
  default and is not forwarded by `accelerator design executor`.
- Add `shutdown_grace_ms` to the `server-stopped.json` field table and
  `wall_clock_grace_ms` to `server-info.json`'s. The existing check at
  `L/daemon.test.js:364-369` turns red until the variables are
  documented.
- Change the wall-clock row's "fires 2000 ms past the budget" to "fires
  `ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_GRACE_MS` (2000 ms) past the
  budget".

### Success Criteria:

#### Automated Verification:

- [ ] The six new tests fail before the production change and pass after: `mise run test:unit:design-automation --filter "grace"`
- [ ] The lane passes, with no other case changed: `mise run test:unit:design-automation`
- [ ] The integration lane still passes: `mise run test:integration:design-automation`
- [ ] `mise run check` exits 0

#### Manual Verification:

- [ ] Verification notes record the six red runs
- [ ] `jj diff` shows no change to any caller outside the unit suites, nor to `cli/design-adapters/src/process.rs`

---

## Phase 3: The supervisor's SIGKILL grace and clock

### Overview

The supervisor takes `sigkillGraceMs` and `clock` per supervision and
arms every timer on that clock, the kill grace included.

### Changes Required:

#### 1. Test clocks (`L/__fixtures__/supervision-clocks.js`, new)

- `recordingClock()` delegates to the global timers and records every
  armed delay. It changes no timing; it lets defaults be pinned without
  waiting.
- `manualClock()` keeps its timers in a list. `advanceBy(ms)` fires the
  due ones in deadline order, intervals included, and
  `settle = () => new Promise(setImmediate)` lets promise callbacks run.

Both expose `setTimeout`, `clearTimeout`, `setInterval` and
`clearInterval` with the global signatures.

#### 2. Failing tests first (`L/supervised-daemon.test.js`, a new describe `"a supervision's timing"`, `{ concurrency: true }`)

- **"a supervision arms its deadline on the clock it is given"**: a
  `manualClock`, a body that never ends, and `deadlineMs: DEADLINE_MS`.
  After `advanceBy(DEADLINE_MS - 1)` and `settle()` the supervision is
  pending. After `advanceBy(1)` it rejects with `DaemonDeadlinePassed`.
- **"a supervision given no clock arms its timers on the real ones"**:
  with no `clock`, the supervision settles through the global timers.
  `deadlineMs: 50` and a never-ending body reject within
  `50 + CONTENTION_ALLOWANCE_MS`.
- **"a stopped daemon is killed after the SIGKILL grace it is given"**:
  a `recordingClock`, a daemon started against the fake browser,
  `sigkillGraceMs: 700`, a body that returns. The recorded delays
  include 700.
- **"a stopped daemon is killed five seconds after SIGTERM unless the
  grace is shortened"**: as above, with no `sigkillGraceMs` and with
  `sigkillGraceMs: 9000`. Both record 5000.
- **"a SIGKILL grace that is not a positive whole number is refused
  before any daemon starts"**: for each of `0`, `-1`, `1.5`, `'500'`
  and `NaN`, `superviseDaemons` throws a `TypeError` naming the value,
  and the body is never called.
- **"a diagnosis is stamped on the real clock whatever clock the
  supervision is given"**: a `manualClock` and a daemon that starts and
  is withheld an answer. Advance to the deadline. The diagnosis's
  "…ms ago" is within the real time elapsed since the wait began, which
  shows that `Date.now()` was used and not the manual clock.

Run them: red.

#### 3. Production (`P/supervised-daemon.js`)

- `DaemonSupervision` gains `sigkillGraceMs = SIGKILL_GRACE_MS` and
  `clock = { setTimeout, clearTimeout, setInterval, clearInterval }`.
  The constructor validates the grace:

```js
function sigkillGraceWithin(requestedMs) {
  if (!Number.isInteger(requestedMs) || requestedMs <= 0) {
    throw new TypeError(`a SIGKILL grace must be a positive whole number of milliseconds, got ${requestedMs}`);
  }
  return Math.min(requestedMs, SIGKILL_GRACE_MS);
}
```

- `#after`, `#every` and `#clear` call `this.#options.clock.…`.
- `ForkedDaemon` is constructed with `{ stateDir, env, handOffIdentity,
  clock, sigkillGraceMs }`. `stop()` arms
  `clock.setTimeout(() => this.#killWithItsBrowser(), sigkillGraceMs)`,
  and `exited` clears it with `clock.clearTimeout`.
- `superviseDaemons` keeps its signature. The throw happens in the
  constructor, before `run`.

### Success Criteria:

#### Automated Verification:

- [ ] The six new tests fail before the production change and pass after: `mise run test:unit:design-automation --filter "a supervision's timing"`
- [ ] The lane passes: `mise run test:unit:design-automation`
- [ ] The integration lane passes: `mise run test:integration:design-automation`
- [ ] No suite uses `mock.timers`: `grep -rn "mock.timers" skills/design/inventory-design/scripts/playwright` prints nothing
- [ ] `mise run check` exits 0

#### Manual Verification:

- [ ] Verification notes record the six red runs
- [ ] No caller outside the unit suites passes `clock` or `sigkillGraceMs`

---

## Phase 4: The forked-daemon suites

### Overview

Convert `daemon-lifetime.test.js` and `daemon-browser-acquisition.test.js`.
`daemon-latest-request-record.test.js` is untouched (its one slow case
is in the real-timing set). Every value is passed per case through
`withDaemon`'s `env` or `idleMs`. No default in `forked-daemon.js`
changes.

### Changes Required:

**File**: `L/daemon-lifetime.test.js` (idle budgets unchanged)

| Case | Change | Mutation that must fail it |
|---|---|---|
| a signal stop records the request it interrupted | `ACCELERATOR_PLAYWRIGHT_SHUTDOWN_GRACE_MS: '300'` | `writeServerStopped` records `requests_in_flight: 0` |
| an answered command is the daemon's last activity | `evaluation(3000)` → `evaluation(500)`, and the bound's `3000` → `500` | `recordActivity()` moved from request end to acceptance |
| a cold start that outlasts the idle budget is answered | `FAKE_PLAYWRIGHT_LAUNCH_MS` 8000 → 4500 (idle 4000) | `disarmIdleTimer()` on acceptance deleted |
| a command that outlasts the idle budget is answered | `evaluation(8000)` → `evaluation(4500)` (idle 4000) | as above |
| idle time counts from the last response | `evaluation(4000)` → `evaluation(2500)` (idle 2000), bounds rewritten from the constant | as above |
| a late request is served and restarts the idle period | `evaluation(6000)` → `evaluation(3500)`; the 500 ms lateness and idle 3000 kept | `recordActivity()` at request end deleted |
| an overlapping request does not end the idle period early, and both ending lets the daemon go idle | `evaluation(5000)` → `evaluation(3000)` (idle 2000) | the `requestsInFlight === 0` check deleted |

Each changed duration becomes one named constant per case (for example
`const outlastsTheIdleBudget = IDLE_MS + 500`), from which the case's
bounds derive.

**File**: `L/daemon-browser-acquisition.test.js` (`budget = 1000` unchanged)

| Case | Change | Mutation |
|---|---|---|
| a fast cold start's budget, once its time has passed, neither closes the browser nor touches a later warm command | `sleep(budget + 500)` → sleep until `sentAt + budget + TIMER_GRANULARITY_MS` | the expiry closes the launched browser and its `clearTimeout` is gone |
| an abandoned launch that arrives late neither replaces nor closes the next command's browser, nor touches its record | `FAKE_PLAYWRIGHT_LAUNCH_MS` 3000 → 2000, `FAKE_PLAYWRIGHT_SLOW_LAUNCHES: '1'` | `closeQuietly(browser)` instead of `closeQuietly(launched)` |
| a load of playwright-core that outlasts its budget is answered as timed out in launch, and its attempt never launches Chromium | `FAKE_PLAYWRIGHT_IMPORT_MS` 2500 → 1500 | `if (abandoned) return UNSETTLED` deleted |
| a cold command that ignores its timeout is stopped by a backstop started once its page is ready | launch 1500 → 500, wall clock → 100, `ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_GRACE_MS: '200'`; the bound reads `info.wall_clock_grace_ms`, not the fixture copy | the wall clock armed at receipt instead of page-ready |
| a daemon stopped during a slow launch closes the browser when it arrives, and exits | `ACCELERATOR_PLAYWRIGHT_SHUTDOWN_GRACE_MS: '1000'`, launch 2000 → 300 | `if (abandoned) closeQuietly(launched)` deleted |
| a daemon stopped while playwright-core loads launches no Chromium once the load ends | `ACCELERATOR_PLAYWRIGHT_SHUTDOWN_GRACE_MS: '1000'`, import 1500 → 300 | `if (abandoned) return UNSETTLED` deleted |

The last two keep the shutdown grace above the fake delay by 700 ms,
both timed in the daemon process. Without that the browser event they
assert on would be lost, and the no-launch check would be vacuous.

### Success Criteria:

#### Automated Verification:

- [ ] Each file passes alone: `mise run test:unit:design-automation --filter "<case name>"` for each converted case, and the lane passes
- [ ] No `assert` count falls: `grep -c "assert\." ` per case before and after, recorded
- [ ] `jj diff` touches no real-timing case, no fixture default, `budget`, `idleMs`, `CONTENTION_ALLOWANCE_MS` or `WALL_CLOCK_GRACE_MS`
- [ ] `mise run check` exits 0

#### Manual Verification:

- [ ] Verification notes record each case's mutation red run and its median `duration_ms` before and after (suite run alone, three runs each), the after strictly below the before

---

## Phase 5: The supervised-daemon suites

### Overview

Convert four cases in `supervised-daemon-phases.test.js` and
`supervised-daemon.test.js`, two of them on a `manualClock`.
`DEADLINE_MS` and `supervisionAgainstTheFakeBrowser`'s defaults are
unchanged; every option is passed per case.

### Changes Required:

| Case | Change | Assertion changed (listed in the notes) | Mutation |
|---|---|---|---|
| a daemon that never starts up is named in start-up at the deadline | `clock: manualClock()`. Once the fork is seen, `advanceBy(DEADLINE_MS - 1)`, `settle()`, assert pending, then `advanceBy(1)`. The pid `eventually` stays real. | `assertArrivedAtItsBound(afterMs, DEADLINE_MS)` → "pending at `DEADLINE_MS − 1`" and "rejected at `DEADLINE_MS`" (one assert becomes two) | delete `this.#pendingWaits.add(pendingWait)` |
| a daemon that does not start within its start-up budget fails start-up at once | `startUpMs` 1000 → 200; the bound is against 200 | none | arm the start-up budget with `deadlineMs` |
| a body that overruns with no daemon wait pending is stopped at the deadline, and can start no daemon after it | `clock: manualClock()`. The body awaits a gate the test opens after `advanceBy(DEADLINE_MS)`, then tries `startDaemon`. The `sleep(100)` for an unhandled rejection stays. | the bound → "pending at `DEADLINE_MS − 1`", "rejected at `DEADLINE_MS`" | `#refuseIfClosed` returns without throwing |
| a daemon wedged in its shutdown neither delays the deadline nor survives it | `sigkillGraceMs: 500`; the case timeout and the death `eventually` lose their `5000 +` terms (`+ 500`) | none | delete the SIGKILL timer in `ForkedDaemon.stop` |
| a daemon wedged in its shutdown takes its browser's processes with it when it is killed | as above | none | `descendantsOf` returns only the first generation |

The last two are PP-1113 Requirement 4's SIGKILL-grace parts. Their
`DEADLINE_MS` part, and the browser-pid `eventually` that runs inside
the body, are unchanged.

### Success Criteria:

#### Automated Verification:

- [ ] Each converted case passes alone (`--filter`); the two manual-clock cases have a TAP `duration_ms` below 1000 ms
- [ ] The lane passes; `mise run check` exits 0
- [ ] `jj diff` changes no `DEADLINE_MS`, `CASE_TIMEOUT_MS` or fixture default, and no real-timing case

#### Manual Verification:

- [ ] Verification notes record each mutation red run, the changed assertions beside their replacements, and the before and after medians

---

## Phase 6: The declared daemon test

### Overview

The nested run stops paying the 5 s SIGKILL grace after its tests pass.
Its hung-command deadline stays real.

### Changes Required:

**File**: `L/__fixtures__/daemon-test-declaration/suite.js`. Add
`sigkillGraceMs: 500` to the config object passed to
`daemonTestsAgainst`. Nothing else changes.

**File**: `L/daemon-test-declaration.test.js`. No change; its `durationMs
≥ 2950` hung-command assertion and its pid checks stay.

- **Grace-part mutation:** delete the SIGKILL timer in
  `ForkedDaemon.stop`. The wedged daemon survives and the pid check
  fails.
- **Hung-part check (unchanged, real):** `deadlineMs: timeout` lets
  node's timeout win.

### Success Criteria:

#### Automated Verification:

- [ ] `mise run test:unit:design-automation --filter "runs under node --test"` passes
- [ ] The lane passes; `mise run check` exits 0

#### Manual Verification:

- [ ] Verification notes record the red run and the case's before and after median (about 8.5 s → about 3.5 s expected)

---

## Phase 7: `daemon.test.js`

### Overview

Replace fixed pauses and sleeps with waits on what they wait for, and
scale down one load. No production change.

### Changes Required:

**File**: `L/daemon.test.js`

- **`withTmpDir`:** replace the 300 ms pause with a `stopped(child)`
  helper that each forking case calls in its `finally`. The helper sends
  SIGTERM, awaits `once(child, 'exit')`, and asserts that
  `process.kill(child.pid, 0)` throws `ESRCH`. Red run: drop the
  `await` and the pid assertion fails at once.
- **"daemon-stop writes server-stopped.json and removes state files":**
  `sleep(2000)` → `eventually(() => existsSync(stoppedPath),
  CONTENTION_ALLOWANCE_MS)`, imported from
  `./__fixtures__/test-timing.js`. Mutation: delete `writeServerStopped`.
- **"idle timer shuts down daemon and writes server-stopped.json":**
  `sleep(1500)` → `eventually` as above. Mutation: delete
  `armIdleTimer()` at listen.
- **"Playwright's launch timeout is the acquisition budget left at the
  launch, plus one second":** load 1000 → 200, budget 2500 → 500,
  expected `[1000, 1300]`. Mutation: `timeout: budgetMs +
  LAUNCH_TIMEOUT_MARGIN_MS`, which gives 1500.

The file stays sequential (its `console.error` patching needs it).

### Success Criteria:

#### Automated Verification:

- [ ] `mise run test:unit:design-automation --filter "daemon-stop|idle timer|launch timeout"` passes
- [ ] The lane passes; `mise run check` exits 0

#### Manual Verification:

- [ ] Verification notes record each red run and `daemon.test.js`'s run-alone median before and after

---

## Phase 8: Measure after and prove stability

### Changes Required:

- Use the measurement procedure for the six suites and the lane. Keep
  the lane's TAP at `meta/measurements/<date>-PP-1113-final-lane-all.tap`.
- Run `mise run test:unit:design-automation` 20 times in a row. Record
  each result and duration.
- On the pull request's head, at least 2 CI `test-unit` jobs per OS must
  pass. A job that fails in another lane is recorded and replaced.

### Success Criteria:

#### Automated Verification:

- [ ] 20 consecutive local lane runs pass, each with at least 231 cases, at least the suite floor, and no skip
- [ ] `mise run` exits 0

#### Manual Verification:

- [ ] Verification notes record:
  - before and after per suite and per converted case;
  - the CI jobs;
  - the named real-timing set, each case with its real-clock assertion:
    - "a warm-up pays the slow first launch itself…": `launchMs ≥
      SLOW_FIRST_LAUNCH_MS − 50`;
    - "without a warm-up…": the deadline at `FOLLOWING_TEST_DEADLINE_MS`;
    - "a warm-up whose launch never returns…": the rejection between
      `deadlineMs − 50` and `+ allowance`;
    - "a command that ignores its timeout still stops the daemon at its
      own backstop…": `shutdown_began ≥ sentAt + 3000 − 50`;
    - "the backstop's answer is the one recorded…": the recorded answer
      is the backstop's, at the wall clock plus the default grace;
    - "a launch that outlasts its budget…": the sleep to `sentAt +
      budget + grace + 50`;
    - "a daemon stopped during a launch that never returns…":
      `afterMs < DEADLINE_MS`;
    - the declared test's hung command: `durationMs ≥ 2950`.

---

## Testing Strategy

### Unit Tests:

- `shutdownGracesFrom`: the defaults, shortening, the cap and invalid
  input.
- The supervision clock and grace: the deadline on the given clock, the
  real-timer default, the grace given, the default and cap, refusal of
  invalid values, and diagnoses on the real clock.

### Converted cases:

- Each has a red run under its named mutation.
- Each keeps its earlier-phase margins and its `assert` count.

### Real-timing set:

- Untouched.
- The diff check in Phases 4–7 covers both its cases and the shared
  fixtures.

## Performance Considerations

PP-1107's research puts the saving at roughly:

- about 12 s run alone in `daemon-lifetime`;
- about 5 s in `daemon-browser-acquisition`;
- about 11 s in `supervised-daemon`;
- about 6 s in `supervised-daemon-phases`;
- about 5 s in `daemon-test-declaration`;
- about 6 s in `daemon`.

The lane's wall time is set by `browser-warm-up-slow-first-launch`
(real), so it is not expected to fall.

## Migration Notes

None. Every new value has today's default, and production daemons never
see the new variables.

## Assumptions

- PP-1107's split files and fixtures merge as they stand in
  `opt-design-automation`. Phase 1 re-checks this.
- Recording the effective graces in the state files is acceptable
  (pass-back Q3).

## Verification notes

(Filled in during implementation.)

### Classification

### Baseline

### Red runs

### After

## References

- Work item: `meta/work/PP-1113-replace-the-controllable-real-waits-in-the-design.md`
- Research: `meta/research/codebase/2026-12-29-PP-1113-daemon-durations-and-injection-seams.md`
- PP-1107 plan and research (in `opt-design-automation` until merged)
- `L/daemon.test.js:617-659`: the `budgetFrom` test pattern
