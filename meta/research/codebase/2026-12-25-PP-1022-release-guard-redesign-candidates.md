---
type: "codebase-research"
id: "2026-12-25-PP-1022-release-guard-redesign-candidates"
title: "What PP-1022's design choice for release-guard needs, per candidate"
date: "2026-12-25T12:53:49+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1022"
parent: "work-item:PP-1022"
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed", "codebase-research:2026-12-24-release-build-lto-benchmarks", "codebase-research:2026-12-24-PP-1046-release-time-estimate"]
topic: "What PP-1022's design choice for release-guard needs, per candidate"
tags: ["research", "codebase", "release-guard", "ci", "test-loopback", "ci-timing", "gate-change"]
revision: "30e835c169fd4a513cfcde0ce215c769bdf1d90b"
repository: "accelerator"
last_updated: "2026-12-25T12:53:49+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# What PP-1022's design choice for release-guard needs, per candidate

**Date**: 2026-12-25 12:53 UTC
**Author**: Toby Clemson
**Git Commit**: 30e835c1 (working copy on `main` at `eb91890a`, PR #341)
**Branch**: jj workspace `release-guard`, on `main`
**Repository**: accelerator

## Research Question

For PP-1022 (`meta/work/PP-1022-redesign-or-remove-release-guard.md`) and
its review, research what the design choice needs for each candidate: (b) a
canary crate, (d) its own job, (e) a move to `main` plus nightly, (f)
removal, or a combination. Cover:

- where release-guard is defined and run, and what it builds and scans;
- which crates carry the seam, and how the release profile is read;
- the `needs` chains to prerelease and release, and the required checks;
- how PP-1049's coverage check, the baseline inventory, PP-1063's
  per-class judging and PP-1046's release estimate treat or would measure
  a change;
- the cache keys, and the lane and critical-path timings;
- what each candidate needs to be faithful (fidelity check inputs) and
  testable (violating fixtures).

## Summary

**The item's premise has moved since E1 ran.** PR #335 ("Drop thin LTO
from release builds to cut compile time", merged 2026-12-24 14:57 UTC as
`1bc0f728`) removed `lto = "thin"` from `cli/Cargo.toml`'s release
profile, which is now only `strip = true` (`cli/Cargo.toml:300-305`).
E1's ubuntu runs (base `7b7fb0f6`), its first macOS slug and its re-run
`e1-release-guard-macos-2` all build with thin LTO. I checked the macOS-2
branches `baseline/1` and `candidate/9`, and both still carry
`lto = "thin"`. Every E1 figure and saving estimate PP-1022 quotes therefore
describes a profile `main` no longer ships.

On three post-#335 pull-request runs, all with full-match warm restores:

| Run | release-guard ubuntu | release-guard macOS | integration job ubuntu / macOS | unit job ubuntu / macOS |
|---|---|---|---|---|
| 51776760739 | 272.8 s | 443.4 s | 382 / 543 s | 1047 / 1312 s |
| 51667514177 | 362.0 s | 644.1 s | 434 / 791 s | 765 / 1342 s |
| 51657706435 | 359.4 s | 601.5 s | 442 / 729 s | 655 / 1303 s |

These are down from E1's 885 s and the inventory's 841 s on ubuntu, and
from 1398 s at the median on macOS. Release-guard no longer sets the
pull-request critical path:

- **ubuntu:** release-guard finishes 2–17 s *before*
  `test:integration:skill-invocation`, so it no longer ends the job.
- **macOS:** it finishes 51–82 s after the last other task
  (`conformance`), so it ends the job by about a minute.
- **Both:** the critical path is now `Run unit tests (macos-latest)`,
  1303–1342 s, which is 550–800 s longer than macOS integration.

Read on three runs only, then: every candidate's pull-request
critical-path saving is now about 0 s. Removing release-guard from
`test-integration` entirely would shorten that job by about 0 s on ubuntu
and about 50–80 s on macOS. None of it would reach `CI passed` while
macOS unit tests run 1300 s. What is left to win is runner time, about
270–360 s ubuntu and 440–640 s macOS per run, and contention. PP-1022's
predictions (500–700 s for (b), 200–280 s for (d)) and its falsifier would
both fail against today's baseline. **This changes the item's approach:**
its Summary, the E1 gate and Requirement 5's predictions need revisiting
with the user before a design is chosen. E1's macOS result, still running
on a thin-LTO base, can no longer settle the "Shape" and "Contention"
questions for the profile `main` now ships.

Other findings that rule candidates in or out, or add work:

- **(b) is costlier than the item assumes.** No shared seam code exists.
  The `compile_error!`, the marker `const` and the `black_box` are copied
  into each of the five binaries' `main.rs`. Requirement 3 demands a
  canary that uses the seam code "as a dependency, not a copy", so (b)
  first needs a new shared seam library crate, with all five binaries
  refactored onto it. Even then each binary keeps its own `cfg` gate,
  because `compile_error!` and `feature = "test-loopback"` are evaluated
  per crate.
- **Fidelity has little left to read.** There are no
  `[profile.release.package.*]` overrides, no `.cargo/config.toml`, and
  no `CARGO_PROFILE_RELEASE_*` set anywhere on the prerelease path. A rule
  in `tests/unit/tasks/rust_cache_rules.py` forbids `tasks/` and
  `mise.toml` from setting `CARGO_PROFILE_*`. The prerelease reference is
  therefore `cli/Cargo.toml`'s `[profile.release]` plus cargo's defaults,
  built by `cargo zigbuild --release --target <triple>` on `macos-latest`
  for four triples.
- **Property 4 is partly covered already, on the release path.**
  `assert_staged_launchers_built_from(version, commit=HEAD)`
  (`tasks/build.py:599-623`) runs in `prerelease:prepare` and
  `release:prepare` (`tasks/release.py:229,264`). It greps each staged
  cross-compiled launcher for its version and commit. It does not check
  the build timestamp.
- **(d) and any added job cannot be judged by the harness as it is.**
  `ci-experiment:push` takes one `--job`, which must exist in both arms'
  `main.yml`. `compare-ci` takes one `--figure`, and a candidate-only job
  always gives "too few runs". PP-1022's conditional harness blocker
  applies to (d), (b)+(d) and any split.
- **(e) and (f) need no harness change but are gate changes.** The
  coverage check sees release-guard's 32 references (16 tests × 2 OSes)
  and two lanes, but no check key: `test:*` tasks are never checks. A
  move within `main.yml` keeps coverage, because references are keyed by
  leaf, OS and test and not by job. A move to another workflow is read
  only on `schedule` or `workflow_dispatch`, which brings in the PP-1058
  coupling.
- **Calibration is tied to release-guard by a constant,**
  `SPEED_GROUPING_TASK` (`tasks/shared/ci_timing/speed_calibration.py:44`).
  Placing a run in a speed class reads only the probe, so the committed
  ubuntu classes keep working whatever happens. Any new calibration needs
  release-guard's `Finished in` in every repetition of the calibrated job.
  The committed ubuntu calibration (`speed-calibration-ubuntu-2`, base
  `9435838d`) predates #335.

## Detailed Findings

### Where release-guard is defined and run

- **mise:** `mise.toml:405-408` declares `test:integration:release-guard`,
  which depends only on `deps:install:python` and runs
  `invoke test.integration.release-guard`. It is a member of the
  `test:integration` roll-up (`mise.toml:626-643`, line 641), which
  `test` (`:673-675`) and so `default` (`:941-943`) run.
- **Invoke:** `tasks/test/integration.py:147-150` is a plain `@task`
  whose only line is `uv run pytest tests/integration/release_guard -v`.
  It sets no env and has no `--filter`.
  - It is listed in `_EXEMPT_GUARDS` in `tests/unit/tasks/test_mise.py:698-705`.
  - It is listed in `_LANES_NEEDING_NO_DEV_BUILD` (`:96-97`).
  - It is listed in `tasks/README.md:135-140` and `CLAUDE.md`.
- **Tests:** `tests/integration/release_guard/test_release_guard.py` is
  the only file in the directory, with no conftest. It has 16 cases:
  - `test_a_release_binary_built_with_test_loopback_is_rejected[×5]`
    (:95-100): property 1.
  - `test_a_default_release_binary_passes_the_loopback_guard[×5]`
    (:103-107): property 2.
  - `test_a_release_launcher_reports_its_commit_and_build_time` (:110-128):
    property 4. It runs `accelerator version` and asserts a 40-hex
    `commit` and `built == VERGEN_IDEMPOTENT_OUTPUT`.
  - `test_a_release_build_with_test_loopback_does_not_compile[×5]`
    (:169-177): property 3. It expects a non-zero exit, the guard message
    and ``could not compile `<package>` `` per package.
- **Builds** (`_build_release`, :37-78):
  - `cargo build --release --manifest-path cli/Cargo.toml --bin …` for
    the five binaries, adding `--features <pkg>/test-loopback,…` only for
    the second variant.
  - Env: `VERGEN_IDEMPOTENT=1`, `CARGO_TARGET_DIR=cli/target/release-guard`
    and `CARGO_PROFILE_RELEASE_DEBUG_ASSERTIONS=true`.
  - The check fixture (:134-166) runs `cargo check --release --keep-going`
    with all five features and `CARGO_PROFILE_RELEASE_DEBUG_ASSERTIONS=false`.
  - Both call `subprocess.run` directly, not `run_cargo`, so PP-1039's
    stale-cache guard never inspects them. The helper rule scans `tasks/`
    only.
- **The seamed set:** this is modelled in `tasks/shared/dev_builds.py`.
  - `_LOOPBACK_SEAMED = ("jira","linear","research","shortcut")` (:19).
  - `LAUNCHER` has `loopback_seam=True` (:48).
  - `DevBinary.features` (:28-32) produces the feature strings.
- **CI:** there is no step of its own. It runs inside
  `mise run test:integration` in `test-integration`
  (`.github/workflows/main.yml:113-216`, step at :205-210), a matrix of
  `ubuntu-latest` and `macos-latest`.

### What it scans: `_assert_no_test_loopback`

- `tasks/build.py:351-367` searches the whole file for the raw substring
  `b"TEST_LOOPBACK_MARKER"` and raises `RuntimeError` on a hit.
- **Release path:**
  - `cli_cross_compile` (`tasks/build.py:436-459`, call at :452) scans all
    12 `_CLI_RELEASE_BINARIES` (:42-55) on each of the four triples
    (`tasks/shared/targets.py:8-13`), before staging.
  - It is called from `prerelease_prepare` (`tasks/release.py:228`) and
    `release_prepare` (:263).
  - It does not scan the visualiser server, which gets
    `_assert_no_e2e_insecure` (`build.py:334-348`), or the runtime archives.
- **Unit tests:** `tests/unit/tasks/test_build.py:243-263`
  (`TestAssertNoTestLoopback`) cover it on synthetic bytes, with the
  marker absent, a linear marker and a jira marker.

### The seam: which crates carry it

| Package | Binary | Feature | `compile_error!` | marker `const` | `black_box` |
|---|---|---|---|---|---|
| `accelerator` | `accelerator` | `cli/launcher/Cargo.toml:33` | `launcher/src/main.rs:68-69` | :72 | :642-643 |
| `jira-cli` | `accelerator-jira` | `cli/jira-cli/Cargo.toml:24` | `jira-cli/src/main.rs:50-51` | :54 | :1047-1048 |
| `linear-cli` | `accelerator-linear` | `cli/linear-cli/Cargo.toml:24` | `linear-cli/src/main.rs:40-41` | :43 | :666 |
| `accelerator-research` | `accelerator-research` | `cli/research-cli/Cargo.toml:25` | `research-cli/src/main.rs:102-103` | :106 | :118-119 |
| `shortcut-cli` | `accelerator-shortcut` | `cli/shortcut-cli/Cargo.toml:24` | `shortcut-cli/src/main.rs:53-54` | :56 | :470 |

- **Feature:** each declares `test-loopback = []`, with no forwarding
  between crates.
- **Guard:** the cfg is
  `#[cfg(all(feature = "test-loopback", not(debug_assertions)))]`, with the
  message `"test-loopback must never be enabled in a release build"`.
- **Marker:** a per-crate `const TEST_LOOPBACK_MARKER: &str =
  "ACCELERATOR_<NAME>_TEST_LOOPBACK_MARKER"`, kept alive by
  `std::hint::black_box` at the top of `main()`.
- **Other gated code:** `context.rs` in jira, linear and shortcut, and
  `research-cli/src/guard.rs`.
- **Consequence for (b):** nothing exports the seam, so there is no seam
  code for a canary to depend on. The closest existing small crate is
  `cli/verify` (`accelerator-verify`, 63 lines, bin-only, no seam). The
  only "canary" in the repo is an unrelated eval string.

### The release profile, and how the prerelease reads it

- **Profile:** `cli/Cargo.toml:300-305` sets `[profile.release]` to
  `strip = true` only. The comment records why: "`lto` stays at its
  default … 'thin' … builds about six times slower".
  - There are no release package overrides; the only package overrides
    are dev ones (:309-316).
  - There is no `.cargo/config.toml` and no `rust-toolchain` file. Rust is
    1.90.0, pinned in `mise.toml:10`, with `rust-version` at
    `cli/Cargo.toml:58`.
- **Prerelease:** the `prerelease` job runs on `macos-latest`
  (`main.yml:1098-1267`). Through `run_cargo` (`tasks/shared/cargo.py:85-148`)
  it runs `cargo zigbuild --release --target <triple>` per triple
  (`tasks/build.py:370-373, 436-459`).
  - `cargo_environment` (`tasks/shared/cargo_command.py:100-107`) passes
    the env through, apart from tokens.
  - No `CARGO_PROFILE_RELEASE_*` is set anywhere on this path.
  - The rule `FINGERPRINT_VARIABLE_IN_TASK`
    (`tests/unit/tasks/rust_cache_rules.py:64-68, 87-89, 411-423`) forbids
    `tasks/` and `mise.toml` from setting `CARGO_PROFILE_*`.
- **Only override in the repo:** `CARGO_PROFILE_RELEASE_DEBUG_ASSERTIONS`,
  set by release-guard's own test (`test_release_guard.py:71, :164`).
- **Effective attributes the fidelity check would compare** (cargo
  defaults unless set):
  - opt-level 3;
  - `lto = false`, the default, meaning thin-local LTO, not "off";
  - `strip = true`;
  - codegen-units 16;
  - debug-assertions off, which the guard reference overrides to on.
- **Native versus cross-compiled:** release-guard builds natively on each
  CI runner, while the prerelease cross-compiles with zig for four
  triples. The PP-747 plan names the reason it runs on both OSes:
  "covers both linker families the shipped artefacts use"
  (`meta/plans/2026-10-19-PP-747-bound-cache-root-growth.md:2748-2791`).
  PP-959's `movabs` bug on `x86_64-apple-darwin` was visible only in a
  cross-compile of that target. Neither release-guard nor any canary
  tests the zig cross-link path.

### Release stamping (property 4)

- **Build script:** `cli/launcher/build.rs:12-20` maps `PROFILE` and
  stamps through `cli/launcher/build/version_stamp.rs:35-53`.
  - Every build gets the target triple.
  - Only `release` adds `VERGEN_BUILD_TIMESTAMP` and the full
    `VERGEN_GIT_SHA`.
  - `fail_on_error()` is deliberately not called, so a build without git
    degrades to a placeholder rather than failing.
- **Reading the stamp:** `cli/launcher/src/version/outbound/build_metadata.rs:15-33`
  reads it, and `version/inbound/cli.rs:9` prints it.
- **Two existing checks:**
  - **Release-guard's test** (:110-128) runs the native release launcher
    under `VERGEN_IDEMPOTENT=1`.
  - **`assert_staged_launchers_built_from`** (`tasks/build.py:599-623`)
    greps the commit and version from each staged cross-compiled
    launcher, on prerelease and release. It checks the commit but not the
    build time. It needs a build without `VERGEN_IDEMPOTENT`.
  - Cargo-side stamp tests live in `cli/launcher/tests/version_stamp.rs:63-114`
    and `version.rs`. They run in `test:unit:cli`, under dev profiles.
- **Meaning for (f) or (b):** under these designs property 4's commit
  half is already checked on the release path, inside `prerelease`
  itself, so a failure stops the publish. The build-stamp half has no
  other check. A pull-request check of stamping exists only in
  release-guard.

### CI: `needs` to prerelease and release, and the required check

- **Triggers:** `pull_request` (opened, reopened, synchronize) and
  `push` to `main` (`main.yml:3-11`). There is no schedule in `main.yml`.
  The only scheduled workflow is `runtime-pin-guard.yml` (cron `17 6 * * *`).
- **`prerelease` needs** (`main.yml:1101-1115`): check-docs, test-unit,
  test-integration, test-e2e, test-visual-regression, check-build-system,
  check-visualiser-server, check-visualiser-frontend, check-cli,
  check-supply-chain, check-architecture, check-attribution,
  assemble-runtime and smoke-runtime.
  - Its only condition is `if: github.event_name == 'push'`. With no
    `always()`, a failed need skips it.
  - `release` needs approve-release (which needs prerelease),
    assemble-runtime and smoke-runtime (:1307-1310), again with no
    `always()`.
  - So today, release-guard failing in `test-integration` stops both
    prerelease and release.
- **Required check:** `ci-passed` ("CI passed", `main.yml:930-957`).
  - It needs 12 jobs, runs under `always()`, and fails unless every
    result is `success`.
  - The ruleset "Default" (18227251) requires only `CI passed`
    (`meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md:191-198`).
  - Pinned by `test_the_gate_is_the_check_the_ruleset_requires` and
    `test_the_gate_waits_on_every_blocking_pull_request_check`
    (`tests/unit/tasks/test_workflows.py:839-852`). The second requires
    `ci-passed` to need exactly the jobs that are not push-only.
  - **For (d):** a new pull-request job is added to `ci-passed`'s needs
    by that test, so the ruleset need not change. For it to stop a
    publish it must also be added to `prerelease`'s needs.
- **Aggregator set for nightly isolation:** `_AGGREGATOR_JOBS`
  (`test_workflows.py:509`).

### Cache keys

- **Action:** `Swatinem/rust-cache@c19371144…` on every cached job.
  - Key input: `steps.cache-pins.outputs.key`, from
    `python -m tasks.shared.cache_pins "$GITHUB_JOB"`.
  - That is a sha256 of `cli/Cargo.toml`'s `[profile]`, `[patch]` and
    `[workspace.dependencies]` tables, plus per-job tool pins
    (`tasks/shared/cache_pins.py:121-209`).
  - #335 changed `[profile]`, and so every key. The post-#335 integration
    key starts `v0-rust-c261ba7c…-test-integration-<OS>-<arch>-…-6f165db2`.
- **Where `cli/target/release-guard` is cached:** only in
  `test-integration`, through `workspaces: cli` and
  `cli -> target/release-guard` (`main.yml:176-180`).
- **Guarded job list:** `RUST_CACHE_JOBS` (`cache_pins.py:161-177`).
  `test_cache_pins.py:230-231` asserts it equals `main.yml`'s rust-cache
  jobs.
- **Rules every guarded job must meet:**
  - the cache-pins step before rust-cache;
  - the `ACCELERATOR_RUST_CACHE_HIT/KEY` hand-over;
  - `actions: write` and `persist-credentials: false`;
  - an always() annotations step;
  - no `CARGO*` variables after rust-cache.

  These are enforced by `tests/unit/tasks/rust_cache_rules.py:76-117`. A
  new job under (d) or (b)+(d) joins the list and inherits these rules.
- **Target folding:** `test_the_guard_knows_every_directory_rust_cache_caches`
  (`test_rust_cache_workflow.py:621-632`) folds `target/release-guard`
  into `cli/target`.
- **In an experiment:** the harness defaults to restore-only, so a new
  job's own key has no `main` entry and restores cold. `--save-caches`
  needs headroom, and usage was 266.7 GB against 250 GB on 2026-12-23.

### Coverage check (PP-1049) and the baseline inventory

- **Inventory:** `meta/measurements/PP-1014-baseline-inventory.json`.
  - Two lanes, `test:integration:release-guard` on ubuntu and on macOS,
    each with `baseline_count: 16` and source `50716900970/1`
    (`.json:391-406`).
  - Both run on every run of both pipelines (`.json:743-756`, `1071-1084`).
  - The 16 tests are in `…/tests/test%3Aintegration%3Arelease-guard.json`,
    each `oses: ["ubuntu","macos"]`. That makes 32 references.
- **No check key:** `check_keys_of` drops `test`/`test:*`
  (`tasks/shared/ci_timing/baseline_inventory.py:450-451, 516-520`).
- **References keyed without the job:** references are keyed
  `leaf|os|test` (`observations.py:364-374`).
  - Moving the leaf to another job in `main.yml` keeps coverage.
  - Renaming the leaf or the tests, collapsing a parametrisation,
    dropping macOS or removing the lane each needs a Gate change entry,
    or `--removed`/`--renamed` with a commit. Otherwise the result is
    MISSING or a fallen lane.
  - A renamed leaf also needs a `LANE_RUNNERS` entry
    (`tasks/shared/ci_timing/lanes.py:59`).
- **Runs it reads:** only `main.yml` runs on `pull_request` or `push`,
  plus other workflows on `schedule` or `workflow_dispatch`
  (`baseline_coverage/runs.py:82-92`). Experiment runs are set apart and
  cannot prove coverage. Under (e), a nightly in a new workflow file is
  read only as a scheduled workflow.
- **Ledger:** `## Gate changes` is empty, and the template is at
  `PP-1014-experiment-ledger.md:54-78`.

### Judging a change: PP-1063, the harness and PP-1046

- **Decision rule:** `tasks/shared/ci_timing/comparison.py`.
  - Constants at :67-71: 5 runs per arm, ×1.05 for tasks, a 2 s floor.
  - It judges one `--figure` per class. Every other figure in the class
    can still reject.
  - A candidate-only job gives "too thin" in every class, so "too few
    runs".
  - Test counts are judged over the whole stratum (:755-788).
  - It never filters on cache warmth (`stratum.py:58-73`).
- **Harness:** `tasks/ci_experiment/`.
  - One `--job`, which must exist in both arms' `main.yml`
    (`generator.py:183-187`, `push.py:868-910`).
  - The job must have no `needs` and no matrix beyond `os`, and must
    carry the CPU-count and speed-probe steps.
  - A candidate touching `tasks/ci_experiment/`, `pyproject.toml` or
    `uv.lock` is refused (`admission.py:18-44`).
  - `main.yml` and the rest of `tasks/` may change.
  - **What this allows:** a candidate that slims release-guard inside
    `test-integration` ((b) alone, or (e)/(f) on the pull request) can be
    judged today with `--job test-integration`. (d) or (b)+(d) cannot.
- **Calibration:** `SPEED_GROUPING_TASK`
  (`speed_calibration.py:44`, also the toml's `grouping_task`) needs
  release-guard's `Finished in` in every repetition.
  - Placement (`speed_classes.py:142-253`) reads only the probe.
  - If the lane leaves `test-integration`, a new calibration must use the
    job it moves to, with no code change.
  - If the lane is removed or renamed, the constant, the README
    (`tasks/README.md:1415-1429`) and the ledger template's
    "release-guard figure" need to change.
  - macOS is still uncalibrated.
- **PP-1046:** `measure:estimate-release` estimates approval to
  publication, not merge to prerelease.
  - The merge-to-prerelease figure is
    `MainCriticalPath.wall_to_prerelease_seconds`
    (`tasks/shared/ci_timing/record.py:310-314`, `job_graph.py:255-285`),
    on each `main` run's `measure:ci-run` record.
  - It is surfaced by `baseline-inventory`.
  - No experiment run has a prerelease job, so (e)'s `main` effect can
    only be judged from real `main` runs.
  - The inventory's main critical path median is 7426 s of execution and
    12896 s of wall time to the published prerelease. macOS integration
    leads into `Create prerelease` in 4 of 5 runs, before #335.

### Lane and critical-path timings

| Source | ubuntu release-guard | ubuntu job | macOS 3-CPU release-guard | macOS job |
|---|---|---|---|---|
| Inventory PR (n=11), pre-#335 | 841.2 (742.4–1192.7) s | 922 s | 1398.5 (1083.9–1518.1) s | 1481 s |
| Inventory `main` (n=5) | 861.7 s | 945 s | 1503.4 s | 1619 s |
| E1 ubuntu, thin LTO (10 per arm) | 885.1 s baseline, 1095.7 s candidate | 959 / 1153 s | – | – |
| E1 macOS (1 + 2 reps), thin LTO | – | – | 1554.6, 1706.3, 1272.3 s | 1654, 1821, 1358 s |
| `speed-calibration-ubuntu-2`, thin LTO | 720–970 s fast, 1087–1127 s slow | – | – | – |
| Post-#335 PR (3 runs) | 273–362 s | 382–442 s | 443–644 s | 543–791 s |

- **Before #335,** the PR critical path ended at macOS integration in 6
  of 11 inventory runs, with a median path of 1269 s.
- **After #335,** it ends at macOS unit tests (1303–1342 s) in all three
  runs read.
- **E1's phase split** (thin LTO) is in PP-1043's Findings:
  - The 24 workspace crates recompile every run, taking 106–161 s on
    ubuntu and 245–254 s on macOS.
  - The binary phase is 78–96% of each build.
  - No third-party crate compiles.

  The first two figures should still hold after #335; the binary phase
  should have shrunk roughly sixfold (the LTO research measured 377 → 63 s
  for a full Linux release build with dependencies cached).

## What each candidate needs

### (b) a canary crate, plus per-package `cargo check --release`

- **Prerequisite:** a new library crate holding the seam's shared part,
  the marker byte string (or its `TEST_LOOPBACK_MARKER` suffix) and a
  `black_box` keep-alive function. The five binaries and the canary would
  depend on it.
  - The `compile_error!` must still sit in each crate, because `cfg`
    evaluates per crate. That leaves the condition copied five times
    unless a macro exported by the seam crate emits it in each user.
  - This refactor touches all five binaries' `main.rs`. It is where
    Requirement 3's "as a dependency, not a copy" bites.
- **Property 3:** "per-package `cargo check --release`" still covers all
  five seamed crates.
  - It costs 3.8–6.0 s on ubuntu and 5.8–11.4 s on macOS today, and
    reuses nothing from the builds.
  - Per PP-1039 any new task call goes through `run_cargo`, and its
    target dir falls under `cli/target`, the guard's inspected dirs.
- **Property 4:** nothing in (b) checks it, unless one release launcher
  build is kept, which is most of what (b) removes.
  - On the release path, `assert_staged_launchers_built_from` covers the
    commit.
  - The build stamp would need a new check, either in the prerelease
    (with `VERGEN_IDEMPOTENT` off) or as a dev-profile test that cannot
    see release-only stamping.
- **Fidelity inputs:**
  - The guard reference holds `CARGO_PROFILE_RELEASE_DEBUG_ASSERTIONS=true`.
  - The marker mechanism is read from the seam crate.
  - The prerelease reference is read from `cli/Cargo.toml`
    `[profile.release]`, any `[profile.release.package.<seamed>]`, and
    `CARGO_PROFILE_RELEASE_*` on the prerelease path, of which there are
    none today and the rules forbid them in `tasks/`.
  - The most faithful source is cargo's own resolution: parse the rustc
    flags `cargo build --release -v` prints (`-C opt-level`, `-C lto`,
    `-C strip`, `-C codegen-units`, `-C debug-assertions`) for the canary
    and one seamed crate side by side.
- **Saving:** small now. Release-guard is 273–362 s ubuntu and 443–644 s
  macOS, and it no longer ends the ubuntu job.

### (d) release-guard in its own parallel job

- **Not a gate change alone.**
- **Wiring:**
  - Add the job to `RUST_CACHE_JOBS` and to the rust-cache rules.
  - Give it the CPU-count and probe steps.
  - Add it to `ci-passed`'s needs (forced by a test) and to `prerelease`'s
    needs, so a failure stops the publish.
  - Give it a cache key `…-<new job>-…` with no `main` entry until a push
    to `main` saves one.
- **Blocked by the harness:** the harness cannot judge a job only the
  candidate has, so it needs the harness item or PP-1064 first.
- **Job count:** one more ubuntu and one more macOS job per run, against
  the free plan's 5 concurrent macOS jobs. Each PR already asks for 3.
- **Saving:** after #335 the contention it removes is at most the
  51–82 s by which the lane ends macOS integration. It does not touch the
  critical path, which is macOS unit.

### (e) the full release-guard on `main` plus nightly, with a cheaper or no PR check

- **`main`:** it stays on the release path only if its `main` job is in
  `prerelease`'s needs, which `test-integration` already is.
- **Nightly:** it would be a new scheduled workflow, or a schedule
  trigger on `main.yml`, which today has none and whose job guards assume
  push or pull request. The file is shared with PP-1024.
- **Coverage check:** it reads a scheduled workflow only on `schedule` or
  `workflow_dispatch`.
- **Gate change:** the ledger uses "Lanes removed from a pipeline:
  `test:integration:release-guard|<os> on every run in pull request`"
  for both OSes.
- **Merge-to-prerelease:** today about 0 s, since the lane is already in
  `test-integration` on `main`.
- **Calibration:** a calibration on PR-shaped experiments loses its
  grouping figure. A new calibration then needs a different grouping
  task, or experiments shaped like `main`.

### (f) removal

- **Property 1:** keeps a check only if one survives. No other check
  proves the scan sees a marker in a real release binary. The unit test
  uses synthetic bytes.
- **Property 2:** the prerelease scan is itself a clean-build check.
- **Property 3:** needs `cargo check --release` per seamed crate
  somewhere on the release path.
- **Property 4:** keeps the commit half via
  `assert_staged_launchers_built_from` and loses the build-stamp half.
- **Coverage:** it removes 32 references and two lanes.
- **Calibration:** the grouping constant must change.

### Violating fixtures (testability)

A new or changed check needs a fixture that violates its property:

1. **Scan sees the marker:** a `test-loopback` release build with the
   marker gone. Ways to produce it:
   - a canary built with the `black_box` removed;
   - a profile that strips more;
   - a byte-patched copy of the built binary.

   A byte-patched copy is the cheapest and does not depend on the
   compiler.
2. **Clean build passes the scan:** a clean build carrying the marker,
   for example by writing the marker bytes into a copy of the clean
   build.
3. **The seam cannot ship:** a release check with `test-loopback` and
   debug assertions off in which `compile_error!` does not fire. It needs
   a fixture crate, or a temporary copy of each seamed crate, with the
   guard removed. Per crate means five fixtures, or one parametrised
   fixture generator.
4. **Release stamping:** a release launcher missing only the commit, and
   one missing only the build stamp. These are easiest as `version`
   output fakes or byte-patched binaries. For
   `assert_staged_launchers_built_from`, they are a staged file without
   the commit string.

### Fidelity check fixtures (Requirement 3)

Each fixture differs from the references in one attribute. The fixture
inputs are:

- each of the canary's opt-level, lto, strip and codegen-units, set
  through a canary-only `[profile.release.package.canary]` override;
- debug-assertions off;
- a renamed marker;
- a renamed feature;
- a changed `compile_error!` cfg;
- a copied rather than depended-on seam;
- a `CARGO_PROFILE_RELEASE_*` set for the prerelease but not the canary;
- a seamed-crate-only package override;
- the two pass cases: a shared workspace profile change, and an override
  change applied to both.

Because the repo forbids `CARGO_PROFILE_*` in `tasks/` and `mise.toml`,
the override fixture must inject the variable through the fidelity
check's own reading of the prerelease environment.

## Code References

- `cli/Cargo.toml:300-305` – release profile (`strip = true`; LTO left at
  its default since #335)
- `cli/launcher/src/main.rs:68-72,642-643` – the launcher's seam (the
  other four are in the table above)
- `cli/launcher/build/version_stamp.rs:35-53` – release-only commit and
  build stamping
- `tests/integration/release_guard/test_release_guard.py:32-177` – the
  lane's builds, check and 16 tests
- `tasks/test/integration.py:147-150` – invoke task
- `mise.toml:405-408, 626-643` – the leaf and the `test:integration`
  roll-up
- `tasks/build.py:351-367` – `_assert_no_test_loopback`
- `tasks/build.py:436-459` – `cli_cross_compile` and its scan site
- `tasks/build.py:599-623` – `assert_staged_launchers_built_from`
- `tasks/release.py:228-230, 263-265` – the prerelease and release
  prepare flows
- `tasks/shared/dev_builds.py:19-65` – the seamed binary model
- `.github/workflows/main.yml:113-216` – `test-integration` (its cache at
  :176-180)
- `.github/workflows/main.yml:930-957` – `ci-passed`
- `.github/workflows/main.yml:1098-1135` – `prerelease`'s needs and
  concurrency
- `.github/workflows/main.yml:1303-1310` – `release`'s needs
- `tasks/shared/cache_pins.py:121-209` – cache key input and
  `RUST_CACHE_JOBS`
- `tasks/shared/cargo.py:85-148` – `run_cargo`
- `tasks/shared/cargo_cache_guard.py:49-50` – the guard's release-path
  jobs and cached dirs
- `tests/unit/tasks/rust_cache_rules.py:58-117, 411-423` – cached-job and
  `CARGO_PROFILE_*` rules
- `tests/unit/tasks/test_workflows.py:509, 839-852` – the gate and
  aggregator tests
- `tasks/shared/ci_timing/speed_calibration.py:44` – `SPEED_GROUPING_TASK`
- `tasks/shared/ci_timing/runner_speed_calibration.toml:10` – the
  committed calibration's grouping task
- `tasks/shared/ci_timing/comparison.py:67-71, 721-808` – the decision rule
- `tasks/ci_experiment/generator.py:156-209` – harness job selection
- `tasks/ci_experiment/admission.py:18-44` – which candidate changes the
  harness refuses
- `tasks/shared/baseline_coverage/gate_changes.py:35-553` – the ledger
  Gate change parser
- `tasks/shared/baseline_coverage/runs.py:82-92` – which runs coverage reads
- `tasks/shared/ci_timing/record.py:310-314` – `wall_to_prerelease_seconds`

## Architecture Insights

- Release-guard is a meta-guard over `_assert_no_test_loopback`, which the
  prerelease applies to 12 binaries × 4 triples. The guard and the real
  scan share the function, so property 1 is a test of the scanner under
  the real release profile, not of the shipped artefacts.
- The seam is a convention repeated five times, not a module. Any design
  that proves the seam once, on a canary, has to turn that convention
  into shared code first.
- The workflow's shape makes `needs` the release-safety mechanism:
  `prerelease` and `release` use implicit `success()`, while only
  `ci-passed` uses `always()`. Keeping a property on `main` means keeping
  its job in `prerelease`'s needs.
- The measurement stack is built around one job per experiment and one
  calibration grouping task. Release-guard is that grouping task, so the
  lane is both a subject of PP-1022 and an instrument of PP-1063.

## Historical Context

- `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md` – the
  cost of release-guard against its value.
  - Over 3 months it was never the only failure (1,233 main runs, 478
    failed). mise fail-fast means it never reached its summary in a
    failed job.
  - It proved its worth once, at #170.
  - Since #277 it is the only PR check of stamping.
- `meta/plans/2026-10-19-PP-747-bound-cache-root-growth.md:2748-2791` – why
  the lane has its own target dir and runs on both OSes (linker families).
- `meta/research/codebase/2026-12-24-release-build-lto-benchmarks.md` and
  PR #335 – thin LTO removed; local builds with dependencies cached went
  377 → 63 s on Linux and 612 → 95 s on macOS.
- `meta/research/codebase/2026-12-24-PP-1046-release-time-estimate.md` –
  prerelease step figures. `prerelease:prepare` median 72.0 min.
- PP-1043's Findings (`f8e4a959`) and the ledger's
  `e1-release-guard-ubuntu` and `e1-release-guard-macos` iterations. Both
  are measured on thin LTO and not yet on `main`.
- `meta/measurements/PP-1014-experiment-ledger.md` – `speed-calibration-ubuntu-2`
  holds on the single-core part. Its base, `9435838d`, predates #335.

## Related Research

- `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
- `meta/research/codebase/2026-12-24-release-build-lto-benchmarks.md`
- `meta/research/codebase/2026-12-24-PP-1046-release-time-estimate.md`

## Open Questions

- Whether PP-1022 should still wait on E1's macOS result. Its re-run
  measures thin LTO (`e1-release-guard-macos-2` branches still set
  `lto = "thin"`), so it cannot answer "Shape" or "Contention" for today's
  profile. Re-measuring release-guard's phases after #335 would need a
  fresh E1-style diagnostic on the post-#335 base.
- Whether release-guard is still worth tuning for time. The post-#335
  figures here come from three PR runs only. A proper baseline would read
  8 or more qualifying runs per OS with `measure:ci-run` and classify them
  within speed class. Taking macOS unit tests off the critical path
  (PP-1041 and siblings) would decide whether integration, and so
  release-guard's last 51–82 s on macOS, matters again.
- Whether the item's goal should become runner time or macOS job
  capacity rather than critical path. The figures above suggest so, but
  that is the user's call under PP-1014.
- Whether the ubuntu calibration's single-core classes still match runner
  speed groups when release-guard is about 300 s rather than 900 s. A
  10% grouping gap on a shorter figure is noisier. This is untested.
- Whether property 4's build-stamp half matters enough to keep a release
  launcher build if (b) or (f) is chosen. The commit half is already
  checked in the prerelease.
