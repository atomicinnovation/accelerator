---
type: "codebase-research"
id: "2026-12-16-PP-1014-ci-pipeline-speed"
title: "CI pipeline speed: shape, where the time goes, and candidate improvements"
date: "2026-12-16T20:07:56+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1014"
parent: "work-item:PP-1014"
relates_to: ["codebase-research:2026-10-28-full-build-duration-contention-and-slowness", "codebase-research:2026-10-30-PP-960-build-performance-measurement-harness", "codebase-research:2026-11-15-PP-956-parallelise-the-serial-test-suites", "codebase-research:2026-12-06-PP-958-cut-rust-compile-cost", "codebase-research:2026-12-16-PP-962-measure-and-cite-the-macos-host-settings-effect"]
topic: "CI pipeline speed: shape, where the time goes, and candidate improvements"
tags: ["research", "codebase", "build-system", "ci", "github-actions", "performance", "caching", "rust-cache", "release", "prerelease", "macos", "measurement"]
revision: "2beed797b31161e6f4c85c6adfed8cd9f3d23eca"
repository: "accelerator"
last_updated: "2026-12-16T22:51:23+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# CI pipeline speed: shape, where the time goes, and candidate improvements

**Date**: 2026-12-16 20:07 UTC
**Author**: Toby Clemson
**Git Commit**: 2beed797b31161e6f4c85c6adfed8cd9f3d23eca
**Branch**: none (jj workspace `build-system`, detached)
**Repository**: accelerator

## Research Question

What does the whole CI process look like now, and where does its time go?
The answer is for the epic PP-1014, which will be rewritten as a general
CI-speed epic, and should make it possible to extract its skeleton work
items. It covers:

- the pipeline's shape, and which mise and invoke tasks each job runs
- step and task timings, and the critical paths
- caching
- the cost and value of the expensive suites
- how to measure and run fast experiments
- what limits an autonomous agent
- prior work

## Context: decisions that frame this research

The user made these decisions before the research began:

- **PR target**: every required check green within **3–5 minutes** of a
  push. Being first to signal is not enough.
- **Prerelease target**: merge to prerelease ideally under **15–20 minutes**.
  **Release** ideally 10–15 minutes; it cannot be measured directly, so
  estimate it from the prerelease findings.
- **Budget**: no extra-cost or self-hosted runners for now. Paid caching may
  be considered, depending on price; the account already pays for extra
  GitHub Actions cache storage.
- **Open to anything**: splitting jobs, different caching, or changing the
  build system.
- **No loss of confidence from cross-platform testing.** Suites that are
  extremely expensive for their value may be put forward for replacement by
  a different approach or a different granularity.
- **A long-running agent may do everything except merge**: push branches,
  trigger CI, open PRs and change workflows. The epic will hold tasks for
  known improvements, plus one freeform task of iterative, recursive
  improvement.
- **The epic needs a fast-feedback way to measure**, for example pushing
  targeted pipelines to test a hypothesis.

## Summary

- **A PR waits about 37 minutes for "CI passed" when it runs alone, and 48.5
  minutes at the median, which includes batched runs.** The macOS
  integration job finishes last in 6 of 10 runs, and a macOS job in 8 of 10.
  Inside both integration jobs, `test:integration:release-guard` alone sets
  the job's length:
  - ubuntu: about 15–18 minutes, while every other task has finished by 7–9
    minutes
  - macOS: about 22–31 minutes

  Unit jobs are bounded by the coverage-instrumented `test:unit:cli` build.
- **macOS runners are a lottery.** `macos-latest` comes with either 3 or 5
  CPUs. macOS integration takes a median of 30.7 minutes on 3 CPUs and 12.1
  on 5. The free plan also allows only **5 concurrent macOS jobs and 20 jobs
  in total** across the org, and each PR run asks for 3 macOS jobs and 15
  jobs in all. Queueing, and macOS jobs never given a runner, often cost more
  than execution.
- **The CI cargo cache regression is explained (proven):**
  - Swatinem/rust-cache's key does not hash the root `cli/Cargo.toml`, which
    is where `[profile.*]` lives, and an exact key hit is never re-saved.
  - The `main` cache entries were saved on 10 December, before
    `[profile.dev.package."*"] debug = "line-tables-only"` landed.
  - So every PR based on `main` restores "full match: true" and then
    recompiles 120–670 third-party crates per Rust lane.
- **Cache storage is over its limit**: 270.7 GB against 250 GB, so eviction
  is active. rust-cache accounts for about 214–225 GB of it, saved per job
  and per PR.
- **Merge to prerelease takes a median of about 2h19m.**
  - About 28 minutes is the test and check gate, a re-run of everything.
  - The prerelease job runs a median of about 95 minutes, almost all in
    `prerelease:prepare`. It cross-compiles the whole `cli/` workspace for
    four targets one after another on a single macOS runner, at 20–25
    minutes per target.
  - Finalise then spends 7–9 minutes uploading about 1.2 GB of runtime
    tarballs.
  - 7 of 29 recent prereleases **failed at the push** after about 90 minutes,
    because `main` moved meanwhile.
  - The release job does two full prepares, so it would take an estimated
    **3–4 hours**.
- **Value against cost:**
  - `release-guard` has caught 0 failures in 3 months.
  - Most macOS-only failures were flakes. About 2 genuine macOS-only episodes
    occurred in unit and 0 in integration.
  - E2E and visual regression have caught no regression that another lane
    missed.
  - `check-architecture`, `check-attribution`, `test:unit:tasks` and the
    ubuntu lanes have the best catch rate per minute.
  - Time-driven policy checks (npm audit, RUSTSEC, review-by dates) caused
    about 200 failed PR jobs unrelated to the PR's change.
- **The 3–5 minute PR target cannot be reached by tuning alone.** Fixing the
  cache, redesigning release-guard and sharding should bring every required
  check to about 10–15 minutes. Getting under 5 minutes also needs these
  structural changes:
  - not recompiling on the PR path
  - skipping suites whose inputs have not changed (input-hash result reuse)
  - far less macOS work per PR, given the 5-slot limit
- **Measuring CI needs a tool that does not exist yet.** The `measure:build`
  harness is local and macOS-only, but its log parsers (`timeline.py`) and
  comparison logic can be reused for an offline tool that reads CI timings
  through the GitHub API.
- **The fastest experiment loop needs no merge**: a branch-only workflow on
  `ci-experiment/**` that runs a subset of jobs with repetitions. The release
  secrets are repo-scoped, not environment-scoped. So such a workflow must
  never contain release jobs, and they should be environment-scoped before an
  agent iterates freely.

## Detailed Findings

### 1. Pipeline shape

There are two workflow files:

- `.github/workflows/main.yml`
- `.github/workflows/runtime-pin-guard.yml`: daily cron plus
  `workflow_dispatch`, takes about 0.7 minutes.

GitHub's CodeQL **default setup** also runs on every PR and push to `main`,
including the `[skip ci]` version-bump pushes. It takes about 10–13 minutes
and is not a required check. Dependabot runs take about 1.3 minutes.

**Triggers of `main.yml`** (`main.yml:3-11`): `push` to `main`, and
`pull_request` of the types opened, reopened and synchronize. **There is no
`workflow_dispatch`** and there are no path filters.

**Concurrency** (`main.yml:15-17`): the group is
`main-${PR number || run_id}`, with cancel-in-progress on PRs only. Each push
to `main` gets its own group, so queued pushes are never evicted while a
release waits for approval (#240).

**Jobs on a pull request.** Thirteen check and test jobs run, giving fifteen
runner jobs once the matrices are expanded, plus the gate.

| Job | Runner | Command (mise) | Timeout |
|---|---|---|---|
| test-unit ×2 | ubuntu-latest, macos-latest | `test:unit` (`main.yml:20-67`) | default 360 |
| test-integration ×2 | ubuntu-latest, macos-latest | `host:cpu-counts`, `test:integration` (`:69-129`) | default |
| test-e2e ×2 | ubuntu-24.04 (Playwright cannot install on 26.04), macos-latest | `test:e2e` (`:131-161`) | default |
| test-visual-regression | ubuntu-latest | `test:e2e:visualiser:docker` (`:163-187`) | 20 |
| check-build-system | ubuntu | `build-system:check`, `scripts:check` (`:189-209`) | default |
| check-visualiser-server | ubuntu | `server:check` (`:211-250`) | default |
| check-cli | ubuntu | `cli:check` (`:252-287`) | default |
| check-supply-chain | ubuntu | `deny:check` (`:289-315`) | default |
| check-architecture | ubuntu | `pup:check`, `test:integration:pup`, `public-api:check` (`:317-362`) | default |
| check-attribution | ubuntu | `notices:check` (`:364-401`) | default |
| check-visualiser-frontend | ubuntu | `frontend:check` (`:403-420`) | default |
| check-docs | ubuntu | `docs:check` (`:468-490`) | default |
| **ci-passed** ("CI passed") | ubuntu | `if: always()`, needs the 12 jobs above; `jq all(. == "success")` (`:492-515`) | — |

**Jobs added on a push to `main`:**

- `check-measure-harness` ×2 (`continue-on-error`, `:422-466`)
- `assemble-runtime` (ubuntu, `:523-578`)
- `smoke-runtime` ×4 (macos-latest, macos-15-intel, ubuntu-latest,
  ubuntu-24.04-arm; `:587-622`)
- `prerelease`, on macos-latest (`:624-748`):
  - needs **all 12 test and check jobs**, plus assemble and smoke; it does
    not depend on `ci-passed`
  - concurrency group `accelerator-release` with `queue: max`
- `approve-release` (environment `release`, `:750-778`)
- `release`, on macos-latest, same release lock (`:780-927`)
- `build-docs` then `deploy-docs` (`:934-986`)

**Required checks.** Ruleset "Default" (18227251) on `main` requires:

- a PR, with 0 approvals
- the `CI passed` check, not strict (up-to-date is not required)
- no deletion and no non-fast-forward pushes

There is no classic branch protection and no merge queue. The releaser App
can always bypass the ruleset; admins can bypass only when merging a PR.

**Critical paths.**

- PR:
  1. queue for runners
  2. macOS integration job: setup about 1.5 minutes, then `release-guard`
     10–31 minutes
  3. `CI passed`
- Merge to prerelease:
  1. the same 12 jobs re-run on `main`; the gate is macOS integration, about
     26 minutes
  2. queue for macOS and the release lock
  3. prerelease: setup about 2 minutes, then `prerelease:prepare` about 95
     minutes (median), then sign, attest and finalise about 8 minutes
- `assemble-runtime` (about 3.6 minutes) and `smoke-runtime` (done 6–17
  minutes after the merge) are **off** the critical path. Smoke was on it
  twice in November, when the darwin-arm64 queue was long.

### 2. What each job runs

How mise runs the tasks:

- mise expands `depends` and runs independent nodes concurrently. The job
  count is mise's default (4); the repo sets none.
- Each leaf calls one invoke task (`tasks/__init__.py:29-120`), whose
  `context.run` calls run in sequence.
- **No job passes build artefacts to another**, except the vendored runtime
  tarballs. Every job compiles its own Rust.

**`test:unit`** (`mise.toml:353-355`) runs seven concurrent leaves:

- `test:unit:cli` (`tasks/test/cli.py:87-188`):
  - `cargo llvm-cov nextest`, `--all-features`, over the workspace except
    the visualiser
  - instrumented target dir `cli/target/llvm-cov-target`
  - shared VCS fixtures built once
  - a recompile guard, then the coverage floor of 92/92/91
- `test:unit:visualiser`: two `cargo test --lib` passes with different
  feature sets (`tasks/test/unit.py:26-50`)
- `test:unit:frontend`: Vitest, which **waits for cli and visualiser**
  (`mise.toml:300`, added in #227 against a Vitest RPC timeout on macOS)
- `test:unit:tasks`: serial pytest, about 6,450 tests (`unit.py:67-77`)
- `test:unit:vcs`
- `test:unit:frontend-licenses`
- `test:unit:design-automation`

**`test:integration`** (`mise.toml:552-569`) runs fourteen concurrent leaves:

- `visualiser`
- `dev`: the only xdist lane
- `entrypoint`
- `skill-invocation`: serial; about 122 commands, each through the real bash
  bootstrap
- `conformance`
- `evals` and `eval-fixtures`: model-free
- `deny`: offline cargo-deny, no compile
- `tasks`: drives real `mise run` in temporary projects and runs its own
  `cargo build -p accelerator-verify`
- `hooks`
- `research`: bash and zsh differential, plus `/bin/bash` 3.2 on darwin
- `fixture-size`: a release build of two fixture binaries into
  `cli/target/release`
- **`release-guard`**
- `design-automation`: needs about 325 MB of Playwright runtime trees,
  cached by `actions/cache` keyed on `pins.toml`

**`test:integration:release-guard`**
(`tests/integration/release_guard/test_release_guard.py`) runs, in its own
`CARGO_TARGET_DIR=cli/target/release-guard`:

1. **Two `cargo build --release` passes** (thin LTO, strip) of the five
   loopback-seamed binaries (`:37-92`):
   - both with `CARGO_PROFILE_RELEASE_DEBUG_ASSERTIONS=true`
   - one without features and one with `test-loopback`
2. A `cargo check --release --keep-going` with debug assertions off
   (`:134-166`), to prove `compile_error!` fires.
3. The byte-scan backstop and the release launcher's commit and build stamp.

Pytest captures the cargo output, so CI logs show no `Compiling` lines or
per-unit timings for this lane.

**Rust compile work repeated across jobs** (each job has its own rust-cache
entry):

| Profile | Built by |
|---|---|
| debug, cli workspace with test-loopback (`build:cli:dev`) | integration ×2 |
| debug, visualiser (`build:server:dev`, `cargo test`) | unit ×2, integration ×2, E2E ×2, visual regression |
| coverage-instrumented test build | unit ×2 |
| clippy | check-cli (whole workspace, all features, including the visualiser); check-visualiser-server (the visualiser again) |
| release, host | integration ×2: fixture-size in `target/release`, plus release-guard twice and a release check in `target/release-guard`. These are two separate release dependency graphs in two target dirs. |
| release, cross-compiled | prerelease: 8 `cargo zigbuild --release` runs. Release: 16. |
| nightly | check-architecture: pup, pup regression, rustdoc JSON per crate |

**The prerelease cross-compile** (`tasks/release.py:186-202`,
`tasks/build.py:362-442`):

- Runs `cargo zigbuild --release --target <triple>` for the four triples in
  `tasks/shared/targets.py:8-13`:
  - `aarch64-apple-darwin`
  - `x86_64-apple-darwin`
  - `aarch64-unknown-linux-musl`
  - `x86_64-unknown-linux-musl`
- Builds the visualiser server first, about 8 minutes in total, then **the
  whole `cli` workspace (every binary, not only the 12 shipped ones)**,
  sequentially, on one macOS runner.
- The version bump before it changes `[workspace.package].version`, so every
  workspace crate recompiles. On an exact cache hit it compiles about 50
  crates; on a miss, about 358.
- It reuses nothing from the test jobs.
- Why macOS: the repo says only that macOS is needed "for the cross-compile
  and attest steps" (`main.yml:752-754`). The inferred reason is the Apple
  SDK for the darwin targets; nothing records it.

**Why each suite runs on macOS, with evidence:**

- **The bash 3.2 floor** (ADR-0049). Bootstrap-running suites (entrypoint,
  skill-invocation, hooks) use `/bin/bash`, which is 3.2 only on macOS.
  - The floor assertion is Darwin-only (`test_accelerator_entrypoint.py:894-905`).
  - The research differential adds 3.2 on darwin only
    (`test_lexer_differential.py:282`).
- **`cfg(target_os)` code**: launcher ACLs via `exacl`
  (`cli/launcher/src/launch/outbound/resolve/filesystem.rs`), plus code in
  `lease`, `process`, `vcs-test-support`, the visualiser `file_driver` and
  `design-adapters`.
- **BSD versus GNU tools**: `shasum` versus `sha256sum`, and `/bin/sh` being
  bash versus dash.
- **The committed `accelerator-verify` shim** is executed on both legs
  (PP-954, #214).
- **Users run the plugin on macOS**, and releases are built on macOS.

### 3. Where the time goes

**PR runs.** Ten complete runs from 15–16 December, plus two macOS re-runs
(`ci-research/pr-timings.md`).

| Job | Queue median / max (min) | Run median (min–max) |
|---|---|---|
| Integration, macOS | 7.6 / 57.2 | 28.3 (11.2–36.1) |
| Integration, ubuntu | 0.9 / 17.0 | 19.8 (16.7–22.2) |
| Unit, macOS | 3.8 / 68.3 | 18.2 (11.1–23.8) |
| Unit, ubuntu | 7.5 / 15.8 | 9.3 (7.6–12.1) |
| E2E, macOS | 6.2 / 53.2 | 7.0 |
| Visual regression | 1.8 / 13.8 | 5.2 |
| E2E, ubuntu-24.04 | 0.6 / 6.7 | 4.4 |
| Check architecture | 4.8 / 12.1 | 3.8 |
| Check cli | 9.5 / 17.2 | 1.8 |
| Every other check | 0.5–8.5 / ≤16.6 | 0.5–1.4 |

- **Run level**:
  - Wall clock to "CI passed": median 48.5 minutes (21.0–88.8); 37.1 for the
    runs that were not batched.
  - The first job finishes after a median of 1.9 minutes (supply chain or
    build system).
  - Removing the last job would save a median of 13.4 minutes. Removing all
    three macOS jobs would leave a median of 25.7.
- **Queueing**: with 5–6 PR runs starting together, ubuntu jobs queue 6–17
  minutes, because of the 20-job concurrency limit. macOS jobs queue 35–68
  minutes. Some macOS jobs are never given a runner ("not acquired… capacity
  constraints"), and 11 macOS arm64 jobs on `main` were cancelled after
  15–45 minutes.
- **macOS runner size** (`host:cpu-counts`):

  | Runner size | Integration (min) |
  |---|---|
  | 3 CPUs (8 jobs) | 26.6–36.1, median 30.7 |
  | 5 CPUs (4 jobs) | 11.2–12.5, median 12.1 |

  Unit runs split the same way, at 11–14 against 16–24 minutes. ubuntu always
  has 4 logical CPUs on 2 physical cores.

**Step breakdown** (median seconds):

| Job | Setup + checkout | mise install | rust-cache restore | Main step | Post |
|---|---|---|---|---|---|
| Unit ubuntu | 7 | 14 | 68 | 460 | 0 |
| Unit macOS | 10 | 38 | 59 | 973 | 6 |
| Integration ubuntu | 8 | 16 | 46 | 1102 | 0 |
| Integration macOS | 10 | 36 | 48 | 1576 | 7 |
| E2E ubuntu / macOS | 8 / 10 | 18 / 28 | 8 / 19 | 217 / 354 | 0 / 4 |

- Restoring a 2 GB rust-cache entry takes about 10–30 s to download plus
  25–50 s to extract.
- **On PRs, cache saves cost nothing, because every exact hit skips the
  save.**

**Integration task timings:**

| | release-guard (s) | `build:cli:dev` (s) | Last other task ends (s) |
|---|---|---|---|
| ubuntu | 885–1242 (about 1100) | 169–381 | 378–546 |
| macOS, 3 CPUs | 1448–1965 | 573–614 | 915–985 |
| macOS, 5 CPUs | 589–676 | 78–160 | 236–314 |

Other ubuntu integration tasks, in seconds:

| Task | ubuntu (s) |
|---|---|
| `tasks` | 214–413 |
| `skill-invocation` | 165–450 (806 once) |
| `conformance` | 112–227 |
| `entrypoint` | 121–194 |
| `visualiser` | 117–164 |
| `research` | 83–135 |
| `dev` | 104–136 |
| `deny` | 66–99 |
| `fixture-size` | 157–261 |

The `release-guard` lane took 1124 s with a **fresh** cache, against 885–1242
s with a stale one. So the stale cache is not what makes it slow; the
release LTO builds themselves are.

**Unit task timings:**

- **`test:unit:cli`**:
  - ubuntu: 394–467 s, of which the instrumented build is 4m04 (fresh cache)
    to 5m32, and the test run 87–123 s.
  - macOS: 606–940 s, of which the build is 5m18–11m08, and the tests
    215–267 s.
  - Even with no third-party crate to compile, the build takes 4–5 minutes:
    53 workspace crates, plus linking about **494 instrumented test
    binaries**.
- **Other unit tasks**:
  - `test:unit:tasks`: 115–244 s on ubuntu, 198–487 s on macOS. It runs
    alongside `test:unit:cli`, so it is not critical.
  - `test:unit:visualiser`: 132–368 s.
  - `test:unit:frontend`: 46–83 s, which starts only after cli and
    visualiser finish.

**Push to `main` and prerelease.** The last 8 prereleases
(`ci-research/main-prerelease-timings.md`):

| Phase | Minutes |
|---|---|
| Test and check gate: macOS integration, last in 6 of 8 | 21.9–36.2 (median 28.0) |
| Prerelease queue | 0–91.5 (usually 0.1; 19.2 waiting for macOS; 91.5 behind the release lock) |
| Prerelease execution | 49.9–121.6 (median about 97) |
| **Total, merge to prerelease** | **86–231, median about 139** |

Inside the prerelease job:

- **Setup** takes about 2 minutes.
- **`Prepare prerelease`** takes 39–111 minutes, median 90.4:
  - server cross-compile: about 8 minutes for the four targets
  - **cli workspace: 20–25 minutes per target, about 92 minutes in all**
  - one fast outlier ran at 8.5 minutes per target on the same image,
    probably the 5-CPU runner
  - everything else, about 1.5 minutes
- **Sign** about 0.2 minutes, **attest** about 0.1.
- **Finalise** takes 7–9 minutes. The commit, tag and push take 5 s; the
  rest is `gh release` uploading about 1.2 GB of assets.
- **7 of 29 prereleases failed at finalise** with `! [rejected] HEAD -> main
  (fetch first)`, after 74–99 minutes of compiling.
  `prerelease:finalise` neither pulls nor rebases before pushing
  (`tasks/git.py:42-97`).

Test jobs run somewhat faster on `main` than on PRs (median minutes):

| Job | main | PR |
|---|---|---|
| macOS integration | 26.4 | 30.8 |
| macOS unit | 13.5 | 18.3 |

**Release.** No `Create release` job has run on the current pipeline. The
last stable release was v1.23.0, on 23 June: prerelease 14.8 minutes, release
16.2. At today's compile costs the release job would take about
2 + (80–110) + 8.5 + (80–110) + 8.5 minutes, roughly **3–4 hours**. That
approaches the 6-hour job limit. The GitHub App token's 60-minute life
already forces token refreshes (`main.yml:734-742`).

### 4. Caching

Per-cache findings (`ci-research/caching.md`, which marks each claim as
proven or hypothesis):

- **rust-cache, Swatinem v2.9.1, pinned at `c19371144d`:**
  - **Key**: job id, OS and arch, `rustc -vV`, `CARGO*`/`RUST*`/`CC*`
    environment variables, each member crate's `Cargo.toml`, the external
    packages in `Cargo.lock`, and `.cargo/config.toml` or a toolchain file.
    **It does not hash the root `cli/Cargo.toml`**, where `[profile]` and
    `[patch]` live (proven, `config.ts:163-268`).
  - **Saving**: an exact hit is never re-saved ("Cache up-to-date.",
    `restore.ts:49-59`, `save.ts:25-28`). It saves on PR runs, scoped to the
    PR ref (`save-if` defaults to true), never on failed jobs, and prunes
    workspace crates.
  - **The patched `cli/patches/include-flate-compress`** lies inside the
    workspace, so it and four dependents recompile on every run.
  - **`cli -> target/release-guard`** works but is redundant, since the
    directory is already inside `cli/target`. Listing it is why the
    integration key differs from the others.
- **Why "full match: true" still recompiles (proven):**
  - The `main` entries (`…-0a1b5451` for most jobs, `…-b9c20090` for
    integration) were saved 10 December 08:05–10:05Z.
  - #292 (merge `4c04de11e6`, 12 December) changed no key input but added
    `[profile.dev.package."*"] debug = "line-tables-only"`
    (`cli/Cargo.toml:313-314`, commit `dcf0b606d6`).
  - Every run since restores dependencies built with full debug info,
    rebuilds every third-party unit, and saves nothing. Because the entries
    are touched on every run, they never expire.
  - **Natural experiment**: under the same key, an entry saved after the
    change compiled 1 third-party crate, while the 12 December entry compiled
    667. PRs with a fresh cache, such as #299 (which changed the lockfile),
    rebuild about 0.
  - **Cost of the stale entries**:

    | Task | Stale (s) | Fresh (s) |
    |---|---|---|
    | `build:cli:dev` | 381 | 169 |
    | `build:server:dev` | 174 | 79 |
    | `lint:cli:check` | 133 | 49 |
    | `test:integration:tasks` | 413 | 214 |

    macOS `test:unit:cli` build: about 10–11 minutes stale, about 5 fresh.
  - **The confirming experiment** is to change `prefix-key` (or add `key:`)
    on a throwaway branch. The first run saves and the second should compile
    about 0. To see cargo's own reason for a rebuild, set
    `CARGO_LOG=cargo::core::compiler::fingerprint=info`.
- **mise-action cache:**
  - Keyed on `mise.toml` and `mise.lock`, which hold every task definition,
    so any task edit invalidates about 20 caches.
  - Saved straight after `mise install`, so later installs are never cached:
    rust components (6–10 s) and the nightly toolchain (about 25 s).
  - E2E and visual regression do not route `RUSTUP_HOME`, so they download
    the toolchain on every run.
  - Hit rate 180/180.
- **Not cached at all**: the uv cache (2–6 s), `~/.npm` and `node_modules`
  (6–14 s), Playwright browsers (35–41 s), and the npm ci inside the visual
  regression container.
- **design-automation trees**: cached, and hit.
- **Storage**: 270.7 GB in 359 entries, against a 250 GB limit with 7-day
  retention.
  - PR refs hold 213 GB and `main` 57 GB.
  - The largest prefixes are rust-test-unit-Linux (53.5 GB),
    rust-test-integration-Linux (45.5), rust-test-integration-Darwin (36.3)
    and rust-test-unit-Darwin (27.9).
  - A PR that changes the lockfile saves 15–20 GB.
- **Hit rates over 12 PR runs (180 jobs)**:
  - rust-cache had 131 full matches and 1 partial.
  - **Dependencies were effectively reused only on one stacked branch
    family** (PP-998/PP-1002). Everything based on `main` rebuilt.
- **`pup:check`** rebuilds about 125 crates on nightly in every run, whatever
  the cache. This is not part of the regression.

### 5. Cost against value of the expensive suites

Sources: three months of `Main` runs (1,233 runs, 478 failures, 736 failed
job logs classified), in `ci-research/suite-value.md`. One caveat applies
throughout. mise fails fast, which kills sibling tasks, and `release-guard`
never reached its summary in a failed integration job. So "0 catches" means
the suite never failed alone; a lasting regression would have surfaced as
the only failure on a later run, and none did.

| Suite | PR cost | Real catches (3 months) | Flaky | Assessment |
|---|---|---|---|---|
| `release-guard` (both OS) | +8–11 min ubuntu, +8–16 min macOS wall time; **critical path of every PR** | 0 | 0 | A meta-guard. The real scan `_assert_no_test_loopback` runs on every shipped artefact in prerelease. It proved its worth once, when built in #170 (the strip/LTO byte scan was blind). Since #277 it is the only PR check of release-only vergen stamping. Fidelity to the release profile is what makes it meaningful. |
| macOS unit leg | +8.6 min over ubuntu; 1 of 5 macOS slots | About 2 genuine macOS-only episodes | About 60 of 75 macOS-only failures (Vitest RPC timeout, `fetch_doi`/`arxiv_pacing` timing, recompile guard) | Insurance value: the user platform, bash 3.2, cfg code |
| macOS integration leg | +12.7 min over ubuntu; critical path | 0 genuine macOS-only | About 19 (17 design-automation ARIA/screenshot flakes) | Lowest value per minute. Without release-guard it takes 8.5–17 min. |
| E2E (both) | 4.5 / 6.9 min, not critical | 0 confirmed; 3 timing-like test failures | 38 infra (Playwright install) | Cheap and off the critical path |
| Visual regression | 5.3 min, not critical | 0 pixel diffs | 0 | Latent value |
| `skill-invocation` | 3–7.5 min; next ubuntu critical item after release-guard | 0 (its static sibling caught 10) | 0 | High consequence, low frequency |
| `conformance` | 1.5–5.5 min | 0 (the unit-level goldens caught 29) | 0 | Not platform-dependent |
| `test:integration:tasks` | 1–5 min | 0 | 0 | Low |
| `test:unit:tasks` | 2–6 min, not critical | About 45 real, 5 ubuntu-only real | About 16 ubuntu (`test_build_runner` reap) | High value |
| `check-architecture` | 3.6 min | 21, all genuine | 0 | High value |
| `check-attribution` | 1.3 min | 20 real drift, plus 23 duplicated stale-lockfile | 0 | High value |
| `check-docs` | 1.3 min | 69 npm-audit (time-driven), 0 build or link | 5 infra | Audit is time-driven |
| `deny:check` + `test:integration:deny` | 0.5 + 1–2 min | 127, mostly new advisories and a review-by-date time bomb | 0 | Real but time-driven, and triplicated |
| Evals | none in CI | — | — | Model evals are excluded on purpose (ADR-0055). Only model-free contract lanes run. |

**Platform asymmetry** (failed runs, attempt 1):

| Lane | macOS only | ubuntu only | Both |
|---|---|---|---|
| Unit | 75 | 53 | 47 |
| Integration | 24 | 32 | 42 |
| E2E | 1 | 32 | 7 |

PR #240 counted "13 failures across 10 branches that Linux didn't catch"
over 5–17 November. This classification finds most macOS-only failures were
flakes. The two counts measure different things; neither shows macOS
coverage is worthless. Both the bash 3.2 floor and the cfg-gated code are
genuine macOS-only surfaces.

**Flakes and time-driven policy checks dominate red PRs.** Re-runs and red
runs unrelated to the change cost far more PR wall time than any single
suite. The flakes are:

- the Vitest `onTaskUpdate` timeout
- `fetch_doi`/`arxiv_pacing` timing
- the design-automation ARIA snapshot
- the research lexer-differential control
- the `test_build_runner` reap
- the entrypoint cold cache
- the Playwright install

The time-driven checks (npm audit, RUSTSEC, review-by dates) failed about
200 jobs.

### 6. Measurement and fast experiments

**What exists:**

- `measure:build` and `measure:compare-builds` (`tasks/measure.py:3705-3772`,
  `tasks/shared/build_measurement/`):
  - Local and macOS-only. Never runs in CI; a guard test keeps it out of
    `check` and `default`.
  - Times `mise run default`, or isolated tasks. Records follow a frozen
    pydantic schema v1 (`measured_build.py:239-255`): per-task durations
    from mise's `Finished in`, cargo unit counts, lock waits, nextest
    phases, queueing delay, and host and conditions.
  - The noise rule: a change is "within noise" when the median falls inside
    the previous record's min–max (`comparison.py:150-157`). There is no
    significance test.
- `test:integration:measure` smoke-checks the dispatch-latency harness. It is
  not a build measurement.
- **CI logs already carry prefixed `[task] Finished in Ns` lines with ISO
  timestamps.** The parsers in `tasks/shared/build_measurement/timeline.py`
  (task prefix, `Finished in`, cargo units, nextest phase) fit them
  directly. `GET /actions/jobs/{id}` gives step timings.
  `gh api …/jobs/{id}/logs` refuses output containing escape sequences;
  `gh run view --log --job` works.
- **Nothing in the repo pulls CI timings today.** PP-953 and PP-1014 took
  their figures by hand.

**Extending it to CI.** An offline command, for example
`measure:ci-run <run-id>` with `measure:compare-ci <baseline> <candidate>`,
could reuse the timeline and comparison code with a CI record variant (schema
v2). It would hold:

- queue, step and task timings per job
- runner CPU count
- cache key and hit state, and third-party `Compiling` counts
- the critical path

It costs no CI minutes and changes no workflow. Two cheap in-workflow
additions would sharpen it:

- run `host:cpu-counts` in every job
- write a per-job step summary or JSON artefact

**Noise.**

- ubuntu's IQR has been 32.8% (PP-956).
- The macOS 3/5 CPU split is bimodal, so comparisons must be **stratified by
  runner CPU count**. Per-task timings and unit counts are less noisy than
  job wall time.
- The established method for a contaminated window is PP-956's **paired
  comparison**: two draft PRs from the same `main` commit, with and without
  the change, each re-run about 10 times.

**Ways to run a targeted pipeline:**

- **A branch-only workflow file**, for example
  `on: push: branches: [ci-experiment/**]`. It runs from the branch with no
  merge, can hold only the jobs under test, and can use a repetitions matrix.
  This is the fastest loop.
- **A same-repo draft PR**: the full pipeline, with secrets. Each new push
  cancels the previous run.
- **`gh run rerun [--job]`**: gives n samples on the same SHA, but against a
  warmer cache.
- **`workflow_dispatch` with inputs**: needs the workflow on the default
  branch first, and that merge triggers a prerelease. After it,
  `gh workflow run --ref <branch>` runs the branch's version.
- **Path filters at workflow level** leave the required `CI passed` pending,
  so use job-level `if:` instead.
- **`act`**: Linux only and not representative; useful only for checking
  workflow logic.

### 7. Constraints on an autonomous agent

**The environment:**

- jj workspace `build-system`. Pushes go through `jj git push` over SSH.
- The git-guard blocks `git` VCS subcommands and suggests jj equivalents;
  `gh` and `rtk` commands pass (`cli/vcs/src/guard.rs:20-38`).
- The gh token has scopes `repo, read:org, gist, admin:public_key` and **no
  `workflow` scope**. Pushing workflow changes over SSH works; writing them
  through the API or HTTPS does not.
- The user is a repo admin.

**Conventions**: PR titles are `[PP-NNN] summary` and branches are
`PP-NNN-slug`. The PR description is `meta/prs/<n>-description.md`, as its
own commit at the branch tip (`raise-pr`).

**Must never happen**: pushing to `main`, merging, approving the `release`
environment. Every push to `main` automatically signs, tags and publishes a
prerelease.

**Secrets**: the releaser App key and the signing key are **repo-level, not
scoped to an environment**. Any same-repo branch or PR run can read them,
though fork PRs cannot. So an experiment workflow that copies the release
jobs would run `prerelease` from an experiment branch: signing, tagging and
publishing.

**Shared capacity**: experiments compete with real PRs for 5 macOS and 20
total job slots. Their caches add to a store already over its limit and
would evict `main`'s entries. Deleting caches is a write and needs approval.
Everything is public: branches, logs and step summaries.

## Code References

- `.github/workflows/main.yml:3-17`: triggers and concurrency
- `.github/workflows/main.yml:49-56, 96-108, 155-158`: rust-cache stanzas,
  with `workspaces: cli` and `cli -> target/release-guard`
- `.github/workflows/main.yml:110-117`: design-automation tree cache
- `.github/workflows/main.yml:492-515`: the `CI passed` gate
- `.github/workflows/main.yml:624-748`: prerelease job (needs, lock, token
  refresh)
- `.github/workflows/main.yml:780-927`: release job, with two prepares
- `mise.toml:289-355`: `test:unit` leaves, including `wait_for` at `:300`
- `mise.toml:357-569`: `test:integration` leaves and roll-up
- `mise.toml:887-890`, `tasks/host.py:15-30`: `host:cpu-counts`
- `tasks/test/cli.py:58-60, 87-188, 281-436`: instrumented `test:unit:cli`,
  shared fixtures, recompile guard
- `tasks/test/integration.py:116-125`: release-guard and skill-invocation
  leaves
- `tests/integration/release_guard/test_release_guard.py:30-166`: two
  release builds plus a release check, in their own target dir
- `tasks/build.py:362-442`: `server_cross_compile`, `cli_fixture_size_check`,
  `cli_cross_compile` (whole workspace per target)
- `tasks/release.py:186-202`: prerelease prepare sequence
- `tasks/git.py:42-97`: finalise pushes without pulling (the race)
- `tasks/shared/targets.py:8-13`: release triples
- `cli/Cargo.toml:300-314`: release profile (strip, thin LTO) and dev
  profile overrides
- `cli/.config/nextest.toml`: nextest priorities and test groups
- `tasks/shared/build_measurement/timeline.py:20`: the `Finished in` parser
- `tasks/shared/build_measurement/build_runner.py:23-31`:
  `MISE_TASK_TIMINGS` handling
- `cli/vcs/src/guard.rs:20-38`: git-guard

## Architecture Insights

- **CI is about 15 independent jobs that share nothing but caches.** Each
  Rust job rebuilds its own slice of one dependency graph under a different
  profile or feature set. In total CI compiles the cli dependency graph in
  about 8 configurations per PR:

  | Configuration | Count |
  |---|---|
  | debug with test-loopback | 1 |
  | visualiser debug (dev-frontend and embed) | 2 |
  | instrumented | 1 |
  | clippy | 2 |
  | release in two target dirs | 2 |
  | nightly | 1 |

  That is multiplied by OS. The release cross-compile shares none of it.
- **The pipeline has two separate "slow" problems with different shapes:**
  - **The PR path is bound by parallel width and runner supply.** macOS has
    5 slots, there are 20 slots in total, and the 3/5 CPU lottery decides
    much of the result. The longest single task sets the pace.
  - **The prerelease path is bound by serial work.** It re-runs the whole
    gate, then compiles four targets sequentially on one 3-CPU runner, then
    uploads assets.
- **Caches are keyed in ways that hide staleness.** rust-cache does not see
  profile changes. The mise cache churns on any task edit. PR-scoped saves
  overflow the store.
- **Gates are guarded by tests** (`tests/unit/tasks/test_workflows.py`):
  every blocking job must feed `CI passed`, the nightly lane stays isolated,
  and more. Any restructuring of the workflow must update those invariants.
  They are also the right place to pin new ones, such as "no experiment
  workflow contains release jobs".
- **`default` mirrors CI** (ADR-0050, PP-953). Changes to shared task
  definitions speed up both. CI-only restructuring, such as sharding jobs or
  passing artefacts between jobs, falls outside that mirror and has to be
  kept coherent with it (PP-961).

## Historical Context

- `meta/research/codebase/2026-10-28-full-build-duration-contention-and-slowness.md`
  is the source research for PP-953. It ruled out raising mise `jobs` and
  per-task target dirs, which recompile the shared graph. It ruled out
  nextest's process-per-test model as an overhead. It deferred the CI Linux
  legs, `test:e2e:visualiser:docker` and `cargo build --timings`.
- `meta/prs/240-description.md` (#240, cut CI contention) records:
  - Free plan: 20 concurrent jobs, 5 macOS.
  - In November, macOS PR jobs waited a median of 5 minutes and 42 at p90,
    and open-to-green took a median of 34 minutes (88 at p90).
  - It dropped the `edited` trigger, added cancel-in-progress and the
    `CI passed` gate, and moved the measure harness to `main` only.
  - **It rejected** running macOS on `main` only, and running macOS only
    after Linux passed.
- `meta/work/PP-953-…`: epic. Local target met (315.1 s → 189.6 s); the CI
  target was not, and moved to PP-1014. "Keep every gate."
- `meta/work/PP-958-cut-rust-compile-cost.md` and `meta/prs/292-description.md`
  merged the debug builds and adopted `line-tables-only`. The CI before/after
  check in its testing section was never done. That change is the trigger
  for the stale cache.
- `meta/prs/291-description.md` (#291): when `Cargo.lock` changes,
  rust-cache restores `main`'s cache, and the recompile guard fails. Fixed by
  `_settled_build`. It is precedent for fingerprint diagnostics.
- `meta/plans/2026-07-02-PP-183-rust-toolchain-guard-rails.md`:
  `RUSTUP_HOME` is routed and the mise `cache_key_prefix` is per job, against
  a toolchain race. Nightly is isolated to check-architecture.
- `meta/work/PP-747-…`, `meta/prs/170-description.md` and
  `meta/plans/2026-10-19-PP-747-…`: why release-guard exists. Its CI caching
  design (a stable target dir plus a rust-cache entry) was meant to keep
  warm runs to relinking.
- `meta/work/PP-956-…`, `meta/prs/232-description.md` and `241`: the CI
  comparison method (the 5% rule, before/after windows, paired draft PRs),
  and runner facts (ubuntu 4 vCPU / 2 physical cores; macOS 3 or 5 CPUs).
- `meta/work/PP-960-…` and
  `meta/research/codebase/2026-10-30-PP-960-build-performance-measurement-harness.md`:
  harness design and record format.
- `meta/work/PP-130-…`: visual regression runs only in Linux Docker, with
  tolerances that must not be loosened.
- `meta/work/PP-738-…` and `PP-778-…`: when the design-automation lane ran
  in no build, six defects accumulated. This is evidence against removing
  lanes outright.
- `meta/decisions/ADR-0049-bash-3.2-compatibility-floor.md`: why the shell
  suites run on macOS. ADR-0050 covers mise + invoke and "default mirrors
  CI". ADR-0055 covers why model evals stay out of CI.
- `meta/research/issues/2026-06-14-release-concurrency-group-blocks-prereleases.md`:
  the release-lock and approval-gate split.
- `meta/work/PP-961-make-default-mirror-ci.md` (draft) adds CI-only tasks to
  `default`.

**Tried or rejected before; do not re-propose blindly:**

- macOS on `main` only, or macOS after Linux
- dropping gates or coverage
- bare `--no-clean` coverage, which inflated coverage by 12 points
- raising mise `jobs`
- per-task target dirs
- an uncached per-session release-guard target dir
- fewer Vitest workers or patching its timeout
- Playwright retries
- Spotlight exclusions

**Never tried**: sccache, rust-cache `shared-key`/`cache-targets` tuning,
caching `node_modules` or Playwright, splitting jobs, a CI timing harness,
and test-result reuse.

## Related Research

- `meta/research/codebase/2026-10-28-full-build-duration-contention-and-slowness.md`
- `meta/research/codebase/2026-10-30-PP-960-build-performance-measurement-harness.md`
- `meta/research/codebase/2026-11-13-PP-955-remove-repeated-work-from-the-rust-test-lanes.md`
- `meta/research/codebase/2026-11-15-PP-956-parallelise-the-serial-test-suites.md`
- `meta/research/codebase/2026-12-06-PP-958-cut-rust-compile-cost.md`
- `meta/research/codebase/2026-12-16-PP-962-measure-and-cite-the-macos-host-settings-effect.md`

## Candidate improvements, ranked

Ranking takes the saving on the PR or prerelease critical path, divides it
by effort, and discounts it by the risk to confidence. Savings are
estimates against today's medians unless marked as measured. "Gate change"
marks items that move or alter a check, which need the user's decision.

| # | Candidate | Expected saving | Confidence | Effort | Risk to confidence | Depends on |
|---|---|---|---|---|---|---|
| 1 | **Make the cargo cache self-correcting.** Put `[profile.*]` where rust-cache hashes it (`cli/.cargo/config.toml`), or add a `key:` over the profile sections. Purge the stale `main` entries once. Add a CI guard: a full match that recompiles third-party crates fails or warns (PP-1014's criterion). | PR: 1.5–3.5 min ubuntu, 5–9 min macOS on `build:cli:dev` and the unit cli build. About 1–1.5 min on check-cli, server, E2E and visual regression. Not yet the integration critical path. | High (mechanism proven; natural experiment) | S | None | — |
| 2 | **Fix prerelease finalise's race with `main`** (pull or rebase and retry before pushing). | Avoids losing a whole about 100-min prerelease in about 1 of 4 cases | High | S | None | — |
| 3 | **Redesign release-guard so it does not do two LTO release builds per PR.** Options: (a) make it visible first, with cargo output, `--timings` and unit counts; (b) a minimal canary crate under the same release profile and marker mechanism, which proves the scan survives strip and LTO, plus a cheap per-package `cargo check --release` for each `compile_error!`; (c) share one release target dir with fixture-size, so one release graph is built, not two; (d) its own job, in parallel. Moving it to `main` and nightly is a gate change. | PR: 8–11 min ubuntu, 8–16 min macOS. It **is** the integration critical path. | High on the saving; medium on design (b) keeping confidence | M | Low with (b) plus the real scan in prerelease; (c) none | 1 (warm release graph), E1 |
| 4 | **Parallelise the prerelease cross-compile** across runners: musl targets on ubuntu with zigbuild, darwin targets on macOS, then a gather, sign, attest and finalise job holding the lock. **Build only the shipped binaries** (`--bin …`), not the whole workspace per target. | Prerelease execution: about 95 → about 20–30 min | Medium-high (musl via zigbuild on Linux is standard; the darwin SDK stays on macOS) | M | None, if artefact gates (magic bytes, static ELF, marker scan, pins) run unchanged on the gathered set | — |
| 5 | **Start the release compile at merge, overlapped with the test gate.** Only sign and publish need the gate. This needs the version known up front, or the version decoupled from the compile (see 13). | Merge to prerelease: removes min(gate, build) from the serial path, about 20–26 min | Medium | M–L | None | 4, 13 |
| 6 | **Don't re-run the gate on `main` when the merged tree equals a tree that passed on the PR.** Use a tree-hash lookup of a green PR run, or adopt a merge queue, which tests the exact merge result once. | Merge to prerelease: about 26 min → about 1 min when the tree matches | Medium (depends on merge strategy; strict is off today) | M | Low if exact tree equality; otherwise run everything | — |
| 7 | **Shard the integration job** on ubuntu (for example Rust-heavy, bootstrap, Python), and on macOS within the slot budget. | ubuntu integration after 3: about 8–9 → about 4–5 min. Adds about 1.5–2 min setup per shard. | Medium | M | None | 1, 3, 10 |
| 8 | **Parallelise the serial suites now on the critical path**: `skill-invocation` (122 sequential bootstrap calls), `conformance`, `entrypoint`, `test:integration:tasks`, `test:unit:tasks`, with xdist or thread pools. | 2–5 min on lanes that become critical after 3 | Medium (PP-956 precedent; flakes surfaced before) | S–M each | None (may expose flakes) | 3 |
| 9 | **Cut the unit lane's instrumented build.** Fewer test binaries (494 link steps; merge each crate's `tests/*.rs` into one binary), a faster linker on Linux (mold or lld), and `test:unit:frontend` no longer waiting for the cli. Coverage on ubuntu only, with macOS running plain nextest, is a gate change (PP-955 requires both). | 2–5 min ubuntu, 4–8 min macOS | Medium | M–L | None, except the coverage option | 1 |
| 10 | **Fix the recurring flakes, and move time-driven policy checks to a schedule plus `main`.** Flakes: Vitest RPC, `fetch_doi`/`arxiv_pacing`, design-automation ARIA, lexer-differential control, `test_build_runner` reap, entrypoint cold cache, Playwright install. Policy checks: npm audit, RUSTSEC, review-by dates; moving them is a gate change. | Fewer re-runs. About 200 red PR jobs in 3 months were unrelated to the change. | High | M (many small items) | None for flakes; low for the schedule (finds advisories within a day) | — |
| 11 | **Cache hygiene.** Limit PR saves (rust-cache `save-if` on `main`, or only when `Cargo.lock` differs). Share keys where builds coincide. Drop the redundant `release-guard` workspace entry. | Stops eviction of `main`'s warm entries; indirect but needed for 1 to last | Medium | S | Lockfile-changing PRs may rebuild dependencies on every push | 1 |
| 12 | **Cache what is downloaded on every run**: Playwright browsers, `~/.npm`, uv. Route `RUSTUP_HOME` in E2E and visual regression. Key the mise cache on tool pins, not the whole `mise.toml`. | 0.5–1.5 min per affected job | High | S | None | — |
| 13 | **Decouple the version stamp from compilation** (for example, inject it into a leaf crate or at link time), so a version bump does not recompile every workspace crate. The release job could then reuse a prerelease build, not do two full prepares. | Prerelease about 50 crates and all LTO links per target. Release: about 3–4 h → about the prerelease time. | Low-medium (design work) | L | Must keep the launcher's version and commit assertions | — |
| 14 | **Consolidate the seven sub-2-minute check jobs** into one or two jobs with separate steps. | Less queueing under batch load: 20-slot limit, 15 jobs per PR. About 30–60 s of setup per removed job. | Medium | S | None (keep separate steps; `CI passed` and `test_workflows.py` updated) | — |
| 15 | **Experiment with macOS runner labels and sizes**: which label gets 5 CPUs, or variance by time of day. | Potentially 15+ min on macOS integration | Low (GitHub's assignment is opaque) | S (experiment) | None while staying arm64 | E-loop |
| 16 | **Input-hash result reuse and test selection** (Bazel-like): skip a suite whose declared inputs match a green run, with the full run always on `main` and nightly. **Required for the 3–5 min target.** | Most PRs touch a fraction of inputs: likely most suites skipped | Medium on value, low on effort estimate | L (ADR-worthy) | Undeclared inputs cause false skips; mitigated by full `main` and nightly runs and an audit | 7, measurement tool |
| 17 | **Build once, then fan out**: build the debug cli and server binaries once in an ubuntu build job and pass them as artefacts to integration shards, E2E and visual regression. Or use a compile cache (sccache, GitHub Actions or paid backend). | Removes 4–6 duplicate debug builds; adds a serial build step of about 3–4 min | Medium | M | None | 1, 7 |
| 18 | **Upload less at finalise**: parallel asset uploads, or publish the pinned runtime tarballs once per pin, not per prerelease. Per-pin publishing is a distribution design change. | Prerelease: 7–9 min → about 1–3 min | Medium | M | None | — |
| 19 | **macOS work budget per PR.** Keep every suite on macOS, but run only the platform-sensitive subset on macOS PRs (bootstrap and shell, cfg-gated Rust, research 3.2), and the full macOS set on `main` and nightly. **Gate change**: #240 rejected "macOS on `main` only"; this is the narrower form. | macOS integration about 30 → about 8–10 min; frees macOS slots | Medium | M | Low to moderate. The value data shows 0 genuine macOS-only integration catches in 3 months. | 3 |

**What the targets look like:**

- **Under 12–15 min for every required check** looks reachable with 1, 3,
  7, 8, 10, 12 and 14. Today's median is 37–48 min.
- **Under 10 min** additionally needs 9, 17 and some of 19.
- **3–5 min** needs 16, so that suites are mostly skipped on a typical PR.
  It also needs compiles mostly off the PR path (17, or a compile cache),
  under a macOS budget of 5 slots × a few minutes per run.
- **Merge to prerelease under 15–20 min** needs:
  - 6 (or a much faster gate)
  - 4 with a warm cache
  - 2
  - 18
  - ideally 5 and 13
- **Release under 10–15 min** follows from 13 plus 4.

## Measurement and experiment approach

1. **E0, a baseline tool, built first.** An offline `measure:ci-run`
   and `measure:compare-ci` pair that reuses `timeline.py` and
   `comparison.py`. Per run it records:
   - per job: queue and execution time, steps, and runner CPU count
   - per task: durations and third-party `Compiling` counts
   - rust-cache key and hit state
   - the critical path

   Records are stratified by runner CPU count and OS. Add
   `host:cpu-counts` and a per-job JSON summary artefact to every job.
2. **E1, experiments that confirm a cause before changing code:**
   - **Cache key bump**: two runs, expecting about 0 third-party compiles on
     the second.
   - **release-guard with cargo output and `--timings`**: shows which units
     rebuild, whether the release graph in `target/release-guard` is
     restored warm, and how much is LTO.
   - **One prerelease `cargo zigbuild` with `--timings`**, on a branch-only
     workflow that runs **only the compile** (no sign, attest or finalise).
3. **The experiment harness:**
   - A workflow on `ci-experiment/**` holding only the jobs under test.
   - A `rep` matrix for n samples per arm.
   - A distinct rust-cache `prefix-key` with `save-if` limited to a seeding
     run, so experiments neither evict nor reuse `main`'s cache.
   - Paired arms from the same base commit.
   - Pin it with a test in `test_workflows.py` that no experiment workflow
     contains release jobs or references release secrets.
4. **Decision rule:**
   - Compare medians within a runner-size stratum. Require the candidate's
     median below the baseline's min on n ≥ 5 per arm (ubuntu's IQR is about
     33%). Otherwise use per-task timings, which are less noisy.
   - Keep PP-956's 5% rule for regressions.
   - **Gate inventory check**: per-lane test counts (the `counts.txt`
     approach from the PP-953 close-out) must not fall unless a gate change
     was approved.

## Proposed shape of the iterative improvement loop

The epic's freeform task would run as a loop.

1. **Measure.** Pull the last N PR runs and M `main` runs with the CI tool.
   Compute:
   - the critical path for PR "CI passed", and for merge to prerelease
   - the top contributors (task × OS × runner size)
   - queue against execution
   - cache-hit health
   - flake rate
2. **Pick.** Take the highest expected saving on the critical path per unit
   of effort, from the ranked list or from new evidence. Write a one-line
   hypothesis with a predicted saving and a falsifier, in a ledger, for
   example `meta/notes/` or a work-item log.
3. **Test.** Push an `ci-experiment/<slug>` branch that runs the smallest job
   subset showing the effect, with repetitions. Keep macOS arms to at most
   2 concurrent jobs, so real PRs keep their slots. Prefer ubuntu proxies
   when the mechanism is platform-neutral.
4. **Decide.** If the decision rule passes and the gate inventory is
   unchanged:
   - Open a normal `PP-NNN-…` branch and PR with the change and its measured
     effect.
   - Never merge; the user merges.
   - After the merge, re-measure on the next 8 runs and record the result
     against the prediction.

   If the rule fails, record the result and move on.
5. **Guardrails:**
   - Never push `main`, merge, approve environments or touch release jobs or
     secrets.
   - No gate change without explicit user approval. Gate changes are
     proposed in the ledger, not made.
   - Cache writes are limited to experiment prefixes. Purging caches needs
     approval.
   - A daily experiment budget, for example at most X runs and at most Y
     macOS job-hours.
   - `mise run` must be green locally before any PR.
6. **Stopping rules.** Stop and report when any of these holds:
   - the targets hold over 8 consecutive runs
   - three consecutive hypotheses fall within noise
   - the next candidate needs a gate change, paid capacity or an ADR-level
     design decision (for example 16)
   - the budget for the period is spent

**Prerequisites before an agent iterates freely:**

- Scope the release secrets to the `release` environment, or a new
  `prerelease` environment restricted to `main`.
- Add the workflow guard test.
- Build E0.

## Open Questions

1. **Gate changes.** Which of these may be proposed?
   - release-guard on `main` and nightly only, against a cheaper canary
     design
   - coverage on ubuntu only
   - a platform-sensitive macOS subset on PRs, with the full macOS set on
     `main` and nightly
   - time-driven policy checks (npm audit, RUSTSEC, review-by dates) on a
     schedule
   - path or input filtering for the suites with no catches

   PP-1014 currently says "keep every gate"; the user's framing allows
   replacement.
2. **The 3–5 min PR target.** Accept a staged target? For example:
   - about 12 min, from tuning
   - about 8 min, from restructuring
   - 3–5 min, which depends on input-hash result reuse (16)

   Is result reuse with a full run on `main` acceptable for confidence?
3. **Merge strategy.** Squash or merge commit? Would the user enable a merge
   queue, or require PRs to be up to date, so that 6 can reuse the PR's
   results exactly?
4. **Versioning.** Can the version stamp be decoupled from compilation (13),
   and can the post-stable prerelease reuse the stable build? Can the pinned
   runtime tarballs be published once per pin, not per prerelease (18)?
5. **Why macOS for the cross-compile?** Is anything other than the Apple
   SDK forcing it? Could `x86_64-apple-darwin` be built on the arm64 runner
   in parallel with `aarch64-apple-darwin`?
6. **Agent safety.** Will the user move the release secrets into
   environments before an agent runs freely? What experiment budget applies
   (runs per day, macOS job-hours)? May the agent delete its own experiment
   caches, or the stale `main` entries?
7. **The 3- versus 5-CPU macOS split.** Is it tied to the image, the region
   or the time? Should targets be judged within a runner-size stratum (the
   median over a mixed population moves with the lottery)?
8. **Paid caching.** At what price would a remote compile or result cache be
   acceptable, given that the store is already over 250 GB?

## Appendix: Reference runs

The runs behind the research's headline figures, so that they can be
re-derived from the GitHub API and used to check the CI timing tool. All are
`Main` workflow runs in `atomicinnovation/accelerator`. Durations are
execution time from a job's `started_at` to its `completed_at`, or a mise
`Finished in` line where stated; counts are exact.

**Log retention.** GitHub keeps a public repository's logs for 90 days.
The December runs' logs expire around early to mid-March 2027, and the
November prerelease failures' around mid-February 2027; the oldest logs
behind the window figures at the end have already gone. CPU counts, task
times, crate counts and failure messages come only from logs, so they must
be read, or archived under `meta/`, before then.

### Pull-request runs (15–16 December)

Ten complete attempt-1 runs, each with 15 jobs before `CI passed`, 3 of them
macOS:

| Run | Wall to `CI passed` (min) | Batched |
|---|---|---|
| 49538319951 | 88.8 | yes |
| 49563456236 | 37.4 | no |
| 49686152022 | 33.2 | yes |
| 49686152762 | 88.3 | yes |
| 49686152953 | 60.4 | yes |
| 49686153455 | 58.3 | yes |
| 49686154146 | 80.8 | yes |
| 49722960117 | 36.8 | no (failed; every job ran) |
| 49756386066 | 21.0 | no |
| 49881498629 | 38.6 | no |

- Median wall to `CI passed`: 48.5 min over the ten; 37.1 over the four not
  batched.
- Jobs per run before `CI passed`: 15, of which 3 run on macOS.

macOS integration jobs by runner size, the ten runs above plus the macOS
re-runs 49655686661 (attempt 4) and 49856472226 (attempt 2). CPU count is
`logical CPUs (psutil)` from `host:cpu-counts`:

| CPUs | Job (run) and minutes | Median (min) |
|---|---|---|
| 3 | 152522601823 (49538319951) 30.8; 152609196479 (49563456236) 32.3; 153048412930 (49686152762) 30.0; 153049364477 (49686152953) 26.7; 153049584536 (49686153455) 30.5; 153048107417 (49686154146) 26.6; 153170869376 (49722960117) 36.1; 153718138276 (49881498629) 33.3 | 30.7 |
| 5 | 153018375353 (49655686661) 12.5; 153047853744 (49686152022) 11.7; 153280419444 (49756386066) 11.2; 153652415819 (49856472226) 12.4 | 12.1 |

`test:integration:release-guard` `Finished in` over the same twelve
integration attempts: ubuntu 885–1244 s, macOS on 3 CPUs 1452–1972 s, macOS
on 5 CPUs 592–679 s.

### Third-party crates compiled on a full cache match

Counts of `Compiling` lines for crates outside the `cli/` workspace, per
task. Run 49881498629 restored the stale `main` keys `0a1b5451` and
`b9c20090`; run 49756386066 restored the fresh PR-scoped keys `575ec737` and
`0ee202c6`. Both restored with `full match: true`.

| Job: task | 49881498629 (stale) | 49756386066 (fresh) |
|---|---|---|
| Unit ubuntu: `test:unit:cli` / `test:unit:visualiser` | 385 / 243 | 0 / 4 |
| Unit macOS: `test:unit:cli` / `test:unit:visualiser` | 393 / 240 | 0 / 4 |
| Integration ubuntu: `build:cli:dev` / `build:server:dev` / `test:integration:visualiser` | 260 / 166 / 42 | 0 / 0 / 0 |
| Integration macOS: the same three tasks | 268 / 163 / 42 | 0 / 0 / 0 |
| E2E macOS and visual regression: `build:server:dev` | 163 and 166 | 0 and 0 |
| Check cli: `lint:cli:check` | 118 | 1 |
| Check visualiser server: `lint:server:check` | 78 | 1 |
| Check architecture: `pup:check` | 125 | 125 |

### Merge to prerelease (5–16 December)

The last 8 successful prereleases. Minutes from the run's `created_at`,
except the prerelease job's execution:

| Run | Prerelease job | Gate done | Prerelease execution | `Prepare prerelease` | `Finalise prerelease` | Total |
|---|---|---|---|---|---|---|
| 49681181761 | 153044823550 | 25.8 | 112.9 | 101.8 | 8.8 | 138.7 |
| 48971018390 | 150627890061 | 21.9 | 97.2 | 87.3 | 7.2 | 138.3 |
| 48501144593 | 149014168829 | 35.2 | 104.4 | 93.5 | 8.7 | 231.1 |
| 48501100598 | 149009682350 | 27.2 | 94.6 | 81.7 | 8.4 | 121.9 |
| 48438126905 | 148798252858 | 30.7 | 108.7 | 98.0 | 7.7 | 143.1 |
| 48289911300 | 148275601253 | 36.2 | 49.9 | 39.0 | 8.7 | 86.2 |
| 47709790479 | 146281823459 | 28.8 | 92.6 | 82.0 | 8.3 | 121.5 |
| 47553420469 | 145785349776 | 23.3 | 121.6 | 111.2 | 7.5 | 145.0 |

- Medians: gate 28.0, prerelease execution 100.8, `Prepare prerelease`
  90.4, total 138.5 (about 2h19m).
- Run 48501144593's total includes 91.5 minutes waiting for the release lock
  behind 48501100598.
- In job 153044823550 the cli cross-compile took 92.2 minutes for the four
  targets, and the `gh release` upload in finalise 8.6 minutes.

### Prerelease race (17 November to 16 December)

29 prereleases started in the window. 7 failed at `Finalise prerelease`
with `! [rejected] HEAD -> main (fetch first)`: 44266399827, 44268972172,
44280774763, 44494655048, 45032281846, 45080367948, 45086967982. Across the
29, the prerelease job's execution has a median of about 96 minutes.

### Figures defined by a window, not a run list

These come from every `Main` run created from 16 September to 16 December
2026 (1,233 runs, 478 of them failed). Their oldest logs have expired, so
they cannot be fully re-derived and are not accuracy references for the CI
timing tool:

- No failed job was attributed to `test:integration:release-guard`.
- Time-driven policy checks failed 196 jobs across pull-request and `main`
  runs: `deny:check` 75, `test:integration:deny` 52 and `docs:audit:check`
  69.
