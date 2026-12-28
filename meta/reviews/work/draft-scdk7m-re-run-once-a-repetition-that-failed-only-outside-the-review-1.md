---
type: "work-item-review"
id: "draft-scdk7m-re-run-once-a-repetition-that-failed-only-outside-the-review-1"
title: "Work Item Review: Re-run once a repetition that failed only outside the measured lane"
date: "2026-12-27T23:58:53+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
parent: "work-item:PP-1014"
target: "work-item:draft-scdk7m"
work_item_id: "draft-scdk7m"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 3
tags: []
last_updated: "2026-12-28T00:02:19+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Re-run once a repetition that failed only outside the measured lane

**Verdict:** REVISE

The item is one coherent story that maps each limit of the user's option B
to a requirement, with a precise checklist for "outside the measured lane"
and well-covered refusal cases. It needed work at the edges: the line
between a run and a repetition, what a re-run is and who pushes it,
criteria for the candidate-arm path, the measured-lane recording and the
compare-ci and placement exclusions, the ordering the harness's trust
boundary imposes on PP-1022, and a re-run allowed without a readable
failing test although the decision requires one to be recorded.

### Cross-Cutting Themes

- **Unsettled re-run mechanics** (flagged by: clarity, completeness,
  testability, scope) — numbering, pairing and who pushes a re-run were
  left open, so the accepting criterion could not assert an outcome.
- **Candidate changed-code detection** (flagged by: scope, dependency,
  testability) — the path test depends on an unknown source of task
  declarations and had no criteria; a fail-closed fallback is needed.
- **Record of the decision and of re-runs** (flagged by: completeness,
  clarity, scope) — the decision had no findable record, and harness and
  ledger record fields differed; the failing test might be unreadable.

### Findings

#### Major

- 🟡 **Scope**: A re-run can be allowed without a readable failing test
  **Location**: Requirements (2 and 5)
  The decision requires every re-run to be recorded with its failing test.
- 🟡 **Dependency**: Merge-to-main and new-slug ordering not captured
  **Location**: Dependencies
  The pre-check refuses an attempt whose `tasks/ci_experiment/` differs from its base's.
- 🟡 **Testability**: No criterion for the candidate-arm re-run or the fail-closed rule
  **Location**: Acceptance Criteria
- 🟡 **Testability**: Measured-lane recording has no criterion
  **Location**: Requirements
- 🟡 **Testability**: Placement and compare-ci's verdict on unreplaced failures not covered
  **Location**: Acceptance Criteria
- 🟡 **Testability**: Accepting criterion depends on unresolved Open Questions
  **Location**: Open Questions
- 🟡 **Clarity**: "Failed run" and "repetition" used interchangeably
  **Location**: Requirements
- 🟡 **Clarity**: Who starts a re-run, and when, is not stated
  **Location**: Requirements

#### Minor

- 🔵 **Completeness**: Open questions decide how requirement 3 is built
- 🔵 **Completeness**: The user's decision has no findable source
- 🔵 **Completeness**: Two requirements have no matching criterion
- 🔵 **Dependency**: Effect on other in-flight slugs not captured
- 🔵 **Dependency**: Reciprocal `blocked_by` on PP-1022 not called for
- 🔵 **Dependency**: GitHub job logs and the API budget not recorded
- 🔵 **Dependency**: Possible prerequisite: a source of tasks' declared paths
- 🔵 **Scope**: Timeouts, set-up failures and unreadable logs stricter than the decision
- 🔵 **Scope**: Excluding task times goes beyond job duration
- 🔵 **Scope**: compare-ci change bundles a separate tool
- 🔵 **Scope**: Changed-code detection is an unsized sub-problem
- 🔵 **Testability**: A re-run that is itself cancelled is unspecified
- 🔵 **Testability**: In-progress push and dry-run behaviour unspecified
- 🔵 **Testability**: Reporting criteria miss requirement 5's fields
- 🔵 **Testability**: Documentation criterion relies on judgement
- 🔵 **Clarity**: "Re-run" confusable with GitHub's job re-run
- 🔵 **Clarity**: The runner speed probe is itself a mise task
- 🔵 **Clarity**: "Fills the repetition's place" unclear for a job that never landed
- 🔵 **Clarity**: "Option B" points to a decision the reader cannot see
- 🔵 **Clarity**: Harness and ledger record contents differ

#### Suggestions

- 🔵 **Scope**: Slug-wide cap and fresh pairs would go beyond the decision
- 🔵 **Testability**: Budget accounting of re-runs is never verified
- 🔵 **Clarity**: "Requirements 2 and 4's other rules" hard to parse
- 🔵 **Clarity**: Undefined "mid-lane" and a cryptic ledger citation

### Strengths

- ✅ Every limit in the user's decision maps to a specific requirement and criterion.
- ✅ "Outside the measured lane" is a checklist of independently checkable conditions.
- ✅ Context quotes today's rule and gives concrete flake history and budget arithmetic.
- ✅ Slugs that name no measured lane keep today's rule, with a regression criterion.
- ✅ Drafting Notes make each interpretation visible.

### Recommended Changes

1. **Define repetition job, re-run and task step; name the push as actor**
   (addresses: run/repetition, who starts, re-run term, probe as mise task)
2. **Settle numbering and pairing as defaults in Requirements** (addresses:
   open questions decide requirement 3, accepting criterion depends on them)
3. **Require a readable failing test for eligibility** (addresses: re-run
   without a failing test)
4. **Add criteria** for lane recording, candidate path and fail-closed
   cases, placement and listed run IDs, unreplaced failures, cancelled
   re-runs, waiting push and dry run, several failing tasks, cap
   accounting, and a listed documentation checklist.
5. **Record ordering and couplings** in Dependencies: merge to `main`, new
   slug, in-flight slugs, logs and API budget, fail-closed fallback, and
   the reverse edge on PP-1022.
6. **State the decision in Context** and mark the slug-wide cap as needing
   a user decision.

## Per-Lens Results

### Clarity

**Summary**: Mostly precise; the main problems are the run/repetition
boundary and the undefined mechanism of a re-run.

**Findings**: as listed above (2 major, 5 minor, 2 suggestions).

### Completeness

**Summary**: Structurally complete; a few open questions decide the core
mechanism, the decision lacks a source, and two requirements lack criteria.

**Findings**: as listed above (3 minor).

### Dependency

**Summary**: The consumer and related items are captured; the ordering
the trust boundary imposes and several couplings are not.

**Findings**: as listed above (1 major, 4 minor).

### Scope

**Summary**: One coherent story mostly matching the decision, short of it
on recording a failing test and beyond it in a few conservative choices.

**Findings**: as listed above (1 major, 4 minor, 1 suggestion).

### Testability

**Summary**: Strong Given/When/Then shape and refusal coverage, but
several requirements had no criterion.

**Findings**: as listed above (4 major, 4 minor, 1 suggestion).

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-28

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 Every pass-1 major and minor finding — Resolved, except:
- 🟡 **Testability**: Placement and compare-ci's verdict on unreplaced failures — Partially resolved
- 🟡 **Testability**: Accepting criterion depends on unresolved Open Questions — Partially resolved
- 🔵 **Scope**: compare-ci change bundles a separate tool — Partially resolved
- 🔵 **Scope**: Changed-code detection is an unsized sub-problem — Partially resolved

### New Issues Introduced
- 🟡 **Clarity**: An ubuntu run mixing a set-aside job with landed ones reaches `measure:compare-ci` with nothing to mark the failure
- 🟡 **Testability**: The candidate re-run criterion cannot pass under the fail-closed fallback when no record of task sources exists
- 🔵 **Testability**: AC2's "exactly one attempt" conflicts with carrying on topping up
- 🔵 **Clarity**: Sibling jobs of a repetition on other OSes not addressed
- 🔵 **Clarity**: A failing test's file assumed findable

### Assessment
Two majors remained; fixed by naming set-aside jobs to `measure:compare-ci`
(requirements 6 and 8, an ubuntu criterion), making the candidate re-run
criterion conditional with a fallback criterion, re-running a repetition on
every OS, and failing closed on an unfound test file.

## Re-Review (Pass 3) — 2026-12-28

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Clarity**: Mixed ubuntu run reaches compare-ci unmarked — Resolved
- 🟡 **Testability**: Candidate criterion under the fallback — Resolved
- 🔵 **Testability**: AC2 "exactly one attempt" — Resolved
- 🔵 **Clarity**: Sibling jobs on other OSes — Resolved
- 🔵 **Clarity**: Failing test's file findable — Resolved

### New Issues Introduced
- 🔵 **Clarity**: AC4's left-out run wording; "no record of a task's sources" ambiguous; no rule for a re-run owed at the cap — fixed after this pass
- 🔵 **Testability**: unfound test file and the cross-OS set-aside lacked criteria — fixed after this pass
- 🔵 **Scope** (suggestion): harness, compare-ci and documents in one story; splitting out "compare-ci accepts set-aside jobs" is an option for planning

### Assessment
No major or critical findings remain, and the item stays within the user's
option B. It is ready for research and planning.
