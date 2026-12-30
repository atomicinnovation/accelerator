---
type: "plan-review"
id: "2026-12-29-PP-1105-seed-the-request-limit-tests-ledger-in-one-write-review-1"
title: "Plan Review: Seed the Request-Limit Tests' Ledger in One Write Implementation Plan"
date: "2026-12-29T17:49:01+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-29-PP-1105-seed-the-request-limit-tests-ledger-in-one-write"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "standards", "performance"]
review_number: 1
review_pass: 2
tags: []
last_updated: "2026-12-29T17:58:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Seed the Request-Limit Tests' Ledger in One Write Implementation Plan

**Verdict:** COMMENT

The plan targets the real bottleneck with an algorithmic fix, keeps
production code untouched for well-evidenced reasons, and shares the
rehearsal as an immutable `int`. One major gap: nothing proves seeding
happens at the World's clock rather than at `NOW`. The rest is
vocabulary, a lost over-limit guard, a hand-copied environment
isolation, and measurement robustness. Plan is acceptable but could be
improved — see the major finding below.

### Cross-Cutting Themes

- **One operation, three names, and a second vocabulary** (flagged by:
  code-quality, standards) — `record_requests_made`, `made_requests` and
  `_seed_requests`; "ledger" beside the production term "record".
- **Ledger format known in three places** (flagged by: architecture,
  code-quality) — production, `_record_with`, the new helper.
- **Equivalence stated more strongly than tested** (flagged by:
  test-coverage, correctness) — the helper keeps expired entries that
  `reserve()` would prune.
- **State-home isolation copied by hand and checked manually** (flagged
  by: architecture, test-coverage).

### Tradeoff Analysis

- **Drift alarm vs format flexibility**: byte equality pins the exact
  `json.dumps` shape (architecture would prefer parsed-JSON equality).
  Parsed equality still pins the timestamps and keys; adopt it.

### Findings

#### Major

- 🟡 **Test Coverage**: World test cannot tell the World's clock from
  `NOW`
  **Location**: Phase 1, Changes Required #3
  A mutation seeding at `NOW` passes every test.

#### Minor

- 🔵 **Correctness**: Seeding no longer stops when it goes past the limit
  **Location**: Phase 1, Section 2
- 🔵 **Test Coverage**: Equivalence only proven for an empty ledger
  **Location**: Phase 1, #1 / Desired End State
- 🔵 **Test Coverage**: State-home isolation only checked manually
  **Location**: Phase 2, Manual Verification
- 🔵 **Architecture**: Module fixture copies the conftest's isolation by
  hand
  **Location**: Phase 2, Section 1
- 🔵 **Architecture**: Ledger format knowledge spreads to a third place
  **Location**: What We're NOT Doing
- 🔵 **Architecture**: World gains a second, unlocked writer and exposes
  the path
  **Location**: Phase 1, Section 4
- 🔵 **Code Quality**: `_seed_requests` becomes a pass-through with a
  second name
  **Location**: Phase 1, Change 5
- 🔵 **Code Quality**: `World.made_requests` reads like a query
  **Location**: Phase 1, Change 4
- 🔵 **Code Quality**: Literal file name although `RECORD_NAME` exists
  **Location**: Phase 1, Changes 1 and 4
- 🔵 **Standards**: "Ledger" beside the production term "record"
  **Location**: Phase 1, §2 and §4
- 🔵 **Standards**: One operation named three ways
  **Location**: Phase 1, §2, §4, §5
- 🔵 **Performance**: Three-run median fragile under load
  **Location**: Phase 2, Manual Verification

#### Suggestions

- 🔵 **Architecture**: Byte equality pins serialisation shape
- 🔵 **Code Quality**: Listing arithmetic repeated in both tests
- 🔵 **Code Quality / Standards**: World behaviour tested in the helper's
  module
- 🔵 **Code Quality**: Format hand-coded in three places (follow-up)
- 🔵 **Correctness**: "As reservations would" holds only with no expired
  request
- 🔵 **Test Coverage**: One-write property unguarded after the work
- 🔵 **Standards**: Direct `uv run pytest` where a mise entry exists
- 🔵 **Performance**: Name the push under test as the remaining cost

### Strengths

- ✅ Algorithmic fix for a quadratic setup, measured before and
  prototyped after.
- ✅ No production API added for a test-only need, with evidence.
- ✅ Helper with its own tests follows repo precedent.
- ✅ The module fixture returns an `int`, so no state is shared.
- ✅ Expiry and limit boundaries tested one tick and one request either
  side.
- ✅ Boundary mutations re-run to prove the tests still bite.

### Recommended Changes

1. **Seed after moving the World's clock** (addresses: World clock vs
   `NOW`).
2. **Restore the over-limit guard** in the World seam, with a test
   (addresses: seeding past the limit).
3. **Narrow the contract to counting, and test seeding over an expired
   entry; compare parsed JSON** (addresses: equivalence; byte equality).
4. **One name, production vocabulary**: `api_request_record.py`,
   `World.record_path` (private), `World.record_requests_made`, and the
   six `_seed_requests` sites call it directly (addresses: naming,
   vocabulary, pass-through, query-like name, `RECORD_NAME`).
5. **One definition of state-home isolation** shared by the autouse
   fixture and the module fixture (addresses: isolation copied, checked
   manually).
6. **Interleaved, five-run measurement with load recorded; mise for
   single-test runs; note the remaining cost and the format follow-up**
   (addresses: median fragility, mise convention, remaining cost, third
   format copy).

## Per-Lens Results

### Architecture

**Summary**: Sound; concerns are evolvability: format in three places,
hand-copied isolation, a second unlocked writer on `World`.
**Findings**: three minor, one suggestion (above).

### Code Quality

**Summary**: Small, readable, fits the code; minor naming and literal
issues.
**Findings**: three minor, three suggestions (above).

### Test Coverage

**Summary**: Proper TDD with boundary tests; the World's clock is
untested, the equivalence proof covers only an empty ledger, isolation
is manual.
**Findings**: one major, two minor, one suggestion (above).

### Correctness

**Summary**: Logic holds; the helper skips `reserve()`'s limit check and
pruning.
**Findings**: one minor, one suggestion (above).

### Standards

**Summary**: Follows test conventions; vocabulary diverges from
"record" and one operation has three names.
**Findings**: two minor, two suggestions (above).

### Performance

**Summary**: Targets the real bottleneck with margin; the measurement
protocol is fragile under load.
**Findings**: one minor, one suggestion (above).

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-29T17:58:00+00:00

**Verdict:** COMMENT

Lenses re-run: test-coverage, correctness, code-quality, standards.

### Previously Identified Issues
- 🟡 **Test Coverage**: World test cannot tell the World's clock from `NOW` — Resolved
- 🔵 **Correctness**: Seeding no longer stops past the limit — Resolved
- 🔵 **Test Coverage**: Equivalence only proven for an empty ledger — Resolved
- 🔵 **Test Coverage**: State-home isolation only checked manually — Partially resolved (helper tested; fixture's use accepted in What We're NOT Doing)
- 🔵 **Architecture**: Isolation copied by hand — Resolved
- 🔵 **Architecture**: Second unlocked writer exposes the path — Resolved (private path, documented)
- 🔵 **Code Quality / Standards**: Pass-through, three names, query-like name, "ledger" vocabulary, literal file name — Resolved
- 🔵 **Performance**: Fragile median — Resolved (interleaved, warmed, load recorded)
- 🔵 **Code Quality**: Listing arithmetic repeated — Still present (accepted; unchanged test arithmetic)

### New Issues Introduced
- 🔵 **Correctness / Code Quality**: A private `MonkeyPatch` in the autouse
  fixture would split `XDG_STATE_HOME` across two undo stacks and leak a
  stale value — addressed: `isolated_state_home` now takes the caller's
  `MonkeyPatch`.
- 🔵 **Test Coverage**: Admitting side of the World guard untested —
  addressed with a test up to the limit.
- 🔵 **Code Quality**: Method and function share a name — addressed by
  importing the module.
- 🔵 **Standards**: `test_api_request_record.py` reads as the production
  class's tests — addressed: renamed `requests_made.py` /
  `test_requests_made.py`.
- 🔵 **Correctness**: Three-run vs five-run wording — addressed: three
  runs everywhere, matching the work item.

### Assessment
No major findings in pass 2, and its new minors were addressed in the
plan. The plan is ready for implementation.
