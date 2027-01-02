---
type: "plan-review"
id: "2026-12-30-PP-1115-tick-and-move-acceptance-criteria-and-lift-stress-test-edit-limits-review-2"
title: "Plan Review: Tick and Move Checklist Items, and Lift the Stress-Test Edit Limits Implementation Plan"
date: "2026-12-30T15:30:05+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-30-PP-1115-tick-and-move-acceptance-criteria-and-lift-stress-test-edit-limits"
relates_to: ["plan-review:2026-12-30-PP-1115-tick-and-move-acceptance-criteria-and-lift-stress-test-edit-limits-review-1"]
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "correctness", "documentation", "safety", "test-coverage", "usability"]
review_number: 2
review_pass: 2
tags: ["work-cli", "work-items"]
last_updated: "2026-12-30T15:32:46+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Tick and Move Checklist Items, and Lift the Stress-Test Edit Limits Implementation Plan

**Verdict:** REVISE

This review covers the change of design: checklists by section, phases 2a and 2b,
and the changed parts of phases 3 and 4. Phases 1 and 2 are built and were
reviewed in #391. The homes of the new code are right, and the read-back over the
whole document is a strong guard. Five major findings need a change first. The
parts of phase 2b do not build in the order given, an unnamed heading would make
its parent unusable, and one safety test has no new home.

Two reviewers covered the seven lenses. Security, performance, database,
compatibility and portability were left out: nothing here touches them, and no
released format changes.

### Cross-Cutting Themes

- **The order of phase 2b** (flagged by: correctness, code quality) — parts 2 to
  4 change types that the command uses in their old form until part 5.
- **`E_FOLLOW_UP_CHANGED` in the skill** (flagged by: safety, usability) — the
  one refusal after a write that the skill's exceptions leave out.

### Findings

#### Major

- 🟡 **Correctness, Code Quality**: Parts 2 to 4 of phase 2b cannot be green before
  part 5
  **Location**: Phase 2b, parts 2 to 5
- 🟡 **Correctness**: An unnamed heading makes its parent section ambiguous
  **Location**: Phase 2a, part 1
  The path leaves out headings without a name, so `### ???` under `## Release`
  ends in `release` as well.
- 🟡 **Safety, Usability**: `E_FOLLOW_UP_CHANGED` is missing from the skill's
  exceptions
  **Location**: Phase 3, part 1
- 🟡 **Usability**: A boxless section named by its heading has no route to a
  reference
  **Location**: Phase 3, part 1
  The listing leaves such sections out, so the skill would ask needlessly or work
  out the name itself.
- 🟡 **Test Coverage**: The byte-for-byte tick and untick test on real Markdown has
  no new home
  **Location**: Phase 2a, part 2; Phase 2b, parts 3 and 5

#### Minor

- 🔵 **Correctness**: Comparing `holds_a_box` in the read-back would refuse valid
  moves
  **Location**: Phase 2b, part 2
- 🔵 **Safety**: A retry to another section leaves the interrupted copy unnoticed
  **Location**: Decisions; Phase 2b, part 3
- 🔵 **Test Coverage**: No test for two moved items with one text from different
  sections
  **Location**: Phase 2b, part 3
- 🔵 **Architecture**: The port's `None` has no assigned outcome in the new rules
  **Location**: Phase 2a, part 1
- 🔵 **Architecture**: `corpus` gets two vocabularies for a list item and its box
  **Location**: Phase 2a, part 1
- 🔵 **Code Quality**: The `corpus` API block cannot serve its first callers
  **Location**: Phase 2a, part 1
- 🔵 **Usability**: The listing prints references that every request will refuse
  **Location**: The command's interface
- 🔵 **Usability**: The misplaced message does not cover a changed heading
  **Location**: Phase 2b, parts 2 and 4
- 🔵 **Documentation**: Unmarked passages still state the first design
  **Location**: Current State Analysis; Decisions (Q6)
- 🔵 **Documentation**: The output shape with `--section` is ambiguous
  **Location**: The command's interface
- 🔵 **Documentation**: Changed decisions are only re-pointed, not superseded
  **Location**: Phase 2b, part 5
- 🔵 **Documentation**: If phase 4 lands first, its text points to an ability that
  is not there
  **Location**: Phase 4, introduction

### Strengths

- ✅ `corpus` is a platform context, so a later command for plans can use the
  reader without a new edge. Every planned edge passes the crate rules.
- ✅ Which section grows at a boundary is decided by its index, not its offset.
- ✅ The read-back catches a heading that a removal forms or an insertion swallows.
- ✅ The two-file write, its undo and its fault tests stay as they are.
- ✅ A listed item can be copied into a request unchanged, and no text of an item
  reaches a shell.

### Recommended Changes

1. **Grow the new rules beside the old ones and switch the command in one commit**
   (addresses: Parts 2 to 4 cannot be green).
2. **An unnamed section never fits a reference** (addresses: An unnamed heading).
3. **A section that nothing names alone is listed with `null`** (addresses: The
   listing prints references that every request will refuse).
4. **Complete the skill's exceptions and its way to a boxless section**
   (addresses: both major findings on phase 3).
5. **Account for every old test before the old files go** (addresses: The
   byte-for-byte test).

## Per-Lens Results

### Correctness

**Summary**: Naming, offsets and read-back are mostly sound, and text plus box
keep a stale preview from hitting the wrong item. Read, not run.

**Findings**: 2 major, 1 minor, as above.

### Safety

**Summary**: The protections against loss stay in force. The risks left are in
recovery, and neither loses an item.

**Findings**: 1 major, 1 minor, as above.

### Test Coverage

**Summary**: Strong on layout, references and the read-back, with named faults
that must fail a test.

**Findings**: 1 major, 1 minor, as above.

### Architecture

**Summary**: The homes are right, with a loose port contract and a second
vocabulary inside `corpus`.

**Findings**: 2 minor, as above.

### Code Quality

**Summary**: Rules are well separated and testable with a hand-built reader. The
order of work is the main problem.

**Findings**: 1 major (merged with correctness), 1 minor, as above.

### Usability

**Summary**: Easy to use and hard to misuse. The gaps are at the edges.

**Findings**: 2 major (one merged with safety), 2 minor, as above.

### Documentation

**Summary**: It is clear which text is the record and which governs. A few
passages outside the record still state the first design.

**Findings**: 4 minor, as above.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-30T15:32:46+00:00

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Correctness, Code Quality**: Parts 2 to 4 of phase 2b cannot be green before
  part 5 — Resolved
- 🟡 **Correctness**: An unnamed heading makes its parent section ambiguous —
  Resolved
- 🟡 **Safety, Usability**: `E_FOLLOW_UP_CHANGED` is missing from the skill's
  exceptions — Resolved
- 🟡 **Usability**: A boxless section named by its heading has no route to a
  reference — Resolved
- 🟡 **Test Coverage**: The byte-for-byte tick and untick test has no new home —
  Resolved
- 🔵 **Code Quality**: The `corpus` API block cannot serve its first callers —
  Partially resolved: the text rule is also applied to a request's texts
- 🔵 The other eleven minor findings — Resolved

### New Issues Introduced

- 🔵 **Test Coverage**: The count of old tests can miss the unit tests of the
  request reader
- 🔵 **Test Coverage**: No test for a heading `Null`, which criterion 2 requires
- 🔵 **Correctness**: An item in a section without a reference has no value for the
  new field
- 🔵 **Correctness**: The golden file and API snapshots come a part later than the
  code that changes them
- 🔵 **Usability**: If phase 3 lands before phase 4, its text points to an ability
  that is not there

### Assessment

No major finding is left, and the plan is ready to implement. The open part and
the five new findings were settled in the plan after this pass. Phase 4 now lands
before phase 3 or with it. Those edits were not reviewed again.
