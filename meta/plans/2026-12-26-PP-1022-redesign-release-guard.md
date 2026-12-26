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
last_updated: "2026-12-26T21:50:00+00:00"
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
  from any other timestamp in its bytes.
- `tests/unit/tasks/rust_cache_rules.py` refuses a `CARGO_PROFILE_*`
  variable set in `tasks/`, so the cross-compiled test-loopback canary
  turns debug assertions on with `--config
  profile.release.debug-assertions=true` on its own cargo command, never
  on the shipped cross-compile, whose `--config` the fidelity check
  refuses.
- Because the lane keeps its name and stays in `test-integration`, no
  harness change, no new job, no cache key, no `ci-passed` or ruleset
  change, and no `default` change are needed.

## What We're NOT Doing

- No new CI job, so no harness change, no extra concurrent macOS job, and
  no `RUST_CACHE_JOBS` change; candidate (d) and (b) plus (d) are
  rejected in the design note.
- No change to what `_assert_no_test_loopback` scans for or over, or to
  how `cli_cross_compile` builds and stages the shipped binaries; its
  marker literal only moves to the module constant `TEST_LOOPBACK_MARKER`
  so the fidelity check can name it. `cli_cross_compile` gains only the
  cross-compiled canary scan (5.6), which stages nothing.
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
| 1. Scan sees the marker, `zigbuild` link path | canary cross-compiled with `test-loopback` by the shipped artefacts' `cargo zigbuild --release --target <triple>`, debug assertions on, in `cli/target/canary-cross`, must fail `_assert_no_test_loopback` on each of the four triples, or the cross-compile stops | `cli_cross_compile`, in `prerelease:prepare` and `release:prepare` |
| 2. Clean build passes the scan | canary built without `test-loopback` passes the scan; the prerelease scan over every shipped artefact stays | the same lane; `prerelease`/`release` jobs |
| 3. The seam cannot ship | the existing `cargo check --release --keep-going` over the five seamed binaries, exactly as before | the same lane |
| 4. Release stamping, commit half | `assert_staged_launchers_built_from` | `prerelease:prepare`, `release:prepare` |
| 4. Release stamping, build-stamp half | new `assert_staged_launchers_carry_build_stamp`, grepping each of the four staged launchers for an RFC 3339 build timestamp no earlier than HEAD's commit time less a clock-skew allowance and no later than the check, the timestamp kept greppable by `std::hint::black_box`; and new `assert_host_launcher_carries_build_stamp`, reading the host launcher's `version` report (`darwin-arm64` on today's macOS release runners) | `prerelease:prepare`, `release:prepare` |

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
dated with its reason, and in this plan's Decision Log as D1 to D10. The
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
      2, COMMENT); and `draft-pve89h`, "Group runner speed calibration on
      a compile-heavy figure", which does not block PP-1022 and takes
      over its calibration criterion (review 1, pass 4, COMMENT). Both
      named in the design note.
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
  0–15 s; with decisions 5 and 6 the note now predicts about 10–40 s, and
  Phase 3 records it with a falsifier.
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
   about 10–40 s added to `prerelease:prepare`, derived in the design
   note (0–15 s for the canary inside the four shipped cross-compiles
   and one `version` run; 8–20 s for four test-loopback canary
   cross-compiles of a two-crate graph at about 2–5 s each, with std
   prebuilt and zig's libc cache warm, and their scans; under 2 s for
   grepping the four launchers), replaced by 5.6's local measurement
   when it lands. Its falsifier is the post-merge merge-to-prerelease
   comparison showing `prerelease:prepare` more than 40 s slower at the
   median.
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

### Success Criteria

#### Automated Verification

- [ ] `mise run test:integration:release-guard` passes unchanged.
- [ ] `mise run test:unit:tasks --filter test_test_loopback_seam` passes.
- [ ] `mise run cli:check`, `mise run deny:check`, `mise run lint:crate-dependencies:check`
      and `mise run public-api:check` exit 0.
- [ ] `mise run` exits 0.

#### Manual Verification

- [ ] `rg 'const TEST_LOOPBACK_MARKER' cli/*/src/main.rs` finds nothing.

---

## Phase 5: Implement the gate change, test first

### Overview

Seven steps, each red, green, refactor. 5.1 and 5.1b are not gate
changes and may merge first; they must be on `main`, or in the same pull
request, before 5.4 removes
`test_a_release_launcher_reports_its_commit_and_build_time`, so the
build-stamp half is never without a check on a path to a release.
5.2–5.5 change the lane and form the gate change. 5.6 adds the
cross-compiled canary scan to the release path; it needs the canary of
5.2 and lands in the gate change's pull request. 5.1, 5.1b and 5.6 change
the release path, so the merge-to-prerelease comparison applies after
merge (Phase 7).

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


def assert_launcher_carries_build_stamp(launcher: Path) -> None:
    report = LauncherVersionReport.read(launcher)
    if not _BUILD_TIMESTAMP.fullmatch(report.built):
        raise RuntimeError(
            f"launcher {launcher} reports no build time "
            f"({report.built!r}); only a release-profile build without "
            "VERGEN_IDEMPOTENT is stamped"
        )


def assert_host_launcher_carries_build_stamp() -> None:
    assert_launcher_carries_build_stamp(
        cli_binary_path("accelerator", host_platform())
    )
```

`LauncherVersionReport` lives beside the check in `tasks/build.py`. Its
`read` runs `<launcher> version` with a 30 s timeout and parses the
`name: value` lines after the first (`accelerator <version>`) line. A
non-zero exit, an expired timeout or a missing `built` line each raise a
`RuntimeError` naming the launcher and carrying its stdout and stderr.
The release jobs hold the `accelerator-release` concurrency group with
no job timeout, so a hung launcher must not hold it.

TDD (`tests/unit/tasks/test_build.py`, class
`TestAssertLauncherCarriesBuildStamp`, a fake launcher script in
`tmp_path` passed to `assert_launcher_carries_build_stamp`, that prints the launcher's real `render`
format, `accelerator <v>`, `commit: <sha>`, `built:  <value>`,
`target: <triple>`, with a valid version and commit in every case, so
only `built` varies):

1. Red: passes on a whole-second timestamp and on a nanosecond-fraction
   timestamp.
2. Red: fails on `built:  unknown`.
3. Red: fails on `built:  VERGEN_IDEMPOTENT_OUTPUT`.
4. Red: fails, with `LauncherVersionReport.read`'s missing-field
   message, on output with no `built:` line.
5. Red: fails when the launcher exits non-zero.
6. Red: fails when the launcher sleeps past the timeout (the timeout
   patched short).
7. Red: `assert_host_launcher_carries_build_stamp` checks the launcher at
   `cli_binary_path("accelerator", host_platform())` (path patched to a
   fake).
8. Red (`tests/integration/tasks/test_release.py`): `prerelease_prepare`
   and `release_prepare` each call it once, after `cli_cross_compile` and
   `assert_staged_launchers_built_from`, in the call-log style of
   `test_cross_compile_happens_after_version_bump`. The new check joins
   both `_setup` helpers' patches and that test's inline patch list, so
   no existing prepare test runs it against a real `cli/target`.
9. Red (`tests/integration/entrypoint/`, a lane that already depends on
   `build:cli:dev`): the launcher claimed with
   `claim_task_built("accelerator")` parses through
   `LauncherVersionReport.read`, and `assert_launcher_carries_build_stamp`
   refuses it for its `built:  unknown`, which anchors the parser to the
   real output.

Before the gate change merges, a manual run on Apple silicon runs
`mise run build:cli:cross-compile` with `VERGEN_IDEMPOTENT` unset, so the
`zigbuild`-linked darwin-arm64 launcher the prerelease will execute is
staged, then runs `assert_host_launcher_carries_build_stamp` against it,
recording the output.

### 5.1b The build timestamp in every staged launcher

**File**: `cli/launcher/src/version/outbound/build_metadata.rs`,
`tasks/build.py`, `tasks/git.py`, `tasks/release.py`
**Changes**: `build_date` returns
`or_unknown(std::hint::black_box(option_env!("VERGEN_BUILD_TIMESTAMP")))`,
as `commit_sha` does, and the reason the commit's comment gives covers
both, so the comment moves above the pair rather than being repeated. A
named check greps each of the four staged launchers' bytes for an RFC 3339
build timestamp inside a window, and `prerelease_prepare` and
`release_prepare` call it right after `assert_staged_launchers_built_from`
with the window from HEAD's commit time to now.

```python
_BUILD_TIMESTAMP_BYTES = re.compile(
    rb"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,9})?Z"
)
_STAMP_CLOCK_SKEW = timedelta(minutes=5)


@dataclass(frozen=True)
class BuildWindow:
    opened: datetime
    closed: datetime

    @classmethod
    def since_commit(cls, committed: datetime, now: datetime) -> Self:
        return cls(committed - _STAMP_CLOCK_SKEW, now + _STAMP_CLOCK_SKEW)

    def holds(self, stamp: datetime) -> bool:
        return self.opened <= stamp <= self.closed


def assert_staged_launchers_carry_build_stamp(window: BuildWindow) -> None:
    for _triple, platform in TARGETS:
        binary = cli_binary_path("accelerator", platform)
        if not any(
            window.holds(stamp) for stamp in build_timestamps_in(binary)
        ):
            raise RuntimeError(
                f"staged launcher {binary.name} embeds no build time between "
                f"{window.opened:%Y-%m-%dT%H:%M:%SZ} and "
                f"{window.closed:%Y-%m-%dT%H:%M:%SZ}; the launcher's build "
                "script stamps it only in a release-profile build without "
                "VERGEN_IDEMPOTENT"
            )
```

`build_timestamps_in` parses each match to a UTC `datetime`, truncating a
fraction past microseconds, which `datetime` cannot hold. `git.head_commit_time`
reads `git show -s --format=%cI HEAD`. The window is sound because a
launcher carrying HEAD's commit was stamped by a build script that ran
after HEAD existed; the skew allowance covers a commit made on a machine
whose clock differs from the runner's. A stray timestamp elsewhere in a
launcher's bytes cannot pass the check unless it falls inside the window.

TDD (`tests/unit/tasks/test_build.py`, class
`TestAssertStagedLaunchersCarryBuildStamp`, staging four fake launchers in
`tmp_path` as `TestAssertStagedLaunchersBuiltFrom._stage` does; and
`tests/unit/tasks/test_git.py` or the module's existing test file):

1. Red: passes when each launcher embeds a whole-second timestamp inside
   the window, and when each embeds a nanosecond-fraction one.
2. Red: fails, naming `accelerator-linux-x64`, when that launcher embeds
   `VERGEN_IDEMPOTENT_OUTPUT` and no timestamp.
3. Red: fails when that launcher's only timestamp lies before the window
   (a stale stamp), and when it lies after it.
4. Red: passes when an out-of-window timestamp sits beside an in-window
   one, and fails when only the out-of-window one is left.
5. Red: `BuildWindow.since_commit` opens five minutes before the commit
   and closes five minutes after now.
6. Red: `git.head_commit_time` parses `%cI` output with a non-UTC offset
   to the same instant in UTC.
7. Red (`tests/integration/tasks/test_release.py`): `prerelease_prepare`
   and `release_prepare` each call it once, after
   `assert_staged_launchers_built_from`, with
   `BuildWindow.since_commit(<patched head_commit_time>, <patched now>)`;
   it joins both `_setup` helpers' patches and the call-log test's
   inline patch list, as 5.1's check does.
8. `std::hint::black_box` around the build timestamp has no unit-level
   red: whether the optimiser keeps a constant as one run of bytes
   depends on the target and the compiler version, and only a real
   cross-compile shows it. Its red is the manual run below, made first
   without `black_box`: `mise run build:cli:cross-compile` on Apple
   silicon with `VERGEN_IDEMPOTENT` unset, then
   `assert_staged_launchers_carry_build_stamp` over the four staged
   launchers, recording each triple's result. Then green: add
   `black_box`, cross-compile again, and record all four passing. If the
   first run already passes on every triple, `black_box` is added all
   the same, on the user's decision of 2026-12-26 and the precedent of
   `96c76a05`, and the plan's Deviations record that no triple failed
   first. The existing `build_date_reads_its_vergen_key_or_unknown`
   pins that the value itself is unchanged.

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
note. The seam's structural test gains `test-loopback-canary`, by that
exact name, as the one exemption to its reverse check, red first: a
fixture member named otherwise that depends on the seam still fails it.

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
`CARGO_PROFILE_*`, and this model only reads them.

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
  `CargoCommand` `_cross_compile` returns, passed in. It raises when no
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
  `tasks/build.py` as the named constant `TEST_LOOPBACK_MARKER`), the
  feature name from the `test-loopback` feature each seamed crate and the
  canary declare, the `compile_error!` condition from
  `all(feature = "<feature>", not(debug_assertions))`; and a canary that
  defines its own marker or does not invoke the shared seam.

TDD (`tests/unit/tasks/test_release_fidelity.py`, fixture manifests,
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
  write; `--config` on the cross-compile command; the canary's own
  cross-compile command (5.6), carrying `--config`, not read as the
  shipped one;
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

- `tasks/README.md` "The test-loopback release guard": describe the
  canary, the shared seam, the fidelity check, the cross-compiled canary
  scan in `cli_cross_compile` and the four-launcher build-timestamp
  check; drop the "relinks only the binaries" sentence. The "Debug builds for the test lanes"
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

### 5.6 The cross-compiled canary scan on the release path

**File**: `tasks/build.py`
**Changes**: inside `cli_cross_compile`, after each triple's shipped
binaries are scanned and staged, cross-compile the canary with
`test-loopback` for that triple and refuse to continue unless
`_assert_no_test_loopback` rejects it. Nothing it builds is staged.

```python
CANARY_CROSS_TARGET_DIR = CLI_DIR / "target" / "canary-cross"


def _canary_cross_compile(triple: str) -> CargoCommand:
    shipped = _cross_compile(triple, CLI_WORKSPACE_CARGO_TOML)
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


def assert_release_scan_sees_test_loopback(canary: Path) -> None:
    try:
        _assert_no_test_loopback(canary)
    except RuntimeError:
        return
    raise RuntimeError(
        f"{canary}: the test-loopback scan did not reject a canary built "
        "with test-loopback, so it cannot be trusted to guard this "
        "triple's release artefacts"
    )
```

The canary's command is the shipped cross-compile's plus only what
selects the canary, its feature, its own target dir and debug assertions
on, so the canary is linked by the same `zigbuild` path, profile and
environment as the shipped artefacts. Its own target dir keeps the debug
assertion change from touching the shipped artefacts' build. Debug
assertions are turned on by `--config` on this command, never by a
`CARGO_PROFILE_*` variable, which `rust_cache_rules.py` refuses in
`tasks/`, and never on the shipped command, whose `--config` the fidelity
check refuses.

TDD (`tests/unit/tasks/test_build.py`):

1. Red (`TestAssertReleaseScanSeesTestLoopback`): passes on a fake canary
   carrying `ACCELERATOR_CANARY_TEST_LOOPBACK_MARKER`; fails, with the
   message above, on one without it.
2. Red (`TestCompilingBuilds`): `cli_cross_compile`'s argvs are, per
   triple, the shipped `cargo zigbuild` argv followed by the canary's,
   whose arguments are the shipped arguments plus exactly `-p
   test-loopback-canary --features test-loopback --target-dir
   <canary-cross> --config profile.release.debug-assertions=true`; the
   existing `test_each_cross_compile_prints_cargos_messages_through_a_pty`
   is split so the server keeps its one-command expectation.
3. Red: `cli_cross_compile` stops, naming the triple's canary path under
   `cli/target/canary-cross/<triple>/release/test-loopback-canary`, when
   the scan does not reject the canary (the scan patched to pass), and
   stages nothing from that directory.
4. Red: the fidelity check's `ReleaseBuildEnvironment.read` still refuses
   `--config` on the shipped command, and accepts the canary's command
   being a different one (5.3's case list gains this).
5. Green: the code above; `staging_nothing` gains
   `assert_release_scan_sees_test_loopback`.
6. Refactor: none expected beyond naming.

The manual Apple silicon run of 5.1 and 5.1b runs the whole
`build:cli:cross-compile`, so it also records the scan rejecting the
canary on all four triples, and the time the four canary builds and scans
add, for the merge-to-prerelease prediction.

### Success Criteria

#### Automated Verification

- [ ] `mise run test:unit:tasks --filter "TestAssertLauncherCarriesBuildStamp or TestAssertStagedLaunchersCarryBuildStamp or TestAssertReleaseScanSeesTestLoopback or TestCompilingBuilds or test_release_fidelity"`
      passes.
- [ ] `mise run test:unit:cli --filter 'test(build_date_reads_its_vergen_key_or_unknown)'`
      passes.
- [ ] `mise run test:integration:tasks --filter test_release` passes.
- [ ] `mise run test:integration:entrypoint` passes.
- [ ] `mise run test:integration:release-guard` passes twice in a row
      locally, with the five `does_not_compile` cases unchanged.
- [ ] `mise run check` and then bare `mise run` exit 0.

#### Manual Verification

- [ ] The lane's local wall time, with the canary and seam cleaned from
      the target dir, is recorded for Phase 3's residual bound.
- [ ] The manual release-launcher run of 5.1 is recorded.
- [ ] The manual cross-compile of 5.1b is recorded twice, without and
      with `black_box`: per triple, whether
      `assert_staged_launchers_carry_build_stamp` passed.
- [ ] The same run records the cross-compiled canary scan rejecting the
      canary on all four triples, and the seconds the four canary builds
      and scans added, against the 8–20 s predicted.
- [ ] The pull request diff leaves `guarded_release_check`, its test, the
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

### Success Criteria

#### Manual Verification

- [ ] Accepted in every judged class on both OSes: candidate median below
      the baseline minimum, no regression, no failing task, no lane test
      count falling once the gate change mappings are applied.
- [ ] `measure:check-coverage` over the candidate runs reports nothing
      unaccounted for.
- [ ] The measured saving is at or above the prediction's lower bound.

---

## Phase 7: Pull-request ready

### Steps

1. Rebase on `main` (with the seam sibling merged, and 5.1 merged or in
   this pull request) and run `mise run fix && mise run check`, then bare
   `mise run` to 0.
2. The pull request description shows the design, the guarded-property
   table, the gate change entry and the experiment verdicts; it lists no
   new task, since none is added, and notes the lane's reworded
   description. It says that the change alters the release path (the
   cross-compiled canary scan, the four-launcher build-timestamp check,
   the host launcher check and `black_box` on the launcher's build
   timestamp), that the manual Apple silicon cross-compile of 5.1b and
   5.6 was run, with its results, and that the merge-to-prerelease
   comparison follows merge.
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
   (`cli_cross_compile`, `prerelease:prepare`, `release:prepare`), judged
   against the predicted 10–40 s added to `prerelease:prepare`; and the
   first post-merge prerelease log read for the four-launcher
   build-timestamp check, the host launcher check and the cross-compiled
   canary scan passing on all four triples.

### Success Criteria

#### Automated Verification

- [ ] `mise run` exits 0.

#### Manual Verification

- [ ] The user's approval is recorded before the merge commit.
- [ ] `assert_host_launcher_carries_build_stamp`,
      `assert_staged_launchers_carry_build_stamp` and `black_box` on the
      launcher's build timestamp are on `main` or in this pull request.
- [ ] The cross-compiled canary scan is in this pull request, and the
      manual Apple silicon cross-compile shows it rejecting the canary
      on all four triples.

---

## Testing Strategy

### Unit Tests

- The seam's structural test (Phase 4).
- `assert_launcher_carries_build_stamp` and its host wrapper: whole-second and
  fractional timestamps pass; `unknown`, the idempotent placeholder, a
  missing `built:` line, a failing launcher and a hung launcher fail.
- `assert_staged_launchers_carry_build_stamp`, `BuildWindow` and
  `git.head_commit_time`: in-window whole-second and fractional stamps
  pass; a missing, stale or future stamp fails, naming the launcher.
- `assert_release_scan_sees_test_loopback` and `cli_cross_compile`'s
  canary command and refusal.
- The fidelity model's cases listed in 5.3 (`tests/unit/tasks/`).
- The existing `test_raises_when_a_launcher_lacks_the_head_commit` is the
  commit half's failing-fixture test.

### Integration Tests

- `test:integration:tasks`: both build-stamp checks' call order in both
  prepare tasks.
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
   and once with `black_box` on the build timestamp (5.1, 5.1b); the
   same run shows the cross-compiled canary scan rejecting the canary on
   all four triples and times it (5.6).
3. Read a post-merge prerelease log for both build-stamp checks and the
   cross-compiled canary scan passing.

## Performance Considerations

The lane drops from two release builds of the five binaries' workspace
graph to two builds of a two-crate graph plus the unchanged check. The
prerelease gains, per triple, the canary in the shipped cross-compile and
a test-loopback canary cross-compile of its own with its scan, plus one
`version` run and a grep of the four staged launchers: about 10–40 s on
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
- **Pinned by**: pending: the release-guard lane's canary tests (Phase 5.4)

### D2: A pull-request release-profile check on macOS

- **Decided in**: plan (the user's decision of 2026-12-26)
- **Status**: active
- **Alternatives**: ubuntu only, leaving macOS pull requests without one
- **Why**: it costs seconds and covers a native Mach-O link and `-C strip` on the host toolchain.
- **Cost**: a few seconds of macOS runner time on every pull request.
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `Decision 2, a macOS pull-request release-profile check (2026-12-26)`
- **Pinned by**: pending: the release-guard lane on `macos-latest` (Phase 5.4)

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
- **Pinned by**: pending: `TestAssertLauncherCarriesBuildStamp` (Phase 5.1)

### D5: Scan a `zigbuild`-cross-compiled test-loopback canary in `cli_cross_compile`

- **Decided in**: plan (the user's decision of 2026-12-26)
- **Status**: active
- **Alternatives**: leave the `zigbuild` link path to the prerelease scan of the shipped artefacts, as recommended
- **Why**: it closes the `zigbuild` link-path gap that no check covers today.
- **Cost**: four small cross-compiles and scans in every prerelease and release, derived at 8–20 s.
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `Decision 5, scanning the cross-compiled canary (2026-12-26)`
- **Pinned by**: pending: `TestAssertReleaseScanSeesTestLoopback` and `TestCompilingBuilds` (Phase 5.6)

### D6: Check all four staged launchers for a build timestamp, kept greppable by `black_box`

- **Decided in**: plan (the user's decision of 2026-12-26)
- **Status**: active
- **Alternatives**: check the host launcher only and infer the other three, as recommended
- **Why**: the release-path check then observes all four launchers instead of inferring three.
- **Cost**: a grep of four launchers per prerelease, under 2 s, and a `black_box` the optimiser cannot see through.
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `Decision 6, every staged launcher's build timestamp (2026-12-26)`
- **Pinned by**: pending: `TestAssertStagedLaunchersCarryBuildStamp` (Phase 5.1b)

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
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `Decision 8, the macro defining `TEST_LOOPBACK_MARKER` unnamed at the`
- **Pinned by**: pending: `tests/unit/tasks/test_test_loopback_seam.py` (Phase 4)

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
