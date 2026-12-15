---
type: "work-item"
id: "PP-1011"
external_id: "PP-1011"
aliases: ["draft-4h880w"]
title: "Let compiles run alongside the frontend build"
date: "2026-11-29T23:49:13+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "task"
priority: "medium"
parent: "work-item:PP-953"
blocked_by: ["work-item:PP-959"]
relates_to: ["work-item:PP-958", "work-item:PP-962"]
source: "codebase-research:2026-10-28-full-build-duration-contention-and-slowness"
tags: ["build-system", "frontend", "reliability"]
last_updated: "2026-12-12T15:14:57+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1011: Let compiles run alongside the frontend build

**Kind**: Task
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

On a run with a frontend change, every clippy and pup compile now waits
for the Vite build, about 16 s, because a real `build:frontend` empties
`dist/` before writing the new build. This item has the build write
beside `dist/` and swap the result in atomically, so `dist/index.html`
never goes missing, and the compiles can stop waiting.

## Context

In this item, a path that does not start at the repository root is
relative to `cli/visualiser/frontend/`.

The visualiser's `embed-dist` feature is on by default. Its `build.rs`
asserts that `dist/index.html` exists. A release build embeds the whole
of `dist/` at compile time and watches it. A debug build, which covers
clippy, pup and the dev builds, reads `dist/` at runtime, so while it
compiles only the assert touches `dist/`.

Lint-only compiles depend on `build:frontend:stub`, not on
`build:frontend`. The stub writes a placeholder `dist/index.html` only
when none exists.

Vite's default `emptyOutDir` deletes the contents of `dist/` when a build
starts. Until Vite writes the new `index.html`, the assert fails for any
compile that checks it.

PP-959 closed that race inside a single `mise run`. It gave
`build:frontend:stub` `wait_for = ["build:frontend"]`, so a stub-gated
compile waits for a real build in the same run. That ordering is the cost
this item removes: on frontend-change runs, clippy and pup sit idle
behind Vite. The gap itself still hurts readers outside the run, such as
a second `mise run`, a direct `cargo` call, or rust-analyzer running
`build.rs`.

A later change dropped Vite's manifest. `build:frontend` is now judged by
`dist/.build-complete`, a stamp written only once a build succeeds and
dated to when it started.

`emptyOutDir: false` is not an option. Vite would then never delete old
hashed assets, so they would collect in `dist/` and be embedded in the
binary.

## Requirements

1. A real `build:frontend` builds into a staging directory beside
   `dist/` and puts it in place with one atomic exchange. At every moment
   `dist/index.html` exists and belongs wholly to either the previous
   build or the new one.
2. After a build, `dist/` holds only that build's files. No hashed asset
   from an earlier build stays behind.
3. Stub-gated compiles no longer wait for a real `build:frontend` in the
   same run: `build:frontend:stub` drops `build:frontend` from its
   `wait_for`.
4. The exchange works on macOS (APFS) and on Linux under the CI runners'
   filesystems. Where the filesystem cannot exchange, the build fails
   with an error naming the cause and leaves the previous `dist/` intact.
5. Keep the freshness design: `dist/.build-complete` stays the only
   `outputs` entry of `build:frontend`, dated to the build's start, and
   `build:frontend:stub` keeps its behaviour.

## Acceptance Criteria

- [ ] Given a completed build and a change to a file under `src/`, when
      `mise run build:frontend` runs, then a watcher that checks
      `dist/index.html` every 10 ms during the run never finds it absent,
      on macOS and on Linux.
- [ ] Given a change to a file under `src/`, when `mise run` runs
      `build:frontend`, `lint:server:check` and `pup:check`, then
      `lint:server:check` and `pup:check` start before `build:frontend`
      finishes, and no compile fails on the `dist/index.html` assert.
- [ ] Given a completed build, followed by a change under `src/` and a
      second build, when `dist/assets/` is listed, then it holds exactly
      the files that a build of the same sources into an empty directory
      produces.
- [ ] Given no `dist/`, when `mise run build:frontend` runs, then `dist/`
      exists afterwards with the new build's `index.html`.
- [ ] Given a filesystem that cannot exchange directories, when
      `build:frontend` runs, then it fails with an error naming the
      unsupported exchange, and the previous `dist/` is unchanged.
- [ ] Given no `dist/`, when a lint-only compile runs, then
      `build:frontend:stub` still satisfies the `dist/index.html` assert.
- [ ] Given this item's change, when the `build:frontend` freshness tests
      in `tests/unit/tasks/test_task_freshness.py` run, then they still
      pass.

## Open Questions

- None at present.

## Dependencies

- Blocked by: PP-959 (done), which added the `wait_for` ordering, the
  `sources` and the freshness setup this item builds on.
- Related: PP-958, which changes the clippy feature passes that wait.
- Related: PP-962, which does not wait for this item. Its records are all
  warm no-op runs, which skip `build:frontend`, so this item changes
  nothing they measure.

## Assumptions

- The wait for Vite is on the slowest chain of a frontend-change
  `mise run` often enough to matter. If not, the item still protects
  readers outside the run, but saves no wall-clock time.

## Technical Notes

- `build:frontend`: `mise.toml:212` and `tasks/build.py:276-281`, which
  wraps the Vite build in `stamped_build` from
  `tasks/shared/build_stamp.py`.
- `build:frontend:stub`: `mise.toml:715` (its `wait_for` at `:718`) and
  `tasks/build.py:285`. It treats a zero-byte `index.html` as absent.
- `tests/unit/tasks/test_mise.py:425` pins the `wait_for` on the stub and
  on `types:frontend:check`. Only the stub's changes;
  `types:frontend:check` keeps its own.
- Stub-gated compiles: `mise.toml:495`, `:503`, `:722`, `:727`, `:736`,
  `:741` and `:794`.
- The assert is in `cli/visualiser/server/build.rs`; the
  `rerun-if-changed` and the release-only embedding choice are in
  `cli/visualiser/server/build/frontend_dist.rs`. `rust-embed` excludes
  `.build-complete` (`cli/visualiser/server/src/assets.rs:85-87`).
- Exchange: `renameat2(AT_FDCWD, new, AT_FDCWD, dist, RENAME_EXCHANGE)`
  on Linux (glibc 2.28+, musl 1.2.6+; `RENAME_EXCHANGE = 2`) and
  `renamex_np(new, dist, RENAME_SWAP)` on macOS 10.12+
  (`RENAME_SWAP = 0x2`). Python's standard library exposes neither, so
  this goes through `ctypes`. `EINVAL`, `ENOTSUP` and `ENOSYS`, or a
  missing symbol, mean the filesystem cannot exchange.
- On the first build there is no `dist/` to exchange with, so a plain
  rename puts the staging directory in place.
- A reader already walking the old tree keeps walking it under its new
  name. Delete the previous tree at the start of the next build, not
  straight after the exchange, so an out-of-run release build that is
  embedding it still finishes.
- The staging directory sits under `cli/visualiser/frontend/`, where
  `.gitignore` and `biome.jsonc` ignore only `dist`. Either name it so
  both already ignore it, or add it to both.
- An exchange keeps file times, so mise's view of the stamp's freshness
  does not change.

## Drafting Notes

- Reframed from "stop the race" to "let compiles run alongside the
  build". PP-959's `wait_for` already stops the race inside a run, so the
  item's value is giving back the wait. Agreed in conversation.
- Dropped this item's block on PP-962. PP-962 measures only warm no-op
  runs, where `build:frontend` is skipped and nothing here runs, so it
  owes those records nothing. Agreed in conversation.
- Chose an atomic exchange over a symlink swap so `dist/` stays a plain
  directory, and the stub, the stamp, `.gitignore` and `measure:build`'s
  cold delete need no change. Agreed in conversation.
- Chose to fail loudly where the filesystem cannot exchange, rather than
  fall back to delete-then-rename, which would bring the gap back. A
  reviewer may prefer falling back to PP-959's ordering instead.
- Criterion 3 compares against a clean build because Vite's hashes are
  deterministic for the same sources, and the manifest it used to compare
  against no longer exists.
- The watcher criterion makes the gap checkable without luck. A run that
  merely does not fail can pass by chance.

## References

- Source: `meta/research/codebase/2026-10-28-full-build-duration-contention-and-slowness.md`
- Related: PP-953, PP-958, PP-959, PP-962
- rename(2), `RENAME_EXCHANGE`: https://man7.org/linux/man-pages/man2/rename.2.html
- renamex_np(2), `RENAME_SWAP`: https://keith.github.io/xcode-man-pages/rename.2.html
- Stalled CPython proposal for a swapping rename: https://discuss.python.org/t/extending-os-rename-to-support-file-swapping-and-whiteout/22257
