---
type: "pr-description"
id: "358"
title: "[PP-1022] Prove the release guard on a test-loopback canary"
date: "2026-12-28T10:50:00+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1022"
parent: "work-item:PP-1022"
relates_to: ["work-item:PP-1014", "work-item:PP-1079", "work-item:PP-1043", "work-item:PP-1063", "plan:2026-12-26-PP-1022-redesign-release-guard"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/358"
pr_number: 358
tags: ["build-system", "ci", "release-guard", "test-loopback", "gate-change"]
revision: "070ac400b347772662f91acf16a33be08556730a"
repository: "accelerator"
last_updated: "2026-12-28T12:00:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1022] Prove the release guard on a test-loopback canary

## Summary

`test:integration:release-guard` built the five loopback-seamed binaries
twice in release on every pull request, on both OSes. E1's re-run after
#335 showed about 95% of the lane went to those two builds recompiling the
workspace crates the binaries depend on, not to LTO or linking (the
binaries' own phase was 4–8% of the lane). This PR proves the same four
release-safety properties on a never-shipped **test-loopback canary**, a
two-crate binary that uses the shared seam (PP-1079, PR #347) as a
dependency, so the lane no longer recompiles the workspace. It adds no
job, task or cache key, and the required checks are unchanged.

Measured under PP-1063's decision rule:

| OS | Slug | `test-integration` median | Saving | release-guard lane median |
|---|---|---|---|---|
| ubuntu (fast class, the one judged) | `release-guard-canary-ubuntu` | 324.0 → 245.0 s | **79 s** (predicted 61.6–95.6 s) | 240.9 → 30.5 s |
| macOS (one class, 3 CPUs) | `release-guard-canary-macos-3` | 727 → 534 s | **193 s** (predicted 10.6 s to about 258–262 s) | 633.1 → 83.7 s |

Both are accepted: every judged class's candidate median is below the
baseline minimum, and neither falsifier fires. The design, decisions and
evidence are in the
[experiment ledger](https://github.com/atomicinnovation/accelerator/blob/pp-1022-test-loopback-canary/meta/measurements/PP-1014-experiment-ledger.md)
(iteration `release-guard-canary-ubuntu`, which holds the design note, and
`release-guard-canary-macos-3`) and the
[plan](https://github.com/atomicinnovation/accelerator/blob/pp-1022-test-loopback-canary/meta/plans/2026-12-26-PP-1022-redesign-release-guard.md) with its
Decision Log (D1–D31).

## What changes

- **The canary lane.** `cli/test-loopback-canary` is a workspace member,
  role `test-support`, never shipped. `test:integration:release-guard`
  now builds it in release with `test-loopback` and debug assertions on
  (the scan must see the marker, property 1) and without the feature (the
  scan must pass, property 2). The five-crate release `cargo check
  --keep-going` (property 3), `guarded_release_check` and its five cases
  are unchanged byte for byte. The lane keeps its name, so PP-1063's
  calibration still finds its figure; only its `mise.toml` description is
  reworded. 16 tests become 13; the ledger's Gate change entry maps each
  replaced reference.
- **The seam.** The canary carries the marker through the shared
  `test-loopback-seam` macros the five seamed binaries use. The seam's
  reverse-dependency check exempts `test-loopback-canary` by that exact
  name only.
- **The fidelity check** (`tasks/shared/release_fidelity.py`, run in the
  same lane). It fails when the canary's effective opt-level, LTO, strip
  or codegen units differ from the seamed binaries' as the release jobs
  build them (read from `Cargo.toml`'s release profile, per-package
  overrides and the workflow's `CARGO_PROFILE_RELEASE_*` at workflow, job
  and step level), when its debug-assertion setting or marker mechanism
  differs from the guard reference, when a seamed package would ship
  with debug assertions on (the one setting that disarms the seam's
  `compile_error!`), and when the rustc flags cargo passed disagree. A
  cargo-backed precedence test checks the model against cargo itself.
  The workflow reader fails closed: it refuses a step script naming a
  profile or rustflags variable (inline, `export` or `$GITHUB_ENV`), an
  action outside six known to set none, an `env:` given by an
  expression, a `prerelease` or `release` job whose prepare step it cannot
  find, and a package override keyed by a package ID spec.
- **The four-launcher build-stamp check** (property 4's build-stamp
  half). `assert_host_launcher_carries_build_stamp` reads the host
  launcher's `version` report and `assert_staged_launchers_carry_build_stamp`
  greps all four staged launchers for a build timestamp between HEAD's
  commit time and the check, each bound widened by five minutes for
  clock skew. Both run from `_verify_launcher_build_stamps`, which
  `prerelease:prepare` and `release:prepare` both call after
  `assert_staged_launchers_built_from`, so either half can be removed
  without the other. The launcher's `version` report runs with only
  `PATH`, `HOME` and its own cache dir in its environment, so no OIDC
  request or other secret variable of the job reaches it.
  `greppable` keeps the launcher's build timestamp in the binary on every
  target (without it, `darwin-x64` dropped it). The commit half stays
  with `assert_staged_launchers_built_from`, unchanged.
- **The cross-compiled canary scan.** In `cli_cross_compile`, after each
  triple's shipped build, the canary is cross-compiled with
  `test-loopback` by the same `cargo zigbuild`, into its own target dir,
  and `_assert_no_test_loopback`, the shipped artefacts' own guard, must
  refuse it. This proves the scan is
  not blind on the zigbuild link path, on all four release triples,
  before anything is signed or published. `_assert_no_test_loopback`
  still scans exactly the same shipped artefacts.
- **The widened cache-rules guard.** The rust-cache rule now also
  refuses a task passing cargo a `--config` that sets a fingerprinted
  setting (profile keys, `build.rustflags`, `build.rustdocflags`,
  `target.<triple>.rustflags`, `build.incremental`, `build.target`), in
  every argument form `tasks/` writes. It admits exactly one override,
  the cross-compiled canary's debug assertions. The `--config` cases run
  against a minimal repository rather than a copy of the whole one.
- **Compile cache not included.** No new rust-cache entry, cache key or
  `RUST_CACHE_JOBS` change, and no compile cache: the canary builds in
  the lane's existing target dir, and the cross-compiled canary in its
  own `cli/target/canary-cross`, which no cache saves.
- Documentation: `RELEASING.md` step 5 and a new "If a prepare-time
  check refuses" section, which names the one call to remove for each
  refusal message, for the main-push prerelease and the post-stable cut
  alike, and keeps the version and commit check; and `tasks/README.md`'s
  "The test-loopback release guard".

No new `mise run` task is added, and none moves; `default` still runs
the lane.

## The release path changes

This PR changes `cli_cross_compile`, `prerelease:prepare` and
`release:prepare`. The predicted cost is **about 8–40 s** per prerelease
(and release): 0–15 s for the seam and canary inside the four shipped
cross-compiles and the host launcher's `version`, 8–20 s for the four
canary cross-compiles and scans, and under 2 s for grepping four staged
launchers. That is under 1% of `prerelease:prepare`'s 72-minute median,
so the falsifier is the separately timed work: **more than 22 s** in any of
the first three post-merge prereleases, read from the canary builds'
`Finished` lines and the new checks' success-line timestamps.

**Manual Apple silicon cross-compiles with the release jobs' pinned
toolchain, run locally on 2026-12-28.** They ran through `uv run --frozen
invoke build.cli-cross-compile`, so cargo-zigbuild 0.22.3 and `ziglang`
0.16.0 from `uv.lock` were used, as in the release jobs (`rustc 1.90.0`,
host `aarch64-apple-darwin`, macOS 26.3, Xcode 26.6).
`VERGEN_IDEMPOTENT`, `SOURCE_DATE_EPOCH` and every rustflags variable
were unset, and no cargo config file was in reach. The four triples'
target dirs were removed first. **Every result matches the earlier zig
0.13.0 runs, so the toolchain difference changed no outcome:**

- **Host launcher check (5.1):** passed, `build stamp:
  accelerator-darwin-arm64 reports 2026-12-28T11:24:18.730950000Z`.
- **Four-launcher check (5.1b), without `greppable` on the build
  timestamp:** passed on `darwin-arm64`, `linux-arm64` and `linux-x64`,
  and **failed on `darwin-x64`** (`found: none`). **With `greppable`:**
  the host check and all four launchers passed, `darwin-x64` embedding
  `2026-12-28T11:25:31.339986Z`.
- **Cross-compiled canary scan (5.6):** `_assert_no_test_loopback` saw
  the canary's marker on `aarch64-apple-darwin`, `x86_64-apple-darwin`,
  `aarch64-unknown-linux-musl` and `x86_64-unknown-linux-musl`. Each
  canary rustc invocation carried `-C debug-assertions=on`, and cargo
  reported 0.21–0.25 s per canary build. No `.intentionally-empty-file.o`
  was left in the checkout.

The earlier runs of 2026-12-26/27 used mise's zig 0.13.0 and
cargo-zigbuild 0.23.0, outside the uv environment. They gave the same
outcomes, and these timings: the four canary builds and scans took 1.63,
1.60, 1.73 and 0.89 s (5.8 s in all, under the 8–20 s predicted).
`--timings` gave the canary and seam 10.75, 7.07, 1.64 and 1.69 s of
unit time inside the shipped cross-compiles (21.2 s, **above** the 0–15 s
predicted). On the musl triples most of that is contention with eight
relinking units, which the report cannot separate from wall time the
shipped build gains.

## Experiment evidence

- **ubuntu**, `release-guard-canary-ubuntu`, base `35e6e833`, candidate
  `8f439ddf`. Baseline runs 52076122717, 52095500111, 52096493048 and
  52097539613; candidate runs 52076122043 and 52095500948. Fast class
  judged with 5 + 5 repetitions: every candidate run (236–257 s) is below
  the baseline minimum (299 s), with no regression and no failing task.
- **macOS**, `release-guard-canary-macos-3`, base `93db87e0`, candidate
  `9d239782`. Baseline runs 52243407767, 52247534781, 52249645980,
  52255725934 and 52258427642; candidate runs 52246066553, 52247534436,
  52249646580, 52253172397 and 52261199274. The candidate median of 534 s
  is below the baseline's 673 s minimum, with no failing task.
- In both, `measure:compare-ci` prints "rejected" through its test-count
  guard (16 → 13), which the Gate change entry accounts for. Third-party
  crates restored warm in every repetition: the candidate's restore was a
  prefix match, since the canary changes `Cargo.lock`, and no third-party
  crate compiled.
- The measured candidates differ from this PR's revision only in
  `tasks/ci_experiment/`, restored to the base's because the harness
  refuses a differing harness. That is four `utc_now` import lines in
  modules `test-integration` never runs (D27).

## The macOS runner-noise decision

On macOS `measure:compare-ci` also named three task regressions in lanes
this change does not touch: `design-automation` 74.5 → 105.7 s, `hooks`
24.5 → 45.8 s and `eval-fixtures` 34.4 → 39.5 s. **On 2026-12-28 the user
accepted them as runner-speed noise (option A, D31).** They concentrate in
candidate reps 2 and 4, which ran on the slowest runners of either arm by
the speed probe (all-core 1.12 s and 0.92 s against 0.76–0.86 s for the
baseline). macOS has no calibrated speed classes to separate them, and
none of those lanes runs code the change touches.

## Decisions

The user's dated decisions (design (b) on both OSes and the rejected
options (d), (b) plus (d), (e), (f) and no change; property 4's split;
the final design note's approval; the macOS slugs and flake fixes; the
macOS runner-noise acceptance) and the implementation's choices are in
the ledger's design note and the plan's Decision Log.

## Accepted residuals

- The ubuntu slow class is untested: the harness met its target in the
  fast class, a top-up cannot choose a class, and the falsifier counts
  judged classes only.
- `measure:check-coverage` counts only `main.yml` pull-request and push
  runs, so it could not judge the experiment arms. Every candidate
  repetition's lane was checked by hand against the Gate change entry. The
  tool's check over named post-change runs is follow-through.
- The ubuntu and macOS figures come from different `main` bases
  (`35e6e833` and `93db87e0`, D29); each OS is judged within its own slug.
- The canary and seam's unit time inside the shipped cross-compiles
  (21.2 s locally) exceeds its 0–15 s share of the prediction. The
  falsifier on the separately timed work (22 s) and the coarse
  merge-to-prerelease comparison still judge the release path.
- Until PP-1075 and PP-1076 land, the speed classes cannot reliably
  judge differences under about 10%.
- Two properties are first exercised on the release path, not on a
  pull request: real release builds of the shipped graph passing the
  scan, and the release-profile launcher's build stamp (its `version`
  report and the four staged launchers, `greppable` on `darwin-x64`
  among them). Both fail closed, so a regression refuses the main-push
  prerelease, and through `needs` every stable release, until a fix
  merges. `RELEASING.md` names the one call to remove if a refusal
  recurs. A source test pins `greppable`, but only a release-path build
  shows that it works.
- The fidelity check reads cargo config files where the lane runs:
  above `cli/` and under that runner's `CARGO_HOME`. It assumes the
  release runner adds none. The release-path canary builds under the
  real environment, so a config the lane cannot see costs defence in
  depth, not the scan proof.
- The manual cross-compiles ran on Apple silicon macOS. The release jobs
  run on a GitHub-hosted macOS runner, whose SDK and CPU may differ.

## Release safety

The required checks are still just `CI passed`, read from the `Default`
ruleset on 2026-12-28. `prerelease` needs `test-integration` directly and
`release` needs it through `approve-release` and `prerelease`, with no
`always()` on that chain.

## Follow-through after merge

The work item stays **in progress** until these are recorded in the
ledger iterations:

- A named post-change run per OS passing the lane, the fidelity check
  among it.
- `measure:check-coverage` over named post-change pull-request and `main`
  runs, reporting nothing unaccounted for.
- The last prerelease before merge and the first after, by run ID,
  scanning the same assets.
- The first post-merge prerelease log showing the success lines of the
  host launcher check, the four-launcher build-stamp check and the
  cross-compiled canary scan on all four triples.
- In each of the first three post-merge prereleases, the duration of the
  separately timed work, judged against **22 s**.
- The pull-request comparison over the next 8 qualifying runs against the
  8 before, per class and OS.
- The merge-to-prerelease comparison over 8 `main` runs each side, as a
  coarse check.

## Testing

- `mise run` (the bare default task) exits 0 at the tip.
- `test:integration:release-guard` passes (13 tests). New unit tests
  cover the build stamp, the fidelity model, the cross-compiled canary
  proof and the widened cache rule. Each was red first, including those
  added in response to the first review.

## Approval

The user approved this design for merge, as this PR shows it, on
2026-12-28 (UTC). The approval is recorded, at the user's request, as a
dated line in the ledger's design note: the 2026-12-28 item after the
"Final approval" item in `release-guard-canary-ubuntu`'s notes in
`meta/measurements/PP-1014-experiment-ledger.md`. There is no approving
review: the design-note line is the approval record.
