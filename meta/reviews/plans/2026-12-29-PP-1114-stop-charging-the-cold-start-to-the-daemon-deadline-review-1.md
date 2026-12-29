---
type: "plan-review"
id: "2026-12-29-PP-1114-stop-charging-the-cold-start-to-the-daemon-deadline-review-1"
title: "Plan Review: Stop Charging a Daemon Test's Cold Start to Its Deadline Implementation Plan"
date: "2026-12-29T23:50:00+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-29-PP-1114-stop-charging-the-cold-start-to-the-daemon-deadline"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "correctness", "test-coverage", "documentation"]
review_number: 1
review_pass: 4
tags: []
last_updated: "2026-12-29T23:54:23+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Stop Charging a Daemon Test's Cold Start to Its Deadline Implementation Plan

**Verdict:** REVISE

The approach sits at the right seam (mechanism in the supervisor behind a
default that changes nothing, policy in `daemonTest`) and follows the
daemon's own rule for its first command. But the credit logic had a gap
that would move the flake from `cold-start` to `command`, several red-first
claims would have gone red for the wrong reason, and the README wording
misstated when a hung cold start fails.

### Cross-Cutting Themes

- **The cold-start credit drops to zero once page setup finishes but
  before the command answers** (flagged by: correctness, code-quality,
  test-coverage) — two half-owners of one quantity; no test covered the
  window.
- **Red-first steps red for the wrong reason** (flagged by: correctness,
  test-coverage) — today's `{ test } = { test: nodeTest }` makes the fixture
  throw, and importing a missing export is a link error.
- **What the bound means** (flagged by: documentation, architecture) — the
  rule failed a hung cold start at deadline plus bound, not once the cold
  start had spent the bound; its relation to the daemon's 180 s budget was
  unstated.

### Tradeoff Analysis

- **Detection speed vs flake resistance**: a 32 s bound delays a hung
  cold start's failure; passed back to the user (questions file Q1).

### Findings

#### Major

- 🟡 **Correctness / Code Quality / Test Coverage**: A finished cold start stops being credited while its own request's command is still running
  **Location**: Phase 1, The supervisor
- 🟡 **Architecture**: Deadline arithmetic embedded in the imperative supervisor and coupled to file I/O
  **Location**: Phase 1, The supervisor
- 🟡 **Test Coverage**: The 'command after a cold start' upper bound lets a supervisor that credits the full bound pass
  **Location**: Phase 1, Failing tests
- 🟡 **Test Coverage**: Two Phase 3 red-first claims go red for a different reason
  **Location**: Phase 3, Failing tests
- 🟡 **Test Coverage**: No test exercises the default bound reaching the supervision
  **Location**: Phase 3, declaration test
- 🟡 **Test Coverage**: A 1000 ms deadline leaves no room for start-up
  **Location**: Phase 3, the 500 ms case
- 🟡 **Test Coverage**: AC2's evidence and its 'before the node --test timeout' are not asserted for a hung cold start
  **Location**: Phases 1 and 3
- 🟡 **Documentation**: Planned README wording misstates when an over-long cold start fails
  **Location**: Phase 3, Documentation

#### Minor

- 🔵 **Architecture**: Supervisor bound and daemon acquisition budget not related
- 🔵 **Architecture**: Bound per supervision, domain reasoning per daemon
- 🔵 **Code Quality**: Mixed metaphors (paid, uncharged, bound, allowance)
- 🔵 **Code Quality**: `DaemonDeadlinePassed` grows positional arguments and message branches
- 🔵 **Code Quality**: Guard regex duplicates `_TEST_DECLARATION_CALL`; scans comments
- 🔵 **Correctness**: Declared-suite daemon count not updated
- 🔵 **Correctness**: Parallel cold starts summed
- 🔵 **Correctness**: 'Test body overran' message ignores the extension
- 🔵 **Test Coverage**: Guard misses aliases and `.only`; wiring untested
- 🔵 **Test Coverage**: Within-bound cases do not confirm the slow cold start happened
- 🔵 **Test Coverage**: Concurrent request overwriting the record
- 🔵 **Documentation**: Warm-up paragraph stale; 'daemon deadline' undefined; duplicate opening sentence

#### Suggestions

- 🔵 **Architecture**: Ship the guard as its own phase
- 🔵 **Code Quality**: Keep the bound in `config`, not the runner-injection argument
- 🔵 **Correctness**: New cases outlive `CASE_TIMEOUT_MS`
- 🔵 **Test Coverage**: Automate the README/code match and the floor
- 🔵 **Documentation**: Do not hard-code 32 s before the evidence

### Strengths

- ✅ Mechanism and policy separated; bound `0` preserves every current caller.
- ✅ Follows the daemon's own rule of keeping the cold start out of a command's budget.
- ✅ Credit measured from the daemon's own stamps on one clock.
- ✅ Red-first throughout; daemon-recorded lower bounds and contention headroom.
- ✅ No comments in the code sketches; CHANGELOG correctly untouched.

### Recommended Changes

1. Credit a request's cold start from its record whatever its phase, via a pure `coldStartSpentMs`, and move the arithmetic to a pure `DaemonDeadline` module with instant tests.
2. Fail once a cold start has spent the bound; cap per daemon; state the ordering with the 180 s budget.
3. Plumb the bound with value `0` first, so the fixture cases go red for the right reason; exercise the default bound; drop the 1000 ms case; assert the evidence and the absence of `timed out after`.
4. Tighten the command-after-cold-start upper bound to the cold start spent; give new cases their own timeouts; confirm slow cold starts happened.
5. Split the guard into its own phase; refuse a `node:test` import and a bound override; test it over the real files.
6. Rewrite the README passage around a defined daemon deadline; fix the warm-up paragraph; automate the README/code match.

## Per-Lens Results

### Architecture

**Summary**: Right seam and precedent; arithmetic tangled with I/O; two layered limits unrelated; bound per supervision.

### Code Quality

**Summary**: Small and comment-free; credit split across two sources; mixed vocabulary; guard regex duplicated.

### Correctness

**Summary**: Re-arming loop sound; credit gap after page-ready; stale daemon count; wrong-reason red; parallel overcount; message accuracy.

### Test Coverage

**Summary**: Red-first and convention-following; window after cold start untested; loose upper bound; default bound path untested; flaky 1 s deadline; AC2 evidence unasserted.

### Documentation

**Summary**: README update planned and checked; wording misstated the failure time; warm-up and deadline wording stale.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-29T23:54:23+00:00

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 Credit dropped after page setup — Resolved (`coldStartSpentBy` reads the request's own record whatever its phase)
- 🟡 Arithmetic tangled with I/O — Resolved (pure `daemon-deadline.js`)
- 🟡 Loose command-after-cold-start bound; wrong-reason reds; default bound untested; 1000 ms deadline; AC2 evidence — Resolved
- 🟡 README misstated the failure time — Resolved
- 🔵 Remaining pass-1 minors — Resolved, except concurrent requests to one daemon (declared out of scope)

### New Issues Introduced
- 🟡 **Architecture**: per-daemon extension could outgrow the single bound added to the `node --test` timeout
- 🟡 **Code Quality**: "in progress" mixed running and finished cold starts
- 🟡 **Correctness**: warm record and remembered/pending merge unspecified
- 🟡 **Test Coverage**: no assertion telling a failure at the bound from one at deadline plus bound; page-ready window case tight

### Assessment
Revised: one cap per supervision; `{ spentMs, running }`; explicit answered-plus-pending list; `ColdStartOutlastedItsBound`; re-timed cases.

## Re-Review (Pass 3) — 2026-12-29T23:54:23+00:00

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 All five pass-2 majors — Resolved

### New Issues Introduced
- 🟡 **Correctness**: a bound shorter than the deadline was only enforced at the deadline
- 🟡 **Correctness**: a cold start finishing between checks left the extended deadline unenforced
- 🟡 **Test Coverage**: the credit-keeping case overran its own extended deadline

### Assessment
Revised: first check armed with `nextCheckInMs([], startedAtMs)`, a 250 ms check while a cold start runs, re-timed credit-keeping case.

## Re-Review (Pass 4) — 2026-12-29T23:54:23+00:00

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 All three pass-3 majors — Resolved (timelines worked through for start-up of 0.3-1.5 s)

### New Issues Introduced
- 🟡 **Test Coverage**: the bound-3000 case passed even with the first check at the deadline — fixed after the pass (arrival before `DEADLINE_MS`)
- 🟡 **Test Coverage**: the "began launching" evidence assertion left out the load time — fixed after the pass (matches either sub-stage)
- 🔵 1 ms polling once the bound is spent; microtask order stated backwards; abandoned acquisition read as running; fixture rationale; bound-12000 upper bound — all fixed after the pass

### Assessment
No open major findings. Ready to implement, subject to the questions passed back (bound size, Chromium launch log, PP-1022 gate).
