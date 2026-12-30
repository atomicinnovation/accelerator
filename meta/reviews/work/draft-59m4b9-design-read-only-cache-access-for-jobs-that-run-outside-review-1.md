---
type: "work-item-review"
id: "draft-59m4b9-design-read-only-cache-access-for-jobs-that-run-outside-review-1"
title: "Work Item Review: Design read-only cache access for jobs that run outside packages"
date: "2026-12-30T13:00:30+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
target: "work-item:PP-1127"
work_item_id: "PP-1127"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 3
tags: []
last_updated: "2026-12-30T13:02:29+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Design read-only cache access for jobs that run outside packages

**Verdict:** REVISE

A correctly typed spike with one purpose, a time-box, a named decision-maker and
a clean boundary with PP-1126. It was not yet ready: its proof that
`cache-mode: read` works would also pass without the setting, its cost numbers
had no definitions or minimum, and five designs were costed in full in two days.

### Cross-Cutting Themes

- **The numbers cannot be checked** (flagged by: testability, clarity) — warm,
  cold, the period and the baseline are not defined.
- **The release jobs' own right to save** (flagged by: clarity, completeness) —
  never stated, though it decides whether release builds stay warm.
- **Too much for the time-box** (flagged by: scope, testability) — no order of
  work, and no exit when time runs out.
- **The branch run** (flagged by: dependency, clarity) — it needs the user's
  agreement and seems to conflict with the scope section.

### Findings

#### Critical

None.

#### Major

- 🟡 **Testability**: The cache-mode proof would pass even without cache-mode
  **Location**: Acceptance Criteria
  The cache actions save nothing after an exact match in any mode, so
  "restored, saved none and passed" proves nothing about the limit.
- 🟡 **Testability**: The cost criterion can be met with little or no usable data
  **Location**: Acceptance Criteria
  No cell must hold a number, and no minimum number of runs is set.
- 🟡 **Testability**: Warm, cold and the measurement window are not defined
  **Location**: Requirements
  Two people could read the same logs and get different medians.
- 🟡 **Scope**: Full costing of all five designs is broad for the two-day
  time-box
  **Location**: Requirements
  Nothing says which designs come first or when one can be dropped.
- 🟡 **Clarity**: The release jobs' own right to save is never stated
  **Location**: Requirements
  "Entries are no longer saved on `main`" could include the release jobs.
- 🟡 **Clarity**: Unclear whether the spike may recommend design d or e
  **Location**: Requirements
  They are "a comparison and not a replacement", yet the spike recommends one
  of a to e.

#### Minor

- 🔵 **Testability**: Several required answers are not held by any criterion
- 🔵 **Testability**: No way is given to confirm that every job is listed
- 🔵 **Testability**: The time-box exit does not match the criteria
- 🔵 **Testability**: The actionlint criterion fits only one of its two outcomes
- 🔵 **Scope**: The `actions: write` question is answered for every design
- 🔵 **Scope**: Title and Summary are narrower than the designs compared
- 🔵 **Scope**: Closing the spike depends on events outside its time-box
- 🔵 **Completeness**: The release jobs' own cache mode is not asked for
- 🔵 **Dependency**: The user's agreement to the branch run is not listed
- 🔵 **Dependency**: PP-1126's test may forbid some designs as written
- 🔵 **Dependency**: PP-1026, which may split `prerelease`, is missing
- 🔵 **Clarity**: The ban on workflow changes conflicts with the branch run
- 🔵 **Clarity**: "Added or saved" has no stated baseline
- 🔵 **Clarity**: The Summary names fewer possible writers than Context does

#### Suggestions

- 🔵 **Completeness**: The macOS timing table covers four of the seven jobs
- 🔵 **Completeness**: No named section for the results and decision
- 🔵 **Dependency**: The pinned cache actions are not listed as outside systems
- 🔵 **Testability**: The recommendation has no stated basis to check it against
- 🔵 **Clarity**: A few project terms are used without explanation

### Strengths

- ✅ The user's decision gate is stated the same way throughout, and "nothing is
  built" is a checkable criterion.
- ✅ What GitHub documents, what was seen here and what is untested are kept
  apart.
- ✅ Existing logs come first, and an experiment only where they cannot answer.
- ✅ The conflict with PP-1017 over who saves is named, with a rule to settle it.

### Recommended Changes

1. **Prove the limit on a miss, with a control** (addresses: the proof finding)
2. **Define warm, partial, cold, period, baseline and sample, and mark the cells
   that must hold a number** (addresses: the two findings on numbers)
3. **Work in two stages and keep at most three designs** (addresses: the scope
   major)
4. **State the release jobs' right to save, and which designs may be
   recommended** (addresses: the two clarity majors)
5. **Add the missing gates and links to Dependencies** (addresses: the
   dependency findings)

## Per-Lens Results

### Clarity

**Summary**: Mostly unambiguous. The gaps are in the design definitions.

**Findings**: two major (high and medium confidence), three minor, one
suggestion.

### Completeness

**Summary**: Structurally complete, with six questions, a time-box and
enumerable deliverables.

**Findings**: one minor (high confidence), two suggestions.

### Dependency

**Summary**: Strong. Nothing uncaptured would stop the start.

**Findings**: three minor, one suggestion.

### Scope

**Summary**: Coherent and correctly typed. The risk is breadth.

**Findings**: one major (medium confidence), three minor.

### Testability

**Summary**: The exit artefacts can be listed, but the proof and the cost
criterion are weak.

**Findings**: three major (two of high confidence), four minor, one suggestion.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-30

**Verdict:** REVISE

All five lenses read the edited item afresh.

### Previously Identified Issues

- 🟡 **Testability**: The cache-mode proof would pass even without cache-mode —
  Partially resolved. It used a miss, but the harness itself could have stopped
  the save.
- 🟡 **Testability**: The cost criterion can be met with little data — Resolved
- 🟡 **Testability**: Warm, cold and the window are not defined — Resolved
- 🟡 **Scope**: Full costing of all five designs — Resolved by two stages
- 🟡 **Clarity**: The release jobs' own right to save — Resolved
- 🟡 **Clarity**: Whether d or e may be recommended — Resolved
- 🔵 The fourteen minor findings and five suggestions — Resolved, except that
  scope still finds the time-box tight

### New Issues Introduced

- 🟡 **Testability**: The no-save proof can pass without a save being attempted
- 🟡 **Testability**: No outcome is defined if the branch run is agreed but cannot
  happen
- 🟡 **Testability**: The practical check demands a positive result instead of an
  answer
- 🔵 **Scope**: Questions 4 and 5 are partly build detail
- 🔵 **Clarity**: Open question 1 left out design a; the place of partial matches
  was not stated
- 🔵 **Testability**: Dropped designs have no cost-table numbers; the measurement
  rules were not in the criterion; some required macOS cells may have no data

### Assessment

The proof criterion needed one more round.

## Re-Review (Pass 3) — 2026-12-30

**Verdict:** COMMENT

Testability only, because the three majors were its own.

### Previously Identified Issues

- 🟡 **Testability**: The no-save proof can pass without a save being attempted —
  Resolved. Saving is switched on, and a control in the same run must save.
- 🟡 **Testability**: No outcome if the branch run cannot happen — Resolved by a
  limit of ten working days
- 🟡 **Testability**: The check demands a positive result — Resolved. It records
  what happened.
- 🔵 The other findings of pass 2 — Resolved. Questions 4 and 5 stay, because the
  user asked for both, but they are the first to drop if time runs short.

### New Issues Introduced

- 🔵 **Testability**: The control may share the test job's cache name — fixed
- 🔵 **Testability**: The fallback did not cover "no safe way was found" — fixed

### Assessment

No critical or major finding is left. The spike can start.
