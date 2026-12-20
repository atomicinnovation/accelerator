---
type: "plan-review"
id: "2026-12-20-draft-bp3vee-claim-dev-binaries-out-of-cargos-output-path-review-1"
title: "Plan Review: Claim Dev Binaries Out of Cargo's Output Path Implementation Plan"
date: "2026-12-20T20:22:52+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-20-draft-bp3vee-claim-dev-binaries-out-of-cargos-output-path"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "standards"]
review_number: 1
review_pass: 2
tags: ["build-system", "ci", "flakes"]
last_updated: "2026-12-20T20:30:27+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Claim Dev Binaries Out of Cargo's Output Path Implementation Plan

**Verdict:** REVISE

The plan is sound in shape: a shared claim core under `tasks/shared/` with
injectable clock, target directory and timeout, domain errors translated at
each edge, named lookups replacing import-time constants, and a guard pinned
to today's ten findings that shrinks phase by phase. Three major findings
reach the revise threshold: a pytest-side timeout test that cannot shorten
the timeout, a new public `cargo_output_path` the guard cannot see, and unit
lane isolation from the overlay's claim held per module rather than
lane-wide. The rest are duplication and naming issues in the claim stores,
the override rule and the `Toolchain` factory.

### Cross-Cutting Themes

- **Two claim stores** (flagged by: architecture, code-quality, correctness)
  — `ClaimedBinaries` serves tasks only; `claim_task_built` keeps its own
  unmemoised directory and re-copies over handed-out paths.
- **Override-or-claim rule written twice** (flagged by: architecture,
  code-quality, standards) — `dev_binary` and `_overridden_or_claimed` differ
  in name, argument order and return type.
- **`Toolchain.claimed` misnamed and re-deriving the output path** (flagged
  by: architecture, code-quality, standards).
- **`cargo_output_path` bypasses the guard** (flagged by: test-coverage,
  correctness).
- **Timeout test cannot shorten a default-bound timeout** (flagged by:
  test-coverage, correctness).
- **Overlay stub per module, not lane-wide** (flagged by: architecture,
  test-coverage).
- **Claimed launcher gets a new `launcher_id` per run** (flagged by:
  architecture, correctness).

### Findings

#### Major

- 🟡 **Test Coverage + Correctness**: Patching `CLAIM_TIMEOUT_SECONDS` cannot
  shorten the pytest-side claim's timeout
  **Location**: Phase 1: Tests — `test_artefacts.py` timeout test
  The default argument binds at definition; the patched name no longer
  exists in `artefacts`.
- 🟡 **Test Coverage + Correctness**: The guard cannot see the new public
  `cargo_output_path()`
  **Location**: Phase 1 claim core and Phase 2 rules
  A future reader calling it passes the guard.
- 🟡 **Architecture + Test Coverage**: Overlay I/O fenced off per module
  rather than lane-wide
  **Location**: Phase 3: unit-test stubbing
  The repository precedent is an autouse fixture in
  `tests/unit/tasks/conftest.py`.

#### Minor

- 🔵 **Architecture + Code Quality + Correctness**: Two claim registries;
  `claim_task_built` unmemoised and re-copies over handed-out paths
  **Location**: Phase 1 §1–§2
- 🔵 **Correctness + Test Coverage**: Memo key includes `target_dir` but the
  claimed file name does not; memoisation and lazy creation untested
  **Location**: Phase 1 claim core and tests
- 🔵 **Architecture + Code Quality + Standards**: Override-or-claim policy
  written twice with mirrored signatures
  **Location**: Phase 1 §2 and Phase 3
- 🔵 **Architecture + Code Quality + Standards**: `Toolchain.claimed`
  misnamed; `debug` re-derives cargo's output path
  **Location**: Phase 5
- 🔵 **Code Quality**: `artefacts.py` exemption looks dead
  **Location**: Phase 2 rules
- 🔵 **Code Quality + Correctness**: Fixture names and the "string literal"
  form not defined in the rule grammar
  **Location**: Phase 2 rules and fixtures
- 🔵 **Standards**: `dev_binary` shadows the `DevBinary` model
  **Location**: Phase 1 §2
- 🔵 **Standards**: `claim_for_task` and `claim_task_built` are near-homonyms
  **Location**: Phase 1 §1
- 🔵 **Test Coverage**: Importing `_launcher` from the conformance module
  may re-run its collection-time call
  **Location**: Phase 3 tests
- 🔵 **Architecture + Correctness**: Claimed launcher changes its
  `current_exe`-derived identity in the runtime-tree cache
  **Location**: Phase 3

#### Suggestions

- 🔵 **Code Quality**: `research_guard` duplicated in two modules
  **Location**: Phase 4
- 🔵 **Standards**: `test_test_helpers.py` names location, not subject
  **Location**: Phase 3 tests
- 🔵 **Standards**: Add the claim invariant to `tasks/CLAUDE.md`
  **Location**: Phase 6
- 🔵 **Architecture**: Claimed copies leak when a task process is killed by a
  signal
  **Location**: Phase 1 §1

### Strengths

- ✅ One-way dependency (`tests/support` → `tasks/shared`) with domain errors
  translated to `pytest.fail` / `Exit` at the edges.
- ✅ Clock, target directory and timeout seams make the timeout path
  testable for the first time, entirely under `tmp_path`.
- ✅ Guard scope set by `DEV_BUILD_NAMES`, not an allowlist; pinned set
  shrinks phase by phase so each phase is green and mergeable.
- ✅ The ten pinned findings match the tree line for line; claims happen in
  the task body before `context.run`, so copies outlive the child.
- ✅ Process-boundary behaviour tested in real subprocesses.
- ✅ Lookups replace import-time constants, removing collection-time side
  effects.

### Recommended Changes

1. **Give `claim_artefact` an explicit `timeout` keyword the test passes**
   (addresses: timeout patch finding).
2. **Report any reference to `cargo_output_path` in the scanned tree outside
   `tests/support/`**; define rootless literals and non-constant segments as
   non-findings (addresses: guard bypass, dead exemption, string-literal
   definition).
3. **Move the overlay stub to an autouse fixture in
   `tests/unit/tasks/conftest.py`** (addresses: per-module fencing).
4. **Back `claim_task_built` with its own `ClaimedBinaries`; claim each
   target directory into its own subdirectory; strengthen the memo tests**
   (addresses: two stores, memo key).
5. **One `overridden_or_claimed(binary, *, override, claim)` in the core**;
   rename the pytest wrapper and the task-side claim (addresses: override
   rule twice, `dev_binary`, near-homonyms).
6. **Rename `Toolchain.claimed` to `Toolchain.resolved`; `debug` uses
   `cargo_output_path`** (addresses: Toolchain naming).
7. **Smaller**: `_launcher` tests in `test_conformance.py`; research lookup
   in a research `conftest.py`; `test_accelerator_env.py`; note the
   `launcher_id` behaviour under Key Discoveries.

## Per-Lens Results

### Architecture

**Summary**: Structurally sound; one-way dependencies and injectable seams.
Main weakness: `accelerator_env()` now hides I/O, fenced per module rather
than lane-wide. Claim lifetime, memoisation and override policy each built
twice; output-path mapping re-derived in `Toolchain.debug`.

**Findings**:
- 🟡 major/medium — Phase 3: Overlay I/O fenced off per module rather than
  lane-wide. Use an autouse fixture in `tests/unit/tasks/conftest.py`.
- 🔵 minor/medium — Phase 1: Two claim registries with different lifetime
  and memoisation rules; back `claim_task_built` with `ClaimedBinaries`.
- 🔵 minor/medium — Phase 1/3: Override-or-claim policy implemented twice;
  one `override_or_claimed` in the core.
- 🔵 minor/medium — Phase 5: `Toolchain.debug` re-derives the output path;
  `claimed` names a construction that may not claim.
- 🔵 minor/low — Phase 3: Claimed launcher changes its `current_exe`-derived
  identity in a persistent cache; confirm acceptable.
- 🔵 suggestion/low — Phase 1: Claimed copies leak on SIGTERM/SIGHUP; state
  the tradeoff or use `unwinding_signals()`.

### Code Quality

**Summary**: Well structured; core with Clock/timeout seams and domain
errors. Small duplications and naming issues remain.

**Findings**:
- 🔵 minor/medium — Phase 1 §2: Two process-lifetime claim stores survive.
- 🔵 minor/medium — Phase 1/3: Override-or-claim written twice with mirrored
  signatures.
- 🔵 minor/medium — Phase 5: `Toolchain.claimed` misleading for `debug`.
- 🔵 minor/medium — Phase 2: `artefacts.py` exemption looks dead.
- 🔵 minor/medium — Phase 2: Fixture names don't map to the rule grammar;
  `os.path.join`/f-string forms unused today.
- 🔵 suggestion/low — Phase 4: `research_guard` duplicated in two modules.

### Test Coverage

**Summary**: Strong, proportionate strategy. Gaps: the pytest-side timeout
test cannot shorten the timeout; the guard cannot see `cargo_output_path`;
the memoisation test passes without memoisation.

**Findings**:
- 🟡 major/high — Phase 1: Patching `CLAIM_TIMEOUT_SECONDS` cannot shorten
  the pytest-side claim's timeout.
- 🟡 major/medium — Phase 1/2: The guard cannot see `cargo_output_path()` or
  non-literal binary names.
- 🔵 minor/high — Phase 1: Memoisation test passes without memoisation; lazy
  creation and `(target_dir, binary)` key untested.
- 🔵 minor/low — Phase 3: Importing `_launcher` from the conformance module
  may re-run its collection-time launcher call.
- 🔵 suggestion/low — Phase 3: Unit-lane isolation depends on per-module
  fixtures.

### Correctness

**Summary**: Core logic holds; pinned findings and phase shrinkage add up.
Risks are small and local: default-argument binding, memo naming, the
undefined string-literal form, and the `cargo_output_path` bypass.

**Findings**:
- 🔵 minor/high — Phase 1: Patching `CLAIM_TIMEOUT_SECONDS` cannot shorten a
  default-argument timeout.
- 🔵 minor/medium — Phase 1: Memo key includes `target_dir` but the claimed
  file name does not.
- 🔵 minor/medium — Phase 1/3: Unmemoised `dev_binary` re-copies over a path
  already handed out and executed.
- 🔵 minor/medium — Phase 2: The "string literal" form is fixtured but not
  defined; `test_accelerator_entrypoint.py:448` is ambiguous.
- 🔵 minor/medium — Phase 1/2: Public `cargo_output_path` is a reader path the
  guard cannot see.
- 🔵 suggestion/low — Phase 3: A claimed launcher gives each run a new
  `launcher_id` in the runtime-tree cache.

### Standards

**Summary**: Mostly follows conventions (module placement, `Error` suffix,
`require_*`, guard shape, README section). Naming of the new resolution API
is less consistent.

**Findings**:
- 🔵 minor/high — Phase 1 §2: `dev_binary` shadows `DevBinary`.
- 🔵 minor/medium — Phase 1 §1: `claim_for_task` / `claim_task_built`
  near-homonyms.
- 🔵 minor/medium — Phase 1/3: Two resolvers with divergent signatures.
- 🔵 minor/high — Phase 5: `Toolchain.claimed` used for unclaimed paths.
- 🔵 suggestion/medium — Phase 3: `test_test_helpers.py` names location not
  subject.
- 🔵 suggestion/low — Phase 6: State the claim invariant in
  `tasks/CLAUDE.md`.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-20T20:30:27+00:00

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Test Coverage + Correctness**: Timeout patch cannot shorten the
  pytest-side claim — Resolved (`claim_artefact` takes `timeout`)
- 🟡 **Test Coverage + Correctness**: Guard cannot see `cargo_output_path`
  — Resolved (any reference is a finding; exempt files listed)
- 🟡 **Architecture + Test Coverage**: Overlay stub per module — Resolved
  (lane-wide `overlay_binaries_stubbed` in `tests/unit/tasks/conftest.py`)
- 🔵 **Architecture + Code Quality + Correctness**: Two claim stores —
  Resolved for `claim_task_built`; `_cargo_build` left alone and stated in
  What We're NOT Doing
- 🔵 **Correctness + Test Coverage**: Memo key vs file name; memo tests weak
  — Resolved
- 🔵 **Architecture + Code Quality + Standards**: Override rule twice —
  Resolved (`overridden_or_claimed` in the core)
- 🔵 **Architecture + Code Quality + Standards**: `Toolchain.claimed` —
  Resolved (`Toolchain.resolved`; `debug` uses `cargo_output_path`)
- 🔵 **Code Quality**: Dead `artefacts.py` exemption — Resolved
- 🔵 **Code Quality + Correctness**: String-literal form undefined —
  Resolved
- 🔵 **Standards**: `dev_binary` / near-homonym names — Resolved
- 🔵 **Test Coverage**: `_launcher` imported across modules — Resolved
- 🔵 **Architecture + Correctness**: `launcher_id` churn; signal leak —
  Resolved (stated under Key Discoveries)
- 🔵 **Standards**: `test_test_helpers.py` name — Resolved
- 🔵 **Code Quality**: `research_guard` duplicated — Still present (accepted)
- 🔵 **Standards**: `tasks/CLAUDE.md` pointer — Still present (accepted)

### New Issues Introduced (all addressed after this pass)

- 🔵 **Standards**: Mirror-image wrapper name — renamed
  `overridden_or_task_built`
- 🔵 **Correctness**: `Path()` normalised overrides — the rule now returns
  the raw string; test pins `./accelerator` and `""`
- 🔵 **Correctness**: Per-target subdirectory naming — `mkdtemp` per key;
  isolation test uses same-basename target dirs
- 🔵 **Test Coverage**: Set comparisons hide double reports — sorted lists;
  nested `str(...)` fixture line
- 🔵 **Test Coverage**: `claim_task_built` not-built translation untested —
  `target_dir`/`timeout` keywords and a test added
- 🔵 **Test Coverage**: `_REPO_ROOT`/`REPO` roots — added to the root names
- 🔵 **Test Coverage**: Lazy-creation test vacuous; alias scope fixtures —
  added
- 🔵 **Code Quality**: Shared catch tuple — `ClaimRefusedError` base

Accepted without change: `os.path.join`/f-string guard forms (required by
the work item's acceptance criteria); `research_guard` duplication (a shared
conftest would force tests to import from conftest); moving `claim_or_exit`
out of the core (the work item places the task-side claim there);
`tasks/CLAUDE.md` pointer (the README section is the documented home).

### Assessment

No critical or major findings remain. The plan is implementation-ready.
