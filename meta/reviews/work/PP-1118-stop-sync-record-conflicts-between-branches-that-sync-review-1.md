---
type: "work-item-review"
id: "PP-1118-stop-sync-record-conflicts-between-branches-that-sync-review-1"
title: "Work Item Review: Stop Sync Record Conflicts Between Branches That Sync Different Items"
date: "2027-01-01T20:55:04+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
parent: "work-item:PP-1118"
target: "work-item:PP-1118"
relates_to: ["work-item-review:draft-qjbs7m-stop-sync-record-conflicts-between-branches-that-sync-review-1"]
work_item_id: "PP-1118"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 3
tags: []
last_updated: "2027-01-01T20:55:04+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Stop Sync Record Conflicts Between Branches That Sync Different Items

**Verdict:** COMMENT

This reviews the smaller version of 2027-01-01, which reads the old document and
migrates nothing. The item is one coherent story with testable criteria and no
blocker. The findings were about states where the old and the new place meet.

### Cross-Cutting Themes

- **An unreadable own file with an old entry behind it** (flagged by: clarity,
  testability) — the requirements allowed two outcomes.

### Findings

#### Major

- 🟡 **Clarity**: Unclear whether an unreadable entry file falls back to the old
  document
  **Location**: Requirements
  "Counts as no entry" and "the old document counts when there is no own file"
  both fit the case.

#### Minor

- 🔵 **Clarity**: A write "touches only the files of its items", but a removal
  edits the old document
- 🔵 **Clarity**: The letter case of the file name is not stated
- 🔵 **Clarity**: Verdict, recipe, rewrite mark and adoption are not explained
- 🔵 **Completeness**: `work update --accept-rewrite` has no criterion
- 🔵 **Testability**: The criterion for one changed item needs verdicts on every
  entry
- 🔵 **Testability**: The check for the same item also counts conflicts in the
  work item's own Markdown
- 🔵 **Testability**: No case for a re-key that changes only letter case
- 🔵 **Testability**: The approval check has no negative case
- 🔵 **Testability**: A refused ID and a failed write are reported differently
- 🔵 **Scope**: Closing PP-965 would lose its assertions in test helpers
- 🔵 **Dependency**: PP-1125's rule on deleted record files is not named
- 🔵 **Dependency**: PP-919 may have to wait for the follow-on

### Strengths

- ✅ The evidence for the problem is concrete, and the layout and the time rule
  are each shown to be needed.
- ✅ The promise is reduced to a property that a test can check: the changed
  files have no path in common.
- ✅ The scope is explicit, and leaving out the migration keeps it small.

### Recommended Changes

1. **Say that an unreadable own file hides the old entry** (addresses: the major
   finding). Done.
2. **Settle the minor findings in one line each.** Done.

## Per-Lens Results

- **Clarity**: one major and three minor findings, two suggestions.
- **Completeness**: one minor finding, two suggestions. No section is missing.
- **Dependency**: two minor findings, two suggestions. Nothing blocks the story.
- **Scope**: one minor finding. One unit of work, and size M fits.
- **Testability**: six minor findings, two suggestions.

## Re-Review (Pass 2) — 2027-01-01T20:55:04+00:00

**Verdict:** REVISE

### Previously Identified Issues

- ✅ All findings of pass 1 — Resolved

### New Issues Introduced

- 🟡 **Clarity**: The claim that files appear one by one contradicts the first
  whole-corpus sync, which may write about 546 — accepted as a single burst, and
  described in Technical Notes
- 🟡 **Dependency**: PP-1069 is narrowed although a removal still rewrites the
  whole old document — a removal now reads it afresh and takes out one entry
- 🔵 **Clarity**: Two removals from the old document can conflict — named as an
  accepted limit
- 🔵 **Clarity**: A re-key of letter case alone met two outcomes — it leaves the
  entry where it is
- 🔵 **Testability**: A removal that stops halfway had no outcome — the order is
  given, with a criterion
- 🔵 **Testability**: The check by hand did not cover git — added
- 🔵 **Clarity**: "Its time" did not name the field — named

### Assessment

Ready once the two major findings are answered, as above.

## Re-Review (Pass 3) — 2027-01-01T20:55:04+00:00

**Verdict:** COMMENT

### Previously Identified Issues

- ✅ Both major findings of pass 2 — Resolved

### New Issues Introduced

- 🟡 **Clarity**: Two first whole-corpus syncs were said to write equal files,
  but nothing said that a verdict leaves the time alone — Requirements now says
  so
- 🔵 **Testability**: The criterion on disjoint files did not exclude the burst —
  limited to targeted runs
- 🔵 **Clarity**: "Files of the old document" was unclear about other trackers —
  names the active tracker

### Assessment

The last major finding was answered after this pass by one sentence, which no
further pass has read. No major finding is open. The item is ready to plan.
