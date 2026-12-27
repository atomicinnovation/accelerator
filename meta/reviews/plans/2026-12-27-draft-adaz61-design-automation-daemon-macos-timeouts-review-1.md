---
type: "plan-review"
id: "2026-12-27-draft-adaz61-design-automation-daemon-macos-timeouts-review-1"
title: "Plan Review: Design-Automation Daemon macOS Timeouts Implementation Plan"
date: "2026-12-27T05:28:32+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-27-draft-adaz61-design-automation-daemon-macos-timeouts"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "standards", "safety", "documentation"]
review_number: 1
review_pass: 3
tags: ["design-automation", "playwright-daemon", "macos"]
last_updated: "2026-12-27T05:46:20+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Design-Automation Daemon macOS Timeouts Implementation Plan

**Verdict:** REVISE

The plan is well shaped. It keeps the daemon's record separate from the
supervisor, puts one supervisor behind both runtime suites, runs the warm-up
in the lane task, and makes the fix wait on macOS evidence. Its weak points
are where things meet. The classifier reads a file the daemon deletes on
every shutdown. Phase 3's timeout race leaves an abandoned acquisition free
to change shared daemon state. The supervisor's teardown does not say when it
settles or how its SIGKILL survives the process exiting. Several invariants
(`respond()` as the only writer, matching requests by two counters, the
`daemonTest` wiring, swallowed write failures) are assumed rather than made
true and tested.

### Cross-Cutting Themes

- **An abandoned browser acquisition keeps running** (flagged by: safety,
  architecture, correctness, code-quality) — after `browser-acquisition-timeout`
  the losing `ensurePage` can assign `browser`/`page`, close a retry's
  browser, arm a stray wall-clock backstop and stamp a later request's record.
- **Supervisor teardown is underspecified** (flagged by: safety, architecture,
  correctness, test-coverage) — it is not said whether the test settles before
  daemons exit; an unreferenced SIGKILL cannot fire once the process exits; the
  3 s SIGKILL meets the daemon's own 3 s fallback while an open request socket
  keeps `server.close` from completing.
- **`respond()` is not the only response writer** (flagged by: architecture,
  documentation, correctness) — the invalid-JSON reply bypasses it, so a
  numbered request is never stamped as answered.
- **Two bounds on page setup** (flagged by: architecture, code-quality,
  documentation, standards) — the wall clock and the new acquisition budget
  both cover page setup, with no stated precedence and a daemon comment that
  becomes false.
- **Documentation bookkeeping** (flagged by: documentation, standards) — no
  CHANGELOG entry, no Environment Variables row, wall-clock wording left
  contradictory, unit-lane floors raised only in Phase 2.
- **Bare-return guard fails open** (flagged by: architecture, code-quality,
  test-coverage) — it depends on the identifier `daemonTest` and scans nothing
  silently if renamed.
- **Near-identical file names** (flagged by: code-quality, standards) —
  `browser-warm-up.js`/`warm-up-browser.js`, and `daemon-test.js` beside
  `*.test.js`.

### Tradeoff Analysis

- **Diagnosis within the allowance vs no leaked daemon**: architecture wants
  the test to settle without waiting on daemon exit; safety wants the SIGKILL
  to survive until the daemon is gone. Both hold if the test settles at the
  deadline while a referenced SIGKILL timer keeps the process alive until the
  daemon exits.

### Findings

#### Major

- 🟡 **Correctness**: `start-up` classification keyed on server-info.json misnames every stopped daemon
  **Location**: Phase 1, Section 1 (`phaseAwaited`)
  `shutdown()` removes `server-info.json` for every reason, so a stopped daemon reads as `start-up`, contradicting the plan's own SIGTERM tests.
- 🟡 **Safety / Architecture / Correctness**: Abandoned acquisition continuation corrupts daemon state
  **Location**: Phase 3, Section 1
  The losing `ensurePage` can overwrite `browser`/`page`, close the retry's browser, arm a stray backstop that later shuts a healthy daemon down, or stamp a later record.
- 🟡 **Safety / Architecture / Correctness**: Supervisor teardown can lose the diagnosis or leak the daemon
  **Location**: Phase 2, Section 1 (killing a daemon); D5
  Settling order is unstated; an unreferenced SIGKILL cannot fire after exit; open request sockets hold `server.close`; a deadline with no supervised wait pending settles nothing.
- 🟡 **Code Quality**: Request matching relies on two counters kept in step
  **Location**: Phase 1, Section 1; Phase 2, Section 1
  A correlation id sent by the client removes a cross-process invariant that fails silently.
- 🟡 **Code Quality**: `superviseDaemons` takes on too many jobs
  **Location**: Phase 2, Section 1
  Plan it as a composition of small collaborators.
- 🟡 **Test Coverage**: `daemonTest` wiring has no test
  **Location**: Phase 2, Section 2
  Deadline = timeout − 1 s, `t.signal` and `t.diagnostic` are untested.
- 🟡 **Test Coverage**: No test that an exercise's own failure passes through and still cleans up
  **Location**: Phase 2, Section 3
- 🟡 **Test Coverage**: The swallowed record-write failure is untested
  **Location**: Phase 1, Section 3
- 🟡 **Documentation**: No CHANGELOG entry for the new variable, error code and page-setup bound
  **Location**: Phase 3
- 🟡 **Documentation**: PROTOCOL.md update omits the Environment Variables table and leaves wall-clock wording contradictory
  **Location**: Phase 3, Section 2

#### Minor

- 🔵 **Architecture**: Overlapping launch and page-setup budgets have no stated precedence — Phase 3
- 🔵 **Architecture / Documentation / Correctness**: Not every response goes through `respond()` — Current State; Phase 1
- 🔵 **Architecture**: Test-harness logic in the product's `lib/` — Phases 1, 2, 4
- 🔵 **Architecture / Code Quality**: Bare-return guard fails open — Phase 2, Section 5
- 🔵 **Safety / Correctness**: Zero or unparseable acquisition budget breaks every cold command — Phase 3
- 🔵 **Correctness**: "Following command succeeds" cannot hold with an always-slow fixture — Phase 3 tests
- 🔵 **Correctness**: test-run cannot put the supervisor-created state dir into the daemon's environment — Phase 2, Section 4
- 🔵 **Correctness**: Phase 5 decision branches overlap and "dominated" has no threshold — Phase 5, Section 3
- 🔵 **Code Quality**: Test-only flag options in the supervisor API — Phase 2, Section 1
- 🔵 **Code Quality**: `runtime` is a thunk in one place and a value in another — Phases 2, 4
- 🔵 **Code Quality / Standards**: `browser-warm-up.js` and `warm-up-browser.js` are anagrams — Phase 4
- 🔵 **Code Quality / Documentation**: Daemon wall-clock comment becomes stale — Phase 3
- 🔵 **Code Quality**: `ensurePage` takes on racing, stage tracking and cleanup — Phase 3
- 🔵 **Code Quality**: One headline does not fit all three errors or the warm-up — Phase 2, Section 1
- 🔵 **Code Quality**: Record write failures leave no trace — Phase 1, Section 3
- 🔵 **Documentation**: `browser-acquisition-timeout`'s documented scope is ambiguous — Phase 3, Section 2
- 🔵 **Documentation**: `request-phases.json` section omits semantics — Phase 1, Section 4
- 🔵 **Documentation**: Contributor docs not updated for the warm-up, diagnostics and lost live stderr — Phases 2, 4
- 🔵 **Standards**: `daemon-test.js` looks like a test file — Phase 2, Section 2
- 🔵 **Standards**: `<n> ms` where the executor writes `<n>ms` — Phase 2, Phase 4
- 🔵 **Standards / Test Coverage**: Unit-lane floors raised only in Phase 2 — Phases 1, 3, 4
- 🔵 **Standards**: Ledger entry kind unspecified — Phase 5, Section 2
- 🔵 **Test Coverage**: D2's ordering not pinned — Phase 1, Section 3
- 🔵 **Test Coverage**: Wall-clock test cannot observe "stamped once" — Phase 1, Section 3
- 🔵 **Test Coverage**: `startUpMs` expiry untested — Phase 2
- 🔵 **Test Coverage**: No test for a daemon that exits on its own after start-up — Phase 2
- 🔵 **Test Coverage**: SIGKILL escalation and browser closure untested — Phase 2
- 🔵 **Test Coverage**: Page-setup discard, timer clearing and env parsing untested — Phase 3
- 🔵 **Test Coverage**: Warm-up entry point's output and exit code untested — Phase 4
- 🔵 **Test Coverage**: Lane pytest should pin both verdict directions and filtered runs — Phase 4

#### Suggestions

- 🔵 **Architecture**: Record the always-on production diagnostic as a decision
- 🔵 **Code Quality**: Share timing constants and fixture paths
- 🔵 **Documentation**: D8 and Migration Notes disagree on whether behaviour changes
- 🔵 **Standards**: Phase identifiers mix hyphenated and spaced forms
- 🔵 **Standards**: `details.budget_ms` departs from the named-budget key pattern
- 🔵 **Safety**: Chromium cleanup after a SIGKILLed daemon is verified only manually
- 🔵 **Test Coverage**: Guard that the bare-return scan finds the runtime bodies

### Strengths

- ✅ One supervisor and one declaration serve both runtime suites, so the
  deadline and the leak fix arrive together and the helpers stop drifting.
- ✅ The supervisor imports nothing from `node:test`, so the warm-up reuses it.
- ✅ The phase vocabulary lives in one module with pure classification.
- ✅ Daemon behaviour is proven against fake browsers, with lower bounds from
  daemon-recorded times and a 5 s contention allowance.
- ✅ Each phase the supervisor names has a test that makes it hang.
- ✅ The warm-up sits in the lane task, runs once, and never decides the lane.
- ✅ The fix merges only on macOS evidence; the experiment is capped and
  budget-gated.
- ✅ The acquisition default keeps today's launch bound.

### Recommended Changes

1. **Classify start-up from the supervisor's own state** (addresses: start-up classification)
2. **Fence each acquisition attempt and arm the wall clock at page ready** (addresses: abandoned continuation; budget precedence; stale comment; ensurePage complexity)
3. **Specify teardown: settle at the deadline, destroy request sockets, referenced SIGKILL after 5 s** (addresses: supervisor teardown; SIGKILL tests)
4. **Correlate by a client-sent request id** (addresses: two counters)
5. **Compose the supervisor from named collaborators with injection seams** (addresses: too many jobs; test-only flags; message headline)
6. **Add the missing tests** (addresses: daemonTest wiring; pass-through; swallowed writes; D2; start-up budget; self-exit; parsing; warm-up entry; lane matrix)
7. **Route invalid JSON through `respond()`** (addresses: single writer)
8. **Documentation: CHANGELOG, PROTOCOL tables, tasks/README, floors per phase, ledger kind** (addresses: documentation and standards findings)
9. **Rename the near-identical files and fix naming details** (addresses: naming findings)
10. **Make the Phase 5 decision deterministic** (addresses: overlapping branches)

## Per-Lens Results

### Architecture

**Summary**: Clear structure; weak points at the boundaries: harness logic in
`lib/`, invariants the daemon does not hold, stacked timeouts with no
precedence, and an allowance that may not cover teardown.

**Findings**: 1 s allowance vs teardown (major); abandoned acquisition breaks
one-request-at-a-time (major); overlapping budgets (minor); `respond()` not the
only writer (minor); harness in `lib/` (minor); guard fails open (minor);
always-on diagnostic undecided (suggestion).

### Code Quality

**Summary**: Small pure module and one shared harness; the supervisor takes on
too much, matches requests by counters, and carries test-only flags.

**Findings**: supervisor responsibilities (major); counters vs correlation id
(major); test-only flags; runtime thunk vs value; anagram names; stale comment;
ensurePage complexity; message headline; guard coupling; silent write failures
(minor); shared timing constants (suggestion).

### Test Coverage

**Summary**: Strong fake-browser strategy and per-phase hang tests; gaps in the
wiring and error paths.

**Findings**: `daemonTest` wiring (major); exercise pass-through (major);
swallowed writes (major); D2 ordering; "once" claim; `startUpMs`; self-exiting
daemon; SIGKILL; acquisition edges; warm-up entry; lane matrix; floors (minor);
guard body count (suggestion).

### Correctness

**Summary**: Sound vocabulary and response guard; the classifier misreads a
stopped daemon, and the acquisition race corrupts state.

**Findings**: start-up keyed on server-info (major); late continuations
(major); SIGKILL vs 3 s fallback (major); deadline with no pending wait;
zero/NaN budget; always-slow fixture; invalid-JSON stamping; test-run state
dir; Phase 5 branches (minor).

### Standards

**Summary**: Follows naming conventions; gaps in bookkeeping and two
confusable names.

**Findings**: env table; CHANGELOG; anagram names; `daemon-test.js`; `<n>ms`;
floors; ledger kind (minor); kebab identifiers; `budget_ms` (suggestion).

### Safety

**Summary**: Low stakes and mostly harm-reducing; two gaps: the abandoned
acquisition and an unreferenced SIGKILL.

**Findings**: abandoned continuation (major); unreferenced SIGKILL (major);
zero/NaN budget (minor); Chromium cleanup verified only manually (suggestion).

### Documentation

**Summary**: PROTOCOL.md updated per phase; Phase 3's doc scope too loose and
no CHANGELOG.

**Findings**: CHANGELOG (major); env table and wall-clock wording (major);
stale comment; error-code scope; record semantics; `respond()` claim;
contributor docs (minor); D8 vs Migration Notes (suggestion).

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-27

**Verdict:** REVISE

### Previously Identified Issues

- 🟡 **Correctness**: `start-up` keyed on server-info.json — Resolved
- 🟡 **Safety / Architecture / Correctness**: Abandoned acquisition continuation — Resolved for shared state; a browser held only in the attempt's local was unreachable on a non-timeout error or shutdown (new minor)
- 🟡 **Safety / Architecture / Correctness**: Supervisor teardown — Resolved
- 🟡 **Code Quality**: Two counters vs a correlation id — Resolved
- 🟡 **Code Quality**: `superviseDaemons` too many jobs — Resolved
- 🟡 **Test Coverage**: `daemonTest` wiring — Resolved (signal wiring still untested, minor)
- 🟡 **Test Coverage**: Exercise pass-through — Resolved
- 🟡 **Test Coverage**: Swallowed writes — Resolved
- 🟡 **Documentation**: CHANGELOG — Resolved
- 🟡 **Documentation**: PROTOCOL env table and wall-clock wording — Resolved
- 🔵 **Correctness**: Phase 5 decision — Partially resolved (see new major)
- 🔵 **Test Coverage**: Wall-clock "stamped once" — Still present
- 🔵 **Test Coverage**: SIGKILL escalation — Partially resolved (referenced timer untested)
- 🔵 **Test Coverage**: Warm-up entry point — Partially resolved
- 🔵 **Standards**: Ledger entry kind — Partially resolved
- 🔵 **Documentation**: Contributor docs — Partially resolved (no such README entry)
- All other pass-1 minors and suggestions — Resolved

### New Issues Introduced

- 🟡 **Test Coverage**: Fencing test never interleaves the abandoned attempt with the retry
- 🟡 **Standards**: `browser-acquisition-timeout` added only to the Cross-cutting table, against PROTOCOL.md's per-command convention (also documentation, minor)
- 🟡 **Correctness**: Phase 5 attribution compares excess against an absolute cold start every test pays; no minimum sample
- 🔵 **Architecture / Safety / Correctness / Code Quality**: Supervisor has no closed state once it settles; exercise's late outcome unhandled
- 🔵 **Architecture**: Phases 3 and 4 share a pull request but merge on different conditions
- 🔵 **Correctness**: Typed acquisition error must get past `handleRequest`'s catch-all
- 🔵 **Correctness**: No-pending-wait deadline names a phase it was not waiting on
- 🔵 **Correctness / Code Quality**: `daemonTest` without a timeout gives a NaN deadline
- 🔵 **Safety**: Fork helper should pin `--state-dir`
- 🔵 **Code Quality**: Cold start leaves the supervisor only as a string; budget parsing has no pure seam; abandonment fence risks scattered checks
- 🔵 **Test Coverage**: `coldStartOf` on partial records; declaration's `t.signal`
- 🔵 **Standards**: CHANGELOG subsection and Stability Commitment classification; request-id header spelling and placement
- 🔵 **Documentation**: CHANGELOG subsections; tasks/README destination
- Suggestions: record schema owner (architecture); stale-removal warning (code quality); Chromium after SIGKILL (safety); entry point leaves no daemon (test coverage)

### Assessment

Three major findings (one per lens: test coverage, standards, correctness)
meet the REVISE threshold. All were fixed in the plan: an interleaved fence
test, per-command error rows, an excess-based attribution with a 10-job
minimum and a three-PR split, plus every minor and suggestion. A third pass
follows.

## Re-Review (Pass 3) — 2026-12-27

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Test Coverage**: Fencing test never interleaves the abandoned attempt with the retry — Resolved
- 🟡 **Standards**: Error code only in the Cross-cutting table — Resolved
- 🟡 **Correctness**: Phase 5 attribution against an absolute cold start — Partially resolved (no noise floor or slow-test minimum; minor)
- All pass-2 minors and suggestions — Resolved

### New Issues Introduced

- 🔵 **Architecture**: A single `pendingAcquisition` slot while the daemon does not serialise requests
- 🔵 **Correctness**: Attribution can pass on noise-level or zero slow tests
- 🔵 **Correctness**: What a request waiting on a shutdown-abandoned acquisition gets is unspecified
- 🔵 **Correctness**: Page-setup test's numbers cannot show the wall clock no longer covers page setup
- 🔵 **Correctness**: Cold-start report reads the record without checking its request id
- 🔵 **Correctness**: `responseSent` not tied to the request it answers
- 🔵 **Correctness**: Playwright's launch timeout equals the race timer
- 🔵 **Code Quality**: Overlapping fake-browser switches; a copied fixture; no abandon handle on the attempt
- 🔵 **Safety**: Abandoned browsers whose close never settles can pile up in a daemon that now stays alive
- 🔵 **Test Coverage**: Launch count unobservable; entry-point runtime trees; late-outcome handler; failed stale removal
- 🔵 **Standards**: Harness tests sit in `lib/`, apart from their modules
- 🔵 **Documentation**: Request-id format undocumented; CHANGELOG "Changed" undersells the consequence
- Suggestions: `budgetFrom` as a second parsing policy and its warning wording; deadline timer cleared on settle; `signal`/`report` naming; leak tests reaping survivors with a short idle budget; input boundaries

### Assessment

No major findings remain, so the plan is acceptable. The minors were then
applied to the plan: a per-request recorder handle, an attempt object with
`abandon()`, a set of pending attempts, a 1000 ms launch-timeout margin,
request-id-checked cold starts, a 1000 ms slow floor and a 10-slow-test
minimum, a page-setup test whose budget exceeds the backstop, one fake with
count switches and a marker mode, launch log lines, the entry point's
runtime trees, a short idle budget and survivor reaping, timers cleared on
settle, renamed `onColdStart` and `kill`, the header's format and a fuller
CHANGELOG entry. Two were not applied and are left for the user: bounding
an abandoned browser whose close never settles (a new daemon stop reason),
and moving the harness and its tests into their own directory (D11 keeps the
split as recorded).
