---
type: "plan-review"
id: "2026-11-30-PP-959-stop-rebuilding-unchanged-inputs-review-1"
title: "Plan Review: Stop Rebuilding Unchanged Inputs Implementation Plan"
date: "2026-11-30T17:51:21+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-11-30-PP-959-stop-rebuilding-unchanged-inputs"
reviewer: "Toby Clemson"
verdict: "APPROVE"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "performance", "compatibility", "standards"]
review_number: 1
review_pass: 4
tags: ["build-system", "performance", "frontend", "rust", "mise", "vite", "launcher", "vergen"]
last_updated: "2026-12-01T13:46:59+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Stop Rebuilding Unchanged Inputs Implementation Plan

**Verdict:** REVISE

The plan's core design is sound. Each freshness output is one marker file
that only the real producer writes, so neither the lint stub nor a deleted
`node_modules` can look fresh. The vergen decision moves into a testable
module, and its claims about vergen, rust-embed and Cargo `PROFILE` hold up
against the pinned sources. The plan needs revision for three reasons.
First, it rests on the wrong premise that `mise run` builds only dev-profile
launchers: `test:integration:release-guard` builds release ones. Second,
several verification steps cannot fail. Third, the release-profile
guarantee loses all CI coverage.

### Cross-Cutting Themes

- **`mise run` still builds release-profile launchers** (flagged by:
  correctness, compatibility, performance) — `default` → `test` →
  `test:integration` → `test:integration:release-guard` runs
  `cargo build --release` on the launcher twice, plus `cargo check
  --release`, into `cli/target/release-guard`. `PROFILE` is `release`
  there, so after B6 those builds still watch the parent `.git/HEAD` and
  stamp a timestamp. The B6 manual criterion fails as written. The premise
  for deleting the README "make no commit" bullet is false.
- **Build script and tests use different signals for "release"** (flagged
  by: architecture, code-quality, test-coverage, correctness,
  compatibility) — `build.rs` decides by `PROFILE`, but `version.rs` gates
  on `cfg(debug_assertions)`. The repo already builds release with
  `CARGO_PROFILE_RELEASE_DEBUG_ASSERTIONS=true`
  (`test_release_guard.py:64`). All five lenses suggest the same fix:
  `build.rs` emits a `release_metadata` cfg (with `rustc-check-cfg`) and
  the tests gate on it.
- **The release-profile guarantee is no longer checked in CI** (flagged
  by: test-coverage, architecture, compatibility, standards) — the
  `release_build` module compiles only under `cargo test --release`, which
  no lane runs. The plan runs it once by hand, with plain `cargo test`,
  which CLAUDE.md does not support. Dev builds print `unknown` for both
  fields, so the field-swap guard is also lost. `test_release_guard.py`
  already builds a real release launcher in CI, so the check belongs there.
- **Structural tests copy config rather than state the invariant**
  (flagged by: code-quality, test-coverage) — the exact-equality `sources`
  tests do not protect the one subtle rule: a source pattern must never
  match a file the task writes (`tsconfig.e2e.tsbuildinfo`, `dist/`,
  `node_modules/`). The `vite.config.ts` regex can pass falsely
  (commented-out line) and fail falsely (nested object before
  `manifest`).
- **Ordering between the stub, clippy/pup lanes and the real frontend
  build** (flagged by: performance, correctness) — the stub-gated lanes
  run alongside `build:frontend`. Their `build.rs` runs before Vite
  rewrites `dist/`, so the next run recompiles the visualiser again. That
  breaks the B3 dirty-reason check. Freshness also makes the existing
  stub/Vite race sticky: a placeholder `index.html` beside a real manifest
  now counts as fresh for ever. `wait_for = ["build:frontend"]` fixes both.
- **The source-pattern guard accepts directories** (flagged by:
  code-quality, test-coverage, compatibility) — `glob.glob` returns the
  base directory for `src/**`. So the guard passes for an empty
  directory. The new `src/**` and `public/**` patterns also differ from
  the existing `**/*` style.

### Tradeoff Analysis

- **Testability vs dependency graph**: returning vergen's `Emitter` makes
  the real `cargo:` lines testable (code-quality, test-coverage
  strength). It also moves vergen and its dependencies into the target
  test graph, and turns on `time`'s `local-offset` feature workspace-wide
  in test builds (architecture, performance). Recommendation: keep the
  `Emitter` seam, and record the cost in Performance Considerations.
  Split to a std-only core only if a cold record shows the cost is real.
- **Behavioural vs structural mise tests**: a temp-project integration
  test of mise freshness (test-coverage) guards against a mise pin bump.
  It costs a mise subprocess per scenario, and the research has already
  tested the semantics. Recommendation: at least replace the exact-list
  tests with invariant tests. Add the integration test if the pin bumps
  often.

### Findings

#### Critical

None.

#### Major

- 🟡 **Correctness + Compatibility + Performance**: `mise run` still builds
  release-profile launchers (release-guard), so the B6 criterion fails and
  the README premise is false
  **Location**: Phase 4: Manual Verification and §5 Documentation
  The release-guard lane builds `accelerator` with `--release`, so the
  `.git/HEAD` watch and timestamp survive in `default`. Scope the check to
  dev units, or set `VERGEN_IDEMPOTENT=1` in the release-guard env, and
  keep or reword the README bullet.
- 🟡 **Correctness**: Phase 5 jq query selects on a `.task` field that
  does not exist, so it passes vacuously
  **Location**: Phase 5: Success Criteria
  `summary.tasks` is an object keyed by task name (confirmed against
  `build_2026-11-01T143523Z_engywook_warm-no-op_devtools.json`). Use
  `.summary.tasks["build:frontend"].presence` with `jq -e` and an
  expected value.
- 🟡 **Test Coverage** (also architecture, compatibility, standards):
  release-profile launcher behaviour is never tested in CI, and the
  field-swap guard is lost
  **Location**: Phase 4 §3 and Success Criteria
  Add a `version` check to `test_release_guard.py`, which already builds
  a real release launcher: a 40-hex commit equal to `git rev-parse HEAD`
  and an RFC 3339 `built:`.
- 🟡 **Test Coverage**: embed-exclusion test has no positive control
  **Location**: Phase 3 §3/§4
  An over-broad `#[exclude]` would empty the embed and still pass. Assert
  `index.html` and an `assets/` entry are embedded, or assert that
  `/.vite/manifest.json` is served as `index.html`.
- 🟡 **Performance** (also correctness): stub-gated clippy/pup lanes race
  the real frontend build, so the next run still recompiles the visualiser
  **Location**: Phase 3 Manual Verification; Phase 5
  Add `wait_for = ["build:frontend"]` to `lint:server:check`,
  `lint:cli:check`, `pup:check` (and fix twins), or at least to
  `build:frontend:stub`.
- 🟡 **Code Quality** (also test-coverage): exact-equality `sources`
  tests copy `mise.toml` and do not protect the narrow-glob invariant
  **Location**: Phase 2 §1, Phase 3 §1
  Replace with coverage tests (representative inputs are matched) and a
  self-invalidation test (no source matches an output, a `*.tsbuildinfo`,
  `dist/` or `node_modules/`).
- 🟡 **Test Coverage**: no automated regression test of the skip/rerun
  behaviour, which depends on mise-version-specific rules
  **Location**: Implementation Approach / Testing Strategy
  Consider a `tests/integration/tasks` test in `tmp_path` that reads the
  real `sources`/`outputs` and checks skip, rerun, stub-only and
  failed-run cases.

#### Minor

- 🔵 **Architecture + Code Quality + Test Coverage + Correctness +
  Compatibility**: `build.rs` decides by `PROFILE`, tests gate on
  `cfg(debug_assertions)`
  **Location**: Phase 4 §3
  These already diverge under `CARGO_PROFILE_RELEASE_DEBUG_ASSERTIONS=true`.
  Emit and gate on a `release_metadata` cfg.
- 🔵 **Correctness**: `use rust_embed::Embed as _;` is unused, so clippy
  `-D warnings` fails
  **Location**: Phase 3 §3
  The derive generates an inherent `get`. Drop the import.
- 🔵 **Correctness**: freshness makes the stub/Vite race sticky
  **Location**: Phase 3 §5 / Desired End State
  A stub `index.html` beside a real manifest is skipped for ever. Order the
  stub after `build:frontend`, or make draft-4h880w a prerequisite.
- 🔵 **Correctness**: entry-point test's identity check loses its power
  once dev launchers print `unknown`
  **Location**: Phase 4 Overview
  `test_accelerator_entrypoint.py:1354-1372` and its comment need
  updating.
- 🔵 **Correctness**: the Vite manifest is not strictly written last
  **Location**: Key Discoveries
  Soften the claim. Optionally delete the manifest when
  `invoke build.frontend` fails.
- 🔵 **Code Quality + Test Coverage + Compatibility**: the source guard
  counts directories; new patterns use `**` instead of the existing
  `**/*`
  **Location**: Phase 1 §1; Phase 3 §5
  Filter results with `is_file()` and use `src/**/*` and `public/**/*`.
- 🔵 **Code Quality + Test Coverage**: regex over `vite.config.ts` is
  brittle
  **Location**: Phase 3 §1
  Drop it and rely on the Rust test's on-disk precondition, or match
  balanced braces and strip comments.
- 🔵 **Test Coverage**: release-emission assertions check only that keys
  are present
  **Location**: Phase 4 §1
  Assert a 40-hex SHA and an RFC 3339 timestamp.
- 🔵 **Test Coverage**: the isolate-with-cold test does not seed `dist/`
  **Location**: Phase 3 §6
  Derive seeded paths from `BuildCacheState.COLD.deletions`.
- 🔵 **Compatibility**: release-path decision tests need a git repository
  **Location**: Phase 4 §1
  They fail in a tarball, a non-colocated jj workspace, or with
  `VERGEN_IDEMPOTENT` set. Point them at a temp `git init` repo, or
  document the requirement.
- 🔵 **Performance**: `types:frontend:check` duplicates `tsc -b` when the
  frontend rebuilds
  **Location**: Performance Considerations
  Add `wait_for = ["build:frontend"]`, or narrow the "starts warm" claim.
- 🔵 **Performance**: Phase 5 proves the skips, not that visualiser
  recompiles are gone
  **Location**: Phase 5: Success Criteria
  Assert no `accelerator-visualiser` unit in the per-task cargo counts.
- 🔵 **Architecture**: phases share test-file definitions, so they cannot
  merge independently
  **Location**: Implementation Approach
  Move `REPO_ROOT`, `MISE`, `FRONTEND`, `_task` into Phase 1, or state
  the real order.
- 🔵 **Architecture**: manifest exclusion covers only embed mode; Vite
  layout knowledge moves into the server
  **Location**: Phase 3 §4
  State that dev-frontend mode still serves the manifest. Note `.vite`
  beside the `FRONTEND_DIST_REL` sync doc.
- 🔵 **Architecture** (also performance): vergen dev-dependency brings
  build-script dependencies into the test graph
  **Location**: Phase 4 §1
  Record the tradeoff and the `time` `local-offset` feature unification.
- 🔵 **Code Quality + Standards**: `test:unit:visualiser` docstring's
  module list goes stale
  **Location**: Phase 3 §3
  Add `frontend_embed_tests` to the embed-dist bullet.
- 🔵 **Standards**: release check uses plain `cargo test`
  **Location**: Phase 4 Success Criteria
  Superseded if the release-guard check is adopted. Otherwise use
  `cargo nextest run --cargo-profile release`.
- 🔵 **Standards**: new embed test hand-copies the dist-path literal
  **Location**: Phase 3 §3
  Use `super::default_dist_path().join(".vite/manifest.json")`.
- 🔵 **Standards**: two lines in the `metadata.rs` snippet are 81 columns
  **Location**: Phase 4 §2
  Show them in rustfmt's wrapped form.

#### Suggestions

- 🔵 **Code Quality**: cold-deletion list is copied by hand in three
  places
  **Location**: Phase 3 §6
  Make the help test iterate over `COLD_DELETIONS`.
- 🔵 **Code Quality + Standards + Architecture**: naming —
  `build_metadata` collides with the runtime `BuildMetadata` port;
  `sets` and `MANIFEST_ON` are vague
  **Location**: Phase 4 §1-2; Phase 3 §1
  Consider `metadata_stamp_for(profile)`, `embeds_env`,
  `VITE_MANIFEST_ENABLED`.
- 🔵 **Standards**: module-level `MISE` parse differs from the sibling
  tests' `mise` fixture
  **Location**: Phase 1-2 §1
- 🔵 **Compatibility**: freshness semantics verified only against mise
  2026.10.8, which is a floor locally
  **Location**: Key Discoveries / Migration Notes
- 🔵 **Compatibility**: not verified that mise fingerprints are separate
  per jj workspace
  **Location**: Phase 2-3 Manual Verification
- 🔵 **Correctness**: the release positive control needs a prior release
  build in the same target dir
  **Location**: Phase 4 Manual Verification

#### Refuted on verification

- **Correctness + Compatibility**: "`docs-site/public/**/*` also matches
  nothing". `docs-site/public/` holds four tracked symlinks into
  `assets/`, so the Phase 1 guard has only the one red case the plan
  names.

### Strengths

- ✅ Each freshness output is one marker file that only the real producer
  writes: npm's `node_modules/.package-lock.json` and Vite's
  `dist/.vite/manifest.json`. The stub cannot satisfy it, and tsc/Vite
  cache churn inside `node_modules` cannot invalidate it.
- ✅ `tsconfig*.json` is kept narrow on purpose, so `tsc -b`'s
  `tsconfig.e2e.tsbuildinfo` cannot make `build:frontend` invalidate
  itself.
- ✅ Release flows call `build.frontend` directly and bypass mise, so a
  missed source can cost only a stale local build, never a stale shipped
  bundle.
- ✅ Choosing by Cargo `PROFILE` needs no release-task change; `cargo
  zigbuild --release` and every other release path report `release`.
- ✅ vergen, rust-embed and Cargo claims verified against pinned sources:
  the `.git/HEAD` watch is added only when a git instruction is on; dev
  launchers print `unknown`; `#[exclude = ".vite/*"]` matches under
  globset defaults and is applied in debug builds too.
- ✅ The lockfile impact is understood: `globset` is already resolved,
  licence-audited and in the notices; the launcher dev-dependency changes
  nothing in `cli/Cargo.lock`.
- ✅ Phase 1's guard covers every task's `sources`, not just the ones this
  plan touches.
- ✅ The manifest and its embed exclusion, and the cold-state `dist/`
  deletion, land in the same phase, so no merged state is inconsistent.
- ✅ Verification uses Cargo fingerprint dirty reasons with positive
  controls, not the absence of a `Compiling` line.
- ✅ The plan follows the comment policy: the one *why* comment moves with
  its code, and comments made redundant by new names are deleted.
- ✅ Every `--filter` expression selects real tests in its runner's
  syntax.
- ✅ I checked every other default-graph task that touches the frontend.
  None of them rewrites a declared source, a declared output or `dist/`.
  The checked tasks are the Biome fixers, Vitest, licences, notices,
  types and Playwright.

### Recommended Changes

1. **Account for the release-guard lane** (addresses: `mise run` still
   builds release-profile launchers)
   Decide whether to set `VERGEN_IDEMPOTENT=1` in the release-guard build
   env, or to scope the B6 fingerprint check to `target/debug`. Keep or
   reword the README "make no commit" bullet. Name the remaining release
   rebuild in Performance Considerations. Correct the work item's "dev
   profile only" claim.
2. **Move the release `version` check into `test_release_guard.py`**
   (addresses: release behaviour never tested in CI; plain `cargo test`;
   presence-only assertions)
   Assert a 40-hex SHA equal to HEAD and an RFC 3339 `built:` that
   differs from the commit. Drop the hand-run `cargo test --release`
   step.
3. **Gate the `version.rs` modules on a cfg that `build.rs` emits**
   (addresses: `PROFILE` vs `debug_assertions`)
   Emit `cargo::rustc-check-cfg=cfg(release_metadata)` always, and
   `cargo:rustc-cfg=release_metadata` for `BuildProfile::Release`.
4. **Fix the Phase 5 jq query** (addresses: vacuous jq check)
   Use `jq -e '.summary.tasks | {"build:frontend", "deps:install:node"}
   | map_values(.presence) | all(. == {"standing":"absent",
   "absence":"skipped"})'` or equivalent.
5. **Order the stub and stub-gated lanes after a real build** (addresses:
   clippy/pup race; sticky stub race; `types:frontend:check` duplicate)
   Add `wait_for = ["build:frontend"]` where both run. Otherwise, require
   two clean runs before the B3 check and before `measure:build`.
6. **Strengthen the embed test** (addresses: no positive control; unused
   import; dist-path literal)
   Drop `use rust_embed::Embed as _;`, build the path from
   `default_dist_path()`, and assert `index.html` is embedded.
7. **Replace exact-list and regex tests with invariant tests**
   (addresses: exact-equality tests; brittle regex; guard accepts
   directories)
   Test coverage of representative inputs, and that no source matches a
   file the task writes. Filter the guard to files. Use `**/*` patterns.
8. **Tidy smaller items**: the entry-point test comment, the
   isolate-with-cold seed, the docstring, 80-column snippets, the phase
   ordering statement, the git-repo dependency of the decision tests,
   and the positive control's prior build.

## Per-Lens Results

### Architecture

**Summary**: Structurally sound: single-marker outputs, release flows
bypass mise, and the profile decision is a testable module via the
existing `#[path]` pattern. Weaknesses: where the release guarantee is
enforced, two signals for release vs dev, vergen in the test graph, Vite
layout knowledge in the server, and an overstated phase independence.

**Strengths**:
- Single marker outputs written only by the real producer, on success.
- Release flows bypass mise freshness.
- `PROFILE`-based choice needs no release-task change.
- Only the vergen choice moves; key and pins embedding stay in `build.rs`.
- Phase 1 guard is general.
- Manifest and exclusion land together.

**Findings**:
- 🔵 minor (medium) — Phase 4 §3 — Build script and binary tests use
  different signals for release vs dev. Suggest a `rustc-cfg` from the
  decision module, or record the assumption.
- 🔵 minor (medium) — Phase 4 §3 / Success Criteria — No lane runs the
  release-binary metadata guard. Suggest checking staged launchers or the
  release-guard lane.
- 🔵 minor (medium) — Phase 4 §1 — Returning vergen's `Emitter` puts
  build-script dependencies (and `time`'s `local-offset`) into the test
  graph. Record the tradeoff or split to a std-only core.
- 🔵 minor (high) — Implementation Approach — Phases share test-file
  definitions, so 2 and 3 cannot merge before 1. State the order or move
  shared definitions into Phase 1.
- 🔵 minor (high) — Phase 3 §4 — Exclusion covers only embed mode;
  dev-frontend serves the manifest. Document it beside
  `FRONTEND_DIST_REL`.
- 🔵 suggestion (medium) — Phase 4 §2 — `build_metadata` reuses the
  runtime port's name. Suggest `metadata_stamp_for`.

### Code Quality

**Summary**: Well structured: `BuildProfile` enum and `emit_to` seam make
build-script logic testable, and assertion messages carry the reasoning.
Weaknesses are in the structural tests, which copy config or source text
rather than stating invariants.

**Strengths**:
- Decision module behind `BuildProfile`, tested through `emit_to`.
- Domain naming parsed in one place.
- Close adherence to the comment policy.
- Profile-gated test modules hold their own imports.
- Marker outputs with reasons in test messages.
- General Phase 1 guard.

**Findings**:
- 🟡 major (medium) — Phase 2-3 §1 — Exact-equality `sources` tests copy
  `mise.toml` and do not protect the narrow-glob invariant.
- 🔵 minor (high) — Phase 3 §1 — Regex over TypeScript source is brittle.
- 🔵 minor (medium) — Phase 4 §2-3 — Two signals stand for release.
- 🔵 minor (medium) — Phase 1 §1 / Phase 3 §5 — Guard matcher differs from
  mise and accepts directories; `**` vs existing `**/*` style.
- 🔵 minor (high) — Phase 3 §3 — `test:unit:visualiser` docstring goes
  stale.
- 🔵 suggestion (medium) — Phase 3 §6 — Cold-deletion list copied in three
  places.
- 🔵 suggestion (low) — Phase 4 §1-2 — `build_metadata` and `sets` could
  be clearer.

### Test Coverage

**Summary**: Each phase has a real red step, and every `--filter`
selects real tests. Main gaps: no CI run of release launcher behaviour, no
automated skip/rerun regression test, and an embed-exclusion test without a
positive control.

**Strengths**:
- Concrete red steps; filters verified against lane code.
- On-disk manifest precondition prevents a vacuous pass.
- `emit_to` tests real `cargo:` lines without mocking.
- General Phase 1 guard with a real red step.
- Existing cache-state tests extended, not duplicated.

**Findings**:
- 🟡 major (high) — Phase 4 — Release-profile launcher behaviour never
  tested in CI; field-swap protection lost. Extend
  `test_release_guard.py`.
- 🟡 major (high) — Phase 3 §3/§4 — Embed-exclusion test has no positive
  control.
- 🟡 major (medium) — Testing Strategy — No automated regression test of
  skip/rerun behaviour.
- 🔵 minor (medium) — Phase 4 §3 — `debug_assertions` approximates
  `PROFILE`.
- 🔵 minor (medium) — Phase 4 §1 — Release-emission assertions check
  presence only.
- 🔵 minor (high) — Phase 1 §1 — Guard accepts directories.
- 🔵 minor (medium) — Phase 3 §6 — Isolate-with-cold test does not seed
  `dist/`.
- 🔵 suggestion (medium) — Phase 2-3 — Exact-list tests do not pin the
  self-invalidation rule.
- 🔵 suggestion (medium) — Phase 3 §1 — Regex can falsely pass or fail.

### Correctness

**Summary**: Most core logic holds up: `PROFILE=release` for every release
path, rust-embed's exclusion works and applies in debug, and vergen's HEAD
watch is conditional. But `mise run` still builds a release launcher, and
several verification steps pass vacuously or fail for unrelated reasons.

**Strengths**:
- Outputs written only by the real producer.
- `from_cargo_profile` correct for every release path.
- vergen behaviour verified against pinned sources.
- rust-embed exclusion sound in both modes.
- Decision-module tests hold with build-script env passed through.

**Findings**:
- 🟡 major (high) — Phase 4 — Release-guard builds a release launcher;
  B6 criterion fails and README premise is false.
- 🟡 major (high) — Phase 5 — jq selects on non-existent `.task`; passes
  vacuously. *(Confirmed.)*
- 🟡 major (medium) — Phase 1 — `docs-site/public/**/*` matches nothing.
  *(Refuted on verification: the directory holds four tracked symlinks.)*
- 🔵 minor (medium) — Phase 3 §5 — Freshness makes the stub/Vite race
  sticky.
- 🔵 minor (medium) — Phase 4 §3 — `cfg(debug_assertions)` is not
  equivalent to `PROFILE`.
- 🔵 minor (medium) — Phase 3 §3 — Unused `rust_embed::Embed` import fails
  clippy.
- 🔵 minor (medium) — Phase 4 Overview — Entry-point identity check loses
  discriminating power.
- 🔵 minor (low) — Key Discoveries — Manifest not strictly written last.
- 🔵 suggestion (medium) — Phase 4 Manual Verification — Positive control
  needs a prior release build.

### Performance

**Summary**: Targets the right waste, and the output choices make skips
safe. No other default task rewrites declared sources, outputs or `dist/`.
Two recompile sources remain: the release-guard launcher builds, and the
stub-gated lanes racing a real frontend build.

**Strengths**:
- Manifest output avoids globbing a directory Vite empties.
- `.package-lock.json` output ignores cache churn.
- Narrow `tsconfig*.json` glob.
- Cold runs keep measuring the real frontend build.
- Fingerprint dirty reasons with positive controls.
- Dev launcher timestamp removed in every dev configuration.

**Findings**:
- 🟡 major (high) — Phase 4 §5 / Performance Considerations —
  Release-guard lane still rebuilds the launcher on every main-workspace
  commit. Suggest `VERGEN_IDEMPOTENT=1` in its env.
- 🟡 major (medium) — Phase 3 / Phase 5 — Stub-gated clippy/pup lanes race
  the real build, so the next run still recompiles the visualiser.
- 🔵 minor (medium) — Performance Considerations — `types:frontend:check`
  duplicates `tsc -b` on rebuild runs.
- 🔵 minor (medium) — Phase 5 — Measurement does not prove the visualiser
  recompiles are gone.
- 🔵 suggestion (medium) — Phase 4 §1 — vergen dev-dependency adds a
  compile graph to every test configuration.

### Compatibility

**Summary**: Dependency and consumer changes are compatible: `globset`
already resolved and audited, the dev-dependency changes no lockfile, and
nothing else reads `VERGEN_*`. The main problem is the release-guard lane.

**Strengths**:
- `--locked` lockfile edge understood; licence closure unaffected.
- Exact vergen pins left alone.
- `VERGEN_*` consumers limited to the launcher.
- Release flows keep the SHA and timestamp.
- Manifest and exclusion land together.
- mise pinned in CI and enforced by `test_workflows.py`.

**Findings**:
- 🟡 major (high) — Phase 4 — `mise run` default still builds
  release-profile launchers that watch `.git/HEAD`.
- 🔵 minor (high) — Phase 1 — Guard also fails on `docs-site/public/**/*`.
  *(Refuted on verification.)* Guard matcher differs from mise.
- 🔵 minor (medium) — Phase 4 §3 — Tests gate on `debug_assertions`,
  `build.rs` on `PROFILE`.
- 🔵 minor (medium) — Phase 4 §3 — Shipped launcher `version` output loses
  its automated check.
- 🔵 minor (medium) — Phase 4 §1 — Release-path decision tests need a git
  repository.
- 🔵 suggestion (low) — Key Discoveries — Freshness semantics verified
  only against mise 2026.10.8.
- 🔵 suggestion (low) — Phase 2-3 — Per-workspace mise fingerprints not
  verified.

### Standards

**Summary**: Mostly follows conventions: root-relative mise paths, the
`deps:install:docs` pattern, the structural-test style and the
`#[path]` precedent. Drift: two 81-column lines, plain `cargo test`, and a
hand-copied dist-path literal.

**Strengths**:
- `deps:install:node` copies `deps:install:docs` exactly.
- Root-relative paths, no comments in mise snippets.
- pytest snippets follow `test_frontend_dist.py` style.
- `#[path]` precedent followed.
- Comment policy followed.
- Docs and help text updated with behaviour.
- `rust-embed` feature list fits 80 columns.

**Findings**:
- 🔵 minor (high) — Phase 4 Success Criteria — Plain `cargo test` is not
  supported.
- 🔵 minor (high) — Phase 3 §3 — Embed test hand-copies the dist-path
  literal.
- 🔵 minor (high) — Phase 4 §2 — Two snippet lines exceed 80 columns.
- 🔵 suggestion (medium) — Phase 1-2 §1 — Module-level `MISE` parse vs the
  sibling `mise` fixture.
- 🔵 suggestion (medium) — Phase 4 §1 / Phase 3 §1 — `sets` and
  `MANIFEST_ON` are vague.
- 🔵 suggestion (medium) — Phase 3 §3 — `test:unit:visualiser` docstring
  goes stale.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-01T04:14:18+00:00

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Correctness + Compatibility + Performance**: `mise run` still builds
  release-profile launchers that watch `.git/HEAD` — Resolved
  (`VERGEN_IDEMPOTENT=1` in both release-guard environments)
- 🟡 **Correctness**: Phase 5 jq selects on a non-existent `.task` —
  Resolved
- 🟡 **Test Coverage**: release-profile launcher behaviour never tested in
  CI — Partially resolved (release-time HEAD-commit check in
  `assert_staged_launcher_versions`; fixture-backed emission tests in PR CI;
  a release-profile `version` test deliberately declined)
- 🟡 **Test Coverage**: embed-exclusion test has no positive control —
  Resolved
- 🟡 **Performance**: stub-gated lanes race the real frontend build —
  Resolved (`wait_for` on `build:frontend:stub`)
- 🟡 **Code Quality**: exact-equality `sources` tests — Resolved
  (coverage and self-invalidation tests)
- 🟡 **Test Coverage**: no automated skip/rerun test — Declined by author
  (a test of mise, not of the setup)
- 🔵 `PROFILE` vs `cfg(debug_assertions)` — Resolved (kept deliberately,
  assumption recorded)
- 🔵 Unused `rust_embed::Embed` import — Resolved
- 🔵 Sticky stub/Vite race — Resolved
- 🔵 Entry-point identity comment — Resolved
- 🔵 Manifest not strictly written last — Resolved
- 🔵 Guard accepts directories; `**` style — Resolved
- 🔵 Regex over `vite.config.ts` — Resolved (kept for the acceptance
  criteria; reads the whole `build` block)
- 🔵 Presence-only release assertions — Resolved
- 🔵 Isolate-with-cold seed — Resolved
- 🔵 Decision tests need a git repository — Resolved (PG-s/PG-r fixtures)
- 🔵 `types:frontend:check` duplicate `tsc -b` — Resolved
- 🔵 Phase 5 does not prove recompiles gone — Still present (see new
  finding)
- 🔵 Phase ordering, dev-frontend manifest, vergen test-graph cost, naming,
  docstring, plain `cargo test`, dist-path literal, 80 columns, `mise`
  fixture, cold-list duplication, per-workspace fingerprints, positive
  control — Resolved

### New Issues Introduced

- 🟡 **Compatibility + Test Coverage + Correctness**: `accelerator::version_stamp`
  adopts the shared matrix but is not in `CONSUMERS`
  (`tasks/shared/shared_fixtures/consumers.py`), nor in `MATRIX_CONSUMERS`
  (`test_log.py`) or the five-consumer pin in `test_consumers.py`;
  `test:unit:cli` fails filtered and unfiltered.
- 🟡 **Test Coverage + Correctness + Performance**: the Phase 5 per-run
  `units.compiling` equality check passes on the pre-change records, and
  `lint:cli:check` reports its visualiser re-check under `units.checking`.
- 🔵 **Architecture + Compatibility + Correctness**: `VERGEN_IDEMPOTENT`
  does not replace the SHA; it drops the HEAD watch and the live timestamp
  only, so the plan misdescribes it.
- 🔵 **Code Quality + Standards + Architecture**: `version_stamp`'s
  `repository` parameter names the wrong thing; it must be a directory
  below the repository root.
- 🔵 **Test Coverage + Correctness**: build-script `VERGEN_GIT_SHA` /
  `VERGEN_BUILD_TIMESTAMP` in the test environment override vergen, so the
  release SHA test stays red until `build.rs` is wired.
- 🔵 **Code Quality**: `head_commit` test helper duplicates
  `Hermetic::git` and ignores git's exit status.
- 🔵 **Standards + Code Quality**: `glob.glob` trips ruff PTH207, and
  `_is_source`'s loop variable shadows the `glob` module.
- 🔵 **Standards**: later-phase imports land mid-file (E402/I001); one
  signature is not in ruff-format shape.
- 🔵 **Standards**: the README freshness note has no section and points at
  the plan's manual checks.
- 🔵 **Test Coverage**: the wrong-version staged-launcher test's
  `does not embed` match is also met by the new commit error.
- 🔵 **Test Coverage**: no test asserts `release_prepare`'s commit
  argument.
- 🔵 **Test Coverage**: workspace cold-deletion tests never create `dist/`;
  the filter misses the isolate test.
- 🔵 Suggestions: keyword-only `commit` or a rename of
  `assert_staged_launcher_versions`; a shared setup helper in
  `version_stamp.rs`; the cold-run delay note; the unchecked fact in the
  `debug_assertions` comment; a why-comment for `VERGEN_IDEMPOTENT`; exact
  keep/delete ranges in `version.rs`; a real font path in `BUNDLE_INPUTS`.

### Assessment

Every finding from the first pass is resolved, except where the author
declined one on purpose. The edits introduced two major problems: an
unregistered matrix consumer that would fail `test:unit:cli`, and a Phase 5
check that cannot fail. Both are mechanical to fix. The remaining new
findings are minor accuracy, naming and lint-shape issues. Once the two
major issues are fixed, the plan is ready for implementation.

## Re-Review (Pass 3) — 2026-12-01T04:45:50+00:00

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Compatibility + Test Coverage + Correctness**: unregistered matrix
  consumer — Resolved (`CONSUMERS`, the consumer pin and
  `MATRIX_CONSUMERS` all updated)
- 🟡 **Test Coverage + Correctness + Performance**: Phase 5 compile check
  cannot fail — Partially resolved (the three visualiser-only lanes now use
  an absolute `== 0` check; the `pup:check` check is wrong, see below)
- 🔵 `VERGEN_IDEMPOTENT` misdescribed — Resolved
- 🔵 `repository` parameter name — Resolved (`crate_directory`)
- 🔵 Build-script `VERGEN_*` override in the test environment — Resolved
  (`stamped()` refusal; verified that the refusal clears after §4)
- 🔵 `head_commit` helper duplicating `Hermetic::git` — Resolved
- 🔵 `glob.glob` / shadowed loop variable — Resolved
- 🔵 Mid-file imports and ruff-format shape — Resolved
- 🔵 README note without a section — Resolved (new `### Task freshness`)
- 🔵 Wrong-version test match — Resolved
- 🔵 `release_prepare` commit test — Resolved
- 🔵 Cold-deletion workspace tests — Partially resolved (see below)
- 🔵 Suggestions (keyword-only `commit` and rename, shared setup helper,
  `VERGEN_IDEMPOTENT` reason, `debug_assertions` comment, `version.rs`
  ranges, real font path, cold-run delay note) — Resolved

### New Issues Introduced

- 🟡 **Performance** (also correctness): the `pup:check` "strictly below
  the previous minimum" check fails on a correct implementation. Cargo
  prints one line per package; pup re-checks every workspace member on
  every run, and the workspace has grown from 46 to 48 members.
- 🟡 **Compatibility** (also test coverage): two more tests pin the cold
  deletion list exactly and are not updated:
  `test_session.py:554-567` (the `TrashNotRemovedError` text) and
  `test_reports.py:364-389` (the COLD preflight lines). Phase 3 would
  leave `mise run` red.
- 🔵 **Compatibility + Test Coverage + Correctness**: appending
  `accelerator::version_stamp` to `MATRIX_CONSUMERS` in sorted order
  breaks two `test_log.py` tests that slice `[1:]`.
- 🔵 **Performance + Correctness**: "the previous kept devtools warm
  no-op record" picks an `--isolate` record; the baseline must be a
  full-mode record.
- 🔵 **Performance**: the cold-run delay shows as `queueing_delay_seconds`
  on `build:frontend:stub` and `types:frontend:check`, not on their
  dependants, because measure's task graph ignores `wait_for`.
- 🔵 **Test Coverage + Correctness**: the rewritten help test is green
  before the change, so "all but the isolate test fail" is wrong.
- 🔵 **Test Coverage**: `ObservedBuild` never rebuilds `dist/`, so the
  session twin's "before each run" check proves nothing after run 1.
- 🔵 **Test Coverage**: the decision-module tests are never seen failing
  on their own assertions (compile error, then the override refusal).
- 🔵 **Standards**: `a_development_build_embeds_only_the_target` is
  wrapped where rustfmt keeps it on one line.
- 🔵 **Standards**: the `### Task freshness` text generalises the
  marker-file rule; `docs:build` uses a glob output and
  `deps:install:docs-playwright` uses `auto`.
- 🔵 **Standards**: the `wait_for` test belongs in `test_mise.py`
  beside the existing ordering test.
- 🔵 Suggestions: redundant `.trim().to_owned()` after `Hermetic::git`
  and prose that credits it with rejecting a short SHA; the
  staged-launcher docstring overstates provenance; the
  `_WITHOUT_WATCHING_GIT_HEAD` name; name the `head_commit` test so
  the filter selects it; the exact `test_release.py` reference list; no
  commits during a Phase 5 run unless phase 4 is on the branch.

### Assessment

All pass-2 findings are resolved apart from two partial ones. The two new
major issues are both in verification, not design. A Phase 5 pup check
cannot pass, and two pinned tests would keep Phase 3 red. The design is
settled and verified against sources; what remains is mechanical
test-plumbing accuracy.

## Re-Review (Pass 4, targeted: correctness, test coverage) — 2026-12-01T13:33:22+00:00

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Performance**: `pup:check` unit check fails on a correct
  implementation — Resolved (dropped, with the reason in Phase 5)
- 🟡 **Compatibility**: two more tests pin the cold deletion list —
  Resolved (`test_reports`, three `test_session` tests and
  `test_workspace` listed; a search of `tests/` finds no other)
- 🔵 `MATRIX_CONSUMERS` positional slices — Resolved (drop `CLASSIFY`
  by value)
- 🔵 Full-mode Phase 5 baseline — Resolved (names the 17 Nov record)
- 🔵 Help test red-step labelling — Resolved
- 🔵 `ObservedBuild` never rebuilding `dist/` — Resolved
- 🔵 `wait_for` test placement; head_commit test name; `test_release.py`
  reference list — Resolved
- 🔵 Decision-module tests never seen failing on their own assertions —
  Still present (see below)

### New Issues Introduced

- 🟡 **Test Coverage + Correctness**: the one-off mutation check cannot
  reach the decision-module assertions. `build.rs` includes the same
  module through `#[path]`, so the mutation makes the dev build leak
  `VERGEN_GIT_SHA` again and `stamped()` refuses first. Only
  `development_build::reports_no_commit_or_build_time` fails on its
  assertion.
- 🟡 **Test Coverage**: deleting the README "make no commit" bullet breaks
  `TestMeasureNamespaceDocs.test_taking_a_comparable_record_is_documented`
  (`test_measure.py:1362-1375`), which requires that phrase. Phase 4
  would leave `mise run` red.

### Assessment

Both lenses confirm the pass-3 fixes against the code, including an
exhaustive search for tests that pin the cold deletion list. Two concrete
defects remain, both in Phase 4's verification steps, and both have small
fixes: split the mutation check so that it does not reach `build.rs`
(guard it with `cfg!(test)`), and make the doc test's red step drop
"make no commit" before the README bullet goes.

## Final Verdict — 2026-12-01T13:46:59+00:00

**Verdict:** APPROVE

The two pass-4 defects are fixed in the plan. The mutation check is split
with a `cfg!(test)` guard, so the decision-module development tests fail
on their own assertions without reaching `build.rs`. The
`test_taking_a_comparable_record_is_documented` doc test gets a red step
before the README bullet is deleted. Every finding across the four passes
is resolved or was deliberately declined by the author. The plan is ready
for implementation.
