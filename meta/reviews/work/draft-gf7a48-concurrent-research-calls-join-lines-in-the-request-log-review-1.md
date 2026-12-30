---
type: "work-item-review"
id: "draft-gf7a48-concurrent-research-calls-join-lines-in-the-request-log-review-1"
title: "Work Item Review: Concurrent research calls join lines in the request log"
date: "2026-12-30T07:00:38+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
target: "work-item:draft-gf7a48"
work_item_id: "draft-gf7a48"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 1
tags: []
last_updated: "2026-12-30T07:00:38+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Concurrent research calls join lines in the request log

**Verdict:** COMMENT

The item describes one atomic bug fix, with a measured reproduction and a test
that does not depend on a race. No lens found anything critical or major. The
one point worth fixing before planning was that the main criterion did not say
which code it tests.

### Cross-Cutting Themes

- **The single-write criterion names no code under test** (flagged by:
  clarity, testability) — a new helper could meet it while
  `ScratchDir::append_line` still used `writeln!`.

### Findings

#### Critical

None.

#### Major

None.

#### Minor

- 🔵 **Clarity, Testability**: The single-write criterion is not tied to
  `ScratchDir::append_line`
  **Location**: Acceptance Criteria
  The criteria could all be ticked with the bug still present.
- 🔵 **Dependency**: The relationship to PP-891 is not explained
  **Location**: Dependencies
  PP-891 is in the frontmatter and References, but the body does not say why.

#### Suggestions

- 🔵 **Clarity**: The CI cause is stated as fact in some sections and as
  inferred in another
  **Location**: Drafting Notes
- 🔵 **Clarity**: Some references point to sources the item does not introduce
  **Location**: Requirements
- 🔵 **Clarity**: "Turn" is used without a definition
  **Location**: Context
- 🔵 **Testability**: "Line formats unchanged" has no stated baseline
  **Location**: Acceptance Criteria

### Strengths

- ✅ A deterministic write count replaces a race between processes.
- ✅ The reproduction is fully specified and gives the exact CI error.
- ✅ Every other append is listed, with the reason for leaving it alone.
- ✅ The failures this fix removes are kept apart from the timing failures that
  stay with PP-1024.
- ✅ Strict parsing and the ban on retries stop the fault from being hidden.

### Recommended Changes

1. **Name the code under test, and require `append_line` to use it**
   (addresses: The single-write criterion is not tied to
   `ScratchDir::append_line`)
2. **Say how PP-891 relates** (addresses: The relationship to PP-891 is not
   explained)
3. **Put the inference beside the CI evidence** (addresses: The CI cause is
   stated as fact)
4. **Define a turn, and say where the four tests live** (addresses: "Turn" is
   used without a definition; Some references point to sources)
5. **Require the two callers to be unchanged** (addresses: "Line formats
   unchanged" has no stated baseline)

### Changes Made After This Review

All five recommended changes were made to the work item. The lenses were not
run again, because the verdict was already COMMENT.

## Per-Lens Results

### Clarity

**Summary**: The fault, the exposed callers, the change and the exclusions
agree across the sections. The remaining issues are small.

**Findings**:

- **Minor, medium confidence** (Acceptance Criteria): the first criterion does
  not name what appends the line, so an implementer could test a helper that
  `ScratchDir::append_line` does not use.
- **Suggestion, medium confidence** (Drafting Notes): the Summary and the test
  table state the CI cause as fact, and only the Drafting Notes say it is
  inferred.
- **Suggestion, high confidence** (Requirements): "the four flaky tests", "the
  list" and "the coordinator's report" have no stated source, and the tests
  are not matched to `fetch_doi` and `arxiv_pacing`.
- **Suggestion, medium confidence** (Context): the argument about which logs
  are exposed rests on "turn", which is not defined.

### Completeness

**Summary**: Every expected section is present and substantive, and an
implementer could start without follow-up questions.

**Findings**: none.

### Dependency

**Summary**: The fix is self-contained, and its boundary with PP-1024 is clear.

**Findings**:

- **Minor, high confidence** (Dependencies): PP-891 is linked without saying
  how it relates or that it does not block this item.

### Scope

**Summary**: One change to one function. The kind and size fit, and nothing
needs splitting or merging.

**Findings**: none.

### Testability

**Summary**: The trigger, actual result and expected result are all specified,
and the main criterion is deterministic.

**Findings**:

- **Minor, medium confidence** (Acceptance Criteria): the single-write
  criterion depends on a writer seam the item does not mention, and the second
  criterion already passes on today's code.
- **Suggestion, medium confidence** (Acceptance Criteria): the item does not
  state what a `contention.log` line holds, so "unchanged" has no baseline.

---
*Review generated by /accelerator:review-work-item*
