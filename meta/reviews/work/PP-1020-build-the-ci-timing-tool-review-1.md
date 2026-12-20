---
type: "work-item-review"
id: "PP-1020-build-the-ci-timing-tool-review-1"
title: "Work Item Review: Build the CI timing tool"
date: "2026-12-20T16:21:21+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
parent: "work-item:PP-1014"
target: "work-item:PP-1020"
work_item_id: "PP-1020"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 4
tags: []
last_updated: "2026-12-20T17:28:54+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Build the CI timing tool

**Verdict:** REVISE

A well-populated, carefully reasoned story whose epic definitions,
thresholds and boundary with PP-1015 are clear, and whose acceptance
criteria mostly have real oracles. The weaknesses are in the comparison
rule (which figure is judged, what the verdicts are, whether a stratum
selects runs or jobs), in figures with no oracle (critical paths, lane
identities, the release estimate), in implied work with no requirement
(test-reporter changes, first allowances), and in the item's size: five
separately deliverable capabilities in one story that blocks 23 siblings.

### Cross-Cutting Themes

- **Test-reporter changes are implied but unowned** (flagged by:
  completeness, scope, dependency, testability) — Playwright and Vitest
  lanes need a reporter that names each test, but no requirement,
  criterion or ordering covers the change.
- **The decision rule's judged figure is unspecified** (flagged by:
  clarity, testability) — "the candidate's median" has no referent among
  the many medians reported.
- **CPU-count change timing** (flagged by: scope, dependency, testability)
  — runs before it cannot be stratified, so it should land early, and AC1
  cannot be met for runs before it.

### Findings

#### Major

- 🟡 **Clarity**: Decision rule's 'candidate's median' and 'lane test count
  falls' have no single referent
  **Location**: Requirements: Comparing runs
  The comparison reports many medians but the acceptance clause never says
  whose median it means, nor what a lane count is compared against.
- 🟡 **Clarity**: Verdict vocabulary differs between Requirements and
  Acceptance Criteria
  **Location**: Acceptance Criteria
  'within noise' appears only in the criteria; the verdict set is not
  listed.
- 🟡 **Clarity**: Unclear whether a stratum filters runs or jobs, and how it
  relates to qualification
  **Location**: Requirements: Comparing runs
  A stratum is a job property, yet the comparison lists left-out runs.
- 🟡 **Completeness / Scope / Dependency**: Reporter changes for Playwright
  and Vitest lanes are implied but not stated, nor ordered before PP-1027
  **Location**: Requirements; Assumptions; Technical Notes
  No requirement or criterion says this item makes the change.
- 🟡 **Scope**: One story bundles five separately deliverable capabilities
  **Location**: Requirements
  Reader, record, comparison, release estimate and accuracy check could
  each ship on their own; 23 items wait on all five.
- 🟡 **Scope**: CPU-count workflow change is independent and time-sensitive
  but bundled
  **Location**: Requirements: The workflow change
  Holding it until the whole tool is done delays stratifiable runs.
- 🟡 **Dependency**: The PP-1029 preserved-copy format is a shared contract
  with no ordering
  **Location**: Dependencies
- 🟡 **Dependency**: Reading PP-1015's experiment-workflow runs is implied
  but not required
  **Location**: Requirements: Reading a run / The workflow change
- 🟡 **Testability**: AC1 cannot be met for runs recorded before the
  CPU-count and reporter changes
  **Location**: Acceptance Criteria
- 🟡 **Testability**: No oracle for critical paths, lane test identities or
  the runner/lock split
  **Location**: Requirements: What a record holds
- 🟡 **Testability**: The figure the acceptance verdict is judged on is not
  specified
  **Location**: Requirements: Comparing runs
- 🟡 **Testability**: Accuracy AC requires mappings for appendix figures the
  tool cannot produce
  **Location**: Acceptance Criteria

#### Minor

- 🔵 **Clarity**: Failure attribution target differs: 'task or test' vs the
  step `Finalise prerelease`
  **Location**: Acceptance Criteria
- 🔵 **Clarity**: 'Signature' means two different things
  **Location**: Requirements: What a record holds
- 🔵 **Clarity**: 'Release-only step', 'allowance' and 'release job's
  critical path' used without definition
  **Location**: Requirements: The release estimate
- 🔵 **Completeness**: Initial content of the release allowances file is not
  stated
  **Location**: Requirements: The release estimate
- 🔵 **Scope**: Release estimate sits on the critical path of 23 blocked
  items it does not serve
  **Location**: Requirements: The release estimate
- 🔵 **Dependency**: Concurrent `main.yml` edits by PP-1039 and PP-1033 are
  not noted
  **Location**: Dependencies
- 🔵 **Dependency**: Coordination with PP-961 on CI/`default` mirroring is
  not captured
  **Location**: Dependencies
- 🔵 **Testability**: Release estimate criterion has no expected value or
  matching case
  **Location**: Acceptance Criteria
- 🔵 **Testability**: Comparison fixtures omit exclusion, stratum and
  boundary cases
  **Location**: Acceptance Criteria
- 🔵 **Testability**: Qualification and failure-signature criteria lack
  named inputs and some outcomes
  **Location**: Acceptance Criteria

#### Suggestions

- 🔵 **Clarity**: Summary's 'every PP-1014 target, criterion and decision'
  is broader than the stated scope
  **Location**: Summary
- 🔵 **Clarity**: Minor referent ambiguities: 'every test run', 'whether
  the job saved', 'without it'
  **Location**: Requirements: What a record holds
- 🔵 **Scope**: Unclear whether the post-merge comparison is in this tool's
  scope
  **Location**: Requirements: Comparing runs
- 🔵 **Dependency**: Dependency on the `gh` CLI and its log behaviour is not
  recorded
  **Location**: Technical Notes / Requirements: Reading a run
- 🔵 **Testability**: Request-count criterion checks that a number is
  printed, not that it is correct
  **Location**: Acceptance Criteria

### Strengths

- ✅ The epic's binding definitions (execution time, lane, qualifying run,
  decision rule) are restated, so the item stands alone.
- ✅ The boundary with PP-1015 is explicit, and out-of-scope work is owned
  (PP-1018, PP-1027, PP-1029).
- ✅ Requirements are grouped by capability, each with a matching
  acceptance criterion; thresholds agree across sections.
- ✅ The accuracy check gives a real oracle, and the offline-rebuild
  criterion is decisive.
- ✅ Timing risk on log expiry, API assumptions and token access are all
  stated.

### Recommended Changes

1. **Define the decision rule fully** (addresses: the clarity and
   testability decision-rule findings) — name the figure under test, list
   the verdicts, say that a stratum selects jobs, and state how
   qualification relates to the comparison.
2. **Make reporter changes and the CPU-count change explicit, early and
   ordered** (addresses: reporter-change, CPU-count timing findings) — add
   requirements and criteria, merge them first, before PP-1027.
3. **Give computed figures oracles** (addresses: testability findings) —
   fixtures for critical paths, lane identities, lock split, release
   estimate, comparison boundaries, qualification and signatures.
4. **Fix interfaces with siblings** (addresses: dependency findings) —
   saved-copy layout as the PP-1029 contract, experiment runs readable,
   PP-1039/PP-1033/PP-961 couplings, `gh` assumption.
5. **Decide whether to split the story** (addresses: scope findings).

## Per-Lens Results

### Clarity

**Summary**: Mostly precise; ambiguities concentrate in the comparison and
decision rule (judged figure, lane count reference, verdict set, stratum
level), plus step-versus-task attribution and two senses of 'signature'.

**Findings**: three major (decision-rule referent, verdict vocabulary,
stratum level), three minor (failure attribution target, signature,
release terms), two suggestions (Summary claim, referents).

### Completeness

**Summary**: Every section is present and substantive; gaps are implied
work not stated as requirements.

**Findings**: one major (reporter changes), one minor (initial
allowances).

### Dependency

**Summary**: Blocks list and log-expiry risk are well mapped; gaps are the
interfaces with siblings.

**Findings**: three major (PP-1029 format contract, PP-1015 experiment
runs, reporter-change ordering), two minor (PP-1039/PP-1033 `main.yml`
edits, PP-961), one suggestion (`gh` CLI).

### Scope

**Summary**: One clear purpose and a well-drawn PP-1015 boundary, but five
separately deliverable parts bundled, and hidden reporter work.

**Findings**: three major (bundling, CPU-count change bundled, reporter
changes), one minor (release estimate on the critical path), one
suggestion (post-merge comparison scope).

### Testability

**Summary**: Strongly testable overall; several computed figures have no
oracle, AC1 cannot be met for pre-change runs, the judged figure is
unspecified, and AC4 requires impossible mappings.

**Findings**: four major (AC1, oracles, judged figure, AC4), three minor
(release estimate, comparison fixtures, qualification and signatures), one
suggestion (request count).

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-20

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Clarity**: Decision rule's judged median and lane-count reference — Resolved
- 🟡 **Clarity**: Verdict vocabulary — Resolved
- 🟡 **Clarity**: Stratum filters runs or jobs — Resolved
- 🟡 **Completeness / Scope / Dependency**: Reporter changes implied but unowned — Resolved
- 🟡 **Scope**: One story bundles five deliverable capabilities — Still present
- 🟡 **Scope**: CPU-count change bundled — Partially resolved (own pull request, merged first)
- 🟡 **Dependency**: PP-1029 format contract — Resolved
- 🟡 **Dependency**: PP-1015 experiment-workflow runs — Resolved
- 🟡 **Testability**: AC1 unmeetable for pre-change runs — Resolved
- 🟡 **Testability**: No oracle for critical paths, identities, lock split — Resolved
- 🟡 **Testability**: Judged figure unspecified — Resolved
- 🟡 **Testability**: Accuracy AC impossible mappings — Partially resolved
- 🔵 All pass-1 minors and suggestions — Resolved

### New Issues Introduced
- 🟡 **Clarity / Testability**: A critical path as figure under test conflicts
  with a one-OS, job-level stratum
- 🟡 **Clarity**: 'At least 5 runs in the stratum' unclear when a stratum
  selects jobs
- 🟡 **Testability**: Accuracy criterion lets any appendix figure be left out
- 🔵 Minors: task identity across jobs; zero-baseline rise; Gate done/Total
  columns; signature matching semantics; missing criteria for allowances,
  qualifying-only mode, non-Main workflows, invariant; lane count oracle;
  multi-reason qualification; PP-1015 invariant ordering; PP-1029 and
  PP-1018 hand-offs; allowance upkeep; precursor tracking; Summary scope

### Assessment
Clarity and testability majors fixed in pass 3 edits. Scope's split finding
remains.

## Re-Review (Pass 3) — 2026-12-20

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Clarity / Testability**: Critical path within a stratum — Resolved
- 🟡 **Clarity**: Counting runs in the stratum — Resolved
- 🟡 **Testability**: Accuracy leave-outs unbounded — Resolved
- 🔵 All pass-2 minors — Resolved, except precursor tracking (scope)
- 🟡 **Scope**: One story bundles several deliverable capabilities — Still present

### New Issues Introduced
- 🔵 **Clarity**: critical-path stratum on an ubuntu comparison; 5-run
  minimum for regressions on other figures; crate-workspace definition;
  'the gate' unnamed — all fixed after this pass
- 🔵 **Testability**: mapping completeness; tolerance for keys and booleans;
  fixtures for rejection by another figure, absent lane and critical-path
  regression; skipped tests in summary totals; 'not reported' on a named
  run; failing-test attribution — all fixed after this pass
- 🔵 **Dependency**: owner of flake signatures — fixed (PP-1024)
- 🔵 **Scope**: release estimate and accuracy check gate all 23 blocked
  items; precursors not tracked separately

### Assessment
Completeness has no findings; clarity, dependency and testability have only
minors, all addressed. The one remaining major is scope's: the story holds
five separately deliverable capabilities. Splitting it changes the backlog
structure and the blocks graph of 23 items, so it is referred for a
decision rather than made here.

## Re-Review (Pass 4) — 2026-12-20

**Verdict:** COMMENT

Lenses: scope, dependency (after the split the coordinator chose: option C).

### Previously Identified Issues
- 🟡 **Scope**: Story bundles several deliverable capabilities — Resolved.
  The CPU-count and reporter changes moved to draft-7ygd21, which blocks
  PP-1020 and PP-1027; the release estimate moved to draft-rrpnrv, which
  is blocked by PP-1020 and blocks PP-1026, PP-1023, PP-1042, PP-1019 and
  PP-1036.
- 🔵 **Scope**: Release estimate gates all blocked items — Resolved
- 🔵 **Scope**: Precursors not tracked separately — Resolved

### New Issues Introduced
- 🔵 **Scope**: failure attribution separable (kept, reason recorded);
  all-or-nothing blocker for 23 items (accepted); run discovery unowned
  (now the caller's); Summary exceptions (fixed)
- 🔵 **Dependency**: PP-1039 still names PP-1020 for CPU counts (retarget
  note added); PP-961 and PP-1033 unexplained (PP-961 dropped, PP-1033
  noted)

### Assessment
No critical or major findings remain. Ready for planning.
