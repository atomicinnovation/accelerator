---
type: "plan"
id: "2026-12-29-PP-1113-replace-the-controllable-real-waits-with-injected-time"
title: "Replace the Controllable Real Waits in the Design-Automation Unit Suites with Injected Time Implementation Plan"
date: "2026-12-29T23:35:04+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "done"
work_item_id: "work-item:PP-1113"
parent: "work-item:PP-1113"
derived_from: ["codebase-research:2026-12-29-PP-1113-daemon-durations-and-injection-seams"]
tags: ["build-system", "design-automation", "tests", "node-test", "test-timing"]
revision: "afa9e0ffa50dc2ce3971ad7d8a155143c740f8c4"
repository: "accelerator"
last_updated: "2027-01-01T17:17:32+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Replace the Controllable Real Waits in the Design-Automation Unit Suites with Injected Time Implementation Plan

## Overview

Today the daemon and its test supervisor hard-code several durations.
After this plan:

- the daemon reads two grace durations from its environment;
- the supervisor takes a SIGKILL grace and a clock as options.

Each new value defaults to today's and is capped there, so production
behaviour does not change. PP-1113's controllable cases then move to
injected time, test-first, one suite group per phase. A named set of
real-timing cases keeps its real durations.

The supervisor's clock also cures a flake. On a starved runner a daemon
can take more than 6 s to start. Today that start-up spends the whole 6 s
deadline of a case that tests something else. Phase 4 stops those cases'
clock while a daemon starts.

Line numbers below are those of `main` at `afa9e0ff`. Case names are the
stable referents.

Paths: `P` = `skills/design/inventory-design/scripts/playwright`, `L` =
`P/lib`.

## Current State Analysis

The findings come from
`meta/research/codebase/2026-12-29-PP-1113-daemon-durations-and-injection-seams.md`,
checked again against `afa9e0ff` (see "Verification notes → Re-check").

- **The daemon hard-codes two durations.**
  - The forced exit after shutdown is a bare `3000` (`L/daemon.js:228`).
    It is armed after `await browser?.close()`.
  - The backstop's `WALL_CLOCK_GRACE_MS = 2000` (`:37`, armed at
    `:322`) is copied by hand into `L/__fixtures__/forked-daemon.js:21`.
    The forced exit is copied as `DAEMON_FORCED_EXIT_MS` into
    `L/__fixtures__/test-timing.js`.
- **The daemon can only be configured through its environment.**
  `startDaemon({ stateDir })` takes no durations. `budgetFrom`
  (`:105-117`) validates and clamps env budgets. Its tests start at
  `L/daemon.test.js:632`.
- **The supervisor hard-codes `SIGKILL_GRACE_MS = 5000`**
  (`P/supervised-daemon.js:17`).
  - It is armed by a raw `setTimeout` in `ForkedDaemon.stop` (`:176`),
    after `#settle` has cleared the supervision's timers.
  - Every other timer goes through `#after`/`#every`/`#clear`
    (`:303-322`), and `#clear` calls both `clearTimeout` and
    `clearInterval`.
- **The supervisor reads two clocks.**
  - Its deadline is measured on `performance.now()`, at the start of
    `run` (`:286`) and in every `#checkDeadline` (`:346`). When the
    deadline's timer fires, `DaemonDeadline` works out the time left and
    re-arms if any is left. So replaceable timers alone cannot move the
    deadline: the clock must supply the monotonic reading too.
  - `Date.now()` (`:356`, `:397`, `:509`) is compared with the daemon's
    real stamps. It stays real.
- **Start-up is charged to a supervised case's deadline.** A cold start
  extends the deadline by what it spent. A start-up does not.
- **Two existing guards constrain the new variables.**
  - Every `ACCELERATOR_PLAYWRIGHT_*` variable in `daemon.js` must be in
    `PROTOCOL.md` (`L/daemon.test.js:379-385`).
  - The launcher forwards only `IDLE`, `WALL_CLOCK` and
    `BROWSER_ACQUISITION` (`cli/design-adapters/src/process.rs:56-63`).
- **The lane's wall time is now `supervised-daemon.test.js`'s.** It runs
  alone in 23.1 s and the lane in 23.2 s. Two of its top-level
  `describe`s each pay a 6 s deadline and a 5 s SIGKILL grace in turn.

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
- It also accepts `clock`, which defaults to the global timers and
  `performance.now()`.
- Both reach `ForkedDaemon`.

**The cases:**

- No supervised case fails because a daemon started slowly, unless
  start-up or the forced exit is what it tests.
- 16 of Requirement 3's cases and case parts are converted, along with
  `daemon.test.js`'s pause and the SIGKILL-grace parts of Requirement 4.
  Each has a recorded red run under a named mutation.
- Two cases were converted on `main` already. Five are margin-bound and
  keep their real waits.
- The named real-timing set and every shared fixture default are
  unchanged, but for the start-up of one case of the set (D1).
- The lane runs at least 291 cases across at least the suite floor, and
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
  (`P/daemon-test-declaration.js:24-32`).
- `forkedDaemon`'s per-case `extraEnv` wins over its defaults, and
  `supervisionAgainstTheFakeBrowser` spreads per-case options last.
- The fake browser is spawned `detached`, so it leads its own process
  group. `#killWithItsBrowser` kills that group whole
  (`P/supervised-daemon.js:180-186`).
- `events.once` sees only events that have not yet fired.
  `L/daemon.test.js`'s `forkDaemon` must therefore capture the exit at
  fork time, as `withDaemon` does.
- A start-up of 6.2 s, injected by handing the identity over late, fails
  42 of the 55 cases in the four supervised suites today. With a
  throwaway build of Phases 3 and 4, two still failed, and both are
  accounted for (see "Verification notes → The flake").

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
- **A window in which a signal must reach a daemon is not shortened.** A
  starved runner has held a daemon back for more than 5 s.
- **A forked daemon is always reaped.** A case that advances a clock by
  hand keeps the pids of what it forks and calls `killSurvivors(pids)`,
  in `t.after` where a red run can time out. In Phase 4's cases the clock
  runs on after every start-up, so the supervisor's own SIGKILL reaps.
- **The time-of-day reading is never faked.** The clock interface offers
  only the monotonic reading.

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
- Extending a production deadline by a start-up. The integration lane's
  daemon tests keep charging start-up to their deadline.
- Making `START_UP_POLL_MS` injectable.
- The integration lane, the lane's concurrency and the suite layout.

## Implementation Approach

**Order of work:**

- Production seams come first, each red then green, behind its
  defaults: the daemon in Phase 2, the supervisor in Phase 3.
- Phase 4 uses the supervisor's clock to cure the flake. In this plan it
  depends on Phase 3 alone, so it can land early. It also waits for the
  correction described in "A second flake", which edits the same suite.
- Then one phase per suite group (Phases 5–8). For each converted case:
  1. Change only its injected values or its wait. Each changed duration
     becomes a named constant in the case, and the values it depends on
     are derived from it.
  2. Run it green.
  3. Apply the named mutation to production code and see the case fail.
     Record the run and how it failed: an assertion, or a timeout plus
     manual clean-up.
  4. Revert the mutation.
- Each phase ends with the lane green and `mise run check` clean. Every
  phase is its own revertible change. Phase 5 depends on Phase 2,
  Phase 6 on Phase 3, Phase 7 on Phase 3, and Phase 8 on none.

**Red runs:** a new export is added first as a stub that returns a wrong
value. Each test then fails on its own assertion, rather than the whole
ESM file failing to link.

**Assert counts:** recorded per case, before and after. The count
includes the `assert*` helpers (`assertBetween`,
`assertArrivedAtItsBound`), and each changed assertion is listed beside
its replacement.

**Measurement procedure** (PP-1107's):

- Run on one Mac, with node from `mise`.
- Take a place with the coordinator's `heavy.py`. Start only when the
  one-minute load average is below 16, and record the load.
- First check that no `ACCELERATOR_PLAYWRIGHT_*_GRACE_MS` is set in the
  environment: `env | grep _GRACE_MS` prints nothing.
- Run each suite alone three times, from `P`:
  `node --test --test-reporter=tap lib/<suite>.test.js`. Record the
  median wall time and each case's median TAP `duration_ms`.
- Run the lane three times with `mise run test:unit:design-automation`.

## Phase 1: Restack, re-check and baseline

### Overview

Restack onto today's `main`, confirm the case lists still hold, and
measure.

### Changes Required:

#### 1. Restack and re-check

- Restack onto `main@origin`, which contains PP-1107 (#375), PP-1114
  (#379), PP-1132 (#408), PP-1121 (#409, #411) and #412.
- Compare PP-1113's Requirements 3–5 with the merged classification and
  with the code. Record each difference.

#### 2. Re-classification

Record in "Verification notes → Classification" which cases are already
converted and which are margin-bound.

#### 3. Baseline

Apply the measurement procedure to the eight suites this plan touches:
`daemon-lifetime`, `daemon-browser-acquisition`, `supervised-daemon`,
`supervised-daemon-phases`, `supervised-daemon-cold-start`,
`supervised-daemon-browser-processes`, `daemon-test-declaration` and
`daemon`.

- Keep the lane's TAP at
  `meta/measurements/2027-01-01-PP-1113-baseline-lane-all.tap`.
- Record each converted case's median `duration_ms` and assert count.

#### 4. The newest flake

Read unit-test run 53068072378 and record its cause and whether the
plan covers it.

### Success Criteria:

#### Automated Verification:

- [x] `accelerator corpus frontmatter validate --file meta/work/PP-1113-replace-the-controllable-real-waits-in-the-design.md` exits 0
- [x] `mise run test:unit:design-automation` passes with at least 291 cases

#### Manual Verification:

- [x] The verification notes record the re-check, the re-classifications, the flake and the baseline, with the commit measured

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
  - The fake browser gains a switch, `FAKE_PLAYWRIGHT_SIGTERM_AT_LAUNCH`,
    unset by default. It sends its own process SIGTERM as a launch begins.
    A signal from the test would have to land inside the launch, and a
    starved runner has held a process back for more than 5 s.
  - Run `withDaemon` with that switch, `FAKE_PLAYWRIGHT_LAUNCH_MS: '3000'`
    and `ACCELERATOR_PLAYWRIGHT_FORCED_EXIT_GRACE_MS: '300'`.
  - Send a cold command, and await
    `exited(DAEMON_FORCED_EXIT_MS + CONTENTION_ALLOWANCE_MS)`.
  - Assert `daemon.browserEvents('close') === 0`, and that the stop record's
    reason is `sigterm`.
  - Why it fails today: under the default, the launch's sleep and the
    forced exit are both 3000 ms timers in one process, and the sleep is
    armed first. Node fires same-duration timers in the order they were
    armed, and runs microtasks between callbacks. So the abandoned
    launch always arrives, and is closed, before the exit.
- **"a backstop fires at its wall-clock grace"**
  - Set `ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_MS: '100'` and
    `ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_GRACE_MS: '200'`.
  - Send `evaluation(1500)` as the first command. Its backstop starts
    once the page is ready, so both timers run in the daemon from one
    moment.
  - Assert the answer is `wall-clock-exceeded`.
  - Why it fails today: with the default 2000 ms grace, the evaluation
    answers `done` at 1500 ms, before the backstop's 2100 ms.

These add two cases to the lane; no floor falls.

#### 2. Production (`L/daemon.js`)

- **Constants and resolver.**
  - Rename `WALL_CLOCK_GRACE_MS` to `WALL_CLOCK_GRACE_DEFAULT_MS`, with
    its rationale comment.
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

  Until these rows exist, the existing check at
  `L/daemon.test.js:379-385` fails.
- **Existing prose.** "2000 ms" and "3000 ms" in the wall-clock row and
  the Daemon Lifetime prose stay as they are. They are what every
  production daemon uses.
- **No CHANGELOG entry.** Nothing a caller can set or see changes, and
  production daemons never receive the variables.

### Success Criteria:

#### Automated Verification:

- [x] The four resolver tests and two ordering tests fail on their own assertions before the production change, and pass after: `mise run test:unit:design-automation --filter "grace"`
- [x] The lane passes: `mise run test:unit:design-automation`
- [x] The integration lane passes: `mise run test:integration:design-automation`
- [x] `mise run check` exits 0

#### Manual Verification:

- [x] The verification notes record the six red runs
- [x] `jj diff` changes no caller outside the unit suites, and does not change `cli/design-adapters/src/process.rs`

---

## Phase 3: The supervisor's SIGKILL grace and clock

### Overview

The supervisor takes `sigkillGraceMs` and `clock` per supervision. It
arms every timer on that clock, the kill grace included, and measures its
deadline on it.

### Changes Required:

#### 1. Test clocks, test-first (`L/__fixtures__/supervision-clocks.js` and `L/supervision-clocks.test.js`, new)

**The clock contract:**

- A clock provides `setTimeout(fn, ms)`, `clearTimeout(handle)`,
  `setInterval(fn, ms)`, `clearInterval(handle)` and `monotonicNow()`.
- No function relies on `this`.
- Each clear accepts any handle the clock returned, of either kind, and
  does nothing for a handle it does not know.

**The two clocks:**

- `recordingClock()` delegates to the global timers and
  `performance.now()`. It records every delay armed, and every handle
  cleared or fired.
- `manualClock()` starts at 0 and stands still.
  - `advanceBy(ms)` fires every timeout due up to the target, in
    deadline order, with `monotonicNow()` reading that timeout's due
    time. It throws while the clock runs on. Ties fire in the order they were armed. A timeout armed during
    an advance fires in the same call if it falls due within the target.
  - `runOn()` lets time pass at its real pace from the present reading.
    `standStill()` stops it again. Calling either twice changes nothing.
  - **Intervals always run in real time.** The supervisor's one interval
    polls the disk for a real daemon's start-up, which happens whatever
    the clock reads. PP-1113 asks for the poll to come from the clock, so
    it stays in the contract, with this exception.
  - One clock has both modes because Phase 4's fixture needs both: it
    stands still, advances past the deadline if a start-up hangs, and
    runs on.

**Their tests, written first.** Each name starts with "a manual clock"
or "a recording clock", so `--filter "manual clock|recording clock"`
selects exactly these:

- A timeout due at t fires on `advanceBy(t)` and not on `advanceBy(t − 1)`.
- A cleared timeout never fires.
- Clearing an interval with `clearTimeout` stops it.
- Timeouts fire in deadline order, each reading its own due time.
- A timeout armed by a callback during an advance fires within it.
- An interval keeps firing while the clock stands still.
- A clock that runs on fires a timeout once its remaining time has
  passed, and one told to stand still again does not.
- Advancing a clock that runs on is refused.
- The recording clock records each delay and still fires the timer.

#### 2. Failing tests first (`L/supervised-daemon.test.js`, new describe "a supervision's timing", `{ concurrency: true }`)

- **"a supervision arms its deadline on the clock it is given"**
  - Use a `manualClock`, a body that never ends, and `deadlineMs:
    DEADLINE_MS`.
  - `assertRejectsExactlyAt(clock, boundMs, supervision)`, new beside
    `assertArrivedAtItsBound`, does the check and returns the failure. It
    advances to one millisecond before the bound, lets one `setImmediate`
    pass and asserts that nothing has settled. It then advances by 1, lets
    one more pass and asserts that the supervision **has** rejected.
    Awaiting the rejection instead would accept a late one on real time.
  - The failure is a `DaemonDeadlinePassed`.
  - It has two red runs: today, and with timers from the clock but the
    deadline still on `performance.now()`. In the second the timer fires
    and re-arms.
- **"a supervision polls for its daemon's start-up on its clock, and
  clears what it armed"**
  - Use a `recordingClock`, a daemon started against the fake browser,
    and a body that returns.
  - An interval of 25 ms is armed.
  - Once the supervision settles and the daemon has gone, every timer
    armed on the clock has been cleared or has fired.
- **"stopping a daemon arms its kill at the SIGKILL grace it is given"**
  - As above, with `sigkillGraceMs: 700`.
  - The recorded delays include 700.
- **"stopping a daemon arms its kill five seconds after SIGTERM unless
  the grace is shortened"**
  - As above, with no `sigkillGraceMs`, and again with `sigkillGraceMs:
    9000`.
  - Both record 5000.
- **"a SIGKILL grace that is not a positive whole number is refused
  before any daemon starts"**
  - For each of `0`, `-1`, `1.5`, `'500'` and `NaN`,
    `assert.throws(() => superviseDaemons(…))` throws a `TypeError`
    whose message gives the value and its type (`got '500' (string)`,
    `got NaN (number)`).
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
clock offers no time of day. The existing case "an answer that never
arrives is named in its reply" (`supervised-daemon-phases.test.js`) pins
it with one added assertion: the diagnosis's "…ms ago" lies between 0 and
the real time elapsed since the command was sent. The mutation that must
fail it: `now: 0` in `#diagnose`.

#### 3. Production (`P/supervised-daemon.js`)

- `DaemonSupervision` gains two options:
  - `sigkillGraceMs = SIGKILL_GRACE_MS`, refused if invalid and capped
    at the default, in the constructor, by the function below;
  - `clock = REAL_CLOCK`, built from the globals and
    `monotonicNow: () => performance.now()`.

```js
function sigkillGraceWithinItsDefault(requestedMs) {
  if (!Number.isInteger(requestedMs) || requestedMs <= 0) {
    throw new TypeError(
      `a SIGKILL grace must be a positive whole number of milliseconds, got ${inspect(requestedMs)} (${typeof requestedMs})`
    );
  }
  return Math.min(requestedMs, SIGKILL_GRACE_MS);
}
```

- `#after`, `#every` and `#clear` call `this.#options.clock.…`.
- `run` and `#checkDeadline` read `clock.monotonicNow()`. `Date.now()`
  stays where the supervisor compares it with a daemon's stamps.
- `tasks/test/unit.py`'s `_EXPECTED_DESIGN_AUTOMATION_SUITES` rises
  25 → 26 for `supervision-clocks.test.js`, once
  `test_the_unit_design_automation_suite_floor_counts_every_suite_file`
  has gone red. The case floor stays at 291 until Phase 9.
- `ForkedDaemon` also takes `clock` and `sigkillGraceMs`.
  - `stop()` arms
    `clock.setTimeout(() => this.#killWithItsBrowser(), sigkillGraceMs)`.
  - `exited` clears that timer with `clock.clearTimeout`.
- `clock` and `sigkillGraceMs` are test seams.
  - `daemonTestsAgainst`'s config spread lets a declared test pass
    them. Phase 7 uses this for `sigkillGraceMs`.
  - No production caller passes either.

### Success Criteria:

#### Automated Verification:

- [x] The clock fixture's tests fail first and then pass: `mise run test:unit:design-automation --filter "manual clock|recording clock"`
- [x] The suite-floor test goes red at the new file and passes once the floor is 26: `mise run test:unit:tasks --filter "suite_floor"`
- [x] The supervisor tests fail before the production change and pass after; the characterisation test is pinned by its mutation instead: `mise run test:unit:design-automation --filter "a supervision's timing"`
- [x] The lane and the integration lane pass
- [x] No suite uses `mock.timers`: `grep -rn "mock.timers" skills/design/inventory-design/scripts/playwright` prints nothing
- [x] `mise run check` exits 0

#### Manual Verification:

- [x] The verification notes record each red run and the characterisation test's mutation run
- [x] No caller outside the unit suites passes `clock` or `sigkillGraceMs`

---

## Phase 4: Start-up off the supervised cases' clock

### Overview

A supervised case whose subject is not start-up runs on a clock that
stands still while one of its daemons starts. Its deadline then measures
only what the case tests. `DEADLINE_MS` does not change.

### Changes Required:

#### 1. The fixture, test-first (`L/__fixtures__/supervised-daemons.js`)

Two functions beside `supervisedRejection`:

- `superviseApartFromStartUp(options, exercise)` is `superviseDaemons` on
  a `manualClock()` that runs on, but stands still while any
  `startDaemon` is pending. It wraps the body's `startDaemon`, counts the
  starts under way, and lets the clock run on when the last one settles.
  - **A start-up that hangs still fails by name.** The clock holds the
    deadline and the start-up budget, so the fixture limits each hold in
    real time (`startUpLimitMs`, by default
    `2 * CONTENTION_ALLOWANCE_MS`). At the limit it advances the clock
    past the deadline and the cold-start bound. The supervisor then
    rejects with its own start-up diagnosis and stops the daemon, and the
    clock runs on so that its SIGKILL can follow.
- `rejectionApartFromStartUp(options, exercise)` is the same for
  `supervisedRejection`. Its `afterMs` is the clock's reading, so a bound
  is judged without the start-up.

`supervisionAgainstTheFakeBrowser` and `supervisedRejection` do not
change, so a real-timing case cannot pick the clock up by accident.

Failing tests first, in a new describe "a supervision timed apart from
start-up" in `L/supervised-daemon.test.js`. Each holds its daemon at its fork
for 1000 ms, through `handOffIdentity` (D15):

- **"a daemon that starts more slowly than the deadline does not spend
  it"**: `deadlineMs: 500`. The body returns once `startDaemon` settles,
  and the supervision passes.
- **"two daemons starting at once hold the clock until both have
  started"**: as above, with the second held 1000 ms longer than the first.
- **"the deadline still passes once the daemon has started"**:
  `deadlineMs: 500`, a command that never settles. The rejection is a
  `DaemonDeadlinePassed` whose `afterMs` is about 500.
- **"a daemon that never starts is named in start-up at the start-up
  limit, and is stopped"**: the daemon is stopped at its fork for good and
  `startUpLimitMs` is 200. The phase is start-up and the pid goes.

The first three send no command that must be answered inside 500 ms, so
they are steady on a starved runner.

The red run is a stub that only calls `superviseDaemons`: the first two
then fail in start-up. That is the flake, made certain. The mutation for
the third is a clock that never runs on, and for the fourth a fixture
without the limit.

#### 2. The cases

Each case below calls the new function in place of the old one. Its own
timeout still runs in real time, so it gains `START_UP_LIMIT_MS`, the
start-up limit, for each daemon the case starts in turn (D14). Nothing else
in it changes.

- `supervised-daemon-browser-processes.test.js`: all 10, through
  `hungLaunch` and the direct calls. "when the test ends with a cold start
  still running" joined them once #417 had corrected it (see
  "Verification notes → A second flake").
- `supervised-daemon-browser-wait.test.js`, all seven, and
  `supervised-daemon-browser-sample.test.js`'s one: #418 and the correction
  below this stack added them.
- `supervised-daemon-cold-start.test.js`: the 12 of its first describe.
- `supervised-daemon-phases.test.js`, eight: #417's "even when its daemon
  has gone before its lost connection is seen", "a launch that never
  returns…", "a load of playwright-core that never finishes…", "a page
  setup that never finishes…", "a command that never settles…", "an
  answer that never arrives…", "a daemon stopped while its answer is
  withheld…" and, from the real-timing set, "a daemon stopped during a
  launch that never returns loses the connection before the deadline". In
  the last the clock stands still for the start-up only (D1). Its
  `afterMs < deadlineMs` is then judged on a clock that has run at its
  real pace since the daemon started.
- `supervised-daemon.test.js`, 14:
  - in its first describe: "a daemon starts in its own state directory…",
    "a body's own failure…", "a body's result…", "a supervision's
    directories are removed…", "a daemon that goes idle…", "an aborted
    test…" and "a passed deadline…";
  - the four on the Node a suite names, through `launchesOfOneDaemon`;
  - the launch log case and the two that report a cold start.

These keep their real wait:

- The rest of the named real-timing set.
- "a daemon that never starts up…", "a daemon that does not start within
  its start-up budget…" and "a daemon that exits during start-up…" test
  start-up.
- The cases in `daemon-lifetime`, `daemon-browser-acquisition` and
  `daemon.test.js` fork without the supervisor. Their start-up has a
  limit of its own (`DEADLINE_OUTLASTING_A_CONTENDED_START_UP_MS`), and
  none failed in the run above.

#### 3. The lane's documentation (`tasks/README.md`, "The design-automation unit lane")

- Say that a supervised case's deadline stands still while its daemons
  start, and name the function that does it.
- Record that a start-up outlasted 6 s on macOS on 1 January 2027.

### Success Criteria:

#### Automated Verification:

- [x] The first two fixture tests fail against the stub, the other three fail under their mutations, and all five pass after: `mise run test:unit:design-automation --filter "timed apart from start-up"`
- [x] The lane passes; `mise run check` exits 0
- [x] `jj diff` changes no real-timing case but the start-up of the one D1 names, and no `DEADLINE_MS`, bound, allowance or fixture default

#### Manual Verification:

- [x] With every supervised daemon's identity handed over 6200 ms late, in a copy outside the repository, the 52 cases above pass. The notes record the run
- [x] With every supervised daemon stopped at its fork, the same 52 cases fail at the start-up limit, and no daemon is left. The notes record the run
- [x] The verification notes record the red runs and the mutation run

---

## Phase 5: The forked-daemon suites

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

**File**: `L/daemon-lifetime.test.js`. Every idle budget stays at
`IDLE_BUDGET_OUTLASTING_A_CONTENDED_START_UP_MS` (5000), called `budget`
here.

| Case | Change | Ordering the mutation relies on, and slack | Mutation that must fail it |
|---|---|---|---|
| a signal stop records the request it interrupted | `ACCELERATOR_PLAYWRIGHT_FORCED_EXIT_GRACE_MS: '300'` | none; the stop record is written before the forced exit | `writeServerStopped` records `requests_in_flight: 0` |
| an answered command is the daemon's last activity | `duration` 3000 → 500 | last activity ≥ send + 500 − 50; 450 ms against a stamp taken at acceptance | `recordActivity()` moved from request end to acceptance |
| a cold start that outlasts the idle budget is answered | `FAKE_PLAYWRIGHT_LAUNCH_MS` 8000 → `budget + 500` | the idle timer fires at least 500 ms before the launch ends | `disarmIdleTimer()` on acceptance deleted |
| a command that outlasts the idle budget is answered | `evaluation(8000)` → `evaluation(budget + 500)` | 500 ms, as above | as above |
| idle time counts from the last response | `duration` `budget + 2000` → `budget + 500` | 500 ms | as above |
| a late request is served and restarts the idle period | `duration` `budget + 1500` → `budget + 500`; the 500 ms lateness is kept | 1000 ms | `recordActivity()` at request end deleted |
| an overlapping request does not end the idle period early, and both ending lets the daemon go idle | `duration` `budget + 2000` → `budget + 1000` | 1000 ms, less the overlapping command's round trip | the `requestsInFlight === 0` check deleted |

**File**: `L/daemon-browser-acquisition.test.js`. `budget` stays at
`CONTENTION_ALLOWANCE_MS` (5000).

| Case | Change | Ordering and slack | Mutation |
|---|---|---|---|
| a fast cold start's budget, once its time has passed, neither closes the browser nor touches a later warm command | `sleep(budget + 500)` → read the cold request's `received_at_ms` from `daemon.requestPhases()`, then sleep until `received_at_ms + budget + 200`; the warm command becomes `evaluation(0)`, whose answer a closed browser takes away; also assert `browserEvents('close') === 0` | the expiry is due at least 100 ms before the warm command, measured from the daemon's own stamp; the acquisition begins within 100 ms of the receipt | the expiry closes the launched browser and its `clearTimeout` is removed |
| an abandoned launch that arrives late neither replaces nor closes the next command's browser, nor touches its record | `launchMs` `budget + 2000` → `budget + 1500`; the last warm command becomes `evaluation(0)`, as above | the late browser arrives about 1500 ms after the budget | `closeQuietly(browser)` instead of `closeQuietly(launched)` |
| a load of playwright-core that outlasts its budget is answered as timed out in launch, and its attempt never launches Chromium | `loadMs` `budget + 1500` → `budget + 500` | 500 ms past the budget | `if (abandoned) return UNSETTLED` deleted |
| a cold command that ignores its timeout is stopped by a backstop started once its page is ready | `launchMs` 1500 → 500; `wallClock` 1000 → 100; inject `const wallClockGraceMs = 200` as `ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_GRACE_MS`; `backstop` uses that constant, not the fixture copy | the backstop fires 300 ms after page-ready; one armed at receipt fires 200 ms before the page is ready | the wall clock is armed at receipt instead of at page-ready |

In both of the first two cases `WARM_UP` cannot tell a closed browser from
an open one: the fake browser's race answers a plain value first. The
expected result changes from `0` to `'done'`, which the notes list.

**Added on 1 January 2027: a start-up limit of its own (D16).** The
conversions above cure none of the failures of main run 53164650989 (see
"Verification notes → A third flake"). So this phase also changes
`L/__fixtures__/forked-daemon.js`, and with it
`daemon-latest-request-record.test.js`, which stays untouched itself:

- `withDaemon` gives a start-up `START_UP_LIMIT_MS`, as Phase 4 does, in
  place of `DEADLINE_OUTLASTING_A_CONTENDED_START_UP_MS`. So does "a daemon
  forked over IPC stops when its parent dies".
- A daemon that exits before it has started fails its case at once, with its
  stderr.
- A daemon that never starts is stopped with SIGKILL.
- Two cases in `L/daemon-lifetime.test.js`, "a forked daemon's start-up",
  show the last two.

### Success Criteria:

#### Automated Verification:

- [x] Each converted case passes alone (`mise run test:unit:design-automation --filter "<case name>"`), and the lane passes
- [x] `jj diff` touches no real-timing case, no fixture default but the start-up limit of D16, `budget`, `idleMs` or `CONTENTION_ALLOWANCE_MS`, and leaves the definition of `WALL_CLOCK_GRACE_MS` in `forked-daemon.js` unchanged
- [x] `mise run check` exits 0

#### Manual Verification:

- [x] For each case, the verification notes record:
  - its mutation red run and how it failed;
  - its assert count before and after;
  - its median `duration_ms` before and after (suite run alone, three runs each), with after strictly below before

---

## Phase 6: The supervised-daemon suites

### Overview

This phase converts the cases listed below in
`supervised-daemon-phases.test.js` and `supervised-daemon.test.js`. Each
runs on a `manualClock()` that the case advances, so its deadline and its
kill grace pass at once, whatever the load. `DEADLINE_MS`,
`CASE_TIMEOUT_MS` and `supervisionAgainstTheFakeBrowser`'s defaults are
unchanged.

### Changes Required:

| Case | Change | Assertion changed (listed in the notes) | Mutation |
|---|---|---|---|
| a daemon that never starts up is named in start-up at the deadline | Once the fork is seen: `assertRejectsExactlyAt(clock, DEADLINE_MS, …)`. The child dies on SIGTERM, and the pid `eventually` stays real | `assertArrivedAtItsBound(afterMs, DEADLINE_MS)` → "pending at `DEADLINE_MS − 1`" and "rejected at `DEADLINE_MS`" | delete `this.#pendingWaits.add(pendingWait)` |
| a daemon that does not start within its start-up budget fails start-up at once | `startUpMs` stays 1000. As above, at 1000 | the bound → "pending at 999" and "rejected at 1000" | arm the start-up budget with `deadlineMs` |
| a body that overruns with no daemon wait pending is stopped at the deadline, and can start no daemon after it | The body awaits a gate the test opens after the deadline has passed, then tries `startDaemon`. The 100 ms sleep for an unhandled rejection to surface stays. `handOffIdentity` records each forked pid, and `t.after` reaps them. The case waits for the body to end or for a first fork, whichever comes first | the bound → "pending at `DEADLINE_MS − 1`" and "rejected at `DEADLINE_MS`" | `#refuseIfClosed` returns without throwing, so `forks` is 1 |
| a daemon wedged in its shutdown neither delays the deadline nor survives it | The fake browser's log tells when the hung command has started. `assertRejectsExactlyAt(clock, DEADLINE_MS, …)`. Then wait, in real time, for `close` in the log: the daemon is now wedged. `advanceBy(4999)`, a real 100 ms, still alive. `advanceBy(1)`: the pid `eventually` goes | the bound → "rejected at `DEADLINE_MS`" and "alive until 5000 ms after it" | delete the SIGKILL timer in `ForkedDaemon.stop`; then, apart, arm it at 4000. Also, without `FAKE_PLAYWRIGHT_CLOSE_NEVER_SETTLES`, the case must fail |
| a daemon wedged in its shutdown takes its browser's processes with it when it is killed | As above, in `assertAWedgedDaemonTakesItsBrowserWithIt` | none | `#killWithItsBrowser` kills only the daemon (descendants loop removed); the browser group and its helper survive |
| takes its browser's processes with it ("a wedged daemon killed where ps knows no process state") | None of its own: it runs the same helper | none | as above |

- The two wedged-shutdown cases are Requirement 4's. Their 5 s grace is
  now measured exactly, at 4999 and 5000, instead of waited out. None of
  them needs `sigkillGraceMs`.
- A wedged daemon's close never settles, so it never arms its forced
  exit. Only SIGKILL ends it. The wait for `close` matters: without it
  SIGTERM and SIGKILL would arrive together and nothing would be wedged.
- The real 100 ms gives a process killed too early time to be reaped; an
  unreaped one still looks alive. A slow runner cannot fail it.
- In these cases the daemon really starts: the poll runs in real time
  while the clock stands still. A daemon that never started would hold
  the case until its own timeout, and `t.after` reaps it.

**Added on 1 January 2027 (D19):** "a daemon that exits during start-up fails
start-up at once, with its stderr" calls `rejectionApartFromStartUp` in place
of `supervisedRejection`. Phase 4 had left it out as a case about start-up. It
is about the exit, and failed on `main` when that exit came after 6 s.

**As implemented:** the three wedged-shutdown cases share one helper, so each
measures its kill at 4999 and 5000 ms. A daemon whose hung command has not
started within the start-up limit and an allowance fails the case by name. The
clock then runs on, so that the supervisor's own deadline and SIGKILL end a
daemon whose pid the case never learned. The timeout of the three covers the
start-up limit and every wait after it.

### Success Criteria:

#### Automated Verification:

- [x] Each converted case passes alone (`--filter`) with a TAP `duration_ms` below 1000 ms
- [x] The lane passes; `mise run check` exits 0
- [x] `jj diff` changes no `DEADLINE_MS`, `CASE_TIMEOUT_MS`, fixture default or real-timing case

#### Manual Verification:

- [x] The verification notes record:
  - each mutation red run and how it failed;
  - the changed assertions beside their replacements;
  - the assert counts;
  - the before and after medians

---

## Phase 7: The declared daemon test

### Overview

The nested run stops paying the 5 s SIGKILL grace after its tests
pass. Its hung-command deadline stays real.

### Changes Required:

**File**: `L/__fixtures__/daemon-test-declaration/suite.js`

- Add `sigkillGraceMs: GRACE_FOR_DAEMONS_THAT_NEVER_REACH_THEIR_FORCED_EXIT_MS`
  (1000) to the config it passes to `daemonTestsAgainst`. That is the only change, and it is the one the
  work item's exception for `suite.js` allows.
- The verification notes record why the grace order cannot invert for
  the nested daemons. The wedged-close daemon never arms its forced
  exit. The hung-command and cold daemons leave through `server.close`
  once the supervisor destroys their requests (`agent: false`). Each
  nested daemon's exit is checked during implementation, and the
  result recorded.

**File**: `L/daemon-test-declaration.test.js`

- `runDeclaredSuite` gains an `execFile` `timeout` of its own per case:
  30 s here, 90 s for `slow-cold-starts.js`. Each case's own timeout is 5 s
  above it.
  A hung nested run is then killed, and the case's `finally` reads the
  pid log and reaps the daemons with `killSurvivors`.

**Mutations:**

- **Grace part:** delete the SIGKILL timer in `ForkedDaemon.stop`. The
  wedged daemon keeps the nested file alive and the case times out.
  Record the timeout and confirm that `killSurvivors` reaped the daemon.
- **Hung part (unchanged, real):** set `deadlineMs: timeout`, and declare the
  nested test with `timeout` alone, so node's own timeout wins. Without the
  second change node's timeout still has the cold-start bound on top of it.

### Success Criteria:

#### Automated Verification:

- [x] `mise run test:unit:design-automation --filter "runs under node --test"` passes
- [x] The lane passes; `mise run check` exits 0

#### Manual Verification:

- [x] The verification notes record:
  - the red run;
  - the case's median before and after (11.4 s → about 7.5 s expected);
  - that no daemon survives the red run

---

## Phase 8: `daemon.test.js`

### Overview

Replace the fixed pause with a wait on the thing it waits for, and scale
down one load. No production code changes. The two fixed sleeps the work
item also names were replaced by #375.

### Changes Required:

**File**: `L/daemon.test.js`

- **`withTmpDir` comes to own its forks.**
  - `withTmpDir(async ({ dir, forkDaemon }) => …)` passes the directory
    and a `forkDaemon` bound to it. It registers each child together with
    an `exited` promise captured at fork time. It resolves to the body's
    value once teardown has passed (`recordedLaunchOptions` returns
    through it).
  - Order: capture the body's outcome, always tear down, then throw the
    body's error if there is one, else the teardown's.
  - Teardown: for each child that has not exited, send SIGTERM and await
    `exited`. Then assert that `process.kill(pid, 0)` throws `ESRCH`, and
    finally call `rmSync`.
  - The cases' own `finally` blocks that send SIGTERM go. "a daemon whose
    handoff never arrives exits without publishing" forks directly and
    awaits the exit itself, so it stays as it is.
  - It is renamed `withForkedDaemons`.
  - `CLEAN_UP_PAUSE_MS` goes, and `CASE_TIMEOUT_MS` counts
    `DAEMON_FORCED_EXIT_MS` in its place. Cases that already await exit,
    or send SIGKILL, keep doing so, and the teardown then finds those
    children already exited.
  - Red run: drop the await in teardown. The `ESRCH` assertion then
    fails immediately after SIGTERM.
- **"Playwright's launch timeout is the acquisition budget left at the
  launch, plus one second"**
  - `SLOW_LOAD_MS` 1000 → 200. The budget stays `SLOW_LOAD_MS +
    CONTENTION_ALLOWANCE_MS`, which keeps its slack over the load, and
    the assertion is unchanged: `[1000, 6000]`.
  - Mutation: `timeout: budgetMs + LAUNCH_TIMEOUT_MARGIN_MS`, which
    gives 6200.

The file stays sequential, because it patches `console.error`.

**Added on 2 January 2027 (D24):** the file's daemons have
`START_UP_LIMIT_MS` to start, as those of `withDaemon` have (D16), in place of
6 s.

**Changed by the review of the pull request (D26):** the teardown waits for a
daemon for 8 s, then kills it and fails the case. "a daemon whose handoff never
arrives exits without publishing" forks through the helper too, so the teardown
covers its daemon.

### Success Criteria:

#### Automated Verification:

- [x] `mise run test:unit:design-automation --filter "launch timeout"` passes
- [x] The lane passes; `mise run check` exits 0

#### Manual Verification:

- [x] The verification notes record each red run, and `daemon.test.js`'s run-alone median before and after

---

## Phase 9: Measure after and prove stability

### Changes Required:

- Apply the measurement procedure to the eight suites and to the lane.
  Keep the TAP at `meta/measurements/<date>-PP-1113-final-lane-all.tap`.
- Raise `_EXPECTED_DESIGN_AUTOMATION_CASES` to the lane's executed total,
  which its comment calls "today's".
- Run `mise run test:unit:design-automation` 20 times in a row.
- On the pull request's head, get at least 2 passing CI `test-unit` jobs
  per OS. A job that fails in another lane is recorded and replaced.

### Success Criteria:

#### Automated Verification:

- [x] 20 consecutive local lane runs pass, each with at least 291 cases, at least the suite floor, and no skips
- [x] `mise run` exits 0

#### Manual Verification:

- [x] The verification notes record the CI jobs
- [x] The verification notes record:
  - the before and after figures, per suite and per converted case;
  - the follow-up for the fixture's copy of the wall-clock grace;
  - the named real-timing set, each case with its real-clock assertion:

| Case | Real-clock assertion |
|---|---|
| "a warm-up pays the slow first launch itself…" | `launchMs ≥ SLOW_FIRST_LAUNCH_MS − 50` |
| "without a warm-up…" | the deadline at `FOLLOWING_TEST_DEADLINE_MS` |
| "a warm-up whose launch never returns…" | the rejection between `deadlineMs − 50` and `+ allowance`, measured once its daemon has started (D18) |
| "a command that ignores its timeout still stops the daemon at its own backstop…" | `shutdown_began ≥ sentAt + 5000 − 50` |
| "the backstop's answer is the one recorded…" | `response_sent ≥ sentAt + wall clock + 2000 − 50` |
| "a launch that outlasts its budget…" | the sleep to `sentAt + wall clock + grace + 50`, and the budget's answer at 5000 ms |
| "a daemon stopped during a launch that never returns…" | `afterMs < deadlineMs` (9000) |
| the declared test's hung command | `durationMs ≥ 6000 − 50` |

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
- **Supervision apart from start-up**: a start-up slower than the
  deadline, the deadline after it, and two starts at once.
- **Diagnoses on the real clock**: an added assertion on an existing
  case.

### Converted cases:

- Each has a red run under a named mutation.
- Each keeps its earlier-phase margins and its assert count.
- The ordering each mutation relies on is stated, with its slack.

### Real-timing set:

- Untouched. The diff checks in Phases 4–8 cover its cases and the
  shared fixtures.

## Performance Considerations

Expected run-alone times. Most suites run their cases at once, so a
suite's time is its slowest case's, and some conversions shorten a case
but not its suite:

| Suite | Before | Expected | What sets it afterwards |
|---|---|---|---|
| `daemon-lifetime` | 12.3 s | about 11 s | the idle budget, after a command that outlasts it |
| `daemon-browser-acquisition` | 7.1 s | 7.1 s | the real-timing acquisition case |
| `supervised-daemon` | 23.1 s | about 8 s | the deadline cases Phase 4 keeps in real time |
| `supervised-daemon-phases` | 6.1 s | 6.1 s | as above |
| `supervised-daemon-cold-start` | 13.6 s | 13.6 s | its 12 s bound |
| `supervised-daemon-browser-processes` | 18.2 s | 18.2 s | its 12 s bound, then a 6 s deadline |
| `daemon-test-declaration` | 11.5 s | about 10 s | the slow-cold-start suite |
| `daemon` | 11.5 s | about 6.5 s | the idle case's 5 s budget |

The lane is 23.2 s today, set by `supervised-daemon`. It should fall to
about 18 s, set by `supervised-daemon-browser-processes`. The two new
ordering tests run beside longer cases and add nothing to their suite.

## Migration Notes

None. Every new value defaults to today's, and production daemons never
see the new variables.

One exposure remains: a developer's shell or a CI job that sets a
`_GRACE_MS` variable would shorten that grace for every daemon a test
forks, including the real-timing set. The measurement procedure checks
for this.

## Verification notes

### Re-check

Base `afa9e0ff`, 1 January 2027. What changed since this plan was
written, and what it changed here:

| Change on `main` | Effect on this plan |
|---|---|
| #375 (PP-1107) merged with longer limits than the layout this plan was written from. Idle budgets are 5000 (were 2000–4000), the acquisition `budget` is 5000 (was 1000), the real backstop cases use 3000 + 2000, and the declared test's hung command waits 6000 | every value in Phases 5, 7, 8 and 9 recomputed |
| #375 replaced the fixed sleeps in "daemon-stop writes server-stopped.json…" and "idle timer shuts down daemon…" with `eventually` | both taken out of Phase 8 |
| #375 starts every suite at once; the floors are 25 suites and 291 cases (292 run) | floors corrected; the suite floor goes to 26 |
| #379 (PP-1114) measures the deadline on `performance.now()` and re-arms while time is left | the clock gains `monotonicNow`; without it no manual clock can pass a deadline |
| #379 added `supervised-daemon-cold-start.test.js` and `slow-cold-starts.js` | its cases join Phase 4 |
| #408 (PP-1132) moved the shipped Node to 26; the unit lane runs on mise's 22.23.4 | none; `ForkedDaemon` now also takes `node` |
| #409, #411 (PP-1121) added `supervised-daemon-browser-processes.test.js` and a third case that waits out the SIGKILL grace, "takes its browser's processes with it" | the first joins Phase 4, the second Phase 6 |
| #412 measures idle periods on the daemon's monotonic clock | the idle cases' assertions read `since_last_activity_ms`; the mutations still hold |
| PP-1080 is still in progress | it has changed no duration since 29 December beyond the changes above |

Nothing in `main` has added a grace, a clock or an injected time. No
phase is done already.

### Classification

| Case | Class | Reason |
|---|---|---|
| "daemon-stop writes server-stopped.json and removes state files" | converted by #375 | it polls for the stop record |
| "idle timer shuts down daemon and writes server-stopped.json" | converted by #375 | as above; what remains is the idle budget, a margin |
| "a page setup that wedges is answered by the acquisition budget…" | margin-bound | its 5000 ms budget alone guards import and launch on the way to page setup |
| "a wedged page setup is answered as timed out in page setup…" | margin-bound | the shared `budget` alone guards import and launch |
| "a command whose browser acquisition timed out reports no cold start" | margin-bound | it waits only its 500 ms budget, which alone guards the load before the launch |
| "a daemon stopped during a slow launch closes the browser when it arrives, and exits" | margin-bound | its 2000 ms launch is the window SIGTERM must land in. The forced exit must outlast what is left of it. Shortening both would save 1 s and make the case less steady on a starved runner |
| "a daemon stopped while playwright-core loads launches no Chromium once the load ends" | margin-bound | as above, for its 1500 ms load |
| "a daemon wedged in its shutdown neither delays the deadline nor survives it" | controllable, converted in Phase 6 | its deadline and its SIGKILL grace are both timers of the supervisor, so a clock can pass them |
| "a daemon wedged in its shutdown takes its browser's processes with it when it is killed" | controllable, converted in Phase 6 | as above |
| "takes its browser's processes with it" | controllable, converted in Phase 6 | as above |

The last five are Requirement 4's cases. The two about a stopped daemon are its
whole cases. An earlier version of this
plan converted them with a 1000 ms window. The flake below is why it no
longer does.

### The flake

Run 53068072378, macOS unit job 164328826445, on 1 January 2027. The
branch was `pp-1108-xdist-two-workers`, which also ran the `tasks` tests
in two processes. Its design-automation files equal `main`'s.

- **What failed:** 19 of 292 cases, in four suites: 4 in
  `browser-processes`, 8 in `cold-start`, 3 in `phases` and 4 in
  `supervised-daemon`. Five of them name the phase `unrecorded`: three in
  `browser-processes` and two in `phases`.
- **Why:** start-up was slow, and nothing hung. Where the log allows the
  sum, the daemons took 5.8 to 6.9 s to start and receive their first
  command. The runner was installing npm packages, building the frontend
  and compiling Rust at the time. Start-up is charged to the 6000 ms
  deadline, so the deadline passed just as the first command arrived.
  `unrecorded` means the daemon had published its address but had not
  yet read the request. `start-up`, `command` and `cold-start` in the
  other failures are the same overrun, seen a moment earlier or later.
- **Would the plan's seams have cured it?** Not as they were used. Only
  cases that passed in that run were to get a clock. Phase 4 is the
  addition: the same clock, stopped while a daemon starts.
- **Evidence:** a throwaway build of Phases 3 and 4 outside the
  repository, made before the plan review added the start-up limit, with every identity handed over 6200 ms late:

| Suite | Failures today | With the clock |
|---|---|---|
| `supervised-daemon` | 14 of 22 | 1: two starts in one 16 s case timeout, which Phase 4 lengthens |
| `supervised-daemon-phases` | 7 of 10 | 1: the real-timing case |
| `supervised-daemon-cold-start` | 11 of 13 | 0 |
| `supervised-daemon-browser-processes` | 10 of 10 | 0 |

  With no delay, both builds passed all 55 cases.
- **What stays exposed:** none of the 19, now that D1 lets "a daemon
  stopped during a launch that never returns loses the connection before
  the deadline" take the clock for its start-up. The suites that fork without the supervisor still allow 6000 ms
  for a start-up, and a case's own timeout still runs in real time.
- **What the clock does not do:** it does not make the runner faster.
  `tasks/README.md` names a fallback for a start-up that really fails,
  `--test-concurrency=4` on macOS. That is the lane's concurrency, which
  PP-1113 leaves out of scope.

### A second flake

Run 53126185927 on `main` at `afa9e0ff`, macOS: "when the test ends with a
cold start still running" failed after 210 ms with `unrecorded` where it
expects `cold-start`. Start-up was fast, so this is not the flake above,
and no clock cures it.

- That case was corrected on its own, in #417. Phase 4 changes only its
  clock.
- **The pattern:** the supervisor reads the request's record for a
  diagnosis after it has begun to stop the daemon. The record, or its
  directory, may no longer be what the case saw.
- **Here:** "when the test is aborted, because nobody sees that failure"
  also takes its diagnosis after the stop begins. Phase 4 changes only its
  clock. No new case of this plan reads a phase from a diagnosis taken after
  the supervision has settled.
- **The correction:** the supervisor now removes the directories once every
  daemon has gone *and* every pending wait has settled. It is in the
  supervisor, so it covers the aborted case too, whose supervision has not
  even settled when its diagnosis is taken. Phase 3's changes to the same file
  and the correction do not touch each other: the stack was put on `8e33718d`
  without a conflict, and its diff stayed the same.

### Baseline

Commit `6a120553`, whose code is `main`'s at `afa9e0ff`. One Mac,
node 22.23.4, one-minute load 3.7 to 6.1, no `_GRACE_MS` variable set.

| Suite, run alone | Runs (s) | Median |
|---|---|---|
| `daemon-lifetime` | 12.28, 12.28, 12.28 | 12.28 |
| `daemon-browser-acquisition` | 7.13, 7.14, 7.16 | 7.14 |
| `supervised-daemon` | 23.10, 23.05, 23.03 | 23.05 |
| `supervised-daemon-phases` | 6.14, 6.12, 6.15 | 6.14 |
| `supervised-daemon-cold-start` | 13.66, 13.62, 13.63 | 13.63 |
| `supervised-daemon-browser-processes` | 18.18, 18.18, 18.17 | 18.18 |
| `daemon-test-declaration` | 11.50, 11.47, 11.49 | 11.49 |
| `daemon` | 11.98, 11.46, 11.47 | 11.47 |

The lane: 23.09, 23.24 and 23.23 s, median 23.23 s; 292 pass, none fail,
none skipped, each time. The second run's TAP is at
`meta/measurements/2027-01-01-PP-1113-baseline-lane-all.tap`.

| Case | Median ms | Asserts |
|---|---|---|
| a signal stop records the request it interrupted | 3115 | 5 |
| an answered command is the daemon's last activity | 3118 | 2 |
| a cold start that outlasts the idle budget is answered | 8097 | 1 |
| a command that outlasts the idle budget is answered | 8096 | 1 |
| idle time counts from the last response | 12090 | 6 |
| a late request is served and restarts the idle period | 12119 | 4 |
| an overlapping request does not end the idle period early, and both ending lets the daemon go idle | 12115 | 5 |
| a fast cold start's budget, once its time has passed, neither closes the browser nor touches a later warm command | 5573 | 6 |
| an abandoned launch that arrives late neither replaces nor closes the next command's browser, nor touches its record | 7087 | 7 |
| a load of playwright-core that outlasts its budget is answered as timed out in launch, and its attempt never launches Chromium | 6578 | 6 |
| a cold command that ignores its timeout is stopped by a backstop started once its page is ready | 4569 | 3 |
| a daemon that never starts up is named in start-up at the deadline | 6085 | 4 |
| a daemon that does not start within its start-up budget fails start-up at once | 1033 | 3 |
| a body that overruns with no daemon wait pending is stopped at the deadline, and can start no daemon after it | 6606 | 6 |
| a daemon wedged in its shutdown neither delays the deadline nor survives it | 11076 | 2 |
| a daemon wedged in its shutdown takes its browser's processes with it when it is killed | 11076 | 0 |
| takes its browser's processes with it | 11057 | 0 |
| runs under node --test, failing before its timeout named by phase, reporting cold starts and leaving no daemon | 11449 | 10 |
| Playwright's launch timeout is the acquisition budget left at the launch, plus one second | 1728 | 2 |

Two of the wedged-shutdown cases share one helper, whose three `assert`
and `eventually` checks sit outside the cases' own bodies. Most of
`daemon.test.js`'s forking cases take 0.34 to 0.39 s, of which 0.3 s is
the pause.

### Differences from the work item

The work item was brought in line with this plan on 1 January 2027 (D2).
It differed in these points:

- Its floors were 21 suites and 231 cases; they are now 25 and 291.
- Two of Requirement 3's cases are converted already, and three are
  margin-bound. Requirement 4's two whole cases stay real.
- A bound judged on a manual clock carries no `CONTENTION_ALLOWANCE_MS`,
  which the seventh criterion asks of every replaced bound. It is exact,
  because no real time passes in it. This holds for the five cases of
  Phase 6 that replace a bound.
- Phase 4 touches cases PP-1113 puts out of scope as margin-bound. It
  shortens no margin: it takes the start-up out of what the margin has to
  cover.
- Phase 6 passes the deadline of the two wedged-shutdown cases on the
  clock as well. PP-1113 asked only for their SIGKILL grace.

### Red runs

Phase 2. The TAP files are in the coordinator's
`saved-scratch/pp1113`.

| Test | Red against | How it failed |
|---|---|---|
| the four resolver tests | a stub that returns `{}` | each on its own assertion |
| PROTOCOL.md documents every command the daemon dispatches | `daemon.js` naming the variables, `PROTOCOL.md` not | `ACCELERATOR_PLAYWRIGHT_FORCED_EXIT_GRACE_MS undocumented` |
| a daemon stopped mid-launch exits at its forced-exit grace, before the launch arrives | the hard-coded 3000 ms | `the launch arrived before the exit`, 1 !== 0 |
| a backstop fires at its wall-clock grace | the hard-coded 2000 ms | the evaluation answered `done`, so `undefined !== 'wall-clock-exceeded'` |

Phase 3. A production change is undone for its red run, or mutated after
its green one. Each mutation ran on a copy of the code outside the
repository.

| Test | Red against | How it failed |
|---|---|---|
| ten of the twelve clock tests | clocks that do nothing | six on an assertion, four because the time they wait for never comes |
| a manual clock never fires a cleared timeout; stops an interval cleared as a timeout | clears that do nothing | each on its assertion |
| the suite floor counts every suite file | the new suite file | `26 == 25` |
| a supervision arms its deadline on the clock it is given | the supervisor without a clock; again with its timers on the clock and its deadline on `performance.now()` | both times `the supervision was still pending at 6000ms` |
| a supervision polls for its daemon's start-up on its clock, and clears what it armed | the supervisor without a clock; again with the poll on the global `setInterval`; again with the kill never cleared | on its first assertion, its first and its second |
| a supervision given no clock arms its timers on the real ones (passes before the change) | a default clock whose `setTimeout` never fires | the rejection never comes |
| stopping a daemon arms its kill at the SIGKILL grace it is given | the supervisor without the option; again with the option ignored | 700 is not among the delays armed |
| stopping a daemon arms its kill five seconds after SIGTERM unless the grace is shortened | the supervisor without a clock; again with no cap on the grace | no delay recorded; 9000 is armed |
| a SIGKILL grace that is not a positive whole number is refused before any daemon starts | the supervisor without the option | `Missing expected exception (TypeError)` |
| an answer that never arrives is named in its reply (one assertion added; passes before) | `now: 0` in `#diagnose` | the answer is a negative number of ms ago |

Phase 5. Each mutation on a copy outside the repository.

| Case | Mutation | How it failed |
|---|---|---|
| a signal stop records the request it interrupted | `requests_in_flight: 0` | 0 !== 1 |
| an answered command is the daemon's last activity | activity recorded at acceptance | the last activity was 436 ms too early |
| a cold start that outlasts the idle budget is answered | `disarmIdleTimer()` on acceptance deleted | `socket hang up` |
| a command that outlasts the idle budget is answered; idle time counts from the last response | the same | no `done`: the browser has been closed |
| a late request is served and restarts the idle period | no activity recorded at a request's end | the last activity came before the command could finish |
| an overlapping request does not end the idle period early… | the idle timer armed at every request's end | no `done`: the browser has been closed |
| a fast cold start's budget… | the expiry closes the launched browser and is never cleared | no `done`: the browser has been closed |
| an abandoned launch that arrives late… | `closeQuietly(browser)` | no `done`: the browser has been closed |
| a load of playwright-core that outlasts its budget… | the check after the load deleted | 2 launches, not 1 |
| a cold command that ignores its timeout… | the backstop armed at receipt | answered before the page was ready |
| a daemon that exits before it has started fails its case at once, with its stderr | the fixture as it was; again with the exit ignored | `server-info.json did not appear`, without the stderr |
| a daemon that never starts fails its case at the start-up limit, and is stopped (passes at once on macOS, where SIGTERM ends the stopped process too) | none | none |

Assertions changed: in "a fast cold start's budget…" and "an abandoned
launch…" the warm answer is `'done'` in place of `0`, and the first also
asserts that no browser was closed. Its assert count rises from 6 to 7; every
other count is as in the baseline.

Phase 6. Each mutation on a copy outside the repository.

| Case | Mutation | How it failed |
|---|---|---|
| a daemon that never starts up is named in start-up at the deadline | the pending wait is never recorded | the phase is `null` |
| a daemon that does not start within its start-up budget fails start-up at once | the budget armed with `deadlineMs` | `still pending at 1000ms` |
| a body that overruns with no daemon wait pending… | `#refuseIfClosed` returns | 1 fork, not 0 |
| a daemon wedged in its shutdown neither delays the deadline nor survives it | no SIGKILL | `the wedged daemon was still running within 5000ms` |
| the same | SIGKILL at 4000 ms; again with a daemon that is not wedged | `ended before its SIGKILL grace had passed`, both times |
| a daemon wedged in its shutdown takes its browser's processes with it…; takes its browser's processes with it | only the daemon is killed | `the browser's processes … outlived the daemon` |
| a daemon that exits during start-up fails start-up at once, with its stderr | the exit goes unnoticed | `daemon deadline of 6000ms passed while waiting on start-up` |

No process was left after any of them. Assertions changed:

| Case | Before | After |
|---|---|---|
| a daemon that never starts up… | about 6000 ms | pending at 5999, rejected at 6000 |
| a daemon that does not start within its start-up budget… | about 1000 ms | pending at 999, rejected at 1000 |
| a body that overruns… | about 6000 ms; `forks` is 0 | pending at 5999, rejected at 6000; no pid was forked |
| a daemon wedged in its shutdown neither… | about 6000 ms; gone within 10 s | pending at 5999, rejected at 6000; alive at 4999 ms of the grace, gone after 5000 |
| the two that take the browser with them | gone within 10 s | as the one above, and the browser's processes gone |

Each bound replaced counts three asserts (pending, settled, rejected) where
there was one, so no case has fewer than in the baseline.

Phase 7. Each mutation on a copy outside the repository. The case is "runs
under node --test, failing before its timeout named by phase, reporting cold
starts and leaving no daemon".

| Mutation | How it failed |
|---|---|
| the SIGKILL timer of `ForkedDaemon.stop` does nothing | `suite.js was still running after 30000ms`. Of the three daemons only the wedged one was left, and `killSurvivors` ended it |
| the nested deadline is the test's own timeout, and the cold-start bound is not added to that timeout | the hung command failed with `test timed out after 7000ms`, so nothing named its phase |

No process was left after either. No assertion of the case changed.

**Why a grace of 1000 ms, below the forced exit's 3000 ms, is safe here.** No
nested daemon reaches its forced exit. Each exit was recorded, measured from
the supervisor's SIGTERM:

| Nested daemon | Exit |
|---|---|
| of the hung command | code 0 after 5 ms, through `server.close` |
| of the cold command | code 0 after 3 ms, through `server.close` |
| whose browser never finishes closing | SIGKILL after 1059 ms; it never arms its forced exit |

Phase 8. Each mutation on a copy outside the repository.

| What | Mutation | How it failed |
|---|---|---|
| the teardown of every forking case | it does not await the daemon's exit | `the forked daemon was still there`, in 11 of the 13 cases that start one; the daemon of the other two was already leaving |
| the same | the daemon ignores SIGTERM | `the forked daemon did not leave within 8000ms of SIGTERM`, and no process is left. A case that fails by itself too shows its own error |
| Playwright's launch timeout is the acquisition budget left at the launch, plus one second | the timeout is the whole budget plus one second | `the launch timeout after a slow load was 6200, expected between 1000 and 6000` |

No assertion of a case changed; the teardown asserts once more for each daemon
it stops.

With every daemon held at its fork for 6200 ms, as in "A third flake", all 36
cases of the file pass. With the earlier limit of 6 s, every case that waits
for a daemon to start fails.

Phase 4. A red run against the fixture's stub or an earlier step of it; each
mutation on a copy outside the repository.

| Test | Red against | How it failed |
|---|---|---|
| a daemon that starts more slowly than the deadline does not spend it | a stub that only supervises | `daemon deadline of 500ms passed while waiting on start-up` |
| two daemons starting at once hold the clock until both have started | the same stub; again with a clock that runs on after the first start | the same message, both times |
| the deadline still passes once the daemon has started | a clock that never runs on | `test timed out after 16000ms`; its daemon was ended by hand |
| a daemon that never starts is named in start-up at the start-up limit, and is stopped | the fixture without the limit; again with a clock that stays still after the limit | timed out after 16 s, and its process never ended; then `the unstarted daemon was still running within 5000ms` |
| a daemon that starts while nothing else can run has started in time (passes at once) | a limit checked before the supervisor's poll | `daemon deadline of 6000ms passed while waiting on start-up` |

The daemon that never starts is stopped with SIGSTOP as it is forked, rather
than denied its identity as first planned: only the SIGKILL ends it, so the
test also shows that the clock runs on after the limit. The mutations of the
first three were run again once the slow daemons were held at their fork (D15),
and failed the same tests.

One of the first 20 runs under load failed: "two daemons starting at once hold
the clock until both have started" was stopped at the 10 s limit, by name. A
loop outside the repository caught the same state twice more. The daemon was
awake, had used 0.04 s of CPU and waited in the read of its identity, which had
been handed over 8 s before. Only a daemon that waits for a late identity was
ever seen so; a supervisor hands it over at the fork. D15 is the correction.

### Runs after each phase

Phase 2, at `b26c656e`. The unit lane: 298 pass, none fail, none skipped
(292 and the six new cases). The runtime lane: 40 pass. `mise run check`
exits 0. `daemon` and `daemon-lifetime` together, 20 times beside 16
processes that spin, at a one-minute load of 72 to 228: 55 pass each time,
none fail.

Phase 3, at `504b6623`. The unit lane: 316 pass in 26 suites, none fail,
none skipped (12 clock tests and 6 supervisor tests more). The runtime
lane: 40 pass. `mise run check` exits 0. `supervision-clocks`,
`supervised-daemon` and `supervised-daemon-phases` together, 20 times as
above, at a load of 19 to 214: 50 pass each time, none fail.

Phase 4, on `2a897fad`. The unit lane: 348 pass in 29 suites, none fail, none
skipped, in 26.5 s (23.2 s before; the new tests run after the others of
`supervised-daemon`). The runtime lane: 40 pass. `mise run check` exits 0. The
six supervised suites together, 20 times as above, at a load of 17 to 88: 75
pass each time, none fail.

Every daemon's identity handed over 6200 ms late, as in "The flake":

| Suite | Failures before Phase 4 | After |
|---|---|---|
| `supervised-daemon` | 14 of 28 | 1 of 33 |
| `supervised-daemon-phases` | 8 of 11 | 0 of 11 |
| `supervised-daemon-cold-start` | 11 of 13 | 0 of 13 |
| `supervised-daemon-browser-processes` | 10 of 10 | 0 of 10 |
| `supervised-daemon-browser-wait` | not yet on this base | 0 of 7 |
| `supervised-daemon-browser-sample` | not yet on this base | 0 of 1 |

- The one failure is a new test, "a daemon that starts while nothing else can
  run has started in time". Its own start-up limit is 1000 ms, and the trial
  delays its daemon by 6200 ms.
- All 19 cases that failed in run 53068072378 are among those that pass.

Every daemon stopped with SIGSTOP at its fork, so that none ever starts: the 52
cases on the clock all fail after 10.0 to 10.5 s, and none of the 60 daemons is
left.

Phases 5 and 6, on `352c8ac9`. The unit lane: 350 pass in 29 suites, none
fail, none skipped, in 22.0 s (348 and the two cases of D16). The runtime lane:
40 pass. `mise run check` exits 0. The whole unit lane, 30 times beside 16
processes that spin, at a load of 53 to 323: 29 runs pass all 350. One run, at
a load near 300, failed a case that these phases do not touch: "those of its
own daemon, each with its state and CPU time"
(`supervised-daemon-browser-processes`) wants its helper to have used 1 s of
CPU within the 12 s bound, and the helper had got 0.84 s.

Phases 7 and 8, at `3813ffc8`. The unit lane, 20 times in a row, one run after
another, at a one-minute load of 6 to 30: 350 pass in 29 suites each time, none
fail, none skipped. A run took 21.6 to 22.3 s. No run was repeated or left out.
An earlier 20 runs, before the corrections of the pull request's review, had
passed too.

The unit jobs of #438 in CI, all at its head `91733afe`, in run 53293957613. Each
job ran once and was then run again, and none failed. In each, the unit lane
passed 350 cases and skipped none.

| System | First | Again |
|---|---|---|
| Ubuntu | [165044459651](https://github.com/atomicinnovation/accelerator/actions/runs/53293957613/job/165044459651) | [165057757580](https://github.com/atomicinnovation/accelerator/actions/runs/53293957613/job/165057757580) |
| macOS | [165044459656](https://github.com/atomicinnovation/accelerator/actions/runs/53293957613/job/165044459656) | [165050098888](https://github.com/atomicinnovation/accelerator/actions/runs/53293957613/job/165050098888) |

**#418 met Phase 4 on `main`.** A diagnosis there samples the browser
synchronously for up to 5 s. In macOS job 164576555783 that held a sibling's
rejection back to 17.8 s, where 12 s and an allowance of 5 s were expected.
`2a897fad`, below this stack, leaves the sampling out of every supervised case
but one, which has a suite of its own. D13 and D14 keep their margins for that
case and for a reading of `ps`.

### Review before the pull request

Phases 1 to 4 were reviewed as one diff before they were raised. Each mutation
ran the supervised suites, `daemon-lifetime` and `daemon` on a throwaway copy,
and, where it applies to both, on the code below this stack.

| Mutation | Cases caught, before Phase 2 | After Phase 4 |
|---|---|---|
| the supervisor never sends its SIGKILL | not run | 3 |
| the supervisor's deadline passes 8 s late | not run | 13 |
| no deadline is checked while a daemon's answer is pending | 28 | 29 |
| a passed deadline stops no daemon | 8 | 9 |
| the daemon never forces its exit | not run | 2 |
| the daemon's backstop answers but does not stop it | 1 | 1 |
| every answer arrives 7 s late | 23 | 24 |
| a daemon freezes for 8 s once it has published its address | 61 | 62 |
| a daemon never publishes its address | 81 | 89 |

No case that caught a mutation before Phase 2 misses it now. A start-up 9 s
late is the one fault they no longer catch, as intended: 80 cases failed for it,
and 35 do. The suites that fork without the supervisor still do.

The review led to four corrections:

- "the deadline still passes once the daemon has started" also passed when no
  daemon ever published its address, because the start-up limit ends in the same
  failure. It now asserts that the phase is not start-up, and fails then.
- "a daemon that starts while nothing else can run has started in time" gave its
  daemon 6 s, and failed with a start-up 6.5 s late. It now waits for as long as
  the other cases, and passes.
- "two daemons starting cold at once spend the bound only as fast as time
  passes" sent the first cold command while the second daemon could still be
  starting. A cold start is measured in real time, so that start-up counted
  towards the bound. It now sends both once both have started.
- The floor of executed cases is 348 rather than 316. Phase 9 still sets it to
  the final total.

### A third flake

Main run 53164650989, macOS unit job 164632814083, on 1 January 2027, with
Phases 1 to 4 merged. 13 cases failed, all for a start-up slower than 6 s:

| Cases | How they failed | Cured by |
|---|---|---|
| eight of `daemon-lifetime`, three of `daemon-latest-request-record` | `server-info.json did not appear within 6000ms` | D16, in Phase 5. The conversions as planned cure none: they start once the daemon has |
| "a warm-up whose launch never returns…" (`browser-warm-up`) | phase `unrecorded`, not `cold-start`: the deadline passed between the start-up and the reading of the request | D18. It belongs to no phase of this plan |
| "a daemon that exits during start-up…" (`supervised-daemon-phases`) | the 6 s deadline passed before the daemon could exit | D19, in Phase 6. As planned, Phase 6 did not touch it |

With every daemon held at its fork for 6200 ms, in a copy outside the
repository (`before` is `main` at `352c8ac9`):

| Suite | Failures before | After |
|---|---|---|
| `daemon-lifetime` | 19 of 19 | 0 of 21 |
| `daemon-latest-request-record` | 10 of 10 | 0 of 10 |
| `daemon-browser-acquisition` | 8 of 8 | 0 of 8 |
| `browser-warm-up` | 2 of 8 | 1 of 8 |
| `supervised-daemon-phases` | 1 of 11 | 0 of 11 |
| `supervised-daemon` | 1 of 33 | 1 of 33: the case with a limit of 1000 ms, as in Phase 4 |

The one that stayed in `browser-warm-up`, "a warm-up does not spare the
following test its own daemon's load of playwright-core", did not fail in the
run. Its following test has a real deadline of 7 s, which two cases of the
named real-timing set share through `followingTest`. D25 cures it: with every
daemon held for 6200 ms, 0 of 8 cases of `browser-warm-up` fail.

Three mutations, each on a copy outside the repository, fail the warm-up case:

| Mutation | How it failed |
|---|---|
| a clock that never runs on | `test timed out after 36000ms` |
| a supervisor's deadline 8 s late | `the warm-up rejected after 14060ms` |
| daemons that are never stopped | `the warm-up left its daemon running` |

### A fourth flake, not about time

The unit job 164650397822 of #425, on Ubuntu: "is read by this system's own
means from a process held still" (`browser-wait`) failed after 25 ms with
`false !== true`. It belongs to no phase, and has a commit of its own.

- **Cause:** the case sends SIGSTOP and reads at once, but the signal takes
  effect later. A process that still runs names no wait. The case reads the
  wait twice, and the process stopped between the two.
- **Proof:** in a Linux container with two CPUs and six processes that spin,
  the two readings differed 20 times in 1,147, never once `ps` had shown the
  process as stopped. After waiting for that state they agreed 189 times in
  189, and each named a wait. The case itself failed 2 of 45 runs there
  before, and none of 37 after.
- **Correction:** the case waits until `ps` shows the process as stopped. Its
  timeout grows by that wait's limit.

### After

Phases 5 and 6, each suite alone three times, as in "Baseline" but at a
one-minute load of 18 to 40, because other work ran on the Mac:

| Suite | Median before (s) | After (s) |
|---|---|---|
| `daemon-lifetime` | 12.28 | 11.56 |
| `daemon-browser-acquisition` | 7.14 | 7.14 |
| `supervised-daemon` | 23.05 | 10.69 |
| `supervised-daemon-phases` | 6.14 | 6.39 |

`supervised-daemon` has gained 11 cases since the baseline, and
`supervised-daemon-phases` one.

| Case | Median before (ms) | After (ms) |
|---|---|---|
| a signal stop records the request it interrupted | 3115 | 419 |
| an answered command is the daemon's last activity | 3118 | 622 |
| a cold start that outlasts the idle budget is answered | 8097 | 5599 |
| a command that outlasts the idle budget is answered | 8096 | 5599 |
| idle time counts from the last response | 12090 | 10603 |
| a late request is served and restarts the idle period | 12119 | 11112 |
| an overlapping request does not end the idle period early… | 12115 | 11112 |
| a fast cold start's budget… | 5573 | 5267 |
| an abandoned launch that arrives late… | 7087 | 6592 |
| a load of playwright-core that outlasts its budget… | 6578 | 5578 |
| a cold command that ignores its timeout… | 4569 | 892 |
| a daemon that never starts up is named in start-up at the deadline | 6085 | 48 |
| a daemon that does not start within its start-up budget… | 1033 | 48 |
| a body that overruns with no daemon wait pending… | 6606 | 117 |
| a daemon wedged in its shutdown neither… | 11076 | 257 |
| a daemon wedged in its shutdown takes its browser's processes with it… | 11076 | 283 |
| takes its browser's processes with it | 11057 | 289 |

The final measurement, after Phase 8, of each suite alone three times, with the
code of `315b1b41`. The lane, `daemon` and `daemon-test-declaration` were
measured at `3813ffc8`, after the corrections of the review. One Mac,
node 22.23.4, no `_GRACE_MS` variable set. The load was 8 to 26, because other
work ran on the Mac. The baseline had 4 to 6.

| Suite | Median before (s) | Runs after (s) | Median after (s) |
|---|---|---|---|
| `daemon-lifetime` | 12.28 | 11.50, 11.49, 11.50 | 11.50 |
| `daemon-browser-acquisition` | 7.14 | 7.13, 7.17, 7.20 | 7.17 |
| `supervised-daemon` | 23.05 | 10.70, 10.68, 10.71 | 10.70 |
| `supervised-daemon-phases` | 6.14 | 6.26, 6.26, 6.26 | 6.26 |
| `supervised-daemon-cold-start` | 13.63 | 13.62, 13.63, 13.62 | 13.62 |
| `supervised-daemon-browser-processes` | 18.18 | 18.23, 18.23, 18.23 | 18.23 |
| `daemon-test-declaration` | 11.49 | 21.36, 21.35, 21.39 | 21.36 |
| `daemon` | 11.47 | 6.18, 6.15, 6.25 | 6.18 |
| the lane | 23.23 | the first three of the 20 runs: 21.78, 21.73, 21.81 | 21.78 |

- **`daemon-test-declaration` takes longer** because #418 gave its second case a
  third nested test, whose diagnosis alone holds its process for 8 s. That case
  now takes 21.3 s and sets the time of the suite and of the lane. Without it
  the lane would fall to about 18 s, as expected.
- The TAP of the second of the 20 runs is at
  `meta/measurements/2027-01-02-PP-1113-final-lane-all.tap`.

| Case | Median before (ms) | After (ms) |
|---|---|---|
| a signal stop records the request it interrupted | 3115 | 414 |
| an answered command is the daemon's last activity | 3118 | 618 |
| a cold start that outlasts the idle budget is answered | 8097 | 5595 |
| a command that outlasts the idle budget is answered | 8096 | 5595 |
| idle time counts from the last response | 12090 | 10601 |
| a late request is served and restarts the idle period | 12119 | 11106 |
| an overlapping request does not end the idle period early… | 12115 | 11104 |
| a fast cold start's budget… | 5573 | 5268 |
| an abandoned launch that arrives late… | 7087 | 6593 |
| a load of playwright-core that outlasts its budget… | 6578 | 5605 |
| a cold command that ignores its timeout… | 4569 | 890 |
| a daemon that never starts up is named in start-up at the deadline | 6085 | 44 |
| a daemon that does not start within its start-up budget… | 1033 | 45 |
| a body that overruns with no daemon wait pending… | 6606 | 119 |
| a daemon wedged in its shutdown neither… | 11076 | 258 |
| a daemon wedged in its shutdown takes its browser's processes with it… | 11076 | 282 |
| takes its browser's processes with it | 11057 | 295 |
| runs under node --test, failing before its timeout… | 11449 | 7584 |
| Playwright's launch timeout is the acquisition budget left… | 1728 | 327 |

### The named real-timing set

Each case, with the assertion that measures it on a real clock, read again on the
final code:

| Case | Real-clock assertion |
|---|---|
| "a warm-up pays the slow first launch itself and reports it, so the following test is answered in time" | `launchMs ≥ SLOW_FIRST_LAUNCH_MS − 50` |
| "without a warm-up, the slow first launch fails the following test in its cold start" | the real deadline, `FOLLOWING_TEST_DEADLINE_MS`, passes in the cold start |
| "a warm-up whose launch never returns rejects in its cold start at its deadline, leaving no daemon" | the rejection between `deadlineMs − 50` and `+ allowance`, once its daemon has started |
| "a command that ignores its timeout still stops the daemon at its own backstop when another overlaps it" | `shutdown_began_at_ms ≥ sentAt + 5000 − 50` |
| "the backstop's answer is the one recorded, and an operation that settles after it changes nothing" | `response_sent_at_ms ≥ sentAt + 5000 − 50` |
| "a launch that outlasts its budget is answered as timed out, its late browser closed, and the next command launches afresh" | the answer no sooner than `budget − 50` and no later than `budget` + allowance |
| "a daemon stopped during a launch that never returns loses the connection before the deadline" | `afterMs < deadlineMs` (9000), once its daemon has started |
| the hung command of "runs under node --test, failing before its timeout named by phase, reporting cold starts and leaving no daemon" | `durationMs ≥ 6000 − 50` |

None of the set injects a duration or a clock,
but for the start-up of two (D1, D18). `browser-warm-up-slow-first-launch` and
`daemon-latest-request-record` have not changed since `afa9e0ff`, and neither
has `test-timing.js`. The case timeout of the declared test rose from 30 to
35 s (D22). Its hung command's deadline did not change.

### The criterion on the converted cases

PP-1113 wants every margin of PP-1107's classification unchanged in the
converted cases. Read again on the final code, against `afa9e0ff`:

- **One margin changed.** `WL-start-up`, the wait for a daemon forked without the
  supervisor to start, rose from 6 s to 10 s (D16, D24). The user allowed it on
  2 January 2027 (D27).
- **The other six are unchanged**, and so are the acquisition budgets that alone
  guard an earlier phase.
- **One budget outside the criterion changed.** That of "Playwright's launch
  timeout is the acquisition budget left at the launch, plus one second" went
  from 6000 to 5200 ms with its load. It keeps the whole allowance over the load,
  and PP-1107 records that the case guards no earlier phase.
- **Bounds:** each one in real time includes `CONTENTION_ALLOWANCE_MS`. Each one on
  an advanced clock is exact, and the kill grace is checked at 4999 and 5000 ms.
- **Asserts:** no case has fewer. Where a helper now holds them, they count with
  it: 4 before and 6 now for the daemon that never starts up, 3 and 5 for the
  start-up budget, 6 and 8 for the body that overruns, and 2 and 5 for the wedged
  daemon.
- **Medians:** all 19 are lower than before (see "After").

### Follow-ups

- The real-timing cases still use the copy of the daemon's 2000 ms wall-clock
  grace in `forked-daemon.js`. They should read the daemon's own default.
- `withForkedDaemons` of `daemon.test.js` now does nearly what `withDaemon`
  does. Its cases could move onto `withDaemon`, and would then also fail at once,
  with its stderr, for a daemon that exits before it has started.

- Done: PP-1113's Requirement 5, and its criterion on the named real-timing
  set, allow what D16 and D18 change.
- Partly done after Phase 8 (D25): `followingTest` in `warm-up-runner.js`
  charged a start-up to its real 7 s deadline in three cases. Two of them are
  in the named real-timing set and still do. A clock for their start-ups needs
  a change to PP-1113's Requirement 5 first.
- Still open: "those of its own daemon, each with its state and CPU
  time" (`supervised-daemon-browser-processes`) needs its helper to get 1 s of
  CPU within 12 s, and failed once in 30 loaded runs (see "Runs after each
  phase"). It passed in all 20 runs of Phase 9. Less processor time asked of the
  helper would weaken the case, so nothing was changed.
- Done in Phase 8: `daemon.test.js` allowed its daemons 6 s to start.
- Done in Phase 6: the three wedged-shutdown cases passed when their daemon
  never started. They now wait for its hung command first.

## References

- Work item: `meta/work/PP-1113-replace-the-controllable-real-waits-in-the-design.md`
- Research: `meta/research/codebase/2026-12-29-PP-1113-daemon-durations-and-injection-seams.md`
- Review: `meta/reviews/plans/2026-12-29-PP-1113-replace-the-controllable-real-waits-with-injected-time-review-1.md`,
  and `…-review-2.md` for the plan as it is now
- PP-1107: `meta/plans/2026-12-29-PP-1107-cut-the-real-waits-from-the-design-automation-unit-suites.md`
- PP-1114: `meta/plans/2026-12-29-PP-1114-stop-charging-the-cold-start-to-the-daemon-deadline.md`
- `L/daemon.test.js:632-675`: the `budgetFrom` test pattern

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: One real-timing case takes the clock for its daemon's start-up

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: keep the case wholly real, and exposed to a start-up
  slower than 6 s
- **Why**: "a daemon stopped during a launch that never returns loses the
  connection before the deadline" failed in the run Phase 4 answers.
  Start-up is not what it tests. Everything it asserts about timing comes
  after the start-up and stays on real time.
- **Cost**: the named real-timing set has one exception to explain.
- **Enforced at**: `meta/work/PP-1113-replace-the-controllable-real-waits-in-the-design.md` — `may stand still while its daemon starts, and only then.`
  (the code follows in Phase 4)

### D2: The work item follows the re-checked plan

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: leave PP-1113 as written and list the differences here
- **Why**: a validator reads the work item. Its floors, its case lists and
  its contention allowance on every bound no longer held.
- **Cost**: the work item was edited after it was ready. Its tracker copy
  is behind until the next sync.
- **Enforced at**: `meta/work/PP-1113-replace-the-controllable-real-waits-in-the-design.md` — `7. **Take start-up off the supervised cases' deadline.**`

### D3: The lane's concurrency stays as it is

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: `--test-concurrency=4` on macOS, now
- **Why**: fewer suites at once would only make a slow start-up rarer.
  Phase 4 stops a start-up from failing the case at all.
- **Cost**: until Phase 4 lands, a start-up over 6 s still fails cases. The
  suites that fork without the supervisor keep that limit afterwards.
- **Enforced at**: `tasks/README.md` — `The fallback is `--test-concurrency=4` on macOS.`
- **Pinned by**: `tests/unit/tasks/test_cargo_and_node_lanes.py::_DESIGN_AUTOMATION_LANES`

### D4: An injected daemon grace can only shorten its default

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a ceiling above the default, as the acquisition budget
  has
- **Why**: the forced exit must stay below the supervisor's SIGKILL grace,
  and no production daemon may wait longer than today.
- **Cost**: a test that needs a longer grace has to change the default.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/daemon.js` — `budgetFrom(env[name], { defaultMs, ceilingMs: defaultMs, name, warn });`
- **Pinned by**: `lib/daemon.test.js::a daemon's graces cannot be lengthened past their defaults`

### D5: The fake browser signals its own daemon as its launch begins

- **Decided in**: plan
- **Status**: active
- **Alternatives**: send SIGTERM from the test once the launch is seen
- **Why**: a signal from the test must land inside the launch, and a starved
  runner has held a process back for more than 5 s.
- **Cost**: one more switch in the fake browser.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/__fixtures__/playwright-that-evaluates-in-node/node_modules/playwright-core/index.mjs` — `if (switches.sigtermAtLaunch) process.kill(process.pid, 'SIGTERM');`
- **Pinned by**: `lib/daemon-lifetime.test.js::a daemon stopped mid-launch exits at its forced-exit grace, before the launch arrives`

### D6: One manual clock stands still, advances and runs on

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a still clock and a running clock as two fixtures
- **Why**: a case needs all three in turn: still while a daemon starts,
  advanced when that start-up hangs, and running afterwards.
- **Cost**: an advance has to be refused while the clock runs on.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/__fixtures__/supervision-clocks.js` — `if (isRunning()) throw new Error('a clock that runs on cannot be advanced');`
- **Pinned by**: `lib/supervision-clocks.test.js::a manual clock that runs on refuses to be advanced`

### D7: A manual clock's intervals always run in real time

- **Decided in**: plan
- **Status**: active
- **Alternatives**: intervals that fire only when the clock moves
- **Why**: the supervisor's one interval polls the disk for what a real
  daemon does, and that happens whatever the clock reads.
- **Cost**: a case cannot hold the poll back.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/__fixtures__/supervision-clocks.js` — `setInterval: (act, delayMs) => setInterval(act, delayMs),`
- **Pinned by**: `lib/supervision-clocks.test.js::a manual clock that stands still keeps its intervals firing`

### D8: The supervision's clock is monotonic and offers no time of day

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - replace the timers alone, which cannot move a deadline measured on
    `performance.now()`
  - put `Date.now()` on the clock too
- **Why**: the supervisor compares the time of day with the stamps a real
  daemon writes, so a clock that moved it would falsify every diagnosis.
- **Cost**: a case on a manual clock still reads real ages in a diagnosis.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/supervised-daemon.js` — `monotonicNow: () => performance.now(),`
- **Pinned by**:
  - `lib/supervised-daemon.test.js::a supervision arms its deadline on the clock it is given`
  - `lib/supervised-daemon-phases.test.js::an answer that never arrives is named in its reply`

### D9: A bound on an advanced clock is exact

- **Decided in**: plan
- **Status**: active
- **Alternatives**: await the rejection and judge when it arrived
- **Why**: awaiting would accept a rejection that came late on real time.
  The check looks one millisecond before the bound and again at it.
- **Cost**: the supervisor must settle within one turn of the event loop.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/__fixtures__/supervised-daemons.js` — `export async function assertRejectsExactlyAt(clock, boundMs, supervision) {`
- **Pinned by**: `lib/supervised-daemon.test.js::a supervision arms its deadline on the clock it is given`

### D10: A bad SIGKILL grace throws at once, and a long one is capped

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - reject the supervision's promise
  - fall back to the default with a warning, as the daemon does
- **Why**: the option comes from a test's own code, not from an
  environment, so a bad value is a mistake to show there. It is refused as
  `daemonTestsAgainst` refuses a bad timeout.
- **Cost**: a caller that passes more than 5000 is not told that it is
  capped.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/supervised-daemon.js` — `function sigkillGraceWithinItsDefault(requestedMs) {`
- **Pinned by**:
  - `lib/supervised-daemon.test.js::a SIGKILL grace that is not a positive whole number is refused before any daemon starts`
  - `lib/supervised-daemon.test.js::stopping a daemon arms its kill five seconds after SIGTERM unless the grace is shortened`

### D11: Only the tests' clock stands still for a start-up

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - extend the supervisor's own deadline by a start-up, as it does by a cold
    start
  - give `supervisionAgainstTheFakeBrowser` the clock as a default
- **Why**: a production deadline that leaves out a start-up would wait longer
  than today. A shared default would reach the cases that must keep real time.
- **Cost**: each case has to call the function that leaves its start-up out.
  The integration lane still charges a start-up to its deadline.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/__fixtures__/supervised-daemons.js` — `function standingStillForStartUps(clock, `
- **Pinned by**:
  - `lib/supervised-daemon.test.js::a daemon that starts more slowly than the deadline does not spend it`
  - `lib/supervised-daemon.test.js::two daemons starting at once hold the clock until both have started`
  - `lib/supervised-daemon.test.js::the deadline still passes once the daemon has started`

### D12: A start-up may hold the clock for ten seconds of real time

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - leave a hung start-up to the case's own timeout
  - give each start its own limit
- **Why**: the clock also holds the supervisor's deadline and its start-up
  budget, so without a limit nothing names the start-up or stops its daemon.
  The supervisor still makes the diagnosis: the fixture only passes the
  deadline for it.
- **Cost**: starts that overlap share one limit. Where the cold-start bound is
  longer than the SIGKILL grace, the daemon is killed as soon as it is told to
  stop.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/__fixtures__/supervised-daemons.js` — `limit = setTimeout(passTheDeadline, startUpLimitMs);`
- **Pinned by**: `lib/supervised-daemon.test.js::a daemon that never starts is named in start-up at the start-up limit, and is stopped`

### D13: A daemon that started while the test process was held has started

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: lengthen the start-up limit by the longest diagnosis
- **Why**: a diagnosis reads the browser's state synchronously, for up to 5 s
  on macOS once PP-1143 merges, and holds every other case of its suite
  meanwhile. Afterwards the limit and the supervisor's poll are both overdue.
  Node runs the earlier one first, and that is the poll, so the daemon counts
  as started. The limit can stay as it is.
- **Cost**: a start-up that hangs while the process is held is named only once
  the process is free again.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/__fixtures__/supervised-daemons.js` — `limit = setTimeout(passTheDeadline, startUpLimitMs);`
- **Pinned by**: `lib/supervised-daemon.test.js::a daemon that starts while nothing else can run has started in time`

### D14: A case's own timeout grows by the start-up limit for each start

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: grow it by `CONTENTION_ALLOWANCE_MS`, as the plan chose
- **Why**: a case's timeout runs in real time and has to outlast the slowest
  start-up the fixture accepts, 10 s, and then keep the slack it had. That
  slack also covers a diagnosis that holds the suite's process for 5 s, its own
  or another case's. With 5 s more, the longest cold-start case would have had
  1 s left.
- **Cost**: a case that hangs in its body is stopped 10 s later than before,
  for each daemon it starts in turn.
- **Enforced at**:
  - `skills/design/inventory-design/scripts/playwright/lib/supervised-daemon-cold-start.test.js` — `const COLD_START_CASE_TIMEOUT_MS = DEADLINE_MS + BOUND_MS + 2 * CONTENTION_ALLOWANCE_MS + START_UP_LIMIT_MS;`

### D15: A slow start-up is a daemon held at its fork, not a late identity

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: hand the identity over late, as the plan chose
- **Why**: on macOS a daemon that already waited in the read of its identity was
  now and then never woken when it came. That failed 1 of 20 runs under load.
  A daemon stopped at its fork finds its identity whole when it continues, and
  is closer to what a starved runner does.
- **Cost**: the fixture signals the process.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/__fixtures__/supervised-daemons.js` — `export function heldAtItsForkFor(delayMs) {`
- **Pinned by**: `lib/supervised-daemon.test.js::two daemons starting at once hold the clock until both have started`

### D16: A daemon forked without the supervisor has the same start-up limit

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - leave the 6 s limit, and let a slow start-up fail cases about something
    else
  - have no limit but the case's own timeout, which names nothing and, once it
    passes, stops no daemon
  - start fewer daemons of a suite at once, which only makes a slow start-up
    rarer
- **Why**: no case that uses `withDaemon` is about its start-up, and each
  begins its own waits once the daemon has started. One limit for both
  fixtures needs one explanation. This limit does rise, from 6 s to 10 s. What
  the cases measure and their timeouts do not change.
- **Cost**: a start-up that hangs fails 4 s later than before. One that ends in
  an exit fails sooner.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/__fixtures__/forked-daemon.js` — `startUpLimitMs = START_UP_LIMIT_MS,`
- **Pinned by**:
  - `lib/daemon-lifetime.test.js::a daemon that exits before it has started fails its case at once, with its stderr`
  - `lib/daemon-lifetime.test.js::a daemon that never starts fails its case at the start-up limit, and is stopped`

### D17: A converted case names its own grace

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a shorter grace as a default of `withDaemon`
- **Why**: real-timing cases share the fixture, and must keep the daemon's own
  graces.
- **Cost**: each converted case names its grace.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/daemon-browser-acquisition.test.js` — `const wallClockGraceMs = 200;`
- **Pinned by**: `lib/daemon-browser-acquisition.test.js::a cold command that ignores its timeout is stopped by a backstop started once its page is ready`

### D18: The warm-up case takes the clock for its daemon's start-up

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - lengthen its deadline, which would hide a slow start-up
  - let `warmUpBrowser` take a clock, which cannot stand still by itself
- **Why**: the case failed in main run 53164650989 for the reason D1 names.
  Its deadline, and everything it measures after the start-up, stay on real
  time. `warmUpBrowser` takes the function that supervises its daemon, and
  only this case passes one.
- **Cost**: a second exception in the named real-timing set, and one more
  option on a production function.
- **Enforced at**:
  - `skills/design/inventory-design/scripts/playwright/browser-warm-up.js` — `supervise = superviseDaemons`
  - `skills/design/inventory-design/scripts/playwright/lib/browser-warm-up.test.js` — `superviseApartFromStartUp(options, exercise, clock)`
- **Pinned by**: `lib/browser-warm-up.test.js::a warm-up whose launch never returns rejects in its cold start at its deadline, leaving no daemon`

### D19: A daemon that exits during start-up may take as long as any start-up

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: keep the case on real time, as Phase 4 chose
- **Why**: a daemon that exits must first have started to run, and on a starved
  runner that took more than 6 s. The case is about the exit being noticed. If
  it is not, the clock passes the deadline at the start-up limit and the case
  fails.
- **Cost**: an exit that is noticed late, but within the start-up limit, passes.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/supervised-daemon-phases.test.js` — `fails start-up at once, with its stderr', { timeout: CASE_TIMEOUT_MS + START_UP_LIMIT_MS }`
- **Pinned by**: `lib/supervised-daemon-phases.test.js::a daemon that exits during start-up fails start-up at once, with its stderr`

### D20: A wedged daemon's kill is measured on the clock, in every case

- **Decided in**: plan
- **Status**: active
- **Alternatives**: shorten the grace with `sigkillGraceMs`, and wait for it
- **Why**: the clock shows the production grace exactly, at once. The daemon is
  wedged only once it has begun to close its browser, so the case waits for
  that in real time before the clock moves on.
- **Cost**: the case waits 100 ms for a process killed too early to be reaped.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/supervised-daemon.test.js` — `clock.advanceBy(SIGKILL_GRACE_MS - 1);`
- **Pinned by**: `lib/supervised-daemon.test.js::a daemon wedged in its shutdown neither delays the deadline nor survives it`

### D21: The nested suite names a SIGKILL grace of one second

- **Decided in**: plan
- **Status**: active
- **Alternatives**: give the nested suite a clock, which would also have to
  leave its hung command in real time
- **Why**: after its tests the nested run only waited for the kill of a daemon
  that nothing else ends. None of its daemons can reach its forced exit, so a
  grace below that exit cuts nothing short.
- **Cost**: a daemon added to this suite that does reach its forced exit would
  be killed first.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/__fixtures__/daemon-test-declaration/suite.js` — `sigkillGraceMs: GRACE_FOR_DAEMONS_THAT_NEVER_REACH_THEIR_FORCED_EXIT_MS,`

### D22: A nested run that hangs is ended before its case's own timeout

- **Decided in**: plan
- **Status**: active
- **Alternatives**: leave it to the case's timeout, which ends neither the
  nested run nor its daemons
- **Why**: the case can then name the hang, show what the nested run had
  printed and end the daemons in its log.
- **Cost**: a case waits up to 5 s longer than its nested run may take. The
  nested runs keep the 30 s and 90 s they had.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/daemon-test-declaration.test.js` — `{ env, timeout: endsWithinMs },`

### D23: A case of `daemon.test.js` ends once its daemons have gone

- **Decided in**: plan
- **Status**: superseded by D26
- **Alternatives**: keep a fixed pause, and remove the directory whatever is
  still running
- **Why**: a pause is too long for a daemon that leaves at once, and too short
  for one that does not. The case's own error comes first, because a teardown
  that fails too is usually its consequence.
- **Cost**: a daemon that never leaves holds its case until the case's timeout.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/daemon.test.js` — `assert.throws(() => process.kill(child.pid, 0), { code: 'ESRCH' }, 'the forked daemon was still there');`

### D24: The daemons of `daemon.test.js` have the same start-up limit

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: keep 6 s, as the plan chose for this file
- **Why**: the reason of D16. No case of the file is about how fast its daemon
  starts.
- **Cost**: a start-up that hangs fails 4 s later than before.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/daemon.test.js` — `async function waitForInfo(stateDir, ms = START_UP_LIMIT_MS) {`

### D25: The warm-up's following test takes the clock for its start-up

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: give the clock to every user of `followingTest`, two of
  which must keep real time
- **Why**: the case is about a load that each daemon pays for itself, and a
  start-up of over 6 s failed it. It passes the function that supervises, as
  in D18.
- **Cost**: one more option on a shared fixture, whose default is the real
  supervisor.
- **Enforced at**:
  - `skills/design/inventory-design/scripts/playwright/lib/__fixtures__/warm-up-runner.js` — `{ supervise = superviseDaemons } = {}`
  - `skills/design/inventory-design/scripts/playwright/lib/browser-warm-up.test.js` — `followingTest(resolveRuntime, { supervise: superviseApartFromStartUp });`

### D26: A daemon of `daemon.test.js` that does not leave is killed

- **Decided in**: implementation
- **Status**: active
- **Supersedes**: D23
- **Alternatives**:
  - wait for the exit without a limit, as the plan chose
  - keep a fixed pause, and remove the directory whatever is still running
- **Why**: a case still ends once its daemons have gone, and its own error
  still comes first. Without a limit a daemon that could not shut down hid that
  error behind the case's timeout and was left running.
- **Cost**: a case's timeout has to cover 5 s more.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/daemon.test.js` — `if (!leftByItself) child.kill('SIGKILL');`

### D27: The converted cases have the longer start-up limit too

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - go back to 6 s for the converted cases, which a slow start-up would fail again
  - leave PP-1113 open
- **Why**: the limit covers the start-up alone, and none of these cases is about
  it. PP-1113 allowed it for the named real-timing set only. The user allowed it
  here as well on 2 January 2027.
- **Cost**: a second exception in PP-1113's criteria.
- **Enforced at**: `meta/work/PP-1113-replace-the-controllable-real-waits-in-the-design.md` — `without the supervisor, 6 s to 10 s (the user allowed this on`
