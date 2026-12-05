---
type: "pr-review"
id: "277-review-1"
title: "[PP-959] Skip frontend installs and builds whose inputs are unchanged, and stamp only release launchers"
date: "2026-12-05T11:47:29+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:277"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "correctness", "test-coverage", "code-quality", "safety", "security", "standards", "documentation"]
review_number: 1
pr_number: 277
tags: []
last_updated: "2026-12-05T11:47:29+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #277 - [PP-959] Skip frontend installs and builds whose inputs are unchanged, and stamp only release launchers

**Verdict:** COMMENT

A well-structured build-system change. Each build-script decision is a small, pure, domain-named module (`BuildProfile`, `FrontendEmbedding`) that `build.rs` and its tests share. The mise freshness rests on one principle: a marker file that only the real producer writes. Release flows bypass mise freshness entirely, and the new commit check fails closed. No lens found a critical issue. The findings gather around two things. First, the `PROFILE == "release"` stand-in for `debug_assertions`, which the PR already names. Second, a set of release-only behaviours whose first automated exercise is now a real prerelease.

### Cross-Cutting Themes

- **The profile name stands in for `debug_assertions`** (flagged by: architecture, code-quality, correctness, safety, standards, documentation). Both build scripts decide on `PROFILE == "release"`, but rust-embed and `version.rs` key on `debug_assertions`. The silent direction is a dev-inheriting profile with debug assertions off, which embeds `dist/` but no longer watches it, so the visualiser serves a stale frontend. The rule is also written twice, under two constructor names (`for_cargo_profile` and `from_cargo_profile`). The lenses agree on the fix: key both decisions on `CARGO_CFG_DEBUG_ASSERTIONS` (check it on the pinned toolchain), or at least add the guard test the PR lists as a follow-up.
- **Release-only paths are first exercised at release time** (flagged by: test-coverage, architecture, safety, documentation). Four release-only behaviours have no automated check before a release:
  - the launcher's release stamp wiring in `build.rs`, now that the real-SHA and RFC 3339 guards are gone from `version.rs`;
  - the visualiser's `dist/` watch;
  - the compile-time `.vite/*` exclusion, since `frontend_embed_tests` runs rust-embed's runtime path;
  - the new commit check against real zigbuild output.

  Each one fails closed or is low-likelihood, but the first signal would be a blocked or degraded prerelease. The release-guard lane already builds release binaries, so it is the cheap place to add the missing checks.
- **A freshness marker can report fresh for a stale `dist/`** (flagged by: safety, correctness, test-coverage). There are two ways. Rollup can write the manifest alongside a write that fails. Or a source can be saved mid-build, before the manifest lands. mise's skip semantics are also verified only by hand, with a manual recheck after each mise bump.
- **The octocrab trust-root guard can skip silently** (flagged by: security, test-coverage, standards). It calls `pytest.skip` rather than the repo's `require("cargo")` (which fails in CI), uses `check=True` unlike its sibling deny tests, and checks only that the feature is present.

### Tradeoff Analysis

- **Build speed vs release-path coverage.** The PR's purpose is to make dev and release builds diverge so the dev loop stops rebuilding. That buys a measured 276.7 s → 221.1 s. The cost is that dev and test lanes no longer exercise the release-only stamping and watching. Recommendation: keep the split, and recover coverage in the lane that already builds release binaries (release-guard) rather than in dev builds.
- **Correctness vs Safety on a failed Vite build.** Correctness notes that Vite empties `outDir` first, so a build that fails before writing leaves no manifest and reruns. Safety notes that Rollup writes bundle files concurrently, so a failure *during* the write can leave the manifest next to missing assets. Both are right for different failure points. A completion stamp written by `build.frontend` after `npm run build` exits 0 closes both cheaply, as npm's own marker already does.
- **Fast syntactic guard vs behavioural check (`_vite_build_block`).** The brace counter catches a missing `manifest: true` without a build, but it is brittle. `frontend_embed_tests` already asserts against a real build that the manifest exists. Recommendation: loosen the guard to a simple regex and let the behavioural check carry the weight.

### Strengths

- ✅ Build-script decisions are moved into pure modules (`build/version_stamp.rs`, `build/frontend_dist.rs`). `build.rs` and the tests share them through `#[path]`, and output goes to an injected `Write` or `Emitter`, so they are tested in-process without Cargo.
- ✅ The names describe consequences, not mechanisms: `FrontendEmbedding::{Embedded, ReadAtRuntime}`, `BuildProfile::{Release, Development}`. Test names read as specifications.
- ✅ Freshness follows one stated principle: the output is a marker only the real producer writes (`node_modules/.package-lock.json`, `dist/.vite/manifest.json`). So the stub and the real build cannot be confused, and a deleted install counts as stale. The README's "Task freshness" section records this, with a recheck recipe.
- ✅ `test_every_task_source_pattern_matches_a_file` is a repo-wide guard that already caught a real dead path (`docs:build`'s fonts).
- ✅ Release flows call `build.frontend` directly through invoke, so release artefacts never depend on mise skipping.
- ✅ `assert_staged_launchers_built_from(version, *, commit)` fails closed: a stale, unstamped, git-less or idempotent cross-compile is refused before signing. It has a separate failure test for each branch.
- ✅ `wait_for` on `build:frontend:stub` and `types:frontend:check` removes the stub race and the duplicate `tsc -b`.
- ✅ `version_stamp.rs` tests run against the hermetic `PG-s` fixture, assert the `.git/HEAD` watch both ways, and refuse to run when `VERGEN_*` overrides would mask the fixture.
- ✅ Measurement tests now derive their expectations from `BuildCacheState.COLD.deletions`, and the removed "make no commit" rule is pinned with a negative assertion.
- ✅ octocrab now trusts only the bundled Mozilla roots, consistent with every reqwest client. dompurify is bumped past the SAFE_FOR_TEMPLATES advisory, and `.vite/*` stays out of the shipped embed.
- ✅ The new comments explain *why* (rustc not rewriting an unchanged `.rmeta`, vergen's git-dir check), and stale ones are removed, in line with the comment policy.

### General Findings

- 🔵 **Documentation**: `RELEASING.md` step 5 (line 51) still says the prepare step asserts only that "each staged launcher embeds the release version". It doesn't mention the new commit check, which is a new failure mode an operator would first look for in the runbook.
- 🔵 **Test Coverage**: mise's freshness *behaviour* (skip when the marker is newer, rerun when it is missing) is checked only by hand, and `PurePosixPath.full_match` stands in for mise's glob semantics. A throwaway `mise.toml` in `tmp_path`, with one source and one marker run twice, would turn the README's manual post-bump check into CI.
- 🔵 **Architecture**: the `dist/` watch, the SHA/build-time stamp and the compile-time `.vite/*` exclusion now exist only in `--release` builds. Consider a release-guard byte scan for the absence of the Vite manifest's content.
- 🔵 **Safety**: the commit check will first run against real `cargo zigbuild --release` output in a live prerelease. Consider one CI-like dry run of the prepare step before merging.
- 🔵 **Correctness**: `deps:install:node` freshness ignores the Node pin (`node = "22.23.4"` in `mise.toml`). Either add the pin as a source, or add "after a Node bump, `mise run --force deps:install:node`" to the README's recheck list.
- 🔵 **Security**: two bundled root crates (`webpki-root-certs` for reqwest, `webpki-roots` for octocrab) now need bumping together. Consider a check that they share a version, and make sure some update mechanism flags new root bundles.

### Additional Findings

- 🔵 `cli/visualiser/server/src/assets.rs:223` — `frontend_embed_tests` exercises rust-embed's runtime filter, not the compile-time embed (test-coverage)
- 🔵 `cli/visualiser/server/build/frontend_dist.rs:1` — "release profile alone" is stated as fact rather than as an assumption (documentation)
- 🔵 `cli/launcher/build/version_stamp.rs:1` — the module doc lacks the reason only release builds are stamped (documentation)
- 🔵 `cli/launcher/build/version_stamp.rs:22` — the stamping decision and its dev-build test key on different signals (correctness)
- 🔵 `tests/unit/tasks/test_task_freshness.py:11` — the `mise` fixture duplicates `test_mise.py`'s; move it to `conftest.py` (code-quality)
- 🔵 `cli/visualiser/server/src/assets.rs:219` — `frontend_embed_tests` is hard to tell apart from `embed_tests` (standards)
- 🔵 `tests/unit/tasks/test_mise.py:471` — the test name "the frontend builds files" parses ambiguously (standards)
- 🔵 `tasks/shared/build_measurement/session.py:180` — `_listed`'s one- and two-item branches are untested (test-coverage)

---
*Review generated by /accelerator:review-pr*

## Inline Comments

### `cli/launcher/build.rs:16-18` — The release half of the launcher's PROFILE wiring has no test before release time
**Severity**: major | **Confidence**: medium | **Lens**: test-coverage

🟡 **Test Coverage**

`version_stamp.rs` is well tested, but the wiring in `build.rs` is not tested for release builds: reading `PROFILE`, mapping it to `BuildProfile` and calling `.emit()`. If `main` is mutated to always pass `BuildProfile::Development`, every test still passes. The new `development_build` test only covers the dev direction. This PR also removes `version.rs`'s `assert_ne!(commit_sha, UNKNOWN)`, the RFC 3339 build-date guard and the field-distinctness guard. In a dev test build, the commit and date equalities now compare `unknown` with `unknown`.

**Impact**: A regression in release stamping (a vergen bump, a renamed env var, a broken `PROFILE` mapping) passes CI. The first signal is `assert_staged_launchers_built_from` failing in `prerelease_prepare`, and that check has never run against real cross-compiles. Nothing catches a missing build timestamp.

**Suggestion**: The release-guard lane already builds a release launcher with `VERGEN_IDEMPOTENT=1`. A test there that runs `<release-guard>/release/accelerator version` and asserts the commit and build lines print vergen's idempotent placeholder (not `unknown`) covers the release branch of `build.rs` end to end at almost no cost.

---

### `cli/visualiser/server/build.rs:11` — `main()` now returns `Result` but still unwraps `CARGO_MANIFEST_DIR`
**Severity**: minor | **Confidence**: high | **Lens**: code-quality

🔵 **Code Quality**

`main` now returns `Result<(), Box<dyn Error>>` and uses `?` for `PROFILE` and the write. But this line still panics through `std::env::var("CARGO_MANIFEST_DIR").unwrap()`, so the same function handles a missing environment variable in two ways.

**Suggestion**: `std::env::var("CARGO_MANIFEST_DIR")?`, matching the launcher's `build.rs`.

---

### `tasks/README.md:700` — Edited paragraph not rewrapped to 80 columns
**Severity**: minor | **Confidence**: high | **Lens**: standards

🔵 **Standards**

When `cli/visualiser/frontend/dist` was added to the cold-state paragraph, it wasn't rewrapped. This line runs to about 115 characters, while CLAUDE.md sets the width at 80 everywhere.

**Suggestion**: Rewrap the paragraph, e.g. end this line at `It takes about 25 minutes at` and carry the rest onto the following lines.

---

### `tests/integration/deny/test_bundled_trust_roots.py:73-82` — Trust-root guard can skip silently in CI and departs from the sibling deny tests' pattern
**Severity**: minor | **Confidence**: high | **Lens**: test-coverage, security, standards

🔵 **Test Coverage**: this test calls `pytest.skip` directly when `cargo` is missing. Elsewhere the repo uses `tests.support.tools.require("cargo")`, which skips locally but *fails* in CI, because there a missing tool is a provisioning bug. If a CI change drops `cargo` from this lane's PATH, the guard against the macOS trust-settings timeout quietly stops running.

🔵 **Standards**: every other `cargo tree` test in `tests/integration/deny/` resolves `_CARGO` at module level, runs with `check=False`, and asserts on `returncode` with `stdout + stderr` as the message. With `check=True`, a failing `cargo tree` (e.g. `-p github` after a crate rename) raises `CalledProcessError`, which doesn't show the captured stderr.

🔵 **Security**: the test asserts only that `rustls-webpki-tokio` is *enabled*. It does not assert that octocrab's host-store path is *absent*, and which one wins depends on octocrab's internal `cfg` precedence in the pinned 0.54.1.

**Suggestion**: Use `require("cargo")` and the sibling `check=False` / `returncode` pattern. Optionally, also assert that no host-store crate (e.g. `rustls-native-certs`) appears under octocrab in the same `cargo tree -e features` output.

---

### `cli/visualiser/server/build/frontend_dist.rs:20-28` — The profile name stands in for `debug_assertions`, duplicated across two build scripts
**Severity**: minor | **Confidence**: medium | **Lens**: correctness, architecture, code-quality, safety, standards

🔵 **Correctness**: `for_cargo_profile` treats `PROFILE == "release"` as meaning rust-embed embeds `dist/`. rust-embed actually keys on `cfg(debug_assertions)`. The dangerous divergence is `PROFILE=debug` with debug assertions off, for example `CARGO_PROFILE_DEV_DEBUG_ASSERTIONS=false` or a custom profile inheriting `dev`. rust-embed then bakes `dist/` in, but no `rerun-if-changed=../frontend/dist` is emitted, so the binary silently serves an old frontend. The repo already splits the two apart in one direction, in the release-guard lane's `CARGO_PROFILE_RELEASE_DEBUG_ASSERTIONS`.

🔵 **Architecture / Code Quality**: the same rule appears again as `BuildProfile::from_cargo_profile` in `cli/launcher/build/version_stamp.rs`, and nothing links the two. 🔵 **Standards**: the two constructors are named differently (`for_` vs `from_`), which hints at a difference in meaning that isn't there.

**Suggestion**: Base the decision on what rust-embed reads: Cargo gives build scripts `CARGO_CFG_DEBUG_ASSERTIONS`, which is set when debug assertions are on. Confirm it reflects the target profile on the pinned toolchain. This removes the stand-in from both crates and lets `BuildProfile` match `tests/version.rs`'s `cfg(debug_assertions)` gate. Failing that, add the guard test the PR lists as a follow-up, give the two constructors one name, or have `assets.rs` `compile_error!` when it embeds without a build-script-emitted `cfg` saying `dist/` is watched.

---

### `mise.toml:216-225` — The Vite-manifest marker can report fresh for a stale or partial `dist/`
**Severity**: minor | **Confidence**: medium | **Lens**: safety, correctness

🔵 **Safety**: unlike npm's `.package-lock.json`, the Vite manifest is not written last. Rollup writes all bundle files at once, so if one write fails or is interrupted (Ctrl-C, disk full), the manifest can sit beside missing or truncated assets and mise will skip `build:frontend` from then on. The PR notes this and documents `--force` as the recovery.

🔵 **Correctness**: a related window is a source saved after Vite has read it but before the manifest is written. The manifest is then newer than every source, so `dist/` from the old content is judged fresh. Before this change the next `mise run` always rebuilt. This depends on how mise 2026.10.8 compares mtimes, so it needs confirming.

**Impact**: test lanes and the dev server run against a `dist/` that doesn't match the sources, until someone notices and forces a rebuild. Release flows are not affected, because they call `build.frontend` directly.

**Suggestion**: Use the same pattern npm uses: have the `build.frontend` invoke task delete a completion stamp (e.g. `dist/.build-complete`) before `npm run build`, write it only after the command exits 0, and declare that stamp as `outputs`. If you keep the manifest, add "an edit made during a running build needs `--force`" to the README's freshness section.

---

### `tasks/build.py:614-618` — The release commit check depends on an unwritten contract with the launcher's build script
**Severity**: minor | **Confidence**: medium | **Lens**: architecture

🔵 **Architecture**

The check greps each binary for the full 40-character `git rev-parse HEAD`. That only works while three facts about Rust code elsewhere hold: `version_stamp.rs` keeps `SHORT_SHA = false`, the cross-compiles keep the `release` profile name (the only branch that stamps), and `VERGEN_IDEMPOTENT` never reaches the release environment. Neither side states this.

**Impact**: the check fails closed, which is right. But breaking any of the three makes the next prerelease fail with "does not embed the commit", with nothing pointing at the cause.

**Suggestion**: Make the contract explicit at the boundary. For example, add a unit test asserting `SHORT_SHA: bool = false` in `version_stamp.rs`, or name `VERGEN_GIT_SHA` / the launcher's release stamp in the `RuntimeError` message so the failure points at the build script.

---

### `cli/launcher/tests/version.rs:82-83` — The "proven by construction" comment now overclaims
**Severity**: minor | **Confidence**: medium | **Lens**: documentation

🔵 **Documentation**

The comment above the equalities (line 66: "Each field equals the build-baked value, so plumbing to stdout is proven by construction in every build context") relied on the guards this hunk removes. The deleted comment said those guards existed "so the equalities are not tautologies". In the dev profile these tests run under, `commit_sha` and `build_date` now compare `"unknown" == "unknown"`.

**Suggestion**: Narrow the comment to the fields it still proves in a dev build (version and target triple), or say that commit and build time are covered only at the emit level by `tests/version_stamp.rs`.

---

### `tests/unit/tasks/test_task_freshness.py:121-141` — Brace-counting parse of `vite.config.ts` is brittle
**Severity**: minor | **Confidence**: medium | **Lens**: code-quality, test-coverage

🔵 **Code Quality**: `_vite_build_block` drops lines that start with `//`, finds the first `build:` and counts braces. Block comments, braces inside strings, a trailing `// …` comment, an earlier `build:` key, or a refactor to `build: buildOptions` all break it, and the failure says nothing about the manifest.

🔵 **Test Coverage**: the behaviour it protects is already checked against a real build: `frontend_embed_tests` asserts first that `dist/.vite/manifest.json` exists.

**Suggestion**: Loosen it to a single `re.search(r"manifest:\s*true", text)` over the file, or drop it and rely on the behavioural check.

---

### `cli/visualiser/server/build.rs:21-23` — Nothing checks that a real release build still watches `dist/`
**Severity**: minor | **Confidence**: medium | **Lens**: test-coverage

🔵 **Test Coverage**

`tests/frontend_dist_watch.rs` covers `for_cargo_profile` and `watch_the_built_frontend` on their own, but nothing checks that `build.rs` passes Cargo's `PROFILE` through. If `main` were changed to always use `FrontendEmbedding::ReadAtRuntime`, every test would still pass. A release visualiser built on a warm target dir would then embed a stale frontend, and no lane would fail. The B3 fingerprint check was done by hand.

**Suggestion**: Accept this as a known manual check, or add a cheap guard to a release-building lane: check that the visualiser's build-script `output` file contains `rerun-if-changed=../frontend/dist`.

---

## Per-Lens Results

### Architecture

**Summary**: The PR is well structured. Each build-script decision sits in a small, pure module (`build/version_stamp.rs`, `build/frontend_dist.rs`), named in domain terms (`BuildProfile`, `FrontendEmbedding`). `build.rs` and its tests share it through `#[path]`, and output goes to an injected writer, so the I/O stays thin. mise freshness rests on one documented principle: a marker that only the real producer writes. A repo-wide guard and README guidance back it up. The main structural risk is one the PR already names: two crates treat `PROFILE == "release"` as meaning debug assertions are off. Nothing enforces that, and for the visualiser the unsafe direction fails silently. The new release commit check also depends on an unwritten contract between Python and Rust.

**Strengths**:
- Build-script logic moves into pure, testable modules that `build.rs` and the integration tests share through `#[path]`. `watch_the_built_frontend` takes `&mut impl Write`, so it is unit-tested without Cargo.
- Names describe the domain consequence, not the mechanism.
- Freshness follows one stated principle (a marker only the real producer writes), which settles the conflict between stub and real build by design rather than by timing.
- `test_every_task_source_pattern_matches_a_file` is a repo-wide guard that already caught the dead `docs:build` font path.
- Release flows call `build.frontend` directly, keeping the dev-loop optimisation out of the release pipeline.
- The fail-closed release check means dev builds no longer being stamped does not weaken release provenance.
- octocrab joins the bundled-roots rule, and the test module now covers both client families.
- The new matrix consumer is registered in the existing `CONSUMERS` registry.

**Comments**:
- `cli/visualiser/server/build/frontend_dist.rs:20-28` (RIGHT) — minor/medium — The assumption that the release profile means debug assertions are off is duplicated and unenforced. Suggests `build.rs` emit `cargo:rustc-cfg=frontend_dist_watched` and `assets.rs` `compile_error!` when embedding without it, or at minimum a profile guard test.
- `tasks/build.py:614-618` (RIGHT) — minor/medium — The release commit check depends on an unwritten contract with the launcher's build script (`SHORT_SHA = false`, the `release` profile name, no `VERGEN_IDEMPOTENT`).

**General Findings**:
- suggestion — Several release-only behaviours are no longer exercised by any dev or test lane: the `dist/` watch, the stamp with its HEAD watch, and the compile-time embed with `.vite/*` excluded. Consider a release-guard byte scan.

### Correctness

**Summary**: No logic errors that would give wrong results under normal flows. The freshness markers are chosen soundly, and the release check compares two SHAs that both come from the same HEAD. Two weaker invariants remain: the PROFILE-as-debug_assertions stand-in (already broken in one direction by the release-guard build), and mtime-based freshness treating a `dist/` built from mid-edit sources as fresh.

**Strengths**:
- `dist/.vite/manifest.json` is written only by a real Vite build. Vite empties `outDir` first, so a stub-only `dist/`, or a build that fails before writing, reruns.
- `assert_staged_launchers_built_from` runs right after the cross-compile. vergen and `git.head_commit` read the same HEAD, and a git-less placeholder is refused.
- Cargo tracks the build script's own compile inputs, so editing `build/*.rs` still reruns the script.
- The `wait_for` additions remove the stub race and the duplicate `tsc -b`.
- `_listed` is correct for every input it can be given; an empty list cannot reach it.

**Comments**:
- `cli/visualiser/server/build/frontend_dist.rs:21-27` (RIGHT) — minor/medium — The profile name stands in for `debug_assertions`; the unsafe direction gives a silently stale embedded frontend. Suggests `CARGO_CFG_DEBUG_ASSERTIONS`.
- `cli/launcher/build/version_stamp.rs:22-28` (RIGHT) — suggestion/medium — The launcher's stamping decision and its dev-build test use different signals (`PROFILE` vs `cfg(debug_assertions)`).
- `mise.toml:216-225` (RIGHT) — minor/low — mtime-based freshness can treat a `dist/` built from pre-edit sources as fresh; confirm mise's comparison semantics.

**General Findings**:
- suggestion — `deps:install:node` freshness ignores the pinned Node/npm version. Add the pin as a source, or add a `--force` step after a Node bump to the README.

### Test Coverage

**Summary**: Strong coverage for a build-system PR. The profile decisions are tested in-process, the vergen stamp is tested against a hermetic fixture, there are separate failure tests for wrong-version and missing-commit, a dedicated freshness guard file, and the cold deletions are derived from `BuildCacheState.COLD`. The main gap is the release half of each build script's `PROFILE` wiring, together with the removed `version.rs` guards. Smaller gaps: a skip that bypasses the fail-in-CI helper, an "embedded" test that exercises only the runtime path, and mise skip behaviour checked only by hand.

**Strengths**:
- The `build/*.rs` extraction lets the build-script decisions be tested directly through their emitted `cargo:` lines.
- `tests/version_stamp.rs` uses the hermetic `PG-s` fixture, checks the HEAD watch both ways, and refuses to run under masking `VERGEN_*` overrides.
- `TestAssertStagedLaunchersBuiltFrom` has one binary per failure mode, so each branch is killed independently.
- `test_every_task_source_pattern_matches_a_file` is a general regression guard.
- Freshness tests check both directions (inputs are sources; build outputs are not).
- `test_measure.py` derives its expectations from `BuildCacheState.COLD.deletions`, and the removed README rule has a negative pin.
- Both prepare flows test that `head_commit` is passed through, and `head_commit` has its own unit test.

**Comments**:
- `cli/launcher/build.rs:16-18` (RIGHT) — major/medium — The release half of the launcher's PROFILE wiring has no test before release time.
- `cli/visualiser/server/build.rs:21-23` (RIGHT) — minor/medium — Nothing checks that a real release build still watches `dist/`.
- `cli/visualiser/server/src/assets.rs:223-232` (RIGHT) — minor/medium — `frontend_embed_tests` runs only rust-embed's read-from-disk path. Suggests naming it as covering the runtime filter, using rust-embed's `debug-embed` feature, or a release-guard byte scan.
- `tests/integration/deny/test_bundled_trust_roots.py:74-76` (RIGHT) — minor/high — The octocrab guard skips in CI when cargo is missing; use `require("cargo")`.
- `tasks/shared/build_measurement/session.py:180-182` (RIGHT) — suggestion/medium — `_listed`'s one- and two-item branches have no test.
- `tests/unit/tasks/test_task_freshness.py:121-134` (RIGHT) — suggestion/low — The brace-counting parse is brittle and largely duplicates a behavioural check.

**General Findings**:
- minor — mise's freshness behaviour is checked only by hand, with a manual recheck after each mise bump. Suggests a throwaway-`mise.toml` integration test.

### Code Quality

**Summary**: The code changes are small and well factored. Build-script decisions are pure modules with injected sinks, and the Python changes reuse domain constants rather than copying literals. The remaining findings are minor maintainability points: the same profile rule is written twice, `main` mixes two error-handling styles, and a test parses TypeScript by counting braces.

**Strengths**:
- `version_stamp` returns an `Emitter`, drained through `emit_to`, and `watch_the_built_frontend` writes to `&mut impl Write`, so both are tested in isolation.
- Small domain enums name the decision, and test names read like specifications.
- The keyword-only `commit` argument makes the call sites self-describing, and the error messages name both the binary and the missing value.
- The measure tests build from `BuildCacheState.COLD.deletions`, and `_listed` reads correctly for any list length.
- The dead-`sources` guard turns a silent stale-cache bug into a test failure.
- `_ENV_WITHOUT_GIT_HEAD_WATCH` names the reason for `VERGEN_IDEMPOTENT=1`.

**Comments**:
- `cli/visualiser/server/build/frontend_dist.rs:21-27` (RIGHT) — minor/medium — The "release means debug assertions off" rule is duplicated across two build scripts and keys on a stand-in.
- `cli/visualiser/server/build.rs:8-11` (RIGHT) — minor/high — `main()` returns `Result` but still unwraps `CARGO_MANIFEST_DIR`.
- `tests/unit/tasks/test_task_freshness.py:121-141` (RIGHT) — minor/medium — The hand-rolled brace-counting parser over `vite.config.ts` is fragile.
- `tests/unit/tasks/test_task_freshness.py:11-17` (RIGHT) — suggestion/high — The `mise` fixture is duplicated from `test_mise.py`; move it to `conftest.py`.

**General Findings**: none.

### Safety

**Summary**: The PR changes developer-loop caching. The release pipeline is unaffected by it and is in one way safer: release calls `build.frontend` directly, and the new commit check fails closed. The remaining risks are local and recoverable: a Vite marker that a half-finished build can leave behind, and decisions keyed on the profile name rather than on debug assertions.

**Strengths**:
- The commit check now requires the full HEAD SHA, refusing stale, git-less or idempotent cross-compiles before signing.
- Release flows bypass mise freshness, so a fresh-but-stale `dist/` cannot reach a signed binary.
- Both markers are files only the real producer writes, guarded by `test_task_freshness.py`.
- `build:frontend:stub` now waits for `build:frontend`.
- The cold deletion of `dist/` goes through `cold-trash-<n>/`, and `dist/` is gitignored.
- The `--force` recovery is documented.

**Comments**:
- `mise.toml:225` (RIGHT) — minor/medium — The Vite manifest is not written last, so an interrupted build can look fresh. Suggests a completion stamp written after exit 0.
- `cli/visualiser/server/build/frontend_dist.rs:21-27` (RIGHT) — suggestion/low — The embedding decision is keyed on the profile name, not on debug assertions.

**General Findings**:
- suggestion — The commit check is first exercised against real cross-compiles by a live prerelease. Consider one CI-like dry run before merging.

### Security

**Summary**: A net improvement, with no exploitable vulnerabilities. octocrab is confined to the bundled roots, the Vite manifest is kept out of the embed, dompurify is bumped, and stale launchers are refused. The mise skips do not reach the release path, and CI caches no `node_modules`. Only small hardening suggestions remain.

**Strengths**:
- octocrab, which carries a personal token, no longer trusts the host store, and the guard test now covers it.
- The commit check fails closed.
- `#[exclude = ".vite/*"]` doesn't add to what the shipped binary exposes, and this is tested.
- dompurify 3.4.17 → 3.5.1 fixes the SAFE_FOR_TEMPLATES bypass.
- The picomatch ignore is re-dated by about a month, still with a specific reachability reason and a forced re-check.
- Dev builds dropping the stamp affects only `version` display; no security decision depends on it.
- `VERGEN_IDEMPOTENT=1` in release-guard leaves the test-loopback byte scan intact.

**Comments**:
- `tests/integration/deny/test_bundled_trust_roots.py:74-76` (RIGHT) — suggestion/medium — The trust-root guard skips silently without cargo and checks only that the feature is present.

**General Findings**:
- suggestion — Two bundled root stores (`webpki-root-certs`, `webpki-roots`) now have to be kept current by hand. Consider a same-version check and an update mechanism.

### Standards

**Summary**: The code follows the project's conventions closely: `#[path]` sharing, the existing `sources`/marker `outputs` shape, the `CONSUMERS` registration, and why-only comments. The findings are small consistency points.

**Strengths**:
- The `build/*.rs` with `#[path]` placement matches the existing pattern.
- The freshness declarations match `deps:install:docs`, and the README section and test file share a name.
- The new comments record external constraints, and stale comments are removed.
- The rename to `assert_staged_launchers_built_from` is applied everywhere.
- `accelerator::version_stamp` follows the `CONSUMERS` rule and id format.

**Comments**:
- `tasks/README.md:700` (RIGHT) — minor/high — The edited paragraph is not rewrapped to 80 columns.
- `cli/visualiser/server/build/frontend_dist.rs:21` (RIGHT) — suggestion/medium — Sibling constructors are named `for_cargo_profile` and `from_cargo_profile`.
- `cli/visualiser/server/src/assets.rs:219` (RIGHT) — suggestion/medium — `frontend_embed_tests` is hard to tell apart from `embed_tests`.
- `tests/integration/deny/test_bundled_trust_roots.py:73-82` (RIGHT) — minor/medium — The cargo-tree test departs from the sibling deny tests' subprocess pattern.
- `tests/unit/tasks/test_mise.py:471` (RIGHT) — suggestion/medium — The test name "the frontend builds files" reads ambiguously.

**General Findings**: none.

### Documentation

**Summary**: Developer-facing docs mostly keep up: there is a new "Task freshness" section, the `VERGEN_IDEMPOTENT` note, `dist/` in the cold state, the obsolete rule is dropped, and the help text and docstrings are updated. The main gap is `RELEASING.md`, outside the diff. Two comments overclaim or leave out the reasoning behind a choice.

**Strengths**:
- The "Task freshness" section is short and accurate, with the `--force` recovery and a mise-bump recheck.
- The obsolete "make no commit" rule is removed, with a negative pin.
- The cold-state docs were updated together, and the help test derives from `COLD.deletions`.
- `frontend_dist.rs`'s opening comment explains the reason for a non-obvious choice, as the comment policy wants.
- The `FRONTEND_DIST_REL` doc and the lane docstring are updated.
- Assertion messages carry the rationale.
- The `assert_staged_launchers_built_from` docstring explains why it checks the commit.

**Comments**:
- `cli/launcher/tests/version.rs:82-83` (RIGHT) — minor/medium — The comment above the equalities now overclaims after the guards were removed.
- `cli/launcher/build/version_stamp.rs:1-6` (RIGHT; re-anchored from a diff-patch line number) — suggestion/medium — The module doc lacks the reason only release builds are stamped (the shared jj `.git/HEAD`).
- `cli/visualiser/server/build/frontend_dist.rs:1-3` (RIGHT; re-anchored from a diff-patch line number) — minor/low — The "release profile alone" claim is stated as fact; reword it as an assumption and note it beside `[profile.release]`.

**General Findings**:
- minor — `RELEASING.md` still describes only the version check on staged launchers.
