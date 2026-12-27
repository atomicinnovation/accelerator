---
type: "work-item-review"
id: "draft-adaz61-stop-the-design-automation-daemon-tests-timing-out-on-macos-review-1"
title: "Work Item Review: Stop the design-automation daemon tests timing out on macOS"
date: "2026-12-27T04:15:00+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
parent: "work-item:PP-1024"
target: "work-item:draft-adaz61"
work_item_id: "draft-adaz61"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 2
tags: []
last_updated: "2026-12-27T04:35:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Stop the design-automation daemon tests timing out on macOS

**Verdict:** REVISE

A coherent, well-evidenced bug item, narrowly anchored to one run and
two named tests. Its weakness is the unknown cause: the criteria did
not say what happens when the one run cannot settle it, which budgets
may be raised and on what evidence, or how the post-merge check tells
a fix from added diagnostics.

### Cross-Cutting Themes

- **The unknown cause** (flagged by: completeness, dependency,
  testability, scope) — Open Questions said none; the order of
  diagnostics, cause and fix, and the fallback if the run's evidence is
  insufficient, were not stated.
- **Budget raises** (flagged by: clarity, testability) — "their
  budgets" was ambiguous and the slow-not-stuck rule had no criterion.
- **Diagnosability scope** (flagged by: clarity, testability) — which
  tests and which named steps were left open.

### Findings

#### Major

- 🟡 **Testability**: Post-merge criterion can pass while the lane
  still fails
  **Location**: Acceptance Criteria
  Diagnostics alone would turn timeouts into named failures.
- 🟡 **Testability**: Red/green criterion assumes a deterministic
  reproduction and leaves the red failure undefined
  **Location**: Acceptance Criteria
- 🟡 **Testability**: "Slow rather than stuck" rule has no criterion
  **Location**: Requirements
- 🟡 **Clarity**: "their budgets" has two referents
  **Location**: Requirements
- 🟡 **Completeness**: Open Questions says none though the cause is
  unknown
  **Location**: Open Questions
- 🟡 **Dependency**: Finding the cause may need diagnostics to merge
  and a new failure first
  **Location**: Requirements

#### Minor

- 🔵 **Scope**: The fix's boundary is open while the cause is unknown
  **Location**: Requirements
- 🔵 **Scope**: Taking on two causes could double the scope
  **Location**: Assumptions
- 🔵 **Completeness**: Not stated whether the run kept diagnostics
  **Location**: Technical Notes
- 🔵 **Completeness**: Occurrence data has no frequency
  **Location**: Context
- 🔵 **Dependency**: Run log expires
  **Location**: Technical Notes
- 🔵 **Dependency**: Post-merge check depends on scarce macOS runners
  **Location**: Acceptance Criteria
- 🔵 **Dependency**: Overlap with PP-1074's open observation
  **Location**: Dependencies
- 🔵 **Dependency**: PP-1022 could change the contention
  **Location**: Context
- 🔵 **Testability**: Diagnosable-timeout criterion's scope and step
  names open
  **Location**: Acceptance Criteria
- 🔵 **Testability**: 10-job window has weak power
  **Location**: Acceptance Criteria
- 🔵 **Testability**: Cause criterion tied to one run and one cause
  **Location**: Acceptance Criteria
- 🔵 **Clarity**: Deterministic-reproduction criterion does not fit the
  timeout-raise fix
  **Location**: Acceptance Criteria
- 🔵 **Clarity**: Diagnosability tests named inconsistently
  **Location**: Requirements
- 🔵 **Clarity**: "Step" loosely defined
  **Location**: Requirements

#### Suggestions

- 🔵 **Scope**: Summary leaves out the diagnosability deliverable
  **Location**: Summary
- 🔵 **Clarity**: Experiment jargon in Context
  **Location**: Context

### Strengths

- ✅ Precise failure evidence: run ID, test names with file and line,
  symptom and duration.
- ✅ Clean boundary with PP-1074 and other lanes; no false blocking
  edges.
- ✅ Kind-appropriate bug framing with reproduction, expected and
  actual.
- ✅ A red-then-green criterion and an explicit post-merge threshold.

### Recommended Changes

1. **Order the work: diagnostics, cause, fix** (addresses: the
   dependency, completeness and testability majors) — make
   diagnosability Requirement 1, name the fallback evidence routes, and
   record the open question.
2. **Name the budgets and the evidence for raising one** (addresses:
   "their budgets", slow-not-stuck) — with a criterion.
3. **Condition the red/green criterion on a defect cause and pin its
   red symptom and timing bounds.**
4. **Widen the post-merge check to any daemon-test failure, 20 jobs,
   framed as supporting evidence.**
5. **Define daemon tests and the four phases; add the scope boundary,
   the two-cause fallback, PP-1022, the runner dependency and the log
   excerpt.**

## Per-Lens Results

### Clarity

**Summary**: Mostly clear; risks in "their budgets", the fit of the
reproduction criterion with a timeout raise, and inconsistent test
naming.

**Findings**: one major ("their budgets"), three minor, one
suggestion, as listed above.

### Completeness

**Summary**: Well populated; Open Questions said none despite the
unknown cause; evidence availability and frequency missing.

**Findings**: one major, two minor, as listed above.

### Dependency

**Summary**: Main relations recorded; missing the diagnostics-then-
failure ordering, log retention, runner scarcity, PP-1074's
observation and PP-1022.

**Findings**: one major, four minor, as listed above.

### Scope

**Summary**: One coherent bug item; the fix's boundary and the
two-cause fallback could grow it.

**Findings**: two minor, one suggestion, as listed above.

### Testability

**Summary**: Checkable outputs, but the post-merge check could pass
without a fix, the red/green criterion is conditional, and the
budget-raise rule is unchecked.

**Findings**: three major, three minor, as listed above.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-27

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Testability**: Post-merge criterion can pass while the lane
  still fails — Resolved
- 🟡 **Testability**: Red/green criterion assumes a deterministic
  reproduction — Resolved
- 🟡 **Testability**: "Slow rather than stuck" rule has no criterion —
  Resolved
- 🟡 **Clarity**: "their budgets" has two referents — Resolved
- 🟡 **Completeness**: Open Questions says none — Resolved
- 🟡 **Dependency**: Cause may need diagnostics and a new failure first
  — Resolved
- 🔵 All minor findings of pass 1 — Resolved
- 🔵 **Clarity**: Experiment jargon in Context — Partially resolved

### New Issues Introduced

- 🔵 **Clarity**: Unclear who can tell a wait is in the reply phase
- 🔵 **Clarity**: Budget-raise and timing-bound rules densely worded
  (suggestion)
- 🔵 **Clarity**: Summary promises a fix the item may hand off
  (suggestion)
- 🔵 **Dependency**: Reproduction under contention may rely on the CI
  experiment setup (suggestion)
- 🔵 **Scope**: Diagnostics deliverable may outlive the item
- 🔵 **Testability**: Diagnostics criterion accepts any phase name
- 🔵 **Testability**: Printing `server-stopped.json` has no criterion
- 🔵 **Testability**: Cause criterion has no end state
- 🔵 **Testability**: "Under contention" undefined
- 🔵 **Testability**: Post-merge check does not cover handed-off causes

### Assessment

No major findings remain; the item is ready to plan. All the minor
findings and suggestions above were then addressed in the item: the
reply phase's signal, a single-condition budget rule covering the
diagnostic deadline, a qualified Summary, a gloss of the experiment, a
defined contention and where to run it, each induced hang paired with
its phase, a `server-stopped.json` case, a 40-job stopping rule for the
cause, and handed-off causes excluded from the post-merge check.
