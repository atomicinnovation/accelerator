---
type: "work-item"
id: "draft-p8yba0"
title: "Stop the design-automation daemon runtime tests dropping their socket on macOS"
date: "2026-12-26T13:01:57+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "ready"
kind: "bug"
priority: "high"
parent: "work-item:PP-1024"
blocks: ["work-item:PP-1043"]
relates_to: ["work-item:PP-1043", "work-item:PP-1022"]
tags: ["build-system", "ci", "flakes", "design-automation", "macos"]
last_updated: "2026-12-26T14:12:31+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# draft-p8yba0: Stop the design-automation daemon runtime tests dropping their socket on macOS

**Kind**: Bug
**Status**: Ready
**Priority**: High
**Author**: Toby Clemson

## Summary

`test:integration:design-automation` fails intermittently on `macos-latest`. The
subtest that fails changes from one CI run to the next, and its request gets
`socket hang up` (`ECONNRESET`), a `daemon-stopping` envelope, or an empty error
result. Every failure seen so far matches the Playwright daemon shutting itself
down as idle too soon: while a request was still running, or before its idle
budget had passed since its last response (see *premature idle stop* below).

This item delivers four things:

- a new shared request helper for the suite that reports why a daemon
  stopped, backed by new fields the daemon records in `server-stopped.json`
  (which the launcher must keep accepting);
- the repeat mechanism: a committed workflow that runs the lane many times
  under CPU load;
- the idle-timer fix;
- evidence from CI under load on macOS. Before the fix, the evidence tests
  whether runtime tests fail because their daemon stopped prematurely as
  idle (see *premature idle stop* below). After the fix, it shows whether
  they still do.
  The after-fix evidence is gathered only if the before-fix evidence is
  accepted (see the baseline campaign).

## Context

**Terms.**

- *The suite*: the two `node --test` files that
  `test:integration:design-automation` runs together, in parallel:
  `skills/design/inventory-design/scripts/playwright/test-run.js` and
  `skills/design/inventory-design/scripts/playwright/daemon-runtime.test.js`.
- *Runtime test*: any test in either file. The occurrence table calls
  these subtests, as `node --test` does. Most fork their own daemon
  (`lib/daemon.js`), which starts Chromium on the first browser command.
  The new stub-based and checker tests this item adds live in the same
  files and count as runtime tests too.
- *Production*: the daemon as the `inventory-design` skill uses it,
  through the launcher in `cli/design-adapters`.
- *Envelope*: the JSON body the daemon answers with. An error envelope
  has an `error` code, such as `daemon-stopping` for a request that
  arrives while the daemon is shutting down.
- *`server-info.json`*: written by the daemon into its state directory once
  it is listening. Tests wait for it before sending anything.
- *`server-stopped.json`*: written by the daemon into its state directory
  as it shuts down. It records the shutdown reason: `idle`, `sigterm`,
  `sigint` or `wall-clock`.
- *Accepted request*: a request whose body has finished arriving at the
  daemon.
- *Idle budget* (`ACCELERATOR_PLAYWRIGHT_IDLE_MS`): how long the daemon
  waits without work before shutting down as `idle`. Production uses
  600 s, `test-run.js` 10 s and `daemon-runtime.test.js` 20 s.
  - **Today** the timer starts when the daemon starts listening. It
    restarts when each request finishes arriving and keeps running while
    that request is served.
  - **After the fix** the timer starts when the daemon starts listening,
    is disarmed while any request is in flight (defined under Requirements),
    and is armed afresh,
    with the full budget, when the last request in flight has been
    answered.
- *Wall-clock budget* (`ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_MS`): a limit on
  each blocking operation, 300 s by default. An operation that runs past
  it is answered with `wall-clock-exceeded`, and the daemon then shuts
  down as `wall-clock`. It does not limit the daemon's lifetime. It
  starts counting only once Chromium is ready, so a cold start is not
  counted.
- *CI experiment*: a run of the `ci-experiment:*` harness. It pushes a
  *baseline* arm and a *candidate* arm, and each arm repeats one `main.yml`
  job as numbered *repetitions* ("rep 2"). The experiment fails if any
  repetition fails. E1 is PP-1043's release-guard timing experiment. Its
  macOS experiments are named `e1-release-guard-macos-<n>`.

**Occurrences.** Between 2026-12-22 and 2026-12-26 there were **4 failed
runs with 5 failed subtests**, all on `macos-latest`. None were found on
Ubuntu. "Duration" is the subtest's duration as `node --test` reports
it. The runner image versions of these runs were not recorded.

| Run | Trigger | Subtest | Symptom | Duration | Idle budget |
|---|---|---|---|---|---|
| 51201569990 | `main` push, 2026-12-22 | navigate then snapshot returns the page as an ARIA snapshot | empty error result (`navRes.ok` is `undefined`) | 10.6 s | 10 s |
| 51609594601 | `main` push, 2026-12-24 | navigate then snapshot returns the page as an ARIA snapshot | `socket hang up` | 16.8 s | 10 s |
| 51609594601 | `main` push, 2026-12-24 | snapshot answers promptly for a document without a body | `daemon-stopping` envelope | 12.3 s | 10 s |
| 51867993066 | E1 experiment `e1-release-guard-macos-3`, candidate rep 2 | navigate then snapshot returns the page as an ARIA snapshot | `socket hang up` | 14.0 s | 10 s |
| 51947104194 | E1 experiment `e1-release-guard-macos-5`, baseline rep 1 | a header declared without a location warns and strips | `socket hang up` | 23.8 s | 20 s |

How these were counted:

- The two experiment failures were found in the E1 macOS experiments' run
  records. Their job logs were read with `gh`.
- For `main` and pull requests, the 100 most recent of the 135 failed
  workflow runs created since 2026-12-10 were listed with `gh`, along with
  their failed jobs. That listing reaches back to 2026-12-18. Earlier
  failures were not listed.
- Five macOS integration-job failures from 2026-12-22 to 2026-12-24 were
  read in full. Two are the `main` runs above. The other three, on pull
  requests, failed for unrelated reasons: an eval-fixtures lane and a stale
  `Cargo.lock`.
- About 24 macOS integration-job failures on pull requests between
  2026-12-18 and 2026-12-22 were listed but not read.
- An attempt that later passed on a re-run does not appear among the
  failed runs.

So 4 is a lower bound.

**Other failures in the same suite.** Two were already known: "two
navigations on one daemon are judged under their own allowances"
(`daemon-runtime.test.js`) and "screenshot writes a non-empty PNG to the
output root" (`test-run.js`). No logs of them were examined here. No work
item tracks them beyond PP-1024's "design-automation ARIA" entry, which
this item is a slice of. Each is in scope here only if the stop-reason
reporting shows it failing with a premature idle stop. Otherwise
it stays with PP-1024.

**Impact.**

- The E1 macOS experiments lost two experiments to this flake in two days
  (`e1-release-guard-macos-3` and `-5`). A third (`-4`) was lost to an
  unrelated `build:server:dev` failure.
- Further `e1-release-guard-macos-<n>` experiments for PP-1043 repeat the
  same integration job, so they are exposed to this flake.
- PP-1022 waits on PP-1043. A macOS experiment for PP-1022 that repeats
  the integration job would be exposed in the same way.
- Pull requests and `main` need re-runs, and each re-run costs a macOS
  integration job.

## Requirements

Reproduction, as observed in CI:

1. Run the `integration` job on `macos-latest`, a 3-CPU runner. There
   `test:integration:design-automation` runs at the same time as other
   lanes: `release-guard` (a cargo build), `dev`, `eval-fixtures`, `tasks`
   and `conformance`.
2. A daemon-forking runtime test forks a daemon with an idle budget of
   10 s or 20 s, then sends a command that starts Chromium or navigates.
3. Under CPU contention, that command is still running when the idle
   budget runs out, counted from when the request arrived.

The defect itself does not depend on the platform: any request that
outlasts the idle budget triggers it. macOS CI exposes it because a cold
start under contention takes longer than 10 s. The automated tests below
reproduce it deterministically on any machine. Only the CI campaigns
need `macos-latest`.

Expected: the daemon never shuts down as idle while an accepted request
is unanswered, and its idle timer behaves as the *Idle budget* term
describes after the fix. Clients send one request at a time, so this is
stated and tested for single-flight use. Shutdown by signal keeps its
current behaviour.
Reporting and recording signal stops is in scope; changing them is not.

Actual: the idle timer fires during the request. `shutdown('idle')`
closes the browser and the server, and the process exits within 3 s. The
request in flight gets an empty error result or a dropped connection
(`socket hang up`). A request that arrives just after gets a
`daemon-stopping` envelope.

Terms used below:

- A **lane run** is one execution of `test:integration:design-automation`.
  A **contended lane run** is a lane run on `macos-latest` during which
  busy-loop processes run throughout, at the **load level**: by default
  one per CPU the runner reports, or at the raised level two per CPU. The
  load starts before the lane run and stops after it. The **default idle
  budget** each suite file gives tests that do not set their own stays
  exactly 10000 ms in `test-run.js` and 20000 ms in
  `daemon-runtime.test.js`. Tests this item adds that set their own budget
  are exempt.
- The **repeat mechanism** is a committed `workflow_dispatch` workflow.
  It makes contended lane runs back to back within one job, up to a
  requested count, on a given commit SHA. For each lane run it logs:
  - the runner's CPU count and image version;
  - the number of busy-loop processes started;
  - each suite file's default idle budget, as printed by the file;
  - when the load and the lane run started and stopped;
  - how many busy loops were still alive when the lane run ended;
  - each suite file's `node --test` summary: passed, failed, skipped and
    cancelled;
  - each failing test's name and its full failure message (a helper error
    or an assertion).
  It serves this lane only. It stays in the repository so this flake can
  be re-checked later, and it belongs to the same owners as the lane.
- A **dispatched job** is one GitHub Actions job started from the repeat
  mechanism. The repeat mechanism's workflow has exactly one macOS job, so each
  dispatch makes one dispatched job. A **workflow run ID** is the GitHub Actions
  ID of a dispatch. Every dispatched job counts toward the **macOS job limit**
  of 4 for this item, including one that fails during setup.
- **Merge A** adds stop-reason reporting and the repeat mechanism.
  **Merge B** is the idle-timer fix. Both are described in the steps
  below.
- The **baseline campaign** is the set of contended lane runs made on
  merge A's commit. The **post-fix campaign** is the set made on merge
  B's commit.
- A request is **in flight** from when it is accepted (its body has
  finished arriving) until its response body has been written. The
  daemon's **last activity** is when it last wrote a response body, or
  when it started listening if it has not answered a request yet. The
  daemon takes its last-activity timestamp before it arms the idle timer,
  so a recording delay can only make a stop look later, never `early`.
- A **premature idle stop** is a stop with reason `idle` that, by the
  daemon's own record in `server-stopped.json`, meets either condition:
  - one or more requests were in flight when shutdown began; or
  - shutdown began less than the idle budget minus 50 ms after the
    daemon's last activity.
  The helper's error names every condition that held: `in flight`,
  `early`, or both. A non-premature idle stop is reported without the word
  `premature`. A lane run whose premature stop names `in flight` counts
  toward k_inflight (defined in the baseline campaign). A premature idle
  stop is the defect this item fixes. An idle stop that is not premature is
  expected only in the deliberately idle tests and in precondition retries.
  Anywhere else it is unexpected, and Stop classification decides what it
  means.
- A test **fails because its daemon stopped** when it fails with a
  helper `daemon stopped` error. Only such failures count as daemon stops
  in this item. The SIGTERM each test sends its own daemon at teardown,
  after the test has finished with it, is never one.
- A lane run **fails with a premature idle stop** when a test in it fails
  because its daemon stopped, and the error reports reason `idle`,
  premature.

Required, in this order. Each merge goes through the normal pull-request
flow.

1. **Merge A: make the stop visible and add the repeat mechanism.**
   - Both suite files send every daemon request through one request
     helper module, shared between them. Creating that helper is part of
     this step.
   - When a request fails because the daemon stopped, the helper raises an
     error saying `daemon stopped`. The error gives the reason from
     `server-stopped.json`, or says the daemon exited without recording a
     reason. For an `idle` stop it includes `premature` only when the stop
     was premature, judged from the recorded fields alone. It also gives the
     client-side **gap**: the time between receiving the previous response
     and sending the failing request.
   - The helper decides as follows. It raises `daemon stopped` when the daemon
     answers with a `daemon-stopping` envelope, or when the request fails
     without an answer (connection refused, reset or closed). It also raises
     `daemon stopped` when any other error envelope except `wall-clock-exceeded`
     arrives and, within 500 ms, `server-stopped.json` exists or the daemon
     process has exited. That covers a running command whose error comes from
     shutdown closing the browser. A `wall-clock-exceeded` envelope is always
     returned, even though the daemon stops as `wall-clock` straight after
     sending it, because it is the daemon's deliberate final answer. Every other
     envelope is a complete answer, and the helper returns it. Before naming a
     reason, the helper waits for `server-stopped.json`, and stops waiting as
     soon as the file exists, the daemon process has exited (after which it
     checks for the file once more), or 5000 ms have passed. If 5000 ms pass
     with the daemon still running and no file, the error says `daemon stopped`
     and `no recorded reason within 5000 ms`. The error's `envelope` property
     holds the error code of any envelope received.
   - All recorded times, on the daemon's side and the client's, are epoch
     milliseconds from `Date.now()`.
   - The daemon records new fields in `server-stopped.json`, alongside the
     existing ones:
     - when shutdown began;
     - its last activity;
     - its idle budget;
     - how many requests were in flight when shutdown began.
     The launcher in `cli/design-adapters` also reads this file and must
     keep accepting it.
   - Unless a recorded minimal reproduction shows a `node --test` or runner
     limitation, the daemon's stderr appears in a failing test's CI output, in both
     suite files.
   - The repeat mechanism is added. GitHub dispatches a `workflow_dispatch`
     workflow only once its file is on the default branch, so this merge
     has to come before required step 2 (the baseline campaign).
   - Each suite file prints its default idle budget when it starts, and the
     repeat mechanism logs that printed value.
   - The repeat mechanism has a `stderr_probe` input. When that is set,
     the mechanism first runs one opt-in runtime test in each suite file
     that fails on purpose. These tests are enabled by an environment
     variable. The probe is not a lane run, and it does not affect
     `mise run`.
   - Merge A adds the helper and all the other new tests: the stop-reason
     cases, the new-fields test, the
     launcher test, the helper-routing checker, the wall-clock-stop test and
     the probe tests. It does not add the cold-start test, "The in-flight
     request is answered" or the two timing tests, which must fail against
     the pre-fix daemon. Those
     land in merge B with the fix, so they cannot inflate the baseline
     campaign.
2. **Baseline campaign.** Dispatch the repeat mechanism on the commit that
   merge A produces on the default branch. A `load_level` input to the
   repeat mechanism selects one or two busy loops per CPU, so raising the
   load always means a new dispatch.
3. **Merge B: the idle-timer fix.** It lands whatever the baseline
   campaign shows, because the fix's own automated tests justify it. It
   lands once the baseline campaign's dispatches have finished, including
   any raised-load batch. It does not wait for any refinement that an
   inconclusive baseline triggers. The order means baseline and post-fix
   dispatches never run at the same time, so the baseline is fully
   classified before any post-fix job is spent. The baseline
   measures merge A's commit SHA, so a later baseline re-planned in
   refinement can still measure the pre-fix code.
4. **Post-fix campaign.** Dispatch the repeat mechanism on the commit that merge
   B produces on the default branch, unless the baseline campaign was
   inconclusive (see the Acceptance Criteria).

**Stop classification.** Whenever a test in a lane run fails because its
daemon stopped, the stop is handled by the first matching rule below. This
applies to every lane run a campaign makes, including lane runs replaced by
the load check.

1. **A premature idle stop.** In the baseline campaign it makes its lane run
   count toward k (if the lane run is in the sample), unless it is `early` only
   and the helper's reported gap was at least the idle budget. That case was the
   client's own pacing, not the defect, and it is a sibling stop. In the
   post-fix campaign it makes the lane run **Failed**.
2. **Post-fix only: any other idle stop.** It makes the lane run
   **Failed**. No test that goes on to send further requests pauses
   anywhere near its budget, so on the fixed daemon such an idle stop means
   the fix or its bookkeeping is wrong. This rule does not cover a stop that
   triggers the precondition rule, or the deliberate idle stops in the
   timing tests and the no-traffic tests.
3. **Any other stop.** This covers no recorded reason (which suggests a
   crash), `wall-clock`, a signal (`sigterm` or `sigint`) during a test, and,
   in the baseline campaign, an idle stop that is not premature. This is a
   **sibling stop**. It is recorded on this item, and one sibling work item is
   raised under PP-1024 for each kind of sibling stop (no recorded reason,
   `wall-clock`, `sigterm`, `sigint`, non-premature idle), with later occurrences
   recorded on it. Each raised sibling becomes an extra blocker of further
   `e1-release-guard-macos-<n>` experiments. A sibling stop never makes a lane
   run Failed. In the post-fix campaign, a lane run that passes the load check
   and has a sibling stop is Excluded, but it does not count toward the
   exclusion limit. Only the macOS job limit bounds such lane runs, so
   frequent ones can still make the post-fix campaign inconclusive.

A `precondition` failure is not a daemon stop. It falls under the
**new-test rule** in the post-fix campaign criterion.

Out of scope:

- Changing the behaviour behind daemon stops for any reason other than
  `idle`, or behind idle stops that are not premature, as sorted by Stop
  classification. Reporting and recording them stays in scope.
- Failures in which the daemon answers and the answer is wrong.
- Failures in other lanes or steps of the integration job, including the
  e2e dark-theme teardown timeout and the `build:server:dev` failure.
- Changing the CI experiment harness's rule that one failed repetition
  fails the whole experiment.
- A general-purpose way to repeat any lane.

## Acceptance Criteria

"The pre-fix daemon" means the daemon's non-test `lib/` files as of merge A:
it records times in `server-stopped.json` but does not have the idle-timer
fix. Every new test this item adds that forks a real daemon and sends it
requests, apart from the cold-start, in-flight and timing tests, sets an idle
budget of 120 s, or for the wall-clock-stop test its wall-clock budget plus
60 s. The no-traffic new-fields case uses a 2000 ms budget, since no request
can be in flight. The stderr probe daemons shut down by SIGTERM, so neither
waits out a long budget. That way the pre-fix
defect cannot hit these tests during the baseline campaign.

The **timing tests** are "Idle counts from the last response" and "A late
request is served and restarts the idle period". They compare two times that the
daemon records itself in `server-stopped.json`: when its last response body was
written, and when shutdown began. CPU contention can delay a stop but never
bring it forward, so lower bounds measured this way do not flake. The upper
bounds leave at least 5000 ms for contention. Each lower bound allows 50 ms for
timer granularity.

Each timing test first sends a **warm-up** command, so Chromium's cold start is
not part of any **timed command**. It also checks the recorded times against the
client's clock. The last-response time must lie between the client sending the
timed command and 5000 ms after receiving its response, which allows for
the daemon being descheduled between writing and recording. A client timestamp
used as a lower bound is taken immediately before the action it marks. One used
as an upper bound is taken immediately after the observation it marks. The stop
time must be no later than when the client sees the daemon process exit.

**Precondition rule.** This applies to the timing tests and to "The
in-flight request is answered", and to the cold-start test. The test checks
the recorded fields.
If they show an idle stop that is not premature, with no request in
flight, and either the timed command had not yet been sent when the helper
raised `daemon stopped` or the recorded last activity is earlier than its
sending, then the client's own pacing outlasted the budget before the
measured part of the test began. Such a test retries once with a fresh
daemon. If that happens again, it fails with a message containing
`precondition`. This keeps a slow client start from being reported as a
defect. Each retry, including the cold-start test's, logs
`precondition-retry <test name>`, and the repeat mechanism counts these for
each lane run.

The deterministic tests below carry the claim that the fix is correct.
The two campaigns are supporting evidence about CI.

**Deterministic tests**

- [ ] **A cold start that outlasts the budget is answered.** An automated test
      sets an idle budget of 2000 ms and sends no warm-up. It points
      `ACCELERATOR_DESIGN_BROWSER_EXECUTABLE` at a test wrapper that waits 6000
      ms and then starts the real browser, so the cold start deterministically
      outlasts the budget. The daemon already honours that variable, and merge B
      must not change how it does. The test's first browser command gets its own
      successful response. It follows the precondition rule, with the first
      command as its timed command. This test lands in merge B. Against the
      pre-fix daemon it fails with a premature idle stop reporting `in flight`
      during that first command.
- [ ] **The in-flight request is answered.** An automated test sets an
      idle budget of 2000 ms and, after a warm-up, sends a timed command
      that takes 5000 ms, such as an `evaluate` awaiting a promise that
      resolves after 5000 ms. The client receives that command's own
      successful response.
- [ ] **Idle counts from the last response.** An automated test sets an idle
      budget of 2000 ms and, after the warm-up, sends one timed command that
      takes 4000 ms. The recorded last-response time is at least 3950 ms after
      the client sent the timed command. With nothing else arriving, the daemon
      stops with reason `idle`, between 1950 ms and 7000 ms after the recorded
      last-response time. If no `idle` stop file appears within 12000 ms of the
      client receiving the timed response, the test fails. The shared helper,
      applied to the file the real daemon wrote, judges the stop not premature.
- [ ] **A late request is served and restarts the idle period.** An
      automated test sets an idle budget of 3000 ms. The warm-up's
      response finishes, and 500 ms later a timed command is sent that
      takes 6000 ms. The timed command gets its own successful response.
      The recorded last-response time is at least 5950 ms after the client
      sent the timed command. The recorded `idle` stop is between 2950 ms
      and 8000 ms after that last-response time. If no `idle` stop file
      appears within 13000 ms of the client receiving the timed response,
      the test fails. The recorded stop is
      not premature.
- [ ] **The four tests above fail against the pre-fix daemon.** They are run
      from merge B's tree, with every non-test file that merge B changes under
      `lib/` restored from merge A. The list of restored files is recorded with
      the command. Each fails with a helper error reporting a premature idle
      stop: the cold-start test during its first command, the others during
      the warm-up or the timed command. A `precondition`
      failure does not count. Each passes after the fix. The command used and
      each test's failing assertion are recorded on this item.
- [ ] **The daemon records its new fields correctly.** Every case of this
      test lands in merge A, so the baseline's `early` judgement rests on a
      tested field. A daemon running an
      `evaluate` that fetches from a local server and then awaits 4000 ms,
      and sent SIGTERM once that server has seen the fetch, records an
      in-flight count of 1. A daemon that stops with no traffic records an
      in-flight count of 0. The SIGTERM daemon and the no-traffic daemon
      each record an idle budget equal to `ACCELERATOR_PLAYWRIGHT_IDLE_MS`.
      - For the no-traffic daemon, the recorded last activity lies between
        the client spawning the daemon and `server-info.json` appearing.
        Shutdown began between the idle budget minus 50 ms and the idle
        budget plus 5000 ms after the recorded last activity.
      - A daemon that answers a command taking 3000 ms and is then sent
        SIGTERM records a last activity at least 2950 ms after the client
        sent that command, and no more than 5000 ms after the client
        received its response.
      - For the SIGTERM daemon, shutdown began no earlier than when the
        client sent the signal and no more than 5000 ms after it. Its
        recorded last activity is earlier than the client's sending of the
        in-flight `evaluate`.
- [ ] **Signal and wall-clock shutdown keep working.** The existing tests
      "daemon-stop: writes server-stopped.json and removes state files" and
      "an operation that hangs past the backstop returns a complete
      envelope" in `test-run.js` still pass. Their assertions are unchanged;
      the only change allowed is sending requests through the shared
      helper. For the backstop test, the helper returns the
      `wall-clock-exceeded` envelope to the caller rather than raising
      `daemon stopped`. "The backstop" is the wall-clock budget's forced
      answer.
- [ ] **The wall-clock stop is still recorded as `wall-clock`.** A new test
      lets an operation run past a small wall-clock budget. After the
      backstop answer, the daemon exits and `server-stopped.json` records
      reason `wall-clock`, not `idle`. SIGINT shutdown is not verified by
      this item.
- [ ] **Idle shutdown with no traffic keeps working.** The existing test
      "idle shutdown: no traffic → server-stopped.json with reason: idle"
      in `test-run.js` still passes, with its assertions unchanged.
- [ ] **The launcher accepts the new file shape.** An automated test in
      `cli/design-adapters` reads a `server-stopped.json` that has all four
      new fields (shutdown time, last activity, idle budget, in-flight
      count) alongside the existing ones and reason `idle`, and returns
      exactly `idle`. A second fixture with reason `wall-clock` returns
      `wall-clock`.
- [ ] **Every daemon request goes through the helper.** An automated check fails
      if either suite file, or any repository-local module reachable from them
      through imports (excluding `node_modules` and the shared helper), makes an
      outbound request: `http.request`, `http.get`, their `https` forms,
      `net.connect`, `net.createConnection`, `tls.connect`, `http2.connect` or
      `fetch`, under each import form listed here, with or without the `node:`
      prefix. The forms covered are ES named, default, namespace and aliased
      imports, `require` with and without destructuring, and dynamic `import()`.
      Other forms are out of scope. Code passed to the browser inside an
      `evaluate` script is exempt, since it runs in the page, not in Node. The
      exemption covers a string or template literal passed as the `expression`
      field of an `evaluate` request. Creating local test servers
      (`createServer`) stays allowed. The suite files make no outbound Node
      requests at all except through the helper, so this stronger property is
      the requirement. Tests give the check seeded files. One
      must-fail file exists for each of these forms: `http.request`;
      `http.get(...)` as a member call; `https.request(...)` as a member call;
      an aliased `node:http` import; `import { request } from 'node:http'`;
      `import http from 'node:http'`; `import * as https from 'https'`; `const
      http = require('http')`; `const { get } = require('https')`;
      `net.connect`; `net.createConnection`; `tls.connect`; `http2.connect`; a
      dynamic `import('node:http')`; the global `fetch`; and an entry file that
      imports a local module which calls `http.request`, and an entry file
      importing module A, which imports module B, which calls `fetch`. The
      checker also runs against both real suite files in the normal test lane.
      These must pass: a file that creates a server and uses the helper, a file
      whose `evaluate` expression is a string literal calling `fetch`, one where
      it is a template literal calling `fetch`, and an entry file that imports
      only the shared helper and a `node_modules` package. One more must-fail
      file has both an `evaluate` request whose `expression` calls `fetch` and a
      top-level Node `fetch(...)` call.
- [ ] **Stop reasons are reported.** Automated tests go through the shared
      helper. A **daemon stub** is a small forked process that stands in for the
      daemon. As each case says, it writes a given `server-stopped.json` or
      none, answers or drops requests, and exits or stays alive, so the
      helper sees the same responses and
      failures it would from a real daemon. A stub that **refuses** a request
      has already exited, so the connection is refused. Each suite file runs at
      least one of the cases below, and every case runs at least once. In each
      case marked *during a request*, the request is an `evaluate` whose script
      first fetches a URL from a local test server and then awaits a 4000 ms
      promise. The OS signal is sent only once that server has seen the fetch,
      so the request is certainly in flight. The navigate case uses the same
      trigger: SIGTERM is sent once its server sees the navigation request. The
      SIGTERM, SIGKILL and navigate cases signal a real forked daemon. The
      helper raises:
      - for SIGTERM sent during a request: an error containing
        `daemon stopped` and `sigterm`;
      - for SIGKILL sent during a request: an error containing
        `daemon stopped` and `no recorded reason`, not `within 5000 ms`,
        raised within 2000 ms of the process exiting;
      - for a daemon stub that writes a `server-stopped.json` with reason
        `sigterm` and answers with a `daemon-stopping` envelope: an error
        containing `daemon stopped` and `sigterm`, whose `envelope`
        property is `daemon-stopping`;
      - for SIGTERM sent during a navigate to a page whose response never
        completes: an error containing `daemon stopped` and `sigterm`,
        not an empty error result;
      - for a daemon stub that drops the connection without answering and
        writes a `server-stopped.json` with reason `idle`, one request in
        flight, and shutdown 2500 ms after last activity with a 2000 ms
        budget: an error containing `daemon stopped`, `idle`, `premature` and
        `in flight`, but not `early`. The same stub with shutdown 500 ms
        after last activity gives an error containing both `in flight` and
        `early`;
      - for a stub that answers a command with an ordinary error envelope
        (`internal-error`), having written an `idle` stop with one request in
        flight just before answering: an error containing `daemon stopped`,
        `idle`, `premature` and `in flight`, not the envelope returned. The
        same stub writing the file only 3000 ms after answering, and staying
        alive, has its envelope returned. Stubs are used so these cases keep
        working after merge B, when the real daemon can no longer stop this way;
      - for a stub that writes an `idle` stop with nothing in flight, shutting
        down 1000 ms after last activity with a 2000 ms budget, that then
        refuses the next request: an error containing `daemon stopped`, `idle`,
        `premature` and `early`. The same stub shutting down 1950 ms after last
        activity gives an error without `premature`;
      - for a stub that writes a non-premature `idle` stop (nothing in
        flight, shutdown 2500 ms after last activity with a 2000 ms budget)
        and refuses the next request: an error containing `daemon stopped`
        and `idle`, but not `premature`;
      - for a stub that writes an `early`-only `idle` stop (500 ms after last
        activity, 2000 ms budget), when the test client waited 2500 ms after
        the previous response before sending: an error whose reported gap is
        at least 2500 ms, so the stop is classed as client pacing, not
        counted toward k;
      - for the precondition rule, driven by stubs: a non-premature idle
        stop before the timed command was sent leads to one retry and a
        `precondition-retry` log line; two in a row fail with
        `precondition`; and a premature stop (`in flight` or `early`) is
        reported as a defect and not retried;
      - for a stub that writes `server-stopped.json` with reason
        `wall-clock` and refuses the next request: an error containing
        `daemon stopped` and `wall-clock`. (The backstop test above
        receives the `wall-clock-exceeded` envelope itself, because it is a
        complete answer.)
      - for a stub that drops the connection and writes
        `server-stopped.json` with reason `sigterm` 200 ms later: an error
        containing `daemon stopped` and `sigterm`, not
        `no recorded reason`;
      - for a stub that answers `internal-error`, writes no file and exits
        within 500 ms: an error containing `daemon stopped` and
        `no recorded reason`, not `within 5000 ms`, raised within 2000 ms of
        the exit, whose `envelope` property is `internal-error`;
      - for a stub that drops the connection, stays alive and writes no
        file: between 5000 ms and 10000 ms after the connection drops, an
        error containing `daemon stopped` and
        `no recorded reason within 5000 ms`.
      As a negative case, a live daemon answering with an ordinary error
      envelope (for example, an unknown command) makes the helper return
      that envelope, not raise `daemon stopped`. A following valid command
      then gets a successful response, and no `server-stopped.json` exists.
- [ ] **Daemon stderr is visible.** Every baseline dispatch sets `stderr_probe`
      until one dispatched job gets past setup and runs the probe. Each probe
      test makes its daemon write the marker `[daemon] stderr-probe <file
      name>`. The test then sends the daemon SIGTERM and waits for it to shut
      down and exit, and only then fails on purpose. The job log shows that
      marker for both suite files. A separate local automated test, in its own
      file outside the two suite files and run by `mise run`, runs the opt-in
      probe tests under `node --test` and checks that the output contains both
      markers. It is not part of either suite file's test count. The probe runs
      are not lane runs and do not count toward the baseline campaign's k
      (defined below). The job log shows the probe markers followed by the
      requested number of lane runs, and the probe's failures appear in no lane
      run's summary. If either probe marker does not appear, the criterion is
      still met only if a named limitation of the CI runner is shown by a
      minimal reproduction recorded in Technical Notes. The local test then
      still passes, since the limitation is specific to the runner. The workflow
      run ID of the job that ran the probe, and the two marker lines quoted from
      its log, are recorded on this item.

**CI campaigns**

- [ ] **Load is verified.** For every lane run in either campaign, the
      repeat mechanism's log shows four things: the load started before
      the lane run and stopped after it; the busy-loop count equalled the
      CPU count, or twice it at the raised level; every busy loop was still
      alive when the lane run ended; and the default idle budgets were exactly
      10000 ms and 20000 ms. A lane run that fails this check is
      **replaced**: it is left out of the sample, and a later lane run takes
      its place. Stop classification still applies to it. So a replaced
      post-fix lane run with an idle stop is still Failed, and a sibling
      stop in any replaced lane run is still recorded. A replaced baseline
      lane run never counts toward k, because the baseline measures a rate
      under controlled load.
- [ ] **Baseline campaign.** Each dispatch requests 40 contended lane runs on
      merge A's commit. Lane runs are judged by stop classification in
      execution order, and the sample at each load
      level is the first 30 that pass the load check, across all dispatches at
      that level. Lane runs at an earlier load level never enter the
      raised-level sample. Lane runs after those are not counted toward k, but
      stop classification still applies to them.
      - *k* is the number of those 30 that fail with a premature idle
        stop. *k_inflight* is how many of those report the `in flight`
        condition. The campaign is accepted when k ≥ 3.
      - A lane run with any other failure stays among the 30, and any stop
        it shows is handled by stop classification. In the baseline, only a
        failed load check causes a lane run to be replaced. This is deliberately
        unlike the post-fix campaign: the baseline measures a rate over
        all lane runs, while the post-fix campaign needs 30 clean ones.
      - If k < 3, the load is raised once, to two busy loops per CPU, and
        30 more load-verified lane runs are made. k is then counted afresh
        over those 30.
      - From here on, k refers only to the 30 lane runs at the load level
        that was accepted.
      - At least one job of the macOS job limit is kept back for the
        post-fix campaign. If the jobs left for the baseline run out before
        30 load-verified lane runs at the current load level, the baseline
        campaign is **inconclusive**.
      - If k is still below 3 after the load is raised, the baseline
        campaign is also **inconclusive**.
      - Either way, an inconclusive baseline means the root cause is
        recorded as unconfirmed, and merge B still lands. The post-fix
        campaign is not dispatched, and the root-cause criterion below is
        replaced by that record. This item stays open and goes back to
        refinement so its CI criteria can be rewritten. The block on PP-1043
        stays until a rewritten post-fix campaign passes.
      - Recorded on this item: the commit SHA, workflow run IDs, the load
        level, the CPU count, the image version, and, over the 30-run sample,
        the number of lane runs with at least one stop of each kind:
        premature idle (`in flight`), premature idle (`early` only),
        non-premature idle, `sigterm`, `wall-clock`, and no recorded reason.
        Lane runs outside the sample are recorded separately. The total of
        `precondition-retry` lines is recorded too.
- [ ] **Post-fix campaign.** Each dispatch requests 40 contended lane runs
      on merge B's commit, at the accepted load level. Each dispatched job
      makes all 40 lane runs, and every one is classified, in execution
      order. Dispatches continue, within the macOS job limit, until 30 lane
      runs are counted. A lane run that stop classification makes **Failed**
      fails the whole campaign and sends the item back to implementation,
      even if 30 lane runs had already been counted. Since k ≥ 3,
      the pre-fix rate observed was at least 10%, and (1 − 0.1)^30 ≈ 0.042, so
      30 clean lane runs would happen by chance less than 5% of the time at that
      rate. This treats the observed rate as the true one, so the campaign is
      supporting evidence, not proof. The campaign may use several dispatched
      jobs within the macOS job limit. A lane run not already Failed is
      given the load check. One that passes it is
      classified into exactly one of two categories, in this order:
      1. **Counted**: for each suite file, the `node --test` summary logged by
         the repeat mechanism shows 0 failed and 0 cancelled tests, and
         exactly the passed and skipped counts that an uncontended
         `node --test` run of that file at merge B's commit gave. Those
         counts are recorded on this item before the first post-fix dispatch.
      2. **Excluded**: every other lane run that passes the load check. Examples
         are a wrong answer, a sibling stop, a lane run that ended early, and a
         mismatched count. Another lane run takes an excluded lane run's
         place, and the excluded one is recorded with its output.
      - If more than 10 lane runs are excluded (not counting those excluded
        only for a sibling stop), or the macOS job limit is
        reached before 30 lane runs are counted, the campaign is
        inconclusive and the item stays open.
      - Recorded on this item: the commit SHA, workflow run IDs, the
        counted, excluded and failed totals, the total of
        `precondition-retry` lines, the CPU count and the image version.
      - **New-test rule.** No timing test, nor the in-flight or cold-start test,
        fails (including with `precondition`) in any lane run of the campaign
        that passes the load check. If one does, the item goes back to
        implementation, because the new tests must not become a flake of their
        own.
      - The post-fix campaign **passes** when 30 lane runs are counted, no
        lane run is Failed, none of the new tests fails as above, and the
        campaign is not inconclusive.
- [ ] **Bounded and repeatable.** Every dispatch is started by the
      `gh workflow run` command documented in the repeat mechanism's
      workflow file, given the commit SHA. Each recorded workflow run ID
      is listed on this item with the exact command and SHA used. All
      dispatched jobs together stay within the macOS job limit.
- [ ] **Root cause recorded.** The root cause is written in Technical
      Notes, citing the baseline campaign's k and k_inflight. A
      k_inflight of at least 1 is direct evidence that a request outlasted
      the budget. If k_inflight is 0, the record says the premature stops
      were all `early` ones, from the timer counting from arrival.

**Done**

- [ ] `mise run` exits 0.

## Open Questions

Two unknowns remain, and named steps answer them. A third is left open
deliberately.

- Can `node --test` show daemon stderr in CI? The stderr criterion answers
  this.
- How often does the failure happen under the synthetic load? The
  baseline campaign answers this.
- Do any of the roughly 24 unread pull-request failures, or the two
  already-known failures, come from this flake? This item does not need
  the answer. Stop-reason reporting will show any future cases.

## Dependencies

- Blocked by: none. The parent PP-1024's blockers (PP-1020, PP-1027,
  PP-1015, PP-1049, PP-1063) do not apply to this slice. It changes only
  the daemon, its tests, the repeat mechanism, and additive fields
  in `server-stopped.json`, which the launcher in `cli/design-adapters`
  also reads. It does not use the CI experiment harness.
- Blocks: further `e1-release-guard-macos-<n>` experiments for PP-1043.
  PP-1043's Ubuntu work is not blocked. The block lifts when the post-fix
  campaign **passes**, as defined under the post-fix campaign criterion. Once
  this item has its tracker ID, PP-1043's `blocked_by` should list it, noting
  that only the macOS experiments are blocked.
- Related: PP-1022, which waits on PP-1043.
- Uses: GitHub-hosted `macos-latest` runners. The repeat mechanism
  logs the CPU count and image version for each lane run. A dispatched
  job may run for at most 6 hours. A lane run takes about 100–140 s, so
  the 40 contended lane runs of one dispatch take about 67–93 minutes,
  which fits in one dispatched job.
- Exposed to: PP-1024's "Playwright install" flake. A dispatched job
  that fails in setup still counts toward the macOS job limit and makes
  no lane runs.
- May raise: a sibling item under PP-1024 for a daemon stop that is not a
  premature idle stop. A raised sibling becomes an extra blocker of
  further `e1-release-guard-macos-<n>` experiments.

## Assumptions

- The idle timer is the root cause. Every failing subtest ran longer
  than its daemon's idle budget. That only shows a request could have
  outlasted the budget, since passing subtests are often that long too.
  More telling, one returned `daemon-stopping`, which only the shutdown
  path produces. Of the four shutdown reasons, `sigint` is never sent in
  tests, `sigterm` is sent only in each test's `finally`, and no subtest
  came near the 300 s wall-clock budget. That leaves `idle`. The baseline
  campaign confirms or refutes this.
- The daemon itself should be fixed, not just the tests' idle budgets
  raised. Production has the same defect: an operation that outlasts the
  idle budget loses its daemon. That can happen when the wall-clock budget
  is set above the idle budget, or when a slow cold start, which the wall
  clock does not count, runs past it.
- No daemon-forking runtime test pauses between requests for anywhere near its idle
  budget, since gaps are milliseconds. So on the pre-fix daemon, an
  `early` premature stop means the timer counted from a request's
  arrival, which is the defect, and not test pacing.
- Saturating every CPU with busy loops recreates the integration job's
  contention closely enough. The baseline campaign's k ≥ 3 requirement checks
  this.

## Technical Notes

- A hung Chromium cold start, before the wall clock starts, is ended by
  Playwright's own launch timeout. This item does not change that.
- `lib/daemon.js` calls `resetIdle()` at start-up and when a request body
  finishes arriving. Nothing resets or pauses the timer when a response is
  sent.
- `shutdown()` removes the server files, closes the browser and calls
  `server.close()`. A 3 s timer then forces `process.exit`. Closing the
  browser makes the running navigate return an error. If the process
  exits before the response is written, the connection drops.
- One possible fix: count the requests in flight, and arm the idle timer
  only when that count falls to zero after a response.
- The daemon protocol is single-flight: clients send one request at a
  time, and `lib/daemon.js` relies on that. No criterion covers
  overlapping requests. Counting requests in flight keeps the fix correct
  even if requests did overlap.
- `test-run.js` forwards daemon stderr with a `[daemon]` prefix, but none
  of it appeared in the failed CI logs. The stderr criterion covers this.
- Passing runtime tests often take 10–13 s in the contended integration
  job, against a 10 s idle budget in `test-run.js`.

## Drafting Notes

- The request for this item said the flake killed three macOS
  experiments. The E1 run records show two lost to it (`-3` and `-5`), and
  one (`-4`) lost to a different failure.
- "The suite is reliable" is read as "its daemons no longer stop as idle
  before a test has finished with them". Other stops go to a sibling
  item, so they cannot fail this item. Only by using up the macOS job
  limit could they leave the post-fix campaign inconclusive.
- `blocks` names only PP-1043. PP-1022's exposure comes through PP-1043
  and through a macOS experiment that PP-1022 does not yet describe, so
  PP-1022 stays in `relates_to`.
- The post-fix campaign's size of 30 is enough for any accepted k (at
  least 3).
- A `workflow_dispatch` workflow was chosen over the CI experiment
  harness. The harness repeats the whole integration job, which costs
  about one macOS job per lane run.
- The fix does not wait on the baseline's outcome. Its deterministic tests
  justify it, so an inconclusive baseline sends only the evidence back to
  refinement.
- The current short idle budgets stay. The fix must not depend on raising
  them.

## References

- Parent: `meta/work/PP-1024-fix-recurring-flakes-and-schedule-time-driven-checks.md`
- Related: `meta/work/PP-1043-run-the-release-guard-timing-experiment-e1.md`,
  `meta/work/PP-1022-redesign-or-remove-release-guard.md`
- CI runs: https://github.com/atomicinnovation/accelerator/actions/runs/51201569990,
  https://github.com/atomicinnovation/accelerator/actions/runs/51609594601,
  https://github.com/atomicinnovation/accelerator/actions/runs/51867993066,
  https://github.com/atomicinnovation/accelerator/actions/runs/51947104194
- Harness terms: `tasks/README.md`, "The ci-experiment namespace"
