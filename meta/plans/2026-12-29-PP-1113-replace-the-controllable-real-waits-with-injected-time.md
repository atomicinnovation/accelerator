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
last_updated: "2026-12-30T00:10:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Replace the Controllable Real Waits in the Design-Automation Unit Suites with Injected Time Implementation Plan

## Overview

Today the daemon and its test supervisor hard-code several durations.
After this plan:

- the daemon reads two grace durations from its environment;
- the supervisor takes a SIGKILL grace and a timer clock as options.

Each new value defaults to today's and is capped there, so production
behaviour does not change. PP-1113's controllable cases then move to
injected time, test-first, one suite group per phase. A named set of
real-timing cases keeps its real durations.

**This plan targets PP-1107's post-split layout.** That layout lives in
the `opt-design-automation` workspace, change `pvvwzkqrmpqx`, and is not
yet merged. Implementation starts only once PP-1107 is on `main`
(Phase 1). Line numbers below come from that layout and will move; case
names are the stable referents.

Paths: `P` = `skills/design/inventory-design/scripts/playwright`, `L` =
`P/lib`.

## Current State Analysis

The findings below come from
`meta/research/codebase/2026-12-29-PP-1113-daemon-durations-and-injection-seams.md`.

- **The daemon hard-codes two durations.**
  - The forced exit after shutdown is a bare `3000`
    (`L/daemon.js:226`). It is armed after `await browser?.close()`.
  - The backstop's `WALL_CLOCK_GRACE_MS = 2000` (`:37`, armed at
    `:320`) is copied by hand into `L/__fixtures__/forked-daemon.js:16`.
- **The daemon can only be configured through its environment.**
  `startDaemon({ stateDir })` takes no durations. `budgetFrom`
  (`:105-117`) validates and clamps env budgets; its tests are at
  `L/daemon.test.js:617-659`.
- **The supervisor hard-codes `SIGKILL_GRACE_MS = 5000`**
  (`P/supervised-daemon.js:15`).
  - It is armed by a raw `setTimeout` in `ForkedDaemon.stop` (`:168`),
    after `#settle` has cleared the supervision's timers.
  - Every other timer goes through `#after`/`#every`/`#clear`
    (`:285-304`), and `#clear` calls both `clearTimeout` and
    `clearInterval`.
  - The only clock reading, `Date.now()` in `#diagnose` (`:349`), is
    compared with the daemon's real stamps.
- **Two existing guards constrain the new variables.**
  - Every `ACCELERATOR_PLAYWRIGHT_*` variable in `daemon.js` must be in
    `PROTOCOL.md`'s Environment Variables table
    (`L/daemon.test.js:364-369`).
  - The launcher forwards only `IDLE`, `WALL_CLOCK` and
    `BROWSER_ACQUISITION` (`cli/design-adapters/src/process.rs:56-63`).
- **Three of Requirement 3's cases cannot be cut without shortening a
  margin.** For each, the only cut shortens an acquisition budget that
  alone guards an earlier phase, and PP-1113 treats that budget as a
  margin. Under PP-1113's Requirement 3 rule they are re-classified
  margin-bound (Phase 1).

## Desired End State

**The daemon's graces:**

- `ACCELERATOR_PLAYWRIGHT_FORCED_EXIT_GRACE_MS` (default and ceiling
  3000) and `ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_GRACE_MS` (default and
  ceiling 2000) are read through `budgetFrom`.
- Both are documented in `PROTOCOL.md` as test seams. They sit outside
  the v1 Stability Commitment and are not forwarded by the launcher.
- Ordering tests inside the daemon show that each grace is the one
  actually armed.

**The supervisor's options:**

- `superviseDaemons` accepts `sigkillGraceMs`, with default and ceiling
  5000. Any value that is not a positive integer throws synchronously,
  before a fork.
- It also accepts `clock`, which defaults to the global timers.
- Both reach `ForkedDaemon`.

**The cases:**

- 18 cases are converted, along with `daemon.test.js`'s pause and four
  Requirement 4 items. Each has a recorded red run under a named
  mutation.
- Three cases are re-classified margin-bound.
- The named real-timing set and every shared fixture default are
  unchanged.
- The lane runs at least 231 cases across at least the suite floor, and
  skips none.

**The record:** the verification notes carry the before and after
measurements, the CI runs and the 20 local runs.

Verify with `mise run test:unit:design-automation`, the per-suite timings
in "Verification notes", and `mise run`.

### Key Discoveries:

- `budgetFrom` with `ceilingMs` equal to `defaultMs` already expresses
  "may only shorten" (`L/daemon.js:105-117`).
- `daemon-test-declaration.js` spreads its config into
  `superviseDaemons` before it sets `deadlineMs`
  (`P/daemon-test-declaration.js:16-24`).
- `forkedDaemon`'s per-case `extraEnv` wins over its defaults
  (`L/__fixtures__/forked-daemon.js:105-123`), and
  `supervisionAgainstTheFakeBrowser` spreads per-case options last
  (`L/__fixtures__/supervised-daemons.js:18-27`).
- The fake browser is spawned `detached`, so it leads its own process
  group. `#killWithItsBrowser` kills that group whole
  (`P/supervised-daemon.js:172-178`).
- `events.once` sees only events that have not yet fired.
  `L/daemon.test.js`'s `forkDaemon` must therefore capture the exit at
  fork time, as `withDaemon` does.

### Invariants this plan keeps

- **An injected grace only shortens.** Each new grace's ceiling is its
  default.
- **The forced-exit grace stays below the SIGKILL grace** wherever a
  daemon can reach its forced exit (3000 < 5000 in production). Where a
  case shortens only the SIGKILL grace, the verification notes record
  why no daemon in it can reach the forced exit. A daemon whose close
  never settles never arms it. A daemon whose requests the supervisor
  destroys (its client uses `agent: false`) leaves through
  `server.close`.
- **Timing gaps keep their slack.**
  - A fake delay that a signal must interrupt is at least 1000 ms.
  - A forced exit that must outlast a fake delay is that delay + 700 ms.
  - Both timers run in the daemon process.
- **A manual-clock supervision never fires its kill grace.** So
  manual-clock cases fork only daemons that die on SIGTERM. A red run
  that leaks a fork reaps it in `t.after(() => killSurvivors(pids))`,
  which node:test runs even after a timeout. The pids are taken from
  `handOffIdentity`'s second argument.
- **The time-of-day reading is never faked.** The clock interface has
  no `now`.

## What We're NOT Doing

- Changing a production default, the launcher's `DAEMON_ENV_ALLOWLIST`,
  or the state files' fields.
- Shortening any of these:
  - `DEADLINE_MS`;
  - an idle budget;
  - `CONTENTION_ALLOWANCE_MS` or `DIAGNOSIS_ALLOWANCE_MS`;
  - an acquisition budget that alone guards an earlier phase.
- Touching the named real-timing set (PP-1113 Requirement 5) or any
  shared fixture default, including the definition of
  `WALL_CLOCK_GRACE_MS` in `forked-daemon.js`. Having the real-timing
  cases read the daemon's default from one place is a follow-up,
  recorded in the verification notes.
- Making `START_UP_POLL_MS` injectable.
- The integration lane, the lane's concurrency and the suite layout.

## Implementation Approach

**Order of work:**

- Production seams come first, each red then green, behind its
  defaults: the daemon in Phase 2, the supervisor in Phase 3.
- Then one phase per suite group (Phases 4–7). For each converted case:
  1. Record its before figures (Phase 1).
  2. Change only its injected values or its wait. Each changed duration
     becomes a named constant in the case, and the values it depends on
     are derived from it. For example:
     `const slowLaunchMs = 1000; const forcedExitOutlastingTheLaunchMs = slowLaunchMs + 700;`
  3. Run it green.
  4. Apply the named mutation to production code and see the case fail.
     Record the run and how it failed: an assertion, or a timeout plus
     manual clean-up.
  5. Revert the mutation.
- Each phase ends with the lane green and `mise run check` clean. Every
  phase is its own revertible change. Phases 4–7 depend only on
  Phases 2–3.

**Red runs:** a new export is added first as a stub that returns a wrong
value. Each test then fails on its own assertion, rather than the whole
ESM file failing to link.

**Assert counts:** recorded by hand per case, before and after. The
count includes the `assert*` helpers (`assertBetween`,
`assertArrivedAtItsBound`), and each changed assertion is listed beside
its replacement.

**Measurement procedure** (PP-1107's):

- Run on one Mac, with node from `mise`.
- Start only when the one-minute load average is below 16, and record
  the load.
- First check that no `ACCELERATOR_PLAYWRIGHT_*_GRACE_MS` is set in the
  environment: `env | grep _GRACE_MS` prints nothing.
- Run each suite alone three times, from `P`:
  `node --test --test-reporter=tap lib/<suite>.test.js`. Record the
  median wall time and each case's median TAP `duration_ms`.
- Run the lane with `mise run test:unit:design-automation`.

## Phase 1: Rebase, re-check and baseline

### Overview

Rebase onto the `main` that contains PP-1107, confirm the case lists
still hold, and measure.

### Changes Required:

#### 1. Rebase and re-check

- Rebase onto `main@origin` once PP-1107 has merged. The PP-1107
  reference in the work item's frontmatter then resolves.
- Compare PP-1113's Requirements 3–5 with PP-1107's merged
  classification and verification notes. Record any difference. Remove
  or re-examine any case that PP-1107 converted or re-classified.
- Confirm that PP-1080 has changed no duration, deadline, bound or
  supervisor timing since 2026-12-29. Record any difference.

#### 2. Re-classification under the acquisition-budget margin

Record these three cases as margin-bound in "Verification notes →
Classification":

- **"a page setup that wedges is answered by the acquisition budget,
  and the wall clock, started once the page is ready, never fires"**:
  its 4000 ms budget alone guards import and launch on the way to page
  setup.
- **"a wedged page setup is answered as timed out in page setup, its
  browser closed, and the next command launches afresh"**: the shared
  `budget = 1000` alone guards import and launch.
- **"a command whose browser acquisition timed out reports no cold
  start"**: its 500 ms budget alone guards the load before the launch.
  Below that budget the timeout fires in loading, and the case passes by
  another path.

#### 3. Baseline

Apply the measurement procedure to six suites: `daemon-lifetime`,
`daemon-browser-acquisition`, `supervised-daemon`,
`supervised-daemon-phases`, `daemon-test-declaration` and `daemon`.

- Keep the lane's TAP at
  `meta/measurements/<date>-PP-1113-baseline-lane-all.tap`.
- Record each converted case's median `duration_ms` and assert count.

### Success Criteria:

#### Automated Verification:

- [ ] `accelerator corpus frontmatter validate --file meta/work/PP-1113-replace-the-controllable-real-waits-in-the-design.md` exits 0
- [ ] `mise run test:unit:design-automation` passes with at least 231 cases

#### Manual Verification:

- [ ] The verification notes record the re-check, the three re-classifications and the baseline, each with its commit

---

## Phase 2: The daemon's graces from its environment

### Overview

The daemon reads two graces from its environment, capped at their
defaults. In-daemon ordering tests prove each is armed, and both are
documented.

### Changes Required:

#### 1. Failing tests first

**`L/daemon.test.js`**: add these beside the `budgetFrom` tests. First
add a stub export, `daemonGracesFrom = () => ({})`.

```js
function gracesReading(env) {
  const warnings = [];
  const graces = daemonGracesFrom(env, message => warnings.push(message));
  return { graces, warnings };
}

const DEFAULT_GRACES = { forcedExitGraceMs: 3000, wallClockGraceMs: 2000 };

test("a daemon's graces are three seconds to exit and two past its wall clock unless shortened", () => {
  assert.deepEqual(gracesReading({}), { graces: DEFAULT_GRACES, warnings: [] });
});

test("a daemon's graces can be shortened", () => {
  assert.deepEqual(
    gracesReading({
      ACCELERATOR_PLAYWRIGHT_FORCED_EXIT_GRACE_MS: '300',
      ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_GRACE_MS: '200',
    }).graces,
    { forcedExitGraceMs: 300, wallClockGraceMs: 200 }
  );
});

test("a daemon's graces cannot be lengthened past their defaults", () => {
  assert.deepEqual(
    gracesReading({
      ACCELERATOR_PLAYWRIGHT_FORCED_EXIT_GRACE_MS: '3001',
      ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_GRACE_MS: '2001',
    }),
    {
      graces: DEFAULT_GRACES,
      warnings: [
        'inventory-design: ACCELERATOR_PLAYWRIGHT_FORCED_EXIT_GRACE_MS=3001 exceeds ceiling; clamped to 3000ms',
        'inventory-design: ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_GRACE_MS=2001 exceeds ceiling; clamped to 2000ms',
      ],
    }
  );
});

test("a daemon's grace that is not a positive whole number falls back to its default, with a warning", () => {
  for (const [name, defaultMs] of [
    ['ACCELERATOR_PLAYWRIGHT_FORCED_EXIT_GRACE_MS', 3000],
    ['ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_GRACE_MS', 2000],
  ]) {
    for (const raw of ['0', '-5', 'abc', '1.5']) {
      assert.deepEqual(
        gracesReading({ [name]: raw }),
        {
          graces: DEFAULT_GRACES,
          warnings: [`inventory-design: ${name}=${raw} is not a positive integer; using ${defaultMs}ms`],
        },
        `${name}=${JSON.stringify(raw)}`
      );
    }
  }
});
```

**`L/daemon-lifetime.test.js`**: add two ordering tests to "the
daemon's lifetime". Both fail while the daemon still arms its defaults.

- **"a daemon stopped mid-launch exits at its forced-exit grace, before
  the launch arrives"**
  - Run `withDaemon` with `FAKE_PLAYWRIGHT_LAUNCH_MS: '3000'`,
    `FAKE_PLAYWRIGHT_SLOW_LAUNCHES: '1'` and
    `ACCELERATOR_PLAYWRIGHT_FORCED_EXIT_GRACE_MS: '300'`.
  - Send a cold command. Wait until `browser_launch_began_at_ms` is
    stamped, then send SIGTERM. Await `exited(CONTENTION_ALLOWANCE_MS)`.
  - Assert `daemon.browserEvents('close') === 0`.
  - Why it fails today: under the default, the launch's sleep and the
    forced exit are both 3000 ms timers in one process, and the sleep is
    armed first. Node fires same-duration timers in the order they were
    armed, and runs microtasks between callbacks. So the abandoned
    launch always arrives, and is closed, before the exit. The 2700 ms
    gap is the green run's margin.
- **"a backstop fires at its wall-clock grace"**
  - Set `ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_MS: '100'` and
    `ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_GRACE_MS: '200'`.
  - Send a warm `evaluation(1500)`.
  - Assert the answer is `wall-clock-exceeded`.
  - Why it fails today: with the default 2000 ms grace, the evaluation
    answers `done` at 1500 ms, before the backstop's 2100 ms.

These add two cases to the lane; no floor falls.

#### 2. Production (`L/daemon.js`)

- **Constants and resolver.**
  - Replace `WALL_CLOCK_GRACE_MS` with `WALL_CLOCK_GRACE_DEFAULT_MS =
    2000`.
  - Move the existing rationale comment onto it, trimmed to the point
    that still holds: the grace sits outside the budget ceiling.
  - Add `FORCED_EXIT_GRACE_DEFAULT_MS = 3000` and the export below.

```js
export function daemonGracesFrom(env, warn) {
  const shortenableFrom = (name, defaultMs) =>
    budgetFrom(env[name], { defaultMs, ceilingMs: defaultMs, name, warn });
  return {
    forcedExitGraceMs: shortenableFrom('ACCELERATOR_PLAYWRIGHT_FORCED_EXIT_GRACE_MS', FORCED_EXIT_GRACE_DEFAULT_MS),
    wallClockGraceMs: shortenableFrom('ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_GRACE_MS', WALL_CLOCK_GRACE_DEFAULT_MS),
  };
}
```

- **In `startDaemon`**, beside `browserAcquisitionMs`, add
  `const { forcedExitGraceMs, wallClockGraceMs } = daemonGracesFrom(process.env, warn);`.
  - `shutdown`'s forced exit becomes
    `setTimeout(…, forcedExitGraceMs).unref()`.
  - `armWallClock` arms `WALL_CLOCK_MS + wallClockGraceMs`.
- **The state files are unchanged.**

#### 3. Protocol (`skills/design/inventory-design/PROTOCOL.md`)

- **New rows.** Add a "Test seams" paragraph after the Environment
  Variables table, with two rows. Their "Set by" value is `tests`. The
  Meaning says each variable:
  - can only shorten its default;
  - is not forwarded by `accelerator design executor`;
  - is outside the Stability Commitment.

  The exact shape is pass-back Q4. Until these rows exist, the existing
  check at `L/daemon.test.js:364-369` fails.
- **Existing prose.** In the wall-clock row and the Daemon Lifetime
  prose, "2000 ms" and "3000 ms" stay as they are, because they are the
  defaults. Add "(the default)" after each.
- **No CHANGELOG entry.** Nothing a caller can set or see changes, and
  production daemons never receive the variables (pass-back Q4).

### Success Criteria:

#### Automated Verification:

- [ ] The four resolver tests and two ordering tests fail on their own assertions before the production change, and pass after: `mise run test:unit:design-automation --filter "grace"`
- [ ] The lane passes: `mise run test:unit:design-automation`
- [ ] The integration lane passes: `mise run test:integration:design-automation`
- [ ] `mise run check` exits 0

#### Manual Verification:

- [ ] The verification notes record the six red runs
- [ ] `jj diff` changes no caller outside the unit suites, and does not change `cli/design-adapters/src/process.rs`

---

## Phase 3: The supervisor's SIGKILL grace and clock

### Overview

The supervisor takes `sigkillGraceMs` and `clock` per supervision. It
arms every timer on that clock, the kill grace included.

### Changes Required:

#### 1. Test clocks, test-first (`L/__fixtures__/supervision-clocks.js` and `L/supervision-clocks.test.js`, new)

**The clock contract:**

- A clock provides `setTimeout(fn, ms)`, `clearTimeout(handle)`,
  `setInterval(fn, ms)` and `clearInterval(handle)`.
- No function relies on `this`.
- Each clear accepts any handle the clock returned, of either kind, and
  does nothing for a handle it does not know.

**The two clocks:**

- `recordingClock()` delegates to the global timers. It records every
  delay armed, and every handle cleared or fired.
- `manualClock()` keeps a list of timers.
  - `advanceBy(ms)` fires every timer due up to the target, in deadline
    order. Ties fire in the order they were armed.
  - A timer armed during an advance fires in the same call if it falls
    due within the target. Intervals re-arm.
  - `letPendingCallbacksRun()` awaits `setImmediate`.

**Their tests, written first.** Each name starts with "a manual clock"
or "a recording clock", so `--filter "manual clock|recording clock"`
selects exactly these:

- A timer due at t fires on `advanceBy(t)` and not on `advanceBy(t − 1)`.
- An interval fires repeatedly.
- A cleared timer never fires.
- Clearing an interval with `clearTimeout` stops it.
- Timers fire in deadline order.
- A timer armed by a callback during an advance fires within it.
- The recording clock records each delay and still fires the timer.

#### 2. Failing tests first (`L/supervised-daemon.test.js`, new describe "a supervision's timing", `{ concurrency: true }`)

- **"a supervision arms its deadline on the clock it is given"**
  - Use a `manualClock`, a body that never ends, and `deadlineMs:
    DEADLINE_MS`.
  - After `advanceBy(DEADLINE_MS − 1)` and `letPendingCallbacksRun()`,
    the supervision is pending.
  - After `advanceBy(1)`, it rejects with `DaemonDeadlinePassed`.
- **"a supervision polls for its daemon's start-up on its clock, and
  clears what it armed"**
  - Use a `recordingClock`, a daemon started against the fake browser,
    and a body that returns.
  - An interval of 25 ms is armed.
  - Once the supervision settles, every timer armed on the clock has
    been cleared or has fired. The exception is the kill grace, which is
    cleared when the daemon exits.
- **"a stopped daemon is killed after the SIGKILL grace it is given"**
  - As above, with `sigkillGraceMs: 700`.
  - The recorded delays include 700.
- **"a stopped daemon is killed five seconds after SIGTERM unless the
  grace is shortened"**
  - As above, with no `sigkillGraceMs`, and again with `sigkillGraceMs:
    9000`.
  - Both record 5000.
- **"a SIGKILL grace that is not a positive whole number is refused
  before any daemon starts"**
  - For each of `0`, `-1`, `1.5`, `'500'` and `NaN`,
    `assert.throws(() => superviseDaemons(…))` throws a `TypeError`
    whose message gives the value and its type (`got "500" (string)`).
  - The body is never called.
  - The throw is synchronous on purpose. It matches
    `daemonTestsAgainst`'s synchronous refusal of a bad timeout.
- **"a supervision given no clock arms its timers on the real ones"**
  - This is a characterisation test: it passes before the change.
  - Use `deadlineMs: 300` and a body that never ends. Assert
    `assertArrivedAtItsBound(afterMs, 300)`.
  - The mutation that must fail it: a default clock whose `setTimeout`
    never fires.

**Diagnosis stamp.** The stamp stays real by construction, because the
clock contract has no `now`. It is pinned in the existing case "an answer
that never arrives is named in its reply"
(`supervised-daemon-phases.test.js`), whose timing does not change.

- The case gains a `recordingClock()` and one assertion: the diagnosis's
  "…ms ago" lies between 0 and the real time elapsed since the command
  was sent.
- The mutation that must fail it: `now: 0` in `#diagnose`.
- This is an added assertion on a margin-bound case, recorded as such.

#### 3. Production (`P/supervised-daemon.js`)

- `DaemonSupervision` gains two options:
  - `sigkillGraceMs = SIGKILL_GRACE_MS`, refused if invalid and capped
    at the default, in the constructor, by the function below;
  - `clock = { setTimeout, clearTimeout, setInterval, clearInterval }`,
    built from the globals.

```js
function sigkillGraceWithinItsDefault(requestedMs) {
  if (!Number.isInteger(requestedMs) || requestedMs <= 0) {
    throw new TypeError(
      `a SIGKILL grace must be a positive whole number of milliseconds, got ${JSON.stringify(requestedMs)} (${typeof requestedMs})`
    );
  }
  return Math.min(requestedMs, SIGKILL_GRACE_MS);
}
```

- `#after`, `#every` and `#clear` call `this.#options.clock.…`.
- `tasks/test/unit.py`'s `_EXPECTED_DESIGN_AUTOMATION_SUITES` rises
  21 → 22 for `supervision-clocks.test.js`, once the floor test
  (`test_the_unit_design_automation_suite_floor_counts_every_suite_in_the_tree`)
  has gone red. The case floor stays at 231, as PP-1107's user decision
  set it, and is not lowered.
- `ForkedDaemon` is built with
  `{ stateDir, env, handOffIdentity, clock, sigkillGraceMs }`.
  - `stop()` arms
    `clock.setTimeout(() => this.#killWithItsBrowser(), sigkillGraceMs)`.
  - `exited` clears that timer with `clock.clearTimeout`.
- `clock` and `sigkillGraceMs` are test seams.
  - `daemonTestsAgainst`'s config spread lets a declared test pass
    them; Phase 6 uses this for `sigkillGraceMs`.
  - No production caller passes either.

### Success Criteria:

#### Automated Verification:

- [ ] The clock fixture's tests fail first and then pass: `mise run test:unit:design-automation --filter "manual clock|recording clock"`
- [ ] The suite-floor test goes red at the new file and passes once the floor is 22: `mise run test:unit:tasks --filter "suite_floor"`
- [ ] The supervisor tests fail before the production change and pass after; the characterisation test is pinned by its mutation instead: `mise run test:unit:design-automation --filter "a supervision's timing"`
- [ ] The lane and the integration lane pass
- [ ] No suite uses `mock.timers`: `grep -rn "mock.timers" skills/design/inventory-design/scripts/playwright` prints nothing
- [ ] `mise run check` exits 0

#### Manual Verification:

- [ ] The verification notes record each red run and the characterisation test's mutation run
- [ ] No caller outside the unit suites passes `clock` or `sigkillGraceMs`

---

## Phase 4: The forked-daemon suites

### Overview

This phase converts `daemon-lifetime.test.js` and
`daemon-browser-acquisition.test.js`.

- `daemon-latest-request-record.test.js` is untouched: its one slow case
  is in the real-timing set.
- Every value is passed per case, through `withDaemon`'s `env` or
  `idleMs`.
- No default in `forked-daemon.js` changes, and neither does its
  definition of `WALL_CLOCK_GRACE_MS`.

### Changes Required:

**File**: `L/daemon-lifetime.test.js` (idle budgets unchanged)

| Case | Change | Ordering the mutation relies on, and slack | Mutation that must fail it |
|---|---|---|---|
| a signal stop records the request it interrupted | `ACCELERATOR_PLAYWRIGHT_FORCED_EXIT_GRACE_MS: '300'` | none; the stop record is written before the forced exit | `writeServerStopped` records `requests_in_flight: 0` |
| an answered command is the daemon's last activity | `evaluation(3000)` → `evaluation(500)`, with the bound derived from that constant | last activity ≥ send + 500 − 50; 450 ms against a stamp taken at acceptance | `recordActivity()` moved from request end to acceptance |
| a cold start that outlasts the idle budget is answered | `FAKE_PLAYWRIGHT_LAUNCH_MS` 8000 → 4500 (idle 4000) | the idle timer fires 500 ms before the launch ends | `disarmIdleTimer()` on acceptance deleted |
| a command that outlasts the idle budget is answered | `evaluation(8000)` → `evaluation(4500)` (idle 4000) | 500 ms, as above | as above |
| idle time counts from the last response | `evaluation(4000)` → `evaluation(2500)` (idle 2000) | 500 ms | as above |
| a late request is served and restarts the idle period | `evaluation(6000)` → `evaluation(3500)`; the 500 ms lateness and idle 3000 are kept | 1000 ms | `recordActivity()` at request end deleted |
| an overlapping request does not end the idle period early, and both ending lets the daemon go idle | `evaluation(5000)` → `evaluation(3500)` (idle 2000) | about 1500 ms, less the overlapping command's round trip | the `requestsInFlight === 0` check deleted |

**File**: `L/daemon-browser-acquisition.test.js` (`budget = 1000` unchanged)

| Case | Change | Ordering and slack | Mutation |
|---|---|---|---|
| a fast cold start's budget, once its time has passed, neither closes the browser nor touches a later warm command | `sleep(budget + 500)` → read the cold request's `received_at_ms` from `daemon.requestPhases()`, then sleep until `received_at_ms + budget + 200` | the expiry runs at least 200 ms before the warm command, measured from the daemon's own stamp | the expiry closes the launched browser and its `clearTimeout` is removed |
| an abandoned launch that arrives late neither replaces nor closes the next command's browser, nor touches its record | `FAKE_PLAYWRIGHT_LAUNCH_MS` 3000 → 2500, `FAKE_PLAYWRIGHT_SLOW_LAUNCHES: '1'` | the late browser arrives about 1500 ms after the budget | `closeQuietly(browser)` instead of `closeQuietly(launched)` |
| a load of playwright-core that outlasts its budget is answered as timed out in launch, and its attempt never launches Chromium | `FAKE_PLAYWRIGHT_IMPORT_MS` 2500 → 1500 | 500 ms past the budget | `if (abandoned) return UNSETTLED` deleted |
| a cold command that ignores its timeout is stopped by a backstop started once its page is ready | launch 1500 → 1000; wall clock → 100; inject `const wallClockGraceMs = 200` as `ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_GRACE_MS`; the bound uses that constant, not the fixture copy | the backstop fires 300 ms after page-ready, against a mutation that arms it at receipt (1000 ms earlier) | the wall clock is armed at receipt instead of at page-ready |
| a daemon stopped during a slow launch closes the browser when it arrives, and exits | `const slowLaunchMs = 1000`; forced-exit grace `slowLaunchMs + 700`; also assert that the request record has no `page_ready_at_ms` (abandoned path only) | SIGTERM lands within 1000 ms of launch-begin; the forced exit comes 700 ms after the launch | `if (abandoned) closeQuietly(launched)` deleted |
| a daemon stopped while playwright-core loads launches no Chromium once the load ends | `const slowLoadMs = 1000`; forced-exit grace `slowLoadMs + 700` | as above | `if (abandoned) return UNSETTLED` deleted |

### Success Criteria:

#### Automated Verification:

- [ ] Each converted case passes alone (`mise run test:unit:design-automation --filter "<case name>"`), and the lane passes
- [ ] `jj diff` touches no real-timing case, no fixture default, `budget`, `idleMs` or `CONTENTION_ALLOWANCE_MS`, and leaves the definition of `WALL_CLOCK_GRACE_MS` in `forked-daemon.js` unchanged
- [ ] `mise run check` exits 0

#### Manual Verification:

- [ ] For each case, the verification notes record:
  - its mutation red run and how it failed;
  - its assert count before and after;
  - its median `duration_ms` before and after (suite run alone, three runs each), with after strictly below before

---

## Phase 5: The supervised-daemon suites

### Overview

This phase converts the cases listed below in
`supervised-daemon-phases.test.js` and `supervised-daemon.test.js`, two
of them on a `manualClock`. `DEADLINE_MS`, `CASE_TIMEOUT_MS` and
`supervisionAgainstTheFakeBrowser`'s defaults are unchanged.

### Changes Required:

| Case | Change | Assertion changed (listed in the notes) | Mutation |
|---|---|---|---|
| a daemon that never starts up is named in start-up at the deadline | `clock: manualClock()`. Once the fork is seen: `advanceBy(DEADLINE_MS − 1)`, `letPendingCallbacksRun()`, assert still pending, then `advanceBy(1)`. The child dies on SIGTERM, and the pid `eventually` stays real | `assertArrivedAtItsBound(afterMs, DEADLINE_MS)` → "pending at `DEADLINE_MS − 1`" and "rejected at `DEADLINE_MS`" (one assertion becomes two) | delete `this.#pendingWaits.add(pendingWait)` |
| a daemon that does not start within its start-up budget fails start-up at once | `startUpMs` 1000 → 200; the bound is against 200 | none | arm the start-up budget with `deadlineMs` |
| a body that overruns with no daemon wait pending is stopped at the deadline, and can start no daemon after it | `clock: manualClock()`. The body awaits a gate the test opens after `advanceBy(DEADLINE_MS)`, then tries `startDaemon`. The 100 ms sleep for an unhandled rejection to surface stays. `handOffIdentity` records each forked pid, and `t.after` reaps them | the bound → "pending at `DEADLINE_MS − 1`" and "rejected at `DEADLINE_MS`" | `#refuseIfClosed` returns without throwing. Expect a timeout: on a manual clock the leaked fork never finishes starting up. `t.after` reaps it |
| a daemon wedged in its shutdown neither delays the deadline nor survives it | `sigkillGraceMs: 500`. The case timeout and the death `eventually` replace their `5000 +` terms with `500 +`. Its close never settles, so the forced exit is never reached and the grace order cannot invert | none | delete the SIGKILL timer in `ForkedDaemon.stop` |
| a daemon wedged in its shutdown takes its browser's processes with it when it is killed | as above | none | `#killWithItsBrowser` kills only the daemon (descendants loop removed); the browser group and its helper survive |

These are the Requirement 3 cases plus the two Requirement 4
SIGKILL-grace parts. The `DEADLINE_MS` part of the two wedged-shutdown
cases, and the browser-pid `eventually` inside the body, are unchanged.

### Success Criteria:

#### Automated Verification:

- [ ] Each converted case passes alone (`--filter`), and the two manual-clock cases have a TAP `duration_ms` below 1000 ms
- [ ] The lane passes; `mise run check` exits 0
- [ ] `jj diff` changes no `DEADLINE_MS`, `CASE_TIMEOUT_MS`, fixture default or real-timing case

#### Manual Verification:

- [ ] The verification notes record:
  - each mutation red run and how it failed;
  - the changed assertions beside their replacements;
  - the assert counts;
  - the before and after medians

---

## Phase 6: The declared daemon test

### Overview

The nested run stops paying the 5 s SIGKILL grace after its tests
pass. Its hung-command deadline stays real.

### Changes Required:

**File**: `L/__fixtures__/daemon-test-declaration/suite.js`

- Add `sigkillGraceMs: 1000` to the config it passes to
  `daemonTestsAgainst`. That is the only change, and it is the one the
  work item's exception for `suite.js` allows.
- The verification notes record why the grace order cannot invert for
  the nested daemons. The wedged-close daemon never arms its forced
  exit. The hung-command and cold daemons leave through `server.close`
  once the supervisor destroys their requests (`agent: false`). Each
  nested daemon's exit is checked during implementation, and the
  result recorded.

**File**: `L/daemon-test-declaration.test.js`

- `runDeclaredSuite` gains an `execFile` `timeout` below the case's
  timeout. A hung nested run is then killed and the case's `finally` is
  reached. The case reads the pid log there and `killSurvivors` reaps
  the daemons.

**Mutations:**

- **Grace part:** delete the SIGKILL timer in `ForkedDaemon.stop`. The
  wedged daemon keeps the nested file alive and the case times out.
  Record the timeout and confirm that `killSurvivors` reaped the daemon.
- **Hung part (unchanged, real):** set `deadlineMs: timeout`, so node's
  own timeout wins.

### Success Criteria:

#### Automated Verification:

- [ ] `mise run test:unit:design-automation --filter "runs under node --test"` passes
- [ ] The lane passes; `mise run check` exits 0

#### Manual Verification:

- [ ] The verification notes record:
  - the red run;
  - the case's median before and after (about 8.5 s → about 4.5 s expected);
  - that no daemon survives the red run

---

## Phase 7: `daemon.test.js`

### Overview

Replace each fixed pause or sleep with a wait on the thing it waits for,
and scale down one load. No production code changes.

### Changes Required:

**File**: `L/daemon.test.js`

- **`withTmpDir` owns its forks.**
  - `withTmpDir(async ({ dir, forkDaemon }) => …)` passes the directory
    and a `forkDaemon` bound to it. It registers each child together with
    an `exited` promise captured at fork time. It resolves to the body's
    value once teardown has passed (`recordedLaunchOptions` returns
    through it).
  - Teardown runs once the body's outcome is known. For each child that
    has not exited, it sends SIGTERM and awaits `exited`. It then asserts
    that `process.kill(pid, 0)` throws `ESRCH`, and finally calls
    `rmSync`.
  - A failing body's error is rethrown first, so a teardown failure
    never masks it.
  - The 300 ms pause goes. Cases that already await exit, or send
    SIGKILL, keep doing so, and the teardown then finds those children
    already exited.
  - Red run: drop the await in teardown. The `ESRCH` assertion then
    fails immediately after SIGTERM.
- **"daemon-stop writes server-stopped.json and removes state files"**
  - `sleep(2000)` → `eventually(() => existsSync(stoppedPath),
    CONTENTION_ALLOWANCE_MS)`, imported from
    `./__fixtures__/test-timing.js`.
  - Mutation: delete `writeServerStopped`.
- **"idle timer shuts down daemon and writes server-stopped.json"**
  - `sleep(1500)` → `eventually`, as above.
  - Mutation: delete `armIdleTimer()` at listen.
  - Raise its case timeout from 5000 to `2 * CONTENTION_ALLOWANCE_MS +
    1000`. That covers start-up, the `eventually` and the new teardown,
    so the red run fails with the `eventually` message and not a timeout.
- **"Playwright's launch timeout is the acquisition budget left at the
  launch, plus one second"**
  - Load 1000 → 200. The budget stays at 2500, which keeps its slack
    over the load.
  - The expected range becomes `[1000, 3300]`.
  - Mutation: `timeout: budgetMs + LAUNCH_TIMEOUT_MARGIN_MS`, which
    gives 3500.

The file stays sequential, because it patches `console.error`.

### Success Criteria:

#### Automated Verification:

- [ ] `mise run test:unit:design-automation --filter "daemon-stop|idle timer|launch timeout"` passes
- [ ] The lane passes; `mise run check` exits 0

#### Manual Verification:

- [ ] The verification notes record each red run, and `daemon.test.js`'s run-alone median before and after

---

## Phase 8: Measure after and prove stability

### Changes Required:

- Apply the measurement procedure to the six suites and to the lane.
  Keep the TAP at `meta/measurements/<date>-PP-1113-final-lane-all.tap`.
- Run `mise run test:unit:design-automation` 20 times in a row.
- On the pull request's head, get at least 2 passing CI `test-unit` jobs
  per OS. A job that fails in another lane is recorded and replaced.

### Success Criteria:

#### Automated Verification:

- [ ] 20 consecutive local lane runs pass, each with at least 231 cases, at least the suite floor, and no skips
- [ ] `mise run` exits 0

#### Manual Verification:

- [ ] The verification notes record:
  - the before and after figures, per suite and per converted case;
  - the CI jobs;
  - the follow-up for the fixture's copy of the wall-clock grace;
  - the named real-timing set, each case with its real-clock assertion:

| Case | Real-clock assertion |
|---|---|
| "a warm-up pays the slow first launch itself…" | `launchMs ≥ SLOW_FIRST_LAUNCH_MS − 50` |
| "without a warm-up…" | the deadline at `FOLLOWING_TEST_DEADLINE_MS` |
| "a warm-up whose launch never returns…" | the rejection between `deadlineMs − 50` and `+ allowance` |
| "a command that ignores its timeout still stops the daemon at its own backstop…" | `shutdown_began ≥ sentAt + 3000 − 50` |
| "the backstop's answer is the one recorded…" | the recorded answer is the backstop's, at the wall clock plus the default grace |
| "a launch that outlasts its budget…" | the sleep to `sentAt + budget + grace + 50` |
| "a daemon stopped during a launch that never returns…" | `afterMs < DEADLINE_MS` |
| the declared test's hung command | `durationMs ≥ 2950` |

---

## Testing Strategy

### Unit Tests:

- **`daemonGracesFrom`**: the defaults, shortening, the cap, and invalid
  input for both variables.
- **The daemon's graces in place**: in-daemon ordering tests, one per
  grace.
- **The clock fixtures**: their own behaviour.
- **The supervisor:**
  - the deadline on the given clock;
  - the poll, and its clearing, on the clock;
  - the grace given, the default and the cap;
  - refusal of bad values;
  - a characterisation test of the real-timer default.
- **Diagnoses on the real clock**: an added assertion on an existing
  case.

### Converted cases:

- Each has a red run under a named mutation.
- Each keeps its earlier-phase margins and its assert count.
- The ordering each mutation relies on is stated, with its slack.

### Real-timing set:

- Untouched. The diff checks in Phases 4–7 cover its cases and the
  shared fixtures.

## Performance Considerations

Approximate savings per suite, run alone (from PP-1107's research and
the values above):

| Suite | Saving |
|---|---|
| `daemon-lifetime` | about 11 s |
| `daemon-browser-acquisition` | about 4 s |
| `supervised-daemon` | about 9 s |
| `supervised-daemon-phases` | about 6 s (the new diagnosis assertion adds no time) |
| `daemon-test-declaration` | about 4 s |
| `daemon` | about 6 s |

The lane's wall time is set by the real
`browser-warm-up-slow-first-launch` suite, so the lane is not expected to
get faster. The two new ordering tests add about 1.5 s to
`daemon-lifetime`.

## Migration Notes

None. Every new value defaults to today's, and production daemons never
see the new variables.

One exposure remains: a developer's shell or a CI job that sets a
`_GRACE_MS` variable would shorten that grace for every daemon a test
forks, including the real-timing set. The measurement procedure checks
for this.

## Assumptions

- PP-1107's split files and fixtures merge as they stand in
  `opt-design-automation`. Phase 1 re-checks this.

## Verification notes

(Filled in during implementation.)

### Classification

### Baseline

### Red runs

### After

### Follow-ups

## References

- Work item: `meta/work/PP-1113-replace-the-controllable-real-waits-in-the-design.md`
- Research: `meta/research/codebase/2026-12-29-PP-1113-daemon-durations-and-injection-seams.md`
- Review: `meta/reviews/plans/2026-12-29-PP-1113-replace-the-controllable-real-waits-with-injected-time-review-1.md`
- PP-1107 plan and research (in `opt-design-automation` until merged)
- `L/daemon.test.js:617-659`: the `budgetFrom` test pattern
