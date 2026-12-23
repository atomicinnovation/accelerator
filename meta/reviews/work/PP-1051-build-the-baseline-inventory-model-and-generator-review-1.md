---
type: "work-item-review"
id: "PP-1051-build-the-baseline-inventory-model-and-generator-review-1"
title: "Work Item Review: Build the baseline inventory model and generator"
date: "2026-12-21T10:14:31+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
target: "work-item:PP-1051"
relates_to: ["work-item-review:PP-1027-record-the-ci-baseline-inventory-review-1"]
work_item_id: "PP-1051"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 2
tags: []
last_updated: "2026-12-21T10:15:59+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Build the baseline inventory model and generator

**Verdict:** REVISE

The item is precise, well bounded against PP-1027 and PP-1049, and
unusually strong on verification: round-trip text forms against hostile
characters, a literal encoding pin, a version-to-digest table and a
named-error fixture per invariant. The lenses found index facts from the
recorded choices that no criterion checks, inputs to the regeneration
that were not named, derivation criteria a naive rule would pass, and a
command-keyed check rule stated three ways. A wrong claim about the tool
was also found when checking against the code: the tool's ubuntu stratum
is already unsplit by CPU count (`Stratum.parse` in
`tasks/shared/ci_timing/comparison.py`), so the new task does no pooling.

### Cross-Cutting Themes

- **Index facts from the recorded choices are unchecked** (flagged by:
  completeness, testability) — the cut-off, first improvement merge,
  overlapping runs, runs left out with reasons, no-improvement evidence,
  the API read log and PP-1033 ancestry had no criterion.
- **Terms imported from PP-1027** (flagged by: completeness, clarity) —
  the recorded-choice terms are defined only in PP-1027.
- **Critical path placement** (flagged by: clarity, testability) — the
  criterion placed it "in the macOS 3-CPU stratum", the requirement under
  that heading but outside every stratum's spreads.

### Findings

#### Major

- 🟡 **Completeness / Testability**: Several index-only facts have no
  acceptance criterion
  **Location**: Acceptance Criteria
  A generator that drops or mis-renders the recorded-choice facts passes
  every criterion.
- 🟡 **Testability**: Regeneration inputs omit the git history and the
  workflow files the task reads
  **Location**: Requirements: Where and how
  The source of `main.yml` and `runtime-pin-guard.yml` at the run's commit
  and the role of git history in byte-for-byte output were unstated.
- 🟡 **Testability**: Derivation criteria do not require fixtures that
  reject a naive implementation
  **Location**: Acceptance Criteria (baseline `main` run, lane source runs)
- 🟡 **Testability**: The expected reason for a not-run job or step has no
  stated source
  **Location**: Acceptance Criteria (not-run jobs, checks, steps)
- 🟡 **Clarity**: Command-keyed check rule is defined three conflicting
  ways
  **Location**: Requirements: Checks; step attribution criterion;
  Technical Notes
- 🟡 **Dependency**: PP-1049 does not record the edge this item declares
  **Location**: Dependencies
  PP-1049's `blocked_by` and body do not name PP-1051 or its shared
  module. Outside this item's file; for the coordinator.
- 🟡 **Scope**: Shared model and text forms bundled with the full
  generator, delaying the PP-1049 unblock
  **Location**: Requirements: Where and how; Acceptance Criteria
  Suggests a further split of the module from the generator. A design
  decision; raised with the coordinator.

#### Minor

- 🔵 **Clarity**: Critical path described as both outside every stratum
  and in the macOS 3-CPU stratum
- 🔵 **Clarity**: Invariant "identities are not reported in its lane
  source run" has two readings
- 🔵 **Clarity / Completeness**: Recorded-choices terms imported from
  PP-1027 are undefined here
- 🔵 **Clarity**: Dangling referents "which the new task does" and "under
  the same identity rule"
- 🔵 **Dependency**: PP-1050 is a forward reference to an item that does
  not yet exist
- 🔵 **Dependency**: PP-1029 is given a rerun duty but is not named in
  Dependencies
- 🔵 **Scope**: Timing figures are a separable concern from the coverage
  inventory
- 🔵 **Scope**: Recorded-choices format embeds PP-1027's run-window policy
- 🔵 **Testability**: The copy-digest criterion checks only that digests
  are present
- 🔵 **Testability**: "No network access" is shown only by a
  self-reported counter
- 🔵 **Testability**: No defined procedure for checking that index values
  match the JSON

#### Suggestions

- 🔵 **Clarity**: A work item (PP-1029) is named as an actor who reruns
  the task

### Strengths

- ✅ Core terms are defined where they first appear and used
  consistently; "the inventory" is pinned to both files.
- ✅ The split boundary is explicit and enforced: Out of scope hands the
  real runs to PP-1027 and coverage checking to PP-1049, and a criterion
  forbids writing under `meta/measurements/`.
- ✅ The reference text-form criterion lists the hostile characters,
  passes a form on a real command line, and pins literal encodings.
- ✅ The figures criterion requires a hand-computed fixture covering the
  subtle cases.
- ✅ Each invariant has its own named error and fixture case; the
  version-to-digest table makes "bump the version" mechanical.
- ✅ PP-1050 is reasoned out as a non-blocker and later changes to the
  shared code are bound by the regeneration rule.

### Recommended Changes

1. **Add a criterion for the recorded-choice index facts** (addresses:
   index-only facts unchecked)
2. **Name the workflow file in each copy as an input and say the output
   never depends on which commits git holds** (addresses: regeneration
   inputs)
3. **Name discriminating fixture cases in the derivation criteria**
   (addresses: naive implementation passes)
4. **State the not-run reason's source: the `if:` condition or an
   awaited approval** (addresses: not-run reason)
5. **State one command-keying rule and drop the Technical Note**
   (addresses: command-keyed rule)
6. **Correct the ubuntu stratum claim; align the critical path and
   invariant wording; point recorded-choice terms at PP-1027** (addresses:
   wrong claim, minors)

## Per-Lens Results

### Clarity

**Summary**: Dense but mostly precise; terms are defined and applied
consistently. Real problems: the command-keying rule contradicts itself,
the critical path placement is inconsistent, one invariant has two
readings, and PP-1027 terms are used undefined.

**Findings**: one major (command-keyed check rule, high), four minor
(critical path placement, invariant readings, PP-1027 terms, dangling
referents), one suggestion (PP-1029 as actor).

### Completeness

**Summary**: Every section is present and substantive. The main gap is
index facts with no criterion; a smaller one is PP-1027 terms without a
pointer.

**Findings**: one major (index-only facts, medium), one minor (PP-1027
terms).

### Dependency

**Summary**: Couplings well mapped. PP-1049 does not record the reciprocal
edge; PP-1050 does not yet exist; PP-1029's rerun duty is only in
`relates_to`.

**Findings**: one major (PP-1049 edge, high), two minor (PP-1050 forward
reference, PP-1029 coupling).

### Scope

**Summary**: The line against PP-1027 is clean, but the item still bundles
the shared model and text forms, the coverage generator and the timing
figures.

**Findings**: one major (module bundled with generator, medium), two minor
(figures separable, recorded-choices embeds window policy).

### Testability

**Summary**: Unusually strong; gaps are unchecked index facts, unnamed
regeneration inputs, non-discriminating derivation fixtures and an
unspecified not-run reason.

**Findings**: four major (index facts, regeneration inputs, derivation
fixtures, not-run reason), four minor (digest presence only, offline shown
by counter, critical path wording, index-JSON matching procedure).

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-21T10:15:59+00:00

**Verdict:** COMMENT

Re-ran clarity, completeness and testability. Dependency and scope were
not re-run: their majors are outside this item's file or are a design
decision, and are carried forward as open below.

### Previously Identified Issues

- 🟡 **Completeness / Testability**: Index-only facts unchecked — Resolved
  (new recorded-choices criterion)
- 🟡 **Testability**: Regeneration inputs — Resolved (copies hold the
  workflow file; output never depends on which commits git holds)
- 🟡 **Testability**: Derivation criteria not discriminating — Resolved
- 🟡 **Testability**: Not-run reason source — Resolved for `main.yml` jobs
- 🟡 **Clarity**: Command-keyed check rule — Resolved (one rule in
  "Checks"; Technical Note removed; criterion now points at it)
- 🟡 **Dependency**: PP-1049 does not record the edge — Still present
  (PP-1049's file; for the coordinator)
- 🟡 **Scope**: Module bundled with generator — Still present (design
  decision; raised with the coordinator)
- 🔵 Critical path placement, invariant readings, PP-1027 terms, dangling
  referents, wrong ubuntu stratum claim — Resolved

### New Issues Introduced

None at major. Open minors, recorded and not addressed:

- 🔵 **Completeness**: Recorded choices' format version has no criterion
- 🔵 **Testability**: No criterion checks per-pipeline not-run jobs (a
  push-only job listed as not run in the pull-request pipeline)
- 🔵 **Testability**: No defined reason source for a scheduled workflow's
  skipped jobs or steps
- 🔵 **Clarity**: "From exactly these inputs" sits beside the git
  ancestry check
- 🔵 **Clarity**: Two subjectless bullets at the end of "Where and how"
- 🔵 **Clarity**: Commit `2022045a` named without saying what it marks
- 🔵 Pass-1 minors not addressed: PP-1050 forward reference; PP-1029
  rerun duty not in Dependencies; figures separable; recorded-choices
  format embeds PP-1027's window policy; copy digest checks presence
  only; offline shown by a self-reported counter; index-to-JSON matching
  procedure; PP-1029 named as an actor

### Assessment

Ready for planning, subject to the coordinator's call on the two
carried-forward majors: whether to split the shared module from the
generator, and adding the reciprocal PP-1051 edge to PP-1049.
