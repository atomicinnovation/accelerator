---
type: "codebase-research"
id: "2026-12-20-slow-full-local-build-after-a-version-bump"
title: "Why a full local build took over 80 minutes on the PP-1000 branch"
date: "2026-12-20T17:30:26+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
relates_to: ["codebase-research:2026-10-28-full-build-duration-contention-and-slowness", "codebase-research:2026-12-06-PP-958-cut-rust-compile-cost", "codebase-research:2026-12-16-PP-962-measure-and-cite-the-macos-host-settings-effect"]
topic: "Why a full local build took over 80 minutes on the PP-1000 branch"
tags: ["research", "codebase", "build-system", "cargo", "build-time", "lock-contention", "version-stamp", "host-settings"]
revision: "4577fa7c3a936df939e83a8a91c7644b6b7a9c88"
repository: "accelerator"
last_updated: "2026-12-20T17:30:26+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Why a full local build took over 80 minutes on the PP-1000 branch

**Date**: 2026-12-20 17:30 UTC
**Author**: Toby Clemson
**Git Commit**: 4577fa7c3a936df939e83a8a91c7644b6b7a9c88
**Branch**: PP-1000-sources-rendering-in-the-visualiser
**Repository**: accelerator

## Research Question

Why does the full local build (`mise run`, the bare default task) take so long
on this branch? The goal is a work item that fixes it.

The evidence is two live runs on the same day, in the same workspace:

- Run 1 ended at 15:58 after `test:unit:tasks` failed. Its lanes were warm.
- Run 2 started at about 16:05 and was still running after 84 minutes.

## Summary

Run 2 was slow because three separate things happened together. The structure
of the task graph then turned each of them into a delay for every other lane.

1. **The trigger: a version bump reached the workspace in the middle of run 1.**
   At 15:51, an agent session in a sibling jj workspace ran `jj git fetch` and
   `jj rebase -b @ -d 'trunk()'`. Trunk's head is "Bump version to
   1.24.0-pre.130". The rebase rewrote ancestors that this branch shares, so
   this working copy moved from `pre.127` to `pre.130` without any action here.
   Every one of the 54 workspace crates takes its version from
   `[workspace.package]`, so all of them rebuilt in every compile
   configuration. Run 2 compiled or checked 267 units. Run 1 compiled 68.
2. **The amplifier: the host was short of CPU, and compiles stalled.**
   - A runaway Chrome renderer used about 5.6 cores for 2 hours 45 minutes.
   - Agent sessions were active in six sibling workspaces.
   - The load average was about 13.7 on 16 cores.
   - `rustc` processes sat in state `U` (uninterruptible wait) at 1–9 % CPU for
     minutes at a time, with free memory and modest disk I/O.

   One likely cause of the stalls is untested. The build ran under IntelliJ
   IDEA `com.jetbrains.intellij` 2026.3.2. The recorded Developer Tools
   exemption names the EAP build, `com.jetbrains.intellij-EAP`. Without the
   exemption, `syspolicyd` checks every newly linked build script and
   proc-macro library before it runs.
3. **The multiplier: one shared build lock serialises about ten cargo
   invocations.** Most Rust lanes build into `cli/target` and queue on its
   build directory lock. Three pytest lanes start their own `cargo build` there.
   `cargo test` keeps the lock for its whole compile. While compiles are fast,
   this only reorders work, as PP-958 found. When they are slow, each queued
   lane waits for the whole slow compile in front of it. `lint:cli:check` waited
   about 60 minutes and then checked 54 crates in a few minutes.

The recorded baselines on this host are about 190 s for a warm full build and
about 480 s for a cold one (`meta/measurements/build_2026-12-16T130914Z…` and
`build_2026-12-15T093201Z_engywook_cold_devtools.json`). The version bump alone
should cost about one cold build. The extra hour comes from items 2 and 3
together.

No open work item covers the local cost of a version bump. PP-1042 ("Decouple
the version stamp from compilation") has the right mechanism, but it targets CI
and the release pipeline.

## Detailed Findings

### 1. The version bump arrived through a rebase from another workspace

- **Source of the version.** `cli/Cargo.toml:61-62` (`[workspace.package]
  version`) is the version that all 54 members inherit (`cli/Cargo.toml:4-58`).
  `tasks/version.py:74-90` writes it, and only the release tasks call that code
  (`tasks/release.py:186-202`, `217-237`). It changes once per push to `main`,
  when the `prerelease` job commits "Bump version to X [skip ci]"
  (`.github/workflows/main.yml:924-959`, `tasks/git.py:91-97`).
- **How it reached this branch.** The jj operation log shows, at 15:51:08 to
  15:51:48, `jj git fetch`, then four `jj rebase -b @ -d 'trunk()'`
  operations, then `jj git push` of other bookmarks. They came from another
  workspace's session. This branch's ancestors now carry a committer time of
  15:51 (for example "Assemble every context's set presenters in a views
  crate"), and trunk is "Bump version to 1.24.0-pre.130".
- **Proof in the run logs.** In run 1, `lint:cli:check` checked
  `accelerator v1.24.0-pre.127` (`full.log:18362`). In run 2, every unit is
  `pre.130`. `cli/Cargo.lock` still said `pre.127` until a cargo run updated it.
  It is now committed as "Bring the lockfile's workspace version up to the
  manifest's".
- **Why every crate rebuilds.** Cargo folds each package's ID, which includes
  its version, into the unit hash. So a version bump gives every workspace
  unit a new hash, whether or not the crate reads `CARGO_PKG_VERSION`.
  Third-party dependencies are unaffected. The rebuild repeats in every compile
  configuration:
  - `cli/target/debug`, in its build, test and check units under several
    feature sets;
  - `cli/target/llvm-cov-target`;
  - `cli/target/release-guard`;
  - `cli/target/release`;
  - `cli/.pup`.

  PP-958 counts 13 configurations (`meta/work/PP-958-cut-rust-compile-cost.md`
  L426).
- **Units per lane in run 2.**

  | Lane | Units |
  |---|---|
  | pup | 54 |
  | lint:cli | 54 |
  | test:unit:cli | 53 |
  | test:unit:visualiser | 32 (two feature passes) |
  | build:cli:dev | 32 |
  | build:server:dev | 22 |
  | lint:server | 19 |

  In run 1, only pup (54) and lint:cli (14) compiled anything.
- **Other invalidation sources are small.**
  - `cli/launcher/build.rs` watches `.git/HEAD`, and stamps the time, only in
    release builds (`cli/launcher/build/version_stamp.rs:35-53`).
  - `cli/visualiser/server/build.rs` watches `frontend/dist` only for release
    builds with `embed-dist` (`build/frontend_dist.rs:36-45`).
  - No task sets RUSTFLAGS on a shared target directory. The rules in
    `tests/unit/tasks/rust_cache_rules.py:66-75` enforce this.

### 2. The host was short of CPU, and compiles stalled

All of these were observed at about 17:27, during run 2:

- **Load.** The load average was 13.74, 13.47 and 12.95. One Chrome renderer
  process had used about 562 % CPU for 2 hours 45 minutes, so the whole of
  run 2 ran on about 10 of the 16 cores.
- **Sibling sessions.** `jj workspace list` shows seven workspaces. At least one
  other agent session committed during the run (operations at 16:17, 17:26 and
  17:28). Each workspace has its own `cli/target`, so they compete for CPU and
  disk, not for the lock. `tasks/README.md` L911 says to "run nothing heavy in
  any other workspace" while measuring.
- **Stalled compiles.**
  - The only active `rustc` was in state `U` at 8.8 % CPU, while every cargo
    process was at 0 %.
  - Earlier, three `rustc` processes had run for 3½ minutes at 1–2 % CPU.
  - Memory was 95 % free, with no swap and no compressor use.
  - Disk I/O was about 3,000 operations per second at 12–19 MB/s.
  - The build processes had normal scheduling priority (PRI 31), so they were
    not throttled as background work.
- **The Developer Tools exemption (unverified).**
  - The process chain is `mise` → `zsh` → `claude` → `air-session` →
    IntelliJ IDEA, so IntelliJ IDEA is the responsible app.
  - Its bundle ID is `com.jetbrains.intellij`, version 2026.3.2.
  - PP-962 recorded the exempt set as Ghostty,
    `com.jetbrains.intellij-EAP`, PyCharm and RustRover
    (`meta/work/PP-962-…md` L100-106).
  - If the stable build is not in the Developer Tools list, `syspolicyd`
    checks each newly linked binary. PP-962's measurements show that without
    the exemption, a warm build takes about 361 s instead of about 190 s, and
    one priming run took 907 s.
  - A version bump relinks every build script and proc-macro library, so it
    is the worst case for this.

### 3. One shared build lock serialises the Rust lanes

From `tasks/shared/cargo.py:85-148`, `tasks/shared/paths.py:18-24` and the
lane-by-lane trace:

- **The lanes that share `cli/target` and its lock:**
  - `build:cli:dev`
  - `build:server:dev`
  - `lint:cli:check` (clippy, `--workspace --all-targets --all-features`)
  - `lint:server:check` (clippy, default features)
  - `test:unit:visualiser` (two `cargo test` passes)
  - `test:integration:visualiser`
  - `public-api:check`: 22 runs, one after another, of
    `cargo +nightly public-api`, with no `--target-dir`. Its log line "Blocking
    waiting for file lock on artifact directory" confirms that it uses
    `cli/target`.
- **The lanes with their own directory:** `test:unit:cli`
  (`cli/target/llvm-cov-target`), `test:integration:release-guard`
  (`cli/target/release-guard`) and `pup:check` (`cli/.pup`).
- **Pytest lanes that start cargo themselves**, outside `run_cargo`:
  - `test:integration:entrypoint` and `test:integration:skill-invocation` run
    the same `cargo build … --features accelerator/test-loopback,…` as
    `build:cli:dev`. These were observed running, 4 and 7 minutes old, at
    about 17:27. After `build:cli:dev` these builds only check freshness. A
    freshness check still needs the lock, so it waits behind any long compile.
  - `test:integration:tasks` builds `accelerator-verify` into `cli/target`
    (`tests/integration/tasks/test_github.py:702-705` →
    `tests/support/artefacts.py:81-104`). Its mise entry depends only on
    `deps:install:python` (`mise.toml:338-344`), so it starts at once and
    queues.
- **What the log shows.**
  - `lint:cli:check` started at log line 6031 and blocked at line 6176. Its
    first `Checking` line is at 19473, and it finished at 19539 (3,869 s).
  - `lint:server:check` blocked at line 13635 and started checking at 19540
    (4,120 s).
  - `test:unit:visualiser` blocked from line 4012 to line 14191, which is just
    after `build:cli:dev` finished. It then compiled for 19 m 02 s, blocked
    again, and recompiled for its second feature pass.
  - `public-api:check` blocked, then reported "Finished … in 68m 28s".
- **Earlier findings agree.** The research of 2026-10-28 (L379-384) and
  PP-958 (L423; plan L1742-1744) found the same lanes waiting the longest. With
  fast compiles, the worst recorded wait was 138–242 s for `public-api:check`
  in a cold run. Both concluded that the waits only reorder saturated work, and
  accepted them.

### 4. The slow and flaky Python lanes

- **`test:unit:tasks`** (6,879 tests in one process, no xdist,
  `tasks/test/unit.py:76-86`) took 246 s alone and 1,195 s in the full run. It
  is sensitive to load for these reasons:
  - Its child processes import the whole task tree (`tasks/__init__.py:1-27`).
  - `tests/unit/tasks/test_mise.py:563-586` runs 12 nested
    `pytest --collect-only` passes.
  - Many tests have real-time deadlines.
- **The two failures in run 1** came from load, not from code:
  - `test_runs.py::TestLiveRunIds::test_names_the_runs_whose_lock_is_held`
    gives its child 5 s to import the task tree and report
    (`tests/unit/tasks/shared/shared_fixtures/test_runs.py:35,67-70`).
  - `test_rust_cache_workflow.py` either calls `mise tasks --json` while a
    `mise run` is running (`tests/unit/tasks/mise_task_graph.py:16-29`), or
    scans `tasks/**/*.py` while `format:fix` may rewrite those files
    (`tests/unit/tasks/rust_cache_rules.py:452-469`).
  - Both passed when run alone: 48 of 48 tests, and 6,879 of 6,879 for the
    whole lane.

## Code References

- `cli/Cargo.toml:61-62`: the workspace version that every member inherits.
- `tasks/version.py:74-90`, `tasks/release.py:186-237`: the only writers of the
  version.
- `.github/workflows/main.yml:924-959`: the prerelease job that commits the
  bump to `main`.
- `tasks/shared/paths.py:18-24`: `CLI_TARGET_DIR`, shared by most lanes.
- `tasks/shared/cargo.py:85-148`: `run_cargo`, which sets no target directory.
- `tasks/public_api.py:124-180`: 22 `cargo +nightly public-api` runs in
  `cli/target`.
- `tasks/test/unit.py:27-59`: the visualiser's two `cargo test` passes.
- `tests/support/artefacts.py:81-104`: the pytest lanes' own `cargo build`.
- `tests/integration/tasks/test_github.py:702-705`: the shim build in
  `test:integration:tasks`.
- `mise.toml:338-344`: `test:integration:tasks` depends only on
  `deps:install:python`.
- `mise.toml:867-869`: the `default` task, whose direct dependencies run in
  parallel.
- `cli/launcher/build/version_stamp.rs:35-53`: git state is stamped only in
  release builds.

## Architecture Insights

- **The version is a compile input of every workspace crate.** So in this repo,
  "rebase onto `main`" means "rebuild the whole workspace in every
  configuration". That is acceptable once in CI. Locally it repeats in every
  workspace, and a rebase by another session triggers it without warning.
- **The task graph relies on cargo's lock to order lanes.** That is cheap only
  while compiles are fast. Its cost grows with the slowest compile, so any host
  problem is multiplied across every queued lane.
- **Isolating the target directory is not free.** Earlier work rejected
  separate target directories, because they compile the shared dependency
  graph again (`2026-10-28` research L381-384; PP-958 D1; PP-1014 research
  L817-827). That argument does not apply to `public-api:check`. It uses the
  nightly toolchain, so its units never match the stable lanes' units anyway.
- **The full build assumes a quiet host.** Nothing checks for that before a
  run starts.

## Historical Context

- `meta/research/codebase/2026-10-28-full-build-duration-contention-and-slowness.md`:
  the original analysis of contention. It measured 33 invocations serialised on
  the lock, and rejected separate target directories.
- `meta/work/PP-953-speed-up-the-full-build-without-losing-confidence.md`
  (done): a warm build went from 315 s to about 190 s.
- `meta/work/PP-958-cut-rust-compile-cost.md` (done): one `build:cli:dev`, and
  13 compile configurations. It left the `public-api:check`, clippy and
  visualiser waits in place on purpose.
- `meta/work/PP-959-stop-rebuilding-unchanged-inputs.md` (done): dev builds
  stopped stamping git state. It did not touch the crate version.
- `meta/work/PP-962-measure-and-cite-the-macos-host-settings-effect-on-the-build.md`
  (done): the Developer Tools exemption and its measured effect.
- `meta/work/PP-1042-decouple-the-version-stamp-from-compilation.md` (draft,
  CI scope): moves the version into a leaf crate.
- `meta/work/PP-1016-build-once-and-fan-out-or-share-compiles.md` (draft, CI
  scope).
- `meta/work/PP-961-make-default-mirror-ci.md` (draft): adds lanes to
  `default`, and does not address speed.

## Related Research

- `meta/research/codebase/2026-10-28-full-build-duration-contention-and-slowness.md`
- `meta/research/codebase/2026-12-06-PP-958-cut-rust-compile-cost.md`
- `meta/research/codebase/2026-12-16-PP-962-measure-and-cite-the-macos-host-settings-effect.md`
- `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`

## Open Questions

1. **Is the stable IntelliJ IDEA build in the Developer Tools list?** To check,
   open System Settings → Privacy & Security → Developer Tools. If it is
   missing, add it and repeat a cold measured build. That separates the
   `syspolicyd` effect from the CPU load.
2. **How much of the extra hour is host load, and how much is lock queueing?**
   Run 2 had both. A cold `mise run measure:build -- --host-settings devtools
   --cache-state cold --runs 1` on a quiet host, compared with
   `build_2026-12-15T093201Z_engywook_cold_devtools.json`, gives the cost of a
   bump without the load.
3. **What does the lock queue cost on a quiet host after a bump?** A measured
   build right after a version bump would show the waits per lane.
4. **Would a separate target directory help the clippy lanes?** Clippy builds
   its dependencies in check mode. No build or test lane makes those units, so
   `lint:cli:check` and `lint:server:check` might share their own directory at
   no compile cost. This needs a measured run.
5. **The run logs have no timestamps.** Line order stands in for time here. A
   measured build records lock waits directly.
