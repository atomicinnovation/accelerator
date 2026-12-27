---
type: "plan"
id: "2026-12-27-draft-adaz61-design-automation-daemon-macos-timeouts"
title: "Design-Automation Daemon macOS Timeouts Implementation Plan"
date: "2026-12-27T05:17:58+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:draft-adaz61"
parent: "work-item:draft-adaz61"
derived_from: ["codebase-research:2026-12-27-draft-adaz61-design-automation-daemon-macos-timeouts"]
relates_to: ["plan:2026-12-26-draft-p8yba0-design-automation-daemon-idle-timer"]
tags: ["design-automation", "playwright-daemon", "macos", "ci", "flakes"]
revision: "7e7aa5bc53e8d780e4528dce55a54af3decc322a"
repository: "accelerator"
last_updated: "2026-12-27T05:17:58+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Design-Automation Daemon macOS Timeouts Implementation Plan

## Overview

Two design-automation runtime tests ran out `node --test`'s 30 s timeout on a
3-CPU macOS runner (run 52048879165), with no record of what they waited on.
The research found the two timeouts were one event: each was its file's first
browser test, the two files run side by side, and both paid a Chromium cold
start at the same moment under release-guard's build pressure. It also found
that a timed-out test leaks its daemon and Chromium into the tests that follow.

This plan:

1. has the daemon record the phases of each request (received, browser launch
   began, launched, page ready, response sent);
2. runs every daemon test under a supervisor that fails before the
   `node --test` timeout naming the phase it waited on (start-up, cold start,
   command or reply), prints `server-stopped.json` and the daemon's stderr,
   and kills the daemon on that deadline or when the test is aborted;
3. bounds browser acquisition explicitly in the daemon, with a typed error;
4. warms Chromium once per lane, before either runtime suite starts, and logs
   how long it took, so the runner's first launch is no longer charged to a
   test's budget, and the two files no longer pay it together;
5. collects the macOS evidence that records the cause on the work item.

All paths below are relative to the repository root. `PLAYWRIGHT` stands for
`skills/design/inventory-design/scripts/playwright`.

## Current State Analysis

- `PLAYWRIGHT/lib/daemon.js:258-301` `ensurePage` runs `chromium.launch`
  (`:274-278`) with no `timeout`, so Playwright's 180 s default applies, then
  `newContext`, `newPage` and `interceptRequests`. Nothing records when any of
  this starts or ends.
- `PLAYWRIGHT/lib/daemon.js:622-650` arms the wall-clock backstop only once
  Chromium has launched (`onBrowserLaunched`), so the launch is bounded by
  nothing the daemon owns.
- `PLAYWRIGHT/lib/daemon.js:221-226` `respond()` is the single place a
  response is written, for both the operation and its backstop.
- `PLAYWRIGHT/lib/state.js` owns the state-directory files
  (`server-info.json`, `server-stopped.json`) and their atomic writes.
- `PLAYWRIGHT/daemon-runtime.test.js:27-112` and `PLAYWRIGHT/test-run.js:29-96`
  each carry their own copy of the test helpers: a temp directory, a forked
  daemon with an identity handoff, `send` (no deadline), and a start-up wait
  (10 s in daemon-runtime, 6 s in test-run). Each test kills its daemon only in
  a `finally` after its awaits, so a test `node --test` times out never reaches
  it: the abort of `t.signal` does not stop the body.
- daemon-runtime buffers daemon stderr and never prints it; test-run forwards
  it to the lane's stderr with a `[daemon]` prefix.
- `PLAYWRIGHT/lib/daemon-lifetime.test.js` already forks the real daemon
  against a fake browser (`lib/__fixtures__/playwright-that-evaluates-in-node`)
  whose launch can be slowed (`FAKE_PLAYWRIGHT_LAUNCH_MS`), whose
  `newContext` can be wedged, and whose `evaluate` runs an expression in Node,
  so a command can be made to never settle. A daemon that never listens can be
  had by withholding the identity handoff: `readIdentity`
  (`lib/identity-handoff.js`) blocks until the pipe's write end closes.
- `tasks/test/integration.py:425-473` runs the runtime lane as
  `node --test --test-reporter=tap test-run.js daemon-runtime.test.js`, with
  `node --test`'s defaults (concurrency 2 on 3 CPUs). Before it, the lane
  refuses any test body with a bare `return` (`tasks/test/design_automation.py:27-73`),
  finding bodies by the `test(`/`it(` openers only.
- `tasks/test/unit.py:120-175` runs `lib/*.test.js` as the runtime-free unit
  lane, with floors of 12 suites and 133 cases.
- `skills/design/inventory-design/PROTOCOL.md` "State Directory" and "Daemon
  Lifetime" document the state files and every bound; it says the daemon
  does not set Playwright's launch timeout.
- The launcher (`cli/design-adapters/src/state.rs`) reads only
  `server-info.json` and clears `server-stopped.json` before a spawn; it never
  reads any other file in the slot.

## Desired End State

- The daemon writes `request-phases.json` into its slot: the phases of the
  most recently accepted request, as epoch milliseconds, the response-sent
  time written before the response's bytes. A daemon removes a predecessor's
  record before it starts listening.
- Every test in `daemon-runtime.test.js` and `test-run.js` is declared through
  `daemonTest`, and every daemon it starts is supervised. A test whose daemon
  interaction does not complete fails 1 s before its `node --test` timeout
  with an error naming one of `start-up`, `cold start`, `command` or `reply`,
  carrying `server-stopped.json` if the daemon stopped, and the daemon's
  stderr. A daemon that exits during start-up, or whose connection drops,
  fails the test at once with the same diagnosis. The daemon is killed on the
  deadline, on the test's abort, and at the end of the test. The existing
  assertions are unchanged.
- Each test's first browser command reports its cold start as a TAP
  diagnostic (`# cold start <n> ms (launch <n> ms, page setup <n> ms)`), so
  every macOS run records the phase's durations.
- `ensurePage` is bounded by `ACCELERATOR_PLAYWRIGHT_BROWSER_ACQUISITION_MS`
  (default 180000 ms, today's effective launch bound). A launch or page setup
  that outlasts it answers `browser-acquisition-timeout`, and a browser that
  arrives late is closed.
- `test:integration:design-automation` warms Chromium once, before the
  runtime suites start, and prints the warm-up's cold start. A warm-up that
  fails is reported by phase and does not decide the lane.
- The work item records the phase and cause of the two failures with
  evidence, and later the post-merge check.

Verify with `mise run` (bare) exiting 0, and on macOS CI as set out in
Phase 5.

### Key Discoveries:

- Start-up completed in both failed tests: their start-up waits (10 s and
  6 s) would have thrown a code failure, not a timeout. So the 30 s went on a
  browser phase or the reply (research, "The phases each test passes
  through").
- The first browser test of each file is the slowest in every passing run
  (median 4.6 s against 2.9 s, maximum 8.7 s); before PP-1074 the same tests
  ran 10.6 to 16.8 s; here they passed 30 s. The slowdown hit both files at
  once and faded over about two minutes while other lanes ran normally.
- `PLAYWRIGHT/lib/daemon-lifetime.test.js:16-19` sets the timing vocabulary to
  follow: `TIMER_GRANULARITY_MS`, `CONTENTION_ALLOWANCE_MS = 5000`, lower
  bounds from daemon-recorded times, upper bounds with 5 s for contention.
- `node --test` reports TAP diagnostics as `# ` lines inside a test's block;
  `tap_counts` reads only the `^# (pass|fail|skipped) N$` summary lines, so a
  diagnostic beginning `cold start` cannot be mistaken for one.
- `test-integration` runs on `macos-latest` for every pull request
  (`.github/workflows/main.yml:113-119`), so a PR's own CI produces macOS
  evidence. macOS runners are scarce, and the CI experiment harness admits
  at most one macOS experiment job at a time and yields to real runs
  (`tasks/README.md`, "The budget").

## What We're NOT Doing

- No change to any `node --test` timeout, to the daemon's idle or wall-clock
  budgets, or to their defaults. The new acquisition bound's default equals
  the launch bound in force today.
- No `--test-concurrency=1` for the runtime lane. The warm-up takes the
  runner's first launch out of both files before they start; concurrency 1
  would cost 60 to 100 s of macOS lane time, and is revisited only if Phase
  5's evidence shows coinciding warm launches still fail.
- No change to how integration lanes are scheduled or to `main.yml`. A cause
  found there is recorded on the work item and handed to a new item under
  PP-1024.
- No shared daemon per file (research fix 5): it changes test isolation for a
  saving the warm-up mostly gives.
- Not fixing the dual-Chromium launch, nor refusing unknown commands before
  `ensurePage` (research fix 6): neither is reachable from these tests, and
  both stay follow-ups from PR #345.
- No change to the launcher. It never reads `request-phases.json`, and the
  daemon clears a stale one itself.
- No probe telling page-in pressure from a macOS first-execution scan. The
  fix does not depend on which it is.

## Implementation Approach

Requirement 1 first, as the work item orders it, in two phases: the daemon's
record (Phase 1), then the supervisor every daemon test runs under (Phase 2).
Together they are the first pull request; they make any recurrence
diagnosable whether or not the fix is right. Phases 3 and 4 are the second
pull request: the explicit acquisition bound, and the lane warm-up that is the
fix. Phase 5 gathers the macOS evidence and records the cause; Phase 4 merges
only once that evidence attributes the slow first browser command to the
cold start.

Every phase follows red, green, refactor. The daemon's behaviour is proven
against the fake browsers in `lib/__fixtures__`, so Chromium's speed never
enters a timing; the runtime suites prove the migration leaves their
assertions passing.

Each phase leaves `main` green on its own: Phase 1 adds a file nothing yet
reads; Phase 2 reads it; Phase 3 changes only the daemon's bound; Phase 4
adds a lane step.

## Phase 1: Record the phases of each request

### Overview

The daemon keeps a record of the most recently accepted request's phases in
its slot, so a reader can tell which phase a request is in, and how long each
took.

### Changes Required:

#### 1. The request-phase record

**File**: `PLAYWRIGHT/lib/request-phases.js` (new),
`PLAYWRIGHT/lib/request-phases.test.js` (new)

**Changes**: A small module owning the record's vocabulary on both sides.

- `requestPhaseRecorder({ stateDir, now = Date.now })` returns a recorder for
  one daemon, with `received(command)`, `browserLaunchBegan()`,
  `browserLaunched()`, `pageReady()` and `responseSent()`. `received` numbers
  the request (1-based, per daemon) and starts a fresh record; each method
  stamps its field and rewrites the record atomically through
  `state.js`'s `writeRequestPhases`.
- `phaseAwaited({ serverInfo, record, request })` classifies what a waiting
  client is waiting on, given the request number it expects:
  - no `serverInfo` → `start-up`;
  - a record for that request with `response_sent_at_ms` → `reply`;
  - with `browser_launch_began_at_ms` and no `page_ready_at_ms` →
    `cold start`;
  - otherwise (including no record yet for that request) → `command`.
- `coldStartOf(record)` returns `{ totalMs, launchMs, pageSetupMs }` for a
  record whose request acquired the browser, or `null`.

```js
export const PHASES = Object.freeze({
  START_UP: 'start-up',
  COLD_START: 'cold start',
  COMMAND: 'command',
  REPLY: 'reply',
});
```

Tests (red first), pure, no daemon: one per classification branch, the
stale-record case (a record for request 2 while request 3 is awaited is
`command`), `coldStartOf` for a warm request (`null`) and a cold one, and the
recorder writing a fresh record per request, numbering requests, and never
carrying a previous request's browser fields forward (checked through
`readRequestPhases` on a temp directory, with an injected `now`).

#### 2. The state file

**File**: `PLAYWRIGHT/lib/state.js`, `PLAYWRIGHT/lib/state.test.js`

**Changes**: `REQUEST_PHASES_FILE = 'request-phases.json'`,
`writeRequestPhases(stateDir, record)` (atomic, mode 0600, `protocol: 1`),
`readRequestPhases(stateDir)` (null when absent or unparseable, as
`readServerInfo`), and `removeRequestPhases(stateDir)`. Tests mirror the
existing ones for `server-info.json`.

#### 3. The daemon records its requests

**File**: `PLAYWRIGHT/lib/daemon.js`, `PLAYWRIGHT/lib/daemon-lifetime.test.js`

**Changes**:

- At start-up, after `ensureStateDir` and before listening, remove any
  `request-phases.json` a predecessor left.
- In the request handler, once the body parses (and with `command: null` when
  it does not), call `received(parsed.command)`.
- In `ensurePage`, stamp `browserLaunchBegan()` before `chromium.launch`,
  `browserLaunched()` after it, and `pageReady()` once `page` is set. A warm
  daemon stamps none of them.
- In `respond()`, stamp `responseSent()` immediately before `res.end`, only
  when this call is the one that answers (the existing `writableEnded`/
  `headersSent` guard), so the backstop and the operation cannot both stamp.
  Stamping before the bytes leave means a client that has its answer always
  finds it recorded.
- A failed write of the record is swallowed, as `writeServerStopped`'s is: a
  diagnostic must never fail a command.

Tests in `daemon-lifetime.test.js` (red first, against the fake browser),
each reading the record through `readRequestPhases`:

- a cold command's record holds received ≤ launch began ≤ launched ≤ page
  ready ≤ response sent, with launched − launch began ≥
  `FAKE_PLAYWRIGHT_LAUNCH_MS` − `TIMER_GRANULARITY_MS`;
- a warm command's record has no browser fields, and its request number is 2;
- a command that never settles has received and no response sent, while its
  client waits;
- a wall-clock-exceeded command records its response sent once (the
  backstop's), at or after the backstop;
- a daemon started over a slot holding a stale `request-phases.json` has
  removed it by the time `server-info.json` appears.

#### 4. Protocol documentation

**File**: `skills/design/inventory-design/PROTOCOL.md`

**Changes**: Under "State Directory", a `request-phases.json` subsection with
a field table matching `server-stopped.json`'s: `protocol`, `request`,
`command`, `received_at_ms`, `browser_launch_began_at_ms`,
`browser_launched_at_ms`, `page_ready_at_ms`, `response_sent_at_ms`. It is
diagnostic, describes the most recently accepted request only, and is never
read by the executor.

### Success Criteria:

#### Automated Verification:

- [ ] Unit lane passes, with the new suite counted:
      `mise run test:unit:design-automation`
- [ ] Runtime lane passes unchanged: `mise run test:integration:design-automation`
- [ ] Read-only checks pass: `mise run check`
- [ ] `mise run` exits 0

#### Manual Verification:

- [ ] A record read after a local runtime-lane test shows plausible launch
      and page-setup durations for a real Chromium.

---

## Phase 2: Supervise every daemon test

### Overview

One supervisor replaces both runtime suites' helpers. It bounds every daemon
interaction by a deadline 1 s inside the test's timeout, names the phase on
expiry or on a lost connection, prints the evidence, and never leaves a
daemon running. This completes Requirement 1.

### Changes Required:

#### 1. The supervisor

**File**: `PLAYWRIGHT/supervised-daemon.js` (new, beside
`runtime-preflight.js`; imports nothing from `node:test`, so the warm-up in
Phase 4 can use it outside the runner)

**Changes**: `superviseDaemons({ deadlineMs, signal, report, runtime, token,
idleMs, startUpMs, tmpPrefix }, exercise)` runs `exercise(supervisor)` and
settles with its result, or rejects:

- `supervisor.startDaemon(env, { withholdIdentity } = {})` makes a temp
  state directory, forks `run.js daemon` with the identity handoff (left
  open unwritten when `withholdIdentity` is set, which only the supervisor's
  own tests use), buffers its stderr, and waits for `server-info.json` for up
  to `startUpMs` (default 10000) within the deadline. It resolves to a
  `SupervisedDaemon`: `{ info, stateDir, pid, send(command, { via }),
  stderr(), signal(name) }`.
- `supervisor.tmpDir()` gives further temp directories (test-run's
  screenshot output roots), removed at the end as today (after 300 ms, never
  failing the test).
- `send` posts with the daemon's token to `via ?? info.url` (`via` is for the
  supervisor's own reply test), counting requests per daemon so it knows the
  request number it awaits. When the answer's record shows a cold start, it
  calls `report(`cold start ${totalMs} ms (launch ${launchMs} ms, page setup
  ${pageSetupMs} ms)`)`.
- Every wait races the deadline. On expiry the supervisor reads
  `server-info.json`, `request-phases.json` and `server-stopped.json`,
  classifies with `phaseAwaited`, rejects the pending wait with
  `DaemonDeadlinePassed` (`phase`, `deadlineMs`), then kills its daemons.
  Rejecting the wait is what lets the test body unwind, so its own `finally`
  blocks (fixture servers) run.
- A daemon that exits during start-up rejects at once with
  `DaemonStartUpFailed` (exit code or signal); a `send` whose connection
  fails rejects with `DaemonConnectionLost` carrying the transport error.
  Both name the phase the same way.
- All three errors share one message shape:

```text
daemon test deadline of 29000 ms passed while waiting on cold start:
request 2 (navigate) began launching Chromium 27412 ms ago and has not finished
server-stopped.json: {"protocol":1,"reason":"sigterm",...}
daemon stderr:
  ...
```

  `server-stopped.json: none` when the daemon has not stopped; the stderr
  block is omitted when empty.
- Killing a daemon sends SIGTERM, then SIGKILL after 3 s if it has not
  exited (the timer unreferenced). It happens on the deadline, on `signal`'s
  abort, and when `exercise` settles.

#### 2. The test declaration

**File**: `PLAYWRIGHT/daemon-test.js` (new)

**Changes**: `daemonTestsAgainst(config)` returns
`daemonTest(name, { timeout, ...options }, exercise)`, which registers
`test(name, { timeout, ...options }, t => superviseDaemons({ ...config,
deadlineMs: timeout - DIAGNOSIS_ALLOWANCE_MS, signal: t.signal, report:
message => t.diagnostic(message) }, exercise))`, with
`DIAGNOSIS_ALLOWANCE_MS = 1000`.

#### 3. The supervisor's own tests

**File**: `PLAYWRIGHT/lib/supervised-daemon.test.js` (new; in `lib/` so the
runtime-free unit lane discovers it), and a `goto`/`url` pair plus a `close`
log line added to
`PLAYWRIGHT/lib/__fixtures__/playwright-that-evaluates-in-node/node_modules/playwright-core/index.mjs`

**Changes**: Red first, each calling `superviseDaemons` directly against the
fake browser with `deadlineMs = 6000`, each `node:test` case's timeout leaving
at least `CONTENTION_ALLOWANCE_MS` beyond the deadline. Each asserts the
rejection's `phase`, that it arrived no earlier than `deadlineMs −
TIMER_GRANULARITY_MS` after the call, and no later than `deadlineMs +
CONTENTION_ALLOWANCE_MS`:

- a daemon whose identity handoff is withheld → `start-up`;
- a launch that never returns (`FAKE_PLAYWRIGHT_LAUNCH_MS: '600000'`) →
  `cold start`, its message naming the request and command;
- a command that never settles (`new Promise(() => {})` after a warm-up
  command) → `command`;
- a response withheld by a relay (a TCP server in the test that forwards the
  request to the daemon and discards the answer), sent with `via` → `reply`;
- a daemon SIGTERMed while its reply is withheld → the deadline's message
  contains its `server-stopped.json` with `"reason":"sigterm"`;
- a daemon SIGTERMed during a launch that never returns → rejects with
  `DaemonConnectionLost` before the deadline, naming `cold start` and
  carrying `server-stopped.json`;
- a daemon that exits during start-up (a malformed identity) →
  `DaemonStartUpFailed`, naming `start-up`, with its stderr;
- aborting `signal` mid-command, and passing the deadline, each leave no
  daemon process: `process.kill(pid, 0)` throws within
  `CONTENTION_ALLOWANCE_MS`;
- a cold command reports one `cold start` diagnostic whose launch is at least
  `FAKE_PLAYWRIGHT_LAUNCH_MS − TIMER_GRANULARITY_MS`, and a warm one reports
  none.

#### 4. Migrate the runtime suites

**File**: `PLAYWRIGHT/daemon-runtime.test.js`, `PLAYWRIGHT/test-run.js`

**Changes**: Each declares its tests through its own `daemonTest`:

```js
const daemonTest = daemonTestsAgainst({
  runtime: requireRuntime,
  token: TEST_TOKEN,
  idleMs: 20000,
  startUpMs: 10000,
  tmpPrefix: 'daemon-runtime-',
});
```

test-run keeps its own values (`idleMs: 10000`, `startUpMs: 6000`, its
token and prefix, and `ACCELERATOR_PLAYWRIGHT_STATE_DIR` in each daemon's
environment), so no start-up budget changes. Each test body becomes
`async daemons => { const daemon = await daemons.startDaemon(env); … }`,
with `send(info.url, …)` becoming `daemon.send(…)` and `ctx.stderr()`
becoming `daemon.stderr()`. The local `withTmpDir`, `forkDaemon`/
`spawnDaemon`, `send`, `waitForInfo`, `withDaemon` and every
`finally { child.kill(…) }` go; `withServer`, `withFixtureServer` and the
fixtures stay. Every assertion, timeout and environment value stays as it
is. test-run's daemons no longer forward stderr live; it appears in the
failure output instead.

#### 5. The lane's guards recognise the declaration

**File**: `tasks/test/design_automation.py`,
`tests/unit/tasks/test_design_automation_bare_returns.py` (new; the guard has
no unit test today), `tasks/test/unit.py`

**Changes**: `_test_callback_ranges` matches `daemonTest(` as an opener
beside `test(` and `it(`, so the bare-return guard still scans every runtime
test body. Pytest cases, red first: a bare `return` inside a `daemonTest`
body is reported, as one inside a `test` body is, and a helper's return
outside any body is not. Raise the unit lane's floors to the new suite and case
totals the lane reports.

### Success Criteria:

#### Automated Verification:

- [ ] Supervisor tests pass: `mise run test:unit:design-automation`
- [ ] Runtime suites pass with assertions unchanged:
      `mise run test:integration:design-automation`
- [ ] Guard test passes: `mise run test:unit:tasks`
- [ ] Read-only checks pass: `mise run check`
- [ ] `mise run` exits 0

#### Manual Verification:

- [ ] The lane's TAP on macOS CI shows a `# cold start …` line under each
      test's first browser command.
- [ ] A runtime test locally edited to wait on a hung command (not
      committed) fails in about 29 s naming `command`, and leaves no
      `chrome-headless-shell` process behind.

---

## Phase 3: Bound browser acquisition in the daemon

### Overview

A cold start that stalls answers with a typed, named error from the daemon
itself, rather than running on for Playwright's inherited 180 s and then
the page setup's unbounded tail.

### Changes Required:

#### 1. The acquisition budget

**File**: `PLAYWRIGHT/lib/daemon.js`, `PLAYWRIGHT/lib/daemon-lifetime.test.js`,
`PLAYWRIGHT/lib/daemon.test.js`

**Changes**:

- `BROWSER_ACQUISITION_MS` from `ACCELERATOR_PLAYWRIGHT_BROWSER_ACQUISITION_MS`,
  default 180000, clamped to `WALL_CLOCK_CEILING` with a stderr warning as the
  wall clock is.
- `chromium.launch` receives `timeout: BROWSER_ACQUISITION_MS`, and the whole
  of `ensurePage` (launch, context, page, interception) races a timer for the
  same budget, started before the launch.
- On expiry the command answers:

```js
makeError({
  error: 'browser-acquisition-timeout',
  message: `Chromium was not ready within the ${BROWSER_ACQUISITION_MS}ms browser acquisition budget.`,
  category: 'browser',
  retryable: true,
  details: { budget_ms: BROWSER_ACQUISITION_MS, stage },
})
```

  with `stage` `launch` or `page-setup`. A browser whose launch resolves after
  the expiry is closed on arrival; one launched before it is discarded as
  `discardBrowser` does today. The next command launches afresh.

Tests (red first, fake browsers, budget 1000 ms): a launch slower than the
budget answers `browser-acquisition-timeout` with `stage: 'launch'`, its
record's response-sent − received ≥ the budget − `TIMER_GRANULARITY_MS` and
the answer within budget + `CONTENTION_ALLOWANCE_MS`; a wedged `newContext`
with a wall clock longer than the budget answers with `stage: 'page-setup'`;
the late browser's `close` is logged; the following command succeeds; the
launch options carry `timeout` (`playwright-that-records-its-launch`).

#### 2. Protocol documentation

**File**: `skills/design/inventory-design/PROTOCOL.md`

**Changes**: Replace "Launching Chromium is bounded by Playwright's launch
timeout, which the daemon does not set" with the acquisition budget, its
variable, default, coverage and envelope, and add `browser-acquisition-timeout`
wherever the error codes are listed.

### Success Criteria:

#### Automated Verification:

- [ ] `mise run test:unit:design-automation` passes
- [ ] `mise run test:integration:design-automation` passes
- [ ] `mise run check` passes
- [ ] `mise run` exits 0

#### Manual Verification:

- [ ] None beyond the automated tests.

---

## Phase 4: Warm Chromium once per lane

### Overview

The runtime lane pays the runner's first Chromium launch once, alone, before
either suite starts, outside every test's budget, and prints what it cost.
The two files then start on a browser whose binary has already been run.

### Changes Required:

#### 1. The warm-up

**File**: `PLAYWRIGHT/browser-warm-up.js` (new), `PLAYWRIGHT/warm-up-browser.js`
(new, the lane's entry point), `PLAYWRIGHT/lib/browser-warm-up.test.js` (new),
`PLAYWRIGHT/lib/__fixtures__/playwright-whose-first-launch-is-slow/` (new)

**Changes**:

- `warmUpBrowser({ runtime, deadlineMs })` supervises one daemon, sends
  `navigate` to `about:blank`, and resolves to the cold start from its
  record; the daemon is stopped afterwards. A failure rejects with the
  supervisor's named error.
- `warm-up-browser.js` calls it with `requireRuntime()` and
  `WARM_UP_DEADLINE_MS = 120000`, prints
  `design-automation: Chromium warm-up: cold start <n> ms (launch <n> ms, page setup <n> ms)`
  and exits 0, or prints the named error and exits 1.
- The fixture's first launch for a given `FAKE_PLAYWRIGHT_MARKER_DIR` sleeps
  `FAKE_PLAYWRIGHT_FIRST_LAUNCH_MS` and leaves a marker; later launches are
  immediate. It otherwise behaves as `playwright-that-evaluates-in-node`.

Tests, red first. The module is first created exporting a `warmUpBrowser`
that does nothing, so the red failure is the behaviour, not an import error:

- with a slow first launch of 11000 ms, a supervised daemon test that follows
  `warmUpBrowser` answers its first browser command within a 6000 ms
  deadline; against the no-op warm-up it fails naming `cold start` (the
  failure that shows the fix);
- the warm-up's reported launch is at least the slow first launch −
  `TIMER_GRANULARITY_MS`;
- a warm-up whose launch never returns rejects naming `cold start` within its
  deadline + `CONTENTION_ALLOWANCE_MS`, leaving no daemon running.

#### 2. The lane runs it

**File**: `tasks/test/integration.py`,
`tests/unit/tasks/test_design_automation_runtime_trees.py`

**Changes**: `design_automation` runs `node <PLAYWRIGHT>/warm-up-browser.js`
with the runtime trees' environment after the bare-return guard and before
`node --test`, with `warn=True`. Exit 0 lets its line stand; otherwise the
task prints `design-automation: the Chromium warm-up did not complete (see
above); the suites run on a cold browser` and runs the suites anyway: the
suites, each now diagnosable, decide the lane. Filtered runs warm up too.

Pytest cases, red first: the warm-up runs before `node --test`, with the
same trees environment; a failed warm-up still runs the suites and the
lane's verdict is theirs. The existing cases whose `side_effect` lists each
`context.run` result gain the warm-up's result.

### Success Criteria:

#### Automated Verification:

- [ ] `mise run test:unit:design-automation` passes
- [ ] `mise run test:unit:tasks` passes
- [ ] `mise run test:integration:design-automation` passes and prints the
      warm-up line
- [ ] `mise run check` passes
- [ ] `mise run` exits 0

#### Manual Verification:

- [ ] On macOS CI, the warm-up line precedes the suites, and the first
      browser test of each file reports a cold start close to the later
      tests' rather than the 4.6 s median first-launch penalty.
- [ ] Local lane time grows by no more than the warm-up's printed duration
      plus about a second.

---

## Phase 5: Show it on macOS and record the cause

### Overview

Establish from evidence which phase the slow first browser commands wait on
and why, decide Phase 4's merge on it, and record the cause, the runs, and
later the post-merge check on the work item. macOS runners are scarce, so
the evidence comes first from jobs that run anyway.

### Changes Required:

#### 1. Evidence from jobs that run anyway

- The first pull request (Phases 1 and 2) and every macOS `test-integration`
  job after it carry `# cold start` lines for every test. From each job's
  log, tabulate the cold start, launch and page-setup durations of each
  file's first browser test and of the later ones, with the job's run id.
- Read run 52048879165 again only for what it holds; it cannot separate the
  phases.

#### 2. A run under contention, only if needed

If fewer than 10 macOS jobs with Requirement 1's output exist within a few
days of its merge, run one experiment from a workspace at `main@origin`
after the merge, through the harness only:

```bash
mise run ci-experiment:push -- --slug adaz61-cold-start-macos \
  --base main@origin --candidate main@origin \
  --job test-integration --os macos-latest --repetitions 10
```

Never pass `--save-caches`. The push honours the budget gate (one macOS
experiment job at a time, yielding to real runs); re-run the same command
to resume. Record the slug in `meta/measurements/PP-1014-experiment-ledger.md`.

#### 3. The decision

- If the first browser tests' durations are dominated by their cold start
  (launch or page setup), or a later failure names `cold start`, record on
  the work item: phase `cold start`, cause "the runner's first Chromium
  launches, paid by two test files at once inside per-test budgets, under
  release-guard's build pressure", with the run ids and table. Phase 4 then
  merges with the second pull request.
- If a failure, or the durations, name `command` or `reply`, record that
  cause instead, do not merge Phase 4, and hand the cause to a sibling item
  under PP-1024, as the work item's Assumptions direct. Phase 3 merges
  either way.
- If 40 macOS `test-integration` jobs after Requirement 1 merges neither
  show a failure nor attribute the slow first commands, record "not
  reproduced" with the runs checked and return the rest of the item to
  PP-1024.

#### 4. The post-merge check

After Phase 4 merges, list the next 20 macOS `test-integration` jobs (pull
requests, `main`, experiments) on the work item, with any daemon-test
failure and its named phase. A failure whose phase matches a cause handed to
another item is listed and not counted. Note whether PP-1022 changed
release-guard's macOS builds in that window.

### Success Criteria:

#### Automated Verification:

- [ ] `accelerator corpus frontmatter validate --file meta/work/drafts/draft-adaz61-stop-the-design-automation-daemon-tests-timing-out-on-macos.md`
      passes after each update to the work item.

#### Manual Verification:

- [ ] The work item records the phase, the cause and the evidence runs.
- [ ] The second pull request's macOS jobs pass, showing the warm-up line.
- [ ] The post-merge list of 20 jobs is recorded.

---

## Testing Strategy

### Unit Tests:

- `lib/request-phases.test.js`: classification of every phase, stale
  records, cold-start arithmetic, the recorder's numbering and fresh records.
- `lib/daemon-lifetime.test.js`: the daemon's record against the fake
  browser (cold, warm, hung, backstopped, stale at start-up), and the
  acquisition budget.
- `lib/supervised-daemon.test.js`: each phase made to hang and named before
  the deadline, the stop record and stderr in the output, a lost connection,
  a failed start-up, no daemon left after an abort or a deadline, cold-start
  reports.
- `lib/browser-warm-up.test.js`: a slow first launch absorbed by the warm-up
  and, without it, named as `cold start`.
- pytest: the bare-return guard sees `daemonTest` bodies; the lane warms up
  before the suites and lets them decide.

All timings use lower bounds from times the daemon records and upper bounds
with `CONTENTION_ALLOWANCE_MS` (5 s) for contention.

### Integration Tests:

- `test:integration:design-automation`: every runtime test passes under the
  supervisor with their assertions unchanged, after the warm-up.

### Manual Testing Steps:

1. Run `mise run test:integration:design-automation` locally and read the
   warm-up line and the `# cold start` diagnostics.
2. Temporarily make one runtime test await a never-settling `evaluate`;
   confirm it fails at about its timeout − 1 s naming `command`, and that
   `pgrep chrome-headless-shell` is empty afterwards. Revert.
3. On the second pull request's macOS job, compare the first browser test's
   cold start in each file with the later tests'.

## Performance Considerations

- The record costs one small atomic write per phase: two per warm command,
  five per cold one.
- The warm-up adds one Chromium cold start to the lane, about 3 to 5 s on a
  passing macOS run, against the 60 to 100 s that `--test-concurrency=1`
  would cost.
- Each runtime test's effective budget shrinks by the 1 s diagnosis
  allowance; nothing observed runs within 1 s of a timeout without failing.

## Migration Notes

- A daemon started by an older plugin never writes `request-phases.json`;
  the executor ignores the file, so mixed versions are harmless. A new daemon
  removes a stale one at start-up.
- `ACCELERATOR_PLAYWRIGHT_BROWSER_ACQUISITION_MS` is new and defaults to
  today's effective launch bound, so no configured environment changes
  behaviour, except that page setup now counts against the same 180 s.

## References

- Original work item: `meta/work/drafts/draft-adaz61-stop-the-design-automation-daemon-tests-timing-out-on-macos.md`
- Research: `meta/research/codebase/2026-12-27-draft-adaz61-design-automation-daemon-macos-timeouts.md`
- Previous plan: `meta/plans/2026-12-26-draft-p8yba0-design-automation-daemon-idle-timer.md`
- PR #345 review: `meta/reviews/prs/345-review-1.md`
- Fake-browser harness to follow: `PLAYWRIGHT/lib/daemon-lifetime.test.js:107-187`
- CI experiment harness: `tasks/README.md`, "The ci-experiment namespace"

## Decision Log

### D1: A record of the latest request, not a history

`request-phases.json` holds only the most recently accepted request. The
tests send one command at a time per daemon, so the latest record is the one
a waiting test needs; a bounded file needs no rotation in a production slot
that lives for a whole session. Request numbers tell a stale record from the
awaited one.

### D2: Response sent is stamped before the bytes

Stamping in `respond()` before `res.end`, rather than on `finish`, orders the
record before the client can have the answer, so a test never sees a reply
with no record of it. The cost is that a write failing after the stamp would
read as `reply`; a failed loopback write already fails the client's
connection, which the supervisor reports as a lost connection.

### D3: Cold start spans launch and page setup

The work item names four phases. Page setup (`newContext`, `newPage`,
interception) belongs to acquiring the browser, so it counts as `cold start`;
the record keeps the launch and page setup apart, and the failure message
and diagnostics print both.

### D4: A shared supervisor, declared through `daemonTest`

One module serves both suites, so every daemon test gains the deadline and
the leak fix at once and the two copies of the helpers cannot drift. The
declaration carries the test's timeout, which `node:test` does not expose to
a body, so the deadline follows it. The bare-return guard learns the new
opener rather than losing sight of the bodies.

### D5: A 1 s diagnosis allowance

The deadline is the test's timeout less 1 s. Reading three small files and
killing a process takes milliseconds; both timers live in the same process
and the supervisor's is due first, so a busy event loop delays both alike.
A larger allowance would shrink short tests' budgets (the idle-shutdown test
has 5 s) for no gain.

### D6: Each suite keeps its own start-up budget

test-run keeps 6 s and daemon-runtime 10 s, so migrating changes no budget
and needs no evidence under the work item's rule.

### D7: The warm-up runs in the lane task, once, and never decides the lane

A `before` hook in each file would still launch twice at once. A step in the
lane's own task runs once, before both files, which is inside the lane
rather than its scheduling. Its 120 s deadline bounds a step that did not
exist, not a test, so it is not a raised budget. A failed warm-up must not
fail a lane whose tests might pass; the suites, now diagnosable, decide.

### D8: The acquisition bound keeps today's value

180 s is Playwright's default launch timeout, the bound in force today, so
making it explicit raises nothing and needs no evidence. Lowering it is not
justified: the observed tail exceeds 30 s. Its value to this item is the
named error and the closing of a late browser; the tests rely on the
supervisor's deadline, not on it.

### D9: Evidence from runs that happen anyway, then one bounded experiment

macOS runners are scarce, and every pull request already runs macOS
integration. A single A/A experiment of at most 10 repetitions on `main`
fills any shortfall, through `ci-experiment:push` only and without
`--save-caches`. It counts toward the work item's 40-job window.

### D10: Two pull requests

Phases 1 and 2 (Requirement 1) land first, as the work item's Dependencies
anticipate. Phases 3 and 4 follow in a second pull request; Phase 4 merges
on Phase 5's decision.
