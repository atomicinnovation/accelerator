---
type: "plan-review"
id: "2026-12-28-PP-1085-leave-set-aside-jobs-out-of-measure-compare-ci-review-1"
title: "Plan Review: Leave Set-Aside Repetition Jobs Out of measure:compare-ci Implementation Plan"
date: "2026-12-28T17:47:39+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-28-PP-1085-leave-set-aside-jobs-out-of-measure-compare-ci"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "standards", "usability", "documentation", "compatibility"]
review_number: 1
review_pass: 2
tags: []
last_updated: "2026-12-28T17:56:51+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Leave Set-Aside Repetition Jobs Out of measure:compare-ci Implementation Plan

**Verdict:** REVISE

The design is sound: one set-aside check at the existing admission seam,
a small domain value threaded through with defaults, byte-for-byte output
without the flag, and a decision log that explains every deliberate
omission. Three defects block it as written: an import cycle between the
new module and `figure_gathering.py`, a Phase 2 docs test that asserts the
removal of prose only Phase 3 rewrites (so Phase 2 is not mergeable on its
own), and README guidance that would have agents pass set-aside job IDs
the new refusal rejects.

### Cross-Cutting Themes

- **Import cycle** (flagged by: architecture, code-quality, correctness) —
  `SetAsideJobs.named` uses `run_reference` from `figure_gathering.py`,
  which itself must import `SetAsideJobs` for `Gathering`'s default.
- **Phase boundary of the README rewrite** (flagged by: documentation,
  standards, test-coverage, compatibility) — "reads every job" lives in
  **Failed repetitions**, rewritten only in Phase 3; between phases the
  README contradicts the flag.
- **Which job IDs to pass** (flagged by: usability, documentation,
  compatibility) — the arm's `set-aside jobs:` line includes jobs of runs
  not given; the README should point at the IDs beside each run holding a
  set-aside job.
- **`FiguresSeen.lane_jobs` reads set-aside jobs** (flagged by:
  architecture, code-quality, correctness) — a missed raw-record reader.
- **The job-ID key** (flagged by: code-quality, standards, compatibility)
  — undefined `_unset` predicate, no validator tying it to the reason, and
  the asymmetry with null-valued keys undocumented.

### Tradeoff Analysis

- **Phase independence vs phase size**: keeping docs in their own phase
  leaves an interim contradiction; folding every agent-facing text into the
  flag's phase makes that phase larger but each merge consistent.
  Recommendation: fold.

### Findings

#### Major

- 🟡 **Architecture / Code Quality / Correctness**: `set_aside.py` and `figure_gathering.py` would import each other
  **Location**: Phase 1, §2 and §4
  Move the run's reference next to `CiRunRecord` so dependencies run one way.
- 🟡 **Documentation / Standards / Test Coverage / Compatibility**: Phase 2 asserts removal of prose only Phase 3 rewrites
  **Location**: Phase 2, §1 and §4
  Phase 2 cannot pass alone, or ships a self-contradicting README.
- 🟡 **Usability / Documentation / Compatibility**: "Every set-aside job ID listed for the arm" can name jobs the flag refuses
  **Location**: Phase 3, §3
  Pass the IDs beside each run on the `runs holding a set-aside job` line.

#### Minor

- 🔵 **Correctness / Architecture / Code Quality**: `FiguresSeen.lane_jobs` still reads set-aside jobs
- 🔵 **Correctness**: D7's rationale does not hold for `task:`/`crates:` figures
- 🔵 **Correctness / Test Coverage**: "listed once" is ambiguous when the job is also on the critical path; precedence inside the path check unpinned
- 🔵 **Code Quality / Standards**: `_unset` undefined; no validator for job ID vs reason; asymmetric key undocumented
- 🔵 **Code Quality**: the domain value parses command-line text; test helpers pass ints
- 🔵 **Code Quality / Architecture**: set-aside reaches `failing_tasks` through a second channel; non-qualifying listing repeats `_admitted`'s filter
- 🔵 **Usability**: unknown-ID refusal stops at the first ID and gives no recovery hint
- 🔵 **Usability / Documentation**: help text does not say where job IDs come from
- 🔵 **Usability / Documentation**: the reason implies provenance the tool does not check
- 🔵 **Documentation**: the guard text does not say a summed count leaves out a set-aside job's tests
- 🔵 **Standards**: `test_run_ids_per_arm_are_the_runs_that_count` would keep a false name
- 🔵 **Test Coverage**: some tests omit the outcome without the flag (veto-skip could go unexercised)
- 🔵 **Test Coverage**: no test that a same-named job in another run is kept
- 🔵 **Test Coverage**: golden "differs" check too loose
- 🔵 **Test Coverage**: job ID parsing boundaries untested

#### Suggestions

- 🔵 **Correctness**: specify that the non-qualifying listing iterates `compared_jobs` (gates)
- 🔵 **Test Coverage**: pin `recalibration_needed` with a set-aside job beyond the spans
- 🔵 **Test Coverage**: pin the failing-task and guard clauses in the docs test
- 🔵 **Documentation**: ledger Re-runs should say what to record when no ID was given
- 🔵 **Compatibility**: state in the README JSON text that `job_id` appears only on set-aside entries; record in D4 why no version bump
- 🔵 **Architecture**: centralise set-aside checks behind `Gathering`

### Strengths

- ✅ One admission seam keeps a set-aside job out of every admitted-job consumer and gives it precedence.
- ✅ Pre-filtering records was rejected for a concrete, verified failure mode.
- ✅ `SetAsideJobs` is a small immutable domain value whose `holds` mirrors `Stratum.holds`; defaults leave every existing caller untouched.
- ✅ Byte-for-byte compatibility without the flag, pinned by existing goldens and a key-absence test.
- ✅ Every behavioural test is meant to state the outcome without the flag; per-class and pooled both pinned via the `compare` fixture.
- ✅ Refusals, flag declaration and naming follow existing conventions.

### Recommended Changes

1. **Move the run reference onto `CiRunRecord`** (addresses: import cycle) — `CiRunRecord.reference`; `set_aside.py` depends only on `record.py` and `errors.py`.
2. **Restructure into two phases** (addresses: Phase 2/3 boundary) — Phase 1 the comparison; Phase 2 the flag plus every text that tells an agent how to use it (README, `ci-experiment:runs` label, ledger template).
3. **Point the README and ledger at the IDs beside each run** (addresses: which IDs to pass) — and correct the work item's wording to match.
4. **Skip set-aside jobs in `FiguresSeen.across`; reword D7; define "listed once"** (addresses: correctness minors).
5. **Tighten the job-ID key** — `_absent` predicate, validator, private setter, documented asymmetry.
6. **Parse at the boundary, collect every unknown ID, point help at `ci-experiment:runs`, say the flag takes jobs on trust.**
7. **Sharpen tests** — contrasts without the flag, same-named job kept, precedence inside the path, exact `left_out`, parsing boundaries, recalibration, golden specifics, docs clauses, ledger test rename.

## Per-Lens Results

### Architecture

**Summary**: Fits the ci_timing architecture; import cycle must be fixed; `FiguresSeen.across` missed; per-reader checks scattered.

**Findings**: major ×1 (import cycle), minor ×1 (raw-reader inventory), suggestion ×1 (second channel to `failing_tasks`).

### Code Quality

**Summary**: Well designed; import cycle; job-ID rule not enforced in the model.

**Findings**: major ×1 (import cycle), minor ×4 (validator, `_unset`, parsing in domain value, scattered checks).

### Test Coverage

**Summary**: Thorough, test-first; Phase 2 docs test breaks phase independence; several contrasts and mutation guards missing.

**Findings**: major ×1 (Phase 2 docs test), minor ×5, suggestion ×2.

### Correctness

**Summary**: Mechanism holds; import cycle; `lane_jobs` missed; D7 wrong for task figures; "listed once" ambiguous.

**Findings**: major ×1 (import cycle), minor ×3, suggestion ×1 (gates).

### Standards

**Summary**: Follows conventions; Phase 2 test breaks mergeability; test name; conditional key without precedent.

**Findings**: major ×1 (Phase 2 test), minor ×2.

### Usability

**Summary**: Ergonomic flag; README would lead agents into a refusal.

**Findings**: major ×1 (arm-level IDs), minor ×3.

### Documentation

**Summary**: Docs first-class and pinned; Phase boundary and arm-level ID wording need fixing.

**Findings**: major ×2 (Phase boundary; arm-level IDs), minor ×2, suggestion ×2.

### Compatibility

**Summary**: Additive and byte-compatible; interop wording between the two tools; quiet v2 contract change.

**Findings**: minor ×2, suggestion ×1.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-28T17:56:51+00:00

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Architecture / Code Quality / Correctness**: import cycle — Resolved (`CiRunRecord.reference`; `set_aside.py` depends on `record.py` and `errors.py` only)
- 🟡 **Documentation / Standards / Test Coverage / Compatibility**: Phase 2 asserted removal of Phase 3 prose — Resolved (two phases; the flag and every agent-facing text land together, D11)
- 🟡 **Usability / Documentation / Compatibility**: arm-level set-aside IDs — Resolved (IDs beside each run; the work item corrected to match)
- 🔵 `FiguresSeen.lane_jobs` — Resolved, then reversed after pass 2 (see below)
- 🔵 D7 for task figures; "listed once"; job-ID validator and `_absent`; parsing outside the value; one channel through `Gathering`; collected unknown IDs with recovery; help pointing at `ci-experiment:runs`; trust stated; summed-count note; ledger test rename; contrasts, same-named job, path precedence, parse boundaries, recalibration, golden contrast, docs clauses — Resolved

### New Issues Introduced

- 🔵 **Correctness**: leaving set-aside jobs out of `lane_jobs` let another run give an undercount — fixed after this pass: `lane_jobs` unchanged (D12), test inverted
- 🔵 **Correctness / Usability / Code Quality**: malformed text shared the unknown-ID refusal and was not quoted — fixed: `InvalidJobIdError` with quoted text, raised before any run is read; D8 reworded
- 🔵 **Correctness**: D7 named `crates:` — fixed
- 🔵 **Documentation**: guard sentence read as general — fixed: scoped to summed lanes, placed after the summing sentence
- 🔵 **Test Coverage**: speed precedence differs per rule — fixed: split, speed per class only; task-level malformed-text test added
- 🔵 **Code Quality** (suggestion): `CiRunRecord.reference` is a fourth spelling of the reference — not addressed; only `run_reference` is redirected to keep the change small

### Assessment

No critical or major findings remain; the minors raised in this pass are
addressed in the plan. The plan is ready for implementation.
