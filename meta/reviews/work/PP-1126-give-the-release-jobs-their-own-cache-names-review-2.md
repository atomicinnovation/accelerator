---
type: "work-item-review"
id: "PP-1126-give-the-release-jobs-their-own-cache-names-review-2"
title: "Work Item Review: Install the release jobs' tools fresh, without a tools cache"
date: "2026-12-30T13:00:30+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
target: "work-item:PP-1126"
work_item_id: "PP-1126"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 2
review_pass: 2
tags: []
last_updated: "2026-12-30T13:02:29+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Install the release jobs' tools fresh, without a tools cache

**Verdict:** COMMENT

This reviews the item as reworked after the user's second decision of
2026-12-30. Review 1 covered the earlier version, which gave the release jobs a
tools cache name of their own. The new item is one small, coherent task that
says plainly what it does not protect. Its one major weakness: the recommended
answer to open question 1 would break its own criteria. The item is acceptable
but could be improved.

### Cross-Cutting Themes

- **Open question 1 against the fixed criteria** (flagged by: clarity,
  testability, completeness, scope) — a "yes" adds a `sha256` input that the
  diff criterion forbids, and no criterion covers the checksums.
- **The sibling spike** (flagged by: dependency, scope) — its outcome may change
  the README text and the cargo rows of the test.

### Findings

#### Critical

None.

#### Major

- 🟡 **Clarity, Testability**: The criteria cannot be met if open question 1 is
  answered yes
  **Location**: Acceptance Criteria
  Requirement 1 and the second criterion allow only the two `cache` edits.
  Option A adds a `sha256` input and changes `mise.toml` and `mise.lock`, with
  no criterion for either.

#### Minor

- 🔵 **Dependency**: The removal of mise's `ubi` source in 2027.1.0 is not
  captured as an ordering constraint
  **Location**: Dependencies
- 🔵 **Dependency**: The effect of the spike's outcome on this item's test and
  README text is not stated
  **Location**: Dependencies
- 🔵 **Scope**: Test rows d to g guard the cargo cache names, a separable concern
  **Location**: Requirements
- 🔵 **Scope**: The recommended answer to open question 1 would widen a ready
  item
  **Location**: Open Questions
- 🔵 **Clarity**: Out of scope ties `cosign` to a question that does not cover it
  **Location**: Requirements
- 🔵 **Clarity**: "That run" could mean the failed run or the new one
  **Location**: Technical Notes
- 🔵 **Clarity**: A fresh install is called a barrier, then shown not to be a
  complete one
  **Location**: Context
- 🔵 **Clarity**: "Jobs that run outside packages" literally includes the release
  jobs
  **Location**: Context
- 🔵 **Clarity**: No actor is named for the checks after the merge
  **Location**: Acceptance Criteria
- 🔵 **Testability**: The number of breakage cases for rows e, f and g can be
  read two ways
  **Location**: Acceptance Criteria
- 🔵 **Testability**: The allowed action list does not say whether the owner is
  part of the match
  **Location**: Requirements
- 🔵 **Testability**: Runs whose install fails drop out of the live evidence
  **Location**: Acceptance Criteria

#### Suggestions

- 🔵 **Completeness**: No place is given for the recorded run results
- 🔵 **Dependency**: PP-1015 is named but not linked
- 🔵 **Scope**: The size note understates the test
- 🔵 **Clarity**: Some terms rely on context the item does not give
- 🔵 **Clarity**: The timing of the `cosign` change is ambiguous
- 🔵 **Testability**: Row b does not say whether a quoted `'false'` passes
- 🔵 **Testability**: The later check of the `release` log has no expected result

### Strengths

- ✅ The limits are stated plainly, including that a changed cargo entry could
  still change the fresh tools.
- ✅ The breakage table can be turned into a test directly.
- ✅ The proof after the merge rests on facts in ordinary logs, and nobody may
  start a run for it.
- ✅ The boundary with the spike is explicit, and neither blocks the other.
- ✅ The added time and the failure behaviour are measured or read, not assumed.

### Recommended Changes

1. **Say exactly what changes if open question 1 is answered with option A**
   (addresses: the major finding, and the scope finding on widening)
2. **List the test cases row by row, and match actions by owner and name**
   (addresses: the testability findings on rows b, c, e, f and g)
3. **Add the two missing dependencies** (addresses: the dependency findings)
4. **Name who reads the logs, where results go, and record failed installs**
   (addresses: the findings on live evidence)
5. **Reword the five unclear passages** (addresses: the clarity findings)

## Per-Lens Results

### Clarity

**Summary**: Terms are defined and the test rules are specific. The main
weakness is open question 1, whose recommended answer contradicts unconditional
statements elsewhere.

**Findings**: one major (high confidence), five minor, two suggestions, as
above.

### Completeness

**Summary**: Every section is present and substantive. The gaps are small: what
changes on a "yes", and where the evidence is recorded.

**Findings**: one minor (high confidence), merged into the major above; one
suggestion.

### Dependency

**Summary**: Nothing uncaptured would stop the work from starting. The gaps are
a mise version deadline, the effect of the spike, and one missing link.

**Findings**: two minor (medium confidence), one suggestion.

### Scope

**Summary**: A well-bounded task with one purpose. Part of the test guards the
cargo names, and an open question could widen the item after work starts.

**Findings**: two minor, one suggestion.

### Testability

**Summary**: Nearly every criterion names an artefact, an action and a definite
result. The criteria fit only a "no" to open question 1.

**Findings**: one major (high confidence), three minor, two suggestions.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-30

**Verdict:** COMMENT

All five lenses read the edited item afresh. Testability read it once more after
the last edits.

### Previously Identified Issues

- 🟡 **Clarity, Testability**: The criteria cannot be met if open question 1 is
  answered yes — Resolved. The question lists each change that option A makes.
- 🔵 **Dependency**: The removal of the `ubi` source — Resolved. It has no owning
  item yet, and the item says so.
- 🔵 **Dependency**: The effect of the spike's outcome — Resolved
- 🔵 **Scope**: Test rows d to g guard the cargo names — Kept, with the reason
  given in the Summary, requirement 3 and the scope section
- 🔵 **Scope**: Option A would widen a ready item — Still present by choice. It is
  the user's decision, and the item can start without it.
- 🔵 **Clarity**: The five unclear passages — Resolved
- 🔵 **Testability**: The case list, the action owners and failed installs —
  Resolved
- 🔵 The suggestions on the results' place, PP-1015, the size note, a quoted
  `'false'` and the `release` log — Resolved

### New Issues Introduced

- 🔵 **Clarity**: "Answers yes" did not match options A, B and C — fixed
- 🔵 **Testability**: Row g had no defined failure message — fixed
- 🔵 **Testability**: Option A's new test row did not compare the two values —
  fixed
- 🔵 **Testability**: Option A's checksum criterion did not name the platform —
  fixed
- 🔵 **Testability**: The README facts are in prose, not in a list — left as it is

### Assessment

No critical or major finding is left. The item can start as written. The user's
answer to open question 1 is best had first, because option A adds work.
