---
type: "codebase-research"
id: "2026-12-17-PP-1039-make-the-cargo-cache-self-correcting"
title: "What PP-1039 touches: rust-cache steps, cargo calls, pins and the include-flate patch"
date: "2026-12-17T13:44:58+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1039"
parent: "work-item:PP-1039"
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed", "codebase-research:2026-12-06-PP-958-cut-rust-compile-cost"]
topic: "What PP-1039 touches: rust-cache steps, cargo calls, pins and the include-flate patch"
tags: ["research", "codebase", "build-system", "ci", "github-actions", "rust-cache", "caching", "cargo", "cargo-pup", "cargo-llvm-cov", "cargo-deny", "include-flate", "workflow-tests"]
revision: "70cdd5b30d1549f3c47c466471ca5c00fd55aacd"
repository: "accelerator"
last_updated: "2026-12-17T13:44:58+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# What PP-1039 touches: rust-cache steps, cargo calls, pins and the include-flate patch

**Date**: 2026-12-17 13:44 UTC
**Author**: Toby Clemson
**Git Commit**: 70cdd5b30d1549f3c47c466471ca5c00fd55aacd
**Branch**: none (jj workspace `build-system`, on top of `PP-1014-fast-trustworthy-ci-feedback`)
**Repository**: accelerator

## Research Question

Work item `meta/work/PP-1039-make-the-cargo-cache-self-correcting.md`: what
in the codebase does each requirement touch, before an implementation plan
is written? The epic (PP-1014) and the pipeline research
(`meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`) are
context and are not repeated here, apart from the facts the plan depends on.

## Summary

- **Ten rust-cache steps, all identical except `workspaces`.** Every step
  pins `Swatinem/rust-cache@c19371144df3bb44fab255c43d04cbc2ab54d1c4`, has no
  `id:`, and sets only `workspaces` (`cli`, or `cli` plus
  `cli -> target/release-guard` in `test-integration`). None sets `key` or
  `shared-key`, and nothing reads `cache-hit`. The ten jobs match
  requirement 1's list exactly.
- **No hashed variable is set late today.** No workflow-level or job-level
  `env:` block exists. No step `env:` names a `CARGO`/`CC`/`CFLAGS`/`CXX`/
  `CMAKE`/`RUST` variable. The only `$GITHUB_ENV` writes set `RUSTUP_HOME`,
  and they come before rust-cache in the six jobs that have them. Case (b)
  passes on the current workflow. Its main blind spot is `jdx/mise-action`,
  which runs just before every rust-cache step and exports mise's
  environment.
- **Toolchain order is wrong only in `check-architecture`.** Every
  `deps:install:*` task runs as a mise `depends` edge inside the `mise run`
  steps after rust-cache. Stable Rust comes from mise-action before
  rust-cache. Nightly comes only from `deps:install:nightly`, behind
  `pup:check` and `public-api:check`. This confirms the work item's
  assumption.
- **No shared cargo helper exists.** About 25 compiling calls are
  hand-built strings passed to `context.run`. Only `test:unit:cli`'s
  `cargo test --no-run` passes a message format (`json`), and
  `tasks/shared/instrumented_build.py` already parses cargo JSON and counts
  `fresh: false` artifacts. It is the guard's natural base.
- **No task names `RUSTFLAGS` literally.** `test:unit:cli` forwards every
  line `cargo llvm-cov show-env` prints, which puts `RUSTFLAGS` in the
  environment through a parsed dict, and then sets `CARGO_TARGET_DIR`. A
  case (d) scan that looks for literal assignments will not see the named
  exception. Fingerprint variables are also set outside `tasks/`: the
  release-guard pytest sets `CARGO_PROFILE_RELEASE_DEBUG_ASSERTIONS`.
- **The patch removal is a lockfile change.** The patch is a byte copy of
  `include-flate-compress` 0.3.4 with zstd raised to 0.14.3. Its only
  consumer chain is `accelerator-visualiser` → `rust-embed`
  (`compression`) → `include-flate`. `deny.toml` has no ignore for the two
  advisories. Removing the patch also changes
  `licenses/accelerator-third-party-notices.txt`, which `notices:check`
  byte-compares.
- **The test scaffolding exists.** `test_workflows.py` already uses a
  rules-function-plus-mutations style, pins every action SHA, and has a
  nightly-isolation guard. `tests/unit/tasks/fixtures/coverage/
  cargo-units.jsonl` holds real cargo JSON. `RecordingGh` and `run_gh` in
  the pin-guard code are the `gh` client pattern. Three things are new to
  the repo: Actions annotations other than `::error`, `GITHUB_STEP_SUMMARY`,
  and a PATH-stub `gh` in a unit test.

## Detailed Findings

### 1. rust-cache steps in `.github/workflows/main.yml`

All ten steps are named `Cache cargo build`, use the same SHA with no
version comment, and set only `workspaces`.

| Job | Lines | OS | `workspaces` | RUSTUP_HOME routed | Compiling tasks the job runs |
|---|---|---|---|---|---|
| `test-unit` | `:49-56` | ubuntu, macOS | `cli` | yes (`:35-36`) | `test:unit` → `test:unit:cli`, `test:unit:visualiser` |
| `test-integration` | `:96-108` | ubuntu, macOS | `cli`, `cli -> target/release-guard` | yes (`:84-85`) | `test:integration` (builds `build:cli:dev`, `build:server:dev`, visualiser tests, fixture-size, release-guard) |
| `test-e2e` | `:155-158` | ubuntu-24.04, macOS | `cli` | **no** | `test:e2e` → `build:server:dev` |
| `test-visual-regression` | `:181-184` | ubuntu | `cli` | **no** | `test:e2e:visualiser:docker` → `build:server:dev` |
| `check-visualiser-server` | `:244-247` | ubuntu | `cli` | yes | `server:check` → `lint:server:check` |
| `check-cli` | `:281-284` | ubuntu | `cli` | yes | `cli:check` → `lint:cli:check` |
| `check-architecture` | `:337-342` | ubuntu | `cli` | yes | `pup:check`, `test:integration:pup`, `public-api:check` |
| `check-attribution` | `:389-394` | ubuntu | `cli` | yes | `notices:check`, which compiles nothing in the workspace; `cargo about generate` plus `cargo install cargo-about` |
| `prerelease` | `:698-702` | macOS | `cli` | **no** | `prerelease:prepare` → cross-compiles with `cargo zigbuild` |
| `release` | `:844-848` | macOS | `cli` | **no** | `release:prepare`, then `prerelease:prepare` |

- **Step order** in every job: checkout, then RUSTUP_HOME routing where it
  exists, then `jdx/mise-action@e6a8b39…` (`install: true`, `cache: true`),
  then rust-cache, then the `mise run` steps. The tool installs
  (`deps:install:nightly`, `:pup`, `:public-api`, `:cargo-about`,
  `:rust-targets`) are `depends` edges in `mise.toml`, so they run after
  rust-cache.
- **`check-architecture`.** Requirement 1 needs a new
  `mise run deps:install:nightly` step between mise-action and rust-cache.
  The stale comment is at `main.yml:344-349`: "Both tools are rebuilt from
  source each run — neither has a trustworthy per-OS prebuilt checksum."
- **`prerelease` and `release`.** Their comments at `:694-697` and
  `:840-843` still say "both workspaces", though only `cli` is listed.
  Their run order also differs: `create-github-app-token` and checkout come
  before mise-action. `prerelease` is the job PP-1033 also edits.
- **Permissions.** main.yml has no workflow-level `permissions:`. Only
  `prerelease` and `release` (`:662-665`, `:808-811`) declare job
  permissions among the ten jobs: `id-token`, `contents` and `attestations`,
  all `write`. `actions: write` appears nowhere. Adding it to the eight
  jobs that declare nothing turns them from the repository default into an
  explicit set, so each needs at least `contents: read` as well.
- **`host:cpu-counts`** runs only in `test-integration`
  (`main.yml:125-126`, step "Report the runner's CPU counts"). Two tests
  pin it to that job: `test_workflows.py:756-769`. Adding it to `test-unit`
  follows the same shape.
- **Cargo jobs without rust-cache**: `check-supply-chain` (`deny:check`,
  no compile) and `check-measure-harness` (smoke path, no cargo build).
  Neither is in scope.
- **`runtime-pin-guard.yml`** has no Rust work.

### 2. Hashed variables and `$GITHUB_ENV` (case b)

- No workflow-level or job-level `env:` exists in main.yml.
- Step `env:` blocks name only `CHECK_RESULTS`, `SMOKE_PLATFORM`,
  `GH_TOKEN`, `ACCELERATOR_RELEASE_SECRET_KEY` and `RELEASER_TOKEN`.
- `$GITHUB_ENV` writes: seven `echo "RUSTUP_HOME=…" >> "$GITHUB_ENV"`, all
  before rust-cache (`:36, :85, :226, :266, :300, :326, :377`).
  `RUSTUP_HOME` is a `RUST*` variable, so it is already hashed in those six
  jobs, and the `check-supply-chain` write has no rust-cache. The case (b)
  rule must accept these writes, which are set before rust-cache, as
  correct.
- `mise.toml` `[env]` (`:3-4`) sets only the Python venv. There are no
  per-task `env` tables.
- **Blind spot**: `jdx/mise-action` exports mise's environment through
  `$GITHUB_ENV` before rust-cache. The repo cannot show whether that
  includes `CARGO_HOME`, `RUSTUP_TOOLCHAIN` or similar. Because it runs
  before rust-cache, anything it sets is hashed. This is consistent, not
  stale.

### 3. Compiling cargo calls under `tasks/` (requirement 4, case f)

None of these passes `--target-dir`. All build into `cli/target` unless
noted. The constants are in `tasks/shared/paths.py:18-31`:
`CLI_WORKSPACE_CARGO_TOML` = `cli/Cargo.toml`, and `CARGO_TOML` is the
server manifest.

| Call | Location | Task | CI job | Notes for the guard |
|---|---|---|---|---|
| `cargo build` (server, dev-frontend) | `tasks/build.py:300-303` | `build:server:dev` | integration, e2e, visual-regression | plain `context.run` |
| `cargo build` (argv from `cargo_build_command`) | `tasks/build.py:313`, `tasks/shared/dev_builds.py:70-104` | `build:cli:dev` | integration | the only existing argv builder |
| `cargo build --release` (fixture binaries) | `tasks/build.py:394-399` | `build:cli:fixture-size` | integration | `pty=True` merges stdout and stderr |
| `cargo zigbuild --release --target …` | `tasks/build.py:374-378, 427-431` | `build:server:cross-compile`, `build:cli:cross-compile` | prerelease, release | `pty=True`; zigbuild sets its own CC and linker environment |
| `cargo build --release` | `tasks/build.py:323` | `build:server:release` | release path | |
| `cargo clippy … -D warnings` | `tasks/lint/cli.py:6-17` | `lint:cli:check` | check-cli | inside `held_for_compiling()` |
| `cargo clippy` (server) | `tasks/lint/server.py:17-22` | `lint:server:check` | check-visualiser-server | |
| `cargo test --lib` ×2 | `tasks/test/unit.py:41-50` → `filters.py:149-165` | `test:unit:visualiser` | test-unit | stdout parsed for `test result:` lines |
| `cargo test --test '*'` | `tasks/test/integration.py:49-58` | `test:integration:visualiser` | integration | same parser |
| `cargo test --no-run --message-format=json` | `tasks/test/cli.py:63, 331-343` (`_settled_build`) | `test:unit:cli` | test-unit | **already JSON**; parsed by `UnitListing`; a rebuild triggers a second build |
| `cargo nextest list … --message-format json` | `tasks/test/cli.py:208-241` | `test:unit:cli` (filtered only) | — | stdout must be one nextest JSON document |
| `cargo nextest run` | `tasks/test/cli.py:141-155, 414-436` | `test:unit:cli` (coverage off) | — | stderr grepped for `Compiling` |
| `cargo llvm-cov nextest --no-report` | `tasks/test/cli.py:172-181` | `test:unit:cli` | test-unit | derives its own RUSTFLAGS; must match the pre-build |
| `cargo test --no-run --message-format=json` (sweep) | `tasks/test/cli.py:501-515` | `test:unit:cli` | test-unit | must rebuild nothing |
| `cargo nextest run --profile contract` | `tasks/test/integration.py:160-167` | `test:integration:tracker-contract` | opt-in | `pty=True` |
| `cargo nextest run … arxiv_queue_stress` | `tasks/test/integration.py:237-242` | `test:integration:arxiv-queue-stress` | opt-in | `pty=True` |
| `cargo +nightly pup` | `tasks/pup.py:18-22` (cwd `cli/`) | `pup:check` | check-architecture | builds into `cli/.pup` (`.gitignore:24`) |
| `cargo +nightly public-api … -p <crate>` | `tasks/public_api.py:116-129` | `public-api:check` | check-architecture | stdout is byte-compared to a snapshot |
| `cargo build` / `cargo test --release` | `tasks/measure.py:2906-2925, 3637-3662` | `measure:*` | not a rust-cache job | out of scope |

- **Non-compiling calls** need not use the helper: `cargo fmt`, `cargo
  deny`, `cargo metadata` (`tasks/shared/cargo_metadata.py:14-29`,
  `tasks/version.py:67-71`), `cargo about generate` (`tasks/notices.py:
  233-240`), `cargo llvm-cov clean/show-env/report`, `cargo install`
  (`tasks/deps.py`), `cargo fetch`, and `cargo --version`.
- **Compiling calls outside `tasks/` in rust-cache jobs**:
  - `tests/integration/release_guard/test_release_guard.py:52-73,
    145-165`: `cargo build --release` and `cargo check --release` into
    `cli/target/release-guard`, setting `CARGO_TARGET_DIR` and
    `CARGO_PROFILE_RELEASE_DEBUG_ASSERTIONS` (`true` and `false`).
  - `tests/support/artefacts.py:81-115`: the `build:cli:dev` argv plus
    `--quiet`.
  - `tests/integration/pup/test_import_rule.py:138-145`: `cargo pup` in a
    temporary probe workspace.

  Requirement 4 and case (f) speak of "a task". Whether these test-side
  calls must go through the helper is not settled.
- **Candidate unguarded calls**: `cargo public-api` (stdout is the API
  text); `cargo nextest list` (one JSON document); the nextest and
  llvm-cov-nextest runs (`--message-format` pass-through is not shown in
  the repo); `pty=True` builds, which would need `pty=False` to parse
  JSON.
  - Those runs follow the JSON-emitting `cargo test --no-run` over the same
    units, so in `test:unit:cli` the guard can sit on C16.
  - `json-render-diagnostics` keeps stdout as JSON and moves rendered
    diagnostics to stderr, where `_settled_build`'s `Compiling` grep looks.
- **Existing building blocks**:
  - `tasks/shared/instrumented_build.py`: `UnitListing.parse` (`:31-58`),
    which counts `compiler-artifact` with `fresh: false`, and
    `_json_messages` (`:142-149`), which skips non-JSON lines.
  - `tasks/shared/cargo_metadata.py`: `workspace_packages()`. The
    path-dependency rule needs the full graph with `--no-deps` removed, or
    `resolve`.
  - `tasks/shared/frontend_dist.py:58`: `held_for_compiling()`.
  - `tasks/test/filters.py`: `run_libtest_lane`, `run_nextest_lane`.
- **Tests that pin exact cargo command strings** will move with the
  helper:
  - `tests/unit/tasks/test_dev_builds.py:73-218`
  - `test_artefacts.py:49`
  - `test_lint.py:189`
  - `test_cargo_and_node_lanes.py:156,167`
  - `test_rust.py:278,844`
  - `shared_fixture_doubles.py:113,166`

### 4. Fingerprint variables set by tasks (case d)

- The only fingerprint-relevant variable a task sets by name is
  `CARGO_TARGET_DIR`, at `tasks/test/cli.py:495-498`. It points at
  `cli/target/llvm-cov-target`, which is inside the cached `cli/target`.
  `CARGO_TARGET_DIR` is not on the work item's fingerprint-variable list.
- `RUSTFLAGS` reaches the instrumented build indirectly:
  `_instrumented_environment` (`tasks/test/cli.py:484-498`) runs
  `cargo llvm-cov show-env`, `parse_build_environment`
  (`instrumented_build.py:133-139`) turns its `KEY=value` lines into a
  dict, and the whole dict becomes `env=`. The literal string `RUSTFLAGS`
  does not appear in that code path. Case (d) must therefore model "env
  from `show-env`" as setting `RUSTFLAGS` (and whatever else 0.8.7 prints),
  or the named exception never matches anything.
- `CARGO_TERM_QUIET=false` (`tasks/test/cli.py:67`) affects output only.
- `cargo zigbuild` sets compiler and linker variables inside its own
  process. These are not task assignments. They depend on the
  `cargo-zigbuild` and `ziglang` versions in `pyproject.toml:20-21` and
  `uv.lock`.
- Outside `tasks/`: release-guard's `CARGO_PROFILE_RELEASE_DEBUG_ASSERTIONS`
  (see §3). Case (d) scans only `tasks/` and `mise.toml`, so it will not
  flag this. It is stable between runs, so it does not make the cache stale.

### 5. Pins and the pin fragment

- **`tasks/shared/rust.py`**: plain module constants.
  - `RUST_NIGHTLY = "nightly-2026-01-22"` (`:13`)
  - `PUP_VERSION = "0.1.8"` (`:20`)
  - `PUBLIC_API_VERSION = "0.52.0"` (`:27`)
  - `ABOUT_VERSION = "0.9.2"` (`:35`)

  No test reads the file as text; tests import the constants
  (`tests/unit/tasks/test_deps.py:8`). A workflow step that reads only one
  job's pins can import the constants (`python -c`, or a module under
  `tasks/shared/`) rather than parse text.
- **`mise.toml`**:
  - Stable Rust: `:10`,
    `rust = { version = "1.90.0", components = "rustfmt,clippy" }`.
  - cargo-llvm-cov: `:33`, `"aqua:taiki-e/cargo-llvm-cov" = "0.8.7"`.
    `mise.lock:70-79` pins the same version with checksums.
  - `test_msrv_coherence.py:15-18` already reads the rust pin in either
    string or table form, using `tomllib`.
- **Pin fragment, job by job**:

  | Job | Pins |
  |---|---|
  | `check-architecture` | `PUP_VERSION`, `PUBLIC_API_VERSION` |
  | `check-attribution` | `ABOUT_VERSION` |
  | `test-unit` | cargo-llvm-cov, through the instrumented `test:unit:cli` |
  | the other seven jobs | none (empty fragment) |

  - `deps:install:pup` is reached from `pup:check` and
    `test:integration:pup` (`mise.toml:495, 794`).
  - `deps:install:public-api` is reached from `public-api:check` and
    `public-api:update` (`:799, 804`).
  - `deps:install:cargo-about` is reached from `notices:check` and
    `notices:update` (`:809, 814`).
- **Tool installs** (`tasks/deps.py`):
  - pup: `cargo +{RUST_NIGHTLY} install cargo_pup --version … --locked`
    (`:101-122`).
  - public-api: `cargo install cargo-public-api …` on **stable**
    (`:134-154`).
  - cargo-about: `cargo install cargo-about … --features cli`
    (`:166-183`).

  Each skips when `<tool> --version` reports the pin. None uses `--root`
  or `CARGO_HOME`, so binaries land in `~/.cargo/bin`, which rust-cache's
  `cache-bin` saves.
- **Where the pin-fragment step runs.** It runs after mise-action, so
  Python and invoke are available. PP-961 says the item adds no CI-only
  task, and ADR-0050 says logic lives in Python under `tasks/`, not in
  `mise.toml` or workflow shell. This points to a small module under
  `tasks/shared/` called by a non-task entry point. The plan must choose
  that entry point (see Open Questions).
- **`host:cpu-counts`**: `tasks/host.py:15-30` prints four
  `label: value` lines. Tests are in
  `tests/unit/tasks/test_host_cpu_counts.py`.

### 6. `cli/Cargo.toml`, the patch, the lock and cargo-deny (requirement 6)

- **`cli/Cargo.toml`** is a virtual workspace (`[workspace]`, no
  `[package]`) with 48 members.
  - `exclude = ["patches/include-flate-compress"]` (`:54`).
  - Profiles (`:298-314`): `[profile.release]` sets `strip = true` and
    `lto = "thin"`. `[profile.dev.package.minisign-verify]` sets
    `opt-level = 3`. `[profile.dev.package."*"]` sets
    `debug = "line-tables-only"`.
  - `[patch.crates-io]` (`:316-321`) has a four-line comment.
  - There is no `.cargo/config.toml` and no `rust-toolchain(.toml)` in the
    project.
- **`cli/patches/include-flate-compress/`** holds `Cargo.toml`, `LICENSE`
  and `src/lib.rs`. It is the 0.3.4 normalised manifest with
  `zstd = "0.14.3"` (`:40-42`), plus the upstream source.
- **`cli/Cargo.lock`**:

  | Crate | Version | Lock lines | Source |
  |---|---|---|---|
  | `include-flate` | 0.3.4 | `:2768` | registry |
  | `include-flate-codegen` | 0.3.4 | `:2778` | registry |
  | `include-flate-compress` | 0.3.4 | `:2791` | none (path crate) |
  | `rust-embed`, `rust-embed-impl`, `rust-embed-utils` | 8.12.0 | `:4275-4311` | registry |
  | `zstd` | 0.14.3 | `:6165` | registry |
  | `zstd-safe` | 8.2.0 | `:6174` | registry |
  | `zstd-sys` | 2.1.2+zstd.1.5.7 | `:6183` | registry |

  There is one zstd version only. The sole consumer is
  `cli/visualiser/server/Cargo.toml:40-43`, which sets
  `rust-embed = { version = "8", features = ["compression",
  "include-exclude"], optional = true }`, behind the default `embed-dist`
  feature.
- **`cli/deny.toml`**:
  - `[sources]` allows crates.io only.
  - `[bans]` sets `multiple-versions = "deny"`.
  - `[advisories]` has a single ignore, RUSTSEC-2026-0543 (chrono), and
    no ignore for RUSTSEC-2026-0391 or -0398. The comment at `:32-35`
    makes "upgrade, patch or vendor" the policy for vulnerability-class
    advisories.

  `deny:check` (`tasks/deny.py:6-20`) runs
  `cargo deny check advisories licenses bans sources` from `cli/`.
- **What changes with the lock**:
  - `licenses/accelerator-third-party-notices.txt` lists
    include-flate-compress 0.3.4 (`:5682-5685`) and its siblings. A
    version bump changes it, so `notices:update` must run, or
    `notices:check` fails.
  - `cli/licence-audit/new-trees.txt` is a stale snapshot. It still shows
    zstd 0.13.3. It is not checked.
- No test or task refers to the patch. `test_cargo_profiles.py` pins only
  the two dev-profile entries, not `[patch]` or `[profile.release]`.

### 7. Existing tests the new ones sit beside

- **`tests/unit/tasks/test_workflows.py`** (878 lines):
  - Loading: `yaml.safe_load` on the real file. `on:` parses as `True`.
  - Helpers:
    - `_all_steps` (`:121`)
    - `_step_action` (`:308`), which splits `uses` at `@`
    - `_step_index` (`:750`)
    - `_job_run_text` (`:494`)
  - Style: an `_invariants(wf)` function that raises `AssertionError`, one
    test on the real workflow, and a parametrised list of named mutation
    functions applied to `copy.deepcopy(wf)`. Each must make it raise
    (`:410-467`, `:633-656`). This is the existing form of "one fixture
    per broken rule". It asserts only that the function raises, not which
    rule raised. Requirement 7 wants the reported rule checked too.
  - `:700-744` pins every action to a 40-hex SHA. A case (e) rule
    tightens this for rust-cache to one specific SHA.
  - The nightly isolation guard (`:479-537`) treats any job whose `run:`
    text contains `deps:install:nightly` as a nightly consumer. The new
    `check-architecture` step stays compliant, but the step must not be
    added to any other job.
- **`tests/unit/tasks/test_cargo_profiles.py`** loads `cli/Cargo.toml`
  through `tasks.shared.paths.load_toml`.
- **Cargo JSON fixtures**: `tests/unit/tasks/fixtures/coverage/
  cargo-units.jsonl` is real captured output. Tests derive variants in the
  test itself (`test_instrumented_build.py:17-59`). `cargo metadata`
  fixtures are synthetic dict builders (`test_crate_dependencies.py:
  19-70`).
- **`gh` client pattern**: `tasks/shared/vendor/pin_guard/
  github_issues.py:32-62`.
  - `GhRunner` Protocol.
  - `run_gh` calls `subprocess.run(["gh", …], check=True,
    capture_output=True, text=True, timeout=30)` and maps errors to a
    domain error.
  - The adapter takes the runner by injection.
  - Unit tests use `RecordingGh` (`test_vendor_pin_guard_github_issues.
    py:23-30`) and monkeypatch `subprocess.run` (`:156-202`).
- **PATH-stub executables** exist only in integration tests:
  - `tests/integration/research/test_lexer_differential.py:91-94,
    296-301` logs `"$*"`, which loses argument boundaries. Print one
    argument per line for exact argv.
  - `tests/unit/tasks/test_vendor_assemble.py:118-121` has an
    `_executable` helper.
- **Annotations and summaries**:
  - The only annotation in `tasks/` is `::error` in
    `tasks/github.py:43-46`.
  - Nothing references `::warning::` or `GITHUB_STEP_SUMMARY`.
  - `GITHUB_REF` is read nowhere. The nearest pattern is
    `HoldPoint.from_environment(environ: Mapping)`
    (`tasks/shared/shared_fixtures/runs.py:318-327`), which takes the
    environment as a parameter.
- **Placement**:
  - Shared-module tests go in `tests/unit/tasks/shared/test_<module>.py`,
    with fakes in `tests/unit/tasks/shared/doubles.py`.
  - Fixture data goes in `tests/unit/tasks/fixtures/<topic>/`.
  - No `__init__.py`; tests run with `--import-mode=importlib`.
  - pyrefly picks up new `tasks/shared/` modules automatically
    (`pyproject.toml:157-160`).

## Code References

- `.github/workflows/main.yml:49-56, 96-108, 155-158, 181-184, 244-247, 281-284, 337-342, 389-394, 698-702, 844-848`: the ten rust-cache steps
- `.github/workflows/main.yml:344-349`: stale "rebuilt from source" comment
- `.github/workflows/main.yml:125-126`: `host:cpu-counts` step (`test-integration` only)
- `.github/workflows/main.yml:662-665, 808-811`: the only job permissions among the ten jobs
- `tasks/test/cli.py:63-67, 158-188, 315-343, 414-436, 484-515`: `test:unit:cli` build, instrumented environment, settled build and sweep
- `tasks/shared/instrumented_build.py:22-66, 133-149`: cargo JSON parsing and `show-env` parsing
- `tasks/shared/dev_builds.py:70-104`: `build:cli:dev` argv builders
- `tasks/build.py:300-433`: dev, release, fixture-size and cross-compile builds
- `tasks/lint/cli.py:6-17`, `tasks/lint/server.py:17-22`: clippy
- `tasks/pup.py:18-22`, `tasks/public_api.py:116-162`: nightly tools
- `tasks/deps.py:44-183`: nightly and tool installs, with presence probes
- `tasks/shared/rust.py:13-35`: tool and nightly pins
- `mise.toml:3-4, 10, 33, 70-95, 887-890`: env, rust pin, llvm-cov pin, deps tasks, cpu-counts
- `cli/Cargo.toml:54, 298-321`: exclude, profiles, patch
- `cli/patches/include-flate-compress/Cargo.toml:1-2, 40-42`
- `cli/Cargo.lock:2768-2797, 4275-4311, 6165-6191`
- `cli/deny.toml:19-38, 112-187`; `tasks/deny.py:6-20`
- `licenses/accelerator-third-party-notices.txt:5602, 5682-5685, 5891`
- `tests/unit/tasks/test_workflows.py:410-467, 479-537, 700-769`
- `tests/unit/tasks/test_cargo_profiles.py:4-20`
- `tests/unit/tasks/fixtures/coverage/cargo-units.jsonl`
- `tasks/shared/vendor/pin_guard/github_issues.py:32-62`; `tests/unit/tasks/test_vendor_pin_guard_github_issues.py:23-30, 156-202`
- `tests/integration/release_guard/test_release_guard.py:52-73, 145-165`

## Architecture Insights

- The workflow is thin and the logic lives in mise tasks backed by invoke
  (ADR-0050). Every tool install runs inside a task after rust-cache. So
  any input rust-cache must see has to be lifted into an explicit step:
  nightly, and the pin fragment.
- Cargo is invoked by string concatenation per task. Only `build:cli:dev`
  has an argv builder. A shared helper is a new seam across about a dozen
  modules.
- `test:unit:cli` already treats a rebuild as a signal (`_settled_build`,
  `listing.rebuilt`, the `Compiling` grep). That machinery is the closest
  thing to the guard, and the helper must not break its stdout and stderr
  contracts.
- Workflow invariants are enforced by parsing the real YAML and checking
  rules against deliberate mutations, not by snapshot. The new cases fit
  that style.

## Historical Context

- `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`:
  - §4 "Caching" and the "Reference runs" appendix prove the mechanism:
    root manifest not hashed, exact hit never re-saved, stale run
    49881498629 against fresh run 49756386066.
  - It also notes `cli -> target/release-guard` as redundant; PP-1017
    owns dropping it.
- `meta/work/PP-1014-…md`: the decision rule, qualifying run and cache
  plan. Step 1 of the cache plan is the purge.
- `meta/reviews/work/PP-1039-make-the-cargo-cache-self-correcting-review-1.md`:
  seven passes, ending in APPROVE.
- `meta/plans/2026-12-06-PP-958-cut-rust-compile-cost.md`: added
  `debug = "line-tables-only"` (PR #292), the change that made the `main`
  entries stale. Its CI before-and-after check was never run.
- `meta/work/PP-958-cut-rust-compile-cost.md` (Drafting Notes): `pup:check`
  rebuilt 127 compiled and 354 checked crates in `cli/.pup` after a
  profile change. This is evidence for caching `cli/.pup`.
- `meta/plans/2026-07-02-PP-183-rust-toolchain-guard-rails.md`: origin of
  RUSTUP_HOME routing and the nightly-isolation workflow test.
- `meta/decisions/ADR-0050-mise-invoke-task-runner.md`: logic in Python
  under `tasks/`, unit-tested.

## Related Research

- `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
- `meta/research/codebase/2026-12-06-PP-958-cut-rust-compile-cost.md`

## Open Questions

1. **Pin-fragment entry point.** The step must run testable Python
   (requirement 8) without adding a CI-only mise task (PP-961). The
   options are `uv run python -m tasks.shared.<module> <job>`, or an
   invoke call that is not registered in `mise.toml`. The plan must
   choose.
2. **Case (d) and `show-env`.** The instrumented environment never names
   `RUSTFLAGS`. The detector has to treat the `parse_build_environment`
   result as setting the variables `cargo llvm-cov show-env` emits, or the
   (`test:unit:cli`, `RUSTFLAGS`) exception is vacuous.
3. **Compiling calls in `tests/`.** Release-guard, `tests/support/
   artefacts.py` and the pup probe test compile inside rust-cache jobs,
   and release-guard sets `CARGO_PROFILE_*`. Requirement 4 and cases
   (d)/(f) say "task". Decide whether these are in scope or listed as
   known exclusions.
4. **`cargo zigbuild` in `prerelease` and `release`.** Its compiler and
   linker variables depend on the `cargo-zigbuild` and `ziglang` versions
   in `uv.lock`, which neither rust-cache nor the pin fragment sees. Its
   calls also run with `pty=True`. Decide whether those versions join the
   release-path pin fragment and whether zigbuild is guarded or unguarded.
5. **`cargo public-api` target directory.** It is not shown in the repo.
   If its rustdoc JSON lands under `cli/target`, it is cached. Otherwise
   the out-of-cache rule applies. Verify on a run.
6. **Permissions blast radius.** Adding `permissions: actions: write` to
   eight jobs that declare nothing replaces their implicit default. The
   plan must also grant `contents: read`, and anything else checkout or
   mise-action needs.
7. **`notices:update`.** The plan must regenerate the third-party notices
   in the patch-removal step, or `notices:check` turns red.
