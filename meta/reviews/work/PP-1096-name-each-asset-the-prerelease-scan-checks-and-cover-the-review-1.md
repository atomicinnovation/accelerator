---
type: "work-item-review"
id: "PP-1096-name-each-asset-the-prerelease-scan-checks-and-cover-the-review-1"
title: "Work Item Review: Name each asset the prerelease scan checks and cover the visualiser servers"
date: "2026-12-30T00:03:52+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
parent: "work-item:PP-1096"
target: "work-item:PP-1096"
work_item_id: "PP-1096"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 2
tags: []
last_updated: "2026-12-30T00:05:52+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Name each asset the prerelease scan checks and cover the visualiser servers

**Verdict:** REVISE

The item is one coherent, small task with every section present. It was
written before the codebase research, and its criteria, assumption and open
question have not caught up: criterion 2 needs a build that cannot be made,
criterion 3 accepts any explained difference, and the stated scan location
misses the task that stages the server. This pass read the item as drafted,
before the user's decisions on criteria 2 and 3 were applied.

### Cross-Cutting Themes

- **Criterion 2 cannot be met as worded** (flagged by: clarity, scope,
  testability): the server has no `test-loopback` feature, so no marked
  server can be built.
- **"Attached binary asset" has no boundary** (flagged by: clarity,
  completeness, scope, testability): the `driver` and `browser` archives are
  neither in nor out, and "48" names two different sets.
- **The scan's location is wrong or unclear** (flagged by: clarity,
  completeness, scope): the server is staged by `server_cross_compile`, and
  `cli_cross_compile` builds it a second time.

### Findings

#### Critical

None.

#### Major

- 🟡 **Clarity**: "Asset" and "48" each refer to two different sets
  **Location**: Context
  48 staged CLI binaries, and 48 attached binaries made of 44 CLI binaries
  and 4 servers. Readers can take the sets to be the same.
- 🟡 **Clarity, Scope, Testability**: Criterion 2's precondition cannot be
  produced
  **Location**: Acceptance Criteria
  The server cannot be built with the marker, and the scan reads cargo's
  output, not the staged assets.
- 🟡 **Clarity, Completeness, Scope**: The assumed scan location misses the
  task that stages the server
  **Location**: Assumptions
  Taken literally, it would scan a binary that does not ship.
- 🟡 **Testability**: Criterion 3 passes on any explained difference
  **Location**: Acceptance Criteria
  It bounds neither the attached set nor the acceptable differences.
- 🟡 **Testability**: Release path, every platform and pre-signing order have
  no criterion
  **Location**: Acceptance Criteria
  Requirements 2 and 3 cover them; the criteria do not.
- 🟡 **Completeness**: Open Questions holds an answered question
  **Location**: Open Questions
  The research answers it, and raises two readings the item does not record.

#### Minor

- 🔵 **Testability, Clarity**: Criterion 1 omits the line's content and count
  **Location**: Acceptance Criteria, Requirements
  The triple, the exact file name and the flush are not checked.
- 🔵 **Scope, Completeness, Clarity**: Third-party archives are neither in nor
  out of scope
  **Location**: Drafting Notes
  The exclusion covers only archives that wrap scanned binaries.
- 🔵 **Clarity**: The marker and the seam are used without a definition
  **Location**: Summary
- 🔵 **Dependency**: The coupling with PP-1026 is not recorded
  **Location**: Dependencies
  PP-1026 restructures the same cross-compile and scan step.
- 🔵 **Dependency**: The ordering rule for seam adopters is only in Drafting
  Notes
  **Location**: Drafting Notes
- 🔵 **Dependency**: Closing depends on a post-merge prerelease
  **Location**: Acceptance Criteria

#### Suggestions

- 🔵 **Scope**: Say whether the server's `E2E_INSECURE` scan is out of scope
  **Location**: Requirements
- 🔵 **Completeness**: Name the documents that describe the scan's coverage
  **Location**: Requirements
- 🔵 **Completeness**: Reference the codebase research
  **Location**: References
- 🔵 **Testability**: Coverage of attached binaries is checked only once
  **Location**: Acceptance Criteria
  A unit test could compare the scanned set with the release's upload set.
- 🔵 **Clarity**: "Option A" has no meaning within the item
  **Location**: Drafting Notes

### Strengths

- ✅ Naming the assets and covering the servers belong together, and the size
  suits a task.
- ✅ Context states the present behaviour and motivation with counts.
- ✅ Criterion 3 checks a real log, the evidence PP-1022 could not obtain.
- ✅ "Blocked by: none" and "Blocks: none" are both accurate.

### Recommended Changes

1. **Reword criteria 1 to 3** (addresses: the precondition, difference,
   platform and line-content findings).
2. **Correct the scan's location and define the two sets** (addresses: the
   location, "48" and archive findings).
3. **Answer the open question** (addresses: the open-question finding).
4. **Fill in Dependencies and References** (addresses: the dependency and
   research findings).

## Per-Lens Results

### Clarity

**Summary**: One coherent intent, but "asset", "built with the test-loopback
marker" and the scan's location each leave the reader to pick a reading.

**Findings**: 3 major, 3 minor, 1 suggestion, as listed above.

### Completeness

**Summary**: Structurally complete; Open Questions is out of date and research
facts are not yet carried in.

**Findings**: 1 major, 2 minor, 2 suggestions, as listed above.

### Dependency

**Summary**: Nothing blocks the work, but PP-1026, the seam-adopter ordering
and the post-merge prerelease are not named.

**Findings**: 3 minor, as listed above.

### Scope

**Summary**: One small unit of work that needs no decomposition; the open
issues are boundaries.

**Findings**: 3 minor, 1 suggestion, as listed above.

### Testability

**Summary**: The core behaviour is easy to verify, but criteria 2 and 3 cannot
be checked as worded and several requirements have no criterion.

**Findings**: 3 major, 1 minor, 1 suggestion, as listed above.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-30

**Verdict:** COMMENT

This pass read the item after the user's two decisions and the research's
corrections were applied. All five lenses ran again.

### Previously Identified Issues

- ✅ **Clarity**: "Asset" and "48" each refer to two different sets — Resolved
- ✅ **Clarity, Scope, Testability**: Criterion 2's precondition cannot be
  produced — Resolved
- ✅ **Clarity, Completeness, Scope**: The assumed scan location misses the
  task that stages the server — Resolved
- ✅ **Testability**: Criterion 3 passes on any explained difference —
  Resolved
- 🔵 **Testability**: Release path, every platform and pre-signing order have
  no criterion — Partially resolved: criterion 1 counts a line for every
  platform; the release path and the order rest on the Assumptions
- ✅ **Completeness**: Open Questions holds an answered question — Resolved
- ✅ **Testability, Clarity**: Criterion 1 omits the line's content and count
  — Resolved
- ✅ **Scope, Completeness, Clarity**: Third-party archives are neither in nor
  out of scope — Resolved
- ✅ **Clarity**: The marker and the seam are used without a definition —
  Resolved
- ✅ **Dependency**: PP-1026, the seam ordering and the post-merge prerelease
  are not recorded — Resolved
- 🔵 **Completeness**: Name the documents that describe the scan's coverage —
  Partially resolved: named in Technical Notes, not in a criterion
- 🔵 **Testability**: Coverage of attached binaries is checked only once —
  Still present: put to the user, because it would add a criterion

### New Issues Introduced

- 🔵 **Clarity, Testability**: Criterion 2's "names that server" does not say
  whether the target path is enough — put to the user as a reading of the
  criterion
- 🔵 **Clarity, Testability**: Criterion 3's "every other name in the log" is
  wider than the scan's lines — fixed after this pass
- 🔵 **Clarity**: "When the scan passes" has two readings, and the assumption
  states intended design as fact — fixed after this pass
- 🔵 **Testability**: Criterion 1 fixes 52 without "today's counts" — fixed
  after this pass
- 🔵 **Testability**: No criterion shows that a refused binary gets no line —
  left to the plan
- 🔵 **Dependency**: PP-1026 does not record its side of the coupling — left,
  because it is a change to another item

### Assessment

No critical or major findings remain. The item is ready for planning. The
fixes made after this pass change wording only.
