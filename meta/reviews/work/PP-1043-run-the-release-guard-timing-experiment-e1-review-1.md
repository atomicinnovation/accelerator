---
type: "work-item-review"
id: "PP-1043-run-the-release-guard-timing-experiment-e1-review-1"
title: "Work Item Review: Run the release-guard timing experiment (E1)"
date: "2026-12-21T02:53:28+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
parent: "work-item:PP-1014"
target: "work-item:PP-1043"
work_item_id: "PP-1043"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 5
tags: []
last_updated: "2026-12-21T09:02:46+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Run the release-guard timing experiment (E1)

**Verdict:** REVISE

A precise, well-bounded spike: four enumerated questions, a diagnostics-only
candidate against an unperturbed baseline, a named perturbation figure, a
time-box with a stop condition and checkable ledger deliverables. Three major
findings push the verdict to REVISE: the failure paths of the A/A gate are
undefined, question 4's runner-sharing slowdown has no measurement, and the
Actions budget/cache-state precondition the restore questions rely on is not
captured.

### Cross-Cutting Themes

- **The A/A bias path has no exit** (flagged by: completeness, scope,
  testability, clarity) — only "accepted" is named as bias, "rejected" and
  "too few runs" have no outcome, "bias fixed" has no check, and nobody owns
  the fix or says what the spike delivers meanwhile.
- **The output promises more than the runs measure** (flagged by: scope,
  testability) — runner contention (question 4, option (d)) and option (c)
  need data neither arm collects.
- **Phase 9 and E1 share one item** (flagged by: scope, dependency,
  completeness) — one time-box, an unbounded step 8 wait, and PP-1015's
  closure downstream of this item without being recorded.

### Findings

#### Major

- 🟡 **Testability**: A/A gate covers only "accepted", and the bias hold has no exit condition
  **Location**: Acceptance Criteria
  The rule can also return rejected or too few runs; "until the bias is fixed" names no check.
- 🟡 **Testability**: Runner-sharing slowdown in question 4 has no measurement design
  **Location**: Requirements §2
  No arm runs release-guard alone, so the contention figure can only be inferred.
- 🟡 **Dependency**: Actions budget / cache-state risk not captured
  **Location**: Dependencies
  The epic's budget runs out 22–28 December, after which the cache is read-only; E1's restore questions depend on `main`'s entries staying put.

#### Minor

- 🔵 **Scope**: Phase 9 verification and PP-1015 closure bundled into the spike
  **Location**: Requirements §1
- 🔵 **Scope**: One time-box covers Phase 9 and E1 with no allocation; harness defects have no owner
  **Location**: Time-box
- 🔵 **Scope**: Estimates for options (c), (d) and contention go beyond the runs
  **Location**: Requirements §5
- 🔵 **Completeness**: No section to hold the findings
  **Location**: Requirements §5
- 🔵 **Completeness**: Step 8 exit criterion has no bound
  **Location**: Acceptance Criteria
- 🔵 **Dependency**: PP-1015's closure, and PP-1016/PP-1028 inheriting step 10, not recorded
  **Location**: Dependencies
- 🔵 **Dependency**: GitHub token not named
  **Location**: Dependencies
- 🔵 **Testability**: No outcome when a Phase 9 live check fails
  **Location**: Acceptance Criteria
- 🔵 **Testability**: "Lands at least 5 repetitions" not tied to compare-ci's counted values
  **Location**: Acceptance Criteria
- 🔵 **Testability**: "Every template field filled" conflicts with the template's Decision values; Measured saving unspecified
  **Location**: Acceptance Criteria
- 🔵 **Testability**: `--timings` figures not named
  **Location**: Acceptance Criteria
- 🔵 **Clarity**: "E1" names both the research's group and this one experiment
  **Location**: Summary
- 🔵 **Clarity**: Repetition target per arm and OS vs per 3-CPU stratum
  **Location**: Requirements §3
- 🔵 **Clarity**: Unclear whether `measure:compare-ci` is available
  **Location**: Requirements §1
- 🔵 **Clarity**: "A saving experiment" out of scope vs Phase 9 step 10
  **Location**: Out of scope
- 🔵 **Clarity**: When step 9 counts as done before E1's first push
  **Location**: Requirements §1
- 🔵 **Clarity**: Unclear referents for "upper bound" and "reports the options"; ambiguous "it" in the restore condition
  **Location**: Requirements §2–3, Time-box

#### Suggestions

- 🔵 **Completeness**: Open Questions says None while the bias outcome is undecided
- 🔵 **Testability**: No check that the candidate changes nothing the lane builds
- 🔵 **Clarity**: Project jargon used without gloss

### Strengths

- ✅ Four enumerated questions, each tied to a PP-1022 decision and an acceptance criterion.
- ✅ The Phase 9 gating table makes sequencing explicit.
- ✅ An unperturbed baseline with a named perturbation figure and an upper-bound fallback.
- ✅ An explicit falsifier, so the spike can refute the research.
- ✅ A time-box with an early-stop condition; clear out-of-scope lines.
- ✅ Frontmatter and dependencies consistent; Drafting Notes explain non-obvious choices.

### Recommended Changes

1. **Define the A/A outcomes** (addresses: A/A gate, bias exit, Open Questions, step 9 timing) — passing verdict is within noise; accepted or rejected means bias, recorded with a follow-up item outside this time-box; "fixed" means a repeat A/A within noise; meanwhile findings carry figures without judged comparisons.
2. **Make the contention and option (c)/(d) figures honest** (addresses: question 4, scope of output) — named estimate methods from the same runs, labelled as estimates.
3. **Capture the budget, cache state, token and reverse couplings** (addresses: dependency findings).
4. **Tighten the criteria** (addresses: counted values, ledger field values, timings figures, failed Phase 9 checks, step 8 bound, candidate diff).
5. **Clarity fixes** (addresses: E1 naming, compare-ci availability, saving scope, referents).
6. **Add a Findings section** (addresses: no home for findings).

## Per-Lens Results

### Clarity

**Summary**: Precise and dense; problems are local — "E1" means two things, the repetition count is stated two ways, some conditionals (compare-ci availability, saving scope, A/A bias) read more than one way, and some jargon is unglossed.

**Findings**: eight minor, one suggestion, as listed above.

### Completeness

**Summary**: Everything a spike needs is present; small gaps: no Findings section, an unbounded step 8 criterion, and an undecided bias outcome under "Open Questions: None".

**Findings**: two minor, one suggestion, as listed above.

### Dependency

**Summary**: Blockers and consumer well mapped; missing the Actions budget/cache-state coupling, the reverse coupling of PP-1015's closure (and PP-1016/PP-1028 for step 10), and the GitHub token.

**Findings**: one major, two minor, as listed above.

### Scope

**Summary**: Well bounded; bundles PP-1015's Phase 9 under one time-box, has no exit for a biased harness, and promises option estimates beyond what the runs measure.

**Findings**: four minor, as listed above.

### Testability

**Summary**: Unusually testable for a spike; gaps in failure paths (Phase 9 failures, non-accepted A/A verdicts), in question 4's measurement and in a few criteria's precision.

**Findings**: two major, four minor, one suggestion, as listed above.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-21

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Testability**: A/A gate covers only "accepted" — Resolved (every verdict now has an outcome)
- 🟡 **Testability**: Runner-sharing slowdown unmeasured — Resolved (named as an estimate with its method)
- 🟡 **Dependency**: Actions budget / cache state — Partially resolved (named, but not as a dated user decision)
- 🔵 Most minor findings — Resolved (Findings section, field values, counted values, token, reverse coupling, E1 naming, saving scope)

### New Issues Introduced
- 🟡 **Clarity**: A/A-failure rule conflicted with the always-recorded perturbation comparison
- 🟡 **Testability**: LTO/link split is not separable in stable `--timings`; no fallback measure
- 🟡 **Scope**: Phase 9 bundled with E1 (kept deliberately, as PP-1015's plan hands it here; now recorded in Drafting Notes)
- 🟡 **Dependency**: budget decision not recorded as a dated user action
- 🔵 A/A figure unnamed; task-level chance rejections; option (a) has no time saving; split-restore counting; step 8 deferral contradicted PP-1015's plan; early-stop and time-box-expiry outcomes; jargon

### Assessment
All addressed in the work item before pass 3: the perturbation comparison is recorded but marked unjudged after a failed A/A; question 3 uses the binary phase of elapsed time as its measure, with a numeric falsifier; the A/A figure is `job:aa-check-cli / ubuntu-latest`, with one repeat before a task-only rejection counts; option (a) reports its cost; counting uses the modal restored entry; step 8 follows the plan (this item's own PR qualifies, PP-1015 stays open until it runs); early-stop and expiry outcomes and an acceptance criterion added; the budget is a dated user decision.

## Re-Review (Pass 3) — 2026-12-21

**Verdict:** REVISE

Before this pass the item was corrected against the code on `main`:
`actions: write` is stripped by the harness generator
(`narrow_permissions`) and refused by the push guard; `measure:compare-ci`
groups experiment repetitions per `<slug> / <os>`; figures are spelt
`task:<slug> / <os>/test:integration:release-guard` and `job:<slug> /
<os>`; and Phase 9 is recorded as not yet run (held back by the in-run
budget, as designed). All five lenses re-ran.

### Previously Identified Issues
- 🟡 **Clarity**: A/A-failure rule vs perturbation comparison — Resolved
- 🟡 **Testability**: LTO/link split not separable — Resolved in Requirement 2, but the diagnostics criterion still asked for codegen and link separately (see below)
- 🟡 **Scope**: Phase 9 bundled with E1 — Resolved (accepted with recorded rationale; the scope lens now lists it as a strength)
- 🟡 **Dependency**: budget decision — Resolved (dated user decision)
- 🔵 Pass 2 minors — Resolved

### New Issues Introduced
- 🟡 **Testability**: Perturbation verdict may be rejected by construction — `crates:` regresses on any rise from zero, and only the candidate's log shows release-guard's cargo output; a flaky task also rejects
- 🟡 **Clarity**: Step 10's deferral said "if neither holds" where the run condition needs both
- 🔵 **Testability/Clarity**: Diagnostics criterion demanded a codegen/link split Requirement 2 allows to be unavailable
- 🔵 **Testability/Clarity**: Repetition count did not carry the same-restore-entry rule; entry chosen per arm, not per slug; no way to leave out single repetitions
- 🔵 **Clarity**: Falsifier counted workspace units, which rust-cache prunes; "a build" ambiguous
- 🔵 **Clarity**: E1's figure under test used before it was named
- 🔵 **Scope**: Option (c) seemed to need fixture-size data the candidate does not instrument (it already reaches the log: invoke runs its cargo with a pty)
- 🔵 **Scope**: No calendar ceiling on a budget pause; Summary understated question 4 and the option estimates
- 🔵 **Dependency**: Confirming prerelease's state and trigger not recorded
- 🔵 **Completeness**: Findings skeleton had no home for an early stop, premise changes or 5-CPU bonus data

### Assessment
All addressed before pass 4: the perturbation verdict is read through its named causes (task/job regressions are cost, the release-guard `crates:` regression is expected, a task failure gets one top-up and re-compare); step 10 moves whenever it has not been able to run; the criterion asks for unit start and wall times from which the binary phase is read; both arms compare on one `main` entry per slug, leaving out whole runs holding another entry; the falsifier counts third-party units only, in either build; E1's figure under test has its own bullet; option (c) reads fixture-size's units from the log; a five-working-day budget pause triggers the time-box record; the Summary names all deliverables; the prerelease is tied to the `prerelease` job with its current state; Findings gains "macOS (5-CPU, bonus)" and "Changes to PP-1022's premise, and any early stop".

## Re-Review (Pass 4) — 2026-12-21

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Testability**: Perturbation verdict rejected by construction — Resolved (causes read individually), but see the other-tasks gap below
- 🟡 **Clarity**: Step 10's "neither holds" — Resolved
- 🔵 Pass 3 minors (criterion split, one entry per slug, falsifier, figure under test, option (c), calendar ceiling, Summary, prerelease, Findings skeleton) — Resolved

### New Issues Introduced
- 🟡 **Testability**: A chance A/A verdict on the job figure (accepted or rejected, roughly one run in six with 5 values per arm) was read as harness bias without a repeat
- 🟡 **Testability**: Regressions of other integration tasks' figures had no reading in the perturbation check
- 🔵 **Clarity**: The ledger's Decision field carried the raw verdict, which the expected `crates:` rise makes "rejected"
- 🔵 **Scope**: A wait on a harness fix that gates E1 was neither excluded from the time-box nor bounded

### Assessment
All addressed before pass 5: every A/A verdict other than within noise or too few runs gets one top-up of 5 per arm and a re-compare, and only a repeated verdict counts as bias; other tasks' regressions get the same top-up, and a repeated one is stated as a contention cost of the diagnostics; the Decision field records each cause's reading; a harness-fix wait is excluded from the time-box and, past five working days, triggers the time-box record and the user's decision.

## Re-Review (Pass 5) — 2026-12-21

**Verdict:** COMMENT

Clarity, scope and testability re-ran (completeness and dependency had no findings in pass 4).

### Previously Identified Issues
- 🟡 **Testability**: Chance A/A verdict read as bias without a repeat — Resolved
- 🟡 **Testability**: Other integration tasks' regressions unread — Resolved
- 🔵 **Clarity**: Ledger Decision carried the raw verdict — Resolved
- 🔵 **Scope**: Harness-fix wait unbounded — Resolved

### New Issues Introduced
- 🟡 **Testability**: Topping up cannot clear a rejection caused by a task failure — `measure:compare-ci` rejects for a failed task in any candidate run it is given, so the failing run kept the second comparison rejected by construction
- 🔵 **Testability**: A chance regression of release-guard's own task time counted as a cost without a repeat
- 🔵 **Clarity**: "Three fields" depart from the template, then four named
- 🔵 **Scope**: The cost estimate left out the likely top-ups

### Assessment
One major, below the REVISE threshold, so COMMENT; all four were addressed anyway: a single "The repeat" rule in Requirement 1 now leaves a run holding a failed task out of the second comparison's run references (named in the record) and reads the failure as repeated only if the same task fails again in a top-up run; the release-guard task-time regression gets the repeat, the job's stricter test does not; the ledger sentence names the fields without a count; the cost note plans on about 20 repetitions per slug. The work item is ready.
