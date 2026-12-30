---
type: "work-item-review"
id: "draft-57bm1b-run-the-macos-integration-and-e2e-tests-only-on-main-review-1"
title: "Work Item Review: Run the macOS integration and E2E tests only on main"
date: "2026-12-30T16:15:30+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
target: "work-item:PP-1133"
work_item_id: "PP-1133"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "dependency", "testability"]
review_number: 1
review_pass: 1
tags: []
last_updated: "2026-12-30T16:15:30+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Run the macOS integration and E2E tests only on main

**Verdict:** COMMENT

The item is acceptable as it is: no lens found a critical or major problem.
Three lenses ran, because the task is small and urgent. Every finding was
addressed in the item after this one pass, and no second pass was run.

### Cross-Cutting Themes

- **Loose outcomes** (flagged by: clarity, testability) — some criteria left
  the reader to infer the result.

### Findings

#### Critical

None.

#### Major

None.

#### Minor

- 🔵 **Clarity**: 'Only on main' differs from 'any other event runs both systems'
  **Location**: Requirements
  The two rules differ for an event other than a pull request or a push to `main`. Addressed: the item says that a push to `main` is the only other event today.

- 🔵 **Clarity**: The limit is defined only in the Drafting Notes and names no actor
  **Location**: Context
  A reader of the Context alone could count a job that got no machine. Addressed: the definition and the actor are beside the limit.

- 🔵 **Clarity**: 'Given one that fails, it fails' has unclear referents
  **Location**: Acceptance Criteria
  'One' could mean the pull request or a job. Addressed: both subjects are named.

- 🔵 **Testability**: No criterion protects the Linux jobs
  **Location**: Acceptance Criteria
  The test criterion covered only changes to macOS jobs. Addressed: the test holds the exact systems of each job and event.

- 🔵 **Testability**: The coverage criterion has no definite pass result
  **Location**: Acceptance Criteria
  Two verifiers could disagree on whether the ledger entry is complete. Addressed: the criterion states what `measure:check-coverage` reports with and without the entry.

- 🔵 **Testability**: Two `main` criteria cannot be seen before the merge
  **Location**: Acceptance Criteria
  It was unclear what evidence closes them. Addressed: each names its evidence.

- 🔵 **Testability**: The README requirement has no criterion
  **Location**: Acceptance Criteria
  The task could meet every criterion with the README unchanged. Addressed: a criterion is added.

- 🔵 **Dependency**: The PP-1014 coupling is missing
  **Location**: Dependencies
  Its coverage check reads the runs that this change alters. Addressed: added.

- 🔵 **Dependency**: The remaining reliance on GitHub-hosted macOS machines is not recorded
  **Location**: Dependencies
  A remaining delay could be misread as a failure of this change. Addressed: added.

#### Suggestions

- 🔵 **Clarity**: PP-1014 terms and the D53 label are not explained
  **Location**: Requirements
  A developer new to PP-1014 must search for them. Addressed: both are explained briefly.

- 🔵 **Clarity**: 'Until PP-1129 works' does not name the event that ends the change
  **Location**: Summary
  The runner could work before the last stage is complete. Addressed: the last stage of PP-1129 is the end point.

### Strengths

- ✅ The table gives one statement of which systems each job runs on.
- ✅ The decision names its maker, date and accepted cost.
- ✅ PP-1129 is named with what it does to this change.
- ✅ The reliance on `CI passed` as the only required check is stated.
- ✅ The table is an exact expected result.
- ✅ The first criterion separates a job that does not exist from one that is skipped.

### Recommended Changes

None remain.

## Per-Lens Results

### Clarity

**Summary**: The item is clear and consistent. Small points remain on the event scope, the limit and some terms.

**Strengths**:

- The table gives one statement of which systems each job runs on.
- The decision names its maker, date and accepted cost.

**Findings**:

- 'Only on main' differs from 'any other event runs both systems' (minor, high confidence, Requirements)
- The limit is defined only in the Drafting Notes and names no actor (minor, high confidence, Context)
- 'Given one that fails, it fails' has unclear referents (minor, high confidence, Acceptance Criteria)
- PP-1014 terms and the D53 label are not explained (suggestion, medium confidence, Requirements)
- 'Until PP-1129 works' does not name the event that ends the change (suggestion, medium confidence, Summary)

### Dependency

**Summary**: Nothing blocks the work. Two couplings were missing from Dependencies.

**Strengths**:

- PP-1129 is named with what it does to this change.
- The reliance on `CI passed` as the only required check is stated.

**Findings**:

- The PP-1014 coupling is missing (minor, high confidence, Dependencies)
- The remaining reliance on GitHub-hosted macOS machines is not recorded (minor, medium confidence, Dependencies)

### Testability

**Summary**: The item is testable. Some requirements had no criterion and one outcome was loose.

**Strengths**:

- The table is an exact expected result.
- The first criterion separates a job that does not exist from one that is skipped.

**Findings**:

- No criterion protects the Linux jobs (minor, high confidence, Acceptance Criteria)
- The coverage criterion has no definite pass result (minor, medium confidence, Acceptance Criteria)
- Two `main` criteria cannot be seen before the merge (minor, medium confidence, Acceptance Criteria)
- The README requirement has no criterion (minor, high confidence, Acceptance Criteria)

---
*Review generated by /accelerator:review-work-item*
