---
type: "work-item-review"
id: "draft-z9ceh8-parse-each-task-module-once-in-the-rust-cache-rule-analysis-review-1"
title: "Work Item Review: Parse each task module once in the rust-cache rule analysis"
date: "2026-12-29T17:31:42+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
target: "work-item:PP-1106"
work_item_id: "PP-1106"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 2
tags: []
last_updated: "2026-12-29T17:33:42+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Parse each task module once in the rust-cache rule analysis

**Verdict:** REVISE

A coherent, well-evidenced single task whose figures trace to the
regression analysis and whose scope is fenced off from the other
regressions. Three major gaps stop it being ready: the reusable unit of
analysis is not defined (so the source-text key's fit with path-bearing
`where` text and per-root graphs is ambiguous), "identical findings"
has no captured baseline, and the parse-count criteria do not isolate
themselves from a session memo filled by earlier tests.

### Cross-Cutting Themes

- **The copytree exclusion is conditional and undefined** (flagged by:
  scope, clarity, testability) — "unless it remains the dominant cost"
  reads two ways and has no threshold.
- **The small-repository alternative is unmentioned** (flagged by:
  completeness, scope, dependency) — the regression analysis's
  MinimalRepository-style option is neither adopted nor excluded.
- **Measurement is under-specified** (flagged by: completeness, clarity,
  testability) — "the affected files" are unnamed and "total wall time"
  has two readings.
- **The source exists only on one machine** (flagged by: completeness,
  dependency).

### Findings

#### Major

- 🟡 **Clarity**: The unit of reuse is undefined, so the text-only key fits the other requirements in two ways
  **Location**: Requirements / Assumptions
  The item never says what a module's cached analysis holds, nor what
  stays per root, nor why it departs from the path-plus-hash key.
- 🟡 **Testability**: "Identical findings to before" has no captured baseline
  **Location**: Acceptance Criteria
  Existing assertions check only which rule fires, so a pre-change
  snapshot of the full findings is needed.
- 🟡 **Testability**: Parse-count tests do not account for a memo already filled by earlier tests
  **Location**: Acceptance Criteria
  A warm memo would let the parse-count tests pass vacuously.

#### Minor

- 🔵 **Testability**: No criterion checks deduplication within the first call
  **Location**: Acceptance Criteria
- 🔵 **Testability / Clarity / Completeness**: Wall-time procedure and "affected files" under-specified
  **Location**: Requirements / Acceptance Criteria
- 🔵 **Scope / Clarity**: The copytree exclusion is conditional
  **Location**: Out of scope
- 🔵 **Scope**: The Summary scopes the work to the rules, but the Requirements reach into shared helpers
  **Location**: Summary
- 🔵 **Clarity**: "The analysis" names both the document and the code
  **Location**: Summary / Context / Drafting Notes
- 🔵 **Completeness**: Technical Notes omit `_settings_in_task_modules`
  **Location**: Technical Notes
- 🔵 **Completeness**: Small-repository alternative not recorded as considered
  **Location**: Drafting Notes
- 🔵 **Dependency**: No relation recorded to a later xdist parallelisation
  **Location**: Dependencies
- 🔵 **Dependency**: No coordination noted with other in-flight rule changes
  **Location**: Dependencies

#### Suggestions

- 🔵 **Clarity**: "Unchanged in what it asserts" leaves open whether setup may change
- 🔵 **Clarity**: Local jargon (repo-wide rule, `where`, fast Ubuntu) unexplained
- 🔵 **Completeness / Dependency**: The source document is a local path
- 🔵 **Testability**: Conditional copytree scope has no measurable trigger

### Strengths

- ✅ Context carries concrete profiling figures that match the regression analysis.
- ✅ Requirements and criteria answer the copied-and-broken fixture constraint directly.
- ✅ Out of scope keeps the task to one optimisation, fencing off the other regressions.
- ✅ Assumptions pin "once per session" to one pytest process.
- ✅ The 40% threshold is concrete and its derivation is explained.

### Recommended Changes

1. **Define the reusable per-module facts and what stays per root** (addresses: unit of reuse undefined) — and justify the source-text key.
2. **Require a pre-change findings snapshot and compare against it** (addresses: no captured baseline).
3. **Start parse-count tests from an empty memo and add a first-call criterion** (addresses: warm memo, first-call dedup).
4. **Name the measurement command, figure and runs** (addresses: wall-time procedure, affected files).
5. **Make the copytree exclusion unconditional with a follow-up threshold; exclude the small-repository alternative and xdist** (addresses: scope themes).
6. **Name the two analyses distinctly, gloss jargon, list every parse site, note dependencies** (addresses: minor clarity, completeness and dependency findings).

## Per-Lens Results

### Clarity

**Summary**: Mostly precise; the main gap is the undefined unit of reuse. Findings: 1 major, 3 minor, 2 suggestions (above).

### Completeness

**Summary**: Structurally complete; gaps are the unrecorded alternative and non-durable references. Findings: 2 minor, 2 suggestions.

### Dependency

**Summary**: Self-contained; gaps are relations to xdist, the small-repository option, in-flight rule work and a local-only source. Findings: 2 minor, 2 suggestions.

### Scope

**Summary**: One coherent unit of work; small boundary issues. Findings: 2 minor, 1 suggestion.

### Testability

**Summary**: Mostly testable; baseline and memo isolation missing. Findings: 2 major, 2 minor, 1 suggestion.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-29T17:33:42+00:00

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Clarity**: The unit of reuse is undefined — Resolved
- 🟡 **Testability**: "Identical findings" has no captured baseline — Resolved
- 🟡 **Testability**: Parse-count tests do not account for a warm memo — Resolved
- 🔵 **Testability**: No first-call deduplication criterion — Resolved
- 🔵 **Testability / Clarity / Completeness**: Wall-time procedure and affected files — Resolved
- 🔵 **Scope / Clarity**: Conditional copytree exclusion — Resolved
- 🔵 **Scope**: Summary narrower than Requirements — Resolved
- 🔵 **Clarity**: "The analysis" names two things — Resolved
- 🔵 **Completeness**: `_settings_in_task_modules` omitted — Resolved
- 🔵 **Completeness / Scope / Dependency**: Small-repository alternative — Resolved
- 🔵 **Dependency**: xdist relation; in-flight rule changes — Resolved
- 🔵 **Completeness / Dependency**: Local-only source — Resolved
- 🔵 **Clarity**: Jargon — Partially resolved (job-env-block case undefined)

### New Issues Introduced
- 🔵 **Clarity**: Unit of the copytree share not pinned down — fixed after the pass (total copy time over total time of the copying cases, one cProfile run)
- 🔵 **Clarity**: "the job-env-block case" undefined — fixed (names the test)
- 🔵 **Clarity**: Context timing covers two files, criterion one — fixed (marked illustrative)
- 🔵 **Testability**: Empty memo did not cover per-root graph caches — fixed
- 🔵 **Testability**: Copy share had no criterion — fixed (criterion added)
- 🔵 **Scope**: 40% target includes out-of-scope copy cost — fixed (a miss is reported with the copy share for a decision)
- 🔵 **Dependency**: Snapshot breaks on any `tasks/` edit — fixed (both sides on the same `tasks/` revision; retaken on a new base)

### Assessment
No critical or major findings remain; completeness found none at all. The
minor findings of this pass were applied to the work item. It is ready
for planning.
