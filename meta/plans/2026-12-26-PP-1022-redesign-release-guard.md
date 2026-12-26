---
type: "plan"
id: "2026-12-26-PP-1022-redesign-release-guard"
title: "Redesign Release-Guard as a Test-Loopback Canary Implementation Plan"
date: "2026-12-26T19:30:21+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:PP-1022"
parent: "work-item:PP-1022"
derived_from: ["codebase-research:2026-12-25-PP-1022-release-guard-redesign-candidates"]
relates_to: ["work-item:PP-1043", "work-item:PP-1063", "work-item:PP-1014", "work-item:PP-1049", "work-item:PP-1046", "work-item:PP-1039", "work-item:PP-1065", "work-item:PP-1031", "work-item:PP-1021", "work-item:PP-1041", "codebase-research:2026-12-16-PP-1014-ci-pipeline-speed", "plan:2026-12-23-PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class"]
tags: ["build-system", "ci", "performance", "release-guard", "gate-change", "test-loopback"]
revision: "9ee37e7ae958158aba7ef9d89c7fda4cb134c7cd"
repository: "accelerator"
last_updated: "2026-12-26T19:30:21+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Redesign Release-Guard as a Test-Loopback Canary Implementation Plan

## Overview

`test:integration:release-guard` spends most of its time compiling the
workspace crates behind five release binaries, twice, to prove four
release-safety properties about a byte scan, a compile guard and the
launcher's release stamp. This plan replaces the two full release builds
with a tiny **test-loopback canary** that carries the marker through a new
**shared seam crate**, keeps the existing release `cargo check` exactly as
it is, moves the launcher's build-stamp check onto the release path, and
proves the runner-cost saving under PP-1063's decision rule on both OSes.

The work is ordered by PP-1022's Requirement 4: the **design note** first
(drafted from E1's complete ubuntu verdict and its provisional macOS
figures), then the user's approval, then the fresh baseline and the
prediction, then the test-driven implementation, then the experiment, then
the pull request. The design recommended here is the agent's; the user
decides it at the approval point, and a different decision sends the plan
back to Phase 2 (see "If the user chooses otherwise").

## Current State Analysis

Read on `main` at `91e5575f` (PR #345). The `release-guard` workspace sits
on PP-1022's work-item chain, which is not yet on `main`; Phase 1 rebases
it first.

- **The lane.** `mise.toml` declares `test:integration:release-guard`
  (`invoke test.integration.release-guard`, `tasks/test/integration.py`),
  a member of `test:integration` and so of `test` and `default`. It runs
  `uv run pytest tests/integration/release_guard -v`, inside
  `test-integration` on `ubuntu-latest` and `macos-latest`
  (`.github/workflows/main.yml`, the `test-integration` job). Its target
  dir is `cli/target/release-guard`, cached only by that job's
  rust-cache step.
- **The 16 tests** (`tests/integration/release_guard/test_release_guard.py`):
  - property 1, `test_a_release_binary_built_with_test_loopback_is_rejected[×5]`;
  - property 2, `test_a_default_release_binary_passes_the_loopback_guard[×5]`;
  - property 4, `test_a_release_launcher_reports_its_commit_and_build_time`,
    which under `VERGEN_IDEMPOTENT=1` sees `built:
    VERGEN_IDEMPOTENT_OUTPUT`, so it proves the stamping is wired, not a
    real timestamp;
  - property 3, `test_a_release_build_with_test_loopback_does_not_compile[×5]`,
    one `cargo check --release --keep-going` over the five binaries with
    `CARGO_PROFILE_RELEASE_DEBUG_ASSERTIONS=false`.
- **The seam is copied, not shared.** Each of `cli/launcher`,
  `cli/jira-cli`, `cli/linear-cli`, `cli/research-cli` and
  `cli/shortcut-cli` repeats in `src/main.rs` the
  `#[cfg(all(feature = "test-loopback", not(debug_assertions)))]
  compile_error!`, a `const TEST_LOOPBACK_MARKER: &str =
  "ACCELERATOR_<NAME>_TEST_LOOPBACK_MARKER"` and a
  `std::hint::black_box(TEST_LOOPBACK_MARKER)` at the top of `main`. The
  launcher also reads the marker in a `tracing::warn!`.
- **The real scan.** `_assert_no_test_loopback` (`tasks/build.py`) scans
  every `_CLI_RELEASE_BINARIES` entry on all four triples inside
  `cli_cross_compile`, which `prerelease_prepare` and `release_prepare`
  (`tasks/release.py`) call. This plan leaves it untouched.
- **Property 4 on the release path.** `assert_staged_launchers_built_from`
  greps each staged launcher for the release version and commit, and
  `tests/unit/tasks/test_build.py::TestAssertStagedLaunchersBuiltFrom::test_raises_when_a_launcher_lacks_the_head_commit`
  already shows it failing on a staged launcher missing only its commit.
  Nothing outside release-guard checks the build timestamp.
- **The release profile** is `strip = true` alone (`cli/Cargo.toml`), with
  no `[profile.release.package.*]`, no `.cargo/config.toml` and no
  `CARGO_PROFILE_RELEASE_*` on the prerelease path;
  `tests/unit/tasks/rust_cache_rules.py` forbids `tasks/` and `mise.toml`
  from setting `CARGO_PROFILE_*`.
- **The prerelease** (`main.yml`, job `prerelease`, `runs-on:
  macos-latest`) needs `test-integration` among 14 jobs, has no
  `always()`, and runs `prerelease:prepare`, `prerelease:sign`,
  attestation and `prerelease:finalise` as ordered steps, so a failing
  prepare step stops the publish. `host_platform()`
  (`tasks/shared/targets.py`) resolves the runner's platform alias, which
  is `darwin-arm64` there.
- **Calibration.** `SPEED_GROUPING_TASK`
  (`tasks/shared/ci_timing/speed_calibration.py`) groups calibration
  repetitions by release-guard's `Finished in` figure; placing a run in a
  class reads only the probe.
- **The harness** judges one job (`--job`) and one figure; a design that
  stays inside `test-integration` is judged today with `--job
  test-integration`.

### E1's figures after #335 (PP-1043)

- **ubuntu, complete.** `e1-release-guard-ubuntu-without-lane` was
  accepted in both runner speed classes: `test-integration` 342→239 s in
  the fast class (−103 s, −30%) and 427→297 s in the slow class (−130 s,
  −30%). The diagnostics slug `e1-release-guard-ubuntu-2` shows the two
  builds are about 95% of the lane, third-party crates restore warm with
  none compiled, and the binaries' own phase is 4–8% of the lane: the
  time goes to recompiling the workspace crates the five binaries depend
  on, which a canary depending only on the seam crate never compiles.
- **macOS, provisional** (3 baseline and 2 candidate runs, below the
  5-per-arm rule): release-guard's median is about 617 s, about 87% of
  the 706 s integration job, and the builds are 97–98% of the lane.
- **macOS confirmation re-run.** A new slug (for example
  `e1-release-guard-macos-6`) runs in parallel with this plan, on the
  user's decision. The design note is drafted without it, marked
  provisional for macOS, and updated with its figures and run IDs when it
  lands; the user approves the final note.
- **Probe precision.** Until the probe-precision follow-up of
  `draft-g3rqsw` lands, the speed classes cannot reliably judge
  differences under about 10%. PP-1022 does not wait for it, on the
  user's decision; the design note says so.

## Desired End State

- `test:integration:release-guard` still runs in `test-integration` on
  both OSes, under the same name, task, target dir and cache entry, but
  builds only the canary (twice: with and without `test-loopback`), runs
  the canary's fidelity check, and keeps the five-crate release check
  exactly as before.
- All five seamed binaries and the canary take the seam from
  `cli/test-loopback-seam`; no seamed binary's `main.rs` defines its own
  marker `const`.
- `prerelease:prepare` and `release:prepare` refuse to continue when the
  staged host launcher does not report a release build timestamp.
- Every guarded property is checked on every path to a release, mapped in
  the ledger's Gate change entry; the design note, the fresh baseline, the
  prediction and the experiment verdicts are in the ledger; the pull
  request carries the same design and the user's approval.
- `mise run` exits 0.

Verify by: the experiment iterations accepted on both OSes; the fixture
tests named under Testing Strategy all failing on their violating
fixtures; `measure:check-coverage` over named post-change runs reporting
nothing unaccounted for; and a named post-change run per OS showing the
rewritten lane passing.

### Key Discoveries

- A `macro_rules!` exported by the seam crate keeps `compile_error!` and
  the `cfg(feature = "test-loopback")` gates evaluated in each calling
  crate, so the seam is defined once and still guarded per crate.
- The five-crate release check is already 3.8–6.0 s on ubuntu and
  5.8–11.4 s on macOS; it can stay exactly as before, which exempts it from
  new violating fixtures.
- The commit half of property 4 already has its failing-fixture test on
  the release path; only the build-stamp half needs a new check.
- Because the lane keeps its name and stays in `test-integration`, no
  harness change, no new job, no cache key, no `ci-passed` or ruleset
  change, and no `default` change are needed.

## What We're NOT Doing

- No new CI job, so no harness change, no extra concurrent macOS job, and
  no `RUST_CACHE_JOBS` change; candidate (d) and (b) plus (d) are
  rejected in the design note.
- No change to `_assert_no_test_loopback`, the set it scans, or
  `cli_cross_compile`.
- No change to `runtime-pin-guard.yml`, and no release job is dispatched,
  approved or run by this work.
- No calibration change: the lane keeps its name, so
  `SPEED_GROUPING_TASK` still finds its figure; moving the grouping to a
  compile-heavy figure is a sibling item (Phase 2).
- No probe-precision work (`draft-g3rqsw`'s follow-up).
- Keeping any of E1's diagnostics.
- `--save-caches` on any experiment push.

## Implementation Approach

The recommended design, per OS, is **(b) on both OSes, delivered
together**:

| Guarded property | Check after the change | Where it runs |
|---|---|---|
| 1. Scan sees the marker | canary built with `test-loopback`, release profile, debug assertions on, fails `_assert_no_test_loopback` | release-guard lane, `test-integration`, both OSes, PR and `main` (in `prerelease`'s needs) |
| 2. Clean build passes the scan | canary built without `test-loopback` passes the scan; the prerelease scan over every shipped artefact stays | the same lane; `prerelease`/`release` jobs |
| 3. The seam cannot ship | the existing `cargo check --release --keep-going` over the five seamed binaries, exactly as before | the same lane |
| 4. Release stamping, commit half | `assert_staged_launchers_built_from` | `prerelease:prepare`, `release:prepare` |
| 4. Release stamping, build-stamp half | new `assert_host_launcher_carries_build_stamp` | `prerelease:prepare`, `release:prepare` |

The canary is faithful by construction (it takes the seam from the shared
crate and inherits the workspace release profile) and by check (a
fidelity check resolves the canary's effective release profile and the
seamed binaries' as the prerelease builds them, from the same sources,
and refuses any difference).

Property 4 leaves pull requests: today's pull-request check only sees the
idempotent placeholder, while the new release-path check sees the real
timestamp of a shipped launcher before it is published. That move is
part of the gate change the user approves.

Rejected, with the reasons the design note records:

- **(d)** adds a job that would run the whole lane beside nothing,
  repeating set-up, so its runner cost exceeds today's on both OSes; it
  needs a harness change and an extra concurrent macOS job.
- **(e)** moves the full lane to `main` and nightly: a move, not a cut,
  of macOS runner-seconds, and `main` is a path to a release whose
  prerelease would wait on it.
- **(f)** leaves property 1 with no check on a real release binary; the
  unit test scans synthetic bytes only.
- **No change** is rejected on both OSes because the without-lane arms
  bound the saving well above 0 s.

## Phase 1: Draft the design note (provisional for macOS)

### Overview

Write the design note into the Notes of the first ledger iteration, as a
list, every decision and its reason one item, with the macOS figures
marked provisional. Ledger-only; mergeable on its own.

### Changes Required

#### 1. Rebase onto `main`

`jj --config snapshot.max-new-file-size=32MiB rebase -b @ -d main`, so the
plan works against the code PR #342–#345 left, and confirm the
work item and research still read as they did.

#### 2. Restore-state re-check

Read release-guard's cache restore state in one recent post-#335 `main` or
pull-request run with `mise run measure:ci-run -- <run-id>`: full match or
not, and the third-party units compiled in the lane. Record the run ID.

#### 3. The ledger iterations

**File**: `meta/measurements/PP-1014-experiment-ledger.md`
**Changes**: under `## Iterations`, add from the Iteration template:

- `#### release-guard-canary-ubuntu: replace release-guard's builds with a test-loopback canary`
  whose Notes hold the design note;
- `#### release-guard-canary-macos: ...` whose Notes point to the ubuntu
  iteration's design note by slug.

Fields not yet known read `pending`. The design note's items:

- the chosen design per OS ((b) on both, delivered together), each a
  recommendation awaiting the user's dated decision;
- the three answers per OS (where the time goes, runner cost, effect on the
  integration job) with E1's slugs and run IDs; macOS answers marked
  `provisional (3 baseline, 2 candidate runs)`;
- the guarded-property table above, with property 4's build-stamp half
  under (b) and (f) stated explicitly;
- the predicted saving per OS: derivation method and provisional range
  (Phase 3 finalises it), defined as
  `saving = (baseline job median − without-lane job median) − canary lane
  residual`, the residual bounded from above by the lane's non-build share
  in E1's diagnostics (which contains the release check and pytest
  start-up) plus the canary's two builds and the fidelity check, measured
  locally in Phase 5 and doubled; provisional ubuntu range from E1's arms,
  about 70–125 s per run;
- the merge-to-prerelease change: 0–15 s, from compiling the canary and
  seam crate in each of the four cross-compiles and running the host
  launcher's `version` once, read with PP-1046's figures;
- the macOS runner-seconds the design adds on `main` or nightly: none
  beyond the canary compile inside `prerelease`, already counted above;
- calibration: the lane keeps its name, so `SPEED_GROUPING_TASK` and the
  committed ubuntu classes keep working; `speed-calibration-ubuntu-2`
  still classifies post-#335 runs, shown by
  `e1-release-guard-ubuntu-without-lane` being judged in both classes; the
  calibration's classifying part is named from the toml; a future
  calibration would group on a figure that no longer measures a compile,
  so a sibling item moves the grouping figure, and no new calibration is
  attempted until it lands;
- each check left exactly as before: the five-crate release check (task
  `test:integration:release-guard`, env
  `CARGO_PROFILE_RELEASE_DEBUG_ASSERTIONS=false` and
  `VERGEN_IDEMPOTENT=1`, target dir `cli/target/release-guard`), the
  prerelease scan, and `assert_staged_launchers_built_from`;
- why each other candidate is rejected;
- the restore-state re-check with its run ID;
- that the speed classes cannot reliably judge differences under about 10%
  until `draft-g3rqsw`'s probe-precision follow-up lands, and that both
  provisional predictions lie above that;
- that the macOS figures are to be replaced by the confirmation re-run's,
  and the rule for revisiting (Phase 3, step 4).

### Success Criteria

#### Automated Verification

- [ ] `mise run check` exits 0 (ledger Markdown only).
- [ ] `mise run test:unit:tasks --filter ledger` passes, if the ledger
      parser's tests read the Iterations section.

#### Manual Verification

- [ ] Every item Requirement 4.1 lists is present or marked `pending`
      with the phase that fills it.
- [ ] Every macOS figure is marked provisional.

---

## Phase 2: The user's approval point

### Overview

Show the design note to the user and record each decision, dated, as an
item of the design note. Nothing after this phase starts before these are
recorded.

### Decisions to record

- The design per OS ((b) on both, or the user's alternative).
- Whether macOS needs its own pull-request release-profile check:
  recommended **yes**, the canary on macOS too, since it costs seconds and
  covers the Mach-O linker and strip path the marker must survive.
- A job of its own: not applicable under (b); recorded as such.
- Property 4's build-stamp half: recommended the release-path host
  launcher check, not a kept release launcher build (which would bring
  back most of the workspace compile (b) removes).
- Delivery order: both OSes in one pull request, so no ubuntu-first
  sibling.
- The harness: no change needed, so neither PP-1064 nor a new item.

### Split rule (once approved)

Raise, with `/create-work-item` under PP-1014, related to PP-1022, each
naming the PP-1022 acceptance criteria it carries for its part:

- **Share the test-loopback seam across the seamed binaries**: the shared
  seam crate, the five binaries moved onto it; blocks PP-1022.
- **Group runner speed calibration on a compile-heavy figure**:
  coordinated with PP-1065; does not block PP-1022, since the lane keeps
  its name and placement reads only the probe.

Name both in the design note.

### If the user chooses otherwise

A different design returns to Phase 1 with that design; the phases below
apply to (b) only. A design adding a job brings in the harness change of
PP-1022's Dependencies before Phase 6.

### Success Criteria

#### Manual Verification

- [ ] Each decision above is in the design note with its date.
- [ ] The sibling items exist and are named in the design note.

---

## Phase 3: Fresh baseline, final macOS figures and the prediction

### Overview

Gather the fresh baseline, finalise the design note with the confirmation
re-run, and record the saving figure, prediction and falsifier per OS.
Ledger-only. Phases 4 and 5 may proceed in parallel with steps 1–3;
step 5 must be complete before Phase 6.

### Steps

1. **Fresh baseline.** Pick at least 8 qualifying full-suite pull-request
   runs per OS on bases after #335 (merged 2026-12-24 as `1bc0f728`).
   Read each with `mise run measure:ci-run -- <run-id>` and record its
   speed class (ubuntu by the committed calibration; macOS as one class),
   release-guard's lane figure, `test-integration`'s duration and the
   critical path with its job. If the ubuntu calibration fails to place
   them, follow the work item's conditional blocker (PP-1063 or a new
   item) and hold ubuntu as one class until re-classified.
2. **Saving figure and expected longest job.** Record in each iteration
   that the saving figure is the baseline side's median `job:test-integration`
   less the candidate side's, within class, in runner-seconds per run, and
   that `test-integration` is the only job under test and the longest
   after the change.
3. **Prediction and falsifier.** Derive the range per OS from E1's
   per-phase figures, the without-lane arms and the fresh baseline, with
   the residual bound of Phase 1 using the canary-lane time measured
   locally in Phase 5. The falsifier is the saving, in the experiment or
   the pull-request comparison, falling below the lower bound in any
   judged class.
4. **Confirmation re-run.** When the macOS re-run's arms are complete (5
   landed per arm), replace the provisional macOS figures with its
   figures and run IDs. The re-run **disagrees** if any of these hold:
   - its without-lane saving's median differs from the provisional by more
     than 10%;
   - the builds fall below 80% of the lane;
   - the recommended macOS design changes as a result.

   On disagreement, return to Phase 2 for macOS. If the re-run stalls, the
   work item's fallback (stall or pause clock, five working days) applies
   and is recorded with its evidence.
5. **Final approval.** The user approves the final note, dated, including
   the prediction per OS.

### Success Criteria

#### Automated Verification

- [ ] `mise run check` exits 0.

#### Manual Verification

- [ ] At least 8 baseline runs per OS, each with run ID, class, lane
      figure, job duration and critical-path job and duration.
- [ ] Saving figure, prediction and falsifier recorded per OS.
- [ ] No provisional macOS figure is left; the user's dated approval of
      the final note is recorded.

---

## Phase 4: Share the test-loopback seam (the sibling item's pull request)

### Overview

Introduce `cli/test-loopback-seam` and move the five binaries onto it,
without changing what any binary does. Merges to `main` before Phase 5's
pull request, under the sibling item.

### Changes Required

#### 1. The seam crate

**File**: `cli/test-loopback-seam/Cargo.toml`, `cli/test-loopback-seam/src/lib.rs`
**Changes**: a library crate registered by the "Registering a library
crate" checklist in `tasks/README.md`: workspace membership and lockfile
sync, inherited fields and `[lints]`, role `technical-library` (with the
row in `_EXPECTED_DECLARATIONS`), a `cli/pup.ron` rule and the
command-runner alternation entry, a probe pair in
`tests/integration/pup/test_import_rule.py`, and an exempt entry in
`tasks/public_api.py` (its surface is one macro).

```rust
#[macro_export]
macro_rules! test_loopback_seam {
    ($binary:literal) => {
        #[cfg(all(feature = "test-loopback", not(debug_assertions)))]
        compile_error!("test-loopback must never be enabled in a release build");

        #[cfg(feature = "test-loopback")]
        const TEST_LOOPBACK_MARKER: &str =
            concat!("ACCELERATOR_", $binary, "_TEST_LOOPBACK_MARKER");

        #[cfg(feature = "test-loopback")]
        fn keep_test_loopback_marker() {
            std::hint::black_box(TEST_LOOPBACK_MARKER);
        }

        #[cfg(not(feature = "test-loopback"))]
        const fn keep_test_loopback_marker() {}
    };
}
```

The explanatory comment each `main.rs` carries today about why the marker
is read moves once onto the macro, since it records a non-obvious
constraint (stripping and LTO drop an unread constant).

#### 2. The five seamed binaries

**Files**: `cli/{launcher,jira-cli,linear-cli,research-cli,shortcut-cli}/src/main.rs` and `Cargo.toml`
**Changes**: depend on `test-loopback-seam`; replace the copied block with
`test_loopback_seam::test_loopback_seam!("<NAME>");` and the `black_box`
in `main` with `keep_test_loopback_marker();`. Each keeps its own
`test-loopback = []` feature.

### TDD sequence

1. **Red**: a unit test in `tests/unit/tasks/` reads the five seamed
   crates (from `tasks/shared/dev_builds.py`'s seamed set) and asserts
   each `main.rs` invokes `test_loopback_seam!` with its marker name and
   defines no `TEST_LOOPBACK_MARKER` const; it fails on today's sources.
2. **Green**: the crate and the five moves above.
3. The existing release-guard lane (unchanged in this phase) is the
   behavioural safety net: its 16 tests must still pass, proving the
   marker survives, the clean build is clean, the guard fires per crate
   and the launcher still stamps.
4. **Refactor**: remove the now-unused imports and comments.

### Success Criteria

#### Automated Verification

- [ ] `mise run test:integration:release-guard` passes unchanged.
- [ ] `mise run test:unit:tasks --filter seam` passes.
- [ ] `mise run cli:check`, `mise run deny:check`, `mise run lint:crate-dependencies:check`
      and `mise run public-api:check` exit 0.
- [ ] `mise run` exits 0.

#### Manual Verification

- [ ] `rg 'const TEST_LOOPBACK_MARKER' cli/*/src/main.rs` finds nothing.

---

## Phase 5: Implement the gate change, test first

### Overview

Four independently mergeable steps, each red, green, refactor. 5.1 is not
a gate change and may merge first; 5.2–5.4 change the lane and form the
gate change.

### 5.1 The build-stamp check on the release path

**File**: `tasks/build.py`, `tasks/release.py`
**Changes**: a named check that runs the staged launcher for
`host_platform()` and refuses one whose `version` report does not carry an
RFC 3339 build timestamp; called in `prerelease_prepare` and
`release_prepare` right after `assert_staged_launchers_built_from`.

```python
_BUILD_TIMESTAMP = re.compile(
    r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?Z"
)


def assert_host_launcher_carries_build_stamp() -> None:
    launcher = cli_binary_path("accelerator", host_platform())
    report = LauncherVersionReport.read(launcher)
    if not _BUILD_TIMESTAMP.fullmatch(report.built):
        raise RuntimeError(
            f"staged launcher {launcher.name} reports no build time "
            f"({report.built!r}); only a release-profile build without "
            "VERGEN_IDEMPOTENT is stamped"
        )
```

`LauncherVersionReport.read` runs `<launcher> version`, fails on a
non-zero exit, and parses its `name: value` lines.

TDD (`tests/unit/tasks/test_build.py`, a fake launcher script staged at the
host platform's path):

1. Red: passes on a launcher reporting a timestamp.
2. Red: fails on `built: unknown`.
3. Red: fails on `built: VERGEN_IDEMPOTENT_OUTPUT`.
4. Red: fails when the launcher exits non-zero.
5. Red: `prerelease_prepare` and `release_prepare` call it after
   `assert_staged_launchers_built_from` (extend the existing ordering test
   in `tests/unit/tasks/test_release.py`, or add one in its style).

### 5.2 The canary crate

**File**: `cli/test-loopback-canary/Cargo.toml`, `cli/test-loopback-canary/src/main.rs`
**Changes**: a workspace binary, never staged (it is absent from
`_CLI_RELEASE_BINARIES`), role `test-support`, exempt in
`tasks/public_api.py`, with `test-loopback = []` and a dependency on
`test-loopback-seam`. If `lint:crate-dependencies:check` refuses that role
for a binary, use the role it admits for a non-shipped binary and record
it in the design note.

```rust
test_loopback_seam::test_loopback_seam!("CANARY");

fn main() {
    keep_test_loopback_marker();
}
```

### 5.3 The fidelity check

**File**: `tests/support/release_fidelity.py`
**Changes**: the domain model the lane uses, kept in test support since
it reads, never sets, `CARGO_PROFILE_*`:

- `ReleaseProfile`: opt-level, LTO, strip, codegen units, debug assertions.
- `effective_release_profile(package, manifest, environment)`: cargo's
  documented precedence, package override over the general profile, and
  config (`CARGO_PROFILE_RELEASE_*`, including
  `CARGO_PROFILE_RELEASE_PACKAGE_<NAME>_*`) over the manifest at each
  level, over cargo's defaults.
- `PrereleaseEnvironment.read(workflow)`: the `CARGO_PROFILE_RELEASE_*`
  the `prerelease` job's workflow, job and `prerelease:prepare` step `env`
  set.
- `GuardReference`: debug assertions on, the one value held.
- `MarkerMechanism.read(seam_source)`: the marker suffix, feature name and
  `compile_error!` condition, read from `cli/test-loopback-seam/src/lib.rs`.
- `canary_fidelity_mismatches(...)`: each attribute in which the canary,
  built with the guard reference and the prerelease environment, differs
  from each seamed package as the prerelease builds it, and any canary
  that defines its own marker or does not invoke the shared seam.

TDD (`tests/integration/release_guard/test_canary_fidelity.py`, fixture
manifests, workflows and seam sources in `tmp_path`, no cargo): one red
test per acceptance-criterion case, each failing first against a stub:

- a canary differing only in opt-level, in LTO, in strip, or in codegen
  units from the prerelease reference;
- a canary with debug assertions off;
- a renamed marker, a renamed feature, a changed `compile_error!`
  condition;
- a canary carrying the marker by its own `const`, not the seam;
- a prerelease `CARGO_PROFILE_RELEASE_*` change the canary's build
  environment does not pick up;
- a seamed-crate-only `[profile.release.package.<name>]` change;
- passes on a matching canary, on a shared `[profile.release]` change, and
  on a prerelease override change applied to both.

### 5.4 The rewritten lane

**File**: `tests/integration/release_guard/test_release_guard.py`
**Changes**: replace `_build_release`, `release_builds` and the property 1,
2 and 4 tests; keep `guarded_release_check` and
`test_a_release_build_with_test_loopback_does_not_compile` byte for byte.

- `canary_builds` fixture: `cargo build --release -v -p
  test-loopback-canary`, with and without its `test-loopback` feature,
  with `CARGO_TARGET_DIR=cli/target/release-guard`, the guard reference
  and the prerelease environment's overrides, capturing the rustc flags.
- `test_a_release_canary_built_with_test_loopback_is_rejected` (property 1).
- `test_a_default_release_canary_passes_the_loopback_guard` (property 2).
- `test_the_canary_is_built_as_the_prerelease_builds_the_seamed_binaries`
  (the fidelity check, live, on the real manifest, workflow and seam).
- `test_the_canary_build_used_the_profile_the_fidelity_check_resolved`:
  the `-C opt-level`, `-C codegen-units`, `-C strip` and
  `-C debug-assertions` flags cargo passed for the canary match
  `effective_release_profile`, so the resolver cannot drift from cargo.

The module docstring keeps only what the code cannot say: why the target
dir is separate and why debug assertions are forced on.

TDD: write the four new tests red against the old fixture, then swap the
fixture; prove property 1's test fails on a byte-patched copy of the
`test-loopback` canary with the marker removed, and property 2's on a copy
of the clean canary with the marker written in (two further tests using
copies, so the fixture cases stay in the lane).

### 5.5 Documentation and the ledger's Gate change entry

- `tasks/README.md` "The test-loopback release guard": describe the
  canary, the shared seam and the fidelity check; drop the "relinks only
  the binaries" sentence.
- Ledger `## Gate changes`: one entry from its template; **Replaced by**
  lists each guarded property's check, its pipelines and jobs, the paths
  to a release (`main.yml`'s `prerelease` and `release`) and the slug
  `release-guard-canary-ubuntu`; **Baseline references replaced** maps
  each removed release-guard test, on both OSes, to its canary test or
  to `test:unit:tasks`' build-stamp test, using the reference text from
  `meta/measurements/PP-1014-baseline-inventory.json`; the other fields
  read `none`.

### Success Criteria

#### Automated Verification

- [ ] `mise run test:unit:tasks --filter build_stamp` passes.
- [ ] `mise run test:integration:release-guard` passes, with the five
      `does_not_compile` cases unchanged.
- [ ] `mise run measure:check-coverage -- --mapping ...` over a local
      reading reports every removed reference as replaced.
- [ ] `mise run check` and then bare `mise run` exit 0.

#### Manual Verification

- [ ] The lane's local wall time is recorded for Phase 3's residual bound.
- [ ] The pull request diff leaves `guarded_release_check`, its test, the
      task definition and the lane's target dir unchanged.

---

## Phase 6: The experiment

### Overview

Prove the saving per OS under PP-1063's rule, only after Phase 3's final
approval and with the prediction pushed in a commit timestamped before the
first run.

### Steps

1. Push the ledger commit holding the design note, saving figure,
   prediction and falsifier (with the user's permission to push).
2. Per OS, through the harness only, never with `--save-caches`:

   ```bash
   mise run ci-experiment:push -- --slug release-guard-canary-ubuntu \
     --base main@origin --candidate <gate-change revision> \
     --job test-integration --os ubuntu-latest
   mise run ci-experiment:push -- --slug release-guard-canary-macos \
     --base main@origin --candidate <gate-change revision> \
     --job test-integration --os macos-latest
   ```

   Exit 75 means a budget limit or runner shortage that clears by
   waiting: wait, then re-run the same push, which resumes.
3. Judge each with `mise run measure:compare-ci -- --baseline ...
   --candidate ... --os <os> [--cpus 3] --figure job:test-integration`,
   and record the critical path per class.
4. Record in each iteration: run IDs per arm, decision, speed classes,
   measured saving against the falsifier, and the restore state of every
   repetition. A shortfall or a regression waits on the user's dated
   decision. If a macOS arm lacks 5 runs per class after five working
   days of the experiment clock, the counts and run IDs go to the user for
   the macOS judging figure.

### Success Criteria

#### Manual Verification

- [ ] Accepted in every judged class on both OSes: candidate median below
      the baseline minimum, no regression, no failing task, no lane test
      count falling once the gate change mappings are applied.
- [ ] The measured saving is at or above the prediction's lower bound.

---

## Phase 7: Pull-request ready

### Steps

1. Rebase on `main` (with the seam sibling merged) and run `mise run fix
   && mise run check`, then bare `mise run` to 0.
2. The pull request description shows the design, the guarded-property
   table, the gate change entry and the experiment verdicts; it lists no
   new task, since none is added.
3. Record in the ledger: the required-checks list from the ruleset (still
   `CI passed`, unchanged), dated; the `needs` chain from `test-integration`
   to `prerelease` and `release` with no `always()`.
4. The pull request waits for the user's approval, as an approving review
   or a dated line in the design note.
5. After merge (follow-through, recorded in the iterations): a named
   post-change run per OS passing the lane; `measure:check-coverage` over
   named post-change pull-request and `main` runs; the last prerelease
   before merge and the first after, by run ID, scanning the same assets;
   the pull-request comparison over the next 8 qualifying runs against the
   8 before; and the merge-to-prerelease comparison over 8 `main` runs
   each side, since `prerelease` changes.

### Success Criteria

#### Automated Verification

- [ ] `mise run` exits 0.

#### Manual Verification

- [ ] The user's approval is recorded before the merge commit.

---

## Testing Strategy

### Unit Tests

- The seam's structural test (Phase 4).
- `assert_host_launcher_carries_build_stamp`: timestamp passes;
  `unknown`, the idempotent placeholder and a failing launcher fail; its
  call order in both prepare tasks.
- The existing `test_raises_when_a_launcher_lacks_the_head_commit` is the
  commit half's failing-fixture test.

### Integration Tests (release-guard lane)

- Properties 1 and 2 on the real canary, plus their violating copies.
- The fidelity cases listed in 5.3, and the live fidelity and rustc-flag
  checks.
- Property 3's five cases, unchanged.

### Manual Testing Steps

1. `mise run test:integration:release-guard` locally, timed.
2. `cargo build --release -p test-loopback-canary --features
   test-loopback` with debug assertions off fails with the guard message.
3. Read a post-merge prerelease log for the build-stamp check passing.

## Performance Considerations

The lane drops from two release builds of the five binaries' workspace
graph to two builds of a two-crate graph plus the unchanged check. The
prerelease gains a canary compile per triple and one `version` run.
`test-integration` stays the only job under test, so runner cost and job
duration are the same figure.

## Migration Notes

- The lane's cache entry and key are unchanged; its directory shrinks
  after the first post-merge `main` save.
- Revert path: revert the gate change pull request; the seam sibling is
  behaviour-preserving and stays.

## References

- Work item: `meta/work/PP-1022-redesign-or-remove-release-guard.md`
- Research: `meta/research/codebase/2026-12-25-PP-1022-release-guard-redesign-candidates.md`
- Ledger: `meta/measurements/PP-1014-experiment-ledger.md`
- E1: `meta/work/PP-1043-run-the-release-guard-timing-experiment-e1.md`
- Decision rule: `meta/work/PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class.md`
- Current lane: `tests/integration/release_guard/test_release_guard.py`
- Release path: `tasks/build.py` (`_assert_no_test_loopback`,
  `assert_staged_launchers_built_from`), `tasks/release.py`
