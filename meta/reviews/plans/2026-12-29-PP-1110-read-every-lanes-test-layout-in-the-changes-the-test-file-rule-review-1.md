---
type: "plan-review"
id: "2026-12-29-PP-1110-read-every-lanes-test-layout-in-the-changes-the-test-file-rule-review-1"
title: "Plan Review: Read Every Lane's Test Layout in the Changes-the-Test-File Rule Implementation Plan"
date: "2026-12-29T22:45:00+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-29-PP-1110-read-every-lanes-test-layout-in-the-changes-the-test-file-rule"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "documentation"]
review_number: 1
review_pass: 2
tags: []
last_updated: "2026-12-29T22:38:42+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Read Every Lane's Test Layout in the Changes-the-Test-File Rule Implementation Plan

**Verdict:** REVISE

The plan models the domain well (a closed lookup union, an explicit table
guarded against `LANE_RUNNERS`, phases that each merge alone) and its
nextest derivation follows Rust's module rules. Eleven major findings
cluster on Phase 3's shape: the layout interface widened every phase, the
Cargo workspace threaded through the judge's signatures and read eagerly,
two test expectations contradicting the algorithm, and gaps in the guard,
wiring and documentation tests.

### Cross-Cutting Themes

- **Layout interface widens each phase** (flagged by: architecture,
  code-quality) — `candidates(identity)` became `(lane, identity, crates)`,
  so every layout took arguments only one uses.
- **The workspace threaded and read eagerly** (flagged by: architecture,
  code-quality, correctness, test-coverage, documentation) — a nextest-only
  input added to three signatures, and one bad manifest would abort every
  check through a new refusal the README did not list.
- **`_test_file_rule`'s shape unclear** (flagged by: code-quality,
  architecture, correctness) — prose and sketch disagreed, and the
  `FromRecord` guard was only in prose.
- **Crate map from the working copy** (flagged by: correctness,
  architecture) — a record whose commit removed or renamed its crate is
  refused, advising a correction that does not exist.

### Tradeoff Analysis

- **Precision vs simplicity of the nextest file**: accepting any file on
  the module path is simple and needs only changed paths; finding the exact
  file, and the crate map at the commit, needs the parent tree. Passed back
  to the user.

### Findings

#### Major

- 🟡 **Code Quality / Architecture**: Layout interface widened each phase
  **Location**: Phase 2 §2, Phase 3 §2
- 🟡 **Code Quality**: Rule sketch contradicts itself on `_test_file_rule`
  **Location**: Phase 1 §3
- 🟡 **Architecture**: WorkspaceCrates threaded through judge and coverage
  signatures
  **Location**: Phase 3 §3
- 🟡 **Architecture**: One unreadable manifest aborts the whole check
  **Location**: Phase 3 §1, §3
- 🟡 **Test Coverage**: Guard checks lane keys, not each lane's decision
  **Location**: Phase 1 §1
- 🟡 **Test Coverage**: No test that `check_coverage` passes the
  checkout's crates
  **Location**: Phase 3 §3
- 🟡 **Test Coverage**: `UnreadableWorkspaceError` and reader failure modes
  untested
  **Location**: Phase 3 §1
- 🟡 **Correctness**: Integration-test module test contradicts
  `_target_roots`
  **Location**: Phase 3 §2
- 🟡 **Correctness**: Crate map from the working copy misjudges records
  whose commit removed or renamed the crate
  **Location**: Phase 3 §1, §3
- 🟡 **Documentation**: New refusal not in the README's refusal list
  **Location**: Phase 3 §4

#### Minor

- 🔵 **Code Quality**: `Unknown` and `UnknownTestLayout` near-identical
- 🔵 **Code Quality**: Nextest target kept as a raw string
- 🔵 **Code Quality**: History and crates as a data clump
- 🔵 **Architecture**: Member reading reimplemented beside
  `cli_member_manifests`
- 🔵 **Architecture / Correctness**: `_test_file_rule` call and definition
  disagree
- 🔵 **Test Coverage**: Multi-file wording written before a test needs it
- 🔵 **Test Coverage**: Three of nine library files exercised
- 🔵 **Test Coverage**: Docker lane only in the lookup test
- 🔵 **Correctness**: Binary test's list omits the `tests` module files
- 🔵 **Correctness**: Other target kinds and `[[bin]]` paths in the wrong
  branch
- 🔵 **Correctness**: pytest and Vitest ids with no separator not refused
- 🔵 **Documentation**: Inputs paragraph not updated; unknown lanes and
  their route not named; `#[path]` limit not carried into the README

#### Suggestions

- 🔵 **Code Quality**: Magic index and loose field names in the Playwright
  layout
- 🔵 **Test Coverage**: Guard that every committed inventory id fits
- 🔵 **Test Coverage**: Real-checkout crate test brittle
- 🔵 **Documentation**: Give the test-file rule its own paragraph

### Strengths

- ✅ A closed lookup union consumed by `match`, each refusal a named shape.
- ✅ An explicit per-lane table guarded against `LANE_RUNNERS`, keeping the
  dependency direction.
- ✅ The nextest derivation follows Rust's module resolution, failing
  closed where it cannot see.
- ✅ Each phase leaves the rule honest and can merge alone.
- ✅ Red tests precede code in every phase; the Playwright boundary is
  pinned on both sides.

### Recommended Changes

1. **Inject one `TestLayouts` lookup** built in wiring; keep
   `candidate_files(identity)` single-argument, attach lane and layout
   name in the lookup, bind the workspace into the nextest layout.
2. **Read the workspace lazily**, turning a missing or unreadable one into
   an unfit reason for nextest records only, through
   `cli_member_manifests`.
3. **State `broken_rule`'s end exactly**, with the `FromRecord` guard and
   a test that an argument is unaffected.
4. **Fix the two Phase 3 expectations**, parse the target into a union,
   and refuse unknown target kinds.
5. **Pin each lane's decision, test the wiring at task level, cover the
   inventory's ids, parametrise the library acceptance over all nine
   files and add the docker lane.**
6. **Restructure the README**: its own paragraph, inputs paragraph, unknown
   lanes, limits.

## Per-Lens Results

### Architecture

**Summary**: Fits the module's shape; weaknesses in Phase 3's interface,
signatures, eager reading and duplicated member reading.

**Findings**: three major, two minor, one suggestion, as above.

### Code Quality

**Summary**: Good domain modelling; the widening interface and the
inconsistent rule sketch are the main risks.

**Findings**: two major, three minor, one suggestion, as above.

### Test Coverage

**Summary**: Test-first throughout; gaps in the guard, the wiring and the
workspace failure modes.

**Findings**: three major, three minor, two suggestions, as above.

### Correctness

**Summary**: The derivation is sound; two expectations contradict it and
the working-copy crate map misjudges removed crates.

**Findings**: two major, five minor, as above.

### Documentation

**Summary**: Each phase updates the README; the new refusal, inputs and
limits were missing.

**Findings**: one major, three minor, one suggestion, as above.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-29

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Code Quality / Architecture**: Layout interface widened each phase — Resolved (`candidate_files(identity)` only; the lookup attaches lane and layout name; the workspace is bound into the nextest layout)
- 🟡 **Code Quality**: Rule sketch contradicts itself — Resolved (`broken_rule`'s end and the pure `_test_file_rule` stated exactly)
- 🟡 **Architecture**: Workspace threaded through signatures — Resolved (one injected `TestLayouts`)
- 🟡 **Architecture**: One unreadable manifest aborts the check — Resolved (lazy read; affects nextest records only)
- 🟡 **Test Coverage**: Guard checks keys only — Resolved (per-lane decision test, pytest test over all 15 lanes)
- 🟡 **Test Coverage**: No wiring test — Resolved (task-level nextest test through `--checkout`)
- 🟡 **Test Coverage**: Workspace failure modes untested — Resolved (six unreadable cases)
- 🟡 **Correctness**: Integration-test module expectation — Resolved (exact six-file list)
- 🟡 **Correctness**: Working-copy crate map — Partially resolved (distinct reason and remedy; precision passed back to the user)
- 🟡 **Documentation**: New refusal not listed — Resolved (no whole-check refusal remains)
- 🔵 Minor findings — Resolved, bar the data-clump suggestion, kept as parallel `history` and `test_layouts` parameters

### New Issues Introduced
- 🟡 **Architecture**: Environment failures modelled as an unfit id — fixed after the pass (`CannotLocate` / `TestFileNotLocatable` with a checkout remedy; the departure from the work item's Requirement 6 is raised with the user)
- 🔵 **Code Quality**: `__test__` marker, helper defaults after Phase 3, near-synonym names, a test named after the work item — fixed after the pass
- 🔵 **Test Coverage**: inventory guard and crate renames, unreadable workspace confined, read once, crate-root cases, Phase 1 inventory test not red — fixed after the pass
- 🔵 **Documentation**: "refusal" wording, lane lists copied into the README, the remedy for limits — fixed after the pass
- 🔵 **Correctness**: explicit-path bins and moved crates — recorded under What We're NOT Doing

### Assessment
Ready for implementation once the user settles the passed-back decisions
(nextest precision, the visualiser `cargo test` lanes, the unknown-layout
remedy, and the "cannot locate" departure).
