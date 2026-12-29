---
type: "work-item-review"
id: "PP-1095-account-for-the-baseline-references-ordinary-commits-review-1"
title: "Work Item Review: Account for the baseline references ordinary commits removed or renamed"
date: "2026-12-29T14:27:26+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
parent: "work-item:PP-1014"
target: "work-item:PP-1095"
work_item_id: "PP-1095"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 2
tags: []
last_updated: "2026-12-29T14:30:36+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Account for the baseline references ordinary commits removed or renamed

**Verdict:** REVISE

The item is precise about its evidence: run ids, per-lane counts, the
CI-change rule. Its downstream blocker is captured both ways. But the
stress test's trace, recorded only in Assumptions, contradicts the title,
Summary, Context and Requirement 1. Most of the 312 were dropped by
CI-change commits, and one was never dropped at all. As a result the
Requirements, Acceptance Criteria, Open Questions and Dependencies describe
different work from the work the Assumptions commit to.

### Cross-Cutting Themes

- **Framing contradicts the trace** (flagged by: clarity, completeness,
  scope). The title and Summary say "ordinary commits", and the Context
  says this is not yet known. The Assumptions say nearly all of the 312
  are CI changes.
- **Committed work without requirements or criteria** (flagged by:
  completeness, testability, scope). Nothing requires or verifies the
  retrospective gate change entries, the inventory correction, or the
  record-handling rules.
- **Stale Open Questions and unblocked dependencies** (flagged by: clarity,
  completeness, dependency). The answered question is still open, the
  pending user decisions are missing from it, and Blocked by says none.

### Findings

#### Major

- 🟡 **Clarity / Completeness / Scope**: Title and Summary describe
  ordinary removals, but the traced work is mostly retrospective gate
  change entries.
  **Location**: Summary
  The three sections state three different premises about the same 312
  references.
- 🟡 **Completeness**: Work committed to in Assumptions has no matching
  Requirements.
  **Location**: Requirements
  This covers the gate change entries, the inventory correction, the
  ledger section and the merge rules.
- 🟡 **Clarity / Completeness**: Open Questions is stale. It lists an
  answered question and leaves out the pending ones.
  **Location**: Open Questions
- 🟡 **Clarity / Testability**: Requirement 1 and AC5 require a removing
  commit for a reference that was never removed.
  **Location**: Requirements, Acceptance Criteria
- 🟡 **Testability**: `holds` can be reached by wrong accounting, because
  no criterion checks the retrospective entries.
  **Location**: Acceptance Criteria
- 🟡 **Testability**: The record-handling behaviours the Assumptions commit
  to have no criteria.
  **Location**: Assumptions
- 🟡 **Dependency**: The user's decisions and the gate change approvals
  block the work, but Blocked by says none.
  **Location**: Dependencies
- 🟡 **Dependency**: Changing the inventory couples the item to PP-1027,
  PP-1051 and the saved baseline copies.
  **Location**: Assumptions
- 🟡 **Scope**: The item bundles tooling, ledger content, an inventory fix
  and documentation.
  **Location**: Assumptions

#### Minor

- 🔵 **Completeness / Testability**: No criterion covers the inventory
  correction or the generator fix.
- 🔵 **Scope**: The persisted record may be disproportionate to the single
  reference it carries.
- 🔵 **Scope / Testability**: Both the record and the move alternatives
  remain in scope, and AC4 cannot fail.
- 🔵 **Testability**: AC1's precondition leaves out the ledger state and
  the expiry of the run artefacts.
- 🔵 **Testability**: The documentation criterion does not say what the
  documentation must contain.
- 🔵 **Dependency**: Other consumers of the coverage check are not listed.
- 🔵 **Dependency**: The work items behind the CI-change commits are not
  named.
- 🔵 **Dependency**: The contract shared with PP-1049's tool and PP-1015's
  ledger is not recorded.
- 🔵 **Clarity**: The Summary's sentence is hard to parse. "The run names
  none of" has no clear referent. It is unclear whether `fbbaf691` is
  ordinary, or whether the trace is complete. "At which" in Requirement 3
  names a commit, not runs. "Recorded ordinary … whose commit is a CI
  change" contradicts itself.

#### Suggestions

- 🔵 **Completeness**: `last_updated` predates the revision.
- 🔵 **Clarity**: "Option A" and "a split" are not defined.
- 🔵 **Dependency**: The acceptance run's prerequisites (run copies, the PR
  head ref) are not named.

### Strengths

- ✅ The evidence is concrete and reproducible: run ids, the tool's exact
  output line, and per-lane and per-file counts that add up.
- ✅ Requirement 3 and its criterion keep PP-1049's guarantee inside the
  item.
- ✅ AC1 to AC3 pin exact inputs and the guard behaviours that must not
  regress.
- ✅ The frontmatter and Dependencies agree on blocking PP-1022.

### Recommended Changes

1. **Restate the Summary and Context from the trace.** Cover the three
   kinds of reference and the commits found (addresses the framing
   findings).
2. **Add Requirements 5 to 7 and matching criteria.** Cover the
   retrospective gate change entries, the inventory correction, the ledger
   record and its rules. Replace AC5 with a 311-reference criterion that
   accounts for each reference exactly once (addresses the committed-work
   and testability findings).
3. **Rewrite Open Questions and Dependencies.** Add the pending Q1 and Q2,
   mark the record-or-move question resolved, list the blocking approvals,
   the couplings and the consumers (addresses the dependency and
   Open Questions findings).
4. **Keep the inventory fix and the persisted record in scope, with
   reasons.** AC1 needs the fix, and Requirement 2 needs the record.
   Keep Requirement 3 and AC4 as the user worded them in PR #362 (answers
   the scope findings).

## Per-Lens Results

### Clarity

**Summary**: The evidence is exact, but the framing no longer matches the
Assumptions. The Open Question is both open and answered. Several
referents are loose.

**Findings**: 3 major (framing; Open Question; a removing commit for an
unremoved reference), 5 minor, 1 suggestion. See above.

### Completeness

**Summary**: All the sections are present. The trace's findings sit only
in Assumptions, and the main sections were not updated.

**Findings**: 3 major (framing; Requirements gap; stale Open Questions), 1
minor, 1 suggestion.

### Dependency

**Summary**: The downstream blocker is captured. The user decisions and
gate change approvals are blockers, the inventory correction is a
coupling, and the other consumers are missing.

**Findings**: 2 major, 3 minor, 1 suggestion.

### Scope

**Summary**: The item has one clear purpose, but the traced work changes
what that purpose involves. It bundles an inventory fix and keeps two
approaches in scope.

**Findings**: 2 major, 2 minor.

### Testability

**Summary**: The criteria verify the end state, not the correctness of the
accounting. The record-handling rules and the inventory fix have no
criteria.

**Findings**: 3 major, 4 minor.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-29T14:30:36+00:00

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Clarity / Completeness / Scope**: framing contradicts the trace.
  Partially resolved: the Summary and Context follow the trace, and the
  title keeps the original premise, which the Summary notes.
- 🟡 **Completeness**: Requirements gap. Resolved (Requirements 5 to 7).
- 🟡 **Clarity / Completeness**: stale Open Questions. Resolved.
- 🟡 **Clarity / Testability**: a removing commit was required for an
  unremoved reference. Resolved.
- 🟡 **Testability**: holds could be reached by wrong accounting.
  Resolved (AC5, AC6).
- 🟡 **Testability**: record-handling criteria. Resolved after pass-2
  edits (AC8 now covers every admission rule).
- 🟡 **Dependency**: blockers. Resolved.
- 🟡 **Dependency**: inventory couplings. Resolved.
- 🟡 **Scope**: bundling. Resolved: the fix is kept with a reason, and
  the threads may land separately.
- 🔵 All the minor findings and suggestions are resolved, except the
  frontmatter linkage, which is left for `/update-work-item`.

### New Issues Introduced

Pass 2 raised minor findings only, and the pass-2 edits addressed them:

- the "one entry" overstatement;
- Q2's "split out" wording;
- Requirement 1's "Alternatively";
- the rename and replace terms;
- AC6's procedure, now collected ids at the first parent against the
  commit;
- the admission-rule criteria.

The two left open are minor:

- 🔵 **Testability**: Requirement 6's regeneration condition has no
  criterion of its own. It is left to the plan, since the cause of the
  misreading is not yet known.
- 🔵 **Dependency**: the frontmatter `blocks` and `relates_to` lag behind
  the body.

### Assessment

The item is ready for planning. Implementing the retrospective gate change
entries waits on the user's answers to Q1 and Q2, and on their approval.
