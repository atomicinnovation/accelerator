---
type: "work-item-review"
id: "draft-r8d055-share-the-test-loopback-seam-across-the-seamed-binaries-review-1"
title: "Work Item Review: Share the test-loopback seam across the seamed binaries"
date: "2026-12-26T21:04:35+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
parent: "work-item:PP-1014"
target: "work-item:draft-r8d055"
work_item_id: "draft-r8d055"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 2
tags: []
last_updated: "2026-12-26T21:20:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Share the test-loopback seam across the seamed binaries

**Verdict:** REVISE

A tightly bounded, behaviour-preserving refactor with concrete, runnable
criteria and a clear release-safety contract. Two major findings force a
revision: the structural test exempts "PP-1022's canary", a crate this
item does not deliver and never identifies, and the test's required
failing fixtures leave out a missing or wrongly named `declare!`.

### Cross-Cutting Themes

- **The canary exemption has no referent** (flagged by: clarity,
  completeness, dependency, scope, testability) — requirement 6 exempts a
  crate PP-1022 creates later, without naming it.
- **Requirements 4 and 5 are unchecked** (flagged by: completeness,
  testability) — neither the comment move nor the README checklist change
  has a criterion.

### Findings

#### Major

- 🟡 **Clarity**: 'PP-1022's canary' exemption has no identifiable referent in this task
  **Location**: Requirements
  The canary does not exist when this task lands, and the item never says how the test recognises it.
- 🟡 **Testability**: Structural test has no negative fixture for a missing or wrongly named declare!
  **Location**: Acceptance Criteria
  A test that never checks the `declare!` call or its infix would still meet the criterion.

#### Minor

- 🔵 **Scope**: Structural test exempts a canary crate this item does not deliver
  **Location**: Requirements
- 🔵 **Completeness**: Requirements 4 and 5 have no matching acceptance criterion
  **Location**: Acceptance Criteria
- 🔵 **Completeness**: The canary exempted by the structural test is not identified
  **Location**: Requirements
- 🔵 **Dependency**: Structural test points to PP-1022's canary crate without naming it
  **Location**: Requirements
- 🔵 **Dependency**: PP-1022's fidelity check parses the seam crate's source, which is not recorded
  **Location**: Dependencies
- 🔵 **Testability**: 'The marker name it used before' gives the verifier no list to check against
  **Location**: Acceptance Criteria
- 🔵 **Testability**: The no-local-const check is narrower than the requirement
  **Location**: Acceptance Criteria
- 🔵 **Testability**: Registration checklist items not mapped to verifying checks
  **Location**: Requirements
- 🔵 **Clarity**: 'Marker name' could mean the full marker or the `<NAME>` infix
  **Location**: Requirements
- 🔵 **Clarity**: Requirement 6 does not say what the test checks in each `main.rs`
  **Location**: Requirements
- 🔵 **Clarity**: Three labels for the same PP-1022 merge milestone
  **Location**: Acceptance Criteria
- 🔵 **Clarity**: Project-internal jargon used with no pointer to a definition
  **Location**: Context

#### Suggestions

- 🔵 **Scope**: Merge-ordering constraint listed as an acceptance criterion
  **Location**: Acceptance Criteria
- 🔵 **Completeness**: The scope boundary appears only in Drafting Notes
  **Location**: Drafting Notes
- 🔵 **Completeness**: Context does not say why PP-1022 redesigns release-guard
  **Location**: Context
- 🔵 **Dependency**: Reverse link from PP-1022 and the ID promotion are not tracked
  **Location**: Dependencies
- 🔵 **Testability**: Behaviour preservation is not tied to both CI operating systems
  **Location**: Acceptance Criteria
- 🔵 **Clarity**: Requirement 1 understates the `compile_error!` gate
  **Location**: Requirements

### Strengths

- ✅ Every requirement serves one purpose, and the item can merge and roll back on its own.
- ✅ Context states the release-safety contract of each seam part.
- ✅ Criteria are runnable commands with binary results, and the structural test must be shown failing on fixtures.
- ✅ The behaviour-preservation claim rests on the unchanged 16-test release-guard lane.
- ✅ The item checks that PP-1021, PP-1041 and PP-1031 are not blocked by it.

### Recommended Changes

1. **Move the canary exemption to PP-1022 and name it** (addresses: the five canary findings)
   Scope the reverse check to the seamed set; PP-1022 adds `test-loopback-canary` with its own failing fixture.
2. **Add `declare!` negative fixtures and list the infixes** (addresses: missing declare! fixture, marker name findings)
3. **Widen the no-marker check to `src/` and `const|static`** (addresses: no-local-const check)
4. **Add criteria for requirements 4 and 5, map registration steps to checks, and require both OSes** (addresses: unchecked requirements, registration mapping, both OSes)
5. **Move the merge order to Dependencies, record the fidelity-check contract and the promotion follow-up, add an out-of-scope requirement, and gloss the jargon** (addresses: the remaining minor findings and suggestions)

## Per-Lens Results

### Clarity

**Summary**: Mostly clear; the canary exemption has no referent, and "marker name", Requirement 6's contract, the merge milestone's labels and some jargon are ambiguous.

**Findings**: one major (canary referent), four minor (marker name, Requirement 6, milestone labels, jargon), one suggestion (Requirement 1's gate).

### Completeness

**Summary**: Structurally complete; requirements 4 and 5 lack criteria, the canary is unidentified, and the scope boundary sits only in Drafting Notes.

**Findings**: two minor, two suggestions.

### Dependency

**Summary**: The PP-1022 coupling is captured; the canary exemption, the fidelity check's parsing of the seam source and the promotion follow-up are not.

**Findings**: two minor, one suggestion.

### Scope

**Summary**: Tightly bounded; the canary exemption leaks PP-1022's scope, and a merge-order criterion depends on another item.

**Findings**: one minor, one suggestion.

### Testability

**Summary**: Highly verifiable; the structural test's fixtures leave out `declare!`, and several checks are narrower than their requirements.

**Findings**: one major, five minor, one suggestion.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-26

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Clarity**: 'PP-1022's canary' exemption has no identifiable referent — Resolved (moved to PP-1022 as `test-loopback-canary`)
- 🟡 **Testability**: No negative fixture for a missing or wrongly named declare! — Resolved
- 🔵 **Scope / Completeness / Dependency**: canary exemption findings — Resolved
- 🔵 **Completeness / Testability**: Requirements 4 and 5 had no criterion — Resolved
- 🔵 **Dependency**: Fidelity-check parsing contract unrecorded — Resolved
- 🔵 **Testability**: Marker names not listed — Resolved (infix table)
- 🔵 **Testability**: No-local-const check narrower than the requirement — Resolved
- 🔵 **Testability**: Registration steps not mapped to checks — Partially resolved (lockfile sync and the alternation entry unnamed)
- 🔵 **Clarity**: Marker name, Requirement 6, milestone labels, jargon — Resolved
- 🔵 suggestions (merge order, scope boundary, motivation, promotion, both OSes, gate) — Resolved

### New Issues Introduced
- 🔵 **Clarity**: 'The five-crate release check' undefined
- 🔵 **Clarity**: 'Starts main with keep_marker!()' does not say what counts as the start
- 🔵 **Completeness / Dependency / Testability**: the literal text PP-1022's fidelity check parses is neither a requirement nor checked
- 🔵 **Testability**: the comment criterion does not identify the comment
- 🔵 **Clarity**: four names for one set of crates (suggestion)
- 🔵 **Testability**: AC1's pattern misses `static mut` (suggestion)

### Assessment
No critical or major findings remain. All the new minor findings and the
partially resolved one were fixed after this pass: Context defines the
release check and the seamed set; requirement 1 fixes the literal text,
with a criterion; `keep_marker!();` is the first statement of `fn main`;
the comment criterion is an `rg` for "stripping and LTO"; AC1 matches
`static mut`; and AC4 names the checks for lockfile sync and the
alternation entry. The work item is ready for implementation.
