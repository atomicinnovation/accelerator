---
type: "pr-description"
id: "345"
title: "[draft-p8yba0] Count the design-automation daemon's idle time from its last activity"
date: "2026-12-26T15:53:28+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "draft-p8yba0"
parent: "work-item:draft-p8yba0"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/345"
pr_number: 345
tags: ["design-automation", "playwright-daemon", "flakes", "macos"]
revision: "d55a9661872ccb7c34d0f78ce10c45c9ccb9f879"
repository: "accelerator"
last_updated: "2026-12-26T18:00:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [draft-p8yba0] Count the design-automation daemon's idle time from its last activity

## Summary

`test:integration:design-automation` fails intermittently on `macos-latest`
with `socket hang up`, `daemon-stopping` or an empty error result, in a
different subtest each time. The cause is the Playwright daemon's idle timer:
it was armed when a request arrived and kept running while the request was
served, so any command that outlasted the idle budget (a cold start on a
contended runner takes longer than the suites' 10 s) lost its daemon
mid-command. The daemon now never stops as idle while a request is in flight,
and counts idle time from its last activity. Production has the same defect at
its 600 s budget, so the daemon is fixed rather than the tests' budgets raised.

## Changes

- **The idle timer** (`lib/daemon.js`). A request is accepted once it passes
  authentication, and is in flight until its response or its connection
  closes, whichever comes first, counted exactly once (a pipelined request's
  queued response never closes if the connection drops). The timer is disarmed
  while any request is in flight and armed, when the last one ends, for the
  budget remaining since the daemon's last activity, measured on a monotonic
  clock and clamped to the longest delay a timer accepts, with a re-check on
  firing so the stop never lands before the budget has passed. Signal and
  `daemon-stop` shutdowns are unchanged.
- **A wall-clock backstop per blocking command.** Each blocking command now
  has its own backstop, started once Chromium has launched, so it also bounds
  the context, page and interception setup after the launch. No command can
  cancel another's, so while blocking commands are in flight the daemon stops
  no later than the oldest one's backstop. Previously one shared timer meant an
  overlapping command could cancel an earlier one's backstop, which, with idle
  disarmed in flight, would have left a hung command unbounded.
- **The stop record.** `server-stopped.json` also records
  `shutdown_began_at_ms`, `last_activity_at_ms`, `idle_ms` and
  `requests_in_flight`, so any future idle stop can be judged from the record
  alone. `PROTOCOL.md` documents every field and gains a "Daemon Lifetime"
  section stating what bounds a running command, with the inherited
  Playwright and Node defaults, and the abandoned-client case. A `wall-clock`
  record's `requests_in_flight` includes the overrun command, so it is at
  least 1.
- **Deterministic tests** (`lib/daemon-lifetime.test.js`, unit lane). Fifteen
  tests fork the real daemon against a new fake browser
  (`playwright-that-evaluates-in-node`) whose launch can be delayed and whose
  evaluations take exactly as long as asked; closing it rejects running
  evaluations, as Playwright does, and whose context setup can be made to
  wedge. They cover overlapping blocking commands under the backstop, a wedged
  setup, pipelined requests on a dropped connection, refused requests, an
  oversized idle budget and overlapping requests returning to idle. Lower
  bounds compare times the daemon records itself, so contention can only
  delay them.
- **Two runtime tests given a timeout of their own**
  (`daemon-runtime.test.js`). The tests that let a navigation through to the
  dead link-local address passed only because the idle timer killed the daemon
  mid-navigation; they now run with a 5000 ms wall-clock budget and assert the
  connection failure itself. They redirect to `169.254.0.1:65000`, which
  nothing serves, rather than `169.254.169.254`: GitHub's Ubuntu runners answer
  there with their cloud metadata service, so the navigation succeeded. One of
  them,
  "two navigations on one daemon are judged under their own allowances", is a
  known intermittent failure, likely from the same cause.
- **Launcher fixture** (`cli/design-adapters`). The launcher only removes a
  previous daemon's record before a spawn and never parses it; its test now
  removes a record in the new shape.
- **Lane floors** (`tasks/test/unit.py`): 12 suites, 133 cases.

## Context

- Work item: `meta/work/drafts/draft-p8yba0-stop-the-design-automation-daemon-runtime-tests-dropping.md`
  (trimmed on 2026-12-26 to the fix: the repeat workflow, CI load campaigns,
  outbound-request checker and two-merge split were dropped).
- Research: `meta/research/codebase/2026-12-26-draft-p8yba0-design-automation-daemon-idle-timer.md`
- Plan, with its Decision Log (D1–D9): `meta/plans/2026-12-26-draft-p8yba0-design-automation-daemon-idle-timer.md`
- Plan review (COMMENT after two passes): `meta/reviews/plans/2026-12-26-draft-p8yba0-design-automation-daemon-idle-timer-review-1.md`
- PR review (COMMENT), addressed in this branch: `meta/reviews/prs/345-review-1.md`.
  Its structural items (an idle-lifetime object with an injected clock,
  concurrent cold starts launching two browsers, an unknown command acquiring
  the browser without a backstop) are follow-ups on the work item.
- Validation (pass): `meta/validations/2026-12-26-draft-p8yba0-design-automation-daemon-idle-timer-validation.md`
- Not yet synced to Linear: the tracker's token command timed out, so the item
  is still a local draft.

## Testing

- [x] Red first: against the daemon with the stop record but not the fix, the
      four acceptance tests and an overlapping-request test all failed (the
      cold start with `socket hang up`; the others with `internal-error:
      Target page, context or browser has been closed` instead of their
      result), and passed after it. The record's fields were likewise shown
      absent before they were added.
- [x] Review fixes red first: the overlapping-backstop, wedged-setup,
      pipelined-drop and oversized-budget tests each failed before their fix
      (no stop record, or a `TimeoutOverflowWarning` spin). The refused-request
      and overlap-to-idle guards were shown to fail against a deliberately
      broken daemon.
- [x] `mise run test:unit:design-automation`: 133 passed, 0 skipped.
- [x] `mise run test:integration:design-automation`: 39 passed, 0 cancelled.
- [x] `mise run test:unit:cli --filter 'test(clearing_the_stop_reason_removes_a_previous_daemon_s_record)'`
- [x] `mise run build-system:check` and the corpus check
      `mise run test:unit:cli --filter 'test(this_repositorys_own_corpus_is_clean)'`
- [x] The bare `mise run` exits 0.
- [x] Existing idle, backstop, cold-start and daemon-stop tests pass with their
      assertions unchanged.
- [ ] After merge: the next qualifying macOS `test:integration` jobs (pull
      requests, `main` or CI experiments) show no daemon socket hang-up or
      premature idle stop. Recorded on the work item later; it does not block
      the merge.

## Notes for Reviewers

- The trade-off worth checking is in `PROTOCOL.md` "Daemon Lifetime": the idle
  budget no longer limits a running command. Each blocking command is bounded
  by its own wall-clock backstop, launching Chromium by Playwright's launch
  timeout (180 s, inherited), and an authenticated client stalled mid-body by
  Node's request timeout (300 s, inherited).
- A client that abandons a running command ends its request at once; the idle
  period then starts while the browser may still be working, and the idle stop
  closes it.
- The commit order keeps each commit green: the stop record first, then the
  runtime tests' own timeout, then the fix.
