---
type: "plan-review"
id: "2026-12-06-PP-958-cut-rust-compile-cost-review-1"
title: "Plan Review: Cut Rust Compile Cost Implementation Plan"
date: "2026-12-06T12:48:48+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-06-PP-958-cut-rust-compile-cost"
reviewer: "Toby Clemson"
verdict: "APPROVE"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "performance", "standards", "documentation"]
review_number: 1
review_pass: 5
tags: ["build-system", "performance", "rust", "cargo"]
last_updated: "2026-12-06T21:27:10+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Cut Rust Compile Cost Implementation Plan

**Verdict:** REVISE

The plan's structural choices are sound and backed by evidence. One
modelled `DEV_BUILD` feeds both the mise leaf and `build_launcher()`; the
whole sub-binary catalogue is preserved for release-guard; the shim keeps
its narrow selection for a measured reason; and the cargo mechanics
(feature resolution, clippy subsumption, fixture override, the 13-vs-18
arithmetic) check out against the real code. The weaknesses are in
sequencing and verification: Phase 4 cannot merge before Phase 3; the
counted unit totals depend on which cargo process wins the target lock;
the debug-info decision ignores noise; and several success criteria
(a pytest filter, the per-lane count check, the work-item amendment, the
README checklist) would not verify or state what they claim.

### Cross-Cutting Themes

- **Phase 4 depends on Phase 3** (flagged by: architecture, code-quality,
  correctness, test-coverage) — `claim_task_built("accelerator-verify")`
  only works once Phase 3 puts the shim into `build:cli:dev`. Merged
  first, the hooks lane fails "not built" on a fresh runner, and a stale
  local shim hides it. The "any order" claim breaks the repo's
  independently-mergeable rule.
- **In-pytest launcher builds race `build:cli:dev`** (flagged by:
  architecture, performance, correctness) — entrypoint and
  skill-invocation have no build edge, so their `build_launcher()` now
  races the full 7-binary build for the lock. Whoever wins compiles ~501
  units; if pytest wins, they compile silently and `measure:build` never
  counts them. The expected ~30-unit margin can be swamped by a
  ~500-unit scheduling swing. An edge would not stop bare pytest building
  in-fixture.
- **Measurement can't support its decisions** (flagged by: performance,
  test-coverage, correctness) — the debug-info rule adopts on any median
  drop from 3 noisy cold runs and ignores `compare-builds`' own noise
  verdict; the merge's actual benefit (lock waits) is never measured;
  the after record is `--runs 3`, whose unit totals go "not compared"
  if runs disagree; the link-time step builds a different selection and
  overwrites the debug binaries.
- **Coverage moved without a guard** (flagged by: test-coverage,
  architecture) — after Phase 2 the `dev-frontend` arms are linted only
  because `lint:cli:check` passes `--workspace --all-features` without
  excluding the visualiser. Nothing pins that.
- **Shim asymmetry and model bypass** (flagged by: code-quality,
  architecture, standards, correctness) — `build_shim()` hand-builds its
  tuple, uses a second manifest constant, repeats the name the new `SHIM`
  models, and its reason for being narrow lives only in the plan. The
  subset invariant it relies on is checked only by hand.
- **Stale prose after the change** (flagged by: documentation, standards,
  code-quality, architecture, correctness) — the work item's Requirement
  2, the README checklist's "name each omission [PR]", the README section
  intro about `--group`, the `_LOOPBACK_SEAMED` comment, the module
  docstring and a second `test_mise.py` comment would all be wrong after
  the change.
- **Uneven domain names** (flagged by: code-quality, standards) —
  `_RUNS_DEV_BINARIES` / `_EVALS_RUNNING_DEV_BINARIES` /
  `_NO_LAUNCHER_NEEDED` and the launcher-worded tests no longer read as
  one vocabulary; `_RUN_BY_TASKS` is ambiguous.

### Tradeoff Analysis

- **Deterministic measurement vs critical path**: an entrypoint and
  skill-invocation `build:cli:dev` edge makes unit counts deterministic
  and their in-pytest build a no-op, but those lanes then wait for all
  seven binaries before starting. Recommendation: add the edge — the
  measured criterion is the work item's first acceptance criterion, and
  standalone pytest still builds in-fixture.
- **Measurement rigour vs wall-clock cost of taking records**: a `--runs
  3` before record, interleaved trial runs, and a dedicated `--runs 1`
  after record add several ~7-minute cold runs. Recommendation: at least
  take the dedicated `--runs 1` after record and state a noise rule;
  the rest is the user's call.

### Findings

#### Major

- 🟡 **Architecture / Code Quality / Correctness / Test Coverage**:
  Phase 4 cannot merge before Phase 3
  **Location**: Implementation Approach; Phase 4
  The shim claim needs Phase 3's build. Merged first, the hooks lane
  fails on fresh checkouts and passes locally against a stale shim.
- 🟡 **Architecture / Performance / Correctness**: In-pytest launcher
  builds race `build:cli:dev`, so counted unit totals depend on lock order
  **Location**: What We're NOT Doing; Phase 3 item 5; Phase 6 item 1
  Entrypoint and skill-invocation run the full merged build quietly with
  no edge; the "units lower" criterion can pass or fail by chance.
- 🟡 **Performance** (+ Test Coverage suggestion): Debug-info adopt/revert
  rule acts on any median drop
  **Location**: Phase 5 item 4
  Three cold ~435 s runs per side with no threshold, run in blocks, and
  ignoring the harness's within/beyond-noise verdict.
- 🟡 **Performance**: The merge's claimed benefit (fewer lock waits) is
  never measured or quantified
  **Location**: Phase 1; Phase 6; Performance Considerations
  `--runs 1` before record allows no wall-clock comparison; no lock-wait
  count; no expected magnitude stated.
- 🟡 **Test Coverage**: The `vendored_shim` filter does not select the
  drift-marker test
  **Location**: Phase 5 Success Criteria
  The marker test is `TestVendorShimMarkerDigest.test_matches_committed_marker`;
  the substring matches two unrelated tests instead.
- 🟡 **Test Coverage**: "Each lane's count ≥ its Phase 1 count" fails for
  `test:unit:tasks` by design
  **Location**: Phase 6 Manual Verification
  Phase 3 deletes ~30 parametrised cases and adds ~22; a raw count is
  also a weak loss detector.
- 🟡 **Test Coverage** (+ Architecture suggestion): Phase 4's TDD
  exemption is avoidable, and the module-local override leaves future
  hooks modules unguarded
  **Location**: Phase 4 item 1
  A hooks `conftest.py` guard that fails if the lane reaches `build_shim()`
  is red today and green after.
- 🟡 **Test Coverage** (+ Architecture minor): `dev-frontend` lint coverage
  moves to an unpinned flag in `lint:cli:check`
  **Location**: Phase 2
  Narrowing the workspace clippy pass later would silently drop it.
- 🟡 **Documentation** (+ Standards minor): Checklist point 1 would still
  claim `test_mise.py` names each omission
  **Location**: Phase 3 item 7
  After Phase 3 no unit test catches a token missing from
  `_RUN_BY_TASKS`; `_RUN_BY_TASKS` is also not added to
  `test_registration_docs.py`'s `_NAMED`/`_RESOLVES`.
- 🟡 **Documentation** (+ Correctness minor, Architecture suggestion): Work
  item Requirement 2 and Open Question left contradicting the plan
  **Location**: Phase 4 item 2
  Requirement 2 still demands `build_shim()` run the merged command; the
  debugger Open Question is still open; and the amendment sits in Phase 4
  although Phase 3 enacts the decision.

#### Minor

- 🔵 **Code Quality / Architecture / Standards**: `build_shim()` bypasses
  the `SHIM` model and its narrow selection is invisible in code
  **Location**: Phase 3 item 5
  Hand-built tuple, second manifest constant, restating docstring; invites
  a "tidy-up" that brings back ~500 units in the unit job.
- 🔵 **Code Quality / Standards / Test Coverage**: Launcher-build test is
  coupled to private module state and lives in `test_dev_builds.py`
  **Location**: Phase 3 item 1
  Patches four internals; precedent puts `tests/support` tests in a module
  named after them (`test_guard_commands.py`); "same command" is checked
  only indirectly.
- 🔵 **Code Quality / Standards**: Domain vocabulary half-migrated across
  the lane-classification sets
  **Location**: Phase 3 item 1; item 2
  Parallel names and the assertion message string need updating together.
- 🔵 **Code Quality / Architecture / Test Coverage**: `DEV_BUILD` rebuilds
  sub-binaries rather than selecting from the model; nothing ties its
  membership to what lanes claim
  **Location**: Phase 3 item 2
  A typo token yields a plausible `DevBinary`; a dropped token passes
  locally against a stale binary.
- 🔵 **Code Quality / Documentation / Architecture**: Module docstring
  narrows the module's scope; `_LOOPBACK_SEAMED` rationale goes stale
  **Location**: Phase 3 item 2
  jira, linear and shortcut no longer have debug builds; the flags now
  matter to release-guard.
- 🔵 **Architecture / Correctness**: The shim's unit-subset invariant is
  checked only by hand
  **Location**: Phase 4 / Phase 6 item 3
  Holds today because `minisign-verify` has no features anywhere.
- 🔵 **Performance**: CI analysis assumes one runner per lane
  **Location**: Performance Considerations: On CI
  All integration lanes share one job and one `cli/target` per OS
  (`main.yml:128-129`); PP-954's 58.8 s wait was in that job.
- 🔵 **Performance / Correctness**: Link-time step builds a different
  selection and overwrites the debug binaries; on macOS binary size
  misses unpacked debug info
  **Location**: Phase 5 item 1
  Bare `cargo build` drops `test-loopback` and relinks the visualiser
  with default features.
- 🔵 **Performance**: Decision taken only on the host where the gain is
  expected to be smallest
  **Location**: Phase 5 Overview
  Linux (CI, rust-cache) is where `line-tables-only` likely matters most.
- 🔵 **Correctness**: After record is a `--runs 3` record, whose unit
  totals may go "not compared"
  **Location**: Phase 6 item 1
  The acceptance criterion specifies `--runs 1`.
- 🔵 **Correctness**: Fixture snippet uses `pytest`, which the hooks
  module does not import
  **Location**: Phase 4 item 1
- 🔵 **Test Coverage / Correctness**: "Fail before" claims overstate the
  red step; renamed tests sit outside the filter
  **Location**: Phase 2 and Phase 3 Success Criteria
  `test_a_clippy_finding_fails_the_check` already passes today.
- 🔵 **Documentation**: Literal "replace each mention" yields duplicated
  leaf names
  **Location**: Phase 3 item 6
- 🔵 **Documentation**: README section intro still describes `--group`
  named builds and the overwrite rationale
  **Location**: Phase 3 item 7
- 🔵 **Documentation**: `build_launcher()` docstring clause is hard to
  parse
  **Location**: Phase 3 item 5
- 🔵 **Documentation**: Second `test_mise.py` comment would reference a
  removed dict
  **Location**: Phase 3 item 1

#### Suggestions

- 🔵 **Code Quality**: Join with `shlex.join` rather than `" ".join`
  **Location**: Phase 3 item 2
- 🔵 **Code Quality**: Release guard still hand-assembles the same
  `--bin`/`--features` arguments
  **Location**: Phase 3 item 2
- 🔵 **Code Quality**: Proposed `test_mise` comment half-restates the
  test name
  **Location**: Phase 3 item 1
- 🔵 **Performance**: Merged edge lengthens the critical path for lanes
  that needed one binary
  **Location**: Phase 3 item 4
- 🔵 **Documentation**: README doesn't mention the claim-the-shim pattern
  **Location**: Phase 3 item 7 / Phase 4 item 1
- 🔵 **Documentation**: Eval descriptions still say "the dev CLI builds"
  **Location**: Phase 3 item 4
- 🔵 **Standards**: Debug-info pin named after the mechanism rather than
  its intent
  **Location**: Phase 5 item 2
- 🔵 **Standards**: New `test_lint_server.py` rather than a class in
  `test_lint.py`
  **Location**: Phase 2 item 1
- 🔵 **Standards**: `build:cli:dev` description repeats the `DEV_BUILD`
  list by hand
  **Location**: Phase 3 item 4
- 🔵 **Test Coverage**: `research-exhaustive` and the two evals change
  edges but are never run
  **Location**: Phase 3 Success Criteria

### Strengths

- ✅ One modelled `DEV_BUILD`, rendered by a pure `cargo_build_arguments`,
  is the single source of truth for the mise leaf and `build_launcher()`,
  so the relink ping-pong on `cli/target/debug/accelerator` is designed
  out and Phase 3 is correctly declared indivisible.
- ✅ The full sub-binary catalogue stays whole for release-guard and the
  eval toolchain; the dev build is a selection on top.
- ✅ Every structural choice is backed by unit-graph evidence: no ~41
  units for unconsumed binaries, no ~500-unit compile for the 2-unit
  shim, no separate target dirs.
- ✅ Cargo mechanics verified against the code: the shim's units are
  identical under both resolves; the visualiser is a workspace member
  with its own `[lints.clippy]`, so the workspace pass covers its
  `dev-frontend` arms; the module-scoped fixture override resolves
  without scope mismatch; 18 → 13 adds up.
- ✅ Proposed unit tests work against the real code (`MagicMock(spec=Context)`,
  module-global patching) and follow existing patterns.
- ✅ Removing `--group` deletes a lookup, an error branch and three
  tests; `lint:server:check` becomes straight-line.
- ✅ The stale-mention sweep is complete outside `meta/` and the golden
  fixture; the golden capture and historical docs are deliberately left
  alone; the README loopback list gains the missing `shortcut`.
- ✅ Same-base discipline and conditional, record-backed adoption keep
  the performance claims falsifiable.

### Recommended Changes

1. **Fix the phase ordering** (addresses: Phase 4 cannot merge before
   Phase 3; amendment sits in Phase 4)
   Say "Phase 2 and Phase 3 in any order after Phase 1; Phase 4 after
   Phase 3", or fold the hooks override into Phase 3. Move the work-item
   amendment of criterion 3 and the shim Drafting Note into Phase 3.
2. **Give entrypoint and skill-invocation a `build:cli:dev` edge**
   (addresses: in-pytest race; unit totals lock-order dependent)
   Move them from `_NO_LAUNCHER_NEEDED` to the lanes-running-dev-binaries
   set, drop the "What We're NOT Doing" line, and keep the in-fixture
   build for standalone runs.
3. **Make the measurements decision-grade** (addresses: noise rule;
   unmeasured lock benefit; `--runs 3` after record; link-time method;
   macOS-only decision)
   State the adopt rule (beyond-noise verdict or a minimum effect);
   take a dedicated cold `--runs 1` after record; count `Blocking
   waiting for file lock` per task before and after; time links with
   `cargo_build_command(DEV_BUILD) --timings` and record
   `du -sh cli/target/debug`; correct the CI paragraph; say whether the
   decision is deliberately local-only.
4. **Fix the success criteria that would not verify** (addresses:
   `vendored_shim` filter; per-lane count; fail-before claims; unrun
   lanes)
   Use `VendorShimMarkerDigest`; compare collected test IDs against a
   listed set of intended removals/additions; name only the single-call
   test as Phase 2's red test and widen Phase 3's filter; run
   `research-exhaustive` once.
5. **Make Phase 4 test-first and lane-wide** (addresses: avoidable TDD
   exemption; module-local override; missing `import pytest`)
   Add a `tests/integration/hooks/conftest.py` guard that fails if the
   lane reaches `build_shim()`, and put the `shim_bin` override there.
6. **Pin moved coverage and invariants** (addresses: `dev-frontend` lint
   unpinned; `DEV_BUILD` membership unguarded; shim subset manual-only)
   Add `test_lint_cli.py` asserting the workspace pass keeps
   `--workspace --all-features` with no visualiser exclusion; select
   `DEV_BUILD` from the model so unknown tokens fail at import; consider
   a test that every `claim_task_built` literal is in `DEV_BUILD`.
7. **Model the shim build** (addresses: `build_shim()` bypasses `SHIM`;
   launcher test coupling; two manifest constants)
   Add a package-selection builder beside `SHIM` in `dev_builds.py`,
   use one manifest constant, and expose the launcher's arguments as a
   named value so the "same command" test needs no private mocks; place
   it in `test_artefacts.py`.
8. **Bring the prose in line** (addresses: work item Requirement 2 and
   Open Question; checklist point 1; README intro; `_LOOPBACK_SEAMED`;
   module docstring; `test_mise` comments; duplicate leaf names;
   `build_launcher` docstring)
   Amend Requirement 2 and close the Open Question; reword point 1's
   "name each omission" and pin `_RUN_BY_TASKS` in
   `test_registration_docs.py`; rewrite the section intro; state the
   release-guard reason for `_LOOPBACK_SEAMED`; widen the module
   docstring; rewrite each stale sentence rather than swapping tokens.
9. **Unify the vocabulary** (addresses: half-migrated names)
   Parallel set names, renamed launcher-worded tests and updated
   assertion strings; rename `_RUN_BY_TASKS`.

## Per-Lens Results

### Architecture

**Summary**: The plan is structurally sound. It makes one modelled dev
build (`DEV_BUILD`, built by `cargo_build_arguments`) the single source of
truth. The mise leaf and the in-pytest launcher build both use it, and the
whole sub-binary catalogue that release-guard and the eval toolchain rely
on is kept. Each structural choice is backed by unit-graph evidence and
its tradeoffs are stated. There are four real weaknesses: the
phase-ordering claim is wrong (Phase 4 depends on Phase 3); the in-pytest
builds still sit outside the task graph, which leaves the cold measurement
order-dependent; several cross-module invariants are left implicit; and
the in-pytest shim build bypasses the model the plan has just extended to
cover it.

**Strengths**:
- The commands `build:cli:dev` and `build_launcher()` run come from the
  same domain model, and a unit test pins that they agree.
- The catalogue of dispatched binaries is separated from the dev build's
  selection, with the reason stated.
- `cargo_build_arguments` is a pure function with `cargo_build_command` as
  a thin rendering — a clean functional core.
- Tradeoffs are explicit and backed by evidence.
- Phase 3 is correctly declared indivisible.
- Same-base discipline and conditional adoption keep the claims
  falsifiable.

**Findings**:
- 🟡 major / high — **Phase 4 cannot merge before Phase 3, contrary to the
  stated "any order"** (Implementation Approach / Phase 4). The shim claim
  works only once Phase 3 adds the shim to `build:cli:dev`; merged first,
  the hooks lane fails after the 5 s claim timeout on fresh checkouts.
  Suggest declaring the dependency or folding the override into Phase 3.
- 🟡 major / medium — **In-pytest launcher builds outside the task graph
  race `build:cli:dev`, making visible unit totals order-dependent** (What
  We're NOT Doing / Phase 6 item 1). Entrypoint and skill-invocation
  depend only on `deps:install:python`; an edge only orders the mise graph
  and does not stop bare pytest building in-fixture. Suggest adding the
  edge and moving them into the dev-binaries set.
- 🔵 minor / medium — **Dev-build membership has no consumer-derived
  guard, and the eval toolchain still reads the whole catalogue** (Phase 3
  item 2). Suggest `Toolchain.debug` select from `DEV_BUILD`, and a test
  that every toolchain name and `claim_task_built` literal is in it.
- 🔵 minor / high — **`build_shim()` bypasses the `SHIM` model** (Phase 3
  item 5). Suggest a shim build-arguments helper beside `SHIM`.
- 🔵 minor / medium — **The shim's subset invariant is only checked by
  hand** (Phase 4 / Phase 6 item 3). Suggest documenting it in the README
  and a structural test on verify's dependencies.
- 🔵 minor / high — **Server lint coverage silently depends on the shape
  of `lint:cli:check`** (Phase 2). Suggest a `test_lint_cli.py` pin.
- 🔵 suggestion / medium — **Scope the shim override to the hooks lane**
  (Phase 4 item 1). Put it in `tests/integration/hooks/conftest.py`.
- 🔵 suggestion / medium — **Module docstring narrows to the dev build**
  (Phase 3 item 2). Word it to cover the catalogue and the dev build.
- 🔵 suggestion / medium — **The shim decision is enacted in Phase 3 but
  recorded in Phase 4** (Phase 4 item 2). Move the amendment to Phase 3.

### Code Quality

**Summary**: The plan simplifies the code: the `--group` parameter, its
error path and the `MappingProxyType` registry go; the mise leaf and the
in-pytest launcher build share one command source; `lint:server:check`
becomes straight-line. The remaining risks are maintainability: an
undocumented asymmetry between `build_shim()` and `build_launcher()`,
half-migrated names in `test_mise.py`, a launcher-build test tied to
private state, and one phase-independence claim that does not hold.

**Strengths**:
- The model stays whole while the dev build is a selection on top.
- Splitting `cargo_build_arguments` from `cargo_build_command` gives one
  testable source of truth.
- Removing `group` deletes a lookup, an error branch and three tests.
- `lint/server.py check` collapses to one call and a guard clause.
- Every structural phase leads with a failing test; exceptions are named.

**Findings**:
- 🟡 major / high — **Phase 4 cannot merge before Phase 3** (Implementation
  Approach; Phase 4).
- 🔵 minor / medium — **`build_shim()`'s narrow selection is invisible in
  the code** (Phase 3 item 5). Name the choice in code; reuse one manifest
  constant; or pin it with a test.
- 🔵 minor / high — **Launcher-build test is coupled to private module
  state and lives in the wrong module** (Phase 3 item 1). Expose
  `LAUNCHER_BUILD` and assert equality without mocks, or move it.
- 🔵 minor / high — **Domain vocabulary half-migrated** (Phase 3 items 1–2).
  Use one vocabulary; rename `_RUN_BY_TASKS`.
- 🔵 minor / medium — **`DEV_BUILD` builds new sub-binaries instead of
  selecting from the model** (Phase 3 item 2). Look tokens up in a
  `{token: binary}` mapping.
- 🔵 minor / medium — **Module docstring narrows scope; loopback comment's
  rationale goes stale** (Phase 3 item 2).
- 🔵 suggestion / medium — **Use `shlex.join`** (Phase 3 item 2).
- 🔵 suggestion / low — **Release guard hand-assembles the same arguments**
  (Phase 3 item 2).
- 🔵 suggestion / medium — **Proposed `test_mise` comment half-restates the
  test name** (Phase 3 item 1). Keep only the consequence.

### Test Coverage

**Summary**: The plan writes a failing test before each structural change
and keeps the release-guard model whole. But several success criteria
would not verify what they claim: Phase 5's `vendored_shim` filter misses
the drift-marker test; Phase 6's per-lane count check fails for
`test:unit:tasks` by design; Phase 4 hides a dependency on Phase 3; its TDD
exemption could be avoided with a lane-level guard; and Phase 2 moves
`dev-frontend` lint coverage onto an unpinned flag.

**Strengths**:
- Phase 2 and 3 tests genuinely fail against today's code.
- Widened parametrisation covers the new `SHIM` against real manifests.
- The release-guard model stays whole.
- Most `--filter` expressions select what they intend.
- Cargo-owned behaviour is checked with concrete manual steps rather than
  mocks.
- Same-base discipline protects the comparison.

**Findings**:
- 🟡 major / high — **`vendored_shim` filter does not select the
  drift-marker test** (Phase 5 Success Criteria). Use
  `VendorShimMarkerDigest` and confirm with `--collect-only`.
- 🟡 major / high — **Per-lane count check fails for `test:unit:tasks` by
  design** (Phase 6). Compare collected test IDs against listed intended
  changes.
- 🟡 major / high — **Phase 4 silently depends on Phase 3** (Implementation
  Approach / Phase 4).
- 🟡 major / medium — **TDD exemption is avoidable; module-local override
  leaves future modules unguarded** (Phase 4 item 1). Add a session-scoped
  autouse guard in hooks `conftest.py` that fails if `build_shim` runs.
- 🟡 major / high — **`dev-frontend` lint coverage moves to an unpinned
  flag** (Phase 2). Add `test_lint_cli.py`.
- 🔵 minor / medium — **Nothing links `DEV_BUILD` membership to the
  binaries lanes run** (Phase 3 item 1). Scan for `claim_task_built`
  literals and debug paths.
- 🔵 minor / medium — **In-pytest launcher test mocks four internals**
  (Phase 3 item 1). Assert `build_launcher()` argv equals
  `shlex.split` of `cli_dev`'s command.
- 🔵 minor / high — **"Fail before" claims overstate the red step; renamed
  tests outside the filter** (Phase 2/3 Success Criteria).
- 🔵 suggestion / medium — **Adopt/revert has no noise threshold**
  (Phase 5 item 4).
- 🔵 suggestion / medium — **`research-exhaustive` and the evals change
  edges but are never run** (Phase 3 Success Criteria).

### Correctness

**Summary**: Most mechanics hold up: the shim's units are a subset of
`DEV_BUILD`, so neither build invalidates the other; the visualiser is a
workspace member with its own `[lints.clippy]`, so the workspace pass
covers it; the fixture override resolves; 13 vs 18 adds up. The real
problems are sequencing (Phase 4 before Phase 3) and measurement (lock-order
dependent single samples; a `--runs 3` after record whose totals may not be
comparable).

**Strengths**:
- Feature resolution checks out for the shim under both selections.
- The clippy subsumption claim is correct.
- The fixture override is correct, with no ScopeMismatch or F811.
- The config arithmetic is consistent.
- The proposed unit tests work against the real code.
- Running the full merged command in `build_launcher()` closes the relink
  ping-pong.

**Findings**:
- 🟡 major / high — **Phase 4 cannot merge before Phase 3** (Implementation
  Approach; Phase 4).
- 🟡 major / medium — **Counted unit totals depend on which process wins
  the target lock** (Phase 6 item 1). Check per-task counts or use the
  unit-graph method as primary evidence.
- 🔵 minor / high — **After record is `--runs 3`, whose unit totals may not
  be compared** (Phase 6 item 1). Take a dedicated `--runs 1` after record.
- 🔵 minor / high — **Fixture snippet uses `pytest`, which the module does
  not import** (Phase 4 item 1).
- 🔵 minor / high — **Requirement 2 still requires `build_shim()` to run
  the merged command** (Phase 4 item 2).
- 🔵 minor / medium — **Link-time measurement builds a different
  configuration** (Phase 5 item 1). Use `cargo_build_command(DEV_BUILD)
  --timings` and re-run `build:server:dev` after.
- 🔵 suggestion / low — **Only a manual check backs the shim-subset
  invariant** (Current State; Phase 6 item 3).
- 🔵 suggestion / high — **One of the "new tests" already passes** (Phase 2
  Success Criteria).

### Performance

**Summary**: The structural changes are well chosen and avoid adding
~41 units or a ~500-unit unit-job compile. The measurement side is weaker:
the debug-info rule acts on any fall in a noisy median and ignores the
harness's noise verdict; the merge's benefit (fewer lock waits) is never
measured; no expected gain is named; and the CI analysis misreads the job
layout.

**Strengths**:
- The merge covers only the seven consumed binaries.
- `build_shim()` keeps its 2-unit selection.
- `build_launcher()` runs exactly the leaf's command.
- One invocation lets the seven links run in parallel.
- Dropping the clippy pass removes ~31 check units and a 70 s lock holder.
- Phase 5 sequencing makes the setting the only variable.

**Findings**:
- 🟡 major / high — **Adopt/revert rule acts on any median drop and
  ignores the noise verdict** (Phase 5 item 4). Adopt only beyond noise or
  above a stated minimum; add a targeted `cargo build` metric and CPU
  seconds; interleave runs.
- 🟡 major / high — **The merge's claimed benefit is never measured or
  quantified** (Phase 1; Phase 6; Performance Considerations). Take a
  `--runs 3` before record; count `Blocking waiting for file lock` lines
  per task; state an expected range.
- 🟡 major / medium — **Unit totals become scheduling-dependent** (What
  We're NOT Doing; Phase 3 item 5; Phase 6 item 1). Add the edge.
- 🔵 minor / high — **CI analysis assumes one runner per lane**
  (Performance Considerations: On CI). Correct it; compare the
  integration step duration before and after.
- 🔵 minor / high — **Link-time method uses a different selection and does
  not isolate link; macOS size misses debug info** (Phase 5 item 1).
- 🔵 minor / medium — **Decision taken only on the host with the smallest
  expected gain** (Phase 5 Overview). State local-only or take a Linux
  sample before reverting.
- 🔵 suggestion / medium — **Merged edge lengthens the critical path**
  (Phase 3 item 4).

### Standards

**Summary**: The plan mostly follows conventions: its Context mocks,
module-scoped `shim_bin` override, `tests/support` importing `tasks`, mise
descriptions, Cargo.toml comment style and stale-mention sweep all match
existing practice. Gaps: `_RUN_BY_TASKS` is not pinned in the checklist
guard and point 1's wording goes stale; set names are uneven; two tests sit
in files that don't match codebase precedent.

**Strengths**:
- Context mocks and assertions match `test_dev_builds.py` and
  `test_lint.py`.
- The local `shim_bin` override copies an existing pattern.
- `tests/support` importing `tasks.shared` is established.
- `SHIM` and `DEV_BUILD` sit naturally beside the existing model.
- Mise descriptions match house style; the Phase 2 sweep is complete.
- The stale-mention sweep is complete; the golden capture is left alone.
- The new Cargo comment explains why, with no work-item references.

**Findings**:
- 🔵 minor / medium — **`_RUN_BY_TASKS` not added to the checklist guard;
  point 1's "[PR] name each omission" goes stale** (Phase 3 item 7). Add
  to `_RESOLVES` and `_NAMED`; reword.
- 🔵 minor / medium — **Uneven names for the classification sets** (Phase
  3 item 1). Parallel names; update the assertion message string.
- 🔵 suggestion / medium — **Test of `artefacts.py` placed in
  `test_dev_builds.py`** (Phase 3 item 1). Use `test_artefacts.py`.
- 🔵 suggestion / medium — **Debug-info pin named after the mechanism**
  (Phase 5 item 2).
- 🔵 suggestion / low — **New `test_lint_server.py` rather than a class in
  `test_lint.py`** (Phase 2 item 1).
- 🔵 suggestion / low — **`build:cli:dev` description repeats the list**
  (Phase 3 item 4).
- 🔵 suggestion / low — **`artefacts.py` ends up with two names for the cli
  manifest** (Phase 3 item 5).

### Documentation

**Summary**: The plan finds almost every stale mention of the removed
leaves and deliberately leaves the golden fixture and historical docs
alone. The gaps are accuracy: the README checklist still claims tests
catch an omission they no longer catch; the work item's Requirement 2
contradicts the shim decision; the `_LOOPBACK_SEAMED` comment's reason has
changed; and a literal token swap would produce duplicated leaf names.

**Strengths**:
- Phase 3 item 6 lists every remaining mention with exact lines; a grep
  found none missed outside `meta/` and the golden fixture.
- The golden fixture and historical docs are left alone, with reasons.
- The checklist keeps its point count and its release-guard instructions.
- The loopback paragraph fixes an existing inaccuracy.
- Phase 2 updates every prose description of the clippy passes.
- The new Cargo comment records a non-obvious trade-off.
- Migration Notes cover habits and stale binaries.

**Findings**:
- 🟡 major / high — **Checklist point 1 would still claim `test_mise.py`
  names each omission** (Phase 3 item 7).
- 🟡 major / high — **Work item Requirement 2 and Open Question left
  contradicting the plan** (Phase 4 item 2). Also update the Technical Note
  about in-pytest shim builds.
- 🔵 minor / high — **Literal "replace each mention" yields duplicated
  leaf names** (Phase 3 item 6).
- 🔵 minor / high — **Section intro still describes `--group` named
  builds** (Phase 3 item 7).
- 🔵 minor / medium — **`_LOOPBACK_SEAMED` comment's reason no longer
  holds** (Phase 3 item 2).
- 🔵 minor / medium — **New module docstring describes only part of the
  module** (Phase 3 item 2).
- 🔵 minor / medium — **`build_launcher()` docstring clause is hard to
  parse** (Phase 3 item 5).
- 🔵 minor / high — **Second `test_mise.py` comment would reference a
  removed dict** (Phase 3 item 1).
- 🔵 suggestion / medium — **README doesn't mention the hooks lane claiming
  the shim** (Phase 3 item 7 / Phase 4 item 1).
- 🔵 suggestion / medium — **Eval descriptions still say "the dev CLI
  builds"** (Phase 3 item 4).

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-06T13:10:30+00:00

**Verdict:** REVISE

### Previously Identified Issues

- 🟡 **Arch / CQ / Corr / Test**: Phase 4 cannot merge before Phase 3 — Resolved
- 🟡 **Arch / Perf / Corr**: In-pytest launcher builds race `build:cli:dev` — Resolved for the launcher; a 2-unit shim race remains (see new issues)
- 🟡 **Performance**: Debug-info adopt/revert ignores noise — Resolved (rule's statistical strength questioned, see new issues)
- 🟡 **Performance**: Merge's benefit never measured — Partially resolved (the lock-wait measure added cannot work)
- 🟡 **Test Coverage**: `vendored_shim` filter misses drift-marker test — Resolved
- 🟡 **Test Coverage**: Per-lane count fails by design — Resolved
- 🟡 **Test Coverage**: Phase 4 TDD exemption avoidable — Resolved (guard verified red today)
- 🟡 **Test Coverage**: `dev-frontend` lint coverage unpinned — Resolved
- 🟡 **Documentation**: Checklist point 1 overclaims — Resolved (replacement slightly overstates, see new issues)
- 🟡 **Documentation**: Work item Requirement 2 contradiction — Partially resolved (new wording inaccurate for entrypoint and skill-invocation; AC1 and AC4 not aligned)
- 🔵 **CQ / Arch / Std**: `build_shim()` bypasses `SHIM` — Resolved
- 🔵 **CQ / Std / Test**: Launcher test coupled to private state — Resolved
- 🔵 **CQ / Std**: Vocabulary half-migrated — Partially resolved (comment and assertion phrase above the renamed set keep "launcher")
- 🔵 **CQ / Arch / Test**: `DEV_BUILD` not selected from model; membership unguarded — Resolved for the model and evals; partially resolved for lanes (stale binaries mask `not built`)
- 🔵 **CQ / Docs / Arch**: Module docstring and `_LOOPBACK_SEAMED` — Resolved
- 🔵 **Arch / Corr**: Shim subset checked by hand — Resolved (manifest pin; reads only `[dependencies]`)
- 🔵 **Performance**: CI analysis wrong — Resolved
- 🔵 **Perf / Corr**: Link-time method — Resolved
- 🔵 **Performance**: macOS-only decision — Resolved (explicit scoping)
- 🔵 **Correctness**: `--runs 3` after record — Resolved
- 🔵 **Correctness**: Missing `import pytest` — Resolved
- 🔵 **Test / Corr**: Fail-before claims — Partially resolved (renamed `test_mise` tests and two lane cases pass today)
- 🔵 **Documentation**: duplicated leaf names, README intro, `build_launcher` docstring, second `test_mise` comment, eval descriptions, shim-claim pattern — Resolved
- 🔵 Suggestions (`shlex.join`, release-guard args, comment restating, critical path, pin naming, `test_lint.py` placement, description list, manifest constants, unrun lanes) — Resolved or explicitly scoped out

### New Issues Introduced

- 🟡 **Performance / Correctness**: The lock-wait `grep` can never match — every `run-*.log` line starts with a timestamp (`timeline.py:194-195`) and may carry ANSI codes. Use the record's per-task `lock_wait_seconds` instead.
- 🟡 **Test Coverage** (+ Correctness minor): The Phase 3 fingerprint check is blind — `_cargo_build` runs `--quiet` with captured output, so neither dirty reasons nor `Compiling` lines reach the operator. Run `LAUNCHER_BUILD` directly with `CARGO_LOG`, or compare the launcher artefact's mtime.
- 🟡 **Documentation** (+ Architecture minor): README, Requirement 2 and Technical Notes say every lane with the edge claims the shim; entrypoint and skill-invocation still call `build_shim()` (a freshness check behind the edge).
- 🔵 **Arch / Perf / Corr**: The shim joining the counted build leaves a 2-unit race with the tasks suites' `build_shim()`; Phase 1 and Phase 5's "runs agree" gates give no guidance and may force ~25-minute retakes.
- 🔵 **Arch / Test / Corr / Docs**: Lanes rely on `not built`, which stale `cli/target/debug` copies mask; suggest `claim_task_built` refuse names outside `DEV_BUILD`.
- 🔵 **Architecture**: Phase 3 documents the hooks claim that only Phase 4 enacts.
- 🔵 **Performance**: The in-pytest waits the change removes never reach a log; compare the hooks, entrypoint, skill-invocation and evals task durations instead.
- 🔵 **Performance**: n=3 `beyond` wrongly adopts ~20% of the time under no effect; decide on targeted cold `cargo build` timings with non-overlapping ranges.
- 🔵 **Performance**: Before-vs-without comparison spans days of host drift; retake the before record back to back.
- 🔵 **Docs / Corr**: Work item AC4 lacks the `beyond` rule; AC1 still claims unit counts never vary.
- 🔵 **Test Coverage**: Nothing checks `build_launcher()`/`build_shim()` actually pass the new constants to cargo.
- 🔵 **Code Quality**: `_SERVER` and `DISPATCHED_SUBBINARIES` become dead in `test_dev_builds.py`; existing string-equality command tests depend on shell quoting.
- 🔵 **Std / Test**: `clippy_ctx` duplicates `test_lint.py`'s `ctx` and `_command`; imports unaliased.
- 🔵 **Standards**: `_DEV_BUILT_SUBBINARIES` holds tokens while sibling `SUBBINARIES` holds `DevBinary`s.
- 🔵 Suggestions: rename `LAUNCHER_BUILD` (it builds seven binaries) and pass `LAUNCHER.name`; drop unit counts from `build_shim`'s docstring; name the autouse guard as an invariant; word the guard's scope as "builds through artefacts"; strip pytest's summary line from the collected-ID diff; widen the shim-subset test to target and features tables; derive toolchain fields rather than list them; let the decided trial record stand as the after record if nothing changes.

### Assessment

The plan is much stronger: 30 of the 38 earlier findings are resolved, the
rest partially, and the reviewers verified the new mechanisms (hooks guard
red today, conftest override precedence, manifest pin passing, module-name
filters) against the real code. The verdict stays REVISE only because three
new major findings meet the threshold, and all three are narrow, mechanical
corrections introduced by the last edit: a broken `grep`, a check that can't
see cargo's output, and an over-general sentence about which lanes claim the
shim. None touches the plan's structure.

## Re-Review (Pass 3) — 2026-12-06T19:30:27+00:00

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Perf / Corr**: Lock-wait `grep` can never match — Resolved (jq over per-task `lock_wait_seconds`, verified against a kept record)
- 🟡 **Test / Corr**: Fingerprint check blind — Resolved (mtime check on the uplifted launcher; reasoning verified)
- 🟡 **Docs / Arch**: "Every lane with the edge claims the shim" — Resolved
- 🔵 **Arch / Perf / Corr**: 2-unit shim race vs "runs agree" gates — Resolved for trial records; partially resolved for the base timing record (see new issues)
- 🔵 **Arch / Test / Corr / Docs**: Stale binaries mask `not built` — Partially resolved (claims and eval lookups refuse; direct `cli/target/debug` readers bypass, and Migration Notes overstate)
- 🔵 **Architecture**: Phase 3 documented Phase 4's claim — Resolved
- 🔵 **Performance**: In-pytest waits invisible — Resolved (lane durations compared with `--task`)
- 🔵 **Performance**: n=3 `beyond` rule — Resolved (interleaved targeted builds, 1-in-20 separation)
- 🔵 **Performance**: Before-vs-without not back to back — Resolved
- 🔵 **Docs / Corr**: AC1 and AC4 — Resolved
- 🔵 **Test Coverage**: Builders not checked to pass their arguments — Resolved (process-boundary tests)
- 🔵 **Code Quality / Standards**: dead names, quoting-dependent tests, `clippy_ctx`, `_DEV_BUILT_SUBBINARIES`, `LAUNCHER_BUILD`, guard naming, docstring counts, vocabulary leftovers — Resolved
- 🔵 Suggestions (guard scope wording, collected-ID summary line, shim-subset tables, toolchain fields, after-record reuse) — Resolved

### New Issues Introduced

- 🟡 **Performance** (+ Architecture, Correctness minor): The base timing record's fresh jj workspace makes run 1 pay one-time installs (docs `node_modules`, `.venv`, docs build, possibly `mise trust`) that the tip never pays, widening the baseline spread. Take it in the same workspace, or warm the new one with an untimed `mise run` first.
- 🔵 **Perf / Arch**: The retake rule should exempt the base timing record, whose tree still has the launcher race; it supplies wall-clock only.
- 🔵 **Performance**: The full-run slowdown guard reverts a neutral setting ~1 time in 5; give it a practical threshold or make `beyond` trigger a retake.
- 🔵 **Performance**: Entrypoint and skill-invocation lane durations fall by construction (their compile moves into `build:cli:dev`); headline the whole-run wall-clock and compare lane end times.
- 🔵 **Correctness**: Phase 1's "several hundred" check reads one of six racing pre-merge leaves; sum every `build:cli:*:dev` task for the before record.
- 🔵 **Correctness**: The jq `total` is a per-kind object, not the summed total `compare-builds` judges.
- 🔵 **Code Quality / Standards / Architecture**: Dev-build membership is computed twice (`artefacts._DEV_BUILT_NAMES`, `toolchain._dev_built`) under names one letter from `DEV_BUILD`; expose one public query from `dev_builds.py`.
- 🔵 **Test Coverage**: `_dev_built`'s refusal has no red test demanding it; add one or drop the refusal.
- 🔵 **Code Quality / Test**: The argument-vector tests still need cargo on PATH because `require` runs first; patch it out.
- 🔵 **Standards**: `test_mise.py`'s `_DEV_BUILD` is a task-name string; call it `_DEV_BUILD_LEAF`.
- 🔵 **Documentation**: The overviews still say "every lane that runs a launcher"; the README says the full model serves the evals (only release-guard now); Migration Notes overstate the refusal.
- 🔵 Suggestions: name the targeted metric (CPU or wall-clock) in advance; note the ~325 MB design-automation download per cold run; mtime-check the shim too; correct the red-state inventory (collection errors clear after item 3; all three `test_artefacts.py` tests red until item 5); use the repo's `monkeypatch.setattr(module.subprocess, "run", …)` idiom; annotate the toolchain test; one import form in the hooks conftest; tidy AC4's wording; name `build:cli:dev` in `claim_task_built`'s docstring.

### Assessment

The plan is now acceptable for implementation. Every major finding from passes 1 and 2 is resolved, and the reviewers verified the new mechanisms (jq paths, `--config` override, jj workspace commands, claim refusal against existing callers, mtime reasoning, repeated `--task` pass-through, shim-race arithmetic) against the real code. One major finding remains, on the comparability of the base timing record, and the rest are minor wording, naming and measurement-reading refinements. Plan is acceptable but could be improved; see the major finding above.

## Re-Review (Pass 4) — 2026-12-06T20:03:41+00:00

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Performance** (+ Arch, Corr): Fresh base workspace pays one-time installs — Resolved (all records in one workspace via `jj new <base>` / `jj new <tip>`; flow verified against jj snapshotting, provenance and `.gitignore:84`)
- 🔵 **Perf / Arch**: Base timing record and the retake rule — Resolved (exempt; race wins counted)
- 🔵 **Performance**: Slowdown guard false-revert rate — Resolved (2% margin; ~0.2–6% false-revert depending on run variance)
- 🔵 **Performance**: Lane durations move by construction — Resolved (`end_seconds`; leaf-duration comparison has a new flaw, below)
- 🔵 **Performance**: Undefined "faster" — Resolved (user + system CPU seconds)
- 🔵 **Performance**: Design-automation download — Resolved (noted as noise)
- 🔵 **Correctness**: Phase 1 single-leaf check — Resolved (sums every leaf; scale issue below)
- 🔵 **Correctness**: jq `total` an object — Resolved
- 🔵 **Corr / Docs / Arch**: Migration Notes overstated — Resolved
- 🔵 **CQ / Std / Arch**: Membership computed twice; naming — Resolved (`DEV_BUILD_NAMES` single query)
- 🔵 **Test Coverage**: `_dev_built` untested — Resolved (dropped; field-derived guard test)
- 🔵 **CQ / Test**: Tests need cargo on PATH — Resolved
- 🔵 **Test Coverage**: mtime check launcher-only — Resolved (shim too)
- 🔵 **Test Coverage**: Red-state inventory — Partially resolved (see below)
- 🔵 **Standards**: `_DEV_BUILD` naming, patch idiom, annotations, double import — Resolved
- 🔵 **Documentation**: overviews, README model consumers, AC4 wording, docstring — Resolved

### New Issues Introduced

- 🟡 **Correctness**: The "about 500" `dev_leaves` expectation is a unit-graph figure, but `dev_leaves` counts `Compiling` lines, which omit `run-custom-build` units and print once per package per invocation; a valid cold before record likely shows the low-to-mid 400s. State the race check by its signature (hundreds vs. a few dozen when the in-pytest launcher wins) and compare after against before, not against 500.
- 🔵 **Test Coverage**: `tasks/__init__.py` imports `tasks.build`, so the whole `tasks` package is unimportable between items 2 and 3; treat them as one green step.
- 🔵 **Correctness**: The "with" record is taken on an uncommitted setting, so its provenance names the tip with `matched: false`; commit the setting and pin first.
- 🔵 **Performance**: Summed base leaf durations double-count lock waits; compare the leaves' span (latest end minus earliest start) instead.
- 🔵 **Documentation**: "six racing per-binary leaves" should be five (`default` never reaches `migrate:dev`); the README's "every lane and eval that runs one of those binaries depends on the leaf" should say integration lane, since the tasks suites run the shim without the edge.

### Assessment

Standards, code quality and architecture are clean. Every finding from passes 1–3 is resolved except one partially resolved red-state note. The remaining items are one major measurement-reading correction (the `dev_leaves` scale) and four minor wording or provenance fixes — all mechanical, none structural. The plan is acceptable for implementation; applying these five would remove the last known traps in reading the records.

## Re-Review (Pass 5, correctness only) — 2026-12-06T20:15:37+00:00

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Correctness**: `dev_leaves` expectation in unit-graph units — Resolved (now read in `Compiling` lines; but see the new signature finding)
- 🔵 **Correctness**: "With" record on an uncommitted setting — Resolved
- 🔵 **Test Coverage**: `tasks` package unimportable between items 2 and 3 — Resolved
- 🔵 **Performance**: Summed leaf durations double-count lock waits — Resolved (span; selection should use the same `^build:cli:.*dev$` regex)
- 🔵 **Documentation**: "six" leaves; README lane scope — Resolved

### New Issues Introduced

- 🟡 **Correctness**: The "under about 100" race signature catches only an in-pytest `build_launcher()` that runs before *every* leaf. A partial win (after vcs or work, before the launcher leaf) leaves `dev_leaves` in the hundreds yet silently drops up to ~190 launcher units from the before total, more than the ~30-unit margin. Exact signature: on the before tree `build_launcher()` and the `build:cli:dev` leaf run the identical selection, so the leaf compiles nothing exactly when an in-pytest launcher build ran first — retake when `.tasks["build:cli:dev"].units.compiling == 0`.
- 🔵 **Correctness**: "Within a few lines of Phase 1's sum" needs a direction and bound — the before tree can print duplicate lines for build-time variants (roughly −15 to +5 after minus before).
- 🔵 **Correctness**: The after-record reuse rule should compare trees, not commits (`jj diff --from <measured> --to @ --name-only -- cli mise.toml tasks tests/support` empty), and the base timing and "without" records should be committed before the setting, so a revert cannot drop them.

### Assessment

All pass-4 findings are resolved. One major measurement-reading correction remains, with an exact one-line replacement, plus two minor precision fixes. None is structural; the plan stays acceptable for implementation.

### Changes applied after pass 5 (not re-reviewed, at the user's request)

- Launcher-race detection now uses the exact signature `.tasks["build:cli:dev"].units.compiling == 0`, in Implementation Approach, Phase 1 and Phase 5; `dev_leaves` is kept as a sanity figure only.
- Phase 6's `dev_leaves` comparison has a stated band (about −15 to +5 lines) and its cause.
- The after-record reuse rule compares trees with `jj diff --from <measured commit> --to @ --name-only -- cli mise.toml tasks tests/support`; the base timing and "without" records are committed before the setting is touched.
- The leaf-span selection names `^build:cli:.*dev$`, the launcher leaf included.

### Final verdict — 2026-12-06T21:27:10+00:00

**Verdict:** APPROVE

Approved by the reviewer after pass 5 and the follow-up changes above. The plan is marked `ready`.
