---
type: "codebase-research"
id: "2026-12-29-PP-1107-design-automation-unit-suite-real-waits"
title: "Where the design-automation unit suites spend real time, and what can honestly be cut"
date: "2026-12-29T17:52:41+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1107"
parent: "work-item:PP-1107"
topic: "Where the design-automation unit suites spend real time, and what can honestly be cut"
tags: ["research", "codebase", "design-automation", "node-test", "test-timing", "build-system"]
revision: "a9d62e7abd68f244ae513bfc5048ab0d73f14a5d"
repository: "accelerator"
last_updated: "2026-12-29T17:52:41+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Where the design-automation unit suites spend real time, and what can honestly be cut

**Date**: 2026-12-29T17:52:41+00:00
**Author**: Toby Clemson
**Git Commit**: a9d62e7abd68 (on `main@origin` c5a37b17, PR #366)
**Branch**: local jj change on `main@origin`, not pushed
**Repository**: accelerator

## Research Question

For PP-1107: where do the five slow suites of `test:unit:design-automation`
spend real time; which of their slow cases are real-timing, margin-bound or
controllable (the work item's Terms); how can `--test-concurrency` and
describe-level concurrency be raised; and how do the lane task and its tests
build the `node --test` command line?

## Summary

- **Concurrency is the biggest lever and is safe as far as state goes.**
  Locally (16 cores), the lane takes 37.3 s at `--test-concurrency=3` (what
  a 4-CPU Ubuntu runner gets by default) and 20.2 s at 17; at the default
  (15) it takes 20.0 s. 37.3 s is close to CI's 41.52 s fast-class median.
  The lane's wall time at full concurrency is its slowest suite run alone.
  No suite shares a port, fixed path, pid log or mutated environment with
  another.
- **Five suites hold the time** (run alone, local): `daemon-lifetime` 20.1 s,
  `browser-warm-up` 19.3 s, `supervised-daemon` 17.9 s, `daemon` 9.9 s,
  `daemon-test-declaration` 8.7 s. 48 cases take at least 1000 ms
  (`daemon-lifetime` 23, `supervised-daemon` 15, `browser-warm-up` 6,
  `daemon` 3, `daemon-test-declaration` 1).
- **Each slow file is the sum of its top-level `describe` blocks**, which
  run one after another although their cases run together inside each.
  Wrapping a file's describes in one `{ concurrency: true }` describe
  brings the file down to its longest describe (probe: two 1 s describes,
  2.06 s → 1.05 s), and the lane's filtered-run check is unaffected (a file
  with no matching case is still reported as a point named after the file).
- **Floors after honest conversion.** With describe-level concurrency and
  the controllable conversions below, the slowest file becomes
  `browser-warm-up` at about 14.7 s, held by one real-timing case ("a warm-up
  pays the slow first launch itself…", 12 s of fake first launch the case
  asserts on). Every other slow file falls below that. The lane would then
  take about 15 s locally, from 37 s at CI's concurrency: a saving in the
  20–30 s range on CI.
- **Real time that cannot be cut without a production change**: the
  daemon's 3000 ms forced-exit fallback (`lib/daemon.js:226`) and its 2000 ms
  wall-clock grace (`lib/daemon.js:37`), both hard-coded. The supervisor's
  `SIGKILL_GRACE_MS = 5000` (`supervised-daemon.js:15`) is also hard-coded,
  but it lives in the test supervisor, so making it a per-supervision option
  with the same default would be a test-support change. It costs 5 s in
  three cases.
- **Two readings of "margin" decide about a dozen cases.**
  `supervised-daemon`'s `DEADLINE_MS = 6000` is a bare literal that in
  practice carries about one allowance of slack over start-up and cold start,
  and `daemon-lifetime`'s idle budgets (2000–4000 ms) are the only guard on
  the window from "daemon ready" to "first request accepted", but include no
  allowance. Read conservatively (both are margins), those cases are
  margin-bound and stay as they are; the floors above assume that reading.

## Detailed Findings

### The lane task and its command line

- `tasks/test/unit.py:131-177` (`design_automation`): globs
  `lib/*.test.js` (`:136`), refuses fewer than 17 suites (`:124`, `:137-143`),
  runs `refuse_unguarded_suite` on each (`:145-146`), then runs
  `command_line("node --test --test-reporter=tap", selection.node_test(),
  discovered)` (`:149-155`). The TAP counts must show no failure, no skip and
  at least 231 passes (`:128`, `:156-177`).
- `command_line` (`tasks/test/filters.py:146-147`) joins non-empty parts;
  `Selection.node_test()` (`tasks/shared/selection.py:36-37`) is empty or
  `--test-name-pattern '<expr>'`.
- The suite list is in scope before the command is built, so
  `--test-concurrency` can be the discovered count. The flag belongs with
  the runner options, before the filter and the suites.
- The integration lane builds its own command (`tasks/test/integration.py:467-475`)
  from two named suites; changing the unit lane leaves it alone.
- Tests that pin the command: `tests/unit/tasks/test_cargo_and_node_lanes.py`
  `test_a_design_automation_lane_runs_its_command_unchanged_unfiltered`
  (`:616-638`) and `test_a_design_automation_filter_comes_before_the_first_suite`
  (`:641-662`), both parametrised over the unit and integration lanes through
  `_DESIGN_AUTOMATION_LANES` (`:583-589`), each asserting the exact argv.
  A unit-only flag needs the expected argv to vary per lane (for example a
  per-lane runner-options entry in `_DESIGN_AUTOMATION_LANES`).
  `_UNIT_SUITES` (`:549-557`) repeats the lane's glob, so a test can expect
  `--test-concurrency=<len(_UNIT_SUITES)>`. `suite_run`
  (`tests/unit/tasks/design_automation_lane_runs.py:8-11`) matches any command
  starting `node --test` and is unaffected.
- No task passes `--test-concurrency`; the nearest precedent is
  `pytest -n auto` inline in `tasks/test/integration.py:116`. Tuning values
  are module-level `_UPPER_SNAKE` constants (`unit.py:124`, `:128`).
- CI: job `test-unit` in `.github/workflows/main.yml:20-111`, matrix
  `ubuntu-latest`/`macos-latest`, runs `mise run test:unit` (`:105`), whose
  roll-up (`mise.toml:369-371`) runs the seven unit lanes in parallel with
  mise's default job count.

### Concurrency measurements (local, 16-core Mac, `main` at #366)

| `--test-concurrency` | Lane wall | Result |
|---|---|---|
| default (15) | 20.0 s | 231 pass |
| 3 | 37.3 s | 231 pass |
| 17 | 20.2 s | 231 pass |

Node 22.23.4 runs each file in its own process; within a file a
`describe` runs its children one after another unless it is marked
`{ concurrency: true }`. Probe (`node --test` on a file with two 1 s
describes): 2.06 s plain, 1.05 s wrapped in one concurrent describe; a
filtered run that matches nothing still reports `ok - <file>` per file, so
`node_tests_run` (`tasks/test/filters.py:229-241`) still sees it.

### Shared state between suites and between describes

None that blocks concurrency. Each case makes its own `mkdtemp` directory;
daemons listen on port 0 (`lib/daemon.js:799`) with per-supervision state
directories; pid logs and marker directories are per case;
`killSurvivors` (`lib/__fixtures__/daemon-processes.js:12-16`) kills only the
case's own pids, and the supervisor's SIGKILL sweep only its own daemon's
descendants. `process.env` is copied, not mutated, except:

- `supervised-daemon.test.js:349-363` (case at `:347`) sets
  `ACCELERATOR_PLAYWRIGHT_STATE_DIR` to a decoy for the case's duration.
  Concurrently forked daemons inherit it but `--state-dir` overrides it
  (`run.js:20-22`), which is what the case pins.
- `supervised-daemon.test.js:318`, `:343` (case at `:315`) adds a
  process-wide `unhandledRejection` listener for about 6.6 s; any unhandled
  rejection in the same file during that window would fail it. Already true
  for its concurrent siblings today.
- `daemon.test.js:429-452` patches `console.error` in two synchronous
  tests; safe only while they stay synchronous.

### Classification of the 48 slow cases

Classes per PP-1107's Terms. "Strict" means DEADLINE_MS and the idle
budgets are read as margins (see Open Questions).

#### `browser-warm-up.test.js` (19.3 s; describes ≈ 14.7 + 3.0 + 0 + 2.5 s)

Constants (`:19-25`): `PER_PROCESS_LOAD_MS` 1000 (fake load),
`DAEMON_START_UP_MS` 1000 (estimate), `FOLLOWING_TEST_DEADLINE_MS` =
1000 + 1000 + 5000, `SLOW_FIRST_LAUNCH_MS` = that + 5000 = 12000,
`WARM_UP_DEADLINE_MS` = 1000 + 12000 + 5000, `CASE_TIMEOUT_MS` (timeout only).

| Case (line, ms) | Class | Cut |
|---|---|---|
| without a warm-up… fails the following test in its cold start (`:76`, 7007) | margin-bound | deadline = start-up 1000 + load + allowance; at most ≈0.8 s if the load shrinks |
| a warm-up pays the slow first launch itself… (`:86`, 14697) | real-timing: asserts `launchMs ≥ 12000` and the following launch `< 7000`, cold-start durations on the daemon's clock, the following test inside a deadline across the fork | none at this load; ≈12.2 s floor if `PER_PROCESS_LOAD_MS` falls to 200 |
| a warm-up does not spare the following test its own daemon's load (`:100`, 14702) | controllable: asserts load durations only; the slow first launch is incidental | run without the slow first launch → ≈2.6 s |
| the fake runner pays its slow first launch once… (`:113`, 13332) | margin-bound on its own: needs first launch ≥ 5000 + 50 to tell slow from contended fast | own constant ≈5050 → ≈5.4 s |
| a warm-up whose launch never returns rejects in its cold start… (`:156`, 3036) | real-timing: rejection at its 3000 ms deadline across the fork; 3000 is already below a full start-up guard | none |
| warms up against the runtime trees, prints its cold start… (`:237`, 2531) | controllable: `ENTRY_POINT_FIRST_LAUNCH_MS` 2000 incidental, used here only | 2000 → ≈200, ≈0.7 s |

The file's floor is the first describe, held at ≈14.7 s by `:86`.
Describe-level concurrency removes the other describes' 5.5 s.

#### `daemon-lifetime.test.js` (20.1 s; describes ≈ 9.8 + <1 + 5.9 + 4.9 s)

Every wait is in the forked daemon (`withDaemon`, `:144-215`), so only
injected env budgets and fake delays apply. Start-up is guarded by
`eventually(readServerInfo, CONTENTION_ALLOWANCE_MS)` (`:155-159`). The idle
budget starts at listen (`lib/daemon.js:802`), before `server-info.json` is
seen, so it is the only deadline over "ready → first request accepted"; none
includes the allowance. `WALL_CLOCK_GRACE_MS = 2000` (`lib/daemon.js:37`,
copied at `:31`) and the 3000 ms forced exit (`lib/daemon.js:226`) are fixed.

| # | Case (line, ms) | Class | Cut |
|---|---|---|---|
| 1 | a signal stop records the request it interrupted (`:225`, 3291) | controllable: the 3000 ms is the forced exit, paid because the in-flight keep-alive socket holds `server.close` open | send the request with `Connection: close`/`agent: false` → ≈0.3 s |
| 2 | a daemon that stops with no traffic records start-up… (`:251`, 2255) | margin-bound (strict): idle 2000 guards the test seeing start-up | none |
| 3 | an answered command is the daemon's last activity (`:269`, 3310) | controllable: `evaluation(3000)` only has to be ≫ 50 ms | 3000 → ≈300–500 |
| 4 | an invalid request still lets the daemon go idle (`:288`, 2262) | margin-bound (strict) | none |
| 5 | a refused request neither counts as in flight… (`:305`, 2219) | idle margin-bound (strict); the 500 ms refusal interval tail is controllable | ≈0.5 s |
| 6 | a client that abandons a running command… (`:329`, 2228) | margin-bound (strict) | none |
| 7 | pipelined requests on a dropped connection… (`:347`, 2281) | margin-bound (strict) | none |
| 8 | a cold start that outlasts the idle budget is answered (`:377`, 8402) | controllable: launch only has to exceed idle 4000 by Δ (same process) | launch 8000 → ≈5000 |
| 9 | a command that outlasts the idle budget is answered (`:385`, 8329) | controllable, as 8 | evaluation 8000 → ≈5000 |
| 10 | idle time counts from the last response (`:394`, 6343) | controllable: duration only has to be ≫ 50 ms | 4000 → ≈300–500 |
| 11 | a late request is served and restarts the idle period (`:420`, 9832) | controllable: duration only has to exceed budget − sleep (2500) + Δ | 6000 → ≈3000 |
| 12 | an overlapping request does not end the idle period early… (`:445`, 7355) | controllable: duration only has to exceed budget 2000 + Δ | 5000 → ≈3000 |
| 13 | a command that ignores its timeout still stops the daemon at its own backstop… (`:474`, 3270) | real-timing: `shutdown_began ≥ sentAt + 3000 − 50` across processes | none (≈1 s only by shrinking a window no allowance guards) |
| 14 | a page setup that wedges is answered by the acquisition budget… (`:505`, 4342) | controllable: budget only has to exceed wall clock + 2000 grace + Δ (same process) | wall clock 1, budget ≈2300 → ≈1.7 s saved |
| 15 | the backstop's answer is the one recorded… (`:669`, 5868) | backstop part real-timing (as 13); the fixed `sleep(lateBy + 1000)` is controllable | `lateBy` 1500 → ≈200 and wait on an event, ≈2.3 s saved |
| 16 | a wedged page setup is answered as timed out in page setup… (`:753`, 1303) | controllable, small | budget 1000 → ≈300 (must outlast the real import + launch) |
| 17 | a fast cold start's budget, once its time has passed… (`:775`, 1860) | controllable | budget ≈250, sleep budget + 500 |
| 18 | a daemon stopped during a slow launch closes the browser when it arrives… (`:797`, 3376) | margin-bound, fixed: set by the 3000 ms forced exit | needs a production change; out of scope |
| 19 | an abandoned launch that arrives late… (`:814`, 3500) | controllable: asserts no time; the late arrival only has to follow `next`'s round trip | budget ≈300, launch ≈1500 |
| 20 | a launch that outlasts its budget is answered as timed out… (`:843`, 3656) | real-timing: bounds the budget on a real clock | ≤1 s, floor set by the fixed grace |
| 21 | a load of playwright-core that outlasts its budget… (`:883`, 2839) | controllable | budget ≈200, import ≈500 |
| 22 | a daemon stopped while playwright-core loads launches no Chromium… (`:911`, 3272) | margin-bound, fixed: set by the 3000 ms forced exit | out of scope |
| 23 | a cold command that ignores its timeout is stopped by a backstop… (`:931`, 4874) | controllable: both stamps from the daemon | launch ≈300, wall clock ≈1 → ≈2.2 s saved |

`describe("a bounded browser acquisition")`'s `const budget = 1000` (`:751`)
is shared by 16, 17, 19, 20 and 21; a changed shared value extends the
classification to every user. After cases 8–12 the first describe falls to
about 5–6 s; with describe-level concurrency the file is ≈6 s.

#### `supervised-daemon.test.js` (17.9 s; describes ≈ 6.2 + 11.2 + 1.1 s)

`DEADLINE_MS = 6000` (`:25`) is every case's deadline through
`againstTheFakeBrowser` (`:38-47`); it is armed once at `run()`
(`supervised-daemon.js:270`), so it is the only guard on start-up and cold
start (≈0.3–0.6 s uncontended, leaving ≈5.4–5.7 s, about one allowance).
`assertArrivedAtItsBound` (`:59-64`) asserts `bound − 50 ≤ afterMs ≤ bound +
5000`, measured in the test process.

| Case (line, ms) | Class | Cut |
|---|---|---|
| a daemon that never starts up is named in start-up at the deadline (`:109`, 6041) | controllable: start-up is the first phase, nothing earlier to guard | inject `deadlineMs` ≈300–500 |
| a daemon that does not start within its start-up budget… (`:127`, 1033) | controllable | `startUpMs` 1000 → ≈200 |
| a launch that never returns is named in cold start… (`:147`, 6002) | margin-bound (strict) | ≤0.6 s |
| a load of playwright-core that never finishes… (`:165`, 6002) | margin-bound (strict) | ≤0.6 s |
| a page setup that never finishes… (`:183`, 6002) | margin-bound (strict) | ≤0.6 s |
| a command that never settles is named in its command (`:200`, 6002) | margin-bound (strict) | none |
| an answer that never arrives is named in its reply (`:219`, 6040) | margin-bound (strict) | none |
| a daemon stopped while its answer is withheld… (`:241`, 6187) | margin-bound: deadline ≥ start-up + `untilAnswered`'s 5000 + the stop record | none |
| a daemon stopped during a launch that never returns loses the connection before the deadline (`:266`, 3387) | real-timing: orders the daemon's 3000 ms forced exit against the supervisor's deadline across processes | none |
| a body that overruns with no daemon wait pending… (`:315`, 6630) | controllable: wholly in-process, no daemon forked | inject `deadlineMs` ≈200 |
| a supervision's directories are removed once it settles… (`:437`, 6297) | margin-bound; a deadline firing during start-up would leave its directory list empty and pass vacuously | none |
| a passed deadline leaves no daemon running, and its browser is closed (`:498`, 6096) | margin-bound (strict) | none |
| a daemon wedged in its shutdown neither delays the deadline nor survives it (`:518`, 11159) | deadline part margin-bound; the 5000 ms `SIGKILL_GRACE_MS` part controllable once the grace is a per-supervision option | ≈5 s |
| a daemon wedged in its shutdown takes its browser's processes with it… (`:536`, 11175) | as `:518` | ≈5 s |
| a command whose browser acquisition timed out reports no cold start (`:590`, 1094) | controllable | budget 500 → ≈100 |

Injecting per case through `againstTheFakeBrowser({ deadlineMs })` changes no
shared constant. With the grace option and `:315` converted, the second
describe falls to ≈6.6 s; with describe-level concurrency the file is ≈6.6 s.

#### `daemon-test-declaration.test.js` (8.7 s; one describe)

The single slow case (`:53`, 9330 ms) runs a nested `node --test` over
`lib/__fixtures__/daemon-test-declaration/suite.js`: ≈3.0 s is a hung
command's 3000 ms deadline, real-timing (it must beat node's 4000 ms timeout
by `DIAGNOSIS_ALLOWANCE_MS`); ≈5.0 s is `SIGKILL_GRACE_MS` killing the
wedged-close daemon after the nested tests pass, controllable with the same
grace option (the fixture's config already spreads into `superviseDaemons`,
`daemon-test-declaration.js:17-18`). ≈4.3 s after.

#### `daemon.test.js` (9.9 s; no describes, ≈40 top-level tests in series)

`withTmpDir` (`:16-23`) sleeps a fixed 300 ms after every forking case
(≈15 × 300 ≈ 4.5 s), incidental. "daemon-stop writes server-stopped.json…"
(`:143`, 2528: fixed 2000 sleep), "idle timer shuts down daemon…" (`:168`,
1982: fixed 1500 sleep after a 300 ms idle budget) and "Playwright's launch
timeout is the acquisition budget left…" (`:530`, 2147: load 1000) are all
controllable (poll with `eventually`, shrink the load). The file is never
the slowest once concurrency is raised.

### Where the lane ends up

| Suite | Run alone now | After describe-level concurrency and conversions (estimate) |
|---|---|---|
| browser-warm-up | 19.3 s | ≈14.7 s (real-timing `:86`) |
| daemon-lifetime | 20.1 s | ≈6 s |
| supervised-daemon | 17.9 s | ≈6.6 s |
| daemon | 9.9 s | ≈5 s, untouched ≈9.9 s |
| daemon-test-declaration | 8.7 s | ≈4.3 s |

Under PP-1107's Requirement 4 loop (slowest suite first, stop when the
suite setting the wall time has no controllable case left), the loop ends
at `browser-warm-up` once its controllable cases (`:100`, `:237`) are
converted and its describes run together, because `:86` is real-timing and
`:76`, `:113` are margin-bound. `daemon-lifetime` and `supervised-daemon`
must each come below ≈14.7 s on the way, which describe-level concurrency
alone nearly achieves (≈9.8 s and ≈11.2 s); `daemon` and
`daemon-test-declaration` already are.

## Code References

- `tasks/test/unit.py:124-177` — lane floors and `node --test` command
- `tasks/test/filters.py:146-147`, `:229-241` — `command_line`, `node_tests_run`
- `tests/unit/tasks/test_cargo_and_node_lanes.py:549-662` — suites and argv pins
- `skills/design/inventory-design/scripts/playwright/lib/__fixtures__/test-timing.js:4-20` — allowance, granularity, `eventually`
- `.../playwright/supervised-daemon.js:15`, `:113-179`, `:242-321` — kill grace, `ForkedDaemon`, supervision
- `.../playwright/lib/daemon.js:37`, `:197-227`, `:233-255`, `:802` — wall-clock grace, shutdown and forced exit, idle timer
- `.../playwright/lib/browser-warm-up.test.js:19-134` — warm-up constants and slow cases
- `.../playwright/lib/daemon-lifetime.test.js:30-31`, `:144-215`, `:224-954`
- `.../playwright/lib/supervised-daemon.test.js:25-64`, `:108-606`
- `.../playwright/lib/daemon-test-declaration.test.js:52-128`
- `.../playwright/lib/daemon.test.js:16-23`, `:143-177`, `:497-550`

## Architecture Insights

- The suites already separate *fake delays* (environment variables read by
  the fake browser) from *deadlines* (supervisor and daemon budgets), and
  every deadline worth shortening is injectable per case except the daemon's
  forced exit and wall-clock grace and the supervisor's kill grace.
- In-process fake clocks (`mock.timers`) fit almost nothing here: every slow
  wait crosses into a forked daemon, and mocking timers in a
  `{ concurrency: true }` describe would freeze its siblings' real waits.
- Allowances are written as sums of named constants in `browser-warm-up`
  and as bare literals elsewhere (`DEADLINE_MS = 6000`, idle budgets); the
  conservative reading treats both as margins.

## Historical Context

- `meta/research/codebase/2026-12-27-draft-adaz61-design-automation-daemon-macos-timeouts.md`
  and `meta/plans/2026-12-27-draft-adaz61-design-automation-daemon-macos-timeouts.md`
  (PP-1080) introduced the phase-naming deadlines, `daemonTest` and
  `DEADLINE_MS = 6000`; PRs #350, #351, #354 (`meta/prs/`).
- `meta/plans/2026-12-26-draft-p8yba0-design-automation-daemon-idle-timer.md`
  (PP-1074) introduced the idle-period cases of `daemon-lifetime`.
- No ADR covers test timing, contention allowances or `node --test`
  concurrency.

## Related Research

- `meta/research/codebase/2026-12-26-draft-p8yba0-design-automation-daemon-idle-timer.md`
- `meta/research/codebase/2026-12-27-draft-adaz61-design-automation-daemon-macos-timeouts.md`
- `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`

## Open Questions

- Are `supervised-daemon`'s bare `DEADLINE_MS = 6000` and
  `daemon-lifetime`'s idle budgets margins in PP-1107's sense? The
  conservative reading (yes) keeps about a dozen cases margin-bound. The
  floors above assume it; the loose reading would cut a few more seconds
  from files that no longer set the wall time, so it does not change the
  lane's floor.
- Making `SIGKILL_GRACE_MS` a per-supervision option touches
  `supervised-daemon.js`, which the integration lane's daemon tests also
  use; the default stays 5000.
