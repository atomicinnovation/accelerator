---
type: "pr-description"
id: "306"
title: "[PP-1039] Key the cargo cache on what makes a build stale"
date: "2026-12-18T00:49:21+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1039"
parent: "work-item:PP-1039"
relates_to: ["work-item:PP-1014", "codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/306"
pr_number: 306
tags: ["build-system", "ci", "performance", "caching", "rust", "rust-cache"]
revision: "1a1a1c610a4c1ffbc177281016f593d681504f4e"
repository: "accelerator"
last_updated: "2026-12-19T01:41:01+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1039] Key the cargo cache on what makes a build stale

> **Stacked on #303** (base `PP-1014-fast-trustworthy-ci-feedback`).
> Merge #303 first; this PR then retargets to `main`.
>
> **PR 1 of 2 for PP-1039.** This PR is the urgent fix: the cache key. The
> guard that catches an exact cache hit that still recompiles third-party
> crates follows in PR 2.

## Summary

Every pull request based on `main` restores a rust-cache entry that matches
its key and then recompiles hundreds of third-party crates. The key ignores
the inputs that make a cached build stale: the `[profile.*]`, `[patch]` and
`[workspace.dependencies]` sections of `cli/Cargo.toml`, the tool pins, and
the nightly toolchain, which `check-architecture` installed only after the
cache step. This PR keys every rust-cache step on those inputs. It adds a
workflow test that fails, and names the broken rule, if a later change
lets the key drift. It also removes the local `include-flate-compress`
patch, which upstream 0.3.5 has made unnecessary.

## Changes

- **Per-job cache key input** (`tasks/shared/cache_pins.py`, new). Running
  `python -m tasks.shared.cache_pins <job>` prints
  `key=<manifest hash>-<job's pins>`. The manifest hash covers only the
  `[profile.*]`, `[patch]` and `[workspace.dependencies]` tables of
  `cli/Cargo.toml`, so the prerelease version bump of
  `[workspace.package].version` leaves it unchanged. The pin fragment holds
  only the tool pins (`mise.toml`, `uv.lock`) that the job's tasks reach.
  Bumping a pin therefore invalidates only the caches that use it. An
  unknown job, a missing pin or a pin that is unsafe in a key exits 1 and
  names the problem on stderr.
- **The workflow** (`.github/workflows/main.yml`). In all ten cached jobs a
  `cache-pins` step runs after mise-action, and rust-cache takes
  `key: ${{ steps.cache-pins.outputs.key }}` and `id: rust-cache`.
  - `check-architecture` installs nightly before rust-cache, and also
    caches `cli -> .pup`, cargo-pup's build directory. Its comment no longer
    says the tools are rebuilt on every run.
  - `test-unit` now reports the runner's CPU counts (`host:cpu-counts`), so
    its macOS legs can be assigned to a stratum.
  - Comments that spoke of "both workspaces" are corrected.
- **Rust-cache rules and their workflow test**
  (`tests/unit/tasks/rust_cache_rules.py`,
  `tests/unit/tasks/test_rust_cache_workflow.py`). The rules cover cases
  (a) to (e) of requirement 7:
  - **(a)** the key comes from `cache-pins`, which runs before rust-cache
    with `"$GITHUB_JOB"`.
  - **(b)** no hashed variable is set after rust-cache.
  - **(c)** stable and nightly are installed before it.
  - **(d)** no task, and no `mise.toml` `[env]` or task `env` table, sets a
    fingerprint variable. The one named exception is `test:unit:cli`'s
    `RUSTFLAGS` from `cargo llvm-cov show-env`, which holds only while
    cargo-llvm-cov is in that job's pins.
  - **(e)** rust-cache stays on the verified commit.

  The real repository must yield no findings. Each named fixture must yield
  exactly the rule it breaks.
- **Test support** (`workflow_model.py`, `task_source_scan.py`,
  `mise_task_graph.py`, each with unit tests). These model the workflow's
  jobs, steps and `env` writes, scan task sources for environment
  assignments, and resolve which mise tasks a job reaches. A fixture of
  `cargo llvm-cov show-env` 0.8.7 output, with its version sidecar, is
  checked against the `mise.toml` pin.
- **`include-flate-compress` patch removed** (`cli/Cargo.toml`,
  `cli/patches/`, `cli/Cargo.lock`). The lockfile now takes
  `include-flate-compress` and `include-flate` 0.3.5 from the registry;
  `syn` moves from 3.0.3 to 3.0.10 for `include-flate-codegen`; zstd stays
  at 0.14.3, its only version. Third-party notices are regenerated.
- **Records** (`meta/`): the work item, its review, the research, the plan
  and its review, plus the baseline measurement record below.

## Context

- Work item: `meta/work/PP-1039-make-the-cargo-cache-self-correcting.md`
  (child of the PP-1014 epic).
- Plan: `meta/plans/2026-12-17-PP-1039-make-the-cargo-cache-self-correcting.md`.
  This PR covers Phases 1–4. Each code phase records where it departs from
  the plan.
- Research:
  `meta/research/codebase/2026-12-17-PP-1039-make-the-cargo-cache-self-correcting.md`,
  built on PP-1014's CI-speed research, which proved the profile-blind key
  was the cause.

## Testing

- [x] Pin-fragment, rust-cache rule, workflow, task-graph, source-scan and
      workflow-model tests pass:
      `mise run test:unit:tasks --filter "rust_cache or workflows or cache_pins or cargo_profiles or task_graph or source_scan or workflow_model"`
      (173 passed).
- [x] Before the workflow change, the new workflow test reported exactly
      cases (a) and (c) against the real repository: two
      `KEY_INPUT_NOT_FROM_CACHE_PINS` findings in each of the ten jobs, and
      one `TOOLCHAIN_INSTALLED_LATE` for nightly in `check-architecture`.
- [x] `python -m tasks.shared.cache_pins check-architecture` prints
      `key=9c762c5e…d843e-cargo-pup-0.1.8-cargo-public-api-0.52.0`. The hash
      does not change after `mise run version:bump`.
- [x] `deny:check` and `notices:check` pass, with no new advisory ignore.
      `rg include-flate-compress cli/Cargo.lock` shows a registry source.
- [x] The full suite (`mise run`) passed at the end of each code phase.
- [x] This PR's first CI run: every job's rust-cache key starts
      `v0-rust-<manifest hash>`, nightly appears in `check-architecture`, and
      every `test-unit` leg logs `host:cpu-counts` (plan Phase 4 step 5).
- [x] Re-runs reach at least 5 exact-hit runs per stratum for
      `build:cli:dev` and `test:unit:cli`. No build in any of the 74
      exact-hit jobs compiles a third-party crate. The epic's decision rule
      gives three accepted cells, one missed saving and no regression
      (plan Phase 4 steps 6–8; see Measurement evidence).

## Notes for Reviewers

- **The stale `main` entries have been purged.** This was a separate
  manual step (plan Phase 4 step 4). It deleted the 36 `v0-rust` entries
  listed below, and none remains. The new keys never matched them, so this
  PR's own runs could not restore them.
- The rules read parsed YAML, not text, so line wrapping (the folded `>-`
  `cache-pins` command) never changes what they compare.
- Requirement 7 cases (f) to (j), the shared cargo helper, the guard and the
  `actions: write` permissions all belong to PR 2.

## Measurement evidence

Plan Phase 4 steps 4–8. The full verdict, with every figure, is the last
section of
[`meta/measurements/2026-12-18-PP-1039-baseline-arm.md`](https://github.com/atomicinnovation/accelerator/blob/PP-1039-make-the-cargo-cache-self-correcting/meta/measurements/2026-12-18-PP-1039-baseline-arm.md).
Times are in seconds.

| Acceptance criterion (this PR) | Evidence |
|---|---|
| New keys on the first run for every job | First run |
| Pre-purge list, baseline arm and per-stratum counts recorded before the purge | Baseline section below; Purge |
| Exact-hit re-runs compile zero third-party crates | Re-runs |
| `host:cpu-counts` in every `test-unit` leg; stable (and nightly) in the hashed toolchains | First run |
| Decision rule applied, and the saving and patch removal effect recorded | Verdict; Patch removal |
| First `main` save under the new hash, and the first `prerelease` exact hit | After merge (step 10) |

### Purge

All 36 `gh cache delete` calls for the listed `main` entries exited 0. At
2026-12-18T15:02:55Z, `main` still held none of the recorded IDs. The token
has been revoked.

### First run

Run [50196028545](https://github.com/atomicinnovation/accelerator/actions/runs/50196028545)
ran at `3123a67d`. Every job's key input matches `cache_pins` byte for byte,
and every primary key starts `v0-rust-9c762c5e…`. Every job logged
`No cache found.`. Every toolchain list includes `1.90.0`, and
`check-architecture` also lists `nightly-2026-01-22`. Both `test-unit` legs
logged `host:cpu-counts`: Linux has 4 CPUs and macOS has 3.

The ten new entries total 4.22 GiB. With `.pup` cached,
`check-architecture`'s entry grows from 242 MiB to 404 MiB. Its first save
took 6.0 s, against 4.1 s before. Its exact-hit restore took 6.6–8.7 s,
against 3.0–6.1 s before.

### Re-runs and zero-recompile check

Attempts 3–9 gave 74 exact-hit jobs across all 11 Rust jobs. Every macOS
`test-unit` and `test-integration` leg ran on 3 CPUs, and no entry was
evicted.

- **No third-party compiles.** None of the 74 jobs has a third-party
  `Compiling`, `Checking` or `Documenting` line. That includes `pup:check`,
  `public-api:check`, whose rustdoc target lies inside the cached
  `cli/target`, and `build:cli:fixture-size`. No build is left for the
  out-of-cache rule.
- **Excluded samples.**
  - Attempt 6, macOS `test:unit:cli`: nextest stopped at 1553 of 8848 tests
    on a test defect.
  - Attempt 4, macOS `test-integration` and `test-e2e`: no runner picked
    them up.

  Attempt 9's macOS `build:cli:dev` sample counts. The task finished before
  an unrelated `design-automation` failure later in the job.
- **Lane test counts.** Every lane's count in every re-run equals the
  baseline's most common count, and none falls below the baseline minimum.

### Decision-rule verdict

| Task | Stratum | n | Median | Baseline min / median / max (jobs) | Verdict |
|---|---|---|---|---|---|
| `build:cli:dev` | ubuntu | 7 | **100.9** | 220.7 / 322.4 / 416.5 (41) | accepted |
| `build:cli:dev` | macOS, 3 CPUs | 5 | **161.4** | 281.3 / 536.6 / 846.9 (33) | accepted |
| `test:unit:cli` | ubuntu | 7 | **336.1** | 384.3 / 474.3 / 614.8 (40) | accepted |
| `test:unit:cli` | macOS, all sizes | 6 | **658.0** | 321.7 / 921.1 / 1055.5 (36) | missed saving |

- **The saving.** Against the baseline median, `build:cli:dev` falls 69%
  on ubuntu and 70% on macOS, and `test:unit:cli` falls 29% on both. The
  judged tasks compile 0 third-party crates, where the baseline compiled
  260 and 268 (`build:cli:dev`) and 385 and 393 (`test:unit:cli`).
- **macOS `test:unit:cli`.** Its baseline takes every runner size. Two of
  those jobs probably ran on 5-CPU runners (runs 49718732040 and
  49528648419). Without them the minimum is 606.4, and the verdict is
  still a missed saving. On an exact hit the 47 workspace crates still
  rebuild under `llvm-cov`, which takes 283–444 s.
- **Regression check across the 11 Rust jobs.** The macOS `test-e2e` job
  is recorded but not judged, because it logs no CPU count.
  - No job median is above its baseline maximum, and no compile count
    rises.
  - Eight per-task medians rose more than 5%:
    - `build:cli:fixture-size`: +6.2% (ubuntu) and +33.8% (macOS);
    - `test:integration:design-automation`: +15.6% and +22.4%;
    - `test:integration:evals`: +14.2% and +12.0%;
    - `test:integration:eval-fixtures`: +5.7%;
    - `format:cli:check`: +8.4%.

  None of these tasks compiles a third-party crate. They start earlier now
  that `build:cli:dev` is warm, so they overlap the release build. The user
  ruled them explained contention, not regressions, because every job that
  contains them got faster. `test-integration` fell from 1040.5 to 905 on
  ubuntu and from 1889 to 1684.5 on macOS, and `check-cli` fell from 187.5
  to 93.

**Overall:** three cells are accepted and one is a missed saving, with its
shortfall recorded. There is no regression and no lane's test count falls,
so this PR may merge on its correctness criteria.

### Patch removal effect

In run 49756386066, every build restored its key with `full match: true`.
Even so, five builds compiled each of `include-flate-compress` (a path
crate), `include-flate-codegen`, `include-flate`, `rust-embed-utils` and
`rust-embed` once:

- `pup:check` (check-architecture);
- `lint:cli:check` (check-cli);
- `lint:server:check` (check-visualiser-server);
- `test:unit:visualiser` (both `test-unit` legs).

No other job compiled them. In this PR's 74 exact-hit jobs they compile 0
times.

### Follow-ups

- **Unpinned rustc in two keys.** `test-e2e` and `test-visual-regression`
  hash the runner image's preinstalled stable rustc (1.100.1), so an image
  update changes their keys.
- **Workspace rebuilds on macOS.** macOS `test-unit` exact hits still
  rebuild 47 workspace crates, which takes 283–444 s.
- **research-cli test defect.**
  `fetch_doi polite_pool_calls_start_no_more_than_ten_a_second` panics with
  `ParseIntError { kind: PosOverflow }` at
  `research-cli/tests/support/mod.rs:374`.
- **macOS runner capacity.** Jobs were cancelled with "not acquired by
  Runner" in attempts 2 and 4.
- **advisory-db fetch.** In attempt 9, `check-supply-chain` failed in
  `deny:check`: the advisory-db checkout directory was missing when
  `FETCH_HEAD` was read.
- **Playwright flake.** The macOS `design-automation` subtests failed in
  attempts 1 and 9.

## Baseline

This baseline was recorded before the purge, for the epic's decision rule.
The full record is committed as
[`meta/measurements/2026-12-18-PP-1039-baseline-arm.md`](https://github.com/atomicinnovation/accelerator/blob/PP-1039-make-the-cargo-cache-self-correcting/meta/measurements/2026-12-18-PP-1039-baseline-arm.md).
It holds the per-job records for every arm job, every Rust task and every
lane. The crate names behind each count are in
[`meta/measurements/2026-12-18-PP-1039-baseline-arm-crates.json`](https://github.com/atomicinnovation/accelerator/blob/PP-1039-make-the-cargo-cache-self-correcting/meta/measurements/2026-12-18-PP-1039-baseline-arm-crates.json).

### Pre-purge cache list

`gh cache list --ref refs/heads/main --key v0-rust --json id,key,createdAt,lastAccessedAt --limit 1000`, recorded 2026-12-17T16:04Z, re-checked unchanged 2026-12-18T00:14Z: 36 entries, 36 created before 12 December 2026.

| ID | Key | Created | Last accessed |
|---|---|---|---|
| 11633794463 | `v0-rust-check-visualiser-server-Linux-x64-b1c81373-3a12a205` | 2026-12-05T18:24:44Z | 2026-12-09T11:18:03Z |
| 11633806769 | `v0-rust-check-attribution-Linux-x64-b1c81373-3a12a205` | 2026-12-05T18:25:07Z | 2026-12-09T11:18:06Z |
| 11633860812 | `v0-rust-check-cli-Linux-x64-b1c81373-3a12a205` | 2026-12-05T18:26:55Z | 2026-12-09T11:18:06Z |
| 11633867638 | `v0-rust-check-architecture-Linux-x64-b1c81373-3a12a205` | 2026-12-05T18:27:08Z | 2026-12-09T11:18:05Z |
| 11633919348 | `v0-rust-test-visual-regression-Linux-x64-145e1758-3a12a205` | 2026-12-05T18:28:55Z | 2026-12-09T11:18:14Z |
| 11633941674 | `v0-rust-test-e2e-Linux-x64-145e1758-3a12a205` | 2026-12-05T18:29:38Z | 2026-12-09T11:18:15Z |
| 11634045359 | `v0-rust-test-unit-Linux-x64-b1c81373-3a12a205` | 2026-12-05T18:33:17Z | 2026-12-09T11:18:05Z |
| 11634106061 | `v0-rust-test-integration-Darwin-arm64-e4753c4d-1d5f6950` | 2026-12-05T18:35:56Z | 2026-12-09T11:18:50Z |
| 11634146857 | `v0-rust-test-e2e-Darwin-arm64-3eccf5f7-3a12a205` | 2026-12-05T18:36:47Z | 2026-12-09T11:28:49Z |
| 11634205590 | `v0-rust-test-unit-Darwin-arm64-e4753c4d-3a12a205` | 2026-12-05T18:39:03Z | 2026-12-09T11:28:39Z |
| 11634428157 | `v0-rust-test-integration-Linux-x64-b1c81373-1d5f6950` | 2026-12-05T18:46:45Z | 2026-12-09T11:18:03Z |
| 11637644063 | `v0-rust-prerelease-Darwin-arm64-3eccf5f7-3a12a205` | 2026-12-05T20:48:21Z | 2026-12-09T11:54:34Z |
| 11835017322 | `v0-rust-check-visualiser-server-Linux-x64-b1c81373-50fa45d2` | 2026-12-09T11:18:43Z | 2026-12-10T08:05:33Z |
| 11835023213 | `v0-rust-check-attribution-Linux-x64-b1c81373-50fa45d2` | 2026-12-09T11:18:51Z | 2026-12-10T08:04:57Z |
| 11835079585 | `v0-rust-check-cli-Linux-x64-b1c81373-50fa45d2` | 2026-12-09T11:20:01Z | 2026-12-10T08:04:17Z |
| 11835165437 | `v0-rust-check-architecture-Linux-x64-b1c81373-50fa45d2` | 2026-12-09T11:21:42Z | 2026-12-10T08:07:12Z |
| 11835239572 | `v0-rust-test-visual-regression-Linux-x64-145e1758-50fa45d2` | 2026-12-09T11:23:11Z | 2026-12-10T08:06:35Z |
| 11835245706 | `v0-rust-test-e2e-Linux-x64-145e1758-50fa45d2` | 2026-12-09T11:23:18Z | 2026-12-10T08:05:54Z |
| 11835463160 | `v0-rust-test-unit-Linux-x64-b1c81373-50fa45d2` | 2026-12-09T11:27:45Z | 2026-12-10T08:06:00Z |
| 11835884876 | `v0-rust-test-e2e-Darwin-arm64-3eccf5f7-50fa45d2` | 2026-12-09T11:36:28Z | 2026-12-10T08:06:52Z |
| 11835886233 | `v0-rust-test-integration-Linux-x64-b1c81373-f1bff228` | 2026-12-09T11:36:32Z | 2026-12-10T08:08:25Z |
| 11836339501 | `v0-rust-test-unit-Darwin-arm64-e4753c4d-50fa45d2` | 2026-12-09T11:46:05Z | 2026-12-10T08:14:49Z |
| 11836717039 | `v0-rust-test-integration-Darwin-arm64-e4753c4d-f1bff228` | 2026-12-09T11:53:51Z | 2026-12-10T08:09:47Z |
| 11839191401 | `v0-rust-prerelease-Darwin-arm64-3eccf5f7-50fa45d2` | 2026-12-09T12:43:48Z | 2026-12-10T08:32:14Z |
| 11891630028 | `v0-rust-check-cli-Linux-x64-b1c81373-0a1b5451` | 2026-12-10T08:05:51Z | 2026-12-17T09:30:18Z |
| 11891639332 | `v0-rust-check-visualiser-server-Linux-x64-b1c81373-0a1b5451` | 2026-12-10T08:06:03Z | 2026-12-17T09:30:16Z |
| 11891642723 | `v0-rust-check-attribution-Linux-x64-b1c81373-0a1b5451` | 2026-12-10T08:06:06Z | 2026-12-17T09:30:20Z |
| 11891722106 | `v0-rust-check-architecture-Linux-x64-b1c81373-0a1b5451` | 2026-12-10T08:08:02Z | 2026-12-17T09:30:17Z |
| 11891726086 | `v0-rust-test-e2e-Linux-x64-145e1758-0a1b5451` | 2026-12-10T08:08:07Z | 2026-12-17T09:30:16Z |
| 11891751675 | `v0-rust-test-visual-regression-Linux-x64-145e1758-0a1b5451` | 2026-12-10T08:08:43Z | 2026-12-17T09:30:24Z |
| 11891889571 | `v0-rust-test-e2e-Darwin-arm64-3eccf5f7-0a1b5451` | 2026-12-10T08:11:59Z | 2026-12-17T09:20:02Z |
| 11891958747 | `v0-rust-test-unit-Linux-x64-b1c81373-0a1b5451` | 2026-12-10T08:13:35Z | 2026-12-17T09:30:16Z |
| 11892035830 | `v0-rust-test-integration-Darwin-arm64-e4753c4d-b9c20090` | 2026-12-10T08:15:25Z | 2026-12-17T10:33:02Z |
| 11892274497 | `v0-rust-test-integration-Linux-x64-b1c81373-b9c20090` | 2026-12-10T08:20:41Z | 2026-12-17T09:30:14Z |
| 11892603271 | `v0-rust-test-unit-Darwin-arm64-e4753c4d-0a1b5451` | 2026-12-10T08:28:19Z | 2026-12-17T09:40:47Z |
| 11897251296 | `v0-rust-prerelease-Darwin-arm64-3eccf5f7-0a1b5451` | 2026-12-10T10:05:39Z | 2026-12-17T00:16:24Z |

<details><summary>Raw JSON</summary>

```json
[
 {
  "createdAt": "2026-12-10T08:15:25.622539Z",
  "id": 11892035830,
  "key": "v0-rust-test-integration-Darwin-arm64-e4753c4d-b9c20090",
  "lastAccessedAt": "2026-12-17T10:33:02.187524Z"
 },
 {
  "createdAt": "2026-12-10T08:28:19.194172Z",
  "id": 11892603271,
  "key": "v0-rust-test-unit-Darwin-arm64-e4753c4d-0a1b5451",
  "lastAccessedAt": "2026-12-17T09:40:47.214114Z"
 },
 {
  "createdAt": "2026-12-10T08:08:43.221422Z",
  "id": 11891751675,
  "key": "v0-rust-test-visual-regression-Linux-x64-145e1758-0a1b5451",
  "lastAccessedAt": "2026-12-17T09:30:24.18461Z"
 },
 {
  "createdAt": "2026-12-10T08:06:06.658379Z",
  "id": 11891642723,
  "key": "v0-rust-check-attribution-Linux-x64-b1c81373-0a1b5451",
  "lastAccessedAt": "2026-12-17T09:30:20.326227Z"
 },
 {
  "createdAt": "2026-12-10T08:05:51.060163Z",
  "id": 11891630028,
  "key": "v0-rust-check-cli-Linux-x64-b1c81373-0a1b5451",
  "lastAccessedAt": "2026-12-17T09:30:18.00548Z"
 },
 {
  "createdAt": "2026-12-10T08:08:02.31247Z",
  "id": 11891722106,
  "key": "v0-rust-check-architecture-Linux-x64-b1c81373-0a1b5451",
  "lastAccessedAt": "2026-12-17T09:30:17.477366Z"
 },
 {
  "createdAt": "2026-12-10T08:06:03.251109Z",
  "id": 11891639332,
  "key": "v0-rust-check-visualiser-server-Linux-x64-b1c81373-0a1b5451",
  "lastAccessedAt": "2026-12-17T09:30:16.968319Z"
 },
 {
  "createdAt": "2026-12-10T08:08:07.483428Z",
  "id": 11891726086,
  "key": "v0-rust-test-e2e-Linux-x64-145e1758-0a1b5451",
  "lastAccessedAt": "2026-12-17T09:30:16.624016Z"
 },
 {
  "createdAt": "2026-12-10T08:13:35.758171Z",
  "id": 11891958747,
  "key": "v0-rust-test-unit-Linux-x64-b1c81373-0a1b5451",
  "lastAccessedAt": "2026-12-17T09:30:16.149615Z"
 },
 {
  "createdAt": "2026-12-10T08:20:41.324173Z",
  "id": 11892274497,
  "key": "v0-rust-test-integration-Linux-x64-b1c81373-b9c20090",
  "lastAccessedAt": "2026-12-17T09:30:14.630978Z"
 },
 {
  "createdAt": "2026-12-10T08:11:59.260719Z",
  "id": 11891889571,
  "key": "v0-rust-test-e2e-Darwin-arm64-3eccf5f7-0a1b5451",
  "lastAccessedAt": "2026-12-17T09:20:02.811092Z"
 },
 {
  "createdAt": "2026-12-10T10:05:39.853627Z",
  "id": 11897251296,
  "key": "v0-rust-prerelease-Darwin-arm64-3eccf5f7-0a1b5451",
  "lastAccessedAt": "2026-12-17T00:16:24.149942Z"
 },
 {
  "createdAt": "2026-12-09T12:43:48.566201Z",
  "id": 11839191401,
  "key": "v0-rust-prerelease-Darwin-arm64-3eccf5f7-50fa45d2",
  "lastAccessedAt": "2026-12-10T08:32:14.237933Z"
 },
 {
  "createdAt": "2026-12-09T11:46:05.548778Z",
  "id": 11836339501,
  "key": "v0-rust-test-unit-Darwin-arm64-e4753c4d-50fa45d2",
  "lastAccessedAt": "2026-12-10T08:14:49.694647Z"
 },
 {
  "createdAt": "2026-12-09T11:53:51.223262Z",
  "id": 11836717039,
  "key": "v0-rust-test-integration-Darwin-arm64-e4753c4d-f1bff228",
  "lastAccessedAt": "2026-12-10T08:09:47.782739Z"
 },
 {
  "createdAt": "2026-12-09T11:36:32.457772Z",
  "id": 11835886233,
  "key": "v0-rust-test-integration-Linux-x64-b1c81373-f1bff228",
  "lastAccessedAt": "2026-12-10T08:08:25.161453Z"
 },
 {
  "createdAt": "2026-12-09T11:21:42.624121Z",
  "id": 11835165437,
  "key": "v0-rust-check-architecture-Linux-x64-b1c81373-50fa45d2",
  "lastAccessedAt": "2026-12-10T08:07:12.276966Z"
 },
 {
  "createdAt": "2026-12-09T11:36:28.679724Z",
  "id": 11835884876,
  "key": "v0-rust-test-e2e-Darwin-arm64-3eccf5f7-50fa45d2",
  "lastAccessedAt": "2026-12-10T08:06:52.497945Z"
 },
 {
  "createdAt": "2026-12-09T11:23:11.269869Z",
  "id": 11835239572,
  "key": "v0-rust-test-visual-regression-Linux-x64-145e1758-50fa45d2",
  "lastAccessedAt": "2026-12-10T08:06:35.608843Z"
 },
 {
  "createdAt": "2026-12-09T11:27:45.623711Z",
  "id": 11835463160,
  "key": "v0-rust-test-unit-Linux-x64-b1c81373-50fa45d2",
  "lastAccessedAt": "2026-12-10T08:06:00.718806Z"
 },
 {
  "createdAt": "2026-12-09T11:23:18.693821Z",
  "id": 11835245706,
  "key": "v0-rust-test-e2e-Linux-x64-145e1758-50fa45d2",
  "lastAccessedAt": "2026-12-10T08:05:54.912973Z"
 },
 {
  "createdAt": "2026-12-09T11:18:43.77198Z",
  "id": 11835017322,
  "key": "v0-rust-check-visualiser-server-Linux-x64-b1c81373-50fa45d2",
  "lastAccessedAt": "2026-12-10T08:05:33.643903Z"
 },
 {
  "createdAt": "2026-12-09T11:18:51.116074Z",
  "id": 11835023213,
  "key": "v0-rust-check-attribution-Linux-x64-b1c81373-50fa45d2",
  "lastAccessedAt": "2026-12-10T08:04:57.057239Z"
 },
 {
  "createdAt": "2026-12-09T11:20:01.311738Z",
  "id": 11835079585,
  "key": "v0-rust-check-cli-Linux-x64-b1c81373-50fa45d2",
  "lastAccessedAt": "2026-12-10T08:04:17.072072Z"
 },
 {
  "createdAt": "2026-12-05T20:48:21.623589Z",
  "id": 11637644063,
  "key": "v0-rust-prerelease-Darwin-arm64-3eccf5f7-3a12a205",
  "lastAccessedAt": "2026-12-09T11:54:34.928964Z"
 },
 {
  "createdAt": "2026-12-05T18:36:47.516299Z",
  "id": 11634146857,
  "key": "v0-rust-test-e2e-Darwin-arm64-3eccf5f7-3a12a205",
  "lastAccessedAt": "2026-12-09T11:28:49.112874Z"
 },
 {
  "createdAt": "2026-12-05T18:39:03.748563Z",
  "id": 11634205590,
  "key": "v0-rust-test-unit-Darwin-arm64-e4753c4d-3a12a205",
  "lastAccessedAt": "2026-12-09T11:28:39.662095Z"
 },
 {
  "createdAt": "2026-12-05T18:35:56.678029Z",
  "id": 11634106061,
  "key": "v0-rust-test-integration-Darwin-arm64-e4753c4d-1d5f6950",
  "lastAccessedAt": "2026-12-09T11:18:50.349243Z"
 },
 {
  "createdAt": "2026-12-05T18:29:38.913701Z",
  "id": 11633941674,
  "key": "v0-rust-test-e2e-Linux-x64-145e1758-3a12a205",
  "lastAccessedAt": "2026-12-09T11:18:15.474999Z"
 },
 {
  "createdAt": "2026-12-05T18:28:55.282678Z",
  "id": 11633919348,
  "key": "v0-rust-test-visual-regression-Linux-x64-145e1758-3a12a205",
  "lastAccessedAt": "2026-12-09T11:18:14.679956Z"
 },
 {
  "createdAt": "2026-12-05T18:26:55.812917Z",
  "id": 11633860812,
  "key": "v0-rust-check-cli-Linux-x64-b1c81373-3a12a205",
  "lastAccessedAt": "2026-12-09T11:18:06.300041Z"
 },
 {
  "createdAt": "2026-12-05T18:25:07.338375Z",
  "id": 11633806769,
  "key": "v0-rust-check-attribution-Linux-x64-b1c81373-3a12a205",
  "lastAccessedAt": "2026-12-09T11:18:06.195087Z"
 },
 {
  "createdAt": "2026-12-05T18:27:08.841384Z",
  "id": 11633867638,
  "key": "v0-rust-check-architecture-Linux-x64-b1c81373-3a12a205",
  "lastAccessedAt": "2026-12-09T11:18:05.774318Z"
 },
 {
  "createdAt": "2026-12-05T18:33:17.580109Z",
  "id": 11634045359,
  "key": "v0-rust-test-unit-Linux-x64-b1c81373-3a12a205",
  "lastAccessedAt": "2026-12-09T11:18:05.380339Z"
 },
 {
  "createdAt": "2026-12-05T18:46:45.293748Z",
  "id": 11634428157,
  "key": "v0-rust-test-integration-Linux-x64-b1c81373-1d5f6950",
  "lastAccessedAt": "2026-12-09T11:18:03.740748Z"
 },
 {
  "createdAt": "2026-12-05T18:24:44.553353Z",
  "id": 11633794463,
  "key": "v0-rust-check-visualiser-server-Linux-x64-b1c81373-3a12a205",
  "lastAccessedAt": "2026-12-09T11:18:03.651198Z"
 }
]
```

</details>

### Baseline arm

Every job of a pull-request run created from the merge of #292 (2026-12-12T11:53:12Z) whose rust-cache step restored a key the list above shows with `createdAt` before 12 December, across every attempt of each run (a job a re-run carried over unchanged is listed once). Reference runs from the PP-1014 research appendix come first. Times are seconds; durations are the job's `started_at` to `completed_at`; `Finished in` is mise's line for the task. Crates are unique third-party (registry or git) `Compiling` (C), `Checking` (K) and `Documenting` (D) lines per task; the patched path crate `include-flate-compress` is not counted. Restored keys drop the `v0-rust-` prefix; (true)/(false) is rust-cache's full match. Stratum: ubuntu, or macOS by the `host:cpu-counts` logical CPU count; jobs with no count are "macOS, unknown CPUs".

#### Counts

Jobs in the arm per stratum (all eight rust-cache jobs):

| Stratum | Jobs | Counted in a stratum |
|---|---|---|
| ubuntu | 400 | yes |
| macOS, 3 CPUs | 35 | yes |
| macOS, 5 CPUs | 12 | no |
| macOS, unknown CPUs | 89 | no, except `test:unit:cli` (counts in macOS) |

Judged tasks, every arm job whose log has the task's `Finished in` line. `test:unit:cli` on macOS takes every runner size (`test-unit` logged no CPU count):

| Task (job) | Stratum | Jobs | Min | Median | Max | Flag |
|---|---|---|---|---|---|---|
| `build:cli:dev` (Run integration tests) | ubuntu | 41 | 220.7 | 322.4 | 416.5 |  |
| `build:cli:dev` (Run integration tests) | macOS, 3 CPUs | 33 | 281.3 | 536.6 | 846.9 |  |
| `build:cli:dev` (Run integration tests) | macOS, 5 CPUs | 10 | 141.6 | 167.9 | 182.9 | not counted |
| `test:unit:cli` (Run unit tests) | ubuntu | 40 | 384.3 | 474.3 | 614.8 |  |
| `test:unit:cli` (Run unit tests) | macOS, 3 CPUs | 36 | 321.7 | 921.1 | 1055.5 |  |

In every arm job above, the judged task compiled third-party crates: each restored entry was stale for that build.

38 arm jobs restored their key as a partial match (`full match: false`).

For comparison, a window from the start of 12 December would add 47 jobs from runs created before #292 merged, most of whose restored entries still matched their builds. The minimum `Finished in` per judged task and stratum then was:

| Task | Stratum | Jobs | Min (from 12 December) | Min (from #292) |
|---|---|---|---|---|
| `build:cli:dev` | ubuntu | 46 | 11.5 | 220.7 |
| `build:cli:dev` | macOS, 3 CPUs | 34 | 87.4 | 281.3 |
| `build:cli:dev` | macOS, 5 CPUs | 11 | 45.5 | 141.6 |
| `test:unit:cli` | ubuntu | 43 | 384.3 | 384.3 |
| `test:unit:cli` | macOS, 3 CPUs | 39 | 257.9 | 321.7 |

#### Missing data

219 candidate jobs in the window (all `cancelled`) have no log: the logs endpoint answers HTTP 404, so whether they restored a pre-12-December key is unknown and they are not in the arm. 28 of them ran longer than 60 s.

<details><summary>Job IDs without a log</summary>

150623257807 (48971527578/1 Check visualiser server), 150623257982 (48971527578/1 Run integration tests (ubuntu-latest)), 150623258006 (48971527578/1 Check architecture), 150623258026 (48971527578/1 Run visual regression tests), 150623258059 (48971527578/1 Run E2E tests (ubuntu-latest)), 150623258072 (48971527578/1 Run unit tests (macos-latest)), 150623258099 (48971527578/1 Run integration tests (macos-latest)), 150623258101 (48971527578/1 Run E2E tests (macos-latest)), 150623258122 (48971527578/1 Check third-party attribution), 150623258137 (48971527578/1 Run unit tests (ubuntu-latest)), 150623258167 (48971527578/1 Check cli), 150623260193 (48971528099/1 Run visual regression tests), 150623260390 (48971528099/1 Check architecture), 150623260397 (48971528099/1 Check visualiser server), 150623260402 (48971528099/1 Run unit tests (ubuntu-latest)), 150623260422 (48971528099/1 Check third-party attribution), 150623260470 (48971528099/1 Run integration tests (ubuntu-latest)), 150623260471 (48971528099/1 Run unit tests (macos-latest)), 150623260497 (48971528099/1 Run E2E tests (ubuntu-latest)), 150623260532 (48971528099/1 Run E2E tests (macos-latest)), 150623260568 (48971528099/1 Run integration tests (macos-latest)), 150623260691 (48971528099/1 Check cli), 150623259757 (48971528164/1 Run visual regression tests), 150623259933 (48971528164/1 Check visualiser server), 150623259996 (48971528164/1 Run unit tests (macos-latest)), 150623260019 (48971528164/1 Run E2E tests (ubuntu-latest)), 150623260069 (48971528164/1 Check cli), 150623260074 (48971528164/1 Run E2E tests (macos-latest)), 150623260093 (48971528164/1 Check architecture), 150623260102 (48971528164/1 Run unit tests (ubuntu-latest)), 150623260112 (48971528164/1 Run integration tests (macos-latest)), 150623260120 (48971528164/1 Check third-party attribution), 150623260140 (48971528164/1 Run integration tests (ubuntu-latest)), 151182713630 (49146317695/1 Run E2E tests (macos-latest)), 151274569951 (49175071754/1 Run E2E tests (macos-latest)), 151274570071 (49175071754/1 Run E2E tests (ubuntu-latest)), 151274570084 (49175071754/1 Run unit tests (ubuntu-latest)), 151274570103 (49175071754/1 Run integration tests (macos-latest)), 151274570141 (49175071754/1 Check visualiser server), 151274570197 (49175071754/1 Check architecture), 151274570202 (49175071754/1 Check third-party attribution), 151274570233 (49175071754/1 Run visual regression tests), 151274570240 (49175071754/1 Check cli), 151274570256 (49175071754/1 Run unit tests (macos-latest)), 151274570288 (49175071754/1 Run integration tests (ubuntu-latest)), 151274570159 (49175071808/1 Run unit tests (ubuntu-latest)), 151274570276 (49175071808/1 Run visual regression tests), 151274570302 (49175071808/1 Check architecture), 151274570314 (49175071808/1 Run E2E tests (macos-latest)), 151274570321 (49175071808/1 Run integration tests (ubuntu-latest)), 151274570333 (49175071808/1 Check visualiser server), 151274570338 (49175071808/1 Run E2E tests (ubuntu-latest)), 151274570346 (49175071808/1 Run unit tests (macos-latest)), 151274570349 (49175071808/1 Run integration tests (macos-latest)), 151274570527 (49175071808/1 Check cli), 151274570557 (49175071808/1 Check third-party attribution), 151274570451 (49175071924/1 Run unit tests (ubuntu-latest)), 151274570498 (49175071924/1 Run unit tests (macos-latest)), 151274570509 (49175071924/1 Run visual regression tests), 151274570533 (49175071924/1 Run integration tests (ubuntu-latest)), 151274570564 (49175071924/1 Run E2E tests (ubuntu-latest)), 151274570574 (49175071924/1 Check cli), 151274570587 (49175071924/1 Run E2E tests (macos-latest)), 151274570601 (49175071924/1 Check third-party attribution), 151274570653 (49175071924/1 Check visualiser server), 151274570678 (49175071924/1 Run integration tests (macos-latest)), 151274570704 (49175071924/1 Check architecture), 151670259928 (49294515090/1 Run integration tests (macos-latest)), 151670260187 (49294515090/1 Run unit tests (macos-latest)), 152161349335 (49432620296/1 Run unit tests (macos-latest)), 152162717816 (49432966288/1 Run unit tests (macos-latest)), 152484662772 (49528040134/1 Run unit tests (macos-latest)), 152484663239 (49528040134/1 Run integration tests (macos-latest)), 152520451159 (49538313877/1 Check visualiser server), 152520451662 (49538313877/1 Run integration tests (macos-latest)), 152520451731 (49538313877/1 Run visual regression tests), 152520451741 (49538313877/1 Check third-party attribution), 152520452059 (49538313877/1 Run E2E tests (ubuntu-latest)), 152520452150 (49538313877/1 Run E2E tests (macos-latest)), 152520452162 (49538313877/1 Run unit tests (macos-latest)), 152520452167 (49538313877/1 Run integration tests (ubuntu-latest)), 152520452221 (49538313877/1 Run unit tests (ubuntu-latest)), 152520452305 (49538313877/1 Check cli), 152520452542 (49538313877/1 Check architecture), 152520453349 (49538313975/1 Run unit tests (macos-latest)), 152520453821 (49538313975/1 Run E2E tests (macos-latest)), 152523646251 (49538314485/1 Run integration tests (macos-latest)), 152520453480 (49538314659/1 Run integration tests (macos-latest)), 152520452280 (49538314671/1 Run integration tests (macos-latest)), 152520452786 (49538314671/1 Run visual regression tests), 152520452981 (49538314671/1 Run integration tests (ubuntu-latest)), 152520453043 (49538314671/1 Run unit tests (macos-latest)), 152520453054 (49538314671/1 Run unit tests (ubuntu-latest)), 152520453069 (49538314671/1 Run E2E tests (macos-latest)), 152520453109 (49538314671/1 Check cli), 152520453166 (49538314671/1 Check visualiser server), 152520453223 (49538314671/1 Check architecture), 152520453325 (49538314671/1 Check third-party attribution), 152520453515 (49538314671/1 Run E2E tests (ubuntu-latest)), 152521425564 (49538316995/1 Run E2E tests (macos-latest)), 152520465996 (49538318191/1 Run E2E tests (ubuntu-latest)), 152520466487 (49538318191/1 Run unit tests (macos-latest)), 152520466613 (49538318191/1 Run integration tests (macos-latest)), 152520466683 (49538318191/1 Run E2E tests (macos-latest)), 152520466686 (49538318191/1 Check cli), 152520466729 (49538318191/1 Run unit tests (ubuntu-latest)), 152520466740 (49538318191/1 Check third-party attribution), 152520466748 (49538318191/1 Run integration tests (ubuntu-latest)), 152520466785 (49538318191/1 Check architecture), 152520466793 (49538318191/1 Run visual regression tests), 152520466877 (49538318191/1 Check visualiser server), 152909215817 (49647035645/1 Run integration tests (macos-latest)), 152909215904 (49647035645/1 Run E2E tests (macos-latest)), 152909216149 (49647035645/1 Run unit tests (macos-latest)), 152936375791 (49654602404/1 Run integration tests (macos-latest)), 152961286907 (49655686661/2 Run integration tests (macos-latest)), 153009169530 (49655686661/3 Run integration tests (macos-latest)), 153047852606 (49686152381/1 Check third-party attribution), 153047852656 (49686152381/1 Run unit tests (ubuntu-latest)), 153047852709 (49686152381/1 Check visualiser server), 153047852730 (49686152381/1 Run unit tests (macos-latest)), 153047852748 (49686152381/1 Run integration tests (ubuntu-latest)), 153047852767 (49686152381/1 Run E2E tests (macos-latest)), 153047852843 (49686152381/1 Check architecture), 153047852876 (49686152381/1 Run integration tests (macos-latest)), 153047852902 (49686152381/1 Run visual regression tests), 153047853256 (49686152381/1 Run E2E tests (ubuntu-latest)), 153047853280 (49686152381/1 Check cli), 153047852853 (49686152597/1 Check cli), 153047853123 (49686152597/1 Check visualiser server), 153047853129 (49686152597/1 Run integration tests (ubuntu-latest)), 153047853197 (49686152597/1 Check architecture), 153047853207 (49686152597/1 Run unit tests (macos-latest)), 153047853208 (49686152597/1 Run visual regression tests), 153047853250 (49686152597/1 Run unit tests (ubuntu-latest)), 153047853309 (49686152597/1 Run E2E tests (ubuntu-latest)), 153047853439 (49686152597/1 Run integration tests (macos-latest)), 153047853462 (49686152597/1 Run E2E tests (macos-latest)), 153047853530 (49686152597/1 Check third-party attribution), 153047854573 (49686152750/1 Check visualiser server), 153047854848 (49686152750/1 Run integration tests (ubuntu-latest)), 153047854866 (49686152750/1 Check architecture), 153047854908 (49686152750/1 Run visual regression tests), 153047854940 (49686152750/1 Run E2E tests (ubuntu-latest)), 153047854963 (49686152750/1 Run unit tests (ubuntu-latest)), 153047855090 (49686152750/1 Check third-party attribution), 153047855110 (49686152750/1 Run E2E tests (macos-latest)), 153047855135 (49686152750/1 Run integration tests (macos-latest)), 153047855184 (49686152750/1 Run unit tests (macos-latest)), 153047855412 (49686152750/1 Check cli), 153622661880 (49854563035/1 Run E2E tests (macos-latest)), 153629864466 (49856472226/1 Run integration tests (macos-latest)), 153717883176 (49881455276/1 Run unit tests (macos-latest)), 153717883767 (49881455276/1 Run E2E tests (macos-latest)), 153869479134 (49923891857/1 Check cli), 153869479588 (49923891857/1 Run E2E tests (macos-latest)), 153869479666 (49923891857/1 Run unit tests (macos-latest)), 153869479705 (49923891857/1 Run E2E tests (ubuntu-latest)), 153869479727 (49923891857/1 Run visual regression tests), 153869479765 (49923891857/1 Check architecture), 153869479774 (49923891857/1 Run unit tests (ubuntu-latest)), 153869479784 (49923891857/1 Run integration tests (macos-latest)), 153869479835 (49923891857/1 Run integration tests (ubuntu-latest)), 153869479893 (49923891857/1 Check third-party attribution), 153869479949 (49923891857/1 Check visualiser server), 153869480986 (49923892456/1 Run E2E tests (ubuntu-latest)), 153869480991 (49923892456/1 Run visual regression tests), 153869481025 (49923892456/1 Check architecture), 153869481065 (49923892456/1 Run integration tests (ubuntu-latest)), 153869481141 (49923892456/1 Run unit tests (ubuntu-latest)), 153869481167 (49923892456/1 Run E2E tests (macos-latest)), 153869481193 (49923892456/1 Run unit tests (macos-latest)), 153869481211 (49923892456/1 Check cli), 153869481459 (49923892456/1 Check visualiser server), 153869481479 (49923892456/1 Check third-party attribution), 153869481637 (49923892456/1 Run integration tests (macos-latest)), 153869482843 (49923892882/1 Check visualiser server), 153869482940 (49923892882/1 Run integration tests (macos-latest)), 153869483031 (49923892882/1 Check third-party attribution), 153869483107 (49923892882/1 Check cli), 153869483139 (49923892882/1 Run integration tests (ubuntu-latest)), 153869483278 (49923892882/1 Run unit tests (ubuntu-latest)), 153869483285 (49923892882/1 Run E2E tests (macos-latest)), 153869483321 (49923892882/1 Check architecture), 153869483363 (49923892882/1 Run visual regression tests), 153869483388 (49923892882/1 Run unit tests (macos-latest)), 153869484556 (49923892882/1 Run E2E tests (ubuntu-latest)), 153869482654 (49923892952/1 Run unit tests (macos-latest)), 153869483207 (49923892952/1 Run unit tests (ubuntu-latest)), 153869483234 (49923892952/1 Run E2E tests (macos-latest)), 153869483271 (49923892952/1 Check architecture), 153869483365 (49923892952/1 Run visual regression tests), 153869483378 (49923892952/1 Run integration tests (macos-latest)), 153869483415 (49923892952/1 Run integration tests (ubuntu-latest)), 153869483444 (49923892952/1 Check third-party attribution), 153869483469 (49923892952/1 Run E2E tests (ubuntu-latest)), 153869483491 (49923892952/1 Check cli), 153869483634 (49923892952/1 Check visualiser server), 153871435710 (49923893880/1 Run unit tests (macos-latest)), 153869486526 (49923893906/1 Check visualiser server), 153869486963 (49923893906/1 Check cli), 153869486977 (49923893906/1 Run integration tests (macos-latest)), 153869487040 (49923893906/1 Run E2E tests (macos-latest)), 153869487068 (49923893906/1 Run visual regression tests), 153869487121 (49923893906/1 Run integration tests (ubuntu-latest)), 153869487128 (49923893906/1 Run unit tests (macos-latest)), 153869487134 (49923893906/1 Run unit tests (ubuntu-latest)), 153869487150 (49923893906/1 Run E2E tests (ubuntu-latest)), 153869487432 (49923893906/1 Check third-party attribution), 153869487459 (49923893906/1 Check architecture), 153871395908 (49923894826/1 Run integration tests (macos-latest)), 153870462424 (49923894856/1 Run integration tests (macos-latest)), 153870462842 (49923894856/1 Run E2E tests (macos-latest)), 154185219944 (50018377058/1 Run unit tests (macos-latest)), 154185220197 (50018377058/1 Run integration tests (macos-latest)), 154185220219 (50018377058/1 Run E2E tests (macos-latest)), 154186809631 (50018772649/1 Run E2E tests (macos-latest)), 154194341590 (50020943341/1 Run integration tests (macos-latest)), 154194341673 (50020943341/1 Run E2E tests (macos-latest))

</details>

Crate names behind each count: `meta/measurements/2026-12-18-PP-1039-baseline-arm-crates.json`.

Per-job records for every arm job, every Rust task and lane: `meta/measurements/2026-12-18-PP-1039-baseline-arm.md`. The judged tasks per job:

#### `build:cli:dev` in Run integration tests

| Run (attempt) | Job ID | Stratum | Key (full match) | Conclusion | Job (s) | `Finished in` (s) | Crates | Tests |
|---|---|---|---|---|---|---|---|---|
| 49563456236 (1) (ref) | 152609196479 | macOS, 3 CPUs | b9c20090 (t) | success | 1936.0 | 614.4 | 268 C / 0 K | n/a |
| 49563456236 (1) (ref) | 152609196671 | ubuntu | b9c20090 (t) | success | 1004.0 | 269.5 | 260 C / 0 K | n/a |
| 49686152022 (1) (ref) | 153047853744 | macOS, 5 CPUs | b9c20090 (t) | success | 700.0 | 160.2 | 268 C / 0 K | n/a |
| 49686152022 (1) (ref) | 153047853168 | ubuntu | b9c20090 (t) | success | 1068.0 | 333.6 | 260 C / 0 K | n/a |
| 49686152762 (1) (ref) | 153048412930 | macOS, 3 CPUs | b9c20090 (t) | success | 1800.0 | 543.6 | 268 C / 0 K | n/a |
| 49686152762 (1) (ref) | 153048408243 | ubuntu | b9c20090 (t) | success | 1308.0 | 399.6 | 260 C / 0 K | n/a |
| 49722960117 (1) (ref) | 153170869376 | macOS, 3 CPUs | b9c20090 (f) | success | 2166.0 | 627.5 | 244 C / 0 K | n/a |
| 49881498629 (1) (ref) | 153718138276 | macOS, 3 CPUs | b9c20090 (t) | success | 1999.0 | 573.1 | 268 C / 0 K | n/a |
| 49881498629 (1) (ref) | 153718138471 | ubuntu | b9c20090 (t) | success | 1333.0 | 381.4 | 260 C / 0 K | n/a |
| 49655686661 (1) (ref) | 152940590172 | macOS, 3 CPUs | b9c20090 (t) | cancelled | 1770.0 | 672.2 | 268 C / 0 K | n/a |
| 49655686661 (1) (ref) | 152940590174 | ubuntu | b9c20090 (t) | success | 1002.0 | 313.8 | 260 C / 0 K | n/a |
| 49655686661 (4) (ref) | 153018375353 | macOS, 5 CPUs | b9c20090 (t) | success | 750.0 | 180.0 | 268 C / 0 K | n/a |
| 49856472226 (1) (ref) | 153629864261 | ubuntu | b9c20090 (t) | success | 1337.0 | 373.1 | 260 C / 0 K | n/a |
| 49856472226 (2) (ref) | 153652415819 | macOS, 5 CPUs | b9c20090 (t) | success | 746.0 | 165.7 | 268 C / 0 K | n/a |
| 48971527411 (1) | 150623257725 | macOS, 3 CPUs | b9c20090 (t) | success | 2973.0 | 846.9 | 268 C / 0 K | n/a |
| 48971527411 (1) | 150623257773 | ubuntu | b9c20090 (t) | success | 1285.0 | 367.9 | 260 C / 0 K | n/a |
| 48971528891 (1) | 150623620207 | macOS, 3 CPUs | b9c20090 (t) | success | 1907.0 | 554.9 | 268 C / 0 K | n/a |
| 48971528891 (1) | 150623620265 | ubuntu | b9c20090 (t) | success | 1258.0 | 408.6 | 260 C / 0 K | n/a |
| 49088443818 (1) | 150999340939 | macOS, 3 CPUs | b9c20090 (t) | success | 1773.0 | 446.3 | 267 C / 0 K | n/a |
| 49088443818 (1) | 150999340697 | ubuntu | b9c20090 (t) | success | 858.0 | 253.1 | 260 C / 0 K | n/a |
| 49091598765 (1) | 151009270296 | macOS, 3 CPUs | b9c20090 (t) | success | 2498.0 | 768.6 | 268 C / 0 K | n/a |
| 49091598765 (1) | 151009270237 | ubuntu | b9c20090 (t) | success | 1022.0 | 291.9 | 260 C / 0 K | n/a |
| 49104350570 (1) | 151049422162 | macOS, 3 CPUs | b9c20090 (t) | success | 1970.0 | 523.9 | 268 C / 0 K | n/a |
| 49104350570 (1) | 151049422214 | ubuntu | b9c20090 (t) | success | 1282.0 | 322.1 | 360 C / 0 K | n/a |
| 49108611950 (1) | 151062950026 | macOS, 3 CPUs | b9c20090 (t) | success | 2598.0 | 730.0 | 267 C / 0 K | n/a |
| 49108611950 (1) | 151062950043 | ubuntu | b9c20090 (t) | success | 1260.0 | 383.7 | 260 C / 0 K | n/a |
| 49112873610 (1) | 151076454432 | macOS, 5 CPUs | b9c20090 (t) | success | 706.0 | 172.2 | 267 C / 0 K | n/a |
| 49112873610 (1) | 151076454443 | ubuntu | b9c20090 (t) | success | 1268.0 | 380.9 | 260 C / 0 K | n/a |
| 49131658150 (1) | 151135912974 | macOS, 5 CPUs | b9c20090 (t) | failure | 300.0 | 158.0 | 267 C / 0 K | n/a |
| 49131658150 (1) | 151135912883 | ubuntu | b9c20090 (t) | success | 1040.0 | 327.4 | 260 C / 0 K | n/a |
| 49131658150 (2) | 151142160826 | macOS, 3 CPUs | b9c20090 (t) | success | 2167.0 | 536.9 | 368 C / 0 K | n/a |
| 49140622888 (1) | 151164456690 | macOS, 5 CPUs | b9c20090 (t) | success | 727.0 | 170.1 | 267 C / 0 K | n/a |
| 49140622888 (1) | 151164456531 | ubuntu | b9c20090 (t) | success | 1037.0 | 315.3 | 260 C / 0 K | n/a |
| 49142890358 (1) | 151171685293 | macOS, 3 CPUs | b9c20090 (t) | success | 1815.0 | 478.1 | 368 C / 0 K | n/a |
| 49142890358 (1) | 151171685290 | ubuntu | b9c20090 (t) | success | 1157.0 | 316.6 | 260 C / 0 K | n/a |
| 49146413308 (1) | 151183138644 | macOS, 5 CPUs | b9c20090 (t) | success | 746.0 | 182.9 | 268 C / 0 K | n/a |
| 49146413308 (1) | 151183138656 | ubuntu | b9c20090 (t) | success | 1292.0 | 391.3 | 260 C / 0 K | n/a |
| 49157112133 (1) | 151217124005 | macOS, 5 CPUs | b9c20090 (t) | success | 674.0 | 165.2 | 268 C / 0 K | n/a |
| 49157112133 (1) | 151217123986 | ubuntu | b9c20090 (t) | success | 988.0 | 286.2 | 260 C / 0 K | n/a |
| 49159148010 (1) | 151223655627 | macOS, 3 CPUs | b9c20090 (t) | cancelled | 885.0 | 504.4 | 367 C / 0 K | n/a |
| 49159148010 (1) | 151223655625 | ubuntu | b9c20090 (t) | success | 1091.0 | 332.1 | 260 C / 0 K | n/a |
| 49161284297 (1) | 151230721770 | macOS, 3 CPUs | b9c20090 (t) | cancelled | 1679.0 | 622.2 | 267 C / 0 K | n/a |
| 49161284297 (1) | 151230721541 | ubuntu | b9c20090 (t) | success | 973.0 | 299.3 | 260 C / 0 K | n/a |
| 49164284183 (1) | 151240265508 | macOS, 3 CPUs | b9c20090 (t) | failure | 938.0 | 637.2 | 267 C / 0 K | n/a |
| 49164284183 (1) | 151240265716 | ubuntu | b9c20090 (t) | success | 1086.0 | 326.2 | 260 C / 0 K | n/a |
| 49164284183 (2) | 151509015241 | macOS, 3 CPUs | b9c20090 (t) | success | 1888.0 | 436.8 | 267 C / 0 K | n/a |
| 49175071662 (1) | 151274570199 | macOS, 3 CPUs | b9c20090 (t) | success | 2096.0 | 556.4 | 267 C / 0 K | n/a |
| 49175071662 (1) | 151274570142 | ubuntu | b9c20090 (t) | success | 994.0 | 274.3 | 260 C / 0 K | n/a |
| 49175072088 (1) | 151274794613 | macOS, 3 CPUs | b9c20090 (t) | success | 1945.0 | 530.3 | 267 C / 0 K | n/a |
| 49175072088 (1) | 151274794657 | ubuntu | b9c20090 (t) | success | 980.0 | 271.1 | 260 C / 0 K | n/a |
| 49175072597 (1) | 151274820820 | macOS, 5 CPUs | b9c20090 (f) | success | 745.0 | 141.6 | 368 C / 0 K | n/a |
| 49249921295 (1) | 151517344605 | macOS, 3 CPUs | b9c20090 (t) | success | 1312.0 | 281.3 | 367 C / 0 K | n/a |
| 49249921295 (1) | 151517344480 | ubuntu | b9c20090 (t) | success | 1048.0 | 314.4 | 260 C / 0 K | n/a |
| 49263441518 (1) | 151562985072 | macOS, 3 CPUs | b9c20090 (t) | success | 1794.0 | 372.5 | 268 C / 0 K | n/a |
| 49263441518 (1) | 151562984961 | ubuntu | b9c20090 (t) | success | 1289.0 | 394.9 | 260 C / 0 K | n/a |
| 49295090687 (1) | 151672502321 | macOS, 5 CPUs | b9c20090 (t) | success | 719.0 | 175.0 | 268 C / 0 K | n/a |
| 49295090687 (1) | 151672501627 | ubuntu | b9c20090 (t) | success | 990.0 | 297.4 | 260 C / 0 K | n/a |
| 49432966288 (1) | 152162718196 | macOS, 3 CPUs | b9c20090 (f) | success | 1881.0 | 445.8 | 244 C / 0 K | n/a |
| 49432966288 (1) | 152162718438 | ubuntu | b9c20090 (f) | success | 1096.0 | 313.5 | 236 C / 0 K | n/a |
| 49528018398 (1) | 152484585937 | macOS, 3 CPUs | b9c20090 (t) | success | 2100.0 | 515.1 | 367 C / 0 K | n/a |
| 49528018398 (1) | 152484587632 | ubuntu | b9c20090 (t) | success | 1028.0 | 304.1 | 260 C / 0 K | n/a |
| 49528648419 (1) | 152487037999 | macOS, 3 CPUs | b9c20090 (t) | success | 2256.0 | 578.0 | 268 C / 0 K | n/a |
| 49528648419 (1) | 152487037934 | ubuntu | b9c20090 (t) | success | 1279.0 | 394.4 | 260 C / 0 K | n/a |
| 49535613692 (1) | 152510991881 | macOS, 3 CPUs | b9c20090 (t) | success | 2429.0 | 698.3 | 368 C / 0 K | n/a |
| 49535613692 (1) | 152510991947 | ubuntu | b9c20090 (t) | success | 1041.0 | 311.2 | 260 C / 0 K | n/a |
| 49538314659 (1) | 152520453582 | ubuntu | b9c20090 (t) | success | 1332.0 | 402.5 | 260 C / 0 K | n/a |
| 49538316995 (1) | 152521425495 | macOS, 3 CPUs | b9c20090 (t) | success | 1873.0 | 475.5 | 367 C / 0 K | n/a |
| 49538316995 (1) | 152521426073 | ubuntu | b9c20090 (t) | success | 1370.0 | 360.1 | 360 C / 0 K | n/a |
| 49718732040 (1) | 153156826878 | macOS, 3 CPUs | b9c20090 (f) | cancelled | 1908.0 | 515.5 | 244 C / 0 K | n/a |
| 49718732040 (1) | 153156826873 | ubuntu | b9c20090 (f) | success | 1100.0 | 305.8 | 236 C / 0 K | n/a |
| 49854563035 (1) | 153622661927 | ubuntu | b9c20090 (t) | cancelled | 534.0 | 348.1 | 260 C / 0 K | n/a |
| 49896593416 (1) | 153771494420 | macOS, 3 CPUs | b9c20090 (t) | success | 1833.0 | 487.5 | 268 C / 0 K | n/a |
| 49896593416 (1) | 153771494268 | ubuntu | b9c20090 (t) | success | 910.0 | 279.1 | 260 C / 0 K | n/a |
| 49907967696 (1) | 153812927484 | macOS, 3 CPUs | b9c20090 (t) | success | 1938.0 | 470.6 | 268 C / 0 K | n/a |
| 49907967696 (1) | 153812926898 | ubuntu | b9c20090 (t) | success | 1337.0 | 416.5 | 260 C / 0 K | n/a |
| 49921927626 (1) | 153862555607 | macOS, 3 CPUs | b9c20090 (t) | success | 1617.0 | 320.4 | 268 C / 0 K | n/a |
| 49921927626 (1) | 153862556550 | ubuntu | b9c20090 (t) | success | 953.0 | 291.8 | 260 C / 0 K | n/a |
| 49923893880 (1) | 153871436125 | macOS, 3 CPUs | b9c20090 (t) | success | 1940.0 | 546.2 | 268 C / 0 K | n/a |
| 49923893880 (1) | 153871435909 | ubuntu | b9c20090 (t) | success | 1046.0 | 322.4 | 260 C / 0 K | n/a |
| 49923898031 (1) | 153869502097 | macOS, 3 CPUs | b9c20090 (t) | success | 1889.0 | 496.4 | 268 C / 0 K | n/a |
| 49923898031 (1) | 153869502123 | ubuntu | b9c20090 (t) | success | 933.0 | 220.7 | 360 C / 0 K | n/a |
| 50018984558 (1) | 154187527209 | macOS, 3 CPUs | b9c20090 (t) | cancelled | 667.0 | 536.6 | 268 C / 0 K | n/a |
| 50018984558 (1) | 154187527515 | ubuntu | b9c20090 (t) | cancelled | 654.0 | 403.1 | 260 C / 0 K | n/a |
| 50020943341 (1) | 154194341531 | ubuntu | b9c20090 (t) | success | 1284.0 | 396.4 | 260 C / 0 K | n/a |

#### `test:unit:cli` in Run unit tests

| Run (attempt) | Job ID | Stratum | Key (full match) | Conclusion | Job (s) | `Finished in` (s) | Crates | Tests |
|---|---|---|---|---|---|---|---|---|
| 49563456236 (1) (ref) | 152609196948 | macOS, unknown CPUs | 0a1b5451 (t) | success | 1185.0 | 940.3 | 393 C / 0 K | nextest 8848 run: 8848 passed, 2 skipped |
| 49563456236 (1) (ref) | 152609197024 | ubuntu | 0a1b5451 (t) | success | 611.0 | 459.0 | 385 C / 0 K | nextest 8847 run: 8847 passed, 2 skipped |
| 49686152022 (1) (ref) | 153047853064 | macOS, unknown CPUs | 0a1b5451 (t) | success | 1121.0 | 907.5 | 393 C / 0 K | nextest 8890 run: 8890 passed (1 leaky), 2 skipped |
| 49686152022 (1) (ref) | 153047853134 | ubuntu | 0a1b5451 (t) | success | 629.0 | 466.8 | 385 C / 0 K | nextest 8889 run: 8889 passed, 2 skipped |
| 49686152762 (1) (ref) | 153048408692 | macOS, unknown CPUs | 0a1b5451 (t) | success | 1173.0 | 980.9 | 393 C / 0 K | nextest 8890 run: 8890 passed, 2 skipped |
| 49686152762 (1) (ref) | 153048410117 | ubuntu | 0a1b5451 (t) | success | 545.0 | 396.3 | 385 C / 0 K | nextest 8889 run: 8889 passed, 2 skipped |
| 49881498629 (1) (ref) | 153718138124 | macOS, unknown CPUs | 0a1b5451 (t) | success | 762.0 | 606.4 | 393 C / 0 K | nextest 8848 run: 8848 passed, 2 skipped |
| 49881498629 (1) (ref) | 153718138113 | ubuntu | 0a1b5451 (t) | success | 582.0 | 402.4 | 385 C / 0 K | nextest 8847 run: 8847 passed, 2 skipped |
| 49655686661 (1) (ref) | 152940589974 | macOS, unknown CPUs | 0a1b5451 (t) | success | 1159.0 | 950.1 | 393 C / 0 K | nextest 8848 run: 8848 passed (1 leaky), 2 skipped |
| 49655686661 (1) (ref) | 152940590026 | ubuntu | 0a1b5451 (t) | success | 677.0 | 501.0 | 385 C / 0 K | nextest 8847 run: 8847 passed, 2 skipped |
| 49856472226 (1) (ref) | 153629864339 | macOS, unknown CPUs | 0a1b5451 (t) | success | 1081.0 | 858.7 | 393 C / 0 K | nextest 8848 run: 8848 passed, 2 skipped |
| 49856472226 (1) (ref) | 153629864430 | ubuntu | 0a1b5451 (t) | success | 728.0 | 557.8 | 385 C / 0 K | nextest 8847 run: 8847 passed, 2 skipped |
| 48971527411 (1) | 150623257671 | macOS, unknown CPUs | 0a1b5451 (t) | success | 1137.0 | 953.8 | 393 C / 0 K | nextest 8890 run: 8890 passed, 2 skipped |
| 48971527411 (1) | 150623257456 | ubuntu | 0a1b5451 (t) | success | 675.0 | 537.1 | 385 C / 0 K | nextest 8889 run: 8889 passed, 2 skipped |
| 48971528891 (1) | 150623620310 | macOS, unknown CPUs | 0a1b5451 (t) | success | 1149.0 | 931.9 | 393 C / 0 K | nextest 8890 run: 8890 passed, 2 skipped |
| 48971528891 (1) | 150623620197 | ubuntu | 0a1b5451 (t) | success | 605.0 | 456.5 | 385 C / 0 K | nextest 8889 run: 8889 passed, 2 skipped |
| 49088443818 (1) | 150999340803 | macOS, unknown CPUs | 0a1b5451 (t) | success | 884.0 | 703.0 | 393 C / 0 K | nextest 8848 run: 8848 passed (1 leaky), 2 skipped |
| 49088443818 (1) | 150999340762 | ubuntu | 0a1b5451 (t) | success | 683.0 | 535.2 | 385 C / 0 K | nextest 8847 run: 8847 passed, 2 skipped |
| 49091598765 (1) | 151009270039 | macOS, unknown CPUs | 0a1b5451 (t) | success | 1220.0 | 987.1 | 393 C / 0 K | nextest 8848 run: 8848 passed, 2 skipped |
| 49091598765 (1) | 151009270369 | ubuntu | 0a1b5451 (t) | success | 604.0 | 455.6 | 385 C / 0 K | nextest 8847 run: 8847 passed, 2 skipped |
| 49104350570 (1) | 151049422213 | macOS, unknown CPUs | 0a1b5451 (t) | success | 813.0 | 659.1 | 393 C / 0 K | nextest 8848 run: 8848 passed, 2 skipped |
| 49104350570 (1) | 151049422280 | ubuntu | 0a1b5451 (t) | success | 679.0 | 539.4 | 385 C / 0 K | nextest 8847 run: 8847 passed, 2 skipped |
| 49108611950 (1) | 151062950045 | macOS, unknown CPUs | 0a1b5451 (t) | success | 1256.0 | 1043.8 | 393 C / 0 K | nextest 8848 run: 8848 passed, 2 skipped |
| 49108611950 (1) | 151062950019 | ubuntu | 0a1b5451 (t) | success | 632.0 | 466.9 | 385 C / 0 K | nextest 8847 run: 8847 passed, 2 skipped |
| 49112873610 (1) | 151076454376 | ubuntu | 0a1b5451 (t) | success | 704.0 | 541.4 | 385 C / 0 K | nextest 8847 run: 8847 passed, 2 skipped |
| 49131658150 (1) | 151135912962 | macOS, unknown CPUs | 0a1b5451 (t) | success | 1002.0 | 798.5 | 393 C / 0 K | nextest 8848 run: 8848 passed (1 flaky), 2 skipped | cargo test 0 passed, 1 failed, 0 ignored |
| 49131658150 (1) | 151135912947 | ubuntu | 0a1b5451 (t) | success | 534.0 | 384.3 | 385 C / 0 K | nextest 8847 run: 8847 passed, 2 skipped |
| 49140622888 (1) | 151164456523 | macOS, unknown CPUs | 0a1b5451 (t) | success | 1230.0 | 995.8 | 393 C / 0 K | nextest 8848 run: 8848 passed, 2 skipped |
| 49140622888 (1) | 151164456546 | ubuntu | 0a1b5451 (t) | success | 519.0 | 387.9 | 385 C / 0 K | nextest 8847 run: 8847 passed, 2 skipped |
| 49142890358 (1) | 151171685360 | macOS, unknown CPUs | 0a1b5451 (t) | success | 1109.0 | 916.4 | 393 C / 0 K | nextest 8848 run: 8848 passed, 2 skipped |
| 49142890358 (1) | 151171685469 | ubuntu | 0a1b5451 (t) | success | 571.0 | 418.8 | 385 C / 0 K | nextest 8847 run: 8847 passed, 2 skipped |
| 49146413308 (1) | 151183138632 | macOS, unknown CPUs | 0a1b5451 (t) | success | 1143.0 | 916.8 | 393 C / 0 K | nextest 8848 run: 8848 passed, 2 skipped |
| 49146413308 (1) | 151183138448 | ubuntu | 0a1b5451 (t) | success | 643.0 | 501.5 | 385 C / 0 K | nextest 8847 run: 8847 passed, 2 skipped |
| 49157112133 (1) | 151217124016 | macOS, unknown CPUs | 0a1b5451 (t) | success | 1016.0 | 825.2 | 393 C / 0 K | nextest 8848 run: 8848 passed, 2 skipped |
| 49157112133 (1) | 151217123901 | ubuntu | 0a1b5451 (t) | success | 648.0 | 471.4 | 385 C / 0 K | nextest 8847 run: 8847 passed, 2 skipped |
| 49159148010 (1) | 151223655647 | ubuntu | 0a1b5451 (t) | success | 665.0 | 498.7 | 385 C / 0 K | nextest 8847 run: 8847 passed, 2 skipped |
| 49161284297 (1) | 151230721661 | macOS, unknown CPUs | 0a1b5451 (t) | success | 1130.0 | 927.7 | 393 C / 0 K | nextest 8848 run: 8848 passed, 2 skipped |
| 49161284297 (1) | 151230721652 | ubuntu | 0a1b5451 (t) | success | 618.0 | 463.2 | 385 C / 0 K | nextest 8847 run: 8847 passed, 2 skipped |
| 49164284183 (1) | 151240265499 | macOS, unknown CPUs | 0a1b5451 (t) | success | 1123.0 | 933.1 | 393 C / 0 K | nextest 8848 run: 8848 passed, 2 skipped |
| 49164284183 (1) | 151240265489 | ubuntu | 0a1b5451 (t) | success | 636.0 | 477.1 | 385 C / 0 K | nextest 8847 run: 8847 passed, 2 skipped |
| 49175071662 (1) | 151274570021 | macOS, unknown CPUs | 0a1b5451 (t) | success | 1307.0 | 1055.5 | 393 C / 0 K | nextest 8890 run: 8890 passed, 2 skipped |
| 49175071662 (1) | 151274570152 | ubuntu | 0a1b5451 (t) | success | 711.0 | 554.1 | 385 C / 0 K | nextest 8889 run: 8889 passed, 2 skipped |
| 49175072088 (1) | 151274794587 | macOS, unknown CPUs | 0a1b5451 (t) | success | 864.0 | 667.4 | 393 C / 0 K | nextest 8890 run: 8890 passed, 2 skipped |
| 49175072088 (1) | 151274794808 | ubuntu | 0a1b5451 (t) | success | 541.0 | 405.7 | 385 C / 0 K | nextest 8889 run: 8889 passed, 2 skipped |
| 49249921295 (1) | 151517344708 | macOS, unknown CPUs | 0a1b5451 (t) | success | 1138.0 | 925.4 | 393 C / 0 K | nextest 8848 run: 8848 passed, 2 skipped |
| 49249921295 (1) | 151517344366 | ubuntu | 0a1b5451 (t) | success | 626.0 | 468.6 | 385 C / 0 K | nextest 8847 run: 8847 passed, 2 skipped |
| 49263441518 (1) | 151562985123 | macOS, unknown CPUs | 0a1b5451 (t) | success | 957.0 | 779.9 | 393 C / 0 K | nextest 8848 run: 8848 passed, 2 skipped |
| 49263441518 (1) | 151562985128 | ubuntu | 0a1b5451 (t) | success | 596.0 | 435.0 | 385 C / 0 K | nextest 8847 run: 8847 passed, 2 skipped |
| 49295090687 (1) | 151672501692 | macOS, unknown CPUs | 0a1b5451 (t) | success | 761.0 | 611.2 | 393 C / 0 K | nextest 8848 run: 8848 passed, 2 skipped |
| 49295090687 (1) | 151672501993 | ubuntu | 0a1b5451 (t) | success | 557.0 | 416.4 | 385 C / 0 K | nextest 8847 run: 8847 passed, 2 skipped |
| 49432966288 (1) | 152162718303 | ubuntu | 0a1b5451 (f) | success | 593.0 | 400.9 | 385 C / 0 K | nextest 9343 run: 9343 passed, 2 skipped |
| 49500876196 (1) | 152391006698 | macOS, unknown CPUs | 0a1b5451 (f) | success | 949.0 | 683.3 | 393 C / 0 K | nextest 9344 run: 9344 passed, 2 skipped |
| 49528018398 (1) | 152484585827 | macOS, unknown CPUs | 0a1b5451 (t) | success | 1248.0 | 1007.3 | 393 C / 0 K | nextest 8848 run: 8848 passed, 2 skipped |
| 49528018398 (1) | 152484585873 | ubuntu | 0a1b5451 (t) | success | 691.0 | 534.2 | 385 C / 0 K | nextest 8847 run: 8847 passed, 2 skipped |
| 49528648419 (1) | 152487038332 | macOS, unknown CPUs | 0a1b5451 (t) | success | 458.0 | 359.2 | 393 C / 0 K | nextest 8848 run: 8848 passed, 2 skipped |
| 49528648419 (1) | 152487037852 | ubuntu | 0a1b5451 (t) | success | 716.0 | 558.3 | 385 C / 0 K | nextest 8847 run: 8847 passed, 2 skipped |
| 49535613692 (1) | 152510992048 | macOS, unknown CPUs | 0a1b5451 (t) | success | 1119.0 | 896.1 | 393 C / 0 K | nextest 8848 run: 8848 passed, 2 skipped |
| 49535613692 (1) | 152510991726 | ubuntu | 0a1b5451 (t) | success | 650.0 | 482.2 | 385 C / 0 K | nextest 8847 run: 8847 passed, 2 skipped |
| 49538314659 (1) | 152520453607 | macOS, unknown CPUs | 0a1b5451 (t) | success | 1156.0 | 965.0 | 393 C / 0 K | nextest 8890 run: 8890 passed (1 flaky), 2 skipped | cargo test 0 passed, 1 failed, 0 ignored |
| 49538314659 (1) | 152520453479 | ubuntu | 0a1b5451 (t) | success | 686.0 | 536.3 | 385 C / 0 K | nextest 8889 run: 8889 passed, 2 skipped |
| 49538316995 (1) | 152521425344 | macOS, unknown CPUs | 0a1b5451 (t) | success | 1102.0 | 865.3 | 393 C / 0 K | nextest 8890 run: 8890 passed, 2 skipped |
| 49538316995 (1) | 152521424977 | ubuntu | 0a1b5451 (t) | success | 698.0 | 540.3 | 385 C / 0 K | nextest 8889 run: 8889 passed, 2 skipped |
| 49718732040 (1) | 153156826868 | macOS, unknown CPUs | 0a1b5451 (f) | success | 454.0 | 321.7 | 393 C / 0 K | nextest 9357 run: 9357 passed, 2 skipped |
| 49718732040 (1) | 153156826844 | ubuntu | 0a1b5451 (f) | success | 628.0 | 403.3 | 385 C / 0 K | nextest 9356 run: 9356 passed, 2 skipped |
| 49896593416 (1) | 153771494270 | macOS, unknown CPUs | 0a1b5451 (t) | success | 1144.0 | 956.8 | 393 C / 0 K | nextest 8848 run: 8848 passed, 2 skipped |
| 49896593416 (1) | 153771494605 | ubuntu | 0a1b5451 (t) | success | 677.0 | 488.3 | 385 C / 0 K | nextest 8847 run: 8847 passed, 2 skipped |
| 49907967696 (1) | 153812927648 | macOS, unknown CPUs | 0a1b5451 (t) | success | 965.0 | 762.9 | 393 C / 0 K | nextest 8848 run: 8848 passed, 2 skipped |
| 49907967696 (1) | 153812927496 | ubuntu | 0a1b5451 (t) | success | 780.0 | 614.8 | 385 C / 0 K | nextest 8847 run: 8847 passed, 2 skipped |
| 49921927626 (1) | 153862555564 | macOS, unknown CPUs | 0a1b5451 (t) | success | 1202.0 | 957.4 | 393 C / 0 K | nextest 8848 run: 8848 passed, 2 skipped |
| 49921927626 (1) | 153862555410 | ubuntu | 0a1b5451 (t) | success | 723.0 | 580.5 | 385 C / 0 K | nextest 8847 run: 8847 passed, 2 skipped |
| 49923893880 (1) | 153871436123 | ubuntu | 0a1b5451 (t) | success | 713.0 | 550.7 | 385 C / 0 K | nextest 8889 run: 8889 passed, 2 skipped |
| 49923898031 (1) | 153869502182 | macOS, unknown CPUs | 0a1b5451 (t) | success | 1120.0 | 925.6 | 393 C / 0 K | nextest 8890 run: 8890 passed, 2 skipped |
| 49923898031 (1) | 153869502136 | ubuntu | 0a1b5451 (t) | success | 569.0 | 429.6 | 385 C / 0 K | nextest 8889 run: 8889 passed, 2 skipped |
| 50018984558 (1) | 154187527659 | ubuntu | 0a1b5451 (t) | success | 598.0 | 448.9 | 385 C / 0 K | nextest 8847 run: 8847 passed, 2 skipped |
| 50020943341 (1) | 154194341715 | macOS, unknown CPUs | 0a1b5451 (t) | success | 1174.0 | 949.8 | 393 C / 0 K | nextest 8848 run: 8848 passed, 2 skipped |
| 50020943341 (1) | 154194341894 | ubuntu | 0a1b5451 (t) | success | 685.0 | 545.7 | 385 C / 0 K | nextest 8847 run: 8847 passed, 2 skipped |
