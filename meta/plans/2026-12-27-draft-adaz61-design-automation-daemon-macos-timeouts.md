---
type: "plan"
id: "2026-12-27-draft-adaz61-design-automation-daemon-macos-timeouts"
title: "Design-Automation Daemon macOS Timeouts Implementation Plan"
date: "2026-12-27T05:17:58+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:PP-1080"
parent: "work-item:PP-1080"
derived_from: ["codebase-research:2026-12-27-draft-adaz61-design-automation-daemon-macos-timeouts"]
relates_to: ["plan:2026-12-26-draft-p8yba0-design-automation-daemon-idle-timer"]
tags: ["design-automation", "playwright-daemon", "macos", "ci", "flakes"]
revision: "7e7aa5bc53e8d780e4528dce55a54af3decc322a"
repository: "accelerator"
last_updated: "2026-12-27T23:30:00+00:00"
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
   began, launched, page ready, response sent), keyed by a request id the
   client sends;
2. runs every daemon test under a supervisor that fails before the
   `node --test` timeout naming the phase it waited on (`start-up`,
   `cold-start`, `command` or `reply`), prints `server-stopped.json` and the
   daemon's stderr, and kills the daemon on that deadline, when the test is
   aborted, and when the test ends;
3. bounds browser acquisition explicitly in the daemon, with a typed error,
   and gives each span of a cold command exactly one bound;
4. warms Chromium once per lane, before either runtime suite starts, and logs
   how long it took, so the runner's first launch is no longer charged to a
   test's budget, and the two files no longer pay it together;
5. collects the macOS evidence that records the cause on the work item.

All paths below are relative to the repository root. `PLAYWRIGHT` stands for
`skills/design/inventory-design/scripts/playwright`.

## Current State Analysis

- `PLAYWRIGHT/lib/daemon.js:258-301` `ensurePage` runs `chromium.launch`
  (`:274-278`) with no `timeout`, so Playwright's 180 s default applies, then
  `newContext`, `newPage` and `interceptRequests`, assigning the shared
  `browser` and `page` as it goes. Nothing records when any of this starts or
  ends.
- `PLAYWRIGHT/lib/daemon.js:622-650` arms the wall-clock backstop only once
  Chromium has launched (`onBrowserLaunched`), so the launch is bounded by
  nothing the daemon owns, and page setup is bounded by the wall clock alone.
- `PLAYWRIGHT/lib/daemon.js:221-226` `respond()` writes the operation's and the
  backstop's responses, guarded so only one answers. Two paths bypass it: the
  authentication refusal (`:600-605`, before the request is accepted) and the
  invalid-JSON reply (`:612-620`, after it is accepted).
- `PLAYWRIGHT/lib/daemon.js:129-158` `shutdown()` writes `server-stopped.json`,
  removes `server-info.json`, awaits `browser.close()`, then exits when
  `server.close` completes or 3 s later. An open request socket holds
  `server.close`, and a `browser.close()` that never settles means the 3 s
  fallback is never armed.
- `PLAYWRIGHT/lib/state.js` owns the state-directory files
  (`server-info.json`, `server-stopped.json`) and their atomic writes.
- `PLAYWRIGHT/daemon-runtime.test.js:27-112` and `PLAYWRIGHT/test-run.js:29-96`
  each carry their own copy of the test helpers: a temp directory, a forked
  daemon with an identity handoff, `send` (no deadline), and a start-up wait
  (10 s in daemon-runtime, 6 s in test-run). test-run also sets
  `ACCELERATOR_PLAYWRIGHT_STATE_DIR` to the daemon's state directory. Each
  test kills its daemon only in a `finally` after its awaits, so a test
  `node --test` times out never reaches it: the abort of `t.signal` does not
  stop the body.
- daemon-runtime buffers daemon stderr and never prints it; test-run forwards
  it to the lane's stderr with a `[daemon]` prefix.
- `PLAYWRIGHT/lib/daemon-lifetime.test.js` already forks the real daemon
  against a fake browser (`lib/__fixtures__/playwright-that-evaluates-in-node`)
  whose launch can be slowed (`FAKE_PLAYWRIGHT_LAUNCH_MS`, every launch),
  whose `newContext` can be wedged (every context), and whose `evaluate` runs
  an expression in Node, so a command can be made to never settle. A daemon
  that never listens can be had by withholding the identity handoff:
  `readIdentity` (`lib/identity-handoff.js`) blocks until the pipe's write end
  closes. Its timing constants (`TIMER_GRANULARITY_MS`,
  `CONTENTION_ALLOWANCE_MS`) are local to the file.
- `tasks/test/integration.py:425-473` runs the runtime lane as
  `node --test --test-reporter=tap test-run.js daemon-runtime.test.js`, with
  `node --test`'s defaults (concurrency 2 on 3 CPUs). Before it, the lane
  refuses any test body with a bare `return` (`tasks/test/design_automation.py:27-73`),
  finding bodies by the `test(`/`it(` openers only; `\btest\s*\(` does not
  match `daemonTest(`, and a suite with no recognised body passes silently.
- `tasks/test/unit.py:120-175` runs `lib/*.test.js` as the runtime-free unit
  lane, with floors of 12 suites and 133 cases.
- `skills/design/inventory-design/PROTOCOL.md` "State Directory", "Daemon
  Lifetime", "Cross-cutting Error Codes" and "Environment Variables" document
  the state files, every bound and every variable; they say the daemon does
  not set Playwright's launch timeout and that the wall clock charges page
  setup.
- The launcher (`cli/design-adapters/src/state.rs`) reads only
  `server-info.json` and clears `server-stopped.json` before a spawn; it never
  reads any other file in the slot.

## Desired End State

- The daemon writes `request-phases.json` into its slot: the phases of the
  most recently accepted request, as epoch milliseconds, with the request id
  the client sent (`x-accelerator-request-id`, or `null`), the response-sent
  time written before the response's bytes. Every accepted request that is
  answered carries a response-sent time. A daemon removes a predecessor's
  record before it starts listening. A failed write never fails a command and
  leaves one line on the daemon's stderr.
- Every test in `daemon-runtime.test.js` and `test-run.js` is declared through
  `daemonTest`, and every daemon it starts is supervised. A test whose daemon
  interaction does not complete fails 1 s before its `node --test` timeout
  with an error naming one of `start-up`, `cold-start`, `command` or `reply`,
  carrying `server-stopped.json` if the daemon stopped, and the daemon's
  stderr. A daemon that exits during start-up, or whose connection drops,
  fails the test at once with the same diagnosis. The test settles at the
  deadline without waiting for its daemons to exit; the daemons are killed on
  the deadline, on the test's abort, and at the end of the test, and a daemon
  that ignores SIGTERM is SIGKILLed before the test process exits. The
  existing assertions are unchanged.
- Each test's first browser command reports its cold start as a TAP
  diagnostic (`# cold start <n>ms (launch <n>ms, page setup <n>ms)`), so
  every macOS run records the phase's durations.
- `ensurePage` is bounded by `ACCELERATOR_PLAYWRIGHT_BROWSER_ACQUISITION_MS`
  (default 180000 ms, today's effective launch bound). A launch or page setup
  that outlasts it answers `browser-acquisition-timeout`; the abandoned
  attempt closes only the browser it launched and touches no shared state.
  The wall clock is armed once the page is ready, so acquisition owns the
  cold start and the wall clock owns the operation.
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
- `shutdown()` removes `server-info.json` for every stop reason, so its
  absence cannot tell a daemon that never started from one that stopped.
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
  the launch bound in force today; page setup moves from the wall clock's
  bound to the acquisition bound (see Migration Notes).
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
- No change to `daemon-lifetime.test.js`'s own harness: it needs raw
  pipelined and abandoned requests the supervisor deliberately does not
  offer.
- No probe telling page-in pressure from a macOS first-execution scan. The
  fix does not depend on which it is.

## Implementation Approach

Requirement 1 first, as the work item orders it, in two phases: the daemon's
record (Phase 1), then the supervisor every daemon test runs under (Phase 2).
Together they are the first pull request; they make any recurrence
diagnosable whether or not the fix is right. Phase 3, the explicit
acquisition bound, is the second pull request and merges whatever the
evidence shows. Phase 4, the lane warm-up that is the fix, is the third, and
merges only once Phase 5's evidence attributes the slow first browser command
to the cold start.

Every phase follows red, green, refactor. The daemon's behaviour is proven
against the fake browsers in `lib/__fixtures__`, so Chromium's speed never
enters a timing; the runtime suites prove the migration leaves their
assertions passing.

Each phase leaves `main` green on its own: Phase 1 adds a file nothing yet
reads; Phase 2 reads it; Phase 3 changes only the daemon's bounds; Phase 4
adds a lane step. Every phase that adds unit-lane suites or cases raises
`tasks/test/unit.py`'s floors to the totals the lane then reports.

The client-side harness lives at the `PLAYWRIGHT` root beside
`runtime-preflight.js`, not in `lib/`, which stays the daemon's runtime
modules; the harness's own tests live in `lib/` only because that is what the
unit lane discovers (D11).

## Phase 1: Record the phases of each request

### Overview

The daemon keeps a record of the most recently accepted request's phases in
its slot, so a reader can tell which phase a request is in, and how long each
took.

### Changes Required:

#### 1. The request-phase recorder

**File**: `PLAYWRIGHT/lib/request-phases.js` (new),
`PLAYWRIGHT/lib/request-phases.test.js` (new)

**Changes**: The daemon's side of the record.

- `requestPhaseRecorder({ stateDir, now = Date.now, warn })` returns a
  recorder for one daemon. `received(command, requestId)` starts a fresh
  record and returns that request's handle, with `browserLaunchBegan()`,
  `browserLaunched()`, `pageReady()`, `responseSent()` and `abandon()`. Each
  stamp rewrites the record atomically through `state.js`'s
  `writeRequestPhases`, and is a no-op once a newer request has been
  received or the handle has been abandoned, so a late handler or an
  abandoned acquisition cannot stamp another request's record. A failed
  write is swallowed; the first one calls `warn` once (the daemon passes a
  stderr writer).

Tests (red first), on a temp directory with an injected `now`, read back
through `readRequestPhases`: a fresh record per request carrying its id and
command, never carrying a previous request's browser fields forward; a
failing write (a directory named `request-phases.json`) throws nothing and
warns exactly once across several writes; a handle stamps until abandoned
or superseded by a newer request, and not after.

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
  `request-phases.json` a predecessor left; a removal that fails is
  swallowed with the recorder's one warning.
- `REQUEST_ID_HEADER = 'x-accelerator-request-id'` sits beside `TOKEN_HEADER`
  in `lib/errors.js`, shared by the daemon and the supervisor.
- In the request handler, once the request is accepted and its body read,
  take the request's handle from
  `received(parsed?.command ?? null, requestIdOf(req))`, where
  `requestIdOf` takes the `REQUEST_ID_HEADER` value when it is 1 to 64
  characters of `[A-Za-z0-9._-]`, and `null` otherwise.
- The invalid-JSON reply goes through `respond(res, 400, err)`, so every
  accepted request is answered in one place.
- `ensurePage` receives the handle and stamps `browserLaunchBegan()` before
  `chromium.launch`, `browserLaunched()` after it, and `pageReady()` once
  `page` is set. A warm daemon stamps none of them.
- `respond()` receives the handle and stamps `responseSent()` immediately
  before `res.end`, only
  when this call is the one that answers (the existing `writableEnded`/
  `headersSent` guard), so the backstop and the operation cannot both stamp.

Tests in `daemon-lifetime.test.js` (red first, against the fake browser),
each reading the record through `readRequestPhases`:

- a cold command's record holds received ≤ launch began ≤ launched ≤ page
  ready ≤ response sent, with launched − launch began ≥
  `FAKE_PLAYWRIGHT_LAUNCH_MS` − `TIMER_GRANULARITY_MS`; the record is read
  once, synchronously, the moment the client has its answer, and already
  holds `response_sent_at_ms`;
- a request carrying `x-accelerator-request-id` records it, including a
  64-character id; one without, or with an empty, a 65-character or a
  `/`-bearing id, records `null`;
- a warm command's record has no browser fields;
- a command that never settles has received and no response sent, while its
  client waits;
- a wall-clock-exceeded command records its response sent at or after the
  backstop; with `FAKE_PLAYWRIGHT_CLOSE_NEVER_SETTLES` keeping the daemon
  alive in its shutdown, and the operation settling shortly after the
  backstop, the recorded time read when the client has the backstop's answer
  is unchanged once the operation has settled (the test then SIGKILLs the
  daemon);
- an invalid-JSON body is answered 400 and its record has a response-sent
  time;
- with the record made unwritable after `server-info.json` appears (a
  directory named `request-phases.json`), a cold and a warm command both
  answer successfully, and the daemon's stderr carries one warning;
- a daemon started over a slot holding a stale `request-phases.json` has
  removed it by the time `server-info.json` appears; one started over a slot
  where `request-phases.json` is a directory still starts, answers a
  command, and warns once.

Raise the unit lane's floors to the totals it now reports.

#### 4. Protocol documentation and changelog

**File**: `skills/design/inventory-design/PROTOCOL.md`, `CHANGELOG.md`

**Changes**: Under "State Directory", a `request-phases.json` subsection with
a field table in the style of `server-stopped.json`'s, each row with its
meaning: `protocol`, `request_id` (the client's `x-accelerator-request-id`,
or `null`), `command`, `received_at_ms`, `browser_launch_began_at_ms`,
`browser_launched_at_ms`, `page_ready_at_ms` (the three browser fields
absent on a request that found the browser ready), `response_sent_at_ms`
(stamped before the response's bytes are written). It is diagnostic,
describes the most recently accepted request only, is removed by the daemon
itself before it listens, and is never read by the executor. Document the
optional, diagnostic `X-Accelerator-Request-Id` header in a paragraph after
the "Request Envelope" table: 1 to 64 characters of `[A-Za-z0-9._-]`,
anything else recorded as `null`. `CHANGELOG.md` `[Unreleased]` "Added": the diagnostic file and the
optional header.

`FAKE_PLAYWRIGHT_CLOSE_NEVER_SETTLES` is added to
`playwright-that-evaluates-in-node` in this phase, for the test above.

### Success Criteria:

#### Automated Verification:

- [x] Unit lane passes, with the new suite counted and floors raised:
      `mise run test:unit:design-automation`
- [x] Runtime lane passes unchanged: `mise run test:integration:design-automation`
- [x] Read-only checks pass: `mise run check`
- [x] `mise run` exits 0

#### Manual Verification:

- [x] A record read after a local runtime-lane test shows plausible launch
      and page-setup durations for a real Chromium.

---

## Phase 2: Supervise every daemon test

### Overview

One supervisor replaces both runtime suites' helpers. It bounds every daemon
interaction by a deadline 1 s inside the test's timeout, names the phase on
expiry or on a lost connection, prints the evidence, and never leaves a
daemon running. This completes Requirement 1.

### Changes Required:

#### 1. Diagnosing a wait

**File**: `PLAYWRIGHT/request-phase-diagnosis.js` (new),
`PLAYWRIGHT/lib/request-phase-diagnosis.test.js` (new)

**Changes**: The reader's side of the record, pure.

```js
export const PHASES = Object.freeze({
  START_UP: 'start-up',
  COLD_START: 'cold-start',
  COMMAND: 'command',
  REPLY: 'reply',
});
```

- `phaseAwaited({ startedUp, record, requestId })` classifies what a waiting
  client is waiting on:
  - `startedUp` false → `start-up`;
  - a record for `requestId` with `response_sent_at_ms` → `reply`;
  - with `browser_launch_began_at_ms` and no `page_ready_at_ms` →
    `cold-start`;
  - otherwise (including no record, or a record for another request) →
    `command`.
- `coldStartOf(record, requestId)` returns `{ totalMs, launchMs,
  pageSetupMs }` for a record of that request which completed acquiring the
  browser (launch began, launched and page ready all present), or `null`.
- `describeColdStart(coldStart)` renders
  `cold start <n>ms (launch <n>ms, page setup <n>ms)`, the one wording used
  by the TAP diagnostic and the warm-up line.

Tests (red first): one per classification branch; a stale record (another
request's id) is `command`; a started daemon whose record shows a launch
began is `cold-start` whatever the slot's `server-info.json` says;
`coldStartOf` for a warm record, a launch-began-only record, a
launched-but-not-page-ready record and another request's cold record (each
`null`) and a cold one; one case
classifies a record written by the real `requestPhaseRecorder`, so the two
modules cannot disagree on field names; `describeColdStart`'s wording.

#### 2. The supervisor

**File**: `PLAYWRIGHT/supervised-daemon.js` (new; imports nothing from
`node:test`, so the warm-up in Phase 4 can use it outside the runner),
`PLAYWRIGHT/lib/__fixtures__/test-timing.js` (new)

**Changes**: `superviseDaemons(options, exercise)` runs
`exercise(supervisor)` and settles with its result or its own error
unchanged, or rejects with a supervision failure. Options:
`deadlineMs`, `signal`, `onColdStart`, `resolveRuntime` (a function returning the
runtime environment, called once per daemon), `token`, `startUpMs` (default
10000), `tmpPrefix`, `baseEnv(stateDir)` (the suite's environment for a
daemon in that state directory), and two seams defaulting to production
behaviour: `handOffIdentity(pipe, pid)` and `routeTo(info)` (default
`info => info.url`).

It is composed of named collaborators in the same module, each small:

- `forkSupervisedDaemon` makes the state directory, forks
  `run.js daemon --state-dir <stateDir>` (the flag always names the
  supervisor's own directory, whatever the environment says) with
  `{ ...process.env, ...resolveRuntime(), ...baseEnv(stateDir), ...env }`
  and the identity pipe, calls `handOffIdentity`, and buffers stderr;
- `daemonClient` posts with the token and a fresh `REQUEST_ID_HEADER` value
  per send to `routeTo(info)`, tracking its open requests so they can be
  destroyed;
- `withinDeadline` races a wait against the supervisor's single deadline
  timer;
- `diagnoseDaemon(daemon, requestId)` reads `request-phases.json` and
  `server-stopped.json`, classifies with `phaseAwaited`, and renders the
  evidence.

The supervisor's surface:

- `supervisor.startDaemon(env = {})` resolves to a `SupervisedDaemon`
  `{ info, stateDir, pid, send(command), stderr(), kill(signalName) }` once
  `server-info.json` appears, within `startUpMs` and the deadline.
- `supervisor.tmpDir()` gives further temp directories (test-run's
  screenshot output roots), removed at the end as today (after 300 ms, never
  failing the test).
- `send` resolves to the parsed answer. When
  `coldStartOf(record, requestId)` for the id it sent is not `null`, it
  calls `onColdStart` with that structured cold start; the declaration
  renders it with `describeColdStart`.

Failures, all subclasses of `DaemonSupervisionFailure`, which owns `phase`,
the evidence and the rendering, each subclass supplying only its headline:

- `DaemonDeadlinePassed` (`deadlineMs`): at the deadline the supervisor
  rejects whatever wait is pending and itself rejects, whether or not a wait
  is pending, so the test settles on time; the body's own `finally` blocks
  run on as the rejected wait unwinds. It diagnoses the daemon behind the
  pending wait; with no wait pending it names no phase and says so ("no
  daemon wait was pending; the test body itself overran").
- `DaemonStartUpFailed` (exit code or signal): a daemon that exits before
  `server-info.json` appears, or does not start within `startUpMs`, rejects
  at once.
- `DaemonConnectionLost` (the transport error): a `send` whose connection
  fails.

```text
daemon deadline of 29000ms passed while waiting on cold-start:
request 7f3a… (navigate) began launching Chromium 27412ms ago and has not finished
server-stopped.json: {"protocol":1,"reason":"sigterm",...}
daemon stderr:
  ...
```

`server-stopped.json: none` when the daemon has not stopped; the stderr block
is omitted when empty.

Stopping daemons happens on the deadline, on `signal`'s abort, and when
`exercise` settles, and never delays the supervisor's settling: it destroys
the daemon's open requests (so the daemon's `server.close` can complete),
sends SIGTERM, and arms a referenced 5 s SIGKILL timer, cleared when the
daemon exits. The referenced timer keeps the test process alive until every
daemon has gone, so a daemon wedged in its shutdown is still killed after
the file's last test. A daemon that already exited is not signalled.

Settling clears the deadline and start-up timers, leaving only the
per-daemon SIGKILL timers referenced. Once settled, the supervisor is closed: `startDaemon`, `send` and `tmpDir`
reject at once with the failure it settled with, never forking or
connecting, so a body running on after the deadline cannot start a daemon
nothing will stop. The supervisor attaches a handler to the exercise's
promise and discards its late outcome, so it never surfaces as an unhandled
rejection.

`lib/__fixtures__/test-timing.js` exports `TIMER_GRANULARITY_MS`,
`CONTENTION_ALLOWANCE_MS` and the fake-browser fixture paths;
`daemon-lifetime.test.js` imports them instead of declaring its own.

#### 3. The test declaration

**File**: `PLAYWRIGHT/daemon-test-declaration.js` (new)

**Changes**: `daemonTestsAgainst(config, { test } = { test: nodeTest })`
returns `daemonTest(name, { timeout, ...options }, exercise)`, which
registers `test(name, { timeout, ...options }, t => superviseDaemons({
...config, deadlineMs: timeout - DIAGNOSIS_ALLOWANCE_MS, signal: t.signal,
onColdStart: coldStart => t.diagnostic(describeColdStart(coldStart)) },
exercise))`, with `DIAGNOSIS_ALLOWANCE_MS = 1000`. It throws at registration,
naming the test, unless `timeout` is a finite number greater than
`DIAGNOSIS_ALLOWANCE_MS`.

#### 4. The supervisor's own tests

**File**: `PLAYWRIGHT/lib/supervised-daemon.test.js` (new),
`PLAYWRIGHT/lib/daemon-test-declaration.test.js` (new),
`PLAYWRIGHT/lib/__fixtures__/daemon-test-declaration/suite.js` (new), and in
`PLAYWRIGHT/lib/__fixtures__/playwright-that-evaluates-in-node/node_modules/playwright-core/index.mjs`
a `goto`/`url` pair and a `close` log line

**Changes**: Red first. The supervisor tests call `superviseDaemons` directly
against the fake browser with `deadlineMs = 6000`, each `node:test` case's
timeout leaving at least `CONTENTION_ALLOWANCE_MS` beyond the deadline. A
timed rejection arrives no earlier than its bound − `TIMER_GRANULARITY_MS`
after the call, and no later than the bound + `CONTENTION_ALLOWANCE_MS`; a
daemon is gone when `process.kill(pid, 0)` throws.

- a `handOffIdentity` that never writes → `start-up` at the deadline;
- the same with `startUpMs: 1000` → `DaemonStartUpFailed` naming `start-up`
  at about 1000 ms;
- a launch that never returns (`FAKE_PLAYWRIGHT_LAUNCH_MS: '600000'`) →
  `cold-start`, its message naming the request and command;
- a command that never settles (`new Promise(() => {})` after a warm-up
  command) → `command`;
- a response withheld by a relay (a TCP server in the test that forwards the
  request to the daemon and discards the answer), reached through `routeTo`
  → `reply`;
- a daemon SIGTERMed while its reply is withheld → the deadline's message
  names `reply` and contains its `server-stopped.json` with
  `"reason":"sigterm"`;
- a daemon SIGTERMed during a launch that never returns →
  `DaemonConnectionLost` before the deadline, naming `cold-start` and
  carrying `server-stopped.json`;
- a daemon that exits during start-up (a `handOffIdentity` writing a
  malformed identity) → `DaemonStartUpFailed`, naming `start-up`, with its
  stderr;
- an `exercise` that sleeps on a plain timer past the deadline, with no
  supervised wait pending → `DaemonDeadlinePassed` at the deadline, its
  message saying no daemon wait was pending; when the exercise wakes and
  calls `startDaemon`, that call rejects and no new daemon process appears,
  and the exercise rethrowing that rejection raises no `unhandledRejection`
  before the case ends;
- with a decoy `ACCELERATOR_PLAYWRIGHT_STATE_DIR` in `process.env`, a
  supervised daemon starts in its own directory and the decoy is never
  written to;
- an `exercise` that throws an `AssertionError` after a command → the
  supervisor rejects with that same error object, and the daemon is gone
  within `CONTENTION_ALLOWANCE_MS`; one that resolves a value → the
  supervisor resolves it and the daemon is gone;
- a daemon that goes idle and exits on its own after a ping → the exercise
  resolves and the supervisor settles without error;
- aborting `signal` mid-command, and passing the deadline, each leave no
  daemon process within `CONTENTION_ALLOWANCE_MS`, and the fake logs `close`;
- with `FAKE_PLAYWRIGHT_CLOSE_NEVER_SETTLES`, the deadline's rejection still
  arrives within its bound, and the daemon is gone within 5000 ms +
  `CONTENTION_ALLOWANCE_MS`;
- a cold command reports one cold start whose launch is at least
  `FAKE_PLAYWRIGHT_LAUNCH_MS − TIMER_GRANULARITY_MS`, and a warm one reports
  none.

The declaration tests:

- run `node --test --test-reporter=tap` in a subprocess on
  `__fixtures__/daemon-test-declaration/suite.js` (outside the unit lane's
  `lib/*.test.js` glob), which declares, against the fake browser, one
  `daemonTest` with `timeout: 4000` whose command never settles, one whose
  cold command passes, and last one that passes on a daemon whose fake
  `close` never settles. They assert the TAP shows the first failing with
  `command` named, not `node --test`'s timeout message, after at least
  3000 ms − `TIMER_GRANULARITY_MS`; the second passing with a
  `# cold start` diagnostic; and, once the subprocess has exited, no daemon
  pid it printed surviving, including the last test's (which only the
  referenced SIGKILL timer can stop);
- through the `test` seam, capture a registered callback, call it with a
  fake `t` whose signal is aborted mid-command, and assert the daemon is
  gone within `CONTENTION_ALLOWANCE_MS` and the rejection is not
  `DaemonDeadlinePassed`;
- assert a `daemonTest` without a `timeout`, or with `timeout: 1000`, throws
  at registration naming the test.

Raise the unit lane's floors to the totals it now reports.

#### 5. Migrate the runtime suites

**File**: `PLAYWRIGHT/daemon-runtime.test.js`, `PLAYWRIGHT/test-run.js`

**Changes**: Each declares its tests through its own `daemonTest`:

```js
const daemonTest = daemonTestsAgainst({
  resolveRuntime: requireRuntime,
  token: TEST_TOKEN,
  startUpMs: 10000,
  tmpPrefix: 'daemon-runtime-',
  baseEnv: () => ({ ACCELERATOR_PLAYWRIGHT_IDLE_MS: '20000' }),
});
```

test-run keeps its own values: `startUpMs: 6000`, its token and prefix, and
`baseEnv: stateDir => ({ ACCELERATOR_PLAYWRIGHT_STATE_DIR: stateDir,
ACCELERATOR_PLAYWRIGHT_IDLE_MS: '10000' })`, so no start-up budget or
environment value changes. Each test body becomes
`async daemons => { const daemon = await daemons.startDaemon(env); … }`,
with `send(info.url, …)` becoming `daemon.send(…)` and `ctx.stderr()`
becoming `daemon.stderr()`. The local `withTmpDir`, `forkDaemon`/
`spawnDaemon`, `send`, `waitForInfo`, `withDaemon` and every
`finally { child.kill(…) }` go; `withServer`, `withFixtureServer` and the
fixtures stay. Every assertion and timeout stays as it is. test-run's daemons
no longer forward stderr live; it appears in the failure output instead.

#### 6. The lane's guard recognises the declaration

**File**: `tasks/test/design_automation.py`,
`tests/unit/tasks/test_design_automation_bare_returns.py` (new; the guard has
no unit test today), `tasks/test/integration.py`

**Changes**: `_test_callback_ranges` matches `daemonTest(` as an opener
beside `test(` and `it(` (its docstring names all three), so the bare-return
guard still scans every runtime test body. The lane refuses a runtime suite
in which the guard recognises no test body, so renaming the declaration
fails visibly. Pytest cases, red first: a bare `return` inside a
`daemonTest` body is reported, as one inside a `test` body is; a helper's
return outside any body is not; a source with no recognised body is refused.

#### 7. Contributor documentation

**File**: `tasks/README.md`

**Changes**: A new `### The design-automation runtime lane` subsection,
after "System prerequisites" (the network paragraph stays where it is): each
daemon test fails 1 s before its timeout naming the phase it waited on, with
the daemon's stop record and stderr in the failure; the `# cold start`
diagnostics; daemon stderr appears only in a failure.

### Success Criteria:

#### Automated Verification:

- [x] Supervisor and declaration tests pass, floors raised:
      `mise run test:unit:design-automation`
- [x] Runtime suites pass with assertions unchanged:
      `mise run test:integration:design-automation`
- [x] Guard tests pass: `mise run test:unit:tasks`
- [x] Read-only checks pass: `mise run check`
- [x] `mise run` exits 0

#### Manual Verification:

- [x] The lane's TAP on macOS CI shows a `# cold start …` line under each
      test's first browser command.
- [x] A runtime test locally edited to wait on a hung command (not
      committed) fails in about 29 s naming `command`, and leaves no
      `chrome-headless-shell` process behind.
- [x] A local supervised daemon SIGKILLed after its first real browser
      command leaves no `chrome-headless-shell` process within a few
      seconds (Playwright's pipe transport ends Chromium with its parent).

---

## Phase 3: Bound browser acquisition in the daemon

### Overview

A cold start that stalls answers with a typed, named error from the daemon
itself, rather than running on for Playwright's inherited 180 s and then
the page setup's wall-clock tail. Each span of a cold command gets one bound:
acquisition until the page is ready, the wall clock after.

### Changes Required:

#### 1. The acquisition budget

**File**: `PLAYWRIGHT/lib/daemon.js`, `PLAYWRIGHT/lib/daemon-lifetime.test.js`,
`PLAYWRIGHT/lib/daemon.test.js`, and in
`PLAYWRIGHT/lib/__fixtures__/playwright-that-evaluates-in-node/node_modules/playwright-core/index.mjs`
`FAKE_PLAYWRIGHT_SLOW_LAUNCHES`, `FAKE_PLAYWRIGHT_WEDGED_CONTEXTS` and a
`launch` log line

**Changes**:

- `budgetFrom(raw, { defaultMs, ceilingMs, name, warn })`, pure and
  exported (as `originOf` is): a positive integer is used, clamped to
  `ceilingMs` with a warning; unset gives `defaultMs`; anything else (zero,
  negative, non-numeric, partly numeric) gives `defaultMs` with a warning.
  Its warnings take the existing form
  (`inventory-design: <VAR>=<raw> exceeds ceiling; clamped to <n>ms`, and
  `inventory-design: <VAR>=<raw> is not a positive integer; using <n>ms`).
  It is the policy for budgets from here on; moving the idle and wall-clock
  budgets onto it changes their invalid-value behaviour, so it is left to a
  follow-up. `BROWSER_ACQUISITION_MS` is
  `budgetFrom(process.env.ACCELERATOR_PLAYWRIGHT_BROWSER_ACQUISITION_MS,
  { defaultMs: 180000, ceilingMs: WALL_CLOCK_CEILING, … })`.
- `acquireBrowserWithin(budgetMs, request)` (extracted from `ensurePage`)
  returns an attempt `{ ready, abandon() }`. It builds the browser and page
  in locals, stamping through the request's handle: launch with
  `timeout: budgetMs + 1000` (so its own race timer, not Playwright's, ends
  a stalled launch), then context, page and interception, racing one timer
  started before playwright-core is loaded, when
  `playwright_load_began_at_ms` is stamped. `ready` resolves `{ browser, page }`, clearing
  its timer, or rejects: with `BrowserAcquisitionTimedOut` (carrying
  `stage`, `launch` or `page-setup`) on expiry, or with the step's own
  error. `abandon()` is the one cleanup path, called on expiry, on a step's
  error, and from outside: it abandons the handle's stamps (the request's
  handle gains `abandon()` here, after which it stamps nothing) and closes,
  through the attempt's own local reference, whatever browser it has or
  later gets, so the steps stay linear.
- `ensurePage` keeps every attempt in flight in a `pendingAcquisitions` set,
  assigns the shared `browser` and `page` only from a resolved attempt, and
  only then calls `onPageReady`. An abandoned attempt can neither replace
  nor close a later command's browser, and `discardBrowser` is no longer
  needed for page-setup failures. `shutdown()` abandons every pending
  attempt before it closes `browser`, so a browser that arrives during
  shutdown is closed and never assigned; the request waiting on it is not
  answered, and its connection ends with the daemon, as it does today.
- `onBrowserLaunched` becomes `onPageReady`: the wall clock is armed once the
  page is ready (at once for a warm daemon). The comment justifying arming
  after the launch goes.
- The request handler's catch keeps a `BrowserAcquisitionTimedOut`'s
  envelope rather than mapping it to `internal-error`. On expiry the command
  answers:

```js
makeError({
  error: 'browser-acquisition-timeout',
  message: `Chromium was not ready within the ${BROWSER_ACQUISITION_MS}ms browser acquisition budget.`,
  category: 'browser',
  retryable: true,
  details: { browser_acquisition_ms: BROWSER_ACQUISITION_MS, stage },
})
```

The fake gains per-daemon counts: `FAKE_PLAYWRIGHT_SLOW_LAUNCHES=n` slows only
the first `n` launches by `FAKE_PLAYWRIGHT_LAUNCH_MS` (unset slows every
launch, as today), and `FAKE_PLAYWRIGHT_WEDGED_CONTEXTS` (`all` or `n`)
replaces `FAKE_PLAYWRIGHT_NEW_CONTEXT_NEVER_SETTLES`, whose uses move to
`all`, so one switch governs each behaviour and recovery after a timeout can
be shown. It logs a `launch` line per launch. The switches are listed at the
top of the fake.

Tests (red first, fake browsers, budget 1000 ms):

- a first launch slower than the budget answers `browser-acquisition-timeout`
  with `stage: 'launch'`, its record's response sent − received ≥ the
  budget − `TIMER_GRANULARITY_MS`, and the answer within budget +
  `CONTENTION_ALLOWANCE_MS`; the late browser's `close` is logged once it
  arrives; a second command, sent after the late launch has resolved,
  succeeds on a fresh browser (a second `launch` line), and the daemon is
  still running past the wall
  clock plus its grace;
- the race the fence exists for: with `FAKE_PLAYWRIGHT_SLOW_LAUNCHES=1` and a
  first launch of 3000 ms, a second command sent at once after the timeout
  answer, while the first launch is still pending, succeeds on its own
  launch; once the late browser's `close` is logged, the record still holds
  the second request's id and unchanged browser stamps, and a third command
  succeeds warm (two `launch` lines in all);
- a page-setup step that throws (not a timeout) answers its error, closes the
  attempt's browser, and the next command launches afresh;
- SIGTERM during a slow launch: the late browser's `close` is logged and the
  daemon exits;
- an acquisition-timeout answer is a `browser-acquisition-timeout` envelope
  (not `internal-error`), and a supervised `send` of it reports no cold
  start;
- a wedged first `newContext` answers with `stage: 'page-setup'`, the
  launched browser's `close` is logged, and the next command succeeds;
- with a wall clock of 500 ms (backstop at about 2500 ms) and a budget of
  4000 ms, a wedged first `newContext` answers `browser-acquisition-timeout`,
  not `wall-clock-exceeded`, and the daemon is still running after the
  backstop's time (the wall clock no longer covers page setup);
- a fast cold command followed, after more than the budget, by a warm one:
  the warm command succeeds and its record has no browser fields (the timer
  was cleared);
- the recorded launch options carry `timeout: 181000` when the variable is
  unset and the configured value + 1000 when set
  (`playwright-that-records-its-launch`);
- in `daemon.test.js`, `budgetFrom` directly: unset gives the default with no
  warning; a value over the ceiling is clamped with a warning; `0`, `-5`,
  `abc`, `100abc` and `1.5` each give the default with a warning.

Raise the unit lane's floors to the totals it now reports.

#### 2. Protocol documentation and changelog

**File**: `skills/design/inventory-design/PROTOCOL.md`, `CHANGELOG.md`

**Changes**:

- Replace "Launching Chromium is bounded by Playwright's launch timeout,
  which the daemon does not set" with the acquisition budget: its variable,
  default, what it covers (launch and page setup), its clamp and fallback,
  and that it answers `browser-acquisition-timeout`.
- Rewrite the "Wall clock" bullet and the `ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_MS`
  row: the backstop starts once the page is ready, so it covers the operation
  and not the cold start.
- Add an Environment Variables row for
  `ACCELERATOR_PLAYWRIGHT_BROWSER_ACQUISITION_MS` (default `180000`, set by
  caller, clamped to the wall-clock ceiling, covers launch and page setup).
- Add a `browser-acquisition-timeout` row (`browser`, retryable, "Chromium
  launch or page setup exceeded the browser acquisition budget") to each
  browser command's Error codes table, beside `wall-clock-exceeded`. The
  Cross-cutting table is unchanged.
- `CHANGELOG.md` `[Unreleased]`: under "Added", the new variable and default
  and the new error code; under "Changed", that the wall clock starts once
  the page is ready and page setup counts against the acquisition budget: a
  page-setup stall that answered `wall-clock-exceeded` after 300 s + 2 s and
  stopped the daemon now answers the retryable
  `browser-acquisition-timeout` after 180 s by default, and the daemon keeps
  running. Under the Stability Commitment this is additive: a new error code
  is permitted, and `wall-clock-exceeded` keeps its documented condition
  ("Op exceeded per-op wall-clock budget"); only what the op's budget starts
  after has moved.

### Success Criteria:

#### Automated Verification:

- [x] `mise run test:unit:design-automation` passes, floors raised
      (231 cases after PR #354's review)
- [x] `mise run test:integration:design-automation` passes
- [x] `mise run check` passes
- [x] `mise run` exits 0

#### Manual Verification:

- [x] None beyond the automated tests.

---

## Phase 4: Warm Chromium once per lane

### Overview

The runtime lane pays the runner's first Chromium launch once, alone, before
either suite starts, outside every test's budget, and prints what it cost.
The two files then start on a browser whose binary has already been run.

### Changes Required:

#### 1. The warm-up

**File**: `PLAYWRIGHT/browser-warm-up.js` (new),
`PLAYWRIGHT/run-browser-warm-up.js` (new, the lane's entry point),
`PLAYWRIGHT/lib/browser-warm-up.test.js` (new), and
`FAKE_PLAYWRIGHT_MARKER_DIR` in `playwright-that-evaluates-in-node`

**Changes**:

- `warmUpBrowser({ resolveRuntime, deadlineMs })` supervises one daemon,
  sends `navigate` to `about:blank`, and resolves to the structured cold
  start the supervisor reports for it; the daemon is stopped afterwards. A
  failure rejects with the supervisor's named failure.
- `warmUpReport(outcome)` turns a resolved cold start or a failure into the
  line to print and the exit code:
  `design-automation: Chromium warm-up: ` followed by `describeColdStart`'s
  wording, and 0; or the named failure and 1.
- `run-browser-warm-up.js` calls `warmUpBrowser` with
  `resolveRuntime: requireRuntime` and `WARM_UP_DEADLINE_MS = 120000`, prints
  the report, and sets `process.exitCode` rather than calling
  `process.exit`, so it ends only once its daemon has gone.
- With `FAKE_PLAYWRIGHT_MARKER_DIR` set, the fake's first launch for that
  directory, in any process, sleeps `FAKE_PLAYWRIGHT_FIRST_LAUNCH_MS` and
  leaves a marker; later launches are immediate. One fake, rather than a
  copy, so the two cannot drift.

Tests, red first. The module is first created exporting a `warmUpBrowser`
that does nothing, so the red failure is the behaviour, not an import error:

- with a slow first launch of 11000 ms, a supervised daemon test that follows
  `warmUpBrowser` answers its first browser command within a 6000 ms
  deadline; against the no-op warm-up it fails naming `cold-start` (the
  failure that shows the fix);
- the warm-up's reported launch is at least the slow first launch −
  `TIMER_GRANULARITY_MS`;
- a warm-up whose launch never returns rejects naming `cold-start` within its
  deadline + `CONTENTION_ALLOWANCE_MS`, leaving no daemon running;
- `warmUpReport` gives the documented line and 0 for a cold start, and the
  failure's message and 1 for a failure;
- `run-browser-warm-up.js`, run in a subprocess with
  `ACCELERATOR_TREE_DRIVER` at the fake, `ACCELERATOR_TREE_BROWSER` at a
  fixture directory holding an empty `chrome-headless-shell`, and a fresh
  `FAKE_PLAYWRIGHT_MARKER_DIR`, exits 0 printing the line, and the daemon it
  started is gone once the subprocess has exited (the test finds it as the
  subprocess's child with `pgrep -P` during the slow first launch).

The warm-up's daemon, and the supervisor's own test daemons, run with
`ACCELERATOR_PLAYWRIGHT_IDLE_MS` of 20000 through `baseEnv`, a backstop
independent of the supervisor's teardown. Every test that asserts no daemon
survives SIGKILLs any survivor in its own cleanup.

Raise the unit lane's floors to the totals it now reports.

#### 2. The lane runs it

**File**: `tasks/test/integration.py`,
`tests/unit/tasks/test_design_automation_runtime_trees.py`, `tasks/README.md`

**Changes**: `design_automation` runs
`node <PLAYWRIGHT>/run-browser-warm-up.js` with the runtime trees'
environment after the bare-return guard and before `node --test`, with
`warn=True`. Exit 0 lets its line stand; otherwise the task prints
`design-automation: the Chromium warm-up did not complete (see above); the
suites run on a cold browser` and runs the suites anyway: the suites, each
now diagnosable, decide the lane. Filtered runs warm up too. The
`tasks/README.md` "The design-automation runtime lane" subsection gains a
sentence on the warm-up and what its failure notice means.

Pytest cases, red first: the warm-up runs before `node --test`, with the
same trees environment; a case parametrised over warm-up exit (0, 1) × suite
outcome (pass, fail) asserts the verdict follows only the suites and the
notice appears only after a failed warm-up; a filtered run warms up before
`node --test`. The existing cases whose `side_effect` lists each
`context.run` result gain the warm-up's result.

### Success Criteria:

#### Automated Verification:

- [x] `mise run test:unit:design-automation` passes, floors raised
- [x] `mise run test:unit:tasks` passes
- [x] `mise run test:integration:design-automation` passes and prints the
      warm-up line
- [x] `mise run check` passes
- [ ] `mise run` exits 0

#### Manual Verification:

- [ ] On macOS CI, the warm-up line precedes the suites, and the first
      browser test of each file reports a launch close to the later tests'
      rather than the first-test launches of 691 to 2148 ms measured before
      (later tests' medians 264 to 572 ms).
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
  file's first browser test and of the later ones, and each test's duration,
  with the job's run id.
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
to resume. Record it in `meta/measurements/PP-1014-experiment-ledger.md` as
an Iteration entry, every field of the template filled as
`e1-release-guard-macos-6` fills them: loop or stage, the design-automation
lane of `test-integration` under PP-1024; hypothesis, each file's first
browser test's excess is its cold start; falsifier, that excess lies mostly
outside its cold-start excess; predicted saving, none; decision,
"diagnostic, not for merge". Record its slug on the work item too.

#### 3. The decision

For each file's first browser test in a job, its *duration excess* is its
duration less the median duration of that file's later browser tests, and
its *cold-start excess* is its cold start less the median cold start of
those later tests (every test starts its own daemon, so every test pays a
cold start). A first test is *slow* when its duration excess is at least
1000 ms. Applied in order, once at least 10 tabulated jobs exist:

1. Every failure naming `command` or `reply` is recorded on the work item
   with its run, and that cause is handed to a sibling item under PP-1024, as
   the work item's Assumptions direct. It does not by itself block Phase 4.
2. The slow first commands are attributed to the cold start when any
   failure names `cold-start`, or when there are at least 10 slow first
   tests and at least 75% of them have a cold-start excess of at least 75%
   of their duration excess. Fewer than 10 slow first tests falls to
   rule 3. Record
   on the work item: phase `cold-start`, cause "the runner's first Chromium
   launches, paid by two test files at once inside per-test budgets, under
   release-guard's build pressure", with the run ids and table. Phase 4 then
   merges as the third pull request.
3. Otherwise Phase 4 is held and the table keeps growing with each macOS
   job; rule 2 is re-applied as jobs arrive.
4. If 40 macOS `test-integration` jobs after Requirement 1 merges still do
   not satisfy rule 2, Phase 4 does not merge: record what the durations
   show, or "not reproduced" if no job failed, with the runs checked, and
   return the rest of the item to PP-1024.

Phase 3 merges whatever the outcome.

#### 4. The post-merge check

After Phase 4 merges, list the next 20 macOS `test-integration` jobs (pull
requests, `main`, experiments) on the work item, with any daemon-test
failure and its named phase. Classify each `cold-start` failure as the
first browser test in its file or a mid-lane one: the warm-up reaches only
the first, so PP-1022's macOS experiments are unblocked on the mode that
actually recurs. For every listed job, compare each file's first test's
`loadMs` with the job's median, and the median and maximum `loadMs` with
the six pre-merge jobs in Progress, before claiming that the compile cache
(D36) shortened the load on CI. A failure whose phase matches a cause handed to
another item is listed and not counted. Note whether PP-1022 changed
release-guard's macOS builds in that window.

### Success Criteria:

#### Automated Verification:

- [ ] `accelerator corpus frontmatter validate --file meta/work/PP-1080-stop-the-design-automation-daemon-tests-timing-out-on-macos.md`
      passes after each update to the work item.

#### Manual Verification:

- [ ] The work item records the phase, the cause and the evidence runs.
- [ ] The third pull request's macOS jobs pass, showing the warm-up line.
- [ ] The post-merge list of 20 jobs is recorded.

---

## Testing Strategy

### Unit Tests:

- `lib/request-phases.test.js`: fresh records per request with id and
  command, swallowed writes warning once, per-request handles.
- `lib/request-phase-diagnosis.test.js`: classification of every phase,
  stale records, start-up from the supervisor's state, cold-start arithmetic
  on complete and partial records, a record from the real recorder.
- `lib/daemon-lifetime.test.js`: the daemon's record against the fake
  browser (cold, warm, hung, backstopped, invalid JSON, unwritable, stale at
  start-up, request ids, a late answer after the backstop), and the
  acquisition budget (both stages, recovery, a retry racing an abandoned
  attempt, a throwing page-setup step, shutdown during a launch, the typed
  envelope, single bound per span, cleared timer).
- `lib/daemon.test.js`: `budgetFrom`'s default, clamp and fallback.
- `lib/supervised-daemon.test.js`: each phase made to hang and named before
  the deadline, the start-up budget, the stop record and stderr in the
  output, a lost connection, a failed start-up, an unsupervised wait at the
  deadline and the closed supervisor after it, the decoy state directory, an
  exercise's own failure passed through, a self-exiting daemon, no daemon
  left after an abort, a deadline or a wedged shutdown, cold-start reports.
- `lib/daemon-test-declaration.test.js`: the declaration's deadline and
  diagnostics through a real `node --test` run, a wedged daemon gone after
  the run exits, its signal through the `test` seam, and its timeout guard.
- `lib/browser-warm-up.test.js`: a slow first launch absorbed by the warm-up
  and, without it, named as `cold-start`; each following daemon's own load
  of playwright-core left in place; the report, and the entry point's exit
  code, its failure line and leaving no daemon.
- pytest: the bare-return guard sees `daemonTest` bodies and refuses a suite
  with none; the lane warms up before the suites, filtered or not, and lets
  them decide.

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
3. On the third pull request's macOS job, compare the first browser test's
   cold start in each file with the later tests'.

## Performance Considerations

- The record costs one small atomic write per phase: two per warm command,
  five per cold one.
- The warm-up adds one Chromium cold start to the lane, about 2 to 5 s on a
  passing macOS run (the first tests' cold starts were 2233 to 4766 ms),
  against the 60 to 100 s that `--test-concurrency=1` would cost.
- Each runtime test's effective budget shrinks by the 1 s diagnosis
  allowance; nothing observed runs within 1 s of a timeout without failing.

## Migration Notes

- A daemon started by an older plugin never writes `request-phases.json`;
  the executor ignores the file, so mixed versions are harmless. A new daemon
  removes a stale one at start-up. Clients that send no
  `x-accelerator-request-id` get records with `request_id: null`.
- `ACCELERATOR_PLAYWRIGHT_BROWSER_ACQUISITION_MS` is new and defaults to
  today's effective launch bound, so the launch's bound is unchanged. Page
  setup moves from the wall clock (300 s + 2 s by default, fatal) to the
  acquisition budget (180 s by default, a retryable error); with the
  defaults that is tighter. A caller who raises the acquisition budget above
  the wall clock lets page setup run longer than before.

## Progress

- 2026-12-27: Phase 1 implemented. `request-phases.json` is written by
  every daemon (`lib/request-phases.js`, `lib/state.js`, `lib/daemon.js`),
  documented in `PROTOCOL.md` and `CHANGELOG.md`. The unit lane reports 13
  suites and 157 cases (floors raised from 12 and 133); the runtime lane
  passes its 39 cases unchanged. Locally, against the vendored Chromium, a
  cold `navigate` to `about:blank` recorded a 68 ms launch and 32 ms page
  setup, 243 ms from receipt to answer; the warm one that followed recorded
  no browser fields.
  `mise run fix && mise run check` and bare `mise run` exit 0.
- 2026-12-27: Phase 2 implemented. Every test in `daemon-runtime.test.js`
  and `test-run.js` is declared through `daemonTest`
  (`daemon-test-declaration.js`) and supervised (`supervised-daemon.js`),
  with the phase classified by `request-phase-diagnosis.js`. The unit lane
  reports 16 suites and 195 cases (floors raised from 13 and 157); the
  runtime lane passes its 39 cases with assertions and timeouts unchanged,
  printing a `# cold start` diagnostic for each browser test (about 100 ms
  warm, up to 700 ms, on this Mac). Four consecutive runtime-lane runs all
  passed, each taking 13.1 to 13.2 s by the runner's own count (14 to 15 s
  wall clock). A runtime test edited to await a never-settling `evaluate`
  failed after 29006 ms naming `command`, and no `chrome-headless-shell`
  process remained; a supervised daemon SIGKILLed after a real `navigate`
  left none of its four Chromium processes 29 ms later. The macOS CI check
  of the `# cold start` lines waits for the pull request's own CI.
  `mise run fix && mise run check` and bare `mise run` exit 0.

- 2026-12-27: PR #350's review (`pullrequestreview-6519838675`) addressed.
  The record stamps `playwright_load_began_at_ms` before playwright-core is
  imported, so a slow first import counts within the cold start (D21); the
  diagnosis names the cold start's stage (loading playwright-core,
  launching Chromium, setting up the page) and gains an `unrecorded` phase
  (D22). A falsy rejection now fails the supervision; a daemon can no
  longer be forked after the supervision closes; the SIGKILL escalation
  also kills the daemon's descendants and their process groups (D23); a
  daemon forked over IPC stops when its parent disconnects (D24);
  `abandon()` moves to Phase 3 (D25). The bare-return guard ignores member
  calls and both design-automation lanes share it. The unit lane reports
  204 cases (floor raised from 195). Three consecutive runtime-lane runs
  passed in 13.3, 13.1 and 13.2 s by the runner's own count (17, 14 and
  15 s wall clock); their `# cold start` lines show playwright-core's first
  load at about 140 ms of a 270 to 490 ms cold start on this Mac. On this
  Mac, with the daemon and Chromium's main process both SIGSTOPped after a
  real `navigate`, the supervisor left none of the four
  `chrome-headless-shell` processes 5.7 s after the test ended; killing the
  daemon alone left all four running. The lane test's synthetic TAP now
  passes as many cases as the highest floor, so raising a floor no longer
  breaks it. `mise run fix && mise run check` and bare `mise run` exit 0.
- 2026-12-27: macOS CI evidence for Phase 2, from PR #350's last run
  (52077579753, job "Run integration tests (macos-latest)", 161026424922,
  all 39 runtime cases passing). Every one of the 33 tests that sends a
  browser command prints a `# cold start` line after its `ok` line; the six
  that send none (the three pings, idle shutdown, protocol round-trip,
  daemon-stop) print none. The first browser test of each file paid the
  most at the start: `links names the current page` 7299 ms
  (playwright-core load 3445 ms, launch 2756 ms, page setup 1098 ms), and
  `navigate then snapshot`, the first in `test-run.js`, 6236 ms (3896,
  1029, 1311 ms). Tests 17 to 22, which ran while the other integration
  lanes were busiest, took 4635 to 12049 ms (load 2249 to 9450 ms, launch
  1602 to 2105 ms, page setup 226 to 763 ms); the worst was
  `a header declared without a location warns and strips`, 12049 ms with a
  9450 ms load. The other 25 took 1558 to 2990 ms (mean 2234 ms): load 1026
  to 2123 ms (mean 1561), launch 178 to 623 ms (mean 408), page setup 116
  to 455 ms (mean 264). On the macOS runner, loading playwright-core is the
  largest share of every cold start, and it is what grows under contention.
  The post-merge run on `main` (52080114888, job 161034599723) agrees: 33
  `# cold start` lines, all 39 cases passing; the first browser test 3713 ms
  (load 1750, launch 1257, page setup 706 ms), the first in `test-run.js`
  3378 ms (1641, 1026, 711 ms), the rest 1547 to 7394 ms, with load 944 to
  6067 ms (mean 2233), launch mean 726 ms and page setup mean 322 ms.
- 2026-12-27: Phase 3 implemented. A cold command's browser acquisition is
  bounded by `ACCELERATOR_PLAYWRIGHT_BROWSER_ACQUISITION_MS` (read through
  `budgetFrom`, default 180000), timed from the `playwright_load_began_at_ms`
  stamp through the launch and page setup; on expiry the command answers
  the retryable `browser-acquisition-timeout` (`BrowserAcquisitionTimedOut`,
  with `stage` `launch` or `page-setup`), the attempt is abandoned and its
  late browser closed, and the daemon keeps running. Attempts are kept in
  `pendingAcquisitions` and abandoned on shutdown; only a resolved attempt
  becomes the daemon's browser. Playwright's launch timeout is the budget
  plus 1000 ms, and the wall clock starts once the page is ready.
  `PROTOCOL.md` and `CHANGELOG.md` document it. The unit lane reports 216
  cases (floor raised from 204). Three consecutive runtime-lane runs passed
  their 39 cases in 13.4, 14.9 and 13.1 s by the runner's own count (15, 19
  and 15 s wall clock). `mise run fix && mise run check` and bare
  `mise run` (643 s) exit 0.
- 2026-12-27: PR #351's review (`pullrequestreview-6520246461`) addressed.
  An attempt abandoned while playwright-core loads launches no Chromium
  (D31); Playwright's launch timeout is the budget left at the launch plus
  1000 ms (D30, superseding D28); `accelerator design executor` passes the
  three daemon budgets to the daemon it spawns (D32); a stopping daemon's
  exit through its 3000 ms fallback, with playwright-core reaping a launch
  still in progress, is documented (D33). New tests pin the daemon's call to
  `acquisitionAbandoned()`, a cold command's wall clock starting at
  page-ready, a budget spent during the load, a stop during the load, the
  launch timeout left after a slow load, and the ceiling's boundary. The
  unit lane reports 220 cases (floor raised from 216); the cli lane passes
  9190 tests. Three consecutive runtime-lane runs passed their 39 cases in
  13.4, 13.1 and 13.1 s by the runner's own count (16, 14 and 15 s wall
  clock). `mise run fix && mise run check` and bare `mise run` (678 s) exit
  0.
- 2026-12-27: Phase 5 evidence, from every macOS `test-integration` job on
  `main` or a pull request since PR #350 merged (08:15 UTC) up to 20:08 UTC.
  Six jobs carry `# cold start` lines, every one passing all 39 runtime
  cases with 33 lines; run 52087040186's two job records (161056779180,
  161065301858) serve one identical log and count once. Four more were
  cancelled before their logs were kept (52083221118, 52093273008,
  52119731848, and 52134762802's first attempt). Each file's first browser
  test (`links names the current page …` in `daemon-runtime.test.js`,
  `navigate then snapshot …` in `test-run.js`), as duration, then cold
  start (playwright-core load, launch, page setup), in ms; then the job's
  largest cold start and its longest test:

  | Run (job), source | daemon-runtime first | test-run first | max cold start | max test |
  | --- | --- | --- | --- | --- |
  | 52080114888 (161034599723), `main` after #350 | 4235; 3713 (1750, 1257, 706) | 4103; 3378 (1641, 1026, 711) | 7394 (6067, 539, 788) | 8278 |
  | 52083312638 (161045059490), PR #351 | 3605; 3174 (1385, 1212, 577) | 3494; 2983 (1572, 827, 584) | 6134 (4648, 1100, 386) | 7918 |
  | 52087040186 (161056779180), PR #351 | 5626; 4766 (1803, 2148, 815) | 5178; 4130 (2127, 1149, 854) | 7016 (4602, 1902, 512) | 8143 |
  | 52119819833 (161162006568), PR #352 | 3532; 2986 (1464, 1022, 500) | 3490; 2848 (1625, 734, 489) | 7440 (5132, 1806, 502) | 8546 |
  | 52134762802 (161294360863), PR #352 | 2673; 2381 (1171, 780, 430) | 2611; 2233 (1112, 691, 430) | 5517 (5124, 274, 119) | 6445 |
  | 52162233943 (161297623607), `main` after #352 | 4511; 3867 (1631, 1466, 770) | 4193; 3474 (1656, 1098, 720) | 6540 (5614, 603, 323) | 8388 |

  No test came near its 30 s timeout: the longest took 8546 ms. By Phase 5's
  rule, 3 of the 12 first tests are slow (duration excess over the file's
  later browser tests' median of at least 1000 ms): both in 161056779180
  (excess 2055 and 1465 ms, cold-start excess 1634 and 1360 ms) and
  `daemon-runtime.test.js`'s in 161297623607 (1117 ms, 1075 ms), so each
  slow first test's cold-start excess is 80 to 96% of its duration excess;
  the other nine first tests have an excess of 398 to 830 ms, again almost
  all cold start. A first test's excess sits in Chromium's launch and page
  setup: its launch takes 691 to 2148 ms against a median of 264 to 572 ms
  for the job's later tests. playwright-core's load is the largest part of
  every cold start, first or not (a median of 1127 to 2102 ms per job), and
  the part that grows under contention: every job's largest cold start is a
  mid-lane test whose load took 4602 to 6067 ms. No job since PR #350 has
  failed a daemon test, so no failure names a phase. The 12 CI-experiment
  macOS jobs with logs in the same window (`release-guard-canary-macos`,
  `-macos-2`) ran bases from before PR #350 and carry no `# cold start`
  lines; one of them, run 52134378830 (job 161208653022), timed out
  `a click that navigates to an internal host is refused` and
  `an operation that hangs past the backstop returns a complete envelope`
  at 30007 and 30009 ms, with no record of the phase.
- 2026-12-27: Phase 4 implemented. `browser-warm-up.js` warms the browser
  through one supervised daemon's first page (`navigate` to `about:blank`),
  so the warm-up loads playwright-core from the driver tree the tests'
  daemons load it from, launches the same Chromium and sets up a page
  (D34); `run-browser-warm-up.js` is the lane's entry point, with a
  120000 ms deadline, and `test:integration:design-automation` runs it
  before the suites, filtered or not, leaving the verdict to the suites
  (D7). Against the fake browser, a first load of playwright-core or a
  first launch slowed by 11000 ms, once across processes, fails a
  following supervised test in `cold-start` at its 6000 ms deadline
  without the warm-up, and is answered in time after it, the warm-up
  reporting the 11 s. The unit lane reports 17 suites and 229 cases
  (floors raised from 16 and 220). Three consecutive runtime-lane runs
  passed their 39 cases in 13.2, 15.3 and 13.3 s by the runner's own count
  (18, 17 and 16 s wall clock, warm-up included), the warm-up printing a
  cold start of 469, 265 and 264 ms (playwright-core load 144 to 147 ms);
  each file's first browser test then reported 255 to 344 ms, as the later
  tests do on this Mac. `mise run fix && mise run check` exit 0. Bare
  `mise run` (rerun with `--continue-on-error`, 715 s) passed every task
  but `test:unit:cli`, where three tests that ask this Mac's real DNS
  resolver for `localhost` failed
  (`accelerator-research::fetch_web localhost_is_rejected_on_the_address_the_real_resolver_answers`,
  `research-adapters::host_resolver localhost_resolves_to_a_loopback_address_carrying_the_port`
  and `… a_resolved_address_can_then_be_fetched_from_in_the_same_process`),
  with or without the sandbox; `/etc/resolv.conf` lists a link-local IPv6
  nameserver first today. No Rust changed in this phase; the lane's other
  9183 tests pass.

- 2026-12-27: PR #354's review (`pullrequestreview-6523789617`) addressed.
  D34's Why is corrected: the warm-up pays Chromium's first launch and
  page setup, not a first load of playwright-core, and a new test pins
  that a following daemon still pays its own load. Run 52134378830's
  failures are recorded as mid-lane and unattributed (Deviations). Every
  Node process in the lane shares a compile cache that each daemon flushes
  once its browser has launched (D36); the lane cuts the warm-up off at
  150 s (D37); the warm-up's daemon keeps the default idle limit (D38);
  the warm-up's tests find their own daemons through the fake's pid log
  (D39). The unit lane reports 17 suites and 231 cases (floor raised from
  229). Three consecutive runtime-lane runs, on a machine at a load
  average near 60 from other work, passed their 39 cases in 15.4, 17.7 and
  19.0 s by the runner's own count (18, 20 and 23 s wall clock, warm-up
  included; the first with an empty compile cache), the warm-up printing
  cold starts of 471, 415 and 664 ms; the median `loadMs` across each
  run's 33 cold starts was 184, 224 and 270 ms. `mise run fix && mise run
  check` exit 0. Bare `mise run --continue-on-error` (808 s) passed every
  task but `test:unit:cli`, where nextest stopped at the first of the
  three tests that ask this Mac's real DNS resolver for `localhost`
  (`fetch_web localhost_is_rejected_on_the_address_the_real_resolver_answers`),
  as on `main`; `test:unit:cli` filtered to exclude those three passes its
  other 9187 tests. No Rust changed.

## Deviations

- Phase 1: `removeRequestPhases` throws when the record cannot be removed,
  unlike `removeServerFiles`, which swallows; the recorder's
  `forgetPredecessor()` catches it so the start-up removal shares the one
  warning, as planned. Its tests in `state.test.js` therefore pin the throw
  rather than mirroring `removeServerFiles`'s silence.
- Phase 1: `responseSent()` is stamped between `res.writeHead` and
  `res.end`; `writeHead` sends no bytes before `end`, so the record still
  precedes the answer's bytes.
- Phase 2: `node --test`'s TAP reporter prints a top-level test's
  diagnostics after its YAML block, not inside it, so a `# cold start` line
  follows the `ok` line of the test that paid it. `tap_counts` reads only the
  summary lines, so it is unaffected; the declaration's test reads each
  test's report up to the next `# Subtest:`.
- Phase 2: the supervision's temporary directories, the daemons' state
  directories included, are removed once every daemon has exited rather
  than 300 ms after the test (D16).
- Phase 2: `tmpDir()` resolves to the directory's path, so that a settled
  supervision can reject it as it does `startDaemon` and `send`.
- Phase 2: an abort stops the daemons without settling the supervision
  itself; the pending wait rejects as a lost connection (D17).
- Phase 2: `request-phase-diagnosis.js` also exports `describeWait`, the
  wording of the failure's second line, so the supervisor renders nothing
  phase-specific itself.
- Phase 2: the forked daemon's IPC channel already holds the test process
  open until the daemon exits, so the referenced SIGKILL timer (D19) is not
  the only thing keeping it alive; the declaration's test pins the outcome
  (no daemon survives the run) rather than the timer's reference.
- Phase 2: `eventually` joins the timing fixture and a new
  `lib/__fixtures__/daemon-processes.js` holds `isAlive` and
  `killSurvivors`, shared by the daemon-lifetime, supervisor and declaration
  tests.
- Phase 2: the guard's refusal is `refuse_unguarded_runtime_suite(name,
  source)`, used by the runtime lane only; the unit lane keeps scanning
  `lib/*.test.js` for bare returns as before.

- Phase 1: the request's handle has no `abandon()` yet; it arrives with
  Phase 3's acquisition budget, its one caller (D25).
- Phase 1: the record gains `playwright_load_began_at_ms`, stamped before
  playwright-core is imported, so the cold start spans the import as well
  as the launch and page setup (D21). `coldStartOf` returns `loadMs` too,
  and `describeColdStart` renders
  `cold start <n>ms (playwright-core load <n>ms, launch <n>ms, page setup <n>ms)`.
- Phase 2: `PHASES` gains `UNRECORDED`: a started daemon with no record of
  the awaited request (none, or another request's) is `unrecorded`, not
  `command` (D22). `describeWait` names the stage of a cold start in
  progress.
- Phase 2: the guard's refusal is `refuse_unguarded_suite(name, source)`,
  used by both design-automation lanes; its recognised declarations are one
  tuple, and a member call such as `PATTERN.test(` no longer counts as one.
- Phase 2: a forked daemon is a `ForkedDaemon` that owns its client and its
  stopping; the supervision only asks it to connect, post and stop.
- Phase 2: the overlapping-request lifetime test bounded the daemon's last
  activity above by the client's receipt of the answer. The daemon stamps
  it when it sees the request end, which follows its answer and can trail
  the client's receipt under contention (seen in CI on ubuntu, and
  reproduced on this Mac in 2 of 2000 requests under CPU load), so the
  bound is the receipt plus the contention allowance.

- Phase 3: the request's `abandon()` stops only its browser-acquisition
  stamps; its answer is still stamped, since the request whose acquisition
  timed out is answered and its record must show when (D26). Accepted by
  the coordinator, 2026-12-27.
- Phase 3: an empty `ACCELERATOR_PLAYWRIGHT_BROWSER_ACQUISITION_MS` reads as
  unset, without a warning (D27). Accepted by the coordinator, 2026-12-27.
- Phase 3: the stage `launch` covers loading playwright-core as well as the
  launch itself; the error names no third stage. Accepted by the
  coordinator, 2026-12-27.
- Phase 3: the planned test of a page-setup step that throws already exists
  as `daemon.test.js`'s `a browser whose request interception fails to
  start is closed and launched afresh`, which passes unchanged through the
  attempt, so no second test was added.
- Phase 3: the lifetime test `a browser that wedges after launch is stopped
  by the command's backstop` asserted the behaviour this phase removes; it
  is replaced by the planned wall-clock-500, budget-4000 test. Accepted by
  the coordinator, 2026-12-27.
- Phase 3: an attempt abandoned from outside (by shutdown) never settles,
  so the request waiting on it is left unanswered whether its browser
  arrives or its steps fail on the closed browser (D29).
- Phase 3: the Decision Log's `Enforced at` anchors for D1 to D4, D15 and
  D21, stale after Phase 2's review fixes or moved by this phase, now
  point at the current lines.
- Phase 3, from PR #351's review: an attempt whose budget runs out while
  playwright-core loads launches no Chromium (D31), and Playwright's launch
  timeout is the budget left at the launch plus 1000 ms, not the whole
  budget plus 1000 ms (D30, superseding D28).
- Phase 3, from PR #351's review: `accelerator design executor` passes the
  three daemon budgets through the daemon spawn's environment allowlist
  (`cli/design-adapters/src/process.rs`), which this plan had left alone;
  without it the documented caller-set budgets never reached the daemon
  (D32).
- Phase 3, from PR #351's review: the request handle's `abandon()` is named
  `acquisitionAbandoned()`, `acquireBrowserWithin` takes the handle as
  `phases`, and `WALL_CLOCK_CEILING` is `BUDGET_CEILING_MS`, since the
  acquisition budget shares it.
- Phase 3, from PR #351's review: a stopping daemon exits through its
  3000 ms fallback when a cold command is waiting, and a launch slower than
  that is ended by playwright-core's exit handler (D33); `PROTOCOL.md` says
  so.
- Phase 3, from PR #351's review: new lifetime tests pin that the daemon
  stops a timed-out request's acquisition stamps, and that a cold command's
  wall clock starts once its page is ready; the budget's ceiling is tested
  at its boundary; the fake's `countOrEvery` takes each switch's unset value
  explicitly and logs `imported` once playwright-core has loaded.
- Phase 3, from PR #351's review: the lifetime test
  `a fast cold start leaves no budget running to touch a later warm command`
  is renamed for what it can observe, that the spent budget neither closes
  the browser nor touches a later command: a missing `clearTimeout` on
  success is not observable from outside, since the settled race ignores
  the timer's rejection.

- Phase 4, 2026-12-27: implemented before Phase 5's gate is met. The gate
  asks for at least 10 tabulated jobs and at least 10 slow first tests;
  six jobs and three slow first tests exist (see Progress). The user
  decided on 2026-12-27 that PP-1022's next macOS experiment waits until
  this flake and the launcher cache-lock flake are fixed on `main`, and a
  PP-1022 experiment was lost to this flake that day, so Phase 4 proceeds
  now on the evidence above. The table keeps growing with each macOS job,
  and Phase 5's post-merge check still applies. Corrected after PR #354's
  review: run 52134378830's two failures were mid-lane tests, the 13th
  `daemonTest` in `daemon-runtime.test.js` (`a click that navigates to an
  internal host is refused`) and the 14th in `test-run.js` (`an operation
  that hangs past the backstop returns a complete envelope`). Tests run one
  after another within a file, so both had already paid the first launch,
  and this warm-up would not have prevented either. What made those
  mid-lane tests wait 30 s is still unattributed: the run was on a base
  from before PR #350 and PR #351, without the phase diagnostics. The
  warm-up is therefore not the fix for that run's failures. What this pull
  request adds for them is that, once it merges, a recurrence on `main`
  names its phase, and Phase 5's post-merge check classifies it as a first
  test or a mid-lane one.
- Phase 4: the fake's `FAKE_PLAYWRIGHT_MARKER_DIR` makes the first launch
  slow (`FAKE_PLAYWRIGHT_FIRST_LAUNCH_MS`) once per directory across
  processes, as Chromium's first run behaves. It first did the same for the
  load of playwright-core (`FAKE_PLAYWRIGHT_FIRST_IMPORT_MS`); PR #354's
  review showed that modelled a cost the runner does not have, and it was
  removed (see below).
- Phase 4: the planned red, the following test failing in `cold-start`
  without a warm-up, stays as a test of its own for each slow first, so the
  suite shows the failure the warm-up removes as well as its removal. The
  warm-up's reported cold start and the following test's answer are
  asserted in one test per slow first, to pay the 11 s once.
- Phase 4: a warm-up whose daemon answers its first page without a cold
  start rejects (D35); a failed warm-up's line reads
  `design-automation: Chromium warm-up failed: ` and the failure.
- Phase 4: the entry point's test builds its browser tree, an empty
  `chrome-headless-shell`, in a temporary directory rather than a committed
  fixture, and finds the daemons a process started with
  `daemonsStartedBy` (`pgrep -P <pid> -f 'run.js daemon'`) in
  `lib/__fixtures__/daemon-processes.js`; the never-returning launch's test
  uses it too. Replaced after PR #354's review by a pid log (D39).

- Phase 4, from PR #354's review: the warm-up's tests no longer model a
  slow first load of playwright-core. One runner profile slows the first
  launch once across processes and every daemon's own load
  (`FAKE_PLAYWRIGHT_IMPORT_MS`), and a new test pins that a following
  test's daemon still pays its own load after the warm-up (D34's Cost, now
  executable). The margins derive from `CONTENTION_ALLOWANCE_MS`: the
  following test's deadline is its own load and start-up plus one
  allowance, and the slow first launch exceeds that deadline by another.
- Phase 4, from PR #354's review: the lane points `NODE_COMPILE_CACHE` at
  `cli/target/design-automation-compile-cache` for the warm-up and the
  suites, and the daemon flushes its compile cache once its browser has
  launched (D36). Not in the plan; the review measured it as the one
  cheap lever on the per-process load.
- Phase 4, from PR #354's review: the lane cuts the warm-up off after
  150 s and treats that like a failed warm-up (D37); the warm-up's daemon
  no longer sets `ACCELERATOR_PLAYWRIGHT_IDLE_MS` (D38), contrary to the
  plan's "20000 through `baseEnv`".
- Phase 4, from PR #354's review: the warm-up's tests find their own
  daemons through `FAKE_PLAYWRIGHT_PID_LOG`, a file the fake appends its
  process id to when it is loaded, and no longer through `pgrep` (D39);
  `daemonsStartedBy` is gone. The entry point's failure path is run as a
  subprocess too, with an empty browser tree. The fake's once-per-directory
  marker is claimed atomically, so of two daemons launching together only
  one pays the slow first launch, as a new test pins.
- Phase 4, from PR #354's review: the pytest helpers that pick out the one
  `node --test` run or the one warm-up run live in
  `tests/unit/tasks/design_automation_lane_runs.py`, shared by both lane
  modules. The unit lane reports 17 suites and 231 cases (floor raised from
  229).

## Accepted Residuals

Left over from the plan review and accepted by the coordinator on
2026-12-27; not implemented by this plan.

- An abandoned browser whose `close()` never settles is not bounded: in a
  daemon that now stays alive after an acquisition timeout, such browsers
  can accumulate. Bounding them would need a new daemon stop reason.
- The harness and its tests keep the directory layout of D11 (the client's
  modules at the `PLAYWRIGHT` root, their tests in `lib/`) rather than
  moving into a directory of their own.
  `run-browser-warm-up.js`, a lane-only entry point, follows the same
  precedent and ships in the plugin's skill directory with the rest of the
  harness (noted again in PR #354's review).

Left over from Phase 3 and accepted by the coordinator on 2026-12-27.

- Two cold commands that overlap on one daemon each run an acquisition of
  their own, as they did before this plan; the acquisition budget bounds
  each, but this plan does not otherwise cover the overlap.

## Open Points

- For Phase 5: on the macOS runner, loading playwright-core is the largest
  and most contention-sensitive part of a cold start, up to 9450 ms of a
  12049 ms cold start in PR #350's run 52077579753. Phase 5's attribution
  must therefore cover the playwright-core load, not only Chromium's
  launch. Phase 4's warm-up does not shorten it: every test's daemon loads
  playwright-core in its own process (D34); only the compile cache (D36)
  touches it, modestly.

- Follow-up, out of this plan's scope (PR #351's review):
  `agents/browser-analyser.md` and `agents/browser-locator.md` surface any
  error without retrying, so the shipped agents never retry the retryable
  `browser-acquisition-timeout`. Allowing them one retry on a retryable
  error belongs to its own work item.

## References

- Original work item: `meta/work/PP-1080-stop-the-design-automation-daemon-tests-timing-out-on-macos.md`
- Research: `meta/research/codebase/2026-12-27-draft-adaz61-design-automation-daemon-macos-timeouts.md`
- Previous plan: `meta/plans/2026-12-26-draft-p8yba0-design-automation-daemon-idle-timer.md`
- PR #345 review: `meta/reviews/prs/345-review-1.md`
- Plan review: `meta/reviews/plans/2026-12-27-draft-adaz61-design-automation-daemon-macos-timeouts-review-1.md`
- Fake-browser harness to follow: `PLAYWRIGHT/lib/daemon-lifetime.test.js:107-187`
- CI experiment harness: `tasks/README.md`, "The ci-experiment namespace"

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.
Entries D1 to D14 were written with the plan; each gains its structured
fields when the code that enforces it lands.

### D1: A record of the latest request, not a history

`request-phases.json` holds only the most recently accepted request. The
tests send one command at a time per daemon, so the latest record is the one
a waiting test needs; a bounded file needs no rotation in a production slot
that lives for a whole session. The request id tells a stale record from the
awaited one.

- **Decided in**: plan
- **Status**: active
- **Alternatives**: an append-only history of every request
- **Why**: as above.
- **Cost**: overlapping requests on one daemon leave only the latest's
  phases.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/request-phases.js` — `      if (latest !== request) return;`
- **Pinned by**:
  - `skills/design/inventory-design/scripts/playwright/lib/request-phases.test.js::a new request's record carries nothing forward from the one before`
  - `skills/design/inventory-design/scripts/playwright/lib/request-phases.test.js::a request superseded by a newer one stamps nothing further`

### D2: Response sent is stamped before the bytes

Stamping in `respond()` before `res.end`, rather than on `finish`, orders the
record before the client can have the answer, so a test never sees a reply
with no record of it. The cost is that a write failing after the stamp would
read as `reply`; a failed loopback write already fails the client's
connection, which the supervisor reports as a lost connection.

- **Decided in**: plan
- **Status**: active
- **Alternatives**: stamp on the response's `finish` event
- **Why**: as above.
- **Cost**: as above.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/daemon.js` — `    phases.responseSent();`
- **Pinned by**:
  - `skills/design/inventory-design/scripts/playwright/lib/daemon-lifetime.test.js::a cold command's phases are recorded in order before its answer arrives`
  - `skills/design/inventory-design/scripts/playwright/lib/daemon-lifetime.test.js::the backstop's answer is the one recorded, and an operation that settles after it changes nothing`

### D3: Cold start spans launch and page setup

The work item names four phases. Page setup (`newContext`, `newPage`,
interception) belongs to acquiring the browser, so it counts as `cold-start`;
the record keeps the launch and page setup apart, and the failure message
and diagnostics print both.

- **Decided in**: plan
- **Status**: active
- **Alternatives**: count page setup as part of the command
- **Why**: as above.
- **Cost**: a stall in page setup and one in the launch share a phase name;
  only the record's stamps tell them apart.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/request-phase-diagnosis.js` — `if (stamped(awaited.playwright_load_began_at_ms) && !stamped(awaited.page_ready_at_ms)) {`
- **Pinned by**:
  - `skills/design/inventory-design/scripts/playwright/lib/request-phase-diagnosis.test.js::a request whose browser acquisition began and whose page is not ready is awaited in its cold start`
  - `skills/design/inventory-design/scripts/playwright/lib/supervised-daemon.test.js::a launch that never returns is named in cold start, with its request and command`

### D4: A shared supervisor, declared through `daemonTest`

One module serves both suites, so every daemon test gains the deadline and
the leak fix at once and the two copies of the helpers cannot drift. The
declaration carries the test's timeout, which `node:test` does not expose to
a body, so the deadline follows it. The bare-return guard learns the new
opener, and refuses a suite where it finds no body, rather than losing sight
of the bodies.

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a supervisor each suite calls from its own `test` bodies
- **Why**: as above.
- **Cost**: the guard must learn every new declaration name.
- **Enforced at**:
  - `skills/design/inventory-design/scripts/playwright/daemon-test-declaration.js` — `export function daemonTestsAgainst(config, { test } = { test: nodeTest }) {`
  - `tasks/test/design_automation.py` — `_TEST_DECLARATIONS = ("test", "it", "daemonTest")`
  - `tasks/test/design_automation.py` — `if not _test_callback_ranges(source):`
- **Pinned by**:
  - `skills/design/inventory-design/scripts/playwright/lib/daemon-test-declaration.test.js::runs under node --test, failing before its timeout named by phase, reporting cold starts and leaving no daemon`
  - `tests/unit/tasks/test_design_automation_bare_returns.py::test_a_bare_return_inside_a_test_body_is_reported`
  - `tests/unit/tasks/test_design_automation_bare_returns.py::test_a_suite_with_no_recognised_test_body_is_refused`

### D5: A 1 s diagnosis allowance

The deadline is the test's timeout less 1 s. The supervisor rejects at the
deadline itself, without waiting for its daemons to exit or the body to
unwind, so the allowance only has to cover reading two small files and
sending signals; both timers live in the same process and the supervisor's
is due first, so a busy event loop delays both alike. A larger allowance
would shrink short tests' budgets (the idle-shutdown test has 5 s) for no
gain. Decided by the coordinator on 2026-12-27: the 1 s allowance is
acceptable.

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a larger allowance
- **Why**: as above.
- **Cost**: each runtime test's effective budget shrinks by 1 s.
- **Enforced at**:
  - `skills/design/inventory-design/scripts/playwright/daemon-test-declaration.js` — `export const DIAGNOSIS_ALLOWANCE_MS = 1000;`
  - `skills/design/inventory-design/scripts/playwright/daemon-test-declaration.js` — `deadlineMs: timeout - DIAGNOSIS_ALLOWANCE_MS,`
- **Pinned by**:
  - `skills/design/inventory-design/scripts/playwright/lib/daemon-test-declaration.test.js::runs under node --test, failing before its timeout named by phase, reporting cold starts and leaving no daemon`
  - `skills/design/inventory-design/scripts/playwright/lib/daemon-test-declaration.test.js::refuses, naming the test, to be declared without a timeout that leaves room to diagnose`

### D6: Each suite keeps its own start-up budget and environment

test-run keeps 6 s and daemon-runtime 10 s, and each passes its own
`baseEnv`, so migrating changes no budget or environment value and needs no
evidence under the work item's rule.

- **Decided in**: plan
- **Status**: active
- **Alternatives**: one start-up budget and environment for both suites
- **Why**: as above.
- **Cost**: the two suites' declarations differ in values a reader may
  expect to match.
- **Enforced at**:
  - `skills/design/inventory-design/scripts/playwright/daemon-runtime.test.js` — `  startUpMs: 10000,`
  - `skills/design/inventory-design/scripts/playwright/test-run.js` — `  startUpMs: 6000,`
- **Pinned by**: the runtime lane, `mise run test:integration:design-automation`

### D7: The warm-up runs in the lane task, once, and never decides the lane

A `before` hook in each file would still launch twice at once. A step in the
lane's own task runs once, before both files, which is inside the lane
rather than its scheduling. Its 120 s deadline bounds a step that did not
exist, not a test, so it is not a raised budget. A failed warm-up must not
fail a lane whose tests might pass; the suites, now diagnosable, decide.
Decided by the coordinator on 2026-12-27: the 120 s warm-up deadline is
acceptable.

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - a `before` hook in each suite
  - `--test-concurrency=1` for the runtime lane
  - fail the lane when the warm-up fails
- **Why**: as above.
- **Cost**: the lane pays one more cold start, outside any test, and a
  failed warm-up leaves the suites to pay the first one themselves.
- **Enforced at**:
  - `tasks/test/integration.py` — `    _warm_up_the_browser(context, root, runtime_trees)`
  - `tasks/test/integration.py` — `    if not warm_up.ok:`
  - `skills/design/inventory-design/scripts/playwright/run-browser-warm-up.js` — `const WARM_UP_DEADLINE_MS = 120000;`
- **Pinned by**:
  - `tests/unit/tasks/test_design_automation_runtime_trees.py::test_the_browser_warms_up_before_the_suites_against_the_same_trees`
  - `tests/unit/tasks/test_design_automation_runtime_trees.py::test_only_the_suites_decide_the_lane_whatever_the_warm_up_did`

### D8: The acquisition bound keeps today's launch value

180 s is Playwright's default launch timeout, the launch bound in force
today, so making it explicit raises nothing and needs no evidence. Page
setup, which the wall clock bounded, now falls under the same 180 s, a
tighter bound by default. Lowering it is not justified: the observed tail
exceeds 30 s. Its value to this item is the named error and the closing of a
late browser; the tests rely on the supervisor's deadline, not on it.

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a lower default, justified by the observed cold starts
- **Why**: as above.
- **Cost**: a stalled cold start still takes three minutes to answer by
  default.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/daemon.js` — `const BROWSER_ACQUISITION_DEFAULT_MS = 180000;`
- **Pinned by**: `skills/design/inventory-design/scripts/playwright/lib/daemon.test.js::Playwright's launch timeout is the acquisition budget left at the launch, plus one second`

### D9: Evidence from runs that happen anyway, then one bounded experiment

macOS runners are scarce, and every pull request already runs macOS
integration. A single A/A experiment of at most 10 repetitions on `main`
fills any shortfall, through `ci-experiment:push` only and without
`--save-caches`. It counts toward the work item's 40-job window.

### D10: Three pull requests

Phases 1 and 2 (Requirement 1) land first, as the work item's Dependencies
anticipate. Phase 3 follows in a second pull request, unconditionally.
Phase 4 is the third, and merges only on Phase 5's decision, so the
evidence-gated warm-up never holds the acquisition bound back.

### D11: The harness sits beside the daemon, not in it

`lib/` holds the daemon's runtime modules. The recorder is the daemon's, so
it lives there; the classifier, supervisor, declaration and warm-up are the
client's, so they live at the `PLAYWRIGHT` root beside `runtime-preflight.js`.
Their tests sit in `lib/` because the unit lane discovers `lib/*.test.js`
and nothing else.

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a directory of the harness's own
- **Why**: as above.
- **Cost**: the harness's tests sit apart from the modules they test.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/supervised-daemon.js` — `const RUN_JS = resolve(import.meta.dirname, 'run.js');`
- **Pinned by**: the unit lane's suite floor, `mise run test:unit:design-automation`

### D12: Requests are matched by an id the client sends

The supervisor sends a fresh `x-accelerator-request-id` per request and the
daemon records it, so matching a record to a wait needs no counter kept in
step on each side of a process boundary.

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a request counter kept by both client and daemon
- **Why**: as above; an id outside 1 to 64 of `[A-Za-z0-9._-]` is recorded
  as `null`, so a client cannot write arbitrary text into the slot.
- **Cost**: a client that sends no id cannot tell its record from another's.
- **Enforced at**:
  - `skills/design/inventory-design/scripts/playwright/lib/errors.js` — `export const REQUEST_ID_HEADER = 'x-accelerator-request-id';`
  - `skills/design/inventory-design/scripts/playwright/lib/daemon.js` — `const RECORDABLE_REQUEST_ID = /^[A-Za-z0-9._-]{1,64}$/;`
- **Pinned by**: `skills/design/inventory-design/scripts/playwright/lib/daemon-lifetime.test.js::a request's id is recorded only when it is 1 to 64 of the permitted characters`

### D13: The record is an always-on production diagnostic

The daemon writes `request-phases.json` in every slot, not only under test:
a hang in a user's session is diagnosed from the same record. It is
documented as diagnostic, carries `protocol: 1`, and is not an interface the
executor reads.

- **Decided in**: plan
- **Status**: active
- **Alternatives**: write the record only when a test asks for it
- **Why**: as above.
- **Cost**: two to five small atomic writes per command in every session.
- **Enforced at**:
  - `skills/design/inventory-design/scripts/playwright/lib/daemon.js` — `const requestPhases = requestPhaseRecorder({`
  - `skills/design/inventory-design/scripts/playwright/lib/daemon.js` — `requestPhases.forgetPredecessor();`
- **Pinned by**:
  - `skills/design/inventory-design/scripts/playwright/lib/daemon-lifetime.test.js::a predecessor's record is gone before the daemon listens`
  - `skills/design/inventory-design/scripts/playwright/lib/daemon-lifetime.test.js::a record that cannot be written fails no command and warns once`

### D14: One bound per span of a cold command

Acquisition owns launch and page setup, and the wall clock starts once the
page is ready. Two bounds on page setup would make which error a stall gets
depend on configuration, one recoverable and one fatal.

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep arming the wall clock once Chromium has launched,
  so that it also bounds page setup
- **Why**: as above.
- **Cost**: a page-setup stall that answered `wall-clock-exceeded` after the
  wall clock plus its grace now waits for the acquisition budget, 180 s by
  default.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/daemon.js` — `          onPageReady: () => {`
- **Pinned by**: `skills/design/inventory-design/scripts/playwright/lib/daemon-lifetime.test.js::a page setup that wedges is answered by the acquisition budget, and the wall clock, started once the page is ready, never fires`

### D15: The fake's wedged close leaves its browser running

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: a wedged close that still rejects the page's pending
  evaluations
- **Why**: the test of a late answer after the backstop needs the operation
  to settle on its own after the backstop while the daemon is held in its
  shutdown; a close that ended the evaluations would settle it at once.
- **Cost**: a test using the switch must SIGKILL its daemon itself, since
  its shutdown never completes.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/__fixtures__/playwright-that-evaluates-in-node/node_modules/playwright-core/index.mjs` — `        if (switches.closeNeverSettles) {`
- **Pinned by**: `skills/design/inventory-design/scripts/playwright/lib/daemon-lifetime.test.js::the backstop's answer is the one recorded, and an operation that settles after it changes nothing`

### D16: A supervision's temporary directories go once its daemons have exited

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: remove them 300 ms after the test, as the suites' own
  helpers did
- **Why**: a daemon still writing its stop record made a timed removal fail
  `ENOTEMPTY`; removing after every daemon has exited races nothing, and
  keeps the state directory readable for a diagnosis made after a daemon
  stopped on its own.
- **Cost**: a daemon that never exits leaves its directories behind.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/supervised-daemon.js` — `  #removeTmpDirsOnceDaemonsHaveGone() {`
- **Pinned by**: none; the outcome is the absence of a removal failure.

### D17: An abort stops the daemons and lets the pending wait report it

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: settle the supervision itself with the abort's reason
- **Why**: stopping a daemon destroys its open requests, so the wait the
  body is blocked on rejects as a lost connection carrying the daemon's
  phase and evidence; settling on the abort would discard that diagnosis
  for `node --test`'s bare cancellation.
- **Cost**: a body blocked on something other than a daemon wait is not
  ended by the abort; the deadline, which comes first, ends it.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/supervised-daemon.js` — `  #stopOnAbort = () => this.#stopDaemons();`
- **Pinned by**:
  - `skills/design/inventory-design/scripts/playwright/lib/supervised-daemon.test.js::an aborted test leaves no daemon running, and its browser is closed`
  - `skills/design/inventory-design/scripts/playwright/lib/daemon-test-declaration.test.js::stops its daemon when the test's signal aborts`

### D18: The deadline diagnoses the most recent pending wait

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: diagnose every pending wait
- **Why**: the suites wait on one daemon interaction at a time; the latest
  wait is the one the body is blocked on.
- **Cost**: concurrent waits on several daemons report only the latest.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/supervised-daemon.js` — `    const latestWait = [...this.#pendingWaits].at(-1);`
- **Pinned by**: `skills/design/inventory-design/scripts/playwright/lib/supervised-daemon.test.js::a command that never settles is named in its command`

### D19: A referenced SIGKILL timer follows every SIGTERM

- **Decided in**: plan
- **Status**: active
- **Alternatives**: SIGTERM alone; an unreferenced timer
- **Why**: a daemon wedged in its shutdown never exits on SIGTERM, and the
  test process must not leave it running after the file's last test.
- **Cost**: a wedged daemon holds its test file open for up to 5 s.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/supervised-daemon.js` — `    const sigkill = setTimeout(() => this.#killWithItsBrowser(), SIGKILL_GRACE_MS);`
- **Pinned by**:
  - `skills/design/inventory-design/scripts/playwright/lib/supervised-daemon.test.js::a daemon wedged in its shutdown neither delays the deadline nor survives it`
  - `skills/design/inventory-design/scripts/playwright/lib/daemon-test-declaration.test.js::runs under node --test, failing before its timeout named by phase, reporting cold starts and leaving no daemon`

### D20: A settled supervision refuses every further daemon interaction

- **Decided in**: plan
- **Status**: active
- **Alternatives**: let a body running on after the deadline keep using it
- **Why**: a body unwinding after the deadline could otherwise start a
  daemon nothing would stop.
- **Cost**: none observed.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/supervised-daemon.js` — `    if (this.#closure.failed) throw this.#closure.error;`
- **Pinned by**: `skills/design/inventory-design/scripts/playwright/lib/supervised-daemon.test.js::a body that overruns with no daemon wait pending is stopped at the deadline, and can start no daemon after it`

### D21: The cold start begins when playwright-core starts loading

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: stamp `browser_launch_began_at_ms` before the import;
  document the import as part of `command`
- **Why**: the import of playwright-core is part of the first command's
  browser acquisition, the window this work item is about; a stall in it
  was classified as `command`. A stamp of its own keeps the launch's own
  span unchanged and shows the import's share (about 140 ms of a cold
  start on this Mac).
- **Cost**: one more atomic write per cold command; a field the cold-start
  line and the record both carry.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/daemon.js` — `    phases.playwrightLoadBegan();`
- **Pinned by**:
  - `skills/design/inventory-design/scripts/playwright/lib/daemon-lifetime.test.js::a slow load of playwright-core is recorded inside the cold start, before the launch began`
  - `skills/design/inventory-design/scripts/playwright/lib/supervised-daemon.test.js::a load of playwright-core that never finishes is named in cold start, loading playwright-core`

### D22: A request the daemon has no record of is `unrecorded`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: classify it as `command`, as before
- **Why**: a request with no record has not had its body read by the
  daemon, or was overtaken by another request; calling it `command` points
  at an operation that never began.
- **Cost**: a fifth phase name in the failure wording and the docs.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/request-phase-diagnosis.js` — `  if (!awaited) return PHASES.UNRECORDED;`
- **Pinned by**: `skills/design/inventory-design/scripts/playwright/lib/request-phase-diagnosis.test.js::a request with no record is awaited unrecorded`

### D23: The SIGKILL escalation kills the daemon's descendants too

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: bound `browser.close()` in the daemon's shutdown;
  record Chromium's pid in the slot
- **Why**: Playwright launches Chromium in a process group of its own and
  kills it from the daemon's exit handler, which never runs on SIGKILL; a
  wedged Chromium then outlives the daemon. Reading the process table
  before the SIGKILL finds Chromium as the daemon's child and kills its
  group, without changing the daemon's shutdown, on which the backstop
  test's wedged close relies (D15).
- **Cost**: one `ps` call per escalation; a descendant's pid could in
  principle be reused between the read and the kill.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/supervised-daemon.js` — `      killOutright(pgid === pid ? -pid : pid);`
- **Pinned by**: `skills/design/inventory-design/scripts/playwright/lib/supervised-daemon.test.js::a daemon wedged in its shutdown takes its browser's processes with it when it is killed`

### D24: A daemon forked over IPC stops when its parent disconnects

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: rely on the idle timer, which never runs mid-request
- **Why**: a test process killed outright (a CI cancel, an outer timeout)
  left its supervised daemons running.
- **Cost**: a sixth stop reason, `parent-gone`; the launcher forks no IPC
  channel, so production daemons are unaffected.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/daemon.js` — `  if (process.channel) process.on('disconnect', () => shutdown('parent-gone'));`
- **Pinned by**: `skills/design/inventory-design/scripts/playwright/lib/daemon-lifetime.test.js::a daemon forked over IPC stops when its parent dies`

### D25: `abandon()` arrives with its caller

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: keep it from Phase 1, tested only on the recorder
- **Why**: nothing in Phase 1 or 2 calls it; Phase 3's acquisition attempt
  is its one caller, and its daemon-level tests are what demand it.
- **Cost**: Phase 3 adds a method and its recorder test.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/request-phases.js` — `      if (latest !== request) return;`
- **Pinned by**: `skills/design/inventory-design/scripts/playwright/lib/request-phases.test.js::a request superseded by a newer one stamps nothing further`

### D26: An abandoned request stops its acquisition stamps, not its answer

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: an `abandon()` after which the request stamps nothing,
  as the plan worded it
- **Why**: the request whose acquisition timed out is still answered, and
  its record must show when; only the late browser's stamps would mislead.
- **Cost**: the handle has two kinds of stamp.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/request-phases.js` — `      if (!acquisitionAbandoned) stamp(phase);`
- **Pinned by**: `skills/design/inventory-design/scripts/playwright/lib/request-phases.test.js::an abandoned request's browser acquisition stamps nothing further, and its answer is still recorded`

### D27: An empty budget variable reads as unset

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: warn and use the default, as for any other non-number
- **Why**: `VAR=` in a shell or a CI matrix is how a variable is cleared,
  and the daemon's other budgets already read it as unset.
- **Cost**: a mistyped empty value passes without a warning.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/daemon.js` — `  if (raw === undefined || raw === '') return defaultMs;`
- **Pinned by**: `skills/design/inventory-design/scripts/playwright/lib/daemon.test.js::an unset or empty budget is the default, without a warning`

### D28: Playwright's launch timeout sits one second past the budget

- **Decided in**: plan
- **Status**: superseded by D30
- **Alternatives**: leave Playwright's launch timeout at its default, or
  set it to the budget itself
- **Why**: at the budget itself, Playwright's timeout and the race timer
  would contend, and Playwright's would answer `internal-error`; past it,
  the race timer always answers first, with the typed error.
- **Cost**: a launch that Playwright would have abandoned at the budget runs
  one second longer in the background. This understated it: Playwright times
  its launch from the launch call, not from the budget's start, so a launch
  begun late in the budget could run for up to a whole further budget plus
  one second beside the client's retry (PR #351's review). D30 corrects it.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/daemon.js` — `          timeout: budgetRemaining() + LAUNCH_TIMEOUT_MARGIN_MS,`
- **Pinned by**: `skills/design/inventory-design/scripts/playwright/lib/daemon.test.js::Playwright's launch timeout is the acquisition budget left at the launch, plus one second`

### D29: Shutdown abandons every acquisition in flight, leaving its request unanswered

- **Decided in**: plan
- **Status**: active
- **Alternatives**: answer the waiting request with `daemon-stopping`; let
  the attempt finish and close the browser it assigned
- **Why**: a browser that arrives once shutdown has closed the daemon's own
  would otherwise outlive the daemon or be assigned to a stopping daemon;
  the waiting request's connection ends with the daemon, as it did before.
- **Cost**: the client of a cold command interrupted by a stop sees a lost
  connection rather than an envelope.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/daemon.js` — `    for (const attempt of pendingAcquisitions) attempt.abandon();`
- **Pinned by**: `skills/design/inventory-design/scripts/playwright/lib/daemon-lifetime.test.js::a daemon stopped during a slow launch closes the browser when it arrives, and exits`

### D30: Playwright's launch timeout is the budget left at the launch, plus one second

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: the whole budget plus one second (D28)
- **Why**: Playwright times its launch from the launch call. Given the
  whole budget, a launch begun after a slow load of playwright-core could
  outlive the answered timeout by up to a further budget, beside the
  client's retry; given what remains, an abandoned launch ends at most one
  second after the budget, the bound D28 meant.
- **Cost**: a launch that begins with little budget left gets little time,
  though the budget would have answered by then anyway.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/daemon.js` — `          timeout: budgetRemaining() + LAUNCH_TIMEOUT_MARGIN_MS,`
- **Pinned by**: `skills/design/inventory-design/scripts/playwright/lib/daemon.test.js::Playwright's launch timeout is the acquisition budget left at the launch, plus one second`

### D31: An attempt abandoned during the load launches no Chromium

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: launch and close the late browser once it arrives, as
  for an attempt abandoned during the launch
- **Why**: the load of playwright-core is the largest and most
  contention-sensitive part of a cold start on macOS, so it is where the
  budget most often runs out; launching after it only adds a Chromium beside
  the client's retry, or beside a daemon that is stopping.
- **Cost**: none beyond one check after the load.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/daemon.js` — `      if (abandoned) return UNSETTLED;`
- **Pinned by**:
  - `skills/design/inventory-design/scripts/playwright/lib/daemon-lifetime.test.js::a load of playwright-core that outlasts its budget is answered as timed out in launch, and its attempt never launches Chromium`
  - `skills/design/inventory-design/scripts/playwright/lib/daemon-lifetime.test.js::a daemon stopped while playwright-core loads launches no Chromium once the load ends`

### D32: The executor passes the daemon's three budgets through

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: document the budgets as reaching only a daemon started
  directly, as the tests start it
- **Why**: `PROTOCOL.md` documents `ACCELERATOR_PLAYWRIGHT_IDLE_MS`,
  `ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_MS` and
  `ACCELERATOR_PLAYWRIGHT_BROWSER_ACQUISITION_MS` as set by the caller, and
  the changelog tells users to set the idle budget, but the daemon spawn
  cleared its environment to `PATH`, `HOME` and `TMPDIR`, so a caller's value
  was silently dropped. The allowlist exists to keep the browser auth
  variables out of the daemon; three numeric budgets carry no secret.
- **Cost**: a daemon reused by a later caller keeps the budgets it started
  with.
- **Enforced at**: `cli/design-adapters/src/process.rs` — `    "ACCELERATOR_PLAYWRIGHT_BROWSER_ACQUISITION_MS",`
- **Pinned by**: `cli/design-adapters/src/process.rs::tests::the_daemon_environment_carries_the_callers_daemon_budgets`

### D33: A stopping daemon still exits through its 3 s fallback when a cold command waits

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: destroy the waiting command's connection on stop, so
  `server.close()` completes and the daemon exits at once
- **Why**: exiting at once would leave every late browser to playwright-core
  rather than only those slower than 3 s; waiting closes a browser that
  arrives within the fallback through the daemon's own path, and
  playwright-core's exit handler kills any browser process it has started
  but not finished launching.
- **Cost**: a daemon stopped during a cold start always takes 3 s to exit,
  and a launch slower than that is ended by playwright-core, not by the
  daemon.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/daemon.js` — `    setTimeout(() => process.exit(reason === 'wall-clock' ? 2 : 0), 3000).unref();`
- **Pinned by**: `skills/design/inventory-design/scripts/playwright/lib/daemon-lifetime.test.js::a daemon stopped during a slow launch closes the browser when it arrives, and exits`

### D34: The warm-up runs a supervised daemon's first page, not a bare launch

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - launch Chromium from the warm-up's own process with playwright-core
  - import playwright-core in the lane task's process, and launch nothing
- **Why**: the measured first-test excess on the macOS runner is
  Chromium's first launch and page setup (first launches of 691 to 2148 ms
  against later medians of 264 to 572 ms). A daemon started through the
  supervisor takes exactly a runtime test's path, the same driver tree,
  Chromium and page setup, so it pays that first launch where a test would
  have, and it inherits the supervisor's deadline, phase diagnosis and
  teardown. Corrected after PR #354's review: this entry first also
  credited the warm-up with a first load of playwright-core, warmed in the
  OS file cache. The evidence shows no such first load (first-test loads
  of 1112 to 2127 ms sit inside the per-job medians of 1.1 to 2.1 s), and
  after the first daemon reads its files they stay cached anyway.
- **Cost**: each test's daemon is still a fresh Node process that parses,
  compiles and evaluates playwright-core itself, and that per-process load
  is the part that grows under contention mid-lane (4.6 to 6.1 s at worst
  so far); the warm-up does nothing for it. The compile cache (D36) is the
  only lever on it here.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/browser-warm-up.js` — `const FIRST_PAGE = { protocol: 1, command: 'navigate', url: 'about:blank' };`
- **Pinned by**:
  - `skills/design/inventory-design/scripts/playwright/lib/browser-warm-up.test.js::a warm-up pays the slow first launch itself and reports it, so the following test is answered in time`
  - `skills/design/inventory-design/scripts/playwright/lib/browser-warm-up.test.js::a warm-up does not spare the following test its own daemon's load of playwright-core`

### D35: A warm-up whose first page paid no cold start has failed

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: report the warm-up as complete whatever the daemon
  answered
- **Why**: a daemon that answers its first page without acquiring a browser
  (playwright-core missing, Chromium refusing to start) has warmed nothing;
  reporting that as a completed warm-up would hide it behind a success line.
- **Cost**: none beyond the failure line; the suites still decide the lane.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/browser-warm-up.js` — `reported no cold start`
- **Pinned by**: `skills/design/inventory-design/scripts/playwright/lib/browser-warm-up.test.js::a warm-up whose browser cannot be acquired rejects with the daemon's answer`

### D36: Every node process in the lane shares one compile cache, flushed once the browser has launched

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - no compile cache
  - a cache directory per suite or per daemon
  - rely on Node writing the cache at exit
- **Why**: the per-process load of playwright-core is the cost that grows
  under contention, and the warm-up cannot touch it (D34). Node's compile
  cache (`NODE_COMPILE_CACHE`, Node 22.1; `module.flushCompileCache()`,
  Node 22.10) lets later processes skip compiling what an earlier one
  compiled. One lane-owned directory, set in the environment the lane
  hands both the warm-up and `node --test`, reaches every daemon through
  the supervisor's `{ ...process.env }`. Node writes the cache only at a
  clean exit, which a daemon SIGKILLed after its 5 s grace never reaches,
  so the daemon flushes it itself once Chromium has launched, by which
  point playwright-core's lazily loaded modules are in it too. Measured
  locally by the review (M-series, 16 cores, Node 22.23.4, `import()` of
  the driver tree's `playwright-core/index.mjs`): about 20% less
  uncontended (150 to 118 ms) and about 10 to 15% less under 48
  concurrent imports. A local re-run during this change saw 567 to 465 ms
  uncontended and 1508/1302 to 1085/871 ms (median, two rounds) under 48
  concurrent imports on a busier machine. No CI gain is claimed until
  macOS `loadMs` is compared across jobs (Phase 5's post-merge check).
- **Cost**: a directory under `cli/target/` that grows with each Node or
  playwright-core version (Node keys entries by both); one flush per
  daemon, a no-op without `NODE_COMPILE_CACHE` and on a Node without
  `flushCompileCache`.
- **Enforced at**:
  - `tasks/test/integration.py` — `    return {**runtime_trees, "NODE_COMPILE_CACHE": str(_LANE_COMPILE_CACHE)}`
  - `skills/design/inventory-design/scripts/playwright/lib/daemon.js` — `    nodeModule.flushCompileCache?.();`
- **Pinned by**:
  - `tests/unit/tasks/test_design_automation_runtime_trees.py::test_every_node_process_in_the_lane_shares_one_lane_owned_compile_cache`
  - `skills/design/inventory-design/scripts/playwright/lib/daemon.test.js::a daemon with a compile cache writes it once its browser is up, without waiting to exit`

### D37: The lane cuts the warm-up off after 150 s

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: rely on the warm-up's own 120 s deadline alone
- **Why**: the 120 s deadline plus the supervisor's 5 s SIGKILL grace
  bounds the warm-up only if its Node process exits once its daemon has
  gone; a handle outside the supervisor's model, such as a surviving
  grandchild holding the daemon's stderr open, would hold the lane until
  the CI job's own timeout. An outer `timeout` keeps D7's guarantee: a
  warm-up cut off is reported like any failed warm-up, and the suites
  still run and decide the lane.
- **Cost**: none while the warm-up's own deadline works; 25 s past it
  otherwise.
- **Enforced at**: `tasks/test/integration.py` — `_BROWSER_WARM_UP_CUT_OFF_S = 150`
- **Pinned by**: `tests/unit/tasks/test_design_automation_runtime_trees.py::test_a_warm_up_past_its_deadline_is_cut_off_and_the_suites_decide`

### D38: The warm-up's daemon keeps the daemon's own idle limit

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: the suites' 20000 ms `ACCELERATOR_PLAYWRIGHT_IDLE_MS`
- **Why**: the daemon's idle timer is disarmed while a request is in
  flight, so it never bounds the warm-up's one request, and the warm-up
  daemon is stopped by the supervisor when the warm-up settles, or by
  itself when its parent disconnects (D24). 20000 was copied from the
  suites with nothing depending on it.
- **Cost**: none.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/browser-warm-up.js` — `      tmpPrefix: 'browser-warm-up-',`
- **Pinned by**: `skills/design/inventory-design/scripts/playwright/lib/browser-warm-up.test.js::a warm-up whose launch never returns rejects in its cold start at its deadline, leaving no daemon`

### D39: The warm-up's tests find their daemons by the pid each records when it loads the fake

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - `pgrep -P <pid> -f 'run.js daemon'`
  - drop `concurrency: true` from the describe
- **Why**: a child-of-this-process match inside a concurrent describe sees,
  and in cleanup could SIGKILL, a sibling test's daemon; a pid log per test
  names only that test's daemons, needs no `pgrep`, and cannot pass by
  finding nothing when a tool is missing, since each test asserts the
  count it expects.
- **Cost**: a daemon that never loads playwright-core is not listed, so
  the entry point's failure path asserts that no daemon loaded
  playwright-core rather than that none started.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/__fixtures__/daemon-processes.js` — `export function daemonsThatLoadedTheFake(pidLog) {`
- **Pinned by**:
  - `skills/design/inventory-design/scripts/playwright/lib/browser-warm-up.test.js::a warm-up whose launch never returns rejects in its cold start at its deadline, leaving no daemon`
  - `skills/design/inventory-design/scripts/playwright/lib/browser-warm-up.test.js::warms up against the runtime trees, prints its cold start, exits 0 and leaves no daemon`
