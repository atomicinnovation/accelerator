---
type: "codebase-research"
id: "2026-12-06-PP-958-cut-rust-compile-cost"
title: "Cut Rust compile cost (PP-958): where the duplicate compilation really is"
date: "2026-12-06T07:04:10+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-958"
parent: "work-item:PP-958"
relates_to: ["codebase-research:2026-10-28-full-build-duration-contention-and-slowness", "codebase-research:2026-10-30-PP-960-build-performance-measurement-harness", "codebase-research:2026-11-10-PP-954-bootstrap-test-suites-fast-and-hermetic", "codebase-research:2026-11-30-PP-959-stop-rebuilding-unchanged-inputs"]
topic: "Cut Rust compile cost (PP-958): where the duplicate compilation really is"
tags: ["research", "codebase", "build-system", "performance", "rust", "cargo", "features", "dev-builds", "clippy", "measurement"]
revision: "26acd815b311489f99da4fe87b7b3e6e809879be"
repository: "accelerator"
last_updated: "2026-12-06T07:04:10+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Cut Rust compile cost (PP-958): where the duplicate compilation really is

**Date**: 2026-12-06T07:04:10+00:00
**Author**: Toby Clemson
**Git Commit**: 26acd815b311489f99da4fe87b7b3e6e809879be
**Branch**: none (jj change `sznykvpwtppo`, on top of trunk `cc223ea9b99a`)
**Repository**: accelerator

## Research Question

Research the codebase for work item PP-958, "Cut Rust compile cost". It has four
parts:

1. Collapse the stable debug builds of the `cli/` binaries into one `cargo build`.
2. Make `build_launcher()` and `build_shim()` share that command.
3. Align the clippy feature sets.
4. Trial `debug = "line-tables-only"` for dependencies.

The research should establish the current state, check the item's premises, and
find what the plan must know.

## Summary

The most important finding contradicts the item's central premise.

**The item says:** "Resolver 3 unifies features only across the packages
selected in a call, so each `--bin` root gets its own feature closure."

**What cargo actually does:** every dev build passes `--bin` without `-p`, and
`cli/Cargo.toml` sets no `default-members`. So every call selects all 48
workspace members, and the feature resolution runs across all of them. `--bin`
only filters which targets are built. Cargo's own unit graph confirms this
(see the Method section below):

- **They already share their units.** The five debug roots reachable from
  `default` plus the shim hold 1,948 units between them, but only 502 are
  distinct. `kernel` is one identical unit in the launcher, vcs, corpus,
  research and combined graphs.
- **Collapsing only those roots saves almost nothing.** One `cargo build` of
  exactly those binaries gives 498 distinct units, 4 fewer.
- **Collapsing every binary adds work.** One build of every dispatched
  sub-binary plus the shim, as Requirement 1 is worded, gives 543 units: 41
  more. It adds six binaries that nothing reachable from `default` builds in
  debug today: collaboration, migrate, design, linear, jira and shortcut.

So Requirement 1 reduces cargo invocations and contention on the target lock.
It does not reduce compile units, and as worded it raises them. On its own it
cannot satisfy the first acceptance criterion (fewer units).

Separate resolves, and therefore duplicate units, come only from calls that
narrow the selection, with `-p` or `--manifest-path <member>`:

- **The visualiser's five configurations.** One build, three test passes and two
  clippy passes, all through `cli/visualiser/server/Cargo.toml`. The build and
  test passes together hold 433 distinct units, and 91 of the build's 226 are
  shared with no cli debug build.
- **Clippy.**
  - The visualiser `--all-features` pass (C1) duplicates the workspace
    `--all-features` pass (C3) in what it lints, but resolves differently.
  - Dropping C1 saves about 31 check units and one invocation, with no loss of
    lint coverage.
  - The default-feature visualiser pass (C2) is the only one that lints
    `cfg(not(feature = "dev-frontend"))` code, so it has to stay.
- **`public-api:check`.** Its 17 `-p` resolves give 122 distinct check units
  against 104 for a single resolve: a small duplication, on nightly.
- **The shim (`-p accelerator-verify`).** Two units, one of them shared with the
  launcher. Its cost is waiting on the target lock, not compiling.

Two measurement traps affect the acceptance criteria:

1. `measure:build` counts only cargo output that appears under mise's `[task]`
   prefix. Some builds are invisible to it:
   - `build_launcher()` and `build_shim()`, which run with `--quiet` and
     captured output;
   - the release-guard lane's cargo calls, which pytest captures.

   Moving work from an invisible build into a visible one raises the counted
   total even when the real work falls.
2. The release-guard lane (`test:integration:release-guard`, reachable from
   `default`) compiles about 1,038 units in `cli/target/release-guard`:
   - two thin-LTO release builds, 523 distinct units between them;
   - one release check, 515 units.

   This lane is not in the research's 15 configurations and not in its unit
   counts.

A static count of today's configurations, made the research's way, is 18, not
15. The extra three are release-guard's build and check and
`build:cli:work:dev`. Counted by distinct feature resolution, the debug `--bin`
roots collapse into one. The second acceptance criterion therefore needs an
explicit definition of "configuration".

Other findings:

- **`build_launcher()` already matches `build:cli:dev`.** It runs the same
  arguments, so Requirement 2 already holds for the launcher.
- **The release build is unified too.** The shipped binaries come from one
  `cargo zigbuild --release` over the whole workspace, so a unified debug build
  matches how release builds them. No lane builds a cli binary in isolation.
  This answers Open Question 2.
- **Three acceptance-criteria lines name the wrong test or lane**; see "Feature
  coverage and acceptance-criteria tests".

## Detailed Findings

### 1. The stable debug builds today

**How they are generated**

`tasks/shared/dev_builds.py` derives the builds from the dispatched sub-binary
registry:

- `DEV_BUILDS` has one group per binary (`dev_builds.py:55-65`).
- `cargo_build_command` (`dev_builds.py:68-78`) emits
  `cargo build --manifest-path <R>/cli/Cargo.toml --bin <name> [--features <pkg>/test-loopback]`.
  It sets no `-p`, profile, target directory or environment.
- `cargo_build_command` already accepts many binaries;
  `tests/unit/tasks/test_dev_builds.py:82-100` pins a three-binary call.
- `LAUNCHER` is defined at `dev_builds.py:48`. Every seamed binary always gets
  its `test-loopback` feature (`_LOOPBACK_SEAMED`, `dev_builds.py:19`).
- The registry itself is `DISPATCHED_SUBBINARIES`, at
  `tasks/shared/paths.py:35-47`.

**The mise leaves**

- `build:cli:dev` builds the launcher (`mise.toml:231-233`).
- `build:cli:<token>:dev` builds one sub-binary each (`mise.toml:235-273`).
- Each leaf runs `invoke build.cli-dev --group <g>` (`tasks/build.py:315-330`).
- `build:server:dev` (`tasks/build.py:302-312`) builds the visualiser through
  its own manifest with `--no-default-features --features dev-frontend`.
- No leaf has `sources` or `outputs`.

**Reachable from `default`**

Five leaves are reached:

| Leaf | Reached through |
|---|---|
| `build:cli:dev` | visualiser, design-automation, conformance, eval-fixtures, hooks |
| `build:cli:work:dev` | `test:integration:evals`, at `mise.toml:449` |
| `build:cli:corpus:dev` | conformance, eval-fixtures |
| `build:cli:research:dev` | eval-fixtures, hooks, research |
| `build:cli:vcs:dev` | hooks |

The collaboration, migrate, design, linear, jira and shortcut leaves are reached
by nothing. They exist only because `test_every_dev_build_has_a_leaf_running_it`
requires one leaf per group.

**Tests that pin the per-binary shape**

- `tests/unit/tasks/test_mise.py`:
  - `_CLI_DEV_BUILDS` (`:70-87`)
  - `_EVAL_CLI_DEV_BUILDS` (`:92-107`)
  - `_NO_LAUNCHER_NEEDED` (`:111-131`)
  - the exact-set assertions (`:196-242`), including the one-leaf-per-group and
    leaf-to-group bijection tests (`:226-242`)
- `tests/unit/tasks/test_dev_builds.py:35-39` pins one binary per group.
- The golden file `tests/unit/tasks/fixtures/build-measurement/warm-no-op-tasks.golden.json`
  names the leaves.

**Documentation**

- `tasks/README.md:535-559`, "Debug builds for the test lanes", covers the
  builds. The overwrite-hazard list at `:550-554` omits `shortcut`.
- Sub-binary checklist point 1 (`tasks/README.md:1229-1241`) requires a new
  binary to get a `build:cli:<token>:dev` leaf. A collapse changes that point.
- The per-binary shape was decided in
  `meta/plans/2026-10-06-PP-881-crate-dependencies-adr-0069.md:383-400`, not in
  an ADR. That plan also records the loopback invariant: a package that declares
  `test-loopback` is always built with it in debug.

### 2. Whether each `--bin` root gets its own feature closure

Measured with cargo's unit graph; the commands are under Method. Two units count
as identical when they have the same package, target, mode, features and profile
settings (the profile name is ignored, as cargo ignores it), and recursively the
same dependencies.

| Selection | Distinct units |
|---|---|
| `--bin accelerator --features accelerator/test-loopback` | 471 |
| `--bin accelerator-vcs` | 282 |
| `--bin accelerator-work` | 432 |
| `--bin accelerator-corpus` | 331 |
| `--bin accelerator-research --features accelerator-research/test-loopback` | 430 |
| `-p accelerator-verify` | 2 |
| **Union of the six above** (today's debug roots reachable from `default`) | **502** (from 1,948 summed) |
| One build of exactly those six (`reach`) | 498 |
| One build of all 11 cli binaries plus the shim, with all five loopback features (`combined`) | 543 |
| `-p accelerator-vcs`, for contrast | 274. Differs from `--bin accelerator-vcs` in 31 units (bytes, chrono, libc, num-traits and others) |

Points that follow from these numbers:

- **`kernel` is one unit.** It has the same identity in the launcher, vcs,
  corpus, research and combined graphs. It differs only in the visualiser
  server's graph, which resolves the visualiser alone.
- **`syn` shows the same pattern.** The cli graphs share both of their `syn`
  units; the server graph has its own.
- **Some crates appear twice inside one graph, and that is not duplication.**
  serde, serde_json, libc, indexmap and regex-automata are examples. Since
  resolver 2, cargo resolves features for build-time dependencies separately
  from runtime dependencies, so one build holds two copies. Here the build-time
  copy comes from the launcher's build script (vergen, time).
- **The 11 units that differ between the union and `reach` are the launcher's
  build-script chain.** They are `accelerator`'s build script, vergen,
  vergen-gitcl, time, time-core, deranged, num-conv and powerfmt. When the
  roots are combined, the build-time and runtime variants of `time` are merged
  differently.
- **The research's evidence of duplication has other causes.** Its count was
  7 `kernel` artefacts and 5 `syn` artefacts in `cli/target/debug/deps`. Those
  come from other configurations that share the directory: clippy check units
  (`.rmeta`), the visualiser's own resolve, test-mode resolves and nightly
  public-api checks. The directory now holds 113 `libkernel-*` files, because
  `cli/target` is 108 GB of accumulated artefacts. File counts there are not
  evidence of duplication.

### 3. The in-pytest builds (`build_launcher`, `build_shim`)

**The helpers** (`tests/support/artefacts.py`)

- Both go through `_cargo_build` (`:68-89`):
  - It runs `cargo build --quiet <selection> --manifest-path cli/Cargo.toml`
    with captured output and the inherited environment.
  - It copies the binary out of `cli/target/debug/`.
  - It memoises the result per process in `_CLAIMED`, keyed by binary name.
- `build_launcher()` (`:97-107`) passes
  `--bin accelerator --features accelerator/test-loopback`. These are the same
  arguments as `build:cli:dev`; only `--quiet` and the argument order differ,
  and neither affects freshness. Requirement 2 therefore already holds for the
  launcher, as long as the selection does not change.
- `build_shim()` (`:92-94`) passes `-p accelerator-verify`. No mise task builds
  the debug shim.
  - PP-954 deferred the question of whether it should get one to this item.
  - The single switch point is `shim_bin` in
    `tests/integration/support/installation_fixtures.py:33-35`.

**Callers**

- `build_launcher()` is called from:
  - entrypoint (`test_accelerator_entrypoint.py:78-80`)
  - skill-invocation (`test_skill_invocation_conformance.py:67-83`)
- `build_shim()` is called from:
  - entrypoint (`installation_fixtures.py` and `test_built_artefacts.py:19,29`)
  - skill-invocation
  - hooks (through `new_installation`)
  - integration tasks (`test_github.py:653-656`)
  - unit tasks (`test_manifest.py:46-48`, `test_signing.py:39-41`)

In a full run, up to five pytest processes each build the shim and two build
the launcher. All of them serialise on `cli/target/debug/.cargo-lock`.

**What this costs**

- On CI, PP-954 recorded `build_shim()` in the hooks smoke test waiting 58.8 s
  on that lock while `test:integration:visualiser` compiled.
- The cost is lock waiting, not compile units: the shim has 2 units and shares
  `minisign-verify` with the launcher.

**The tension inside Requirement 2**

- If `build_launcher()` ran the full collapsed command, a bare
  `uv run pytest tests/integration/entrypoint` would compile every binary just
  to get the launcher.
- That costs nothing extra after a mise build, because every unit would already
  be fresh.
- The alternative is to keep `--bin accelerator` and rely on the shared
  workspace resolve shown in section 2. But the combined build changes the
  launcher's build-script chain (11 units), so a narrower selection would
  rebuild those units and relink the launcher.

**The hooks lane**

- It takes the launcher and `accelerator-vcs` from mise edges via
  `claim_task_built` (`artefacts.py:56-65`, `test_vcs_detect_hook.py:82,108`).
- It reads `cli/target/debug/accelerator-research` directly
  (`test_research_guard_registration.py:64-70`).
- It still builds the shim itself.

**Environment parity**

- Nothing sets `CARGO_TARGET_DIR`, `RUSTFLAGS`, `RUSTC_WRAPPER` or
  `CARGO_INCREMENTAL`. There is no `.cargo/config*` and no `rust-toolchain*`.
- The toolchain comes only from mise (`mise.toml:10`, `rust = 1.90.0`).
- A bare pytest run in a shell without mise active may use a different rustc,
  and would then rebuild everything.
- Exporting `CARGO_TARGET_DIR` breaks the claims, because
  `artefacts.py:23` hard-codes `cli/target`.

### 4. Every compile configuration reachable from `default`

| # | Configuration | Task | Distinct units (unit graph) |
|---|---|---|---|
| D | Stable debug build, cli `--bin` roots: one shared resolve | `build:cli:{,vcs,work,corpus,research}:dev`, `build_launcher` | 502 with the shim |
| D′ | Stable debug build, `-p accelerator-verify` | `build_shim` | 2 (1 shared) |
| V1 | Visualiser dev build, `dev-frontend` | `build:server:dev` | 226 |
| V2 | Visualiser `cargo test --lib`, `dev-frontend` (`--test '*'` reuses its resolve) | `test:unit:visualiser` pass 1, `test:integration:visualiser` | 289 / 310 |
| V3 | Visualiser `cargo test --lib`, default `embed-dist` | `test:unit:visualiser` pass 2 | 336 |
| C1 | Visualiser clippy `--all-targets --all-features` | `lint:server:check` | 382 check |
| C2 | Visualiser clippy `--all-targets`, default features | `lint:server:check` | 381 check |
| C3 | Workspace clippy `--workspace --all-targets --all-features --locked` | `lint:cli:check` | 1,154 check |
| I1 | Instrumented `cargo test --no-run`, `--workspace --exclude accelerator-visualiser --all-features`, in `cli/target/llvm-cov-target` with llvm-cov `RUSTFLAGS` | `test:unit:cli` | 1,065 (shares nothing, because of the separate target dir and flags) |
| N1 | Nightly `cargo public-api -p <crate>` ×17 (the research said 16) | `public-api:check` | 122 check across the 17 resolves; 104 if they shared one |
| N2 | Nightly cargo-pup driver check in `cli/.pup` | `pup:check` | not measured |
| R1 | Release thin-LTO, `--bin vcs-adapters-fixture{,-stub}` | `build:cli:fixture-size` | 277 |
| R2 | Release thin-LTO with `CARGO_PROFILE_RELEASE_DEBUG_ASSERTIONS=true`, in `cli/target/release-guard`, five seamed binaries, with and without loopback | `test:integration:release-guard` (`test_release_guard.py:37-92`) | 523 for both variants |
| R3 | `cargo check --release --keep-going`, debug assertions off, same target dir | the same lane (`test_release_guard.py:134-166`) | 515 check |

How the configurations relate:

- **Visualiser:**
  - V1, V2 and V3 together hold 433 distinct units.
  - V1 and V2 share 194 units. They differ because the test resolve unifies in
    dev-deps: tokio `process`, hyper `client`, reqwest `json`.
  - V1 and the cli debug build share 135 units.
- **Clippy:**
  - C1 + C2 + C3 hold 1,310 distinct units. Without C1 it is 1,279, a saving of
    31. Without C2 it is 1,273.
  - The visualiser has its own `[lints.clippy]` table
    (`cli/visualiser/server/Cargo.toml:80-104`), which applies whichever
    invocation compiles it. C3 already lints the visualiser with all features
    and all targets, so C1 adds a different dependency resolve but no lint
    coverage.
  - C2 is the only pass that compiles the `not(feature = "dev-frontend")` paths,
    such as the embedded `Frontend` handler, `assets.rs:83-138`.
- **Release-guard:**
  - It was added on 2026-10-22 (`bf058acf84bb`), and R3 on 2026-11-09
    (`21d2050b5b85`). It does not appear in the research's table.
  - R2's two variants share 507 units, as the comment at
    `test_release_guard.py:63-67` intends.
- **Not reachable from `default`:**
  - `build:server:release`
  - the cross-compiles
  - `arxiv_queue_stress`, `tracker_contract`, `pup` integration, `measure:*`
    and `eval:*`
  - the `clippy --fix` variants (`default` uses `format:fix`, not `lint:fix`)
  - On a cold machine, `cargo install` of cargo-pup, cargo-public-api and
    cargo-about compiles in throwaway target dirs.

Counted the research's way (one configuration per `--bin` root), this is 18:
6 debug roots, plus V1, V2, V3, C1, C2, C3, I1, N1, N2, R1, R2 and R3.
Counted by distinct resolve and target directory, the debug roots are one
configuration (D), plus D′.

### 5. Clippy feature sets

**The two lint tasks**

- `tasks/lint/server.py:15-18` runs two passes over the server manifest:
  `--all-targets --all-features`, then `--all-targets` with default features.
  Failures are collected afterwards (`:20-30`).
- `tasks/lint/cli.py:5-8` runs
  `--workspace --all-targets --all-features --locked -- -D warnings`.
- Both depend on `build:frontend:stub` (`mise.toml:776,790`).

**What "align" can mean**

- Removing C1 is the only change that loses no coverage.
- Making C2's dependencies resolve like C3's would need C2 to run from the
  workspace root, with every feature on except `dev-frontend`. Cargo cannot
  switch a single feature off under `--all-features`, so this is not a simple
  flag change.

**`flate2`**

- `cli/Cargo.toml:187-192` documents that workspace-wide unification could pull
  a C backend into the launcher.
- `tests/integration/deny/test_launcher_feature_graph.py:46-57` guards this with
  `cargo tree -p accelerator`.

### 6. Feature coverage and acceptance-criteria tests

**Where each feature is declared**

| Feature | Declared in | Enabled by |
|---|---|---|
| `test-loopback` | launcher (`cli/launcher/Cargo.toml:32-33`), `jira-cli`, `linear-cli`, `shortcut-cli`, `accelerator-research`, each defined as `[]` | No manifest enables it. Only `--features` or `--all-features` do. |
| `test-support` | `config` (`cli/config/Cargo.toml:17-20`), `store` (`cli/store/Cargo.toml:15-17`) | dev-dependencies only, so it never enters a plain `cargo build` |
| `dev-frontend` | visualiser, `["tower-http/fs"]` | |
| `embed-dist` | visualiser, the default, `["dep:rust-embed","dep:mime_guess"]` | |

Guards around `test-loopback`:

- Every seamed binary has a `compile_error!` that refuses the feature when
  debug assertions are off. It is the same pattern in each crate, for example
  `cli/launcher/src/main.rs:68-69`.
- Each binary also carries a marker constant, which release staging scans for
  at `tasks/build.py:360-375`.

**Corrections to the acceptance-criteria list**

- **`test:integration:research`** does not build
  `-p accelerator-research --features test-loopback`.
  - That string belongs to `arxiv_queue_stress`
    (`tasks/test/integration.py:234-242`), which `default` does not reach.
  - `test:integration:research` is a pytest lane that uses the binary from
    `build:cli:research:dev`.
- **`path_normalisation_tests`** (`assets.rs:141-177`) is gated only on
  `cfg(test)` and runs in both feature modes.
  - The tests that only run under `embed-dist` are `embed_tests` (`:180-230`)
    and `shipped_frontend_tests` (`:232-248`).
  - Both run in V3.
- **`config/src/consent.rs`'s feature-gated items** are test helpers
  (`for_test` constructors), not tests.
  - The tests that use them are in `cli/config/tests/consent.rs` and
    `cli/config-adapters/tests/runner.rs`.
  - For `store`, the users are `cli/migrate-cli/tests/migration_0012.rs`,
    `cli/work-adapters/src/filesystem.rs:160` and `cli/work-cli/src/sync.rs`.
- **A launcher `test-loopback` test to name** at planning. There are two
  candidates:
  1. `mod test_release` in `cli/launcher/src/main.rs:1013-1128`. Its five tests
     run in `test:unit:cli` under `--all-features`.
  2. The black-box test `test_a_relocated_root_keeps_only_the_current_versions_footprint`
     (`tests/integration/entrypoint/test_accelerator_entrypoint.py:1892-1959`).
     It depends on `build_launcher()` carrying the feature.
- **A `flow_seam.rs` test that may run nowhere.** `flow_seam.rs` in jira, linear
  and shortcut is ungated, but its negative test
  `a_loopback_override_is_refused_without_the_test_feature` is
  `#[cfg(not(feature = "test-loopback"))]` (jira `:74`, linear `:57`,
  shortcut `:51`).
  - `test:unit:cli` runs with `--all-features`, so the test compiles out there.
  - No other lane reachable from `default` runs these crates' tests.
  - "Still runs and passes" can therefore not be shown for it today.

### 7. Debug-info trial (`[profile.dev.package."*"]`)

**What the profiles hold today**

- `cli/Cargo.toml:295-305` has only `[profile.release]` (`strip = true`,
  `lto = "thin"`) and `[profile.dev.package.minisign-verify]` with
  `opt-level = 3`.
- There is no `[profile.dev]`, no `[profile.test]` and no `"*"` override.

**How a `"*"` override would combine**

- Cargo resolves each setting separately, and a named package beats `"*"`. A
  `"*"` entry would therefore leave `minisign-verify` at `opt-level = 3`.
- `"*"` applies to non-workspace packages only, so workspace crates keep full
  debug info, as the item intends.

**Placement constraints, recorded in PP-954**

- The vendored-shim drift marker hashes the first line that starts with
  `minisign-verify` (`tasks/build.py:456-460`). No new line may start that way.
- `cli/vcs-cli/src/report.rs:244-265` slices `[profile.release]` up to the next
  `\n[`. It must not find both `panic` and `abort` in that slice.

**Related tests and checks**

- Dev-profile pins belong in `tests/unit/tasks/test_cargo_profiles.py`, which
  already pins the `minisign-verify` override.
- PP-959's `development_build` gate in `cli/launcher/tests/version.rs:88-96`
  assumes no profile overrides `debug-assertions`.

**Effects to expect**

- The trial changes the size of the debug launcher (76 MB on macOS). PP-954's
  speed ratios were measured against that size.
- macOS uses `split-debuginfo = "unpacked"`, so the link-time gain is likely
  larger on Linux.

### 8. The measurement harness

**What `measure:build` does**

- The task is at `tasks/measure.py:3705-3771`.
- It runs `mise run --output prefix --continue-on-error default`.
- It counts units with the regex
  `(?:^|\s)(?P<kind>Compiling|Checking|Documenting) \S+ v`, applied to lines
  that carry a mise `[task]` prefix (`tasks/shared/build_measurement/timeline.py:25,321-332`).
- `Fresh` is not counted.

**What `--cache-state cold` clears**

- It skips priming.
- Before every timed run it removes `cli/target`,
  `cli/visualiser/frontend/node_modules` and `cli/visualiser/frontend/dist`
  (`tasks/shared/build_measurement/locations.py:19-23`).
- It does **not** clear:
  - `cli/.pup`
  - `~/.cargo`
  - the toolchains or installed tools
- `--isolate` is refused with cold.

**What `measure:compare-builds` reports**

- The task is at `tasks/measure.py:3774-3810`.
- It prints unit lines (`units compiling/checking/documenting/total`) only when
  every run inside each record has identical totals.
- It reports differing conditions but never refuses a comparison.
- It does not check that the two records share a base commit. The item's "same
  base" rule is therefore the operator's job.
- With a `--runs 1` previous record, the wall-clock noise verdict is always
  "no spread to judge noise".

**What it cannot see**

- Units from `build_launcher()` and `build_shim()`, which run with `--quiet`
  and `capture_output=True`.
- Units from the release-guard cargo calls: R2 inherits stdio that pytest
  captures, and R3 uses `capture_output=True`.
- A change that moves the shim build into a mise task would add units to the
  counted total.

**Kept records**

- No cold record has been kept; every kept `build_*` record is `warm-no-op`.
- The only cold figures are:
  - an unkept run, `build_2026-11-01T220320Z_engywook_cold_devtools`: 1,835
    units, 435.5 s;
  - the research's ad-hoc 2,015.
- No tool counts compile configurations. The research's 15 came from a manual
  static mapping (research document, lines 118-120 and 355-370).

### 9. Open Question 2: does any lane build each binary on its own?

No, apart from the visualiser and the shim.

**Every combined or workspace-wide compile**

| Configuration | Selection |
|---|---|
| D | shares one workspace resolve (section 2) |
| C3 | `--workspace --all-features` |
| I1 | `--workspace --exclude accelerator-visualiser --all-features` |
| N2 | no selection |
| R1, R2, R3 | several `--bin` roots without `-p`, so a workspace resolve |

**The only per-package compiles**

- The visualiser's own compiles, V1-V3, C1 and C2.
- `-p accelerator-verify`.
- `public-api:check`'s `-p <crate>`:
  - It covers only 17 library crates.
  - It exempts every composition root (`tasks/public_api.py:73-91`).
  - It runs rustdoc on nightly.

**How release builds compare**

- Shipped release binaries come from one
  `cargo zigbuild --release --target <triple> --manifest-path cli/Cargo.toml`
  per triple, with no package selection (`tasks/build.py:443-448`).
- So release is unified across the workspace too.
- A dependency feature that one binary uses but does not declare is hidden in
  every lane today, and also in how release ships. It would surface only if the
  binary were built alone, for example with `cargo build -p <pkg>`.

**The nearest per-package checks**

- `cargo tree -e features -p ...` in `tests/integration/deny/*`.
- It inspects the dependency graph and compiles nothing.

## Code References

**Dev builds**
- `tasks/shared/dev_builds.py:19,48,55-65,68-78` – loopback set, `LAUNCHER`,
  `DEV_BUILDS` and `cargo_build_command`
- `tasks/build.py:302-312` – `server_dev`
- `tasks/build.py:315-330` – `cli_dev`
- `tasks/shared/paths.py:35-47` – `DISPATCHED_SUBBINARIES`
- `mise.toml:227-273` – dev build leaves
- `mise.toml:921-923` – `default`
- `tests/unit/tasks/test_mise.py:59-131,188-242` – pins the build edges and the
  one-leaf-per-group shape
- `tests/unit/tasks/test_dev_builds.py:35-128` – pins `DEV_BUILDS` and the
  command shape

**In-pytest builds**
- `tests/support/artefacts.py:22-34,56-65,68-89,92-107` – in-pytest builds and
  claims
- `tests/integration/support/installation_fixtures.py:33-35` – `shim_bin`, the
  single switch point

**Workspace and profiles**
- `cli/Cargo.toml:3-54` – resolver 3, 48 members, no `default-members`
- `cli/Cargo.toml:295-305` – profiles
- `tests/unit/tasks/test_cargo_profiles.py:4-12` – profile pin

**Lint, test and check lanes**
- `tasks/lint/server.py:15-30` – the visualiser clippy passes
- `tasks/lint/cli.py:5-16` – the workspace clippy pass
- `tasks/test/unit.py:41-50` – visualiser test passes
- `tasks/test/integration.py:48-57` – visualiser test passes
- `tasks/test/cli.py:58-63,174-179,392-414,462-476` – instrumented
  `test:unit:cli` and its recompile guard
- `tasks/test/integration.py:234-242` – `arxiv_queue_stress`, the real owner of
  `-p accelerator-research --features test-loopback`
- `tests/integration/release_guard/test_release_guard.py:37-92,134-166` –
  release-guard builds and check
- `tasks/build.py:411-416` – fixture-size release build
- `tasks/build.py:443-448` – unified release cross-compile
- `tasks/public_api.py:15-33,115-129` – 17 per-crate nightly resolves

**Measurement**
- `tasks/shared/build_measurement/timeline.py:25,321-332` – unit counting
- `tasks/shared/build_measurement/locations.py:19-23` – what cold deletes

**Feature-gated tests**
- `cli/visualiser/server/src/assets.rs:57,69-81,83-138,141-335` – feature-gated
  serving code and tests
- `cli/jira-cli/tests/flow_seam.rs:74` – a negative test that compiles out under
  `--all-features`
- `cli/launcher/src/main.rs:1013-1128` – `mod test_release`, the launcher
  loopback tests

## Architecture Insights

- **Feature unification follows package selection, not target selection.** In a
  virtual workspace without `default-members`, every call without `-p` resolves
  the whole workspace. That is why the debug `--bin` builds already share one
  resolve, why the release cross-compile is unified, and why the
  `--manifest-path cli/visualiser/server/Cargo.toml` calls form their own
  family of resolves.
- **The `DevBinary`/`DEV_BUILDS` model is in the right place for a collapse.**
  `cargo_build_command` already takes many binaries. A collapse is a change in
  how groups are formed, plus the mise and test wiring around them.
- **Freshness depends on how claims work.** The in-pytest helpers rely on
  cargo's fingerprints plus a per-process copy (claim) of the binary. Any
  selection that changes a root's resolve, or its build-script chain, relinks
  `cli/target/debug/<bin>` in place.
- **The stated lever and the actual cost differ.** The research named "fewer
  configurations" as the lever. But most configurations differ in mode
  (build, test, check, rustdoc), profile or target directory, and those can
  never share artefacts. Only the visualiser's resolves and clippy's C1 differ
  in features alone.
- **Local and CI layouts differ.** CI runs lanes on separate runners with
  separate `cli/target` directories, so lock contention is local only, as the
  research found. Fewer invocations helps locally; fewer units helps both.

## Historical Context

- `meta/research/codebase/2026-10-28-full-build-duration-contention-and-slowness.md`
  – source research.
  - It covers the 15-configuration table, B2 and B5, the 2,015 units, and the
    33 invocations on `.cargo-lock` (about 440 s of waiting).
  - Its claim that each `--bin` gets its own closure is contradicted above.
- `meta/plans/2026-10-06-PP-881-crate-dependencies-adr-0069.md:383-400` – where
  the per-binary leaves and the loopback invariant were decided.
- `meta/work/PP-954-...md` and `meta/plans/2026-11-11-PP-954-...md`:
  - the `minisign-verify` override and its placement constraints;
  - `claim_task_built`;
  - the shim's task deferred to this item;
  - the 58.8 s CI lock wait;
  - speed ratios measured against the 76 MB launcher.
- `meta/work/PP-959-...md:143-149,178-186,239-242` and
  `meta/plans/2026-11-30-PP-959-...md:741-814,1330-1360,1550-1552`:
  - The no-recompile criteria are manual `CARGO_LOG=cargo::core::compiler::fingerprint=info`
    checks with positive controls.
  - `pup:check` legitimately re-checks `accelerator` and the visualiser.
  - The visualiser's `build.rs` watches `dist/` only in release.
  - The `development_build` gate assumes `debug-assertions` is not overridden.
- `meta/plans/2026-10-30-PP-960-build-performance-measurement-harness.md`
  (Phase 7, around line 2978, and Phase 9) – cold cache semantics and
  comparison output. It records the unkept cold run (1,835 units).
- `meta/decisions/ADR-0050-mise-invoke-task-runner.md` – a thin `depends` graph
  in `mise.toml`, with logic in invoke. No ADR covers feature handling or the
  shape of the dev builds.

## Related Research

- `meta/research/codebase/2026-10-28-full-build-duration-contention-and-slowness.md`
- `meta/research/codebase/2026-10-30-PP-960-build-performance-measurement-harness.md`
- `meta/research/codebase/2026-11-10-PP-954-bootstrap-test-suites-fast-and-hermetic.md`
- `meta/research/codebase/2026-11-30-PP-959-stop-rebuilding-unchanged-inputs.md`
- `meta/research/codebase/2026-11-13-PP-955-remove-repeated-work-from-the-rust-test-lanes.md`

## Method: unit-graph measurement

All graphs were produced without compiling, from `cli/`'s parent directory, with
`cargo +nightly-2026-01-22 <cmd> --unit-graph -Z unstable-options --locked --offline`.
Selections:

- debug roots: `build --manifest-path cli/Cargo.toml --bin <name> [--features ...]`
- shim: `-p accelerator-verify`
- combined builds: several `--bin` arguments in one call
- visualiser: `build|test ... --manifest-path cli/visualiser/server/Cargo.toml`
- clippy proxies: `check --all-targets`
- release-guard: `build|check --release` with the same
  `CARGO_PROFILE_RELEASE_DEBUG_ASSERTIONS` values the lane uses
- public-api proxy: `check -p <crate> --lib`

A unit's identity is a hash of its package id, target name, mode, sorted
features and profile settings (the profile name is excluded), and recursively
its dependencies' identities.

Caveats:

- The unit graph comes from the pinned nightly cargo. Feature resolution is
  assumed to match stable 1.90.
- Counts include `run-custom-build` units, which print no `Compiling` line.
  Excluding them, the six reachable debug roots hold 1,772 compile units summed
  and `reach` holds 452, so ratios and differences carry over but absolute
  totals will not match `measure:build`'s counts.
- Clippy is approximated by `cargo check`.

## Open Questions

1. **Reframing Requirement 1.** Its real effect is fewer invocations and less
   lock contention, not fewer units. Including the six binaries nothing
   reachable builds today adds about 41 units. Should the collapse cover only
   the binaries some lane needs, or should the first acceptance criterion rest
   on other levers: dropping C1, aligning the visualiser's resolves, and
   giving the shim a mise task?
2. **Defining "configuration".** The second acceptance criterion needs a
   definition. Counted per `--bin` root, today's count is 18. Counted by
   distinct resolve and target directory, the debug roots are already one
   configuration.
3. **Invisible builds.** Should `measure:build` count cargo output from the
   in-pytest and release-guard builds? Otherwise, should the first acceptance
   criterion use a unit-graph count instead of counting `Compiling` lines?
   Release-guard's ~1,038 units are the largest uncounted block.
4. **The `flow_seam.rs` negative tests.** Where should
   `a_loopback_override_is_refused_without_the_test_feature` run, given that
   `test:unit:cli` uses `--all-features`? The fifth requirement ("every test
   still runs") cannot be shown for it today.
5. **Unifying the visualiser's build and test resolves.** Should V1 and V2
   share a resolve, for example by making the dev-dep-only features (tokio
   `process`) normal features? V1 and V2 share only 194 of 226 units today.
6. **Unmeasured costs.** `pup:check`'s `cli/.pup` configuration was not
   unit-graphed, and cold runs do not clear `cli/.pup`. How large is it?
