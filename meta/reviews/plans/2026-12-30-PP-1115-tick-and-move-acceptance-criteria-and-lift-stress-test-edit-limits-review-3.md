---
type: "plan-review"
id: "2026-12-30-PP-1115-tick-and-move-acceptance-criteria-and-lift-stress-test-edit-limits-review-3"
title: "Plan Review: Tick and Move Checklist Items, and Lift the Stress-Test Edit Limits Implementation Plan"
date: "2027-01-01T18:10:01+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-30-PP-1115-tick-and-move-acceptance-criteria-and-lift-stress-test-edit-limits"
relates_to: ["plan-review:2026-12-30-PP-1115-tick-and-move-acceptance-criteria-and-lift-stress-test-edit-limits-review-1", "plan-review:2026-12-30-PP-1115-tick-and-move-acceptance-criteria-and-lift-stress-test-edit-limits-review-2"]
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "correctness", "documentation", "safety", "test-coverage", "usability"]
review_number: 3
review_pass: 3
tags: ["work-cli", "work-items"]
last_updated: "2027-01-01T18:10:01+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Tick and Move Checklist Items, and Lift the Stress-Test Edit Limits Implementation Plan

**Verdict:** REVISE

This review covers the third design: items by index, changed by `work
checklists`, which is phase 2c, and the changed phases 3 and 4. The grammar has
one meaning for each text and needs no quotes, and the two-file write is not
touched. But the phase built the new beside the old and deleted it later, its
gates missed what some parts change, and one named section in a rare document got
no reference. In the skill, a field change that fails after a tick led nowhere.

Two reviewers covered the seven lenses, beside a reading of the plan against the
code. Security, performance, database, compatibility and portability were left
out: nothing here touches them, and no released format changes. How the Markdown
parser reports nested lists was tried with pulldown-cmark 0.13.6, in scratch.
Nothing else was run.

### Cross-Cutting Themes

- **The order of phase 2c** (flagged by: code quality, architecture, test
  coverage) — code written for two parts only, and parts that pass their own
  lanes while others are red.
- **A change that stops half way** (flagged by: usability, safety, test
  coverage) — separate calls bring a partial result that the single call could
  not have.

### Tradeoff Analysis

- **Diagnosis and simplicity**: the message for a change that would not read back
  named the item or heading at fault, at about 300 lines with tests. It now names
  the section. The check is the same, and both files stay as they are.

### Findings

#### Major

- 🟡 **Code Quality**: The new verbs grow beside the option that they replace
  **Location**: Phase 2c, parts 3 to 5
  The old request is adapted to the new index, and the move is copied, only to be
  deleted two commits later.
- 🟡 **Architecture, Test Coverage**: The named lanes let parts be committed red
  **Location**: Phase 2c, parts 2, 3, 4 and 6
  Part 4 names no lane, part 3 no API check, and parts 2 and 6 skip tests that
  they break. Messages would go on naming `work checklists <path>`.
- 🟡 **Correctness**: A named section can get `null` though a reference names it
  **Location**: Phase 2c, part 2
  With `Release / Checks`, then `Checks` with a subheading `1`, then `Checks`, the
  second is `checks/2` by rule 3, but is listed with `null`.
- 🟡 **Usability, Test Coverage**: A field change that fails after the ticks has no
  way forward
  **Location**: Phase 3, Step 5
  A tag change on a block list always fails so. Nothing says that the ticks stay
  and that only the field is left.
- 🟡 **Safety**: `done` can be set over an item opened again since the preview
  **Location**: Phase 3, Step 5
  When every tick is a no-op, no call is left that takes the state code.
- 🟡 **Code Quality**: More can go than the plan lists
  **Location**: Phase 2c, "What goes"
  `SectionName`, `PlacedItem`, `MisplacedPart`, `EditedItem`, `EditedSection`,
  `first_out_of_place`, the counts in two refusals, the second translation of a
  section problem, and the forms of the advice on copies.
- 🟡 **Documentation**: The skill repeats the remedies of the command
  **Location**: Phase 3, the table of code words
  Five codes have one instruction, and `E_SOURCE_CHANGED` is missing.

#### Minor

- 🔵 **Correctness**: The text of a nested item without a box can be wrong
  **Location**: Phase 2c, part 1
  Behind a tab the parser's range starts at the line break before the item, and
  `- - a` shares its parent's line.
- 🔵 **Correctness**: The index is not the written number of an ordered list
  **Location**: The command's interface
  Two spaces do not nest under `1.`, so such a line takes an index of its own.
- 🔵 **Correctness**: A number without a name before it must not count as a heading
  index
  **Location**: Phase 2c, part 2
- 🔵 **Code Quality**: `fitted_by` and `reference_of` would call each other without
  end
  **Location**: Phase 2c, part 2
- 🔵 **Code Quality**: Two types for a top-level and a nested item double every walk
  **Location**: Phase 2c, part 1
- 🔵 **Architecture**: The listing and the state code would each serialise the items
  **Location**: Phase 2c, parts 6 and 7
- 🔵 **Safety**: The printed code must come from the text written, not from a second
  read
  **Location**: Phase 2c, part 7
- 🔵 **Usability**: The refusal of an old code hands over the new one
  **Location**: Phase 2c, part 7
- 🔵 **Usability**: clap's own message does not say what an item looks like
  **Location**: Phase 2c, part 3
- 🔵 **Test Coverage**: A test that contradicts the new read-back is in no table
  **Location**: Phase 2c, part 1
- 🔵 **Code Quality**: The refusal of two moved items with one text protects nothing
  **Location**: Phase 2c; the work item
- 🔵 **Usability**: `--section` means the source in `list` and the target in `move`
  **Location**: The command's interface

#### Suggestions

- 🔵 **Documentation**: The list of earlier design points repeats the Decision Log,
  and two of them no longer hold
  **Location**: Decisions

### Strengths

- ✅ No name can hold `:`, `/` or `.` or begin with a hyphen, so a reference splits
  in one way, and neither zsh nor bash reads any of it.
- ✅ Both readings of a number are taken together, so a clash is refused and never
  guessed.
- ✅ The code is compared behind the lock and before any look-up.
- ✅ `item_changes.rs` stays as it is, with a check that proves it.
- ✅ Every deleted test has a named successor or a reason.
- ✅ Phase 4 does not depend on any of this. No finding concerns it.

### Recommended Changes

1. **Switch first, then delete, then build** (addresses: The new verbs grow beside
   the option; More can go)
2. **Give every part the same full gates** (addresses: The named lanes)
3. **Try every end of a path with its number** (addresses: A named section can get
   `null`)
4. **Say what is in place, and offer the rest** (addresses: A field change that
   fails; The skill repeats the remedies)
5. **Make the call for no-op ticks when only fields are left** (addresses: `done`
   can be set)

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2027-01-01

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 All seven major findings — Resolved
- 🔵 Two moved items with one text — Not taken: the work item requires the refusal.
  Left to the coordinator
- 🔵 `--section` in `move` — Not taken: the user approved this form
- 🔵 The other eleven — Resolved

### New Issues Introduced

- 🟡 **Correctness, Code Quality**: A valid move is refused when a file ends in a
  nested item without a line break — the added line break lengthens the top-level
  span only, and nested spans are compared too.
- 🟡 **Safety**: "Delete it by its text" does not say in which section — the same
  text may stand in another one by right.
- 🔵 **Test Coverage**: Six tests that parts 1 to 3 break are in no table.
- 🔵 **Code Quality**: The budget for parts 3 to 7 could not be met as it was
  worded.

### Assessment

Two major findings, both made by the corrections, each with a small remedy.

## Re-Review (Pass 3) — 2027-01-01

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 A nested item at the end of a file — Resolved: a nested span leaves out white
  space at both ends, so an added line break does not change it. Two tests are
  planned.
- 🟡 The section of a copy — Resolved: the message names it.
- 🔵 The tests and the budget — Resolved

### New Issues Introduced

None. This pass read the last edits only, without the two reviewers.

### Assessment

No major finding is left, and the plan is ready to implement. The line counts, about
2,400 out and 1,300 in, are estimates from reading.
