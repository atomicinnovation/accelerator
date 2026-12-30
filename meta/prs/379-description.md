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
revision: "6e92c64077be58646793c253f9d2dc011239f05c"
repository: "accelerator"
last_updated: "2026-12-30T04:34:55+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1114] Stop charging a daemon test's Chromium cold start to its deadline

> **Stacked on #375 (PP-1107). Do not merge this before #375.** The base is `pp-1107-design-automation-real-waits`, so the diff shows only PP-1114's own commits.

## Summary

On macOS runners, a design-automation integration test sometimes failed only because its own Chromium took longer to start than the whole test was allowed: three times in two days, each on a pull request that changed no code. Every daemon test now gets up to 32 s for its cold starts on top of its declared timeout. A cold start that never finishes still fails the test, at that bound, naming `cold-start`.

## Changes

- **The deadline moves with the cold start** (`daemon-deadline.js`, new; `supervised-daemon.js`). A supervision's deadline is extended by the time its daemons' cold starts have spent, up to one bound for all of them together. A cold start that ends in an error counts like one that succeeds, and time that two spend side by side counts once. A cold start still running when the bound is spent fails with `ColdStartOutlastedItsBound`, a kind of `DaemonDeadlinePassed`, with the same evidence as before. With no bound, which is the default and what the warm-up uses, the deadline and its messages are as before.
- **Every daemon test gets the bound** (`daemon-test-declaration.js`). `COLD_START_BOUND_MS` is 32000, and `daemonTest` adds it to the `node --test` timeout, so a supervised failure still comes first. A declared `timeout` now means the time a test may take apart from its cold start. Neither runtime suite file changes.
- **A runtime test that would miss the bound is refused** (`tasks/test/design_automation.py`, `tasks/test/integration.py`). The lane refuses a runtime suite that reaches `node:test` itself or sets its own `coldStartBoundMs`, before it starts a browser.
- **Documentation** (`tasks/README.md`). The runtime lane's section defines the daemon deadline and the cold-start bound, and a test holds the documented bound to the one in the code.
- **Unit lane floors** (`tasks/test/unit.py`) rise from 21 to 23 suites and from 231 to 261 cases.

The daemon itself, the warm-up and the CI workflow do not change.

## Context

- Work item, with the 32 macOS jobs that size the bound: `meta/work/PP-1114-stop-mid-lane-chromium-cold-starts-failing-the-design.md`
- Plan and Decision Log (D1–D12): `meta/plans/2026-12-29-PP-1114-stop-charging-the-cold-start-to-the-daemon-deadline.md`
- Research: `meta/research/codebase/2026-12-29-PP-1114-mid-lane-cold-start-deadline.md`

**Why 32 s.** The largest cold start seen is a launch still unfinished after 26.7 s; adding the 5 s margin the work item asks for and rounding up gives 32 s. Of the 1053 cold starts that finished in those jobs, the median was 3.0 s and the largest 21.6 s.

## Testing

- [x] `mise run fix && mise run check` exits 0 on the code in this PR, and `fix` changes nothing.
- [x] The bare `mise run` exited 0 at the end of Phase 4, as the plan records; it was not repeated for raising this PR or for the review's changes.
- [x] A test with a 5 s deadline and a 6 s launch failed with the bound at `0`, naming `cold-start`, and passes with the 32 s bound.
- [x] A cold start that never finishes fails at its bound, before both the deadline and the `node --test` timeout: after 3.1 s with a 3 s bound and a 9 s deadline.
- [x] The runtime lane passes all 39 cases locally, with their assertions and timeouts unchanged.
- [x] A failed cold start keeps its extension, and two daemons starting cold at once spend the bound once: each test failed before its fix.
- [x] The unit lane passes 20 times in a row, and is no slower: 14.4–14.6 s before this PR, 14.2–14.7 s after.
- [ ] **This PR's macOS integration job passes.** That job is the evidence for the last open Phase 4 criterion, so read it before merging.
- [ ] After the merge (Phase 5): the next 20 macOS integration jobs show no daemon-test failure in this lane.

## Notes for Reviewers

- **Where to look first:** `#checkDeadline` in `supervised-daemon.js`, and `DaemonDeadline`. The deadline used to be a single timer. It is now re-checked: first at the deadline or once the bound could be spent, whichever is sooner, and then every 250 ms if a cold start is running at that check. It runs on the monotonic clock, while cold starts are measured on the wall clock that the daemon stamps them with (D6).
- **The fix may not cover a true hang.** Launches of up to 16.7 s are known to finish, but it is not known whether the two launches that stalled for about 26 s would have. If they were hung, the lane still fails, now at 32 s and naming `cold-start`.
- **A hung cold start can take longer to fail.** It fails at 32 s rather than at the test's own deadline (D8). A test body that hangs does not: its supervision still rejects at the daemon deadline, which moves only for cold starts (D12).
- **The guard reads source text.** It does not catch a suite that reaches `node:test` through another module it imports (D1), or one that calls `superviseDaemons` directly.
- **A slowdown below the bound gives no signal.** Cold starts that all took 25 s would leave the lane green. Whether to add a warning is an open question, not part of this PR.
- **Phase 5 is a check after the merge**, not part of this PR. It records those 20 jobs on the work item, links PP-1114 from PP-1080, and lets the two test names leave the merge watch's flaky list.
- **The Linear sync record is not updated here.** `last-sync.json` is the same as on #375's branch; a later PR updates it for all open PRs together.
