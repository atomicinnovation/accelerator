---
type: "work-item"
id: "PP-959"
title: "Stop rebuilding unchanged inputs"
date: "2026-10-28T16:18:46+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "ready"
kind: "task"
priority: "high"
parent: "work-item:PP-953"
blocks: ["work-item:PP-962", "work-item:draft-4h880w"]
relates_to: ["work-item:PP-960", "work-item:PP-958", "work-item:PP-943"]
source: "codebase-research:2026-10-28-full-build-duration-contention-and-slowness"
tags: ["build-system", "performance", "frontend", "rust"]
last_updated: "2026-11-30T00:16:20+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
external_id: "PP-959"
aliases: ["0367"]
---

# PP-959: Stop rebuilding unchanged inputs

**Kind**: Task
**Status**: Ready
**Priority**: High
**Author**: Toby Clemson

## Summary

Two tasks and one build script redo work that nothing needs:
- the frontend build, `build:frontend`, which runs even when its inputs are
  unchanged;
- the frontend `npm ci`, `deps:install:node`, which runs even when its
  inputs are unchanged;
- the launcher's build script, which reruns whenever the parent repository's
  `HEAD` moves, although dev builds need neither the git SHA nor the build
  timestamp.

Each triggers further rebuilds downstream. The two tasks get freshness
checks. In dev builds, the build script stops emitting the git SHA and the
build timestamp, and stops watching `HEAD`. Together they remove that
churn.

Of the work left under PP-953, the two tasks act most directly on the warm
no-op build that the epic's 200 s target measures. The launcher's build
script acts on a different case: a warm run in another jj workspace after a
commit in the main jj workspace. Release-profile launcher builds keep
rebuilding when `HEAD` moves, on purpose, so that they keep the git SHA and
the build timestamp.

## Context

B3, B4 and B6 are the recommendation IDs from the source research.

In this item, a path that does not start at the repository root is
relative to `cli/visualiser/frontend/`. Paths that start at the repository
root begin with `cli/`, `tasks/` or `meta/`, or name a root file such as
`mise.toml`.

**Frontend build (B3).** `build:frontend` declares no `sources` or `outputs`,
so it rewrites `dist/` on every run. The visualiser's `embed-dist` feature
bakes `dist/` into the binary. Its `build.rs` asserts that
`dist/index.html` exists, and watches the whole `dist/` directory. So even a
no-op run recompiled `accelerator-visualiser` in `pup:check` and in the
`embed-dist` pass of `test:unit:visualiser`.

With no `build` block in `vite.config.ts`, Vite's default `emptyOutDir` also
races that `build.rs` assert. A real `build:frontend` can empty `dist/`
while a clippy or pup compile checks for `dist/index.html`.
This item removes the race only from runs with no frontend change, where
`build:frontend` is skipped. The race stays on runs that do a real build.
Its fix is out of scope here, and draft-4h880w captures it.

`build:frontend:stub` writes a placeholder `dist/index.html` when none
exists. So lint-only compiles, which never run the real frontend build,
satisfy the `embed-dist` assert. If freshness
were judged on `dist/index.html`, a placeholder newer than the sources
would make mise skip the real build, and the placeholder would be embedded.

**`npm ci` (B4).** `deps:install:node` runs `npm ci` unconditionally. That
deletes `node_modules`, and with it the `tsBuildInfoFile`s and the Vite
cache. So both `tsc -b` runs, in `npm run build` and in `types:frontend`,
start cold. The IDE also re-indexes each
recreated `node_modules`.

**Launcher build script (B6).** The launcher's `build.rs` uses vergen-gitcl,
which watches the parent repository's `.git/HEAD`. So commits in the main jj
workspace rebuild the launcher in every Cargo build configuration (each
distinct profile and feature set) of every other jj workspace.
`build_timestamp(true)` guarantees the recompile is never a no-op.

The parent repository is the colocated git repository at the root of the
main jj workspace. The other jj workspaces sit inside it and share its
`.git`. "Dev builds" in this item means every Cargo profile other than
`release`.

The default `mise run` builds the launcher under the dev profile, and
under the release profile only in `test:integration:release-guard`. The
implementation plan makes those release-guard builds idempotent, so they
do not watch `.git/HEAD`. Other release-profile launcher builds come from
`build:cli:cross-compile`, which the release and prerelease tasks use, and
from `measure:warm-dispatch`, `measure:launcher-size` and
`measure:summary-latency`. `measure:build` builds a release launcher only
through the release-guard lane.

The docs tasks are the only tasks that declare working `sources`/`outputs`
today, and they were skipped correctly in warm runs.

**Measured cost.** In the warm no-op record
`build_2026-11-17T070532Z_engywook_warm-no-op_devtools.json`,
`build:frontend` has a median of 16.47 s and `deps:install:node` a median of
5.08 s. Both figures exclude the visualiser recompiles they cause
downstream.

## Requirements

1. Give `build:frontend` `sources` and `outputs`, so an unchanged frontend
   leaves `dist/` untouched. The `sources` are `src/**`, `public/**`,
   `index.html`, `vite.config.ts`, `tsconfig*.json`, `package.json` and
   `package-lock.json`.
2. Judge the frontend build's freshness on a file that only Vite writes:
   the Vite manifest, `dist/.vite/manifest.json`, enabled through
   `build.manifest` in `vite.config.ts`. The manifest is the only
   `outputs` entry, so a placeholder from `build:frontend:stub` never
   counts as a fresh build.
3. Give `deps:install:node` `sources` and `outputs` keyed on
   `package.json` and `package-lock.json`, so `npm ci` runs only when they
   change. npm's own `node_modules/.package-lock.json` is the only
   `outputs` entry, so a deleted `node_modules` counts as stale.
4. In the launcher's `build.rs`, choose by Cargo's `PROFILE`. A `release`
   profile emits the git SHA and the build timestamp as today. Any other
   profile emits neither and does not watch the parent `.git/HEAD`. The
   choice lives in a module that `build.rs` includes and that a test also
   includes through `#[path]`, so an automated test covers both profiles.
5. Add a build-system test under `tests/unit/tasks/`, run by
   `test:unit:tasks`, that guards the freshness setup of `build:frontend`
   and `deps:install:node`.

## Acceptance Criteria

- [ ] Given a completed `mise run` that performed a real frontend build, and
      no file changes since, when `mise run` runs again with
      `CARGO_LOG=cargo::core::compiler::fingerprint=info`, then
      `build:frontend` is skipped and cargo logs no dirty reason under
      `dist/` for `accelerator-visualiser`. The same log does name `dist/`
      after the `sources`-change criterion's run, which shows that the check
      can see a recompile.
- [ ] Given a change to any file in `build:frontend`'s `sources`, when
      `mise run` runs, then `build:frontend` is not skipped and
      `dist/.vite/manifest.json` is newer than the changed file. This is
      checked once for each `sources` entry, with one representative file.
- [ ] Given a unique marker string added to a rendered component under
      `src/`, when `mise run` runs, then the marker appears in a file under
      `dist/assets/`.
- [ ] Given `dist/` holds only the placeholder from `build:frontend:stub`,
      written after the latest change to every file in `build:frontend`'s
      `sources`, when `mise run build:frontend` runs, then the task is not
      skipped and `dist/.vite/manifest.json` exists afterwards.
- [ ] Given a completed `mise run` and no writes to `package.json` or
      `package-lock.json` since, when `mise run` runs again, then
      `deps:install:node` is skipped. A sentinel file placed in
      `node_modules/.tmp`, beside the `tsBuildInfoFile`s, before the run
      still exists after it.
- [ ] Given one dependency's version bumped in both `package.json` and
      `package-lock.json`, for example with
      `npm install <name>@<version> --package-lock-only`, when `mise run`
      runs, then `deps:install:node` is not skipped and
      `node_modules/.package-lock.json` is newer than `package-lock.json`.
      That dependency's version in `node_modules/<name>/package.json`
      equals its version in `package-lock.json`. A change to `package.json`
      alone, such as a new `description`, also makes `deps:install:node`
      not skipped.
- [ ] Given a deleted `cli/visualiser/frontend/node_modules`, when
      `mise run` runs, then `deps:install:node` is not skipped and
      `node_modules/.package-lock.json` exists afterwards.
- [ ] Given a completed `mise run` in a non-main jj workspace, followed by
      a commit in the main jj workspace, which moves the parent repository's
      `.git/HEAD`, when the non-main jj workspace runs `mise run` again with
      no source changes and with
      `CARGO_LOG=cargo::core::compiler::fingerprint=info`, then cargo logs
      no dirty reason for the launcher crate, `accelerator`, that names
      `.git/HEAD` or a `VERGEN_` variable. The same log does name
      `.git/HEAD` for a release-profile build after the same commit, which
      shows that the check can see a recompile.
- [ ] Given a dev-profile build of the launcher, when
      `cli/target/debug/accelerator version` runs, then it prints `unknown`
      for the git SHA and for the build timestamp.
- [ ] Given the launcher's profile decision module, when its tests run,
      then they prove that `release` emits the git SHA, the build timestamp
      and the `.git/HEAD` watch, and that `debug` emits none of them.
- [ ] Given the build-system test from Requirement 5, when
      `test:unit:tasks` runs, then it fails if `build:frontend`'s only
      `outputs` entry is not `dist/.vite/manifest.json`, if
      `deps:install:node`'s only `outputs` entry is not
      `node_modules/.package-lock.json`, or if `vite.config.ts` does not
      turn on `build.manifest`.
- [ ] Given a release-profile build of the launcher with
      `cargo build --release -p accelerator` in the main jj workspace's
      `cli/`, followed by a new commit in the main jj workspace, when the
      same command runs again, then `cli/target/release/accelerator version`
      prints the SHA
      that `git rev-parse HEAD` gives at the parent repository root, and a
      build timestamp later than the first build's.
- [ ] Given a warm no-op `measure:build` record that the implementer takes
      on this item's branch before merge and commits under
      `meta/measurements/`, when its `summary.tasks` entries are read, then
      `build:frontend` and `deps:install:node` each show
      `"standing": "absent"` with `"absence": "skipped"` under `presence`.

## Open Questions

None.

## Dependencies

- Blocked by: none. PP-953 requires a warm no-op baseline before any item
  changes warm no-op behaviour. PP-960 recorded that baseline at
  `meta/measurements/build_2026-11-01T143523Z_engywook_warm-no-op_devtools.json`,
  so this item may merge. The 17 Nov record in Context is only the source
  of the current per-task costs.
- Blocks: PP-962, which measures the macOS host settings once this item,
  PP-954 and PP-955 have each landed or been abandoned.
- Blocks: draft-4h880w, which fixes the `emptyOutDir` race on runs that do
  a real frontend build. It builds on this item's `build` block and
  manifest.
- Related: PP-960, whose cold state deletes
  `cli/visualiser/frontend/node_modules` and relies on `deps:install:node`
  reinstalling it. PP-960's `measure:build` is also the instrument for the
  last acceptance criterion. The implementer runs it on the branch before
  merge, on a macOS host. The skip line that `measure:build` parses can
  change between mise versions, so the record's `mise` field names the
  version used.
- Related: PP-943, which lists this item in its `relates_to`. This item
  changes warm no-op task timings, but not the isolated `test:unit:cli`
  test durations that PP-943 measures. So it calls for no PP-943
  rebaseline record, and the merge order of the two items stays free.
- Related: PP-958, which changes the visualiser test and clippy
  configurations, and so the set of Cargo build configurations. Whichever
  item lands second re-checks the visualiser and launcher no-recompile
  criteria against the configurations then in place.
- Consumers: `build:cli:cross-compile` and the release-profile `measure:*`
  tasks rely on the release profile to keep the git SHA and build
  timestamp. No other code reads these values; see Technical Notes.
- Consumers: CI runs `deps:install:node` and `build:frontend` on a fresh
  checkout. CI caches neither `node_modules` nor `dist/`, so both tasks
  always run there.
- External: the npm registry, for the criteria that make `npm ci` run.

## Assumptions

- mise's `sources`/`outputs` caching behaves for these tasks as it already
  does for the docs tasks.

## Technical Notes

- `build:frontend`: `mise.toml:207-210` and `tasks/build.py:274-276`.
- `build:frontend:stub`: `mise.toml:754` and `tasks/build.py:280`.
- `deps:install:node`: `mise.toml:84-86` and `tasks/deps.py:199-201`.
- The docs tasks' pattern to follow: `deps:install:docs` at
  `mise.toml:101-105`.
- Directory-wide `rerun-if-changed`: `cli/visualiser/server/build.rs:20`.
- vergen setup: `cli/launcher/build.rs:18-25`. Cargo sets `PROFILE` to
  `release` for the release profile and to `debug` otherwise.
- `cli/launcher/tests/version.rs:58` compares each printed field to the same
  `option_env!("VERGEN_*")` value the binary reads. Its guards at lines
  84-111 require a real SHA and build date, so they fail in a dev build
  without them. The implementation plan replaces them with a dev-profile
  check and a release-time check that every staged launcher embeds the
  HEAD commit.
- `tsBuildInfoFile` location: `cli/visualiser/frontend/tsconfig.app.json:3`.
- The frontend uses Vite `^6`, which writes the manifest to
  `dist/.vite/manifest.json`.
- A task is skipped when mise prints `sources up-to-date, skipping` for it.
  `measure:build` classifies the same line as `skipped`
  (`tasks/shared/build_measurement/timeline.py:22`).
- `test:unit:frontend-licenses` runs its own Vite build with `--outDir` set
  to a temporary directory. It reads `vite.config.ts`, so it also writes a
  manifest there, but it never touches `dist/`.
- Any move of the parent repository's `.git/HEAD` is an equivalent trigger
  for the launcher no-recompile criterion, for a quicker check than a
  commit in the main jj workspace.
- mise judges freshness by file times. So a rewrite of `package.json` or
  `package-lock.json` with the same content, for example by a branch
  switch, makes `npm ci` run. That is expected.
- `build:cli:cross-compile` builds with `cargo zigbuild --release`, so
  Cargo sets `PROFILE` to `release` there too
  (`tasks/build.py:387`).
- The only code that reads the VERGEN values is
  `cli/launcher/src/version/outbound/build_metadata.rs`, behind
  `accelerator version`.

## Drafting Notes

- Grouped B3, B4 and B6 because all three stop work from re-running when
  inputs are unchanged. Agreed in conversation.
- The research measured these costs only indirectly. The 17 Nov record now
  gives direct figures for two of them. The criteria still test behaviour,
  plus the skipped state in a `measure:build` record, rather than seconds.
- Raised priority from medium to high because this is the next item on
  PP-953's warm no-op path while PP-943 is in review. Agreed in
  conversation.
- Chose the Vite manifest over moving the stub, so the stub and the
  `embed-dist` assert stay unchanged. Agreed in conversation.
- Chose Cargo's `PROFILE` over a release-only environment variable, so no
  release task has to set anything. Agreed in conversation.
- Added `package.json` to `deps:install:node`'s `sources`, matching
  `deps:install:docs`.
- Left the `emptyOutDir` race on real-build runs out of scope.
  `emptyOutDir: false` would leave stale hashed assets in `dist/` and so in
  the binary, and a fix to the ordering is a separate change. The fix goes
  to draft-4h880w. Agreed in conversation.
- The `measure:build` criterion is checked on the branch before merge, so
  this item closes at merge. It checks the skipped state, not the 200 s
  target, which stays with PP-953. Agreed in conversation.
- The three changes may land as separate commits. The priority rationale
  covers B3 and B4. B6 is in this item because it is small and shares the
  theme.
- Put the `PROFILE` decision in a module with its own tests, so a later
  break fails a test. `version.rs`'s guards at lines 84-111 fail in a dev
  build once the split lands, so the implementation plan replaces them with
  a dev-profile check and a release-time check of the staged launchers.
  Agreed in conversation.
- Added a build-system test for the B3 and B4 freshness setup, so a later
  edit that drops it fails a test, not only a later `measure:build` record.
  It checks configuration, not behaviour; the behaviour stays with the
  criteria above. Agreed in conversation.
- The no-recompile criteria check cargo's dirty reason, not the absence of
  a `Compiling` line. So they cover only the causes this item removes:
  `dist/` churn and the parent `.git/HEAD`. If a no-op run still recompiles
  either crate for another cause, the criteria still pass, and that cause
  goes to a follow-up item.

## References

- Source: `meta/research/codebase/2026-10-28-full-build-duration-contention-and-slowness.md`
- Measurement: `meta/measurements/build_2026-11-17T070532Z_engywook_warm-no-op_devtools.json`
- Baseline: `meta/measurements/build_2026-11-01T143523Z_engywook_warm-no-op_devtools.json`
- Related: PP-943, PP-953, PP-954, PP-955, PP-958, PP-960, PP-962
