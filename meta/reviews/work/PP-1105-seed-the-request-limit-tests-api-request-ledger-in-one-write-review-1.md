---
type: "work-item-review"
id: "PP-1105-seed-the-request-limit-tests-api-request-ledger-in-one-write-review-1"
title: "Work Item Review: Seed the request-limit tests' API-request ledger in one write"
date: "2026-12-29T17:30:29+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
target: "work-item:PP-1105"
work_item_id: "PP-1105"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 2
tags: []
last_updated: "2026-12-29T17:36:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Seed the request-limit tests' API-request ledger in one write

**Verdict:** REVISE

The item is tightly scoped, well grounded in the source analysis, and its
boundary criterion (mutations of `reserve()`) tests the tests' power rather
than only their passing. Two requirements have no criterion that would fail
if they were broken: additive seeding and the shared rehearsal. That
reaches the two-major threshold. The other findings are small clarity and
linkage gaps.

### Cross-Cutting Themes

- **Helper vs bulk operation left open** (flagged by: completeness, scope,
  clarity, dependency) — the choice sits in Drafting Notes, conflicts with
  the "test-only task" framing, and leaves the coupling it creates
  unrecorded.
- **PP-1015 named but unlinked** (flagged by: completeness, dependency,
  clarity) — in References but not in `relates_to`, and its role is not
  stated.
- **Scope edge of `_seed_requests`** (flagged by: scope, clarity) — unclear
  whether the shared helper is rewritten for all callers.

### Findings

#### Major

- 🟡 **Testability**: Additive seeding has no criterion that would fail if
  seeding replaced the ledger
  **Location**: Requirements
  An overwriting helper could meet every criterion while weakening
  `_limit_reached_on_push`.
- 🟡 **Testability**: Sharing the rehearsal push is required but nothing
  checks it is done
  **Location**: Requirements
  One-write seeding alone meets the durations criterion, so the rehearsal
  half could be skipped silently.

#### Minor

- 🔵 **Testability**: "Ledger is written once to seed it" has no stated way
  to observe it
  **Location**: Acceptance Criteria
- 🔵 **Testability**: Rolling-hour parity of seeded requests is only checked
  indirectly
  **Location**: Requirements
- 🔵 **Testability**: Durations comparison does not specify repetitions or
  invocation
  **Location**: Acceptance Criteria
- 🔵 **Clarity**: The mutation criterion depends on a `reserve()` condition
  the item never states
  **Location**: Acceptance Criteria
- 🔵 **Clarity**: "No behaviour of the harness changes" conflicts with
  allowing a production bulk operation
  **Location**: Drafting Notes
- 🔵 **Clarity**: "The ledger is written once" could be read as counting the
  push's own writes
  **Location**: Acceptance Criteria
- 🔵 **Completeness**: Undecided design choice is not in an Open Questions
  section
  **Location**: Open Questions
- 🔵 **Scope**: Rehearsal sharing is a separable change with a different
  risk profile
  **Location**: Requirements
- 🔵 **Scope**: Scope edge of the seeding change: two tests or every
  `_seed_requests` caller
  **Location**: Summary
- 🔵 **Dependency**: PP-1015 is referenced but its relationship is not
  captured
  **Location**: References
- 🔵 **Dependency**: Overlap with the sibling World-template optimisation is
  not recorded
  **Location**: Dependencies

#### Suggestions

- 🔵 **Scope**: Open choice of a bulk operation could widen a test-only task
  into production code
  **Location**: Requirements
- 🔵 **Dependency**: Sharing the helper would couple `test_push.py` to
  `test_api_requests.py`
  **Location**: Technical Notes
- 🔵 **Clarity**: Unexplained terms: "fast Ubuntu runners", "exits 75",
  "~1000"
  **Location**: Summary
- 🔵 **Clarity**: "Their rehearsals" implies the other callers have
  rehearsals
  **Location**: Drafting Notes
- 🔵 **Completeness**: Source document is named but has no path
  **Location**: References
- 🔵 **Testability**: Either-order criterion could name how the reverse order
  is produced
  **Location**: Acceptance Criteria

### Strengths

- ✅ Every test, helper and constant is named by its identifier, and the
  figures agree with section 1 of the source analysis.
- ✅ The quadratic cost mechanism is spelled out, so the problem leads
  straight to the seeding requirement.
- ✅ The boundary criterion is written as two `reserve()` mutations, each
  tied to the test that must fail.
- ✅ The durations criterion counts fixture setup, so a shared fixture
  cannot hide cost.
- ✅ Scope is tight and the CI confirmation is explicitly out of scope.

### Recommended Changes

1. **Add a criterion for additive seeding and clock parity** (addresses:
   additive seeding; rolling-hour parity) — M existing plus N seeded gives
   M + N, and seeded requests leave the hour exactly as reserved ones do.
2. **Add a criterion that the rehearsal runs once** (addresses: rehearsal
   sharing unchecked; separable change) — observable through
   `--setup-show`.
3. **Make the seeding scope explicit** (addresses: scope edge) —
   `_seed_requests` itself is rewritten; every caller keeps its meaning.
4. **Settle the default approach and record the open choice** (addresses:
   helper vs bulk; harness wording; coupling) — a test helper by default,
   with the bulk operation as an Open Question that widens scope if chosen.
5. **State the `reserve()` condition and observable checks** (addresses:
   mutation wording; written-once wording; durations procedure; reverse
   order).
6. **Link PP-1015, give the source path, note the World-template option as
   out of scope, define terms.**

## Per-Lens Results

### Clarity

**Summary**: Reads clearly overall; remaining ambiguities are the unstated
`reserve()` condition, the "harness" wording against a production bulk
option, "written once", and a few undefined terms.

**Findings**: four minor, two suggestions, as listed above.

### Completeness

**Summary**: Complete for its kind; gaps are the undecided choice outside
Open Questions, PP-1015 missing from `relates_to`, and no source path.

**Findings**: one minor, two suggestions, as listed above.

### Dependency

**Summary**: Self-contained, "Blocked by: none" holds; PP-1015's role and
the overlap with the World-template option are unrecorded.

**Findings**: two minor, one suggestion, as listed above.

### Scope

**Summary**: Tightly bounded; rehearsal sharing is separable, the edge of
the seeding change is unclear, and the bulk option could widen scope.

**Findings**: two minor, one suggestion, as listed above.

### Testability

**Summary**: Unusually well set up; additive seeding, the shared
rehearsal and clock parity lack direct criteria, and the write-count check
has no procedure.

**Findings**: two major, three minor, one suggestion, as listed above.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-29T17:36:00+00:00

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Testability**: Additive seeding has no criterion — Resolved
- 🟡 **Testability**: Sharing the rehearsal is unchecked — Resolved (`--setup-show` criterion)
- 🔵 **Testability**: "Written once" has no observation — Resolved
- 🔵 **Testability**: Rolling-hour parity checked indirectly — Partially resolved (see new major)
- 🔵 **Testability**: Durations procedure — Resolved
- 🔵 **Clarity**: `reserve()` condition unstated — Resolved
- 🔵 **Clarity**: "Harness" wording vs bulk option — Resolved
- 🔵 **Clarity**: "Written once" counting — Resolved
- 🔵 **Completeness**: Open choice outside Open Questions — Resolved
- 🔵 **Scope**: Scope edge of `_seed_requests` — Resolved
- 🔵 **Scope**: Rehearsal sharing separable — Resolved (now has its own criterion)
- 🔵 **Dependency**: PP-1015 unlinked — Resolved
- 🔵 **Dependency**: World-template overlap — Resolved (out of scope note)
- 🔵 Suggestions (terms, source path, reverse order) — Resolved

### New Issues Introduced
- 🟡 **Testability**: Rolling-hour equivalence not checked at the window
  boundary — addressed after this pass: seeded timestamps must equal a
  `reserve()`'s, and the ledgers are compared one tick before and exactly
  at the hour.
- 🔵 **Testability**: No criterion that `reserve()` refuses after seeding —
  addressed: limit and limit − 1 criterion added.
- 🔵 **Testability**: Permanent tests vs one-off checks unclear —
  addressed: stated below the criteria.
- 🔵 **Testability**: Other callers only checked by "every test passes" —
  left as is; the boundary mutations target the two tests in scope.
- 🔵 **Clarity**: `listing = 2` arithmetic, test-helper referent, two-test
  framing — addressed.
- 🔵 **Clarity**: "An hour later" boundary — addressed with the
  boundary criterion.
- 🔵 **Dependency**: Ledger-format coupling, before-timing ordering,
  relationship roles — addressed in Dependencies and References.
- 🔵 **Dependency**: Interaction with a future xdist lane — not
  addressed; no such item exists.
- 🔵 **Scope**: Bulk-operation choice could grow the item — the default
  is fixed and the switching condition is now concrete.
- 🔵 **Completeness**: Source at a machine-local path — the Context
  carries the figures the item depends on.

### Assessment
One major and minor findings in pass 2, below the REVISE threshold, and
the major was then addressed. The work item is ready for planning.
