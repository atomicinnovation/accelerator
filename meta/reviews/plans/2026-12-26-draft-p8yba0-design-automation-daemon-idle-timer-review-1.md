---
type: "plan-review"
id: "2026-12-26-draft-p8yba0-design-automation-daemon-idle-timer-review-1"
title: "Plan Review: Design-Automation Daemon Idle Timer Implementation Plan"
date: "2026-12-26T15:07:54+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-26-draft-p8yba0-design-automation-daemon-idle-timer"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness"]
review_number: 1
review_pass: 2
tags: ["design-automation", "playwright-daemon"]
last_updated: "2026-12-26T15:24:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Design-Automation Daemon Idle Timer Implementation Plan

**Verdict:** REVISE

The plan is narrowly scoped and well sequenced: phase 1 adds the stop
diagnostics without changing behaviour and phase 2 changes only the idle-timer
wiring, with domain names and a single response-`close` hook that every lens
credited. Its weaknesses are in the proof rather than the fix: the fake
browser's no-op `close()` lets a phase-1 daemon still answer in-flight
commands, so two red runs race the forced exit; the signal test leaves a
request that will reject unhandled; the in-flight count's return to zero is
only tested on the happy path; and the trade of idle's lifetime bound for
correctness is not documented. Four major findings exceed the revise
threshold of three.

### Cross-Cutting Themes

- **Red runs are not deterministic** (flagged by: correctness, test-coverage)
  — with a no-op fake `close()`, a phase-1 idle stop leaves the evaluation
  running until the forced exit at budget + 3000 ms, exactly when the 5000 ms
  and 6000 ms commands finish.
- **The unawaited request in the signal test** (flagged by: correctness,
  test-coverage) — it will reject with a socket error after the test may have
  finished.
- **A client disconnect counts as an answer** (flagged by: architecture,
  correctness, code-quality) — `requestAnswered` and "last activity" also cover
  abandoned requests; the name and the stated invariant overclaim.
- **Idle lifetime as scattered closure state** (flagged by: architecture,
  code-quality) — suggestion to extract a module.
- **The stop record's shape** (flagged by: architecture, code-quality) — two
  time formats, no documented schema, and a Rust fixture that copies it.

### Tradeoff Analysis

- **Cohesion vs scope**: extracting an idle-lifetime module and a shared test
  harness would improve cohesion but widen a deliberately trimmed change and
  touch existing suites. Recommendation: keep the logic in `daemon.js` under
  its idle-timer section with domain-named functions, and give the new suite
  its own small harness.

### Findings

#### Major

- 🟡 **Correctness / Test Coverage**: Red runs are not deterministic: on a
  phase-1 daemon, in-flight evaluations still complete until the 3 s forced exit
  **Location**: Phase 2, Section 1; Phase 1, Section 1
  The fake's no-op `close()` keeps evaluations running past an idle shutdown;
  the 5000 ms and 6000 ms commands end at the forced exit's instant.
- 🟡 **Correctness**: The unawaited evaluate request will reject with a socket
  error after the test may already have finished
  **Location**: Phase 1, Section 2 — the signal test
  Unhandled, it surfaces as a failure against the file or a sibling test.
- 🟡 **Architecture**: Disarming idle while a request is in flight removes the
  idle bound on a stuck request, and the plan does not say so
  **Location**: Phase 2, Sections 2 and 3
  PROTOCOL.md justifies the idle budget as bounding an auth-bearing context's
  lifetime; after the fix a running command is bounded only by the wall clock,
  and browser acquisition only by Playwright's launch timeout.
- 🟡 **Test Coverage**: Nothing tests that the in-flight count returns to zero
  on the 400 and client-disconnect paths
  **Location**: Phase 2, Section 2; Key Discoveries
  A count stuck at 1 would leave the daemon alive forever with no failing test.

#### Minor

- 🔵 **Correctness**: Node timers are anchored to libuv's cached loop time, so
  idle lower bounds can be brought forward
  **Location**: Overview / Key Discoveries
- 🔵 **Correctness**: Registering the `close` listener at body end leaves
  windows where the in-flight count is wrong
  **Location**: Phase 1, Section 3
- 🔵 **Correctness / Architecture / Code Quality**: A client disconnect marks the
  request answered while its command is still running
  **Location**: Phase 1, Section 3
- 🔵 **Code Quality / Architecture**: Idle lifetime state is added as more
  variables captured inside `startDaemon`
  **Location**: Phase 1 #3, Phase 2 #2
- 🔵 **Code Quality**: New suite adds a fifth copy of the daemon test harness
  **Location**: Phase 1 #2
- 🔵 **Code Quality**: Timing bounds are unexplained numbers
  **Location**: Phase 1 #2, Phase 2 #1
- 🔵 **Code Quality**: The "not after shutdown" rule sits with one caller
  instead of in `armIdleTimer`
  **Location**: Phase 2 #2
- 🔵 **Architecture**: The stop record encodes the same moment twice, in two
  formats
  **Location**: Phase 1 #3
- 🔵 **Architecture**: `server-stopped.json` becomes a diagnostic contract with
  no documented schema
  **Location**: Phase 1 overview; Migration Notes
- 🔵 **Test Coverage**: No per-test timeouts are specified
  **Location**: Phase 1 #2, Phase 2 #1

#### Suggestions

- 🔵 **Test Coverage**: Neither condition on arming the timer is required by any
  test (overlapping requests; the shutdown guard)
- 🔵 **Test Coverage**: Set the case floor to the real `# pass` count
- 🔵 **Code Quality / Architecture**: The Rust fixture copies the daemon's record
  shape across the language boundary
- 🔵 **Correctness**: Use inclusive comparisons for same-millisecond bounds
- 🔵 **Code Quality**: Stop record mixes two time formats

### Strengths

- ✅ Phase 1 is behaviour-neutral and independently mergeable, and supplies the
  daemon-recorded times phase 2 measures.
- ✅ One response-`close` hook covers the normal, invalid-JSON and backstop
  paths without touching them.
- ✅ The backstop's answer-then-shutdown ordering was spotted.
- ✅ Counting requests in flight keeps the fix correct if requests overlap.
- ✅ Domain names (`armIdleTimer`, `requestsInFlight`, `lastActivityAt`) match
  the work item's terms; `armIdleTimer`/`disarmIdleTimer` mirror the wall-clock
  pair.
- ✅ Lower bounds use daemon-recorded times; the log-polled in-flight signal
  removes a guessed delay; the fake plugs into the existing fixture seam.
- ✅ Filters select exactly the new tests; floors move with their tests.

### Recommended Changes

1. **Make the fake browser's `close()` reject pending evaluations** (addresses:
   red runs not deterministic) — like Playwright's "Target page, context or
   browser has been closed", so a phase-1 idle stop deterministically yields
   `internal-error`; state the expected red failures accordingly.
2. **Settle the signal test's in-flight request explicitly** (addresses: the
   unawaited request) — keep it as `send(...).catch(error => error)` and await
   it before the test ends.
3. **Document the lifetime trade-off and the record** (addresses: idle bound;
   no schema; two formats) — PROTOCOL.md: idle counts from the last answer, a
   running command is bounded by the wall clock and browser acquisition by
   Playwright's launch timeout; add a `server-stopped.json` field table with
   units.
4. **Test the count's return to zero** (addresses: 400/disconnect paths;
   overlapping requests) — add "an invalid request still lets the daemon go
   idle", "a client that abandons a running command still lets the daemon go
   idle" and "an overlapping request does not end the idle period early".
5. **Mark requests in flight on arrival, name the end honestly** (addresses:
   `close` registered at body end; disconnect counted as answered) — call
   `requestArrived(res)` at the top of the request handler after
   authentication; rename `requestAnswered` to `requestEnded`; restate the
   invariant as "until answered or its client has gone".
6. **Make idle count from last activity by the daemon's own clock** (addresses:
   libuv cached time) — arm for the remaining budget and re-check on firing.
7. **Tidy the tests** (addresses: unexplained numbers; timeouts; floors;
   inclusive bounds) — named allowances, explicit timeouts, floors set to the
   reported `# pass` count, inclusive comparisons.
8. **Drop the untestable shutdown guard** (addresses: rule with one caller;
   suggestion on conditions) — `shutdown()` is idempotent and clears the idle
   timer first, so arming after it has no observable effect.

## Per-Lens Results

### Architecture

**Summary**: Well-sequenced, narrowly scoped. Main gap: disarming idle while a
request is in flight changes a documented security bound without saying so.
Smaller points: lifetime state scattered in `startDaemon`; `requestAnswered`
fires on disconnect; the record mixes encodings and has no schema.

**Strengths**: phase 1 behaviour-neutral and mergeable; single `close` hook;
backstop ordering guarded; counting over a boolean; domain names match the work
item; the fake uses the existing `ACCELERATOR_PLAYWRIGHT_NS_ROOT` seam.

**Findings**:
- major / medium — Phase 2 §2–3 — Disarming idle while a request is in flight
  removes the idle bound on a stuck request, and the plan does not say so.
- minor / high — Phase 1 §3 — `requestAnswered` also fires on client
  disconnect.
- minor / medium — Phase 1 §3, Phase 2 §2 — Idle-lifetime logic stays scattered
  as closure state.
- minor / high — Phase 1 §3 — The stop record encodes the same moment twice.
- minor / medium — Phase 1 overview — `server-stopped.json` has no documented
  schema.
- suggestion / medium — Phase 1 §4 — Rust fixture copies the record shape.

### Code Quality

**Summary**: Small, readable, domain-named production change with no comments.
Risks: a fifth copy of the harness, unexplained numeric bounds, more closure
state, and a Rust fixture change that adds coupling.

**Strengths**: domain names; one `close` hook; `armIdleTimer`/`disarmIdleTimer`
mirror the wall-clock pair; diagnostics and behaviour separated; no comments.

**Findings**:
- minor / high — Phase 1 §2 — New suite adds a fifth copy of the harness.
- minor / high — Phase 1 §2, Phase 2 §1 — Timing bounds are unexplained numbers.
- minor / medium — Phase 1 §3, Phase 2 §2 — Idle state as more closure
  variables.
- minor / medium — Phase 1 §3 — `requestAnswered` also runs on disconnect.
- minor / medium — Phase 2 §2 — The shutdown guard sits with one caller.
- suggestion / medium — Phase 1 §4 — Rust fixture adds coupling.
- suggestion / low — Phase 1 §3 — Stop record mixes two time formats.

### Test Coverage

**Summary**: Strongly test-led with contention-tolerant bounds. Main gap: the
"command outlasts" test's red result is a coin flip with a no-op fake
`close()`; also untested count paths and an unhandled-rejection risk.

**Strengths**: daemon-recorded lower bounds; phase-2 tests fail on recorded
behaviour; the cold-start red is reliable; log polling; floors and filters
right; existing guards named.

**Findings**:
- major / high — Phase 2 §1 — The "command outlasts" test is unlikely to fail
  reliably against phase 1.
- major / medium — Phase 2 §2 — Nothing tests the count returning to zero on the
  400 and disconnect paths.
- minor / high — Phase 1 §2 — The unawaited request in the signal test.
- minor / medium — Phase 1 §2, Phase 2 §1 — No per-test timeouts.
- suggestion / medium — Phase 2 §2 — Neither arming condition is required by a
  test.
- suggestion / low — Lane floors — Set the floor to the real count.

### Correctness

**Summary**: The phase-2 logic is sound. Weaknesses are in the red proof (no-op
fake `close()`), an unawaited request designed to be dropped, and timing claims
that ignore libuv's cached loop time.

**Strengths**: arming only at zero handles the backstop; daemon-stop safe in
either order; `lastActivityAt` set before `server-info.json`; counting covers
the 400 path; log-polled in-flight signal.

**Findings**:
- major / high — Phase 2 §1 — Red runs are not deterministic.
- major / medium — Phase 1 §2 — The unawaited evaluate request will reject.
- minor / medium — Key Discoveries — libuv cached loop time can bring lower
  bounds forward.
- minor / low — Phase 1 §3 — Registering at body end leaves count windows.
- minor / medium — Key Discoveries — A disconnect marks the request answered.
- suggestion / medium — Phase 1 §2 — Use inclusive comparisons.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-26T15:24:00+00:00

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Correctness / Test Coverage**: Red runs are not deterministic — Resolved
  (the fake's `close()` rejects running evaluations)
- 🟡 **Correctness**: The unawaited evaluate request will reject — Resolved
- 🟡 **Architecture**: Disarming idle removes the idle bound on a stuck request,
  undocumented — Resolved (PROTOCOL.md text and "What We're NOT Doing")
- 🟡 **Test Coverage**: Count returning to zero untested on the 400 and
  disconnect paths — Resolved
- 🔵 **Correctness**: libuv cached loop time — Partially resolved (remaining
  budget and re-check added; bounds still allowed an early stop)
- 🔵 **Correctness**: Registering `close` at body end — Resolved
- 🔵 **Correctness / Architecture / Code Quality**: A disconnect counted as an
  answer — Resolved (`requestEnded`, restated invariant)
- 🔵 **Code Quality / Architecture**: Idle state inside `startDaemon` — Resolved
  (declined with a reason)
- 🔵 **Code Quality**: Fifth copy of the harness — Resolved (declined with a
  reason)
- 🔵 **Code Quality**: Unexplained numbers — Partially resolved (record waits
  and ranges still literals)
- 🔵 **Code Quality**: Shutdown guard with one caller — Resolved (dropped)
- 🔵 **Architecture**: Two encodings of one moment — Partially resolved
  (documented)
- 🔵 **Architecture**: No documented schema — Resolved
- 🔵 **Test Coverage**: No per-test timeouts — Resolved
- 🔵 **Test Coverage**: Arming conditions untested — Resolved (overlapping test)
- 🔵 **Test Coverage**: Floors by arithmetic — Resolved (set to reported counts)
- 🔵 **Correctness**: Inclusive comparisons — Resolved
- 🔵 **Code Quality / Architecture**: Rust fixture — Resolved (kept for the
  criterion, labelled as characterisation)

### New Issues Introduced

- 🔵 **Test Coverage**: No test requires the remaining-budget re-check —
  phase-2 bounds between daemon-recorded times now start at exactly `budget`.
- 🔵 **Test Coverage**: The invalid-request and abandoned tests could not go
  red in phase 2 — moved to phase 1, where they fail before the bookkeeping
  exists (floors 123, then 128).
- 🔵 **Code Quality / Correctness**: The fake's code block omitted its
  rejection guard — added to the block.
- 🔵 **Code Quality**: Record waits as bare numbers — now
  `budget + 2 * CONTENTION_ALLOWANCE_MS`.
- 🔵 **Architecture / Correctness**: The body-receipt window is undocumented —
  PROTOCOL.md text now says receiving the body is bounded by the HTTP server's
  request timeout.
- 🔵 **Test Coverage**: The cold-start red run has a 1 s margin over the forced
  exit — accepted: the 6000 ms launch is the work item's figure, the red run is
  recorded once locally, and the green test is unaffected.

### Assessment

No critical or major findings remain; all minor findings from this pass were
applied to the plan except the accepted cold-start margin. The plan is
acceptable for implementation.
