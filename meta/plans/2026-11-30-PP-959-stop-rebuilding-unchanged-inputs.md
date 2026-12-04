---
type: "plan"
id: "2026-11-30-PP-959-stop-rebuilding-unchanged-inputs"
title: "Stop Rebuilding Unchanged Inputs Implementation Plan"
date: "2026-11-30T17:29:07+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "ready"
work_item_id: "work-item:PP-959"
parent: "work-item:PP-959"
derived_from: ["codebase-research:2026-11-30-PP-959-stop-rebuilding-unchanged-inputs"]
tags: ["build-system", "performance", "frontend", "rust", "mise", "vite", "npm", "launcher", "vergen"]
revision: "7765210328a30fc439c34567828455e1f8fdc8b2"
repository: "accelerator"
last_updated: "2026-12-01T13:46:59+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Stop Rebuilding Unchanged Inputs Implementation Plan

## Overview

Three pieces of the build redo work that nothing needs:

- `build:frontend` rewrites `dist/` on every run. That recompiles
  `accelerator-visualiser` downstream.
- `deps:install:node` runs `npm ci` on every run. That deletes the
  `tsBuildInfoFile`s and the Vite cache, so both `tsc -b` runs start cold.
- The launcher's `build.rs` watches the parent repository's `.git/HEAD`
  and always emits a build timestamp. So a commit in the main jj workspace
  rebuilds the launcher in every other jj workspace.

This plan gives the two tasks freshness checks (`sources` and `outputs`). It
makes the launcher's `build.rs` emit the git SHA, the build timestamp and the
`.git/HEAD` watch only for Cargo's `release` profile. The release-guard lane,
the only release-profile launcher build in `default`, stops watching
`.git/HEAD`. The release flows check instead that every staged launcher
carries the HEAD commit.

It also does four related changes that the planning conversation and the
plan review agreed:

- the release visualiser does not embed the new Vite manifest;
- `build:frontend:stub` and `types:frontend:check` wait for a real frontend
  build in the same run, so neither races it;
- `measure:build --cache-state cold` also deletes `dist/`, so cold records
  keep measuring the real frontend build;
- the stale font glob in `docs:build`'s `sources` points at the real fonts.

## Current State Analysis

- `deps:install:node` (`mise.toml:84-86`) has no `sources` or `outputs`. It
  runs `npm --prefix {FRONTEND} ci` (`tasks/deps.py:198-201`).
- `build:frontend` (`mise.toml:207-210`) has no `sources` or `outputs`. It
  runs `npm --prefix {FRONTEND} run build` (`tasks/build.py:273-276`), which
  is `tsc -b && vite build`.
- `vite.config.ts` has no `build` block (`vite.config.ts:56-89`). So Vite
  writes no manifest today.
- `build:frontend:stub` writes only `dist/index.html`, and only when it is
  missing or empty (`tasks/build.py:279-294`). It checks, then writes. The
  clippy, pup and tracker-contract lanes depend on it, not on
  `build:frontend`, so in `default` they run alongside the real build.
- `types:frontend:check` runs `tsc -b --noEmit` alongside `build:frontend`'s
  `tsc -b`. Both write the same `node_modules/.tmp/*.tsbuildinfo` files.
- The visualiser `build.rs` watches the whole `../frontend/dist` folder
  (`cli/visualiser/server/build.rs:20`). `assets.rs:69-72` embeds every file
  in `dist/` with no `#[exclude]`. Unknown paths fall back to `index.html`
  (`assets.rs:114-121`).
- The launcher `build.rs` always adds `BuildBuilder`, `CargoBuilder` and
  `GitclBuilder` (`cli/launcher/build.rs:18-25`). vergen-gitcl adds the
  `.git/HEAD` watch only when a git instruction is on
  (`vergen-gitcl-1.0.8/src/gitcl/mod.rs:574`).
- `cli/launcher/tests/version.rs:84-111` asserts that the SHA and the build
  date are real values. These guards fail in a dev build once B6 lands.
- `test:integration:release-guard` is in `default`. It runs
  `cargo build --release` on the launcher twice and `cargo check --release`
  once, into `cli/target/release-guard`
  (`tests/integration/release_guard/test_release_guard.py:31-71, 106-137`).
  It reads neither the SHA nor the build timestamp.
- `assert_staged_launcher_versions` (`tasks/build.py:594-610`) checks that
  every staged launcher embeds the release version. Both release flows call
  it (`tasks/release.py:197, 230`).
- `COLD_DELETIONS` deletes `cli/target` and `node_modules` only
  (`tasks/shared/build_measurement/locations.py:19-22`).
- `docs:build`'s `sources` list
  `skills/visualisation/visualise/frontend/public/fonts/**/*`
  (`mise.toml:137`). That path no longer exists. The symlink
  `docs-site/src/fonts` points to `cli/visualiser/frontend/public/fonts`.
- No test checks any task's `sources` or `outputs` today.

## Desired End State

- A second `mise run` with no file changes skips `deps:install:node` and
  `build:frontend`. Neither `dist/` nor `node_modules` changes. Cargo
  records no dirty reason under `dist/` for `accelerator-visualiser`.
- A change to any input of either task makes that task run again.
- A stub-only `dist/` always counts as stale.
- When `build:frontend` runs, `build:frontend:stub` and every lane that
  depends on it start after it. So does `types:frontend:check`.
- Only a release build of the visualiser reruns its build script when
  `dist/` changes, so no debug or check build recompiles the visualiser
  after a frontend build.
- The release visualiser does not embed `.vite/manifest.json`.
  `GET /.vite/manifest.json` falls back to `index.html`, as today. The
  `dev-frontend` visualiser serves `dist/` from disk, so it still serves
  the manifest. That is accepted.
- A dev-profile launcher prints `commit: unknown` and `built:  unknown`. It
  does not rebuild when the parent `.git/HEAD` moves.
- A release-profile launcher prints the real SHA and build timestamp, and
  rebuilds when `.git/HEAD` moves. The release-guard lane's release builds
  are idempotent and do not watch `.git/HEAD`.
- A release or prerelease refuses to continue if a staged launcher does not
  embed the HEAD commit.
- Cold `measure:build` runs delete `dist/`, so they still run the real
  frontend build.
- Every `sources` pattern in `mise.toml` matches at least one file.
- A kept warm no-op record under `meta/measurements/` shows
  `build:frontend` and `deps:install:node` as `absent` / `skipped`.

### Key Discoveries:

- mise 2026.10.8 skips a task only when its stored source fingerprint
  matches and every output is newer than every source. A task that writes
  its output and then fails counts as fresh on the next run (research, "How
  mise judges freshness"). npm writes `node_modules/.package-lock.json` last,
  after a successful install. Vite writes its manifest in the same write
  phase as the bundle, so a failure in a later write or hook can leave the
  manifest behind. `mise run --force build:frontend` recovers from that.
- `tsconfig*.json` must stay a narrow glob. A broader glob would match
  `tsconfig.e2e.tsbuildinfo`, which `tsc -b` writes at the frontend root.
  `build:frontend` would then invalidate itself.
- Biome's `--write` modes leave unchanged files untouched, so
  `format:fix` and `lint:fix` in `default` do not defeat the skip. No other
  task in `default` rewrites a declared source, a declared output or `dist/`.
- `globset 0.4.20` is already in `cli/Cargo.lock`. rust-embed's
  `include-exclude` feature adds no new crate.
- rust-embed applies the same `PathMatcher` in debug builds, where it
  reads files from disk (`rust-embed-impl-8.12.0/src/lib.rs:263-277`). So
  a debug-profile test proves the exclusion. The derive gives `Frontend` an
  inherent `get` and `iter`, so tests need no trait import.
- vergen's `Emitter::emit()` is `emit_output(&mut io::stdout())`.
  `emit_to()` takes the same path with any writer
  (`vergen-lib-0.1.6/src/emitter.rs:377, 426`). A test can read the real
  `cargo:rerun-if-changed=…/HEAD` line.
- `Gitcl::at_path` runs git in a given directory
  (`vergen-gitcl-1.0.8/src/gitcl/mod.rs:455`). vergen checks the
  `git rev-parse --git-dir` result against the process's own directory
  (`mod.rs:727-737`). At a repository root git prints the relative `.git`,
  so the HEAD watch appears only when vergen runs below the root, as
  `build.rs` does in `cli/launcher`. The `PG-s` fixture in
  `vcs-test-support`'s matrix is such a directory; `PG-r` is its root.
- `VERGEN_IDEMPOTENT` set in the environment makes vergen skip the
  `.git/HEAD` watch (`mod.rs:574`) and replace the build timestamp. It still
  runs `git rev-parse HEAD` and embeds the real SHA current at the build
  script's last run (`mod.rs:702-717`).
- vergen takes `VERGEN_GIT_SHA` or `VERGEN_BUILD_TIMESTAMP` from the
  environment, when set, instead of computing it. Cargo can pass a
  package's `cargo:rustc-env` values to that package's test processes. So while
  `build.rs` still emits them for a dev build, the decision-module tests
  see the checkout's values, not the fixture's.
- Without `TARGET` (a test process), `CargoBuilder` falls back to a default
  value and a warning, because `fail_on_error()` is off. So the decision
  module runs inside a test.
- The embed-dist pass of `test:unit:visualiser` runs only after
  `build:frontend` (`tasks/test/unit.py:27-48`). A test of the real
  `Frontend` embed can rely on a built `dist/`.
- `_move_aside` skips a missing directory
  (`tasks/shared/build_measurement/workspace.py:140`). So deleting `dist/`
  in a cold run is safe on a fresh clone.
- Measurement records key `summary.tasks` by task name. Each timed run's
  `tasks` entry carries `units.compiling`.

## What We're NOT Doing

- Fixing the race between the frontend build and the `dist/` assert in the
  test lanes. draft-4h880w owns it, and builds on this plan's `build` block.
  This plan closes only the stub's half of the race.
- Changing the vergen pins (`cli/Cargo.toml:67-71`).
- Changing how release flows build the frontend. `tasks/release.py:194,
  227` call `build.frontend` directly and bypass mise, so release always
  rebuilds.
- Adding `e2e/`, `tests/`, `scripts/` or the Playwright configs to
  `build:frontend`'s `sources`. They do not change the bundle, and
  `types:frontend:check` still type-checks them.
- Testing mise's own freshness rules. The structural tests check what this
  setup tells mise; the research checked what mise does with it.
- Caching `node_modules` or `dist/` in CI.
- Editing the PP-960 plan's copy of the "make no commit" rule. Plans are
  historical records.
- Embedding the workspace's own commit in release builds from non-main jj
  workspaces. That behaviour is unchanged.
- Asserting seconds saved. The 200 s target stays with PP-953.

## Implementation Approach

Five phases. Phases 1-3 merge in order, because phases 2 and 3 extend the
test file phase 1 creates. Phase 4 merges on its own, at any point. Phase 5
needs phases 2 and 3. Every phase leaves `mise run` green.

Every phase starts with a failing test. The freshness setup is mise
configuration, so its red step is a structural test in a new file,
`tests/unit/tasks/test_task_freshness.py`. These tests state what the setup
must tell mise: which inputs are covered, which file proves a real build,
and that no source is a file the task writes. The skips and reruns
themselves are checked by hand against the work item's acceptance criteria,
and in phase 5 by a `measure:build` record.

All new `mise.toml` paths are root-relative, like every existing
`sources` and `outputs` entry, and recursive patterns use the existing
`**/*` form.

---

## Phase 1: Point `docs:build` at the Real Font Source

### Overview

Add a general guard: every `sources` pattern in `mise.toml` must match at
least one file. The stale font glob makes it red. Point the glob at
`cli/visualiser/frontend/public/fonts`. The guard then also protects the
new entries in phases 2 and 3 from typos.

### Changes Required:

#### 1. The guard (red)

**File**: `tests/unit/tasks/test_task_freshness.py` (new)

```python
import tomllib
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]


def _load_mise() -> dict:
    return tomllib.loads((REPO_ROOT / "mise.toml").read_text())


@pytest.fixture
def mise() -> dict:
    return _load_mise()


def _declared_sources() -> list[tuple[str, str]]:
    return [
        (name, pattern)
        for name, task in _load_mise()["tasks"].items()
        for pattern in task.get("sources", [])
    ]


@pytest.mark.parametrize(("task", "pattern"), _declared_sources())
def test_every_task_source_pattern_matches_a_file(task, pattern) -> None:
    assert any(match.is_file() for match in REPO_ROOT.glob(pattern)), (
        f"{task} lists the source {pattern!r}, which matches no file — an "
        f"edit to the real input would leave the task's cache stale"
    )
```

Parametrization needs the parsed `mise.toml` at collection time, so
`_declared_sources` loads it directly. Later tests take the `mise` fixture,
as `test_frontend_dist.py` does. Phases 2 and 3 extend this file; their
snippets show only the new definitions, and each import they name joins
the top import block.

Run it. Only `docs:build`'s font glob fails. `docs-site/public/**/*`
passes: that folder holds four tracked symlinks into `assets/`.

#### 2. The fix (green)

**File**: `mise.toml` (`docs:build`, line 137)

```toml
  "cli/visualiser/frontend/public/fonts/**/*",
```

The comment above the line stays. It records why a symlink target must be a
source, which the code cannot express.

### Success Criteria:

#### Automated Verification:

- [x] The new guard fails before the fix and passes after it:
      `mise run test:unit:tasks --filter every_task_source_pattern`
- [x] Build-system checks pass: `mise run build-system:check`
- [x] The full run passes: `mise run`

#### Manual Verification:

- [x] After a warm `mise run docs:build`, touch a file under
      `cli/visualiser/frontend/public/fonts/`. Then `mise run docs:build`
      is not skipped.

---

## Phase 2: Install Frontend Dependencies Only When Their Inputs Change (B4)

### Overview

Give `deps:install:node` `sources` and `outputs`, copied from
`deps:install:docs`. npm's own `node_modules/.package-lock.json` is the
only output, so a deleted `node_modules` counts as stale.

### Changes Required:

#### 1. Structural tests (red)

**File**: `tests/unit/tasks/test_task_freshness.py`

Import `PurePosixPath` from `pathlib` beside `Path`.

```python
FRONTEND = "cli/visualiser/frontend"


def _task(mise: dict, name: str) -> dict:
    return mise["tasks"][name]


def _sources(mise: dict, name: str) -> list[str]:
    return _task(mise, name).get("sources", [])


def _is_source(path: str, sources: list[str]) -> bool:
    return any(PurePosixPath(path).full_match(pattern) for pattern in sources)


@pytest.mark.parametrize(
    "input_file", [f"{FRONTEND}/package.json", f"{FRONTEND}/package-lock.json"]
)
def test_the_frontend_install_reruns_when_its_inputs_change(mise, input_file):
    assert _is_source(input_file, _sources(mise, "deps:install:node"))


def test_the_frontend_install_never_counts_its_own_install_as_a_change(mise):
    assert not _is_source(
        f"{FRONTEND}/node_modules/.package-lock.json",
        _sources(mise, "deps:install:node"),
    )


def test_the_frontend_install_is_judged_by_npms_own_lockfile_copy(mise):
    assert _task(mise, "deps:install:node").get("outputs") == [
        f"{FRONTEND}/node_modules/.package-lock.json"
    ], (
        "only npm writes node_modules/.package-lock.json, and npm ci "
        "deletes it first, so a failed or deleted install counts as stale; "
        "a glob over node_modules would see tsc and Vite caches as outputs"
    )
```

The coverage and output tests are red. The self-invalidation test is a
guard: it is green from the start and fails only if a later edit widens a
source over `node_modules/`.

#### 2. The task (green)

**File**: `mise.toml` (`deps:install:node`, lines 84-86)

```toml
[tasks."deps:install:node"]
description = "Install Node.js dependencies for the visualiser frontend"
run = "invoke deps.install-node"
sources = [
  "cli/visualiser/frontend/package.json",
  "cli/visualiser/frontend/package-lock.json",
]
outputs = ["cli/visualiser/frontend/node_modules/.package-lock.json"]
```

### Success Criteria:

#### Automated Verification:

- [x] The new tests fail before the change and pass after it, apart from
      the self-invalidation guard:
      `mise run test:unit:tasks --filter frontend_install`
- [x] Build-system checks pass: `mise run build-system:check`
- [x] The full run passes: `mise run`

#### Manual Verification:

These are the work item's B4 acceptance criteria.

- [x] After a completed `mise run`, place a sentinel file in
      `cli/visualiser/frontend/node_modules/.tmp/`. Run `mise run` again.
      `deps:install:node` prints `sources up-to-date, skipping`, and the
      sentinel still exists.
- [x] Bump one dependency with
      `npm --prefix cli/visualiser/frontend install <name>@<version> --package-lock-only`.
      Run `mise run`. `deps:install:node` is not skipped.
      `node_modules/.package-lock.json` is newer than `package-lock.json`.
      The version in `node_modules/<name>/package.json` equals the version
      in `package-lock.json`. Revert the bump afterwards.
      Checked with `mise run deps:install:node`, not the full `mise run`.
- [x] Change only `package.json`'s `description`. Run `mise run`.
      `deps:install:node` is not skipped. Revert afterwards.
      Checked with `mise run deps:install:node`, not the full `mise run`.
- [x] Delete `cli/visualiser/frontend/node_modules`. Run `mise run`.
      `deps:install:node` is not skipped, and
      `node_modules/.package-lock.json` exists afterwards.

---

## Phase 3: Build the Frontend Only When Its Inputs Change (B3)

### Overview

Turn on the Vite manifest. Keep it out of the release visualiser's embed.
Give `build:frontend` `sources` and the manifest as its only output. Make
the stub and the frontend type-check wait for a real build in the same run.
Make cold `measure:build` runs delete `dist/` so they still run the real
build.

The manifest and its exclusion land in the same phase. So no merged state
serves `/.vite/manifest.json` from a release visualiser.

### Changes Required:

#### 1. Structural tests for the build (red)

**File**: `tests/unit/tasks/test_task_freshness.py`

Add `import re` to the top import block.

```python
VITE_CONFIG = REPO_ROOT / FRONTEND / "vite.config.ts"

BUNDLE_INPUTS = [
    f"{FRONTEND}/src/main.tsx",
    f"{FRONTEND}/src/components/ActivityFeed/ActivityFeed.tsx",
    f"{FRONTEND}/public/fonts/Inter-Bold.woff2",
    f"{FRONTEND}/index.html",
    f"{FRONTEND}/vite.config.ts",
    f"{FRONTEND}/tsconfig.json",
    f"{FRONTEND}/tsconfig.app.json",
    f"{FRONTEND}/package.json",
    f"{FRONTEND}/package-lock.json",
]

FILES_THE_BUILD_WRITES = [
    f"{FRONTEND}/tsconfig.e2e.tsbuildinfo",
    f"{FRONTEND}/node_modules/.tmp/tsconfig.app.tsbuildinfo",
    f"{FRONTEND}/dist/index.html",
    f"{FRONTEND}/dist/.vite/manifest.json",
]


@pytest.mark.parametrize("input_file", BUNDLE_INPUTS)
def test_the_frontend_build_reruns_when_a_bundle_input_changes(
    mise, input_file
):
    assert _is_source(input_file, _sources(mise, "build:frontend"))


@pytest.mark.parametrize("written", FILES_THE_BUILD_WRITES)
def test_the_frontend_build_never_counts_its_own_output_as_a_change(
    mise, written
):
    assert not _is_source(written, _sources(mise, "build:frontend")), (
        f"{written} is written by the build, so matching it as a source "
        f"would make build:frontend invalidate itself"
    )


def test_the_frontend_build_is_judged_by_the_vite_manifest(mise):
    assert _task(mise, "build:frontend").get("outputs") == [
        f"{FRONTEND}/dist/.vite/manifest.json"
    ], (
        "only a real Vite build writes the manifest; dist/index.html is "
        "also written by build:frontend:stub, and a placeholder newer than "
        "the sources would make mise skip the real build"
    )


def _vite_build_block() -> str:
    code = "\n".join(
        line
        for line in VITE_CONFIG.read_text().splitlines()
        if not line.lstrip().startswith("//")
    )
    assert "build:" in code, "vite.config.ts has no build block"
    opening = code.index("{", code.index("build:"))
    depth = 0
    for position in range(opening, len(code)):
        depth += {"{": 1, "}": -1}.get(code[position], 0)
        if depth == 0:
            return code[opening : position + 1]
    raise AssertionError("vite.config.ts's build block never closes")


def test_vite_writes_the_manifest_the_frontend_build_is_judged_by():
    assert re.search(r"\bmanifest:\s*true\b", _vite_build_block()), (
        "vite.config.ts must set build.manifest: true, or build:frontend "
        "never writes its declared output and reruns on every run"
    )
```

**File**: `tests/unit/tasks/test_mise.py`, beside
`test_the_vitest_suite_waits_out_the_rust_compiling_unit_lanes` (line
460), which already guards a `wait_for`:

```python
@pytest.mark.parametrize(
    "task", ["build:frontend:stub", "types:frontend:check"]
)
def test_a_task_sharing_the_frontend_builds_files_waits_for_it(mise, task):
    assert "build:frontend" in mise["tasks"][task].get("wait_for", []), (
        f"{task} reads or writes files build:frontend writes; alongside "
        f"it, a stub can replace the real index.html and stay fresh, or a "
        f"type-check repeats the build's tsc -b"
    )
```

The work item's acceptance criteria name the `vite.config.ts` check, so it
stays. `_vite_build_block` reads the whole `build` block, so a nested
object before `manifest` does not hide it, and a commented-out line does
not count.

The self-invalidation tests are guards, green from the start, like phase
2's.

#### 2. Turn on the manifest (green for the Vite test)

**File**: `cli/visualiser/frontend/vite.config.ts`

```ts
export default defineConfig({
  plugins: [bootThemePlugin(), react()],
  build: {
    manifest: true,
  },
  server: {
```

#### 3. Embed test on the real frontend (red)

Run `mise run build:frontend` first, so `dist/.vite/manifest.json` exists.

**File**: `cli/visualiser/server/src/assets.rs` (new module after
`embed_tests`)

```rust
#[cfg(all(test, not(feature = "dev-frontend")))]
mod frontend_embed_tests {
    use super::{default_dist_path, Frontend};

    #[test]
    fn the_vite_build_manifest_is_left_out_of_the_embedded_frontend() {
        let built_manifest = default_dist_path().join(".vite/manifest.json");
        assert!(
            built_manifest.is_file(),
            "no {} — run build:frontend first",
            built_manifest.display()
        );
        assert!(Frontend::get("index.html").is_some());
        assert!(Frontend::iter().any(|path| path.starts_with("assets/")));
        assert!(Frontend::get(".vite/manifest.json").is_none());
    }
}
```

The on-disk assert stops the test passing vacuously against a stub-only
`dist/`. The `index.html` and `assets/` asserts stop an over-broad
`#[exclude]` passing by emptying the embed. `mise run test:unit:visualiser`
always builds the frontend first.

Run `mise run test:unit:visualiser --filter vite_build_manifest`. It fails
on the last assert, because the manifest is embedded.

**File**: `tasks/test/unit.py` (`visualiser` docstring, lines 34-37): name
`frontend_embed_tests` in the embed-dist pass, and say that it needs a real
`build:frontend`, not only `dist/index.html`.

#### 4. Exclude the manifest from the embed (green)

**File**: `cli/visualiser/server/Cargo.toml` (line 40)

```toml
rust-embed = { version = "8", features = [
    "compression",
    "include-exclude",
], optional = true }
```

**File**: `cli/visualiser/server/src/assets.rs` (lines 69-72)

```rust
#[cfg(not(feature = "dev-frontend"))]
#[derive(rust_embed::Embed)]
#[folder = "../frontend/dist"]
#[exclude = ".vite/*"]
struct Frontend;
```

`cli/Cargo.lock` gains a `globset` edge under `rust-embed-utils`. Commit
the updated lockfile, because CI fetches with `--locked`.

#### 5. Freshness and ordering for the build (green for the mise tests)

**File**: `mise.toml` (`build:frontend`, lines 207-210)

```toml
[tasks."build:frontend"]
description = "Build the visualiser frontend (Vite production build into dist/)"
depends = ["deps:install:node"]
run = "invoke build.frontend"
sources = [
  "cli/visualiser/frontend/src/**/*",
  "cli/visualiser/frontend/public/**/*",
  "cli/visualiser/frontend/index.html",
  "cli/visualiser/frontend/vite.config.ts",
  "cli/visualiser/frontend/tsconfig*.json",
  "cli/visualiser/frontend/package.json",
  "cli/visualiser/frontend/package-lock.json",
]
outputs = ["cli/visualiser/frontend/dist/.vite/manifest.json"]
```

**File**: `mise.toml` (`build:frontend:stub`, line 754, and
`types:frontend:check`, line 875): add

```toml
wait_for = ["build:frontend"]
```

`wait_for` orders a task after `build:frontend` only when both are in the
same run, so `mise run lint:check` alone is unchanged. In `default`, the
stub then finds the real `index.html` and does nothing. Every lane that
depends on the stub starts after the real build. So the visualiser's
`build.rs` no longer records a time older than the rewritten `dist/`, and
the next run does not recompile it again.

#### 6. Cold runs delete `dist/` (red, then green)

Each test below states the deletion list as literal expected output,
except where it says otherwise, so a reader sees the real paths.

**Red before the change:**

- `tests/unit/tasks/shared/build_measurement/test_cache_states.py`
  (lines 17-22): add `Path("cli/visualiser/frontend/dist")` to the `COLD`
  row's expected deletions.
- `tests/unit/tasks/shared/build_measurement/test_reports.py`
  (`test_the_preflight_names_what_the_state_touches_and_deletes`, COLD row,
  lines 380-386): add `"    /checkout/cli/visualiser/frontend/dist"`.
- `tests/unit/tasks/shared/build_measurement/test_session.py`:
  - `test_progress_says_priming_was_skipped_and_what_is_being_deleted`
    (lines 525-537): widen the slice to `start + 5` and add the `dist`
    line;
  - `test_unremoved_trash_stops_the_session_before_the_next_timed_run`
    (lines 554-567): expect "another copy of cli/target,
    cli/visualiser/frontend/node_modules and cli/visualiser/frontend/dist";
  - `test_a_cold_preflight_lists_what_will_be_deleted` (lines 617-626):
    also assert the `dist` line.
- `tests/unit/tasks/shared/build_measurement/test_workspace.py`:
  - seed `cli/visualiser/frontend/dist/index.html` in `_checkout` (line
    33);
  - in `test_cold_deletes_the_target_and_frontend_node_modules` (line
    173), assert that `dist/` is gone too, and rename it
    `test_cold_deletes_the_target_and_the_frontend_install_and_build`;
  - give the session twin at line 432 the same rename. Add
    `frontend_built` to `Observation` (line 366), record it in
    `ObservedBuild.__call__`, and re-seed `dist/index.html` there beside
    the other two sentinels, so every timed run starts with a built
    `dist/`. Assert `frontend_built` is false before each run.

**Green from the start, red only mid-change:**

- `tests/unit/tasks/test_measure.py`
  (`test_the_cache_state_help_names_what_cold_deletes`, lines 3931-3940):
  check `"warm-no-op"`, `"incremental"` and `"cold"`, then every path in
  `BuildCacheState.COLD.deletions`, rather than a hand-copied list. It
  passes today, turns red once `locations.py` gains `dist`, and turns
  green again with the help edit below.
- `tests/unit/tasks/test_measure.py`
  (`test_isolate_with_cold_exits_one_and_nothing_is_deleted`, lines
  3942-3957): seed one file under every path in
  `BuildCacheState.COLD.deletions`, rather than two hand-picked files. It
  is a guard and stays green.

Then:

**File**: `tasks/shared/build_measurement/locations.py` (lines 19-22)

```python
COLD_DELETIONS = (
    CLI_TARGET_DIR.relative_to(REPO_ROOT),
    (FRONTEND / "node_modules").relative_to(REPO_ROOT),
    (FRONTEND / "dist").relative_to(REPO_ROOT),
)
```

**File**: `tasks/measure.py` (lines 3730-3735), the `cache_state` help:

```python
        "cache_state": (
            "warm-no-op (default), incremental or cold. incremental "
            "touches cli/kernel/src/lib.rs before every timed run; cold "
            "skips priming and deletes cli/target, "
            "cli/visualiser/frontend/node_modules and "
            "cli/visualiser/frontend/dist before every timed run."
        ),
```

**File**: `tasks/shared/build_measurement/session.py`
(`_stop_if_trash_would_pile_up`, lines 424-426): join the deletions as a
list, with ", " between all but the last two and " and " before the last,
so three paths read as "a, b and c".

#### 7. Documentation

- **File**: `tasks/README.md` (lines 669-670): name
  `cli/visualiser/frontend/dist` beside `cli/target` and `node_modules` in
  the cold-state description.
- **File**: `tasks/README.md`: add a `### Task freshness` subsection under
  "Conventions (learn once)", after "Running a subset of tests". It says:
  - a task that declares `sources` and `outputs` is skipped when no
    source changed and every output is newer than every source. Outputs
    take three forms in `mise.toml`: a glob (`docs:build`,
    `docs:generate`), `{ auto = true }`
    (`deps:install:docs-playwright`), or a single marker file
    (`deps:install:docs`, `deps:install:node`, `build:frontend`);
  - a task whose output directory something else also writes declares a
    marker file that only the real producer writes. So a stub `dist/` or
    a deleted `node_modules` counts as stale;
  - no source may match a file its task writes, or the task invalidates
    itself. `tests/unit/tasks/test_task_freshness.py` enforces this for
    the frontend tasks;
  - `mise run --force <task>` forces a rerun;
  - these rules were checked against mise 2026.10.8. After a mise bump,
    re-check that a second `mise run` skips both frontend tasks, that
    touching a source reruns its task, and that a `dist/` holding only
    the stub's `index.html` reruns `build:frontend`.

#### 8. Watch `dist/` only in release builds (added during implementation)

The first manual check found that, after a real frontend build, the clippy
lanes re-checked `accelerator-visualiser` on every later no-change run.
The visualiser `build.rs` re-ran because `dist/` changed. clippy then
re-checked the lib, but rustc does not rewrite an unchanged `.rmeta`, and
Cargo judges a check unit by that file. So the lib stayed older than the
build script's output for good. Before this phase the build script re-ran
on every run, which hid this.

In a debug build rust-embed reads `dist/` at runtime, so its contents never
reach the compiler. The fix moves the watch decision into
`cli/visualiser/server/build/frontend_dist.rs`, which `build.rs` and
`cli/visualiser/server/tests/frontend_dist_watch.rs` include through
`#[path]`. `build.rs` emits `cargo:rerun-if-changed=../frontend/dist` only
when Cargo's `PROFILE` is `release`, where rust-embed embeds the bytes.
`CARGO_CFG_DEBUG_ASSERTIONS`, the signal rust-embed itself uses, is not set
for this build script under cargo 1.90, so the profile stands in for it.

The `dist/index.html` assert still runs whenever the build script runs: on
a first build, and on a release build after `dist/` changes. A debug build
of an already-built target no longer notices a deleted `dist/` at compile
time. If the crate recompiles, rust-embed's derive fails on a missing
folder. Otherwise the binary reads `dist/` at runtime and answers 404
without an `index.html`. No lane relies on the compile-time failure. The
lanes that need a real bundle depend on `build:frontend`, and
`frontend_embed_tests` checks `dist/` on disk. A fresh clone still runs
the build script, so the compile-only lanes still need
`build:frontend:stub`. A target already stuck in the loop heals once, with
`cargo clean -p accelerator-visualiser`.

### Success Criteria:

#### Automated Verification:

- [x] Each new or changed test fails before its change and passes after
      it, apart from the guards and the help test, as section 6 says:
      `mise run test:unit:tasks --filter "frontend_build or vite_writes or waits_for"`,
      `mise run test:unit:visualiser --filter vite_build_manifest`,
      `mise run test:unit:tasks --filter "cache_state or deletes or isolate_with_cold or being_deleted or unremoved_trash or cold_preflight"`
- [x] The phase 1 guard passes for the new `sources`:
      `mise run test:unit:tasks --filter every_task_source_pattern`
- [x] The release-only `dist/` watch tests (section 8) fail before the
      module exists and pass after it:
      `mise run test:integration:visualiser --filter frontend`
- [x] Rust checks pass: `mise run cli:check` and `mise run server:check`
      Checked with the aggregate `mise run check`, which runs both.
- [x] Build-system checks pass: `mise run build-system:check`
      Checked with the aggregate `mise run check`.
- [x] Frontend checks pass: `mise run frontend:check`
      Checked with the aggregate `mise run check`.
- [x] The full run passes: `mise run`

#### Manual Verification:

These are the work item's B3 acceptance criteria, plus one check of mise's
state across jj workspaces.

- [x] After a `mise run` that did a real frontend build, with no changes
      since, run
      `CARGO_LOG=cargo::core::compiler::fingerprint=info mise run`.
      `build:frontend` is skipped. The log has no dirty reason under
      `dist/` for `accelerator-visualiser`.
      Passed as written before section 8. Rechecked after it: following two
      real frontend builds, a no-change run showed no dirty reason for
      `accelerator-visualiser` in any lane but `pup:check`'s own.
- [x] For each `sources` entry, touch one representative file and run
      `mise run`. `build:frontend` is not skipped, and
      `dist/.vite/manifest.json` is newer than the touched file. The
      fingerprint log of one such run names `dist/` for
      `accelerator-visualiser`, which shows the check can see a recompile.
      Checked with `mise run build:frontend` per entry, not the full
      `mise run`. After section 8 only release builds watch `dist/`, so the
      log naming `dist/` came from `mise run build:server:release`.
- [x] Add a unique marker string to a rendered component under `src/`.
      Run `mise run`. The marker appears in a file under `dist/assets/`.
      Revert afterwards.
      The marker was a `data-` attribute on `ActivityFeed`'s section, so no
      text-matching test saw it.
- [x] Replace `dist/` with only the stub: delete `dist/`, run
      `mise run build:frontend:stub`. Run `mise run build:frontend`. It is
      not skipped, and `dist/.vite/manifest.json` exists afterwards.
- [x] Run a release visualiser (`mise run build:server:release`) and
      request `/.vite/manifest.json`. It returns `index.html`.
      Served with `accelerator-visualiser serve` from a scratch project; the
      response was byte-identical to `dist/index.html`.
- [x] Complete a `mise run` in two jj workspaces of this repository. Run
      `mise run` again in the first. `deps:install:node` and
      `build:frontend` are still skipped there.
      The second workspace was a temporary one at this phase's last commit,
      forgotten and deleted afterwards. Its cold `mise run` changed no
      tracked file.

---

## Phase 4: Emit Build Metadata Only for Release Launchers (B6)

### Overview

Move the vergen setup into a module, `cli/launcher/build/version_stamp.rs`,
that chooses by Cargo's `PROFILE` and takes the repository explicitly.
`build.rs` and a new integration test both include it through `#[path]`.
Cut `version.rs` down to what holds in every profile, plus a dev-profile
check. Make the release-guard lane's release builds idempotent. Make the
release flows check that every staged launcher embeds the HEAD commit.

### Changes Required:

#### 1. Decision-module tests (red)

**File**: `cli/launcher/Cargo.toml`, `[dev-dependencies]`

```toml
vergen-gitcl = { workspace = true }
```

**File**: `cli/launcher/tests/version_stamp.rs` (new)

```rust
#[path = "../build/version_stamp.rs"]
mod version_stamp;

use std::error::Error;
use std::path::{Path, PathBuf};

use time::format_description::well_known::Rfc3339;
use time::OffsetDateTime;
use vcs_test_support::workbench::Workbench;
use version_stamp::{version_stamp, BuildProfile};

const REPOSITORY_ROOT: &str = "PG-r";
const CRATE_DIRECTORY: &str = "PG-s";
const OVERRIDES: [&str; 3] =
    ["VERGEN_IDEMPOTENT", "VERGEN_GIT_SHA", "VERGEN_BUILD_TIMESTAMP"];

struct Stamped {
    lines: Vec<String>,
    head_commit: String,
    head_file: PathBuf,
}

fn stamped(profile: BuildProfile) -> Result<Stamped, Box<dyn Error>> {
    for name in OVERRIDES {
        assert!(
            std::env::var_os(name).is_none(),
            "{name} is set, so vergen would use it instead of the fixture"
        );
    }
    let workbench = Workbench::for_this_test()?;
    let matrix = workbench.matrix()?;
    let crate_directory = matrix.start(CRATE_DIRECTORY)?;
    let mut out = Vec::new();
    version_stamp(profile, crate_directory)?.emit_to(&mut out)?;
    Ok(Stamped {
        lines: String::from_utf8(out)?.lines().map(str::to_owned).collect(),
        head_commit: workbench
            .hermetic()
            .git(&["rev-parse", "HEAD"], crate_directory)?,
        head_file: matrix.start(REPOSITORY_ROOT)?.join(".git/HEAD"),
    })
}

impl Stamped {
    fn embedded_env(&self, key: &str) -> Option<&str> {
        let prefix = format!("cargo:rustc-env={key}=");
        self.lines.iter().find_map(|line| line.strip_prefix(&prefix))
    }

    fn watches(&self, path: &Path) -> bool {
        self.lines
            .iter()
            .filter_map(|line| line.strip_prefix("cargo:rerun-if-changed="))
            .any(|watched| Path::new(watched) == path)
    }
}

#[test]
fn only_the_release_profile_is_a_release_build() {
    assert_eq!(
        BuildProfile::from_cargo_profile("release"),
        BuildProfile::Release
    );
    assert_eq!(
        BuildProfile::from_cargo_profile("debug"),
        BuildProfile::Development
    );
}

#[test]
fn a_release_build_embeds_the_head_commit_build_time_and_target(
) -> Result<(), Box<dyn Error>> {
    let stamp = stamped(BuildProfile::Release)?;
    assert_eq!(
        stamp.embedded_env("VERGEN_GIT_SHA"),
        Some(stamp.head_commit.as_str()),
        "{:#?}",
        stamp.lines
    );
    let built = stamp
        .embedded_env("VERGEN_BUILD_TIMESTAMP")
        .ok_or("no build timestamp")?;
    OffsetDateTime::parse(built, &Rfc3339)?;
    assert!(stamp.embedded_env("VERGEN_CARGO_TARGET_TRIPLE").is_some());
    Ok(())
}

#[test]
fn a_release_build_rebuilds_when_head_moves() -> Result<(), Box<dyn Error>> {
    let stamp = stamped(BuildProfile::Release)?;
    assert!(stamp.watches(&stamp.head_file), "{:#?}", stamp.lines);
    Ok(())
}

#[test]
fn a_development_build_embeds_only_the_target() -> Result<(), Box<dyn Error>> {
    let stamp = stamped(BuildProfile::Development)?;
    assert_eq!(stamp.embedded_env("VERGEN_GIT_SHA"), None);
    assert_eq!(stamp.embedded_env("VERGEN_BUILD_TIMESTAMP"), None);
    assert!(stamp.embedded_env("VERGEN_CARGO_TARGET_TRIPLE").is_some());
    Ok(())
}

#[test]
fn a_development_build_ignores_head() -> Result<(), Box<dyn Error>> {
    let stamp = stamped(BuildProfile::Development)?;
    assert!(!stamp.watches(&stamp.head_file), "{:#?}", stamp.lines);
    Ok(())
}
```

The tests run git against the hermetic `PG-s` fixture, so they do not
depend on the checkout's own layout. The SHA must equal the fixture's
HEAD, read through `Hermetic::git` (which checks git's exit status and
trims its output). That equality rejects vergen's placeholder and a short
SHA. The watch must name the fixture's own `.git/HEAD`. Each test opens
one workbench, through `stamped`.

`stamped` refuses to run while any of `OVERRIDES` is set, because vergen
would then report the environment's value, not the fixture's. Until
section 4 rewires `build.rs`, the dev build still sets `VERGEN_GIT_SHA` and
`VERGEN_BUILD_TIMESTAMP` for the launcher's test processes. So these tests
fail first to compile, then at that refusal, and pass only once section 4
lands. Section 4 ends with a mutation check, which shows the development
assertions failing on their own terms.

**Register the new matrix consumer.** The binary adopts the shared matrix,
so it must be a listed consumer, as `tasks/README.md`'s "Shared VCS
fixtures" checklist requires:

- `tests/unit/tasks/shared/shared_fixtures/test_consumers.py`: add
  `"accelerator::version_stamp"` to
  `test_the_matrix_consumers_are_the_five_binaries_that_adopt_it`, and
  rename it `test_the_matrix_consumers_are_the_six_binaries_that_adopt_it`.
  It fails.
- `tasks/shared/shared_fixtures/consumers.py`: add
  `"accelerator::version_stamp": _MATRIX` to `CONSUMERS`. It passes.
- `tests/unit/tasks/shared/shared_fixtures/test_log.py`: add the same id to
  `MATRIX_CONSUMERS` (line 37), so the clean-run fixture adopts it. The
  tuple is sorted, so the id goes first. Two tests drop `CLASSIFY` by
  position with `MATRIX_CONSUMERS[1:]`:
  `test_a_silent_consumer_of_a_passing_unfiltered_run_is_named` (line 484)
  and `test_a_consumer_that_only_copies_is_not_silent` (line 541). Change
  both to drop it by value:
  `(b for b in MATRIX_CONSUMERS if b != CLASSIFY)`.

Without this, `test:unit:cli` fails filtered and unfiltered: an unlisted
binary that adopts the matrix, or builds it privately, fails the lane.

#### 2. The decision module (still red, at the refusal)

**File**: `cli/launcher/build/version_stamp.rs` (new)

```rust
//! vergen's `fail_on_error()` is intentionally not called: a git-less or
//! shallow build degrades to a placeholder rather than failing to compile.
//!
//! `crate_directory` must lie below the repository root: vergen checks the
//! git dir it watches against the process's own directory, and git prints
//! a relative one at the root.

use std::error::Error;
use std::path::Path;

use vergen_gitcl::{BuildBuilder, CargoBuilder, Emitter, GitclBuilder};

const SHORT_SHA: bool = false;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum BuildProfile {
    Release,
    Development,
}

impl BuildProfile {
    pub fn from_cargo_profile(profile: &str) -> Self {
        if profile == "release" {
            Self::Release
        } else {
            Self::Development
        }
    }
}

pub fn version_stamp(
    profile: BuildProfile,
    crate_directory: &Path,
) -> Result<Emitter, Box<dyn Error>> {
    let mut emitter = Emitter::default();
    emitter.add_instructions(
        &CargoBuilder::default().target_triple(true).build()?,
    )?;
    if profile == BuildProfile::Release {
        let mut commit = GitclBuilder::default().sha(SHORT_SHA).build()?;
        commit.at_path(crate_directory.to_path_buf());
        emitter
            .add_instructions(
                &BuildBuilder::default().build_timestamp(true).build()?,
            )?
            .add_instructions(&commit)?;
    }
    Ok(emitter)
}
```

The module doc keeps the one existing *why* comment from `build.rs`. It
moves with the code it explains. The second paragraph records the vergen
constraint that both callers rely on.

Both includers use every item, so no `#![allow(dead_code)]` is needed. If
clippy reports dead code in one includer, add the file-level allow with a
one-line reason, as in `cli/jira-cli/src/keywords.rs:16-18`.

`vergen-gitcl` becomes a target-side dev-dependency as well as a host
build-dependency. That compiles vergen, `cargo_metadata` and
`derive_builder` once more per test configuration, and unifies `time`'s
`local-offset` feature into test builds of the workspace. `cli/Cargo.lock`
does not change. Phase 5's record and the next cold record show the cost.

#### 3. Profile-specific `version` tests (red)

**File**: `cli/launcher/tests/version.rs`

Keep `version_reports_build_baked_metadata`, but cut it to what holds in
every profile. In its body:

- keep lines 58-82: the run, the field parse, the comment at lines 70-71
  and the four equalities with the build-baked values;
- delete line 83, the "Symmetry-breaking guards" comment. In a dev build
  two of the equalities are `unknown == unknown`, so it would be false;
- keep lines 84-86, the no-empty-field loop;
- delete lines 87-102: the four-distinct-fields check, the real-SHA and
  real-date guards, and their comments;
- keep line 103, `assert_ne!(target_triple, UNKNOWN);`, and add
  `assert_ne!(version, target_triple);` after it, with no comment;
- delete lines 104-111, the RFC 3339 parse and its comment.

Delete the `HashSet` import (line 9) and the `time` imports (lines 13-14).
The `time` dev-dependency stays, because other launcher tests use it.

Add one profile-gated module.

```rust
// Tests cannot see Cargo's `PROFILE`, so `debug_assertions` stands in for
// the dev profile.
#[cfg(debug_assertions)]
mod development_build {
    use super::{run, version_fields, UNKNOWN};
    use std::error::Error;

    #[test]
    fn reports_no_commit_or_build_time() -> Result<(), Box<dyn Error>> {
        let output = run(&["version"], &[])?;
        let (_, commit_sha, build_date, _) =
            version_fields(&String::from_utf8(output.stdout)?)?;
        assert_eq!(commit_sha, UNKNOWN);
        assert_eq!(build_date, UNKNOWN);
        Ok(())
    }
}
```

`debug_assertions` is a signal independent of `build.rs`'s decision. So if
`build.rs` ever chose `Release` for every profile, this test would fail in
CI. It relies on no profile in `cli/Cargo.toml` overriding
`debug-assertions`; none does, and Migration Notes record the dependency.
No release-profile module is added: no lane runs one, and the release flows
check the staged launchers instead (section 6).

`development_build` fails while `build.rs` still emits every value.

#### 4. Wire `build.rs` to the module (green)

**File**: `cli/launcher/build.rs`

```rust
//! Emits the `version` build metadata via vergen and copies the committed
//! release public key into `OUT_DIR` for the launcher to `include_str!`.

#[path = "build/version_stamp.rs"]
mod version_stamp;

use std::error::Error;
use std::path::Path;

use version_stamp::{version_stamp, BuildProfile};

fn main() -> Result<(), Box<dyn Error>> {
    embed_release_public_key()?;
    embed_expected_tree_digests()?;

    let profile = BuildProfile::from_cargo_profile(&std::env::var("PROFILE")?);
    let crate_directory = std::env::var("CARGO_MANIFEST_DIR")?;
    version_stamp(profile, Path::new(&crate_directory))?.emit()?;
    Ok(())
}
```

Cargo runs `build.rs` in `CARGO_MANIFEST_DIR`, so passing it keeps git's
view unchanged. `embed_release_public_key` and
`embed_expected_tree_digests` stay unchanged.
`test_bootstrap_coverage.py:44-48` still finds `accelerator-release.pub` in
`build.rs`.

The decision-module tests and `development_build` now pass. Then run a
one-off mutation check in two halves, reverting each before the next.
`build.rs` compiles the same `version_stamp.rs`, so a mutation that
reaches it makes the dev build set `VERGEN_GIT_SHA` again, and `stamped()`
refuses before any assertion runs. `cfg!(test)` is true in the test crate
and false in `build.rs`, which separates the two:

1. Change the guard to `profile == BuildProfile::Release || cfg!(test)`.
   Only the test crate sees the change. Run
   `mise run test:unit:cli --filter 'binary(=version_stamp)'`.
   `a_development_build_embeds_only_the_target` fails on its
   `VERGEN_GIT_SHA` `assert_eq!`, and `a_development_build_ignores_head`
   fails on its `watches` assertion. Revert.
2. Change the guard to `true`, so `build.rs` emits every value for every
   profile. Run `mise run test:unit:cli --filter 'binary(=version)'`.
   `development_build::reports_no_commit_or_build_time` fails on its
   `commit_sha` `assert_eq!`. Revert.

#### 5. Make the release-guard builds idempotent

**File**: `tests/integration/release_guard/test_release_guard.py`

Add a module constant beside `_RELEASE_GUARD_TARGET_DIR`:

```python
_ENV_WITHOUT_GIT_HEAD_WATCH = {"VERGEN_IDEMPOTENT": "1"}
```

Spread it into the `env` of `_build_release` (line 57) and of
`guarded_release_check` (line 132), after `**os.environ`. vergen then adds
no `.git/HEAD` watch and no live timestamp to these release builds. It
still embeds the SHA current at the build script's last run, which goes
stale; the lane reads neither value. Its own target directory keeps the
setting from fighting other lanes' fingerprints. The constant's name
carries the reason, so it needs no comment.

**File**: `tasks/README.md` ("The test-loopback release guard", line 486):
add that the lane's builds set `VERGEN_IDEMPOTENT=1`, so a commit does not
rebuild them.

This is test-harness configuration. Its red step is the first B6 manual
check below, which fails without it.

#### 6. Check the HEAD commit in staged launchers (red, then green)

**Files**:
The check now proves more than the version, so it takes a name for what it
establishes: `assert_staged_launchers_built_from(version, *, commit)`. The
commit is keyword-only, so the two strings cannot be swapped.

- `tests/unit/tasks/test_build.py` (`TestAssertStagedLauncherVersions`,
  lines 86-115): rename the class `TestAssertStagedLaunchersBuiltFrom`.
  Call the new name with `commit=` a 40-character commit, and write that
  commit into every staged binary. In
  `test_raises_when_a_launcher_embeds_the_wrong_version`, write the commit
  into the stale binary too, and match `does not embed the release
  version`, so the test names only the version failure. Add
  `test_raises_when_a_launcher_lacks_the_head_commit`, where one binary
  embeds the version but not the commit, and the call raises
  `RuntimeError` matching `does not embed the commit`.
  Update the import at line 18 and the section banner at line 83 to the
  new name.
- `tests/unit/tasks/test_git.py`: add
  `test_head_commit_is_the_stripped_output_of_rev_parse_head`.
- `tests/integration/tasks/test_release.py`: rename the three patches of
  `assert_staged_launcher_versions` (lines 106, 146 and 179) and the
  assertion at line 125 to `assert_staged_launchers_built_from`. Mock
  `git.head_commit` in both `_setup`s (`TestPrereleasePrepare`, lines
  101-127; `TestReleasePrepare`, line 167), and in
  `test_cross_compile_happens_after_version_bump` (line 146), which builds
  its own mocks. Give `TestReleasePrepare` its own
  `test_asserts_the_staged_launchers_were_built_from_head`, and rename the
  prerelease test to match. Each asserts the call with the resolved
  version and `commit=` the mocked commit.

All three fail. Then:

**File**: `tasks/git.py`

```python
def head_commit(context: Context) -> str:
    return context.run("git rev-parse HEAD", hide=True).stdout.strip()
```

**File**: `tasks/build.py` (`assert_staged_launcher_versions`, lines
594-610): rename it `assert_staged_launchers_built_from(version: str, *,
commit: str)`. Confirm each staged launcher's bytes contain both the
version and the commit. Raise a `RuntimeError` naming whichever is missing:
"does not embed the release version …" or "does not embed the commit …".
Update the docstring to say the commit shows the launcher's build script
last ran at the HEAD current at the check, so a stale cross-compile is
refused. It does not claim more: in a non-main jj workspace HEAD is the
parent repository's, and the release commit comes later.

**File**: `tasks/release.py` (lines 197 and 230):

```python
    build.assert_staged_launchers_built_from(
        resolved_version, commit=git.head_commit(context)
    )
```

The release flows bump the version without committing before they build,
so HEAD at the check is the commit vergen saw at build time.

#### 7. Documentation

- **File**: `tests/unit/tasks/test_measure.py`
  (`TestMeasureNamespaceDocs.test_taking_a_comparable_record_is_documented`,
  lines 1362-1375): remove `"make no commit"` from the required phrases,
  and assert that the rules no longer contain it. It fails while the
  bullet is there.
- **File**: `tasks/README.md` (lines 760-761): delete the bullet "make no
  commit in any workspace while a run is going: the launcher's `build.rs`
  watches the parent `.git/HEAD`." `measure:build` builds dev-profile
  launchers, which no longer read git state, and release-guard launchers,
  which build with `VERGEN_IDEMPOTENT=1` and so do not watch `.git/HEAD`.
  The doc test passes.
- **File**: `meta/work/PP-959-stop-rebuilding-unchanged-inputs.md`:
  - line 99: say that the default `mise run` also builds release-profile
    launchers in `test:integration:release-guard`, and that this plan makes
    those builds idempotent;
  - Technical Notes, lines 263-265, and Decisions, lines 314-315: replace
    the notes that `version.rs` "stays green" with the fact that its guards
    at lines 84-111 fail in a dev build, and that this plan replaces them
    with a dev-profile check and a release-time check of the staged
    launchers.
- **File**: `tests/integration/entrypoint/test_accelerator_entrypoint.py`
  (lines 1354-1356): delete the comment's second sentence, about vergen
  commit and build stamps. Dev launchers no longer carry them, so the
  equality no longer pins a particular build.

### Success Criteria:

#### Automated Verification:

- [x] The matrix-consumer pin fails before `CONSUMERS` lists the new
      binary and passes after it:
      `mise run test:unit:tasks --filter matrix_consumers`
      The full run also failed two tests the plan did not name, which pin
      the matrix's adoption count in the fixture summary:
      `test_session.py`'s
      `test_removes_the_run_and_prints_the_summary` and `test_rust.py`'s
      `test_prints_the_fixture_summary`. Both now expect 6 adoptions.
- [x] The decision-module tests fail before the module exists, and pass
      once `build.rs` is wired:
      `mise run test:unit:cli --filter 'binary(=version_stamp)'`
      The mutation check's second half used
      `profile == BuildProfile::Release || true`, not `true`: with `true`
      the build script's `--deny=warnings` rejects the unused `profile`.
      Both halves failed as section 4 says.
- [x] `development_build::reports_no_commit_or_build_time` fails before
      `build.rs` is wired and passes after it:
      `mise run test:unit:cli --filter 'binary(=version)'`
- [x] The staged-launcher and `head_commit` tests fail before their change
      and pass after it:
      `mise run test:unit:tasks --filter "StagedLaunchers or test_head_commit"`
      and `mise run test:integration:tasks --filter built_from_head`
- [x] The doc test fails before the README bullet goes and passes after:
      `mise run test:unit:tasks --filter comparable_record`
- [x] The release guard still passes: `mise run test:integration:release-guard`
- [x] Rust checks pass: `mise run cli:check`
- [x] `test:unit:cli`'s no-recompile check passes: `mise run test:unit:cli`
      Checked within the full `mise run`.
- [x] The full run passes: `mise run`

#### Manual Verification:

These are the work item's B6 acceptance criteria.

- [x] After a completed `mise run` in a non-main jj workspace, move the
      parent repository's `.git/HEAD` (a commit in the main jj workspace).
      Run `CARGO_LOG=cargo::core::compiler::fingerprint=info mise run` in
      the non-main workspace. No dirty reason for `accelerator` names
      `.git/HEAD` or a `VERGEN_` variable.
      HEAD was moved with `jj new` in the main jj workspace. Nothing in the
      log names `.git/HEAD` or a `VERGEN_` variable. Only `pup:check`
      rebuilt `accelerator`, for its own lane's changed `Check` config.
- [x] Positive control: run `cargo build --release -p accelerator` in the
      same workspace's `cli/`, make another commit in the main jj
      workspace, then run the same command with the same `CARGO_LOG`. The
      log names `.git/HEAD` for `accelerator`.
      The second commit was another `jj new` in the main jj workspace.
      The build script's dirty reason named the parent's `.git/HEAD` as
      stale.
- [x] `cli/target/debug/accelerator version` prints `commit: unknown` and
      `built:  unknown`.
- [x] In the main jj workspace's `cli/`, run
      `cargo build --release -p accelerator`, make a new commit, and run it
      again. `cli/target/release/accelerator version` prints the SHA from
      `git rev-parse HEAD` at the repository root, and a build timestamp
      later than the first build's.
      The builds ran in this non-main workspace's `cli/`, the same two as
      the positive control, so they built this phase's code. The main
      workspace's checkout need not hold it. HEAD was moved with `jj new`
      in the main jj workspace. The rebuilt launcher printed the new HEAD
      commit and a later build timestamp. Both `jj new` changes were
      abandoned afterwards, and the main workspace was put back on its
      original change.

---

## Phase 5: Record the Warm No-op Measurement

### Overview

Take a warm no-op `measure:build` record on this item's branch, after
phases 2 and 3, on the macOS host. Commit it under `meta/measurements/`.
This proves the skips through the PP-960 instrument.

### Changes Required:

Follow `tasks/README.md:639-783`:

1. Make sure phases 2 and 3 (and phase 4, if it shares the branch) are
   committed. The measured commit is the nearest first-parent commit that
   changes anything outside `meta/measurements/`.
2. Run `mise run` twice, so the first run after the phases have landed is
   not a timed one. Unless phase 4 is on the branch, make no commit in
   any jj workspace from here until the record is taken: the dev
   launcher's `build.rs` still watches `.git/HEAD`, and a rebuild would
   show in `lint:cli:check`.
3. Run `mise run measure:build -- --host-settings devtools --keep`, with
   the IDE open on the project.
4. Retake on any fetch failure, or if `syspolicyd`, `ide` or `fsnotifier`
   in `summary.processes` is `absent` or flagged.
5. Compare with the previous kept full-mode `devtools` warm no-op record,
   whose `conditions.mode` is `"full"`, not an `--isolate` record. Today
   that is `build_2026-11-17T070532Z_engywook_warm-no-op_devtools.json`.
   Run `mise run measure:compare-builds -- <previous> <current>`. Look into
   any change beyond noise outside the two tasks.
6. Commit only `meta/measurements/<run id>.json`.

### Success Criteria:

#### Automated Verification:

- [x] Every committed record is readable:
      `mise run test:unit:tasks --filter every_committed_build_record_is_readable`
      The record is
      `build_2026-12-04T121353Z_engywook_warm-no-op_devtools`. It measures
      the dompurify bump that fixed GHSA-hrxw-jjj6-2g2j, which landed on
      top of phase 4. A first take that day was discarded: the advisory,
      published between the warm-up runs and the session, failed
      `docs:audit:check` in every run, and the host was on battery.
- [x] In the new record, `build:frontend` and `deps:install:node` are each
      `absent` / `skipped`:
      `jq -e '.summary.tasks | [.["build:frontend"], .["deps:install:node"]] | all(.presence == {"standing": "absent", "absence": "skipped"})' meta/measurements/<run id>.json`
- [x] In every timed run, the lanes that only recompiled the visualiser
      compile and check nothing:
      `jq -e '[.runs[].tasks | .["lint:server:check"], .["lint:cli:check"], .["test:unit:visualiser"] | .units.compiling + .units.checking] | all(. == 0)' meta/measurements/<run id>.json`

This is an absolute check on purpose. The old waste happened identically
in every run: the 17 Nov record shows 2, 1 and 1 for these lanes in all
five runs. So a check that runs agree with each other cannot see it.
`lint:cli:check` reports its visualiser re-check under `units.checking`,
which is why both counts are summed. The check also relies on phase 3's
release-only `dist/` watch: without it, the clippy lanes re-check the
visualiser on every run after any real frontend build. `pup:check` is left out: cargo
prints one line per package, and pup re-checks every workspace member on
every run, so its count says nothing about `dist/`.

#### Manual Verification:

- [x] The record's `mise` field names the mise version used.
      `2026.10.8 macos-arm64 (2026-10-11)`.
- [x] The compare report shows no unexplained regression in other tasks.
      Against the 17 Nov record the conditions match. Wall-clock fell
      from 276.7 s to 221.1 s, and cargo units compiling from 5 to 2.
      `test:unit:visualiser`, `lint:server:check`, `lint:cli:check`,
      `test:unit:cli`, `test:unit:frontend-licenses` and
      `test:e2e:visualiser` all fell beyond noise. The rises beyond noise
      have causes outside this plan:
      - Five tasks joined `default` since 17 Nov:
        `test:integration:design-automation`,
        `test:integration:eval-fixtures`, `test:integration:evals`,
        `build:cli:work:dev` and `lint:corpus-identity:check`.
      - `lint:store-duplication:check` rose from 7.3 s to 28.5 s. It
        rglobs `cli/` for `*.rs`, so it walks all of `cli/target` (108 GB,
        about 830k entries), and its time follows I/O contention.
      - `notices:check` was `flagged` on 17 Nov and is measured now.
      - `public-api:check` rose from 90.1 s to 132.9 s. Its queueing
        delay fell from 16–29 s to 3–14 s, and its lock wait from 6–32 s
        to 0–6 s, so its rustdoc work now runs inside a shorter, busier
        test phase. Its fastest run, 73.9 s, matches the old minimum, and
        it ends well before `test:unit:cli`.
      - The lanes that start in the first seconds rose by 1–9 s, compiling
        nothing: `test:integration:dev`, `:tasks`, `:release-guard`,
        `test:unit:vcs` and the `build:*:dev` builds. More tasks now start
        together, since none waits on the frontend.
      - `syspolicyd` rose from 2.1 s to 52.3 s. It is idle while the host
        is, and burns about half a CPU-second per second through the
        test phase, not at any task this plan changed. The 15 and 16 Nov
        full records, taken before this plan, show 31.8–92.0 s.

---

## Testing Strategy

### Unit Tests:

- `tests/unit/tasks/test_task_freshness.py`: every `sources` pattern
  matches a file; each task's sources cover its real inputs and match none
  of the files it writes; each task's single `outputs` entry;
  `vite.config.ts`'s `build` block turns on `manifest`.
- `test_mise.py`: the stub and the frontend type-check wait for
  `build:frontend`.
- `test_cache_states.py`, `test_reports.py`, `test_session.py`,
  `test_measure.py` and `test_workspace.py`: the cold state deletes
  `dist/` from a real checkout layout, before every cold run; the
  preflight, the progress lines, the trash refusal and the help name
  every deleted path; and `--isolate` with cold deletes none of them.
- `test_consumers.py` and `test_log.py`: `accelerator::version_stamp` is a
  listed matrix consumer.
- `cli/visualiser/server/tests/frontend_dist_watch.rs`: only a release
  build embeds the frontend, and only an embedding build watches `dist/`.
- `assets.rs` `frontend_embed_tests`: the real embed holds `index.html` and
  `assets/` but leaves out `.vite/manifest.json`, with a precondition that
  the manifest is on disk.
- `cli/launcher/tests/version_stamp.rs`: profile choice; against a fixture
  repository, release emits its HEAD SHA, an RFC 3339 timestamp, the
  target triple and a watch on its `.git/HEAD`; development emits only the
  target triple and no watch.
- `cli/launcher/tests/version.rs`: every profile prints the build-baked
  values; a dev-profile binary prints `unknown` for the commit and the
  build time.
- `test_build.py`, `test_git.py`: staged launchers must embed the version
  and the HEAD commit, and each failure is reported on its own.

### Integration Tests:

- `test_release.py`: each release flow passes the HEAD commit to the
  staged-launcher check, in its own test.
- `test_release_guard.py`: unchanged assertions, now on idempotent builds.
- `mise run` end to end, twice, to see the skips.
- The `measure:build` record in phase 5.

### Manual Testing Steps:

The manual steps in each phase map one-to-one to the work item's acceptance
criteria, plus phase 3's check across two jj workspaces. Run them in phase
order. Revert every temporary edit (marker strings, dependency bumps,
`description` changes) before committing.

## Performance Considerations

- The 17 Nov warm no-op record gives `build:frontend` a median of 16.47 s
  and `deps:install:node` a median of 5.08 s. Both should drop to the skip
  cost. The visualiser recompiles they caused in the clippy lanes and the
  embed-dist pass of `test:unit:visualiser` also go. `pup:check` re-checks
  every workspace member on every run for its own reasons, so its unit
  count does not fall.
- `tsc -b` in `types:frontend:check` now starts warm. On skip runs its
  `tsBuildInfoFile`s survive. On rebuild runs it waits for
  `build:frontend` and reuses the buildinfo the build just wrote.
- On runs that do rebuild the frontend, the lanes that depend on
  `build:frontend:stub` start after the real build, about 16 s later. On
  skip runs the delay is close to zero. In cold runs and on a fresh clone,
  `node_modules` and `dist/` are both missing, so these lanes wait for a
  full `npm ci` and a cold frontend build. measure's task graph models
  `depends` but not `wait_for`. So in the next cold record the wait shows
  as `queueing_delay_seconds` on `build:frontend:stub` and
  `types:frontend:check` themselves; the stub's dependants show it only in
  `start_seconds`.
- Dev-profile launcher builds in non-main jj workspaces stop rebuilding
  after each commit in the main jj workspace. So do the release-guard
  lane's release launcher builds.
- `vergen-gitcl` as a launcher dev-dependency adds a one-off compile of
  vergen's dependencies to each test configuration. It is not a per-run
  cost.
- Cold records still measure the real frontend build, because cold now
  deletes `dist/`.

## Migration Notes

- The first `mise run` after each phase lands runs the changed task once,
  because mise has no stored fingerprint for it yet. Later runs skip.
- mise judges freshness by file times. A branch switch that rewrites
  `package.json` or `package-lock.json` with the same content makes
  `npm ci` run. That is expected.
- `mise run --force <task>` still forces a rebuild. It is also the recovery
  if a failed Vite build leaves a manifest behind.
- The first release-guard run after phase 4 rebuilds its launchers once,
  because `VERGEN_IDEMPOTENT` is new in its environment.
- Rollback for each phase is a plain revert. No stored state needs
  cleaning.
- PP-958: whichever of PP-958 and PP-959 lands second re-checks the
  visualiser and launcher no-recompile criteria against the Cargo build
  configurations then in place. The `development_build` gate in
  `version.rs` assumes no profile in `cli/Cargo.toml` overrides
  `debug-assertions`. If PP-958 changes that, it also revisits the gate.

## References

- Original work item: `meta/work/PP-959-stop-rebuilding-unchanged-inputs.md`
- Codebase research:
  `meta/research/codebase/2026-11-30-PP-959-stop-rebuilding-unchanged-inputs.md`
- Source research:
  `meta/research/codebase/2026-10-28-full-build-duration-contention-and-slowness.md`
- Plan review:
  `meta/reviews/plans/2026-11-30-PP-959-stop-rebuilding-unchanged-inputs-review-1.md`
- Freshness pattern to copy: `mise.toml:101-105` (`deps:install:docs`)
- `#[path]` module precedent: `cli/jira-cli/tests/keyword_surface.rs:5-6`
- Structural test template: `tests/unit/tasks/test_frontend_dist.py`
- Fixture repositories: `cli/vcs-test-support/src/fixtures.rs:164-173`
- Follow-up that builds on this plan:
  `meta/work/drafts/draft-4h880w-stop-the-frontend-build-racing-the-dist-assert.md`
