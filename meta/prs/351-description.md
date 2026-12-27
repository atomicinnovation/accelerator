---
type: "pr-description"
id: "351"
title: "[draft-adaz61] Bound the daemon's browser acquisition with its own budget"
date: "2026-12-27T08:44:26+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "draft-adaz61"
parent: "work-item:draft-adaz61"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/351"
pr_number: 351
tags: ["design-automation", "playwright-daemon", "flakes", "macos"]
revision: "11f797fae357799459c89dbd0366d82b1fe9460b"
repository: "accelerator"
last_updated: "2026-12-27T08:44:26+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [draft-adaz61] Bound the daemon's browser acquisition with its own budget

## Summary

This is **PR 2 of 3** for draft-adaz61, covering Phase 3 of the plan. Until
now, a cold command's browser acquisition had no bound of its own. Launching
Chromium inherited Playwright's default launch timeout. The page setup after
the launch was charged to the command's wall clock, and that clock's
backstop stops the daemon. This PR gives the whole acquisition its own
budget: loading playwright-core, launching Chromium, and setting up the
context, page and request interception. When the budget runs out, the
command gets a typed, retryable error and the daemon keeps running.

PR 1 (#350) recorded each request's phases and put every daemon test under
supervision. PR 3 adds a once-per-lane Chromium warm-up (Phase 4). It waits
on evidence: it merges only once Phase 5 attributes the slow first browser
command to the cold start.

## Changes

- **The acquisition budget** (`lib/daemon.js`).
  `ACCELERATOR_PLAYWRIGHT_BROWSER_ACQUISITION_MS`, default `180000`, which
  matches Playwright's launch default, bounds a cold command's acquisition.
  The timer starts at the `playwright_load_began_at_ms` stamp. The daemon's
  budgets now share one reader, `budgetFrom`. A value over the wall-clock
  ceiling of 1800000 ms is clamped to that ceiling. A value that is not a
  positive integer falls back to the default. Both print a warning on
  stderr. An unset or empty variable means the default and prints no
  warning. Playwright's own launch timeout is set to the budget plus
  1000 ms, so the budget's typed error always answers first, ahead of
  Playwright's `internal-error`.
- **The typed error.** When the budget runs out, the command answers
  `browser-acquisition-timeout` (category `browser`, retryable), raised as
  `BrowserAcquisitionTimedOut`. Its `details` carry `browser_acquisition_ms`
  and the `stage` the budget ran out in. The stage is either `launch`, which
  includes loading playwright-core, or `page-setup`. `PROTOCOL.md` lists the
  error for every browser command and documents the variable. `CHANGELOG.md`
  has entries for both.
- **Abandoned attempts and late browsers.** Each acquisition is an attempt,
  and the daemon keeps attempts in flight in `pendingAcquisitions`. Only an
  attempt that resolves becomes the daemon's browser. When an attempt times
  out, it is abandoned: a browser that arrives later is closed, and its
  stamps no longer touch the request-phase record. The request still records
  when it was answered. The next browser command starts a fresh acquisition.
  A daemon that stops abandons every attempt in flight, closes each late
  browser when it arrives, and exits. The command waiting on that attempt
  gets no answer; its connection ends with the daemon, as before.
- **Tests.** A fake browser that can slow down or wedge only its first
  launches and contexts. New tests cover a wedged page setup, a spent budget,
  a late abandoned launch that leaves the next command's browser alone, a
  stop during a slow launch, and the request-phase report of a timed-out
  cold start. The design-automation unit lane's case floor rises from 204 to
  216.
- **Meta.** The plan records Phase 3, the macOS cold-start evidence from
  PR #350, the coordinator's acceptance of Phase 3's decisions, a residual
  and an open point for Phase 5.

## Behaviour visible to users

- **The wall clock now starts once the page is ready**, not once Chromium
  has launched. It now covers only the operation. Page setup counts against
  the acquisition budget.
- As a result, a stalled page setup now gets the **retryable**
  `browser-acquisition-timeout` after the acquisition budget (180 s by
  default), and the daemon keeps running. Before, it got the fatal
  `wall-clock-exceeded` at the backstop (300 s + 2 s), and the daemon
  stopped. `wall-clock-exceeded` still fires under the same condition; only
  the moment its clock starts has moved.
- A launch that stalls now gets the same typed, retryable error at the
  budget, instead of Playwright's launch timeout as an `internal-error`.

## macOS cold-start evidence (from PR #350)

In PR #350's CI run 52077579753 (`macos-latest`), every browser test
printed a `# cold start` line:

- The first browser test, `links names the current page`, took 7.3 s:
  3.4 s to load playwright-core, 2.8 s to launch Chromium and 1.1 s to set
  up the page.
- The worst, `a header declared without a location warns and strips`, ran
  while the other integration lanes were busiest. It took 12.0 s, of which
  9.45 s was loading playwright-core.
- On that runner, loading playwright-core is the largest part of every cold
  start, and it is the part that grows under contention. Phase 4's warm-up
  and Phase 5's attribution must therefore cover the playwright-core load,
  not only Chromium's launch. The plan records this as an open point for
  Phase 5.

Every one of those cold starts was well within the 180 s default, so this
PR changes no passing run.

## Known residuals

- Two overlapping cold commands on one daemon each run their own
  acquisition, as before. The budget bounds each one, but this PR does
  nothing else about the overlap.
- An abandoned browser whose `close()` never settles has no bound. This was
  accepted during the plan review.

## Verification

- `mise run fix && mise run check` exits 0.
- Bare `mise run` exits 0.
- The runtime lane passed its 39 cases three times in a row, taking 13.4,
  14.9 and 13.1 s by the runner's own count.

## References

- Work item: `meta/work/drafts/draft-adaz61-stop-the-design-automation-daemon-tests-timing-out-on-macos.md`
- Plan (this PR is Phase 3; see D10): `meta/plans/2026-12-27-draft-adaz61-design-automation-daemon-macos-timeouts.md`
- PR 1: #350
