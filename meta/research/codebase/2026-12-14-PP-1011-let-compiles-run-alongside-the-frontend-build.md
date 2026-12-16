---
type: "codebase-research"
id: "2026-12-14-PP-1011-let-compiles-run-alongside-the-frontend-build"
title: "Let compiles run alongside the frontend build: atomic dist/ exchange"
date: "2026-12-14T15:00:30+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1011"
parent: "work-item:PP-1011"
relates_to: ["codebase-research:2026-10-28-full-build-duration-contention-and-slowness", "codebase-research:2026-11-30-PP-959-stop-rebuilding-unchanged-inputs"]
topic: "Let compiles run alongside the frontend build: atomic dist/ exchange"
tags: ["research", "codebase", "build-system", "frontend", "visualiser", "mise", "vite", "rust-embed"]
revision: "2322c2e8612f488667b75ec5ad3251fcb15c23dc"
repository: "accelerator"
last_updated: "2026-12-14T15:00:30+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Let compiles run alongside the frontend build: atomic dist/ exchange

**Date**: 2026-12-14T15:00:30+00:00
**Author**: Toby Clemson
**Git Commit**: 2322c2e8612f488667b75ec5ad3251fcb15c23dc
**Branch**: PP-1011-tighten-work-item (jj workspace `build-system`)
**Repository**: accelerator

## Research Question

For work item PP-1011
(`meta/work/PP-1011-stop-the-frontend-build-racing-the-dist-assert.md`):
how do `build:frontend`, `build:frontend:stub`, `stamped_build`, the
`measure:build` cold state, the ignore rules and every reader of
`cli/visualiser/frontend/dist/` work today? What constrains a design in
which the Vite build writes into a swap directory beside `dist/` and
exchanges the two atomically (`renameat2` with `RENAME_EXCHANGE` on Linux,
`renamex_np` with `RENAME_SWAP` on macOS, through `ctypes`), so that
stub-gated compiles can drop their `wait_for` on `build:frontend`?

## Summary

The change is small in code but touches a wide surface. `build:frontend`
is a single `context.run("npm --prefix … run build")` wrapped in
`stamped_build` (`tasks/build.py:275-281`). `stamped_build` takes one
stamp path, which it both unlinks before the build and writes after it
(`tasks/shared/build_stamp.py:7-19`). Vite has no `build` config, so
`dist/` is a default, and `npm run build -- --outDir <swap>` reaches
`vite build` only, not `tsc -b`. Nothing in `tasks/` uses `ctypes` or
`errno` yet. A probe on this macOS host showed that
`ctypes.CDLL(None).renamex_np(a, b, 2)` swaps two directories, keeps
their inodes, and fails with `ENOENT` when the target is missing.

Five findings bear on the plan and are not in the work item as written:

1. **The swap directory's name is caught by four exact-name rules, not
   two.** The rules are `cli/visualiser/frontend/.gitignore` (`dist/`),
   `biome.jsonc` (`!**/dist`), `tasks/shared/sources.py:62-68`
   (`_BUILD_OUTPUT`, which prunes the format and lint walkers) and
   `COLD_DELETIONS` (`tasks/shared/build_measurement/locations.py:19-23`).
   A sibling name such as `dist.swap/` would need adding to all four.
2. **rust-embed reads `dist/` by path in every profile.** The
   `#[derive(rust_embed::Embed)]` macro walks `dist/` and reads every file
   at compile time, in debug builds too (the generated code is only
   cfg'd out). The work item's Context says "while it compiles only the
   assert touches `dist/`", which is not quite true. Every lookup goes by
   path, so the delayed deletion in Requirement 7 does not protect it.
3. **The stub can still clobber a real build in one interleaving.**
   Suppose there is no `dist/index.html`, the stub's absence check runs
   before the exchange, and its write runs after it. `atomic_write_text`
   then resolves `dist/index.html.tmp` into the *new* output and replaces
   the real `index.html` with the placeholder. The fresh stamp keeps that
   state for later runs. Requirement 6's criteria cover only a stub that
   writes *before* the exchange.
4. **The Requirement 4 acceptance criterion contradicts mise's rules.**
   It expects the next `mise run build:frontend`, with no source change,
   to run the build step after a failed exchange, but its Given has no
   source change. With the live stamp kept and the fingerprint stored,
   mise would skip. The Requirement 9 criteria do include "a change under
   `src/`".
5. **Lane placement.** Every real-`mise run` freshness test lives in
   `tests/integration/tasks/test_mise_freshness.py`
   (`test:integration:tasks`), not `test:unit:tasks`. Both lanes run on
   `ubuntu-latest` and `macos-latest` in CI.

## Detailed Findings

### `build:frontend` and `stamped_build`

- Task: `tasks/build.py:275-281`.
  `stamped_build(FRONTEND_BUILD_STAMP, lambda: context.run(f"npm --prefix {FRONTEND} run build"))`.
  It sets no `cwd`, `env`, `warn` or `pty`. A failure raises invoke's
  `UnexpectedExit` and nothing catches it. The type-check and lint tasks
  instead use `warn=True` and `raise Exit(..., code=1)`, for example
  `tasks/types/frontend.py:9-13`.
- Paths: `FRONTEND = CLI_DIR / "visualiser/frontend"` and
  `FRONTEND_BUILD_STAMP = FRONTEND / "dist" / ".build-complete"`
  (`tasks/shared/paths.py:25-26`). No `FRONTEND_DIST` constant exists, and
  `FRONTEND / "dist"` is spelled out inline at `tasks/build.py:293` and
  `tasks/shared/build_measurement/locations.py:22`.
- `stamped_build` (`tasks/shared/build_stamp.py:7-19`) runs these steps
  in order:
  1. `started = time.time()`
  2. `stamp.unlink(missing_ok=True)`
  3. `build()`
  4. `stamp.parent.mkdir(parents=True, exist_ok=True)`
  5. `stamp.touch()`
  6. `os.utime(stamp, (started, started))`

  It takes one path. Requirement 5 needs the stamp written into the
  staged output, with the live stamp left alone until the exchange. That
  means either passing it the staged stamp path, in which case it no
  longer unlinks the live stamp, or giving it a publish step that runs
  after the stamp is written.
- The documented contract, `tasks/README.md:174-203` ("Task freshness"),
  says "Both markers are removed before their producer runs and written
  only once it succeeds". PP-1011 makes that sentence false for
  `build:frontend`, so the README needs rewording.
- mise wiring (`mise.toml:212-225`):
  - `depends = ["deps:install:node"]`.
  - `sources` are `src/**/*`, `public/**/*`, `index.html`,
    `vite.config.ts`, `tsconfig*.json`, `package.json` and
    `package-lock.json`, all under the frontend directory.
  - `outputs = ["cli/visualiser/frontend/dist/.build-complete"]`.
  - A sibling swap directory matches none of the `sources` globs.

### `build:frontend:stub`

- Task: `tasks/build.py:284-299`. It returns early if `dist/index.html` is
  a non-empty file. Otherwise it runs `index.parent.mkdir(parents=True,
  exist_ok=True)` and then
  `atomic_write_text(index, "<!-- accelerator lint stub — not a real build -->\n")`.
- `atomic_write_text` (`tasks/shared/files.py:4-11`) writes `index.html.tmp`
  by path, then calls `tmp.replace(path)`. On any `BaseException` it
  unlinks the tmp file.
- mise: `mise.toml:715-718`, with `wait_for = ["build:frontend"]` and no
  sources, outputs or depends, so it runs every time.
- **No unit test covers `frontend_stub`.** It appears only in a
  build-measurement golden file
  (`tests/unit/tasks/fixtures/build-measurement/warm-no-op-tasks.golden.json:541`).
  The stub criteria under Requirement 5 need new tests.
- **The interleaving left open.** This needs no `dist/index.html`, which
  happens on a fresh clone, after a cold measurement or after a manual
  delete:
  1. The stub sees `index.html` absent.
  2. `build:frontend` creates `dist/` and exchanges.
  3. The stub's `write_text("dist/index.html.tmp")` lands in the new
     output.
  4. `replace` overwrites the real `index.html`.

  `.build-complete` is fresh, so later runs skip `build:frontend`. A
  local `mise run build:server:release` would then embed the placeholder.
  If the exchange instead falls between the write and the replace, the
  replace fails with `ENOENT` and the stub task fails.

  In practice the window is narrow, because the stub has no dependencies
  and starts at the beginning of a run, while the exchange comes after
  `npm ci`, `tsc -b` and Vite. It can still be reached by a second
  `mise run`, or by a stub that the job limit queues late. The CI release
  jobs call `build.frontend` directly without the stub
  (`tasks/release.py:194-195,229-230`), so they are safe.

  Possible remedies:
  - The stub opens `dist/` once and writes and links through that
    directory handle (`dir_fd`). A write that loses the race then lands
    in the swapped-out tree.
  - It publishes with a no-replace link (`os.link`, which fails
    `EEXIST`) instead of `replace`. That would need care to keep the
    zero-byte self-heal.

### `wait_for` and the dependants

- `wait_for` is pinned by `tests/unit/tasks/test_mise.py:424-432`, which
  is parametrised over `build:frontend:stub` and `types:frontend:check`.
  The test message reads "a stub can replace the real index.html and stay
  fresh". That is the PP-959 sticky race in the finding above. Helpers:
  `_task_depends` at `test_mise.py:119-120` and the loader
  `tests/support/mise.py`.
- Tasks that depend on the stub: `test:integration:pup` (`mise.toml:495`),
  `test:integration:tracker-contract` (`:503`), `lint:server:check`
  (`:722`), `lint:server:fix` (`:727`), `lint:cli:check` (`:736`),
  `lint:cli:fix` (`:741`) and `pup:check` (`:794`).
  `tests/unit/tasks/test_frontend_dist.py:34-53,106-121` pins these.
  Its `_NEEDS_DIST_STUB` list leaves out
  `test:integration:tracker-contract`.
- Tasks that depend directly on `build:frontend`:
  `build:server:release` (`:237`), `build:server:cross-compile` (`:242`),
  `test:unit:visualiser` (`:291`), `test:e2e:visualiser` (`:573`),
  `test:e2e:visualiser:docker` (`:581`),
  `test:e2e:visualiser:docker:update` (`:589`) and `default` (`:869`).
- `types:frontend:check` (`mise.toml:837-841`) keeps its `wait_for`.
  `tsc -b` writes only build-info files, because every tsconfig sets
  `noEmit`. Those files are `node_modules/.tmp/tsconfig.{app,node}.tsbuildinfo`
  and `tsconfig.e2e.tsbuildinfo`.

### Vite and redirecting the output

- `package.json:11` is `"build": "tsc -b && vite build"`. Arguments after
  `npm run build --` are appended to the end, so they reach `vite build`
  only. The repo already uses this form, for example
  `tasks/test/filters.py:139-140` and `tasks/notices.py:255`.
- `vite.config.ts` has no `build` key, so `outDir`, `base` and
  `emptyOutDir` keep their defaults. When `outDir` is inside the Vite root
  (the frontend directory), Vite empties it by default. A swap directory
  under `cli/visualiser/frontend/` would therefore be emptied by Vite
  too. Requirement 7 still has the task delete it explicitly first.
- There is a precedent for building elsewhere:
  `tests/unit/frontend/test_frontend_licenses.py:72-83` runs
  `vite build --outDir <tmp> --emptyOutDir` with `cwd=FRONTEND`.
- Reading `outDir` from an environment variable would mean editing
  `vite.config.ts`, which is itself a `build:frontend` source. The CLI
  flag needs no config change.

### Readers of `dist/`

All readers resolve `dist/` by path. None holds a directory handle.

- **The `build.rs` assert** (`cli/visualiser/server/build.rs:11-22`) runs
  when `CARGO_FEATURE_EMBED_DIST` is set. It is a plain
  `CARGO_MANIFEST_DIR/../frontend/dist/index.html` `.exists()`, so the
  stub's placeholder satisfies it. `embed-dist` is a default feature
  (`cli/visualiser/server/Cargo.toml:13-16`) and is also on under
  `--all-features`.
- **The release-only watch** (`cli/visualiser/server/build/frontend_dist.rs:26-49`).
  Only the `release` profile emits
  `cargo:rerun-if-changed=../frontend/dist`, the directory, which Cargo
  walks recursively by mtime. Debug builds never watch it.
  `tests/frontend_dist_watch.rs:10` pins the string.
- **rust-embed** (`cli/visualiser/server/src/assets.rs:83-87`,
  `#[folder = "../frontend/dist"] #[exclude = ".build-complete"]`, with
  rust-embed 8.12 and the `compression` and `include-exclude` features):
  - In every profile, `rust-embed-impl` `embedded()` (`lib.rs:20-47`)
    calls `rust_embed_utils::get_files`. That function runs
    `walkdir::WalkDir` over the folder path and canonicalises each entry
    by path. Errors are dropped by `filter_map(Result::ok)` and
    `canonicalize(...).ok()?`.
  - For each file it then calls `embed_file`, which reads the file to
    hash it with `.expect("File should be readable")` (`lib.rs:321`).
  - In release, `include_flate::flate!` then reads each file again by
    relative path (`lib.rs:346`).
  - Debug builds compile the generated code out but still run the walk
    and the reads. So a debug clippy or pup compile of the visualiser
    crate reads all of `dist/`, and so does rust-analyzer.
  - Consequences for the exchange:
    - A compile whose walk spans an exchange can lose old-tree names
      silently. It can also panic if a file vanishes between canonicalise
      and read. That window is microseconds per file, where today the gap
      lasts most of the Vite build.
    - For a release embed spanning an exchange, old and new files can
      mix. Every read follows the path `dist/`, so the Technical Notes
      line "a reader already walking the old tree keeps walking it under
      its new name" does not hold for rust-embed.
    - The mtime-based `rerun-if-changed` may not catch the mix later.
      Vite wrote the new files before the exchange, and the exchange
      keeps their times.
    - All this affects out-of-run release builds only, because in-run
      release builds depend on `build:frontend`.
- **The debug runtime** (`dynamic()`, `rust-embed-impl lib.rs:198-245`)
  canonicalises the folder at compile time and resolves each request by
  path. A same-named directory exchange stays transparent. A symlink
  swap would break it, which is a further reason against the symlink
  option.
- **The dev-frontend runtime** (`assets.rs:11-47`): `ServeDir` serves a
  `PathBuf` baked in at compile time and resolves each request. The
  Playwright e2e tests (`playwright.config.ts:38-49`,
  `e2e/start-server.mjs`) reach `dist/` only through this server.
- **The Docker visual-regression lane** (`tasks/test/e2e.py:68-189`):
  `dist/` is built on the host, and the container bind-mounts the
  frontend directory but never builds or reads `dist/`. So the
  "Docker Desktop bind mount" exclusion in Assumptions does not touch any
  repo flow.
- **The Vitest reader** (`src/api/boot-theme.html.test.ts:6,22`) reads
  `dist/index.html` by path and skips the suite when it is absent.
- **rust-analyzer**: the repo has no rust-analyzer or editor config, so it
  builds with the default features (`embed-dist`) in debug and runs the
  assert and the rust-embed walk.

### `measure:build` cold state

- The deletion lives in `COLD_DELETIONS`
  (`tasks/shared/build_measurement/locations.py:19-23`), not in
  `tasks/measure.py`. `workspace.py:67-75,123-144` moves each path into
  `cold-trash-<n>/`, skips missing ones, and puts them back if
  interrupted.
- Tests that must change with it:
  - `tests/unit/tasks/shared/build_measurement/test_cache_states.py:8-35`
    pins the tuple exactly.
  - `tests/unit/tasks/test_measure.py:3931-3939` requires the
    `cache_state` help text at `tasks/measure.py:3730-3736` to name every
    deletion.
  - `test_workspace.py:175-186` covers cold deletion.
- `tasks/README.md:723-728` repeats the list.

### Ignore rules and walkers

- `cli/visualiser/frontend/.gitignore:1` has `dist/`, which is unanchored
  and so matches any directory named `dist`. The root `.gitignore:25`
  `/dist/` is anchored to the root. jj snapshots any file that is not
  ignored.
- `cli/visualiser/frontend/biome.jsonc:12-22` has `!**/dist` in
  `files.includes`, with `vcs.useIgnoreFile: true`. It is JSONC with
  comments, and no Python test parses it yet.
- `tasks/shared/sources.py:62-68` defines
  `_BUILD_OUTPUT = ("dist", ".venv", "node_modules", "playwright-report", "coverage")`.
  It prunes directories by exact name at any depth in `walk_files`,
  because nested `.gitignore`s are not read (`:14-18`). It is tested at
  `tests/unit/tasks/shared/test_sources.py:50`.
- Ignore tests use `pathspec.GitIgnoreSpec`, not `git check-ignore`,
  because `git ls-files` sees nothing in a jj workspace
  (`tests/unit/tasks/test_frontend_dist.py:15-17,65-74`). The criterion
  for Requirement 10 names `git check-ignore`, which breaks this
  convention.
- Naming options:
  - **A sibling** (`dist.swap/`, `.dist-swap/`): add it to all four
    rules, plus `FILES_THE_BUILD_WRITES` in
    `tests/unit/tasks/test_task_freshness.py:76-81`.
  - **A nested `dist`** (for example `.swap/dist/`): already matched by
    `.gitignore`, `biome.jsonc` and `_BUILD_OUTPUT`. Only the cold
    deletion and the README need changing, and the parent stays an empty,
    harmless directory. It is still on the same filesystem, so the
    exchange works, but it is not literally "beside `dist/`" as
    Requirement 1 words it.

### Test patterns available

- **Unit tests of the task**:
  - `tests/unit/tasks/test_build.py:29-33,87-124` uses
    `MagicMock(spec=Context)` with a `ctx.run.side_effect` to stand in
    for the build step.
  - It patches `tb.FRONTEND_BUILD_STAMP`, and could also patch
    `tb.FRONTEND`.
  - A fake build that writes hashed assets into the swap directory fits
    as the `side_effect`.
- **Real-mise freshness**: `tests/integration/tasks/test_mise_freshness.py`
  builds a throwaway mise project that runs `stamped_build` through a
  `sys.executable` script, with `require("mise")`.
  - `test_a_failed_build_reruns_though_an_earlier_one_left_a_stamp`
    (`:122-127`) is a `--force` failure with no source change.
  - It tests `stamped_build` in isolation, so it holds while
    `stamped_build` keeps unlinking its argument.
  - `build:frontend` itself would now skip after such a run, which is
    correct, because the live `dist/` is still a whole build of the
    current sources. The README should say so.
- **Killing with SIGKILL**: the `Child` handshake-and-kill fixture in
  `tests/unit/tasks/shared/shared_fixtures/test_runs.py:42-94,378-384`.
- **Reader threads**: `_wait_until` and the watcher thread in
  `tests/unit/tasks/shared/build_measurement/test_build_runner.py:29-33,199-222`,
  and the barrier in `tests/unit/tasks/shared/test_locking.py:87-116`.
- **Fault injection**:
  - The preferred style is a seam parameter: `_failing_with(errno)`
    injected as `link=` in `test_runs.py:133-137,305-317`.
  - The wrap-and-call-through style also exists:
    `os.getpgid` in `tests/unit/tasks/shared/test_processes.py:392-403`
    and `Path.rename` in
    `tests/unit/tasks/shared/build_measurement/test_workspace.py:66-76`.
  - Either fits "wrap the exchange, still calling through" and the
    `mkdir`-raises-`EEXIST` criteria.
- **Platform code**: there is no `sys.platform` in `tasks/`. The existing
  idiom is `platform.system()` (`tasks/shared/targets.py:38`,
  `tasks/shared/build_measurement/host.py:121-125`).
- **Atomic renames**: `tasks/shared/locking.py:97-110` stages a directory
  and renames it into place. Plain `rename(2)` replaces only an *empty*
  target, which is why an exchange is needed here. ADR-0061's tree
  generations (`cli/launcher/src/launch/outbound/resolve/tree/resolver.rs:363-377,489-505`)
  avoid replacing directories altogether, using fresh directories and a
  pointer file. No `RENAME_EXCHANGE` or `renamex_np` precedent exists in
  the repo.

### CI

- `.github/workflows/main.yml`:
  - `test-unit` (`:20-67`) and `test-integration` (`:69-129`) both run on
    the `ubuntu-latest` and `macos-latest` matrix.
  - `test-e2e` uses `ubuntu-24.04` and `macos-latest` (`:139`).
  - `test-visual-regression` runs on `ubuntu-latest` and builds on the
    host.
  - The stub-gated check jobs (`check-visualiser-server`, `check-cli`,
    `check-architecture`) run on `ubuntu-latest`.
  - `prerelease` and `release` run on `macos-latest` and call
    `build.frontend` directly through invoke.
- So the exchange criteria can live in either `test:unit:tasks` or
  `test:integration:tasks` and still run on both legs with no CI change.

## Code References

- `tasks/build.py:275-281` - `frontend` task wrapping `npm run build` in `stamped_build`
- `tasks/build.py:284-299` - `frontend_stub`, zero-byte self-heal and placeholder text
- `tasks/shared/build_stamp.py:7-19` - `stamped_build` (single stamp path: unlink, build, touch, backdate)
- `tasks/shared/files.py:4-11` - `atomic_write_text` (path-based tmp + replace)
- `tasks/shared/paths.py:25-26` - `FRONTEND`, `FRONTEND_BUILD_STAMP`
- `mise.toml:212-225` - `build:frontend` sources/outputs
- `mise.toml:715-718` - `build:frontend:stub` `wait_for`
- `mise.toml:837-841` - `types:frontend:check` `wait_for`
- `tests/unit/tasks/test_mise.py:424-432` - pins both `wait_for`s
- `tests/unit/tasks/test_frontend_dist.py:34-121` - stub/real-build dependants, gitignore check
- `tests/unit/tasks/test_task_freshness.py:76-110` - `FILES_THE_BUILD_WRITES`, outputs pin
- `tests/unit/tasks/test_build.py:87-124` - `TestFrontendBuild`
- `tests/integration/tasks/test_mise_freshness.py:1-135` - real-mise freshness over `stamped_build`
- `tasks/shared/build_measurement/locations.py:19-23` - `COLD_DELETIONS`
- `tasks/measure.py:3730-3736` - `cache_state` help text naming deletions
- `tasks/shared/sources.py:62-68` - `_BUILD_OUTPUT` exact-name prune
- `cli/visualiser/frontend/.gitignore:1`, `cli/visualiser/frontend/biome.jsonc:12-22` - `dist` ignores
- `cli/visualiser/frontend/package.json:11` - `tsc -b && vite build`
- `cli/visualiser/server/build.rs:11-27` - `embed-dist` assert
- `cli/visualiser/server/build/frontend_dist.rs:16,26-49` - release-only `rerun-if-changed`
- `cli/visualiser/server/src/assets.rs:9,69-87,232-248` - rust-embed folder/exclude, shipped-frontend tests
- `tasks/release.py:194-195,229-230` - release jobs call `build.frontend` directly
- `tasks/test/e2e.py:68-189` - Docker lane: host build, frontend bind mount
- `tasks/README.md:174-203,723-728,1149-1163` - task freshness, cold state, System prerequisites

## Architecture Insights

- The freshness design rests on a single marker written last and dated
  to the start. The exchange fits it well: written into the staged
  output, the stamp arrives atomically with the tree, and `rename` keeps
  mtimes. The one property that changes is "the marker is removed before
  the producer runs". It becomes "the live marker survives a failed run",
  which is sound only because the live tree is then still a whole
  earlier build.
- The atomicity guarantee covers single path lookups only. Any reader
  that combines several lookups by path can see both trees: rust-embed's
  walk, the stub's check-then-write, or a browser fetching `index.html`
  and then its assets. The work item's watcher criterion handles this
  for its own reader by opening `dist/` once. The real readers do not.
  The exchange still shrinks today's gap, which lasts most of the Vite
  build, to microsecond windows.
- The repo prefers injected OS seams to global monkeypatching
  (`FixtureRuns.open(link=...)`), and gates platforms on
  `platform.system()`. An exchange function chosen by platform and passed
  into the publishing step would match both.
- "System prerequisites" in `tasks/README.md:1149-1163` is a short prose
  section under "Conventions", currently on `bash`/`zsh` and the
  Playwright trees. `### File-descriptor limit on the cross-compiles`
  (`:1114-1130`) is the existing write-up of an OS-level constraint.

## Historical Context

- `meta/research/codebase/2026-10-28-full-build-duration-contention-and-slowness.md`
  (lines 392-399, 466) first identified the `emptyOutDir` race against
  the stub-gated `build.rs` assert. It gives no figure in seconds.
- `meta/plans/2026-11-30-PP-959-stop-rebuilding-unchanged-inputs.md`:
  - "Performance Considerations" (lines 1510-1527) is the source of the
    ~16 s figure: a `build:frontend` median of 16.47 s in the warm
    no-op record of 17 Nov.
  - It added the stub `wait_for` for two reasons: the sticky
    stub-over-real race, and repeat visualiser recompiles.
  - "What We're NOT Doing" hands the race with the test lanes' assert to
    PP-1011.
  - The plan chose Vite's manifest as the output. The shipped
    `.build-complete` stamp came in the PR #277 review response
    (`meta/prs/277-description.md`).
- `meta/reviews/plans/2026-11-30-PP-959-stop-rebuilding-unchanged-inputs-review-1.md`
  (lines 131-165, 582-591) raised the race and the stickiness, and
  suggested the tmp-project mise test.
- `meta/reviews/work/PP-1011-stop-the-frontend-build-racing-the-dist-assert-review-1.md`:
  six passes, with a final verdict of "ready for planning".
  - Settled: fail loudly, always exchange, one fixed swap directory, the
    stamp written into the staged output, and the inode and wrapped-call
    proofs.
  - Still open: the wall-clock saving rests on an unmeasured
    critical-path assumption, and the edits after pass 6 were not
    re-reviewed.
- `meta/decisions/ADR-0061-signed-content-addressed-tree-generations.md`
  notes that "A directory has no atomic replace". It sidesteps
  replacement with generation directories and a pointer file. That is a
  contrasting precedent, not a reusable one.

## Related Research

- `meta/research/codebase/2026-10-28-full-build-duration-contention-and-slowness.md`
- `meta/research/codebase/2026-11-30-PP-959-stop-rebuilding-unchanged-inputs.md`
- `meta/research/codebase/2026-12-06-PP-958-cut-rust-compile-cost.md`
- `meta/research/codebase/2026-10-30-PP-960-build-performance-measurement-harness.md`

## Open Questions

1. **The swap directory's name.** A sibling such as `dist.swap/` needs
   four ignore or deletion additions. A nested name such as `.swap/dist/`
   is already ignored by the three exact-name rules, but departs from
   "beside `dist/`" in Requirement 1. Which does the plan adopt?
2. **The stub's check-then-write race** after an exchange in which no
   `dist/index.html` existed before. Should the stub write through a
   handle on `dist/`, or link without replacing? Should a criterion for
   this interleaving be added, which Requirement 5's "keeps what it
   writes and when" may need loosening to allow?
3. **The Requirement 4 criterion's Given** needs a change under `src/`,
   as Requirement 9's has, or its expectation that the next run "runs the
   build step" cannot hold under mise's rules.
4. **Lane placement.** Criteria that call `mise run` (the skip and run
   checks) belong with `test_mise_freshness.py` in
   `test:integration:tasks`, unless `test:unit:tasks` is to start
   requiring mise.
5. **The ignore check for Requirement 10** uses `git check-ignore`, which
   cuts against the repo's pathspec convention, because `git ls-files` is
   blind in jj workspaces. Is pathspec over `.gitignore`, plus a JSONC
   read of `biome.jsonc`, acceptable instead?
6. **Context and Technical Notes on readers.** "While it compiles only
   the assert touches `dist/`" understates rust-embed, which walks and
   reads `dist/` in debug builds too. The rationale for Requirement 7
   does not hold for path-based readers such as rust-embed. Should the
   work item be corrected, and does any criterion depend on either claim?
7. **README rewording.** "Both markers are removed before their producer
   runs" (`tasks/README.md:184-189`) and the description of
   `test_mise_freshness.py` (`:198-203`) need rewording for a live stamp
   that survives a failed run.
