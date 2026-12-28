---
type: "work-item-review"
id: "PP-1022-redesign-or-remove-release-guard-review-1"
title: "Work Item Review: Redesign or remove release-guard"
date: "2026-12-25T12:06:46+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
parent: "work-item:PP-1014"
target: "work-item:PP-1022"
work_item_id: "PP-1022"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 10
tags: ["build-system", "ci", "release-guard", "gate-change"]
last_updated: "2026-12-25T12:42:35+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Redesign or remove release-guard

**Verdict:** REVISE

PP-1022 states its purpose and expected saving clearly, sits cleanly in
PP-1014's Stage 1, and records the gate-change approval and its condition.
But it is still the extracted skeleton: its Context does not say what
release-guard protects, its Requirements are an option menu with no way to
choose and two options that do not meet its own outcome, and its two
Acceptance Criteria check time saved and paperwork but not that release
safety is kept. Twelve major findings across all five lenses put it well
past the revise threshold.

### Cross-Cutting Themes

- **What release-guard guards is never stated, so nothing checks it is
  kept** (flagged by: completeness, scope, testability, dependency) — the
  marker surviving strip and LTO, `compile_error!` firing in release, and
  the release-only version stamp are absent, so a replacement could meet
  every criterion while checking none of them.
- **The option set and the outcome disagree** (flagged by: clarity,
  scope, completeness) — (a) is diagnostics, (d) still runs both builds,
  and removal and the move to `main` and nightly appear only in the
  Summary; "pay for" can mean critical-path time or compute.
- **How the design is chosen, and from what evidence, is missing**
  (flagged by: scope, clarity, testability, completeness) — no decision
  point, no record of the chosen option and the rejected ones.
- **PP-1063 is in the frontmatter but not the body** (flagged by:
  dependency, completeness, clarity) — and the approval condition names
  only PP-1043.
- **The success measure is underspecified** (flagged by: testability,
  clarity) — no named figure, OS, test-count treatment after the gate
  change's mappings, coverage check or post-merge comparison.

### Findings

#### Major

- 🟡 **Testability**: No criterion verifies that the replacement still
  detects what release-guard detects
  **Location**: Acceptance Criteria
  The criteria cover time saved and ledger records only; option (b) could
  meet both while checking none of the guarded behaviours.
- 🟡 **Testability**: Requirement that the prerelease's real marker scan
  stays has no criterion
  **Location**: Requirements
  The precondition the whole gate change rests on is never verified.
- 🟡 **Testability**: "No longer pay for two LTO release builds" does not
  say which observable outcome counts
  **Location**: Acceptance Criteria
  No figure, OS or per-option meaning of "pay for" is named.
- 🟡 **Testability**: The decision rule's lane test-count check conflicts
  with a gate change that removes tests
  **Location**: Acceptance Criteria
  The item does not say counts are judged after the gate change's
  mappings.
- 🟡 **Clarity**: Option (d) contradicts the outcome "pull requests no
  longer pay for two LTO release builds"
  **Location**: Requirements
  (d) keeps both builds on every pull request.
- 🟡 **Clarity**: Unclear whether moving release-guard to `main` and
  nightly is in scope
  **Location**: Summary
  The move appears only in a sentence fragment in the Summary.
- 🟡 **Scope**: Option menu includes options that do not deliver the
  stated outcome
  **Location**: Requirements
  (a) duplicates PP-1043's diagnostics; (d) only moves the builds.
- 🟡 **Completeness**: Acceptance Criteria are an explicit skeleton
  **Location**: Acceptance Criteria
  Neither criterion describes the finished state.
- 🟡 **Completeness**: Context gives pointers instead of the forces behind
  the work
  **Location**: Context
  What release-guard is, protects and why fidelity matters are missing.
- 🟡 **Completeness**: Requirements list options but not the work or how
  to choose
  **Location**: Requirements
  No sequence from evidence to design to implementation.
- 🟡 **Dependency**: PP-1063 is in `blocked_by` but missing from the
  Dependencies section and the approval condition
  **Location**: Dependencies
  Options could be compared under the old pooled rule.
- 🟡 **Dependency**: The marker-scan constraint is not linked to PP-1026
  **Location**: Requirements
  PP-1026 restructures the prerelease where the scan runs.

#### Minor

- 🔵 **Clarity**: Ambiguous referents for "it" and "its low risk"
  **Location**: Summary
- 🔵 **Clarity**: Requirements list options without saying how one is
  chosen or combined
  **Location**: Requirements
- 🔵 **Clarity**: Second criterion's approval wording conflicts with the
  approval already granted
  **Location**: Acceptance Criteria
- 🔵 **Clarity**: Project-specific terms used without definition or a
  pointer
  **Location**: Summary
- 🔵 **Clarity / Completeness**: Dependencies section omits PP-1063
  **Location**: Dependencies
- 🔵 **Completeness**: Open Questions says "None yet" while the central
  design choice is open
  **Location**: Open Questions
- 🔵 **Scope**: Summary and Requirements describe different option sets
  **Location**: Summary
- 🔵 **Scope**: Design decision and implementation are bundled without a
  stated decision point
  **Location**: Requirements
- 🔵 **Scope**: What the replacement must keep covering is only partly
  stated
  **Location**: Requirements
- 🔵 **Dependency**: Release-only version stamping overlaps PP-1042
  **Location**: Requirements
- 🔵 **Dependency**: Release target dir and cache options overlap PP-1017
  **Location**: Requirements
- 🔵 **Dependency**: Coordination with PP-961 (`default` mirroring CI) not
  captured
  **Location**: Dependencies
- 🔵 **Testability**: Gate-change criterion does not require the coverage
  check to confirm the mapping
  **Location**: Acceptance Criteria
- 🔵 **Testability**: No criterion records which option was chosen or why
  **Location**: Requirements
- 🔵 **Testability**: Post-merge confirmation is not part of done
  **Location**: Acceptance Criteria

#### Suggestions

- 🔵 **Completeness**: Story does not name whose need is met
  **Location**: Summary
- 🔵 **Scope**: Option (c) reaches into the fixture-size lane and the
  cache-hygiene work
  **Location**: Requirements

### Strengths

- ✅ One measurable goal tied to one check, with a per-OS expected saving.
- ✅ The gate-change approval and its condition are stated and match the
  epic's gate-change decisions.
- ✅ The prerelease's real marker scan is named as the constraint the low
  risk depends on.
- ✅ The first criterion is tied to the epic's stratified, noise-aware
  decision rule rather than judgement by eye.
- ✅ Frontmatter edges match the epic's ordering, including the coverage
  chain (PP-1027, PP-1020, PP-1049) before the first gate change.

### Recommended Changes

1. **State what release-guard guards and require each property to stay
   checked before release** (addresses: no criterion verifies detection;
   Context gives pointers; what the replacement must keep covering;
   marker-scan criterion; PP-1042 overlap)
2. **Bring in E1's evidence and restate the options against it**, ruling
   (a) and (c) out as standalone designs and admitting removal and the
   move to `main` and nightly as candidates (addresses: option menu;
   option (d) contradiction; Summary/Requirements mismatch; `main` and
   nightly in scope)
3. **Add an explicit design decision step** that names what E1's macOS
   result must settle, records the choice and the rejected options, and
   is shown to the user before the gate change merges (addresses:
   decision point; how to choose; record of choice; approval wording;
   Open Questions)
4. **Define the success measure**: named figures per OS, judged within
   speed class under PP-1063 with its 2 s floor, test counts after the
   gate change's mappings, PP-1049's coverage check, and the post-merge
   comparison (addresses: which outcome counts; test-count conflict;
   coverage check; post-merge confirmation)
5. **Complete the Dependencies section**: PP-1063 in the body, PP-1026,
   PP-1042, PP-1017 and PP-961 as related (addresses: the dependency
   findings)
6. **Gloss project terms and name the beneficiary** (addresses: terms
   without definition; whose need is met; ambiguous referents)

## Per-Lens Results

### Clarity

**Summary**: The goal is clear, but the sections disagree on what counts
as success: option (d) keeps both builds on every pull request, and the
move to `main` and nightly appears only in the Summary. Several referents
and project terms depend on the epic or research to be understood.

**Strengths**: concrete cause, evidence and per-OS saving; options
traceable to research [3]; approval state consistent with the epic.

**Findings**:
- major, high, Requirements — Option (d) contradicts the outcome: say
  whether the outcome is critical-path time or builds no longer run, and
  mark which options meet it.
- major, medium, Summary — Unclear whether the move to `main` and nightly
  is in scope.
- minor, high, Summary — "it" and "its low risk" are ambiguous.
- minor, medium, Requirements — no statement of how one option is chosen
  or combined; (a) reads as a diagnostic step.
- minor, medium, Acceptance Criteria — approval wording versus the
  approval already granted; "the user" means the project decision-maker.
- minor, high, Summary — LTO, canary crate, marker mechanism, real marker
  scan, ledger, decision rule, fixture-size, baseline tests undefined.
- minor, high, Dependencies — PP-1063 missing from the body.

### Completeness

**Summary**: Every core section is present, but the substance is deferred:
Context only points, Acceptance Criteria are a two-item skeleton, and
Requirements list options with no way to choose.

**Strengths**: clear statement of intent; gate-change status explicit;
frontmatter complete; the marker-scan constraint captured.

**Findings**:
- major, high, Acceptance Criteria — skeleton deferred to refinement.
- major, high, Context — pointers instead of what release-guard protects.
- major, medium, Requirements — options but not the work or how to choose;
  removal and `main`/nightly missing.
- minor, medium, Open Questions — "None yet" while the design is open.
- minor, high, Dependencies — PP-1063 omitted.
- suggestion, low, Summary — beneficiary not named.

### Dependency

**Summary**: Upstream and downstream edges match the epic, but PP-1063 is
missing from the body and the approval condition, and couplings implied by
the item's constraints (PP-1026, PP-1042, PP-1017, PP-961) are absent.

**Strengths**: frontmatter edges filled and matching the epic; the
approval prerequisite stated; the coverage chain named as blockers; the
risk-bearing assumption called out.

**Findings**:
- major, high, Dependencies — PP-1063 missing from body and approval
  condition.
- major, medium, Requirements — marker scan not linked to PP-1026.
- minor, medium, Requirements — version stamping overlaps PP-1042.
- minor, medium, Requirements — cache entry overlaps PP-1017.
- minor, medium, Dependencies — PP-961 coordination not captured.

### Scope

**Summary**: One coherent, story-sized purpose, but loose boundaries: (a)
overlaps PP-1043, (d) does not meet the AC, the Summary's removal and
`main`/nightly paths are missing from Requirements, and the design
decision is bundled without a decision point.

**Strengths**: one measurable goal; explicit boundary with the prerelease;
gate-change approval stated; clean placement in Stage 1.

**Findings**:
- major, medium, Requirements — option menu includes options that do not
  deliver the outcome.
- minor, high, Summary — Summary and Requirements option sets differ.
- minor, medium, Requirements — design decision and implementation
  bundled without a decision point.
- minor, medium, Requirements — preserved guarantees only partly stated.
- suggestion, low, Requirements — option (c) reaches into fixture-size and
  PP-1017's cache entry.

### Testability

**Summary**: The decision rule gives the first criterion a real pass/fail
procedure, but nothing checks that the replacement still detects what
release-guard detects or that the prerelease scan stays, and the saving
criterion names no figure or platform.

**Strengths**: tied to the stratified decision rule; per-OS predicted
saving usable as a falsifier; gate change recorded against baseline tests;
the skeleton is stated openly.

**Findings**:
- major, high, Acceptance Criteria — no criterion that the replacement
  still detects each guarded failure, shown failing on a violating
  fixture.
- major, high, Requirements — no criterion that the prerelease scan stays.
- major, medium, Acceptance Criteria — no named figure, OS or meaning of
  "pay for".
- major, medium, Acceptance Criteria — lane test count versus a gate
  change that removes tests.
- minor, high, Acceptance Criteria — coverage check not required.
- minor, medium, Requirements — no record of the chosen option and why.
- minor, medium, Acceptance Criteria — post-merge comparison not part of
  done.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-25

**Verdict:** REVISE

The item was rewritten after pass 1: the guarded properties named, E1's
ubuntu evidence brought in, (a) and (c) ruled out, a design-choice step
deferred to E1's macOS result, and criteria for release safety, the
decision rule, coverage and the post-merge comparison.

### Previously Identified Issues
- 🟡 **Testability**: No criterion verifies the replacement detects what
  release-guard detects — Resolved
- 🟡 **Testability**: Marker scan staying has no criterion — Resolved
- 🟡 **Testability**: "No longer pay" names no figure — Resolved
- 🟡 **Testability**: Test count versus a removing gate change — Resolved
- 🟡 **Clarity**: Option (d) contradicts the outcome — Resolved
- 🟡 **Clarity**: `main` and nightly in scope unclear — Resolved
- 🟡 **Scope**: Option menu includes non-delivering options — Resolved
- 🟡 **Completeness**: Skeleton criteria; pointer-only Context; no way to
  choose — Resolved
- 🟡 **Dependency**: PP-1063 missing from the body; PP-1026 not linked —
  Resolved
- 🔵 Minor findings from pass 1 — Resolved

### New Issues Introduced
- 🟡 **Completeness / Clarity / Testability**: no criterion for the
  macOS fallback path
- 🟡 **Completeness / Clarity**: candidates not mapped to the guarded
  properties; property 4 under (b) unreconciled
- 🟡 **Clarity / Testability**: the design note had no place in the
  ledger's Gate change template
- 🟡 **Clarity**: fixtures described passing cases; the macOS slug
  holding E1's result unclear
- 🟡 **Testability**: canary fidelity unchecked; post-merge comparison
  had no threshold; merge-to-prerelease time unmeasured
- 🟡 **Dependency**: external preconditions (runner capacity, budgets,
  cache, token) and PP-1058 missing

### Assessment
Much improved; the item needed a second round on its fallback path, the
design note's home and the measurability of its timing claims.

## Re-Review (Pass 3) — 2026-12-25

**Verdict:** REVISE

### Previously Identified Issues
- All pass 2 majors — Resolved (fallback criterion, the design note in
  the iteration's Notes, violating fixtures, the canary fidelity check,
  a falsifier, merge-to-prerelease comparison, preconditions, PP-1058)

### New Issues Introduced
- 🟡 **Clarity / Testability**: the falsifier's "range from E1" could
  mean the lane or the job estimate, and had none for two candidates
- 🟡 **Testability**: canary fidelity could be met by one fixture
- 🟡 **Dependency**: PP-1063's calibration reads release-guard's own
  figure, an uncaptured downstream coupling

### Assessment
Three majors on the timing and calibration edges.

## Re-Review (Pass 4) — 2026-12-25

**Verdict:** REVISE

### Previously Identified Issues
- Pass 3 majors — Resolved (the figure, prediction and falsifier per OS,
  one fixture per fidelity attribute, the calibration coupling)

### New Issues Introduced
- 🟡 **Completeness / Testability**: no source for a macOS (b) or (d)
  prediction
- 🟡 **Dependency**: branch protection update for a required check not
  captured
- 🟡 **Testability**: the debug-assertion reference undefined; main-only
  jobs under (e) judged as pull-request jobs
- 🟡 **Clarity**: the gate change entry asked for fields its template
  lacks

### Assessment
Five majors, all on how evidence is recorded and judged.

## Re-Review (Pass 5) — 2026-12-25

**Verdict:** REVISE

### Previously Identified Issues
- Pass 4 majors — Resolved

### New Issues Introduced
- 🟡 **Completeness / Testability / Clarity**: (d) alone, not a gate
  change, left the release-safety criteria with no entry to read
- 🟡 **Clarity**: "take ubuntu first" read two ways
- 🟡 **Testability**: canary fidelity could be checked against a fixed
  copy

### Assessment
Three distinct majors, introduced by pass 4's own edits.

## Re-Review (Pass 6) — 2026-12-25

**Verdict:** REVISE

### Previously Identified Issues
- Pass 5 majors — Resolved (every design recorded in the Gate change
  section; ubuntu first as delivery order only; fidelity read from the
  prerelease's own settings)

### New Issues Introduced
- 🟡 **Clarity**: the saving figure's two sides undefined
- 🟡 **Testability**: `needs` checked as an edge, not an outcome; an
  added job not measured warm; a Cargo.toml fidelity test that could not
  pass

### Assessment
Four majors, narrowing to specific mechanisms.

## Re-Review (Pass 7) — 2026-12-25

**Verdict:** REVISE

### Previously Identified Issues
- Pass 6 majors — Resolved

### New Issues Introduced
- 🟡 **Clarity**: the guard reference had no referent once (b) stops
  building the binaries
- 🟡 **Testability**: the experiment-side falsifier had no consequence;
  the marker's survival path was not compared

### Assessment
Three majors on the canary and the falsifier.

## Re-Review (Pass 8) — 2026-12-25

**Verdict:** REVISE

### Previously Identified Issues
- Pass 7 majors — Resolved (the canary shares the seam code; opt-level
  compared; the experiment's shortfall waits on the user)

### New Issues Introduced
- 🟡 **Clarity**: where the guard reference is read from
- 🟡 **Testability**: a calibration criterion met by a failing
  calibration; no measure of merge-to-prerelease time for an added
  `main` job

### Assessment
Three majors; fixed by holding the debug-assertion reference in the
check, requiring the calibration to hold, and measuring
merge-to-prerelease end to end as PP-1046 does.

## Re-Review (Pass 9) — 2026-12-25

**Verdict:** REVISE

### Previously Identified Issues
- Pass 8 majors — Resolved (the guard reference's debug-assertion value
  held in the check; the calibration must hold; merge-to-prerelease
  measured end to end as PP-1046 does)

### New Issues Introduced
- 🟡 **Clarity**: two triggers for the macOS judging figure, with no
  precedence
- 🟡 **Testability**: no criterion judged whether the pull request's
  critical path actually got shorter

### Assessment
Two majors, at the revise threshold.

## Re-Review (Pass 10) — 2026-12-25

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Clarity**: macOS judging figure precedence — Resolved (it applies
  only to an arm that stays below 5 runs per class; a fallback-named
  figure stands unless the experiment-clock decision replaces it)
- 🟡 **Testability**: critical path not judged — Resolved (median
  critical path per class recorded on both sides; a gap a job outside
  the jobs under test causes waits on the user)

### New Issues Introduced
- 🟡 **Testability**: the prerelease-override fidelity fixture's expected
  outcome depended on whether the canary inherits the overrides — fixed
  after this pass: it fails only when the canary's build does not pick
  the change up, and passes when the overrides change for both
- 🔵 **Clarity**: three five-day clocks counted differently; the
  merge-to-prerelease prediction not asked for as a range (fixed after
  this pass: a range in seconds, 0–0 s when `main` is untouched); the
  release-path criterion's nested either/or; "calibration figure" and
  "classifying part" wording
- 🔵 **Testability**: "explained by a change outside this item" open
  ended; the release-path list self-declared; one falsifier bound across
  speed classes; the warm-restore re-check's consequence; per-asset scan
  evidence
- 🔵 **Dependency**: PP-1033, PP-1024 ordering for a shared scheduled
  workflow, PP-1042 and PP-1026 couplings in one direction only
- 🔵 **Scope / Completeness**: calibration ownership left to the design
  note; ubuntu delivery tied to macOS by default; design-note
  obligations stated only in Dependencies

### Assessment
One major finding, fixed after this pass, and minor polish remaining.
The item is ready: the design choice is deliberately deferred to E1's
macOS result, every guarded property must stay checked on every path to
a release, and each timing claim is judged within speed class under
PP-1063 with the 2 s floor.
