---
type: "work-item-review"
id: "PP-1085-leave-set-aside-repetition-jobs-out-of-measure-compare-ci-review-1"
title: "Work Item Review: Leave set-aside repetition jobs out of measure:compare-ci"
date: "2026-12-28T17:30:34+00:00"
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
last_updated: "2026-12-28T17:34:44+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Leave set-aside repetition jobs out of measure:compare-ci

**Verdict:** REVISE

One coherent story with an exhaustive account of what a set-aside job is
left out of, exact reason strings and refusals, and contrasts with the
behaviour without the flag. It was written while PP-1083 was a plan:
PP-1083 has since merged, and the item neither owns outright the README,
`ci-experiment:runs` and ledger texts that still say a run holding a
set-aside job is not compared, nor uses "run that counts" as the merged
README defines it. A few criteria could pass without the flag or leave a
requirement clause untested.

### Cross-Cutting Themes

- **PP-1083 has merged, so the item is the second to land** (flagged by:
  clarity, completeness, dependency, scope, testability) — conditional
  wording ("as planned", "whichever merges second", "Given PP-1083 has
  merged") should become unconditional ownership of the README rewrite.
- **Merged texts that the flag makes wrong are not in scope** (flagged by:
  completeness, dependency, scope, testability, clarity) — the
  `ci-experiment:runs` label `(not given to measure:compare-ci; see Failed
  repetitions)`, its README description ("the runs to give
  `measure:compare-ci`"), the **Failed repetitions** "not compared" rule and
  the PP-1014 ledger's **Run IDs per arm** rule.

### Findings

#### Major

- 🟡 **Clarity**: "Run that counts" is used in a sense that contradicts the Context and the README
  **Location**: Summary
  The README defines the runs that count as those with no set-aside job; the Summary uses the phrase for runs holding one.
- 🟡 **Clarity / Completeness / Testability**: Requirement 10 leaves unclear which README statements are replaced, and no criterion checks the "not compared" rule is gone
  **Location**: Requirements (10), Acceptance Criteria
  The rule appears in **Failed repetitions** and the `ci-experiment:runs` description; nothing pins its removal.
- 🟡 **Dependency**: `ci-experiment:runs` output and its README description still say set-aside runs are not given to compare-ci
  **Location**: Requirements (10) / Drafting Notes
  An agent following that output would keep dropping the landed repetitions.
- 🟡 **Dependency**: PP-1014 ledger rule and PP-1083 decisions D4/D19 are not listed as couplings
  **Location**: Dependencies
  The ledger template sends a run holding a set-aside job under Re-runs only.
- 🟡 **Testability**: Test-count criterion may pass without the flag; the summed-over-run case is untested
  **Location**: Acceptance Criteria (test-count guard)
  A per-repetition lane is counted from the other repetitions either way.

#### Minor

- 🔵 **Scope**: Candidate-arm set-aside behaviour is built ahead of any producer
  **Location**: Requirements
- 🔵 **Scope**: Unclear whether the `ci-experiment:runs` listing and the ledger rule are in scope
  **Location**: Requirements
- 🔵 **Dependency / Completeness / Clarity**: Context, Requirement 10 and Dependencies still treat PP-1083's merge order as open
  **Location**: Context, Dependencies
- 🔵 **Dependency**: PP-1022 ubuntu verdicts are named in prose but not recorded under Blocks
  **Location**: Dependencies
- 🔵 **Testability**: Other-OS set-aside job (accepted, not listed) has no criterion
  **Location**: Requirements 5
- 🔵 **Testability**: Critical-path criterion leaves the OS of the job on the path unstated
  **Location**: Acceptance Criteria
- 🔵 **Testability**: Pooled-stratum criterion checks only the failing task
  **Location**: Acceptance Criteria
- 🔵 **Testability**: "Takes precedence over every other reason" is only sampled
  **Location**: Requirements 5
- 🔵 **Testability**: The new golden's required content is unspecified
  **Location**: Acceptance Criteria
- 🔵 **Clarity**: Several referents have more than one reasonable antecedent
  **Location**: Acceptance Criteria, Requirements

#### Suggestions

- 🔵 **Scope**: Requirement 10's docs scope is still conditional on merge order
  **Location**: Requirements
- 🔵 **Dependency**: The future record of task sources is not named
  **Location**: Context
- 🔵 **Clarity**: D19 is cited, but the References list only D4
  **Location**: References

### Strengths

- ✅ Requirement 2 lists every part of the comparison a set-aside job is kept out of.
- ✅ The left-out reason is given word for word and reused consistently.
- ✅ The worked ubuntu example explains why the macOS workaround is not enough.
- ✅ Several criteria contrast the outcome with and without the flag; refusals name exit codes and messages.
- ✅ Backward compatibility is pinned by the existing goldens and `schema_version` 2.

### Recommended Changes

1. **Restate the item against merged PP-1083** (addresses: merge-order themes)
   Present-tense Context; unconditional README ownership; References to the merged README sections and D19.
2. **Bring the merged "not compared" texts into scope** (addresses: dependency majors, Requirement 10 findings)
   Rewrite the **Failed repetitions** rule, the `ci-experiment:runs` description and label, and the ledger template and introduction; add criteria for each.
3. **Use "runs that count" as the README defines it** (addresses: clarity major)
4. **Sharpen the criteria** (addresses: testability findings)
   Contrast for the per-repetition lane, a summed-over-run lane criterion, other-OS set-aside, critical path through another OS's job, pooled figure exclusion, precedence over a stratum reason, and the new golden's content.
5. **State the candidate-arm behaviour as deliberately in scope; record PP-1022 under Blocks.**

## Per-Lens Results

### Clarity

**Summary**: Precise about what a set-aside job is left out of; "run that counts" is used against its README definition, merge-order conditionals are stale, Requirement 10 is vague about which statements change, and a few referents are loose.

**Findings**: major ×2 (run that counts; Requirement 10), minor ×2 (stale conditionals; referents), suggestion ×1 (D19 reference).

### Completeness

**Summary**: Well populated; the README work owed now that PP-1083 has merged is only partly captured.

**Findings**: major ×1 (README work partly specified), minor ×2 (Dependencies merge order; Context as planned).

### Dependency

**Summary**: The PP-1083 coupling is mapped carefully but is stale; `ci-experiment:runs` output, its README text, the ledger rule and D4/D19 become wrong once this lands.

**Findings**: major ×2 (`ci-experiment:runs` output; ledger and D4/D19), minor ×2 (merge order; PP-1022 Blocks), suggestion ×1 (task-source record).

### Scope

**Summary**: Right-sized single story; edges are the candidate behaviour ahead of a producer, the unclear `ci-experiment:runs`/ledger scope, and the conditional docs wording.

**Findings**: minor ×2, suggestion ×1.

### Testability

**Summary**: Highly testable; the test-count criterion may pass without the flag and several requirement clauses lack a criterion.

**Findings**: major ×2 (test-count criterion; "not compared" rule unchecked), minor ×5.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-28T17:34:44+00:00

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Clarity**: "Run that counts" used against its README definition — Resolved
- 🟡 **Clarity / Completeness / Testability**: Requirement 10 vague; "not compared" rule unchecked — Resolved (Requirements 10 to 12 and their criteria)
- 🟡 **Dependency**: `ci-experiment:runs` output and README description — Resolved
- 🟡 **Dependency**: PP-1014 ledger rule and D4/D19 — Resolved
- 🟡 **Testability**: Test-count criterion could pass without the flag; summed case untested — Resolved
- 🔵 Merge-order wording, PP-1022 Blocks, candidate scope, other-OS set-aside, critical path OS, pooled spreads, precedence, golden content, referents, D19 reference — Resolved

### New Issues Introduced

- 🔵 **Clarity**: Requirement 2/5 referents for the critical path and "as today" — fixed after this pass
- 🔵 **Completeness**: Comparing-runs failing-task and test-count sentences not named in Requirement 11 — fixed after this pass
- 🔵 **Completeness / Testability**: Ledger **Re-runs** field and introduction not covered by Requirement 12's criterion — fixed after this pass

### Assessment

Only minor findings remained, and each was addressed in the item. The work
item is ready for planning.
