---
type: "codebase-research"
id: "2026-12-29-PP-1113-daemon-durations-and-injection-seams"
title: "How the design-automation daemon and supervisor hard-code their durations, how each PP-1113 case waits, and the seam each needs"
date: "2026-12-29T23:32:15+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1113"
parent: "work-item:PP-1113"
topic: "How the design-automation daemon and supervisor hard-code their durations, how each PP-1113 case waits, and the seam each needs"
tags: ["research", "codebase", "design-automation", "node-test", "test-timing", "daemon", "supervised-daemon"]
revision: "6f27b9178a81e4a8472b287e6fab66f9754f633f"
repository: "accelerator"
last_updated: "2026-12-29T23:32:15+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# How the design-automation daemon and supervisor hard-code their durations, how each PP-1113 case waits, and the seam each needs

**Date**: 2026-12-29T23:32:15+00:00
**Author**: Toby Clemson
**Git Commit**: 6f27b9178a81 (this workspace). The code read is PP-1107's
post-split layout in the `opt-design-automation` jj workspace at change
`pvvwzkqrmpqx` (commit `f53a0a725cac`), not yet merged.
**Branch**: local jj change on `main@origin`, not pushed
**Repository**: accelerator

## Research Question

For PP-1113: how do the daemon (`lib/daemon.js`) and its test supervisor
(`supervised-daemon.js`) hard-code the durations in scope; how does each
in-scope case wait today in PP-1107's post-split layout; and which
injection seam does each need, without shortening a margin?

All paths below are relative to
`skills/design/inventory-design/scripts/playwright/` (`P`), with `L` =
`P/lib`. Line numbers are PP-1107's layout and will move.

## Summary

- **Four durations have no seam today**: the 3000 ms forced exit after
  shutdown (a bare literal, `L/daemon.js:226`), `WALL_CLOCK_GRACE_MS =
  2000` (`L/daemon.js:37`, copied by hand into
  `L/__fixtures__/forked-daemon.js:16`), `SIGKILL_GRACE_MS = 5000`
  (`P/supervised-daemon.js:15`, armed by a raw `setTimeout` in
  `ForkedDaemon.stop`, `:168`), and `START_UP_POLL_MS = 25` (`:14`).
  The idle, wall-clock and acquisition budgets are already env-injected,
  and `deadlineMs`/`startUpMs` are supervisor options.
- **The daemon can only be configured through its environment.**
  `startDaemon({ stateDir })` (`L/daemon.js:148`) takes no durations, and
  idle and wall-clock are read at module load with a bare `parseInt`.
  Only the acquisition budget goes through `budgetFrom`
  (`L/daemon.js:105-117`, tested at `L/daemon.test.js:617-659`). The
  launcher's `DAEMON_ENV_ALLOWLIST` (`cli/design-adapters/src/process.rs:56-63`)
  clears the environment and forwards only IDLE, WALL_CLOCK and
  BROWSER_ACQUISITION, so a new variable never reaches a production
  daemon unless it is added there.
- **Every `ACCELERATOR_PLAYWRIGHT_*` variable in `daemon.js` must appear
  in `PROTOCOL.md`'s "Environment Variables" table** (enforced by
  `L/daemon.test.js:364-369`). That table's "Set by" column has only
  `caller` and `launcher`. A test-only grace variable is a new kind of
  entry.
- **The supervisor has one timer seam, `#after`/`#every`/`#clear`**
  (`P/supervised-daemon.js:285-304`), which `#settle` clears before it
  stops the daemons (`:306-315`). The SIGKILL grace is outside it. The
  only clock read is `Date.now()` in `#diagnose` → `describeWait`
  (`:349`), which subtracts it from the daemon's real stamps, so it must
  stay real. No option is validated today. The validation precedent is
  `daemonTestsAgainst`'s throw on a bad timeout
  (`P/daemon-test-declaration.js:10-14`).
- **Of the 21 cases plus the pause in Requirement 3, three cannot be cut
  without shortening a browser-acquisition budget that is the only guard
  on an earlier phase**, the budget PP-1113's Assumptions treat as a
  margin:
  - "a page setup that wedges is answered by the acquisition budget…"
    (`daemon-lifetime`)
  - "a wedged page setup is answered as timed out in page setup…"
    (`daemon-browser-acquisition`)
  - "a command whose browser acquisition timed out reports no cold
    start" (`supervised-daemon`). Its budget guards the load before the
    launch.

  Under that reading they are margin-bound, not converted. Every other
  case has a seam that leaves all margins unchanged.
- **Two cases fit a replaceable supervisor clock**: "a body that
  overruns…" and "a daemon that never starts up…". For each, the
  real-clock bound (`assertArrivedAtItsBound`) is replaced by an exact
  check on the fake clock: not rejected at `DEADLINE_MS − 1`, rejected
  at `DEADLINE_MS`. Every other supervisor case waits on a real child,
  where a fake clock would have to be advanced alongside real polling.

## Detailed Findings

### The daemon's durations (`L/daemon.js`)

- `:28` `IDLE_MS = parseInt(env.ACCELERATOR_PLAYWRIGHT_IDLE_MS || '600000')`.
  It has no validation. Its default is pinned by source text at
  `L/daemon.test.js:160-166`.
- `:29-31`: the wall clock is clamped to `BUDGET_CEILING_MS = 1800000`.
  The warning is written at `:827-829`.
- `:37`: `WALL_CLOCK_GRACE_MS = 2000`, used only by the backstop
  `armWallClock` (`:305-324`, timer `:320`), which is armed in
  `onPageReady` (`:775`). Records carry `WALL_CLOCK_MS` but never the
  grace.
- `:157-165`: `browserAcquisitionMs = budgetFrom(env…, { defaultMs:
  180000, ceilingMs: BUDGET_CEILING_MS, name, warn })`.
- `:197-227` `shutdown`:
  - writes `server-stopped.json`;
  - removes the server files;
  - abandons pending acquisitions (`:222`);
  - `await browser?.close()`;
  - then `server.close(cb)` and the forced exit
    `setTimeout(() => process.exit(code), 3000).unref()` (`:226`).
    The exit code is 2 for a wall-clock stop and 0 for every other.

  If `close()` never settles (`FAKE_PLAYWRIGHT_CLOSE_NEVER_SETTLES`),
  neither the close nor the forced exit starts.
- `:379`: the launch timeout is `budgetRemaining() +
  LAUNCH_TIMEOUT_MARGIN_MS (1000)`. It is passed as a value, and nothing
  waits on it.
- `server-stopped.json` has `reason`, `shutdown_began_at_ms`,
  `last_activity_at_ms`, `idle_ms` and `requests_in_flight`, plus extras.
  `server-info.json` has `wall_clock_ms` and `ready_at`. No record
  carries the forced exit, the grace or the acquisition budget.

**Seam:** two env variables read in `startDaemon` through `budgetFrom`,
each with `ceilingMs` equal to its default, so an injected value can only
shorten it. `budgetFrom` warns on a value that is not a positive integer
and uses the default, and clamps a value above the ceiling with a
warning. Its five existing unit tests show the pattern for pinning the
defaults in process.

### The supervisor (`P/supervised-daemon.js`)

- **Options** (`:242-253`): `token`, `deadlineMs`, `signal`,
  `onColdStart`, `startUpMs = 10000`, `tmpPrefix`, `resolveRuntime`,
  `baseEnv`, `handOffIdentity`, `routeTo`. They are stored unvalidated.
  `superviseDaemons(options, exercise)` (`:457-459`).
- **Timers:**
  - `run` arms `#after(deadlineMs)` (`:270`).
  - `#startUp` arms `#every(START_UP_POLL_MS)` to read `server-info.json`
    (`:401-404`) and `#after(startUpMs)` (`:405`). Start-up also settles
    on the real child's exit (`:416`).
  - None is `unref`'d.
- **`ForkedDaemon`:**
  - It is constructed with `{ stateDir, env, handOffIdentity }`
    (`:370-374`), with no timing.
  - `stop()` (`:161-170`) destroys open requests and the identity pipe,
    sends SIGTERM, then arms the raw `setTimeout(#killWithItsBrowser,
    SIGKILL_GRACE_MS)`, cleared when `exited` resolves.
  - `#killWithItsBrowser` walks the `ps` descendants (`:172-178`).
- **`P/daemon-test-declaration.js:16-24`** spreads `config` into
  `superviseDaemons`, then overrides `deadlineMs` (`timeout −
  DIAGNOSIS_ALLOWANCE_MS`), `signal` and `onColdStart`. An option added
  to the config of `L/__fixtures__/daemon-test-declaration/suite.js:7-12`
  therefore reaches every nested supervision without touching the
  hung-command deadline.

**Seams:**

- A `sigkillGraceMs` (or similarly named) option, passed into
  `ForkedDaemon` at construction, capped at 5000, and refused when it is
  not a positive integer.
- A per-supervision `clock` object (`setTimeout`/`clearTimeout`/
  `setInterval`/`clearInterval`), defaulting to the global timers. It is
  used by `#after`, `#every`, `#clear` and `ForkedDaemon`'s kill grace;
  `Date.now()` stays real.

A fake clock that records each delay it is asked to arm lets the 5000 ms
default be pinned without waiting.

### Callers outside the unit suites

- `P/run.js:18-29`: `startDaemon({ stateDir })`.
- `P/browser-warm-up.js:8-29` and `P/run-browser-warm-up.js:6-8`.
- `P/daemon-runtime.test.js:22-28`, `:160`.
- `P/test-run.js:19-28` and its per-case WALL_CLOCK/IDLE env.

None passes a forced exit, grace or clock today. Inside the unit lane,
`superviseDaemons` is also called from `L/__fixtures__/warm-up-runner.js:55`,
`L/browser-warm-up.test.js:112` and the two supervised-daemon suites.
`run.js` is forked directly by `L/daemon.test.js` and
`L/daemon-lifetime.test.js`.

### Shared fixtures (leak paths into the real-timing set)

- `L/__fixtures__/forked-daemon.js`:
  - `forkedDaemon` (`:105-123`) sets IDENTITY_FD, NS_ROOT, `IDLE_MS`
    and `FAKE_PLAYWRIGHT_LOG`, then the per-case `extraEnv`, which wins.
  - `withDaemon({ idleMs, env, prepareSlot })` (`:125`) waits for
    `server-info.json` within `CONTENTION_ALLOWANCE_MS` (`:136-140`),
    and its teardown awaits exit with no limit (`:192-193`).
  - `post` (`:39-74`) serves every request helper, so a
    `Connection: close` there would change every case.
  - `WALL_CLOCK_GRACE_MS = 2000` (`:16`) is used by the three backstop
    cases that stay real and by "a cold command that ignores its
    timeout…".
- `L/__fixtures__/supervised-daemons.js`:
  - `DEADLINE_MS = 6000`, `CASE_TIMEOUT_MS`.
  - `supervisionAgainstTheFakeBrowser(options)` (`:18-27`), whose
    per-case options are spread last.
  - `assertArrivedAtItsBound` (`:39-44`): one `assert.ok` on `bound − 50
    ≤ afterMs ≤ bound + 5000`, on the test's real clock.
- `L/__fixtures__/test-timing.js`: `TIMER_GRANULARITY_MS = 50`,
  `CONTENTION_ALLOWANCE_MS = 5000`, and `eventually(observe, ms)`, which
  polls every 25 ms on `Date.now()`.
- The fake browser (`L/__fixtures__/playwright-that-evaluates-in-node/node_modules/playwright-core/index.mjs`):
  - `FAKE_PLAYWRIGHT_IMPORT_MS` (paid once per process, `:52`).
  - `FAKE_PLAYWRIGHT_LAUNCH_MS` with `FAKE_PLAYWRIGHT_SLOW_LAUNCHES`
    (default: every launch, `:16-18`, `:86`).
  - `FAKE_PLAYWRIGHT_WEDGED_CONTEXTS` (`:109-110`).
  - `FAKE_PLAYWRIGHT_CLOSE_NEVER_SETTLES` (`:116-117`).
  - `close()` rejects running evaluations (`:98`, `:120`).

### Case by case

Margin codes are PP-1107's (WL-start-up, WL-idle, WL-seen,
SD-deadline, SD-bound). "Asserts" counts `assert.*` calls, not
`eventually`.

#### `daemon-lifetime.test.js`

| Case | Waits on now | Asserts | Seam, values | Constraint | Mutation it must fail under |
|---|---|---|---|---|---|
| a signal stop records the request it interrupted (`:36`) | the 3000 ms forced exit after SIGTERM, the evaluation still open | 5 | inject the shutdown grace ≈300 per case | none on the asserts (the stop record is written before the forced exit) | record `requests_in_flight: 0`, or call `recordActivity()` on acceptance |
| an answered command is the daemon's last activity (`:80`) | `evaluation(3000)` | 2 | `evaluation(500)` | duration ≫ 50 | move `recordActivity()` from request end (`:280`) to acceptance |
| a cold start that outlasts the idle budget is answered (`:188`) | `FAKE_PLAYWRIGHT_LAUNCH_MS=8000` (idle 4000) | 1 | launch 4500 | launch > idle 4000 + 50; WL-idle unchanged | delete `disarmIdleTimer()` on acceptance (`:264`) |
| a command that outlasts the idle budget is answered (`:196`) | `evaluation(8000)` (idle 4000) | 1 | evaluation 4500 | as above | as above |
| idle time counts from the last response (`:205`) | `evaluation(4000)`, then idle 2000 | 6 | evaluation 2500 | > idle 2000 + 50 | remove `:264`, or record activity on acceptance |
| a late request is served and restarts the idle period (`:231`) | sleep 500, `evaluation(6000)`, idle 3000 | 4 | evaluation 3500, the 500 ms lateness kept | 500 + duration > 3000 + 50 | drop the `recordActivity` at `:280` |
| an overlapping request does not end the idle period early… (`:256`) | `evaluation(5000)`, idle 2000 | 5 | evaluation 3000 | > idle + overlap end + 50 | drop the `requestsInFlight === 0` check at `:281` |
| a page setup that wedges is answered by the acquisition budget… (`:316`) | acquisition budget 4000, waited out in full | 4 | **none without shortening the acquisition budget**, the only guard on import and launch reaching page setup; `wallClock` 500→50 saves nothing | acquisition > wall clock + grace + 50 | arm the wall clock before page-ready |
| *(stays real)* a command that ignores its timeout still stops the daemon at its own backstop… (`:285`) | wall clock 1000 + grace 2000 | 8 | — | relies on the default grace and the fixture copy | — |

#### `daemon-browser-acquisition.test.js` (`const budget = 1000`, `:19`, shared by five cases)

| Case | Waits on now | Asserts | Seam, values | Constraint | Mutation |
|---|---|---|---|---|---|
| a wedged page setup is answered as timed out in page setup… (`:21`) | the budget, waited out | 4 | **none**: the budget is the only guard on import and launch | budget > real import and launch | delete `abandon()` (`:432`), or the `stage='page-setup'` stamp (`:384`) |
| a fast cold start's budget, once its time has passed… (`:43`) | fixed `sleep(budget + 500)` | 6 | sleep until `sentAt + budget + TIMER_GRANULARITY_MS`, the pattern at `:131`; the budget is unchanged | the sleep ends after the expiry + 50 | the expiry closes the launched browser and the `clearTimeout` at `:428` is gone |
| an abandoned launch that arrives late… (`:82`) | `LAUNCH_MS=3000` (first launch) | 7 | launch 2000, `SLOW_LAUNCHES: '1'` | > budget + the next command's round trip + 50 | `closeQuietly(browser)` instead of `launched` (`:357`) |
| a load of playwright-core that outlasts its budget… (`:151`) | `IMPORT_MS=2500` | 6 | import 1500 | > budget + 50 (the timer starts at load, so it guards no earlier phase) | delete `if (abandoned) return UNSETTLED` (`:364`) |
| a cold command that ignores its timeout is stopped by a backstop… (`:199`) | launch 1500, then wall clock + grace (3000) | 3 | launch 500, wall clock 100, wall-clock grace ≈200 injected; the bound reads the injected grace, not the fixture copy | launch ≫ 50 | arm the wall clock at receipt instead of page-ready (`:775`) |
| a daemon stopped during a slow launch closes the browser when it arrives, and exits (`:65`) | the 3000 ms forced exit (the request is really in flight), the 2000 ms launch inside it | 2 | shutdown grace 1000, launch 300 | forced exit > launch + 50 | remove `if (abandoned) closeQuietly(launched)` (`:357`), or the abandon loop (`:222`) |
| a daemon stopped while playwright-core loads launches no Chromium… (`:179`) | the forced exit, the 1500 ms import inside it | 2 | shutdown grace 1000, import 300 | forced exit > import + 50, or `imported` is 0 and the check is vacuous | delete `:364` |
| *(stays real)* a launch that outlasts its budget is answered as timed out… (`:111`) | budget 1000, launch 3000, sleep to `sentAt + 1000 + 2000 + 50` | 10 | — | the default grace | — |

#### `daemon-latest-request-record.test.js`

*(Stays real.)* "the backstop's answer is the one recorded…" (`:113`):
the backstop at wall clock 1000 + grace 2000, then a fixed
`sleep(lateBy + 1000)`. The close never settles, so the forced exit is
never reached. It depends on the default grace and the fixture copy.

#### `supervised-daemon-phases.test.js`

| Case | Waits on now | Asserts | Seam | Mutation |
|---|---|---|---|---|
| a daemon that never starts up is named in start-up at the deadline (`:64`) | `DEADLINE_MS` 6000. A real child is forked and blocks reading fd 4. SIGTERM kills it at once, so no grace is paid. | 4 (with the bound) | supervisor clock: advance to `DEADLINE_MS`. The bound becomes "pending at `DEADLINE_MS − 1`, rejected at `DEADLINE_MS`". The poll never finds a file, and `describeWait` for start-up does not read `now`. | delete `this.#pendingWaits.add(pendingWait)` (`:336`) |
| a daemon that does not start within its start-up budget fails start-up at once (`:82`) | `startUpMs` 1000 | 3 (with the bound) | `startUpMs: 200`, bound against 200 | arm the start-up budget with `deadlineMs` instead of `startUpMs` (`:405`) |
| *(stays real)* a daemon stopped during a launch that never returns loses the connection before the deadline (`:221`) | real start-up, launch-begin, the forced exit 3000 before `DEADLINE_MS` | 4 | — | — |

#### `supervised-daemon.test.js`

| Case | Waits on now | Asserts | Seam | Mutation |
|---|---|---|---|---|
| a body that overruns with no daemon wait pending… (`:33`) | `sleep(DEADLINE_MS + 500)`, then `sleep(100)` for an `unhandledRejection` to surface | 6 | supervisor clock: the body awaits a promise the test resolves after advancing past `DEADLINE_MS`. The bound becomes exact on the fake clock. The 100 ms surfacing pause stays. | `#refuseIfClosed` returns without throwing (`forks === 1`) |
| a command whose browser acquisition timed out reports no cold start (`:308`) | real start-up, a 500 ms acquisition budget in the child | 2 | **none without shortening the budget**, which also guards the load before the launch: below it, the timeout fires in loading and the case passes on a different path | `every(stamped)` → `some(stamped)` in `coldStartOf` |
| a daemon wedged in its shutdown neither delays the deadline nor survives it (`:236`) | `DEADLINE_MS`, then up to 5000 for SIGKILL | 2 | `sigkillGraceMs: 500` per case; the timeout and the `eventually` window lose their `5000 +` terms | delete the SIGKILL timer (`:168`) |
| a daemon wedged in its shutdown takes its browser's processes with it… (`:254`) | as above | 1 (+3 `eventually`) | as above | `descendantsOf` returns only the first generation |

The process-wide `unhandledRejection` listener (`:36`) and the
`ACCELERATOR_PLAYWRIGHT_STATE_DIR` mutation (`:67-68`) are global under
`{ concurrency: true }`. Neither changes with a per-supervision clock.

#### `daemon-test-declaration.test.js`

"runs under node --test, failing before its timeout…" (`:53`):

- **Hung command:** `timeout: 4000` gives a deadline of 3000, which is
  real-timing.
- **Grace:** about 5000 ms after the nested tests pass, while the
  wedged-close daemon (`suite.js:31-34`) waits out the SIGKILL grace and
  the ref'd timer keeps the nested `node --test` alive.
- **Seam:** `sigkillGraceMs: 500` in `suite.js`'s config. The
  hung-command deadline is derived after the spread and is unchanged.
- **Mutation:** derive `deadlineMs: timeout`, so node's timeout wins and
  "timed out after" appears. That pins the hung part. For the grace
  part, delete the SIGKILL timer: the wedged daemon survives and the
  pid check fails.

#### `daemon.test.js` (no describe; sequential)

| Item | Waits on now | Asserts | Seam | Mutation |
|---|---|---|---|---|
| `withTmpDir`'s pause (`:16-23`) | 300 ms after each of about 14 forking cases, so the daemon can exit before `rmSync`. It does not observe the exit. | — | await the child's `exit` and assert `process.kill(pid, 0)` throws before the directory is removed | remove the await; the pid check fails at once after SIGTERM |
| daemon-stop writes server-stopped.json and removes state files (`:143`) | fixed `sleep(2000)` | 2 (nothing asserts the removal) | `eventually(existsSync)` | delete `writeServerStopped` (`:205-211`) |
| idle timer shuts down daemon and writes server-stopped.json (`:168`) | `IDLE_MS=300`, then `sleep(1500)` | 1 | `eventually` | delete `armIdleTimer()` at listen (`:821`) |
| Playwright's launch timeout is the acquisition budget left at the launch, plus one second (`:530`) | load 1000, budget 2500, two forks | 2 | load 200, budget 500, expect `[1000, 1300]` (unsubtracted would be 1500) | `timeout: budgetMs + LAUNCH_TIMEOUT_MARGIN_MS` (`:379`) |

`eventually` exists in `L/__fixtures__/test-timing.js` but `daemon.test.js`
does not import it yet. `daemon.test.js` replaces `console.error`
globally (`:432`, `:446`), which is safe only while the file stays
sequential.

## Code References

- `L/daemon.js:28-46` — duration constants and env reads
- `L/daemon.js:105-117` — `budgetFrom`
- `L/daemon.js:197-227` — `shutdown` and the forced exit (`:226`)
- `L/daemon.js:305-324` — the backstop, `WALL_CLOCK_GRACE_MS` at `:320`
- `L/daemon.test.js:160-166`, `:364-369`, `:617-659` — the source-text
  IDLE pin, the PROTOCOL.md env check, the `budgetFrom` tests
- `P/supervised-daemon.js:14-15`, `:161-178`, `:242-315`, `:349`,
  `:401-416` — the constants, `ForkedDaemon.stop`, the options and
  timers, the clock read, start-up
- `P/daemon-test-declaration.js:6-24` — allowance and the config spread
- `L/__fixtures__/forked-daemon.js:15-16`, `:39-74`, `:105-140` — the
  copied grace, `post`, `forkedDaemon`/`withDaemon`
- `L/__fixtures__/supervised-daemons.js:6-44` — `DEADLINE_MS`, the
  supervision factory, the bound
- `skills/design/inventory-design/PROTOCOL.md:807-830` — Environment
  Variables
- `cli/design-adapters/src/process.rs:56-82` — `DAEMON_ENV_ALLOWLIST`

## Architecture Insights

- The forked daemon is configured only through its environment, and the
  in-process supervisor only through options. PP-1113's two seams follow
  that split: env for the daemon's graces, an option for the SIGKILL
  grace and the clock.
- `budgetFrom` with a ceiling equal to the default expresses "may only be
  shortened". Under that design no injected value can stretch a
  production duration, and the launcher's allowlist keeps production
  daemons from seeing the variable at all.
- Because `Date.now()` in `#diagnose` is compared with the daemon's real
  epoch stamps, only the timers can be faked, not the clock reading.
- A fake supervisor clock fits only where nothing waits on a real child
  before the deadline. Where a real child must start, the supervisor's
  start-up poll needs real time, so per-case durations are the better
  seam.

## Historical Context

- `meta/research/codebase/2026-12-29-PP-1107-design-automation-unit-suite-real-waits.md`
  and `meta/plans/2026-12-29-PP-1107-cut-the-real-waits-from-the-design-automation-unit-suites.md`
  (in the `opt-design-automation` workspace until merged) are the
  classification this builds on. Decision D1 makes `DEADLINE_MS` and the
  idle budgets margins; D2 left these cases real.
- `meta/work/PP-1080-stop-the-design-automation-daemon-tests-timing-out-on-macos.md`
  introduced the phase-naming deadlines, `daemonTest` and the allowance.

## Related Research

- `meta/research/codebase/2026-12-29-PP-1107-design-automation-unit-suite-real-waits.md`
  (`opt-design-automation` workspace)
- `meta/research/codebase/2026-12-27-draft-adaz61-design-automation-daemon-macos-timeouts.md`

## Open Questions

- Should the three acquisition-budget cases stay margin-bound (PP-1113's
  Assumption), or may their budget be shortened with the reason recorded?
- How should test-only daemon variables appear in `PROTOCOL.md`, whose
  check requires every `ACCELERATOR_PLAYWRIGHT_*` variable to be listed
  and whose "Set by" column knows only `caller` and `launcher`?
- "a signal stop records the request it interrupted" pays the forced
  exit, apparently because the keep-alive socket holds `server.close`
  open. Injecting the shutdown grace removes it whatever the cause;
  `Connection: close` would change the shared `post`.
