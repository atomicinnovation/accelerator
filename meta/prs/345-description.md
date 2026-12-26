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
last_updated: "2026-12-26T15:53:28+00:00"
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

- **The idle timer** (`lib/daemon.js`). A request is in flight from
  authentication until its response closes (answered, or its client gone). The
  timer is disarmed while any request is in flight and armed, when the last one
  ends, for the budget remaining since the daemon's last activity, with a
  re-check on firing so the stop never lands before the budget has passed by
  the daemon's own clock. Wall-clock, signal and `daemon-stop` shutdowns are
  unchanged.
- **The stop record.** `server-stopped.json` also records
  `shutdown_began_at_ms`, `last_activity_at_ms`, `idle_ms` and
  `requests_in_flight`, so any future idle stop can be judged from the record
  alone. `PROTOCOL.md` documents every field and the new idle semantics,
  including what now bounds a running command (the wall clock, Playwright's
  launch timeout, the HTTP request timeout).
- **Deterministic tests** (`lib/daemon-lifetime.test.js`, unit lane). Ten
  tests fork the real daemon against a new fake browser
  (`playwright-that-evaluates-in-node`) whose launch can be delayed and whose
  evaluations take exactly as long as asked; closing it rejects running
  evaluations, as Playwright does. Lower bounds compare times the daemon
  records itself, so contention can only delay them.
- **Two runtime tests given a timeout of their own**
  (`daemon-runtime.test.js`). The tests that let a navigation through to the
  dead link-local address passed only because the idle timer killed the daemon
  mid-navigation; they now run with a 5000 ms wall-clock budget. One of them,
  "two navigations on one daemon are judged under their own allowances", is a
  known intermittent failure, likely from the same cause.
- **Launcher fixture** (`cli/design-adapters`). The launcher only removes a
  previous daemon's record before a spawn and never parses it; its test now
  removes a record in the new shape.
- **Lane floors** (`tasks/test/unit.py`): 12 suites, 128 cases.

## Context

- Work item: `meta/work/drafts/draft-p8yba0-stop-the-design-automation-daemon-runtime-tests-dropping.md`
  (trimmed on 2026-12-26 to the fix: the repeat workflow, CI load campaigns,
  outbound-request checker and two-merge split were dropped).
- Research: `meta/research/codebase/2026-12-26-draft-p8yba0-design-automation-daemon-idle-timer.md`
- Plan, with its Decision Log (D1–D9): `meta/plans/2026-12-26-draft-p8yba0-design-automation-daemon-idle-timer.md`
- Plan review (COMMENT after two passes): `meta/reviews/plans/2026-12-26-draft-p8yba0-design-automation-daemon-idle-timer-review-1.md`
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
- [x] `mise run test:unit:design-automation`: 128 passed, 0 skipped.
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

- The trade-off worth checking is in `PROTOCOL.md`: the idle budget no longer
  limits a running command. A blocking command is bounded by the wall clock,
  browser acquisition by Playwright's launch timeout, and an authenticated
  client stalled mid-body by Node's request timeout (300 s).
- A client that abandons a running command ends its request at once; the idle
  period then starts while the browser may still be working, and the idle stop
  closes it.
- The commit order keeps each commit green: the stop record first, then the
  runtime tests' own timeout, then the fix.
