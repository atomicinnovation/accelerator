---
type: "work-item-review"
id: "PP-1114-stop-mid-lane-chromium-cold-starts-failing-the-design-review-1"
title: "Work Item Review: Stop mid-lane Chromium cold starts failing the design-automation integration tests on macOS"
date: "2026-12-29T23:22:03+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
parent: "work-item:PP-1024"
target: "work-item:PP-1114"
work_item_id: "PP-1114"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 3
tags: []
last_updated: "2026-12-29T23:28:11+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Stop mid-lane Chromium cold starts failing the design-automation integration tests on macOS

**Verdict:** REVISE

The item is a well-evidenced bug with a clear reproduction, defined terms
and explicit scope boundaries, and it splits cleanly from PP-1080. Its gaps
sit between requirements and criteria: the cold-start bound is not tied to
evidence unless a budget is "raised", coverage of every daemon test and the
README are unchecked, the post-merge check counts only one phase, and the
warm-up's unit (per lane or per file) is described inconsistently. On the
dependency side, PP-1022's macOS experiment gate is not recorded.

### Cross-Cutting Themes

- **The cold-start bound is underdefined** (flagged by: clarity,
  testability) — what the bound measures, whether incomplete launches count
  toward it, and whether the evidence rule applies when the fix does not
  "raise" a budget.
- **The sibling time-injection item has no identifier** (flagged by:
  clarity, completeness, dependency).
- **Contention from release-guard / PP-1022 is not named** (flagged by:
  dependency, testability).

### Findings

#### Major

- 🟡 **Clarity**: Warm-up coverage described inconsistently: per runner vs per file
  **Location**: Summary / Context / Requirements (Out of scope)
  The Summary reads as one warm-up per runner, the mid-lane definition and Out of scope as one per file.
- 🟡 **Clarity**: Budget rule says 'largest completed' cold start, then counts incomplete ones
  **Location**: Acceptance Criteria
  The two sentences of the budget criterion give different minimum bounds.
- 🟡 **Dependency**: PP-1022's macOS experiments are gated on this flake but Blocks is 'none'
  **Location**: Dependencies
  PP-1080's plan records that PP-1022's next macOS experiment waits on this flake's fix.
- 🟡 **Testability**: No criterion verifies Requirement 3's 'every daemon test in both suites' coverage
  **Location**: Acceptance Criteria
  A fix applied to only the two failing tests would pass every criterion.
- 🟡 **Testability**: Post-merge check counts only cold-start failures
  **Location**: Acceptance Criteria
  A fix that moves the failure into another phase would pass it.

#### Minor

- 🔵 **Clarity**: 'The stated bound' is not tied to the existing budgets
  **Location**: Requirements
- 🔵 **Clarity**: 'The coordinator' and 'merge watch' are undefined
  **Location**: Context (Watch list)
- 🔵 **Clarity**: Sibling item referenced without an identifier
  **Location**: Out of scope / Dependencies
- 🔵 **Clarity**: 'First operation budget' used without definition
  **Location**: Open Questions
- 🔵 **Clarity**: The 302 ms case and the '13 to 26+ s' figure need decoding
  **Location**: Context
- 🔵 **Completeness**: Primary source has no locatable reference
  **Location**: References
- 🔵 **Completeness**: Sibling item missing from frontmatter
  **Location**: Frontmatter: relates_to
- 🔵 **Dependency**: Release-guard contention (PP-1022) not named as a coupling
  **Location**: Acceptance Criteria
- 🔵 **Dependency**: PP-1080's closure relies on this item; reverse coupling not noted
  **Location**: Dependencies
- 🔵 **Scope**: Candidate fixes differ widely in size
  **Location**: Open Questions
- 🔵 **Scope**: 'Within the lane' vs 'job scheduling' unclear for overlap reduction
  **Location**: Requirements
- 🔵 **Testability**: Budget-evidence criterion doesn't define its sample or trigger
  **Location**: Acceptance Criteria
- 🔵 **Testability**: Requirement 1's bound has no minimum unless AC3 applies
  **Location**: Requirements
- 🔵 **Testability**: README half of Requirement 1 has no criterion
  **Location**: Acceptance Criteria
- 🔵 **Testability**: AC1 doesn't require the test to be mid-lane after a warm-up
  **Location**: Acceptance Criteria

#### Suggestions

- 🔵 **Clarity**: Shifting names for the two test files and the new test
- 🔵 **Completeness**: No on-demand reproduction stated
- 🔵 **Dependency**: Sibling time-injection item lacks an identifier
- 🔵 **Scope**: Post-merge observation keeps the item open after delivery
- 🔵 **Testability**: Give the observed failure rate

### Strengths

- ✅ Complete reproduction: run, job, test, timeout and verbatim error for every occurrence, with the log excerpts kept against retention.
- ✅ Terms defined up front; out-of-scope boundaries name where each excluded concern goes.
- ✅ The red/green criterion uses CPU-independent timing bounds, and the never-finishing case keeps PP-1080's diagnosability.
- ✅ The split from PP-1080 is justified by PP-1080's own post-merge classification.

### Recommended Changes

1. **Define the cold-start bound and apply the evidence rule to it whatever the fix** (addresses: stated bound, budget rule, sample/trigger, no minimum).
2. **Add criteria for coverage of every daemon test and for the README** (addresses: Requirement 3 coverage, README half).
3. **Count every phase in the post-merge check** (addresses: post-merge phase).
4. **Unify the warm-up unit and the mid-lane definition; require the regression test be mid-lane after a warm-up** (addresses: warm-up coverage, AC1 precondition).
5. **Record PP-1022's gate, release-guard contention, PP-1080's reverse coupling and the sibling draft's ID** (addresses: dependency findings, sibling ID).
6. **Define the coordinator and the merge watch, the first operation budget, and the 302 ms arithmetic; state on-demand reproduction and the in-lane boundary** (addresses: remaining minors).

## Per-Lens Results

### Clarity

**Summary**: Mostly precise, with defined terms and exact log excerpts; gaps are internal tensions over the warm-up's unit and incomplete launches, and a few unresolved referents.

**Findings**: two major (warm-up unit; budget rule), five minor, one suggestion, as listed above.

### Completeness

**Summary**: Well-populated bug item; all sections present. Small gaps: two sources not locatable, a sibling missing from relates_to.

**Findings**: two minor, one suggestion, as listed above.

### Dependency

**Summary**: Upstream lineage well mapped; the downstream gate on PP-1022 and release-guard contention are missing.

**Findings**: one major (PP-1022 gate), two minor, one suggestion, as listed above.

### Scope

**Summary**: One coherent failure mode with explicit boundaries; small concerns over fix size and the lane/scheduling line.

**Findings**: two minor, one suggestion, as listed above.

### Testability

**Summary**: Strong on verification; gaps between requirements and criteria (coverage, README, bound sample) and a post-merge check that counts one phase.

**Findings**: two major (coverage; post-merge phase), four minor, one suggestion, as listed above.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-29T23:28:11+00:00

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Clarity**: Warm-up coverage per runner vs per file — Resolved
- 🟡 **Clarity**: Budget rule 'largest completed' vs incomplete — Resolved
- 🟡 **Dependency**: PP-1022 gate not recorded — Resolved
- 🟡 **Testability**: Requirement 3 coverage unchecked — Resolved
- 🟡 **Testability**: Post-merge counts only cold-start — Resolved
- 🔵 All pass-1 minors — Resolved, except the sibling draft in relates_to (kept in the body: a typed ref to a draft outside this corpus fails validation) and the failure rate (stated as unknown)

### New Issues Introduced
- 🟡 **Testability**: AC1 ruled out only a cold-start failure, not other failures of the slow test
- 🟡 **Testability / Clarity**: Out of scope exempted the first test while Requirement 3 and AC3 covered every test
- 🟡 **Clarity**: A bound of at least 31.7 s inside each test's timeout forces raising timeouts, while the fix was presented as open
- 🔵 **Testability**: Evidence jobs not said to run pre-fix code
- 🔵 **Clarity / Dependency**: incomplete launches counted as launch-only; 'current' deadline; 'listed' twice; operation budget; 'the user'; merge-watch list not under External; PP-1022 gate not in Open Questions

### Assessment
Revised: AC1 phrased positively; the first test is subject to the bound; Requirement 1 says which timeout the bound sits inside; evidence is pre-fix code; the floor is stated as 31749 ms; the remaining minors were addressed.

## Re-Review (Pass 3) — 2026-12-29T23:28:11+00:00

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Testability**: AC1 only ruled out a cold-start failure — Resolved
- 🟡 **Clarity**: First test out of scope vs every test — Resolved
- 🟡 **Clarity**: Bound inside each test's timeout — Resolved
- 🔵 **Testability**: Evidence pre- or post-fix — Resolved

### New Issues Introduced
- 🔵 **Clarity**: Requirement 1's guarantee framed as mid-lane only — addressed after the pass
- 🔵 **Clarity**: 'its node --test timeout' ambiguous under a hook-based fix — addressed after the pass
- 🔵 **Clarity**: pull-request jobs only loosely run main's code — addressed after the pass
- 🔵 **Testability**: post-merge exclusion left the count of 20 open — addressed after the pass
- 🔵 **Testability**: 'the time its commands need' has no measure — left for planning

### Assessment
No major or critical findings remain. The work item is ready for planning.
