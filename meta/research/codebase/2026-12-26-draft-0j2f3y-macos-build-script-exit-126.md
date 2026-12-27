---
type: "codebase-research"
id: "2026-12-26-draft-0j2f3y-macos-build-script-exit-126"
title: "Why the visualiser's build script could be unexecutable in a macOS test-integration job"
date: "2026-12-26T13:31:35+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "draft-0j2f3y"
parent: "work-item:draft-0j2f3y"
relates_to: ["codebase-research:2026-12-20-PP-1047-claiming-dev-binaries-from-cargo-output", "codebase-research:2026-12-17-PP-1039-make-the-cargo-cache-self-correcting"]
topic: "Why the visualiser's build script could be unexecutable in a macOS test-integration job"
tags: ["research", "codebase", "build-system", "ci", "cargo", "rust-cache", "macos", "flakes"]
revision: "93556c4084dde0ed9c40b818a1407bb0b676150d"
repository: "accelerator"
last_updated: "2026-12-26T13:31:35+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Why the visualiser's build script could be unexecutable in a macOS test-integration job

**Date**: 2026-12-26T13:31:35+00:00
**Author**: Toby Clemson
**Git Commit**: 93556c4084dde0ed9c40b818a1407bb0b676150d
**Branch**: detached jj working copy (workspace `flake-build-race`)
**Repository**: accelerator

## Research Question

For work item `draft-0j2f3y` (the visualiser's build script failing with
exit status 126, "cannot execute binary file", in `build:server:dev` on
macOS CI run 51871102351):

- How do the dev builds in the `test-integration` job (`build:cli:dev`,
  `build:server:dev`, `build:cli:fixture-size` and the lanes' own builds)
  invoke cargo? Which target directories, profiles and environment
  (`CARGO_TARGET_DIR`, `RUSTC_WRAPPER`, incremental) do they use?
- How do tasks run concurrently in that job?
- What do the Rust cache restore and prune steps write into
  `cli/target/debug`?
- What does PP-1047's fix cover?
- Does anything outside cargo write or touch
  `cli/target/debug/build/*/build-script-build`?
- What is macOS-specific here: code signing and quarantine of freshly linked
  binaries, and `ENOEXEC` on a truncated Mach-O?

The evidence is the log excerpts in
`meta/measurements/2026-12-26-macos-build-script-exit-126-log-excerpts.md`.

## Summary

The code and the failed run's timeline rule out, or strongly disfavour,
every hypothesis in the work item that blames this repository's build
system. What remains is a runner, filesystem or toolchain defect: the
freshly linked build script read back as something other than a Mach-O
image at exec time.

- **Hypothesis 2 (a corrupt cache entry) is ruled out by configuration.**
  `accelerator-visualiser` is a member of the `cli/` workspace, and the job
  runs `Swatinem/rust-cache` with `cache-workspace-crates: false` (the
  default, shown in the run's log). Before rust-cache saves, it deletes
  every workspace member's `build/<member>-<hash>`, `.fingerprint` and
  `deps` entries. The restored entry therefore cannot have held
  `build/accelerator-visualiser-810b309f653ba0ba/build-script-build`. Cargo
  compiled and linked the build script in this job and ran it about 0.36 s
  later. The log agrees: `build:server:dev` printed "Compiling" for every
  workspace crate it needed (kernel, document, store, vcs, corpus, config)
  in this run and in both comparison runs.
- **Hypothesis 3 (a second cargo on the same build directory without the
  same lock) is not supported.**
  - No `.cargo/config*`, `build-dir` setting, `CARGO_BUILD_TARGET_DIR` or
    `RUSTC_WRAPPER` exists.
  - Only release-guard (`cli/target/release-guard`) and coverage
    (`cli/target/llvm-cov-target`, a different job) set `CARGO_TARGET_DIR`.
  - Cargo 1.90 predates the separate `build-dir`.
  - `build:cli:dev` never compiles any `accelerator-visualiser` unit.
  - At 00:35:11.66 to 00:35:15.41, `build:server:dev` was the only cargo
    process building in `cli/target/debug`. `build:cli:dev`'s cargo had
    exited. The tasks lane's `cargo build -p accelerator-verify` is in
    `test_github.py`, which runs after `test_finalise_onto_a_moving_main.py`,
    and that file was still running at 00:35:22. Entrypoint and
    skill-invocation, which also run debug cargo builds, had not reached
    test collection.
- **Hypothesis 1 (a writer outside cargo) is ruled out for this
  repository's code.** No task, test, script, hook or workflow step writes,
  copies, deletes, chmods, touches, codesigns or strips anything under
  `cli/target/debug/build/`. Rust-cache's restore finished at 00:32:24.
  `build:cli:dev`'s cache guard only resolves paths, and it was not on
  `main`, so it made no `gh` calls. A macOS system process (Spotlight,
  XProtect, syspolicyd) is not excluded by the code. Those processes read
  files; none is known to write executables.
- **Hypothesis 4 (macOS exec of a freshly linked file) is what the evidence
  fits.**
  - On macOS, Rust's `std::process::Command` spawns with `posix_spawnp`.
  - Apple's libc falls back to `/bin/sh <path>` when exec returns
    `ENOEXEC`, even for an absolute path. sh's message names the path twice
    and sh exits 126, which is exactly the observed output.
  - XNU returns `ENOEXEC` only when no image activator claims the first
    page, that is when the Mach-O magic is missing: a zero-length file, a
    truncated file or a zero-filled page.
  - An invalid code signature gives SIGKILL ("signal: 9"), not 126. A
    wrong architecture gives `EBADARCH` ("Bad CPU type"). Quarantine and
    provenance attributes do not apply to locally linked files and do not
    produce `ENOEXEC`.
  - The known APFS hard-link flake (cargo#7821) also showed SIGKILL.
- **Two upstream reports show the same failure on virtualised macOS.**
  - calimero-network/core#5473 (2026-11-26): "cannot execute binary file"
    from `build-script-build` of `quote`, `proc-macro2` and `libc` on a
    GitHub-hosted `macos-15` runner. Other data on the same runner was also
    damaged. It was closed as not planned, put down to a bad runner.
  - vitalyiegorov/tart-runner-fleet#363 (2026-10-10, open): `Exec format
    error` running a correct on-disk binary on Tart macOS guests. Its
    maintainers' analysis attributes it to zero-filled pages under host
    memory pressure, cleared by `sudo purge`.
- **PP-1047's fix does not apply.** It copies (`shutil.copy2`) the seven
  `DEV_BUILD_NAMES` binaries out of `cli/target/debug/<bin>` into private
  temporary directories. It retries only on `FileNotFoundError`, during
  cargo's unlink-and-hard-link "uplift gap". It does not check file
  contents. It excludes `accelerator-visualiser`, and it never touches
  `build/`. In this failure cargo itself executes the build script, so no
  claim could intervene.

The forced reproduction and deterministic test the work item asks for
therefore probably take the "toolchain or runner defect" form: inject an
invalid `build-script-build` and show that the workaround (a retry,
possibly after `sudo purge`) recovers. The evidence capture should record
the first bytes before and after a `purge`. Zeros that vanish after a
`purge` point to the page cache; zeros that persist point to the file on
disk.

## Detailed Findings

### How the dev builds invoke cargo

`run_cargo` runs every build. It appends
`--message-format=json-render-diagnostics`, inherits `os.environ` minus
`GH_TOKEN`, `GITHUB_TOKEN` and `MISE_GITHUB_TOKEN` (`replace_env=True`),
and runs the cargo cache guard after cargo exits
(`tasks/shared/cargo.py:85-148`, `tasks/shared/cargo_command.py:44-59`,
`:100-107`). No build task adds `--target-dir`, `--locked`, `-v`, a
profile override or any `CARGO_*`, `RUSTFLAGS` or `RUSTC_WRAPPER` variable.
All manifest paths are absolute (`tasks/shared/paths.py:10-31`).

| Task | Command (after `cargo build`) | Output |
|---|---|---|
| `build:server:dev` (`tasks/build.py:295-309`) | `--manifest-path cli/visualiser/server/Cargo.toml --no-default-features --features dev-frontend` | `cli/target/debug` |
| `build:cli:dev` (`tasks/build.py:312-319`, `tasks/shared/dev_builds.py:61-83`) | `--manifest-path cli/Cargo.toml --bin accelerator --bin accelerator-{vcs,work,corpus,research,migrate} --bin accelerator-verify --features accelerator/test-loopback,accelerator-research/test-loopback` | `cli/target/debug` |
| `build:cli:fixture-size` (`tasks/build.py:395-433`) | `--manifest-path cli/Cargo.toml --release --bin vcs-adapters-fixture --bin vcs-adapters-fixture-stub` | `cli/target/release` |

- `cli/visualiser/server` is a workspace member (`cli/Cargo.toml:19`), and
  there is no `default-members`. Both dev builds share `cli/target/debug`
  and its single build-directory lock.
- `build:cli:dev` selects every member for feature resolution, giving the
  visualiser its default `embed-dist` (`cli/visualiser/server/Cargo.toml:13-16`).
  But no `--bin` and no workspace dependency reaches `accelerator-visualiser`,
  so it never compiles or runs the visualiser's build script.
- Only `build:server:dev` produces
  `build/accelerator-visualiser-<hash>/build-script-build` in this job.
  `test:integration:visualiser` runs `cargo test` against the server
  (`tasks/test/integration.py:38-73`), but only after `build:server:dev`
  finishes (`mise.toml:383`).
- The toolchain is pinned only through mise (`rust = 1.90.0`,
  `mise.toml:10`). No `rust-toolchain` file or `.cargo/config*` exists.
- Profiles: `[profile.dev.package."*"] debug = "line-tables-only"`
  (`cli/Cargo.toml:315-316`) and `minisign-verify` at `opt-level = 3`
  (`:309-310`). There are no `incremental`, `build-override` or
  `split-debuginfo` settings.
- `CARGO_INCREMENTAL=0` and `CACHE_ON_FAILURE` in the job's environment are
  exported by rust-cache itself. The workflow sets neither.
- The visualiser's build script (`cli/visualiser/server/build.rs:1-29`,
  `build/frontend_dist.rs:1-49`) prints `cargo:` directives only. Under
  `dev-frontend` without `embed-dist` it emits a check-cfg line and
  `rerun-if-changed=build.rs`. It spawns nothing and writes no files.

### The cargo cache guard

The guard runs after cargo has exited and released its lock
(`tasks/shared/cargo.py:134-145`, `tasks/shared/cargo_cache_guard.py:345-389`).

- It resolves the target-directory paths (`:457-462`) and logs the job's
  cache prefix.
- On `main` it counts cache entries through `gh`, memoised under
  `$RUNNER_TEMP` (`:276-285`).
- On an exact hit it parses the in-memory `compiler-artifact` messages. Only
  if third-party crates recompiled does it run `cargo metadata --locked`
  (`tasks/shared/cargo_metadata.py:48-70`), which builds nothing.
- It never reads, stats or writes anything under `cli/target/debug`.

### How tasks run concurrently in `test:integration`

- `test:integration` is a dependency-only roll-up (`mise.toml:626-643`).
  Each leaf is a separate `invoke …` process, and pytest lanes start a
  further `uv run pytest` child (`tasks/test/integration.py:110-245`).
- No `jobs` setting or `MISE_JOBS` exists (`mise.toml:43-53`,
  `.github/workflows/main.yml:205-210`), so mise's default job count
  applies.
- `build:server:dev` is pulled in only by `test:integration:visualiser`
  (`mise.toml:383`).
- Nine lanes depend on `build:cli:dev`: design-automation, visualiser,
  entrypoint, skill-invocation, evals, conformance, eval-fixtures, hooks
  and research (`mise.toml:375-593`).
- tasks, dev, release-guard, deny and fixture-size depend only on the
  `deps:*` tasks, so they start at once.

What each concurrent process does to `cli/target/`:

- **`test:integration:tasks`**: `TestReverifyViaShim.shim_bin`
  (`tests/integration/tasks/test_github.py:707-710`) calls `build_shim()`.
  That runs `cargo build --manifest-path cli/Cargo.toml -p
  accelerator-verify --quiet` into `cli/target/debug`, bypassing
  `run_cargo` (`tests/support/artefacts.py:69-92`). The lane runs serially
  in file order, and `test_github.py` follows
  `test_finalise_onto_a_moving_main.py`, which the log shows still running
  at 00:35:22.
- **`:entrypoint` and `:skill-invocation`**: run `build_launcher()`
  (`build:cli:dev`'s exact command) and `build_shim()` into
  `cli/target/debug` from their fixtures
  (`tests/integration/entrypoint/test_accelerator_entrypoint.py:78-80`,
  `tests/integration/support/installation_fixtures.py:33-35`). They started
  at 00:35:13.80 and reached collection only at about 00:35:22, after the
  failure.
- **`:release-guard`**: release builds and checks with
  `CARGO_TARGET_DIR=cli/target/release-guard`
  (`tests/integration/release_guard/test_release_guard.py:32-78`, `:134-166`).
- **`:deny`**: `cargo fetch`, `cargo deny`, `cargo tree` and `cargo
  metadata`. None of them compiles anything.
- **`:dev`**: circus with fake processes; no cargo.
- **`:conformance`, `:evals` and `:eval-fixtures`**: only claim copies of
  dev binaries.

Every debug cargo build is therefore serialised by cargo's build-directory
lock, and none other than `build:server:dev` was running in the failure
window.

### What the Rust cache restores and prunes

- **Step configuration** (`.github/workflows/main.yml:166-188`):
  `Swatinem/rust-cache@c19371144df3bb44fab255c43d04cbc2ab54d1c4` with
  `workspaces: cli` and `cli -> target/release-guard`. The key comes from
  `tasks/shared/cache_pins.py:121-204`: a hash of `[profile]`, `[patch]` and
  `[workspace.dependencies]`, with no pins for this job. Everything else is
  left at the action's defaults. The run's log shows `cache-targets: true`,
  `cache-workspace-crates: false` and (for this CI experiment run)
  `save-if: false`.
- **Restore**: `@actions/cache` extracts a zstd tarball with GNU tar
  (`--delay-directory-restore`, modes and mtimes from the archive). On a
  partial match only, rust-cache prunes by timestamp. Run 51871102351 had a
  full match.
- **Prune before save** (rust-cache `save.ts` and `cleanup.ts`):
  - Each profile directory is cut down to `build`, `.fingerprint` and
    `deps`. Only entries whose name, without its hash suffix, is a
    *non-workspace* package or target are kept.
  - Workspace members, `accelerator-visualiser` among them, lose their
    `build/<member>-<hash>` directories.
  - On macOS the step also runs `sudo /usr/sbin/purge` before archiving, a
    workaround for zeroed files in archives (cargo#8603, actions/cache#403).
- **Consequence**: the restored `cli/target/debug/build/` holds only
  third-party build-script directories. `build/accelerator-visualiser-810b309f653ba0ba/`
  was created by `build:server:dev` in the failed job. Two other jobs that
  restored the same entry with a full match (runs 51867993066 and
  51947104194) compiled and ran the same build script without error.

### PP-1047's fix and its reach

- **Mechanism** (`tasks/shared/dev_binary_claims.py:58-145`):
  `copy_through_uplift_gap` copies `cli/target/debug/<bin>` into a private
  `tempfile` directory. It retries every 0.05 s for up to 5 s, only on
  `FileNotFoundError`, and does no header or size check. `ClaimedBinaries`
  memoises one copy per binary per process.
- **Callers**:
  - Pytest side: `claim_artefact`, `claim_task_built` and `_cargo_build`
    (`tests/support/artefacts.py:30-103`). Their only content check is
    `os.X_OK`.
  - Task side: `claim_or_exit` and `accelerator_env`
    (`tasks/test/helpers.py:12-56`).
- **Scope**: `DEV_BUILD_NAMES` is `accelerator`, `accelerator-vcs`,
  `accelerator-work`, `accelerator-corpus`, `accelerator-research`,
  `accelerator-migrate` and `accelerator-verify`
  (`tasks/shared/dev_builds.py:15`, `:50-67`). The visualiser is excluded on
  purpose, and claiming it is refused
  (`tests/unit/tasks/shared/test_dev_binary_claims.py:130`, `:205`).
  `tasks/test/e2e.py:29` and `tasks/dev.py:33` still read
  `cli/target/debug/accelerator-visualiser` directly.
- **Relevance**: none. The fix protects readers of uplifted binaries.
  Cargo's own execution of a build script is outside any claim, and
  this failure was not a missing file but a present file that did not exec.

### Writers under `cli/target/` outside cargo

No code in `tasks/`, `tests/`, `bin/`, `hooks/` or `.github/` writes under
`cli/target/debug/build/` or to any `build-script-build` or
`build_script_build-*` file. Every match for those names is a parser or a
fixture under `tmp_path` (for example `tasks/shared/instrumented_build.py:50`).

These writers do touch `cli/target/`, and none of them reaches
`debug/build`:

- `tasks/test/cli.py:465-540` sweeps superseded entries in
  `cli/target/llvm-cov-target/debug/{deps,build,.fingerprint,incremental}`.
  This runs in `test:unit:cli`, in another job.
- Release-guard writes `cli/target/release-guard/`.
- Fixture logs go to `cli/target/vcs-fixture-logs/` (`tasks/test/cli.py:73`,
  `:294`).
- The design-automation cache goes to `cli/target/design-automation-cache/`
  (`tasks/test/integration.py:320`, `:358`). It is restored by
  `actions/cache` before the job (`main.yml:193-197`).
- Rust integration tests write to `cli/target/tmp/` (`CARGO_TARGET_TMPDIR`).
- `measure:build --cache-state cold` moves all of `cli/target` aside, but it
  runs only when an operator invokes it
  (`tasks/shared/build_measurement/workspace.py:67-75`, `:138-144`).
- Rust-cache's restore and save are the only non-cargo writers that can
  reach `cli/target/debug/build/`. Both run outside the build window, and
  neither ever holds the visualiser's build-script directory.

### macOS specifics

- **Spawn path**:
  - Rust std on Apple targets calls `libc::posix_spawnp`
    (`library/std/src/sys/process/unix/unix.rs`). It has no `ENOEXEC`
    handling of its own.
  - Apple Libc's `posix_spawnp` (`sys/posix_spawn.c`) retries with
    `_PATH_BSHELL`, passing `argv[0]` and the path, when the spawn fails
    with `ENOEXEC`. It does so even for paths containing `/`.
  - sh then reports `<path>: <path>: cannot execute binary file` and exits
    126. A Homebrew report with a null-filled binary shows the identical
    message.
- **When XNU returns `ENOEXEC`** (`bsd/kern/kern_exec.c`):
  `exec_activate_image` reads the first page, zero-filling any shortfall. If
  no activator claims it, for example because there is no
  `MH_MAGIC`/`MH_MAGIC_64`, fat or `#!` header, the result is `ENOEXEC`. A
  valid header with a bad body maps to `EBADARCH`, `EBADMACHO` or
  `EBADEXEC` instead, and none of those triggers the sh fallback. The
  `ETXTBSY` check for files open for writing is compiled out (`#if 0`), so
  macOS executes whatever bytes it reads.
- **Code signing**: arm64 requires a signature, and `ld` ad-hoc signs by
  default. A broken or stale signature, including the per-vnode signature
  cache after an in-place overwrite, kills the process with SIGKILL. Cargo
  would report `signal: 9`, not exit status 126.
- **Hard links on APFS**: cargo#7821 and go-internal#219 saw SIGKILL after
  hard-linking an executable, not `ENOEXEC`. Cargo's `link_or_copy` removes
  the destination and then hard-links `build_script_build-<hash>` to
  `build-script-build` in the same directory. It has no macOS special case.
- **Quarantine, provenance, XProtect and syspolicyd**: locally produced
  files are not quarantined. Reports describe slow launches or stalls, not
  `ENOEXEC`.
- **Zeroed pages on virtualised macOS**:
  - cargo#8603 and actions/runner-images#2619 found zeroed regions in files
    read soon after writing on CI macOS.
  - tart-runner-fleet#363 found a correct on-disk binary reading back with
    zeroed first bytes in a Tart guest, cleared by `sudo purge`.
  - calimero-network/core#5473 is the same build-script symptom on a
    GitHub-hosted `macos-15` arm64 runner. Its body says the scripts came
    from the restored cache, but rust-cache keeps third-party build-script
    directories, so the two cases differ in where the file came from.

## Code References

- `tasks/build.py:295-309`: `server_dev`, the visualiser build with `dev-frontend`
- `tasks/build.py:312-319`: `cli_dev`, one cargo build of the dev binaries
- `tasks/build.py:395-433`: `cli_fixture_size_check`, a release build that only stats its outputs
- `tasks/shared/cargo.py:85-148`: `run_cargo`, which inherits the environment and runs the guard after cargo exits
- `tasks/shared/cargo_command.py:44-107`: argv, message format, target-dir inference, environment scrub
- `tasks/shared/cargo_cache_guard.py:345-462`: the guard (path resolution only under `cli/target`)
- `tasks/shared/dev_builds.py:15-90`: `DEV_BUILD`, `DEV_BUILD_NAMES` (visualiser excluded), the shim build command
- `tasks/shared/dev_binary_claims.py:58-145`: PP-1047's claim (copy, retry on `FileNotFoundError` only)
- `tests/support/artefacts.py:30-103`: pytest claims, `build_shim`, `build_launcher`
- `tests/integration/tasks/test_github.py:707-710`: the tasks lane's shim build
- `tests/integration/release_guard/test_release_guard.py:32-166`: release-guard's own `CARGO_TARGET_DIR`
- `tasks/test/integration.py:38-245`: lane definitions; the visualiser lane's `cargo test`
- `mise.toml:227-253, 356-446, 585-643`: task graph and dependencies
- `.github/workflows/main.yml:113-216`: the `test-integration` job; rust-cache at `:166-180`, env hand-off at `:182-188`
- `tasks/shared/cache_pins.py:121-204`: the rust-cache key
- `cli/Cargo.toml:4-53, 304-316`: workspace members and profiles
- `cli/visualiser/server/Cargo.toml:13-22`: features and bin
- `cli/visualiser/server/build.rs:1-29`: the build script that failed to exec

## Architecture Insights

- `cli/target/debug` is one shared build directory for every debug build in
  the job. Correctness rests entirely on cargo's build-directory lock, and
  the code never bypasses it: no alternative `target-dir` or `build-dir`
  points into it.
- Rust-cache's default of not caching workspace crates means every
  workspace build script, the visualiser's included, is compiled, linked and
  executed within seconds in each job. Any platform defect in reading back
  freshly written executables shows up first on these files.
- PP-1047 solved a different failure shape (a path briefly absent), and
  solved it for readers outside cargo. A present-but-unexecutable file
  inside cargo needs a different remedy: retry, or validate and rebuild.
- The workflow's comment at `main.yml:167-176` and `tasks/README.md:598`,
  `:606-627` document the target-dir split and the uplift gap. Neither
  covers build scripts.

## Historical Context

- `meta/work/PP-1047-lanes-that-run-dev-binaries-from-cargo-s-output-path-fail.md`,
  `meta/research/codebase/2026-12-20-PP-1047-claiming-dev-binaries-from-cargo-output.md`
  and `meta/plans/2026-12-20-PP-1047-claim-dev-binaries-out-of-cargos-output-path.md`:
  the uplift gap and the claim remedy.
- `meta/prs/66-description.md`: the earliest claim of binaries out of
  cargo's uplift path.
- `meta/work/PP-1039-make-the-cargo-cache-self-correcting.md` and
  `meta/research/codebase/2026-12-17-PP-1039-make-the-cargo-cache-self-correcting.md`,
  with PRs `meta/prs/306-description.md` and `meta/prs/309-description.md`:
  cache keys and the cache guard.
- `meta/work/PP-958-cut-rust-compile-cost.md` and
  `meta/prs/292-description.md`: why `build:cli:dev` is one cargo build.
- `meta/work/PP-1011-stop-the-frontend-build-racing-the-dist-assert.md`:
  an earlier build race in the visualiser, a precedent for this family.
- `meta/work/PP-1016-build-once-and-fan-out-or-share-compiles.md`,
  `meta/work/PP-1021-shard-the-integration-job.md` and
  `meta/work/PP-1041-parallelise-the-serial-suites.md`: planned changes to
  sharing and concurrency in this job.

## Related Research

- `meta/research/codebase/2026-12-20-PP-1047-claiming-dev-binaries-from-cargo-output.md`
- `meta/research/codebase/2026-12-17-PP-1039-make-the-cargo-cache-self-correcting.md`
- `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
- `meta/research/codebase/2026-10-28-full-build-duration-contention-and-slowness.md`

## External References

- Rust std spawn on Apple targets: https://doc.rust-lang.org/stable/src/std/sys/process/unix/unix.rs.html
- Apple Libc `posix_spawnp` `ENOEXEC` fallback: https://raw.githubusercontent.com/apple-oss-distributions/Libc/main/sys/posix_spawn.c
- XNU image activation: https://raw.githubusercontent.com/apple-oss-distributions/xnu/main/bsd/kern/kern_exec.c
- Null-filled binary giving the same message: https://forum.syncthing.net/t/syncthing-1-3-0-from-homebrew-on-catalina-fails-with-cannot-execute-binary-file/13852
- Apple silicon signing requirement: https://support.apple.com/en-sg/guide/security/secebb113be1/web
- Replace, don't overwrite, signed binaries: https://developer.apple.com/documentation/security/updating-mac-software
- Cargo APFS hard-link SIGKILL: https://github.com/rust-lang/cargo/issues/7821
- Cargo `link_or_copy`: https://raw.githubusercontent.com/rust-lang/cargo/master/crates/cargo-util/src/paths.rs
- Cargo build-script layout (1.90): https://raw.githubusercontent.com/rust-lang/cargo/rust-1.90.0/src/cargo/core/compiler/build_runner/compilation_files.rs
- Cargo build-dir layout goal: https://rust-lang.github.io/rust-project-goals/2025h2/cargo-build-dir-layout.html
- rust-cache README, `cleanup.ts`, `save.ts`, `restore.ts`: https://github.com/Swatinem/rust-cache
- `@actions/cache` tar handling: https://raw.githubusercontent.com/actions/toolkit/main/packages/cache/src/internal/tar.ts
- Zeroed files on macOS CI: https://github.com/rust-lang/cargo/issues/8603, https://github.com/actions/virtual-environments/issues/2619
- Same symptom on a hosted macOS runner: https://github.com/calimero-network/core/issues/5473
- Zero-filled pages in Tart macOS guests: https://github.com/vitalyiegorov/tart-runner-fleet/issues/363

## Open Questions

- **What were the file's bytes at exec time?** The archived log cannot tell
  a zero-filled page from a truncated file or a file still being written.
  The work item's evidence capture should add `xxd -l 64`, `file`,
  `otool -h`, size and `shasum`, taken once immediately and again after
  `sudo purge`. Zeros that vanish point to the page cache; persistent
  damage points to the file on disk.
- **Does the linker's write path matter?** ld-prime may write its output
  through `mmap`, and the uplift is a hard link of a just-closed file.
  Whether either widens a window on APFS inside a VM is not established.
- **Is memory pressure a trigger?** The failed run compiled the visualiser
  while release-guard's release build, three test lanes and four starting
  lanes ran on a runner with 3 CPUs (per `host:cpu-counts`). In both comparison runs the
  visualiser compiled near the start, before that load built up. That fits
  a memory-pressure trigger like tart-runner-fleet#363's, but proves
  nothing from three runs.
- **Can it happen on Linux?** glibc's `posix_spawnp`/`execvp` also fall
  back to `/bin/sh` on `ENOEXEC`, so the message would look the same. But
  the zero-page reports are all macOS guests. Linux is unobserved.
- **Can a deterministic test drive it?** If the root cause is a runner
  defect, the in-repo deliverable is a workaround, such as retrying
  `build:server:dev` once when a build script exits 126 (optionally after
  `purge`). The deterministic test would then inject an invalid
  `build-script-build` through a cargo stand-in, as the work item allows.
