---
type: "work-item-review"
id: "PP-1072-remove-the-ci-experiment-harness-s-daily-macos-job-hours-limit-review-1"
title: "Work Item Review: Remove the CI experiment harness's daily macOS job-hours limit"
date: "2026-12-25T13:07:32+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
parent: "work-item:PP-1014"
target: "work-item:PP-1072"
work_item_id: "PP-1072"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 1
tags: []
last_updated: "2026-12-25T13:07:32+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Remove the CI experiment harness's daily macOS job-hours limit

**Verdict:** COMMENT

A tightly bounded task: one gate rule goes, with its setting, accounting,
the pair decision's use of it and its dry-run output, and the documents
that restate it. Scope, completeness and dependencies are sound; the one
major finding was an acceptance criterion with no named search terms, and
the rest are wording and precision points. Work item is acceptable but
could be improved — see the major finding below. An earlier draft of this
item, which raised the limit to 12 hours, was reviewed before the user
changed the scope to removal; its findings informed this draft.

### Cross-Cutting Themes

- **Imprecise verification inputs** (flagged by: testability, clarity) —
  the search criterion named no terms, the dry-run criterion had no input
  and "quiet" was undefined next to the defined "off-peak".
- **Who benefits, and when** (flagged by: dependency) — E1's slug predates
  the change, so it keeps the old limit unless started again.

### Findings

#### Major

- 🟡 **Testability**: The documentation-search criterion names no search terms and conflicts with the required "why there is none" text
  **Location**: Acceptance Criteria
  A plain search would match the epic's new "no limit on macOS job-hours" sentence, so two verifiers could disagree.

#### Minor

- 🔵 **Testability**: The dry-run criterion has no input, so it can pass trivially
  **Location**: Acceptance Criteria
- 🔵 **Testability**: "Depends only on" for the pair decision is checked only in the positive case
  **Location**: Requirements
- 🔵 **Testability**: Removing the budget setting and accounting has no criterion
  **Location**: Acceptance Criteria
- 🔵 **Clarity**: "Quiet" is undefined and sits next to the defined "off-peak"
  **Location**: Acceptance Criteria
- 🔵 **Clarity**: The Context and Acceptance Criteria give different lists of retained rules
  **Location**: Context
- 🔵 **Clarity**: Gate, in-workflow gate, push command and schedule are used without saying how they relate
  **Location**: Requirements
- 🔵 **Clarity**: Undefined terms: "slugs" and "the user"
  **Location**: Assumptions
- 🔵 **Dependency**: Blocks note and Assumptions disagree on whether E1 benefits
  **Location**: Dependencies
- 🔵 **Dependency**: In-progress PP-1063 is a consumer but is not named
  **Location**: Dependencies

#### Suggestions

- 🔵 **Testability**: "Only tests that asserted the daily macOS rule change" depends on the reviewer's judgement
  **Location**: Acceptance Criteria
- 🔵 **Clarity**: "Another macOS experiment in flight" and "the five work items above" are imprecise
  **Location**: Acceptance Criteria
- 🔵 **Completeness**: References list bare IDs without titles or roles
  **Location**: References
- 🔵 **Scope**: Documentation requirement may already be partly done in the referenced work items
  **Location**: Requirements

### Strengths

- ✅ Summary, Requirements and Acceptance Criteria describe the same single removal, with every other rule stated as unchanged.
- ✅ The Context explains why a restart cannot lift the limit and records the user's reasoning for removal.
- ✅ Criteria use quantities well past the old 4-hour threshold, so a pass shows the limit is gone.
- ✅ Historical records (PP-1015, plans, research) are deliberately left alone.

### Recommended Changes

1. **Name the search terms and add a criterion for the epic's reason** (addresses: documentation-search criterion; setting and accounting)
2. **Give the dry-run criterion a defined outcome over every attempt** (addresses: dry-run criterion)
3. **Add the peak and in-flight contrasts to the pair criterion** (addresses: "depends only on")
4. **Define off-peak in the criteria, align the retained-rule lists, and relate the gate to the schedule** (addresses: clarity findings)
5. **State that E1 benefits only if started again, and name PP-1063** (addresses: dependency findings)
6. **Rephrase the unchanged-tests clause and give References roles** (addresses: suggestions)

## Per-Lens Results

### Clarity

**Summary**: One clear intent throughout; weak spots are undefined
"quiet", mismatched retained-rule lists, and unexplained actors and terms.

### Completeness

**Summary**: Well populated for a task; only References lacked roles.

### Dependency

**Summary**: Couplings mostly explicit; E1's benefit was overstated and
PP-1063 was not named as a consumer.

### Scope

**Summary**: A single coherent unit of work; documentation updates travel
with the change.

### Testability

**Summary**: Gate scenarios are concrete; the search, dry-run and pair
criteria needed defined inputs and contrasts.

## Changes Made After Review

The findings were addressed in the work item without a further review pass:
- 🟡 **Testability**: Documentation-search criterion — Resolved (terms named; separate criterion for the epic's reason)
- 🔵 **Testability**: Dry-run criterion — Resolved
- 🔵 **Testability**: Pair decision positive-only — Resolved (peak and in-flight contrasts added)
- 🔵 **Testability**: Setting and accounting — Resolved (identifiers in the search)
- 🔵 **Clarity**: "Quiet" — Resolved (off-peak defined in the criteria)
- 🔵 **Clarity**: Retained-rule lists — Resolved
- 🔵 **Clarity**: Gate and schedule — Resolved (Context relates them)
- 🔵 **Clarity**: "Slugs" — Resolved; "the user" kept as the maintainer who decides and merges
- 🔵 **Dependency**: E1 benefit — Resolved
- 🔵 **Dependency**: PP-1063 — Resolved (named as a later beneficiary)
- 🔵 **Completeness**: References roles — Resolved
- 🔵 **Scope**: Documentation already done — Not a change: the edits travel with this change
