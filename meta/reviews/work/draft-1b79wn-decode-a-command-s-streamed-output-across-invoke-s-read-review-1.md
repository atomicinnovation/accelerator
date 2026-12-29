---
type: "work-item-review"
id: "draft-1b79wn-decode-a-command-s-streamed-output-across-invoke-s-read-review-1"
title: "Work Item Review: Decode a Command's Streamed Output Across Invoke's Read Boundaries"
date: "2026-12-29T17:15:09+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
target: "work-item:draft-1b79wn"
work_item_id: "draft-1b79wn"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 2
tags: []
last_updated: "2026-12-29T17:26:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Decode a Command's Streamed Output Across Invoke's Read Boundaries

**Verdict:** REVISE

The item states the defect precisely: the mechanism, byte-level evidence, a
deterministic reproduction and a single-place fix. It is tightly scoped, and
its out-of-scope lines are explicit. The gaps are in verification and
coupling. Several boundary criteria could pass without exercising the hard
case: a pty fallback, no control against stock invoke, and unplaced invalid or
truncated input. The hand-off of the damaged inventory entry and the coupling
to invoke internals are not recorded as dependencies.

### Cross-Cutting Themes

- **The post-merge CI criterion is open-ended** (flagged by: scope,
  testability, clarity). A clean whole-log check depends on sources outside
  this fix, and on whether the boundary split happens on every run.
- **The criteria leave the observed output and input unnamed** (flagged by:
  clarity, testability). The end-of-stream and invalid-byte criteria do not
  name their input or output, and "echoed" clashes with invoke's `echo`
  option.

### Findings

#### Major

- 🟡 **Testability**: pty criterion can pass without a pty because of invoke's silent fallback
  **Location**: Acceptance Criteria
  `Local.should_use_pty` falls back to a pipe when stdin is not a tty, so the
  pty read path may never be exercised.
- 🟡 **Testability**: No criterion requires the tests to fail on stock invoke
  **Location**: Acceptance Criteria
  The straddle is assumed rather than checked, so if a platform puts the read
  boundary elsewhere, the boundary tests pass with or without the fix.
- 🟡 **Dependency**: The hand-off of the damaged inventory entry is not captured as a coupling
  **Location**: Requirements: Out of scope / Dependencies
  PP-1095's text does not mention the damaged entry, and the order between the
  two items is not stated.

#### Minor

- 🔵 **Scope**: Post-merge CI criterion reaches beyond what this fix controls
  **Location**: Acceptance Criteria
- 🔵 **Testability**: A clean post-merge CI log is weak evidence if the defect is intermittent
  **Location**: Acceptance Criteria
- 🔵 **Testability**: Invalid-byte criterion does not place the invalid sequence on a read boundary
  **Location**: Acceptance Criteria
- 🔵 **Testability**: Truncated-tail criterion does not require the held-back bytes to arrive after a read boundary
  **Location**: Acceptance Criteria
- 🔵 **Testability**: Namespace-wiring criterion is stated as an implementation property
  **Location**: Acceptance Criteria
- 🔵 **Testability**: "Still reads a line by its shape" has no test
  **Location**: Acceptance Criteria
- 🔵 **Clarity**: "Echoed" clashes with invoke's `echo` option
  **Location**: Acceptance Criteria
- 🔵 **Clarity**: End-of-stream criterion does not say which output it checks
  **Location**: Acceptance Criteria
- 🔵 **Clarity**: "Fresh CI runs still show stray U+FFFD elsewhere" is ambiguous
  **Location**: Context
- 🔵 **Clarity**: Baseline-tooling terms and PP-1014 are not explained
  **Location**: Summary
- 🔵 **Dependency**: Coupling to an internal of the pinned invoke 3.0.3 is not recorded
  **Location**: Dependencies
- 🔵 **Dependency**: Downstream consumers of clean CI logs are named, but Blocks says none
  **Location**: Dependencies: Blocks

#### Suggestions

- 🔵 **Completeness**: Reproduction steps omit the environment they depend on
  **Location**: Requirements
- 🔵 **Completeness**: Reproduction sits inside Requirements
  **Location**: Requirements
- 🔵 **Clarity**: The link between the `test-unit` CI leg and `test:unit:frontend` is implied
  **Location**: Context
- 🔵 **Clarity**: The docstring requirements say only what to remove
  **Location**: Requirements
- 🔵 **Dependency**: PP-733 is referenced but missing from relates_to
  **Location**: Frontmatter: relates_to
- 🔵 **Testability**: The claims that watchers are unaffected have no criteria
  **Location**: Technical Notes

### Strengths

- ✅ The mechanism is named down to the attribute and the call, and the
  three-U+FFFD signature is explained byte by byte.
- ✅ The reproduction is complete: exact input, action, expected result and
  actual result.
- ✅ The fix lives in one place on the root collection, and the item can be
  delivered and rolled back as one unit.
- ✅ The out-of-scope list is explicit and gives a reason for each exclusion.
- ✅ The invalid-byte oracle (`bytes.decode("utf-8", "replace")` over the
  whole output) gives a definite pass or fail.

### Recommended Changes

1. **Make every boundary criterion prove the split** (addresses: stock-invoke
   control, pty fallback, invalid and truncated inputs). Require each boundary
   case to show U+FFFD under stock invoke, run the pty case with
   `fallback=False`, and pin the invalid and truncated inputs at offset 999.
2. **Name what each criterion observes** (addresses: echoed, end-of-stream
   output). Say "output not hidden, written to `out_stream`" and name
   `result.stdout` or the stream.
3. **State namespace wiring as behaviour** (addresses: namespace-wiring
   criterion). Run a task through invoke's `Program` over `tasks.ns`.
4. **Narrow the post-merge check** (addresses: the scope and testability CI
   findings). Pin the known damaged line, and route any other U+FFFD to a
   separate item.
5. **Record the couplings** (addresses: the PP-1095 hand-off, the invoke
   internals, Blocks). Say the inventory correction is recorded separately
   and independently, name the invoke pin coupling, and give the reason for
   Blocks: none.
6. **Clarity touches** (addresses: the minor clarity findings and the
   completeness suggestions). Give the environment, gloss the baseline terms,
   link `test-unit` to `test:unit`, give the replacement docstring reasons and
   add PP-733 to relates_to.

## Per-Lens Results

### Clarity

**Summary**: The defect is stated precisely, and Summary, Requirements and
Acceptance Criteria agree. The remaining gaps are small: "echoed" clashes with
invoke's `echo`, one criterion does not name its output, there are undefined
baseline terms, and "elsewhere" is vague.

**Findings**: the four minor findings and two suggestions listed above.

### Completeness

**Summary**: The item is structurally complete, and every section has
substantive content. The only gaps are in how the reproduction is presented.

**Findings**: the two suggestions listed above.

### Dependency

**Summary**: The fix is self-contained, but three couplings go unrecorded:
the PP-1095 hand-off, the invoke internals, and the downstream readers.

**Findings**: the one major, two minor and one suggestion listed above.

### Scope

**Summary**: A tightly scoped single fix. The only concern is that the
post-merge CI criterion reaches beyond the fix's boundary.

**Findings**: the one minor finding listed above.

### Testability

**Summary**: Highly testable, but some criteria can pass without exercising
the hard case.

**Findings**: the two major, five minor and one suggestion listed above.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-29T17:26:00+00:00

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Testability**: pty criterion can pass without a pty — Resolved
- 🟡 **Testability**: No criterion requires the tests to fail on stock invoke — Resolved
- 🟡 **Dependency**: The hand-off of the damaged inventory entry is not captured — Partially resolved (now resolved by naming the inventory file and the ordering)
- 🔵 **Scope**: Post-merge CI criterion reaches beyond the fix — Resolved
- 🔵 **Testability**: Clean post-merge log is weak evidence — Resolved (now marked as corroboration)
- 🔵 **Testability**: Invalid-byte, truncated-tail, namespace-wiring and shape-reading criteria — Resolved
- 🔵 **Clarity**: Echoed, end-of-stream output, "elsewhere", baseline terms, test-unit link, docstring reasons — Resolved
- 🔵 **Dependency**: Invoke pin coupling, Blocks reason, PP-733 in relates_to — Resolved
- 🔵 **Completeness**: Reproduction environment — Resolved

### New Issues Introduced
- 🔵 **Testability**: The positive half of the docstring requirement had no criterion — fixed after the pass
- 🔵 **Testability**: Nothing checked separate stdout/stderr decoder state — fixed after the pass (a two-stream criterion was added)
- 🔵 **Testability**: Edge cases stated only for stdout — fixed after the pass (the truncated tail now covers stderr and a pty)
- 🔵 **Dependency**: The fix changes what the coverage check sees against the uncorrected inventory — fixed after the pass (the ordering is recorded in Dependencies)
- 🔵 **Clarity / Completeness**: A stale Assumption, the notices.py reason, a stray "echoed", PP-1014 missing from relates_to, a stale last_updated — fixed after the pass

### Assessment
No critical or major findings remain, and the minor findings were addressed
after the pass. The work item is ready for planning.
