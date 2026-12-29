---
type: "work-item-review"
id: "draft-p04r4d-cut-the-real-waits-from-the-design-automation-unit-suites-review-1"
title: "Work Item Review: Cut the real waits from the design-automation unit suites"
date: "2026-12-29T17:32:35+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
target: "work-item:PP-1107"
work_item_id: "PP-1107"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 4
tags: []
last_updated: "2026-12-29T17:46:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Cut the real waits from the design-automation unit suites

**Verdict:** REVISE

The item is well evidenced, defines its main terms and fences its scope
tightly. Its weak points are the checks on the trade-off at its heart:
nothing verifies that earlier-phase contention margins survive, the
shortfall clause lets the duration criterion pass either way, and the
concurrency criterion passes for any increase. Its baseline term
clashes with the source analysis, and PP-1080 is treated as closed
though it is in progress.

### Cross-Cutting Themes

- **Concurrency target unstated** (flagged by: completeness, clarity,
  testability) — Requirement 4 names no value or rule, so its evidence
  applies to nothing fixed.
- **Classification unit and threshold undefined** (flagged by: clarity,
  testability) — test, case and top-level test are used
  interchangeably, and the 1 s is not tied to a run.
- **Local measurements unrecorded** (flagged by: completeness,
  testability) — Requirements 1 and 5 have no destination or criterion.
- **CI evidence timing and cost** (flagged by: scope, dependency) —
  whether runs are pre- or post-merge, and that fast-class runs arrive
  at random.

### Findings

#### Major

- 🟡 **Testability**: The shortfall clause makes the duration criterion claimable either way
  **Location**: Acceptance Criteria
  The shortfall is recorded with no evidence that the target was unreachable.
- 🟡 **Testability**: No criterion checks that earlier-phase contention margins survive
  **Location**: Requirements
  Requirement 3's guard against reintroducing PP-1080's timeouts has no check.
- 🟡 **Testability**: The concurrency criterion does not check that the slow suites run together
  **Location**: Acceptance Criteria
  Any increase, even 3 → 4, passes.
- 🟡 **Clarity**: "The before side" clashes with its meaning in the source analysis
  **Location**: Acceptance Criteria
  The source's before side is 10.96 s; this item means its after side, 41.52 s.
- 🟡 **Clarity**: Overlapping timing terms make Requirement 3 and the bound criterion hard to reconcile
  **Location**: Requirements
  Wait, delay, deadline, bound, margin, allowance, budget and phase are not related.
- 🟡 **Dependency**: PP-1080 is still in progress but is treated as a finished, related-only item
  **Location**: Dependencies
  Its remaining requirements may change the same suites.

#### Minor

- 🔵 **Completeness**: The only open question is already answered by a requirement
  **Location**: Open Questions
- 🔵 **Completeness**: The measure-first and measure-after requirements don't say where results are recorded
  **Location**: Requirements
- 🔵 **Scope**: With concurrency raised, converting waits outside the slowest suite does not serve the wall-time goal
  **Location**: Requirements
- 🔵 **Scope**: Two separable levers bundled under one combined target
  **Location**: Requirements
- 🔵 **Testability**: Which tests count as "waiting at least 1 s" is not defined
  **Location**: Requirements
- 🔵 **Testability**: Bounds in shared constants make "changed only in a controllable test" hard to check
  **Location**: Acceptance Criteria
- 🔵 **Testability**: The local measurements required by Requirements 1 and 5 have no criterion
  **Location**: Acceptance Criteria
- 🔵 **Clarity**: Unit of classification shifts between test, case and top-level test
  **Location**: Requirements
- 🔵 **Clarity**: Runner CPU counts are inconsistent (4-CPU vs 3-CPU)
  **Location**: Context
- 🔵 **Clarity**: Target concurrency of Requirement 4 is unstated
  **Location**: Requirements
- 🔵 **Clarity**: Injected test budgets vs unchanged production budgets not distinguished
  **Location**: Out of scope
- 🔵 **Dependency**: Measurement tooling, calibration and before-side logs are uncaptured prerequisites
  **Location**: Acceptance Criteria
- 🔵 **Dependency**: Hosted CI runners and budget are an external precondition that is not named
  **Location**: Dependencies
- 🔵 **Dependency**: Sibling optimisations of the same unit job are not linked
  **Location**: Assumptions

#### Suggestions

- 🔵 **Completeness**: The concurrency requirement gives no target value or rule for choosing one
  **Location**: Requirements
- 🔵 **Scope**: No clear point at which the CI-evidence criteria close the item
  **Location**: Acceptance Criteria
- 🔵 **Testability**: No check is given for "no assertion has been removed"
  **Location**: Acceptance Criteria
- 🔵 **Clarity**: Undefined referents: "the plan", "the brief", and the fast/slow speed classes
  **Location**: Acceptance Criteria
- 🔵 **Dependency**: The CI-speed epic is not considered as the governing parent
  **Location**: Drafting Notes

### Strengths

- ✅ Context backs every claim with figures: CI medians, per-suite local
  times, the slowest cases with their wait arithmetic, the PP-1080 history.
- ✅ Domain terms are defined before use, and the scope boundaries are
  explicit.
- ✅ The mutation check per converted test directly guards against
  controlled time making a test pass regardless of the code.
- ✅ Shared-state coupling between concurrently run suites is reasoned
  through from the code.

### Recommended Changes

1. **Define the timing vocabulary and phases** (addresses: overlapping
   timing terms; injected vs production budgets)
2. **Fix the concurrency setting and its fallback; land it separately**
   (addresses: concurrency criterion, target unstated, two levers)
3. **Add a margin-preservation criterion covering shared constants**
   (addresses: margins survive, shared constants)
4. **Tie the shortfall to evidence and scope conversion to the wall
   time** (addresses: shortfall clause, conversion outside the slowest
   suite)
5. **Name the baseline, the classification unit, and where measurements
   are recorded** (addresses: before side, unit, local measurements,
   undefined referents)
6. **Record PP-1080's status, the CI runner precondition, the
   measurement tooling, and parent PP-1014** (addresses: dependency
   findings)
7. **Replace the open question** (addresses: open question answered)

## Per-Lens Results

### Clarity

**Summary**: Mostly precise, with defined terms and concrete figures.
Risks: "the before side" means something else in the source; the timing
vocabulary is not related; the classification unit shifts; some
referents are undefined.

**Findings**: as listed above (2 major, 4 minor, 1 suggestion).

### Completeness

**Summary**: Very complete for a task. Gaps: an open question the item
answers itself; no destination for the local measurements; no
concurrency value.

**Findings**: as listed above (2 minor, 1 suggestion).

### Dependency

**Summary**: Mostly self-contained. Gaps: PP-1080 is in progress; the
measurement tooling, calibration, saved logs and hosted runners are not
captured; sibling optimisations of the unit job are unlinked.

**Findings**: as listed above (1 major, 3 minor, 1 suggestion).

### Scope

**Summary**: One well-bounded task. Two separable levers share one
target, the conversion sweep goes beyond what the wall time needs, and
the CI evidence has no clear closing point.

**Findings**: as listed above (2 minor, 1 suggestion).

### Testability

**Summary**: Mostly checkable. Gaps: the shortfall clause, no check on
earlier-phase margins, a concurrency criterion that passes for any
increase, an undefined classification set, unrecorded local
measurements.

**Findings**: as listed above (3 major, 3 minor, 1 suggestion).

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-29T17:38:00+00:00

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Testability**: The shortfall clause makes the duration criterion claimable either way — Resolved
- 🟡 **Testability**: No criterion checks that earlier-phase contention margins survive — Resolved
- 🟡 **Testability**: The concurrency criterion does not check that the slow suites run together — Resolved
- 🟡 **Clarity**: "The before side" clashes with its meaning in the source analysis — Resolved
- 🟡 **Clarity**: Overlapping timing terms — Resolved
- 🟡 **Dependency**: PP-1080 treated as finished — Resolved
- 🔵 **Completeness**: all three findings — Resolved
- 🔵 **Scope**: conversion outside the slowest suite; two bundled levers — Resolved; CI-evidence closing point — Partially resolved
- 🔵 **Clarity**: classification unit — Partially resolved; runner CPU counts, concurrency target, injected vs production budgets — Resolved; undefined referents — Partially resolved
- 🔵 **Dependency**: tooling and logs, runners and budget, parent epic — Resolved; sibling optimisations — Partially resolved

### New Issues Introduced
- 🟡 **Clarity**: Requirement 4's "the target" and "the suite that sets the lane's wall time" do not say whether they mean local or CI
- 🟡 **Clarity**: The shortfall clause both permits and forbids a controllable case kept on a real clock
- 🔵 **Testability**: real-timing classification self-certified; per-lever savings without a criterion; repeated runs may not cover the conversions; shared constants used by cases under 1000 ms; "no run fails" scoped to the whole job; describe-level sharing unchecked
- 🔵 **Clarity**: describe-level concurrency called a conversion; benefit vs "sleeping costs no CPU"; "top-level tests" vs cases; PP-1065/PP-1068 and the requested saving undefined
- 🔵 **Dependency**: contention evidence coupled to a later `test:unit:tasks` parallelisation; PP-1065/PP-1068 missing from relates_to
- 🔵 **Scope**: classification wider than conversion needs; duration runs' timing unstated

### Assessment
Two clarity majors remain, so the item was revised again: Requirement 4
now names the per-suite run-alone time as the steer and stops when the
slowest suite has no controllable case; a third class, margin-bound,
separates the shortfall's accepted cases from failing ones; and the
minor findings above were each addressed (real-timing entries name
their assertion, per-lever times recorded, repeated runs of the final
code and of the lane only, constants' users classified at any duration,
describe-level concurrency named with its own check, PP-1065/PP-1068
linked, duration runs collected before merge, xdist coupling noted).

## Re-Review (Pass 3) — 2026-12-29T17:42:00+00:00

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Clarity**: Requirement 4's target, local or CI — Resolved
- 🟡 **Clarity**: Shortfall clause permits and forbids the same case — Partially resolved (AC1 still named two classes)
- 🔵 **Testability**: pass-2 minors — Resolved, except real-timing self-certification (Partially resolved)
- 🔵 **Clarity**: pass-2 minors — Resolved, except top-level tests vs cases (Partially resolved)

### New Issues Introduced
- 🟡 **Testability / Clarity**: Acceptance Criterion 1 omits the margin-bound class and the constant-user cases
- 🟡 **Clarity**: Requirement 4's stopping rule is not a loop and can end where the shortfall clause fails
- 🔵 **Testability**: concurrency fallback judged only on final code; shortfall names no run; 5 CI runs cannot detect low-rate flakes; margin-bound entries self-certified
- 🔵 **Clarity**: "margin" undefined as a quantity; local per-lever concurrency saving; a case's "share"; classification set depends on later constants; xdist obligation on another item

### Assessment
Revised: AC1 now covers all three classes, the constant users and each
entry's evidence (real-clock assertion, margin arithmetic, guarding
margins in phase order); Requirement 4 is one loop ending in the state
the shortfall checks; concurrency is evidenced alone before conversion;
the shortfall names its TAP run and records `duration_ms`; *margin* is
defined; a 20-job post-merge observation per OS was added for low-rate
flakes; the local concurrency saving and the xdist obligation are
clarified.

## Re-Review (Pass 4) — 2026-12-29T17:46:00+00:00

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Testability / Clarity**: AC1 omits margin-bound and constant users — Resolved
- 🟡 **Clarity**: Requirement 4's stopping rule not a loop — Resolved at full concurrency; the fallback case was then fixed (see below)
- 🔵 **Testability**: concurrency fallback judged only on final code — Partially resolved, then fixed below; low-rate flakes, shortfall run, margin-bound evidence — Resolved
- 🔵 **Clarity**: margin, local concurrency saving, share, constants, xdist — Resolved

### New Issues Introduced
- 🔵 **Testability**: no criterion for the concurrency change's standalone evidence — fixed (new criterion)
- 🔵 **Testability**: real-timing entries need not show why controlled time cannot keep the assertion — fixed (entries name what crosses a process boundary or depends on real scheduling)
- 🔵 **Testability**: shortfall picks the wall-time suite from local timings only — accepted; the suites sleep, so the run-alone order is shared, and the CI TAP is available if it is in doubt
- 🔵 **Testability**: Requirement 4's stopping rule unchecked when the target is met — accepted; the loop runs to its end state by design
- 🔵 **Clarity**: "after side" in the PP-1063 entry — fixed
- 🔵 **Clarity**: Requirement 4 vs AC8 below full concurrency — fixed (all five slow suites set the wall time then)
- 🔵 **Clarity**: "the repeated runs" ambiguous — fixed (concurrency runs and final-code runs named)
- 🔵 **Clarity**: per-lever accounting per round, describe-level concurrency placed — fixed
- 🔵 **Clarity**: a case whose check depends on real scheduling — fixed (covered by real-timing)

### Assessment
No major findings remain; the minors were addressed or accepted with
reasons. The work item is ready for planning.
