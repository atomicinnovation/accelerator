---
type: "work-item-review"
id: "PP-1128-move-cosign-off-mise-s-removed-ubi-source-with-checksums-review-1"
title: "Work Item Review: Move cosign off mise's removed ubi source, with checksums"
date: "2026-12-30T14:35:37+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
target: "work-item:PP-1128"
work_item_id: "PP-1128"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 2
tags: []
last_updated: "2026-12-30T14:36:43+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Move cosign off mise's removed ubi source, with checksums

**Verdict:** REVISE

The item is one small, coherent change with clear requirements and tried facts
behind it. Its proof after the merge was weak: a failure could be read as a pass,
and no criterion read an install on Linux on ARM or macOS on Intel.

### Cross-Cutting Themes

- **What a failure after the merge means** (flagged by: clarity, testability,
  scope) — the last criterion asked for a pass, and then only for a record of a
  failure.
- **The platforms of the newer-mise trial** (flagged by: clarity, testability,
  scope) — no platform was named, and "or later" left the version open.
- **The target of the two comment corrections** (flagged by: clarity,
  testability) — only what is wrong today was given.

### Findings

#### Major

- 🟡 **Testability, Clarity**: The post-merge criterion has no clear fail state
  and skips failed installs
  **Location**: Acceptance Criteria
  It does not say whether a recorded failure meets the criterion. A run whose
  install step failed is passed over.
- 🟡 **Testability**: No criterion checks the CI install on all four platforms
  **Location**: Acceptance Criteria
  Only `assemble-runtime`, on Linux on x64, is read.

#### Minor

- 🔵 **Testability**: The local vendor check does not prove which `cosign` ran
  **Location**: Acceptance Criteria
- 🔵 **Clarity, Testability**: The 15-tool criterion names no platform and asks
  for no record
  **Location**: Acceptance Criteria
- 🔵 **Testability**: The lock test's expected message does not include the
  platform
  **Location**: Requirements
- 🔵 **Clarity, Testability**: The two comment corrections have no stated target
  **Location**: Requirements
- 🔵 **Dependency**: Outside systems lists only GitHub's download server
  **Location**: Dependencies
- 🔵 **Dependency**: Not stated whether PP-1126 must be merged or fully done
  **Location**: Dependencies
- 🔵 **Dependency**: The prerelease pipeline's reliance on this install is not
  recorded
  **Location**: Dependencies
- 🔵 **Clarity**: Decision D46 cannot be traced
  **Location**: Context

#### Suggestions

- 🔵 **Scope**: "mise 2026.12.22 or later" can pull in unrelated work
  **Location**: Acceptance Criteria
- 🔵 **Scope**: Not stated whether fixing a failed post-merge check is in scope
  **Location**: Acceptance Criteria
- 🔵 **Testability**: The reason for choosing `aqua` is not covered by a criterion
  **Location**: Technical Notes
- 🔵 **Completeness**: The one-off effect on developers and CI is not stated
  **Location**: Technical Notes
- 🔵 **Completeness**: Requirement 5 omits the README sentence about the lock test
  **Location**: Requirements
- 🔵 **Clarity**: The description of the trial tool list conflicts with its first
  row
  **Location**: Technical Notes
- 🔵 **Clarity**: The `aqua` source is not explained or linked
  **Location**: Summary

### Strengths

- ✅ One change: the source, the lock entry, the test and the text belong together
- ✅ The size, S, fits the work, and the boundaries are explicit
- ✅ Checksums are compared with an independent file, and the values are listed
- ✅ The item says that no pull request job runs the real `cosign`, and asks for a
  real run before the merge
- ✅ The trials separate what was proved from what was simulated

### Recommended Changes

1. **Say what a failure after the merge means, and read all four platforms**
   (addresses: both major findings and the scope suggestion on repair)
2. **Name the platform, the version and the evidence of each local check**
   (addresses: the local vendor check, the 15-tool criterion)
3. **Give the expected failure and the target text in requirements 4 and 5**
   (addresses: the lock test's message, the comments, the README sentence)
4. **Complete Dependencies** (addresses: the three dependency findings)

## Per-Lens Results

### Clarity

**Summary**: Clear and consistent. The main ambiguity is whether the item can
close if the first check after the merge fails.

**Findings**: 1 major (medium confidence), 3 minor, 2 suggestions, as above.

### Completeness

**Summary**: Every expected section is present and filled. Two small additions
are suggested.

**Findings**: 2 suggestions, as above.

### Dependency

**Summary**: The blocker and the upgrade that this item allows are recorded. The
gaps are minor.

**Findings**: 3 minor, as above.

### Scope

**Summary**: One coherent, well-bounded task. The source and the checksum are not
two concerns, because one lock entry delivers both.

**Findings**: 2 suggestions, as above.

### Testability

**Summary**: Most criteria name an exact input, version and result. The proof
after the merge is the weak part.

**Findings**: 2 major, 4 minor, 1 suggestion, as above.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-30T14:36:43+00:00

**Verdict:** COMMENT

One reviewer read the revised item through clarity, dependency and testability.
Completeness and scope had only suggestions. Their changes were checked against
the text without a new reviewer.

### Previously Identified Issues

- 🟡 **Testability, Clarity**: The post-merge criterion has no clear fail state —
  Resolved. A failure that this change caused keeps the item open
- 🟡 **Testability**: No criterion checks the CI install on all four platforms —
  Resolved. The pull request's jobs and all four `smoke-runtime` jobs are read
- 🔵 The other eight minor findings — Resolved
- 🔵 The seven suggestions — Resolved

### New Issues Introduced

- 🔵 **Dependency**: PP-1126's rule for the URL looks for `/0.12/`, but `cosign`'s
  release tag is `v3.1.3`, so the repository alone is not enough as a parameter —
  fixed in the Technical Notes after this pass

### Assessment

The item is ready. No critical or major finding is open.
