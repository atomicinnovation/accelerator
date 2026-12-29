---
type: "work-item-review"
id: "draft-8nw3ds-apply-the-first-round-of-user-feedback-to-the-orchestration-review-1"
title: "Work Item Review: Apply the First Round of User Feedback to the Orchestration Skills"
date: "2026-12-29T20:00:00+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
target: "work-item:PP-1109"
work_item_id: "PP-1109"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 5
tags: []
last_updated: "2026-12-29T20:12:09+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Apply the First Round of User Feedback to the Orchestration Skills

**Verdict:** REVISE

The first draft captured the four feedback rules and named the right
documents, but its acceptance criteria covered only part of the
requirements, "session" and "run" were used interchangeably, the finished
state conflicted with the deferral rule, and the new sync step's
interaction with the run state's step grammar and dependency graph was not
specified.

### Cross-Cutting Themes

- **Requirements without criteria** (flagged by: completeness, scope,
  testability) — the decision-framing restatements, the waits register,
  the briefs and the glossary had no criterion.
- **Session versus run** (flagged by: clarity, scope) — the obligation's
  unit was ambiguous across hand-overs.
- **Hand-back as a third terminal state** (flagged by: clarity, scope) —
  the Assumptions reopened the loophole the rule closes.

### Findings

#### Major

- 🟡 **Testability**: Decision-framing criterion checked three of six documents
  **Location**: Acceptance Criteria
- 🟡 **Testability**: Several sync-before-PR requirements had no criterion
  **Location**: Acceptance Criteria
- 🟡 **Testability**: Work-item-skills criterion relied on an open search
  **Location**: Acceptance Criteria
- 🟡 **Testability**: Behaviour-phrased criteria needed a live run
  **Location**: Acceptance Criteria
- 🟡 **Testability**: Waits-register change had no criterion
  **Location**: Acceptance Criteria
- 🟡 **Clarity**: "Session" and "run" used interchangeably
  **Location**: Requirements
- 🟡 **Clarity**: "Handed back" conflicted with "done or deferred"
  **Location**: Assumptions
- 🟡 **Clarity**: "Draft item" could mean draft ID or draft status
  **Location**: Summary
- 🟡 **Clarity**: The rule's switching condition was stated two ways
  **Location**: Requirements

#### Minor

- 🔵 **Completeness**: W13's fate, references to the other two skills
- 🔵 **Dependency**: PP-1086, the tracker as an external system
- 🔵 **Scope**: decision framing separable; Assumption widened finished state

### Strengths

- ✅ Each feedback point is tied to the current skill behaviour it corrects.
- ✅ Requirements name the exact documents and sections each rule changes.
- ✅ Out of scope draws clear lines against PP-1090, PP-1092 and the core
  skills.

### Recommended Changes

1. **Add criteria for every requirement target** (addresses: the
   testability majors)
2. **Define session as the run and drop hand-back as a terminal state**
   (addresses: the clarity majors)
3. **Specify the new sync step's ID, dispatch and re-keying** (addresses:
   W13 fate, switching condition)

## Per-Lens Results

### Pass 1

- Clarity: 4 major, 5 minor. Completeness: 3 minor. Dependency: 3 minor.
  Scope: 3 minor. Testability: 5 major, 3 minor.

## Re-Review (Pass 2) — 2026-12-29

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 All pass-1 majors — Resolved

### New Issues Introduced
- 🟡 **Dependency**: `W1s` did not match `run_state.py`'s step grammar
- 🟡 **Dependency**: Draft promotion renames an item the run state references
- 🟡 **Testability**: W3/W4 item changes missing from the skill mapping
- 🟡 **Testability**: No check that contradicting wording is removed
- 🟡 **Clarity**: "Done" conflicted with the glossary's "settled"

### Assessment
The step was renamed `W1.1`, a re-key command was specified, and settled
became the finished state.

## Re-Review (Pass 3) — 2026-12-29

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 Pass-2 majors — Resolved

### New Issues Introduced
- 🟡 **Clarity**: "Narrowed" described a widening of the finished state
- 🟡 **Testability**: Contradiction sweep subjective and incomplete
- 🟡 **Testability**: No check that the coordinator runs the re-key

### Assessment
The finished state, the sweep's pass conditions and the coordinator's
re-key duty were stated outright.

## Re-Review (Pass 4) — 2026-12-29

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 Pass-3 majors — Resolved

### New Issues Introduced
- 🟡 **Testability**: Re-key no-op rule conflicted with its failure rules
- 🟡 **Testability**: No criterion for committing the promotion on the base
- 🟡 **Clarity**: "Status" conflated frontmatter and run item status

### Assessment
The repeat case, the promotion commit and the two status records were
defined.

## Re-Review (Pass 5) — 2026-12-29

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 Pass-4 majors — Resolved

### New Issues Introduced
- 🟡 **Testability**: `render_progress.py`'s finished flow state was not
  tested against settled-or-deferred — fixed after the pass
- 🔵 **Clarity**: sweep scope, step-result status names, wording drift,
  W11/W14 `done` — the sweep scope, result names and drift were fixed

### Assessment
Work item is acceptable: one major finding, fixed after the pass; the
remaining minors are recorded here for the implementer.
