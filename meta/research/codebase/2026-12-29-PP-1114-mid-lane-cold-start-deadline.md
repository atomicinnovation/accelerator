---
type: "codebase-research"
id: "2026-12-29-PP-1114-mid-lane-cold-start-deadline"
title: "How the design-automation daemon tests' deadline covers each test's Chromium cold start, and how a slow mid-lane cold start can stop failing the test"
date: "2026-12-29T23:30:03+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1114"
parent: "work-item:PP-1114"
topic: "How the design-automation daemon tests' deadline covers each test's Chromium cold start, and how a slow mid-lane cold start can stop failing the test"
tags: ["research", "codebase", "design-automation", "playwright", "daemon", "ci", "macos", "flakes"]
revision: "d9a8f5f070c25dbbee1bcb12f1fb6cc312d1e997"
repository: "accelerator"
last_updated: "2026-12-29T23:30:03+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# How the design-automation daemon tests' deadline covers each test's Chromium cold start

**Date**: 2026-12-29T23:30:03+00:00
**Author**: Toby Clemson
**Git Commit**: d9a8f5f070c25dbbee1bcb12f1fb6cc312d1e997
**Branch**: none (jj workspace `macos-cold-start` on `main@origin`)
**Repository**: accelerator

`PLAYWRIGHT` stands for `skills/design/inventory-design/scripts/playwright`.

## Research Question

For PP-1114: how does a daemon test's deadline cover its daemon's Chromium
cold start today, what do the three macOS failures show, and which changes
would keep a slow but progressing mid-lane cold start from failing the test
while a cold start that never finishes still fails it, naming `cold-start`?

## Summary

- Every runtime test is a `daemonTest`. The declaration turns its
  `node --test` timeout into one fixed supervision deadline of
  `timeout - 1000` ms, armed once when the supervision starts and never
  extended or paused (`PLAYWRIGHT/daemon-test-declaration.js:9-25`,
  `PLAYWRIGHT/supervised-daemon.js:268-270`). Start-up, the cold start, the
  commands and the test body all share it.
- Every one of the 39 runtime tests starts exactly one daemon, and a daemon
  pays its cold start once, on its first browser command
  (`PLAYWRIGHT/lib/daemon.js:328-339`). So each test pays at most one cold
  start, and it can be measured: the daemon stamps
  `playwright_load_began_at_ms`, the launch stamps and `page_ready_at_ms`
  into `request-phases.json` (`PLAYWRIGHT/lib/request-phases.js`).
- The daemon already keeps the cold start out of its own first-command
  budget: the wall-clock backstop is armed only once the page is ready
  (`PLAYWRIGHT/lib/daemon.js:774-776`, `:305-324`, checked by
  `PLAYWRIGHT/test-run.js:184`). The supervisor's deadline does not follow
  that principle.
- The three CI failures were mid-lane, after a completed warm-up, with
  `server-stopped.json` `none`. The time went into the Chromium launch
  (about 26 s and still launching, twice) or load plus launch (about
  13.7 s). Release-guard had finished about 2.5 minutes before the
  26 s failure in job 162451738286; the `tasks`, `hooks`, `conformance` and
  `eval-fixtures` lanes were running alongside.
- The largest *completed* launch in the three logs is 11151 ms; PP-1080's
  six pre-warm-up jobs show launches of at most about 2.1 s, with the
  playwright-core load as the part that grew under contention. No completed
  launch between about 12 s and 26 s has been seen, so whether the 26 s
  launches were progressing or hung is not settled by the evidence.
- The most direct fix is to stop charging the cold start to the test's
  deadline, up to a stated cold-start bound, in the supervisor, and to add
  that bound to the `node --test` timeout in the declaration. The bound's
  size (at least 31749 ms by PP-1114's evidence rule) is the main trade-off.

## Detailed Findings

### The declaration and the deadline

- `DIAGNOSIS_ALLOWANCE_MS = 1000` (`PLAYWRIGHT/daemon-test-declaration.js:6`).
  `daemonTestsAgainst(config, {test})` returns `daemonTest(name, {timeout,
  ...options}, exercise)`, refusing a timeout that is not finite or not
  above 1000 ms (`:9-14`), and registers `test(name, {timeout, ...options},
  t => superviseDaemons({...config, deadlineMs: timeout - 1000, signal:
  t.signal, onColdStart: cs => t.diagnostic(describeColdStart(cs))},
  exercise))` (`:15-25`). The `test` function can be injected, which
  `lib/daemon-test-declaration.test.js` uses.
- `DaemonSupervision.run` arms the deadline with `#after(deadlineMs, () =>
  this.#deadlinePassed())` before the body runs (`supervised-daemon.js:268-270`).
  `#after` / `#every` keep timers in `#timers`; `#settle` (306-315) clears
  them. Nothing re-arms the deadline.
- `#deadlinePassed` (323-331) takes the most recent pending wait,
  diagnoses it, and rejects every pending wait with
  `DaemonDeadlinePassed(deadlineMs, diagnosis)`, whose message is "daemon
  deadline of Nms passed while waiting on <phase>" (40-49).
- `#withinDeadline` (333-341) registers a pending wait with no timeout of
  its own. `#diagnose` (343-354) reads `request-phases.json` and calls
  `phaseAwaited` (`PLAYWRIGHT/request-phase-diagnosis.js:17-26`):
  `playwright_load_began_at_ms` present and `page_ready_at_ms` absent means
  `cold-start`; `describeColdStartInProgress` (50-58) names the sub-stage
  with "Nms ago". `coldStartOf` (28-44) computes `totalMs`, `loadMs`,
  `launchMs`, `pageSetupMs` when all four stamps exist.
- `#send` (426-439) reports the cold start through `onColdStart` only after
  the command has answered; the supervisor reads `request-phases.json` at no
  other time except on a failure.
- Start-up has its own budget (`startUpMs`: 10000 in `daemon-runtime.test.js`,
  6000 in `test-run.js`, default 10000), separate from the deadline but
  inside it (`supervised-daemon.js:389-424`).

### The daemon's cold start

- `ensurePage` (`PLAYWRIGHT/lib/daemon.js:328-339`) acquires only when there
  is no page, so only a daemon's first browser command pays the cold start.
- `acquireBrowserWithin(budgetMs, phases)` (341-437): stamps
  `playwrightLoadBegan`, imports playwright-core, stamps
  `browserLaunchBegan`, calls `chromium.launch({... timeout:
  budgetRemaining() + 1000})`, stamps `browserLaunched`, flushes the compile
  cache, creates the context and page, stamps `pageReady`. The whole is
  raced against an acquisition budget,
  `ACCELERATOR_PLAYWRIGHT_BROWSER_ACQUISITION_MS`, default 180000, ceiling
  1800000 (41, 157-165); on expiry the command answers the retryable
  `browser-acquisition-timeout` with `details.stage`.
- The runtime suites do not set the acquisition budget, so a hung real
  launch is bounded only by the test's deadline (or 180 s).

### The lane

- `tasks/test/integration.py` `design_automation` (441-501): resolves the
  runtime trees, sets `NODE_COMPILE_CACHE`, guards each suite with
  `refuse_unguarded_suite`, warms up once (`_warm_up_the_browser`, 416-437,
  cut off at 150 s), then runs `node --test --test-reporter=tap
  [--test-name-pattern] PLAYWRIGHT/test-run.js PLAYWRIGHT/daemon-runtime.test.js`.
  No `--test-concurrency` is passed, so the two files run in parallel child
  processes and the tests within each file run one after another.
- It fails on any failure or skip, on a filter that ran nothing, and on
  fewer than `_EXPECTED_DESIGN_AUTOMATION_RUNTIME_CASES = 38` passes (327).
- The guard (`tasks/test/design_automation.py:27-114`) recognises `test`,
  `it` and `daemonTest` bodies and refuses bare returns; it does not check
  that the runtime files use `daemonTest` only. All 39 tests do today.

### The runtime tests

- `test-run.js` (17 tests, `startUpMs: 6000`): browser tests have timeouts
  of 10000 (line 118, "screenshot: unset output root", a 9000 ms deadline),
  15000 (246, the failing `wait_for` test), 20000 (127, 137, 147) and 30000.
- `daemon-runtime.test.js` (22 tests, `startUpMs: 10000`): 30000 for every
  browser test except one at 40000 (228); `ping` at 20000.
- The shortest browser deadline, 9000 ms, would fail on any cold start
  above roughly 8 s; such cold starts appear in the logs (7885 ms,
  12458 ms).

### The unit tests and fakes

- The fake browser
  (`PLAYWRIGHT/lib/__fixtures__/playwright-that-evaluates-in-node/node_modules/playwright-core/index.mjs`)
  takes `FAKE_PLAYWRIGHT_IMPORT_MS` (load delay), `FAKE_PLAYWRIGHT_LAUNCH_MS`
  (launch delay), `FAKE_PLAYWRIGHT_SLOW_LAUNCHES`,
  `FAKE_PLAYWRIGHT_FIRST_LAUNCH_MS` with `FAKE_PLAYWRIGHT_MARKER_DIR`
  (once across processes), `FAKE_PLAYWRIGHT_WEDGED_CONTEXTS` (page setup
  never finishes) and others. `__fixtures__/test-timing.js` gives
  `TIMER_GRANULARITY_MS = 50` and `CONTENTION_ALLOWANCE_MS = 5000`.
- `lib/supervised-daemon.test.js` calls `superviseDaemons` directly with
  `DEADLINE_MS = 6000`; its cold-start cases (147, 165, 183) delay the
  launch, the load and the page setup past the deadline and assert the
  failure arrives within [bound - 50, bound + 5000]
  (`assertArrivedAtItsBound`, 59-64).
- `lib/daemon-test-declaration.test.js` runs
  `__fixtures__/daemon-test-declaration/suite.js` under `node --test` and
  reads its TAP; a new fixture case there can exercise the declaration end
  to end, which is where a red test for this item belongs.
- `lib/browser-warm-up.test.js` asserts that without a warm-up a following
  test fails in `cold-start` at a 7000 ms deadline (76). It calls
  `superviseDaemons` directly, not `daemonTest`, so a change confined to
  the declaration's options leaves it as it is.
- The unit lane (`tasks/test/unit.py:124-177`) requires at least 17 suite
  files and 231 passing cases; each phase that adds unit cases raises the
  floor to the new total, as PP-1080's plan did.

### The three failures, read from the logs

| Job | Test | Cold start at failure | Lanes alongside |
|---|---|---|---|
| 162440347855 | `wait_for` (test-run.js, 14000 ms deadline) | launched 302 ms before the deadline, page not set up; about 13.7 s in start-up, load and launch | `tasks`, `conformance`, others; a launch of 11151 ms (cold start 12458 ms) in `daemon-runtime.test.js` at about the same time |
| 162451738286 | cross-origin navigate (daemon-runtime.test.js, 29000 ms) | began launching 25999 ms before, not finished | `tasks`, `hooks`, `conformance`, `eval-fixtures`; release-guard finished at 11:23:38, the failure was at 11:26:06 |
| 162506408743 | the same | began launching 26749 ms before, not finished | the same lanes |

Warm-ups in those jobs completed in 2858 to 3817 ms. Runner image:
`macos-26-arm64` (20261215.0569).

## Code References

- `PLAYWRIGHT/daemon-test-declaration.js:6-25` - deadline = timeout - 1000
- `PLAYWRIGHT/supervised-daemon.js:268-270` - the one deadline timer
- `PLAYWRIGHT/supervised-daemon.js:323-354` - deadline firing and diagnosis
- `PLAYWRIGHT/supervised-daemon.js:426-439` - send, cold-start report
- `PLAYWRIGHT/request-phase-diagnosis.js:17-58` - phase and cold-start maths
- `PLAYWRIGHT/lib/request-phases.js` - the daemon's phase stamps
- `PLAYWRIGHT/lib/daemon.js:328-437` - browser acquisition and its budget
- `PLAYWRIGHT/lib/daemon.js:774-776` - wall clock armed after page ready
- `tasks/test/integration.py:327, 407-501` - the lane, warm-up, floor
- `tasks/test/design_automation.py:27-114` - the declaration guard
- `PLAYWRIGHT/lib/__fixtures__/daemon-test-declaration/suite.js` - fixture suite
- `tasks/README.md:2932-2989` - the lane's documented budgets

## Architecture Insights

Options for keeping a slow, progressing cold start from failing a test:

1. **Do not charge the cold start to the test's deadline, up to a bound.**
   The supervisor learns how long the cold start took (or has taken) from
   `request-phases.json` and pushes its deadline back by that much, up to a
   cold-start bound; a cold start still going at the bound fails at once,
   naming `cold-start`. The declaration adds the bound to the
   `node --test` timeout, so the test keeps its 1 s diagnosis allowance.
   Mirrors the daemon's own rule for its first command. Covers every
   `daemonTest` at once (one test pays at most one cold start), changes no
   test's timeout literal, and leaves `superviseDaemons`' existing callers
   (the warm-up, its tests) as they are if the bound is an option the
   declaration passes. Cost: a never-finishing cold start is detected at
   the bound instead of at the test's deadline.
2. **Raise every browser test's timeout** by the bound. Same detection cost,
   39 literals to keep in step, nothing structural to stop a new test
   forgetting.
3. **Run the two runtime files one after the other** (`--test-concurrency=1`).
   Halves overlapping cold starts within the lane, but the contention seen
   came largely from other lanes, and the lane gets longer. Does not by
   itself bound anything.
4. **Retry a stalled launch.** Set a per-test acquisition budget below the
   deadline and retry the command once on `browser-acquisition-timeout`.
   Handles a hang as well as a slow launch, but it retries inside the
   tests, which can hide a launch defect the product would also suffer.
5. **Share a warm browser across tests.** Removes most cold starts but
   breaks per-test isolation (fresh daemon and browser per test), which the
   tests rely on; PP-1114 says such a choice re-scopes the item.

Option 1 is the smallest change that satisfies PP-1114's requirements.

## Historical Context

- `meta/work/PP-1080-stop-the-design-automation-daemon-tests-timing-out-on-macos.md`
  and `meta/plans/2026-12-27-draft-adaz61-design-automation-daemon-macos-timeouts.md`:
  added the request phases, the supervisor, the acquisition budget and the
  warm-up. Its Progress records that, before the warm-up, the playwright-core
  load was the part of a cold start that grew under contention (up to
  9450 ms) and launches stayed at about 2 s or less; its Phase 5 post-merge
  check classifies `cold-start` failures as first or mid-lane, and these are
  mid-lane.
- PP-1080's Accepted Residuals: an abandoned browser whose `close()` never
  settles is not bounded.

## Related Research

- `meta/research/codebase/2026-12-27-draft-adaz61-design-automation-daemon-macos-timeouts.md`

## Open Questions

- Were the two 26 s launches progressing or hung? The logs cannot tell. The
  daemon's stderr is printed on failure but carries no Chromium launch log;
  Playwright can log the browser's launch (its `logger` option or
  `DEBUG=pw:browser`), which would show it. Not required by PP-1114.
- How large should the cold-start bound be? PP-1114's evidence rule makes it
  at least 31749 ms, counting the two incomplete launches as floors; the
  largest completed cold start seen is 12458 ms.
