---
type: "pr-description"
id: "350"
title: "[draft-adaz61] Record the daemon's request phases and supervise its tests"
date: "2026-12-27T07:03:39+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1080"
parent: "work-item:PP-1080"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/350"
pr_number: 350
tags: ["design-automation", "playwright-daemon", "flakes", "macos"]
revision: "191dc6eea305c083129dbde78f922b68fa095d48"
repository: "accelerator"
last_updated: "2026-12-27T12:00:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [draft-adaz61] Record the daemon's request phases and supervise its tests

## Summary

This is **PR 1 of 3** for draft-adaz61, covering Phases 1 and 2 of the plan
(Requirement 1 of the work item). Two design-automation runtime tests ran out
`node --test`'s 30 s timeout on a 3-CPU macOS runner (run 52048879165) and
left no record of what they waited on; a timed-out test also leaked its daemon
and Chromium into the tests that followed. This PR changes no timeout and
fixes nothing about the stall itself. It makes any recurrence diagnosable: the
daemon now records the phases of its latest request, and every daemon test
runs under a supervisor that fails it, just before the runner's timeout,
naming the phase it stalled in, and always stops the daemons it started.

The work item stays in progress. PR 2 adds an explicit bound on Chromium
acquisition (Phase 3) and merges unconditionally; PR 3 adds the lane warm-up
(Phase 4) and merges only once the evidence gathered in Phase 5 attributes the
slow first browser command to Chromium's cold start.

## Changes

- **`request-phases.json`** (`lib/request-phases.js`, `lib/daemon.js`,
  `lib/state.js`). Each daemon slot holds a diagnostic record of the most
  recently accepted request, rewritten atomically as each phase begins or
  ends: `received_at_ms`, `playwright_load_began_at_ms` (stamped before
  playwright-core is imported, so a slow first import counts within the
  cold start), `browser_launch_began_at_ms`, `browser_launched_at_ms`,
  `page_ready_at_ms` and `response_sent_at_ms` (epoch milliseconds; the
  browser fields only on a request that acquired the browser), plus
  `command` and `request_id`. A new daemon removes its
  predecessor's record before listening. A record that cannot be written never
  fails a command; the daemon warns once on its stderr. The executor never
  reads the file.
- **The request id header.** A client may send an optional
  `X-Accelerator-Request-Id` header, 1 to 64 characters of `[A-Za-z0-9._-]`,
  which the daemon copies into the record; anything else is recorded as
  `null`. The executor sends none, so a real crawl records `null`. It changes nothing about how a request is served. `PROTOCOL.md`
  documents both the header and the file, and `CHANGELOG.md` has an entry.
- **Supervised daemon tests** (`supervised-daemon.js`,
  `request-phase-diagnosis.js`, `daemon-test-declaration.js`). Every test in
  `daemon-runtime.test.js` and `test-run.js` is now declared through
  `daemonTest`, which supervises the daemons it starts. A test whose daemon
  interaction does not complete fails the test, naming the phase it waited
  on (`start-up`, `unrecorded`, `cold-start` with its stage, loading
  playwright-core, launching Chromium or setting up the page, `command` or
  `reply`, classified from the request-phase record), with the daemon's
  `server-stopped.json` (or `none`) and its stderr. A test that runs out of
  time fails 1 s before its `node --test` timeout; a start-up that overruns
  its suite's start-up budget, a lost connection or an exited daemon fails at
  once. A supervised daemon is stopped when its test ends, is aborted or
  passes its deadline. One that does not honour SIGTERM within 5 s is
  SIGKILLed together with its descendants and their process groups, so a
  wedged Chromium does not outlive it, and a daemon forked over IPC stops
  itself (`parent-gone`) when its test process dies. Each test's first
  browser command reports its cold start as a TAP diagnostic: `# cold start
  <n>ms (playwright-core load <n>ms, launch <n>ms, page setup <n>ms)`. The polling and process checks, and the fake-browser timing
  vocabulary, are shared fixtures.
- **The bare-return guard** (`tasks/test/design_automation.py`,
  `tasks/test/integration.py`, `tasks/test/unit.py`). The guard that refuses
  an early `return` inside a test body (which `node --test` reports as
  passed) now recognises `daemonTest(` bodies as well as `test(` and `it(`,
  ignores member calls such as `PATTERN.test(`, and refuses a suite in which
  it recognises no test body at all, so a future declaration style cannot
  silently escape it. Both design-automation lanes use it.
- **Floors and docs.** The design-automation unit lane's floors rise to 16
  suites and 204 cases. `tasks/README.md` gains "The design-automation runtime
  lane", describing the supervision and the `# cold start` lines.
- **Meta.** The research, plan, plan review and work item status
  (`in-progress`) for draft-adaz61.

## Behaviour visible to users

None beyond diagnostics. Inventory-design crawls behave as before; the daemon
additionally writes `request-phases.json` into its slot and accepts the
optional request id header. For developers running
`test:integration:design-automation`, daemon stderr from `test-run.js`, which
was previously forwarded live with a `[daemon]` prefix, now appears only in a
failing test's output; a passing run prints none. Each browser test now
prints a `# cold start` TAP diagnostic.

## Still to observe

- **macOS CI**: this PR's `macos-latest` `test-integration` job should show a
  `# cold start <n>ms (playwright-core load <n>ms, launch <n>ms, page setup <n>ms)` line for each browser
  test in the design-automation runtime lane's TAP output. Those figures are
  the first evidence Phase 5 uses to decide whether PR 3's warm-up merges.

## Relation to PP-1074

PP-1074 (PR #345) made the daemon count idle time from its last activity and
never stop as idle while a request is in flight, removing the
`socket hang up`, `daemon-stopping` and empty-result failures. The 30 s
timeouts this work item addresses appeared after that fix, in a CI
experiment run on `main` at PR #345's merge. This PR builds on PP-1074's
daemon (its `server-stopped.json` is attached to every supervised failure)
and does not change the idle timer. PP-1074's own post-merge observation is
judged on its own symptoms; if the request-phase record ever implicates the
idle timer, that finding is added to PP-1074.

## Verification

- `mise run fix && mise run check` exits 0.
- Bare `mise run` exits 0.
- The runtime lane passes its 39 cases with assertions and timeouts
  unchanged. Locally, a runtime test edited to await a never-settling
  `evaluate` failed after about 29 s naming `command`, with no
  `chrome-headless-shell` process left behind. Three consecutive runs took
  13.3, 13.1 and 13.2 s by the runner's own count; playwright-core's first
  load is about 140 ms of a 270 to 490 ms cold start on this Mac.
- With a supervised daemon and its Chromium's main process both SIGSTOPped
  after a real `navigate`, none of the four `chrome-headless-shell`
  processes survived 5.7 s after the test ended; with the SIGKILL reaching
  only the daemon, as before, all four survived.

## References

- Work item: `meta/work/PP-1080-stop-the-design-automation-daemon-tests-timing-out-on-macos.md`
  (draft `draft-adaz61` when this PR merged, promoted on 2026-12-27)
- Research: `meta/research/codebase/2026-12-27-draft-adaz61-design-automation-daemon-macos-timeouts.md`
- Plan (this PR is Phases 1 and 2; see D10): `meta/plans/2026-12-27-draft-adaz61-design-automation-daemon-macos-timeouts.md`
- Plan review: `meta/reviews/plans/2026-12-27-draft-adaz61-design-automation-daemon-macos-timeouts-review-1.md`
