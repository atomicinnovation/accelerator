---
type: "plan-validation"
id: "2026-12-26-draft-p8yba0-design-automation-daemon-idle-timer-validation"
title: "Validation Report: Design-Automation Daemon Idle Timer Implementation Plan"
date: "2026-12-26T15:49:21+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2026-12-26-draft-p8yba0-design-automation-daemon-idle-timer"
tags: ["design-automation", "playwright-daemon"]
last_updated: "2026-12-26T15:49:21+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Design-Automation Daemon Idle Timer Implementation Plan

### Implementation Status

✓ Phase 1: Record why and when the daemon stopped - Fully implemented
✓ Phase 2: Count idle time from the last activity - Fully implemented

### Automated Verification Results

✓ Phase-1 red run: `mise run test:unit:design-automation --filter 'records|last activity|still lets'`
  failed 5/5 before the daemon change (`requests_in_flight` and
  `last_activity_at_ms` absent: expected 1 or 0, got undefined) and passed 5/5
  after it.
✓ Phase-2 red run: `mise run test:unit:design-automation --filter 'outlasts|counts from|late request|overlapping'`
  against the phase-1 daemon failed 5/5: the cold start with `socket hang up`
  (`ECONNRESET`), the other four with `internal-error: Target page, context or
  browser has been closed` instead of `result: "done"`. All 5 passed after the
  fix.
✓ Unit lane: `mise run test:unit:design-automation` — `# pass 128`, 0 fail,
  0 skipped (floors 12 suites, 128 cases).
✓ Integration lane: `mise run test:integration:design-automation` —
  `# pass 39`, 0 fail, 0 cancelled (after the dead-host deviation below).
✓ Launcher test: `mise run test:unit:cli --filter 'test(clearing_the_stop_reason_removes_a_previous_daemon_s_record)'` — 1 passed.
✓ `mise run build-system:check` — exit 0.
✓ Corpus check: `mise run test:unit:cli --filter 'test(this_repositorys_own_corpus_is_clean)'` — 1 passed.
✓ Bare `mise run` — exit 0 (804 s), no formatter changes, no re-runs needed.
✓ Every active Decision Log anchor (D1–D9) appears on exactly one line of its
  file.

### Code Review Findings

#### Matches Plan:

- `lib/daemon.js`: `requestArrived(res)` straight after authentication,
  `requestEnded` on the response's `close`, idle timer disarmed while any
  request is in flight and armed for `idleBudgetRemaining()` when the last ends,
  with a re-check on firing; `resetIdle` and its arrival-time call are gone.
- `server-stopped.json` carries `shutdown_began_at_ms`, `last_activity_at_ms`,
  `idle_ms` and `requests_in_flight` beside the existing fields.
- The fake browser `playwright-that-evaluates-in-node` and the ten-test suite
  `lib/daemon-lifetime.test.js`, concurrent, with named allowances, explicit
  timeouts and inclusive bounds.
- PROTOCOL.md documents the stop record and the new idle semantics, including
  the bounds that replace idle for a running command.
- Existing idle, backstop, cold-start and daemon-stop tests unchanged and
  passing.

#### Deviations from Plan:

- `daemon-runtime.test.js`: the two tests that allow a navigation through to
  the dead link-local address (`allow_internal lets a link-local redirect past
  classification`, `two navigations on one daemon are judged under their own
  allowances`) timed out after the fix. They had passed only because the idle
  timer killed the daemon mid-navigation; on hosts where that connection never
  completes, `goto` otherwise waits the 300 s wall clock. They now run with a
  5000 ms wall-clock budget (Decision Log D9), committed ahead of the fix so
  each commit is green. This is also the likely cause of the work item's
  known intermittent failure of the two-navigations test.

#### Potential Issues:

- An authenticated client that stalls mid-body now keeps the daemon alive
  until Node's HTTP request timeout (300 s) rather than the idle budget;
  documented in PROTOCOL.md.
- A client that abandons a running command ends its request while the browser
  may still be working on it; the idle period then starts from the abandonment.
  Covered by a test and documented.

### Manual Testing Required:

1. Post-merge observation (does not block the merge):
   - [ ] The next qualifying macOS `test:integration` jobs (pull requests,
         `main` or CI experiments) show no daemon `socket hang up`,
         `daemon-stopping` or premature idle stop in
         `test:integration:design-automation`; list the runs on the work item.

### Recommendations:

- Record the post-merge observation on the work item, then close it.
- When the observation is recorded, note whether the two-navigations test's
  intermittent failure has stopped too.
