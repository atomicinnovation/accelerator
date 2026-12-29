---
type: "work-item-review"
id: "PP-1111-dependency-pinning-convention-for-the-build-tooling-review-1"
title: "Work Item Review: Dependency-pinning convention for the build tooling"
date: "2026-12-29T23:06:42+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
target: "work-item:PP-1111"
work_item_id: "PP-1111"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 3
tags: []
last_updated: "2026-12-29T23:11:28+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Dependency-pinning convention for the build tooling

**Verdict:** REVISE

The item states the problem concretely and writes the convention out as five
numbered rules that the Requirements and Acceptance Criteria refer back to.
Its weak points are where the rules combine: the rewrite requirement reads as
overriding the exact-pin exception, the update-approval rule is ambiguous for
`0.x` packages, two criteria depend on history or external events no verifier
can produce on demand, and the lock-stability requirement has no criterion.

### Cross-Cutting Themes

- **The update mechanism is under-specified** (flagged by: scope, dependency,
  testability, clarity) — it waits on an open choice, needs GitHub-side
  setup the item does not name, may reach Cargo and npm manifests, and its
  criterion waits on an upstream release.
- **"Tested" has two readings** (flagged by: testability, clarity) — the
  criterion accepts any version once run against; the Drafting Notes mean
  the locked version when the floor is set.
- **Lock stability and the pyyaml duplicate have no criterion** (flagged by:
  completeness, testability, clarity).
- **`mise.toml` coverage is inconsistent** between Assumptions and Open
  Questions (flagged by: completeness, scope, clarity, dependency).

### Findings

#### Major

- 🟡 **Clarity**: Blanket rewrite requirement contradicts the exact-pin exception
  **Location**: Requirements
  "Rewrite every requirement" sits next to "keep an exact pin under rule 3".
- 🟡 **Clarity**: "Known to work with" conflicts with a ceiling that admits untested versions
  **Location**: Context
  The ceiling admits future releases nobody has tested, so what the range asserts reads two ways.
- 🟡 **Clarity**: Minor/major approval rule is ambiguous for 0.x packages and patch updates
  **Location**: Context
  A `0.13 → 0.14` bump is "minor" but crosses the ceiling.
- 🟡 **Testability**: Floor criterion depends on history no verifier can recover
  **Location**: Acceptance Criteria
  "A version the suite has run against" has no artefact behind it.
- 🟡 **Testability**: No acceptance criterion checks that the locked versions stay the same
  **Location**: Requirements
- 🟡 **Testability**: Update-mechanism criterion waits on an external event and assumes an unresolved choice
  **Location**: Acceptance Criteria
- 🟡 **Scope**: Update-mechanism adoption is a separable concern bundled into the task
  **Location**: Requirements
- 🟡 **Dependency**: Update-mechanism setup needs GitHub admin actions that are not captured
  **Location**: Requirements

#### Minor

- 🔵 **Completeness**: Lock-stability requirement has no corresponding acceptance criterion
  **Location**: Acceptance Criteria
- 🔵 **Completeness / Testability / Clarity**: pyyaml duplication and prerelease behaviour have no outcome or criterion
  **Location**: Technical Notes
- 🔵 **Completeness / Scope / Clarity**: Assumptions and Open Questions disagree on `mise.toml` coverage
  **Location**: Assumptions
- 🔵 **Clarity**: AC3's "a version the suite has run against" is weaker than the Drafting Notes definition
  **Location**: Acceptance Criteria
- 🔵 **Clarity**: "Deliberate change" allowance is in tension with the out-of-scope note on updates
  **Location**: Requirements
- 🔵 **Clarity**: "Security review" and "security requirement" are different terms
  **Location**: Context
- 🔵 **Testability**: Whether an exact-pin reason is good enough is left to judgement
  **Location**: Acceptance Criteria
- 🔵 **Testability**: "A message naming the drift" has no defined pass condition
  **Location**: Acceptance Criteria
- 🔵 **Scope**: Summary scope does not match Requirements and Acceptance Criteria
  **Location**: Summary
- 🔵 **Dependency**: PP-1104 is an ordering constraint but is recorded only as Related
  **Location**: Dependencies
- 🔵 **Dependency**: Update bot may reach Cargo and npm manifests owned by other components
  **Location**: Assumptions

#### Suggestions

- 🔵 **Completeness / Clarity**: Documentation location is left implicit
  **Location**: Requirements
- 🔵 **Scope / Testability**: Mechanical enforcement of rules 2 and 3 is undecided scope
  **Location**: Open Questions
- 🔵 **Scope**: CI drift check could ship independently ahead of the rewrite
  **Location**: Requirements
- 🔵 **Dependency**: The drift check must land before automerge is enabled
  **Location**: Open Questions

### Strengths

- ✅ Context names every current declaration style with a concrete example.
- ✅ The convention is numbered and later sections cite rules by number.
- ✅ The drift mechanism (`uv run --frozen` does not check the lock against
  `pyproject.toml`) is stated precisely, with candidate fixes.
- ✅ Clear out-of-scope lines: Cargo and npm manifests, and version updates.
- ✅ The relationship to PP-1104 is explicit and the dangling-link choice is explained.

### Recommended Changes

1. **Scope the rewrite to requirements not kept as exact pins** (addresses:
   blanket rewrite contradiction).
2. **Say what a range asserts** — the floor is tested, the ceiling is where
   compatibility stops being assumed (addresses: "known to work with").
3. **Classify updates by whether they stay inside the declared range**
   (addresses: 0.x approval ambiguity).
4. **Restate the floor criterion against `uv.lock`** and add a
   lock-stability criterion with a named record (addresses: floor history,
   lock stability, deliberate-change tension).
5. **Make the update-mechanism criterion checkable on demand**, scope it to
   `pyproject.toml`/`uv.lock`, and name its GitHub-side prerequisites
   and its order after the drift check (addresses: update-mechanism findings).
6. **Settle pyyaml, prerelease, `mise.toml`, security wording and the drift
   message** (addresses: the minor findings).

## Per-Lens Results

### Clarity

**Summary**: Terms are concrete; the gaps are in how the rules combine
(rewrite vs exact pins, "known to work with" vs ceiling, 0.x approvals,
"tested"), plus `mise.toml` coverage and the unnamed documentation location.

**Findings**: three major (rewrite vs exception; ceiling vs "known";
0.x approvals), five minor (AC3 wording; `mise.toml`; doc location;
deliberate change; security wording), one suggestion (pyyaml/prerelease
outcomes).

### Completeness

**Summary**: Well populated; small gaps where Requirements or Technical
Notes have no matching criterion.

**Findings**: three minor (lock stability; pyyaml; `mise.toml`), one
suggestion (doc location).

### Dependency

**Summary**: Names PP-1104 but understates it; the update mechanism's
GitHub-side prerequisites are uncaptured.

**Findings**: one major (GitHub admin setup), two minor (PP-1104 ordering;
bot reach into Cargo/npm), one suggestion (drift check before automerge).

### Scope

**Summary**: Coherent core; the update mechanism is separable and the
Summary omits it.

**Findings**: one major (update mechanism bundled), two minor (Summary
mismatch; `mise.toml` via open question), two suggestions (conformance test
undecided; drift check could land first).

### Testability

**Summary**: Most criteria are checkable; the floor, lock-stability and
update-mechanism criteria are not.

**Findings**: three major (floor history; lock stability; update mechanism),
three minor (exact-pin reason; pyyaml/prerelease; drift message), one
suggestion (conformance test).

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-29

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Clarity**: Blanket rewrite requirement contradicts the exact-pin exception — Resolved
- 🟡 **Clarity**: "Known to work with" vs ceiling — Partially resolved
- 🟡 **Clarity**: 0.x approval ambiguity — Resolved
- 🟡 **Testability**: Floor criterion depends on unrecoverable history — Resolved
- 🟡 **Testability**: No lock-stability criterion — Resolved
- 🟡 **Testability**: Update-mechanism criterion waits on an external event — Resolved
- 🟡 **Scope**: Update mechanism bundled — Resolved (kept as requested, now bounded)
- 🟡 **Dependency**: GitHub admin prerequisites uncaptured — Resolved
- 🔵 All completeness and dependency minors — Resolved; conformance test — Partially resolved

### New Issues Introduced
- 🟡 **Testability**: Exact-pin "depends on that exact version" had no defined check
- 🟡 **Testability**: Update-mechanism criterion could pass on an invalid or unenforced config
- 🔵 **Testability**: Drift criterion checked the command, not the CI job; prerelease only assumed
- 🔵 **Clarity**: Absolute "unchanged" wording with an exception; floor shape vs full locked version; whether in-range updates raise the floor; PP-1104 timing
- 🔵 **Completeness**: CI drift job documentation only in a criterion
- 🔵 **Dependency**: Update bot's `uv` uncoupled from the pinned `uv`
- 🔵 **Scope**: In-repo mechanism option would enlarge the task

### Assessment
Two new majors on testability; all addressed by edits before pass 3.

## Re-Review (Pass 3) — 2026-12-29

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Testability**: Exact-pin check — Resolved
- 🟡 **Testability**: Update-mechanism config validity and enforcement — Resolved
- 🔵 **Testability**: Drift criterion on CI; prerelease — Resolved
- 🔵 **Clarity**: All pass-2 clarity findings — Resolved
- 🔵 **Completeness / Dependency / Scope**: pass-2 minors — Resolved by edits

### New Issues Introduced
- 🔵 **Testability**: No defined evidence that repository settings were applied — addressed (recorded in the PR description)
- 🔵 **Testability**: Criterion ignored the in-repo-task branch — addressed (conditional replacement)
- 🔵 **Testability**: No criterion that the bot's lock passes the drift check — left to the plan's comparison of the two `uv` versions
- 🔵 **Clarity**: "Tested" defined only in Drafting Notes — addressed (now beside the rules)
- 🔵 **Clarity**: Rules cited by number and by name — addressed

### Assessment
Only minor findings remained and all but one were addressed. The item is
ready for planning.
