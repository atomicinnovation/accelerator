---
type: "work-item-review"
id: "draft-n9nc8h-re-test-a-pull-request-before-merge-when-another-item-of-review-1"
title: "Work Item Review: Re-Test a Pull Request Before Merge When Another Item of the Run Changed the Same Files"
date: "2026-12-30T06:49:21+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
target: "work-item:draft-n9nc8h"
work_item_id: "draft-n9nc8h"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 4
tags: []
last_updated: "2026-12-30T06:53:45+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Re-Test a Pull Request Before Merge When Another Item of the Run Changed the Same Files

**Verdict:** REVISE

The item is clear, complete and one coherent story, and its choice of "same
file" rests on evidence. Two major findings hold it back: the rule that merges
take turns is not fully covered by criteria, and PP-1103 does not yet record
that it waits for this item.

### Cross-Cutting Themes

- **Merges from outside the run** (flagged by: clarity, completeness, scope) —
  the exclusion reads as settled in one place and as an open question in
  another.
- **The merge turn** (flagged by: clarity, testability) — when a watch gives up
  its turn is undefined, and parts of the rule have no criterion.
- **The re-test limit** (flagged by: clarity, testability) — the count after a
  re-test the user allows is not stated.

### Findings

#### Critical

None.

#### Major

- 🟡 **Dependency**: PP-1103 does not record that it waits for this item
  **Location**: Dependencies
  PP-1103 is `ready` and names only PP-1102, PP-1098 and PP-1109, so the trial could start without this check.

- 🟡 **Testability**: Two parts of the one-at-a-time merge rule have no criterion
  **Location**: Acceptance Criteria
  An implementation that releases the turn when the merge command returns, or that uses stale data after waiting, would pass every criterion.

#### Minor

- 🔵 **Clarity**: Merges from outside the run are both decided and still open
  **Location**: Drafting Notes
  Out of scope and Open Questions treat the exclusion as settled, while the Drafting Notes say the question is with the user.

- 🔵 **Clarity**: End of a watch's turn is undefined when it checks but does not merge or end
  **Location**: Requirements
  Read literally, a watch that cannot complete its check holds the turn until it times out and blocks every other watch.

- 🔵 **Clarity**: Effect of the user's choice to re-test once more on the limit is unstated
  **Location**: Requirements
  The item does not say whether the extra re-test raises the count or whether the user is asked again.

- 🔵 **Clarity**: "No longer ready" does not say when the user is told
  **Location**: Requirements
  The user could merge a pull request they were told was ready while its re-test is pending.

- 🔵 **Completeness**: A question still with the user is not listed as open
  **Location**: Open Questions
  Open Questions says "None" while the Drafting Notes record a pending question.

- 🔵 **Completeness**: The watch's new run-state input is not stated as a requirement
  **Location**: Requirements
  That the watch needs the run directory appears only as an observation in Technical Notes.

- 🔵 **Dependency**: Relies on PP-1109 behaviour that PP-1109's work item does not state
  **Location**: Technical Notes
  Three behaviours come from PP-1109's plan, not its criteria, so it could land without them.

- 🔵 **Dependency**: The required check on `main` is an unlisted external precondition
  **Location**: Dependencies
  Without a required check on the base, this check silently never applies.

- 🔵 **Dependency**: The out-of-scope fallback depends on `main`'s CI, which PP-1035 plans to change
  **Location**: Requirements
  Nothing records that `main` must keep testing merged combinations.

- 🔵 **Scope**: Restarting watches for items awaiting the user's merge is separable
  **Location**: Requirements
  It widens the story from a pre-merge check to monitoring pull requests already reported ready.

- 🔵 **Scope**: Scope boundary on outside merges is stated as settled but is still with the user
  **Location**: Drafting Notes
  A yes would change which merges count and how they are found.

- 🔵 **Testability**: The "earliest run" rule for several CI runs is not verified
  **Location**: Acceptance Criteria
  Using the latest run's time would pass and miss a merge between the two.

- 🔵 **Testability**: The concurrency criterion leaves a needed precondition unstated
  **Location**: Acceptance Criteria
  The result also depends on merge authority, the same base and when both runs were created.

- 🔵 **Testability**: Coordinator behaviour is only partly covered, and only by reading
  **Location**: Acceptance Criteria
  The notification rule and the count after an extra re-test are not checked.

- 🔵 **Testability**: The document criteria do not say how they are checked
  **Location**: Acceptance Criteria
  "When it is read" could mean a review or a text assertion.

#### Suggestions

- 🔵 **Clarity**: Table's zero count and "finds #374" appear to conflict
  **Location**: Context
  The text does not say that #371 is outside the 45.

- 🔵 **Clarity**: Output is undefined when pull requests count as related without a known shared path
  **Location**: Requirements
  The line and the repair brief could show an empty list.

- 🔵 **Clarity**: "Settled" is listed as a term but never used
  **Location**: Summary
  A reader may look for a rule that depends on it.

- 🔵 **Scope**: Summary understates the breadth of the Requirements
  **Location**: Summary
  It says "one check" but the item also covers turns, a limit and watch restarts.

- 🔵 **Testability**: The timeout during repeated check failures is not verified
  **Location**: Acceptance Criteria
  A watch that retries forever would meet the criterion.

### Strengths

- ✅ "Related" is defined once and used consistently.
- ✅ The actor for almost every action is named.
- ✅ Boundary cases each have one stated result.
- ✅ The Summary names who benefits, what is wanted and why.
- ✅ The Context gives a concrete incident and the cost of each alternative.
- ✅ The Requirements cover trigger, action, failure handling, limit and documents.
- ✅ The PP-1109 blocker names the exact shared surfaces.
- ✅ The Blocks entry for PP-1103 says why the order matters.
- ✅ The external entry lists the host data needed.
- ✅ Nearly every requirement serves the single purpose in the Summary.
- ✅ The Out of scope list is specific.
- ✅ The narrow definition is backed by evidence from 45 merged pull requests.
- ✅ The incident is a regression criterion with exact commits, times and path.
- ✅ Negative cases are listed one by one.
- ✅ Failure paths have observable outcomes.

### Recommended Changes

1. **Cover the whole merge turn with criteria** (addresses: the testability
   major, the concurrency precondition, the end of a turn)
2. **Record that PP-1103 must name this item** (addresses: the dependency major)
3. **State the outside-merges question once, as open and not blocking**
   (addresses: the three findings on it)
4. **Say what the count becomes and when the user is told** (addresses: the
   clarity and testability findings on both)
5. **Name the remaining couplings** (addresses: PP-1109's behaviours, the
   required check, PP-1035)
6. **Tidy the Summary, the table's note and the incomplete-list wording**

## Per-Lens Results

### Clarity

**Summary**: Clear overall: the rule, the actor for each step and the outcome of each case are nearly always explicit. The remaining ambiguities are at the edges.

**Strengths**:

- "Related" is defined once and used consistently.
- The actor for almost every action is named.
- Boundary cases each have one stated result.

**Findings**:

- 🔵 **Merges from outside the run are both decided and still open** (minor, high confidence) — Drafting Notes. Out of scope and Open Questions treat the exclusion as settled, while the Drafting Notes say the question is with the user.
- 🔵 **End of a watch's turn is undefined when it checks but does not merge or end** (minor, medium confidence) — Requirements. Read literally, a watch that cannot complete its check holds the turn until it times out and blocks every other watch.
- 🔵 **Effect of the user's choice to re-test once more on the limit is unstated** (minor, medium confidence) — Requirements. The item does not say whether the extra re-test raises the count or whether the user is asked again.
- 🔵 **"No longer ready" does not say when the user is told** (minor, medium confidence) — Requirements. The user could merge a pull request they were told was ready while its re-test is pending.
- 🔵 **Table's zero count and "finds #374" appear to conflict** (suggestion, medium confidence) — Context. The text does not say that #371 is outside the 45.
- 🔵 **Output is undefined when pull requests count as related without a known shared path** (suggestion, medium confidence) — Requirements. The line and the repair brief could show an empty list.
- 🔵 **"Settled" is listed as a term but never used** (suggestion, high confidence) — Summary. A reader may look for a rule that depends on it.

### Completeness

**Summary**: Structurally complete for a story, with every section populated and valid frontmatter. Two small gaps remain.

**Strengths**:

- The Summary names who benefits, what is wanted and why.
- The Context gives a concrete incident and the cost of each alternative.
- The Requirements cover trigger, action, failure handling, limit and documents.

**Findings**:

- 🔵 **A question still with the user is not listed as open** (minor, high confidence) — Open Questions. Open Questions says "None" while the Drafting Notes record a pending question.
- 🔵 **The watch's new run-state input is not stated as a requirement** (minor, medium confidence) — Requirements. That the watch needs the run directory appears only as an observation in Technical Notes.

### Dependency

**Summary**: The main couplings are captured with reasons. The gaps are at the edges of those entries.

**Strengths**:

- The PP-1109 blocker names the exact shared surfaces.
- The Blocks entry for PP-1103 says why the order matters.
- The external entry lists the host data needed.

**Findings**:

- 🟡 **PP-1103 does not record that it waits for this item** (major, high confidence) — Dependencies. PP-1103 is `ready` and names only PP-1102, PP-1098 and PP-1109, so the trial could start without this check.
- 🔵 **Relies on PP-1109 behaviour that PP-1109's work item does not state** (minor, medium confidence) — Technical Notes. Three behaviours come from PP-1109's plan, not its criteria, so it could land without them.
- 🔵 **The required check on `main` is an unlisted external precondition** (minor, medium confidence) — Dependencies. Without a required check on the base, this check silently never applies.
- 🔵 **The out-of-scope fallback depends on `main`'s CI, which PP-1035 plans to change** (minor, medium confidence) — Requirements. Nothing records that `main` must keep testing merged combinations.

### Scope

**Summary**: One coherent increment within two closely coupled skills, and story is the right kind. The concerns are minor.

**Strengths**:

- Nearly every requirement serves the single purpose in the Summary.
- The Out of scope list is specific.
- The narrow definition is backed by evidence from 45 merged pull requests.

**Findings**:

- 🔵 **Restarting watches for items awaiting the user's merge is separable** (minor, medium confidence) — Requirements. It widens the story from a pre-merge check to monitoring pull requests already reported ready.
- 🔵 **Scope boundary on outside merges is stated as settled but is still with the user** (minor, medium confidence) — Drafting Notes. A yes would change which merges count and how they are found.
- 🔵 **Summary understates the breadth of the Requirements** (suggestion, medium confidence) — Summary. It says "one check" but the item also covers turns, a limit and watch restarts.

### Testability

**Summary**: Highly testable: most criteria state a precondition, an action and an observable outcome. The main gap is in the one-at-a-time merge rule.

**Strengths**:

- The incident is a regression criterion with exact commits, times and path.
- Negative cases are listed one by one.
- Failure paths have observable outcomes.

**Findings**:

- 🟡 **Two parts of the one-at-a-time merge rule have no criterion** (major, high confidence) — Acceptance Criteria. An implementation that releases the turn when the merge command returns, or that uses stale data after waiting, would pass every criterion.
- 🔵 **The "earliest run" rule for several CI runs is not verified** (minor, high confidence) — Acceptance Criteria. Using the latest run's time would pass and miss a merge between the two.
- 🔵 **The concurrency criterion leaves a needed precondition unstated** (minor, medium confidence) — Acceptance Criteria. The result also depends on merge authority, the same base and when both runs were created.
- 🔵 **Coordinator behaviour is only partly covered, and only by reading** (minor, medium confidence) — Acceptance Criteria. The notification rule and the count after an extra re-test are not checked.
- 🔵 **The document criteria do not say how they are checked** (minor, medium confidence) — Acceptance Criteria. "When it is read" could mean a review or a text assertion.
- 🔵 **The timeout during repeated check failures is not verified** (suggestion, medium confidence) — Acceptance Criteria. A watch that retries forever would meet the criterion.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-30T06:51:38+00:00

**Verdict:** REVISE

### Previously Identified Issues

- 🟡 **Testability**: Two parts of the one-at-a-time merge rule have no criterion — Resolved
- 🟡 **Dependency**: PP-1103 does not record that it waits for this item — Partially resolved (this item now says so; PP-1103 is edited outside it)
- 🔵 **Clarity, Completeness, Scope**: Merges from outside the run — Resolved
- 🔵 **Clarity, Testability**: End of a turn, count after an extra re-test, when the user is told — Resolved
- 🔵 **Completeness, Dependency, Scope, Testability**: Run-state input, PP-1035, the required check, the Summary, the earliest run, preconditions, how documents are checked, the timeout — Resolved

### New Issues Introduced

- 🟡 **Clarity, Testability**: The turn rule contradicts itself when a watch dies with a merge in flight
- 🟡 **Testability**: No outcome is defined when a turn never ends
- 🔵 **Clarity**: "Check" names both the new test and CI checks
- 🔵 **Clarity**: Turns when the base requires no check; "hold the item"; a pull request merged by hand as an example of an outside merge; #371 and #374 not said to be items of one run; how the cost figures are measured
- 🔵 **Testability**: The section 5 criterion bundles many checks; nothing verifies that ignored prefixes reach the watch; several merges at one check; forced overlap; two coordinator behaviours without a criterion
- 🔵 **Completeness**: What does not count as a re-test is only in the Technical Notes; no action if a PP-1109 behaviour is missing
- 🔵 **Scope**: The limit and the restarted watches could be delivered separately; the edit to PP-1103 is not assigned
- 🔵 **Dependency**: PP-1103 calls `main` unprotected; PP-1035 does not record its constraint; macOS capacity is not listed

### Assessment

Every finding above was then addressed in the item. The new test is called the
staleness check throughout, a watch gives up its turn whenever it ends, and the
moment in which a merge in flight could be missed is recorded as an accepted
gap. The story stays whole, with the check and the turns landing first. The two
lenses with major findings are run again.

## Re-Review (Pass 3) — 2026-12-30T06:52:34+00:00

**Verdict:** REVISE

Run through the clarity and testability lenses, which held the major findings.

### Previously Identified Issues

- 🟡 **Clarity, Testability**: The turn rule contradicts itself when a watch dies with a merge in flight — Resolved
- 🟡 **Testability**: No outcome is defined when a turn never ends — Resolved
- 🔵 **Clarity, Testability**: The minor findings of pass 2 — Resolved

### New Issues Introduced

- 🟡 **Clarity**: "Ends any other way" tells the user not to merge in cases where that is wrong or contradictory
- 🟡 **Testability**: No criterion covers long file lists or says how an incomplete list is recognised
- 🔵 **Clarity**: Merge completion in the Assumptions; the scope of "nothing merges meanwhile"; "re-run" used for two things; a quoted rule that is not in the item; an ambiguous "it" in the incident
- 🔵 **Testability**: Skipping the turn, the ready outcome without `--merge`, "acts on the new state", "at once", and the user's choice to merge a stale pull request

### Assessment

Every finding was then addressed in the item. Both lenses are run once more.

## Re-Review (Pass 4) — 2026-12-30T06:53:45+00:00

**Verdict:** COMMENT

Run through the clarity and testability lenses.

### Previously Identified Issues

- 🟡 **Clarity**: "Ends any other way" tells the user not to merge in cases where that is wrong or contradictory — Resolved
- 🟡 **Testability**: No criterion covers long file lists or says how an incomplete list is recognised — Resolved
- 🔵 **Clarity, Testability**: The minor findings of pass 3 — Resolved

### New Issues Introduced

- 🔵 **Clarity**: Releasing a paused item; what "land first" means; the turn rule and its exemption; the new outcome has no name; the list of what the user hears; "the next watch" for two watches; "record key" not defined; owners of the follow-up edits
- 🔵 **Testability**: Skipping the staleness check; a required check with no CI run; the run state lagging behind a merge; added, deleted and renamed files; the repair brief's wording for an incomplete list; criteria that bundle several scenarios

### Assessment

No critical or major finding remains, so the item is ready for planning. The
minor findings were addressed after this pass, apart from splitting the bundled
criteria: their scenarios are listed one by one, and the plan can give each its
own test.
