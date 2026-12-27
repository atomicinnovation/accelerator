---
type: "plan-review"
id: "2026-12-26-PP-1022-redesign-release-guard-review-1"
title: "Plan Review: Redesign Release-Guard as a Test-Loopback Canary Implementation Plan"
date: "2026-12-26T19:39:14+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-26-PP-1022-redesign-release-guard"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "safety", "standards", "portability"]
review_number: 1
review_pass: 6
tags: ["build-system", "ci", "release-guard", "gate-change"]
last_updated: "2026-12-26T22:56:19+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Redesign Release-Guard as a Test-Loopback Canary Implementation Plan

**Verdict:** REVISE

The plan is well structured. It keeps the real prerelease scan and the
five-crate compile guard as they are. It extracts the copied seam into one
crate with a behaviour-preserving sibling first. It keeps the lane's
identity, so the harness, calibration and ruleset are untouched, and it
presents the design decisions clearly for the user's approval point. Its
weak spots are concentrated in the new checks that stand in for real
release builds. The fidelity resolver reads a narrower configuration
surface than the release builds use, and fails open. Its rustc-flag
cross-check cannot see a warm build and omits LTO and default-valued flags.
The marker-mechanism cases have no stated reference. Nothing pins each
shipped binary's `main` to reading the marker. The build-stamp check is
tested only against fake launchers. Several commands and file paths in the
success criteria are also wrong.

### Cross-Cutting Themes

- **Fidelity resolver fails open on configuration it does not model**
  (flagged by: architecture, code-quality, safety, portability). It reads
  only the `prerelease` job's env, not the `release` job's, and it ignores
  `.cargo/config.toml` profiles and `--config`. A missing job or step
  silently reads as "no overrides".
- **rustc-flag cross-check is fragile and partial** (flagged by:
  code-quality, correctness, test-coverage, architecture). A warm target
  dir prints `Fresh` and no flags. Cargo omits flags for default values.
  LTO is not compared. The precedence logic is never run through cargo.
- **Marker-mechanism cases have no reference** (flagged by: code-quality,
  correctness). With a shared seam, renaming the marker, feature or
  condition changes the canary and the binaries alike, so a canary-versus-
  binary comparison cannot fail.
- **Shipped binaries' marker read is unpinned** (flagged by: safety,
  correctness). A seamed `main` that invokes the macro but never calls the
  keep-alive could drop its marker silently, because external-macro spans
  suppress `dead_code`.
- **Build-stamp check under-tested and host-only** (flagged by:
  test-coverage, safety, code-quality, architecture, portability). It is
  tested only against fakes, with no timeout, no missing-field case, and
  coverage of darwin-arm64 only, which the plan does not state.
- **macOS canary coverage overstated** (flagged by: portability,
  correctness). The lane links natively; shipped artefacts link through
  `cargo zigbuild`.

### Tradeoff Analysis

- **Fidelity strictness vs maintenance**: failing closed on unmodelled
  profile sources makes the resolver refuse new configuration until it is
  extended, test-first. Recommended, because silent drift is the failure
  the check exists to catch.
- **Coverage vs scope on the zig cross-link path**: scanning the
  cross-compiled canary in `cli_cross_compile` would close a gap that
  exists today, but it adds a new release-path check. It is left to the
  user.

### Findings

#### Major

- 🟡 **Architecture / Safety / Portability**: Fidelity check reads a narrower config surface than the release builds and fails open
  **Location**: Phase 5, 5.3 The fidelity check
  Only the `prerelease` job's env is read; the `release` job, `.cargo/config.toml` profiles and `--config` are not, and a missing job or step reads as no overrides.
- 🟡 **Code Quality**: Hand-built cargo profile resolver has no rule for unmodelled inputs
  **Location**: Phase 5, 5.3 (effective_release_profile)
  `[profile.release.package."*"]`, `build-override`, `inherits` and similar sources would be silently skipped.
- 🟡 **Code Quality / Correctness**: rustc-flag drift guard depends on cargo recompiling the canary
  **Location**: Phase 5, 5.4 (canary_builds, flag test)
  A warm `cli/target/release-guard` prints `Fresh` with no `Running rustc` line, so the test is flaky or vacuous locally.
- 🟡 **Correctness / Test Coverage**: Cargo omits flags for default values and LTO is not compared
  **Location**: Phase 5, 5.4 (flag test)
  `-C codegen-units` and `-C debug-assertions` appear only when they are not the default, so a one-to-one match is underspecified.
- 🟡 **Test Coverage**: Precedence logic only tested against the model's own idea of cargo
  **Location**: Phase 5, 5.3 and 5.4
  The real manifest has no package or env overrides, so those branches never meet cargo.
- 🟡 **Code Quality**: MarkerMechanism does not say what it is compared against
  **Location**: Phase 5, 5.3
  The canary and the binaries share the seam, so the renamed-marker/feature/condition cases need a named reference.
- 🟡 **Safety / Correctness**: Nothing pins each shipped binary's main to reading the marker
  **Location**: Phase 4, TDD step 1; seam macro
  The structural test checks only the invocation and the absence of a const.
- 🟡 **Test Coverage / Standards**: Ordering tests point at a non-existent file and miss the needed mocks
  **Location**: Phase 5, 5.1 TDD step 5
  The prepare tests live in `tests/integration/tasks/test_release.py`; their `_setup` helpers must patch the new check.
- 🟡 **Test Coverage**: Build-stamp parser tested only against fake launchers
  **Location**: Phase 5, 5.1
  Nothing runs the real `version` output through the parser before a prerelease does.
- 🟡 **Standards**: Lane's mise.toml description goes stale while the plan requires the task definition unchanged
  **Location**: Phase 5 Success Criteria; Desired End State
- 🟡 **Standards**: Canary crate skips registration points existing test-support crates carry
  **Location**: Phase 5, 5.2
- 🟡 **Portability**: Canary covers only native host targets, not the zig cross-link path, and the plan overstates its coverage
  **Location**: Phase 2 decisions; Implementation Approach table

#### Minor

- 🔵 **Safety**: No ordering constraint stops the old property-4 test being removed before the release-path stamp check exists
  **Location**: Phase 5 overview
- 🔵 **Safety**: New release-path check first runs against a real launcher in the unattended prerelease
  **Location**: Phase 5, 5.1
- 🔵 **Safety / Architecture**: Launcher subprocess has no timeout inside the serialised release window
  **Location**: Phase 5, 5.1
- 🔵 **Portability / Architecture**: Build-stamp check runs only the darwin-arm64 launcher; the others are inferred, unstated
  **Location**: Phase 5, 5.1
- 🔵 **Code Quality**: LauncherVersionReport under-specified for missing fields and has no home
  **Location**: Phase 5, 5.1
- 🔵 **Test Coverage**: Build-stamp fixtures do not isolate "missing only its build stamp"; edge cases missing
  **Location**: Phase 5, 5.1 TDD
- 🔵 **Code Quality**: canary_fidelity_mismatches mixes concerns; GuardReference is a one-value type
  **Location**: Phase 5, 5.3
- 🔵 **Code Quality**: Macro adds names to the caller's scope with no visible source
  **Location**: Phase 4, seam crate
- 🔵 **Architecture**: Fidelity check does not name where its seamed packages come from
  **Location**: Phase 5, 5.3
- 🔵 **Test Coverage**: Violating-copy tests should run the same named check as the property tests
  **Location**: Phase 5, 5.4
- 🔵 **Test Coverage**: Live fidelity test should take the canary's actual build environment
  **Location**: Phase 5, 5.3/5.4
- 🔵 **Standards**: README seamed-binary guidance not updated for the shared seam
  **Location**: Phase 4; 5.5
- 🔵 **Standards**: `--filter` expressions may match no test; one criterion is conditional
  **Location**: Phases 1, 4, 5 Success Criteria
- 🔵 **Standards**: `measure:check-coverage` and `measure:compare-ci` invocations don't match their interfaces
  **Location**: Phase 5 Success Criteria; Phase 6 step 3
- 🔵 **Standards**: Fidelity domain model sits in tests/support with pure cases in the heavy lane
  **Location**: Phase 5, 5.3
- 🔵 **Correctness**: Residual model assumes additive lane time and may measure a warm local target
  **Location**: Phase 1 prediction; Phase 3 step 3

#### Suggestions

- 🔵 **Test Coverage**: Test workflow env precedence across workflow, job and step levels
  **Location**: Phase 5, 5.3
- 🔵 **Test Coverage**: Automate the canary's compile-guard check, or drop it
  **Location**: Testing Strategy, Manual step 2
- 🔵 **Portability**: Experiment uses floating runner labels without recording image versions
  **Location**: Phase 3 step 1; Phase 6
- 🔵 **Architecture**: Seam macro's interface is the names it silently defines
  **Location**: Phase 4, seam crate

### Strengths

- ✅ The prerelease `_assert_no_test_loopback` scan over every shipped artefact on all four triples is left unchanged; the canary only proves the scan works.
- ✅ The five-crate `cargo check` (property 3) stays byte for byte, so it is legitimately exempt from new violating fixtures.
- ✅ A `macro_rules!` seam keeps `compile_error!` and the feature gates evaluated per calling crate; hygiene leaves the generated items visible to the launcher's `tracing::warn!`.
- ✅ The seam sibling merges first, behaviour-preserving, guarded by the unchanged 16-test lane; the revert path is one PR.
- ✅ Keeping the lane's name, job, target dir and cache entry avoids any harness, calibration, ruleset or `default` change.
- ✅ The fidelity model is pure computation tested on `tmp_path` fixtures without cargo.
- ✅ The build-stamp regex matches vergen's RFC 3339 `Z` output and rejects both `unknown` and the idempotent placeholder.
- ✅ Every fidelity case the work item names has its own red test; properties 1 and 2 get violating fixtures on real canary bytes.
- ✅ Every mise task named exists with the flags used; the ledger templates are followed.

### Recommended Changes

1. **Make the fidelity resolver fail closed and read every release job** (addresses: narrow config surface; unmodelled inputs; release job env; seamed-package source)
   Read `CARGO_PROFILE_RELEASE_*` from every job running `prerelease:prepare` or `release:prepare` and refuse on disagreement. Refuse a missing job or step, a `[profile]` in any `.cargo/config.toml`, `--config` on the cross-compile command, a `$GITHUB_ENV` write of `CARGO_PROFILE_`, and any profile key or table the model does not cover. Take the seamed packages from `dev_builds`.
2. **Harden the rustc-flag cross-check** (addresses: warm build; default flags; LTO; precedence never run through cargo)
   Clean the canary before each build, fail when no rustc line is found, read an absent flag as cargo's default, compare LTO, and add a cargo-backed precedence test over a tiny temporary workspace.
3. **Name the marker-mechanism references** (addresses: MarkerMechanism; split mismatches; GuardReference)
4. **Pin each seamed `main`'s marker read** (addresses: marker read unpinned; macro names implicit)
5. **Strengthen the build-stamp check and its tests** (addresses: fakes only; ordering file; timeout; missing field; host-only scope; first real run in prerelease; 5.1-before-5.4)
6. **Fix standards gaps** (addresses: mise description; canary registration; README; filters; command interfaces; model location)
7. **State the canary's native-link scope and the residual's assumptions** (addresses: zig cross-link; macOS rationale; residual model; runner images)

## Per-Lens Results

### Architecture

**Summary**: Structurally sound. One technical-library seam crate removes five copies; the lane's identity is kept. The main weakness is the fidelity check, a hand-written copy of cargo's profile precedence that reads only part of the configuration and fails open. The build-stamp check departs from its sibling's pattern without saying why.

**Strengths**: per-crate macro evaluation; small blast radius from the kept identity; behaviour-preserving sibling first; pure fidelity model; explicit gate-change table; the Rust/Python marker boundary tied together by property 1's test.

**Findings**:
- major / medium, Phase 5 5.3: Fidelity check reads a narrower config surface than the release builds use, and fails open. The `release` job, `.cargo/config.toml` `[profile]` tables and `--config` are not read. Read every job building release artefacts, refuse disagreement, and fail closed with a fixture per refusal.
- minor / medium, 5.4: Cross-check against cargo omits LTO and the per-package override path. Add LTO flags, or record that package-override precedence is checked only by fixtures.
- minor / medium, 5.1: Build-stamp check departs from its sibling check's pattern and covers only the host launcher; no timeout. State the inference, or check all staged launchers; add a timeout.
- minor / medium, 5.3: Fidelity check does not name where its seamed packages come from. Take them from `dev_builds`, passed in.
- suggestion / low, Phase 4: The seam macro's interface is the names it silently defines.

### Code Quality

**Summary**: Mostly well shaped: DRY seam, sibling check pattern followed, comment policy kept, domain names. Risks lie in the fidelity model: an unstated MarkerMechanism reference, no rule for unmodelled cargo inputs, and a flag guard that depends on warm-cache state.

**Strengths**: per-crate guard kept; why-comment moved once; patchable `cli_binary_path`; isolated domain types; byte-for-byte kept check.

**Findings**:
- major / medium, 5.3: MarkerMechanism does not say what it is compared against. Name each reference; expose the scanner's marker as a named constant.
- major / medium, 5.3: Hand-built resolver has no rule for unmodelled inputs. Scope it to today's sources and raise a named error otherwise, with a red test per refused source.
- major / medium, 5.4: rustc-flag guard depends on cargo recompiling the canary. `cargo clean -p test-loopback-canary` first; fail loudly with no rustc line; include LTO.
- minor / high, Phase 4: Macro adds names to the caller with no visible source. Make the call site name the seam crate.
- minor / medium, 5.1: LauncherVersionReport under-specified (home, non-zero exit, missing `built`). Place it in `tasks/build.py`; raise RuntimeError with the output; add a missing-field test.
- minor / medium, 5.3: `canary_fidelity_mismatches` mixes concerns; GuardReference is a one-value type. Split into profile and seam mismatches; make the guard reference a constant `ReleaseProfile`.

### Test Coverage

**Summary**: The fixture and fidelity criteria map to red-first tests. Gaps: the rustc cross-check omits LTO and default-flag semantics and never meets cargo's precedence; the build-stamp check is tested only on fakes; the ordering tests point at a non-existent file.

**Strengths**: every named fidelity case has a red test; property 3 kept exactly; violating copies on real bytes; awareness of resolver drift; structural test keyed to `dev_builds`; the commit half's existing test cited.

**Findings**:
- major / high, 5.4: Cross-check omits LTO and does not define absent flags. Compare LTO; read an absent flag as cargo's default, strictly.
- major / medium, 5.3/5.4: Precedence tested only against the model. Add a cargo-backed test over a tiny temporary workspace with package and env overrides.
- major / high, 5.1 step 5: Ordering tests point at a non-existent file and miss mocks. Use `tests/integration/tasks/test_release.py`; patch the new check in both `_setup` helpers and the inline patch list.
- major / medium, 5.1: Parser tested only against fakes. Anchor to real output: a dev-built launcher's `version` in a lane depending on `build:cli:dev`; take the fixture format from the launcher's real render.
- minor / high, 5.1: Fixtures do not isolate the build stamp; add a no-`built:`-line case and whole-second and nanosecond cases.
- minor / medium, 5.4: Violating-copy tests should share named helpers with the property tests; locate marker bytes from MarkerMechanism.
- minor / medium, 5.3/5.4: The live fidelity test should receive the env `canary_builds` actually used.
- suggestion / medium, 5.3: Parametrise `PrereleaseEnvironment.read` precedence cases.
- suggestion / low, Manual step 2: Automate the canary compile-guard check, or drop it.

### Correctness

**Summary**: The core technical claims hold (macro hygiene and cfg, the regex, cargo precedence). The risks are flag capture on a fresh build, cargo omitting default flags, unreferenced seam-mechanism cases, a binary silently dropping its marker read, and an additive residual model.

**Strengths**: macro hygiene and per-crate cfg; regex fits vergen; the host launcher is native on the macOS runners; precedence described correctly; guard message identical via the macro.

**Findings**:
- major / high, 5.4: rustc flags cannot be captured from a fresh build. Clean the canary first; fail with no rustc invocation.
- major / high, 5.4: Cargo omits default-valued flags, so the flag match is underspecified. Encode the emission rules; add the LTO mapping or state that LTO is resolver-only.
- major / medium, Phase 4: A seamed binary may skip `keep_test_loopback_marker()` silently (external-macro spans suppress `dead_code`). Assert the call, or have the macro emit the read.
- minor / medium, 5.3: Seam-mechanism cases have no stated reference.
- minor / medium, Phase 1/3: The residual model assumes additive lane time and may time a warm local target. State the bound as conservative; time with the canary cleaned.
- minor / medium, Phase 2: The macOS canary does not exercise the shipped zigbuild Mach-O link path. Reword the rationale.

### Safety

**Summary**: Release safety is kept well. The scan and the compile guard are unchanged, and a failing prepare step stops the publish before signing. Narrow gaps: an unpinned marker read per binary, the new check possibly blocking the release queue, and no ordering of 5.1 before 5.4.

**Strengths**: the real scan untouched; property 3 byte for byte; property 4 sees the real timestamp before publishing; the canary never staged; simple revert; before/after prerelease asset comparison.

**Findings**:
- major / medium, Phase 4/5.4: Nothing pins each shipped binary's `main` to reading the marker. Extend the structural test with a violating fixture.
- minor / medium, Phase 5: 5.1 must land before or with 5.4.
- minor / medium, 5.1: The check first meets a real launcher in the prerelease. Add a pre-merge local release-build verification and use real output as the fixture.
- minor / medium, 5.1: No subprocess timeout inside the `accelerator-release` concurrency group. Add a 30 s timeout with a red test.
- minor / low, 5.3: The fidelity reference reads only the prerelease job. Read every `*:prepare` job; refuse `$GITHUB_ENV` writes of `CARGO_PROFILE_`.

### Standards

**Summary**: Close to conventions overall: mise routing, ledger templates, the library-crate checklist for the seam, and the comment policy. Gaps: a stale mise description, the canary's registration, README guidance, a wrong test path, filter names, and command interfaces.

**Strengths**: every task and flag exists; the seam registration is complete; ledger templates followed; comment policy kept; no churn in the harness or ruleset.

**Findings**:
- major / high, Phase 5 criteria: The mise.toml description goes stale, but the criteria freeze the task definition. Reword the description; narrow the check to name, run, depends and target dir.
- major / high, 5.1 step 5: The ordering test lives in `tests/integration/tasks`; add a `test:integration:tasks` criterion.
- major / medium, 5.2: The canary skips registration points (pup rule, alternation, membership, lockfile, inherited fields, `[lints]`). Apply the checklist and state the departures.
- minor / high, Phase 4/5.5: README "Five packages" paragraph and checklist point 1 are not updated.
- minor / medium, criteria: Filter names may match nothing; Phase 1's criterion is hedged.
- minor / high, Phase 5/6: `check-coverage` takes `--run`, and `--mapping` is a boolean; `compare-ci --os macos` requires `--cpus`.
- minor / medium, 5.3: The fidelity model in `tests/support` escapes the strict `tasks/` lint; its pure cases run in the unfilterable heavy lane.

### Portability

**Summary**: The lane stays on both OSes, the four-triple scan is untouched, and no new vendor dependency is added. The canary builds natively, so its coverage of the zigbuild link path is overstated. The build-stamp check runs only darwin-arm64. The fidelity reference is tied to one job.

**Strengths**: both linker families kept; the cross-compiled scan intact; flags checked against the real toolchain; the zigbuild canary cost budgeted; `host_platform()` used rather than a hard-coded alias.

**Findings**:
- major / high, Phase 2/table: The canary covers only native host targets, not the zig cross-link path; the claim is overstated. State the native-only scope; reword; optionally scan the cross-compiled canary in `cli_cross_compile`.
- minor / high, 5.1: The build-stamp check runs only darwin-arm64. Grep all four, or state the inference.
- minor / medium, 5.3: Reads only the `prerelease` job; fail loudly when no job or step is found.
- suggestion / low, Phases 3/6: Record runner image versions per run.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-26

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Architecture / Safety / Portability**: Fidelity check reads a narrower config surface and fails open — Resolved
- 🟡 **Code Quality**: Resolver has no rule for unmodelled inputs — Resolved
- 🟡 **Code Quality / Correctness**: rustc-flag guard depends on recompiling the canary — Resolved
- 🟡 **Correctness / Test Coverage**: Default-valued flags and LTO not compared — Resolved
- 🟡 **Test Coverage**: Precedence logic never run through cargo — Resolved
- 🟡 **Code Quality**: MarkerMechanism has no reference — Resolved
- 🟡 **Safety / Correctness**: Shipped binaries' marker read unpinned — Resolved
- 🟡 **Test Coverage / Standards**: Ordering tests in a non-existent file, missing mocks — Resolved
- 🟡 **Test Coverage**: Build-stamp parser tested only against fakes — Resolved
- 🟡 **Standards**: mise.toml description goes stale — Resolved
- 🟡 **Standards**: Canary skips registration points — Resolved
- 🟡 **Portability**: Canary's native-only coverage overstated — Resolved
- 🔵 **Safety**: 5.1 not ordered before 5.4 — Resolved
- 🔵 **Safety**: First real-launcher run in the prerelease — Resolved
- 🔵 **Safety / Architecture**: No subprocess timeout — Resolved
- 🔵 **Portability / Architecture**: Host-only build-stamp check unstated — Resolved (justification reworded after pass 2)
- 🔵 **Code Quality**: LauncherVersionReport under-specified — Resolved
- 🔵 **Test Coverage**: Build-stamp fixtures not isolated — Resolved
- 🔵 **Code Quality**: Mixed mismatch function; one-value GuardReference — Partially resolved in pass 2, resolved after it
- 🔵 **Code Quality / Architecture**: Macro names implicit at the call site — Partially resolved (call sites name the crate; `TEST_LOOPBACK_MARKER` stays implicit, accepted)
- 🔵 **Architecture**: Seamed-package source unnamed — Resolved
- 🔵 **Test Coverage**: Violating copies not sharing named checks — Resolved
- 🔵 **Test Coverage**: Live fidelity test's environment — Partially resolved in pass 2, resolved after it
- 🔵 **Standards**: README seamed-binary guidance — Partially resolved in pass 2, resolved after it
- 🔵 **Standards**: Filters may match nothing — Resolved
- 🔵 **Standards**: Command interfaces — Resolved
- 🔵 **Standards**: Fidelity model location — Resolved
- 🔵 **Correctness**: Residual model assumptions — Resolved
- 🔵 **Test Coverage**: Workflow env precedence cases — Resolved
- 🔵 **Test Coverage**: Canary compile-guard check — Resolved
- 🔵 **Portability**: Runner image versions — Partially resolved in pass 2, resolved after it

### New Issues Introduced

- 🟡 **Code Quality**: `profile_mismatches` conflated the canary's build environment with the release jobs', and the guard reference was a partly filled `ReleaseProfile`. Fixed after the pass: two explicit environments, with debug assertions compared alone against `DEBUG_ASSERTIONS_UNDER_GUARD`.
- 🔵 **Code Quality / Test Coverage**: the build-stamp check hard-wired the staged path; the entrypoint anchor must claim the launcher. Fixed: path-taking `assert_launcher_carries_build_stamp` plus a host wrapper, and `claim_task_built("accelerator")`.
- 🔵 **Correctness**: the inferred stamp was justified by "the same build invocation", which is false (one `zigbuild` per triple). Fixed: justified by the build script emitting commit and timestamp together, with the commit checked on all four.
- 🔵 **Correctness**: the optional timestamp grep needs `black_box` on the build timestamp. Fixed: stated in the option.
- 🔵 **Correctness**: the canary's `Cargo.lock` change gives candidate arms a prefix-match restore. Fixed: the Migration Note was corrected; Phase 6 records the restore difference and checks third-party units stay warm.
- 🔵 **Safety / Portability**: rustflags, `$CARGO_HOME` config and action-exported env were unmodelled. Fixed: rustflags variables and keys and `$CARGO_HOME` config are refused; action env and the release runner's machine config are recorded as out of model.
- 🔵 **Safety**: the pre-merge check used a native build. Fixed: it runs against `build:cli:cross-compile` output on Apple silicon.
- 🔵 **Standards**: the main.yml cache comment and the README "Five packages" sentence went stale. Fixed in 5.5.
- 🔵 **Standards**: the calibration criterion was closed by argument. Fixed: a dated calibration decision was added to Phase 2.
- 🔵 **Architecture**: `ReleaseBuildEnvironment` re-parsed main.yml and hid an input. Fixed: built on the existing workflow model, with the cross-compile command passed in.
- 🔵 **Test Coverage**: a reverse assertion now catches a seam dependant missing from the seamed set.
- 🔵 **Portability**: experiment arms now record runner images.

### Assessment

The only pass-2 major was a signature-level ambiguity in the fidelity
model, and it is fixed. Every other pass-1 and pass-2 finding is resolved
or accepted (the implicit `TEST_LOOPBACK_MARKER` name). The plan is ready
for the user's approval point. Points that need the user's decision are
listed in the plan's Phase 2: the two optional additions and the
calibration acceptance, alongside the design decisions themselves.

## Re-Review (Pass 3) — 2026-12-26: the amended plan

**Verdict:** REVISE

**Scope.** Since pass 2, Phase 2 recorded the user's decisions (D1 to D10)
and brought two release-path checks into the plan: step 5.1b (`black_box`
on `VERGEN_BUILD_TIMESTAMP`, `BuildWindow`, a build-timestamp grep of all
four staged launchers, `git.head_commit_time`) and step 5.6 (a
test-loopback canary cross-compiled by `cargo zigbuild` on each release
triple, which the scan must reject, inside `cli_cross_compile`). The plan
also gained the 10–40 s merge-to-prerelease prediction. This pass
reviewed the amended plan afresh. The decisions themselves were taken as
final; the lenses judged whether the plan implements them soundly,
safely and testably. Lenses: correctness, safety, test-coverage,
portability, standards, code-quality.

**Assessment.** The decisions are implemented soundly in outline. Every
new check fails closed and runs inside the prepare step, before signing,
attestation and publishing. The canary builds into its own target dir
under a name no staging path or attestation glob matches. The canary
command derives from the shipped `zigbuild` command, so it cannot drift
from it. None of pass 2's resolved findings recurs. Seven major findings
gave REVISE. All concern how the new checks are wired, proven and
documented, not the design. The largest gap: nothing pinned when or how
the window's "now" is read. A naive `datetime.now()`, or a `now` read
before the cross-compile, which runs for many minutes, would pass every
planned test and then refuse every release.

### Findings

#### Major

- 🟡 **Correctness / Test Coverage / Portability**: The type and timing of
  the window's "now" are not pinned
  **Location**: 5.1b, TDD step 7 and the manual run
  Both inputs were patched constants, so a naive clock or a window built
  before `cli_cross_compile` passed every test. The manual run built its
  window by hand.
- 🟡 **Correctness**: The 10–40 s falsifier cannot be judged against
  `prerelease:prepare`'s 72-minute median
  **Location**: Phase 3 step 3; Phase 7 step 5; Performance
  40 s is under 1% of the step, inside its run-to-run spread. The parts
  also sum to 8–37 s, not 10–40 s.
- 🟡 **Safety**: The real-binary proof was gated on the gate-change pull
  request, but 5.1 and 5.1b may merge first
  **Location**: Phase 5 overview; 5.1; 5.1b step 8
  The first real run of either check could have been a production
  prerelease.
- 🟡 **Code Quality**: Both prepare tasks duplicate a growing,
  order-sensitive verification tail
  **Location**: 5.1, 5.1b; `tasks/release.py`
  Two copies, kept in step by hand, were each pinned by separate tests.
- 🟡 **Code Quality / Standards**: Two timestamp regexes had already
  drifted, and only the four-launcher check applied the window
  **Location**: 5.1 `_BUILD_TIMESTAMP`, 5.1b `_BUILD_TIMESTAMP_BYTES`
- 🟡 **Standards**: `--config profile.release.debug-assertions` was framed
  as a way round `rust_cache_rules.py`
  **Location**: Key Discoveries; 5.6
  The plan did not argue that the flag meets the rule's intent.
- 🟡 **Standards**: RELEASING.md's `prerelease_prepare` steps were not
  updated for the new refusals
  **Location**: 5.5

#### Minor

- 🔵 **Correctness**: The window does not catch stale stamps; the commit
  check does. In the post-stable prerelease the gap between stamp and
  HEAD lies inside the skew allowance.
- 🔵 **Safety**: New refusals in the post-stable `prerelease:prepare` fire
  after the stable release is published, and the plan gave no recovery.
  Re-running the job is unsafe.
- 🔵 **Safety**: The revert path did not cover a false refusal by a
  separately merged 5.1 or 5.1b.
- 🔵 **Safety / Code Quality / Test Coverage**: The canary proof accepted
  any `RuntimeError` as "the scan saw the marker", and nothing pinned that
  a missing canary is not a rejection.
- 🔵 **Code Quality**: The window refusal did not report the stamps it
  found.
- 🔵 **Code Quality / Standards**: `LauncherVersionReport` and
  `BuildWindow` sat in `tasks/build.py` rather than `tasks/shared/`.
  `CANARY_CROSS_TARGET_DIR` belongs in `tasks/shared/paths.py`. Some
  helpers were needlessly public, and the 30 s timeout was unnamed.
- 🔵 **Code Quality / Standards**: Moving the `black_box` comment "above
  the pair" of trait methods leaves it ambiguously attached. A named
  helper would replace it.
- 🔵 **Code Quality**: `cli_cross_compile`'s loop gained a second
  build-and-assert stage inline, and its docstring was stale.
- 🔵 **Test Coverage**: Missing cases: the window's inclusive edges,
  invalid-calendar matches (which would crash the parse), stamps packed
  between other bytes, fraction widths, an unclear 5.6 fidelity case, and
  a Phase 5 filter that omitted several new tests. The Rust test claim
  was overstated, since it runs in the debug profile.
- 🔵 **Portability**: Nothing on the Rust side pinned the `Z`-suffixed
  stamp shape, and `SOURCE_DATE_EPOCH` was unmentioned. `git show`
  honours `log.showSignature`. The manual run's environment was
  unrecorded. The canary skipped `_assert_magic_bytes`. Nothing recorded
  cargo-zigbuild forwarding `--config`.
- 🔵 **Safety**: HEAD's commit time always lies inside the window, so a
  future commit-timestamp key would satisfy the check alone. The host
  `version` run executed start-up side effects with job tokens present.
- 🔵 **Standards**: Phase 1 and 2 text still described the pre-decision
  scope. D8's anchor was truncated. Phase 7 step 1 named only 5.1.

### The four-launcher time window

The window runs from HEAD's committer time less 5 minutes to the check's
"now" plus 5 minutes. It is sound for the release flow.

- **Where it runs.** The check runs only in `prerelease:prepare` and
  `release:prepare`, right after the cross-compile. A finalise that runs
  much later than the build never evaluates it.
- **Lower bound.** HEAD is read after `git.pull`. The commit check
  requires the launcher to carry HEAD's SHA, so its build script ran
  after HEAD existed. A `release:prepare` cut days after HEAD's commit
  still passes, since the bound only requires the stamp to be later.
- **Re-runs and caches.** A re-run, or a rust-cache restore, rebuilds at
  the same or a later HEAD. The version bump and vergen's watch on
  `.git/HEAD` rerun the build script, and a stamp from an earlier run at
  the same HEAD still lies after HEAD's commit time.
- **Post-stable prerelease.** HEAD there is the commit `release:finalise`
  made on the same runner moments earlier, so no skew is possible.
- **Clock skew.** The commits on `main` come from GitHub's merge or the
  release runner itself, both NTP-synchronised. A false refusal needs a
  committer clock running ahead by more than the whole CI and build time
  plus 5 minutes, which only a direct push from a badly skewed machine
  could produce. Even then the check fails closed, and its message now
  names the stamps found and the bounds.
- **Upper bound.** The launcher is stamped on the same machine as the
  check, before it, so the stamp always precedes "now".

The real hazard was the unpinned "now": a naive clock, or one read before
the cross-compile, would have refused every release. The plan now fixes
it.

Two refinements were applied. The rationale now says that staleness is
the commit check's job and the window only separates the launcher's own
stamp from other timestamp-shaped bytes; the two checks run together in
one function. A Rust test now pins that no other embedded key holds a
timestamp, since one at HEAD's commit time would always lie inside the
window.

### Changes made to the plan

- 5.1 and 5.1b rewritten:
  - **Shared domain module.** A new `tasks/shared/launcher_build_stamp.py`
    holds one `BUILD_TIMESTAMP` pattern (the bytes form derived from it),
    `parse_build_timestamp` (skipping invalid-calendar matches) and
    `BuildWindow` (aware bounds only, `admits`, `earliest`/`latest`). It
    also holds `LauncherVersionReport`, with a named timeout, no job
    tokens and its own `ACCELERATOR_CACHE_DIR`.
  - **One release verification.** `tasks/release.py` gains
    `_verify_staged_launchers`, called by both prepare tasks. It builds
    the window after the cross-compile from `git.head_commit_time` and an
    aware `_now()`. A call-log test pins that order.
  - **Window and messages.** The host check holds `built` to the same
    window. Refusals name the stamps found and mention
    `SOURCE_DATE_EPOCH`. Each check prints a success line.
  - **Commit time.** `git.head_commit_time` uses `git log -1
    --no-show-signature`.
  - **Launcher stamp.** A `greppable` helper in `build_metadata.rs`
    replaces the moved comment. New Rust tests pin the stamp's shape and
    uniqueness and pass a present value through `greppable`.
  - **New test cases.** Window edges, fraction widths, packed bytes and
    invalid-calendar matches are now tested.
- 5.6 rewritten:
  - **Shared predicate.** `_carries_test_loopback_marker` replaces
    exception-as-boolean.
  - **Extracted helper.** `_prove_scan_sees_cross_compiled_canary` holds
    the per-triple build and proof, with `_assert_magic_bytes` on the
    canary and a success line.
  - **Named constants.** `shipped_cli_cross_compile` is named for the
    fidelity check, and `CANARY_CROSS_TARGET_DIR` moves into
    `tasks/shared/paths.py`.
  - **New tests.** Added cases for a missing canary and a wrong-format
    canary. The fidelity `--config` case is restated.
- Key Discoveries justifies `--config` on `rust_cache_rules.py`'s intent:
  the canary has its own target dir, and its only units are workspace
  members, which rust-cache prunes.
- Phase 5 overview: the manual Apple silicon run, now with a recorded
  clean toolchain environment and the canaries' `-C debug-assertions=on`,
  is a merge precondition of whichever pull request first puts 5.1 or
  5.1b on the release path.
- Prediction: 8–40 s, with the parts' sum stated, in the plan and the
  ledger's design note. The falsifier is now the added work's own
  duration in the first three post-merge prereleases; the 8-run median
  comparison stays as a coarse check.
- 5.5 adds RELEASING.md and completes the README list. Migration Notes
  add a revert unit per check, with the symptom that points to it, and
  the recovery for a refusal in the post-stable prerelease.
- Plan hygiene: Phase 2 deviations for the superseded Phase 1 items and
  the decision numbering; D8's anchor fixed; Phase 7 step 1 names 5.1
  and 5.1b; the Phase 5 filters cover every new test class.

### For the user's decision (not applied)

- **Extending `rust_cache_rules.py` to `--config profile.*`.** The rule's
  regex scans only environment assignments, so a `--config profile.*`
  passed to cargo from `tasks/` escapes it today. Extending the rule to
  flag `--config profile.` in `tasks/`, with a named exception for the
  canary cross-compile, would close the loophole for future code. It is
  a new guardrail beyond this item's scope, so the plan only justifies
  the one use.

## Re-Review (Pass 4) — 2026-12-26

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Correctness / Test Coverage / Portability**: The window's "now" is
  unpinned — Resolved. The clock is aware, read inside
  `_verify_staged_launchers` after the cross-compile, and pinned by the
  call-log test. Naive bounds are refused.
- 🟡 **Correctness**: The 10–40 s falsifier cannot be judged against a
  72-minute median — Partially resolved, then fixed. The log-read
  falsifier could not see the 0–15 s share inside the shipped
  cross-compiles. It now covers only the separately timed work, against
  22 s, and the in-build share is measured once with `--timings`.
- 🟡 **Safety**: Real-binary proof gated on the wrong pull request —
  Resolved.
- 🟡 **Code Quality**: Duplicated prepare tail — Resolved.
- 🟡 **Code Quality / Standards**: Two regexes; the host check had no
  window — Resolved.
- 🟡 **Standards**: `--config` framed as a loophole — Resolved.
- 🟡 **Standards**: RELEASING.md not updated — Resolved.
- 🔵 **Correctness**: The window does not catch staleness — Resolved.
- 🔵 **Safety**: No post-stable recovery — Partially resolved, then
  fixed. The recovery now says the docs build and deploy (which need
  `release`) must be run by hand, and that a refusal recurring on the
  next push means removing the check first.
- 🔵 **Safety**: Revert path for 5.1 and 5.1b — Partially resolved, then
  fixed. A commit revert would not apply cleanly once later steps build
  on it, so the recovery unit is now each check's one call.
- 🔵 **Safety / Code Quality / Test Coverage**: Exception-as-boolean; a
  missing canary — Resolved.
- 🔵 All other pass-3 minor findings (refusal messages, module placement,
  `greppable`, loop extraction, test cases, portability records, plan
  hygiene) — Resolved.

### New Issues Introduced (all fixed in this pass)

- 🟡 **Test Coverage / Code Quality**: Stubbing the whole canary proof in
  `staging_nothing` would hide the canary argv from 5.6 step 2's test.
  The fixture now stubs `_carries_test_loopback_marker` instead, and step
  3 overrides it to false.
- 🔵 **Test Coverage**: 5.6's real-binary evidence was tied to a manual
  run that could precede the canary. The gate change's pull request now
  carries its own manual cross-compile as a merge precondition.
- 🔵 **Test Coverage**: Filters missed `TestAssertNoTestLoopback`, the
  clock test and an unnamed Rust test. They are now named and filtered
  (`TestUtcNow`, `greppable_passes_a_present_value_through`).
- 🔵 **Standards**: The plan hand-listed the job tokens and re-implemented
  `utc_now`. It now uses `JOB_TOKEN_VARIABLES`, and `utc_now` moves into
  `tasks/shared/clock.py`.
- 🔵 **Portability**: The `version` run inherited start-up-steering
  `ACCELERATOR_*` variables. It now removes the four that the launcher's
  own hermetic tests remove.
- 🔵 **Standards**: The Python `TEST_LOOPBACK_MARKER` holds only the
  suffix. It is renamed `TEST_LOOPBACK_MARKER_SUFFIX`.
- 🔵 **Standards**: The guarded-property table and the ledger's design
  note still described the canary proof as `_assert_no_test_loopback`
  rejecting it, and the window without its skew allowance. Both are
  reworded.
- 🔵 **Code Quality**: The refusal hint blamed `VERGEN_IDEMPOTENT` even
  for out-of-window stamps. `stamp_refusal_cause` now names the cause
  for each case, and `BuildWindow.__str__` renders the bounds once.
- 🔵 **Standards**: Unit tests for the new shared modules now sit under
  `tests/unit/tasks/shared/`. The post-stable recovery is placed in
  RELEASING.md's post-stable paragraph.

### Assessment

The amended plan implements the user's decisions soundly. Every new
release-path check fails closed before signing. Each check's behaviour
is test-first, and the parts no unit test can see (the optimiser, the
`zigbuild` link) are covered by recorded manual runs, each a merge
precondition. The plan now gives both prediction and falsifier in terms
it can actually observe. The four-launcher window is sound, as judged in
pass 3. The one pass-4 major, a TDD contradiction, is fixed in the plan,
with no open finding above minor. The plan is ready for Phase 3's
remaining steps and implementation. One item awaits the user's decision:
extending `rust_cache_rules.py` to `--config profile.*` (pass 3).

## Re-Review (Pass 5) — 2026-12-26: the `--config` amendment (5.6a)

**Verdict:** REVISE

Lenses: correctness, test-coverage, code-quality, architecture,
standards. Scope: commit `e17dba01`, which adds step 5.6a (the cache rule
widened to `--config` profile overrides, with the cross-compiled
canary's as its one named exception), 5.6 step 4b, 5.3's note, D13–D17
and the Phase 4 updates. The user's decision to widen the rule, and the
choice to fail closed on an unreadable value, were taken as given.

The amendment's model is sound: a scanner beside the existing ones, a
fail-closed policy, and an exception that checks its own conditions and
admits one use. As written, though, it would not have gone green once
5.6 landed, and it left the scanner's reading of shared AST nodes
unspecified, so a faithful implementation could refuse today's
`tasks/measure.py`.

### Findings

#### Critical

- 🔴 **Correctness / Test Coverage**: Copied-repository fixtures lose
  `cli/`, so the exception stops holding once 5.6 lands.
  **Location**: 5.6a TDD steps 2 and 4, 5.6 step 4b.
  `_copied_repository` copies only `tasks/` and `mise.toml`, while
  `holds` reads the canary's and the seam's manifests. Once the
  canary's override is in `tasks/build.py`, every copied-repository
  fixture would also report `PROFILE_OVERRIDE_IN_TASK`, or raise.

#### Major

- 🟡 **Correctness / Test Coverage / Architecture**: The string form and
  the tuple form overlap on the same nodes. **Location**: 5.6a scanner
  forms, 5.3. A bare `"--config"` element, read again as a string, is a
  trailing `--config` and so unreadable. That refuses `measure.py`'s
  two `jj` lists, the canary's own tuple and 5.3's membership test, and
  it double-counts `"--config=..."` elements.
- 🟡 **Correctness**: The "environment assignment beside the canary's
  command" fixture becomes a second use after 5.6. **Location**: 5.6a
  step 4.
- 🟡 **Test Coverage / Architecture**: Step 1's `cargo`-led forms,
  reused as step 2 fixtures, also trip `CARGO_CALL_OUTSIDE_HELPER`.
  **Location**: 5.6a step 2.
- 🟡 **Test Coverage / Correctness / Architecture**: The exception never
  checked that the canary is the only package selected (no fixture
  fails without the `-p` condition; `--workspace` or an extra `-p` is
  admitted). **Location**: 5.6a `covers`.
- 🟡 **Test Coverage**: The `{ workspace = true }` form (cli/'s
  convention for third-party crates), git dependencies and renamed path
  dependencies were not among step 3's cases. **Location**: 5.6a step 3.
- 🟡 **Architecture**: The rule covers only `profile`, not the `--config`
  forms of the other refused settings (`build.rustflags`,
  `target.<triple>.rustflags`, `build.incremental`, `build.target`).
  **Location**: 5.6a, What We're NOT Doing.
- 🟡 **Code Quality / Architecture**: The exception matches unparsed
  source text (`target_dir="str(CANARY_CROSS_TARGET_DIR)"`) in a tuple
  that mixes literals, `{}` and source. **Location**: 5.6a
  `ConfigOverride.command`.
- 🟡 **Standards**: `MARKER_INFIXES` is named in the wrong place and
  under the wrong name. PR #347 moved it to `_LOOPBACK_MARKER_INFIXES`
  on `DevBinary`. **Location**: Phase 4 Deviations, 5.2, D14.

#### Minor

- 🔵 **Correctness**: How a tuple's f-string value element is read was
  unspecified, though `measure.py` relies on it. Tokenising failure
  (unbalanced quotes) had no fallback.
- 🔵 **Test Coverage**: Wholly interpolated values, TOML key spellings
  (single-quoted, spaced dots, inline table, `profiler`) and exact
  one-override assertions were missing. Step 3's entry point was
  unnamed. A step 2 fixture targeted `shipped_cli_cross_compile`,
  which 5.6 introduces.
- 🔵 **Architecture**: "No other command shares the target dir" was
  called checked but is not. 5.6a does not need 5.2 and could merge on
  its own.
- 🔵 **Code Quality**: Three-way value kind hidden behind `None` and a
  sentinel; the admit decision split over three places; `holds`,
  `override` and `passes` named vaguely; profile policy placed in the
  scanner; a fourth dependency-table walker; an unreadable finding's
  cause not named.
- 🔵 **Standards**: `4b.` does not render as a list item. A class named
  `…Exception` is not an exception. The decision-count bullet was out
  of date. There was a one-off "Docs:" label.

#### Suggestions

- 🔵 **Standards**: The `(PR #347)` suffixes in D14–D17.
- 🔵 **Architecture**: Verify that rust-cache prunes the nested
  `canary-cross` dir.
- 🔵 **Code Quality**: Asymmetric shapes for the two exception sets.

### Changes made

- 5.6a step 4 (new): `_copied_repository` copies `cli/Cargo.toml` and
  every `cli/*/Cargo.toml`. A missing manifest does not hold and never
  raises. 5.6 step 5 asserts that every `RULE_FIXTURES` case stays green
  with the canary's override in place.
- The scanner reads each string node once: as an element when it sits
  in an argument tuple or list, never as an f-string part. A bare
  `--config` or `--config=` string outside a list names the flag and is
  no override. Only strings with a `--config` word are tokenised, with
  a whitespace fallback. A tuple's f-string value is read as text with
  `{}`.
- Values are classified once as `TomlSetting | ConfigFilePath |
  UnreadableValue`, and an interpolation's place decides which. Command
  words are typed (`LiteralWord`, `InterpolatedWord`, `SourceWord`).
  `_may_set_profile` moves to the rule module.
- `ProfileOverrideException` is renamed `AdmittedProfileOverride`
  (fields `setting`, `package`, `target_dir_expression`). One `admits`
  method holds every condition, including single use. `covers` requires
  the canary to be the only selected package and refuses `--workspace`
  and `--all`. The opaque `*shipped.arguments` is trusted on 5.6 step
  2's pin.
- `_compiles_only_workspace_members` refuses `{ workspace = true }`,
  registry and git dependencies, out-of-workspace paths and missing
  manifests. It resolves renamed paths and shares D17's dependency
  reader.
- The step 2 fixtures use `CargoCommand`-shaped arguments and add the
  other-package, extra-package, `--workspace` and non-adjacent `-p`
  cases. The shipped-command fixture no longer names
  `shipped_cli_cross_compile`. The env-form fixture carries no
  `--config`. Step 3 asserts on a public `profile_override_findings`.
- Step 1 gains the missing unreadable forms, the TOML spellings,
  `profiler`, 5.3's membership and prefix tests, and exact
  one-override assertions. 5.3's note names the forms the scan reads as
  no override.
- Key Discoveries now separates checked conditions from the unchecked,
  non-load-bearing "no other command shares the target dir". The
  overview says 5.6a needs none of 5.2–5.5 and may merge on its own
  before 5.6.
- What We're NOT Doing names the non-profile `--config` keys as an
  open gap for the user, and the README paragraph says so.
- `MARKER_INFIXES` is replaced by `_LOOPBACK_MARKER_INFIXES` /
  `DevBinary.loopback_marker_infix` in the Phase 4 Deviations, 5.2 and
  D14. The decision-count bullet covers decision 11 / D13.
- 5.6 `4b.` becomes step 5 (Green 6, Refactor 7), and the Migration
  Notes and D13 references are updated. The "Docs:" label is removed.
  D13's cost names the tool-agnostic scope.
- Not applied: the `(PR #347)` suffixes, which record where the evidence
  lives until #347 merges; the rust-cache nested-prune check, which
  earlier passes accepted and the cache argument does not hinge on; and
  the symmetric exception shapes, kept apart on purpose (step 7 says
  why).

## Re-Review (Pass 6) — 2026-12-26

**Verdict:** COMMENT

Lenses: correctness and test-coverage (one reviewer), then architecture,
code-quality and standards (another), followed by a narrow correctness
and test-coverage check of the last edits.

### Previously Identified Issues

- 🔴 **Correctness / Test Coverage**: Copied-repository fixtures lose
  `cli/`. Partially resolved, then fixed: the first fix copied
  `cli/*/Cargo.toml`, which misses the nested `visualiser/server`
  member that the shared reader loads. The copy now carries every
  manifest `cli_member_manifests` names, and a test pins each one.
- 🟡 **Correctness / Test Coverage / Architecture**: String and tuple
  forms overlap — Resolved.
- 🟡 **Correctness**: Env-form fixture becomes a second use — Resolved.
- 🟡 **Test Coverage / Architecture**: `cargo`-led step 2 fixtures trip
  the cargo-helper rule — Resolved.
- 🟡 **Test Coverage / Correctness / Architecture**: Only-package check
  — Resolved. The `--package=`, `-p<name>` and trailing `-p` spellings
  now never match, and `--all`, `--package` and `-paccelerator` have
  fixtures.
- 🟡 **Test Coverage**: `{ workspace = true }`, git and renamed path
  dependencies — Resolved. Out-of-workspace and non-member paths were
  added.
- 🟡 **Architecture**: Non-profile `--config` keys — Resolved as a
  recorded gap for the user (What We're NOT Doing, README).
- 🟡 **Code Quality / Architecture**: Source-text matching — Resolved
  (typed `CommandWords`, `target_dir_expression`).
- 🟡 **Standards**: `MARKER_INFIXES` — Partially resolved, then fixed.
  5.2, D14 and the Phase 4 Deviations now describe the seamed set as
  the `DevBinary`s carrying `loopback_marker_infix` (`LAUNCHER`, plus
  the four in `_LOOPBACK_MARKER_INFIXES`).
- 🔵 All pass-5 minors — Resolved. The pass-5 plan to rename
  `NAMED_EXCEPTIONS` was dropped once its motive (pairing with
  `PROFILE_OVERRIDE_EXCEPTIONS`) went away.

### New Issues Introduced (all fixed in this pass)

- 🟡 **Correctness**: The new call-positional form read
  `argument.startswith("--config=")`, the prefix test 5.3 prescribes, as
  an unreadable override. The call form now needs a positional value
  after `--config` (or a non-empty `--config=<value>`). A bare
  `--config`/`--config=` with no positional after it names the flag
  (`startswith`, `index`), and other positional strings are still read
  as command strings, so `c.run("<tool> --config …")` is read.
- 🔵 **Correctness**: 5.3's note missed forms the scan reads as
  unreadable. It now forbids the flag as a tuple or list element and as
  a string's last word.
- 🔵 **Correctness**: Positional `--config` in a call was skipped. It is
  now read, with a step 1 case.
- 🔵 **Correctness**: `CommandWords` lacked a prefix query. It gains
  `words_starting`. Step 1 no longer names rule-module functions.
- 🔵 **Correctness**: The dependency walk could loop on a dev-dependency
  cycle. It now visits each member once, with a step 3 case.
- 🔵 **Code Quality**: Prose mixed "exception" and "admitted override".
  The overview, 5.5, 5.6a step 4 and the README paragraph now use
  "admitted override". `covers` compares the setting's text, not a
  rebuilt `TomlSetting`. "Two uses" is reworded to "two commands it
  covers".
- 🔵 **Architecture**: Cargo selection semantics moved into the rule
  module (`_selected_packages`, `_selects_every_member`). `CommandWords`
  answers plain word queries only.
- 🔵 **Standards**: The direct test of private `_may_set_profile` was
  dropped in favour of a config-file-path fixture through the rule.
  Edited lines were reflowed to 80 columns. "The code below" became
  "step 6's code". D17 records the dependency reader shared via
  `tests/unit/tasks/cargo_manifests.py`.

### Assessment

The amendment now implements the user's decision soundly and testably.
The scanner reads each node once, in one form, and finds no false
positive on today's `tasks/` code (`measure.py`'s `jj` overrides are
table `git`, and the Playwright value is a config file path). Every
condition of the one admitted override is checked in `admits`, and each
has a fixture that fails without it. The copied-repository fixtures
stay green once 5.6 lands. 5.6a needs none of 5.2–5.5 and may merge on
its own, as long as it lands before 5.6, whose step 5 binds the admitted
override to its one use. No finding above minor is open.

Left for the user:

- Whether to also refuse the `--config` forms of the other fingerprinted
  settings (`build.rustflags`, `build.rustdocflags`,
  `target.<triple>.rustflags`, `build.incremental`, `build.target`).
  This would be a further widening and is recorded as a gap.
- Accepted cost of failing closed: the scan reads `--config` for every
  tool, so a `jj` or `playwright` call with an unreadable value is
  refused too.

Not applied (suggestions): the `(PR #347)` suffixes in D14–D17, and a
check that rust-cache prunes the nested `canary-cross` dir (the cache
argument does not depend on it).
