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
last_updated: "2026-12-27T21:06:42+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1080] Warm the browser up once before the runtime suites start

## Summary

This is **PR 3 of 3** for PP-1080, and covers Phase 4 of the plan. Both
runtime suites, `daemon-runtime.test.js` and `test-run.js`, start their
first daemon at the same moment. So far, each suite's first browser test has
paid the runner's first load of playwright-core and its first Chromium
launch, inside its own 30 s budget, at the same time as the other suite's
first test. This PR adds a lane step that pays that cost once, before
either suite starts, outside every test's budget, and prints what it cost.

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
  resolves to the cold start the supervisor reports. So the warm-up loads
  playwright-core from the same driver tree as each test's daemon, launches
  the same Chromium and sets up a page, through the same path every runtime
  test takes. That warms the files a test's daemon reads, in the OS file
  cache, and gets Chromium's first run out of the way. It also brings the
  supervisor's deadline, phase diagnosis and teardown with it (D34). A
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
  If the warm-up does not complete, the lane prints `the Chromium warm-up
  did not complete (see above); the suites run on a cold browser` and runs
  the suites anyway. Only the suites decide the lane (D7).
  `tasks/README.md` documents this.
- **Tests.** The fake browser's new `FAKE_PLAYWRIGHT_MARKER_DIR` setting
  slows the first load of playwright-core (`FAKE_PLAYWRIGHT_FIRST_IMPORT_MS`)
  or the first launch (`FAKE_PLAYWRIGHT_FIRST_LAUNCH_MS`). The delay applies
  once per directory, across all processes, the way the OS file cache and
  Chromium's first run behave. For each kind of slow first, with an 11 s
  delay:
  - without a warm-up, the next supervised test fails at its 6 s deadline,
    naming `cold-start`;
  - after a warm-up, the next test is answered in time, and the warm-up
    reports the 11 s it paid.

  Other new tests cover: a warm-up whose launch never returns, which
  rejects in `cold-start` at its deadline and leaves no daemon; a warm-up
  that cannot acquire a browser; the report; and the entry point run as a
  subprocess, which exits 0 with the line and leaves no daemon. New pytest
  cases cover the warm-up's order and environment, filtered and not, and
  check that the verdict follows only the suites, with the cold-browser
  notice printed only after a failed warm-up. The design-automation unit
  lane's floors rise from 16 suites and 220 cases to 17 and 229.
- **Meta.** The plan records the macOS evidence above in Phase 5's Progress,
  the early start in Deviations, Phase 4's implementation, and decisions
  D34 and D35. D7 now has its enforcement fields.

## What the warm-up does not do

Each test still starts its own daemon, a fresh Node process that parses and
compiles playwright-core itself. The warm-up only spares the tests the
first read of playwright-core's files and Chromium's first launch. The
per-process load, which grows under contention in the middle of the lane,
remains. The evidence so far puts it at 4.6 to 6.1 s at worst, well inside
30 s. Phase 5's post-merge check covers the next 20 macOS jobs.

## Verification

- `mise run fix && mise run check` exits 0.
- The runtime lane passed its 39 cases three times in a row: 13.2, 15.3 and
  13.3 s by the runner's own count, or 18, 17 and 16 s of wall clock
  including the warm-up. The warm-up printed cold starts of 469, 265 and
  264 ms. After it, each file's first browser test reported 255 to 344 ms,
  the same as the later tests on this Mac.
- The design-automation unit lane passes 229 cases, and the `tasks` pytest
  lane passes.
- Bare `mise run`, rerun with `--continue-on-error`, passed every task
  except `test:unit:cli`. There, three tests that ask the local machine's
  real DNS resolver for `localhost` failed, with or without the sandbox:
  `fetch_web localhost_is_rejected_on_the_address_the_real_resolver_answers`
  and two `research-adapters::host_resolver` tests. Today this machine's
  `/etc/resolv.conf` lists a link-local IPv6 nameserver first. This PR
  changes no Rust, and the lane's other 9183 tests pass. CI is the check
  for those three.

## References

- Work item: `meta/work/PP-1080-stop-the-design-automation-daemon-tests-timing-out-on-macos.md`
- Plan (this PR is Phase 4): `meta/plans/2026-12-27-draft-adaz61-design-automation-daemon-macos-timeouts.md`
- PR 1: #350, PR 2: #351
