---
type: "work-item-review"
id: "PP-1115-tick-and-move-acceptance-criteria-and-lift-the-stress-test-review-2"
title: "Work Item Review: Tick and Move Checklist Items, and Lift the Stress-Test Edit Limits"
date: "2026-12-30T15:23:27+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
target: "work-item:PP-1115"
relates_to: ["work-item-review:draft-0ct2xa-tick-and-move-acceptance-criteria-and-lift-the-stress-test-review-1"]
work_item_id: "PP-1115"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 2
review_pass: 2
tags: []
last_updated: "2026-12-30T15:25:09+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Tick and Move Checklist Items, and Lift the Stress-Test Edit Limits

**Verdict:** REVISE

This review follows the owner's change of design: checklists are found by
section, not in one Acceptance Criteria section. The new design is coherent and
its terms are defined before they are used. Six major findings need a change
first: "all" has two readings, some naming rules and the "all below a heading"
rule have no criterion, and the statements about PP-1109 and about the item's
own plan are out of date.

Two reviewers covered the five lenses, one for clarity and testability and one
for the other three. The first review (COMMENT after four passes) was of the
first design; its findings on the stress-test half still count as settled.

### Cross-Cutting Themes

- **"All" of a heading with subheadings** (flagged by: clarity, testability,
  completeness) — two rules for one request, and no criterion for either.
- **A follow-up without the target section** (flagged by: dependency,
  testability, completeness) — likely with a project's own template, but neither
  checked for the skill nor handed to PP-1109.

### Findings

#### Major

- 🟡 **Clarity**: "All" has two scopes for the same named heading
  **Location**: Requirements: `/update-work-item`
  Naming a section and naming a heading are the same act, but one gives its own
  items only and the other those of its subheadings too.
- 🟡 **Testability**: Core reference rules have no criterion
  **Location**: Acceptance Criteria 2 to 4
  Nothing checks that a heading without boxes forces the longer form, that a
  longer reference is accepted, that an unnamed heading is left out, or that a
  reference that is the end of another cannot be changed.
- 🟡 **Testability**: No criterion checks "all" for a heading with subheadings
  **Location**: Acceptance Criteria 15 to 18
- 🟡 **Completeness**: The item does not say that its plan and research describe
  the replaced design
  **Location**: References
- 🟡 **Dependency**: The statement about PP-1109 is stale, and the correction it
  still needs is not the one named
  **Location**: Dependencies
  PP-1109 names PP-1115 as its blocker already. Its W11 rule on `done` has
  nothing to check under another template.
- 🟡 **Dependency**: The need for a target section is not handed to PP-1109
  **Location**: Dependencies
  Its W2 step moves an item to a follow-up it has just split off.

#### Minor

- 🔵 **Clarity**: Unclear whether a section with only nested boxes is a checklist
  **Location**: Requirements: terms
- 🔵 **Clarity**: "Has the source section's reference" is unclear across two files
  **Location**: Requirements: `/update-work-item`
- 🔵 **Clarity**: A heading "Null" has the same reference as a section without a
  name
  **Location**: Requirements: How a section is named
- 🔵 **Clarity**: "Matches one item in all of them" can be read two ways
  **Location**: Requirements: `/update-work-item`
- 🔵 **Clarity**: Adding a missing section is both in and out of scope
  **Location**: Requirements: Out of scope
- 🔵 **Testability**: The skill's fallback for a missing target section is not
  evaluated
  **Location**: Acceptance Criteria 17
- 🔵 **Testability**: "Each remaining refusal" leaves some refusals out
  **Location**: Acceptance Criteria 13
- 🔵 **Testability**: A move that cannot be undone has no check
  **Location**: Acceptance Criteria 12
- 🔵 **Testability**: Criterion 14 does not fit its stated means of proof
  **Location**: Acceptance Criteria 14
- 🔵 **Completeness**: Two new skill behaviours have no criterion
  **Location**: Acceptance Criteria
  "All" below a heading, and the question when the follow-up lacks the section.
- 🔵 **Dependency**: Follow-ups for the other skills have no item, owner or time
  of creation
  **Location**: Dependencies

#### Suggestions

- 🔵 **Scope**: The stress-test half need not wait for the redesigned command, but
  no order is stated
  **Location**: Technical Notes

### Strengths

- ✅ The naming rules come with worked examples, and every heading counts towards
  uniqueness, so one rule serves listing, ticking and moving.
- ✅ Outcomes are stated byte for byte, and refusals are checked for both files.
- ✅ The general design is bounded: the reader is placed for reuse, but no command
  for other documents is built.
- ✅ The changes that other skills need are named and kept out.

### Recommended Changes

1. **Give "all" one rule** (addresses: "All" has two scopes; No criterion checks
   "all") — a named heading always includes what is below it, with an eval.
2. **Cover the naming rules in criteria 2 and 4** (addresses: Core reference
   rules have no criterion).
3. **Correct the PP-1109 entry** (addresses: both dependency findings) — W11's
   rule and W2's target section.
4. **Point to the plan, the research and the review of #391** (addresses: The
   item does not say).
5. **Settle the edges** (addresses: the minor findings).

## Per-Lens Results

### Clarity

**Summary**: The redesign is coherent and the command, skill and criteria
describe the same behaviour. The ambiguity left is at a few edges.

**Findings**: 1 major, 5 minor, as above. All with high or medium confidence.

### Testability

**Summary**: Most criteria are concrete with byte-level outcomes, and each group
names its means of proof. The gaps are in the redesigned half.

**Findings**: 2 major, 4 minor, as above.

### Completeness

**Summary**: All sections of a story are present. The gaps are a missing pointer
to the plan and two skill behaviours without a criterion.

**Findings**: 1 major, 1 minor, as above.

### Dependency

**Summary**: The blocked phase of PP-1109, the release PP-1103 needs and the file
shared with PP-1088 are named. The statement about PP-1109 is out of date.

**Findings**: 2 major, 1 minor, as above.

### Scope

**Summary**: One theme with firm boundaries. The two halves are independent, and
keeping them in one item is the owner's decision.

**Findings**: 1 suggestion, as above.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-30T15:25:09+00:00

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Clarity**: "All" has two scopes for the same named heading — Resolved
- 🟡 **Testability**: Core reference rules have no criterion — Resolved
- 🟡 **Testability**: No criterion checks "all" for a heading with subheadings —
  Resolved
- 🟡 **Completeness**: The item does not say that its plan and research describe
  the replaced design — Resolved
- 🟡 **Dependency**: The statement about PP-1109 is stale — Resolved
- 🟡 **Dependency**: The need for a target section is not handed to PP-1109 —
  Resolved
- 🔵 **Clarity**: A heading "Null" has the same reference as a section without a
  name — Partially resolved, see below
- 🔵 The other ten minor findings and the suggestion — Resolved

### New Issues Introduced

- 🔵 **Clarity**: "All" is undefined when it reaches a section that cannot be
  changed
- 🔵 **Clarity**: A request cannot clearly tell the text "null" from JSON null
- 🔵 **Clarity**: Whether `[X]` and a box in a quotation count as check boxes is
  not stated
- 🔵 **Testability**: No criterion checks the rules for boxes in nested lists

### Assessment

No major finding is left, and the item is ready for its plan. The four new
findings were settled in the item after this pass: the skill names such a section
and asks, only JSON `null` is refused, `[X]` is ticked and stays as it is, a
quotation holds no checklist item, and criteria 1 and 2 cover nested boxes and a
heading `Null`. The edits were not reviewed again.
