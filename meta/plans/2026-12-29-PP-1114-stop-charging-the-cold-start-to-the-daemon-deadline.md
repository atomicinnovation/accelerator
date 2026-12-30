---
type: "plan"
id: "2026-12-29-PP-1114-stop-charging-the-cold-start-to-the-daemon-deadline"
title: "Stop Charging a Daemon Test's Cold Start to Its Deadline Implementation Plan"
date: "2026-12-29T23:32:45+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:PP-1114"
parent: "work-item:PP-1114"
derived_from: ["codebase-research:2026-12-29-PP-1114-mid-lane-cold-start-deadline"]
tags: ["design-automation", "playwright", "daemon", "ci", "macos", "flakes"]
revision: "d9a8f5f070c25dbbee1bcb12f1fb6cc312d1e997"
repository: "accelerator"
last_updated: "2026-12-30T04:20:02+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Stop Charging a Daemon Test's Cold Start to Its Deadline Implementation Plan

## Overview

On `macos-latest`, mid-lane design-automation daemon tests fail with
`DaemonDeadlinePassed` naming `cold-start` when their own daemon's Chromium
cold start takes longer than the test's daemon deadline (PP-1114). The
supervisor charges the cold start to the same fixed deadline as the test's
commands. This plan has the supervisor *extend* its deadline by the time
its daemons' cold starts have *spent*, up to a *cold-start bound* for
the whole supervision, and fail naming `cold-start` once a running cold
start has spent the bound. `daemonTest` gives every runtime test the bound and adds it to the
test's `node --test` timeout.

All paths are relative to the repository root. `PLAYWRIGHT` stands for
`skills/design/inventory-design/scripts/playwright`.

## Current State Analysis

- `daemonTest` turns a test's timeout into one deadline of `timeout - 1000`
  ms (`PLAYWRIGHT/daemon-test-declaration.js:6-25`). The supervisor arms it
  once, before the body runs, and never moves it
  (`PLAYWRIGHT/supervised-daemon.js:268-270`); start-up, the cold start, the
  commands and the body share it.
- When it fires, `#deadlinePassed` diagnoses the latest pending wait from
  the daemon's `request-phases.json` and rejects every pending wait
  (`supervised-daemon.js:323-354`).
- Each of the 39 runtime tests starts exactly one daemon; a daemon pays one
  cold start, on its first browser command (`PLAYWRIGHT/lib/daemon.js:328-339`).
  The daemon stamps `playwright_load_began_at_ms`,
  `browser_launch_began_at_ms`, `browser_launched_at_ms` and
  `page_ready_at_ms` on the request's record, which holds only the latest
  request (`PLAYWRIGHT/lib/request-phases.js`). `coldStartOf` turns a
  complete record into durations (`PLAYWRIGHT/request-phase-diagnosis.js:28-44`),
  and `#send` reads it after each answer to report `# cold start`
  (`supervised-daemon.js:426-439`).
- The daemon already keeps the cold start out of its first command's
  operation budget (`PLAYWRIGHT/lib/daemon.js:774-776`, checked by
  `PLAYWRIGHT/test-run.js:184`). Its own browser-acquisition budget defaults
  to 180 s (`lib/daemon.js:41`); the runtime suites do not set it.
- `browser-warm-up.js`, `lib/browser-warm-up.test.js` and
  `lib/__fixtures__/warm-up-runner.js` call `superviseDaemons` directly,
  not through `daemonTest`.
- Neither runtime file imports `node:test`; both declare every test through
  `daemonTestsAgainst(...)`. Nothing enforces that.
- `daemonTestsAgainst(config, { test } = { test: nodeTest })` loses
  `nodeTest` when given any options object without `test`.

## Desired End State

- A pure `daemon-deadline.js` module owns the arithmetic: how long a
  request's cold start has spent and whether it is still running, how long
  a supervision has left, and whether a cold start has outlasted its
  bound.
- `superviseDaemons` takes `coldStartBoundMs`, default `0`, which keeps
  today's behaviour exactly. With a positive bound, the deadline is
  extended by each daemon's cold start spent so far (completed or in
  progress, whatever phase its request is now in), capped at the bound
  for the whole supervision; and it fails, naming `cold-start`, once a
  running cold start has spent the bound.
- `daemonTestsAgainst(config, { test })` reads `coldStartBoundMs` from
  `config`, defaulting to an exported `COLD_START_BOUND_MS`; it passes the
  bound to the supervision and registers the test with `node --test`
  timeout `timeout + coldStartBoundMs`. A test's declared `timeout` keeps
  its meaning: the time it may take apart from its cold start.
- `COLD_START_BOUND_MS` is sized by Phase 3's evidence: at least 5 s above
  the largest cold start in it, so at least 31749 ms; 32000 ms unless the
  evidence asks for more. It stays far below the daemon's 180 s acquisition
  budget, so the supervisor names a stalled cold start first.
- The lane refuses a runtime file that imports `node:test` or overrides
  `coldStartBoundMs`.
- `tasks/README.md`'s design-automation section defines the daemon
  deadline and the cold-start bound, and a test holds its stated bound to
  the code's.

### Key Discoveries:

- One cold start per daemon, measurable from the daemon's own stamps, on
  the same `Date.now()` clock `describeWait` already compares against
  (`supervised-daemon.js:349`).
- A completed cold start must keep its credit while its own request's
  command is still running; counting only the `cold-start` phase would
  drop the credit at `page_ready_at_ms`.
- A pending wait leaves its set, and `#send` continues after the answer, in
  adjacent microtasks; no timer can run between them, so no check sees a
  request's cold start both as pending and as remembered.
- `lib/supervised-daemon.test.js` and `lib/supervised-daemon-phases.test.js`
  assert failures arrive within `[bound - 50, bound + 5000]`
  (`assertArrivedAtItsBound`, `lib/__fixtures__/supervised-daemons.js:39-44`)
  and use its `CASE_TIMEOUT_MS = DEADLINE_MS + 10000`; the fake browser's
  `FAKE_PLAYWRIGHT_LAUNCH_MS` and `FAKE_PLAYWRIGHT_IMPORT_MS` delay every
  launch and load.
- `lib/daemon-test-declaration.test.js` asserts the declared suite starts
  3 daemons and that an injected `test` is registered with timeout 20000.
- The unit lane starts every suite file at once, so its wall time is its
  slowest suite's: about 14.4 s,
  `lib/browser-warm-up-slow-first-launch.test.js`, run alone. A suite's
  top-level `describe` blocks run one after another, so long waits go in a
  suite file of their own (`tasks/README.md`, "The design-automation unit
  lane").

## What We're NOT Doing

- Changing the daemon, its protocol or its acquisition budget.
- Sharing a browser or daemon across tests, or running the two runtime
  files one after the other.
- Retrying a stalled launch.
- Capturing Chromium's own launch log in the failure evidence.
- Changing the warm-up, its tests, or the CI workflow.
- Changing any runtime test's `timeout` literal.
- Concurrent commands to one daemon during its cold start: the record
  holds only the latest request, so a second request would hide the first's
  cold start. No runtime test does this.
- Unit-lane real waits (draft-dtadw4).

## Implementation Approach

Five phases, each mergeable alone and each red first. Phase 1 adds the
lane guard, which holds today. Phase 2 adds the capability to the
supervisor behind a default of `0`. Phase 3 records the evidence that
sizes the bound. Phase 4 turns the bound on for every `daemonTest`. Phase 5
is the post-merge check. Every phase that adds unit cases or suite files
raises `tasks/test/unit.py`'s `_EXPECTED_DESIGN_AUTOMATION_CASES` and
`_EXPECTED_DESIGN_AUTOMATION_SUITES` to the totals the lane then reports.

## Phase 1: The lane refuses a runtime test outside `daemonTest`

### Overview

Every runtime test must be supervised, or the bound does not reach it.

### Changes Required:

#### 1. Failing tests first

**File**: `tests/unit/tasks/test_design_automation_declarations.py` (new)
**Changes**, each red until the function exists:

- A source importing `test` or `it` from `'node:test'` (either quote,
  any import list) is refused, naming the file.
- A source that passes `coldStartBoundMs` is refused, naming the file.
- A source declaring only through `daemonTestsAgainst(...)` is accepted,
  including one whose comments mention `test (` and `node:test`.
- The two real runtime files (`_DESIGN_AUTOMATION_RUNTIME_SUITES` under
  `PLAYWRIGHT_DIR`) are accepted.

#### 2. The guard

**File**: `tasks/test/design_automation.py`
**Changes**: `refuse_unsupervised_runtime_suite(name, source)`, which,
after stripping `//` and `/* */` comments, refuses any `from 'node:test'`
or `from "node:test"` (so a multi-line import is caught too) and any
`coldStartBoundMs`.

**File**: `tasks/test/integration.py`
**Changes**: `design_automation` calls it for each runtime suite beside
`refuse_unguarded_suite`.

### Success Criteria:

#### Automated Verification:

- [x] The new cases fail first, then pass:
      `mise run test:unit:tasks --filter "design_automation_declarations"`
- [x] `mise run test:unit:tasks`
- [x] `mise run test:integration:design-automation`
- [x] `mise run check`

#### Manual Verification:

- [x] Adding `import { test } from 'node:test';` to `test-run.js` makes the
      lane refuse it, naming the file.

---

## Phase 2: The supervisor extends its deadline by the cold start spent

### Overview

The arithmetic as a pure module, then the supervisor using it behind
`coldStartBoundMs = 0`.

### Changes Required:

#### 1. Failing tests first: the arithmetic

**File**: `PLAYWRIGHT/lib/daemon-deadline.test.js` (new; a new unit-lane
suite file)
**Changes**, with no daemon and no real waiting:

- `coldStartSpentBy(record, requestId, now)` returns `{ beganAtMs, endedAtMs,
  running }`, or `null` for a request with no cold start (it sits beside
  `coldStartOf`, tested in `lib/request-phase-diagnosis.test.js`):
  - `null` for no record, another request's record, or the
    request's own record with no `playwright_load_began_at_ms` (a warm
    command);
  - from `playwright_load_began_at_ms` to `now`, running, while
    `page_ready_at_ms` is absent;
  - from `playwright_load_began_at_ms` to `page_ready_at_ms`, finished, once
    it is stamped, including after `response_sent_at_ms`.
- `DaemonDeadline({ startedAtMs, deadlineMs, coldStartBoundMs })`, given
  the cold starts a supervision has spent (each `{ beganAtMs, endedAtMs,
  running }`):
  - `extensionMs(coldStarts)` is the time during which at least one cold
    start ran, capped at the bound; `0` with bound `0`. Cold starts that
    overlap count their shared time once, two that together pass the bound
    extend by the bound only, and one that a changed wall clock ends before
    it began counts as `0`.
  - `timeLeftMs(coldStarts, now)` is `startedAtMs + deadlineMs +
    extensionMs - now`.
  - `outlastedItsBound(coldStarts)` is true when a cold start is running
    and that time has reached a positive bound; never for finished ones.
  - `nextCheckInMs(coldStarts, now)`: with bound `0`, the time left
    (today's single check at the deadline). Otherwise the least of the
    time left, the time until it would reach the bound (no cold start,
    running or about to start, can outlast the bound sooner) and, while a
    cold start runs, `COLD_START_CHECK_INTERVAL_MS` (250); the bound term
    drops out once it has reached the bound with nothing running, so a cold start
    that finishes between checks has the deadline it extended enforced
    within 250 ms; never less than 1. `run` arms the first check with
    `nextCheckInMs([], startedAtMs)`.
  - `describe(coldStarts)` renders `daemon deadline of 6000ms` for bound
    `0`, and `daemon deadline of 6000ms, extended by 2100ms of cold start
    (bound 12000ms)` otherwise.
- `nextCheckInMs` with bound `0` is the time left; with a bound and no
  cold start, the lesser of the time left and the bound; with a running
  cold start, at most 250; with finished cold starts that have reached the
  bound and none running, the time left.
- A record with `response_sent_at_ms` and no `page_ready_at_ms` (an
  abandoned acquisition that answered) is a cold start that finished at
  `response_sent_at_ms`, both while its request is pending and once it is
  answered.

#### 2. Failing tests first: the supervisor

**File**: `PLAYWRIGHT/lib/supervised-daemon-cold-start.test.js` (new; its
own suite file, so its waits do not follow another `describe`'s)
**Changes**: `describe('a supervised cold start extends the deadline
by the time it spent, up to its bound', { concurrency: true }, ...)`, using
`DEADLINE_MS = 6000`, `BOUND_MS = 12000`, and each case's timeout
`DEADLINE_MS + BOUND_MS + 2 * CONTENTION_ALLOWANCE_MS`. Each fails today:

- **A launch slower than the deadline, within the bound, passes.**
  `FAKE_PLAYWRIGHT_LAUNCH_MS: '7000'`: resolves with the answer, and the
  reported `launchMs` is at least `7000 - TIMER_GRANULARITY_MS`.
- **A playwright-core load slower than the deadline, within the bound,
  passes.** `FAKE_PLAYWRIGHT_IMPORT_MS: '7000'`; `loadMs` likewise.
- **A finished cold start keeps its credit while its command runs.**
  An `evaluate` lasting 2000 ms, with a deadline of 7000 ms and a launch as
  long: resolves. Checks every 250 ms while the cold start runs put one
  inside the command, after page setup.
- **It keeps its credit through the next command.** A 6500 ms launch leaves
  5000 ms of its bound, so the next check comes at most 5000 ms later; a warm
  `evaluate` lasting 5500 ms meets it, past the 10500 ms deadline: resolves.
- **A cold start that fails keeps its credit once it is answered.** Its
  acquisition gives up after 7000 ms, and a 1000 ms `evaluate` launches
  afresh: resolves.
- **Two daemons starting cold at once spend the bound once.** Two 7000 ms
  launches side by side, bound 12000: resolves.
- **A command after a cold start gets the deadline plus exactly the cold
  start spent.** Launch 7000, so the cold start straddles the first check
  at `DEADLINE_MS`; `WARM_UP` is answered (reporting the cold start), then
  an `evaluate` that never settles: fails
  in `command`, arriving at `assertArrivedAtItsBound(afterMs, DEADLINE_MS +
  coldStart.totalMs)` with `totalMs` from `onColdStart`; the message
  matches `/extended by \d+ms of cold start \(bound 12000ms\)/`.
- **A cold start that never finishes fails once it has spent the bound.**
  Bound 3000, a deadline of the bound plus `2 * CONTENTION_ALLOWANCE_MS`,
  `LAUNCH_THAT_NEVER_RETURNS`: `ColdStartOutlastedItsBound`
  (a `DaemonDeadlinePassed`), phase `cold-start`, message matching
  `/cold start outlasted its bound of 3000ms while waiting on cold-start/`,
  `/began (launching Chromium|loading playwright-core) \d+ms ago/`, and
  `/server-stopped\.json: none/`; arriving after at least `3000 -
  TIMER_GRANULARITY_MS` and before that deadline less
  `TIMER_GRANULARITY_MS`, which a first check at the deadline, or a failure
  at the deadline plus the bound, would miss.
- **A cold start longer than the deadline that never finishes fails at
  the bound, not the deadline.** Bound 12000, `LAUNCH_THAT_NEVER_RETURNS`:
  arrives after at least `BOUND_MS - TIMER_GRANULARITY_MS` and before
  `DEADLINE_MS + BOUND_MS - TIMER_GRANULARITY_MS`, where today it arrives
  at `DEADLINE_MS`.
- **A cold start that never finishes is found behind another daemon's later
  command.** Bound 3000, with a warm daemon's `evaluate` that never settles
  sent after it: `ColdStartOutlastedItsBound`, phase `cold-start`.
- **Without a bound, a cold start is charged as before.** No bound,
  `LAUNCH_THAT_NEVER_RETURNS`: fails in `cold-start` at `DEADLINE_MS`, message not
  matching `/extended by|bound/`. Passes today and stays passing.
- **A wall clock set back during a supervision does not postpone its
  deadline.** In a `describe` of its own, since it mocks `Date.now`, with no
  bound and a 500 ms deadline. Passes today and stays passing.

It takes `assertArrivedAtItsBound`, `DEADLINE_MS`, `WARM_UP`,
`supervisedRejection` and `supervisionAgainstTheFakeBrowser` from
`__fixtures__/supervised-daemons.js`; `LAUNCH_THAT_NEVER_RETURNS` moves
there from `supervised-daemon-phases.test.js`.

#### 3. The arithmetic

**File**: `PLAYWRIGHT/daemon-deadline.js` (new)
**Changes**: `DaemonDeadline` as tested, with `coldStartSpentBy` in
`PLAYWRIGHT/request-phase-diagnosis.js`.

#### 4. The supervisor

**File**: `PLAYWRIGHT/supervised-daemon.js`
**Changes**:

- `DaemonSupervision` takes `coldStartBoundMs = 0` and builds a
  `DaemonDeadline` in `run`, recording `startedAtMs`.
- `#send`, once its request has answered, remembers that request's cold
  start if it had one (`#answeredColdStarts`), whether its acquisition
  succeeded or failed, from the record it already reads. A daemon that pays
  a second cold start after a failed acquisition adds a second entry.
- The deadline timer calls `#checkDeadline`:

```js
#checkDeadline() {
  const now = performance.now();
  const coldStarts = [...this.#answeredColdStarts, ...this.#pendingColdStarts()];
  if (this.#deadline.outlastedItsBound(coldStarts)) return this.#coldStartOutlastedItsBound(coldStarts);
  if (this.#deadline.timeLeftMs(coldStarts, now) <= 0) return this.#deadlinePassed(coldStarts);
  this.#after(this.#deadline.nextCheckInMs(coldStarts, now), () => this.#checkDeadline());
}
```

  `#pendingColdStarts` applies `coldStartSpentBy` to each pending wait's record
  and request, at `Date.now()`, the clock the daemon stamps on. `#send`
  remembering a cold start and the pending wait leaving the set happen in
  adjacent microtasks with no timer between them, so no check sees a cold start
  counted twice or lost.
- `#coldStartOutlastedItsBound` diagnoses the pending wait whose cold start
  is running and fails with `ColdStartOutlastedItsBound(deadline,
  diagnosis)`, headline `cold start outlasted its bound of ${bound}ms while
  waiting on cold-start`.
- `DaemonDeadlinePassed(deadline, diagnosis)` builds its headline from
  `deadline.describe(coldStarts)` in both its forms: `${deadline} passed
  while waiting on ${phase}`, and `${deadline} passed: no daemon wait was
  pending; the test body itself overran`. With bound `0` every message is
  today's.
- Because the extension is capped at one bound per supervision, the
  supervision always settles before `deadlineMs + coldStartBoundMs`, which
  Phase 4 relies on for the `node --test` timeout.

### Success Criteria:

#### Automated Verification:

- [x] The new cases fail before the change and pass after:
      `mise run test:unit:design-automation --filter "cold start extends the deadline|daemon deadline"`
- [x] The unit lane passes with raised floors:
      `mise run test:unit:design-automation`
- [x] `mise run test:integration:design-automation`
- [x] `mise run check`

#### Manual Verification:

- [x] The existing cases in `lib/supervised-daemon.test.js`,
      `lib/supervised-daemon-phases.test.js`, `lib/browser-warm-up.test.js`
      and `lib/browser-warm-up-slow-first-launch.test.js` pass with their
      assertions unchanged.

---

## Phase 3: The evidence that sizes the bound

### Overview

PP-1114's fourth criterion: the bound exceeds by at least 5 s the largest
cold start in at least 10 macOS `test-integration` jobs running `main`'s
code before the fix, with the two incomplete launches counted at 25999 ms
and 26749 ms.

### Changes Required:

#### 1. Tabulate the cold starts

Read the logs of at least 10 such jobs (`main`, CI experiments, or pull
requests touching neither the lane nor the playwright harness) with `gh api
repos/atomicinnovation/accelerator/actions/jobs/<id>/logs`,
one request per job. Include jobs 162440347855, 162451738286 and
162506408743. Record on the work item, under Findings: each job's run and
job id, whether release-guard's macOS builds ran in it, its largest
`# cold start`, and the overall largest.

#### 2. Size the bound

`COLD_START_BOUND_MS` is the larger of 32000 and the largest value plus
5000, rounded up to a whole second. Record it and its derivation on the
work item.

### Success Criteria:

#### Automated Verification:

- [x] `accelerator corpus frontmatter validate --file meta/work/PP-1114-stop-mid-lane-chromium-cold-starts-failing-the-design.md`

#### Manual Verification:

- [x] At least 10 jobs tabulated with run ids; the bound and its
      derivation recorded.

---

## Phase 4: Every daemon test gets the bound

### Overview

Plumb the bound through the declaration first (green, bound still `0`),
then watch the new fixture cases fail for the right reason, then set the
bound.

### Changes Required:

#### 1. Plumbing, no behaviour change

**File**: `PLAYWRIGHT/daemon-test-declaration.js`

```js
export const DIAGNOSIS_ALLOWANCE_MS = 1000;
export const COLD_START_BOUND_MS = 0;

export function daemonTestsAgainst({ coldStartBoundMs = COLD_START_BOUND_MS, ...config }, { test = nodeTest } = {}) {
  return function daemonTest(name, { timeout, ...options }, exercise) {
    refuseATimeoutWithNoRoomToDiagnose(name, timeout);
    return test(name, { timeout: timeout + coldStartBoundMs, ...options }, t =>
      superviseDaemons(
        { ...config, deadlineMs: timeout - DIAGNOSIS_ALLOWANCE_MS, coldStartBoundMs, signal: t.signal, onColdStart: ... },
        exercise
      )
    );
  };
}
```

`refuseATimeoutWithNoRoomToDiagnose` is today's refusal, extracted. The
existing tests stay green.

#### 2. Failing tests

**File**: `PLAYWRIGHT/lib/__fixtures__/daemon-test-declaration/suite.js`
**Changes**: keep `daemonTest` on the default bound; add
`daemonTestWithAShortBound = daemonTestsAgainst({ ...config,
coldStartBoundMs: 3000 })`. After `'a cold command'`, so neither is the
file's first test:

- `'a cold start slower than its deadline'` (`daemonTest`, timeout 6000,
  `FAKE_PLAYWRIGHT_LAUNCH_MS: '6000'`): navigates and asserts `answer.ok`.
  The fake delays every launch, so a warm-up would not absorb it, as on CI.
- `'a cold start that never finishes'` (`daemonTestWithAShortBound`,
  timeout 10000, `FAKE_PLAYWRIGHT_LAUNCH_MS: '600000'`).

The fixture suite takes about 8.7 s today and its tests run one after
another, so these two add about 9 s and would make
`daemon-test-declaration.test.js` the lane's slowest suite. Measure the
lane before and after; if it grows, move them to a second fixture suite run
by a case of its own, beside the first in the same concurrent `describe`.

**File**: `PLAYWRIGHT/lib/daemon-test-declaration.test.js`
**Changes**: in the declared-suite case, raise its timeout to 90000,
expect 5 daemons, and assert:

- `'a cold start slower than its deadline'` is `ok`, with a `# cold start`
  diagnostic whose launch is at least `6000 - TIMER_GRANULARITY_MS`. Red
  with the bound at `0`: `not ok`, waiting on cold-start.
- `'a cold start that never finishes'` is `not ok`, matches `waiting on
  cold-start` and `server-stopped.json: none`, does not match `timed out
  after`, and lasted at least `3000 - TIMER_GRANULARITY_MS` and less than
  its 9000 ms deadline less `TIMER_GRANULARITY_MS`, so it failed at the
  bound and not at the deadline. Its declarer
  passes its own bound, so it passes once step 1's plumbing is in; it
  guards a hung cold start failing at the bound, not at the deadline.

In `"stops its daemon when the test's signal aborts"`, the registered
timeout becomes `20000 + COLD_START_BOUND_MS`.

**File**: `tests/unit/tasks/test_design_automation_declarations.py`
**Changes**: `tasks/README.md`'s design-automation section states the
bound in seconds, and it equals `COLD_START_BOUND_MS` read from
`daemon-test-declaration.js`. Red until the README says it.

#### 3. The bound

`COLD_START_BOUND_MS` takes Phase 3's value. The red cases go green.

#### 4. Documentation

**File**: `tasks/README.md`, "The design-automation runtime lane"
**Changes**:

- The opening sentence adds that the lane refuses a runtime file that
  imports `node:test` or overrides the bound.
- Replace "A test that runs out of time fails 1 s before its `node --test`
  timeout" with: a test's *daemon deadline* is its declared timeout less
  1 s, extended by the time its daemon's cold start spends, up to the
  *cold-start bound* (`COLD_START_BOUND_MS`, the value Phase 3 recorded,
  in `daemon-test-declaration.js`) for all of its cold starts together,
  which `daemonTest` adds to the `node --test` timeout; a cold start that
  is still running when it has spent the bound fails naming `cold-start`,
  and every failure comes 1 s before the `node --test` timeout at the
  latest. The bound sits far below
  the daemon's 180 s browser-acquisition budget.
- The warm-up paragraph: the warm-up keeps the runner's slowest launch, its
  first, out of both suites at once, so it does not use up a test's bound;
  after a failed warm-up, the first tests fail in `cold-start` if the first
  launch outlasts the bound.
- "passes its deadline" uses the defined term.

### Success Criteria:

#### Recorded results (2026-12-30):

- **A cold start slower than the old deadline passes.** The fixture test
  declared with a 4000 ms timeout (deadline 3000 ms) and a 6000 ms launch
  failed with the bound at `0`: `daemon deadline of 3000ms passed while
  waiting on cold-start`. With the 32000 ms bound it passed after a 6008 ms
  cold start.
- **A cold start that never finishes still fails, at the bound.** With a
  3000 ms bound and a 9000 ms deadline it failed after 3.1 s: `cold start
  outlasted its bound of 3000ms while waiting on cold-start`. On the default
  bound, tried once by hand, it failed at 32000 ms in the same words, though
  its `node --test` timeout was 42000 ms.
- **The unit lane is no slower.** It took 14.4-14.6 s before and 14.4-14.8 s
  after, over 4 and 23 runs, each started at a 1-minute load below 16. With
  the two new fixture tests in the existing suite it took 17.9 s, so they run
  as a second one.

#### Automated Verification:

- [x] Step 2's cases fail with the bound at `0` for the stated reasons;
      the declaration cases pass after step 3 and the README case after
      step 4:
      `mise run test:unit:design-automation --filter "declared daemon test"`,
      `mise run test:unit:tasks --filter "design_automation_declarations"`
- [x] `mise run test:unit:design-automation`, `mise run test:unit:tasks`
- [x] Runtime lane passes all 39 cases: `mise run test:integration:design-automation`
- [x] `mise run check`
- [x] `mise run`

#### Manual Verification:

- [x] The runtime files' tests pass with their assertions and timeout
      literals unchanged.
- [ ] The first macOS integration job on `main` after the merge passes.
      Pull request #395 moved that job to `main`, by the user's decision, so
      this pull request has none of its own.

---

## Phase 5: The post-merge check

### Overview

PP-1114's last criterion, recorded later.

### Changes Required:

- After merge, list the next 20 macOS `test-integration` jobs on the work
  item. They all come from runs of `main`, the only runs that have that job.
  List with them any daemon-test failure in the lane (a `node --test` timeout
  or `DaemonDeadlinePassed` in any phase) and whether PP-1022 changed
  release-guard's macOS builds in that window. A failure handed to an
  existing sibling item named in the item's Dependencies is listed and its
  job does not count toward the 20.
- Add `work-item:PP-1114` to PP-1080's `relates_to`.
- Tell the coordinator agent the two test names can leave the merge
  watch's flaky list.

### Success Criteria:

#### Automated Verification:

- [ ] `accelerator corpus frontmatter validate` passes on both work items.

#### Manual Verification:

- [ ] 20 jobs from `main` runs listed with no counted failure.

---

## Testing Strategy

### Unit Tests:

- Arithmetic (pure, instant): spent time for a warm, running, finished and
  answered request; the cap across cold starts; time left; outlasted cold
  start (running only); next check; rendering with and without a bound.
- Supervisor (fake browser): slow launch and slow load within the bound
  pass; a slow cold start followed by a slow first command passes; a later
  command gets exactly the cold start spent; a cold start that never
  finishes fails in `cold-start` with its evidence; no bound keeps today's
  behaviour.
- Declaration: the default bound reaches the supervision and the
  `node --test` timeout; a mid-lane slow cold start passes; a hung one is
  diagnosed before `node --test` times it out.
- Guard and README: runtime files stay supervised and the documented bound
  matches the code.

Lower timing bounds come from daemon-recorded times or the bound itself;
upper bounds leave `CONTENTION_ALLOWANCE_MS` (5000 ms).

### Integration Tests:

- `test:integration:design-automation` passes all 39 runtime cases.

## Performance Considerations

A passing lane is unchanged apart from the supervisor reading each running cold start's `request-phases.json` every 250 ms, a few small reads per test. A cold start that never finishes now fails a
test after the bound rather than at the deadline, so a hung lane takes up
to about the bound longer per such test. The pure module keeps the new
arithmetic's tests instant; the supervisor cases add about 6 × 25 s of
concurrent wall time, run in parallel within their `describe`.

## Migration Notes

None.

## References

- Work item: `meta/work/PP-1114-stop-mid-lane-chromium-cold-starts-failing-the-design.md`
- Research: `meta/research/codebase/2026-12-29-PP-1114-mid-lane-cold-start-deadline.md`
- PP-1080 plan: `meta/plans/2026-12-27-draft-adaz61-design-automation-daemon-macos-timeouts.md`
- Similar principle: `PLAYWRIGHT/lib/daemon.js:774-776`
- Questions passed back: the coordinator's `macos-cold-start-questions.md`

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

Questions passed back while planning:

- 2026-12-30: the coordinator decided that the cold-start bound stays at
  32 s, as PP-1114's fourth criterion reads: the two incomplete launches
  count as floors.
- 2026-12-30: the coordinator decided that PP-1114 does not block PP-1022,
  which needs only prereleases and has no macOS experiment left.

### D1: Refuse an unsupervised runtime suite by reading its source

- **Decided in**: plan
- **Status**: active
- **Alternatives**: have `daemonTest` record what it declared and compare
  that with the TAP the lane reads
- **Why**: a source guard refuses the suite before any browser starts, and
  sits beside the bare-return guard, which works the same way.
- **Cost**: a suite that reaches `node:test` through another module it
  imports is not caught.
- **Enforced at**:
  - `tasks/test/design_automation.py` — `def refuse_unsupervised_runtime_suite(name: str, source: str) -> None:`
  - `tasks/test/integration.py` — `refuse_unsupervised_runtime_suite(suite.name, source)`
- **Pinned by**:
  `tests/unit/tasks/test_design_automation_declarations.py::test_the_runtime_lane_refuses_an_unsupervised_suite_before_running_any`

### D2: Refuse any quoted `node:test`, not only a `from 'node:test'`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: match only `from 'node:test'`, as the plan described
- **Why**: `await import('node:test')` and `require('node:test')` declare
  unsupervised tests just as well.
- **Cost**: a runtime suite cannot hold the string `'node:test'` for any
  other purpose.
- **Enforced at**: `tasks/test/design_automation.py` — `"node:test": re.compile(`
- **Pinned by**:
  `tests/unit/tasks/test_design_automation_declarations.py::test_a_runtime_suite_that_reaches_node_test_itself_is_refused`

### D3: Recognise strings while stripping comments

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: strip `//` and `/* */` wherever they appear
- **Why**: the runtime suites hold URLs; a `//` inside a string would hide
  the rest of its line from the guard, and a `/*` everything up to the next
  `*/`.
- **Cost**: regular expression literals are not recognised, so a quote or
  `//` inside one is read as the start of a string or comment.
- **Enforced at**: `tasks/test/design_automation.py` — `_STRING_OR_COMMENT = re.compile(`
- **Pinned by**:
  `tests/unit/tasks/test_design_automation_declarations.py::test_a_runtime_suite_that_reaches_node_test_itself_is_refused`

### D4: Cap the extension at one bound for the whole supervision

- **Decided in**: plan
- **Status**: active
- **Alternatives**: allow each daemon's cold start a bound of its own
- **Why**: the supervision then always settles by its deadline plus one
  bound, whatever its body starts, so one fixed `node --test` timeout can
  cover it.
- **Cost**: a test whose daemons pay several slow cold starts can spend the
  bound on them together, though each is within it.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/daemon-deadline.js` — `return Math.min(spentTogether(coldStarts), this.#coldStartBoundMs);`
- **Pinned by**:
  `skills/design/inventory-design/scripts/playwright/lib/daemon-deadline.test.js::is extended by the cold starts spent, together, up to the bound`

### D5: Fail a cold start that is still running when the bound is spent

- **Decided in**: plan
- **Status**: active
- **Alternatives**: let it run until the extended deadline passes
- **Why**: past the bound its time is charged to the deadline again, so
  waiting longer only delays a failure that names the same phase.
- **Cost**: a cold start slower than the bound fails even where the test had
  deadline to spare.
- **Enforced at**:
  - `skills/design/inventory-design/scripts/playwright/daemon-deadline.js` — `outlastedItsBound(coldStarts) {`
  - `skills/design/inventory-design/scripts/playwright/supervised-daemon.js` — `export class ColdStartOutlastedItsBound extends DaemonDeadlinePassed {`
- **Pinned by**:
  - `skills/design/inventory-design/scripts/playwright/lib/supervised-daemon-cold-start.test.js::a cold start that never finishes fails once it has spent a bound shorter than the deadline`
  - `skills/design/inventory-design/scripts/playwright/lib/supervised-daemon-cold-start.test.js::a cold start that never finishes fails at a bound longer than the deadline, not at the deadline`

### D6: Measure the deadline on the monotonic clock

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: read `Date.now()` for the deadline as well as for the
  cold starts, as the plan's sketch did
- **Why**: the deadline was a single timer, which a wall clock set back
  cannot postpone; re-checking it against `Date.now()` would have changed
  that even with no bound. The daemon stamps its cold starts from the wall
  clock, so only those are measured on it.
- **Cost**: the supervisor reads two clocks.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/supervised-daemon.js` — `const startedAtMs = performance.now();`
- **Pinned by**: `skills/design/inventory-design/scripts/playwright/lib/supervised-daemon-cold-start.test.js::a wall clock set back during a supervision does not postpone its deadline`

### D7: Add the bound to every daemon test's `node --test` timeout

- **Decided in**: plan
- **Status**: superseded by D12
- **Alternatives**:
  - have each test opt in to a bound
  - raise the declared timeouts instead
- **Why**: any test in the lane can meet a slow cold start, and a declared
  timeout then keeps one meaning: the time the test may take apart from its
  cold start.
- **Cost**: a test body that hangs without honouring its supervision is cut
  off by `node --test` up to 32 s later.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/daemon-test-declaration.js` — `return test(name, { timeout: timeout + coldStartBoundMs, ...options }, t =>`
- **Pinned by**:
  - `skills/design/inventory-design/scripts/playwright/lib/daemon-test-declaration.test.js::is given time for its cold starts, up to their bound, on top of its own timeout`
  - `skills/design/inventory-design/scripts/playwright/lib/daemon-test-declaration.test.js::passes despite a cold start slower than its deadline, and fails at the bound when one never finishes`

### D8: Bound a daemon test's cold starts at 32 s

- **Decided in**: plan
- **Status**: active
- **Alternatives**: about 18 s, counting only the cold starts that finished
- **Why**: the two launches still running after about 26 s count as floors,
  and the bound leaves at least 5 s above the larger.
- **Cost**: a cold start that hangs fails its test at 32 s, where it used to
  fail at the test's deadline.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/daemon-test-declaration.js` — `export const COLD_START_BOUND_MS = 32000;`
- **Pinned by**: `tests/unit/tasks/test_design_automation_declarations.py::test_the_documented_cold_start_bound_is_the_one_daemon_tests_get`

### D9: Run the slow cold starts as a declared suite of their own

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: add them to the declared suite that is already there
- **Why**: a declared suite's tests run one after another; together they took
  17.9 s and made the unit lane 3.5 s slower, where two suites side by side
  leave it as it was.
- **Cost**: neither slow cold start follows another daemon test in its file,
  as one does in the runtime lane; the fake browser delays every launch alike.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/daemon-test-declaration.test.js` — `withDeclaredSuite('slow-cold-starts.js',`
- **Pinned by**: nothing; it only affects how long the lane takes.

### D10: Count a cold start that failed like one that succeeded

- **Decided in**: the review of PR #379
- **Status**: active
- **Alternatives**: forget a failed cold start once its request is answered,
  as the plan first said
- **Why**: its time was as real, and the deadline had already been extended
  by it while the request was pending. Taking it back failed a test that
  carried on after the error, with a message that hid the failed launch.
- **Cost**: a test that ignores a failed launch takes longer to fail.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/supervised-daemon.js` — `if (spent) this.#answeredColdStarts.push({ ...spent, running: false });`
- **Pinned by**: `skills/design/inventory-design/scripts/playwright/lib/supervised-daemon-cold-start.test.js::a cold start that fails keeps extending the deadline once it is answered`

### D11: Charge overlapping cold starts once

- **Decided in**: the review of PR #379
- **Status**: active
- **Alternatives**: add their durations up, and record the double count as a
  cost of D4
- **Why**: two daemons starting cold together spent the bound twice as fast
  as time passed, so a cold start could fail at the bound after half of it.
  The single bound of D4 stays.
- **Cost**: cold starts are compared as moments on the wall clock, so a clock
  set back between two of them can make them seem to overlap, and the
  deadline is then extended by less than they took.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/daemon-deadline.js` — `spentMs += Math.max(0, endedAtMs - Math.max(beganAtMs, countedUntilMs));`
- **Pinned by**:
  - `skills/design/inventory-design/scripts/playwright/lib/daemon-deadline.test.js::is extended once by the time that cold starts spent side by side`
  - `skills/design/inventory-design/scripts/playwright/lib/daemon-deadline.test.js::is not brought forward by a wall clock set back during a cold start`
  - `skills/design/inventory-design/scripts/playwright/lib/supervised-daemon-cold-start.test.js::two daemons starting cold at once spend the bound only as fast as time passes`

### D12: Add the bound to every daemon test's `node --test` timeout, at no cost to a hung body

- **Decided in**: the review of PR #379
- **Status**: active
- **Supersedes**: D7, whose decision, alternatives and reasons stand; only its
  recorded cost was wrong
- **Alternatives**: as D7
- **Why**: as D7
- **Cost**: the longest that `node --test` can wait for a daemon test grows by
  32 s. A body that hangs does not wait that long: the supervision rejects at
  the daemon deadline whatever the body is doing, and that deadline moves
  only for cold starts. The `node --test` timeout is a backstop for a
  supervision that itself fails to settle.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/daemon-test-declaration.js` — `return test(name, { timeout: timeout + coldStartBoundMs, ...options }, t =>`
- **Pinned by**:
  - `skills/design/inventory-design/scripts/playwright/lib/daemon-test-declaration.test.js::is given time for its cold starts, up to their bound, on top of its own timeout`
  - `skills/design/inventory-design/scripts/playwright/lib/supervised-daemon-cold-start.test.js::a wall clock set back during a supervision does not postpone its deadline`

### D13: Leave the limits that PP-1107 left short as they are

- **Decided in**: the rebase onto PP-1107's raised limits (its D23 and D24)
- **Status**: superseded by D14
- **Alternatives**:
  - add `DAEMON_START_UP_MS` to `withDaemon`'s start-up wait and to
    `daemon.test.js`'s 5000 ms timeouts
  - do the same in this plan's own cold-start cases, whose limits leave
    5000 ms for a start-up and its contention together, where PP-1107's rule
    asks for 6000 ms
- **Why**: this plan's two suites make the unit lane's start-up burst bigger,
  but do not bring these limits near failing. In the pull request's macOS job
  163069632891, the worst seen, the burst added at most 3.12 s to a start-up.
  The slowest of `daemon.test.js`'s 5000 ms cases took 2.74 s: its cases run
  one after another, so only the first two met the burst, and the rest took
  about 0.4 s. With every daemon's identity handed over late by a temporary
  delay, removed afterwards, the results were:

  | Suite | 3200 ms late | 4500 ms late |
  |---|---|---|
  | `daemon.test.js` | one failure, below | the same one |
  | `daemon-lifetime.test.js`, `daemon-latest-request-record.test.js` (`withDaemon`) | pass | pass |
  | `supervised-daemon-cold-start.test.js`, `daemon-test-declaration.test.js` | pass | pass |

  The failure is "Playwright's launch timeout is the acquisition budget left
  at the launch, plus one second", which passed its 8000 ms timeout. It starts
  two daemons in turn and the delay held back both. It runs late in its file,
  after the burst, and took 1.89 s in that job.
- **Cost**: a start-up slowed by more than about 4.5 s fails these cases.
  PP-1107's fallback, `--test-concurrency=4` on macOS, applies then.
- **Enforced at**: none: no limit changes
- **Pinned by**: none: a limit that is too short fails only under contention

### D14: Take PP-1107's raised limits, and leave this plan's own cases as they are

- **Decided in**: the rebase onto `main` once PP-1107 had merged (its D25)
- **Status**: superseded by D15
- **Supersedes**: D13. Its first alternative is now moot: PP-1107 itself
  raised `withDaemon`'s start-up wait to 6000 ms and the timeouts of
  `daemon.test.js` to 11300 ms, and the launch-timeout case that failed under
  D13's delay to 23600 ms. This plan changes none of them. D13's second
  alternative, this plan's own cases, stays open to the user.
- **Alternatives**: add `DAEMON_START_UP_MS` to this plan's own cases that
  leave 5000 ms for a start-up and its contention together, where PP-1107's
  rule asks for 6000 ms:
  - in `supervised-daemon-cold-start.test.js`, "a finished cold start keeps
    extending the deadline through its own command", the same "through the next
    command", "a cold start that fails keeps extending the deadline once it is
    answered", and "a cold start that never finishes is found behind another
    daemon's later command", which starts two daemons in turn on 10000 ms
  - in `slow-cold-starts.js`, "a cold start slower than its deadline"
- **Why**: a rebase is not the place to change limits that PP-1107's decision
  does not name. The cases passed with every start-up 4500 ms late (D13).
- **Cost**: little room. PP-1107 has since measured one start-up slowed by
  4.52 s in a macOS job, more than the 3.12 s D13 called the worst seen. With
  the quiet start-up of about 0.25 s, that leaves these cases about 0.2 s, the
  same room that led PP-1107 to raise `withDaemon`'s wait. This plan's two
  suites make the burst bigger still. PP-1107's fallback,
  `--test-concurrency=4` on macOS, applies if one of them fails.
- **Enforced at**: none: no limit changes
- **Pinned by**: none: a limit that is too short fails only under contention

### D15: Give this plan's own cases the allowance PP-1107's rule asks for

- **Decided in**: the rebase onto `main` once PP-1107 had merged
- **Status**: active
- **Supersedes**: D14, whose account of PP-1107's own limits stands. The five
  cases it left as they were are raised here.
- **Alternatives**: wait for one of them to fail, as D14 did
- **Why**: it is the rule the user chose for PP-1107's limits, 1000 ms for a
  start-up and 5000 ms for contention, and D14 found about 0.2 s of room.

  | Case | Deadline before | Deadline after | Raised with it |
  |---|---|---|---|
  | "a finished cold start keeps extending the deadline through its own command" | 7000 | 8000 | launch 7000 to 8000, bound 12000 to 13000 |
  | the same "through the next command" | 10500 | 11500 | launch 6500 to 7500, bound 11500 to 12500 |
  | "a cold start that fails keeps extending the deadline once it is answered" | 6000 | 7000 | acquisition budget 7000 to 8000, bound 12000 to 13000 |
  | "a cold start that never finishes is found behind another daemon's later command", two start-ups | 13000 | 15000 | none |
  | the declared suite's "a cold start slower than its deadline" | 5000 (timeout 6000) | 6000 (timeout 7000) | launch 6000 to 7000 |

  With every start-up 5300 ms late, all five failed before and pass after.
- **What the cases still catch**: the wait each case puts past its deadline
  grew with the deadline, so each still fails when what it checks is broken:

  | Fault put in | Case that fails |
  |---|---|
  | a finished cold start stops counting while its own command runs | "through its own command" |
  | an answered cold start is forgotten | "through the next command", "a cold start that fails" |
  | only a cold start that succeeded is remembered | "a cold start that fails" |
  | only the latest wait is read | "found behind another daemon's later command" |
  | `COLD_START_BOUND_MS` is `0` | "a cold start slower than its deadline" |
- **Cost**: four of the five cases take 1 s longer.
- **Enforced at**:
  - `skills/design/inventory-design/scripts/playwright/lib/supervised-daemon-cold-start.test.js` — `const deadlineMs = DEADLINE_OUTLASTING_A_CONTENDED_START_UP_MS + commandMs;`
  - `skills/design/inventory-design/scripts/playwright/lib/supervised-daemon-cold-start.test.js` — `deadlineMs: DEADLINE_OUTLASTING_A_CONTENDED_START_UP_MS + nextCommandMs,`
  - `skills/design/inventory-design/scripts/playwright/lib/supervised-daemon-cold-start.test.js` — `const deadlineMs = DEADLINE_OUTLASTING_A_CONTENDED_START_UP_MS + nextCommandMs;`
  - `skills/design/inventory-design/scripts/playwright/lib/supervised-daemon-cold-start.test.js` — `const deadlineMs = coldStartBoundMs + 2 * DEADLINE_OUTLASTING_A_CONTENDED_START_UP_MS;`
  - `skills/design/inventory-design/scripts/playwright/lib/__fixtures__/daemon-test-declaration/slow-cold-starts.js` — `const SLOW_LAUNCH_MS = DEADLINE_OUTLASTING_A_CONTENDED_START_UP_MS + 1000;`
- **Pinned by**: none: a limit that is too short fails only under contention
