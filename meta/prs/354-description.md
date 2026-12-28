---
type: "pr-description"
id: "354"
title: "[PP-1080] Warm the browser up once before the runtime suites start"
date: "2026-12-27T21:06:42+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1080"
parent: "work-item:PP-1080"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/354"
pr_number: 354
tags: ["design-automation", "playwright-daemon", "flakes", "macos"]
revision: "72bffd83eb2d"
repository: "accelerator"
last_updated: "2026-12-27T23:30:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1080] Warm the browser up once before the runtime suites start

## Summary

This is **PR 3 of 3** for PP-1080, and covers Phase 4 of the plan. Both
runtime suites, `daemon-runtime.test.js` and `test-run.js`, start their
first daemon at the same moment. So far, each suite's first browser test has
paid the runner's first Chromium launch and page setup, inside its own 30 s
budget, at the same time as the other suite's first test. This PR adds a
lane step that pays that cost once, before either suite starts, outside
every test's budget, and prints what it cost. It also gives every Node
process in the lane one shared compile cache, the one cheap lever found on
each daemon's own load of playwright-core.

The warm-up does **not** shorten that per-process load, which is the cost
that grows under contention in the middle of the lane, and it would not
have prevented the failures that prompted it (see below).

PR 1 (#350) recorded each request's phases and put every daemon test under
supervision. PR 2 (#351) gave browser acquisition a budget of its own.

## Why now, ahead of the evidence gate

The plan's gate for this phase (Phase 5) asks for at least 10 macOS jobs
and at least 10 slow first tests. So far there are 6 jobs and 3 slow first
tests (below). On 2026-12-27 the user decided that PP-1022's next macOS
experiment waits until this flake and the launcher cache-lock flake are
both fixed on `main`. A PP-1022 experiment was lost to this flake that
same day: run 52134378830, on a base from before #350, timed out
`a click that navigates to an internal host is refused` and
`an operation that hangs past the backstop returns a complete envelope` at
30 s. So this PR goes ahead now. The plan records the deviation, and the
table keeps growing with each macOS job.

Those two failures were **mid-lane** tests: the 13th `daemonTest` in
`daemon-runtime.test.js` and the 14th in `test-run.js`. Tests run one
after another within a file, so both had already paid the first launch,
and this warm-up would not have prevented either. What made them wait 30 s
is still unattributed, because that run's base predates the phase
diagnostics of #350 and #351. What this PR adds for them is that once it
merges, a recurrence on `main` names its phase, and the plan's post-merge
check classifies each `cold-start` failure as a first test or a mid-lane
one, so PP-1022's unblock rests on the mode that actually recurs.

## macOS evidence since #350 merged

This covers every macOS `test-integration` job on `main` or a PR between
08:15 and 20:08 UTC on 2026-12-27. Six jobs have `# cold start` lines.
Every one passed all 39 runtime cases. Four cancelled jobs kept no log.
Each cell gives the file's first browser test as its duration, then its
cold start (playwright-core load, launch, page setup), in ms:

| Run (job) | daemon-runtime first | test-run first | max cold start | max test |
| --- | --- | --- | --- | --- |
| 52080114888 (161034599723), `main` | 4235; 3713 (1750, 1257, 706) | 4103; 3378 (1641, 1026, 711) | 7394 (6067, 539, 788) | 8278 |
| 52083312638 (161045059490), #351 | 3605; 3174 (1385, 1212, 577) | 3494; 2983 (1572, 827, 584) | 6134 (4648, 1100, 386) | 7918 |
| 52087040186 (161056779180), #351 | 5626; 4766 (1803, 2148, 815) | 5178; 4130 (2127, 1149, 854) | 7016 (4602, 1902, 512) | 8143 |
| 52119819833 (161162006568), #352 | 3532; 2986 (1464, 1022, 500) | 3490; 2848 (1625, 734, 489) | 7440 (5132, 1806, 502) | 8546 |
| 52134762802 (161294360863), #352 | 2673; 2381 (1171, 780, 430) | 2611; 2233 (1112, 691, 430) | 5517 (5124, 274, 119) | 6445 |
| 52162233943 (161297623607), `main` | 4511; 3867 (1631, 1466, 770) | 4193; 3474 (1656, 1098, 720) | 6540 (5614, 603, 323) | 8388 |

- No test came near 30 s. The longest took 8546 ms.
- 3 of the 12 first tests are slow, meaning at least 1000 ms over the
  median of that file's later browser tests. In each of the three, the
  cold start accounts for 80 to 96% of the excess. The other nine first
  tests ran 398 to 830 ms over, and almost all of that was cold start too.
- A first test's extra time is mostly Chromium's launch and page setup.
  First-test launches took 691 to 2148 ms. The later tests in the same job
  had median launches of 264 to 572 ms.
- Loading playwright-core is the largest part of *every* cold start, first
  test or not, with a median of 1.1 to 2.1 s per job. It is also the part
  that grows under contention. In every job, the largest cold start was a
  test in the middle of the lane, whose load took 4.6 to 6.1 s.

## Changes

- **The warm-up** (`browser-warm-up.js`). `warmUpBrowser` starts one daemon
  through the existing supervisor and sends `navigate` to `about:blank`. It
  resolves to the cold start the supervisor reports. So the warm-up takes
  exactly a runtime test's path, the same driver tree, Chromium and page
  setup, and pays Chromium's first launch and page setup where a test
  would have. It also brings the supervisor's deadline, phase diagnosis and
  teardown with it (D34). A
  daemon that answers its first page without paying a cold start, for
  example because playwright-core is missing, makes the warm-up fail rather
  than report success (D35). `warmUpReport` turns the outcome into the line
  to print and an exit code.
- **The lane's entry point** (`run-browser-warm-up.js`). It runs the warm-up
  against the runtime trees with a 120 s deadline and prints
  `design-automation: Chromium warm-up: cold start <n>ms (playwright-core
  load <n>ms, launch <n>ms, page setup <n>ms)`, or the failure. It sets
  `process.exitCode`, so it exits only once its daemon has gone.
- **The lane runs it** (`tasks/test/integration.py`). `test:integration:design-automation`
  runs the entry point once, after the bare-return guard and before
  `node --test`, with the suites' environment. Filtered runs warm up too.
  If the warm-up does not complete, or the lane cuts it off after 150 s
  (D37), the lane prints `the Chromium warm-up did not complete (see
  above); the suites run on a cold browser` and runs the suites anyway.
  Only the suites decide the lane (D7). `tasks/README.md` documents this,
  and says a failed warm-up predicts `cold-start` failures in the suites'
  first tests.
- **A shared compile cache** (D36). The lane sets `NODE_COMPILE_CACHE` to
  `cli/target/design-automation-compile-cache` in the environment it hands
  the warm-up and `node --test`, so every daemon reaches it. Node writes
  that cache only at a clean exit, which a SIGKILLed daemon never reaches,
  so the daemon calls `module.flushCompileCache()` once Chromium has
  launched. Measured locally by the review (`import()` of the driver
  tree's `playwright-core/index.mjs`, Node 22.23.4): about 20% less
  uncontended and about 10 to 15% less under 48 concurrent imports. That
  is a modest gain, not a fix for 4.6 to 6.1 s loads, and no CI gain is
  claimed until macOS `loadMs` has been compared across jobs.
- **Tests.** The fake browser's new `FAKE_PLAYWRIGHT_MARKER_DIR` setting
  slows the first launch (`FAKE_PLAYWRIGHT_FIRST_LAUNCH_MS`) once per
  directory across all processes, claimed atomically, the way Chromium's
  first run behaves; every daemon also pays its own load
  (`FAKE_PLAYWRIGHT_IMPORT_MS`). These tests pin the mechanism, not the
  size of the real excess (about 0.4 to 2 s), which Phase 5 measures. With
  a 12 s slow first launch and margins derived from the contention
  allowance:
  - without a warm-up, the next supervised test fails at its 7 s deadline,
    naming `cold-start`;
  - after a warm-up, the next test is answered in time, and the warm-up
    reports the launch it paid;
  - after a warm-up, the next test's daemon still pays its own load of
    playwright-core: what the warm-up does not remove;
  - of two daemons launching together, only one pays the slow first launch.

  Other new tests cover: a warm-up whose launch never returns, which
  rejects in `cold-start` at its deadline and leaves no daemon; a warm-up
  that cannot acquire a browser; the report; the entry point run as a
  subprocess, which exits 0 reporting the launch it paid and leaves no
  daemon, and, with an empty browser tree, prints its failure and exits 1;
  and a daemon with a compile cache writing it while still running. The
  tests find their own daemons through a pid log the fake writes (D39),
  so concurrent tests cannot see each other's. New pytest cases cover the
  warm-up's order and environment, filtered and not, the shared compile
  cache, the 150 s cut-off, and check that the verdict follows only the
  suites, with the cold-browser notice printed only after a failed or cut
  off warm-up. The design-automation unit lane's floors rise from 16
  suites and 220 cases to 17 and 231.
- **Meta.** The plan records the macOS evidence above in Phase 5's Progress,
  the early start in Deviations, with the mid-lane correction, Phase 4's
  implementation and the review's changes, and decisions D34 to D39. D7
  now has its enforcement fields.

## What the warm-up does not do

Each test still starts its own daemon, a fresh Node process that parses,
compiles and evaluates playwright-core itself. The warm-up spares the
tests only Chromium's first launch and page setup; the evidence shows no
distinct first load of playwright-core to move (first-test loads of 1112
to 2127 ms sit inside the per-job medians of 1.1 to 2.1 s). The
per-process load, which grows under contention in the middle of the lane,
remains, apart from what the compile cache saves. The evidence so far puts
it at 4.6 to 6.1 s at worst, well inside 30 s, and the mid-lane 30 s
timeouts of run 52134378830 remain unexplained. Phase 5's post-merge check
covers the next 20 macOS jobs, classifies each `cold-start` failure as a
first test or a mid-lane one, and compares `loadMs` with the jobs before.

## Verification

After the review's changes:

- `mise run fix && mise run check` exits 0.
- The runtime lane passed its 39 cases three times in a row: 15.4, 17.7
  and 19.0 s by the runner's own count, or 18, 20 and 23 s of wall clock
  including the warm-up, on a machine at a load average near 60 from
  other work. The first run started with an empty compile cache. The
  warm-up printed cold starts of 471, 415 and 664 ms.
- The design-automation unit lane passes 231 cases, and the `tasks` pytest
  lane passes 12447 tests.
- Bare `mise run --continue-on-error` (808 s) passed every task except
  `test:unit:cli`. There, nextest stopped at the first of three tests that
  ask the local machine's real DNS resolver for `localhost`
  (`fetch_web localhost_is_rejected_on_the_address_the_real_resolver_answers`
  and two `research-adapters::host_resolver` tests). They fail the same way
  on `main` on this machine. With those three filtered out, the lane's
  other 9187 tests pass. This PR changes no Rust, so CI is the check for
  those three.

## References

- Work item: `meta/work/PP-1080-stop-the-design-automation-daemon-tests-timing-out-on-macos.md`
- Plan (this PR is Phase 4): `meta/plans/2026-12-27-draft-adaz61-design-automation-daemon-macos-timeouts.md`
- PR 1: #350, PR 2: #351
