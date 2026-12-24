---
type: "work-item-review"
id: "PP-1052-count-a-topped-up-attempt-once-whatever-bookmarks-name-it-review-1"
title: "Work Item Review: Count a topped-up attempt once whatever bookmarks name it"
date: "2026-12-21T23:45:27+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
target: "work-item:PP-1052"
work_item_id: "PP-1052"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 3
tags: ["build-system", "ci", "experiments"]
last_updated: "2026-12-22T00:13:42+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Count a topped-up attempt once whatever bookmarks name it

**Verdict:** COMMENT

A tightly scoped, well-evidenced bug: one root cause in the history read,
two consumers, a deterministic reproduction of a race-produced state, and
exact observable figures in the actual and expected behaviour. No lens
found anything critical or major. The remaining findings are about
precision: two meanings of "run", an undefined "landed", criteria not all
marked red or guard, an implied out-of-scope boundary, and a ledger whose
account of the cause the item silently corrects.

### Cross-Cutting Themes

- **The ledger's cause is superseded without saying so** (flagged by:
  clarity, completeness) — the ledger attributes `@git` to every push; the
  item's operation-log analysis shows a race.
- **Which criteria prove the bug and how they are set up** (flagged by:
  testability, scope) — only the first criterion is a declared red test;
  the origin-only criterion guards existing behaviour; "landed" needs a
  stated, test-double-based precondition.
- **Terminology** (flagged by: clarity, testability) — "run" vs
  repetition, "landed", colocated vs auto-exporting.

### Findings

#### Major

None.

#### Minor

- 🔵 **Clarity**: "Run" means both a GitHub workflow run and a repetition
  **Location**: Summary
  The epic's "5 landed runs per arm" reads as workflow runs where the item
  counts repetitions.
- 🔵 **Clarity**: Proposed fixes are presented as equivalent but only one
  fully meets the "origin alone decides" requirement
  **Location**: Technical Notes
  Keying by branch removes the duplicate but would still admit a
  differently named `@git` attempt on an origin-selected commit.
- 🔵 **Clarity**: Cited ledger gives a different cause from the work
  item's Context
  **Location**: References
  The ledger implies every push leaves `@git`; the item shows a race.
- 🔵 **Dependency**: Ordering against the still-open PP-1015 line of work
  is not stated
  **Location**: Dependencies
  The source evidence is on PP-1015's unmerged change.
- 🔵 **Testability**: "Any other remote" is broader than the criteria
  verify
  **Location**: Requirements: Expected behaviour
  No criterion covers a third remote.
- 🔵 **Testability**: "Both landed" precondition does not say how run
  outcomes are provided
  **Location**: Acceptance Criteria
  Command-level criteria need a stated, non-live run source.
- 🔵 **Testability**: Only the first criterion is a declared red test
  **Location**: Acceptance Criteria
  The symptom-level criteria should fail on the current code; the
  origin-only one is a guard.

#### Suggestions

- 🔵 **Completeness**: Item does not say it corrects the ledger's
  explanation of the `@git` bookmark
  **Location**: Context
- 🔵 **Scope**: Out-of-scope boundary is implied, not stated
  **Location**: Technical Notes / Requirements
- 🔵 **Scope**: Non-origin-remote criterion guards existing behaviour
  rather than the reported defect
  **Location**: Acceptance Criteria
- 🔵 **Dependency**: Reliance on jj-version-specific bookmark semantics
  not captured as an assumption
  **Location**: Technical Notes
- 🔵 **Testability**: No check against the live state that exposed the
  bug
  **Location**: Acceptance Criteria
- 🔵 **Testability**: "Existing history test" leaves open which tests
  count
  **Location**: Acceptance Criteria
- 🔵 **Clarity**: "Colocated" and "does not export to git automatically"
  are used without being related
  **Location**: Technical Notes
- 🔵 **Clarity**: "Landed" repetition is not defined
  **Location**: Summary

### Strengths

- ✅ Fixes the root cause once, in the shared history read, and tests both
  consumers (`runs` and top-up planning) from that one fix.
- ✅ The reproduction turns a race-produced state into a deterministic
  fixture (`jj bookmark create`, `jj git export`, `jj bookmark delete`).
- ✅ Actual and expected behaviour are exact and observable (one line vs
  two, 6 vs 7 landed, attempt 3 with repetition 7 only).
- ✅ Context traces the cause through named jj operations and timestamps,
  and answers why `candidate/1` was not doubled.
- ✅ Frontmatter linkage (parent, blocks, relates_to) matches the
  Dependencies section; "Blocked by: none" holds.

### Recommended Changes

1. **State that the item corrects the ledger's account of the cause**
   (addresses: ledger cause findings from clarity and completeness)
2. **Define "landed" and use repetitions for the epic's rule** (addresses:
   "Run" means two things; "Landed" not defined)
3. **Mark each criterion red or guard, state the command-level
   precondition through the existing fakes, add a third-remote criterion,
   assert the `@git` state before reading, widen the regression criterion
   to the whole file, and add a manual check against the live state**
   (addresses: the testability findings and the scope criterion finding)
4. **Add an out-of-scope list** (addresses: out-of-scope boundary)
5. **Say only filtering on `origin` meets both expected behaviours**
   (addresses: proposed fixes presented as equivalent)
6. **State ordering against PP-1015 and the jj 0.43 assumption; relate
   colocated to non-colocated** (addresses: the dependency findings and
   the colocated terminology finding)

## Per-Lens Results

### Clarity

**Summary**: Unusually precise; consistent intent across sections. Small
issues: "run" has two meanings, the Technical Notes offer two fixes as
equivalent when only one meets the origin-only requirement, the cited
ledger's cause is silently corrected, and "landed" and
colocated/auto-export terminology are left to the reader.

**Strengths**: consistent intent across Summary, Context, Requirements and
criteria; observable actual and expected behaviour; step-by-step causal
trace with named operations; explicit identity rule; unambiguous
back-references.

**Findings**:
- minor / high — Summary — "Run" means both a GitHub workflow run and a
  repetition.
- minor / medium — Technical Notes — Proposed fixes presented as
  equivalent; keying by branch fails the mixed-name case.
- minor / high — References — Cited ledger gives a different cause.
- suggestion / medium — Technical Notes — "Colocated" vs "does not export
  to git automatically" unrelated.
- suggestion / low — Summary — "Landed" undefined.

### Completeness

**Summary**: Complete; all sections present with substantive content, a
four-part bug report and a deterministic reproduction. One small gap: the
item and its source ledger explain the `@git` bookmark differently.

**Strengths**: four-part bug report; reproduction independent of the
race; explains why and how; Open Questions explicitly resolved; six
criteria covering read, listing, planning, origin rule, regressions and
CI; complete frontmatter.

**Findings**:
- suggestion / medium — Context — Item does not say it corrects the
  ledger's explanation.

### Dependency

**Summary**: Main couplings captured (parent, related, blocks with reason,
"Blocked by: none" holds). Two smaller couplings implicit: ordering against
in-flight PP-1015, and reliance on jj-version-specific semantics.

**Strengths**: downstream consumer captured in both places; ledger
comparisons explicitly unaffected; no external blocker; all internal
consumers named.

**Findings**:
- minor / medium — Dependencies — Ordering against PP-1015 not stated.
- suggestion / medium — Technical Notes — jj version semantics not an
  assumption; assert `@git` presence so the test cannot pass vacuously.

### Scope

**Summary**: A single, well-bounded bug fixed at its shared root; kind and
size fit. The only gap is an implied rather than stated out-of-scope
boundary.

**Strengths**: root-cause fix once; consistent sections; push-side change
ruled out; right kind and size; matches the ledger evidence.

**Findings**:
- suggestion / medium — Technical Notes / Requirements — Out-of-scope
  boundary implied.
- suggestion / low — Acceptance Criteria — Non-origin criterion guards
  existing behaviour.

### Testability

**Summary**: Testable; deterministic reproduction, exact figures, red
first criterion. Gaps: "any other remote" broader than the criteria,
"landed" precondition unstated, only one declared red test, no live-state
check, "existing history test" ambiguous.

**Strengths**: deterministic fixture for a racy state; exact pass/fail
figures; declared red test; root and both consumers tested; negative case
pinned; concrete regression guard.

**Findings**:
- minor / medium — Expected behaviour — "Any other remote" broader than
  criteria.
- minor / medium — Acceptance Criteria — "Both landed" precondition
  unspecified.
- minor / medium — Acceptance Criteria — Only the first criterion is a
  declared red test.
- suggestion / medium — Acceptance Criteria — No check against the live
  state.
- suggestion / low — Acceptance Criteria — "Existing history test"
  ambiguous.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-22T00:11:11+00:00

**Verdict:** COMMENT

### Previously Identified Issues
- 🔵 **Clarity**: "Run" means both a GitHub workflow run and a repetition — Resolved
- 🔵 **Clarity**: Proposed fixes presented as equivalent — Resolved
- 🔵 **Clarity**: Cited ledger gives a different cause — Resolved
- 🔵 **Clarity**: "Colocated" vs "does not export automatically" — Resolved
- 🔵 **Clarity**: "Landed" undefined — Resolved
- 🔵 **Completeness**: Item does not say it corrects the ledger — Resolved
- 🔵 **Dependency**: Ordering against PP-1015 not stated — Resolved
- 🔵 **Dependency**: jj version not an assumption — Resolved
- 🔵 **Scope**: Out-of-scope boundary implied — Resolved
- 🔵 **Scope**: Non-origin criterion guards existing behaviour — Resolved
- 🔵 **Testability**: "Any other remote" broader than criteria — Resolved
- 🔵 **Testability**: "Both landed" precondition unspecified — Resolved
- 🔵 **Testability**: Only the first criterion is red — Resolved
- 🔵 **Testability**: No check against the live state — Resolved
- 🔵 **Testability**: "Existing history test" ambiguous — Resolved

### New Issues Introduced
- 🟡 **Testability**: No criterion tests a differently named `@git`
  attempt bookmark on an origin-selected commit — the second expected
  behaviour's "neither adds" half was unverified.
- 🔵 **Testability**: Third-remote criterion gives no setup or
  precondition assertion.
- 🔵 **Testability / Dependency**: Manual live check depends on state
  nothing preserves and does not confirm its precondition.
- 🔵 **Clarity**: "Any concurrent jj process" overstates the race (only
  processes importing git's refs).
- 🔵 **Clarity**: "That state" in the command-level criteria has two
  antecedents.
- 🔵 **Clarity**: Assumptions and Technical Notes seem to disagree on
  attempt identity.
- 🔵 **Clarity**: Reproduction mixes live steps with the local recipe;
  `delete` vs `forget` unexplained.
- 🔵 **Clarity**: Project terms and "E1 spike" unglossed (PP-1043 is an
  experiment, not a spike).
- 🔵 **Completeness**: Reproduction omits the passed-gate precondition;
  Out of scope splits the bug block.
- 🔵 **Scope / Dependency**: Ownership of the ledger correction not
  placed.
- 🔵 **Dependency**: jj pin coupling only in Assumptions.
- 🔵 **Scope**: Third-remote and non-origin cases widen the fix slightly
  (kept: they pin the invariant cheaply).

### Assessment
One major and no critical findings, below the REVISE threshold of two
majors: the work item is acceptable for implementation. All findings
except the scope suggestion to drop the third-remote criterion were
addressed in the work item after this pass.

## Re-Review (Pass 3) — 2026-12-22T00:13:42+00:00

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Testability**: No criterion tests a differently named `@git`
  attempt bookmark on an origin-selected commit — Resolved
- 🔵 **Testability**: Third-remote criterion gives no setup or
  precondition assertion — Resolved
- 🔵 **Testability / Dependency**: Manual live check preconditions —
  Resolved
- 🔵 **Clarity**: "Any concurrent jj process" overstates the race —
  Resolved
- 🔵 **Clarity**: "That state" has two antecedents — Resolved
- 🔵 **Clarity**: Identity in Assumptions vs Technical Notes — Resolved
- 🔵 **Clarity**: Reproduction mixes live and local steps — Partially
  resolved (fixed after this pass: the two paths are now separate lists)
- 🔵 **Clarity**: Project terms and "E1 spike" — Resolved
- 🔵 **Completeness**: Passed-gate precondition; Out of scope placement —
  Resolved
- 🔵 **Scope / Dependency**: Ledger correction ownership — Partially
  resolved (fixed after this pass: Context no longer claims to correct
  the ledger; Dependencies names the action PP-1015 owes)
- 🔵 **Dependency**: jj pin coupling — Resolved

### New Issues Introduced
- 🔵 **Testability**: The command-level criteria claimed the existing
  `runs`/`push` tests use the real repository; they use a fake one, which
  cannot show the bug. Fixed after this pass: the criterion names the real
  `JjExperimentRepository` with `push_world.py`'s `FakeGitHub`.
- 🔵 **Testability**: The origin-free guard criterion did not name its
  remote. Fixed after this pass: it covers both `git` only and the third
  remote only.
- 🔵 **Clarity**: "Run" used for repetitions and workflow runs; a
  garden-path phrase in the `runs` criterion; a drafting note at odds with
  the scratch checks. Fixed after this pass.
- 🔵 **Dependency**: Overlap with PP-1015's remaining work not stated.
  Fixed after this pass (its remaining steps are live checks).
- 🔵 **Dependency**: Other experiments under PP-1014 that top up are not
  listed as consumers — not addressed; PP-1043 is the only one named.
- 🔵 **Scope**: The manual live check is an acceptance criterion that
  cannot gate closure — kept, with its "not applicable" rule.

### Assessment
No critical or major findings: the work item is ready for
implementation. The minor findings of this pass were addressed in the
work item afterwards, without a fourth pass.

