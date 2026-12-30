---
type: "work-item-review"
id: "PP-1100-group-runner-speed-calibration-on-a-compile-heavy-figure-review-1"
title: "Work Item Review: Group runner speed calibration on a compile-heavy figure"
date: "2026-12-30T06:29:33+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
parent: "work-item:PP-1014"
target: "work-item:PP-1100"
relates_to: ["work-item-review:draft-pve89h-group-runner-speed-calibration-on-a-compile-heavy-figure-review-1"]
work_item_id: "PP-1100"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 1
tags: []
last_updated: "2026-12-30T06:29:33+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Group runner speed calibration on a compile-heavy figure

**Verdict:** COMMENT

The item was reviewed after the user's decision of 2026-12-30 reshaped it.
It is one small, coherent unit that can start now, and its criteria are
nearly all decisive. Every finding is minor or a suggestion. Most concern
the ledger record, where the item did not say how a grouping search fills
in a template written for probe measures.

An earlier review, made while the item was a draft and before that
decision, ended at COMMENT after four passes. Its findings on the figure's
bar and on the calibration experiment no longer apply.

### Cross-Cutting Themes

- **The ledger record is under-specified** (flagged by: clarity,
  completeness, dependency, testability): the template's guard band parts,
  the reproduction, the jobs left out and the log expiry.
- **The handover to PP-1076** (flagged by: scope, dependency): PP-1076
  carries it only in its Dependencies, and the effect of merge order was
  not stated.

### Findings

#### Minor

- 🔵 **Scope**: The search handed to PP-1076 is not in PP-1076's requirements
  **Location**: Dependencies
- 🔵 **Clarity**: "The calibration item of the design note" matches two items
  **Location**: Requirements
- 🔵 **Clarity**: "Fills in every field of its template" is unclear for a
  grouping search
  **Location**: Acceptance Criteria
- 🔵 **Clarity**: "The caller" is not identified where it is first used
  **Location**: Requirements
- 🔵 **Completeness**: No source given for the ledger entry's reproduction
  field
  **Location**: Requirements
- 🔵 **Dependency**: The effect of PP-1076 landing first is not stated
  **Location**: Dependencies
- 🔵 **Dependency**: PP-1068's exposure to the recalibration gap is not named
  **Location**: Dependencies
- 🔵 **Testability**: Unchanged goldens may not prove which task the command
  passes
  **Location**: Acceptance Criteria
- 🔵 **Testability**: Nothing checks that the fixture is a faithful copy of
  today's entry
  **Location**: Acceptance Criteria
- 🔵 **Testability**: The ledger criterion does not say what a sufficient
  reproduction or job selection is
  **Location**: Acceptance Criteria

#### Suggestions

- 🔵 **Clarity**: "The existing warm jobs" are not the 37 jobs counted above
  **Location**: Context
- 🔵 **Clarity**: "Class gap" is used without a definition
  **Location**: Acceptance Criteria
- 🔵 **Completeness**: Template fields that do not fit this search are not
  addressed
  **Location**: Acceptance Criteria
- 🔵 **Dependency**: The GitHub Actions log retention limit is missing
  **Location**: Dependencies

### Strengths

- ✅ Each criterion traces to a requirement or to the decision to leave the
  committed classes alone.
- ✅ The grouping criterion needs two figures that order the repetitions
  differently, so it cannot pass while the code still groups on
  release-guard.
- ✅ The placement criterion gives exact figures for fast, slow and neither.
- ✅ The dated decisions and Drafting Notes explain what ended, and why the
  title still names the original goal.
- ✅ The handover to PP-1076 is recorded in both items, and the overlap with
  PP-1065 has a rebase rule.

### Outcome of the findings

These changes were made to the work item after the review. No second pass
was run, as the verdict was already COMMENT.

- **Fixed**: the design note's bullet is named by its opening words; the
  requirement says which code passes the task; "class gap" is defined; the
  2,000 draws name their 39 jobs; the ledger criterion is split, and says
  how the placing figure, guard band, left-out jobs and reproduction are
  recorded; the fixture is pinned by sha256; Dependencies covers PP-1076
  landing first, PP-1068 and the log expiry.
- **Answered in the criterion**: the goldens do prove which task the command
  passes. They are compared with the output of `calibrate_speed` itself,
  and their jobs report only release-guard's figure, so another task would
  make every repetition unusable.
- **Left for the user**: whether PP-1076's requirements should name the
  figure search. This change may only add a line and a link to PP-1076.

## Per-Lens Results

### Clarity

**Summary**: Clear and consistent for its size. The remaining ambiguities
concern the ledger edits and a few loosely identified terms; none blocks
implementation.

**Findings**: three minor (high, medium and medium confidence) and two
suggestions (high and medium), listed above.

### Completeness

**Summary**: Structurally complete for a small task. The one gap likely to
cost time was the ledger entry's reproduction field, for which neither the
item nor its research named a script.

**Findings**: one minor (high confidence) and one suggestion (medium).

### Dependency

**Summary**: No uncaptured blocker. The couplings to PP-1076 and PP-1065
are stated; the gaps were the merge order with PP-1076, PP-1068's exposure
and the log retention limit.

**Findings**: two minor and one suggestion, all medium confidence.

### Scope

**Summary**: One coherent, small unit. Size S and kind `task` both fit. The
one boundary weakness is that PP-1076 could meet all its criteria without
searching for a figure, leaving `ubuntu` with no way to recalibrate and no
open item that owns the problem.

**Findings**: one minor (high confidence).

### Testability

**Summary**: Highly testable. Three criteria could be ticked without fully
proving their requirement: the command's own task, the fixture's fidelity,
and the ledger's reproduction.

**Findings**: three minor, all medium confidence.

---
*Review generated by /accelerator:review-work-item*
