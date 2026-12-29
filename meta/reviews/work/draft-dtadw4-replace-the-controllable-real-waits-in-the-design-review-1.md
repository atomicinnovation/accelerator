---
type: "work-item-review"
id: "draft-dtadw4-replace-the-controllable-real-waits-in-the-design-review-1"
title: "Work Item Review: Replace the controllable real waits in the design-automation unit suites with injected time"
date: "2026-12-29T23:21:55+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
target: "work-item:draft-dtadw4"
work_item_id: "draft-dtadw4"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 2
tags: []
last_updated: "2026-12-29T23:40:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Replace the controllable real waits in the design-automation unit suites with injected time

**Verdict:** REVISE

The item is precise: every case is named, the new terms are defined, and
the production-default invariant is stated consistently. Four major
findings stop it as written. The replaceable clock has no criterion of
its own. The real-timing check reads only case diffs, so it misses
shared fixture defaults. The new graces' ceilings are never given. And
PP-1080's open work on the same daemon is listed only as related.

### Cross-Cutting Themes

- **Undefined ceilings for the new graces** (flagged by: completeness,
  testability, clarity): AC2 tests "above its ceiling", but no ceiling
  is given.
- **The Summary's "about 19" does not match the scope** (flagged by:
  scope, clarity): the Requirements commit to 21 cases, the pause and
  four re-classified parts.
- **Unsettled parent** (flagged by: completeness, scope, dependency): the
  Drafting Notes leave PP-1014 open, while Open Questions says "None".

### Findings

#### Major

- 🟡 **Testability**: No acceptance criterion verifies the replaceable
  clock (Requirement 2)
  **Location**: Acceptance Criteria
  The only general check, a lower median duration, would also pass for
  a case that just shortens `deadlineMs` and still waits for real.
- 🟡 **Testability**: The real-timing check reads only each case's diff,
  missing changes to shared fixture defaults
  **Location**: Acceptance Criteria
  A changed default in `withDaemon`, `supervisionAgainstTheFakeBrowser`
  or `suite.js` would reach a real-timing case without touching its
  lines.
- 🟡 **Testability**: The ceilings for the injected graces are never given
  values
  **Location**: Acceptance Criteria
  The boundary cases cannot be written without them, and the SIGKILL
  option's handling of an invalid value is not stated.
- 🟡 **Dependency**: PP-1080's ongoing work on the same daemon and bounds
  is listed only as Related
  **Location**: Dependencies
  No condition says what happens if PP-1080 changes a duration or bound
  mid-implementation.

#### Minor

- 🔵 **Completeness**: The Context never says why this work is worth doing
  **Location**: Context
- 🔵 **Completeness**: The ceilings for the new injected graces are not
  given
  **Location**: Requirements
- 🔵 **Completeness**: The parent decision is left open in Drafting Notes
  while Open Questions says "None"
  **Location**: Open Questions
- 🔵 **Scope**: The Summary understates the scope the Requirements commit
  to
  **Location**: Summary
- 🔵 **Scope**: Three independently deliverable seams are bundled into one
  task
  **Location**: Requirements
- 🔵 **Scope**: With no parent, it is unclear which goal the item's value
  counts toward
  **Location**: Drafting Notes
- 🔵 **Dependency**: No step re-checks the case lists against PP-1107's
  merged classification
  **Location**: Dependencies
- 🔵 **Dependency**: The GitHub-hosted runners the CI evidence needs are
  not named as an external dependency
  **Location**: Acceptance Criteria
- 🔵 **Dependency**: The coupling to sibling changes in the unit job's CPU
  load is not carried over
  **Location**: Dependencies
- 🔵 **Testability**: The median-of-three speed check can fail on noise
  for cases with little to save
  **Location**: Acceptance Criteria
- 🔵 **Testability**: The red run that proves the pause replacement relies
  on a race
  **Location**: Acceptance Criteria
- 🔵 **Testability**: Two recording obligations have no matching
  acceptance criterion
  **Location**: Requirements
- 🔵 **Clarity**: The Summary's "about 19" and "the brief" conflict with
  the stated scope
  **Location**: Summary
- 🔵 **Clarity**: The ceiling for each new grace is referred to but never
  defined
  **Location**: Acceptance Criteria
- 🔵 **Clarity**: "Case parts" in Requirement 4 covers both part-cases and
  whole cases
  **Location**: Requirements
- 🔵 **Clarity**: "Backstop" and the margin codes are used without a local
  gloss
  **Location**: Requirements

#### Suggestions

- 🔵 **Completeness**: Only the first PP-1107 reference says which
  workspace holds it
- 🔵 **Scope**: The replaceable clock serves only two in-process cases
- 🔵 **Dependency**: The unresolved parent leaves it unclear which
  measurement rules apply
- 🔵 **Testability**: No per-case record of the mutation used for each red
  run
- 🔵 **Clarity**: Unclear whether forwarding through
  `daemon-test-declaration.js`'s config spread counts as "passing a new
  duration"
- 🔵 **Clarity**: Requirement 6 and AC5 describe different measurement
  counts
- 🔵 **Clarity**: "Fix" is used both for "hard-code" and for "repair"

### Strengths

- ✅ Every case is named by its stable test name and grouped by suite,
  so there is no open-ended "convert what you can" loop.
- ✅ A mutation-style red run is required for every converted case.
- ✅ The non-regression checks are concrete: named margins unchanged,
  assert counts not lower, the case and suite floors held, and renames
  recorded.
- ✅ The Technical Notes head off likely traps: the SIGKILL grace being
  armed outside `#after`, real diagnosis stamps, and per-case
  injection.
- ✅ The production consumers, including the Rust launcher's allowlist,
  are named, with a criterion that none of them changes.

### Recommended Changes

1. **Add a criterion for the replaceable clock** (addresses: no criterion
   for the clock; the clock serves two cases). No `mock.timers`. The two
   in-process cases keep `DEADLINE_MS` and finish well inside it. The
   default is the real timers.
2. **Extend the real-timing check to shared fixtures** (addresses: diff
   reads only cases).
3. **Define the ceilings** (addresses: the ceiling findings in three
   lenses). Each new grace is capped at its default. The SIGKILL option
   rejects a value that is not a positive integer.
4. **Make PP-1080 and PP-1107 conditional couplings, and name the
   external runners and the sibling load changes** (addresses: the
   dependency findings).
5. **Correct the Summary's count, say why now, and settle the parent
   statement** (addresses: the Summary, Context and parent findings).
6. **Tighten the recording and measurement criteria** (addresses: the
   median noise, the pause race, the recording obligations and the
   mutation record).
7. **Clarify the terms** (addresses: case parts, backstop and the margin
   codes, the config spread, "fix").

## Per-Lens Results

### Clarity

**Summary**: Precise and mostly unambiguous. The gaps are small: the
count against the scope, the undefined ceilings, the unglossed
"backstop" and margin codes, and the two meanings of "case parts".

**Findings**: as listed above (4 minor, 3 suggestions).

### Completeness

**Summary**: Structurally complete and densely populated. The Context
has no motivation, the ceilings are absent, and the parent question is
hidden.

**Findings**: as listed above (3 minor, 1 suggestion).

### Dependency

**Summary**: The PP-1107 blocker is captured clearly. The couplings to
parallel work are missing: PP-1080, PP-1107's classification while
unmerged, the CI runners and sibling load changes.

**Findings**: as listed above (1 major, 3 minor, 1 suggestion).

### Scope

**Summary**: One clear purpose with explicit boundaries. The count
understates the scope, there are three bundled seams, and there is no
parent.

**Findings**: as listed above (3 minor, 1 suggestion).

### Testability

**Summary**: Unusually verification-conscious. The gaps are that the
clock has no criterion, the real-timing check is diff-only, the
ceilings are undefined, and the recording obligations are unchecked.

**Findings**: as listed above (3 major, 3 minor, 1 suggestion).

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-29T23:40:00+00:00

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Testability**: No acceptance criterion verifies the replaceable clock — Resolved
- 🟡 **Testability**: The real-timing check reads only each case's diff — Resolved
- 🟡 **Testability**: The ceilings for the injected graces are never given values — Resolved
- 🟡 **Dependency**: PP-1080's ongoing work listed only as Related — Resolved
- 🔵 **Testability**: Median-of-three speed check can fail on noise — Still present (passed back to the user as a criterion-wording question; the strict reading is kept meanwhile)
- 🔵 **Testability**: Red run proving the pause replacement relies on a race — Partially resolved (a pid-liveness assertion is named; the red run stays timing-dependent)
- 🔵 **Clarity**: "Case parts" covers both part-cases and whole cases — Resolved after pass 2 edits
- 🔵 **Clarity**: "Fix" used for "hard-code" and "repair" — Resolved after pass 2 edits
- 🔵 **Scope**: The replaceable clock serves only two in-process cases — Still present (suggestion; passed back as a design question)
- All other previous findings — Resolved

### New Issues Introduced
- 🔵 **Clarity**: The declared-test SIGKILL-grace part is converted directly while the supervised-daemon grace parts are re-classified — the Summary now says the 21 count it as one case; PP-1107 named the declared-test part's conversion explicitly, which is why it sits in Requirement 3
- 🔵 **Testability**: The SIGKILL grace option had no ceiling — fixed: capped at 5000 ms (Requirement 1, AC)
- 🔵 **Clarity**: Test files listed as "production callers" — fixed: the AC separates production and integration-lane callers
- 🔵 **Clarity**: `BUDGET_CEILING_MS` exclusion unexplained — left as a suggestion
- 🔵 **Clarity**: How a PP-1080 post-merge failure is judged — left as a suggestion

### Assessment
No finding above minor remains. The work item is ready for planning,
with the passed-back questions noted.
