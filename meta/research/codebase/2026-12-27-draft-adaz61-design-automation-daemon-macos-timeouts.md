---
type: "codebase-research"
id: "2026-12-27-draft-adaz61-design-automation-daemon-macos-timeouts"
title: "Why two design-automation daemon tests time out at 30 s on macOS CI"
date: "2026-12-27T05:12:18+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "draft-adaz61"
parent: "work-item:draft-adaz61"
relates_to: ["codebase-research:2026-12-26-draft-p8yba0-design-automation-daemon-idle-timer"]
topic: "Why two design-automation daemon tests time out at 30 s on macOS CI"
tags: ["research", "codebase", "design-automation", "playwright", "daemon", "macos", "ci", "flakes"]
revision: "7a08285c8bb0784757720ec8585bf4a85e2b8414"
repository: "accelerator"
last_updated: "2026-12-27T05:12:18+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Why two design-automation daemon tests time out at 30 s on macOS CI

**Date**: 2026-12-27 05:12 UTC
**Author**: Toby Clemson
**Git Commit**: 7a08285c (working copy; code as at `main@origin`
`ae073ea03705e2ae9acaa862265091430458df94`, the merge of PR #348)
**Branch**: none (jj workspace `daemon-timeout` on `main@origin`)
**Repository**: accelerator

## Research Question

Find the root cause of the two 30 s test timeouts on macOS CI in run
52048879165 (repetition 11 of the baseline arm of `e1-release-guard-macos-6`,
a 3-CPU `macos-latest` runner):

- "links names the current page and resolves same-origin paths"
  (`daemon-runtime.test.js:149`)
- "navigate then snapshot returns the page as an ARIA snapshot"
  (`test-run.js:158`)

PP-1074 (`draft-p8yba0`, PR #345) had already fixed the daemon's idle timer.
Also check whether the deferred "concurrent cold starts launch two browsers"
bug is involved, and whether the failure is caused by load.

## Summary

- **Where the time went: a browser phase, not start-up and not the reply.**
  Both tests wait for `server-info.json` with their own short deadline (10 s
  and 6 s). If start-up had hung, the test would have failed with that
  deadline's error, not timed out. So the 30 s went on the first browser
  command (Chromium launch plus page setup, then `navigate`) or on the
  command after it. The log cannot separate the cold start from the command.
  It also holds no daemon output and no `server-stopped.json`.
- **The two timeouts are one event.** `node --test` runs the two files at the
  same time, because on 3 CPUs its default concurrency is 2. Each failed test
  is its file's *first browser-launching test*. Their 30 s windows overlap
  almost exactly (03:17:26 to 03:17:56 and about 03:17:27 to 03:17:57), so
  two Chromium cold starts ran side by side, in separate daemons.
- **The slowdown was confined to Chromium, and it faded over two minutes.**
  The 16 passing runs of the same experiment form the baseline. Against their
  medians, the failed run's browser tests were 6.6x and 7.4x slower for the
  first test in each file (timed out). The second tests ran 5.9x and 5.4x
  slower and *passed* in 17.1 s and 16.6 s. The third ran 3.0x and 2.9x
  slower. By about 03:19:35 the factor was back to about 1.0x. Start-up-only
  tests (`ping`, 0.8 s) were normal. So were the other lanes running in the
  same window: `tasks` at about 8 to 10 s per test, and `conformance` at a
  normal or better rate. The scheduling was also the same as in passing
  runs, with design-automation starting after `evals` and the visualiser
  compiling alongside. So the runner was not short of CPU overall. Something
  made *Chromium launches* slow, worst at the first launch on that runner,
  and the cost decayed.
- **Most likely root cause (medium confidence).** The cost of the first
  launches of the vendored `chrome-headless-shell` on a fresh macOS runner,
  while the runner is under heavy I/O and memory pressure. The binary is a
  single 160 MB ad-hoc-signed Mach-O, freshly restored from the
  `actions/cache` tarball, so its pages are cold and macOS checks every page's
  code-signature hash as it is faulted in. The pressure comes from
  release-guard's `cargo build --release` and the visualiser compile. Two of
  these launches ran at once, one per test file. In passing runs this
  first-launch penalty shows as the first browser test taking 4.6 s instead
  of 2.9 s (maximum 8.7 s). Its tail is heavy: before PP-1074 the same first
  tests ran 10.6 to 16.8 s. This time it went past 30 s. Nothing in the
  daemon bounds it below the test's budget. `chromium.launch` has no explicit
  timeout, so Playwright's 180 s default applies, and the wall-clock backstop
  is armed only *after* the launch.
- **The deferred dual-Chromium launch bug is not the cause (high
  confidence).** It needs two browser commands overlapping on *one* daemon.
  Both tests send their commands one after another and await each reply, and
  the test client never retries. The "two Chromiums" here are two daemons in
  two test files, which is by design. The bug is still real, and it is worth
  fixing in its own right.
- **Contributing defect in the tests (high confidence).** When `node --test`
  times a test out, it does not stop the test body. Each test's `finally`
  (`child.kill('SIGTERM')`) runs only once the awaited `send` settles. So a
  timed-out test leaves its daemon and its Chromium running alongside the
  tests that follow. This may add to the slowdown of the next tests, and it
  hides whatever the daemon later recorded.

## Detailed Findings

### The failed run against its 16 passing siblings

All 22 runs of `e1-release-guard-macos-6` ran the same code: `main` at the
merge of PR #345. The 16 passing runs that kept logs are 52029466788,
52029466891, 52031118281, 52032946807, 52032947494, 52034956496, 52034956585,
52036464617, 52036466584, 52038980003, 52038980149, 52041477598, 52045077787,
52045077862, 52047322089 and 52047322399. The design-automation lane's TAP was
parsed for each.

| Test (file order) | Failed run | Passing median | Passing max | Factor |
|---|---|---|---|---|
| `ping` (no browser), daemon-runtime #1 | 0.8 s | 0.6 s | 0.9 s | 1.3x |
| **links names the current page…**, daemon-runtime #2 (1st launch) | **30.0 s (timeout)** | 4.6 s | 8.7 s | ≥6.6x |
| links normalises anchor text…, #3 | 17.1 s | 2.9 s | 4.6 s | 5.9x |
| every anchor on an opaque-origin page…, #4 | 8.8 s | 3.0 s | 4.2 s | 3.0x |
| links reports each anchor scheme, #5 | 6.9 s | 2.6 s | 4.4 s | 2.7x |
| … #6 to #15 (03:18:34 to 03:19:31) | 4.7 to 9.1 s | 2.6 to 3.7 s | | 1.3 to 3.5x |
| … #16 to #22 (03:19:35 to 03:20:03) | 3.7 to 5.3 s | 5.0 to 7.0 s | | 0.6 to 1.0x |
| `ping` ×2, test-run #1 and #2 | 0.9 s, 0.8 s | 0.6 s, 0.6 s | | 1.3x |
| **navigate then snapshot…**, test-run #3 (1st launch) | **30.0 s (timeout)** | 4.1 s | 7.9 s | ≥7.4x |
| snapshot answers promptly…, test-run #4 | 16.6 s | 3.0 s | 4.7 s | 5.4x |
| screenshot writes a non-empty PNG…, test-run #5 | 10.1 s | 3.5 s | 4.9 s | 2.9x |

What the table shows:

- **Every run pays a penalty on its first browser launch.** In each passing
  run, the first browser test of each file is the slowest browser test of the
  file's first five: 3.1 to 8.7 s for daemon-runtime #2 and 2.8 to 7.9 s for
  test-run #3, against about 2 to 3 s for the next ones. So a first-launch
  penalty is paid on every fresh runner.
- **The slowdown hit both files at the same moment** and decayed at the same
  rate, which points to one cause outside each test. The `snapshot` itself in
  test-run #4 still met its own `< 5000 ms` assertion. So most of that test's
  16.6 s went on the cold start and `navigate`, not on the command under
  test.
- **The lane's overall timeline was the same as in passing runs.** Its
  start-to-first-test time was normal, and `build:cli:dev` took 225 s, within
  the range of the other runs (145 to 247 s). The runner was not in a slow
  speed class overall.

### Concurrency: two first launches always coincide

- The lane command is `node --test --test-reporter=tap <test-run.js>
  <daemon-runtime.test.js>`. It passes no `--test-concurrency` and no
  `--test-timeout` ([`tasks/test/integration.py:439-447`](https://github.com/atomicinnovation/accelerator/blob/ae073ea03705e2ae9acaa862265091430458df94/tasks/test/integration.py#L439-L447)).
- Node is pinned at 22.23.4 (`mise.toml:11`). Its default is
  process-per-file with concurrency `os.availableParallelism() - 1`, which is
  2 on a 3-CPU runner. The two files run as two processes at once. The TAP
  output shows this: test-run.js's results are all flushed at 03:20:03, after
  daemon-runtime's, and the lane took 158.8 s, less than the two files'
  summed test times.
- Each test forks its own daemon
  ([`daemon-runtime.test.js:36-49`](https://github.com/atomicinnovation/accelerator/blob/ae073ea03705e2ae9acaa862265091430458df94/skills/design/inventory-design/scripts/playwright/daemon-runtime.test.js#L36-L49),
  [`test-run.js:77-93`](https://github.com/atomicinnovation/accelerator/blob/ae073ea03705e2ae9acaa862265091430458df94/skills/design/inventory-design/scripts/playwright/test-run.js#L77-L93)),
  and so launches its own Chromium. Each file opens with fast `ping` tests,
  so the first launches of the two files always start within about a second
  of each other.
- The integration roll-up `test:integration` runs up to 8 lanes at once,
  because mise's default `jobs` is 8 and the repo sets no `jobs` value
  (`mise.toml:626-643`, `.github/workflows/main.yml:210`). They include
  `test:integration:release-guard`, whose pytest runs `cargo build --release`
  (`tests/integration/release_guard/test_release_guard.py:32`, `:54-56`).

### The phases each test passes through

`withDaemon` / `spawnDaemon` → `waitForInfo` → `send(navigate)` →
`send(links | snapshot)` → `finally child.kill`.

- **Start-up.** `waitForInfo` polls for `server-info.json` with a deadline of
  10 s in daemon-runtime
  ([`daemon-runtime.test.js:82-90`](https://github.com/atomicinnovation/accelerator/blob/ae073ea03705e2ae9acaa862265091430458df94/skills/design/inventory-design/scripts/playwright/daemon-runtime.test.js#L82-L90))
  and 6 s in test-run
  ([`test-run.js:36-49`](https://github.com/atomicinnovation/accelerator/blob/ae073ea03705e2ae9acaa862265091430458df94/skills/design/inventory-design/scripts/playwright/test-run.js#L36-L49)).
  Missing it throws, which would be a `testCodeFailure` with that message.
  Both failures were `testTimeoutFailure`, so start-up completed. Start-up
  does not launch a browser: `ping` reaches its reply without `ensurePage`.
- **Cold start.** The first browser command calls `ensurePage`
  ([`daemon.js:379`](https://github.com/atomicinnovation/accelerator/blob/ae073ea03705e2ae9acaa862265091430458df94/skills/design/inventory-design/scripts/playwright/lib/daemon.js#L379)),
  which runs `chromium.launch({ headless: true, executablePath, args:
  ['--disable-site-isolation-trials'] })`
  ([`daemon.js:274-278`](https://github.com/atomicinnovation/accelerator/blob/ae073ea03705e2ae9acaa862265091430458df94/skills/design/inventory-design/scripts/playwright/lib/daemon.js#L274-L278)).
  It passes no `timeout`, so Playwright's default launch timeout of 180 s
  applies. `DEFAULT_PLAYWRIGHT_LAUNCH_TIMEOUT = 3 * 60 * 1e3` in
  playwright-core; this was checked in 1.55.1, and the pin is 1.64.1.
- **Command.** After launch, `onBrowserLaunched` arms the wall-clock backstop
  ([`daemon.js:634-636`](https://github.com/atomicinnovation/accelerator/blob/ae073ea03705e2ae9acaa862265091430458df94/skills/design/inventory-design/scripts/playwright/lib/daemon.js#L634-L636)).
  The backstop is 300 s plus a 2 s grace by default (`daemon.js:27-35`), and
  neither test overrides it. Then come `newContext`, `newPage` and
  `interceptRequests` (`daemon.js:281-293`), and then `page.goto(…,
  { timeout: WALL_CLOCK_MS })` (`daemon.js:388`). Nothing in the daemon
  bounds any phase below about 180 to 300 s, so a slow cold start or command
  simply runs into the test's 30 s.
- **Reply.** `send` sets no deadline
  ([`daemon-runtime.test.js:52-80`](https://github.com/atomicinnovation/accelerator/blob/ae073ea03705e2ae9acaa862265091430458df94/skills/design/inventory-design/scripts/playwright/daemon-runtime.test.js#L52-L80),
  [`test-run.js:51-71`](https://github.com/atomicinnovation/accelerator/blob/ae073ea03705e2ae9acaa862265091430458df94/skills/design/inventory-design/scripts/playwright/test-run.js#L51-L71)).
  The daemon answers over loopback HTTP, and nothing points to a lost reply.
  A lost reply would also not explain the slowness of the passing tests that
  followed.
- **Idle timer (PP-1074).** It is not involved. It is disarmed while a
  request is in flight (`daemon.js:193-213`), and a stop would have shown up
  as `socket hang up`, `daemon-stopping` or an empty error result, not as a
  timeout.

### Why the slowness looks specific to Chromium on macOS

- The local `chrome-headless-shell` (Chrome for Testing, mac-arm64) is a
  single Mach-O of about 160 MB in a tree of about 190 MB. It is
  `Signature=adhoc`, `flags=0x20002(adhoc,linker-signed)`, and has about
  38,600 code-signature page hashes. CI restores it from `actions/cache`
  (`main.yml:193-197`) and extracts it through `accelerator cache ensure`.
  Neither step involves quarantine or `codesign`: the agent's grep found none
  in `cli/`. So on a fresh runner every page of it is cold. On first launch
  the kernel pages it in from disk and checks each page's hash, and
  Chromium's helper processes exec the same binary again.
- In the failing window, lanes that do not depend on this ran at their normal
  rate. That argues against plain CPU starvation, and for a cost that falls
  on a large binary run for the first time: page-in under I/O or memory
  pressure from the concurrent release builds, or, untested, a
  first-execution scan by macOS (XProtect/syspolicyd).
- The fading over about two minutes fits a page cache that slowly warms. It
  also fits contention from the release builds easing. The log cannot tell
  these apart: cargo output is hidden, and the log has no memory or I/O
  telemetry.
- History points the same way. Before PP-1074, the "navigate then snapshot"
  failures ran 10.6 s, 16.8 s and 14.0 s against a 10 s idle budget (runs
  51201569990, 51609594601, 51867993066). So this first-launch test
  regularly runs past 10 s on macOS, and its tail is heavy. One pre-#345
  failure (51947104194) was mid-file, test #20 at 23.8 s, so slow launches
  are not confined to the first test.

### The deferred dual-Chromium launch bug

- What it is (`meta/work/PP-1074-…-dropping.md`, Follow-ups):
  two browser commands that reach `ensurePage` before the first launch
  finishes each launch Chromium. The second overwrites `browser`, and the
  first browser is never closed. The per-request allowances, auth-header
  state and wall-clock slot share the same single-flight assumption (PR #345
  review, major finding).
- Why it cannot be reached here: both tests await `navigate`'s reply before
  sending the next command, and neither `send` retries. The production
  client (`lib/client.js`) does not retry either. So one daemon never sees
  two overlapping cold-start commands.
- The two Chromiums that *did* launch together belong to two daemons, one
  per test file. They compete for the same disk and memory, which
  makes the first-launch penalty worse, but that comes from `node --test`
  concurrency, not from the daemon bug.

### A timed-out test leaks its daemon

- `node --test` aborts `t.signal` when a test times out, but it does not stop
  the body. This was checked on Node 22.23.4: the abort fired with reason
  code 20, and the body's `finally` did not run while its awaited promise
  was pending.
- Both tests kill the daemon only in a `finally` after their awaits
  ([`daemon-runtime.test.js:95-111`](https://github.com/atomicinnovation/accelerator/blob/ae073ea03705e2ae9acaa862265091430458df94/skills/design/inventory-design/scripts/playwright/daemon-runtime.test.js#L95-L111),
  [`test-run.js:158-176`](https://github.com/atomicinnovation/accelerator/blob/ae073ea03705e2ae9acaa862265091430458df94/skills/design/inventory-design/scripts/playwright/test-run.js#L158-L176)).
  None of the test helpers read `t.signal`.
- So the daemon and the Chromium of a timed-out test keep running while the
  next tests run. They are possibly still launching, which competes with
  the next cold starts. Whatever they record afterwards is lost: daemon-runtime
  buffers daemon stderr and never prints it, and the log holds no
  `[daemon]` lines from test-run.js.

## Code References

- `skills/design/inventory-design/scripts/playwright/lib/daemon.js:274-278`:
  `chromium.launch`, with no `timeout` (Playwright's default is 180 s).
- `skills/design/inventory-design/scripts/playwright/lib/daemon.js:258-301`:
  `ensurePage`, which acquires the browser without single-flight (the
  dual-launch bug).
- `skills/design/inventory-design/scripts/playwright/lib/daemon.js:379`:
  every non-`ping` command acquires the browser, unknown commands included.
- `skills/design/inventory-design/scripts/playwright/lib/daemon.js:622-650`:
  the wall-clock backstop is armed only after launch.
- `skills/design/inventory-design/scripts/playwright/lib/daemon.js:26-35`:
  idle 600 s, wall clock 300 s plus 2 s grace.
- `skills/design/inventory-design/scripts/playwright/daemon-runtime.test.js:36-49`:
  `forkDaemon`, with idle at 20 s.
- `skills/design/inventory-design/scripts/playwright/daemon-runtime.test.js:52-90`:
  `send`, which has no deadline, and `waitForInfo`, which waits 10 s.
- `skills/design/inventory-design/scripts/playwright/daemon-runtime.test.js:95-111`:
  `withDaemon`; the daemon is killed only in `finally`, and its stderr is
  buffered.
- `skills/design/inventory-design/scripts/playwright/daemon-runtime.test.js:149-159`:
  the first failing test.
- `skills/design/inventory-design/scripts/playwright/test-run.js:36-93`:
  `waitForInfo`, which waits 6 s, `send`, which has no deadline, and
  `spawnDaemon`, with idle at 10 s.
- `skills/design/inventory-design/scripts/playwright/test-run.js:158-176`:
  the second failing test.
- `tasks/test/integration.py:302-473`: the lane, using `node --test`
  defaults (concurrency 2 on 3 CPUs, no `--test-timeout`).
- `mise.toml:373-379`, `mise.toml:626-643`: the lane and the parallel
  integration roll-up.
- `.github/workflows/main.yml:193-197`, `:205-210`: the browser tree cache
  and `mise run test:integration`.

## Architecture Insights

- The daemon's budgets protect *production* lifetimes (minutes). The tests
  impose a much tighter budget (30 s) from outside, and no phase inside the
  daemon is bounded or recorded at a granularity a test can report. This is
  why the timeout carries no information, and why Requirement 1 needs
  phase timestamps inside the daemon (launch began, launch done, page ready,
  response sent), not just test-side deadlines.
- Each test pays a fresh daemon and a fresh Chromium cold start, which is about 30
  launches per lane, in two concurrent streams. The first launch on a runner
  is structurally the most expensive, and the lane always pays it twice at
  once, inside per-test budgets.
- The daemon's single-flight invariant holds only by protocol convention,
  not by any mechanism in the code (dual launch, shared allowances, the
  wall-clock slot). These tests do not reach it, but production's parallel
  browser-analyser agents can.

## Historical Context

- `meta/work/PP-1074-stop-the-design-automation-daemon-runtime-tests-dropping.md`:
  the pre-fix failures and durations, the Follow-ups (dual launch, unknown
  command acquiring the browser, an idle-lifetime object with an injected
  clock).
- `meta/research/codebase/2026-12-26-draft-p8yba0-design-automation-daemon-idle-timer.md`:
  the daemon's request lifecycle and timers before the fix.
- `meta/plans/2026-12-26-draft-p8yba0-design-automation-daemon-idle-timer.md`:
  "What We're NOT Doing" explicitly left browser acquisition to Playwright's
  own launch timeout.
- `meta/reviews/prs/345-review-1.md`: flagged that `newContext`/`newPage`/
  `interceptRequests` have no bound, and that the launch timeout (180 s) and
  `server.requestTimeout` (300 s) are inherited defaults. It suggested a
  deadline on all of `ensurePage`, or a client request timeout.
- `meta/work/PP-1043-run-the-release-guard-timing-experiment-e1.md`
  (Findings, `e1-release-guard-macos-6`) and
  `meta/measurements/PP-1014-experiment-ledger.md`: the experiment that
  produced the run.

## Related Research

- `meta/research/codebase/2026-12-26-draft-p8yba0-design-automation-daemon-idle-timer.md`

## Candidate Fixes

These are for planning to weigh. None has been tried here.

1. **Diagnostics first (Requirement 1).**
   - Have the daemon record timestamps for each phase: launch started, launch
     done, page ready, command started, response sent. It writes them to a
     phase file in the state directory, or to stderr.
   - Give the test helpers a deadline below the `node --test` timeout, taken
     from `t.signal` or a timer. On expiry the helper fails naming the phase
     from that record, prints `server-stopped.json` if the daemon has
     stopped, and prints the daemon's stderr.
   - Kill the daemon when `t.signal` aborts, so a timed-out test no longer
     leaks a daemon and a Chromium into the tests that follow.
2. **Take the first-launch cost out of the per-test budgets.** Warm the
   browser once per lane before the timed tests, and log how long it took.
   This could be a launch to `about:blank` and close, in the invoke task or
   in a `before` hook in each file. This attacks the cost the data points
   to, and it records that cost as evidence on every run.
3. **Stop the two files from paying their first launch at the same moment.**
   Either set `--test-concurrency=1` for this lane, at the price of about 60
   to 100 s of lane time on macOS, or stagger the files with a warm-up as in
   fix 2. This lies inside the lane's own task, not in lane scheduling.
4. **Bound browser acquisition explicitly.** Give `chromium.launch` a
   `timeout`, and race all of `ensurePage` against a deadline that discards
   the browser. Then a slow cold start returns a typed, named error rather
   than an anonymous test timeout. The bound's value has to meet the item's
   evidence rule. The heavy tail (10 to 17 s before, and more than 30 s here)
   means no budget can yet be justified as "progressing with 5 s to spare".
5. **Fewer cold starts per lane.** Share one daemon across the tests in a
   file that do not need a fresh one. This is a larger change to test
   isolation.
6. **Unrelated hygiene, still open from PR #345.** Serialise browser
   acquisition, or dispatch (the dual-launch bug), and refuse unknown
   commands before `ensurePage`. Neither would have prevented this failure.

## Open Questions

- What split of the 30 s went to the cold start and what to `navigate`? Only
  fix 1's phase record, or a reproduction, can answer this.
- Is the cost on first launch page-in under memory or I/O pressure, or a
  macOS first-execution scan? A probe on a macOS runner could tell them
  apart: time `chrome-headless-shell --version` twice, cold and then warm,
  with and without a concurrent release build, and collect `vm_stat`/
  `memory_pressure` alongside.
- Did the leaked daemons from the two timed-out tests stay alive, and did
  they add to the slowdown of the tests that followed? Run 52048879165 cannot
  tell: it uploaded no artefacts and printed no daemon stderr.
- How often does it happen? The rate seen is at most 1 in 17 post-#345 macOS
  integration jobs. The passing runs' maximum first-launch test time was
  8.7 s, so the tail beyond 30 s is rare but real.
