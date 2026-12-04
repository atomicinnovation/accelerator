---
type: "codebase-research"
id: "2026-11-30-PP-959-stop-rebuilding-unchanged-inputs"
title: "What an implementation plan for PP-959 needs to know: mise freshness for build:frontend and deps:install:node, and a profile-aware launcher build.rs"
date: "2026-11-30T00:42:23+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-959"
parent: "work-item:PP-959"
relates_to: ["codebase-research:2026-10-28-full-build-duration-contention-and-slowness", "codebase-research:2026-10-30-PP-960-build-performance-measurement-harness"]
topic: "What an implementation plan for PP-959 needs to know: mise freshness for build:frontend and deps:install:node, and a profile-aware launcher build.rs"
tags: ["research", "codebase", "build-system", "performance", "mise", "frontend", "vite", "npm", "launcher", "vergen", "rust", "measure-build"]
revision: "e62484692cea7807b972d50a09fc66ab23fdfa68"
repository: "accelerator"
last_updated: "2026-11-30T00:42:23+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# What an implementation plan for PP-959 needs to know

**Date**: 2026-11-30 00:42 UTC
**Author**: Toby Clemson
**Git Commit**: e62484692cea7807b972d50a09fc66ab23fdfa68
**Branch**: none (the jj working-copy commit has no bookmark)
**Repository**: accelerator

## Research Question

Research the codebase to inform an implementation plan for
`meta/work/PP-959-stop-rebuilding-unchanged-inputs.md`. The item has three
parts:

- **B3**: give `build:frontend` `sources` and `outputs`, with the Vite
  manifest as the only output.
- **B4**: give `deps:install:node` `sources` and `outputs`, keyed on
  `package.json` and `package-lock.json`.
- **B6**: make the launcher's `build.rs` emit the git SHA and the build
  timestamp only for Cargo's `release` profile.

## Summary

The three changes are small, and the design in the work item holds. The
research found four facts that the plan must handle. The work item does not
mention them, or states them wrongly.

1. **`cli/launcher/tests/version.rs` fails in a dev build after B6.** The
   work item says this test "stays green" (Technical Notes). It does not.
   Lines 84-111 assert that all four printed fields are distinct, that the
   SHA and the build date are not `unknown`, and that the build date parses
   as RFC 3339. `test:unit:cli` builds with `PROFILE=debug`, so all of these
   fail. The plan must rework this test.
2. **After B3, `measure:build --cache-state cold` skips `build:frontend`.**
   The cold state deletes `cli/target` and `node_modules`, but not `dist/`
   and not mise's stored source state. So cold records stop measuring the
   frontend build. This changes the meaning of "cold" for PP-960 records.
3. **The release visualiser will embed and serve `dist/.vite/manifest.json`.**
   rust-embed 8.12.0 has no hidden-file filter. So `GET /.vite/manifest.json`
   returns the manifest, where today it falls back to `index.html`.
4. **`tasks/README.md:760-761` becomes stale after B6.** It tells
   `measure:build` operators not to commit during a run, because the
   launcher's `build.rs` watches `.git/HEAD`. `measure:build` builds only
   dev-profile launchers, so after B6 that reason no longer applies.

The research also tested mise 2026.10.8 directly (see "How mise judges
freshness"). mise skips a task only when two conditions are true. Its stored
fingerprint of the sources must match, and every output must be newer than
every source. A task that writes its output and then fails counts as fresh
on the next run. For both tasks in this item, the output is written last on
success, so this is safe.

## Detailed Findings

### How mise 2026.10.8 judges freshness (tested in a scratch project)

The repository pins `min_version = "2026.10.8"` (`mise.toml:1`). CI pins the
same version, and `tests/unit/tasks/test_workflows.py:667-684` enforces it.
The installed mise is `2026.10.8 macos-arm64`.

Results from a throwaway `mise.toml`:

| Scenario | Result |
|---|---|
| Second run, no change | `sources up-to-date, skipping` |
| Edit to a nested file, glob `fe/src/**` | reruns |
| Edit to a nested file, glob `fe/src/**/*` | reruns |
| A file added under `src/` | reruns |
| A file deleted under `src/` | reruns |
| Output backdated to the year 2000 | reruns |
| Output deleted | reruns |
| A source backdated to 2000 (older than the output) | reruns |
| Another file in the output folder is newer, declared output absent (the stub case) | reruns |
| Task writes its output, then exits non-zero | **next run skips** |
| Task fails before it writes its output; an older output exists | reruns on every run until it succeeds |
| `dir = "fe"` with `sources = ["src/**"]` | resolved against `fe/`; edits detected |

What this means:

- mise keeps a 16-hex-digit fingerprint of the sources per task in
  `~/.local/state/mise/task-sources/`. A backdated source still reran, so
  freshness is not only a comparison of mtimes. The output must also be
  newer than every source. Both conditions must be true to skip.
- The fingerprint is stored even when the task fails. So a task that writes
  its output and then fails is treated as fresh next time. The plan must
  make sure the declared output is written only on success, and last:
  - `build:frontend` runs `npm --prefix {FRONTEND} run build`
    (`tasks/build.py:273-276`), which is `tsc -b && vite build`
    (`cli/visualiser/frontend/package.json:11`). A `tsc` failure stops
    before Vite, so no manifest is written. Vite empties `dist/` first
    (`emptyOutDir` default), so a Vite failure leaves no manifest. The two
    plugins in `vite.config.ts` (`bootThemePlugin`, `react`) have no
    `closeBundle` hook that could fail after the write.
  - `deps:install:node` runs `npm --prefix {FRONTEND} ci`
    (`tasks/deps.py:198-201`). `npm ci` removes `node_modules` first, so a
    failed install leaves no `node_modules/.package-lock.json`. The docs
    twin, `deps:install:docs`, already relies on the same output.
- `src/**` and `src/**/*` both work. The work item's `src/**` is safe. The
  docs tasks use `/**/*`.
- `mise run --force` ignores freshness. No task uses it today.

### `build:frontend` (B3)

**Current definition** (`mise.toml:207-210`):

```toml
[tasks."build:frontend"]
description = "Build the visualiser frontend (Vite production build into dist/)"
depends = ["deps:install:node"]
run = "invoke build.frontend"
```

**Path form.** No task in `mise.toml` sets `dir`. Every existing `sources`
and `outputs` entry is relative to the repository root, for example
`docs-site/node_modules/.package-lock.json` (`mise.toml:105`). The invoke
tasks build absolute paths from `REPO_ROOT` (`tasks/shared/paths.py:10`).
So the new entries are most naturally written as
`cli/visualiser/frontend/src/**` and
`cli/visualiser/frontend/dist/.vite/manifest.json`. The work item's
"`dist/.vite/manifest.json`" uses its own convention that short paths are
relative to `cli/visualiser/frontend/`.

**Who depends on it.**

- `default` (`mise.toml:906`) directly, and through `test` via
  `test:unit:visualiser` (316) and `test:e2e:visualiser` (612).
- `build:server:release` (262) and `build:server:cross-compile` (267).
- `test:e2e:visualiser:docker` (620) and its `:update` twin (628).
- `check` does not reach it.
- The release flows bypass mise. `tasks/release.py:194` and `:227` call
  `build.frontend(context)` directly. So freshness never applies to a
  release build, and release always rebuilds the frontend.

**Build inputs.** `cli/visualiser/frontend/` holds `src/`, `public/`,
`index.html`, `vite.config.ts`, four `tsconfig*.json` files, `package.json`,
`package-lock.json`, `biome.jsonc`, `license-format.json`, `README.md`,
`playwright.config.ts`, `playwright.docker.config.ts`, `e2e/`, `tests/` and
`scripts/`. There is no `.env*`, PostCSS, Tailwind or separate Vitest
config. `src/` uses only `import.meta.env.DEV`.

- The work item's `sources` cover everything that changes the bundle.
  `vite.config.ts:5` imports `./src/api/storage-keys`, which `src/**`
  covers.
- `tsc -b` also type-checks `e2e/`, `tests/`, `scripts/**/*.ts` and both
  Playwright configs, through `tsconfig.node.json:16-21` and
  `tsconfig.e2e.json:15`. These are not in `sources`. After B3, an edit
  there no longer reruns `build:frontend`. No check is lost:
  `types:frontend:check` (`mise.toml:877`) runs `tsc -b --noEmit`, and
  `check` and `default` both run it. These files do not change the bundle.
- `tsconfig*.json` does not match `tsconfig.e2e.tsbuildinfo`. `tsc -b`
  writes that file at the frontend root, because `tsconfig.e2e.json` sets
  no `tsBuildInfoFile`. A broader glob would include it, and `build:frontend`
  would then invalidate itself.
- No task in `tasks/` writes into the frontend's `src/`, `public/` or
  `index.html`.
- Biome's `format --write` and `check --write` leave unchanged files
  untouched. A test on a copy of the frontend changed 0 of 342 mtimes. So
  `format:fix` and `lint:fix` in `default` do not defeat a warm skip.
- `public/fonts/` is also the target of the symlink `docs-site/src/fonts`.
  That does not affect this item.

**Vite manifest.** `vite.config.ts` (89 lines) has no `build` block. It
imports `defineConfig` from `vitest/config` (line 4) and sets `plugins`,
`server` and `test` only (lines 56-89). The installed Vite is 6.4.6
(`package-lock.json:6649-6650`). `build: { manifest: true }` writes
`dist/.vite/manifest.json`. Vite empties `dist/`, including `.vite/`, on
every build, because `outDir` is inside the root. draft-4h880w builds on
this `build` block, and it records that `emptyOutDir: false` was rejected.

**The stub.** `build:frontend:stub` (`mise.toml:754-756`,
`tasks/build.py:279-294`) writes only `dist/index.html`, with the text
`<!-- accelerator lint stub — not a real build -->`. It writes only when
that file is missing, not a regular file, or zero bytes. It never writes a
manifest. So with the manifest as the only output, a stub-only `dist/`
always counts as stale. The stub is reached from `lint:server:check` (760),
`lint:cli:check` (774), `pup:check` (832) and their `fix` twins. The PP-120
criterion "a clean `mise run default` ends with a real `dist/index.html`"
stays true.

**Embedding.** `cli/visualiser/server/build.rs` (23 lines):

- line 8 detects `embed-dist` through `CARGO_FEATURE_EMBED_DIST`;
- lines 12-19 assert that `dist/index.html` exists;
- line 20 prints `cargo:rerun-if-changed=../frontend/dist`.

Cargo watches that directory recursively. So after B3, a skipped
`build:frontend` leaves `dist/` unchanged, and the visualiser is not
recompiled for that reason.

`cli/visualiser/server/src/assets.rs:69-72` embeds `../frontend/dist` with
`#[derive(rust_embed::Embed)]` and no `#[include]`/`#[exclude]`.
`rust-embed-utils-8.12.0/src/lib.rs:16-36` walks the folder with `walkdir`
and no hidden-file filter. Without the `include-exclude` feature,
`is_path_included` always returns `true` (lines 229-233). So the manifest is
embedded under the key `.vite/manifest.json`. `serve_embedded` (lines
90-123) serves it as `application/json`. Today an unknown path falls back to
`index.html` (lines 114-121). The manifest lists only hashed asset names
that the page already loads.

**Tests that read `dist/`.** None lists the whole of `dist/` or the embedded
set:

- `src/api/boot-theme.html.test.ts:6,22` reads only `dist/index.html`.
- `tests/unit/tasks/test_frontend_dist.py:77-103` iterates only
  `dist/fonts`.
- The `embed_tests` in `assets.rs:165-215` use the fixture
  `tests/fixtures/mini-dist`.
- `test:unit:frontend-licenses`
  (`tests/unit/frontend/test_frontend_licenses.py:70-85`) runs
  `vite build --outDir <tmp>`. It writes its own manifest in the temporary
  folder and reads only `assets/*.js.map`. It is not affected.

**`.gitignore`.** `cli/visualiser/frontend/.gitignore:1` (`dist/`) covers
`dist/.vite/`.

### `deps:install:node` (B4)

**Current definition** (`mise.toml:84-86`): `description` and
`run = "invoke deps.install-node"` only. The pattern to copy is
`deps:install:docs` (`mise.toml:101-105`):

```toml
sources = ["docs-site/package.json", "docs-site/package-lock.json"]
outputs = ["docs-site/node_modules/.package-lock.json"]
```

**Who depends on it.** `build:frontend`; `deps:install:playwright` (98);
`test:unit:frontend` (324); `test:unit:frontend-licenses` (341); the
`format:frontend:*`, `lint:frontend:*` and `types:frontend:check` tasks
(857-877); `notices:check` (847) and `notices:update` (852); `dev` (181),
`dev:restart` (190) and `dev:frontend` (204); and the prerelease and release
tasks (939-971). `tests/unit/tasks/test_dev.py:142` pins the `dev` edge.

**What lives in `node_modules` besides packages.**

- `tsc -b` writes `node_modules/.tmp/tsconfig.app.tsbuildinfo` and
  `node_modules/.tmp/tsconfig.node.tsbuildinfo` (`tsconfig.app.json:3`,
  `tsconfig.node.json:3`). These are what B4 preserves. The sentinel
  criterion uses this folder.
- Vite keeps its dependency cache in `node_modules/.vite`.
- A glob output such as `node_modules/**` would be unsafe, because these
  writers change mtimes inside it. The single hidden lockfile is the safe
  marker, as the work item says.

**Other deleters.** Only `npm ci` itself and `measure:build --cache-state
cold` (`tasks/shared/build_measurement/locations.py:19-22`) delete
`node_modules`. The docker e2e lane masks `/work/node_modules` with a volume
(`tasks/test/e2e.py:94-98, 110`), so it never touches the host copy.

**Interaction with B3.** `build:frontend` lists `package-lock.json` and
`package.json` as sources. So a dependency change reruns both tasks. A
reinstall after `node_modules` is deleted, with the same lockfile, reruns
`deps:install:node` only. `build:frontend` stays skipped, which is correct,
because the installed packages are the same.

### Launcher `build.rs` (B6)

**Current code** (`cli/launcher/build.rs`, 102 lines). `main` does three
jobs:

- lines 15-16 call `embed_release_public_key()` and
  `embed_expected_tree_digests()`;
- lines 18-25 run vergen:

```rust
let build = BuildBuilder::default().build_timestamp(true).build()?;
let cargo = CargoBuilder::default().target_triple(true).build()?;
let gitcl = GitclBuilder::default().sha(SHORT_SHA).build()?;
Emitter::default()
    .add_instructions(&build)?
    .add_instructions(&cargo)?
    .add_instructions(&gitcl)?
    .emit()?;
```

- `SHORT_SHA = false` (line 12), so the full SHA is emitted.
- `fail_on_error()` is deliberately not called (lines 4-5). A git-less build
  degrades to `unknown`.
- Nothing reads `PROFILE` today.
- The key copy and the `tree_pins.rs` generation each print their own
  `rerun-if-changed` (lines 44 and 99). They must keep running in every
  profile.

**How the `.git/HEAD` watch arises.** vergen-gitcl 1.0.8 adds the watch in
`add_rerun_if_changed`
(`vergen-gitcl-1.0.8/src/gitcl/mod.rs:723-753`):

- it runs `git rev-parse --git-dir`;
- it pushes `<git-dir>/HEAD`;
- it pushes `<git-dir>/<symbolic ref>` when HEAD is on a branch.

It does this only `if !idempotent && self.any()` (line 574), that is, only
when at least one git instruction is on. So a dev build that adds no
`GitclBuilder` watches nothing in `.git`.

vergen-lib 0.1.6's `Emitter` prints `rerun-if-changed=build.rs` and
`rerun-if-env-changed` for `VERGEN_IDEMPOTENT` and `SOURCE_DATE_EPOCH`
whenever its env map is not empty (`emitter.rs:295-301`). In a dev build,
`CargoBuilder` keeps the map non-empty, so these lines stay.

**Why other jj workspaces see the parent's HEAD.** This workspace has `.jj`
but no `.git`. `git rev-parse --git-dir` walks up to the main workspace's
colocated `.git`. A side effect, already true today: a release build in a
non-main jj workspace embeds the parent repository's HEAD SHA, not the
workspace's own commit. The release criterion in the work item runs in the
main jj workspace, so it is not affected.

**Pins.** `cli/Cargo.toml:67-71` pins `vergen = "=9.0.6"` (default features
off) and `vergen-gitcl = "=1.0.8"` (features `build`, `cargo`) as a matched
pair. The comment there explains that other versions break the `Emitter`
through `vergen-lib`. The plan must not change these pins.

**Profiles.** `cli/Cargo.toml:296-303` has `[profile.release]` and one
`[profile.dev.package.minisign-verify]` override. There is no custom
profile and no `inherits`. So `PROFILE` is `release` only for `--release`
builds, and `debug` for everything else: dev builds, `cargo nextest`,
`cargo llvm-cov nextest` and clippy. Release-profile launcher builds:

- `tasks/build.py:440`: `cargo zigbuild --release`, the shipped launcher;
- `tasks/build.py:407`: `cli_fixture_size_check`;
- `tasks/measure.py:3638` (`launcher-size`) and `:3660`
  (`summary-latency`);
- `tasks/measure.py:2906-2919`: `cargo test --release ... -p accelerator
  --test warm_terms -- --ignored`, a release-profile test build.

**Consumers of the values.**
`cli/launcher/src/version/outbound/build_metadata.rs:11-31` maps each
`option_env!("VERGEN_*")` through `or_unknown`. Its unit tests (lines 57-77)
compare with `option_env!(...).unwrap_or("unknown")`, so they pass in every
profile. `cli/launcher/src/version/inbound/cli.rs:7-15` prints:

```text
accelerator <version>
commit: <sha>
built:  <timestamp>
target: <triple>
```

`built:` has two spaces after the colon. A dev build would print
`commit: unknown` and `built:  unknown`.

**`cli/launcher/tests/version.rs` breaks in a dev build.** The test
`version_reports_build_baked_metadata` (lines 58-114) has two parts:

- lines 72-81 compare each field with the same `option_env!` value. These
  pass in every profile.
- lines 84-111 are "symmetry-breaking guards". All of them fail when the SHA
  and the timestamp are absent:
  - lines 87-95: `assert_eq!(distinct.len(), 4, ...)`. `unknown` twice gives
    3.
  - line 99: `assert_ne!(commit_sha, UNKNOWN)`.
  - line 102: `assert_ne!(build_date, UNKNOWN)`. The comment calls the
    guard "unconditional".
  - lines 107-111: `OffsetDateTime::parse(&build_date, &Rfc3339)?`.

The PP-184 plan made these guards on purpose
(`meta/plans/2026-07-02-PP-184-scaffold-cli-workspace-version-subcommand.md:646-656, 848-855`).
They rest on two facts: the SHA is `unknown` only without git, and the
timestamp is always supplied. B6 removes both facts for non-release
profiles. Integration tests cannot read `PROFILE`, because Cargo sets it
only for build scripts. The nearest stand-in in a test is
`cfg!(debug_assertions)`. It matches `PROFILE` today, because no custom
profile exists.

**`VERGEN_CARGO_TARGET_TRIPLE`.** `CargoBuilder` (line 19) emits it in every
profile. The work item does not mention it. `version.rs:103` asserts it is
never `unknown`. It does not depend on `.git`, so it can stay in every
profile.

**Constraints on the shared decision module.**

- The workspace sets `[workspace.lints.rust] warnings = "deny"`
  (`cli/Cargo.toml:277-278`). Clippy `pedantic` and `nursery` are on
  (280-291). `lint:cli:*` runs clippy with `--all-targets --all-features`
  (`tasks/lint/cli.py:5-8`), which covers build scripts and integration
  tests. So both copies of a `#[path]`-included module must be free of
  warnings. Where one includer uses less of the module, dead code becomes
  an error. The precedent is `cli/jira-cli/src/keywords.rs:16-18`: a
  file-level `#![allow(dead_code)]` with a one-line reason. The same file
  is included by `cli/jira-cli/tests/keyword_surface.rs:5-6`, and the
  `linear-cli` and `shortcut-cli` copies do the same.
- No build script in `cli/` shares a module today. The only other build
  script is `cli/visualiser/server/build.rs`, which duplicates a constant
  by hand.
- `vergen` and `vergen-gitcl` are build-dependencies only
  (`cli/launcher/Cargo.toml:70-74`). A test that includes a module naming
  vergen types needs `vergen-gitcl = { workspace = true }` under
  `[dev-dependencies]`. A module that uses only `std` does not.
- `vergen-lib-0.1.6/src/emitter.rs:426` has
  `pub fn emit_to<T: Write>(&self, stdout: &mut T)`. A test can capture the
  emitted lines in a buffer. That lets it prove the actual
  `cargo:rerun-if-changed=<git-dir>/HEAD` line, not only a decision. The
  test would then run `git`, which finds the parent `.git` locally and the
  checkout's `.git` in CI.
- `tests/unit/tasks/test_bootstrap_coverage.py:44-48` asserts that the text
  `accelerator-release.pub` appears in `cli/launcher/build.rs`. The key
  copy must stay in `build.rs`. Only the vergen choice moves out.
- `build.rs:51-56` has a doc comment that says `rerun-if-env-changed`
  "appears nowhere in this repository". That is true of source text today.
  If the new module emits that instruction by hand, the comment becomes
  wrong.
- cargo-pup rules (`cli/pup.ron`) match modules under `accelerator::...`.
  A module compiled into `build_script_build` or into a `tests/*.rs` binary
  is outside every rule.
- cargo-public-api exempts the launcher (`tasks/public_api.py:83-86`).
- `test:unit:cli` compiles first with `cargo test ... --no-run`, then fails
  if nextest recompiles (`tasks/test/cli.py:63, 402-411`). Nothing in the
  new `build.rs` may differ between those two calls. Removing the timestamp
  in dev builds only makes this more stable.
- A new `cli/launcher/tests/*.rs` file is picked up automatically. The
  manifest has no `[[test]]` entries, and nextest excludes only a binary
  named `contract` (`cli/.config/nextest.toml`). The coverage floor
  (`tasks/test/cli.py:82-84`) also measures a module compiled into a test
  binary.

### The build-system test (Requirement 5)

- No test checks `sources` or `outputs` in `mise.toml` today, and no test
  reads `vite.config.ts`. All three planned assertions fail on the current
  tree, which gives the red step.
- The best template is `tests/unit/tasks/test_frontend_dist.py`:
  - it has a module docstring that names the hazard (lines 1-18);
  - it sets `REPO_ROOT = Path(__file__).resolve().parents[3]` and
    `FRONTEND = "cli/visualiser/frontend"` (lines 25-27);
  - it has a `mise` fixture that calls `tomllib.loads` (lines 56-58);
  - it uses parametrised assertions with messages that say what breaks
    (lines 106-111).
  It already guards the `build:frontend` and stub edges, so it is the
  natural home. A separate file is also in line with conventions.
- Tasks are dict keys: `mise["tasks"]["build:frontend"]["outputs"]`.
  Comparing with a one-item list gives the clearest failure for "the only
  entry".
- For the text check of `vite.config.ts`, the precedent is
  `tests/unit/tasks/test_docs_theme_drift.py:23-24, 49-54, 89-92`. It uses
  a compiled regex, asserts that the file exists, and asserts that the
  regex matched, so the test cannot pass vacuously.
- `test:unit:tasks` (`mise.toml:331-337`, `tasks/test/unit.py:65-75`) runs
  `uv run pytest tests/unit/tasks -v` and collects every `test_*.py`. It has
  no `build:frontend` edge, so the test must not need a built `dist/`.
- Test names are behaviour sentences, for example
  `test_embedding_tasks_build_the_frontend_first`. The repository has no
  `__init__.py` in tests.

### The `measure:build` criterion

- `timeline.py:22` defines `_SKIPPING = "sources up-to-date, skipping"`.
  `_is_skip` (258-259) needs exact equality with the last `\r` segment of
  the line, after the `[task] ` prefix.
- `across_runs.py:105-122` gives `{"standing": "absent", "absence":
  "skipped"}` only when the task is skipped in **every** timed run. Skipped
  in only some runs gives `flagged` with `skipped-in-some-runs`.
- Warm no-op primes once (the priming run is discarded), then runs `--runs`
  timed runs (default 3) of
  `mise run --output prefix --continue-on-error default`. It touches and
  deletes nothing between runs (`cache_states.py:16-30`,
  `workspace.py:67-75`).
- Today both tasks show `"standing": "measured"` in the 17 Nov record
  (lines 7218-7228 and 7311-7321). The four docs tasks show the target
  shape (for example `docs:build` at 7388-7395).
- To take and commit a record (`tasks/README.md:639-783`):
  1. Commit the PP-959 change first. The measured commit is the nearest
     first-parent commit that changes anything outside
     `meta/measurements/`.
  2. Run `mise run measure:build -- --host-settings devtools --keep` on the
     macOS host.
  3. Commit only `meta/measurements/<run id>.json`.
  4. Compare with the previous kept record:
     `mise run measure:compare-builds -- <prev> <cur>`.
  5. Retake on any fetch failure, or if `syspolicyd`, the IDE or
     `fsnotifier` is absent or flagged.
- `test_every_committed_build_record_is_readable` parses every committed
  record.
- The golden-log tests (`test_captured_run.py:58-66`) pin the skip set of a
  fixture log. They do not read the live tree, so B3 and B4 do not change
  them.

### Side effects on other parts of the build system

- **Cold measurements.** `COLD_DELETIONS` (`locations.py:19-22`) deletes
  `cli/target` and `cli/visualiser/frontend/node_modules` only. Mise state
  is not cleared, and no `--force` is passed. After B3, a cold run reinstalls
  `node_modules`, then skips `build:frontend`, because the manifest
  survives and its sources did not change. Cold records then no longer
  include the Vite build or a cold `tsc -b` in `build:frontend`. PP-958
  compares cold records taken before and after its own change on the same
  base, so PP-958 is affected only if PP-959 lands between its two records.
- **`tasks/README.md:760-761`** is not pinned by any test. It needs a new
  reason or removal. The same rule is in the PP-960 plan at `:2689-2690`.
- **Release task builds** of the frontend bypass mise
  (`tasks/release.py:194, 227`). They are not affected.
- **CI** caches neither `node_modules` nor `dist/`
  (`.github/workflows/main.yml:114-116` caches only
  `cli/target/design-automation-cache`). Both tasks always run in CI.

## Code References

- `mise.toml:1` - `min_version = "2026.10.8"`
- `mise.toml:84-86` - `deps:install:node`, no freshness keys
- `mise.toml:101-105` - `deps:install:docs`, the pattern to copy
- `mise.toml:128-142` - `docs:build`; line 137 has a stale font glob (see
  Open Questions)
- `mise.toml:207-210` - `build:frontend`
- `mise.toml:331-337` - `test:unit:tasks`
- `mise.toml:754-756` - `build:frontend:stub`
- `tasks/build.py:273-294` - `frontend` and `frontend_stub` invoke tasks
- `tasks/deps.py:198-201` - `install_node` (`npm ci`)
- `tasks/release.py:194, 227` - release flows call `build.frontend` directly
- `cli/visualiser/frontend/package.json:11` - `"build": "tsc -b && vite build"`
- `cli/visualiser/frontend/vite.config.ts:56-89` - the exported config, no
  `build` block
- `cli/visualiser/frontend/tsconfig.app.json:3`,
  `tsconfig.node.json:3` - `tsBuildInfoFile` in `node_modules/.tmp/`
- `cli/visualiser/frontend/tsconfig.node.json:16-21`,
  `tsconfig.e2e.json:15` - `tsc -b` inputs outside `sources`
- `cli/visualiser/server/build.rs:8-20` - `embed-dist` assert and the
  directory watch
- `cli/visualiser/server/src/assets.rs:69-72, 90-123` - rust-embed of
  `../frontend/dist`, and serving
- `cli/launcher/build.rs:12-25` - vergen setup
- `cli/launcher/build.rs:51-56` - comment that becomes stale if the module
  emits `rerun-if-env-changed` by hand
- `cli/launcher/Cargo.toml:70-81` - build-dependencies and
  dev-dependencies
- `cli/Cargo.toml:67-71` - exact vergen pins
- `cli/Cargo.toml:277-303` - lints and profiles
- `cli/launcher/src/version/outbound/build_metadata.rs:11-31` - reads
  `VERGEN_*`
- `cli/launcher/src/version/inbound/cli.rs:7-15` - `accelerator version`
  output format
- `cli/launcher/tests/version.rs:84-111` - guards that fail in a dev build
- `cli/jira-cli/tests/keyword_surface.rs:5-6`,
  `cli/jira-cli/src/keywords.rs:16-18` - `#[path]` precedent with
  `#![allow(dead_code)]`
- `tasks/test/cli.py:60-63, 82-84, 402-411` - `test:unit:cli` manifest,
  coverage floor, no-recompile check
- `tasks/measure.py:2906-2919` - release-profile `cargo test` of the
  launcher
- `tasks/shared/build_measurement/timeline.py:22, 258-259` - skip line
- `tasks/shared/build_measurement/across_runs.py:105-122` - `absent` /
  `skipped`
- `tasks/shared/build_measurement/locations.py:19-22` - `COLD_DELETIONS`
- `tasks/README.md:760-761` - "make no commit" rule that goes stale
- `tests/unit/tasks/test_frontend_dist.py` - template for the new
  build-system test
- `tests/unit/tasks/test_docs_theme_drift.py:23-24, 49-54, 89-92` - regex
  checks on a non-Python file
- `tests/unit/tasks/test_bootstrap_coverage.py:44-48` - pins
  `accelerator-release.pub` in `build.rs`
- `~/.cargo/registry/src/*/vergen-gitcl-1.0.8/src/gitcl/mod.rs:574, 723-753`
  - when and what the `.git` watch is
- `~/.cargo/registry/src/*/vergen-lib-0.1.6/src/emitter.rs:289-301, 426` -
  emitted rerun lines and `emit_to`
- `~/.cargo/registry/src/*/rust-embed-utils-8.12.0/src/lib.rs:16-36, 229-233`
  - no hidden-file filter

## Architecture Insights

- **mise is a thin declaration layer** (ADR-0050). Logic lives in invoke
  tasks with Python tests. ADR-0050 sets no convention for `sources` and
  `outputs`. Until now, the only guard for these keys was a later
  `measure:build` record. Requirement 5 adds the first structural guard.
- **A freshness output must be written only by the real producer, and
  last.** The docs tasks already follow this with the npm hidden lockfile.
  The Vite manifest follows it for `dist/`. The stub can never write it.
- **The `dist/` handshake has three writers and one reader.** Writers: the
  real build (empties, then writes), the stub (writes only `index.html`,
  only when absent) and nothing else. Reader: the visualiser `build.rs`
  (asserts `index.html`, watches the whole folder) and rust-embed (embeds
  every file). B3 changes when the real writer runs. It does not change
  that relationship.
- **Build metadata reaches tests through `cargo:rustc-env`.** Integration
  tests see the same `VERGEN_*` values as the binary. That is why
  `version.rs` can compare both sides. It is also why the guards in
  `version.rs` fail once the values are absent.
- **A git-dependent build input is shared by every jj workspace.** jj
  workspaces nested in the main workspace share its `.git`. So any build
  script that reads git state couples every workspace to commits in the
  main workspace. B6 removes the only such script in dev builds.

## Historical Context

- `meta/research/codebase/2026-10-28-full-build-duration-contention-and-slowness.md:390-412, 466-469`
  - source of B3, B4 and B6. Its line 469 says B6 has no effect on tests.
  The `version.rs` finding above shows that row understates the impact.
  Line 439-440 warns that a fixer which rewrites frontend files would
  defeat B3. The Biome test above shows that the current fixers do not.
- `meta/reviews/work/PP-959-stop-rebuilding-unchanged-inputs-review-1.md:600-609`
  - final verdict APPROVE. The commitments the plan must deliver: dirty
  reason checks rather than a missing `Compiling` line, positive controls, a
  `package.json`-only rerun check, and the single-entry build-system test.
  No timing threshold as a criterion.
- `meta/work/drafts/draft-4h880w-stop-the-frontend-build-racing-the-dist-assert.md`
  - expects PP-959 to leave a `build` block with the manifest, the manifest
  as the only `outputs` entry, the stub's behaviour, and mtime-based
  freshness.
- `meta/plans/2026-10-30-PP-960-build-performance-measurement-harness.md`
  - cold, warm and incremental states (`:85-86, 2985-3000`); the
  "make no commit" rule (`:2689-2690`); how to keep and compare records.
- `meta/plans/2026-07-02-PP-184-scaffold-cli-workspace-version-subcommand.md:79-90, 646-656, 848-855`
  - why vergen is pinned exactly, why `fail_on_error()` is off, and why the
  `version.rs` guards exist. No plan gives a reason to always emit the
  timestamp.
- `meta/plans/2026-07-03-PP-185-launcher-and-git-style-dispatch.md:1013-1021`
  - the release-key byte-identity guard depends on `build.rs` reading the
  one committed key file.
- `meta/plans/2026-06-10-PP-120-repo-wide-linting-formatting-static-analysis.md:93-99, 1002-1106, 1599-1603`
  - why the stub exists, its never-overwrite rule, and the criterion that a
  clean `mise run default` ends with a real `dist/index.html`.
- `meta/plans/2026-07-23-PP-189-fold-visualiser-into-cli-workspace.md:359-360, 1105-1120`
  - the `../frontend/dist` literals, and release builds use `embed-dist`
  only.
- `meta/decisions/ADR-0050-mise-invoke-task-runner.md` - mise and invoke
  conventions.
- `meta/work/PP-958-cut-rust-compile-cost.md:125-129` - status draft.
  Whichever of PP-958 and PP-959 lands second re-checks the no-recompile
  criteria. PP-958 may add a `[profile.dev]` override; that does not change
  `PROFILE`.
- `meta/work/PP-955-remove-repeated-work-from-the-rust-test-lanes.md` -
  done. No overlap with vergen, the stub or `dist/`. Its instrumented
  coverage build (`llvm-cov-target`) is one more dev-profile configuration
  that B6 stops rebuilding.

## Related Research

- `meta/research/codebase/2026-10-28-full-build-duration-contention-and-slowness.md`
- `meta/research/codebase/2026-10-30-PP-960-build-performance-measurement-harness.md`
- `meta/research/codebase/2026-11-13-PP-955-remove-repeated-work-from-the-rust-test-lanes.md`
- `meta/research/codebase/2026-07-02-PP-184-cli-workspace-version-subcommand-scaffold.md`
- `meta/research/codebase/2026-07-03-PP-185-launcher-and-git-style-dispatch.md`
- `meta/research/codebase/2026-07-23-PP-189-fold-visualiser-into-cli-workspace.md`

## Open Questions

These are decisions for the plan. Each has a recommendation.

1. **How should `cli/launcher/tests/version.rs` change?** Its guards at
   lines 84-111 fail in a dev build. Options:
   - (a) Keep the equality checks and the `target_triple` guard. Under
     `cfg!(debug_assertions)`, assert that the SHA and the build date are
     `unknown`. Otherwise keep today's guards. This also automates the
     criterion "a dev build prints `unknown`". It relies on no custom
     profile existing.
   - (b) Have `build.rs` forward the profile through a new
     `cargo:rustc-env` variable, and branch on that. This is exact, but it
     adds a new value that the item does not ask for.
   - (c) Drop the SHA and timestamp guards from `version.rs`, and rely on
     the decision-module tests.
   - Recommendation: (a). The release-profile guards still run when someone
     runs this test with `--release`.
   - The work item's Technical Notes entry for `version.rs:58` is wrong and
     should be corrected.
2. **What does the decision module return, and how do its tests prove the
   `.git/HEAD` watch?**
   - (a) A `std`-only module returns which facts to emit for a profile.
     `build.rs` maps them to vergen builders. Tests prove the decision, not
     the emitted lines.
   - (b) The module builds the vergen `Emitter` for a profile. Tests call
     `emit_to` on a buffer and assert the `VERGEN_GIT_SHA`,
     `VERGEN_BUILD_TIMESTAMP` and `rerun-if-changed=.../HEAD` lines. This
     needs `vergen-gitcl = { workspace = true }` in the launcher's
     `[dev-dependencies]`, and the test runs `git`.
   - Recommendation: (b). The acceptance criterion says the tests "prove
     that `release` emits ... the `.git/HEAD` watch". Only (b) observes the
     watch.
3. **Should `measure:build --cache-state cold` also delete
   `cli/visualiser/frontend/dist`, or pass `--force`?** Without that, cold
   records skip `build:frontend` after B3. This is a PP-960 harness change.
   Recommendation: decide before the next cold record is kept. At minimum,
   name the change in the PP-959 PR description and in `tasks/README.md`
   beside the cold state.
4. **Is serving `/.vite/manifest.json` from the release binary acceptable?**
   The manifest lists only asset names the page already loads. The
   alternative is rust-embed's `include-exclude` feature with
   `#[exclude = ".vite/*"]`. That adds a feature and changes
   `assets.rs`. Recommendation: accept, and say so in the plan.
5. **What replaces `tasks/README.md:760-761`?** After B6, a commit in the
   main jj workspace no longer rebuilds the dev launcher. A run is still
   disturbed by a commit in the same workspace that changes sources.
   Recommendation: reword it to that narrower reason, or remove it. Update
   the matching line in the PP-960 plan only if plans are kept current.
6. **Path form in `mise.toml`.** Root-relative paths with no `dir` match
   every existing task. Recommendation: use root-relative paths. The
   build-system test then asserts
   `["cli/visualiser/frontend/dist/.vite/manifest.json"]` and
   `["cli/visualiser/frontend/node_modules/.package-lock.json"]`.
7. **Out of scope: a stale glob in `docs:build`.** `mise.toml:137` lists
   `skills/visualisation/visualise/frontend/public/fonts/**/*`. That path
   no longer exists. The symlink `docs-site/src/fonts` now points to
   `../../cli/visualiser/frontend/public/fonts`. So a font edit leaves the
   docs cache stale. Recommendation: capture it as a separate small item.
