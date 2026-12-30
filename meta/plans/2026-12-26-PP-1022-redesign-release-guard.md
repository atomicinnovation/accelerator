---
type: "plan"
id: "2026-12-26-PP-1022-redesign-release-guard"
title: "Redesign Release-Guard as a Test-Loopback Canary Implementation Plan"
date: "2026-12-26T19:30:21+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "done"
work_item_id: "work-item:PP-1022"
parent: "work-item:PP-1022"
derived_from: ["codebase-research:2026-12-25-PP-1022-release-guard-redesign-candidates"]
relates_to: ["work-item:PP-1043", "work-item:PP-1063", "work-item:PP-1014", "work-item:PP-1049", "work-item:PP-1046", "work-item:PP-1039", "work-item:PP-1065", "work-item:PP-1031", "work-item:PP-1021", "work-item:PP-1041", "codebase-research:2026-12-16-PP-1014-ci-pipeline-speed", "plan:2026-12-23-PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class"]
tags: ["build-system", "ci", "performance", "release-guard", "gate-change", "test-loopback"]
revision: "9ee37e7ae958158aba7ef9d89c7fda4cb134c7cd"
repository: "accelerator"
last_updated: "2026-12-30T10:53:06+00:00"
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
it is, moves the launcher's build-stamp check onto the release path,
where it observes all four staged launchers, adds to the release path a
scan of the canary cross-compiled by `cargo zigbuild` on each release
triple, and proves the runner-cost saving under PP-1063's decision rule on
both OSes.

The work is ordered by PP-1022's Requirement 4: the **design note** first
(drafted from E1's complete ubuntu verdict and its provisional macOS
figures), then the user's approval, then the fresh baseline and the
prediction, then the test-driven implementation, then the experiment, then
the pull request. The design was the agent's recommendation; the user
decided it on 2026-12-26 (Phase 2), accepting it and adding two release-path
checks the plan had left out, the cross-compiled canary scan and the
four-launcher build-timestamp check.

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
  PP-1075, PP-1076, lands, the speed classes cannot reliably judge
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
- `prerelease:prepare` and `release:prepare` refuse to continue when any
  of the four staged launchers lacks a build timestamp from this build,
  when the staged host launcher's `version` report lacks one, or when
  `_assert_no_test_loopback` does not reject the test-loopback canary
  cross-compiled by `cargo zigbuild` on any of the four release triples.
- The launcher passes its build timestamp through `std::hint::black_box`,
  as it does its commit.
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
- The commit is greppable in every staged launcher only because it passes
  through `std::hint::black_box` (commit `96c76a05`: on
  `x86_64-apple-darwin` the optimiser wrote the SHA as instruction
  immediates, so a correctly stamped launcher was refused). The build
  timestamp needs the same before a grep of all four launchers can rely
  on it.
- A build script that stamped HEAD's commit ran after HEAD existed, so a
  launcher carrying HEAD's commit carries a build timestamp no earlier
  than HEAD's commit time; that window tells the launcher's own stamp
  from any other timestamp in its bytes. Staleness is the commit check's
  job, not the window's: in the post-stable prerelease HEAD is the
  commit `release:finalise` made minutes after `release:prepare`'s
  launchers were stamped, inside the skew allowance, so only
  `assert_staged_launchers_built_from` refuses a leftover launcher there.
  The two checks run together, in one function.
- The cross-compiled test-loopback canary turns debug assertions on with
  `--config profile.release.debug-assertions=true` on its own cargo
  command, never on the shipped cross-compile, whose `--config` the
  fidelity check refuses. To cargo that is the same setting as
  `CARGO_PROFILE_RELEASE_DEBUG_ASSERTIONS`, which
  `tests/unit/tasks/rust_cache_rules.py` refuses in `tasks/` because a
  fingerprinted setting no key input covers makes cached units rebuild.
  That rule reads only environment assignments, so today a `--config`
  that sets a profile key, in any of the forms `tasks/` writes
  (`"--config", "<key>=<value>"` in an argument tuple or list,
  `"--config=<key>=<value>"`, or `--config <key>=<value>` inside a
  command string), escapes it. On the user's decision of 2026-12-26 the
  rule widens to refuse those (5.6a), and the canary's override is its
  one named exception rather than an argument that the use meets the
  rule's intent. The exception's conditions are the reasons it is safe,
  each checked: the override is exactly
  `profile.release.debug-assertions=true`, in a command that selects
  `test-loopback-canary` and no other package and builds into
  `CANARY_CROSS_TARGET_DIR` (`cli/target/canary-cross`), and the canary
  depends on nothing but the seam, which depends on nothing, so every
  unit it compiles is a workspace member that rust-cache prunes before
  saving and no cached unit is ever fingerprinted with it. That no other
  command builds into `cli/target/canary-cross` is true today but not
  checked; the cache argument does not rest on it, since any unit the
  override fingerprints is a pruned workspace member wherever it is
  built.
- Because the lane keeps its name and stays in `test-integration`, no
  harness change, no new job, no cache key, no `ci-passed` or ruleset
  change, and no `default` change are needed.

## What We're NOT Doing

- No new CI job, so no harness change, no extra concurrent macOS job, and
  no `RUST_CACHE_JOBS` change; candidate (d) and (b) plus (d) are
  rejected in the design note.
- No change to what `_assert_no_test_loopback` scans for or over, or to
  how `cli_cross_compile` builds and stages the shipped binaries; its
  marker literal only moves to the module constant
  `TEST_LOOPBACK_MARKER_SUFFIX` so the fidelity check can name it, and its byte test into a predicate
  the canary proof shares. `cli_cross_compile` gains only the
  cross-compiled canary scan (5.6), which stages nothing, and builds
  through the newly named `shipped_cli_cross_compile`, the same command.
- No change to `runtime-pin-guard.yml`, and no release job is dispatched,
  approved or run by this work.
- No calibration change: the lane keeps its name, so
  `SPEED_GROUPING_TASK` still finds its figure; moving the grouping to a
  compile-heavy figure is a sibling item (Phase 2).
- No probe-precision work (PP-1075's follow-up, PP-1076).
- Keeping any of E1's diagnostics.
- `--save-caches` on any experiment push.
- No change to what the cache rule's environment-assignment detection
  reads or refuses; the widened rule (5.6a) adds `--config` profile
  overrides beside it.
- No detection of `--config <path>` naming a cargo config file, whose
  `[profile]` tables cargo would read: no task passes cargo a config
  file, and 5.3's fidelity check refuses any `--config` on the shipped
  cross-compile. No scan of `mise.toml` `run` strings or of `tests/`
  for `--config`: no mise task runs cargo itself (compiling cargo calls
  go through `run_cargo` under `tasks/`, which the cargo-helper rule
  holds), and the rule's scope stays `tasks/`, where the release-guard
  lane's `CARGO_PROFILE_RELEASE_DEBUG_ASSERTIONS` assignments were
  never in it.
- No second exception: the cross-compiled canary's debug assertions are
  the only `--config` profile override the rule admits.

## Implementation Approach

The recommended design, per OS, is **(b) on both OSes, delivered
together**:

| Guarded property | Check after the change | Where it runs |
|---|---|---|
| 1. Scan sees the marker | canary built with `test-loopback`, release profile, debug assertions on, fails `_assert_no_test_loopback` | release-guard lane, `test-integration`, both OSes, PR and `main` (in `prerelease`'s needs) |
| 1. Scan sees the marker, `zigbuild` link path | canary cross-compiled with `test-loopback` by the shipped artefacts' `cargo zigbuild --release --target <triple>`, debug assertions on, in `cli/target/canary-cross`: the scan's marker test (shared with `_assert_no_test_loopback`) must see its marker on each of the four triples, or the cross-compile stops | `cli_cross_compile`, in `prerelease:prepare` and `release:prepare` |
| 2. Clean build passes the scan | canary built without `test-loopback` passes the scan; the prerelease scan over every shipped artefact stays | the same lane; `prerelease`/`release` jobs |
| 3. The seam cannot ship | the existing `cargo check --release --keep-going` over the five seamed binaries, exactly as before | the same lane |
| 4. Release stamping, commit half | `assert_staged_launchers_built_from` | `prerelease:prepare`, `release:prepare` |
| 4. Release stamping, build-stamp half | new `assert_staged_launchers_carry_build_stamp`, grepping each of the four staged launchers for an RFC 3339 build timestamp no earlier than HEAD's commit time less a clock-skew allowance and no later than the check, the timestamp kept greppable by `std::hint::black_box`; and new `assert_host_launcher_carries_build_stamp`, reading the host launcher's `version` report (`darwin-arm64` on today's macOS release runners) and holding its `built` value to the same window | `prerelease:prepare`, `release:prepare` |

The `zigbuild` row's debug assertions come from a `--config` profile
override on the canary's own command, which the widened cache rule
(5.6a) admits as its one named exception, and only while that command
selects the canary alone and builds into its own target dir and the
canary compiles workspace members alone.

The canary is faithful by construction (it takes the seam from the shared
crate and inherits the workspace release profile) and by check (a
fidelity check resolves the canary's effective release profile and the
seamed binaries' as the prerelease and release jobs build them, from the
same sources, refuses any difference, and refuses any profile source it
does not model).

On pull requests properties 1 and 2 are proven on native host builds
(`x86_64-unknown-linux-gnu` with the system linker on ubuntu,
`aarch64-apple-darwin` with Apple's linker on macOS). The shipped
artefacts are linked by `cargo zigbuild` for two musl and two darwin
triples, a path no pull-request check covers, today or after the change.
On the release path property 1 is proven there by the cross-compiled
canary scan and property 2 by the prerelease scan over every shipped
artefact, before anything is signed or published.

Property 4 leaves pull requests: today's pull-request check only sees the
idempotent placeholder, while the new release-path checks see the real
timestamp in every shipped launcher before it is published. That move is
part of the gate change the user approved.

The release path changes (`cli_cross_compile`, `prerelease:prepare`,
`release:prepare`), so after merge the merge-to-prerelease comparison
over 8 `main` runs each side applies, as well as the pull-request
comparison.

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
  under (b) and (f) stated explicitly, its host-launcher-only scope with
  the reason the other three launchers' stamp is inferred, and
  properties 1 and 2 proven on native host builds only, the `zigbuild`
  cross-link path left to the prerelease scan as today;
- the fidelity check's reach: it reads the `prerelease` and `release`
  jobs of `main.yml` and refuses any profile or rustflags source it does
  not model, so its coupling to that workflow's layout is a conscious
  choice; it models committed sources and the lane runner's cargo
  config, not env exported by a `uses:` action nor the release runner's
  machine-level cargo config;
- the predicted saving per OS: derivation method and provisional range
  (Phase 3 finalises it), defined as
  `saving = (baseline job median − without-lane job median) − canary lane
  residual`, the residual bounded from above by the lane's non-build share
  in E1's diagnostics (which contains the release check and pytest
  start-up) plus the canary's two builds and the fidelity check, measured
  locally in Phase 5 with the canary and seam cleaned from the target dir
  (as CI compiles them cold), and doubled; provisional ubuntu range from
  E1's arms, about 70–125 s per run; the subtraction treats the residual
  as adding to the job, a conservative bound since the lanes run
  concurrently;
- the merge-to-prerelease change: 0–15 s, from compiling the canary and
  seam crate in each of the four cross-compiles and running the host
  launcher's `version` once, read with PP-1046's figures (superseded in
  Phase 2 by about 8–40 s, with decisions 5 and 6);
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

### Progress

- [x] Rebased onto `main@origin` at `5f328b7c` (the merge of PR #345)
      after `jj git fetch`; the work item and research read as before,
      since `main` gained nothing touching release-guard, the release
      path or E1's records.
- [x] The rebase's one conflict, in
      `.accelerator/state/integrations/linear/last-sync.json` on "Record
      PP-1022's push to Linear", merged three-way from the old fork point
      `eb91890a`; all 476 item entries kept, each side's changes kept.
- [x] Restore-state re-check recorded, run 51986491892.
- [x] Both ledger iterations added; the design note is in the Notes of
      `release-guard-canary-ubuntu`.

### Deviations

- `main` was at `5f328b7c` (PR #345's merge) when rebased, not
  `91e5575f`.
- E1 ran no macOS without-lane arm, so the macOS runner-cost answer and
  the macOS prediction are derived, not measured, and marked so: about
  15–225 s per run, its lower bound from the lane's smallest lead over
  the last other task with no contention relief. That lower bound lies
  below the 10% the speed classes can judge, against this phase's
  expectation that both provisional predictions lie above it; the note
  says so, and Phase 3's revisit rule compares the re-run's
  without-lane saving with the derived 231–235 s.
- The restore-state re-check cannot count the lane's third-party units:
  pytest captures the lane's cargo output in an unmodified run. The note
  records the full-match restores and keeps E1's diagnostics as the
  warm-units evidence.

### Success Criteria

#### Automated Verification

- [x] `mise run check` exits 0 (ledger Markdown only).
- [x] `mise run test:unit:tasks` passes, so the ledger parser still reads
      the edited ledger.

#### Manual Verification

- [x] Every item Requirement 4.1 lists is present or marked `pending`
      with the phase that fills it.
- [x] Every macOS figure is marked provisional.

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
  covers a native Mach-O link and `-C strip` on the host toolchain; the
  shipped darwin artefacts' `zigbuild` link stays covered only by the
  prerelease scan, as today.
- A job of its own: not applicable under (b); recorded as such.
- Property 4's build-stamp half: recommended the release-path host
  launcher check, not a kept release launcher build (which would bring
  back most of the workspace compile (b) removes).
- Two optional additions, neither in this plan unless the user chooses
  it: scanning the cross-compiled canary for the marker inside
  `cli_cross_compile`, which would cover the `zigbuild` link path no
  check covers today; and grepping all four staged launchers' bytes for
  a build timestamp, as a regex since the value is not known in advance,
  instead of inferring the three non-host launchers' stamp. That option
  also needs `std::hint::black_box` around the launcher's build
  timestamp, test first, as the commit already has, or the optimiser may
  leave no contiguous timestamp in a stripped binary.
- Calibration: the user's dated acceptance that the committed ubuntu
  classes stay in force, since placement reads only the probe, and that
  the grouping figure, which no longer measures a compile, moves to the
  sibling item; the design note's calibration item cites it.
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

### Decisions recorded

The user's decisions of 2026-12-26 are in the design note's "Decisions"
item (`meta/measurements/PP-1014-experiment-ledger.md`, iteration
`release-guard-canary-ubuntu`), numbered 1 to 10 as listed above, each
dated with its reason, and in this plan's Decision Log as D1 to D10
(the ledger's numbering, which the bullets above do not follow one to
one; see Deviations). The
user accepted every recommendation except the two optional additions,
which the user brought into this change (decisions 5 and 6), with
decision 4 to be solved fully together with decision 6.

### Progress

- [x] The ten decisions recorded, dated 2026-12-26, in the design note
      and the Decision Log; the design note's items they change (the
      chosen design, property 1, property 4's build-stamp half, the
      native-host item, the merge-to-prerelease change, calibration,
      delivery and the sibling items) amended in place.
- [x] The plan amended for decisions 5 and 6: Overview, Desired End
      State, Key Discoveries, What We're NOT Doing, the guarded-property
      table, Phase 3's prediction, Phase 5 (new 5.1b and 5.6 with their
      TDD steps and success criteria), Phase 7, Testing Strategy,
      Performance Considerations and Migration Notes.
- [x] The sibling items raised under PP-1014, related to PP-1022, and
      reviewed to ready: `draft-r8d055`, "Share the test-loopback seam
      across the seamed binaries", which blocks PP-1022 (review 1, pass
      2, COMMENT); and `draft-pve89h` (promoted to PP-1100 on 2026-12-29),
      "Group runner speed calibration on a compile-heavy figure", which
      does not block PP-1022 and takes over its calibration criterion
      (review 1, pass 4, COMMENT). Both named in the design note.
- [x] Phase 4's TDD step and 5.2 amended from the seam item's review:
      the structural test's fixtures cover a missing `declare!`, a wrong
      infix and a marker static in a submodule, and the canary's
      exemption from the reverse check moves to 5.2.

### Deviations

- The user brought both optional additions into this change, so the
  section "Decisions to record" above no longer describes the plan's
  scope for them: the cross-compiled canary scan is 5.6 and the
  four-launcher build-timestamp check with `black_box` is 5.1b.
- Phase 1's design-note item on the merge-to-prerelease change predicted
  0–15 s; with decisions 5 and 6 the note now predicts about 8–40 s, and
  Phase 3 records it with a falsifier.
- Two more of Phase 1's design-note items no longer describe the plan:
  property 4's "host-launcher-only scope", the other three launchers'
  stamp inferred, is replaced by decision 6's check of all four; and
  properties 1 and 2 "proven on native host builds only, the `zigbuild`
  cross-link path left to the prerelease scan", is replaced by decision
  5's cross-compiled canary scan. The design note was amended in place;
  Phase 1's list above is kept as it was drafted.
- A later decision of the user's, also dated 2026-12-26, widened the
  cache rule in `tests/unit/tasks/rust_cache_rules.py` to `--config`
  profile overrides, with the cross-compiled canary's as its one named
  exception (5.6a). It is decision 11 in the design note and D13 in the
  Decision Log.
- "Decisions to record" lists eight bullets, not ten: the two optional
  additions share one, and the macro-defined `TEST_LOOPBACK_MARKER`
  (decision 8) arose in the review of the note. The ledger's numbered
  decisions 1 to 11 and the Decision Log's D1 to D10 and D13 are
  authoritative; decision 11 arose after the approval point.
- Both sibling items are local drafts under provisional IDs: Linear was
  unreachable (`linear.token_cmd` timed out after 30 s), so neither was
  pushed. `/sync-work-items` promotes them; their keys then replace the
  draft IDs in the design note, and PP-1022 gains the seam item in
  `blocked_by`.
- The calibration item's review brought a fresh `ubuntu` calibration
  experiment on the new figure into its scope, since the PP-1022
  criterion it carries needs a named calibration; the design note says
  it takes over that criterion.
- The four-launcher check bounds the timestamp by a window from HEAD's
  commit time, which the decision did not specify: a bare timestamp
  regex could be satisfied by a timestamp that is not the launcher's
  own stamp.

### Success Criteria

#### Manual Verification

- [x] Each decision above is in the design note with its date.
- [x] The sibling items exist and are named in the design note.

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
   release-guard's lane figure, `test-integration`'s duration, the
   critical path with its job, and the runner image name and version
   from the job's set-up log, so an image change between the baseline and
   the experiment arms is seen as a confound. If the ubuntu calibration fails to place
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
   judged class. Record beside it the merge-to-prerelease prediction:
   about 8–40 s added to `prerelease:prepare`, derived in the design
   note (0–15 s for the canary inside the four shipped cross-compiles
   and one `version` run; 8–20 s for four test-loopback canary
   cross-compiles of a two-crate graph at about 2–5 s each, with std
   prebuilt and zig's libc cache warm, and their scans; under 2 s for
   grepping the four launchers; the parts sum to 8–37 s, the upper
   bound rounded up), replaced by 5.6's local measurement when it
   lands. Forty seconds is under 1% of `prerelease:prepare`'s 72-minute
   median, far inside its run-to-run spread, so a median comparison
   cannot falsify it. The falsifier is read directly instead, and
   covers only the work that runs on its own: in each of the first
   three post-merge prereleases, the four canary cross-compiles and
   scans and the launcher checks, timed from the canary builds' cargo
   `Finished` lines and the GitHub log timestamps of the success lines
   the new checks print (5.1, 5.1b, 5.6), exceeding 22 s, the sum of
   those parts' upper bounds (20 s and 2 s). The 0–15 s share runs
   inside the shipped cross-compiles and prints no line of its own; it
   is measured once, with `--timings`, in the gate change's manual run
   (5.6), and otherwise only by the 8-run merge-to-prerelease
   comparison, still recorded as a coarse check with that noise
   caveat.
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

### Progress

- [x] Rebased onto `main@origin` at `11ab2fa2` (the merge of PR #346);
      no conflict, and `main` gained nothing touching release-guard, the
      release path or the calibration in force.
- [x] Step 1: 12 qualifying pull-request runs per OS on bases containing
      `1bc0f728`, each recorded in the design note with its class, lane
      figure, job duration, critical path and runner image; ubuntu 7
      fast and 5 slow, all placed by `speed-calibration-ubuntu-2`; macOS
      11 in the medians and one left out for a cold cache (D11).
- [x] Step 2: the saving figure and the job under test recorded in the
      design note and the iterations' fields.
- [x] Step 3: the ubuntu prediction and falsifier recorded, per class
      (D12), with C taken as 3.6 s from Phase 5's local measurement
      (D24): fast 61.6 s to 95.6 s, slow 85.6 s to 119.6 s, in the design
      note and the iteration's Predicted saving field. The macOS
      prediction, derived from `e1-release-guard-macos-6` with C = 3.6 s:
      10.6 s to about 258–262 s, falsified below 10.6 s, its lower bound
      below the about 69 s the one class can judge. The
      merge-to-prerelease prediction and falsifier recorded.
- [x] Step 4: `e1-release-guard-macos-6` landed 8 repetitions per arm;
      its figures and run IDs replace every provisional macOS figure in
      the design note, and the fresh baseline's macOS lane (648.5 s of
      781 s, 83%) sits beside them. The revisit rule finds no
      disagreement: builds 97% of the lane, design unchanged, and the
      without-lane test not applicable as written (none measured), its
      like-for-like recomputation 222.5–226.7 s, inside 10% of 231–235 s.
      The daemon flake that closed the slug is in the note's risks.
- [x] Step 5: the user approved the final note on 2026-12-27 ("Go with
      your recommendation on PP-1022"), each question as recommended:
      (b) on both OSes in one pull request, decisions 1–12 unchanged; the
      predictions and falsifiers per OS and for the merge to prerelease;
      macOS kept on (b) though its saving cannot be shown for certain;
      and the experiment run now, the design-automation daemon flake
      fixed in parallel as `draft-adaz61`. Recorded as decisions 13–16
      in the design note's "Final approval" item and as D26 below.

### Deviations

- `jj git fetch` failed (the SSH remote refused the read), but
  `main@origin` already stood at `11ab2fa2`, `main`'s head on GitHub,
  so the rebase used it.
- Phase 5 had not measured the canary lane when step 3 was written, so
  the ubuntu bounds carried C as a term, with the C under which the
  lower bound stays above the 10% the speed classes can judge (17.4 s).
  Phase 5 then measured it, and the bounds are numbers with C = 3.6 s
  (D24). C was measured on Apple silicon, not a runner: the runner's
  slower compiles make the lower bound optimistic on that account, while
  the whole-task figure counts start-up, the release check and the scan
  a second time, which is conservative.
- The ubuntu prediction is per class, where Phase 1's range took its
  lower bound from the fast class and its upper from the slow, since the
  falsifier is judged per class.
- The runner image is not in the record; it was read from each
  integration job's log in the saved copy.
- `e1-release-guard-macos-6` ran a diagnostics candidate, not a
  without-lane arm, and no macOS without-lane arm has ever run, so J in
  the macOS rule is derived, not measured: at least the lane's lead
  over the last other task, 54 s (69 s at the median), and at most about
  266–269 s, that lead plus ubuntu's contention relief per lane-second
  (0.374–0.381) applied to the 526 s the lane overlaps the other tasks.
  The upper end counts the lead apart from the overlap, where the
  provisional scaled the whole lane, so it lies above the provisional
  231–235 s; the like-for-like recomputation, 222.5–226.7 s, is what the
  revisit rule compares.
- The confirmation re-run did not raise the macOS lower bound, against
  Phase 1's expectation: 10.6 s, below the about 69 s the one class can
  judge, so the experiment cannot falsify it and can show a macOS saving
  only if the contention relief is real.
- The slug closed on baseline repetition 11's design-automation daemon
  timeouts after 8 landed per arm, more than the 5 needed, so no stall
  clock applied.

### Success Criteria

#### Automated Verification

- [x] `mise run check` exits 0.

#### Manual Verification

- [x] At least 8 baseline runs per OS, each with run ID, class, lane
      figure, job duration and critical-path job and duration.
- [x] Saving figure, prediction and falsifier recorded per OS: the
      saving figure for both, ubuntu's prediction and falsifier with
      C = 3.6 s (fast 61.6–95.6 s, slow 85.6–119.6 s); macOS's derived,
      10.6 s to about 258–262 s, falsified below 10.6 s.
- [x] No provisional macOS figure is left; the user's dated approval of
      the final note is recorded (2026-12-27, decisions 13–16 of the
      design note).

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
macro_rules! declare {
    ($binary:literal) => {
        #[cfg(all(feature = "test-loopback", not(debug_assertions)))]
        compile_error!("test-loopback must never be enabled in a release build");

        #[cfg(feature = "test-loopback")]
        const TEST_LOOPBACK_MARKER: &str =
            concat!("ACCELERATOR_", $binary, "_TEST_LOOPBACK_MARKER");
    };
}

#[macro_export]
macro_rules! keep_marker {
    () => {
        #[cfg(feature = "test-loopback")]
        std::hint::black_box(TEST_LOOPBACK_MARKER);
    };
}
```

Both macros expand in the calling crate, so the `cfg` gates and
`compile_error!` are evaluated per crate, and the call sites
`test_loopback_seam::declare!("<NAME>")` and
`test_loopback_seam::keep_marker!()` name the crate the marker comes from.
The explanatory comment each `main.rs` carries today about why the marker
is read moves once onto `keep_marker!`, since it records a non-obvious
constraint (stripping and LTO drop an unread constant).

#### 2. The five seamed binaries

**Files**: `cli/{launcher,jira-cli,linear-cli,research-cli,shortcut-cli}/src/main.rs` and `Cargo.toml`
**Changes**: depend on `test-loopback-seam`; replace the copied block with
`test_loopback_seam::declare!("<NAME>");` and the `black_box` in `main`
with `test_loopback_seam::keep_marker!();` as `main`'s first statement.
Each keeps its own `test-loopback = []` feature; the launcher's
`tracing::warn!` keeps reading `TEST_LOOPBACK_MARKER`.

#### 3. README

**File**: `tasks/README.md`
**Changes**: point 1 of the dispatched sub-binary checklist adds that a
seamed package depends on `test-loopback-seam`, invokes
`test_loopback_seam::declare!` and starts `main` with
`test_loopback_seam::keep_marker!()`.

### TDD sequence

1. **Red**: `tests/unit/tasks/test_test_loopback_seam.py` reads the five
   seamed crates (from `tasks/shared/dev_builds.py`'s seamed set) and
   asserts each `main.rs` invokes `test_loopback_seam::declare!` with its
   marker infix (`LAUNCHER`, `JIRA`, `LINEAR`, `RESEARCH`, `SHORTCUT`),
   starts `main` with `test_loopback_seam::keep_marker!()`, and that no
   file in its `src/` defines `TEST_LOOPBACK_MARKER`. Fixture sources in
   `tmp_path` show it failing on a `main.rs` with its own const, on a
   submodule with a marker static, on a `main.rs` without `declare!`, on
   one with another crate's infix, and on one whose `main` lacks the
   `keep_marker!` call, since external-macro spans suppress `dead_code`
   and the compiler would not catch the missing read. It also asserts
   the reverse: every workspace member whose `Cargo.toml` depends on
   `test-loopback-seam` is in the seamed set, so a new seamed binary
   cannot escape the five-crate release check (5.2 adds the canary as
   its one exemption), and that the seam's `lib.rs` writes the marker
   suffix, feature name and `compile_error!` condition literally, as
   5.3's `MarkerMechanism.read` parses them. It fails on today's
   sources.
2. **Green**: the crate and the five moves above.
3. The existing release-guard lane (unchanged in this phase) is the
   behavioural safety net: its 16 tests must still pass, proving the
   marker survives in each of the five, the clean build is clean, the
   guard fires per crate and the launcher still stamps.
4. **Refactor**: remove the now-unused imports and comments.

### Progress

- [x] Implemented separately as PR #347 (workspace `seam-crate`,
      bookmark `draft-r8d055-share-the-test-loopback-seam`), under the
      sibling item `draft-r8d055`. **Still in review; its merge, and so
      Phase 5's start on `main`, waits on PR #347.**

### Deviations

- The seam's structural checker (`seam_violations` and
  `release_contract_violations`) lives in the test module
  `tests/unit/tasks/test_test_loopback_seam.py`, not under `tasks/`. So
  5.2 adds the canary's exemption to that module's reverse check. The
  marker infixes moved, in PR #347's review response, onto the
  `DevBinary` model in `tasks/shared/dev_builds.py`, as
  `DevBinary.loopback_marker_infix` (the sub-binaries' from
  `_LOOPBACK_MARKER_INFIXES`); the canary gets none.
- `draft-r8d055` dropped its `derived_from` link to this plan, since
  the plan is not on `main` yet. Restore it when PP-1022's pull request
  lands (Phase 7).
- `tasks/README.md` checklist point 1 also tells a new seamed package to
  add its marker infix to `_LOOPBACK_MARKER_INFIXES`.
- Each of PR #347's commits carries its own matching `Cargo.lock`.

### Success Criteria

#### Automated Verification

- [x] `mise run test:integration:release-guard` passes unchanged.
- [x] `mise run test:unit:tasks --filter test_test_loopback_seam` passes.
- [x] `mise run cli:check`, `mise run deny:check`, `mise run lint:crate-dependencies:check`
      and `mise run public-api:check` exit 0.
- [x] `mise run` exits 0.

#### Manual Verification

- [x] `rg 'const TEST_LOOPBACK_MARKER' cli/*/src/main.rs` finds nothing.

---

## Phase 5: Implement the gate change, test first

### Overview

Eight steps, each red, green, refactor. 5.1 and 5.1b are not gate
changes and may merge first; they must be on `main`, or in the same pull
request, before 5.4 removes
`test_a_release_launcher_reports_its_commit_and_build_time`, so the
build-stamp half is never without a check on a path to a release.
Whichever pull request first puts 5.1 or 5.1b on the release path
carries the manual Apple silicon cross-compile (5.1, 5.1b step 7) as a
merge precondition, its output recorded in that pull request: no unit
test can show what the optimiser and the `zigbuild` link leave in a real
launcher, and without it the first real run of either check would be a
production prerelease. The gate change's pull request carries its own
manual cross-compile for 5.6 (see 5.6), since the canary does not exist
before 5.2.
5.2–5.5 change the lane and form the gate change. 5.6a widens the cache
rule to `--config` profile overrides, with the cross-compiled canary's
as its one named exception, an admitted override. It is not a gate
change and needs none of 5.2–5.5: its tests run on fixtures, and an
admitted override that covers nothing yields no finding. It may merge
on its own or in the gate change's pull request, but before 5.6, so the
canary's override is written under the widened rule; 5.6 step 5 binds
the admitted override to that one use. 5.6 adds the
cross-compiled canary scan to the release path; it needs the canary of
5.2 and lands in the gate change's pull request. 5.1, 5.1b and 5.6 change
the release path, so the merge-to-prerelease comparison applies after
merge (Phase 7).

### 5.1 The build-stamp check on the release path

**File**: `tasks/shared/launcher_build_stamp.py` (new), `tasks/build.py`,
`tasks/git.py`, `tasks/release.py`
**Changes**: the launcher's build-stamp domain in its own shared module,
beside `tasks/shared/release_fidelity.py`; a named check that runs the
staged launcher for `host_platform()` and refuses one whose `version`
report does not carry a build timestamp from this build; and one release
verification both prepare tasks call.

`tasks/shared/launcher_build_stamp.py`:

```python
BUILD_TIMESTAMP = re.compile(
    r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,9})?Z"
)
STAMP_CLOCK_SKEW = timedelta(minutes=5)
_VERSION_REPORT_TIMEOUT = timedelta(seconds=30)


def parse_build_timestamp(text: str) -> datetime | None: ...


@dataclass(frozen=True)
class BuildWindow:
    earliest: datetime
    latest: datetime

    @classmethod
    def since_commit(cls, committed: datetime, now: datetime) -> Self:
        return cls(committed - STAMP_CLOCK_SKEW, now + STAMP_CLOCK_SKEW)

    def admits(self, stamp: datetime) -> bool:
        return self.earliest <= stamp <= self.latest

    def __str__(self) -> str:
        return (
            f"between {self.earliest:%Y-%m-%dT%H:%M:%SZ} "
            f"and {self.latest:%Y-%m-%dT%H:%M:%SZ}"
        )
```

`parse_build_timestamp` returns the UTC instant of a string that matches
`BUILD_TIMESTAMP` whole, truncating a fraction past microseconds, which
`datetime` cannot hold, and `None` for a string that matches but is no
calendar instant (`2026-13-45T99:00:00Z`). `BuildWindow.__post_init__`
raises `ValueError` on a naive bound, so a naive `now` fails in every
test rather than as a `TypeError` in the first prerelease.
`LauncherVersionReport.read(launcher)` runs `<launcher> version` with
`_VERSION_REPORT_TIMEOUT`, in the job's environment less
`cargo_command.JOB_TOKEN_VARIABLES` (the one list of job tokens) and less
the variables that steer the launcher's start-up, which its own
hermetic `version` tests remove (`ACCELERATOR_PLUGIN_ROOT`,
`ACCELERATOR_LOG`, `ACCELERATOR_RELEASE_BASE_URL`,
`ACCELERATOR_CACHE_TRUSTED_OWNERS`), with `ACCELERATOR_CACHE_DIR`
pointed at a fresh temporary directory that is also its working
directory, so no job token reaches the launcher and its start-up writes
nothing into the release job's cache root or checkout. It parses the `name: value` lines after the first
(`accelerator <version>`) line. A non-zero exit, an expired timeout or a
missing `built` line each raise a `RuntimeError` naming the launcher and
carrying its stdout and stderr. The release jobs hold the
`accelerator-release` concurrency group with no job timeout, so a hung
launcher must not hold it.

`tasks/build.py`:

```python
def assert_launcher_carries_build_stamp(
    launcher: Path, window: BuildWindow
) -> None:
    report = LauncherVersionReport.read(launcher)
    stamp = parse_build_timestamp(report.built)
    if stamp is None or not window.admits(stamp):
        raise RuntimeError(
            f"launcher {launcher} reports the build time {report.built!r}, "
            f"not one {window}; {stamp_refusal_cause(stamp)}"
        )
    print(f"build stamp: {launcher.name} reports {report.built}")


def assert_host_launcher_carries_build_stamp(window: BuildWindow) -> None:
    assert_launcher_carries_build_stamp(
        cli_binary_path("accelerator", host_platform()), window
    )
```

`stamp_refusal_cause`, in the shared module, names the likely cause:
for no parsed stamp, that only a release-profile build without
`VERGEN_IDEMPOTENT` or `SOURCE_DATE_EPOCH` is stamped with its build
time; for a stamp outside the window, a launcher left from an earlier
build or a committer clock ahead of the runner's.

`git.head_commit_time(context: Context) -> datetime` reads `git log -1
--no-show-signature --format=%cI HEAD` and parses its last line, so a
user's `log.showSignature` cannot break it.

`tasks/release.py` gains one function both prepare tasks call in place
of their `assert_staged_launchers_built_from` call, so the checks that
prove the staged launchers came from this build are listed once:

```python
def _verify_staged_launchers(context: Context, version: str) -> None:
    build.assert_staged_launchers_built_from(
        version, commit=git.head_commit(context)
    )
    window = BuildWindow.since_commit(
        git.head_commit_time(context), clock.utc_now()
    )
    build.assert_host_launcher_carries_build_stamp(window)
```

`utc_now` moves from `tasks/ci_experiment/wall_clock.py` into
`tasks/shared/clock.py`, the shared home of clock seams, and its callers
import it from there.

The window is built after `cli_cross_compile` returns, inside this
function, because the cross-compile runs for many minutes and a window
closed before it would refuse every launcher. 5.1b adds the four-launcher
check to this function.

TDD (`tests/unit/tasks/shared/test_launcher_build_stamp.py`, classes
`TestParseBuildTimestamp`, `TestBuildWindow`, `TestStampRefusalCause`
and `TestLauncherVersionReport`; `tests/unit/tasks/shared/test_clock.py`,
class `TestUtcNow`; `tests/unit/tasks/test_build.py`, class
`TestAssertLauncherCarriesBuildStamp`; `tests/unit/tasks/test_git.py`,
class `TestHeadCommitTime`; a fake launcher script in `tmp_path` that
prints the launcher's real `render` format, `accelerator <v>`, `commit:
<sha>`, `built:  <value>`, `target: <triple>`, with a valid version and
commit in every case, so only `built` varies):

1. Red: `parse_build_timestamp` reads whole-second stamps and fractions
   of 1, 6, 7 and 9 digits to the right UTC instant, truncating past 6;
   returns `None` for `2026-13-45T99:00:00Z`, `0000-00-00T00:00:00Z`, an
   offset instead of `Z`, and a ten-digit fraction.
2. Red: `BuildWindow.since_commit` opens five minutes before the commit
   and closes five minutes after now; `admits` holds exactly at
   `earliest` and at `latest` and not one microsecond outside either;
   a naive bound raises `ValueError`.
3. Red: `clock.utc_now()` returns an aware UTC instant (the moved
   function's existing behaviour, pinned where it now lives); and
   `stamp_refusal_cause` names the build-profile cause for no stamp and
   the stale-build-or-skew cause for an out-of-window one.
4. Red: `assert_launcher_carries_build_stamp` passes on an in-window
   whole-second stamp and an in-window nanosecond-fraction stamp,
   printing one `build stamp:` line.
5. Red: it fails on `built:  unknown`, on `built:
   VERGEN_IDEMPOTENT_OUTPUT`, and on a stamp before and one after the
   window, the message carrying the reported value, both bounds and the
   matching cause.
6. Red: `LauncherVersionReport.read` fails, with its missing-field
   message, on output with no `built:` line; when the launcher exits
   non-zero; and when the launcher sleeps past the timeout (the timeout
   patched short). A fake that prints its environment and working
   directory shows none of the job tokens or the four start-up
   variables, `ACCELERATOR_CACHE_DIR` set to its working directory, and
   that directory outside the checkout.
7. Red: `assert_host_launcher_carries_build_stamp` checks the launcher at
   `cli_binary_path("accelerator", host_platform())` (path patched to a
   fake).
8. Red: `git.head_commit_time` parses `%cI` output with a non-UTC offset
   to the same instant in UTC, and reads the last line when a signature
   block precedes it.
9. Red (`tests/integration/tasks/test_release.py`): `prerelease_prepare`
   and `release_prepare` each call `_verify_staged_launchers` once, and
   it calls `assert_staged_launchers_built_from`, `head_commit_time`,
   `utc_now` and the host check in that order, all after
   `cli_cross_compile`, in the call-log style of
   `test_cross_compile_happens_after_version_bump`. `_verify_staged_launchers`
   joins both `_setup` helpers' patches and that test's inline patch
   list, so no existing prepare test runs a check against a real
   `cli/target`.
10. Red (`tests/integration/entrypoint/`, a lane that already depends on
    `build:cli:dev`): the launcher claimed with
    `claim_task_built("accelerator")` parses through
    `LauncherVersionReport.read`, with the same isolated environment,
    and `assert_launcher_carries_build_stamp` refuses it for its `built:
    unknown`, which anchors the parser to the real output.
11. Red (`cli/launcher/tests/version_stamp.rs`):
    `a_release_build_embeds_the_head_commit_build_time_and_target` also
    asserts that `VERGEN_BUILD_TIMESTAMP` ends in `Z` with at most nine
    fraction digits, the shape `BUILD_TIMESTAMP` reads, and that no other
    embedded key holds a timestamp, since a second timestamp at HEAD's
    commit time (vergen's commit timestamp, say) would always lie inside
    the window and satisfy the check with no build time at all.

Before merge, as Phase 5's overview requires, a manual run on Apple
silicon runs `mise run build:cli:cross-compile` with `VERGEN_IDEMPOTENT`
unset, so the `zigbuild`-linked darwin-arm64 launcher the prerelease will
execute is staged, then runs `assert_host_launcher_carries_build_stamp`
against it with a window built by `BuildWindow.since_commit(
git.head_commit_time(context), clock.utc_now())`, the composition
`_verify_staged_launchers` uses, recording the output. The record also
carries `rustc -vV`, the zig, cargo-zigbuild, macOS and Xcode versions,
and evidence that no user cargo config, `RUSTFLAGS` or
`CARGO_PROFILE_*` applied (`cargo config get` and `env`), so the
evidence describes the release runner's toolchain, not the developer's.

### 5.1b The build timestamp in every staged launcher

**File**: `cli/launcher/src/version/outbound/build_metadata.rs`,
`tasks/shared/launcher_build_stamp.py`, `tasks/build.py`,
`tasks/release.py`
**Changes**: `commit_sha` and `build_date` both return
`greppable(option_env!(...))`, a helper `fn greppable(value:
Option<&'static str>) -> &'static str { or_unknown(std::hint::black_box(value)) }`;
the reason `commit_sha`'s comment gives today moves onto `greppable`,
reworded to cover any value the release checks grep for, so it is not
repeated and attaches to the one place it explains. A named check greps
each of the four staged launchers' bytes for a build timestamp inside
the window, and `_verify_staged_launchers` calls it after the host
check.

```python
_BUILD_TIMESTAMP_BYTES = re.compile(BUILD_TIMESTAMP.pattern.encode())


def build_timestamps_in(contents: bytes) -> list[datetime]: ...
```

in `tasks/shared/launcher_build_stamp.py`, beside `BUILD_TIMESTAMP`,
returning each match that `parse_build_timestamp` reads as an instant and
skipping the rest; and in `tasks/build.py`:

```python
def assert_staged_launchers_carry_build_stamp(window: BuildWindow) -> None:
    for _triple, platform in TARGETS:
        binary = cli_binary_path("accelerator", platform)
        stamps = build_timestamps_in(binary.read_bytes())
        if not any(window.admits(stamp) for stamp in stamps):
            raise RuntimeError(
                f"staged launcher {binary.name} embeds no build time "
                f"{window} (found: {_listed(stamps)}); "
                f"{stamp_refusal_cause(stamps[0] if stamps else None)}"
            )
    print(f"build stamp: all {len(TARGETS)} staged launchers in window")
```

`_listed` names up to three stamps found, or `none`. The window tells
the launcher's own stamp from any other timestamp-shaped bytes in a
launcher (a dependency's format string or test vector); staleness is the
commit check's job, as Key Discoveries records, and both run in
`_verify_staged_launchers`. The skew allowance covers a commit made on a
machine whose clock differs from the runner's; the commits on `main` are
made by GitHub's merge or by `release:finalise` on the release runner
itself.

TDD (`tests/unit/tasks/shared/test_launcher_build_stamp.py`, class
`TestBuildTimestampsIn`; `tests/unit/tasks/test_build.py`, class
`TestAssertStagedLaunchersCarryBuildStamp`, staging four fake launchers
in `tmp_path` as `TestAssertStagedLaunchersBuiltFrom._stage` does):

1. Red: `build_timestamps_in` finds a stamp packed between other bytes
   with no separator (`...c90` + stamp + `x86_64...`) and one preceded by
   a digit, and skips an invalid-calendar match.
2. Red: the check passes when each launcher embeds a whole-second
   timestamp inside the window, and when each embeds a
   nanosecond-fraction one, printing one `build stamp:` line.
3. Red: it fails, naming `accelerator-linux-x64` and `found: none`, when
   that launcher embeds `VERGEN_IDEMPOTENT_OUTPUT` and no timestamp.
4. Red: it fails when that launcher's only timestamp lies before the
   window, and when it lies after it, naming the stamp found.
5. Red: it passes when an out-of-window or invalid-calendar timestamp
   sits beside an in-window one, and fails when only the out-of-window
   one is left.
6. Red (`tests/integration/tasks/test_release.py`):
   `_verify_staged_launchers` calls the four-launcher check once, after
   the host check, with the same window.
7. `std::hint::black_box` around the build timestamp has no unit-level
   red: whether the optimiser keeps a constant as one run of bytes
   depends on the target and the compiler version, and only a real
   cross-compile shows it. Its red is the manual run below, made first
   without `black_box`: `mise run build:cli:cross-compile` on Apple
   silicon with `VERGEN_IDEMPOTENT` unset, in the clean environment 5.1
   records, then `assert_staged_launchers_carry_build_stamp` over the
   four staged launchers with the window 5.1's manual run builds,
   recording each triple's result. Then green: add `greppable`,
   cross-compile again, and record all four passing. If the first run
   already passes on every triple, `greppable` is added all the same, on
   the user's decision of 2026-12-26 and the precedent of `96c76a05`,
   and the plan's Deviations record that no triple failed first. The
   existing `build_date_reads_its_vergen_key_or_unknown` runs in the
   debug profile, where the key is absent, so it guards only the
   `unknown` branch; a new unit test,
   `greppable_passes_a_present_value_through`, sends `Some(..)` through
   `greppable` and gets it back, and the present value in a real
   launcher is observed by 5.1's host check and this manual run.

### 5.2 The canary crate

**File**: `cli/test-loopback-canary/Cargo.toml`, `cli/test-loopback-canary/src/main.rs`
**Changes**: a workspace binary, never staged (it is absent from
`_CLI_RELEASE_BINARIES`), with `test-loopback = []` and a dependency on
`test-loopback-seam`. It is registered by the "Registering a library
crate" checklist as the test-support crates are: workspace membership and
lockfile sync, inherited fields and `[lints]`, role `test-support` with
its `_EXPECTED_DECLARATIONS` row, a `cli/pup.ron` rule and the
command-runner alternation entry, a probe pair, and an exempt entry in
`tasks/public_api.py`. Its departures from that checklist, being a binary
not a library, are listed in the pull request. If
`lint:crate-dependencies:check` refuses `test-support` for a binary, use
the role it admits for a non-shipped binary and record it in the design
note. The reverse check in `tests/unit/tasks/test_test_loopback_seam.py`
(every member depending on the seam is a seamed package) gains
`test-loopback-canary`, by that exact name, as its one exemption, red
first: a fixture member named otherwise that depends on the seam still
fails it. The seamed set the five-crate release check covers is the
`DevBinary`s in `tasks/shared/dev_builds.py` carrying a
`loopback_marker_infix` (`LAUNCHER`, and the four sub-binaries in
`_LOOPBACK_MARKER_INFIXES`); the canary has no `DevBinary` with an
infix, so it never becomes a seamed package.

```rust
test_loopback_seam::declare!("CANARY");

fn main() {
    test_loopback_seam::keep_marker!();
}
```

### 5.3 The fidelity check

**File**: `tasks/shared/release_fidelity.py`
**Changes**: the domain model the lane uses. It lives under `tasks/` so
it is held to the build system's lint and type standards;
`tests/unit/tasks/rust_cache_rules.py` forbids only setting
`CARGO_PROFILE_*` (and, after 5.6a, passing a `--config` profile
override), and this model only reads them. Its refusal of `--config`
on the shipped cross-compile names the flag in a membership or prefix
test against a bare string (`"--config" in arguments`,
`startswith("--config=")`), which 5.6a's scan reads as no override. The
flag is never an element of a tuple or list, never the last word of a
string, and never followed by an interpolation in its message: the scan
reads each of those as an override whose value it cannot see.

- `ReleaseProfile`: opt-level, LTO, strip, codegen units, debug
  assertions.
- `DEBUG_ASSERTIONS_UNDER_GUARD = True`: the guard reference's debug
  assertion setting, the one value held by hand.
- `effective_release_profile(package, manifest, environment)`: cargo's
  documented precedence, package override over the general profile, and
  config (`CARGO_PROFILE_RELEASE_*`, including
  `CARGO_PROFILE_RELEASE_PACKAGE_<NAME>_*` with cargo's
  hyphen-to-underscore spelling) over the manifest at each level, over
  cargo's defaults. It raises `UnmodelledProfileSource`, naming the file
  or key, on any profile source it does not model:
  `[profile.release.package."*"]`, `build-override`, `inherits`, a
  profile key outside the five attributes, a `[profile]` table in any
  `.cargo/config.toml` from `cli/` upwards or in `$CARGO_HOME`, and any
  rustflags key (`[build]` or `[target.*]` `rustflags`) in those files.
- `ReleaseBuildEnvironment.read(workflow, cross_compile)`: built on the
  existing `Workflow`, `WorkflowJob` and `WorkflowStep` model in
  `tasks/shared/ci_timing/workflow.py` (extended with step and job `env`
  if it lacks them), the `CARGO_PROFILE_RELEASE_*` that each job running
  `prerelease:prepare` or `release:prepare` sets at workflow, job and
  step level, step over job over workflow. `cross_compile` is the
  `CargoCommand` `tasks/build.py`'s `shipped_cli_cross_compile(triple)`
  returns (5.6 names it, so the lane reads no private function), passed
  in. It raises when no
  such job or step is found, when the jobs disagree, when those jobs set
  any rustflags variable (`RUSTFLAGS`, `CARGO_ENCODED_RUSTFLAGS`,
  `CARGO_BUILD_RUSTFLAGS`, `CARGO_TARGET_<TRIPLE>_RUSTFLAGS`), when a
  `run:` step in those jobs writes `CARGO_PROFILE_` or a rustflags
  variable to `$GITHUB_ENV`, or when `cross_compile` carries `--config`.
- `MarkerMechanism.read(seam_source)`: the marker suffix, feature name and
  `compile_error!` condition, read from `cli/test-loopback-seam/src/lib.rs`.
- `profile_mismatches(canary, seamed_packages, manifest,
  canary_environment, release_environment)`: each of opt-level, LTO,
  strip and codegen units in which the canary, as `canary_environment`
  builds it, differs from each seamed package as `release_environment`
  builds it; and the canary's debug assertions when they differ from
  `DEBUG_ASSERTIONS_UNDER_GUARD`. The canary's environment is the one
  its build actually used, so a release override it does not pick up is
  a mismatch. The seamed packages come from
  `tasks/shared/dev_builds.py`'s seamed set, passed in.
- `seam_mismatches(mechanism, canary_source, seamed_manifests)`: each part
  of the marker mechanism that differs from its reference, the marker
  suffix from `_assert_no_test_loopback`'s marker (exposed in
  `tasks/build.py` as the named constant `TEST_LOOPBACK_MARKER_SUFFIX`,
  named for the suffix it holds, not the seam's whole marker), the
  feature name from the `test-loopback` feature each seamed crate and the
  canary declare, the `compile_error!` condition from
  `all(feature = "<feature>", not(debug_assertions))`; and a canary that
  defines its own marker or does not invoke the shared seam.

TDD (`tests/unit/tasks/shared/test_release_fidelity.py`, fixture manifests,
workflows, config files and seam sources in `tmp_path`, no cargo): one
red test per acceptance-criterion case, each failing first against a stub:

- a canary differing only in opt-level, in LTO, in strip, or in codegen
  units from the prerelease reference;
- a canary with debug assertions off;
- a renamed marker, a renamed feature, a changed `compile_error!`
  condition, each against its named reference;
- a canary carrying the marker by its own `const`, not the seam;
- a prerelease `CARGO_PROFILE_RELEASE_*` change the canary's build
  environment does not pick up;
- a seamed-crate-only `[profile.release.package.<name>]` change, including
  one on an extra seamed package added to the fixture seamed set;
- passes on a matching canary, on a shared `[profile.release]` change, and
  on a release-job override change applied to both;
- `ReleaseBuildEnvironment.read`, parametrised: workflow-only, job-only
  and step-only values; step over job over workflow; a same-named
  variable on an unrelated job or step, ignored; the `prerelease` and
  `release` jobs disagreeing; no matching job or step; a `$GITHUB_ENV`
  write; `--config` on the cross-compile command, which also refuses
  the canary's cross-compile command (5.6) if it were ever passed in;
- `UnmodelledProfileSource` for each refused source listed above,
  including a rustflags key in a config file and one in `$CARGO_HOME`.

### 5.4 The rewritten lane

**File**: `tests/integration/release_guard/test_release_guard.py`
**Changes**: replace `_build_release`, `release_builds` and the property 1,
2 and 4 tests; keep `guarded_release_check` and
`test_a_release_build_with_test_loopback_does_not_compile` byte for byte.

- `canary_builds` fixture: first `cargo clean --release -p
  test-loopback-canary -p test-loopback-seam` in
  `cli/target/release-guard`, then `cargo build --release -v -p
  test-loopback-canary`, with and without its `test-loopback` feature,
  with `CARGO_TARGET_DIR=cli/target/release-guard`,
  `CARGO_PROFILE_RELEASE_DEBUG_ASSERTIONS=true` and the release build
  environment's overrides. It exposes each build's
  binary, the exact environment mapping it passed to cargo, and the rustc
  invocation for the canary, failing when no `Running rustc` line for the
  canary is found.
- `release_scan_sees_the_marker(binary)` and
  `release_scan_passes(binary)`: the property 1 and 2 checks, named once
  and called by both the real-canary tests and their violating copies.
- `test_a_release_canary_built_with_test_loopback_is_rejected` (property 1).
- `test_a_default_release_canary_passes_the_loopback_guard` (property 2).
- `test_a_test_loopback_canary_with_the_marker_removed_is_not_rejected`
  and `test_a_default_canary_with_the_marker_written_in_is_rejected`: the
  violating copies, byte-patched copies of the two canaries, locating the
  marker bytes from `MarkerMechanism`.
- `test_the_canary_is_built_as_the_release_jobs_build_the_seamed_binaries`:
  `profile_mismatches` and `seam_mismatches` on the real manifest,
  workflow and seam, with the environment mapping `canary_builds`
  actually used as `canary_environment` and `ReleaseBuildEnvironment`'s
  as `release_environment`.
- `test_the_canary_build_used_the_profile_the_fidelity_check_resolved`:
  the `-C opt-level`, `-C codegen-units`, `-C strip`, `-C
  debug-assertions` and LTO flags (`-C lto…`, `-C embed-bitcode`, `-C
  linker-plugin-lto`) cargo passed for the canary match
  `effective_release_profile`, an absent flag read as cargo's documented
  default and compared strictly, so the resolver cannot drift from cargo.
- `test_cargo_applies_the_profile_precedence_the_resolver_models`: a tiny
  temporary workspace of two trivial crates, one with a
  `[profile.release.package.<name>]` override, built with `cargo build
  --release -v` under a general and a package-specific
  `CARGO_PROFILE_RELEASE_*` variable; each crate's rustc flags match
  `effective_release_profile`.
- `test_a_release_canary_with_test_loopback_does_not_compile`: `cargo
  check --release -p test-loopback-canary --features test-loopback` with
  `CARGO_PROFILE_RELEASE_DEBUG_ASSERTIONS=false` fails with the guard
  message.

The module docstring keeps only what the code cannot say: why the target
dir is separate and why debug assertions are forced on.

TDD: write the new tests red against the old fixture, then swap the
fixture. Each violating-copy test asserts that the named property check
rejects its copy.

### 5.5 Documentation, the task description and the ledger's Gate change entry

- `RELEASING.md`, `prerelease_prepare` step 5: the cross-compile also
  proves, on each triple, that the test-loopback scan sees the marker in
  a cross-compiled test-loopback canary; and besides the release version
  and HEAD commit, each staged launcher must embed a build timestamp
  between HEAD's commit time and the check, and the host launcher's
  `version` report must carry one. In the "Release job (stable)"
  section's post-stable paragraph, which starts "After the stable
  release publishes", the recovery from a refusal in the post-stable
  `prerelease:prepare` that Migration Notes gives: the stable release
  stands, the release job is not re-run, the docs are deployed by hand,
  and a recurring refusal means removing the check first.
- `tasks/README.md` "The test-loopback release guard": describe the
  canary, the shared seam, the fidelity check, the cross-compiled canary
  scan in `cli_cross_compile` (pointing to "Compiling cargo calls" for
  its `--config` debug-assertions override, the cache rule's one
  admitted profile override, 5.6a), the host launcher's build-stamp
  check, the four-launcher build-timestamp check and `greppable` on the
  launcher's build timestamp; drop the "relinks only the binaries" sentence. The "Debug builds for the test lanes"
  paragraph's "Five packages declare `test-loopback`" names the canary
  as a sixth, never shipped, and "Release-guard builds every seamed
  binary" becomes that release-guard builds the canary and checks the
  five.
- `.github/workflows/main.yml`: the `test-integration` rust-cache step's
  comment that "only its loopback-seamed binaries relink on a warm run"
  becomes that the canary and seam crate compile there; a comment-only
  workflow change, noted in the pull request.
- `mise.toml`: `test:integration:release-guard`'s `description` becomes
  "Build the test-loopback canary as a release binary, with and without
  test-loopback, check its fidelity to the release builds, and check that
  test-loopback cannot compile into a release of the five seamed CLIs";
  its name, `run`, `depends` and target dir stay.
- Ledger `## Gate changes`: one entry from its template; **Replaced by**
  lists each guarded property's check, its pipelines and jobs, the paths
  to a release (`main.yml`'s `prerelease` and `release`), the
  cross-compiled canary scan and the four-launcher build-timestamp check
  among them, and the slug `release-guard-canary-ubuntu`; **Baseline references replaced** maps
  each removed release-guard test, on both OSes, to its canary test or
  to `test:unit:tasks`' build-stamp test, using the reference text from
  `meta/measurements/PP-1014-baseline-inventory.json`; the other fields
  read `none`.

### 5.6a Widen the cache rule to `--config` profile overrides

**File**: `tests/unit/tasks/task_source_scan.py`,
`tests/unit/tasks/rust_cache_rules.py`,
`tests/unit/tasks/test_task_source_scan.py`,
`tests/unit/tasks/test_rust_cache_workflow.py`, `tasks/README.md`
**Changes**: on the user's decision of 2026-12-26, the rule that refuses
a task setting a variable cargo fingerprints also refuses a task passing
cargo a `--config` that sets, or may set, a `profile` key, since cargo
fingerprints that exactly as it does `CARGO_PROFILE_*` and no rust-cache
key input covers it. The rule admits one named override, the
cross-compiled canary's debug assertions, and only while the reasons it
is safe hold. The environment-assignment detection is untouched. The
scan reads `--config` whatever tool it is passed to, so a `jj` or
`playwright` call whose value the scan cannot read is refused too; that
is the cost of failing closed.

**Widened on the user's decision of 2026-12-26 ("Yes, widen", D20):**
besides a `profile` key, the rule refuses a `--config`, in every form
below, that sets or may set `build.rustflags`, `build.rustdocflags`,
`target.<triple>.rustflags` (any triple, `cfg(...)` tables included),
`build.incremental` or `build.target`. So `TomlSetting` carries the
whole dotted `key`, `table` being its first segment, and the rule
refuses a key that is a prefix of, or extends, one of those (so
`build={rustflags=[..]}` and `target={..}` are refused; `build.jobs` and
`target.<triple>.linker` are not). The rule is named
`Rule.FINGERPRINTED_CONFIG_IN_TASK` and its findings
`fingerprinted_config_findings`. The admitted override does not widen.

`task_source_scan.py` gains `config_overrides(source)`. It reads each
string node once, in one form, and never a docstring or an f-string's
constant part, as `cargo_invocations` skips them:

- in a tuple or list of arguments, including one with a starred
  element: a `"--config"` element followed by its value element, and a
  `"--config=<value>"` element. A string element of such a tuple or list
  is read only as an element, never again as a command string;
- in any other string or f-string in which a whitespace-separated word
  is `--config` or starts with `--config=`: the string is tokenised as a
  shell would (so `--config 'profile.release.lto="thin"'` unquotes), or,
  if it cannot be (an unclosed quote), split on whitespace, and each
  `--config <value>` or `--config=<value>` in it is read;
- among a call's positional arguments, a `"--config"` argument followed
  by another positional argument, its value, and a `"--config=<value>"`
  argument with a non-empty value (`run("jj", "--config", value)`). Any
  other positional string is still read by the command-string form
  below, so `c.run("<tool> --config <value>")` is read;
- a string that is exactly `--config` or `--config=`, outside an
  argument tuple or list and with no positional argument after it in a
  call, names the flag (`"--config" in arguments`,
  `argument.startswith("--config=")`, `arguments.index("--config")`) and
  is no override. Any other
  `--config` with no value after it (the last element of an argument
  list, the last word of a longer string) is an override whose value the
  scan cannot read;
- a value element is read as written when it is a string, as its text
  with each interpolation written `{}` when it is an f-string, and as the
  module string constant it names when it is a name, as
  `environment_assignments` resolves keys; any other element is
  unreadable.

Each override's value is classified once:

```python
@dataclasses.dataclass(frozen=True)
class TomlSetting:
    text: str
    table: str


@dataclasses.dataclass(frozen=True)
class ConfigFilePath:
    text: str


@dataclasses.dataclass(frozen=True)
class UnreadableValue:
    source: str


type ConfigValue = TomlSetting | ConfigFilePath | UnreadableValue


@dataclasses.dataclass(frozen=True)
class ConfigOverride:
    value: ConfigValue
    line: int
    command: CommandWords
```

A value holding a literal `=` is a `TomlSetting`, whose `table` is the
first segment of the dotted TOML key before that `=`, a quoted segment
unquoted and TOML's whitespace around the dots allowed (so
`profile={release={lto=true}}` has table `profile`); it is an
`UnreadableValue` instead when that first segment holds `{}`. A value
with no `=` is a `ConfigFilePath`, which cargo reads as a config file,
unless it holds `{}`, when it too is an `UnreadableValue`. `CommandWords`
holds the words of the argument list or string the override sits in,
each a `LiteralWord`, an `InterpolatedWord` (`{}`) or a `SourceWord` (a
non-literal element as its unparsed source, such as
`str(CANARY_CROSS_TARGET_DIR)` or `*shipped.arguments`). It answers only
plain word queries: `passes(flag, word)`, true when the literal flag is
followed by that word; `values_of(flag)`; `contains(word)`; and
`words_starting(prefix)`. What
those words mean to cargo stays in the rule module.

`rust_cache_rules.py` gains the rule, its admitted override and their
findings:

```python
@dataclasses.dataclass(frozen=True)
class AdmittedProfileOverride:
    setting: str
    package: str
    target_dir_expression: str

    def admits(
        self,
        override: ConfigOverride,
        overrides: Sequence[ConfigOverride],
        root: Path,
    ) -> bool:
        return (
            self.covers(override)
            and sum(map(self.covers, overrides)) == 1
            and _compiles_only_workspace_members(root, self.package)
        )

    def covers(self, override: ConfigOverride) -> bool:
        words = override.command
        return (
            isinstance(override.value, TomlSetting)
            and override.value.text == self.setting
            and _selected_packages(words) == (LiteralWord(self.package),)
            and not _selects_every_member(words)
            and words.passes(
                "--target-dir", SourceWord(self.target_dir_expression)
            )
        )


CROSS_COMPILED_CANARY_DEBUG_ASSERTIONS = AdmittedProfileOverride(
    setting="profile.release.debug-assertions=true",
    package="test-loopback-canary",
    target_dir_expression="str(CANARY_CROSS_TARGET_DIR)",
)
ADMITTED_PROFILE_OVERRIDES = (CROSS_COMPILED_CANARY_DEBUG_ASSERTIONS,)
```

- `Rule.PROFILE_OVERRIDE_IN_TASK`: "a task passes cargo a --config that
  sets, or may set, a profile key, which no key input covers".
- `_may_set_profile(override)`, beside `_fingerprint_variable`: an
  `UnreadableValue`, or a `TomlSetting` whose table is `profile`. The
  policy stays in the rule module; the scanner only reads and
  classifies.
- `profile_override_findings(repository)`, called from
  `rust_cache_findings` beside `_fingerprint_variable_findings`: every
  override under `tasks/` for which `_may_set_profile` holds is a
  finding, naming its `path:line` and its setting, or, for an
  unreadable value, its source and why (no value follows `--config`, or
  the value is not a literal), unless an admitted override admits it.
  Two commands the admitted override covers are both reported: it
  admits one. The same setting in a command it does not cover is
  reported alone.
- `_selected_packages(words)`: the word after every literal `-p` and
  `--package`, plus, as selections that never match, a trailing `-p` or
  `--package` with no word after it and any word `words_starting` finds
  for `-p` or `--package` in another spelling (`--package=accelerator`,
  `-paccelerator`), so only the exact pair `-p test-loopback-canary` is
  covered; `_selects_every_member(words)`: a literal `--workspace` or
  `--all`. The opaque `*shipped.arguments` word is trusted to add
  neither, since 5.6 step 2 pins the shipped argv to `--release
  --target <triple>`.
- `_compiles_only_workspace_members(root, package)`: the package's
  manifest under `cli/` names only path dependencies on workspace
  members, each of which does the same, read across every dependency
  table (normal, dev, build and target-specific) by resolved package
  name, as the seam's reverse check reads them (D17), visiting each
  member once so a dev-dependency cycle ends the walk; it shares that
  check's dependency reader, extracted into a test helper both import,
  rather than walking the tables a second way. The reader moves into
  `tests/unit/tasks/cargo_manifests.py`, and D17's "Enforced at" moves
  with it. A `{ workspace = true }`,
  registry or git dependency, a path outside the workspace, or a missing
  manifest does not hold; it never raises. For the canary that is the
  seam and nothing else, so every unit the override fingerprints is one
  rust-cache prunes before saving.

TDD:

1. **Red** (`test_task_source_scan.py`), `config_overrides`
   parametrised over each form, each asserting exactly one override
   (`[override] = config_overrides(source)`) with its classified value:
   `("cargo", "build", "--config", "profile.release.lto=true")`; the
   list form; `(*shipped.arguments, "--config",
   "profile.release.debug-assertions=true")`; a
   `"--config=profile.release.lto=true"` element; a command string with
   `--config profile.release.lto=true`, and one with a shell-quoted
   value; an f-string `--config profile.{name}.lto=true`; an f-string
   whose constant part alone holds a whole override; a value named by a
   module constant; `run("jj", "--config", "profile.release.lto=true")`,
   the call form. Each is a `TomlSetting` with table `profile`, as are
   the keys `"profile".release.lto=true`, `'profile'.release.lto=true`,
   `profile . release.lto=true` and `profile={release={lto=true}}`. Each
   of these is an `UnreadableValue`: a local variable,
   `f"--config={setting}"`, `f"--config {setting}"`,
   `("--config", f"{setting}")`, `("--config", "profile." + key)`, a
   trailing `("--config",)`, a string ending `--config`, an f-string
   whose key starts `{section}.`, and a string with an unclosed quote
   naming `--config {setting}`. `profiler.x=1` has table `profiler`;
   `jj --config git.colocate=false`, as `tasks/measure.py` writes it in
   both its literal and f-string forms, has table `git`; `npx playwright
   test --config playwright.docker.config.ts`, and a refusal message
   naming `--config` before an ordinary word, are `ConfigFilePath`s.
   `--config-dir`, a docstring mentioning `--config
   profile.release.lto=true`, `"--config" in arguments` and
   `argument.startswith("--config=")` are no override. An override
   records its line and its command words, each of its kind, which
   `passes`, `values_of`, `contains` and `words_starting` read. A
   positional command string `c.run("tool --config
   profile.release.lto=true")` is read; `arguments.index("--config")`
   is no override.
2. **Red** (`test_rust_cache_workflow.py`, `RULE_FIXTURES`, appended to
   a copy of the repository by `_appended_to_a_task_module`, each
   reporting only `Rule.PROFILE_OVERRIDE_IN_TASK`). The fixtures take
   the shapes `tasks/` writes, `CargoCommand` argument tuples and
   commands not led by a compiling `cargo` word, so the cargo-helper
   rule stays silent; step 1 keeps the `cargo`-led forms. They are: a
   profile override in each such argument form, including
   `f"--config {setting}"`; an unreadable `--config` value;
   `profile.release.debug-assertions=true` added to arguments built as
   the shipped cross-compile's are today (`--release --target
   <triple>`), selecting neither the canary nor its target dir; the
   canary's argument tuple with `profile.release.lto=true` in place of
   debug assertions, and with `profile.dev.debug-assertions=true`, so
   the admitted override cannot cover a different profile key or
   profile; the canary's tuple with `str(CLI_TARGET_DIR)` as its target
   dir; with `-p accelerator` in place of `-p test-loopback-canary`;
   with `-p accelerator` added; with `--package accelerator` added; with
   `--package=accelerator` added; with `-paccelerator` added; with a
   trailing `-p`; with `--workspace` added; with `--all`
   added; and with `-p`
   and `test-loopback-canary` not adjacent.
3. **Red** (`test_rust_cache_workflow.py`, a minimal `tasks/` and `cli/`
   tree in `tmp_path`, asserting on `profile_override_findings`, so the
   result does not depend on whether 5.6 has landed nor on the
   workflow): one use of the canary's exact override in a command
   selecting the canary and its target dir yields no finding; a second,
   identical use in another module is refused, both uses named; the one
   use is refused once the canary's manifest gains a third-party
   dependency, in a normal, a dev, a build and a target-specific table,
   each as `regex = "1"`, `regex = { workspace = true }` and a git
   dependency, and once the seam's does; once the canary's manifest is
   missing; once its seam dependency is a path outside `cli/`, or on a
   directory that is no workspace member, even renamed with `package =
   "test-loopback-seam"`; not refused when the seam dev-depends on the
   canary by path, a cycle the walk ends; and not refused for a path
   dependency renamed with `package =` to the seam.
   `ADMITTED_PROFILE_OVERRIDES` is exactly
   `(CROSS_COMPILED_CANARY_DEBUG_ASSERTIONS,)`, so a second admitted
   override is a reviewed test change.
4. **Red**: `_copied_repository` also copies `cli/Cargo.toml` and every
   member manifest `cli_member_manifests` (`tasks/shared/paths.py`)
   names, nested members such as `visualiser/server` included, so a
   copied repository admits the canary's override as the real one does;
   a test pins that a copy carries each of them.
5. **Regression**: every existing environment-assignment case in
   `RULE_FIXTURES` and `test_task_source_scan.py` passes unedited and
   still reports only `Rule.FINGERPRINT_VARIABLE_IN_TASK`, the
   `test:unit:cli` `RUSTFLAGS` exception included, before and after 5.6
   puts the canary's override in `tasks/build.py`. New: a
   `CARGO_PROFILE_RELEASE_DEBUG_ASSERTIONS` environment assignment
   appended inside a function that builds the canary's command, without
   its `--config` (so it is never a second use), reports
   `Rule.FINGERPRINT_VARIABLE_IN_TASK` alone: the environment form is
   refused beside the canary's command; a non-profile `--config`
   (`jj --config git.colocate=false`) appended in each argument form
   breaks no rule; and nor does a config file path (`--config
   playwright.docker.config.ts`).
   `test_the_workflow_and_tasks_break_no_rust_cache_rule` stays green
   on the real repository, 5.3's naming of the flag included.
6. **Green**: `config_overrides`, the value classes, `CommandWords`,
   the rule, the admitted override and `profile_override_findings`.
7. **Refactor**: one iterator over `tasks/` modules shared by the
   environment, cargo-call and override scans. `NAMED_EXCEPTIONS` keeps
   its name and shape: the two admissions differ in what they check.

`tasks/README.md` "Compiling cargo calls" gains a paragraph, since no
document describes the rule today (widened by D20 to name the
non-profile settings, so the "does not yet read" clause below is
dropped): a task never sets a variable cargo
fingerprints (the rustflags variables, `CARGO_PROFILE_*`,
`CARGO_INCREMENTAL`, `CARGO_BUILD_TARGET`) nor passes cargo a
`--config` that sets a `profile` key, in any argument form, because no
rust-cache key input covers either and cached units would rebuild; a
`--config` whose value the rule cannot read is refused too, whatever
tool it is passed to, and the rule does not yet read the `--config`
forms of the non-profile settings; the two admitted cases are
`test:unit:cli`'s `RUSTFLAGS` under `cargo-llvm-cov` and the
cross-compiled canary's `profile.release.debug-assertions=true`,
admitted once, in a command selecting `test-loopback-canary` alone and
its own target dir, while the canary compiles workspace members alone;
adding one is a reviewed test change in `test_rust_cache_workflow.py`.

### 5.6 The cross-compiled canary scan on the release path

**File**: `tasks/build.py`, `tasks/shared/paths.py`
**Changes**: inside `cli_cross_compile`, after each triple's shipped
binaries are scanned and staged, cross-compile the canary with
`test-loopback` for that triple and refuse to continue unless the
test-loopback scan sees its marker. Nothing it builds is staged.
`CANARY_CROSS_TARGET_DIR = CLI_TARGET_DIR / "canary-cross"` joins
`tasks/shared/paths.py`. The marker test `_assert_no_test_loopback`
makes moves, unchanged, into a predicate both scans share, so the
canary proof depends on the marker being seen, not on which exception a
scan raises.

```python
def shipped_cli_cross_compile(triple: str) -> CargoCommand:
    return _cross_compile(triple, CLI_WORKSPACE_CARGO_TOML)


def _canary_cross_compile(triple: str) -> CargoCommand:
    shipped = shipped_cli_cross_compile(triple)
    return dataclasses.replace(
        shipped,
        arguments=(
            *shipped.arguments,
            "-p",
            "test-loopback-canary",
            "--features",
            "test-loopback",
            "--target-dir",
            str(CANARY_CROSS_TARGET_DIR),
            "--config",
            "profile.release.debug-assertions=true",
        ),
    )


def _carries_test_loopback_marker(binary: Path) -> bool:
    return TEST_LOOPBACK_MARKER_SUFFIX in binary.read_bytes()


def _prove_scan_sees_cross_compiled_canary(
    context: Context, triple: str
) -> None:
    run_cargo(context, _canary_cross_compile(triple), pty=True)
    canary = (
        CANARY_CROSS_TARGET_DIR / triple / "release" / "test-loopback-canary"
    )
    _assert_magic_bytes(canary, triple)
    if not _carries_test_loopback_marker(canary):
        raise RuntimeError(
            f"{canary}: the test-loopback scan does not see the marker in a "
            "canary built with test-loopback, so it cannot be trusted to "
            "guard this triple's release artefacts"
        )
    print(f"test-loopback scan: sees the canary's marker on {triple}")
```

`cli_cross_compile` uses `shipped_cli_cross_compile` for its own build
and calls `_prove_scan_sees_cross_compiled_canary` last in each triple's
iteration; its docstring says it also proves the scan on each triple.
`_assert_no_test_loopback` raises when `_carries_test_loopback_marker`
holds, with its message unchanged. The canary gets `_assert_magic_bytes`,
so the binary scanned is one linked for this triple's format, but not
`_assert_static_elf`: static linking has no bearing on whether the
marker survives, and it would add a refusal unrelated to the property.

The canary's command is the shipped cross-compile's plus only what
selects the canary, its feature, its own target dir and debug assertions
on, so the canary is linked by the same `zigbuild` path, profile and
environment as the shipped artefacts. Its own target dir keeps the debug
assertion change from touching the shipped artefacts' build, and its
`--config` is admitted by 5.6a's widened cache rule only as
`CROSS_COMPILED_CANARY_DEBUG_ASSERTIONS`, whose conditions (that exact
setting, `-p test-loopback-canary` as the only package selected and no
`--workspace` or `--all`, `--target-dir str(CANARY_CROSS_TARGET_DIR)`
written as that expression, one use in `tasks/`, and a canary compiling
workspace members alone) this command must keep meeting. It is never
on the shipped command, whose `--config` the fidelity check refuses. If
the pinned cargo-zigbuild ever dropped the flag, the canary would build
with debug assertions off, hit its own `compile_error!` and stop the
cross-compile: closed, not open.

TDD (`tests/unit/tasks/test_build.py`, class
`TestProveScanSeesCrossCompiledCanary`, and `TestCompilingBuilds`):

1. Red: passes, printing one `test-loopback scan:` line, on a fake
   canary of the triple's format carrying
   `ACCELERATOR_CANARY_TEST_LOOPBACK_MARKER`; fails, with the message
   above and naming the path under
   `cli/target/canary-cross/<triple>/release/test-loopback-canary`, on
   one without it; fails on a canary of the wrong format; raises, not
   returns, when no canary was built at that path.
2. Red (`TestCompilingBuilds`): `cli_cross_compile`'s argvs are, per
   triple, the shipped `cargo zigbuild` argv followed by the canary's,
   whose arguments begin with `shipped_cli_cross_compile(triple)`'s and
   add exactly `-p test-loopback-canary --features test-loopback
   --target-dir <canary-cross> --config
   profile.release.debug-assertions=true`, and the shipped argv carries
   no `--config`; the existing
   `test_each_cross_compile_prints_cargos_messages_through_a_pty` is split
   so the server keeps its one-command expectation.
3. Red: `cli_cross_compile` stops when the canary lacks the marker and
   stages nothing from `cli/target/canary-cross`.
4. Red: the existing `_assert_no_test_loopback` tests still pass through
   the predicate, with their messages unchanged.
5. Red (`test_rust_cache_workflow.py`): on the real repository,
   `CROSS_COMPILED_CANARY_DEBUG_ASSERTIONS` covers exactly one override,
   the one `_canary_cross_compile` passes, and admits it; it fails until
   step 6's code lands, so an admitted override left with no use cannot
   stand. `test_the_workflow_and_tasks_break_no_rust_cache_rule`, every
   `RULE_FIXTURES` case (on copies that now carry the canary's override
   and, by 5.6a step 4, the `cli/` manifests) and
   `test_a_cargo_variable_in_a_job_env_block_breaks_no_rule` stay green
   with the canary's override in place.
6. Green: the code above; `staging_nothing` stubs
   `_carries_test_loopback_marker` to return true, beside its existing
   `_assert_magic_bytes` stub, not the whole proof, so both `run_cargo`
   calls stay observable to step 2; step 3 overrides the predicate to
   false. The expected canary argv ends with the
   `--message-format=json-render-diagnostics` that `run_cargo` appends.
7. Refactor: none expected beyond naming.

The gate change's pull request has its own merge precondition, whether
or not 5.1 and 5.1b's manual run came earlier (the canary does not exist
before 5.2): a manual `build:cli:cross-compile` on Apple silicon, in the
clean environment 5.1 records, recording the scan seeing the canary's
marker on all four triples, one canary rustc invocation per triple
(`-v`) showing `-C debug-assertions=on`, the time the four canary builds
and scans add, and, from `--timings`, the time the canary and seam add
inside the four shipped cross-compiles, for the merge-to-prerelease
prediction.

### Progress

- [x] 5.1 The build-stamp check on the release path:
      `tasks/shared/launcher_build_stamp.py`, `clock.utc_now`,
      `assert_launcher_carries_build_stamp` and its host wrapper,
      `git.head_commit_time`, `_verify_staged_launchers` in both prepare
      tasks, the entrypoint anchor and the release stamp's shape in
      `version_stamp.rs`.
- [x] 5.1b, release-path half: `build_timestamps_in` and
      `assert_staged_launchers_carry_build_stamp`, called by
      `_verify_staged_launchers` after the host check.
- [x] 5.3 The fidelity check: `tasks/shared/release_fidelity.py`, with
      `env` read at workflow, job and step level in
      `tasks/shared/ci_timing/workflow.py`, and the scan's marker named
      `TEST_LOOPBACK_MARKER_SUFFIX` in `tasks/build.py`; each case red on
      a stub first (48 of 57 failed, the 9 passing ones being the
      "matches" cases).
- [x] 5.1b, launcher half: `greppable` on the commit and the build
      timestamp, with `greppable_passes_a_present_value_through`.
- [x] Manual Apple silicon cross-compile for 5.1 and 5.1b, run locally
      on 2026-12-26 (logs kept outside the repository; to be copied into
      the pull request that first puts 5.1 on the release path):
      - toolchain: `rustc 1.90.0 (1159e78c4 2025-09-14)`, host
        `aarch64-apple-darwin`, LLVM 20.1.8; zig 0.13.0; cargo-zigbuild
        0.23.0; macOS 26.3 (25D125); Xcode 26.6 (17F113);
      - clean environment: `VERGEN_IDEMPOTENT`, `SOURCE_DATE_EPOCH` and
        every rustflags variable unset; the only `CARGO_*`/`RUST*`
        variables were `CARGO_HOME`, `RUSTUP_HOME` and
        `RUSTUP_TOOLCHAIN=1.90.0`; no cargo config file in `cli/`, any
        directory above it, or `CARGO_HOME`;
      - the window opened at `@-`'s commit time from `jj` (the brief
        forbids running git), not `git.head_commit_time`, and closed with
        `clock.utc_now()`;
      - without `greppable` (351 s cross-compile): the host check passed
        (`build stamp: accelerator-darwin-arm64 reports
        2026-12-26T23:15:58.598682000Z`); the four-launcher check passed
        on `darwin-arm64`, `linux-arm64` and `linux-x64` and **failed on
        `darwin-x64`**, `found: none`, as the commit did before `96c76a05`;
      - with `greppable` (25 s incremental cross-compile, the launcher
        recompiled, its build script's stamp kept): the host check and
        all four launchers passed, `darwin-x64` now embedding
        `2026-12-26T23:17:14.325004Z`.
- [x] Manual re-run of 5.1, 5.1b and 5.6 with the release jobs'
      pinned toolchain, on this Mac (Apple silicon), 2026-12-28, after
      PR #358's first review (D33–D39):
      - toolchain: `uv run --frozen invoke build.cli-cross-compile`, so
        `.venv/bin` leads `PATH`: cargo-zigbuild 0.22.3 and `python3 -m
        ziglang` 0.16.0, the `uv.lock` pins the release jobs run;
        `rustc 1.90.0 (1159e78c4 2025-09-14)`, LLVM 20.1.8; macOS 26.3
        (25D125); Xcode 26.6 (17F113). Locally `mise run` would not use
        them: `~/.local/bin`, which holds cargo-zigbuild 0.23.0, comes
        before `.venv/bin` on this Mac's `PATH`, which is how the
        2026-12-26 runs got zig 0.13.0;
      - clean environment as recorded for 5.1 (`VERGEN_IDEMPOTENT`,
        `SOURCE_DATE_EPOCH` and every rustflags variable unset; only
        `CARGO_HOME`, `RUSTUP_HOME`, `RUSTUP_TOOLCHAIN=1.90.0`; no cargo
        config file in reach); the four triples' target dirs and
        `cli/target/canary-cross` removed first, so every crate and C
        dependency built under zig 0.16.0; the window opened at `@-`'s
        commit time from `jj` and closed with `clock.utc_now()`;
      - without `greppable` on the build timestamp (286 s cross-compile):
        the host check passed (`build stamp: accelerator-darwin-arm64
        reports 2026-12-28T11:24:18.730950000Z`); the four-launcher
        check passed on `darwin-arm64`, `linux-arm64` and `linux-x64` and
        **failed on `darwin-x64`**, `found: none`;
      - with `greppable` (20 s incremental cross-compile): the host check
        and all four launchers passed, `darwin-x64` embedding
        `2026-12-28T11:25:31.339986Z`;
      - the cross-compiled canary scan, now through
        `_assert_no_test_loopback` itself (D39), saw the canary's marker
        on all four triples in both runs, each canary rustc invocation
        carrying `-C debug-assertions=on` under
        `cli/target/canary-cross/<triple>`; cargo reported 0.21–0.25 s
        for each canary build;
      - no `.intentionally-empty-file.o` was left in the workspace root;
      - every result matches the zig 0.13.0 runs of 2026-12-26: the
        toolchain difference changed no outcome.
- [x] 5.6a The widened cache rule: `config_overrides` and its value
      and word classes in `tests/unit/tasks/task_source_scan.py`;
      `Rule.FINGERPRINTED_CONFIG_IN_TASK`, the admitted override and
      `fingerprinted_config_findings` in `rust_cache_rules.py`, widened
      to the non-profile settings (D20); the manifest reader shared in
      `tests/unit/tasks/cargo_manifests.py`; copies of the repository
      carry the `cli/` manifests; one iterator over `tasks/` modules;
      the README paragraph. Red on collection first, and with the rule
      stubbed to admit nothing 73 of the 85 new cases failed (the 12
      passing are the cases that must break no rule).
- [x] 5.2 The canary crate, `cli/test-loopback-canary`: workspace
      member with its lockfile entry, inherited fields and `[lints]`,
      role `test-support` (which `lint:crate-dependencies:check`
      accepts for a binary), its `_EXPECTED_DECLARATIONS` row, a
      `cli/pup.ron` deny-list rule like the seam's and the
      command-runner alternation entry, a probe pair, and an exempt
      entry in `tasks/public_api.py`; the seam's reverse check exempts
      `test-loopback-canary` by that exact name (red first, and a
      fixture member named `test-loopback-canary-2` is still refused).
      Departures from the library checklist, for the pull request: it
      is a binary (`src/main.rs`, no library surface); its pup probe
      drives a synthetic `lib.rs`, as every probe pair does; and `main`
      carries `#[allow(clippy::missing_const_for_fn, reason = ...)]`,
      since without the feature its body is empty and a binary's `main`
      cannot be `const`. `pup:check`, `public-api:check`,
      `deny:check`, `lint:crate-dependencies:check` and `cli:check`
      exit 0.
- [x] `shipped_cli_cross_compile(triple)` named in `tasks/build.py`;
      `cli_cross_compile` builds through it.
- [x] 5.4 The rewritten lane: `canary_builds`, the two property checks
      and their violating copies, the live fidelity check, the rustc-flag
      check, the cargo-backed precedence check and the canary's compile
      guard; `guarded_release_check` and its five cases kept byte for
      byte. Red: the new tests against the old module errored with
      `fixture 'canary_builds' not found`; then the cargo-backed
      precedence test failed twice against the resolver, which modelled
      cargo wrongly (D21, D22), and passed once it was corrected. The
      lane passed twice in a row afterwards (13 passed each time).
- [x] Manual: the lane's local wall time on this Mac (Apple silicon),
      the canary and seam cleaned from the target dir by the lane's own
      fixture, with the five-crate check warm: 2.2–2.4 s of pytest,
      3.3–3.6 s for the mise task, over three runs. This is C for
      Phase 3's residual bound, written into the ledger's ubuntu bounds
      as 3.6 s by the follow-up below (D24).
- [x] 5.6 The cross-compiled canary scan: `CANARY_CROSS_TARGET_DIR`,
      `_canary_cross_compile`, `_carries_test_loopback_marker` (shared
      by `_assert_no_test_loopback`) and
      `_prove_scan_sees_cross_compiled_canary`, called last in each
      triple's iteration of `cli_cross_compile`. Red: the build tests
      failed on import, and the cache rule's real-repository test found
      no use of the admitted override until the canary's command landed.
- [x] Manual gate-change cross-compile on Apple silicon, 2026-12-26, in
      the clean environment recorded for 5.1 (same toolchain), with
      `CARGO_TERM_VERBOSE=true` and `cli/target/canary-cross` removed
      first:
      - the scan saw the canary's marker on all four triples
        (`test-loopback scan: sees the canary's marker on <triple>` for
        `aarch64-apple-darwin`, `x86_64-apple-darwin`,
        `aarch64-unknown-linux-musl`, `x86_64-unknown-linux-musl`);
      - each triple's canary rustc invocation carried `-C
        debug-assertions=on` (and the seam's too), under
        `cli/target/canary-cross/<triple>`;
      - the four canary builds and scans took 1.63, 1.60, 1.73 and
        0.89 s, 5.8 s in all, measured from each shipped build's
        `Finished` line to the scan's line (so including the shipped
        binaries' staging checks), **under** the 8–20 s predicted;
      - `--timings`, with the canary and seam cleaned from each
        triple's shipped target dir, gave the canary and seam units
        10.75 s (`aarch64-unknown-linux-musl`), 7.07 s
        (`x86_64-unknown-linux-musl`), 1.64 s (`aarch64-apple-darwin`)
        and 1.69 s (`x86_64-apple-darwin`), 21.2 s of unit time in all,
        **above** the 0–15 s predicted. Cleaning the seam also relinks
        the five seamed binaries, so the canary linked beside eight
        other units; on the musl triples its unit time is mostly that
        contention, not wall time the shipped build gains, which the
        report cannot isolate.
- [x] Phase checks: `mise run fix && mise run check` exit 0; bare
      `mise run` exited 0 on its second run (the first failed only in
      `test:integration:design-automation`, whose browser archive
      download from the v1.24.0-pre.142 release timed out after 900 s;
      the lane passed alone, then the whole run passed);
      `test:integration:release-guard` passed twice in a row; `pup:check`,
      `public-api:check`, `deny:check` and `test:integration:pup`'s
      canary probes exit 0.
- [x] Follow-up, the cache rule's test cost (D23): the 43
      fingerprinted `--config` sources and the 7 that set nothing cargo
      fingerprints now run `rust_cache_findings` against
      `MinimalRepository` (a `tmp_path` `tasks/`, `cli/` manifests and
      an empty `mise.toml`, the canary's command in it), not a copy of
      the repository. Each refusing case also asserts its finding is in
      the module it was written to, so the canary's own command stays
      admitted beside it; a new case pins that the minimal repository
      breaks no rule. On the real repository stay the clean-repository
      case, the canary's override covering its one use, and two
      breakage cases in `RULE_FIXTURES` (a profile `--config` in an
      argument list, and the canary's command overriding another
      profile key) proving the rule is in the real rule set and its
      exception does not widen. Every pre-existing environment-variable
      case keeps its repository copy, unedited. Red: with
      `fingerprinted_config_findings` dropped from `rust_cache_findings`
      43 of the 51 moved cases failed (the 8 passing must break no
      rule), and with `ADMITTED_PROFILE_OVERRIDES` empty all 51 failed.
      `mise run test:unit:tasks --filter "test_rust_cache_workflow or
      test_task_source_scan"` on this Mac (Apple silicon), the lane's
      own serial pytest: before 211.2 s (pytest 208.9 s, 201 tests),
      after 102.5 s (pytest 97.8 s, 204 tests). The same two modules
      under `uv run pytest -n auto`: before 26.8 s (pytest 24.3 s),
      after 12.2 s (pytest 11.6 s). Most of what remains is the
      pre-existing environment-variable cases, each still a repository
      copy.
- [x] Follow-up, C into the ledger (D24): the ubuntu bounds in the
      design note and the iteration's Predicted saving field are now
      fast 61.6 s to 95.6 s and slow 85.6 s to 119.6 s, with the
      Apple-silicon caveat. Phase 3 step 3 stays unticked, since its
      macOS prediction waits for `e1-release-guard-macos-6`.
- [x] Follow-up, the stray `.intentionally-empty-file.o` (D25): no
      change. cargo-zigbuild probes each target's C and C++ include
      paths by running its zig wrapper with `-E <cache dir>/
      .intentionally-empty-file.{c,cpp} -v`, no `-o`, in the caller's
      working directory, which for the release tasks is the checkout
      root. zig 0.13.0 writes that preprocessing to
      `.intentionally-empty-file.o` in the working directory (seen for
      `x86_64-macos-none`); zig 0.16.0, the `ziglang` that `uv.lock`
      pins, writes nothing, probed for all four targets in C and C++
      through cargo-zigbuild 0.22.3's wrapper, the locked version.
      cargo-zigbuild tries `python3 -m ziglang` before a `zig` on
      `PATH`, so the release jobs, running in the uv environment, use
      0.16.0. The manual cross-compile used `~/.local/bin`'s
      cargo-zigbuild 0.23.0 with mise's zig 0.13.0, outside that
      environment. `commit_version` runs `git add .`,
      `_assert_no_leaked_artifacts` does not match a `.o`, and
      `.gitignore` does not cover the file, so the file would be swept
      into the version-bump commit only if an older zig ran in the
      checkout, which the locked toolchain does not.
- [x] Follow-up checks: `mise run fix && mise run check` exit 0; the two
      cache-rule modules pass (204 tests); `test:integration:release-guard`
      passes (13 tests); bare `mise run` exits 0 on its first run.
- [x] 5.5 Documentation: `RELEASING.md` step 5 and the post-stable
      recovery paragraph; `tasks/README.md` "The test-loopback release
      guard" rewritten (canary, seam, fidelity check, cross-compiled
      canary scan, both build-stamp checks, `greppable`; the "relinks
      only the binaries" sentence dropped) and "Five packages declare
      `test-loopback`" naming the canary; the `test-integration`
      rust-cache comment in `main.yml` (comment only); the lane's
      `mise.toml` description; and the ledger's Gate change entry,
      which `read_gate_changes` reads with nothing malformed.

### Deviations

- `utc_now` is in `tasks/shared/clock.py` and the ci-experiment modules
  outside the gate's closure import it from there, but
  `tasks/ci_experiment/wall_clock.py` keeps its own: the gate's closure
  must import only the standard library and `yaml`
  (`test_gate_closure.py`), and `gate.py` reads `utc_now` (D18).
- The entrypoint anchor (5.1 step 10) and the release stamp's shape
  (step 11) passed on their first run: they pin behaviour the code of
  steps 4–6 and vergen already had, so they had no red of their own.
- Phase 5 was started on PR #347's branch, then rebased onto
  `main@origin` at `d4370a92` once PR #347 merged; the work item
  `draft-r8d055` and its review take PR #347's versions.
- The fidelity model's exceptions are `UnmodelledProfileSourceError`
  and `UnreadableReleaseBuildError` (the latter for the workflow, the
  cross-compile command and the seam source), since ruff's N818 wants
  the `Error` suffix.
- `seam_mismatches` takes the scan's marker as `scan_marker`, which the
  lane passes from `tasks.build.TEST_LOOPBACK_MARKER_SUFFIX` (D19).
- 5.6a's rule is `Rule.FINGERPRINTED_CONFIG_IN_TASK`, with
  `fingerprinted_config_findings` and `_may_set_fingerprinted_setting`,
  not the plan's `PROFILE_OVERRIDE_IN_TASK`, `profile_override_findings`
  and `_may_set_profile`, since it also refuses non-profile settings
  (D20). `TomlSetting` carries `key`, `table` derived from it.
- The fidelity model refuses `CARGO_PROFILE_RELEASE_PACKAGE_*`
  variables instead of modelling them, and models cargo's strip under
  a package override (D21, D22), as the cargo-backed precedence test
  showed cargo does.
- The canary's LTO-only mismatch case is set through the canary's
  build environment, since cargo refuses `lto` in a package override.
- `tasks/build.py`'s existing
  `test_each_cross_compile_prints_cargos_messages_through_a_pty` was
  split into a server test and a cli test that expects the canary's
  argv after each shipped one.
- The ledger's Gate change entry writes **Replaced by** as one
  sub-bullet per guarded property, since one line could not list them.
- `zigbuild` left an `.intentionally-empty-file.o` in the workspace root
  after the manual cross-compiles; it was deleted, not committed. It
  came from the zig 0.13.0 those runs used, not the locked 0.16.0
  (D25).
- 5.6a's new cache-rule cases cost about 119 s of `test:unit:tasks`
  run serially on this Mac (87 cases; `test_rust_cache_workflow.py`
  is 203 s in all), since each fixture copied the repository and ran
  every rust-cache rule. On the user's follow-up the `--config` cases
  run against a minimal repository instead (D23), which cut the two
  modules' serial time from 211.2 s to 102.5 s.
- `_verify_staged_launchers` named its second parameter
  `release_version`, since `version` is the module `tasks/release.py`
  imports. After PR #358's first review it is gone: both prepare tasks
  call `build.assert_staged_launchers_built_from` themselves, then
  `_verify_launcher_build_stamps` (D33).
- The 2026-12-26 manual cross-compiles used mise's zig 0.13.0 and
  cargo-zigbuild 0.23.0, not the locked toolchain; they were re-run on
  2026-12-28 with the `uv.lock` pins, with the same outcomes.

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:tasks --filter "test_launcher_build_stamp or TestUtcNow or TestAssertNoTestLoopback or TestAssertLauncherCarriesBuildStamp or TestAssertStagedLaunchersCarryBuildStamp or TestHeadCommitTime or TestProveScanSeesCrossCompiledCanary or TestCompilingBuilds or test_release_fidelity or test_test_loopback_seam or test_rust_cache_workflow or test_task_source_scan"`
      passes.
- [x] The widened cache rule (5.6a, D20) refuses a `--config` profile
      override, and one setting `build.rustflags`,
      `build.rustdocflags`, `target.<triple>.rustflags`,
      `build.incremental` or `build.target`, in every argument form
      `tasks/` writes, and an unreadable `--config` value, and reads `"--config" in arguments` as no
      override; `CROSS_COMPILED_CANARY_DEBUG_ASSERTIONS` admits exactly
      one override on the real repository, the canary's, and refuses a
      second use, another profile key, another target dir, another or
      an extra package, `--workspace`, and a canary with a third-party
      or `{ workspace = true }` dependency or no manifest; every
      existing environment-assignment case passes unedited with the
      canary's override in place.
- [x] `mise run test:unit:cli --filter 'test(build_date_reads_its_vergen_key_or_unknown) | test(greppable_passes_a_present_value_through) | test(a_release_build_embeds_the_head_commit_build_time_and_target)'`
      passes.
- [x] `mise run test:integration:tasks --filter test_release` passes.
- [x] `mise run test:integration:entrypoint` passes.
- [x] `mise run test:integration:release-guard` passes twice in a row
      locally, with the five `does_not_compile` cases unchanged.
- [x] `mise run check` and then bare `mise run` exit 0.

#### Manual Verification

The three manual cross-compiles below were run on 2026-12-26/27 and are
recorded under Progress; each stays unticked until its record is copied
into the pull request that carries it (Phase 7).

- [x] The lane's local wall time, with the canary and seam cleaned from
      the target dir, is recorded for Phase 3's residual bound.
- [x] The manual release-launcher run of 5.1 is recorded, with its
      toolchain and clean-environment evidence, in the pull request that
      first puts 5.1 on the release path, before it merges.
- [x] The manual cross-compile of 5.1b is recorded twice, without and
      with `greppable`: per triple, whether
      `assert_staged_launchers_carry_build_stamp` passed; recorded in the
      pull request that first puts 5.1b on the release path, before it
      merges.
- [x] The gate change pull request's own manual cross-compile records
      the cross-compiled canary scan seeing the marker on all four
      triples, each canary's `-C debug-assertions=on`, the seconds the
      four canary builds and scans added, against the 8–20 s predicted,
      and the canary and seam's share of the shipped cross-compiles,
      against 0–15 s, before it merges.
- [x] The pull request diff leaves `guarded_release_check`, its test, the
      task's name, `run`, `depends` and the lane's target dir unchanged.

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
   --candidate ... --os ubuntu --figure job:test-integration`, and on
   macOS with `--os macos --cpus 3`, and record the critical path per
   class.
4. Run `mise run measure:check-coverage -- --run <candidate-run-id> ...
   --mapping` over the candidate arms' runs on both OSes, with the Gate
   change entry in the ledger, and record that every removed reference is
   accounted for.
5. Record in each iteration: run IDs per arm, decision, speed classes,
   measured saving against the falsifier, the restore state of every
   repetition, and each repetition's runner image name and version. The
   canary adds a workspace member, so the candidate's `Cargo.lock` hash
   differs from the base's and its rust-cache restore falls back to a
   prefix match while the baseline's matches exactly; `measure:ci-run`
   must show third-party units still restoring warm in the candidate,
   and the iteration records the difference in restore. A shortfall or a regression waits on the user's dated
   decision. If a macOS arm lacks 5 runs per class after five working
   days of the experiment clock, the counts and run IDs go to the user for
   the macOS judging figure.

### Progress

- [x] Rebased onto `main@origin` at `35e6e833` (the merge of PR #349,
      after #348) after `jj git fetch`; the work item's References, the
      ledger's E1 iterations and `last-sync.json` (merged with the
      coordinator's three-way merge, every item entry of both sides
      kept) resolved keeping both sides; the probe-precision references
      moved to PP-1075 and PP-1076; the canary's lock entry brought up
      to `1.24.0-pre.143`. `mise run fix`, `mise run check` and bare
      `mise run` exit 0 at `3718555e`.
- [x] Rebased again onto `main@origin` at `93db87e0` (the merge of
      PR #357, after #353, #354 and #356) after `jj git fetch`; the work
      item's `blocked_by` and Dependencies and `last-sync.json` (the
      coordinator's three-way merge, every item entry of both sides
      kept) resolved keeping both sides; the canary's lock entry brought
      up to `1.24.0-pre.144` and a **Re-runs** field added to the three
      earlier PP-1022 iterations. `mise run fix`, `mise run check` and
      bare `mise run` exit 0 at `246d2a45`.
- [x] Step 1: the prediction and falsifier reached GitHub in the
      experiment's candidate commit, which carries the ledger and was
      pushed before the first run; no bookmark was pushed (see
      Deviations).
- [x] Step 2, ubuntu: `release-guard-canary-ubuntu`, base `35e6e833`,
      candidate `8f439ddf`; 10 baseline and 6 candidate repetitions, all
      passing; the target met in the fast class.
- [x] Step 3, ubuntu: accepted in the fast class, 324.0 → 245.0 s, a
      79 s saving inside the predicted 61.6–95.6 s; the slow class too
      thin (no candidate run in it).
- [x] Step 5, ubuntu: run IDs, decision, speed classes, measured saving
      against the falsifier, every repetition's restore state (baseline
      full match, candidate prefix match, no third-party crate compiled)
      and runner image (`ubuntu-26.04` `20261214.36.1`) recorded in the
      iteration.
- [x] Step 2, macOS: `release-guard-canary-macos` was ruled out by
      baseline rep 7's failure (run 52111435318) in the base's
      `test:integration:entrypoint`, not the daemon flake, after 4
      baseline and 2 candidate repetitions had landed. The user decided
      on 2026-12-27 to start a new slug now and fix the launcher
      cache-lock flake in parallel as its own item (D28).
      `release-guard-canary-macos-2`, same base and candidate, was
      ruled out in turn by baseline rep 2's failure (run 52134378830)
      on the design-automation daemon flake (`draft-adaz61`), after 1
      baseline and no candidate repetition had landed. No further slug
      was started then; macOS waited on the user's decision.
      On the user's decisions of 2026-12-27 and 2026-12-28 (D29), both
      flakes were fixed on `main` (PRs #353 and #354) and the stack was
      rebased onto `main@origin` at `93db87e0` (the merge of PR #357,
      PP-1083). `release-guard-canary-macos-3`, base `93db87e0`,
      candidate `9d239782` (rebuilt as D27 did), measured lane
      `test:integration:release-guard` (D30): 5 baseline and 5
      candidate repetitions landed, none failed, none was set aside;
      three cancelled before a runner started them were retried.
- [x] Step 3, macOS: `release-guard-canary-macos` was not judged (too
      thin; indicative job medians 781 s against 570.5 s). In
      `release-guard-canary-macos-3` the job's median fell from 727 s
      to 534 s, below the baseline's 673 s minimum, a 193 s saving
      inside the predicted 10.6 s to about 258–262 s, so the falsifier does
      not fire. `measure:compare-ci` prints "rejected" through the
      test-count guard (16 → 13, accounted for by the Gate change
      entry) and three task regressions in lanes the gate change does
      not touch (`design-automation`, `hooks`, `eval-fixtures`), which
      the user accepted on 2026-12-28 as runner-speed noise (D31).
- [x] Step 5, macOS: the stopped slugs' run IDs, restore states, runner
      image (`macos-26-arm64` `20261215.0569.1`) and failures recorded
      in their iterations; `release-guard-canary-macos-3`'s run IDs,
      decision, speed class, measured saving against the falsifier,
      re-runs (none), every repetition's restore state (baseline full
      match, candidate prefix match, no third-party crate compiled) and
      runner image (`macos-26-arm64` `20261215.0569.1`) recorded in its
      iteration.
- [ ] Step 4: `measure:check-coverage` lists experiment runs apart and
      judges nothing from them; the lane's mapping was checked by hand
      on every candidate repetition of both OSes (see Deviations).

### Deviations

- The candidate is `8f439ddf`, not the gate change revision `3718555e`:
  `ci-experiment:push` refused `3718555e` because four
  `tasks/ci_experiment/` modules differ from the base's (their
  `utc_now` import, D18), and the gate runs from the attempt's own
  tree. `8f439ddf` restores that directory to the base's on top of
  `3718555e`; it sits beside the stack, not in it (D27).
- Step 1 asked to push the ledger commit with the user's permission;
  no bookmark was pushed, on the instruction for this session. The
  prediction reached GitHub in the candidate commit, which holds the
  approved ledger, at the first experiment push (07:37 UTC on
  2026-12-27), before any run.
- `measure:check-coverage` counts only `main.yml` runs for
  `pull_request` or `push` (and scheduled runs of other workflows), so
  step 4 could not be run over the candidate arms. Instead every
  candidate repetition's release-guard lane was read from its
  `measure:ci-run` record: 13 tests, every replacement the Gate change
  entry names for its OS among them and none of the references it
  replaces. The tool's check waits for Phase 7's named post-change
  runs.
- The ubuntu slow class has no candidate run: the harness's target, 5
  landed per arm in one class, was met in the fast class, and a top-up
  cannot choose a class. It stays untested by design rather than topped
  up with a further slug: PP-1063's rule, which the harness enforces,
  asks for 5 landed per arm in one speed class of each stratum, and this
  phase's criteria judge every class that lands, so a class too thin to
  judge is recorded as untested, not owed. A further ubuntu slug would
  spend experiment runs on a class no top-up can target, beside the
  macOS slug's 2-in-flight budget.
- The macOS slug was lost to a flake other than the one the user's
  decision 16 anticipated: `test_concurrent_cold_cache_slow_downloader_all_succeed`
  in `test:integration:entrypoint`, `cannot create the launcher cache
  lock`, on the base's own code. It has no work item; a likely cause, a
  race between `acquire_lock`'s two lock-path tests and another waiter's
  reclaim, is in the macOS iteration's notes.
- Port 22 to GitHub timed out for most of the session, so every
  experiment push ran with the port-443 SSH command.
- `release-guard-canary-macos-3` runs on `93db87e0`, not ubuntu's
  `35e6e833`, so the two OSes' figures come from different `main`
  commits (D29); each OS is judged within its own slug, so no figure
  compares across them. Port 22 worked for this slug's pushes.
- The rebase onto `93db87e0` needed the canary's lock entry brought up
  to `1.24.0-pre.144` and a **Re-runs** field, which PP-1083 added to
  the ledger's iteration template, in the three earlier PP-1022
  iterations.

### Success Criteria

#### Manual Verification

- [x] Accepted in every judged class on both OSes: candidate median below
      the baseline minimum, no regression, no failing task, no lane test
      count falling once the gate change mappings are applied. Met on
      ubuntu (fast class, the one judged; the lane's 16 → 13 accounted
      for by the Gate change mappings); macOS not judged, its slug ruled
      out by a failed baseline repetition. On macOS
      `release-guard-canary-macos-3` meets the job figure (candidate
      median 534 s below the baseline's 673 s minimum, no failing task,
      the lane's 16 → 13 accounted for), but `measure:compare-ci` names
      three task regressions outside the gate change, which the user
      accepted on 2026-12-28 (option A) as runner-speed noise: they
      concentrate in candidate reps 2 and 4, the slowest runners by the
      speed probe, macOS has no calibrated speed classes, and none of
      those lanes runs code the change touches (D31). Met on both OSes.
- [ ] `measure:check-coverage` over the candidate runs reports nothing
      unaccounted for. The tool does not count experiment runs; the
      mapping was checked by hand (Deviations).
- [x] The measured saving is at or above the prediction's lower bound.
      ubuntu fast 79 s against 61.6 s, met; ubuntu slow not measured;
      macOS 193 s against 10.6 s, met.

---

## Phase 7: Pull-request ready

### Steps

1. Rebase on `main` (with the seam sibling merged, and 5.1 and 5.1b
   merged or in this pull request) and run `mise run fix && mise run check`, then bare
   `mise run` to 0. Restore `draft-r8d055`'s `derived_from` link to this
   plan, which PR #347 dropped while the plan was not on `main`.
2. The pull request description shows the design, the guarded-property
   table, the gate change entry and the experiment verdicts; it lists no
   new task, since none is added, and notes the lane's reworded
   description. It says that the change alters the release path (the
   cross-compiled canary scan, the four-launcher build-timestamp check,
   the host launcher check, `greppable` on the launcher's build
   timestamp and the one `_verify_staged_launchers` both prepare tasks
   call), that the manual Apple silicon cross-compile of 5.1, 5.1b and
   5.6 was run, with its results, and that the merge-to-prerelease
   reading follows merge.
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
   each side, since the change alters the release path
   (`cli_cross_compile`, `prerelease:prepare`, `release:prepare`), kept
   as a coarse check; the separately timed work's duration in each of
   the first three post-merge prereleases, read from the canary builds'
   `Finished` lines and the log timestamps of the new checks' success
   lines, judged against its 22 s bound (Phase 3, step 3); and the first
   post-merge prerelease log read for the success lines of the
   four-launcher build-timestamp check, the host launcher check and the
   cross-compiled canary scan on all four triples.

### Progress

- [x] Step 1: rebased onto `main@origin` at `b22a056c` (the version
      bump to `1.24.0-pre.145`) after `jj git fetch`, with no conflict;
      `last-sync.json` was unchanged on `main`, so needed no merge; the
      canary's lock entry brought up to `1.24.0-pre.145`. PP-1079's
      `derived_from` link to this plan restored. Bare `mise run` exits 0
      at `18a5e353`; the commits after it change only `meta/`.
- [x] Step 3: the required-checks list (`CI passed`, unchanged, from
      the `Default` ruleset 18227251) and the `needs` chain from
      `test-integration` to `prerelease` and `release`, with no
      `always()`, recorded in `release-guard-canary-ubuntu`'s notes,
      dated 2026-12-28.
- [x] The user's decision of 2026-12-28 on
      `release-guard-canary-macos-3`'s three task regressions recorded
      (D31).
- [x] PP-1022's superseded premises marked, dated 2026-12-28, with the
      measured savings, in the work item and the epic.
- [x] Step 2: PR #358, `[PP-1022] Prove the release guard on a
      test-loopback canary`, from bookmark `pp-1022-test-loopback-canary`;
      its description carries the design, the release-path changes and
      their 8–40 s prediction with the 22 s falsifier, the three manual
      cross-compile records of 5.1, 5.1b and 5.6, the experiment verdicts
      with run IDs, the accepted residuals, D31 and the follow-through,
      and says no task is added or moved.
- [x] Step 4: the user approved PR #358 for merge on 2026-12-28,
      recorded as a dated line in the design note, the 2026-12-28 item
      after the "Final approval" item in `release-guard-canary-ubuntu`'s
      notes (D32).
- [x] PR #358's first review (6529506370, COMMENT; 10 inline, a general
      body and 17 additional findings) answered, each test first, on
      2026-12-28. The user's merge approval (D32) stands; no change
      weakens a release-safety property, and several add one:
      - the build-stamp checks split from the version and commit check
        into `_verify_launcher_build_stamps`, and `RELEASING.md` gains
        "If a prepare-time check refuses", naming the one call to remove
        per refusal message for the main-push prerelease and the
        post-stable cut alike (D33);
      - the fidelity check refuses a seamed package shipping with debug
        assertions on, from the profile, a package override or a release
        job's env (D34);
      - the release-environment reader refuses a script naming a profile
        or rustflags variable, an action it does not know, an env given
        by an expression, a `prerelease` or `release` job whose prepare
        step it cannot find, and a package override keyed by a package
        ID spec (D35); `workflow.py` spells YAML booleans and nulls as
        GitHub Actions does;
      - the launcher's `version` report runs with `PATH` and `HOME`
        only, so no OIDC request or other secret variable reaches it
        (D36);
      - a source test pins `greppable` on the commit and the build
        timestamp (D37);
      - the widened cache rule reads a lone `--config` in an `append` or
        `insert` as unreadable and resolves a flag named by a module
        constant; its admitted override binds `*shipped.arguments` to
        the shipped command's value (D38);
      - the cross-compiled canary proof asks `_assert_no_test_loopback`
        itself (D39);
      - `_settings_in_task_modules` restored, the missing-member
        `TypeError` catch replaced by a check, `head_commit_time`'s last
        line named, the `main.yml` cache comment completed, the
        five-minute allowance stated at both ends in `RELEASING.md` and
        `tasks/README.md`, and "about 260 s" corrected to "about
        258–262 s";
      - the 5.1, 5.1b and 5.6 manual runs repeated with the locked
        toolchain (Phase 5 Progress), with the same outcomes.
      - checks: `mise run fix && mise run check` exit 0;
        `test:integration:release-guard` passes (13 tests); the release
        and build unit and integration tests pass; bare `mise run` exits
        0 (684 s; `test:unit:tasks` 13012 passed, 1 skipped); PP-1022
        pushed to Linear after its prediction figure was corrected.
- [x] Step 5: the follow-through after merge.
      - Prerelease 1 of 3 (2026-12-28): PR #358 merged as `d66ee540`;
        `main` run 52295065038, attempt 3, job 161770384775 "Create
        prerelease" succeeded, cutting `v1.24.0-pre.146`. Its log shows
        the cross-compiled canary scan seeing the canary's marker on all
        four triples, the host launcher check
        (`accelerator-darwin-arm64 reports
        2026-12-28T14:00:21.288681000Z`) and the four-launcher check
        (`all 4 staged launchers in window`) passing, and
        `assert_staged_launchers_built_from` passing silently. The
        separately timed work, read as defined, is 15.6 s, under the
        22 s bound; measured as 5.6 was, from each shipped build's
        `Finished` line, it is 22.6 s, a window that also holds
        pre-existing work. The success lines are block-buffered, so
        their timestamps lag to the next cargo build's first line and
        the launcher checks share one flush with the last scan, which
        inflated the 22.6 s; `flush=True` in PR #359 fixed it. The
        user decided on 2026-12-29 that the falsifier is judged as
        defined, so it does not fire (D43).
        `prerelease:prepare` took 1121 s, against 1261, 2925 (no rust
        cache) and 1221 s in the three prereleases before the merge.
        Recorded in `release-guard-canary-ubuntu`'s notes in the
        ledger.
      - Prerelease 2 of 3 (2026-12-29): PR #363 merged as `53b6f803`;
        `main` run 52413245303, attempt 1, job 162143519568 "Create
        prerelease" succeeded, cutting `v1.24.0-pre.147`. Its log shows
        the canary scan seeing the marker on all four triples, the host
        launcher check (`accelerator-darwin-arm64 reports
        2026-12-29T00:51:32.274928000Z`) and the four-launcher check
        passing, and `assert_staged_launchers_built_from` passing
        silently. The success lines are flushed, so the timings are
        exact: the separately timed work, read as defined, is 5.6 s,
        under the 22 s bound; measured as 5.6 was it is 13.9 s. Both
        fell from prerelease 1 (15.6 and 22.6 s) by the buffering its
        timestamps carried; the canary builds rose by 1.3 s.
        `prerelease:prepare` took 1458 s against 1121 s in prerelease 1,
        the rise in the shipped cross-compiles, not the new work.
        Recorded in `release-guard-canary-ubuntu`'s notes in the
        ledger.
      - Prerelease 3 of 3 (2026-12-29): PR #365 merged as `d586e6c2`,
        nothing on the release path; `main` run 52505697574, attempt 1,
        job 162457197326 "Create prerelease" succeeded, cutting
        `v1.24.0-pre.148`. Its log shows the canary scan seeing the
        marker on all four triples, the host launcher check
        (`accelerator-darwin-arm64 reports
        2026-12-29T11:52:09.170353000Z`) and the four-launcher check
        passing, and `assert_staged_launchers_built_from` passing
        silently. The separately timed work, read as defined, is 4.6 s,
        under the 22 s bound; measured as 5.6 was it is 12.9 s. Both
        fell from prerelease 2 (5.6 and 13.9 s) by about 1.1 s, nearly
        all of it in the canary builds (3.82 → 2.79 s).
        `prerelease:prepare` took 1193 s against 1458 s in prerelease 2,
        the fall in the shipped cross-compiles. Recorded in
        `release-guard-canary-ubuntu`'s notes in the ledger.
      - The 22 s falsifier over the three (2026-12-29): read as defined,
        15.6 s (an upper bound, from buffered timestamps), 5.6 s and
        4.6 s; none exceeds the bound, so it does not fire, and every
        new release-path check passed in all three.
      - The asset scan (2026-12-28): `v1.24.0-pre.145` and
        `v1.24.0-pre.146` attach the same 135 assets, both scan
        `_CLI_RELEASE_BINARIES` on all four triples, and none of either
        release's 48 attached binaries carries the marker. The scan is
        silent and covers the staged CLI binaries, not every attached
        asset, so the criterion waits on the user's acceptance of the
        manual download search standing in for its log evidence. The
        user accepted it on 2026-12-28 (D42).
      - The named post-change run per OS (2026-12-28): the merge's
        `main` run 52295065038 passes the lane's 13 tests on ubuntu
        (job 161727773824) and macOS (job 161739139097); no experiment
        run was needed.
      - `measure:check-coverage` (2026-12-28) over 52288254054/1,
        52295065038/3 and 52339719958/1 accounts for every reference
        the gate change entry replaces, but reports 320 missing: 8 are
        PR #358's own renames in `test_release.py` and `test_build.py`,
        not in the gate change entry, which waits on the user's
        decision; 312 were dropped since the inventory's baseline.
        This item first said all 312 came from ordinary commits.
        Corrected on 2026-12-29 (UTC), from PP-1095's research: 16
        CI-change commits dropped 304 of them, 3 ordinary commits
        dropped 7, and 1, a `test:unit:frontend` name, is a misread in
        the CI log. Both are settled: the 8 renames by D40, and the 312
        by PP-1095, with `Coverage: holds` on 2026-12-29 (below).
      - The canary scan's and build-stamp checks' success lines print
        with `flush=True`, test first, so prereleases 2 and 3 time them
        exactly.
      - The pull-request comparison (2026-12-29), over the 12-run
        fresh baseline (D44) and the 8 qualifying runs after the merge,
        52356925128/2 to 52533816980/1. ubuntu's fast class is judged,
        340 → 260 s, an 80 s saving inside 61.6–95.6 s. Its slow class
        is too thin, with 2 runs after. macOS is judged as one class,
        787 → 608 s, a 179 s saving inside 10.6 s to about 258–262 s.
        Neither falsifier fires. The median critical path ends at the
        macOS unit tests on both sides (fast class 1272 → 1539 s),
        well above `test-integration`. Each regressed task is checked
        against its test counts (D45). One is a shortfall, PR #358's
        own slowdown of the existing rust-cache rule tests, and the
        user declined its revert (D46). Recorded in
        `release-guard-canary-ubuntu`'s notes in the ledger.
      - `measure:check-coverage` (2026-12-29, again 2026-12-30), over
        the same three runs once PP-1095 landed: `Coverage: holds`.
      - The merge-to-prerelease comparison (2026-12-30), over 8 `main`
        runs each side, judged by working time (D50). Against the 6 runs
        after PR #335 the median rose from 3383 s to 3538.5 s, 155.5 s,
        over the 42 s limit: a shortfall. The "Create prerelease" job's
        median fell by 88 s and the macOS unit job's rose by 154 s. How
        much of the rise is unexplained is not quantified. The user
        declined the revert (D51).
        Recorded in `release-guard-canary-ubuntu`'s notes in the ledger.
      - The two readings that waited on the user (2026-12-29): four
        flagged macOS tasks the regression analysis does not cover are
        noise (D48), and #358's own 284 added tests fall under its
        shortfall (D49).

### Success Criteria

#### Automated Verification

- [x] `mise run` exits 0.

#### Manual Verification

- [x] The user's approval is recorded before the merge commit: the
      design note's dated 2026-12-28 item in `release-guard-canary-ubuntu`'s
      notes, "the user approved the gate change in PR #358 for merge"
      (D32).
- [x] `assert_host_launcher_carries_build_stamp`,
      `assert_staged_launchers_carry_build_stamp` and `greppable` on the
      launcher's build timestamp are on `main` or in this pull request.
- [x] The cross-compiled canary scan is in this pull request, and the
      manual Apple silicon cross-compile shows it seeing the canary's
      marker on all four triples.

---

## Testing Strategy

### Unit Tests

- The seam's structural test (Phase 4).
- `parse_build_timestamp`, `build_timestamps_in` and `BuildWindow`:
  fraction widths, invalid-calendar matches skipped, packed bytes, the
  window's inclusive edges, naive bounds refused; `clock.utc_now` aware.
- `assert_launcher_carries_build_stamp` and its host wrapper: in-window
  whole-second and fractional timestamps pass; `unknown`, the idempotent
  placeholder, an out-of-window stamp, a missing `built:` line, a failing
  launcher and a hung launcher fail; the launcher runs without job
  tokens and with its own cache dir.
- `assert_staged_launchers_carry_build_stamp` and `git.head_commit_time`:
  in-window whole-second and fractional stamps pass; a missing, stale or
  future stamp fails, naming the launcher and the stamps found.
- `_prove_scan_sees_cross_compiled_canary` and `cli_cross_compile`'s
  canary command and refusal, including a wrong-format and a missing
  canary.
- `greppable` passing a present value through, and the release stamp's
  shape and uniqueness in `cli/launcher/tests/version_stamp.rs`.
- The fidelity model's cases listed in 5.3 (`tests/unit/tasks/`).
- The widened cache rule (5.6a, D20): `config_overrides` over every
  argument form, each read once; a fixture per fingerprinted setting
  (`profile`, `build.rustflags`, `build.rustdocflags`,
  `target.<triple>.rustflags` and a `cfg(...)` target, `build.incremental`,
  `build.target`, and inline `build`/`target` tables) in the tuple, the
  joined-list and the command-string forms; `jj --config
  git.colocate=false`, a Playwright config path, `build.jobs` and a
  target linker breaking no rule; the unreadable values and the
  non-overrides (5.3's membership test among them);
  `Rule.PROFILE_OVERRIDE_IN_TASK` on each violating fixture (run
  against a minimal `tmp_path` repository, with two whole-repository
  cases proving the rule is wired in, D23);
  `CROSS_COMPILED_CANARY_DEBUG_ASSERTIONS` admitting one use and
  refusing a second, another key, another target dir, another or an
  extra package, `--workspace`, and a canary with a third-party
  dependency in any form or no manifest; copies of the repository
  carrying the `cli/` manifests; on the real repository, its one use is
  the canary's (5.6); the environment-assignment cases unchanged, and
  the environment form refused even beside the canary's command.
- The existing `test_raises_when_a_launcher_lacks_the_head_commit` is the
  commit half's failing-fixture test.

### Integration Tests

- `test:integration:tasks`: both prepare tasks calling
  `_verify_staged_launchers`, and its checks, commit time and clock read
  in order after `cli_cross_compile`.
- `test:integration:entrypoint`: the dev-built launcher's real `version`
  output through `LauncherVersionReport.read`.
- Release-guard lane: properties 1 and 2 on the real canary, plus their
  violating copies; the live fidelity check, the rustc-flag check and the
  cargo-backed precedence check; the canary's compile guard; property
  3's five cases, unchanged.

### Manual Testing Steps

1. `mise run test:integration:release-guard` locally, timed, with the
   canary and seam cleaned from the target dir.
2. The four release launchers cross-compiled on Apple silicon without
   `VERGEN_IDEMPOTENT`, staged and checked, before merge, once without
   and once with `greppable` on the build timestamp (5.1, 5.1b), in a
   recorded clean environment, as a merge precondition of the pull
   request that first puts either on the release path; and the gate
   change pull request's own run, showing the cross-compiled canary scan
   seeing the canary's marker on all four triples and timing it, with
   the canary's share of the shipped cross-compiles from `--timings`
   (5.6).
3. Read the first post-merge prerelease logs for the new checks' success
   lines and the added work's duration.

## Performance Considerations

The lane drops from two release builds of the five binaries' workspace
graph to two builds of a two-crate graph plus the unchanged check. The
prerelease gains, per triple, the canary in the shipped cross-compile and
a test-loopback canary cross-compile of its own with its scan, plus one
`version` run and a grep of the four staged launchers: about 8–40 s on
a `prerelease:prepare` median of 72.0 minutes, derived in the design
note and measured locally in 5.6.
`test-integration` stays the only job under test, so runner cost and job
duration are the same figure.

## Migration Notes

- The lane's cache entry and its `cache-pins` key input are unchanged;
  rust-cache's full key changes once, since the canary changes
  `Cargo.lock`, and the first post-merge `main` save replaces it. The
  lane's directory shrinks after that save.
- Revert path: revert the gate change pull request, which takes the
  cross-compiled canary scan with it; the seam sibling is
  behaviour-preserving and stays, and 5.1 and 5.1b, if merged apart,
  stay too, since they only add release-path checks.
- A false refusal by a new check, and how to remove it. Later steps
  build on the shared module, `_verify_staged_launchers` and
  `shipped_cli_cross_compile`, so a commit revert would not apply
  cleanly; the unit to remove is the check's one call. A `launcher ...
  reports the build time` refusal points to 5.1's host check, removed
  by dropping its line from `_verify_staged_launchers`; a `staged
  launcher ... embeds no build time` refusal, whose message lists the
  stamps found, to 5.1b's four-launcher check, removed the same way
  (with `found: none` on one triple, suspect `greppable` on that target
  first); a `test-loopback scan does not see the marker` refusal, or a
  canary build failing on its own `compile_error!`, to 5.6, removed by
  dropping the `_prove_scan_sees_cross_compiled_canary` call from
  `cli_cross_compile`; if that leaves `_canary_cross_compile` unused and
  it goes too, `CROSS_COMPILED_CANARY_DEBUG_ASSERTIONS` and its
  one-use test (5.6, step 5) go with it. Removing 5.1's or 5.1b's call
  after 5.4 has merged reopens the build-stamp gap on the release path,
  so it goes with restoring `test_a_release_launcher_reports_its_commit_and_build_time`.
- A refusal in the `release` job's post-stable `prerelease:prepare`
  comes after `release:finalise` has published the stable release. The
  stable release stands; the release job must not be re-run, since it
  restarts at `release:prepare` against an already-final version whose
  tag exists. If the refusal was transient, the next push to `main`
  cuts the prerelease the failed step would have cut, since its PRE bump
  from the stable version is the same; if it recurs on that push, the
  check's call is removed first, as above, before any prerelease can be
  cut. `build-docs` and the Pages deploy need the `release` job, so
  they were skipped: the stable release's documentation is built and
  deployed by hand. RELEASING.md says so in its post-stable paragraph
  (5.5).

## References

- Work item: `meta/work/PP-1022-redesign-or-remove-release-guard.md`
- Research: `meta/research/codebase/2026-12-25-PP-1022-release-guard-redesign-candidates.md`
- Ledger: `meta/measurements/PP-1014-experiment-ledger.md`
- E1: `meta/work/PP-1043-run-the-release-guard-timing-experiment-e1.md`
- Decision rule: `meta/work/PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class.md`
- Current lane: `tests/integration/release_guard/test_release_guard.py`
- Release path: `tasks/build.py` (`_assert_no_test_loopback`,
  `assert_staged_launchers_built_from`), `tasks/release.py`
- Prepare tests: `tests/integration/tasks/test_release.py`

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: The canary design, (b), on both OSes

- **Decided in**: plan (the user's decision of 2026-12-26)
- **Status**: active
- **Alternatives**: (a) a lighter full build; (d) a job of its own; (e) the full lane on `main` and nightly; (f) removal; no change
- **Why**: the lane's time goes to recompiling workspace crates a canary depending only on the seam crate never compiles, on both OSes.
- **Cost**: the canary proves the scan properties on a stand-in, so its fidelity to the release builds must itself be checked.
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `Decision 1, the design per OS (2026-12-26)`
- **Pinned by**: `tests/integration/release_guard/test_release_guard.py::test_a_release_canary_built_with_test_loopback_is_rejected`

### D2: A pull-request release-profile check on macOS

- **Decided in**: plan (the user's decision of 2026-12-26)
- **Status**: active
- **Alternatives**: ubuntu only, leaving macOS pull requests without one
- **Why**: it costs seconds and covers a native Mach-O link and `-C strip` on the host toolchain.
- **Cost**: a few seconds of macOS runner time on every pull request.
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `Decision 2, a macOS pull-request release-profile check (2026-12-26)`
- **Pinned by**: `tests/integration/release_guard/test_release_guard.py::test_the_canary_build_used_the_profile_the_fidelity_check_resolved`, run on `macos-latest` by `test-integration`

### D3: No job of its own

- **Decided in**: plan (the user's decision of 2026-12-26)
- **Status**: active
- **Alternatives**: a job for the canary's checks
- **Why**: the lane stays in `test-integration`; a job would spend more on set-up than the checks take.
- **Cost**: none.
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `Decision 3, a job of its own (2026-12-26)`
- **Pinned by**: none: the absence of a new job in `main.yml`

### D4: Check the build stamp on the release path, solved fully now

- **Decided in**: plan (the user's decision of 2026-12-26)
- **Status**: active
- **Alternatives**: keep a release launcher build on pull requests; defer the gaps to a later item
- **Why**: a kept release launcher build brings back most of the workspace compile; no open work item covers the build-stamp, cross-link or four-launcher gaps.
- **Cost**: a missing stamp is found at prerelease time, not on a pull request.
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `Decision 4, property 4's build-stamp half (2026-12-26)`
- **Pinned by**: `tests/unit/tasks/test_build.py::TestAssertLauncherCarriesBuildStamp`, `tests/integration/tasks/test_release.py::TestVerifyStagedLaunchers`

### D5: Scan a `zigbuild`-cross-compiled test-loopback canary in `cli_cross_compile`

- **Decided in**: plan (the user's decision of 2026-12-26)
- **Status**: active
- **Alternatives**: leave the `zigbuild` link path to the prerelease scan of the shipped artefacts, as recommended
- **Why**: it closes the `zigbuild` link-path gap that no check covers today.
- **Cost**: four small cross-compiles and scans in every prerelease and release, derived at 8–20 s.
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `Decision 5, scanning the cross-compiled canary (2026-12-26)`
- **Pinned by**: `tests/unit/tasks/test_build.py::TestProveScanSeesCrossCompiledCanary`, `tests/unit/tasks/test_build.py::TestCompilingBuilds::test_the_cli_cross_compile_builds_the_shipped_binaries_then_the_canary`

### D6: Check all four staged launchers for a build timestamp, kept greppable by `black_box`

- **Decided in**: plan (the user's decision of 2026-12-26)
- **Status**: active
- **Alternatives**: check the host launcher only and infer the other three, as recommended
- **Why**: the release-path check then observes all four launchers instead of inferring three.
- **Cost**: a grep of four launchers per prerelease, under 2 s, and a `black_box` the optimiser cannot see through.
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `Decision 6, every staged launcher's build timestamp (2026-12-26)`
- **Pinned by**: `tests/unit/tasks/test_build.py::TestAssertStagedLaunchersCarryBuildStamp`

### D7: Keep the committed ubuntu speed classes; move the grouping figure to a sibling item

- **Decided in**: plan (the user's decision of 2026-12-26)
- **Status**: active
- **Alternatives**: recalibrate within PP-1022
- **Why**: placement reads only the probe, so the committed classes keep working.
- **Cost**: a future calibration waits on the sibling item.
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `Decision 7, calibration (2026-12-26)`
- **Pinned by**: none: no code changes

### D8: Accept the seam macro defining `TEST_LOOPBACK_MARKER` unnamed at the call site

- **Decided in**: plan (the user's decision of 2026-12-26)
- **Status**: active
- **Alternatives**: name the constant at each call site
- **Why**: the launcher's `tracing::warn!` needs the name and the seam's structural test forbids any other definition.
- **Cost**: a reader of a seamed `main.rs` meets a constant defined by a macro.
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `Decision 8, the macro defining`
- **Pinned by**: `tests/unit/tasks/test_test_loopback_seam.py::test_the_seamed_binaries_take_the_shared_seam`

### D9: Deliver both OSes in one pull request

- **Decided in**: plan (the user's decision of 2026-12-26)
- **Status**: active
- **Alternatives**: ubuntu first, macOS in a sibling
- **Why**: the change is one lane run by one job on both OSes.
- **Cost**: the pull request waits on both OSes' experiments.
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `Decision 9, delivery (2026-12-26)`
- **Pinned by**: none: delivery

### D10: No harness change

- **Decided in**: plan (the user's decision of 2026-12-26)
- **Status**: active
- **Alternatives**: PP-1064 or a new item
- **Why**: the lane keeps its name and job, and `--job test-integration` judges it today.
- **Cost**: none.
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `Decision 10, the harness (2026-12-26)`
- **Pinned by**: none: no code changes

### D11: Leave a cold-cache macOS run out of the fresh baseline's medians

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: keep every qualifying run in the medians
- **Why**: 51610570646's macOS integration job restored no cache entry, so its lane compiled cold, a condition no experiment arm runs under; 11 runs remain, above the 8 the phase needs.
- **Cost**: the macOS medians describe warm-cache runs only (787 s and 649.485 s with it, 781 s and 648.5 s without).
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `51610570646's macOS integration job`
- **Pinned by**: none: a ledger figure

### D12: Bound the ubuntu saving per class from the smaller job saving

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: E1's measured without-lane saving alone; one range across both classes, as Phase 1 drafted
- **Why**: the falsifier is judged per class, and the fresh baseline less the without-lane arm (101 and 125 s) lies just under E1's own savings (103 and 130 s), so the smaller keeps the lower bound conservative.
- **Cost**: the lower bounds sit 2–5 s under what E1's arms alone would give.
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `without-lane saving (fast 103 s, slow 130 s) and the fresh baseline's`
- **Pinned by**: none: a ledger figure

### D13: Widen the cache rule to `--config` profile overrides, with one named exception

- **Decided in**: plan (the user's decision of 2026-12-26)
- **Status**: active
- **Alternatives**: leave the rule reading environment assignments only, and argue in Key Discoveries that the canary's `--config` meets the rule's intent
- **Why**: a `--config` that sets a profile key is the same fingerprinted setting as `CARGO_PROFILE_*`, so a rule that reads only the environment form is escaped by the canary's override and by any later one; the exception's conditions are the reasons the canary's use is safe, and each is checked.
- **Cost**: a wider rule, a source scan for `--config` in every argument form whatever the tool, a refusal of any `--config` value the scan cannot read, and code under `tasks/` that names the flag (5.3) written in a form the scan reads as no override.
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `Decision 11, the cache rule and`
- **Pinned by**: `tests/unit/tasks/test_rust_cache_workflow.py::test_one_use_of_the_canarys_override_is_admitted`, `tests/unit/tasks/test_task_source_scan.py::test_each_override_form_is_read_once_as_a_profile_setting`, `tests/unit/tasks/test_rust_cache_workflow.py::test_the_canarys_admitted_override_covers_its_one_use_in_tasks`

### D14: Keep the seam's structural checker in its test module

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: a checker under `tasks/`, held to the build system's lint and type standards
- **Why**: only the test uses it, so `seam_violations` and `release_contract_violations` sit beside the tests that pin them; the marker infixes, which `tasks/` code also needs, are `DevBinary.loopback_marker_infix` in `tasks/shared/dev_builds.py` (`LAUNCHER`'s given directly, the sub-binaries' from `_LOOPBACK_MARKER_INFIXES`).
- **Cost**: 5.2 adds the canary's exemption in a test module, and the checker is held to the relaxed test standards.
- **Enforced at**: `tests/unit/tasks/test_test_loopback_seam.py` (PR #347)
- **Pinned by**: `tests/unit/tasks/test_test_loopback_seam.py::test_the_seamed_binaries_take_the_shared_seam`

### D15: The seam crate's pup rule is a deny list

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: an allow list of the seam's imports
- **Why**: denying `std::process`, `std::fs`, `std::net`, `reqwest` and `hyper` refuses the side effects a test seam must never gain, without enumerating what its macros may expand to.
- **Cost**: an import outside the five is not refused.
- **Enforced at**: `cli/pup.ron` (PR #347)
- **Pinned by**: the seam's probe pair in `tests/integration/pup/test_import_rule.py` (PR #347)

### D16: Exempt the seam crate from `public-api:check`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: a committed public-API snapshot of the seam
- **Why**: its surface is two macros, `declare!` and `keep_marker!`, whose contract the release-guard lane and the seam's structural test already hold.
- **Cost**: a change to the macros' surface shows in no API diff.
- **Enforced at**: `tasks/public_api.py` (PR #347)
- **Pinned by**: none: the exemption's reason in `tasks/public_api.py`

### D17: The reverse check reads every dependency table, by resolved package name

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: read `[dependencies]` alone, by the key as written
- **Why**: a seamed binary could reach the seam through a dev, build or target-specific table, or under a renamed key with `package = "test-loopback-seam"`; after review the check resolves package names, so neither escapes the five-crate release check.
- **Cost**: the check parses more of each manifest.
- **Enforced at**: `tests/unit/tasks/cargo_manifests.py` — `def dependencies(manifest: dict) -> Iterator[tuple[str, object]]:`
- **Pinned by**: `tests/unit/tasks/test_test_loopback_seam.py::test_a_member_on_the_seam_outside_the_seamed_set_is_refused`

### D18: Keep `wall_clock.utc_now` beside the shared one

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: move `utc_now` out of `tasks/ci_experiment/wall_clock.py` entirely, as the plan wrote
- **Why**: the ci-experiment gate is copied and run with only its own package, and `test_gate_closure.py` holds it to the standard library and `yaml`; `gate.py` reads `utc_now`, so a `tasks.shared` import there would break the copied gate.
- **Cost**: two one-line `utc_now` functions, one for the gate and one for everything else.
- **Enforced at**: `tasks/shared/clock.py` — `def utc_now() -> dt.datetime:`
- **Pinned by**: `tests/unit/tasks/shared/test_clock.py::TestUtcNow::test_is_an_aware_utc_instant`, `tests/unit/tasks/ci_experiment/test_gate_closure.py::test_the_gate_imports_only_the_standard_library_and_yaml`

### D19: Pass the scan's marker into `seam_mismatches`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: import `TEST_LOOPBACK_MARKER_SUFFIX` from `tasks.build` inside `tasks/shared/release_fidelity.py`
- **Why**: `tasks.build` imports the shared modules; a shared module importing it back would invert that layering.
- **Cost**: the caller names the marker, so the lane must pass `TEST_LOOPBACK_MARKER_SUFFIX` itself.
- **Enforced at**: `tasks/shared/release_fidelity.py` — `    scan_marker: bytes,`
- **Pinned by**: `tests/unit/tasks/shared/test_release_fidelity.py::TestSeamMismatches::test_a_renamed_marker_is_named`

### D20: Widen the cache rule to the `--config` forms of every fingerprinted setting

- **Decided in**: plan (the user's decision of 2026-12-26, "Yes, widen")
- **Status**: active
- **Alternatives**: refuse `--config` profile overrides only, naming the other settings as a gap, as D13's plan text had it
- **Why**: cargo fingerprints `build.rustflags`, `build.rustdocflags`, `target.<triple>.rustflags`, `build.incremental` and `build.target` set by `--config` exactly as it does their environment forms, which the rule already refuses.
- **Cost**: the scan refuses more `--config` keys, and an inline `build` or `target` table, whatever it holds.
- **Enforced at**: `tests/unit/tasks/rust_cache_rules.py` — `_FINGERPRINTED_CONFIG_KEYS = (`; `meta/measurements/PP-1014-experiment-ledger.md` — `Decision 12, the cache rule and further`
- **Pinned by**: `tests/unit/tasks/test_rust_cache_workflow.py::test_each_fingerprinted_config_breaks_only_its_rule_where_it_is`, `tests/unit/tasks/test_rust_cache_workflow.py::test_each_fixture_reports_only_the_rule_it_breaks`, `tests/unit/tasks/test_rust_cache_workflow.py::test_a_config_setting_cargo_does_not_fingerprint_breaks_no_rule`

### D21: Refuse package-override variables rather than model them

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: model `CARGO_PROFILE_RELEASE_PACKAGE_<NAME>_*` over the manifest's package override, as the plan wrote
- **Why**: cargo applied no `CARGO_PROFILE_RELEASE_PACKAGE_PLAIN_OPT_LEVEL` in the lane's cargo-backed precedence test: it reads a package override from the environment only for a package a config file already names, and the model refuses every config-file profile.
- **Cost**: a release job that sets such a variable is refused even where cargo would ignore it.
- **Enforced at**: `tasks/shared/release_fidelity.py` — `f"{variable} is not modelled: cargo reads no package "`
- **Pinned by**: `tests/unit/tasks/shared/test_release_fidelity.py::TestEffectiveReleaseProfile::test_refuses_a_package_override_variable`, `tests/integration/release_guard/test_release_guard.py::test_cargo_applies_the_profile_precedence_the_resolver_models`

### D22: Model cargo's strip under a package override, and refuse LTO there

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: let a package override inherit `strip` from `[profile.release]` like every other attribute
- **Why**: cargo 1.90 passed `-C strip=debuginfo` for a package with a `[profile.release.package]` table that does not set `strip`, even under `strip = true` or `strip = "none"`, and refuses `lto` in a package override.
- **Cost**: if cargo changes this, the precedence test fails and the model must follow.
- **Enforced at**: `tasks/shared/release_fidelity.py` — `_STRIP_UNDER_A_PACKAGE_OVERRIDE = "debuginfo"`
- **Pinned by**: `tests/unit/tasks/shared/test_release_fidelity.py::TestEffectiveReleaseProfile::test_a_package_override_without_strip_strips_debuginfo`, `tests/integration/release_guard/test_release_guard.py::test_cargo_applies_the_profile_precedence_the_resolver_models`

### D23: Check the `--config` cases on a minimal repository

- **Decided in**: implementation (on the user's follow-up to Phase 5)
- **Status**: active
- **Alternatives**: keep every `--config` case on a copy of the repository; or check them with `fingerprinted_config_findings` alone, dropping the assertion that no other rule fires
- **Why**: each repository copy re-read every `tasks/` module and rebuilt its import graph, about 2.3 s a case serially; `rust_cache_findings` on a `tmp_path` repository makes the same "only this rule" assertion in milliseconds, and the few whole-repository cases still prove the rule is in the real rule set and its exception holds there.
- **Cost**: a moved case no longer sees the real `tasks/` modules around it; the whole-repository cases and the clean-repository case carry that.
- **Enforced at**: `tests/unit/tasks/test_rust_cache_workflow.py` — `def test_each_fingerprinted_config_breaks_only_its_rule_where_it_is(`
- **Pinned by**: `tests/unit/tasks/test_rust_cache_workflow.py::test_the_minimal_repository_breaks_no_rust_cache_rule`, `tests/unit/tasks/test_rust_cache_workflow.py::test_each_fingerprinted_config_breaks_only_its_rule_where_it_is`, `tests/unit/tasks/test_rust_cache_workflow.py::test_each_fixture_reports_only_the_rule_it_breaks`

### D24: Take C as the whole canary task's largest local time, 3.6 s

- **Decided in**: implementation (on the user's follow-up to Phase 5)
- **Status**: active
- **Alternatives**: the pytest time alone (2.2–2.4 s); or the median of the task's runs
- **Why**: the largest whole-task figure gives the lowest lower bound, so the falsifier is the hardest to trip by measurement error; it also counts work the 16.1 s already holds.
- **Cost**: measured on Apple silicon, whose faster compiles make the runner's C likely larger; the bound stays judgeable while the runner's C is at most 17.4 s.
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `C is taken as 3.6 s`
- **Pinned by**: none (a ledger figure)

### D25: Leave the version-bump commit's `git add .` and `.gitignore` as they are

- **Decided in**: implementation (on the user's follow-up to Phase 5)
- **Status**: active
- **Alternatives**: ignore `.intentionally-empty-file.*` in `.gitignore`; or have `commit_version` add only named paths
- **Why**: the stray object comes from zig 0.13.0's `cc -E`; the release jobs run the locked `ziglang` 0.16.0, which cargo-zigbuild prefers to a `zig` on `PATH` and which writes nothing there, so the release path cannot leave it.
- **Cost**: a release task run outside the uv environment, with zig 0.13.0 or similar on `PATH`, would sweep the file into the version-bump commit.
- **Enforced at**: `uv.lock` — `{ name = "ziglang", specifier = ">=0.16.0" }`
- **Pinned by**: none

### D26: Approve the final design note and run the experiment before the daemon flake is fixed

- **Decided in**: plan (the user's decision of 2026-12-27)
- **Status**: active
- **Alternatives**:
  - fix the design-automation daemon flake first, then run the macOS experiment
  - leave macOS off (b), since its derived saving's lower bound cannot be judged
- **Why**: the canary lane costs seconds and keeps the native Mach-O check, so (b) beats no change at any positive job saving; the flake is fixed in parallel as `draft-adaz61` rather than holding the experiment.
- **Cost**: a macOS repetition may fail on the flake, which rules out the slug before it lands enough repetitions.
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `Decision 16, the design-automation daemon flake before the macOS`
- **Pinned by**: none: a ledger record

### D27: Run the experiment's candidate with `main`'s `tasks/ci_experiment/`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - revert the gate change's `utc_now` import move in the four harness modules, so the gate change revision itself is the candidate
  - land the import move on `main` first, as the harness's refusal suggests
- **Why**: the import move swaps one of two identical `utc_now` functions for the other in modules `test-integration` never runs, so a candidate differing from the gate change only there measures the same lane; reverting it would change the pull request to suit the harness, and landing it first would hold the experiment on another pull request.
- **Cost**: the measured candidate is `8f439ddf`, not the revision the pull request merges; the two differ in four import lines.
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `restored to the base's, since the harness refuses an attempt whose`
- **Pinned by**: none: an experiment input

### D28: Start a new macOS slug now and fix the launcher cache-lock flake in parallel

- **Decided in**: plan (the user's decision of 2026-12-27)
- **Status**: active
- **Alternatives**:
  - fix the launcher cache-lock flake first, then start a new macOS slug on a base carrying the fix
  - leave macOS unjudged and take the pull request on ubuntu's verdict and the derived macOS prediction
- **Why**: `release-guard-canary-macos` was ruled out by baseline rep 7 (run 52111435318), `test_concurrent_cold_cache_slow_downloader_all_succeed` failing with "cannot create the launcher cache lock" in the base's own code, a flake the gate change does not touch; a new slug on the same base and candidate keeps the arms comparable with ubuntu's and does not hold the experiment on the fix.
- **Cost**: a repetition of the new slug may fail on the same flake, or on the daemon flake, and rule it out too.
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `slug now and fix the launcher cache-lock flake in parallel as its own`
- **Pinned by**: none: a ledger record

### D29: Fix both macOS flakes, then run one new macOS slug on a fresh base under the re-run rule

- **Decided in**: plan (the user's decisions of 2026-12-27 and 2026-12-28)
- **Status**: active; supersedes D28's "same base and candidate"
- **Alternatives**:
  - keep starting slugs on `35e6e833` and `8f439ddf` while the flakes stay
  - leave macOS unjudged and take the pull request on ubuntu's verdict and the derived macOS prediction
- **Why**: two slugs in a row were ruled out by baseline flakes in the base's own code, the launcher cache-lock flake and the design-automation daemon flake. Both are fixed on `main` (PRs #353 and #354), and PP-1083 (PR #357) lets the harness set aside a baseline failure outside every measured lane and re-run it once, so one slug on a base carrying all three can land its repetitions.
- **Cost**: the macOS arms run on a newer base than ubuntu's, so the two OSes' figures come from different `main` commits; a failure the harness cannot set aside still rules the slug out, and no further slug follows it.
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `#### release-guard-canary-macos-3:`
- **Pinned by**: none: a ledger record

### D30: Name only `test:integration:release-guard` as the macOS slug's measured lane

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: also name the other `test-integration` lanes whose tests the gate change touches (`test:integration:entrypoint` and `test:integration:tasks`); or name every lane of the job
- **Why**: the saving, its prediction and its falsifier rest on the release-guard lane, the only lane the gate change rewrites; the other two gain or change a few seconds of release-path tests. A baseline failure there runs the base's code, which the candidate's change cannot explain, so setting it aside loses nothing the judgement needs, while naming every lane would undo the re-run rule.
- **Cost**: a baseline flake in either of the two touched lanes is set aside and re-run rather than ruling the slug out; a candidate failure anywhere still rules it out.
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `--job test-integration --os macos-latest --measured-lane`
- **Pinned by**: none: an experiment input

### D31: Accept `release-guard-canary-macos-3`'s three untouched-lane task regressions as runner-speed noise

- **Decided in**: plan (the user's decision of 2026-12-28)
- **Status**: active
- **Alternatives**:
  - run a further macOS slug to see whether the regressions recur
  - hold the pull request until macOS has calibrated speed classes
- **Why**: `test:integration:design-automation` (74.5 → 105.7 s), `test:integration:hooks` (24.5 → 45.8 s) and `test:integration:eval-fixtures` (34.4 → 39.5 s) concentrate in candidate reps 2 and 4, which ran on the slowest runners of either arm by the speed probe; macOS has no calibrated speed classes to separate them; and none of those lanes runs code the gate change touches.
- **Cost**: a real slowdown in those lanes, should one exist, would show only in the post-merge pull-request comparison.
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `accepted in the one class, on the user's decision of`
- **Pinned by**: none: a ledger record

### D32: Record the user's approval of PR #358 as a dated line in the design note

- **Decided in**: plan (the user's approval of 2026-12-28)
- **Status**: active
- **Alternatives**: an approving review on PR #358
- **Why**: the user asked for the approval to be recorded in the design note, one of the two forms Phase 7's step 4 and PP-1022's acceptance criterion allow; an agent submitting an approving review would approve on the user's behalf.
- **Cost**: GitHub shows no approving review on the pull request; the approval is read from the ledger.
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `2026-12-28 (UTC): the user approved the gate change in PR #358 for`
- **Pinned by**: none: a ledger record

### D33: Split the build-stamp checks from the version and commit check

- **Decided in**: implementation (PR #358's first review)
- **Status**: active
- **Alternatives**: keep `_verify_staged_launchers` and name its inner calls in `RELEASING.md`
- **Why**: the escape hatch for a recurring build-stamp refusal must remove only the build-stamp checks; with `assert_staged_launchers_built_from` inside the same helper, removing the helper's call also removed the older version and commit check.
- **Cost**: both prepare tasks now carry two calls where they carried one.
- **Enforced at**: `tasks/release.py` — `def _verify_launcher_build_stamps(`
- **Pinned by**: `tests/integration/tasks/test_release.py::TestPrereleasePrepare::test_verifies_the_staged_launchers_after_the_cross_compile`, `tests/integration/tasks/test_release.py::TestReleasePrepare::test_verifies_the_staged_launchers_after_the_cross_compile`, `tests/integration/tasks/test_release.py::TestVerifyLauncherBuildStamps::test_leaves_the_version_and_commit_check_to_the_prepare_task`

### D34: Refuse a seamed package shipping with debug assertions on

- **Decided in**: implementation (PR #358's first review)
- **Status**: active
- **Alternatives**: leave the shipped side's debug assertions unchecked, as before the gate change
- **Why**: release debug assertions are the one setting that disarms the seam's `compile_error!`, and the lane's guarded `cargo check` forces them off in its own environment, so only the fidelity check, which already resolves the shipped value, can see them turned on.
- **Cost**: none beyond the check.
- **Enforced at**: `tasks/shared/release_fidelity.py` — `{_spelled(DEBUG_ASSERTIONS_UNDER_GUARD)}, which disarms the`
- **Pinned by**: `tests/unit/tasks/shared/test_release_fidelity.py::TestProfileMismatches::test_shipping_debug_assertions_from_the_profile_is_named`, `tests/unit/tasks/shared/test_release_fidelity.py::TestProfileMismatches::test_shipping_debug_assertions_from_a_release_job_is_named`, `tests/unit/tasks/shared/test_release_fidelity.py::TestProfileMismatches::test_shipping_debug_assertions_from_a_package_override_is_named`

### D35: Refuse every release-environment source the reader cannot read

- **Decided in**: implementation (PR #358's first review)
- **Status**: active
- **Alternatives**: parse shell scripts and action outputs; or keep refusing only `$GITHUB_ENV` writes
- **Why**: the module promises to refuse what it does not model. Any step script naming a profile or rustflags variable is refused, whatever it does with it; only six actions known to set no such variable are admitted (`jdx/mise-action` because the cache rule refuses those variables in `mise.toml`); an env given by an expression, both release jobs' prepare steps by job key, and package-ID-spec override keys are required readable.
- **Cost**: a new action in a release job, or a script that merely mentions such a variable, fails the lane until the list or the script changes.
- **Enforced at**: `tasks/shared/release_fidelity.py` — `_ACTIONS_SETTING_NO_BUILD_VARIABLE = frozenset(`
- **Pinned by**: `tests/unit/tasks/shared/test_release_fidelity.py::TestReleaseBuildEnvironmentRefusesWhatItCannotRead`, `tests/unit/tasks/shared/test_release_fidelity.py::TestEffectiveReleaseProfile::test_refuses_a_package_override_keyed_by_a_package_id_spec`, `tests/unit/tasks/shared/ci_timing/test_workflow.py::test_an_environment_given_by_an_expression_is_unreadable`

### D36: Run the launcher's version report with an allow-listed environment

- **Decided in**: implementation (PR #358's first review)
- **Status**: active
- **Alternatives**: add the OIDC request variables to the withheld set
- **Why**: the prepare steps run with `id-token: write`, and a withheld set misses whatever secret-bearing variable a future step adds; `PATH` and `HOME` are all the report needs, as the real dev-built launcher's report shows.
- **Cost**: a launcher whose `version` came to need another variable would fail the check closed.
- **Enforced at**: `tasks/shared/launcher_build_stamp.py` — `_INHERITED_BY_THE_VERSION_REPORT = (`
- **Pinned by**: `tests/unit/tasks/shared/test_launcher_build_stamp.py::TestLauncherVersionReport::test_runs_without_the_jobs_oidc_or_any_other_secret_variable`

### D37: Pin `greppable` by a source test

- **Decided in**: implementation (PR #358's first review)
- **Status**: active
- **Alternatives**: cross-compile a `darwin-x64` release launcher in a pull-request lane; or record the gap as a residual only
- **Why**: only a `darwin-x64` release build shows the timestamp split into instruction immediates, which no pull-request lane builds; a test reading `build_metadata.rs` goes red if either fact stops passing through `greppable` or `greppable` stops calling `black_box`.
- **Cost**: it pins the source form, not the behaviour, which stays first exercised on the release path.
- **Enforced at**: `tests/unit/tasks/shared/test_launcher_build_stamp.py` — `def test_the_launcher_keeps_each_fact_the_release_checks_grep_for_greppable(`
- **Pinned by**: `tests/unit/tasks/shared/test_launcher_build_stamp.py::test_the_launcher_keeps_each_fact_the_release_checks_grep_for_greppable`

### D38: Bind the admitted override's splice to the shipped command's value

- **Decided in**: implementation (PR #358's first review)
- **Status**: active
- **Alternatives**: rely on `test_build.py`'s exact-argv tests alone
- **Why**: the cache rule saw `*shipped.arguments` as one opaque word, so a package selection added to the shipped command would pass the rule; the admitted override now expands the splice with the shipped arguments of every triple and refuses any other splice.
- **Cost**: the rule imports `tasks.build`.
- **Enforced at**: `tests/unit/tasks/rust_cache_rules.py` — `class SplicedArguments:`
- **Pinned by**: `tests/unit/tasks/test_rust_cache_workflow.py::test_the_canarys_override_is_not_covered_once_its_splice_selects_packages`, `tests/unit/tasks/test_rust_cache_workflow.py::test_the_canarys_splice_is_the_shipped_cross_compile_on_every_triple`

### D39: Prove the cross-compiled canary through the shipped artefacts' guard

- **Decided in**: implementation (PR #358's first review)
- **Status**: active
- **Alternatives**: keep asking the shared predicate
- **Why**: the proof vouches for `_assert_no_test_loopback`; asking the predicate agreed with it only while the guard delegated to it.
- **Cost**: none.
- **Enforced at**: `tasks/build.py` — `def _guard_refuses(`
- **Pinned by**: `tests/unit/tasks/test_build.py::TestProveScanSeesCrossCompiledCanary::test_refuses_when_the_shipped_artefacts_guard_misses_the_marker`

### D40: List PR #358's own 8 renames in its merged gate change entry

- **Decided in**: plan (the user's decision of 2026-12-28, option A)
- **Status**: active
- **Alternatives**: pass the 8 as `--renamed` arguments on each coverage run; leave them reported missing
- **Why**: PR #358 renamed them, and `measure:check-coverage` refuses a rename at a CI change as ordinary, so only the gate change entry can account for them.
- **Cost**: the merged entry is amended after merge, with a dated note saying so.
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `Amended on 2026-12-28 (UTC), after the merge, on the user's decision`
- **Pinned by**: none: a ledger record

### D41: Move the 312 ordinary missing references to their own item

- **Decided in**: plan (the user's decision of 2026-12-28, option A)
- **Status**: active
- **Alternatives**: pass all 312 as `--removed` or `--renamed` arguments in PP-1022's run; close the criterion on the 312 being unrelated
- **Why**: every gate change would meet the same 312, and more with each ordinary commit, so recording them or moving the baseline belongs to the coverage tooling, not to one gate change.
- **Cost**: PP-1022's `measure:check-coverage` criterion stays open until PP-1095 lands, as well as until a pull-request run on a post-merge base is counted.
- **Enforced at**: `meta/work/PP-1022-redesign-or-remove-release-guard.md` — `Open, waiting on PP-1095`
- **Pinned by**: none: a work item record

### D42: Accept stand-in evidence for the asset-scan criterion

- **Decided in**: plan (the user's decision of 2026-12-28, option A)
- **Status**: active
- **Alternatives**: change the scan to log each asset before ticking the criterion; wait for a later prerelease
- **Why**: both releases attach the same 135 asset names, PR #358 leaves the scan's code path unchanged, and a manual search of all 48 attached binaries of each release found no `TEST_LOOPBACK_MARKER`.
- **Cost**: the logs still cannot show the scan over each asset, and the visualiser servers stay unscanned until PP-1096 lands.
- **Enforced at**: `meta/work/PP-1022-redesign-or-remove-release-guard.md` — `Met on stand-in evidence, which the user accepted on 2026-12-28`
- **Pinned by**: none: a work item record

### D43: Judge the 22 s falsifier by the reading the plan defines

- **Decided in**: plan (the user's decision of 2026-12-29, option A)
- **Status**: active
- **Alternatives**: judge it by the wider reading measured as 5.6 was, under which prerelease 1's 22.6 s fires it
- **Why**: read as defined, the three post-merge prereleases took at most 15.6 s, then 5.6 s and 4.6 s; prerelease 1's 22.6 s was inflated by block-buffered success lines, fixed by `flush=True` in PR #359, and includes older work PP-1022 did not add.
- **Cost**: the wider readings (22.6, 13.9 and 12.9 s) stay recorded as context only.
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `2026-12-29 (UTC): the user decided that the 22 s merge-to-prerelease`
- **Pinned by**: none: a ledger record

### D44: Compare the pull-request runs after merge against the 12-run fresh baseline

- **Decided in**: plan (the user's decision of 2026-12-29, option B)
- **Status**: active
- **Alternatives**: the 8 qualifying pull-request runs just before the merge; either side with PR #358's own run 52288254054 included
- **Why**: the fresh baseline is the before side the prediction and the falsifier were derived from, and PR #358's own run is neither before nor after the change. The user signed off on the result: "the change clearly produces an improvement".
- **Cost**: the before side spans `main` from 24 to 26 December, so its test counts sit below the after side's by more than PP-1022's own growth.
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `Post-merge, the pull-request comparison (2026-12-29, UTC)`
- **Pinned by**: none: a ledger record

### D45: Judge each regressed task against its test counts

- **Decided in**: plan (the user's decision of 2026-12-29, option C)
- **Status**: active
- **Alternatives**: count every task the comparison flags as a regression; set the flagged tasks aside as runner noise without checking them
- **Why**: the regression analysis of 2026-12-29 traced each rise. Some are other pull requests' test growth, such as `test:unit:design-automation` and `test:integration:entrypoint`. Some are contention or noise: `test:unit:frontend-licenses`, `deps:install:docs-playwright`, and macOS's `test:integration:hooks`, `test:integration:eval-fixtures` and `test:integration:design-automation`. None of these is a shortfall.
- **Cost**: each rise's cause rests on an analysis that is not committed; the ledger item carries its figures.
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `Task regressions, checked against test counts`
- **Pinned by**: none: a ledger record

### D46: Record PR #358's rust-cache test slowdown as a shortfall and keep the change

- **Decided in**: plan (the user's decision of 2026-12-29, option A)
- **Status**: active
- **Alternatives**: revert the change; leave the slowdown unrecorded as test growth
- **Why**: #358's new rust-cache rules made each existing rust-cache rule test slower, about +45 s on ubuntu and +67 s on macOS in `test:unit:tasks`. That is a cost of this change, not of others. The revert is declined because the net effect is a large saving: about 80 s per run in ubuntu's fast class and 179 s on macOS.
- **Cost**: the unit job keeps the slowdown until the follow-up items for the unit-test optimisations land.
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `Shortfall, on the user's decision 2b of 2026-12-29`
- **Pinned by**: none: a ledger record

### D47: Correct D41's premise

- **Decided in**: plan (a correction of D41's premise on 2026-12-29, not a new user decision, from PP-1095's research, `meta/research/codebase/2026-12-29-PP-1095-baseline-references-dropped-since-the-baseline.md`, which lands with PP-1095's change)
- **Status**: active
- **Alternatives**: edit D41 in place
- **Why**: not all 312 are ordinary. 16 CI-change commits dropped 304 of them, 3 ordinary commits dropped 7, and 1, a `test:unit:frontend` name, is a misread in the CI log. None of them is in the release-guard lane or from PR #358. D41 is not revisited here: how the CI-change removals are accounted for is the question PP-1095 puts to the user.
- **Cost**: D41's title and Why keep their original wording, which this entry corrects.
- **Enforced at**: `meta/work/PP-1022-redesign-or-remove-release-guard.md` — `Corrected on 2026-12-29 (UTC), from`
- **Pinned by**: none: a work item record

### D48: Judge the four flagged macOS tasks outside the regression analysis as noise

- **Decided in**: plan (the user's decision of 2026-12-29, option A)
- **Status**: active
- **Alternatives**: leave them unjudged; count them as regressions
- **Why**: `test:e2e:visualiser`, `test:integration:visualiser`, `test:unit:frontend` and `build:frontend` each have the same test count on both sides, every after median lies inside the before range, and no pull request in #359 to #366 touched them.
- **Cost**: none recorded: their rises rest on the same saved logs, not on a committed analysis.
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `the user decided that four flagged macOS tasks the`
- **Pinned by**: none: a ledger record

### D49: Count PR #358's own added tests in its shortfall

- **Decided in**: plan (the user's decision of 2026-12-29, option A)
- **Status**: active
- **Alternatives**: exempt them as test growth; record them as a second shortfall with its own revert decision
- **Why**: #358's own 284 new tests, about 21 s per run in ubuntu's fast class and 30 s on macOS in `test:unit:tasks`, are a cost of this change, like the slower existing rust-cache rule tests (D46). Decision 2b covers both effects, and the revert stays declined because of the net saving.
- **Cost**: the unit job keeps both effects until PP-1106, "Parse each task module once in the rust-cache rule analysis", speeds them up.
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `the user decided that #358's own 284 added tests`
- **Pinned by**: none: a ledger record

### D50: Judge the merge-to-prerelease comparison by working time, like for like

- **Decided in**: plan (the user's decision of 2026-12-30, option A)
- **Status**: active
- **Alternatives**: the elapsed time from the push, queue and re-runs included; the timing record's critical path, which on a re-run counts only that attempt's jobs; the full 8 runs before the merge
- **Why**: PP-1046 and the epic's targets count execution time without queue or lock wait, and working time counts a re-run whole. `v1.24.0-pre.138` and `-pre.139` were built with the thin LTO that PR #335 removed, so only the 6 runs after it are like for like.
- **Cost**: the before side has 6 runs, not 8. On all 8 the median falls by 390.5 s; on the 6 it rises by 155.5 s, over the 42 s limit.
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `Post-merge, the merge-to-prerelease comparison (2026-12-30, UTC)`
- **Pinned by**: none: a ledger record

### D51: Record the merge-to-prerelease rise as a shortfall and keep the change

- **Decided in**: plan (the user's decision of 2026-12-30, option A)
- **Status**: active
- **Alternatives**: revert the change; extend the comparison
- **Why**: a revert would lose a larger saving on every pull request. The "Create prerelease" job, where the change adds its work, fell by 88 s. The macOS unit job's median rose by 154 s. One known cost there, about 97 s, is put down to the shortfall of D46 and D49, whose revert was already declined; it comes from the pull-request comparison and was not measured again in these runs.
- **Cost**: the 155.5 s rise stays, and how much of it is unexplained is not quantified. The user chose this on 2026-12-30 when told that about 57 s was not explained. The review of PR #386 then showed that this figure does not hold: it took the 97 s off a median over 8 runs, 2 of which already carry PP-1106's fix. Over the 6 runs without the fix the macOS unit job rose by 277.5 s; the 2 with it took 1335 s and 1255 s, against 1334.5 s before. Those samples are too small to put a figure on the rest.
- **User confirmation**: 2026-12-30: the user kept option A on the corrected figures: PP-1022 closes with the corrected record, a shortfall, revert declined. The user had been told that the 57 s figure was wrong; that the unexplained part has no reliable number and can be larger; that working time over the 6 later runs without PP-1106's fix is 3706.5 s; and that the 2 with it took 3145 s and 3269 s, too few to prove anything.
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `So the unexplained part of the rise is **not quantified**`
- **Pinned by**: none: a ledger record
