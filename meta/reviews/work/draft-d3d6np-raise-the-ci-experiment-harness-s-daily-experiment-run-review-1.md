---
type: "work-item-review"
id: "draft-d3d6np-raise-the-ci-experiment-harness-s-daily-experiment-run-review-1"
title: "Work Item Review: Raise the CI experiment harness's daily experiment-run limit to 60"
date: "2026-12-25T16:26:00+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
parent: "work-item:PP-1014"
target: "work-item:draft-d3d6np"
work_item_id: "draft-d3d6np"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 3
tags: []
last_updated: "2026-12-25T16:30:51+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Raise the CI experiment harness's daily experiment-run limit to 60

**Verdict:** REVISE

A tightly scoped task with a single purpose, clear motivation and boundary
cases, and an explicit list of rules that stay unchanged. Three lenses each
raised one major finding: which planned runs the daily count includes, a
documentation criterion that checked only for the old wording, and the
epic's cache and Actions budget left unmentioned.

### Cross-Cutting Themes

- **The README note on older-base slugs** (flagged by: completeness,
  clarity, testability) — stated as a fact in Assumptions but never asked
  for as work or checked.
- **Planned-run counting** (flagged by: clarity, testability) — the
  criteria used only one-run plans, so "counting the planned runs" was
  open to two readings.

### Findings

#### Major

- 🟡 **Clarity**: "Counting the planned runs" does not say which planned runs are counted
  **Location**: Requirements
  The item did not say whether planned runs are the runs the push is about to create or every run the experiment plans.
- 🟡 **Testability**: Documentation criterion checks only that the old wording is gone
  **Location**: Acceptance Criteria
  Deleting the budget line would pass the search for "24".
- 🟡 **Dependency**: Organisation Actions budget and cache-storage precondition not captured
  **Location**: Assumptions
  More runs a day might raise cache use against the epic's writable-cache precondition.

#### Minor

- 🔵 **Completeness**: Not stated whether the epic records why the limit is 60
  **Location**: Requirements
- 🔵 **Completeness**: README note on older-base slugs assumed, not listed as work
  **Location**: Assumptions
- 🔵 **Clarity**: Reason text follows "the limit the gate applies" or "the default budget's value"
  **Location**: Requirements
- 🔵 **Clarity**: Harness terms used without definition
  **Location**: Context
- 🔵 **Testability**: "Follows the default budget's value" has no distinguishing check
  **Location**: Acceptance Criteria
- 🔵 **Testability**: Previous-UTC-day criterion lacks counts and a verdict
  **Location**: Acceptance Criteria
- 🔵 **Testability**: Planned-run counting tested only with a one-run plan
  **Location**: Acceptance Criteria
- 🔵 **Dependency**: Downstream macOS-experiment consumers not named
  **Location**: Dependencies
- 🔵 **Dependency**: Ordering between rollout and in-flight E1 left implicit
  **Location**: Assumptions

#### Suggestions

- 🔵 **Scope**: Deriving the reason text is a small bundled refactor
  **Location**: Requirements
- 🔵 **Testability**: Boundary criterion does not exclude other rules
  **Location**: Acceptance Criteria
- 🔵 **Dependency**: GitHub API request budget not mentioned
  **Location**: Context
- 🔵 **Clarity**: Hard-to-parse Dependencies sentence; AC1's second half lacks its trigger
  **Location**: Dependencies, Acceptance Criteria

### Strengths

- ✅ One purpose throughout Summary, Requirements and Acceptance Criteria.
- ✅ The motivation is quantified (about 20 of 24 runs for one 10-per-arm macOS experiment).
- ✅ The base-commit coupling and the effect on older slugs are stated.
- ✅ Every document that restates the budget is named, and historical records are deliberately left alone.

### Recommended Changes

1. **Define planned runs and add a multi-run criterion** (addresses: planned-run counting)
2. **Add positive documentation checks and PP-1014's reason** (addresses: documentation criterion, epic reason)
3. **Make the README older-base note a requirement and criterion** (addresses: README note)
4. **Record the cache quota and API budget as unchanged bounds** (addresses: cache precondition, API budget)
5. **Pin the reason-text source and test a non-default budget** (addresses: reason text)
6. **Define harness terms inline; name PP-1022; note the E1 coupling** (addresses: clarity and dependency minors)

## Per-Lens Results

### Clarity

**Summary**: Mostly clear and consistent; ambiguities in "counting the planned runs", a README change hidden in an Assumption, the reason text's source, and undefined harness jargon.

**Findings**: one major (planned runs), three minor, two suggestions, as listed above.

### Completeness

**Summary**: Structurally complete; small gaps on the epic's recorded reason and the README note.

**Findings**: two minor, as listed above.

### Dependency

**Summary**: Most couplings mapped; the epic's cache budget precondition and downstream consumers were missing.

**Findings**: one major (cache budget), two minor, one suggestion, as listed above.

### Scope

**Summary**: Tightly scoped single-purpose task; the reason-text derivation is a small, justified bundled refactor.

**Findings**: one suggestion, as listed above.

### Testability

**Summary**: Mostly verifiable; the documentation criterion was negative-only and several criteria lacked concrete preconditions.

**Findings**: one major (documentation), three minor, one suggestion, as listed above.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-25

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Clarity**: Planned runs — Resolved (the runs the push is about to create, one per attempt)
- 🟡 **Testability**: Documentation criterion — Resolved (each item must state 60; PP-1014 gives the reason)
- 🟡 **Dependency**: Cache and Actions budget — Resolved (the 20 GB quota bounds saves whatever the run count; the read-only stopping rule still applies)
- 🔵 All completeness, clarity and dependency minors — Resolved

### New Issues Introduced
- 🟡 **Testability**: Reason-text derivation checked only against the default budget
- 🟡 **Testability**: Midnight-rollover criterion lacked isolation preconditions and an evaluation time
- 🔵 **Testability**: Stale-limit search covered only three phrasings; "PP-1014 gives the reason" undefined
- 🔵 **Dependency**: New-base runs can use up an in-flight old-base slug's 24; API budget unaddressed; PP-1063 is done
- 🔵 **Clarity**: Mixed "an experiment plans" and "a push plans"; opaque Summary phrase; "the user" unidentified

### Assessment
Two testability majors remained. The requirement was changed so the breach
detail follows the checked budget and the reason text is built from the
default budget's single value; the rollover criterion gained preconditions
and a time; the search was widened; PP-1014's reason was spelled out; the
E1 coupling, the API budget and the user's role were stated; PP-1063 was
dropped as a beneficiary.

## Re-Review (Pass 3) — 2026-12-25

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Testability**: Reason-text derivation — Resolved (the requirement now fixes the reason text to the default budget's single value)
- 🟡 **Testability**: Midnight rollover — Resolved
- 🔵 **Testability**: Search phrasings and PP-1014's reason — Resolved

### New Issues Introduced
- 🔵 **Testability**: "60 is written once" could catch unrelated 60s — addressed by rewording to the limit's value written in one place
- 🔵 **Testability**: Reason text under a non-default budget not stated — addressed ("under any budget")
- 🔵 **Testability**: "Existing tests pass unmodified" relies on those tests pinning each threshold
- 🔵 **Testability**: No criterion exercises the push command on its own (both paths use the default budget)

### Assessment
Only minor findings remain. The work item is ready for implementation.
