---
type: "work-item-review"
id: "draft-k0h1q3-leave-set-aside-repetition-jobs-out-of-measure-compare-ci-review-1"
title: "Work Item Review: Leave set-aside repetition jobs out of measure:compare-ci"
date: "2026-12-28T00:21:23+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
parent: "work-item:PP-1014"
target: "work-item:PP-1085"
work_item_id: "PP-1085"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 2
tags: []
last_updated: "2026-12-28T00:24:33+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Leave set-aside repetition jobs out of measure:compare-ci

**Verdict:** REVISE

The item is one tightly scoped capability, `--set-aside <job-id>` on
`measure:compare-ci`, with a concrete ubuntu example, a well-formed story
and paired with/without criteria. It needs revising because its README
requirement assumes PP-1083 has already landed while it claims it can land
first, several exclusions in Requirement 2 and the pooled and qualifying
modes have no criterion, the macOS criterion names no stratum, and the JSON
document version is left open.

### Cross-Cutting Themes

- **README requirement depends on PP-1083's warning** (flagged by: clarity,
  dependency, scope) — Requirement 7 replaces a warning that exists only
  after PP-1083, while Dependencies says the item can land first.
- **`--pooled-stratum` decided only in Drafting Notes** (flagged by:
  completeness, scope, clarity, testability) — no requirement or criterion.
- **JSON document version undecided** (flagged by: completeness, scope,
  testability) — conflicts with Requirement 6's byte-for-byte promise.
- **Requirement 7's instructions clause untested and unnamed** (flagged by:
  completeness, clarity, testability).

### Findings

#### Major

- 🟡 **Dependency**: The documentation requirement depends on PP-1083's
  README changes, contradicting "Blocked by: none"
  **Location**: Requirements (7) / Acceptance Criteria / Dependencies
- 🟡 **Clarity**: README warning described as existing, but it only exists
  after PP-1083
  **Location**: Context / Requirements (7) / Dependencies
- 🟡 **Testability**: Requirement 2's test-count guard, speed-count and
  critical-path exclusions have no criteria
  **Location**: Acceptance Criteria
- 🟡 **Testability**: The passing-macOS-job criterion does not say which
  stratum it is judged in
  **Location**: Acceptance Criteria
- 🟡 **Testability**: `--pooled-stratum` and `--qualifying-only` behaviour
  with `--set-aside` has no requirement or criterion
  **Location**: Drafting Notes

#### Minor

- 🔵 **Completeness / Scope / Clarity**: `--pooled-stratum` decided only in
  Drafting Notes
  **Location**: Drafting Notes
- 🔵 **Completeness / Scope / Testability**: Comparison document version
  question unresolved
  **Location**: Technical Notes
- 🔵 **Completeness / Testability**: Experiment-instructions part of
  Requirement 7 has no criterion; refusal criterion omits the runs given
  **Location**: Acceptance Criteria
- 🔵 **Clarity**: "The experiment instructions" has no identifiable referent
  **Location**: Requirements (7)
- 🔵 **Clarity**: Candidate-arm set-aside scenario does not say how it can
  arise under PP-1083
  **Location**: Context / Acceptance Criteria (2)
- 🔵 **Clarity**: Requirement and criterion wording diverge on what is
  named (job name vs job ID, runs given)
  **Location**: Requirements (3, 4) / Acceptance Criteria (5, 6)
- 🔵 **Dependency**: The downstream consumer (PP-1022's ubuntu figures) is
  described generically
  **Location**: Dependencies (Blocks)

#### Suggestions

- 🔵 **Dependency**: Pin the input contract with PP-1083 requirement 6
  **Location**: Assumptions
- 🔵 **Scope**: README requirement should hold in either landing order
  **Location**: Requirements
- 🔵 **Clarity**: Dense prose with backward-pointing referents
  **Location**: Summary / Context

### Strengths

- ✅ One capability on one tool; the boundary with PP-1083 is recorded on
  both sides (PP-1083 requirement 8, plan D4).
- ✅ Requirement 2 lists exhaustively what a set-aside job is left out of.
- ✅ The candidate criterion is paired with and without the flag, so a
  no-op flag cannot pass.
- ✅ Requirement 6 pins the no-flag behaviour to the existing goldens.
- ✅ Requirement 5 heads off the misreading that only failed jobs are set
  aside.
- ✅ Dependencies explains why there is no blocks edge on PP-1083.

### Recommended Changes

1. **Make the README requirement hold in either landing order**
   (addresses: dependency and clarity majors, scope suggestion) — state the
   end state ("the README does not state that compare-ci reads every job")
   and name the README sections; say which part assumes PP-1083's listing.
2. **Add criteria for the test-count guard, the speed-count tally and
   critical paths** (addresses: testability major).
3. **Name the stratum in the macOS criterion and the reason precedence**
   (addresses: testability major).
4. **Promote `--pooled-stratum` into Requirements and state
   `--qualifying-only` behaviour, with criteria** (addresses: testability
   major, completeness/scope/clarity minors).
5. **Decide that the document stays at version 2 and add a set-aside
   golden** (addresses: version minors).
6. **Align requirement/criterion wording; name PP-1022's ubuntu figures;
   pin the input contract; explain the candidate case** (addresses:
   remaining minors and suggestions).

## Per-Lens Results

### Clarity

**Summary**: Intent is clear; gaps are about timing (the README warning only
exists after PP-1083) and referents ("the experiment instructions").

**Findings**: one major (README warning timing), four minor (experiment
instructions referent, candidate case, requirement/criterion wording,
pooled-stratum in Drafting Notes only), one suggestion (dense prose).

### Completeness

**Summary**: Structurally complete for a story; a scope decision sits only
in Drafting Notes, an unresolved question sits in Technical Notes while
Open Questions says None, and one requirement clause has no criterion.

**Findings**: three minor (pooled-stratum, document version, Requirement 7
instructions clause).

### Dependency

**Summary**: The PP-1083 coupling is recorded and correctly a relates_to
link; the documentation part depends on PP-1083 landing first.

**Findings**: one major (README dependency), one minor (name PP-1022's
ubuntu consumer), one suggestion (pin the input contract).

### Scope

**Summary**: Tightly scoped and coherent; two scope-changing decisions sit
outside Requirements and the README part leans on PP-1083.

**Findings**: two minor (pooled-stratum, document version), one suggestion
(README order).

### Testability

**Summary**: Most criteria are concrete Given/When/Then; coverage gaps in
Requirement 2's exclusions, adjacent flags, the macOS stratum and the JSON
shape.

**Findings**: three major (uncovered exclusions, macOS stratum, pooled and
qualifying-only), two minor (JSON version, refusal and README criteria).

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-28

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Dependency**: The documentation requirement depends on PP-1083's README changes — Partially resolved, then resolved after pass 2 (Requirement 10 and its criteria are conditional on PP-1083 having merged; PP-1083's plan records the obligation)
- 🟡 **Clarity**: README warning described as existing — Resolved
- 🟡 **Testability**: Requirement 2's test-count guard, speed-count and critical-path exclusions have no criteria — Resolved
- 🟡 **Testability**: The passing-macOS-job criterion does not say which stratum — Resolved
- 🟡 **Testability**: `--pooled-stratum` and `--qualifying-only` behaviour — Resolved
- 🔵 **Completeness**: `--pooled-stratum` decided only in Drafting Notes — Resolved
- 🔵 **Completeness**: Comparison document version unresolved — Resolved
- 🔵 **Completeness**: Requirement 7 instructions clause and refusal criterion — Resolved
- 🔵 **Clarity**: "The experiment instructions" referent — Resolved
- 🔵 **Clarity**: Candidate-arm scenario — Resolved
- 🔵 **Clarity**: Requirement and criterion wording diverge — Resolved
- 🔵 **Dependency**: Downstream consumer described generically — Resolved
- 🔵 **Dependency**: Pin the input contract — Resolved
- 🔵 **Scope**: README requirement in either landing order — Resolved after pass 2
- 🔵 **Clarity**: Dense prose — Resolved after pass 2 ("run that counts" glossed in the Summary)

### New Issues Introduced
- 🔵 **Testability**: README criterion could not be met if the item lands first — fixed: split into an unconditional criterion and one conditional on PP-1083
- 🔵 **Dependency**: Obligation on PP-1083 not recorded on its side — fixed in PP-1083's plan (Phase 5 README note)
- 🔵 **Clarity**: Dependencies said the Failed repetitions section does not exist yet — fixed
- 🔵 **Testability**: Pooled and qualifying-only clauses could pass with a no-op flag — fixed: separate paired criteria with 5 counted runs and a non-qualifying run
- 🔵 **Testability**: Too-few-runs, critical-path and precedence clauses did not force their case — fixed: each criterion now sets up the competing reason or the reported path
- 🔵 **Clarity**: Test-count wording mixed per-run and per-repetition counting — fixed

### Assessment
Every major finding is resolved and the pass-2 minors were fixed in place.
The work item is ready.
