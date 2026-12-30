---
type: "work-item-review"
id: "draft-2ahkmx-make-slow-chromium-cold-starts-visible-in-the-review-1"
title: "Work Item Review: Make slow Chromium cold starts visible in the design-automation integration lane"
date: "2026-12-30T07:05:47+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
parent: "work-item:PP-1024"
target: "work-item:draft-2ahkmx"
work_item_id: "draft-2ahkmx"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 2
tags: []
last_updated: "2026-12-30T07:07:11+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Make slow Chromium cold starts visible in the design-automation integration lane

**Verdict:** COMMENT

The item is complete, task-sized and mostly unambiguous, with exact thresholds
and its blockers named in order. One criterion could be met by an empty launch
log. The other findings are small boundary and wording gaps. It was reviewed
under its first title, "Show why a Chromium cold start was slow in the
design-automation integration lane".

### Cross-Cutting Themes

- **The warm-up's place** (flagged by: completeness, scope) — the item did not
  say whether the lane's warm-up launch shows the log or counts towards the
  median.
- **The log in later failures** (flagged by: clarity, scope) — the item only
  implied that a failure after the cold start may carry it too.
- **The decision is not quoted** (flagged by: clarity, completeness) — a
  reader could not check the Drafting Notes against it.
- **What must not change** (flagged by: clarity, testability) — the shipped
  code was named in three ways and never listed.

### Findings

#### Critical

None.

#### Major

- 🟡 **Testability**: The bound-outlasted criterion does not say what the evidence must contain
  **Location**: Acceptance Criteria
  "The launch log written so far" could be empty, so the criterion could pass
  with the log missing.

#### Minor

- 🔵 **Clarity**: Title promises "why", which the body rules out
  **Location**: Frontmatter: title
- 🔵 **Clarity**: "Decided to do both" does not say what the two options were
  **Location**: Context
- 🔵 **Clarity**: Unclear whether the log should appear when a test fails after its cold start
  **Location**: Requirements
- 🔵 **Clarity**: The plugin-side code that must not change is named in several ways
  **Location**: Requirements
- 🔵 **Completeness, Scope**: The warm-up is neither included nor excluded
  **Location**: Requirements
- 🔵 **Dependency**: Merge order does not account for PP-1114's open post-merge check
  **Location**: Dependencies
- 🔵 **Dependency**: The threshold's reliance on GitHub-hosted runners and PP-1022 is not captured
  **Location**: Dependencies
- 🔵 **Testability**: The real-crawl guarantee is checked by where code sits, not by behaviour
  **Location**: Acceptance Criteria
- 🔵 **Testability**: The README criterion covers only the threshold
  **Location**: Acceptance Criteria
- 🔵 **Testability**: "What it would be without it" has no directly observable expected result
  **Location**: Acceptance Criteria

#### Suggestions

- 🔵 **Clarity**: "Run" is explained late, and local runs are not mentioned
- 🔵 **Clarity**: A few terms and referents are left for the reader to resolve
- 🔵 **Completeness**: The decision being interpreted is not quoted in full
- 🔵 **Dependency**: PP-1114's slow-or-hung question is an unnamed consumer of this evidence
- 🔵 **Scope**: The CPU-time question leaves room for the item to grow
- 🔵 **Scope**: Launch-log output for failures after the cold start is only implied
- 🔵 **Testability**: "Raised" does not name the observable output

### Strengths

- ✅ Both changes serve one purpose, and each has its own stated gap.
- ✅ The threshold is exact, tested on both sides, and backed by job medians.
- ✅ The Technical Notes say what the launch log shows and what it cannot.
- ✅ The blockers, their pull requests and the stacking order are named, and
  the frontmatter agrees with the body.
- ✅ The first criterion's test also notices a Playwright update that changes
  the log.

### Recommended Changes

1. **Name the line the bound-outlasted evidence must hold** (addresses: the
   major finding)
2. **State the warm-up's place, and that later failures may carry the log**
   (addresses: the first two themes)
3. **Quote the decision and rename the item** (addresses: the title and
   decision findings)
4. **Define the shipped daemon once and list its files** (addresses: the
   boundary findings)
5. **Say when the block ends, and add the runners as an external dependency**
   (addresses: the dependency findings)

All were made after this pass. One finding was only partly taken: the
real-crawl guarantee is still checked by the diff, now with the files listed,
because a daemon whose code has not changed cannot have started to write the
log.

## Per-Lens Results

### Clarity

**Summary**: Mostly unambiguous. The title promises more than the item
delivers, the decision's options are not stated, and it is unclear whether
the log should appear after the cold start. Four minor findings and two
suggestions, listed above.

### Completeness

**Summary**: Structurally complete for a task, with every section populated.
One minor finding and one suggestion.

### Dependency

**Summary**: The mapping is strong. Two minor findings and one suggestion,
none of which prevents the work from starting.

### Scope

**Summary**: A coherent, task-sized unit with a clean boundary to PP-1114. One
minor finding and two suggestions.

### Testability

**Summary**: Most criteria state a precondition, an action and an observable
result. One major finding, three minor ones and one suggestion.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-30T07:07:11+00:00

**Verdict:** COMMENT

Run through the testability and clarity lenses, where the major finding and
most of the minor ones were.

### Previously Identified Issues
- 🟡 **Testability**: The bound-outlasted criterion does not say what the evidence must contain — Resolved
- 🔵 **Testability**: The real-crawl guarantee is checked by where code sits, not by behaviour — Still present, accepted: the daemon's code does not change
- 🔵 The other clarity and testability findings — Resolved

### New Issues Introduced
- 🔵 **Testability**: Neither warm-up rule has a criterion that would catch its absence — fixed after this pass
- 🔵 **Testability**: The filtered-run criterion can pass without testing the filter rule — fixed after this pass
- 🔵 **Testability**: The median of an even number of cold starts is not defined — fixed after this pass
- 🔵 **Clarity**: An annotations-file write error conflicts with "never changes whether the lane passes" — note reworded
- 🔵 **Clarity**: The stated purpose of the log is stronger than what the log can do — limit now stated beside the decision
- 🔵 **Clarity**: "Run" means a lane run in one job, but only Drafting Notes says so — now in Requirement 3

### Assessment
Ready for planning. No critical or major finding is open.
