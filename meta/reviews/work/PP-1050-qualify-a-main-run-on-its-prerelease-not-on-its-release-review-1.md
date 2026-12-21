---
type: "work-item-review"
id: "PP-1050-qualify-a-main-run-on-its-prerelease-not-on-its-release-review-1"
title: "Work Item Review: Qualify a main run on its prerelease, not on its release approval"
date: "2026-12-21T09:11:55+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
target: "work-item:PP-1050"
work_item_id: "PP-1050"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 3
tags: []
last_updated: "2026-12-21T09:17:08+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Qualify a main run on its prerelease, not on its release approval

**Verdict:** REVISE

A well-structured, single-purpose bug report with a concrete reproduction,
named evidence runs and a settled D81 interaction. Its main weakness is the
edge of the new rule. Three phrasings of which jobs count did not
obviously agree, it never said how required jobs relate to judged jobs,
and "green" was undefined for a single job. Its acceptance criteria also
missed a red upstream judged job and rested on live runs whose state will
expire.

### Cross-Cutting Themes

- **Boundary of the judged set** (flagged by: clarity, scope) — "up to and
  including the prerelease", the needs closure and the named four-job
  exclusion list do not say what happens to jobs outside both, such as
  `ci-passed` and `check-measure-harness`.
- **Required jobs versus judged jobs** (flagged by: clarity, completeness,
  dependency) — the relation between the gate's required set (D83) and
  the prerelease's needs closure was unstated.
- **Critical-path stability scoped only in an AC** (flagged by: scope,
  completeness) — the Requirements never mention the critical path.
- **Live evidence runs expire** (flagged by: testability, dependency) —
  the 30-day approval timeout ends the waiting state the headline
  criterion relies on.
- **No-prerelease fallback untested** (flagged by: scope, testability).

### Findings

#### Major

- 🟡 **Testability**: No criterion covers a non-prerelease judged job going red
  **Location**: Acceptance Criteria
  An implementation that checked only the prerelease's own conclusion would pass every criterion.
- 🟡 **Testability**: Headline criterion relies on a live run whose state will change
  **Location**: Acceptance Criteria
  GitHub fails the approval after 30 days; anchor to saved provisional copies and name all four runs.
- 🟡 **Clarity**: The split between judged, ignored and other jobs is described three ways
  **Location**: Requirements
  Jobs neither in the closure nor in the named gated list are unaddressed. (Scope raised the same point as minor.)
- 🟡 **Clarity**: How required jobs and the required-checks gate relate to judged jobs is undefined
  **Location**: Requirements
  The gate's needs and the prerelease's closure are different sets. (Completeness raised the same point as minor.)
- 🟡 **Testability**: "Green" is undefined for a single job, so skipped judged jobs are ambiguous
  **Location**: Requirements
  State which job conclusions count as green.
- 🟡 **Dependency**: Sibling items that restructure the prerelease or release jobs can silently undo the fix
  **Location**: Assumptions
  PP-1026, PP-1023, PP-1019 and PP-1033 touch the jobs this rule keys on.

#### Minor

- 🔵 **Scope / Completeness**: Critical-path stability asserted in an AC but not in Requirements
  **Location**: Acceptance Criteria
- 🔵 **Completeness**: Reproduction does not name the tool invocation or which copy to read
  **Location**: Requirements
- 🔵 **Dependency**: Direct consumers of main-run qualification (PP-1036, PP-1046) not named
  **Location**: Dependencies
- 🔵 **Dependency**: Evidence runs depend on GitHub's 30-day approval timeout
  **Location**: Acceptance Criteria
- 🔵 **Dependency**: Refines PP-1020's D83 without recording the decision-log update
  **Location**: Technical Notes
  Partly mistaken: the gated jobs are not needs of `CI passed`, so D83 is not narrowed. The decision-log point stands.
- 🔵 **Clarity**: Claims to apply the epic's definition but reinterprets its "ended green" clause
  **Location**: Summary
- 🔵 **Clarity**: Item-specific terms used without definition ("record-only", required-checks gate, "option A")
  **Location**: Requirements
- 🔵 **Testability**: Two kept reasons (no CPU count, no gate) have no criterion
  **Location**: Acceptance Criteria
- 🔵 **Testability / Scope**: Fallback behaviours in Assumptions have no criteria
  **Location**: Assumptions
- 🔵 **Testability**: Red-result criterion does not say whether other reasons may appear
  **Location**: Acceptance Criteria

#### Suggestions

- 🔵 **Clarity**: "The five qualifying main runs its baseline needs" cannot be traced to PP-1027
  **Location**: Context
- 🔵 **Testability**: Equality criterion needs a stated fixture source and the approved case
  **Location**: Acceptance Criteria

### Strengths

- ✅ Complete bug reproduction: named run, action, expected and actual outcome with exact reason text.
- ✅ The central term "judged jobs" is defined before use; jobs are named by key and display name.
- ✅ The D81 interaction is settled ahead of implementation, with the record schema unchanged.
- ✅ Rejected alternatives are recorded, explaining where the boundary sits.
- ✅ Concrete regression guards: pull-request fixtures unchanged, 140/140 offline with 0 requests, byte-for-byte rebuilds.
- ✅ "Blocked by: none" is accurate; the PP-1027 coupling matches the epic's ordering note.

### Recommended Changes

1. **Define the judged set by one rule and name everything outside it**
   (addresses: three descriptions of the split; boundary defined twice).
   Judged = the prerelease's needs closure; every other job is unjudged,
   with `ci-passed` and `check-measure-harness` named. Record that this
   drops one CPU reason, for the macOS harness lane.
2. **State how the required-job and gate reasons relate to the judged set**
   (addresses: required vs judged; D83). They keep ranging over the
   gate's needs, all of which are judged jobs in `main.yml` today.
3. **Define "green" per job** (addresses: green undefined) as `success`
   only, with a judged job missing from the listing not green.
4. **Add criteria** for a red upstream judged job, the no-CPU-count and
   no-gate reasons, the no-prerelease fallback, workflow-kind fixtures,
   exact reasons for the prerelease case, and the approved resolution.
5. **Anchor the headline criterion to saved provisional copies of all four
   evidence runs**, and note the 30-day expiry in Dependencies.
6. **Name the coupled sibling items and the consumers** in Dependencies.
7. **Move critical-path stability into Requirements**, name the reproduction
   command, state the epic reading of "ended green", drop the untraceable
   "five" and the undefined "record-only" and "option A".

## Per-Lens Results

### Clarity

**Summary**: Mostly clear, with exact referents and a defined central
term; the ambiguities sit in the job partition, the relation of required
jobs to judged jobs, and a quiet reinterpretation of the epic's "ended
green".

**Findings**: major — the split between judged, ignored and other jobs is
described three ways; major — how required jobs relate to judged jobs is
undefined; minor — reinterprets the epic's "ended green"; minor — terms
used without definition; suggestion — the count of five main runs cannot
be traced.

### Completeness

**Summary**: Every section present and substantive; the gaps are the
reproduction's invocation, critical-path stability missing from
Requirements, and D83's interaction.

**Findings**: minor — the reproduction does not name the tool invocation
or copy; minor — critical-path stability is not in Requirements; minor —
the required/judged relation is not stated.

### Dependency

**Summary**: Main coupling to PP-1027 captured and "Blocked by: none"
accurate; it misses the coupled sibling items, direct consumers, the
external approval timeout and the decision-log update.

**Findings**: major — sibling items restructuring prerelease/release can
undo the fix; minor — PP-1036 and PP-1046 not named; minor — evidence
runs depend on the 30-day timeout; minor — the D83 decision-log update is
not recorded.

### Scope

**Summary**: A single coherent bug fix within one component, with explicit
out-of-scope areas; minor boundary points only.

**Findings**: minor — the boundary is defined twice; minor — critical-path
stability is not scoped in Requirements; suggestion — the no-prerelease
fallback overlaps "prerelease did not run".

### Testability

**Summary**: Testable with a concrete reproduction and observable
outcomes; the gaps sit at the edges of the new rule.

**Findings**: major — no criterion for a red upstream judged job; major —
"green" is undefined per job; major — the headline criterion rests on a
live run; minor — two kept reasons have no criterion; minor — fallback
behaviours have no criteria; minor — the red-result criterion's exact
reasons are unstated; suggestion — the equality criterion's fixture
source and the approved case.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-21

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Testability**: No criterion covers a non-prerelease judged job going red — Resolved
- 🟡 **Testability**: Headline criterion relies on a live run — Partially resolved (copies' durability unstated)
- 🟡 **Clarity**: Split between judged, ignored and other jobs — Resolved
- 🟡 **Clarity**: Required jobs versus judged jobs — Resolved (a residual minor on which rule wins)
- 🟡 **Testability**: "Green" undefined per job — Resolved
- 🟡 **Dependency**: Sibling items can undo the fix — Partially resolved (PP-1035 missing)
- 🔵 Minor and suggestion findings from pass 1 — Resolved, except the decision-log referent

### New Issues Introduced
- 🟡 **Dependency**: PP-1035 (stop re-running suites on main) missing from the coupled items
- 🟡 **Completeness**: Saving the evidence runs' provisional copies is required but never assigned
- 🟡 **Testability**: The required-job criterion's "same reason it gives today" conflicts with the not-green rule
- 🟡 **Testability**: The provisional copies' location and durability are unstated
- 🔵 **Dependency**: Coupled items not in `relates_to`; PP-1046 wrongly named as a consumer
- 🔵 **Clarity**: Which rule wins for a required job that is not judged; decision-log referent; Intel macOS leg; critical-path main-run test; CPU state in the "exactly" criterion; "green main run" wording; tool shorthand
- 🔵 **Testability**: Schema invariants lack a criterion; rejected/timed-out conclusions; the transitive case needs a synthetic workflow
- 🔵 **Scope**: Copy capture has its own deadline; kind `bug` (kept: the coordinator framed it as a bug)

### Assessment
Fixed in the work item: PP-1035 coupled; PP-1046 reworded and coupled items added to `relates_to`; preserving the provisional copies (in a copies root the tool never writes to) is the first step; exact reason lists given; the judged jobs and the Intel leg named; the critical-path selection is explicitly out of scope; the decision's home named; the remaining terms glossed.

## Re-Review (Pass 3) — 2026-12-21

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Dependency**: PP-1035 missing from coupled items — Resolved
- 🟡 **Completeness**: Saving the provisional copies unassigned — Resolved (the first step, before any other work)
- 🟡 **Testability**: Required-job criterion conflicts with the not-green rule — Resolved (exact reason lists)
- 🟡 **Testability**: Provisional copies' location and durability — Partially resolved (kept with PP-1029's reference runs; exact path left to the plan)

### New Issues Introduced
- 🔵 **Dependency**: Coupled items do not carry the constraint on their side; widen the coupled list (fixed: PP-1042, PP-1016 and PP-1030 added)
- 🔵 **Testability**: A missing non-required judged job; the CPU precondition on the exact-reasons criterion; the byte-for-byte criterion's code version; each unjudged job covered (all fixed)
- 🔵 **Completeness**: Exact reproduction invocation and copy layout; PP-1046 missing from `relates_to` (the latter fixed)
- 🔵 **Testability**: The Decision Log requirement has no criterion (left as a requirement)

### Assessment
Ready for planning. The remaining minors are for the plan: the exact command forms, the preserved root's path, and reciprocal notes on the coupled items.
