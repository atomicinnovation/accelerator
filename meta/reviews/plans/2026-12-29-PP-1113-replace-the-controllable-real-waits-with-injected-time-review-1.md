---
type: "plan-review"
id: "2026-12-29-PP-1113-replace-the-controllable-real-waits-with-injected-time-review-1"
title: "Plan Review: Replace the Controllable Real Waits in the Design-Automation Unit Suites with Injected Time Implementation Plan"
date: "2026-12-29T23:58:00+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-29-PP-1113-replace-the-controllable-real-waits-with-injected-time"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "compatibility"]
review_number: 1
review_pass: 2
tags: []
last_updated: "2026-12-30T00:30:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Replace the Controllable Real Waits in the Design-Automation Unit Suites with Injected Time Implementation Plan

**Verdict:** REVISE

The seams are well chosen. Env configuration goes to the forked daemon
and options to the in-process supervisor. `budgetFrom` with its ceiling
set to the default means an injected value can only shorten. A clock per
supervision avoids `mock.timers`. The test side has real defects, though:

- The daemon.test.js teardown helper hangs.
- One named mutation cannot fail its case.
- One test cannot work on a manual clock, and two others cannot be red
  first.
- Nothing checks that the injected graces are actually armed.
- Some values thin margins the plan says it keeps.

### Cross-Cutting Themes

- **`stopped(child)` hangs for daemons that have already exited**
  (flagged by: code-quality, test-coverage, correctness).
- **The manual clock against a real child's start-up and the kill
  grace** (flagged by: architecture, test-coverage, correctness). The
  diagnosis test cannot start a daemon. With a manual clock the kill
  grace never fires.
- **Red-first claims that cannot hold** (flagged by: test-coverage,
  correctness). Two Phase 3 tests already pass today. A missing ESM
  export fails the whole file to load.
- **Thinned margins** (flagged by: test-coverage, correctness):
  - the launch-timeout case's 500 ms budget;
  - the 300 ms fake delays that SIGTERM must land inside;
  - the fast-cold-start sleep timed from the test's `sentAt`.
- **Naming the 3000 ms value and the resolver** (flagged by:
  architecture, code-quality). The plan calls it a "shutdown grace" but
  the work item says "forced-exit grace". `shutdownGracesFrom` also
  returns the backstop grace.

### Tradeoff Analysis

- **Recording the graces in state files vs testing the ordering**:
  recording proves only what the daemon reports, not what it arms. An
  ordering test inside the daemon proves the timers themselves and needs
  no protocol change. Recommendation: test the ordering and drop the new
  record fields.

### Findings

#### Major

- 🟡 **Test Coverage**: No test fails if the daemon records the injected
  grace but arms the defaults.
  **Location**: Phase 2.
- 🟡 **Test Coverage**: A 300 ms fake delay leaves little room for
  SIGTERM to land inside the launch or load.
  **Location**: Phase 4.
- 🟡 **Test Coverage / Correctness**: The launch-timeout case's 500 ms
  budget becomes the only guard on its load.
  **Location**: Phase 7.
- 🟡 **Code Quality / Test Coverage / Correctness**: `stopped(child)`
  hangs on daemons that have already exited, and its assertion in
  `finally` masks the body's failure.
  **Location**: Phase 7.
- 🟡 **Test Coverage / Correctness / Architecture**: The diagnosis test
  cannot start a daemon on a manual clock, and two Phase 3 tests cannot
  be red first.
  **Location**: Phase 3.
- 🟡 **Correctness**: "descendantsOf returns only the first generation"
  cannot fail the browser-processes case, because the group kill takes
  the helper anyway.
  **Location**: Phase 5.
- 🟡 **Architecture**: The SIGKILL grace sits on the replaceable clock
  and outlives the supervision, so a manual-clock case can leak a
  daemon.
  **Location**: Phase 3.
- 🟡 **Architecture**: The ordering between the forced exit and the
  SIGKILL grace is never stated. The nested declared run would invert
  it.
  **Location**: Phase 6.
- 🟡 **Compatibility**: PROTOCOL.md has no `server-info.json` field table
  to extend.
  **Location**: Phase 2.

#### Minor

- 🔵 **Code Quality / Test Coverage**: `manualClock` has no tests of its
  own.
- 🔵 **Code Quality / Architecture**: The resolver's name and the
  3000 ms value's name drift.
- 🔵 **Code Quality**: The validation error message and the validator's
  name.
- 🔵 **Code Quality**: The grace-above-delay invariant is stated only in
  prose.
- 🔵 **Code Quality**: `settle` collides with the supervisor's own
  vocabulary.
- 🔵 **Code Quality**: The fate of the wall-clock grace's rationale
  comment is not stated.
- 🔵 **Test Coverage / Correctness**: The fast-cold-start sleep is timed
  from `sentAt`.
- 🔵 **Test Coverage**: The shortened delays cut the slack each mutation
  needs (abandoned launch, overlapping request).
- 🔵 **Test Coverage**: `grep -c` cannot count asserts per case.
- 🔵 **Test Coverage**: No test checks that the start-up poll and timer
  clearing go through the injected clock.
- 🔵 **Correctness**: `info.wall_clock_grace_ms` is unreachable from the
  case. The diff criterion contradicts the backstop case.
- 🔵 **Correctness**: Two mutations fail by hanging and leak daemons.
- 🔵 **Compatibility**: Test-only variables have no stability statement.
- 🔵 **Compatibility**: `superviseDaemons` can now throw synchronously.
- 🔵 **Compatibility**: The clock interface is defined only as "the
  global signatures".
- 🔵 **Architecture**: The clock and the grace leak into declared tests
  through the config spread.
- 🔵 **Architecture**: There are two sources of truth for the wall-clock
  grace in the tests.

#### Suggestions

- 🔵 **Compatibility**: An ambient `process.env` can shorten the graces
  for the real-timing set.
- 🔵 **Compatibility**: There is no CHANGELOG decision.
- 🔵 **Correctness**: Specify how `manualClock` clears handles of the
  other kind and handles timers armed during an advance.
- 🔵 **Test Coverage**: Bounds read from the daemon's own report.

### Strengths

- ✅ The configuration follows the process boundary, and no new channel
  is invented. The launcher's allowlist keeps the variables out of
  production.
- ✅ "Ceiling equals default" means an injected value can only shorten.
- ✅ A clock per supervision, never `mock.timers`.
- ✅ Every converted case has a named mutation and a recorded red run.
- ✅ The three acquisition-budget cases are re-classified, not
  shortened.
- ✅ The idle-bound conversions keep a clear margin over their idle
  budgets.

### Recommended Changes

1. **Replace the record fields with in-daemon ordering tests for each
   grace** (addresses: graces not checked as armed; no server-info
   table; bounds read from the daemon's report).
2. **Own every child in `withTmpDir`, with its exit captured at fork**
   (addresses: `stopped(child)` hangs).
3. **Redesign the Phase 3 tests** (addresses: diagnosis test; red-first
   claims; poll and clear on the clock; `manualClock` untested):
   - characterisation plus mutation for the no-clock test;
   - the diagnosis stamp pinned on a real-timer supervision;
   - `manualClock` tested first.
4. **Keep the margins** (addresses: the 300 ms delays; the launch-timeout
   budget; the fast-cold-start sleep; the mutation slack):
   - delays of at least 1000 ms with grace = delay + 700;
   - the launch-timeout budget kept at 2500;
   - the sleep timed from the daemon's receipt stamp;
   - each case's slack stated.
5. **State the grace ordering invariant and the manual-clock invariant**
   (addresses: the ordering is never stated; the kill grace outlives
   the supervision; mutations that hang).
6. **Fix the named mutation for the browser-processes case.**
7. **Align the names, the validation contract and the documentation**
   (addresses: naming; the validator; the sync throw; the stability
   statement; the clock contract; the CHANGELOG; ambient env).

## Per-Lens Results

### Architecture

**Summary**: The seams respect the existing boundaries. The risks are
three: one clock drives both the start-up poll and the kill grace, the
grace ordering is unstated, and there are naming and cohesion points.

**Findings**: 3 major, 3 minor, 1 suggestion (as above).

### Code Quality

**Summary**: The production seams are small and well shaped. The risks
are in the test-side designs (`stopped(child)`, `manualClock`) and in
naming.

**Findings**: 1 major, 6 minor, 1 suggestion.

### Test Coverage

**Summary**: The test-first discipline is serious. The gaps are that the
wiring is not checked, margins are thinned, two tests cannot be red, and
the helper hangs.

**Findings**: 5 major, 6 minor, 1 suggestion.

### Correctness

**Summary**: The timing arithmetic mostly holds. There are five real
defects: the helper hang, one mutation that cannot fail, the diagnosis
test on a manual clock, red-first claims, and the launch-timeout budget.

**Findings**: 4 major, 4 minor, 2 suggestions.

### Compatibility

**Summary**: The changes are additive and safe for every consumer. The
gaps are the missing `server-info.json` table, test variables appearing
in the v1 contract, and the synchronous throw.

**Findings**: 1 major, 3 minor, 2 suggestions.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-30T00:30:00+00:00

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Test Coverage**: No test fails if the daemon records the grace but arms the defaults — Resolved (in-daemon ordering tests, both verified red under today's defaults)
- 🟡 **Test Coverage**: 300 ms delays thin the SIGTERM ordering — Resolved (1000 ms delays, forced exit delay + 700)
- 🟡 **Test Coverage / Correctness**: Launch-timeout budget becomes the only guard — Resolved (budget kept at 2500)
- 🟡 **Code Quality / Test Coverage / Correctness**: `stopped(child)` hangs — Resolved (`withTmpDir` owns its forks, with exit captured at fork)
- 🟡 **Test Coverage / Correctness / Architecture**: Diagnosis test and red-first claims — Resolved
- 🟡 **Correctness**: Mutation that cannot fail the browser-processes case — Resolved
- 🟡 **Architecture**: Kill grace on the manual clock outlives the supervision — Resolved after pass-2 edits (`t.after` reaping, pids taken from `handOffIdentity`)
- 🟡 **Architecture**: Grace ordering unstated — Resolved after pass-2 edits. The invariant is stated, and `suite.js` gets only the SIGKILL grace, with the reason the order cannot invert recorded
- 🟡 **Compatibility**: No `server-info.json` table — Resolved (no state-file fields are added)
- All minor findings and suggestions — Resolved or recorded as follow-ups. The only exception is the ambient-env guard, which covers the measurement runs only (accepted)

### New Issues Introduced
- 🟡 **Correctness**: Clean-up in `finally` cannot run when an awaited promise never settles — fixed in pass 2 (`execFile` timeout; `t.after`)
- 🟡 **Compatibility**: A forced-exit grace in `suite.js` breaks the item's fixture exception — fixed in pass 2 (removed)
- 🔵 **Code Quality**: The `withTmpDir` signature drops `dir` — fixed
- 🔵 **Correctness**: Red-run rationale for the forced-exit ordering test — fixed
- 🔵 **Test Coverage**: Loose `clock` filter; floors — fixed (distinctive prefix; suite floor 21 → 22; case floor kept at 231)
- 🔵 **Test Coverage**: Idle-timer case timeout — fixed
- 🔵 **Code Quality**: Validator name hides the clamp — fixed (`sigkillGraceWithinItsDefault`)

### Assessment
No finding above minor remains open. The plan is ready to implement once
PP-1107 merges, subject to the pass-back questions.
