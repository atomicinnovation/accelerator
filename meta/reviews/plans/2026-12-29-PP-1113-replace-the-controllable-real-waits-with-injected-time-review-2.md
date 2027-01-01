---
type: "plan-review"
id: "2026-12-29-PP-1113-replace-the-controllable-real-waits-with-injected-time-review-2"
title: "Plan Review: Replace the Controllable Real Waits in the Design-Automation Unit Suites with Injected Time Implementation Plan"
date: "2027-01-01T10:58:18+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-29-PP-1113-replace-the-controllable-real-waits-with-injected-time"
relates_to: ["plan-review:2026-12-29-PP-1113-replace-the-controllable-real-waits-with-injected-time-review-1"]
reviewer: "Toby Clemson"
verdict: "REVISE"
lenses: ["architecture", "code-quality", "test-coverage", "correctness"]
review_number: 2
review_pass: 1
tags: []
last_updated: "2027-01-01T10:58:18+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Replace the Controllable Real Waits in the Design-Automation Unit Suites with Injected Time Implementation Plan

**Verdict:** REVISE

One brief pass over the plan as corrected against `main` at `afa9e0ff`,
with a new phase that cures a flake. The two seams are sound and
production does not change. The test side had eight major defects. All are
settled in the plan, as listed below. No second pass was run.

Review 1's finding about thin windows for a signal came back in two new
places. Its other findings did not recur.

### Cross-Cutting Themes

- **A stopped clock also stops the start-up budget** (flagged by:
  architecture, code-quality, test-coverage, correctness). A daemon that
  hangs in start-up would lose its named failure and could be left
  running.
- **A fast clock can outrun a real daemon** (flagged by: test-coverage,
  correctness). SIGTERM and SIGKILL could arrive together.

### Tradeoff Analysis

- **One clock or two:** architecture and code-quality prefer a clock that
  is advanced and another that is paused. The limit on a hung start-up
  needs both in one supervision, so the plan keeps one clock and refuses
  an advance while it runs on.

### Findings

#### Major

- 🟡 **Architecture, Code Quality, Test Coverage, Correctness**: Stopping
  the clock also disables the start-up budget.
  **Location**: Phase 4.
  **Settled**: the fixture limits each hold in real time and then lets the
  supervisor fail the start-up by name. A fourth fixture test pins it.
- 🟡 **Correctness**: Two named mutations leave their cases green, because
  the fake browser answers a plain value even when it is closed.
  **Location**: Phase 5.
  **Settled**: both cases end with `evaluation(0)`, and the first asserts
  that nothing was closed.
- 🟡 **Test Coverage, Correctness**: The wedged-shutdown cases no longer
  prove that the daemon was wedged.
  **Location**: Phase 6.
  **Settled**: they wait for the browser's `close` before the grace, and
  must fail without the switch that wedges it.
- 🟡 **Test Coverage, Correctness**: "Still alive at 4999" cannot see an
  early kill, because an unreaped process looks alive.
  **Location**: Phase 6.
  **Settled**: a real 100 ms before the check, and a second mutation at
  4000 ms.
- 🟡 **Test Coverage**: The new start-up tests leave 500 ms for a real
  command.
  **Location**: Phase 4.
  **Settled**: no test needs an answer inside its deadline.
- 🟡 **Test Coverage**: The forced-exit ordering test needs SIGTERM to land
  within 2.7 s.
  **Location**: Phase 2.
  **Settled**: the fake browser signals its own process as the launch
  begins.
- 🟡 **Code Quality, Architecture**: `manualClock` combines two clocks and
  leaves their interaction open.
  **Location**: Phase 3.
  **Settled**: see the tradeoff above.
- 🟡 **Code Quality**: The `withTmpDir` instructions are unclear about
  order and ownership.
  **Location**: Phase 8.
  **Settled**: the order, the owner, the one direct fork and the new name
  are stated.

#### Minor

- 🔵 **Correctness**: The deadline test can pass before the clock exists.
  **Settled**: `assertRejectsExactlyAt` asserts that the rejection has
  already happened.
- 🔵 **Code Quality**: The exact-bound check has no shared helper.
  **Settled**: the same helper.
- 🔵 **Correctness**: The refusal message cannot name `NaN`.
  **Settled**: `inspect` renders the value.
- 🔵 **Correctness**: The overrun case's mutation times out before it
  counts a fork.
  **Settled**: the case waits for the body's end or a first fork.
- 🔵 **Code Quality**: Two test names claim a kill that never happens.
  **Settled**: renamed.
- 🔵 **Architecture**: Two phase dependencies are wrong.
  **Settled**: Phase 4 waits for the other correction, and Phase 6 needs
  Phase 3 alone.
- 🔵 **Architecture**: The manual clock runs the start-up poll in real
  time.
  **Accepted**: PP-1113 asks for the poll to come from the clock. The
  exception is stated in the contract.
- 🔵 **Test Coverage**: One departure from a criterion is not recorded.
  **Settled**: recorded in "Differences from the work item".

#### Suggestions

- 🔵 **Architecture**: Only notes hold the order of the two graces in the
  nested suite.
  **Settled**: the constant's name says it.

### Strengths

- ✅ `budgetFrom` with its ceiling at its default enforces "may only
  shorten" in production code.
- ✅ The clock carries the monotonic reading that `DaemonDeadline` needs
  and no time of day, so a diagnosis cannot be faked.
- ✅ Start-up is taken off the clock in separately named fixture
  functions, so production's deadline does not change.
- ✅ Each conversion names its mutation, its ordering and its slack.

### Recommended Changes

All were made; see "Settled" above.

## Per-Lens Results

### Architecture

**Summary**: the seams suit their process boundaries. One major, three
minor findings and one suggestion.

### Code Quality

**Summary**: the production seams are small and well placed. Three major
and two minor findings, all in the test fixtures.

### Test Coverage

**Summary**: the conversions are well specified. Four major and two minor
findings, mostly about new tests that a starved runner could fail.

### Correctness

**Summary**: the clock design, the counts and the line references hold.
Three major and three minor findings.

---
*Review generated by /accelerator:review-plan*
