---
type: "plan"
id: "2026-12-14-PP-1011-let-compiles-run-alongside-the-frontend-build"
title: "Let compiles run alongside the frontend build Implementation Plan"
date: "2026-12-14T16:18:23+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:PP-1011"
parent: "work-item:PP-1011"
derived_from: ["codebase-research:2026-12-14-PP-1011-let-compiles-run-alongside-the-frontend-build"]
tags: ["build-system", "frontend", "reliability"]
revision: "240149f5da5a72fded3eaa0d4c6851ec5477aaa9"
repository: "accelerator"
last_updated: "2026-12-14T16:18:23+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Let compiles run alongside the frontend build Implementation Plan

## Overview

`build:frontend` has Vite write into `cli/visualiser/frontend/dist.swap/`
and then swaps that directory with `dist/` in one atomic exchange
(`renameat2(RENAME_EXCHANGE)` on Linux, `renamex_np(RENAME_SWAP)` on macOS,
through `ctypes`). `dist/index.html` therefore never goes missing. A
`flock`-based lock, held shared by every stub-gated task and exclusively by
`build:frontend` only around the exchange, stops an exchange from landing
while a stub-gated compile's `rust-embed` derive is reading `dist/`. With
both in place, `build:frontend:stub` drops its `wait_for` on
`build:frontend`, and the stub-gated compiles no longer sit idle behind the
Vite build.

In this plan, `dist/` and `dist.swap/` are relative to
`cli/visualiser/frontend/`. Every other path is relative to the repository
root.

## Current State Analysis

- `build.frontend` (`tasks/build.py:275-281`) runs
  `npm --prefix FRONTEND run build` inside
  `stamped_build(FRONTEND_BUILD_STAMP, …)`. `stamped_build`
  (`tasks/shared/build_stamp.py:7-19`) unlinks the stamp, builds, then
  writes the stamp dated to the start.
- Vite's default `emptyOutDir` empties `dist/` when a build starts, so
  `dist/index.html` is absent for most of the build: the gap.
- `build.frontend_stub` (`tasks/build.py:284-299`) writes a placeholder
  `dist/index.html` by path through `atomic_write_text`
  (`tasks/shared/files.py:4-11`) when none exists, or when it is zero
  bytes. No unit test covers it.
- `build:frontend:stub` has `wait_for = ["build:frontend"]`
  (`mise.toml:715-718`), pinned by
  `tests/unit/tasks/test_mise.py:424-432` along with
  `types:frontend:check`'s own `wait_for`.
- The seven stub-gated tasks (`lint:server:check`/`fix`,
  `lint:cli:check`/`fix`, `pup:check`, `test:integration:pup`,
  `test:integration:tracker-contract`) compile the visualiser crate with
  `embed-dist`. Its `rust-embed` derive walks `dist/` and reads every file
  by path at compile time in every profile (`rust-embed-impl` 8.12
  `embedded()` → `get_files` → `embed_file(...).expect("File should be
  readable")`). A file that vanishes between the walk and the read panics
  the compile.
- `tasks/shared/locking.py` offers only a non-blocking exclusive `flock`
  (`workspace_lock`, `try_exclusive_flock`) with a `mkdir` fallback.
  There is no blocking or shared lock yet.
- `dist` is excluded by exact name in four places:
  `cli/visualiser/frontend/.gitignore`, `cli/visualiser/frontend/biome.jsonc`,
  `_BUILD_OUTPUT` (`tasks/shared/sources.py:62-68`) and `COLD_DELETIONS`
  (`tasks/shared/build_measurement/locations.py:19-23`).
- Nothing in `tasks/` uses `ctypes` yet. The repo picks the platform with
  `platform.system()` (`tasks/shared/targets.py:38`).

## Desired End State

- Every `build:frontend` run deletes `dist.swap/` and builds into it,
  writing the new stamp there. Under the exclusive lock it then makes sure
  `dist/` exists and exchanges the two. Afterwards `dist/` holds exactly
  that run's output and `dist.swap/` holds whatever `dist/` held before.
- A failed exchange fails the task. An unsupported exchange says
  `atomic directory exchange is unsupported`. The task removes the staged
  output, removes a `dist/` it created if that `dist/` is still empty, and
  leaves any other `dist/` intact, stamp included.
- The stub checks and writes through one handle on `dist/`.
- Every stub-gated task holds the shared lock for as long as its command
  runs.
- `build:frontend:stub` has no `wait_for`. `types:frontend:check` keeps
  its own.
- `tasks/README.md` documents the exchange and `flock` prerequisites, the
  changed freshness contract and the cold deletion of `dist.swap/`.
- `mise run` exits 0. The hand checks are recorded under the work item's
  Verification Results.

### Key Discoveries:

- `npm run build -- --outDir <path>` reaches `vite build` only, because
  `package.json:11` is `tsc -b && vite build`. Vite empties an `outDir`
  inside its root by default. `vite.config.ts` is a `build:frontend`
  source, so it must stay unedited.
- If `stamped_build` is given the staged stamp path, it works unchanged.
  `tests/integration/tasks/test_mise_freshness.py` then needs no change.
- Python's `os.stat`, `os.open` and `os.replace` accept `dir_fd` /
  `src_dir_fd` / `dst_dir_fd` on macOS and Linux, which is all the stub
  needs to work through one handle.
- `flock` locks are released when the holding descriptor closes, so a
  killed task leaves no stale lock. Python opens descriptors
  non-inheritable, so a `cargo` child never holds the lock itself.
- `.accelerator/tmp/` carries a tracked ignore-everything `.gitignore`.
  `tasks/dev.py:35-37` already keeps its lock there.
- Seams are injected parameters (`FixtureRuns.open(link=…)`), not
  monkeypatching. Child processes for SIGKILL tests follow `Child` in
  `tests/unit/tasks/shared/shared_fixtures/test_runs.py:42-94`.

## What We're NOT Doing

- No change to the Rust crate, `build.rs`, `rust-embed` or
  `vite.config.ts`.
- No lock for readers outside `tasks/`: direct `cargo`, rust-analyzer,
  or the dev-frontend server and its browser. The work item's
  Assumptions accept these.
- No fallback where the exchange is unsupported. The task fails loudly.
- No writer-preferring lock. A waiting exchange gets no priority over
  new readers.
- No change to `stamped_build`, `test_mise_freshness.py`'s existing
  tests, `types:frontend:check`'s `wait_for`, or the tasks that depend
  on `build:frontend` directly.
- No real-Vite automated lane. The watcher and the concurrency checks
  are done by hand, once per platform.

## Implementation Approach

The domain is small: a **frontend dist** (the live `dist/`, its
`dist.swap/` sibling and its lock) that can be **published** from a
**build step**, given a placeholder by the **stub**, and **compiled
against**. A new module, `tasks/shared/frontend_dist.py`, models it as a
`FrontendDist` value with one instance, `FRONTEND_DIST`. The OS
primitive, an atomic **directory exchange**, lives in its own module.
Each phase is test-first, and each leaves `main` working with today's
ordering. The `wait_for` drop that actually lets compiles overlap the
build comes last, once everything it relies on has landed.

Phases:

1. Atomic directory exchange primitive.
2. Swap directory housekeeping (name, ignores, walkers, cold state).
3. The stub writes through one handle on `dist/`.
4. Stub-gated tasks hold the frontend dist lock shared.
5. `build:frontend` publishes through the exchange under the exclusive
   lock.
6. Let stub-gated compiles run alongside: drop the `wait_for`, then
   verify by hand.

---

## Phase 1: Atomic directory exchange primitive

### Overview

A tested `DirectoryExchange` that swaps two directories atomically and
reports failure in the terms Requirement 4 sets. Nothing uses it yet.

### Changes Required:

#### 1. Tests first

**File**: `tests/unit/tasks/shared/test_directory_exchange.py` (new)
**Changes**: Real-exchange tests run on both CI legs with no skip
condition:

- After exchanging two directories under `tmp_path`, each path holds the
  other's contents and each inode now sits under the other name.
- Exchanging into a missing target raises an error carrying `ENOENT`,
  without the unsupported phrase.
- A `DirectoryExchange` whose call sets errno to `EINVAL`, `ENOTSUP` or
  `ENOSYS` (through `ctypes.set_errno`) and returns -1 raises an error
  containing `atomic directory exchange is unsupported` and the errno
  name.
- One whose call is missing (`call=None`) raises the unsupported phrase
  naming the function.
- `EACCES` raises an error naming `EACCES`, without the phrase.
- `DirectoryExchange.of_this_platform()` names `renamex_np` on Darwin and
  `renameat2` on Linux.

#### 2. The primitive

**File**: `tasks/shared/directory_exchange.py` (new)

```python
import ctypes
import errno
import os
import platform
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

_UNSUPPORTED_ERRNOS = frozenset({errno.EINVAL, errno.ENOTSUP, errno.ENOSYS})
_AT_FDCWD = -100
_RENAME_EXCHANGE = 2
_RENAME_SWAP = 0x2

ExchangeCall = Callable[[bytes, bytes], int]


class DirectoryExchangeError(OSError):
    pass


class DirectoryExchangeUnsupported(DirectoryExchangeError):
    pass


@dataclass(frozen=True)
class DirectoryExchange:
    function_name: str
    call: ExchangeCall | None

    @classmethod
    def of_this_platform(cls) -> "DirectoryExchange":
        libc = ctypes.CDLL(None, use_errno=True)
        if platform.system() == "Darwin":
            return cls("renamex_np", _renamex_np(libc))
        return cls("renameat2", _renameat2(libc))

    def __call__(self, first: Path, second: Path) -> None:
        if self.call is None:
            raise DirectoryExchangeUnsupported(
                "atomic directory exchange is unsupported: the C library "
                f"lacks {self.function_name}"
            )
        if self.call(os.fsencode(first), os.fsencode(second)) == 0:
            return
        code = ctypes.get_errno()
        name = errno.errorcode.get(code, str(code))
        if code in _UNSUPPORTED_ERRNOS:
            raise DirectoryExchangeUnsupported(
                code,
                "atomic directory exchange is unsupported: "
                f"{self.function_name} failed with {name}",
            )
        raise DirectoryExchangeError(
            code,
            f"{self.function_name} could not exchange {first} and "
            f"{second}: {name} ({os.strerror(code)})",
        )
```

`_renamex_np(libc)` and `_renameat2(libc)` return `None` when
`getattr(libc, name)` raises `AttributeError`. Otherwise they set
`argtypes`/`restype` and return a closure that passes `_RENAME_SWAP`, or
`_AT_FDCWD … _RENAME_EXCHANGE`. Check the exact messages against the
tests, not the sketch.

### Success Criteria:

#### Automated Verification:

- [ ] New tests pass on this host: `mise run test:unit:tasks --filter directory_exchange`
- [ ] Build-system checks pass: `mise run build-system:check`

#### Manual Verification:

- [ ] CI's `test-unit` job passes on both `ubuntu-latest` and `macos-latest`

---

## Phase 2: Swap directory housekeeping

### Overview

Name the swap directory `dist.swap/` once, and make every exact-name rule
that covers `dist` cover it too (Requirements 8 and 10). Nothing writes
the directory yet.

### Changes Required:

#### 1. Tests first

- `tests/unit/tasks/test_frontend_dist.py`: extend
  `test_the_built_spa_is_gitignored` to match
  `dist.swap/index.html` and `dist.swap/assets/index-abc123.js` with
  `pathspec.GitIgnoreSpec`. Add a test that reads `biome.jsonc` as JSONC
  and asserts `files.includes` contains `"!**/dist.swap"`. The JSONC read
  removes `//` line comments that sit outside strings, then calls
  `json.loads`.
- `tests/unit/tasks/shared/test_sources.py`: a test that `walk_files`
  prunes `cli/visualiser/frontend/dist.swap/` at its real depth,
  mirroring `test_prunes_the_frontend_dist_bundle_at_its_real_depth`.
- `tests/unit/tasks/shared/build_measurement/test_cache_states.py`: the
  `COLD` row's deletions gain `Path("cli/visualiser/frontend/dist.swap")`.
- `tests/unit/tasks/test_measure.py:3931-3939` already requires the
  `cache_state` help text to name every deletion, so it fails until the
  help text changes.
- `tests/unit/tasks/test_task_freshness.py`: `FILES_THE_BUILD_WRITES`
  gains `dist.swap/index.html` and `dist.swap/.build-complete`.

#### 2. Implementation

- `tasks/shared/paths.py`: `FRONTEND_DIST = FRONTEND / "dist"` and
  `FRONTEND_DIST_SWAP = FRONTEND / "dist.swap"`. Express
  `FRONTEND_BUILD_STAMP` as `FRONTEND_DIST / ".build-complete"`.
- `cli/visualiser/frontend/.gitignore`: add `dist.swap/`.
- `cli/visualiser/frontend/biome.jsonc`: add `"!**/dist.swap"` next to
  `"!**/dist"`.
- `tasks/shared/sources.py`: add `"dist.swap"` to `_BUILD_OUTPUT`.
- `tasks/shared/build_measurement/locations.py`: `COLD_DELETIONS` uses
  `FRONTEND_DIST` and gains `FRONTEND_DIST_SWAP`, both relative to
  `REPO_ROOT`.
- `tasks/measure.py:3730-3736` and `tasks/README.md:723-728`: name
  `cli/visualiser/frontend/dist.swap` alongside `dist`.
- `tasks/build.py:293`: use `FRONTEND_DIST`.

### Success Criteria:

#### Automated Verification:

- [ ] Changed tests pass: `mise run test:unit:tasks`
- [ ] `mise run check` exits 0, so Biome accepts the edited `biome.jsonc`

#### Manual Verification:

- [ ] `jj st` shows nothing under `dist.swap/` after you create a file there by hand

---

## Phase 3: The stub writes through one handle on `dist/`

### Overview

`build:frontend:stub` keeps what it writes and when, but makes its check,
its temporary write and its replace through one directory handle on
`dist/` (Requirement 5). A stub that loses a race with an exchange then
writes into the swapped-out tree. Nothing can trigger that race yet, so
this phase is safe on its own.

### Changes Required:

#### 1. Tests first

**File**: `tests/unit/tasks/shared/test_frontend_dist.py` (new). It builds a
`FrontendDist` over `tmp_path`.

- Given no `dist/`, `ensure_placeholder()` leaves a non-empty
  `dist/index.html` holding the placeholder.
- Given a zero-byte `dist/index.html`, it is replaced with the
  placeholder.
- Given a non-empty `dist/index.html`, it is left byte for byte.
- The race: given no `dist/index.html`, call `ensure_placeholder(write=…)`
  with a `write` that first exchanges `dist/` with a directory holding a
  real output, using Phase 1's real `DirectoryExchange`, and then calls
  through to the real write. Afterwards `dist/index.html` is the real
  output's, byte for byte, and the placeholder is in the swapped-out
  directory.
- A failure during the write leaves no `index.html.tmp` behind.

#### 2. Implementation

**File**: `tasks/shared/frontend_dist.py` (new)

```python
PLACEHOLDER = "<!-- accelerator lint stub — not a real build -->\n"
_INDEX = "index.html"


@dataclass(frozen=True)
class FrontendDist:
    live: Path
    swap: Path
    lock: Path

    def ensure_placeholder(
        self, *, write: WriteAt = atomic_write_at
    ) -> None:
        self.live.mkdir(parents=True, exist_ok=True)
        live = os.open(self.live, os.O_RDONLY | os.O_DIRECTORY)
        try:
            if not _holds_non_empty_file(live, _INDEX):
                write(live, _INDEX, PLACEHOLDER)
        finally:
            os.close(live)


FRONTEND_DIST = FrontendDist(
    live=paths.FRONTEND_DIST,
    swap=paths.FRONTEND_DIST_SWAP,
    lock=paths.FRONTEND_DIST_LOCK,
)
```

`FRONTEND_DIST_LOCK = REPO_ROOT / ".accelerator/tmp/frontend-dist.lock"`
goes into `tasks/shared/paths.py` now, so the value is complete, but
nothing locks it until Phase 4. `atomic_write_at(directory, name, text)`
goes into `tasks/shared/files.py` next to `atomic_write_text`. It opens
`name + ".tmp"` with `dir_fd`, writes, then calls
`os.replace(tmp, name, src_dir_fd=directory, dst_dir_fd=directory)`, and
unlinks the temporary file through `dir_fd` on any `BaseException`.
`_holds_non_empty_file` uses `os.stat(name, dir_fd=…)` and treats
`FileNotFoundError` as absent.

**File**: `tasks/build.py`: `frontend_stub` calls
`FRONTEND_DIST.ensure_placeholder()`. Cut its docstring to the
placeholder's purpose and drop the restated self-heal detail.

### Success Criteria:

#### Automated Verification:

- [ ] Stub tests pass: `mise run test:unit:tasks --filter frontend_dist`
- [ ] `mise run build-system:check` exits 0

#### Manual Verification:

- [ ] On a checkout with `dist/` removed, `mise run lint:server:check` passes

---

## Phase 4: Stub-gated tasks hold the frontend dist lock shared

### Overview

Every stub-gated task holds a shared `flock` on `FRONTEND_DIST.lock` for
as long as its command runs (Requirement 11, reader side). Nothing takes
the lock exclusively yet, so this changes no timing.

### Changes Required:

#### 1. Tests first

- `tests/unit/tasks/shared/test_locking.py`: tests for the new
  `held_flock(path, exclusive=…)`. Two shared holders coexist. A shared
  holder refuses a non-blocking exclusive attempt. An exclusive holder
  refuses a non-blocking shared attempt. A blocked shared acquirer
  proceeds once the exclusive holder leaves (barrier pattern,
  `test_locking.py:87-116`). The lock is released when the body raises.
  The parent directory is created.
- `tests/unit/tasks/shared/test_frontend_dist.py`:
  `held_for_compiling()` holds the lock shared for its body and releases
  it afterwards. Where `flock` raises `OSError`, it runs the body
  unlocked. The lock file lies outside `live` and `swap`, and the
  `.accelerator/tmp/.gitignore` patterns, matched with
  `pathspec.GitIgnoreSpec`, ignore it.
- `tests/unit/tasks/test_stub_gated_tasks_hold_the_dist_lock.py` (new):
  a table maps each stub-gated mise task to its invoke callable, with
  `lint:server:check` → `tasks.lint.server.check`, `pup:check` →
  `tasks.pup.check`, `test:integration:tracker-contract` →
  `tasks.test.integration.tracker_contract`, and so on.
  - One test asserts the table's keys equal the set of `mise.toml` tasks
    whose `depends` name `build:frontend:stub`.
  - A parametrised test patches `FRONTEND_DIST` to a `tmp_path` instance
    and runs each callable over a `MagicMock(spec=Context)`. The mock's
    `run.side_effect` records whether a non-blocking exclusive `flock` on
    the lock is refused. The test asserts it was refused during the
    command and is granted afterwards. A second variant does the same
    with a command that fails, for example `exited=1`, or that raises
    `UnexpectedExit`.
- `tests/unit/tasks/test_frontend_dist.py`: add
  `test:integration:tracker-contract` to `_NEEDS_DIST_STUB`.

#### 2. Implementation

**File**: `tasks/shared/locking.py`

```python
@contextlib.contextmanager
def held_flock(path: Path, *, exclusive: bool) -> Iterator[None]:
    import fcntl

    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)
        yield
    finally:
        os.close(fd)
```

**File**: `tasks/shared/frontend_dist.py`: add `held_for_compiling()`.
It enters `held_flock(self.lock, exclusive=False)` through an
`ExitStack`. If entering raises `OSError` it runs the body unlocked: a
filesystem without `flock` cannot exchange either, so no exchange can
land there. The `OSError` is caught around the entry only, never around
the body.

**Files**: `tasks/lint/server.py` (`check`, `fix`), `tasks/lint/cli.py`
(`check`, `fix`), `tasks/pup.py` (`check`), and `tasks/test/integration.py`
(`pup`, `tracker_contract`). Wrap each `context.run`, or each
`run_pytest_lane`/`run_nextest_lane` call, in
`with FRONTEND_DIST.held_for_compiling():`. Leave the exit-code handling
outside the block, so findings are reported after the lock is released.

### Success Criteria:

#### Automated Verification:

- [ ] New tests pass: `mise run test:unit:tasks`
- [ ] `mise run check` exits 0
- [ ] `mise run lint:server:check pup:check` exits 0

#### Manual Verification:

- [ ] While `mise run lint:cli:check` runs, `lsof` (macOS) or
      `/proc/locks` (Linux) shows a shared lock on
      `.accelerator/tmp/frontend-dist.lock`

---

## Phase 5: `build:frontend` publishes through the exchange

### Overview

`build:frontend` builds into `dist.swap/` and, under the exclusive lock,
exchanges it with `dist/` (Requirements 1, 2, 4, 5, 6, 7, 9 and 11, writer
side). The stub's `wait_for` stays, so inside one run nothing overlaps
yet. Across concurrent `mise run`s, the exchange now waits for
stub-gated tasks.

### Changes Required:

#### 1. A fake build step shared by the tests

**File**: `tests/support/fake_frontend_build.py` (new). A `FakeViteBuild`
over a sources directory. Its `__call__(out)` empties and writes `out`,
like Vite's `emptyOutDir`:

- `index.html` naming `assets/index-<hash>.js` and
  `assets/index-<hash>.css`, where the hash is a SHA-256 prefix over the
  sources' names and contents;
- those two assets;
- a fixed `fonts/a.woff2`.

Its optional hooks:

- a `paused_mid_build` event pair (reached, resume);
- a `fail_after_partial_write` switch that raises `UnexpectedExit`-like
  `RuntimeError`;
- `expected_output(sources)`, which builds into an empty temporary
  directory and returns the tree.

#### 2. Unit tests first

**File**: `tests/unit/tasks/shared/test_frontend_dist.py`. A fixture lays
out a fake frontend under `tmp_path / "frontend"` with `src/`. It puts the
lock under `tmp_path / "locks"` so the frontend directory's entries stay
clean, and creates a `FrontendDist`. Each test below cites the
Requirement whose criterion it meets.

- **Exchange called once (R1)**: wrap
  `DirectoryExchange.of_this_platform().call`, still calling through, and
  record each call. Across a first run and a second after a `src/`
  change, each run calls it exactly once with
  `(fsencode(swap), fsencode(live))`.
- **Inode (R1)**: record `dist/`'s inode after a completed run, change
  `src/`, run again. `dist.swap/` now has that inode and the previous
  output.
- **Reader thread (R1)**: a thread samples until after the run. On each
  sample it opens `dist/` afresh with `O_DIRECTORY`, reads `index.html`
  through `dir_fd`, matches it byte for byte to the previous or the new
  output, and `os.stat`s each referenced asset through `dir_fd`. The fake
  build pauses mid-build until the reader has recorded a sample of the
  previous output. Assert both outputs were seen.
- **No leftovers (R2)**: after two runs with a change between them, a
  recursive listing of `dist/` has none of the first run's asset names
  and, apart from `.build-complete`, equals `expected_output`.
- **First run (R1, R6)**: with no `dist/` and no `dist.swap/`, `dist/`
  holds the output and `dist.swap/` is an empty directory.
- **Placeholder swapped out (R6)**: with only the stub's placeholder in
  `dist/`, `dist.swap/` holds the placeholder afterwards.
- **Stub alongside (R6)**: a `make_live` seam calls `os.mkdir` and then
  `ensure_placeholder()`. `dist/` holds the output and `dist.swap/` the
  placeholder.
- **`EEXIST` from a winning creator (R6)**: a `make_live` that creates
  `dist/` with a marker and then raises `FileExistsError`. `dist.swap/`
  holds the marker.
- **Swap directory lifetime (R7)**: after a completed run and two further
  runs, each after a distinct change, the frontend directory's entries
  differ from the original only by `dist/` and `dist.swap/`.
  `dist.swap/` holds exactly the first further run's assets.
- **Stamp (R5)**: after a run, `dist/.build-complete`'s mtime is no later
  than any other file's in `dist/`. During a run, the live stamp is
  untouched until the exchange: the fake build asserts the live stamp's
  mtime unchanged while it runs.
- **Failed exchange (R4)**: after a completed run and a `src/` change,
  substitute `DirectoryExchange` calls that set errno to `EINVAL`,
  `ENOTSUP`, `ENOSYS` or `EACCES` and return -1, then `call=None`. Each
  fails with the matching message (phrase present except for `EACCES`).
  `dist.swap/` is gone, and `dist/` keeps the same files, contents and
  `.build-complete` mtime.
- **Failed exchange with no `dist/` (R4)**: `dist/` is absent
  afterwards. With a `make_live` that also writes the placeholder,
  `dist/` and the placeholder remain. With a `make_live` that writes a
  marker and raises `FileExistsError`, `dist/` and its marker remain and
  `dist.swap/` is gone.
- **Failed build step (R9)**: the fake build writes part of an output
  and fails. The exchange is never called, `dist.swap/` is gone, `dist/`
  is unchanged with the same stamp mtime, and no `dist/` was created
  when none existed.
- **SIGKILL (R9)**: a `Child`-style subprocess runs `publish` over a fake
  build that writes part of an output, prints a ready line and blocks.
  The test sends `SIGKILL`. The partial output is in `dist.swap/` and
  `dist/` is unchanged. A following in-process run succeeds and `dist/`
  equals `expected_output` apart from `.build-complete`.
- **Lock, the exchange waits (R11)**: the test holds `held_flock(lock,
  exclusive=False)` and runs `publish` in a thread. The fake build sets
  a `built` event. After `built`, plus a bounded 200 ms wait, the spy
  exchange has not been called and `dist/` is unchanged. Release, join,
  and the exchange has been called once.
- **Lock, compiles never wait for the build (R11)**: with the fake build
  paused mid-build, a non-blocking shared `flock` is granted.
- **Lock, held during the exchange (R11)**: a spy exchange that still
  calls through tries a non-blocking shared `flock` inside the call, and
  it is refused. After the run, it is granted.

**File**: `tests/unit/tasks/test_build.py`, `TestFrontendBuild`:

- patch `tb.FRONTEND_DIST` with a `tmp_path` instance;
- assert `frontend` runs
  `npm --prefix <FRONTEND> run build -- --outDir <swap>`;
- replace `test_a_failed_build_leaves_no_stamp_even_from_an_earlier_build`
  with `test_a_failed_build_keeps_the_live_stamp_of_the_earlier_build`.

#### 3. Real-mise tests first

**File**: `tests/integration/tasks/test_frontend_dist_freshness.py` (new),
modelled on `test_mise_freshness.py`. A throwaway mise project has
`src/`, `sources = ["src/**/*"]` and `outputs = ["dist/.build-complete"]`.
Its task runs a script that publishes a `FrontendDist(live=dist,
swap=dist.swap, lock=.lock)` over `FakeViteBuild`. Environment switches
make the exchange fail with `EACCES`, make the build step fail, or save a
source mid-build. Tests:

- after a run, an unchanged rerun skips (R5);
- a source saved mid-build reruns (R5);
- after a `src/` change and a failed exchange, an unswitched rerun with
  no further change runs the build step (R4);
- after a `src/` change and a failed build step, a rerun runs it (R9).

#### 4. Implementation

**File**: `tasks/shared/frontend_dist.py`, adding:

```python
    def publish(
        self,
        build_into: Callable[[Path], object],
        *,
        exchange: Exchange | None = None,
        make_live: Callable[[Path], None] = os.mkdir,
    ) -> None:
        exchange = exchange or DirectoryExchange.of_this_platform()
        shutil.rmtree(self.swap, ignore_errors=True)
        try:
            stamped_build(self.swap / STAMP_NAME, lambda: build_into(self.swap))
        except BaseException:
            shutil.rmtree(self.swap, ignore_errors=True)
            raise
        with held_flock(self.lock, exclusive=True):
            created_live = self._make_live(make_live)
            try:
                exchange(self.swap, self.live)
            except BaseException:
                shutil.rmtree(self.swap, ignore_errors=True)
                if created_live:
                    _remove_if_empty(self.live)
                raise
```

- `STAMP_NAME = paths.FRONTEND_BUILD_STAMP.name`.
- `_make_live` returns `False` on `FileExistsError`, `True` otherwise.
- `_remove_if_empty` calls `os.rmdir` and suppresses `OSError` with
  `ENOTEMPTY`, `EEXIST` or `ENOENT`, so a placeholder the stub wrote in
  the meantime survives without a check-then-act race.

**File**: `tasks/build.py`:

```python
@task
def frontend(context: Context) -> None:
    """Build the visualiser frontend and swap it into dist/ atomically."""
    FRONTEND_DIST.publish(
        lambda swap: context.run(
            f"npm --prefix {FRONTEND} run build -- --outDir {swap}"
        )
    )
```

**File**: `mise.toml`: `build:frontend`'s description says it builds
into `dist.swap/` and swaps it into `dist/`.

**File**: `tasks/README.md`:

- "Task freshness": replace "Both markers are removed before their
  producer runs" for the frontend. Its stamp is written into
  `dist.swap/` and arrives with the whole tree in the exchange, so a
  failed run leaves the live stamp of a whole earlier build and mise
  rightly skips until a source changes.
- A short subsection, "The frontend build's exchange", under
  "Conventions": `dist.swap/`, the exchange, the lock and who holds it,
  the accepted out-of-`tasks/` readers, and the exchange delay trade-off.
- "System prerequisites": `renameat2` with `RENAME_EXCHANGE` (glibc
  2.28+, musl 1.2.6+), or `renamex_np` with `RENAME_SWAP` (macOS 10.12+),
  on a local filesystem with `flock`. Name the environments ruled out:
  network mounts, Docker Desktop bind mounts and older C libraries.

### Success Criteria:

#### Automated Verification:

- [ ] Unit tests pass: `mise run test:unit:tasks`
- [ ] Real-mise tests pass: `mise run test:integration:tasks --filter frontend_dist`
- [ ] Freshness pins still pass: `mise run test:unit:tasks --filter task_freshness`
- [ ] A real build works: `mise run build:frontend test:unit:visualiser`
- [ ] `mise run check` exits 0

#### Manual Verification:

- [ ] After `mise run build:frontend` with a `src/` change,
      `cli/visualiser/frontend/dist.swap/` holds the previous build and
      `dist/` the new one
- [ ] `mise run build:server:release` serves the real SPA

---

## Phase 6: Let stub-gated compiles run alongside

### Overview

Drop `build:frontend` from `build:frontend:stub`'s `wait_for`
(Requirement 3) and do the hand checks.

### Changes Required:

#### 1. Tests first

**File**: `tests/unit/tasks/test_mise.py`: replace the parametrised
`test_a_task_sharing_files_with_build_frontend_waits_for_it` with:

- `test_the_dist_stub_does_not_wait_for_the_frontend_build`, which
  asserts `build:frontend:stub` has no `wait_for` on `build:frontend`;
- `test_the_frontend_type_check_waits_for_the_frontend_build`, which
  keeps the `tsc -b` reason;
- a parametrised test that each of `build:server:release`,
  `build:server:cross-compile`, `test:unit:visualiser`,
  `test:e2e:visualiser`, `test:e2e:visualiser:docker` and
  `test:e2e:visualiser:docker:update` has `build:frontend` in its
  `depends`.

#### 2. Implementation

**File**: `mise.toml`: remove `wait_for = ["build:frontend"]` from
`build:frontend:stub`. Its description says the placeholder is swapped
out by the next real build rather than overwritten.

#### 3. Hand verification (results go under the work item's Verification Results)

- **Real-Vite watcher, per platform**: a throwaway script, not committed,
  in the scratchpad. It samples every 10 ms from before
  `mise run build:frontend` (after a `src/` change) until 1 s after it
  exits. Each sample opens `dist/` once and reads `index.html` and its
  assets through that handle. Check against the work item's criterion,
  then compare `dist/assets/` with `vite build --outDir <tmp>
  --emptyOutDir` of the same sources.
- **Concurrency, per platform**: after a `src/` change, run
  `mise run build:frontend lint:server:check pup:check` with mise's
  default job count. In the prefixed output, lines from both stub-gated
  tasks precede `build:frontend`'s last line, and no compile fails on the
  assert or on "File should be readable". Note how long the exchange
  waited (the gap between Vite's last line and the task's end).
- **README**: the "System prerequisites" text names the exchange calls
  and the excluded environments.
- The Linux checks run on a local ext4 machine with glibc 2.28+, or
  through the temporary `workflow_dispatch` workflow the work item
  describes.

### Success Criteria:

#### Automated Verification:

- [ ] `mise run test:unit:tasks --filter test_mise` passes
- [ ] `mise run` (the bare default task) exits 0

#### Manual Verification:

- [ ] The four platform hand checks and the README check are recorded in the work item

---

## Testing Strategy

### Unit Tests:

- The exchange primitive over real directories, and every errno path
  through `ctypes.set_errno`.
- `FrontendDist` over a fake frontend in `tmp_path` with
  `FakeViteBuild`: every Requirement 1, 2, 4, 5, 6, 7, 9 and 11 criterion
  that needs no real mise.
- The stub's three states and its race.
- The blocking `flock` helper, and the seven stub-gated tasks holding it.
- Config pins: `wait_for`, `depends`, ignores, walkers and cold deletions.

### Integration Tests:

- Real `mise run` over a throwaway project that publishes through
  `FrontendDist`, for skip vs rerun after success, a mid-build save, a
  failed exchange and a failed build.

### Manual Testing Steps:

1. Real-Vite watcher, macOS and Linux.
2. Concurrent `mise run build:frontend lint:server:check pup:check`,
   macOS and Linux.
3. README prerequisites read-through.

## Performance Considerations

- Stub-gated compiles stop waiting for the Vite build (about 16 s on a
  frontend-change run). They wait only for an exchange in progress, a
  single syscall.
- The cost moves to the exchange. It waits until no stub-gated task
  holds the lock, so `build:frontend`, and the tasks that depend on it
  (`test:unit:visualiser`, the e2e lanes, the release builds), can finish
  later than today. On a frontend-only change the stub-gated compiles
  are mostly fresh, because debug builds do not watch `dist/`, so the
  delay is short. When Rust also changed, those compiles are long, but
  cargo's own build-directory lock already serialises them against the
  later `cargo` lanes.
- `flock` gives a waiting exchange no priority, so stub-gated tasks that
  keep starting, from this or a concurrent `mise run`, can hold it off
  for as long as they overlap. In one run that set is finite, at most the
  seven tasks.
- The concurrency hand check records the actual delay. If it proves
  large, a follow-up can narrow the shared hold, for example to the
  visualiser crate's compile only. That is not part of this plan.

## Migration Notes

- A checkout with an existing `dist/` needs nothing: the first run
  exchanges it out. `dist.swap/` appears after the first run and is
  ignored everywhere.
- On a checkout whose filesystem cannot exchange, `build:frontend` now
  fails on its first run, with the prerequisite named in the error and in
  `tasks/README.md`.
- Rollback is reverting the phases in reverse order. Phase 6 alone
  restores today's in-run ordering.

## References

- Original work item: `meta/work/PP-1011-stop-the-frontend-build-racing-the-dist-assert.md`
- Related codebase research: `meta/research/codebase/2026-12-14-PP-1011-let-compiles-run-alongside-the-frontend-build.md`
- PP-959 plan: `meta/plans/2026-11-30-PP-959-stop-rebuilding-unchanged-inputs.md`
- Lock precedent: `tasks/shared/locking.py`, `tasks/dev.py:35-37`
- Seam precedent: `tests/unit/tasks/shared/shared_fixtures/test_runs.py:133-137,305-317`
- Real-mise precedent: `tests/integration/tasks/test_mise_freshness.py`
