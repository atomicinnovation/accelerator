---
type: "pr-description"
id: "379"
title: "[PP-1114] Stop charging a daemon test's Chromium cold start to its deadline"
date: "2026-12-30T04:03:02+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1114"
parent: "work-item:PP-1114"
relates_to: ["work-item:PP-1080", "work-item:PP-1107", "work-item:PP-1022"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/379"
pr_number: 379
tags: ["build-system", "design-automation", "ci", "flakes", "macos"]
revision: "7326082b29c2d84776f4d3ebe7b5efa0c45ba8a5"
repository: "accelerator"
last_updated: "2026-12-30T18:49:05+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1114] Stop charging a daemon test's Chromium cold start to its deadline

## Summary

On macOS runners, a design-automation integration test sometimes failed only because its own Chromium took longer to start than the whole test was allowed: three times in two days, each on a pull request that changed no code. Every daemon test now gets up to 32 s for its cold starts on top of its declared timeout. A cold start that never finishes still fails the test, at that bound, naming `cold-start`.

## Changes

- **The deadline moves with the cold start** (`daemon-deadline.js`, new; `supervised-daemon.js`). A supervision's deadline is extended by the time its daemons' cold starts have spent, up to one bound for all of them together. A cold start that ends in an error counts like one that succeeds, and time that two spend side by side counts once. A cold start still running when the bound is spent fails with `ColdStartOutlastedItsBound`, a kind of `DaemonDeadlinePassed`, with the same evidence as before. With no bound, which is the default and what the warm-up uses, the deadline and its messages are as before.
- **Every daemon test gets the bound** (`daemon-test-declaration.js`). `COLD_START_BOUND_MS` is 32000, and `daemonTest` adds it to the `node --test` timeout, so a supervised failure still comes first. A declared `timeout` now means the time a test may take apart from its cold start. Neither runtime suite file changes.
- **A runtime test that would miss the bound is refused** (`tasks/test/design_automation.py`, `tasks/test/integration.py`). The lane refuses a runtime suite that reaches `node:test` itself or sets its own `coldStartBoundMs`, before it starts a browser.
- **Documentation** (`tasks/README.md`). The runtime lane's section defines the daemon deadline and the cold-start bound, and a test holds the documented bound to the one in the code.
- **Unit lane floors** (`tasks/test/unit.py`) rise from 21 to 23 suites and from 231 to 261 cases.
- **PP-1114's wording.** A *mid-lane* test is now any daemon test that launches a browser, other than the first in its file to do so. The old definition excluded each file's first test, a `ping` that launches nothing, so it made every cold start mid-lane. The bound does not change.

The daemon itself, the warm-up and the CI workflow do not change.

## Context

- Work item, with the 32 macOS jobs that size the bound: `meta/work/PP-1114-stop-mid-lane-chromium-cold-starts-failing-the-design.md`
- Plan and Decision Log (D1–D14): `meta/plans/2026-12-29-PP-1114-stop-charging-the-cold-start-to-the-daemon-deadline.md`
- Research: `meta/research/codebase/2026-12-29-PP-1114-mid-lane-cold-start-deadline.md`

**Why 32 s.** The largest cold start seen is a launch still unfinished after 26.7 s; adding the 5 s margin the work item asks for and rounding up gives 32 s. Of the 1053 cold starts that finished in those jobs, the median was 3.0 s and the largest 21.6 s.

## Testing

- [x] On this branch rebased onto `main` with #375 merged, `mise run fix` changes nothing, and `mise run check` and the bare `mise run` exit 0.
- [x] A test with a 5 s deadline and a 6 s launch failed with the bound at `0`, naming `cold-start`, and passes with the 32 s bound.
- [x] A cold start that never finishes fails at its bound, before both the deadline and the `node --test` timeout: after 3.1 s with a 3 s bound and a 9 s deadline.
- [x] The runtime lane passes all 39 cases locally, with their assertions and timeouts unchanged.
- [x] A failed cold start keeps its extension, and two daemons starting cold at once spend the bound once: each test failed before its fix.
- [x] The unit lane passes on the rebased code, 261 cases in 14.5 s. Before this rebase it passed 6 times in a row on #375's first raised limits, and before that 20 times in a row, no slower than without this PR.
- [x] This PR's own cold-start cases pass with every daemon's start-up delayed by 4.5 s. Measured before this rebase, which does not change them.
- [ ] **This PR's macOS unit job passes.** It failed on an earlier head (see the notes) and got no machine on the last one.
- [ ] **The macOS integration job passes.** The plan's last open Phase 4 criterion asks for this PR's own job, but since #395 that job runs only on pushes to `main`. It cannot be met before the merge as it is worded; the first `main` run after the merge is the earliest evidence.
- [ ] After the merge (Phase 5): the next 20 macOS integration jobs, all of them on `main`, show no daemon-test failure in this lane.

## Notes for Reviewers

- **The macOS unit job failed on an earlier head of this PR** (job 163069632891), in "a daemon stopped during a launch that never returns loses the connection before the deadline". #375 has since raised that case's limit, and nearly all the others that lacked the full contention allowance. This PR takes those values unchanged.
- **Five of this PR's own cases still have little room for a slow start-up** (D14). They allow 5 s for a start-up and its contention, where #375's rule asks for 6 s. The worst delay measured on macOS, 4.52 s on #375, would leave them about 0.2 s, and this PR adds two suites that fork daemons, so more start at once. If one fails, raise its limit by 1 s or cap the lane at 4 files at once on macOS.
- **Where to look first:** `#checkDeadline` in `supervised-daemon.js`, and `DaemonDeadline`. The deadline used to be a single timer. It is now re-checked: first at the deadline or once the bound could be spent, whichever is sooner, and then every 250 ms if a cold start is running at that check. It runs on the monotonic clock, while cold starts are measured on the wall clock that the daemon stamps them with (D6).
- **The fix may not cover a true hang.** Launches of up to 16.7 s are known to finish, but it is not known whether the two launches that stalled for about 26 s would have. If they were hung, the lane still fails, now at 32 s and naming `cold-start`.
- **A hung cold start can take longer to fail.** It fails at 32 s rather than at the test's own deadline (D8). A test body that hangs does not: its supervision still rejects at the daemon deadline, which moves only for cold starts (D12).
- **The guard reads source text.** It does not catch a suite that reaches `node:test` through another module it imports (D1), or one that calls `superviseDaemons` directly.
- **A slowdown below the bound gives no signal.** Cold starts that all took 25 s would leave the lane green. PP-1121 covers a warning for that; it is not part of this PR.
- **Phase 5 is a check after the merge**, not part of this PR. It records those 20 jobs on the work item, links PP-1114 from PP-1080, and lets the two test names leave the merge watch's flaky list.
- **Linear does not have this work item's latest text.** The issue still holds the item as it was first raised. A sync reports a conflict, because no sync of PP-1114 was ever recorded, so it waits for a person to choose the local version. `last-sync.json` does not change here.
