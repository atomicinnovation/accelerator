---
type: "work-item-review"
id: "PP-1108-run-the-build-system-unit-tests-across-pytest-xdist-workers-review-1"
title: "Work Item Review: Run the build-system unit tests across pytest-xdist workers"
date: "2026-12-29T17:40:00+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
parent: "work-item:PP-1041"
target: "work-item:PP-1108"
work_item_id: "PP-1108"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 3
tags: []
last_updated: "2026-12-29T17:45:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Run the build-system unit tests across pytest-xdist workers

**Verdict:** REVISE

The item is one coherent, well-evidenced task with concrete Given/When/Then
criteria that delegate the saving to the existing decision rule. It falls
short on four majors: Requirement 3 and the Assumptions disagreed on which
remedies are allowed, the worker-count choice had no criterion, the
weakening ban was checked only inside `tests/unit/tasks/`, and one run per
environment could not show order- and contention-dependent tests fixed.

### Cross-Cutting Themes

- **The merge watch** (flagged by: scope, completeness, dependency,
  testability) — named in Requirement 5 but outside the repository, with no
  criterion and no dependency entry.
- **Worker-count choice** (flagged by: scope, completeness, testability,
  clarity) — no candidates, no method, no record, and a hedge between one
  count and per-OS counts.
- **User decisions as blockers** (flagged by: dependency, completeness,
  clarity) — the gate-change question and the reserved remedies were not
  scheduled before the experiment.

### Findings

#### Major

- 🟡 **Clarity**: Requirement 3's "fix it" mandate conflicts with the Assumptions' user-gated remedies
  **Location**: Requirements
  Requirement 3 banned moving outright while the Assumptions allowed it with the user's decision; every fix of a timing-bound test was gated.
- 🟡 **Testability**: Worker-count selection from measurement has no acceptance criterion
  **Location**: Requirements
  Requirement 2 could be claimed met with no evidence.
- 🟡 **Testability**: Ban on weakening tests is only checked inside `tests/unit/tasks/`
  **Location**: Acceptance Criteria
  Retries through `addopts`, `xdist_group` and widened bounds escaped the check.
- 🟡 **Testability**: One run per environment cannot show order- and contention-dependent tests are fixed
  **Location**: Acceptance Criteria
  Distribution varies run to run; a single green run can hide intermittent failures.

#### Minor

- 🔵 **Scope**: Test-isolation fixing in Requirement 3 has no upper bound
  **Location**: Requirements
- 🔵 **Scope / Completeness / Testability / Dependency**: The merge watch in Requirement 5 has no criterion and no dependency entry
  **Location**: Requirements
- 🔵 **Completeness**: No stated method for choosing the worker count and distribution mode
  **Location**: Requirements
- 🔵 **Completeness**: The unresolved gate-change question leaves the ledger criteria possibly incomplete
  **Location**: Open Questions
- 🔵 **Testability**: Failing-test reporting criterion does not say how the failing run is produced
  **Location**: Acceptance Criteria
- 🔵 **Dependency**: No ordering stated with PP-1083
  **Location**: Dependencies
- 🔵 **Dependency**: Pending user decisions not recorded as conditional blockers
  **Location**: Open Questions
- 🔵 **Dependency**: Tools inferring per-test durations from line gaps not named
  **Location**: Technical Notes
- 🔵 **Clarity**: Requirement 1's single count hedged by an Assumption
  **Location**: Requirements
- 🔵 **Clarity**: Ambiguous "Its other lanes", and the lane count did not match
  **Location**: Context
- 🔵 **Clarity**: Unclear run scope and serial reference in the node-ID criterion
  **Location**: Acceptance Criteria
- 🔵 **Clarity**: "the number of tests it names" has unclear referents
  **Location**: Acceptance Criteria
- 🔵 **Clarity**: Unidentified "the request that raised it"
  **Location**: Open Questions

#### Suggestions

- 🔵 **Scope**: Worker-count selection is an embedded measurement step
- 🔵 **Completeness**: Primary source at a user-local path
- 🔵 **Testability**: Ledger ordering criterion could name its evidence
- 🔵 **Dependency**: Closing waits on 8 qualifying post-merge runs
- 🔵 **Clarity**: Project jargon used without definition; Summary terms resolved only later

### Strengths

- ✅ One coherent slice of PP-1041, with explicit out-of-scope boundaries.
- ✅ Node-ID set equality against a serial run is a precise identity check.
- ✅ The saving is judged by the existing decision rule, not a subjective "faster".
- ✅ The filter criterion covers both a selecting and an empty expression.
- ✅ Dependencies name each prerequisite's state and the in-flight sibling work.
- ✅ Technical Notes point to the exact lane, reader, pin test and stateful files.

### Recommended Changes

1. **Align Requirement 3 with the Assumptions** (addresses: Requirement 3's mandate conflict, isolation bound) — allow only isolation fixes that leave assertions unchanged; reserve every scheduling or assertion change for the user, and make hitting one a blocker.
2. **Name the worker-count candidates and method, with a criterion** (addresses: worker-count criterion, method, embedded measurement, Requirement 1 hedge).
3. **Widen the weakening check to the whole diff** (addresses: ban only checked in tests).
4. **State the stability evidence** (addresses: one run per environment) — every candidate repetition plus repeated local runs.
5. **Move the merge watch to Dependencies as an external consumer** (addresses: the merge-watch findings).
6. **Schedule user decisions and PP-1083 ordering in Dependencies** (addresses: dependency findings, gate-change ledger gap).
7. **Tighten the identity and failing-test criteria** (addresses: clarity referents, failing-run setup, ledger ordering evidence).

## Per-Lens Results

### Clarity

**Summary**: Precise and well grounded; main problem the Requirement 3 / Assumptions conflict, plus loose referents and undefined jargon.

**Findings**: 1 major, 5 minor, 2 suggestions (listed above).

### Completeness

**Summary**: Structurally very complete; gaps in the worker-count method, the merge-watch criterion, the gate-change contingency and a user-local source path.

**Findings**: 3 minor, 1 suggestion (listed above).

### Dependency

**Summary**: Upstream items well mapped; gaps in the external merge watch, PP-1083 ordering, user decisions as blockers, duration-reading tools and the post-merge wait.

**Findings**: 4 minor, 1 suggestion (listed above).

### Scope

**Summary**: One coherent unit; unbounded isolation fixing and a merge-watch boundary mismatch.

**Findings**: 2 minor, 1 suggestion (listed above).

### Testability

**Summary**: Mostly verifiable; coverage gaps in worker-count choice, the weakening check's reach and stability evidence.

**Findings**: 3 major, 2 minor, 1 suggestion (listed above).

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-29

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Clarity**: Requirement 3's mandate conflicts with the Assumptions — Resolved
- 🟡 **Testability**: Worker-count selection has no criterion — Partially resolved (no rule across speed classes or ties)
- 🟡 **Testability**: Weakening ban checked only in `tests/unit/tasks/` — Partially resolved (list narrower than Requirement 3)
- 🟡 **Testability**: One run per environment — Partially resolved (known serial flakes not addressed)
- 🔵 Merge watch, PP-1083 ordering, user decisions as blockers, failing-run setup, referents, jargon — Resolved

### New Issues Introduced
- 🟡 **Dependency**: PP-1083 gates the experiment but was not listed as a blocker
- 🟡 **Scope**: Zero-failure criterion pulls a pre-existing serial flake into scope
- 🟡 **Clarity**: Worker-count rule ambiguous about which median, and against the accepted verdict
- 🔵 Distribution mode unspecified; sibling PP-1041 slices; parallel-safety contract unrecorded; post-merge criterion outcome-blind; relates_to and References disagree

### Assessment
Fixed in the item: eligibility-first worker-count rule, `--dist load` fixed with other modes reserved, the full banned list, known flakes rejecting a slug with PP-1024 named and the prerequisite question passed back, PP-1083 in `blocked_by` scoped to the first push, a sibling-slice merge freeze, a README requirement, and the post-merge close rule stated.

## Re-Review (Pass 3) — 2026-12-29

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Testability**: Worker-count rule across classes and ties — Resolved
- 🟡 **Testability**: Diff list narrower than Requirement 3 — Resolved
- 🟡 **Testability / Scope**: Known serial flakes — Resolved (rejected per the decision rule; PP-1024 prerequisite passed back)
- 🟡 **Dependency**: PP-1083 not a blocker — Resolved
- 🟡 **Clarity**: Which median — Resolved

### New Issues Introduced
- 🟡 **Clarity**: The invariance criteria contradicted the lane-command pin and the added fixture-log test — fixed after this pass (the pin is exempt; added tests are excluded from the identity comparison)
- 🔵 Baseline-arm flakes in the identity comparison, one-eligible-count case, the serial command, per-OS post-merge window, the merge-watch actor and evidence, a README criterion, confounders in the post-merge window — fixed after this pass
- 🔵 The source analysis stays outside the repository; conditional pass-backs sit in Dependencies rather than Open Questions — left as is

### Assessment
One major, below the REVISE threshold of two, and it was fixed. The item is ready for planning; the user decisions it names are listed in Dependencies and Open Questions.
