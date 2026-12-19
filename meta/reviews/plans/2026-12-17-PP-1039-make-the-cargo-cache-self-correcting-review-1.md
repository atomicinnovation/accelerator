---
type: "plan-review"
id: "2026-12-17-PP-1039-make-the-cargo-cache-self-correcting-review-1"
title: "Plan Review: Make the Cargo Cache Self-Correcting Implementation Plan"
date: "2026-12-17T14:43:14+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-17-PP-1039-make-the-cargo-cache-self-correcting"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "security", "safety", "standards", "performance"]
review_number: 1
review_pass: 3
tags: ["build-system", "ci", "caching", "rust-cache", "cargo"]
last_updated: "2026-12-17T15:27:26+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Make the Cargo Cache Self-Correcting Implementation Plan

**Verdict:** REVISE

The plan follows the work item closely. It is test-first in every code phase
and names its types in the domain's own terms (`JobCachePrefix`, `CacheState`,
`RecompiledCrates`, `JobClass`, `UNGUARDED_CALLS`). It also turns the
workflow conventions into named rules that each fixture must report exactly.
One critical defect undermines the key design: `hashFiles('cli/Cargo.toml')`
covers `[workspace.package].version`, and every prerelease bumps that version,
so the key would change on every `main` push and the cache would never warm.
Beyond that, the guard design leaves several gaps. Its seams with `run_cargo`
are untested, it has no policy for its own failures, it resolves target
directories incompletely, deletions can race, and the probe procedure is
flawed. The token wiring of Decision 10 also places a write-scoped token in
the signing steps.

### Cross-Cutting Themes

- **The manifest hash churns on every prerelease** (flagged by: performance,
  correctness): `cli/Cargo.toml:57` holds the workspace version, which
  `tasks/version.py:89` rewrites on every `main` push in a `[skip ci]` commit.
- **Module-granularity token wiring** (flagged by: security, architecture):
  Decision 10 gives `GH_TOKEN` to the sign steps, which make no cargo call and
  hold the signing secret, and it couples token wiring to incidental imports.
- **The guard's own failure modes** (flagged by: code-quality, safety,
  correctness): the plan defines no outcome for `gh` listing failures,
  `cargo metadata` failures, unparseable stream lines or incomplete runner
  variables. The release path in particular must fail open.
- **The `run_cargo` contract is underspecified** (flagged by: code-quality,
  architecture, performance, test-coverage, correctness): it has two
  environment channels, an untyped options bag, an implicit guard wiring, and
  an echo whose interaction with `hide`, `pty` and `warn` is not stated.
- **Hand-maintained job lists and duplicated models** (flagged by:
  architecture, code-quality, standards): `RELEASE_PATH_JOBS`, `JOB_PINS`,
  `CACHED_TARGET_DIRECTORIES` and a fourth mise task-graph model are kept by
  hand, unchecked against the workflow or the existing `TaskGraph`.
- **Concurrent deletion** (flagged by: correctness, safety): parallel guarded
  calls in one job, or overlapping `main` runs, race to delete the same
  entries, and the client reports the resulting not-found errors as failures.

### Tradeoff Analysis

- **Security vs simplicity of token wiring**: security wants the token kept
  out of cargo's child processes (a separate post-build step that acts on the
  guard's verdict), while the plan's design keeps the guard inline. The work
  item already fixes "passes the job token to every step that runs the guard".
  Needs a user decision.
- **Encapsulation vs rule visibility**: a composite action for the per-job
  cache trio would remove repetition, but the workflow rules would then have
  to read through it. Keep the inline form as a deliberate choice.

### Findings

#### Critical

- 🔴 **Performance / Correctness**: Every prerelease version bump changes the
  manifest hash, so the cache never warms
  **Location**: Desired End State / Phase 2, Section 3 / Phase 4 step 10
  `[workspace.package].version` in `cli/Cargo.toml` is bumped on every `main`
  push, so each `main` run and each later pull request restores nothing, with
  no fallback, and `prerelease` never gets an exact hit.

#### Major

- 🟡 **Security / Architecture**: Module granularity puts a write-scoped job
  token into the signing steps for no benefit
  **Location**: Decision 10; Phase 7 rule (i)
  `prerelease:sign` and `release:sign` never call cargo, yet rule (i) would
  require `GH_TOKEN` beside `ACCELERATOR_RELEASE_SECRET_KEY`.
- 🟡 **Security**: An `actions: write` token sits in the environment of
  untrusted build scripts in every test and check job
  **Location**: Phase 7, Section 2; Decision 14
  Build scripts and proc macros inherit `GH_TOKEN`, including on same-repo and
  bot pull requests, where the guard never uses it.
- 🟡 **Code Quality / Safety**: The guard has no failure policy for its own
  faults
  **Location**: Phase 5, Section 3
  Listing, metadata, parse and environment failures have no defined outcome.
  A release-path job must not fail on them, and a read-only listing must not
  turn a clean `main` run red.
- 🟡 **Code Quality / Test Coverage**: The guard's wiring inside `run_cargo`
  is implicit and untested
  **Location**: Phase 5, Sections 2 and 5
  `GuardedBuild` is undefined, `CacheGuard` has no constructor, and no test
  checks that a guarded call is handed to the guard.
- 🟡 **Code Quality**: `run_cargo` has two environment channels and an untyped
  `**run_options` passthrough
  **Location**: Phase 5, Section 5
- 🟡 **Test Coverage**: The unit test suite would run with the guard active in
  CI
  **Location**: Phase 7 / Phase 5 helper tests
  `test:unit:tasks` runs in a step that receives the cache variables and
  `GH_TOKEN`.
- 🟡 **Test Coverage / Correctness**: The merged pty stream parsing is claimed
  but never tested, and unparseable lines fail open
  **Location**: Decision 5 / Phase 5, Section 1
- 🟡 **Test Coverage**: The prefix is not built from runner variables in the
  real-key test
  **Location**: Phase 5, Section 1 (`test_job_cache_prefix.py`)
- 🟡 **Test Coverage**: No rule checks that the key actually carries the pin
  fragment
  **Location**: Phase 2, Section 1
- 🟡 **Architecture**: Job classification is a hand-maintained list that
  nothing ties to the workflow
  **Location**: Phase 5, Section 3 (`RELEASE_PATH_JOBS`)
- 🟡 **Correctness**: `CargoCommand.target_dir` and `manifest` would be
  rendered into `cargo pup`'s argv
  **Location**: Phase 5, Section 5 / Phase 6 table
- 🟡 **Correctness**: The default target directory for member manifests is
  unspecified
  **Location**: Decision 12
- 🟡 **Correctness / Safety**: Concurrent guarded calls on `main` race to
  delete the same entries
  **Location**: Phase 5, Sections 3 and 4
- 🟡 **Correctness**: The probe re-run reasoning is wrong
  **Location**: Phase 8, Steps 3-5
  An exact hit saves nothing, and a probe run that misses saves probe-built
  entries that hide the warnings.
- 🟡 **Correctness**: The probe's case (d) failure can abort `test:unit:cli`
  before it warns
  **Location**: Phase 8, Steps 2-5

#### Minor

- 🔵 **Safety**: Release-path jobs pull a newer HEAD before building, so the
  guard can delete valid entries on a false positive
  **Location**: Phase 5, Section 3
- 🔵 **Security**: Decision 14 grants `actions: write` on pull-request runs
  without recording the threat model
  **Location**: Decision 14
- 🔵 **Safety**: The purge confirmation listing omits `--limit` and is capped
  at 30 entries
  **Location**: Phase 4, Step 4
- 🔵 **Safety**: Nothing validates the job cache prefix before deletion
  **Location**: Phase 5, Section 3
- 🔵 **Safety**: No documented off switch if the guard fails `main`
  repeatedly
  **Location**: Phases 7-8
- 🔵 **Code Quality / Architecture / Performance / Test Coverage /
  Correctness**: The stdout echo contract (streaming, `hide`, `pty`, `warn`)
  is unspecified
  **Location**: Phase 5, Section 5
- 🔵 **Code Quality**: The domain guard raises invoke's `Exit` instead of a
  domain error
  **Location**: Phase 5, Section 3
- 🔵 **Code Quality**: `rust_cache_rules.py` risks becoming one very large
  test-support module
  **Location**: Implementation Approach
- 🔵 **Code Quality / Architecture**: Job lists and cached directories are
  duplicated across modules
  **Location**: Phases 1, 2, 5
- 🔵 **Code Quality**: Six near-identical accessors and a lambda table where
  data would do
  **Location**: Phase 1, Section 3
- 🔵 **Code Quality**: Subcommands are matched by string, and the
  message-format style per subcommand is not modelled
  **Location**: Phase 5, Section 5
- 🔵 **Architecture / Standards**: A new mise task-graph model duplicates the
  existing `TaskGraph`
  **Location**: Phase 1, Section 1
- 🔵 **Architecture**: Module-import granularity over-approximates where the
  guard runs
  **Location**: Decision 10 (merged into the major sign-step finding)
- 🔵 **Architecture / Code Quality**: The cache key expression is written
  twice per job
  **Location**: Phase 7, Section 2
- 🔵 **Correctness**: Case (g)'s key-equality check makes fixture (a) report
  two rules
  **Location**: Phase 7, Section 1
- 🔵 **Correctness**: The task-to-module mapping and import reachability are
  underspecified
  **Location**: Phase 1, Section 1 / Decisions 10-11
- 🔵 **Test Coverage**: The fixtures vary too little to catch weakened
  detectors
  **Location**: Phase 2, Section 2
- 🔵 **Test Coverage**: Detection of transitive guard-running steps has no
  fixture
  **Location**: Phase 7, Section 1
- 🔵 **Test Coverage**: Target-directory resolution for the out-of-cache rule
  has only one test
  **Location**: Phase 5, Section 1
- 🔵 **Performance / Standards**: `uv run --frozen` may sync the whole dev
  group before rust-cache
  **Location**: Decision 1
- 🔵 **Performance**: One `gh cache list` per guarded call on `main` where
  once per job would do
  **Location**: Phase 5, Section 3
- 🔵 **Standards**: The `GH_TOKEN` expression and flow-style YAML diverge
  from the workflow's style
  **Location**: Phase 7, Section 2; Decision 14
- 🔵 **Standards**: The `show-env` capture records its version inline rather
  than in a `.version` sidecar
  **Location**: Decision 8
- 🔵 **Standards**: The rule vocabulary departs from the `Rule(StrEnum)` and
  `Finding` convention
  **Location**: Implementation Approach
- 🔵 **Standards**: The guard's `cargo metadata` read bypasses
  `tasks/shared/cargo_metadata.py`
  **Location**: Phase 5, Section 3

#### Suggestions

- 🔵 **Security**: Expression interpolation into `run:` scripts without value
  validation
  **Location**: Phase 2, Section 3; Phase 7, Section 2
- 🔵 **Security**: The scope of the manually supplied purge token is
  unspecified
  **Location**: Phase 4, Step 4
- 🔵 **Safety**: Re-verify the final head before merging after the probe
  force-push
  **Location**: Phase 8, Steps 6-7
- 🔵 **Test Coverage**: Partial deletion failure and lazy `cargo metadata`
  are untested
  **Location**: Phase 5, Section 1
- 🔵 **Correctness**: An empty cache-hit value is not covered by the idle
  rule
  **Location**: Decision 9
- 🔵 **Architecture**: Separate the guard's verdict from its effects
  **Location**: Phase 5, Section 3
- 🔵 **Architecture**: Consider encapsulating the per-job cache trio
  **Location**: Phases 2 and 7
- 🔵 **Performance**: Compute the path-dependency rule with one reverse
  traversal
  **Location**: Phase 5, Section 3
- 🔵 **Performance**: Record entry sizes and restore/save durations
  **Location**: Phase 4
- 🔵 **Standards**: `JobClass` should be a `StrEnum`
  **Location**: Phase 5, Section 3
- 🔵 **Standards**: Point to the cargo-helper convention from
  `tasks/CLAUDE.md`
  **Location**: Phase 6, Section 3

### Strengths

- ✅ Domain types carry the work item's vocabulary directly, and
  `CacheState.from_environment` takes a mapping and returns `None` when idle.
- ✅ The guard's inputs are pure (`RecompiledCrates.from_build`), and I/O sits
  behind `CacheEntries` and `JobReport`. The cache client copies the existing
  injected-runner `gh` shape.
- ✅ Rules are named `Violation`s, and each fixture must report exactly its
  rule, which is stronger than the existing raise-only style.
- ✅ The pin-fragment tests derive the expected pins from the workflow's task
  closures, not from the module's own table.
- ✅ The `show-env` fixture is pinned to the `mise.toml` version, and the
  prefix tests use real keys tied to `VERIFIED_RUST_CACHE_COMMIT`.
- ✅ Deletion is scoped to `refs/heads/main` and the job prefix, pull requests
  never call `gh`, and the purge deletes by recorded ID with user
  confirmation.
- ✅ The rollout keeps the guard idle during migration (Phase 6) and turns it
  on only in Phase 7, so each phase can merge on its own.
- ✅ `cargo metadata` loads lazily, and `UNGUARDED_CALLS` is a reviewed,
  tested constant with reasons.

### Recommended Changes

1. **Resolve the manifest-hash churn with the user** (addresses: the critical
   finding). Requirement 1 names `hashFiles('cli/Cargo.toml')`, so a
   version-normalised digest is a deviation that needs a decision.
2. **Decide the token placement** (addresses: both security majors). Narrow
   rule (i) to steps that can reach `run_cargo`, and decide whether the token
   may reach cargo's child processes.
3. **Specify the `run_cargo` contract and the guard seam**: one typed
   environment, an explicit `GuardedBuild`, a `CacheGuard` constructor, a CI
   factory, a live line-filtering echo, internal `warn=True`, and helper tests
   for the seam.
4. **Give the guard a failure policy**: listing and other guard faults warn,
   the release path fails open, not-found deletions count as deleted, and the
   prefix is validated before any deletion.
5. **Fix target-directory resolution**: separate `builds_into` from argv,
   resolve the default from the workspace root, and parametrise the tests.
6. **Tighten the rules and tests**: the pin fragment in case (a), the
   release-path classification checked against the workflow, a guard-free
   environment in the unit suite, pty fixtures, runner-variable prefixes,
   fixture (a) updated for (g), and richer fixtures.
7. **Fix the probe procedure** (Phase 8) and the purge confirmation (Phase 4).
8. **Align with existing conventions**: reuse `TaskGraph`, use
   `Rule(StrEnum)` with `Finding`, a `.version` sidecar,
   `cargo_metadata.py`, `secrets.GITHUB_TOKEN` in block YAML, and
   `uv run --only-group build`.

## Per-Lens Results

### Architecture

**Summary**: The structure is sound: pure domain inputs, narrow I/O seams, one
helper and named rules. The main weakness is job identity spread across
hand-maintained lists; the release-path classification is not tied to the
workflow.

**Strengths**: functional core and imperative shell; the copied `gh` client
pattern; executable conventions; side-effect-free pin reading; a staged
rollout; stateless, idempotent per-call guarding; a reviewed
`UNGUARDED_CALLS`.

**Findings**:

- 🟡 major / medium — Phase 5 §3, Decision 14, Phase 1: **Job classification
  is a hand-maintained list nothing ties to the workflow.** A renamed
  release-path job (PP-1016, PP-1030) would fall into the test-or-check class
  and fail on `main`. Check `RELEASE_PATH_JOBS` against the jobs reaching
  `prerelease:prepare`/`release:prepare`, and refuse unknown jobs.
- 🔵 minor / high — Phase 1 §1: **A second mise task-graph model duplicates
  `TaskGraph`** (`tasks/shared/build_measurement/task_graph.py`). Reuse it.
- 🔵 minor / medium — Phase 7 §2, Decision 9: **The key expression is written
  twice per job.** Consider having `cache-pins` emit the whole key input.
- 🔵 minor / medium — Phase 5 §5: **The output-filtering contract is
  underspecified** for streamed and pty calls. Filter live, let `hide`
  suppress the echo, and keep `Result.stdout` unfiltered.
- 🔵 minor / medium — Decision 10: **Module-import granularity
  over-approximates where the guard runs.** Narrow it to modules that call
  `run_cargo`.
- 🔵 suggestion / medium — Phase 5 §3: **Separate the verdict from its
  effects**: a pure `verdict(state, recompiled)` table.
- 🔵 suggestion / low — Phases 2, 7: **Consider a composite action** for the
  cache trio, or record the inline form as deliberate.

### Code Quality

**Summary**: The domain naming is good and testability is mostly good. The
risks are in `run_cargo` (two environment channels, untyped options, the echo,
implicit wiring), an unclassified failure handling, `Exit` raised from domain
code, a large rules module and duplicated facts.

**Strengths**: domain vocabulary in the types; a mapping-based
`from_environment` returning `None`; an injected-runner client; reasons kept
as data; enum-tagged violations; a lazy `DependencyGraph`.

**Findings**:

- 🟡 major / high — Phase 5 §5: **`run_cargo` has two environment channels
  and an untyped `**run_options`.** Use one `environment`, typed keywords, and
  target-directory resolution on `CargoCommand`.
- 🟡 major / medium — Phase 5 §§2, 5: **The guard wiring is implicit and not
  injectable.** Define `GuardedBuild`, a `CacheGuard` constructor and a
  `CacheGuard.for_ci(environ)` factory, and let tests inject a guard.
- 🟡 major / medium — Phase 5 §3: **The guard's own failures are
  unclassified.** Add a `CacheGuardError` hierarchy with outcomes set by ref
  and job class.
- 🔵 minor / medium — Phase 5 §3: **The domain guard raises invoke's
  `Exit`.** Raise a domain error and translate it at the boundary.
- 🔵 minor / medium — Phase 5 §5: **The stdout echo takes over each caller's
  output handling.** Use a line-filtering `out_stream`.
- 🔵 minor / medium — Implementation Approach: **`rust_cache_rules.py` risks
  becoming one very large module.** Split it into task-graph, workflow-model,
  source-scan and rules modules.
- 🔵 minor / medium — Phases 1, 2, 5: **Job lists and cached directories are
  duplicated.** Assert them against the workflow.
- 🔵 minor / medium — Phase 1 §3: **Six near-identical accessors and a lambda
  table.** Use `PinLocation` data with generic readers.
- 🔵 minor / low — Phase 5 §5: **Subcommands are matched by string.** Key
  `UNGUARDED_CALLS` by tuple, and model the message-format style.
- 🔵 suggestion / low — Phase 7 §2: **The key expression is written twice
  per job.**

### Test Coverage

**Summary**: Strongly test-first. The risks are the unit suite running with
the guard active in CI, untested joins (`run_cargo` to guard, pty parsing,
runner variables to prefix, the key carrying the fragment), and thinly varied
detector fixtures.

**Strengths**: exact-rule assertions; workflow-derived pin expectations; red
steps stated; a version-pinned `show-env` fixture; real-key prefix tests; a
stub `gh` on `PATH`; full case coverage with negative assertions.

**Findings**:

- 🟡 major / high — Phase 7: **The unit suite would run with the guard
  active.** Add an autouse fixture that clears the cache variables and
  `GH_TOKEN`.
- 🟡 major / high — Phase 5 §2: **No test of the `run_cargo`-to-guard
  seam.** Cover inspected/idle/unguarded calls and a failed build.
- 🟡 major / medium — Decision 5 / Phase 5 §1: **Merged pty stream parsing
  is untested.** Add a CRLF/ANSI interleaved fixture.
- 🟡 major / medium — Phase 5 §1: **The prefix is not built from runner
  variables.** Store the raw `GITHUB_JOB`/`RUNNER_OS`/`RUNNER_ARCH` and build
  through `from_environment`. Add a pre-merge prefix check on pull request 2's
  first run.
- 🟡 major / high — Phase 2 §1: **No rule checks that the key carries the pin
  fragment.** Extend (a) and add a drop-the-fragment fixture.
- 🔵 minor / high — Phase 2 §2: **Fixtures vary too little.** Parametrise (d)
  over the assignment forms, and add a shared-key (a) fixture, a
  mise-action-late (c) fixture and a passing job-level `env` (b) fixture.
- 🔵 minor / medium — Phase 7 §1: **No transitive-import fixture** for (i),
  and no check that the `measure.py` exclusion can fail.
- 🔵 minor / medium — Phase 5 §1: **One out-of-cache test.** Parametrise over
  `.pup` with `cwd`, `CARGO_TARGET_DIR`, the default, and outside.
- 🔵 suggestion / medium — Phase 5 §1: **Partial deletion failure and lazy
  metadata are untested.**
- 🔵 suggestion / low — Phase 5 §2: **The echo's interaction with `hide` is
  unspecified.**

### Correctness

**Summary**: Most factual claims check out. The manifest hash includes the
workspace version, which every prerelease bumps, so `main` is permanently
cold. The guard design also has gaps in target-directory and argv semantics,
concurrent deletion, the probe procedure and fixture exclusivity.

**Strengths**: inputs lifted before rust-cache; workflow-derived pin tests; a
`show-env`-modelled named exception; a key-equality hand-over; zigbuild pins
on the release path; a live `public-api` target-directory check.

**Findings**:

- 🔴 critical / high — Desired End State / Phase 2 §3: **The manifest hash
  includes the workspace version, which every prerelease bumps.** Use a
  version-normalised digest; take this to the user.
- 🟡 major / medium — Phase 5 §5 / Phase 6: **`target_dir` and `manifest`
  would be rendered into `cargo pup`'s argv.** Separate `builds_into`.
- 🟡 major / medium — Decision 12: **The default target directory for member
  manifests is unspecified.** Resolve it from the workspace root.
- 🟡 major / medium — Phase 5 §§3-4: **Concurrent guarded calls race to
  delete.** Treat not-found as deleted.
- 🟡 major / high — Phase 8 §§3-5: **The probe re-run reasoning is wrong.**
  Require an exact hit on a non-probe entry.
- 🟡 major / medium — Phase 8 §§2-5: **The probe's case (d) failure can abort
  `test:unit:cli`.**
- 🔵 minor / high — Phase 7 §1: **Fixture (a) would report two rules once (g)
  exists.**
- 🔵 minor / medium — Phase 5 §5: **Failing guarded calls may lose output and
  skip the guard.** Run with `warn=True` internally.
- 🔵 minor / low — Phase 5 §3: **Unparseable lines pass open.** Fail closed
  on zero `compiler-artifact` messages.
- 🔵 minor / medium — Phase 1 §1, Decisions 10-11: **The task-to-module
  mapping and import reachability are underspecified.** Resolve the module
  through `tasks.ns` and use static submodule import edges.
- 🔵 suggestion / low — Decision 9: **An empty cache-hit value is not
  covered.**

### Security

**Summary**: The attack surface is small. The trade-off is credential
placement: `GH_TOKEN` with `actions: write` reaches untrusted build scripts,
and through Decision 10's module granularity it reaches the sign steps beside
the signing secret. Fork pull requests are not widened.

**Strengths**: ref- and prefix-scoped deletion; no API calls on pull
requests; explicit least-privilege permissions; the signing secret kept off
compile steps; remote changes gated on confirmation.

**Findings**:

- 🟡 major / high — Decision 10, Phase 7: **The write token enters the
  signing steps for no benefit.** Use task-level reachability, and add a rule
  forbidding `ACCELERATOR_RELEASE_SECRET_KEY` and `GH_TOKEN` in the same step.
- 🟡 major / high — Phase 7 §2, Decision 14: **An `actions: write` token in
  the environment of untrusted build scripts.** Act on the guard's verdict in
  a separate step, or set the token only on `main` and strip it from cargo's
  environment.
- 🔵 minor / medium — Decision 14: **The threat model for pull-request runs
  is unrecorded.**
- 🔵 suggestion / medium — Phases 2, 7: **Expression interpolation into
  `run:` scripts.** Pass values through `env:` and validate the versions.
- 🔵 suggestion / medium — Phase 4 §4: **The purge token scope is
  unspecified.** Use a fine-grained, short-lived token with Actions
  read/write.

### Safety

**Summary**: Deletion is carefully bounded. The gaps are failure handling on
`main` and the release path, the 30-entry purge confirmation cap, prefix
validation, and the lack of an off switch. Everything is rebuildable.

**Strengths**: deletion by recorded ID; a hyphen-terminated, real-key-verified
prefix; pull requests never call `gh`; release-path warnings; idle locally; no
merge while the cache is read-only.

**Findings**:

- 🟡 major / high — Phase 5 §§3, 5: **Guard faults are not specified to fail
  open on the release path.**
- 🟡 major / medium — Phase 5 §3: **The read-only listing on every `main`
  call can turn clean runs red.** Make it best-effort and once per job.
- 🔵 minor / high — Phase 4 §4: **The purge confirmation is capped at 30
  entries.**
- 🔵 minor / medium — Phase 5 §3: **No prefix validation before deletion.**
- 🔵 minor / medium — Phase 5 §3: **Release-path jobs pull a newer HEAD
  before building**, which risks a false-positive deletion.
- 🔵 minor / medium — Phases 7-8: **No documented off switch.**
- 🔵 minor / low — Phase 5 §4: **Concurrent `main` runs and 404 deletes.**
- 🔵 suggestion / medium — Phase 8 §§6-7: **Re-verify the head before
  merging.**

### Standards

**Summary**: Mostly conventional. Small divergences: `uv run` instead of the
mise venv, the `GH_TOKEN` spelling and flow-style YAML, an inline version
header, a duplicated task-graph model, the rule vocabulary, a bypassed
`cargo_metadata.py`, `Enum` instead of `StrEnum`, and the `tasks/CLAUDE.md`
pointer.

**Strengths**: domain names; file placement; the copied `GhRunner` shape;
`ACCELERATOR_` variables; imperative step names; a documented convention.

**Findings**: all minor or suggestion, as listed under Findings above.

### Performance

**Summary**: The guard is cheap on the hot path. The critical issue is the
version churn in the manifest hash. Minor: `uv run` syncing the dev group,
per-call listings, and a non-streaming echo.

**Strengths**: lazy metadata; small JSON; no `gh` on pull requests; per-job
fragments; justified unguarded calls.

**Findings**:

- 🔴 critical / high — **Every prerelease version bump changes the manifest
  hash** (merged with the correctness finding).
- 🔵 minor / medium — Decision 1: **`uv run --frozen` may sync the dev
  group.**
- 🔵 minor / high — Phase 5 §3: **One `gh cache list` per guarded call.**
- 🔵 minor / medium — Phase 5 §5: **The echo must stream.**
- 🔵 suggestion / medium — Phase 5 §3: **One reverse traversal for the
  path-dependency rule**; cache the graph per process.
- 🔵 suggestion / low — Phase 4: **Record entry sizes and durations.**

### Decisions

These findings were returned for decision after pass 1 and settled as
follows; the plan and work item were updated to match.

1. **Manifest hash churn** (critical; user decision): the key hashes only the
   `[profile.*]`, `[patch]` and `[workspace.dependencies]` sections of
   `cli/Cargo.toml`. `cache_pins` computes that manifest hash and emits the
   whole `key` input, so the workflow writes no key expression of its own.
2. **Token on the sign steps** (major; user decision): rule (i) covers only
   steps whose tasks reach `run_cargo` along the call path, and a new case
   (j) forbids a step carrying both `ACCELERATOR_RELEASE_SECRET_KEY` and
   `GH_TOKEN`.
3. **Token exposed to build scripts** (major; user decision): `GH_TOKEN` is
   set only on `refs/heads/main` runs, `run_cargo` strips `GH_TOKEN` and
   `GITHUB_TOKEN` from cargo's environment, and Decision 14 records the
   threat model.
4. **False-positive deletes on the release path** (minor; coordinator
   decision): the deletion stays, since the next `main` run will not use
   that key, and the release-path warning explains that `prepare` builds a
   newer HEAD than the checkout.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-17T15:09:18+00:00

**Verdict:** REVISE

Lenses re-run: architecture, code-quality, test-coverage, correctness,
security, safety, standards and performance (every lens that had a pass-1
finding).

### Previously Identified Issues

- 🔴 **Performance / Correctness**: Every prerelease version bump changes the
  manifest hash, so the cache never warms — Resolved
- 🟡 **Security / Architecture**: Module granularity puts a write-scoped job
  token into the signing steps — Resolved
- 🟡 **Security**: An `actions: write` token sits in the environment of
  untrusted build scripts — Partially resolved (`GH_TOKEN` is now main-only
  and stripped from cargo's environment, but the checkout's persisted
  credential and `cargo install` still expose it; see new issues)
- 🟡 **Code Quality / Safety**: The guard has no failure policy for its own
  faults — Partially resolved (outcomes defined; fault types unnamed and
  the idle/incomplete states shared one `None`; see new issues)
- 🟡 **Code Quality / Test Coverage**: The guard's wiring inside `run_cargo`
  is implicit and untested — Resolved
- 🟡 **Code Quality**: `run_cargo` has two environment channels and an untyped
  `**run_options` passthrough — Resolved
- 🟡 **Test Coverage**: The unit test suite would run with the guard active in
  CI — Resolved
- 🟡 **Test Coverage / Correctness**: The merged pty stream parsing is untested,
  and unparseable lines fail open — Resolved
- 🟡 **Test Coverage**: The prefix is not built from runner variables —
  Resolved
- 🟡 **Test Coverage**: No rule checks that the key carries the pin fragment —
  Resolved
- 🟡 **Architecture**: Job classification is a hand-maintained list — Resolved
- 🟡 **Correctness**: `target_dir` and `manifest` rendered into `cargo pup`'s
  argv — Resolved
- 🟡 **Correctness**: The default target directory for member manifests is
  unspecified — Resolved
- 🟡 **Correctness / Safety**: Concurrent guarded calls race to delete —
  Resolved
- 🟡 **Correctness**: The probe re-run reasoning is wrong — Resolved
- 🟡 **Correctness**: The probe's case (d) failure can abort `test:unit:cli` —
  Resolved
- 🔵 **Security**: The threat model for pull-request runs is unrecorded —
  Partially resolved (recorded, but its claim that nothing on a pull
  request holds the token was wrong)
- 🔵 **Code Quality / Architecture**: Job lists and cached directories are
  duplicated — Partially resolved (`RUST_CACHE_JOBS` was needed by
  production code but defined in test support)
- 🔵 **Architecture / Standards**: A new mise task-graph model duplicates
  `TaskGraph` — Partially resolved (reused, but from an input its parser
  does not accept)
- All other pass-1 minor findings and suggestions (33 in all, across every
  lens) — Resolved

In all, 47 of 52 pass-1 findings are resolved and 5 partially resolved.

### New Issues Introduced

Major:

- 🟡 **Security**: `actions: write` reaches the checkout's persisted
  credential — the eight test and check jobs keep the default
  `persist-credentials: true`, so any build script can read the widened
  token from git configuration, pull requests included. Not fixed:
  returned for decision; Decision 14's threat model now states it.
- 🟡 **Code Quality**: Idle and incomplete cache states share one `None`
  return, so the incomplete-state warning has no home — fixed
  (`IncompleteCacheState` raised; `None` means idle).
- 🟡 **Correctness**: `cargo install` in a guarded step's closure runs
  third-party build scripts with the token after a pin bump — fixed (a
  shared `cargo_environment` used by `run_cargo` and `tasks/deps.py`).

Minor:

- 🔵 **Security**: The threat model overstated what stripping protects
  (`/proc/<ppid>/environ`) — fixed in Decision 14.
- 🔵 **Architecture / Code Quality**: The production guard depended on
  `RUST_CACHE_JOBS` defined only in test support — fixed (defined in
  `cache_pins`).
- 🔵 **Architecture**: `cargo.py` and `cargo_cache_guard.py` depended on each
  other — fixed (`tasks/shared/cargo_command.py`).
- 🔵 **Architecture**: Target-directory resolution had no single owner —
  fixed (`CargoCommand.target_directory`).
- 🔵 **Code Quality**: A command-line target directory had to be stated
  twice — fixed (read from `arguments`; both together rejected).
- 🔵 **Code Quality**: Guard faults had no named types — fixed
  (`CacheGuardFault` hierarchy; only it is caught).
- 🔵 **Code Quality / Test Coverage**: The `$RUNNER_TEMP` marker was a hidden
  dependency and not isolated per test — fixed (`CountMemoisedEntries`;
  the autouse fixture points `RUNNER_TEMP` and `GITHUB_STEP_SUMMARY` into
  `tmp_path`).
- 🔵 **Code Quality**: `MessageFormat.FORWARDED` was two argv elements in one
  string — fixed (`=` form, exact argv test).
- 🔵 **Safety**: The outcome of a failed prefix validation was unspecified —
  fixed (`InvalidCachePrefix` fault).
- 🔵 **Test Coverage / Correctness**: The release-path prefix test used an
  empty key input, which is now an incomplete state — fixed (post-merge
  `prerelease` key; `release` through `JobCachePrefix`).
- 🔵 **Test Coverage**: Case (g)'s ordering had no fixture — fixed.
- 🔵 **Correctness**: shared-key mode could not reach the guard — fixed
  (`ACCELERATOR_RUST_CACHE_SHARED_KEY` hand-over, checked by (g) and
  prefix validation).
- 🔵 **Standards**: `TaskGraph` built from an input its parser does not
  accept — fixed (`mise tasks --json`).
- 🔵 **Standards**: New workflow lines exceed 80 columns — fixed (folded
  scalars; rules compare parsed values).

Suggestions (all fixed): a missed call-graph edge now warns as
`MissingJobToken` and the README names the followed routes; the probe
residue check covers `main.yml`; tests that comments and layout leave the
manifest hash unchanged and that the dependency graph loads once; rule
values describe violations; manual `cache_pins` commands use Decision 1's
form; call-graph analysis moved to `task_call_graph.py`; Phase 4 step 10
checks a `full match: true` across a version bump; Performance
Considerations records the one-off cold start after a manifest-section
edit.

Counts for this pass: 0 critical, 3 major, 14 minor, 9 suggestions.

**Coordinator decision (after pass 2):** the checkout-credential finding
takes option (a). The eight test and check jobs check out with
`persist-credentials: false`, a workflow rule beside case (h)
(`CHECKOUT_PERSISTS_WRITE_TOKEN`) with its own fixture enforces it for every
job granted `actions: write`, the implementer confirms no step in those
jobs needs authenticated git, and Decision 14's threat model now says the
checkout no longer stores the token.

### Assessment

The pass-1 critical and almost every major are resolved, and the plan's
structure is sound. Three new majors reach the REVISE threshold. Two are
now fixed in the plan; one, setting `persist-credentials: false` on the
eight test and check checkouts, changes workflow behaviour and is
returned for decision. Once it is settled, the plan should be ready for
implementation.

## Re-Review (Pass 3) — 2026-12-17T15:16:23+00:00

**Verdict:** COMMENT

Lenses re-run: architecture, code-quality, test-coverage, correctness,
security, safety, standards and performance (every lens with a pass-2
finding).

### Previously Identified Issues

- 🟡 **Security**: `actions: write` reaches the checkout's persisted
  credential — Resolved (`persist-credentials: false` on the eight test and
  check checkouts, enforced by `CHECKOUT_PERSISTS_WRITE_TOKEN`; safety and
  correctness confirmed no step in those jobs needs authenticated git)
- 🟡 **Code Quality**: Idle and incomplete cache states share one `None` —
  Resolved
- 🟡 **Correctness**: `cargo install` runs third-party build scripts with the
  token — Resolved
- All 14 pass-2 minor findings and 9 suggestions — Resolved

In all, 26 of 26 pass-2 findings are resolved. Safety and performance report
nothing further.

### New Issues Introduced

Major:

- 🟡 **Security**: The job token mise-action exports bypasses the token
  controls. Verified against the pinned `jdx/mise-action@e6a8b397…`: its
  `github_token` input defaults to `${{ github.token }}` and `setEnvVars`
  exports it as `MISE_GITHUB_TOKEN` through `core.exportVariable`, so every
  later step in every job, on every ref, the sign steps included, holds the
  token. Once all ten jobs grant `actions: write`, the main-only spelling,
  `cargo_environment`'s stripping and case (j) leave that copy untouched.
  Resolved by user decision after pass 3: every mise-action step gets the
  main-only `github_token`, so pull-request runs export no
  `MISE_GITHUB_TOKEN`; `cargo_environment` also strips `MISE_GITHUB_TOKEN`;
  each sign step sets `MISE_GITHUB_TOKEN: ""` in its `env:`, once the
  implementer has confirmed on CI that a step's `env:` overrides a
  `$GITHUB_ENV` export (otherwise they stop and report); case (j) fails a
  signing step that `MISE_GITHUB_TOKEN` can reach, with a fixture; a rule
  beside case (i), `MISE_TOKEN_NOT_MAIN_ONLY` (coordinator decision), fails
  any `jdx/mise-action` step whose `github_token` is not the main-only
  expression, with its own fixtures; and
  Decision 14's threat model names `MISE_GITHUB_TOKEN` and states what
  `actions: write` allows (deleting caches, artifacts and logs, cancelling
  and re-running workflows).

Minor (all fixed):

- 🔵 **Architecture**: Per-call guard construction conflicted with
  per-process state — `run_cargo` builds its default guard once per process
  (`default_guard()`), `resolved_dependencies()` is memoised at module level,
  and a test drives two calls through the real wiring.
- 🔵 **Code Quality**: A memoised count sat behind a protocol returning
  entry lists — `CacheEntries` gains `count_on_main`, the only operation
  `CountMemoisedEntries` memoises.
- 🔵 **Code Quality**: The fault types put the guard, the client and
  `cargo_metadata.py` in an import cycle — the shared types move to
  `tasks/shared/cache_entries.py`, the protocol takes a `str` prefix, and the
  loader's `CalledProcessError` is translated by the guard.
- 🔵 **Standards**: The guard's exception names lacked the `Error` suffix
  that ruff N818 and every `tasks/` exception use — all renamed
  (`StaleCacheEntryError`, `CacheGuardFaultError`, and so on).
- 🔵 **Test Coverage**: `MockContext` cannot observe the streaming echo —
  the line-filtering stream is tested as its own unit.
- 🔵 **Test Coverage**: The production default path had no test — a
  `run_cargo` test without an injected guard, and exact-output `JobReport`
  tests.
- 🔵 **Correctness**: `CHECKOUT_PERSISTS_WRITE_TOKEN` could not fail before
  the workflow change — listed with case (j) in Phase 7's criteria.
- 🔵 **Correctness**: The shared-key fixture for case (a) would also break
  (g) — it now rewrites the hand-over's variable name too.
- 🔵 **Correctness**: Phase 4 step 10's parenthetical was wrong about what
  rust-cache hashes — corrected, and the check names the entry most
  recently saved on `main`.

Suggestions (all fixed): `cargo_environment` takes an explicit base mapping,
so the command model reads no ambient state; the incomplete-state warning is
written once per process.

Counts for this pass: 0 critical, 1 major, 9 minor, 2 suggestions.

### Assessment

The pass-2 findings are all resolved and the plan's structure is sound.
Pass 3's minor findings and suggestions are fixed in the plan, and its one
major, the `MISE_GITHUB_TOKEN` that mise-action exports, is resolved by the
user's decision. The plan is ready for implementation.
