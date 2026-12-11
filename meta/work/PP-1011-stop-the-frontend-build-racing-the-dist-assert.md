---
type: "work-item"
id: "PP-1011"
external_id: "PP-1011"
aliases: ["draft-4h880w"]
title: "Stop the frontend build racing the dist assert"
date: "2026-11-29T23:49:13+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "task"
priority: "medium"
parent: "work-item:PP-953"
blocked_by: ["work-item:PP-959"]
blocks: ["work-item:PP-962"]
relates_to: ["work-item:PP-958"]
source: "codebase-research:2026-10-28-full-build-duration-contention-and-slowness"
tags: ["build-system", "frontend", "reliability"]
last_updated: "2026-12-10T20:05:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1011: Stop the frontend build racing the dist assert

**Kind**: Task
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

A real `build:frontend` empties `dist/` before Vite writes the new build.
A clippy or pup compile that runs at the same time can then fail the
visualiser's `embed-dist` assert that `dist/index.html` exists. PP-959
removes this race from runs with no frontend change. This item removes it
from runs that do a real frontend build.

## Context

In this item, a path that does not start at the repository root is
relative to `cli/visualiser/frontend/`.

The visualiser's `embed-dist` feature bakes `dist/` into the binary. Its
`build.rs` asserts that `dist/index.html` exists, and watches the whole
`dist/` directory.

`lint:server:check`, `pup:check` and the other lint-only compiles depend on
`build:frontend:stub`, not on `build:frontend`. The stub writes a
placeholder `dist/index.html` only when none exists. The default task
depends on `build:frontend`. So mise can run a real frontend build and a
stub-gated compile at the same time.

Vite's default `emptyOutDir` deletes the contents of `dist/` when a build
starts. From then until Vite writes the new `index.html`, the assert fails
for any compile that checks it.

PP-959 gives `build:frontend` `sources` and `outputs`, with
`dist/.vite/manifest.json` as the only output. So a run with no frontend
change skips the build, and the race cannot occur. It still occurs on any
run that changes a frontend source.

PP-959 rejected `emptyOutDir: false`. Vite would then never delete old
hashed assets, so they would collect in `dist/` and be embedded in the
binary.

## Requirements

1. During a real `build:frontend`, `dist/index.html` always exists for any
   `embed-dist` compile. It belongs to either the previous build or the new
   build, never to neither, and is never partly written.
2. After a build, `dist/` holds only that build's files. No hashed asset
   from an earlier build stays behind.
3. Keep PP-959's freshness design: `dist/.vite/manifest.json` stays the
   only `outputs` entry of `build:frontend`, and `build:frontend:stub`
   keeps its behaviour.

## Acceptance Criteria

- [ ] Given a change to a file under `src/`, when
      `mise run build:frontend` runs, then a watcher that checks
      `dist/index.html` every 10 ms during the run never finds it absent.
- [ ] Given a change to a file under `src/`, when `mise run` runs
      `build:frontend`, `lint:server:check` and `pup:check` at the same
      time, then no compile fails on the `dist/index.html` assert.
- [ ] Given a completed build, followed by a change under `src/` and a
      second build, when `dist/assets/` is listed, then it holds only the
      files that the new `dist/.vite/manifest.json` names.
- [ ] Given no `dist/`, when a lint-only compile runs, then
      `build:frontend:stub` still satisfies the `dist/index.html` assert.
- [ ] Given this item's change, when PP-959's freshness criteria for
      `build:frontend` run, then they still pass.

## Open Questions

- Ordering or swap? Ordering makes stub-gated compiles wait for a running
  real build. It is simple, but on frontend-change runs clippy waits for
  the Vite build, about 16 s. A swap has Vite build into a temporary
  directory, then puts it in place of `dist/`, so compiles keep running in
  parallel. A two-rename swap leaves a short gap with no `dist/`. Only an
  atomic exchange removes the gap: `renamex_np` with `RENAME_SWAP` on
  macOS, `renameat2` with `RENAME_EXCHANGE` on Linux. Planning decides.

## Dependencies

- Blocked by: PP-959, which adds the `build` block, the manifest and the
  freshness setup this item builds on.
- Blocks: 0370 (PP-962), whose condition records must measure the build
  after this change.
- Related: PP-958, which changes the clippy feature passes that take part
  in the race.

## Assumptions

- The race occurs in practice on runs with a frontend change, as the
  source research reports, and is not only possible in theory.

## Technical Notes

- `build:frontend`: `mise.toml:207` and `tasks/build.py:274-276`.
- `build:frontend:stub`: `mise.toml:754` and `tasks/build.py:280`. It
  treats a zero-byte `index.html` as absent.
- Stub-gated compiles: `mise.toml:534`, `mise.toml:542`, `mise.toml:760`,
  `mise.toml:765`, `mise.toml:774`, `mise.toml:779` and `mise.toml:832`.
- The `embed-dist` assert and its `rerun-if-changed`:
  `cli/visualiser/server/build.rs`.
- A swap keeps file times through a rename, so the manifest's freshness
  for mise does not change.

## Drafting Notes

- The watcher criterion makes the race checkable without luck. A run that
  merely does not fail can pass by chance.
- Requirement 2 is what rules out `emptyOutDir: false`, so it is stated as
  a requirement, not only in Context.
- Left the choice between ordering and swap to planning. Agreed in
  conversation.

## References

- Source: `meta/research/codebase/2026-10-28-full-build-duration-contention-and-slowness.md`
- Related: PP-953, PP-958, PP-959
