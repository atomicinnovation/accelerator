---
type: "work-item-review"
id: "PP-1109-apply-the-first-round-of-user-feedback-to-the-orchestration-review-2"
title: "Work Item Review: Apply the First Round of User Feedback to the Orchestration Skills"
date: "2026-12-29T22:15:37+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
target: "work-item:PP-1109"
work_item_id: "PP-1109"
relates_to: ["work-item-review:draft-8nw3ds-apply-the-first-round-of-user-feedback-to-the-orchestration-review-1"]
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 2
review_pass: 2
tags: []
last_updated: "2026-12-29T22:21:13+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Apply the First Round of User Feedback to the Orchestration Skills

**Verdict:** REVISE

This second review, after the owner's clarification of the decision target
summary, found the item precise and close to ready: it maps each requirement
to a criterion, defines its status vocabulary and the feedback's "session",
and the sharpened decision framing now spells out what a target summary must
hold for the user to switch back to a task. Four major findings, two on
testability and two on clarity, concern the draft-ID rule's naming and the
contradiction sweep's reach.

### Cross-Cutting Themes

- **Related items listed inconsistently** (flagged by: completeness,
  dependency) — PP-1098 was missing from `relates_to` and PP-1093 from the
  References.
- **The draft-ID rule's naming is under-specified** (flagged by: clarity,
  testability) — the record key's form, the split-off case and the use of
  `work_item` in titles and documents were not all stated or checked.

### Findings

#### Major

- 🟡 **Testability**: No criterion verifies the `work_item` attribute in the
  progress report, PR titles or meta documents
  **Location**: Acceptance Criteria
  The criteria checked only briefs and the branch name.
- 🟡 **Testability**: The contradiction sweep's search terms do not reach
  clauses (b) and (d)
  **Location**: Acceptance Criteria
  No "sync" or "tracker" terms, and few verbs for changing an item.
- 🟡 **Clarity**: Branch, workspace and commit rules for `W1.1` only cover
  items the run creates
  **Location**: Requirements: Tracker key before anything is named after the
  item
  Split-off and already-in-scope drafts had no stated workspace or branch.
- 🟡 **Clarity**: Form of the record key is unstated
  **Location**: Requirements: Tracker key before anything is named after the
  item
  A coordinator could pick the draft ID as the key.

#### Minor

- 🔵 **Completeness / Dependency**: Related items listed inconsistently
  **Location**: Frontmatter: relates_to
- 🔵 **Completeness**: The original feedback is not referenced as a source
  **Location**: References
- 🔵 **Completeness**: Glossary criterion omits `work_item` and `deferred`
  **Location**: Acceptance Criteria
- 🔵 **Testability**: Running tests cannot show that two scripts share one
  predicate
  **Location**: Acceptance Criteria
- 🔵 **Testability**: No check that preparation steps come from the explicit
  set
  **Location**: Acceptance Criteria
- 🔵 **Testability**: The worked example's reader test names no reader
  **Location**: Acceptance Criteria
- 🔵 **Clarity**: Context describes `W14`'s `done` as a work-item change
  **Location**: Context
- 🔵 **Clarity**: Where `W1.1` sits in a split-off item's plan is ambiguous
  **Location**: Requirements
- 🔵 **Clarity**: "Released regardless of dependencies" appears only in a
  criterion
  **Location**: Acceptance Criteria
- 🔵 **Clarity**: Conditions for a draft ID to exist are stated
  inconsistently
  **Location**: Requirements
- 🔵 **Scope**: Decision framing could ship on its own
  **Location**: Requirements
- 🔵 **Scope**: The draft-ID rule carries a run-state identity redesign
  **Location**: Requirements
- 🔵 **Dependency**: No consumer named for run state written with
  `created_as`
  **Location**: Requirements

#### Suggestions

- 🔵 **Scope / Clarity**: "Reconcile PP-1098 wording" is open-ended
  **Location**: Dependencies
- 🔵 **Dependency**: Order between the four rules is only partly stated
  **Location**: Drafting Notes
- 🔵 **Dependency**: PP-1092 may edit the same involvement text
  **Location**: Dependencies
- 🔵 **Testability**: The "whatever its status field says" condition is not
  checked
  **Location**: Requirements
- 🔵 **Clarity**: "Finished" is used for both items and the run
  **Location**: Requirements
- 🔵 **Clarity**: Ambiguous pronouns in "Coordinates with"
  **Location**: Dependencies

### Strengths

- ✅ Every requirement group has a matching Given/When/Then criterion naming
  the documents, sections or script tests to inspect.
- ✅ Work-item status and run item status are separated explicitly, and the
  feedback's "session" is pinned to the run.
- ✅ The decision framing names five elements and the target summary's four
  parts, rules out a bare key or number, and makes the test checkable by
  reading through a worked example.
- ✅ Out of scope and the Drafting Notes defend the one-story choice and the
  design alternatives rejected.

### Recommended Changes

1. **Check `work_item` everywhere it names the item** (addresses: no
   criterion verifies the `work_item` attribute)
2. **Widen the contradiction sweep** (addresses: search terms do not reach
   (b) and (d))
3. **State the record key's form and the split-off and in-scope cases**
   (addresses: both clarity majors)
4. **Align the related-items lists and the glossary criterion** (addresses:
   the completeness and dependency minors)

## Per-Lens Results

### Clarity

**Summary**: Precisely written, with terms defined in place; the remaining
ambiguities are in the draft-ID rule.

**Findings**: the two majors above; minors on `W14`, split-off plan order,
preparation steps, draft-ID conditions; suggestions on "finished", pronouns
and "Item status".

### Completeness

**Summary**: Very complete; gaps are small cross-reference and glossary
criterion omissions.

**Findings**: three minors above.

### Dependency

**Summary**: Dependencies well mapped; small gaps in related-item records,
old run state as a consumer, rule ordering and PP-1090/PP-1092 overlap.

**Findings**: two minors and two suggestions above.

### Scope

**Summary**: A large but coherent story at the upper end of one unit; the
decision-framing rule is independent of the rest.

**Findings**: two minors and one suggestion above.

### Testability

**Summary**: Unusually verification-ready; gaps are the `work_item` display
and naming checks and the sweep's reach.

**Findings**: two majors, three minors and one suggestion above.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-29

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Testability**: `work_item` in the progress report, PR titles and meta
  documents — Resolved
- 🟡 **Testability**: Contradiction sweep's reach — Resolved (terms widened,
  and every instruction mentioning a work item is read)
- 🟡 **Clarity**: `W1.1` rules for split-off and in-scope drafts — Resolved
- 🟡 **Clarity**: Record key's form — Resolved (never a draft ID; tracker key
  or a run-local key)
- 🔵 **Completeness / Dependency**: Related items — Resolved
- 🔵 **Completeness**: Glossary criterion — Resolved
- 🔵 **Testability**: Shared predicate — Resolved (behavioural and source
  checks split)
- 🔵 **Testability**: Worked example reader — Resolved (a fresh subagent)
- 🔵 **Clarity**: `W14` in Context — Resolved
- 🔵 **Clarity**: Draft-ID conditions — Resolved
- 🔵 **Scope / Clarity**: PP-1098 wording — Resolved

### New Issues Introduced

- 🔵 **Clarity**: "Key" used for the tracker key, the record key and the
  target summary's identifier — addressed after the pass: the target summary
  names the `work_item` attribute, never the record key.
- 🔵 **Testability**: The fresh-subagent check has no reference answers; the
  sweep amounts to a full read; `W1.1` ordering and the split-off file's
  branch have no script or reading check of their own — minors.
- 🔵 **Clarity**: "Both are changed test-first" has no clear referent;
  `blocked`, `ready` and `done` also name step results — minors.

### Assessment

No critical or major findings remain in the re-run lenses (clarity and
testability; completeness, dependency and scope had only minor findings).
The item is acceptable as is; the minors can be taken up at planning.
