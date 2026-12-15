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
last_updated: "2026-12-15T10:44:52+00:00"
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
while a stub-gated compile's `rust-embed` derive is reading `dist/`. A
second exclusive lock, the publish lock, keeps two `build:frontend` runs
in one checkout from sharing `dist.swap/`; no compile ever takes it. With
these in place, `build:frontend:stub` can drop its `wait_for` on
`build:frontend`, so the stub-gated compiles no longer sit idle behind the
Vite build. The plan drops it only if measured full runs, cold and warm,
get faster with the drop than without.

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

- Every `build:frontend` run holds the publish lock exclusively from
  deleting `dist.swap/` until the exchange and any cleanup are done, so
  a second run waits for it. It deletes `dist.swap/` and builds into it,
  writing the new stamp there. Under the exclusive exchange lock it then
  makes sure `dist/` exists and exchanges the two. Afterwards `dist/` holds exactly
  that run's output and `dist.swap/` holds whatever `dist/` held before.
- A failed exchange fails the task. An unsupported exchange says
  `atomic directory exchange is unsupported`. On any failure after the
  build step, the task removes the staged output, removes a `dist/` it
  created if that `dist/` is still empty, and leaves any other `dist/`
  intact, stamp included.
- When the exchange lock is not granted at once, `build:frontend` prints
  one line naming the lock file before it waits.
- The stub checks and writes through one handle on `dist/`.
- Every stub-gated task holds the exchange lock shared for as long as
  its command runs.
- Full runs are measured, cold and warm with a frontend change, with and
  without the stub's `wait_for`. `build:frontend:stub` loses its
  `wait_for` only if both get faster without it; otherwise it keeps it
  and the records are reported. `types:frontend:check` keeps its own
  `wait_for` either way.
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
- No exchange lock for the tasks that depend on `build:frontend`
  directly (`build:server:release`, `build:server:cross-compile`,
  `test:unit:visualiser`, and the e2e lanes `test:e2e:visualiser`,
  `test:e2e:visualiser:docker` and `test:e2e:visualiser:docker:update`).
  Inside one `mise run` they start only after the exchange. An exchange
  from a second, concurrent `mise run` can still land while one of them
  expands `rust-embed`, or, for the e2e lanes, while the dev-frontend
  server serves `dist/` for the whole suite. The work item's
  Assumptions accept this along with the readers outside `tasks/`.
- No new `measure:build` cache state for a frontend change. The warm
  measurement in Phase 6 is timed by a scratchpad script.
- No fallback where the exchange is unsupported. The task fails loudly.
- No writer-preferring lock. A waiting exchange gets no priority over
  new readers.
- No change to `stamped_build`, `test_mise_freshness.py`'s existing
  tests, `types:frontend:check`'s `wait_for`, or the tasks that depend
  on `build:frontend` directly.
- No real-Vite automated lane. The watcher and the concurrency checks
  are done by hand, once per platform.
- No retry in the stub when `dist/` is removed under it, by a failed
  exchange's cleanup of a `dist/` it created or by a concurrent run's
  discard of the swapped-out tree. The stub then fails with `ENOENT` and
  a rerun passes; it never leaves a wrong `dist/`.

## Implementation Approach

The domain is small: a **frontend dist** (the live `dist/`, its
`dist.swap/` sibling, its exchange lock and its publish lock) that can
be **published** from a
**build step**, given a placeholder by the **stub**, and **compiled
against**. A new module, `tasks/shared/frontend_dist.py`, models it as a
`FrontendDist` value with one instance, `FRONTEND_DIST`. The OS
primitive, an atomic **directory exchange**, lives in its own module.
Each phase is test-first, and each leaves `main` working with today's
ordering. The `wait_for` drop that actually lets compiles overlap the
build comes last, once everything it relies on has landed, and only if
measurement shows it makes full runs faster.

Phases:

1. Atomic directory exchange primitive.
2. Swap directory housekeeping (name, ignores, walkers, cold state).
3. The stub writes through one handle on `dist/`.
4. Stub-gated tasks hold the exchange lock shared.
5. `build:frontend` publishes through the exchange, under the publish
   lock and, around the exchange, the exclusive exchange lock.
6. Measure full runs with and without the stub's `wait_for`, and drop it
   only if they get faster; then verify by hand.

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
  `ENOSYS` (through `ctypes.set_errno`) and returns -1 raises
  `UnsupportedDirectoryExchangeError` containing
  `atomic directory exchange is unsupported` and the errno name.
- `EACCES` raises `DirectoryExchangeError` naming `EACCES`, without the
  phrase.
- `of_this_platform(load_libc=…)` given a stand-in C library that lacks
  the platform's function returns an exchange that raises the
  unsupported phrase naming the function. Given a loader that raises
  `OSError`, the unsupported error says the C library could not be
  loaded and carries the loader's error.
- `of_this_platform(load_libc=…)` given a proxy whose platform function
  records each call and calls through to the real one exchanges two
  directories with exactly one call.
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

type ExchangeCall = Callable[[bytes, bytes], int]
type Exchange = Callable[[Path, Path], None]
type LoadLibc = Callable[[], ctypes.CDLL]


class DirectoryExchangeError(OSError):
    pass


class UnsupportedDirectoryExchangeError(DirectoryExchangeError):
    pass


@dataclass(frozen=True)
class DirectoryExchange:
    function_name: str
    call: ExchangeCall | Unavailable

    @classmethod
    def of_this_platform(
        cls, *, load_libc: LoadLibc = _load_this_process_libc
    ) -> DirectoryExchange:
        if platform.system() == "Darwin":
            return cls("renamex_np", _renamex_np(load_libc))
        return cls("renameat2", _renameat2(load_libc))

    def __call__(self, first: Path, second: Path) -> None:
        if isinstance(self.call, Unavailable):
            raise _unsupported(self.call.reason)
        if self.call(os.fsencode(first), os.fsencode(second)) == 0:
            return
        code = ctypes.get_errno()
        if code in _UNSUPPORTED_ERRNOS:
            raise _unsupported(
                f"{self.function_name} failed with {_described(code)}",
                code,
            )
        raise DirectoryExchangeError(
            code,
            f"{self.function_name} could not exchange {first} and "
            f"{second}: {_described(code)}",
        )
```

`_load_this_process_libc()` is `ctypes.CDLL(None, use_errno=True)`.
`Unavailable` is a frozen dataclass holding a `reason`.
`_renamex_np(load_libc)` and `_renameat2(load_libc)` return
`Unavailable("could not load the C library: <error>")` when loading
raises `OSError`, and `Unavailable("the C library lacks <function>")`
when `getattr(libc, name)` raises `AttributeError`. Otherwise they set `argtypes`/`restype` and return a
closure that passes `_RENAME_SWAP`, or `_AT_FDCWD … _RENAME_EXCHANGE`.
`_described(code)` gives `NAME (strerror)`, and `_unsupported` prefixes
`atomic directory exchange is unsupported: `, so all three errors share
one format. Check the exact messages against the tests, not the sketch.

### Success Criteria:

#### Automated Verification:

- [x] New tests pass on this host: `mise run test:unit:tasks --filter directory_exchange`
- [x] Build-system checks pass: `mise run build-system:check`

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

- `tasks/shared/paths.py`: `FRONTEND_DIST_DIR = FRONTEND / "dist"` and
  `FRONTEND_DIST_SWAP_DIR`, derived from it as
  `FRONTEND_DIST_DIR.with_name(f"{FRONTEND_DIST_DIR.name}.swap")`.
  Express `FRONTEND_BUILD_STAMP` as `FRONTEND_DIST_DIR /
  ".build-complete"`. The name `FRONTEND_DIST` is left free for the
  domain value Phase 3 adds.
- `cli/visualiser/frontend/.gitignore`: add `dist.swap/`.
- `cli/visualiser/frontend/biome.jsonc`: add `"!**/dist.swap"` next to
  `"!**/dist"`.
- `tasks/shared/sources.py`: add `"dist.swap"` to `_BUILD_OUTPUT`.
- `tasks/shared/build_measurement/locations.py`: `COLD_DELETIONS` uses
  `FRONTEND_DIST_DIR` and gains `FRONTEND_DIST_SWAP_DIR`, both relative
  to `REPO_ROOT`.
- `tasks/measure.py:3730-3736` and `tasks/README.md:723-728`: name
  `cli/visualiser/frontend/dist.swap` alongside `dist`.
- `tasks/build.py:293`: use `FRONTEND_DIST_DIR`.

### Success Criteria:

#### Automated Verification:

- [x] Changed tests pass: `mise run test:unit:tasks`
- [x] `mise run check` exits 0, so Biome accepts the edited `biome.jsonc`

#### Manual Verification:

- [x] `jj st` shows nothing under `dist.swap/` after you create a file there by hand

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
- `FrontendDist.of_checkout().swap == paths.FRONTEND_DIST_SWAP_DIR`.
  It reads the checkout's value through the factory, because the
  autouse fixture below replaces the module's `FRONTEND_DIST`.

**File**: `tests/unit/tasks/shared/test_files.py`: a `TestAtomicWriteAt`
class beside `TestAtomicWriteText`. A write through a directory handle
lands the file. A failure during the write leaves no `index.html.tmp`
behind and re-raises the original error. A stale `index.html.tmp` from an
earlier crash does not stop the write.

**File**: `tests/unit/tasks/test_build.py`: a `TestFrontendStub` test runs
`frontend_stub` over a `MagicMock(spec=Context)` and finds a non-empty
placeholder `dist/index.html` under the fixture's `tmp_path`.

**File**: `tests/unit/tasks/conftest.py`: an autouse fixture,
`frontend_dist_in_tmp`, points `frontend_dist.FRONTEND_DIST` at a
`FrontendDist` under `tmp_path` with `monkeypatch.setattr`, as
`shared_fixture_roots` does. No unit test then touches the checkout's
`dist/` or locks, and every task reaches the value through this one
patch point. Tests that need the instance take the fixture. Tests about
the checkout's real paths use `FrontendDist.of_checkout()` and compare
paths with `==`.

#### 2. Implementation

**File**: `tasks/shared/frontend_dist.py` (new)

```python
PLACEHOLDER = "<!-- accelerator lint stub — not a real build -->\n"
_INDEX = "index.html"


@dataclass(frozen=True)
class FrontendDist:
    live: Path
    exchange_lock: Path
    publish_lock: Path

    @property
    def swap(self) -> Path:
        return self.live.with_name(f"{self.live.name}.swap")

    @classmethod
    def of_checkout(cls) -> FrontendDist:
        return cls(
            live=paths.FRONTEND_DIST_DIR,
            exchange_lock=paths.FRONTEND_DIST_EXCHANGE_LOCK,
            publish_lock=paths.FRONTEND_DIST_PUBLISH_LOCK,
        )

    def ensure_placeholder(
        self, *, write: WriteAt = atomic_write_at
    ) -> None:
        self.live.mkdir(parents=True, exist_ok=True)
        live_handle = os.open(self.live, os.O_RDONLY | os.O_DIRECTORY)
        try:
            if not _holds_non_empty_file(live_handle, _INDEX):
                write(live_handle, _INDEX, PLACEHOLDER)
        finally:
            os.close(live_handle)


FRONTEND_DIST = FrontendDist.of_checkout()
```

`FRONTEND_DIST_EXCHANGE_LOCK` and `FRONTEND_DIST_PUBLISH_LOCK`,
`frontend-dist-exchange.lock` and `frontend-dist-publish.lock` under
`REPO_ROOT / ".accelerator/tmp/build"`, go into `tasks/shared/paths.py`
now, so the value is complete, but nothing locks them until Phases 4 and
5. They sit in a build-owned subdirectory, as `tasks/dev.py` keeps its
lock under `.accelerator/tmp/dev/`.

`atomic_write_at(directory, name, text)` goes into `tasks/shared/files.py`
next to `atomic_write_text`, with `type WriteAt = Callable[[int, str,
str], None]`. It opens `name + ".tmp"` through `dir_fd` with
`O_WRONLY | O_CREAT | O_TRUNC`, writes through `os.fdopen`, closes it,
then calls `os.replace(tmp, name, src_dir_fd=directory,
dst_dir_fd=directory)`. On any `BaseException` it unlinks the temporary
file through `dir_fd`, suppressing `FileNotFoundError`, and re-raises.
`_holds_non_empty_file` uses `os.stat(name, dir_fd=…)` and treats
`FileNotFoundError` as absent.

**File**: `tasks/build.py`: `frontend_stub` calls
`frontend_dist.FRONTEND_DIST.ensure_placeholder()`, importing the module
so the autouse fixture reaches it. Cut its docstring to the
placeholder's purpose and drop the restated self-heal detail.

### Success Criteria:

#### Automated Verification:

- [x] Stub tests pass: `mise run test:unit:tasks --filter frontend_dist`
- [x] `mise run build-system:check` exits 0

#### Manual Verification:

- [x] On a checkout with `dist/` removed, `mise run lint:server:check` passes

---

## Phase 4: Stub-gated tasks hold the exchange lock shared

### Overview

Every stub-gated task holds a shared `flock` on
`FRONTEND_DIST.exchange_lock` for as long as its command runs
(Requirement 11, reader side). Nothing takes the lock exclusively yet, so
this changes no timing.

### Changes Required:

#### 1. Tests first

- `tests/unit/tasks/shared/test_locking.py`: tests for the new
  `held_shared_flock(path)` and `held_exclusive_flock(path, *,
  on_wait=…)`. Two shared holders coexist. A shared holder refuses a
  non-blocking exclusive attempt. An exclusive holder refuses a
  non-blocking shared attempt. A blocked shared acquirer proceeds once
  the exclusive holder leaves (barrier pattern, `test_locking.py:87-116`).
  Each calls `on_wait` once when another holder makes it wait, and not
  at all when the lock is free. The lock is released when the body
  raises. The parent directory is created. Given a `flock=` seam that
  raises `OSError` with `ENOLCK`, `ENOTSUP` or `EOPNOTSUPP`
  (parametrised over all three), each raises `UnsupportedFlockError`
  naming the lock file and the errno; given `EACCES`, the `OSError`
  propagates as it is. Every handshake waits with a timeout and every
  thread is joined with one, so a regression fails instead of hanging.
- `tests/unit/tasks/shared/test_frontend_dist.py`:
  - `held_for_compiling()` holds the lock shared for its body and
    releases it afterwards.
  - Given a `take_shared_lock` seam that raises
    `UnsupportedFlockError`, it prints a warning naming the lock file
    and the errno, and runs the body unlocked.
  - Given one that raises `OSError` with `EACCES`, the error propagates
    and the body does not run.
  - An `OSError` raised by the body propagates unchanged.
  - Both of `FrontendDist.of_checkout()`'s lock files lie outside `live`
    and `swap`, and the `.accelerator/tmp/.gitignore` patterns, matched
    with `pathspec.GitIgnoreSpec`, ignore them.
- `tests/unit/tasks/test_stub_gated_tasks_hold_the_exchange_lock.py`
  (new):
  a table maps each stub-gated mise task to its invoke name and
  callable, with `lint:server:check` → (`lint.server.check`,
  `tasks.lint.server.check`), `pup:check` → (`pup.check`,
  `tasks.pup.check`), `test:integration:tracker-contract` →
  (`test.integration.tracker-contract`,
  `tasks.test.integration.tracker_contract`), and so on. Its tests are
named for behaviour, in the repo's sentence style.
  - One test asserts the table's keys equal the set of `mise.toml` tasks
    whose `depends` name `build:frontend:stub`, and that each task's
    `run` starts with `invoke <name>`, as `test_mise.py`'s
    `_PYTEST_LANES` does.
  - A parametrised test runs each callable over a
    `MagicMock(spec=Context)`, with the autouse fixture's
    `FrontendDist`. The mock's `run.side_effect` records whether a
    non-blocking exclusive `flock` on the lock is refused. The test
    asserts it was refused during the command and is granted
    afterwards. It is parametrised again over two failing commands, one
    returning `exited=1` and one raising `UnexpectedExit`, with the same
    assertions.
- `tests/unit/tasks/test_frontend_dist.py`: add
  `test:integration:tracker-contract` to `_NEEDS_DIST_STUB`.

#### 2. Implementation

**File**: `tasks/shared/locking.py`

```python
class UnsupportedFlockError(OSError):
    pass


class TakeLock(Protocol):
    def __call__(
        self, path: Path, *, on_wait: Callable[[], None] = ...
    ) -> AbstractContextManager[None]: ...


type FlockCall = Callable[[int, int], None]


@contextlib.contextmanager
def held_shared_flock(
    path: Path,
    *,
    on_wait: Callable[[], None] = _nothing,
    flock: FlockCall = _system_flock,
) -> Iterator[None]:
    with _held_flock(path, _Mode.SHARED, on_wait=on_wait, flock=flock):
        yield


@contextlib.contextmanager
def held_exclusive_flock(
    path: Path,
    *,
    on_wait: Callable[[], None] = _nothing,
    flock: FlockCall = _system_flock,
) -> Iterator[None]:
    with _held_flock(path, _Mode.EXCLUSIVE, on_wait=on_wait, flock=flock):
        yield
```

`_system_flock(fd, operation)` imports `fcntl` lazily, as the module does
today, so the task tree still loads where it is missing; the `flock=`
seam is what the errno tests substitute. It creates the parent
directory, opens the file with `O_CREAT | O_RDWR` and mode `0o600`, and
tries the mode with `LOCK_NB`. On `BlockingIOError` it calls `on_wait`
and then blocks. It closes the descriptor on the way out. It has no
`mkdir` fallback, since a `mkdir` lock cannot be shared. A missing
`fcntl`, or a `flock` failing with `ENOLCK`, `ENOTSUP` or `EOPNOTSUPP`,
raises `UnsupportedFlockError`, whose message names `flock` on a local
filesystem as the prerequisite and the lock file. That set lives here
only. Rewrite the module docstring so it describes both the
non-blocking `workspace_lock` with its fallback and the blocking
shared/exclusive holds.

**File**: `tasks/shared/frontend_dist.py`: add
`held_for_compiling(*, take_shared_lock: TakeLock = held_shared_flock)`.
It enters `take_shared_lock(self.exchange_lock)` through an `ExitStack`.
If entering raises `UnsupportedFlockError`, it prints the error as a
warning, then runs the body unlocked: a filesystem without `flock`
cannot publish either, since the writer fails with the same error, so
no exchange can land there. Any other `OSError` propagates. The error is
caught around the entry only, never around the body.

**Files**: `tasks/lint/server.py` (`check`, `fix`), `tasks/lint/cli.py`
(`check`, `fix`), `tasks/pup.py` (`check`), and `tasks/test/integration.py`
(`pup`, `tracker_contract`). Wrap each `context.run`, or each
`run_pytest_lane`/`run_nextest_lane` call, in
`with frontend_dist.FRONTEND_DIST.held_for_compiling():`, importing the
module so the autouse fixture reaches every task. Leave the exit-code
handling outside the block, so findings are reported after the lock is
released.

### Success Criteria:

#### Automated Verification:

- [x] New tests pass: `mise run test:unit:tasks`
- [x] `mise run check` exits 0
- [x] `mise run lint:server:check ::: pup:check` exits 0

#### Manual Verification:

- [x] While `mise run lint:cli:check` runs, a Python one-liner that opens
      `.accelerator/tmp/build/frontend-dist-exchange.lock` and tries
      `fcntl.flock(fd, LOCK_EX | LOCK_NB)` gets `BlockingIOError`. Once
      the task has finished, the same attempt succeeds. Do this on
      macOS and Linux.
  - macOS (APFS): the real `mise run lint:cli:check`, probed every
    50 ms, was refused while its command ran and granted before and
    after.
  - Linux (kernel 6.8, a container's local overlayfs): the real
    `invoke lint.cli.check` with a stand-in `cargo` that sleeps 3 s, as
    no Rust toolchain was provisioned there, was refused while it ran
    and granted before and after.

---

## Phase 5: `build:frontend` publishes through the exchange

### Overview

`build:frontend` builds into `dist.swap/` and, under the exclusive
exchange lock, exchanges it with `dist/`, all under the publish lock
(Requirements 1, 2, 4, 5, 6, 7, 9, 11 writer side, and 12). The stub's
`wait_for` stays, so inside one run nothing overlaps yet. Across
concurrent `mise run`s, the exchange now waits for stub-gated tasks, and
a second `build:frontend` waits for the first.

### Changes Required:

#### 1. A fake build step shared by the tests

**File**: `tests/support/fake_frontend_build.py` (new). A `FakeViteBuild`
over a sources directory. Its `__call__(out)` hashes the sources once,
empties `out`, like Vite's `emptyOutDir`, waits 20 ms so every file it writes is dated past one
coarse filesystem tick after the stamp's start, and writes:

- `index.html` naming `assets/index-<hash>.js` and
  `assets/index-<hash>.css`, where the hash is a SHA-256 prefix over the
  sources' names and contents;
- those two assets;
- a fixed `fonts/a.woff2`.

It takes one optional hook, `on_partial_write: Callable[[Path], None]`,
called with `out` once `index.html` is written and before the assets. A
test supplies it to pause the build, fail it by raising
`FakeBuildFailed`, or record an observation. Assertions stay in the
tests. `expected_output(sources)` builds into an empty temporary
directory and returns the tree.

#### 2. Unit tests first

**File**: `tests/unit/tasks/shared/test_frontend_dist.py`. A fixture lays
out a fake frontend under `tmp_path / "frontend"` with `src/`. It puts the
two lock files under `tmp_path / "locks"` so the frontend directory's
entries stay clean, and creates a `FrontendDist`. Every handshake between the test, a
paused build and a thread waits with one shared timeout, and every thread
is joined with it and checked not alive. A test that expects a run to
be blocked first waits, with that timeout, for the run's waiting line
in its captured output, and only then opens any fixed window for a
"has not happened" assertion. The R-tags below trace each
test to the Requirement whose criterion it meets, in this plan only:
test names describe behaviour in the repo's sentence style and cite no
requirement.

- **Exchange called once (R1)**: pass
  `exchange=DirectoryExchange.of_this_platform(load_libc=…)` with a
  proxy C library whose platform function (`renameat2` or `renamex_np`)
  records each call and calls through to the real one. Across a first
  run and a second after a `src/` change, each run calls it exactly once
  with the swap directory and `dist/` as its two paths.
- **Inode (R1)**: record `dist/`'s inode after a completed run, change
  `src/`, run again. `dist.swap/` now has that inode and the previous
  output.
- **Reader thread (R1)**: a thread samples until after the run. On each
  sample it opens `dist/` afresh with `O_DIRECTORY`, reads `index.html`
  through `dir_fd`, matches it byte for byte to the previous or the new
  output, and `os.stat`s each referenced asset through `dir_fd`. The
  build's `on_partial_write` hook pauses until the reader has recorded a
  sample of the previous output. Assert both outputs were seen.
- **No leftovers (R2)**: after two runs with a change between them, a
  recursive listing of `dist/` has none of the first run's asset names
  and, apart from `.build-complete`, equals `expected_output`.
- **First run (R1, R6)**: with no `dist/` and no `dist.swap/`, `dist/`
  holds the output and `dist.swap/` is an empty directory.
- **Placeholder swapped out (R6)**: with only the stub's placeholder in
  `dist/`, `dist.swap/` holds the placeholder afterwards.
- **Stub alongside (R6)**: a `create_live` seam calls `Path.mkdir` and then
  `ensure_placeholder()`. `dist/` holds the output and `dist.swap/` the
  placeholder.
- **`EEXIST` from a winning creator (R6)**: a `create_live` that creates
  `dist/` with a marker and then raises `FileExistsError`. `dist.swap/`
  holds the marker.
- **Swap directory lifetime (R7)**: after a completed run and two further
  runs, each after a distinct change, the frontend directory's entries
  differ from the original only by `dist/` and `dist.swap/`.
  `dist.swap/` holds exactly the first further run's assets.
- **Stamp (R5)**: after a run, `dist/.build-complete`'s mtime is no later
  than any other file's in `dist/`. During a run, the live stamp is
  untouched until the exchange: the `on_partial_write` hook records the
  live stamp's mtime, and the test asserts it equals the mtime before
  the run.
- **Failed exchange (R4)**: after a completed run and a `src/` change,
  substitute `DirectoryExchange` calls that set errno to `EINVAL`,
  `ENOTSUP`, `ENOSYS` or `EACCES` and return -1, then
  `DirectoryExchange.of_this_platform(load_libc=…)` over a stand-in C
  library that lacks the platform's function. Each fails with the
  matching message (phrase present except for `EACCES`; the missing one
  names the function).
  `dist.swap/` is gone, and `dist/` keeps the same files, contents and
  `.build-complete` mtime. Afterwards a non-blocking shared `flock` is
  granted.
- **Failed exchange with no `dist/` (R4)**: `dist/` is absent
  afterwards. With a `create_live` that also writes the placeholder,
  `dist/` and the placeholder remain. With a `create_live` that writes a
  marker and raises `FileExistsError`, `dist/` and its marker remain and
  `dist.swap/` is gone.
- **Other failures after the build step (R4)**: a `create_live` that
  raises `PermissionError`, and a `take_exclusive_lock` that raises
  `OSError` for the exchange lock only, each fail the run. `dist.swap/`
  is gone and `dist/` is unchanged. A `take_exclusive_lock` raising
  `UnsupportedFlockError` for either lock fails the run with that
  error.
- **Failed build step (R9)**: the build's hook writes part of an output
  and raises `FakeBuildFailed`. The exchange is never called,
  `dist.swap/` is gone, `dist/` is unchanged with the same stamp mtime,
  and no `dist/` was created when none existed.
- **SIGKILL (R9)**: after a completed in-process run and a `src/`
  change, snapshot `dist/` (files, contents and `.build-complete`
  mtime). A `Child`-style subprocess runs `publish` over a fake build
  whose hook prints a ready line and blocks. The test sends `SIGKILL`.
  The partial output is in `dist.swap/` and `dist/` equals the snapshot.
  A following in-process run succeeds and `dist/` equals
  `expected_output` apart from `.build-complete`.
- **Lock, the exchange waits (R11)**: the test holds
  `held_shared_flock(exchange_lock)` and runs `publish` in a thread. The build's
  hook sets a `built` event. After `built`, plus a bounded 200 ms wait,
  the spy exchange has not been called and `dist/` is unchanged. The
  run has printed one line naming the exchange lock file. Release,
  join, and the exchange has been called once, and `dist/`, apart from
  `.build-complete`, equals `expected_output` of the changed sources.
- **Lock, no announcement when free (R11)**: a run with nothing holding
  the lock prints no waiting line.
- **Lock, compiles never wait for the build (R11)**: with the build
  paused in its hook, a non-blocking shared `flock` is granted.
- **Lock, held from making `dist/` through the exchange (R11)**: a
  `create_live` that calls through to `Path.mkdir` and a spy exchange
  that calls through each try a non-blocking shared `flock`, and each
  is refused. After the run, it is granted.
- **Publishes never overlap (R12)**: a first `publish` over sources A
  runs in a thread with its build paused in its hook. A second
  `publish` over sources B, a separate directory, starts in another
  thread with a build step that records what `dist/` holds when it is
  called. After a bounded 200 ms wait, the second build step has not
  been called and `dist.swap/` holds only the first run's partial
  output. The second run has printed one line naming the publish lock
  file. Resume the first, join both. When the second build step was
  called, `dist/` already held A's `expected_output` apart from
  `.build-complete`. Afterwards `dist/` holds B's and `dist.swap/` A's.
- **The publish lock spans the exchange (R12)**: as above, but the first
  run's build finishes and its spy exchange, which calls through, blocks
  on an event. After a bounded 200 ms wait the second build step has not
  been called. Release, join both, and the second build step saw A's
  output in `dist/`. Repeated with a first exchange that blocks and then
  fails: the second build step saw `dist/` as it was before either run.
- **The publish lock never holds up compiles (R12)**: with the build
  paused in its hook, which runs inside the publish lock, a non-blocking
  shared `flock` on the exchange lock is granted.
- **The publish lock is released on failure (R12)**: after a failed
  build step and after a failed exchange, a non-blocking exclusive
  `flock` on the publish lock is granted.

**File**: `tests/unit/tasks/test_frontend_dist.py`: `_NEEDS_REAL_BUILD`
gains `test:e2e:visualiser:docker` and
`test:e2e:visualiser:docker:update`, so every task that reads the real
output is pinned to depend on `build:frontend`, whatever Phase 6
decides.

**File**: `tests/unit/tasks/test_build.py`, `TestFrontendBuild`, using the
autouse fixture's `FrontendDist`:

- assert `frontend` runs
  `npm --prefix <FRONTEND> run build -- --outDir <swap>`;
- replace `test_a_failed_build_leaves_no_stamp_even_from_an_earlier_build`
  with `test_a_failed_build_keeps_the_live_stamp_of_the_earlier_build`.

#### 3. Real-mise tests first

**File**: `tests/integration/tasks/test_frontend_dist_freshness.py` (new),
modelled on `test_mise_freshness.py`. A throwaway mise project has
`src/`, `sources = ["src/**/*"]` and `outputs = ["dist/.build-complete"]`.
Its task runs a script that publishes a `FrontendDist(live=dist,
exchange_lock=.exchange.lock, publish_lock=.publish.lock)` over
`FakeViteBuild`. Environment switches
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
        create_live: Callable[[Path], None] = os.mkdir,
        take_exclusive_lock: TakeLock = held_exclusive_flock,
    ) -> None:
        exchange = exchange or DirectoryExchange.of_this_platform()
        with take_exclusive_lock(
            self.publish_lock, on_wait=self._announce_publish_wait
        ):
            self._discard_staged_output()
            try:
                stamped_build(
                    self.swap / STAMP_NAME, lambda: build_into(self.swap)
                )
                with take_exclusive_lock(
                    self.exchange_lock, on_wait=self._announce_exchange_wait
                ):
                    self._exchange_into_live(exchange, create_live)
            except BaseException:
                self._discard_staged_output()
                raise

    def _exchange_into_live(
        self, exchange: Exchange, create_live: Callable[[Path], None]
    ) -> None:
        created_live = self._ensure_live_exists(create_live)
        try:
            exchange(self.swap, self.live)
        except BaseException:
            self._discard_staged_output()
            if created_live:
                _remove_if_empty(self.live)
            raise
```

- `STAMP_NAME = paths.FRONTEND_BUILD_STAMP.name`.
- `exchange` defaults to `None` so that importing the module, which every
  stub-gated task does, never loads the C library.
- `_discard_staged_output()` is `shutil.rmtree(self.swap,
  ignore_errors=True)`. A failed exchange discards inside the lock, as
  Requirement 11 asks; the outer discard catches failures before or
  around the lock and is a no-op otherwise.
- `_announce_exchange_wait` prints one line saying the exchange is
  waiting for stub-gated tasks to release the exchange lock file.
  `_announce_publish_wait` prints one line saying another
  `build:frontend` in this checkout is publishing and naming the
  publish lock file.
- An `UnsupportedFlockError` from either lock propagates as it is: its
  message already names the prerequisite and the lock file.
- The publish lock is always taken before the exchange lock and never
  while holding it, and no reader takes it, so no wait cycle can form.
- `create_live` defaults to `os.mkdir` as a reference; every call made
  by name goes through `Path`, and `os.*` is called directly only with
  a `dir_fd`, so ruff's `PTH` rules hold.
- `_ensure_live_exists(create_live)` returns `False` on
  `FileExistsError` and `True` when it created `dist/`.
- `_remove_if_empty` calls `self.live.rmdir()` and suppresses `OSError` with
  `ENOTEMPTY`, `EEXIST` or `ENOENT`, so a placeholder the stub wrote in
  the meantime survives without a check-then-act race.

**File**: `tasks/build.py`:

```python
@task
def frontend(context: Context) -> None:
    """Build the visualiser frontend and swap it into dist/ atomically."""
    frontend_dist.FRONTEND_DIST.publish(
        lambda swap: context.run(
            f"npm --prefix {FRONTEND} run build -- --outDir {swap}"
        )
    )
```

**File**: `mise.toml`: `build:frontend`'s description says it builds
into `dist.swap/` and swaps it into `dist/`. `build:frontend:stub`'s
description says the placeholder is swapped out by the next real build
rather than overwritten.

**File**: `tests/unit/tasks/test_mise.py`: the assertion message of
`test_a_task_sharing_files_with_build_frontend_waits_for_it` no longer
says a stub can replace the real `index.html`; for the stub it gives
the `wait_for`'s remaining reason, the in-run ordering Phase 6 measures.

**File**: `tasks/README.md`:

- "Task freshness": replace "Both markers are removed before their
  producer runs" for the frontend. Its stamp is written into
  `dist.swap/` and arrives with the whole tree in the exchange, so a
  failed run leaves the live stamp of a whole earlier build and mise
  rightly skips until a source changes. Reword the paragraph on
  `test_mise_freshness.py` to match: it covers `stamped_build` alone,
  and `test_frontend_dist_freshness.py` covers `build:frontend`'s
  publish.
- A short subsection, "The frontend build's exchange", under
  "Conventions": `dist.swap/`, the exchange, the lock and who holds it,
  the two waiting lines, the readers the lock does not reach (outside
  `tasks/`, and, across concurrent runs, the tasks that depend on
  `build:frontend`, including the e2e lanes, which read `dist/` for the
  whole suite), the publish lock that makes a second `build:frontend`
  in the same checkout wait for the first, and the exchange delay
  trade-off.
- "System prerequisites": `renameat2` with `RENAME_EXCHANGE` (glibc
  2.28+ or musl 1.2.6+), or `renamex_np` with `RENAME_SWAP` (macOS
  10.12+), on a local filesystem that supports the exchange and
  `flock`: APFS, and on Linux ext4 (kernel 3.15+) or a recent xfs,
  btrfs or tmpfs, each of which gained the exchange in a later kernel.
  Name the environments ruled out: network mounts (NFS, SMB), Docker
  Desktop bind mounts (virtiofs, gRPC-FUSE), WSL2 checkouts under
  `/mnt/<drive>` (drvfs), eCryptfs, a `dist/` inherited from a lower
  overlayfs layer (it fails with `EXDEV`), and distributions whose C
  library is older (Ubuntu 18.04, Amazon Linux 2, RHEL 7). Write the
  musl floor only once it is confirmed against musl's release notes
  and, through `ctypes.CDLL(None)` in the mise-provisioned Python, on a
  musl host; otherwise say musl is unverified, and correct the work item
  to match.

### Success Criteria:

#### Automated Verification:

- [x] Unit tests pass: `mise run test:unit:tasks`
- [x] Real-mise tests pass: `mise run test:integration:tasks --filter frontend_dist`
- [x] Freshness pins still pass: `mise run test:unit:tasks --filter task_freshness`
- [x] A real build works: `mise run build:frontend ::: test:unit:visualiser`
- [x] `mise run check` exits 0

#### Manual Verification:

- [x] After `mise run build:frontend` with a `src/` change,
      `cli/visualiser/frontend/dist.swap/` holds the previous build and
      `dist/` the new one
  - macOS (APFS): with a throwaway `console.debug` line appended to
    `src/main.tsx`, `dist/index.html` named the new
    `assets/index-B6zELE2X.js`, which held the line, and `dist.swap/`
    held the previous `assets/index-qPy-0Bz1.js` without it. The line
    was then removed and the frontend rebuilt.
- [x] `mise run build:server:release` serves the real SPA
  - The release binary, started with `accelerator-visualiser start`,
    served an `index.html` and a hashed JS asset byte-identical to
    `dist/`'s.

---

## Phase 6: Let stub-gated compiles run alongside, if it is faster

### Overview

Measure full runs with and without `build:frontend` in
`build:frontend:stub`'s `wait_for`, and drop it (Requirement 3) only if
both measured runs get faster without it. Do the hand checks either way.
Phases 1 to 5 stand on their own: if the gate fails, the exchange, the
locks and the stub still protect readers outside the run.

### Changes Required:

#### 1. Baseline measurements, on the tree Phases 1 to 5 left

Both on the same macOS host, idle, with the same host settings label,
following the retake rules in `tasks/README.md`'s "Build timing". Record
the outcome under the work item's Verification Results.

- **Cold**: `mise run measure:build --cache-state cold --runs 3 --keep
  --host-settings <label>`. The cold state deletes `dist/` and
  `dist.swap/`, so every timed run builds the frontend while the
  stub-gated compiles start. To see the cost of Phases 1 to 5, which
  land whatever the gate decides, compare it through
  `measure:compare-builds` with a cold reference from the commit before
  Phase 1. Use the latest kept cold record of the same host settings in
  `meta/measurements/` if it matches conditions and no build input has
  changed since its commit. Otherwise re-measure cold from the commit
  before Phase 1 without `--keep`, as "Build timing" describes. Record
  which reference was used and the wall-clock line, and look into any
  change beyond noise before going on.
- **Warm, with a frontend change**: `measure:build` has no cache state
  that changes the frontend: `warm-no-op` skips `build:frontend` and
  `incremental` touches a Rust file. A throwaway script in the
  scratchpad, not committed, runs one priming bare `mise run`, then
  three times touches a file under `cli/visualiser/frontend/src/` and
  times a bare `mise run`. For each run it keeps the wall clock, the
  exit status, the one-minute load average before the run, and the log,
  each line stamped with the seconds since the run started, in the
  `<seconds> <line>` form `measure:build`'s logs use.
- From each cold run's timeline and each warm log, note when
  `build:frontend:stub` started against when `build:frontend` ended,
  so the report can say whether the `wait_for` was ever what held the
  stub back.

#### 2. Tests first

**File**: `tests/unit/tasks/test_mise.py`: replace the parametrised
`test_a_task_sharing_files_with_build_frontend_waits_for_it` with:

- `test_the_dist_stub_does_not_wait_for_the_frontend_build`, which
  asserts `build:frontend:stub` has no `wait_for` on `build:frontend`;
- `test_the_frontend_type_check_waits_for_the_frontend_build`, which
  keeps the `tsc -b` reason.

The tasks that read the real output are already pinned by Phase 5's
`_NEEDS_REAL_BUILD`.

#### 3. The candidate

**File**: `mise.toml`: remove `wait_for = ["build:frontend"]` from
`build:frontend:stub`.

#### 4. Candidate measurements and the gate

Repeat both measurements of step 1 on the candidate tree, straight after
the baseline and under the same conditions.

The measurements are valid only if every timed run in all four sets
exited 0, both kept cold records have an empty `failed_tasks` and a
false `contains_failure` on every entry of `runs`, and
`mise run measure:compare-builds <cold baseline> <cold candidate>` says
`conditions match`. Retake a set whose run failed for a reason unrelated
to the change, or whose conditions differ. A candidate run that fails on
the `dist/index.html` assert or on "File should be readable" fails the
gate outright. Before trusting the wall clocks, compare the two cold
records' idle load and process CPU, and the warm runs' load averages,
and note them.

With valid measurements, the gate passes only if both of these hold:

- the cold candidate's wall-clock median is lower than the baseline's
  and not within noise, by `measure:compare-builds`;
- the warm candidate's median wall clock is below the warm baseline's
  fastest run, the same noise rule `measure:compare-builds` applies.

If the gate passes, steps 2 and 3 land with the kept cold records. If it
fails, revert steps 2 and 3, keep the cold records and the warm figures
in the work item, and stop: report back the records, the comparison,
whether the `wait_for` ever held the stub back, and for each candidate
run whether `build:frontend` printed its exchange waiting line and how
long the exchange waited (from the run logs, the gap between Vite's last
line and the end of `build:frontend`), rather than landing the drop.

#### 5. Hand verification (results go under the work item's Verification Results)

- **Real-Vite watcher, per platform**, whether or not the gate passed: a
  throwaway script, not committed, in the scratchpad. It samples every
  10 ms from before `mise run build:frontend` (after a `src/` change)
  until 1 s after it exits. Each sample opens `dist/` once and reads
  `index.html` and its assets through that handle. Check against the
  work item's criterion, then compare `dist/assets/` with `vite build
  --outDir <tmp> --emptyOutDir` of the same sources.
- **Concurrency, per platform**, only once the gate has passed: after a
  `src/` change, run `mise run build:frontend ::: lint:server:check
  ::: pup:check` with mise's default job count. In the prefixed output,
  lines from both stub-gated tasks precede `build:frontend`'s last line,
  and no compile fails on the assert or on "File should be readable".
  Note whether `build:frontend` printed its waiting line, and how long
  the exchange waited (the gap between Vite's last line and the task's
  end).
- **README**: the "System prerequisites" text names the exchange calls
  and the excluded environments.
- The Linux checks run on a local ext4 machine with glibc 2.28+, or
  through the temporary `workflow_dispatch` workflow the work item
  describes.

### Success Criteria:

#### Automated Verification:

- [x] The baseline and candidate cold records exist, every run in them
      succeeded, and `measure:compare-builds` over them says
      `conditions match`
  - Not applicable: the gate was stopped early, by the user's prior
    decision, once the baseline showed the `wait_for` never binds, so
    no candidate set was taken. The cold baseline
    `build_2026-12-15T093201Z_engywook_cold_devtools` exists with every
    run succeeding, and against the pre-Phase-1 reference
    `build_2026-12-15T090042Z_engywook_cold_devtools`,
    `measure:compare-builds` says `conditions match`.
- [x] If the gate passed: `mise run test:unit:tasks --filter test_mise`
      passes and `mise run` (the bare default task) exits 0 with the
      `wait_for` gone
  - Not applicable: the gate failed.
- [x] If the gate failed: `mise.toml` and `test_mise.py` are as Phase 5
      left them, and `mise run` exits 0
  - `mise.toml` and `test_mise.py` are untouched since Phase 5;
    `mise run test:unit:tasks --filter test_mise` passes (144 tests),
    and the bare `mise run` exited 0 on 2026-12-15 in 297 s.

#### Manual Verification:

- [x] The gate's outcome is recorded in the work item: both cold run
      ids, the comparison against the earlier kept cold record, the
      baseline-to-candidate wall-clock line, the six warm wall clocks
      with their exit statuses, load averages and medians, whether the
      `wait_for` ever held the stub back, and whether it was dropped
  - Gate failed, stopped early; the `wait_for` stays. Cold baseline
    480.2, 499.3 and 469.2 s (median 480.2 s). Warm baseline 262.1,
    226.9 and 313.4 s, each exiting 0 with one-minute loads of 14.73,
    12.73 and 15.28 before it (median 262.1 s, fastest 226.9 s). The
    `wait_for` never held the stub back: warm, the stub started 30 to
    59 s after `build:frontend` ended with all eight job slots busy,
    and the stub-gated tasks were done 115 to 225 s before each run
    ended on `test:unit:cli` and `test:unit:frontend`; cold, the stub
    started 35 to 46 s after `build:frontend` ended. The candidate
    figures do not exist, since no candidate set was taken.
  - The cost of Phases 1 to 5, cold: from the pre-Phase-1 reference
    (median 510.8 s) to the baseline, `wall-clock: 510.8 s → 480.2 s,
    -30.5 s (×0.940), beyond noise`, so no slowdown; the reference's
    run 2 was cut short by an unrelated test failure, and the IDE's CPU
    fell by 98 s between the records.
- [x] If the gate failed, the implementer has stopped and reported back
- [x] The watcher checks on both platforms and the README check are
      recorded in the work item, and so are the concurrency checks if
      the gate passed
  - The concurrency checks do not apply, since the gate failed.
  - Both watchers passed on 2026-12-15, every sample reading the
    previous or the new `index.html` with all its assets and both
    outputs seen, and `dist/assets/` matching a fresh Vite build byte
    for byte: macOS on APFS around `mise run build:frontend` (523
    samples), and Linux on an ext4 Docker volume in colima's VM
    (glibc 2.36) around `uv run invoke build.frontend` (728 samples).
    The README already named the exchange calls and every ruled-out
    environment, so it was left unchanged.

---

## Testing Strategy

### Unit Tests:

- The exchange primitive over real directories, and every errno path
  through `ctypes.set_errno`.
- `FrontendDist` over a fake frontend in `tmp_path` with
  `FakeViteBuild`: every Requirement 1, 2, 4, 5, 6, 7, 9, 11 and 12
  criterion that needs no real mise.
- The stub's three states and its race.
- The blocking shared and exclusive `flock` holds, and the seven
  stub-gated tasks holding the exchange lock.
- Config pins: `wait_for`, `depends`, ignores, walkers and cold deletions.

### Integration Tests:

- Real `mise run` over a throwaway project that publishes through
  `FrontendDist`, for skip vs rerun after success, a mid-build save, a
  failed exchange and a failed build.

### Manual Testing Steps:

1. Real-Vite watcher, macOS and Linux.
2. The Phase 6 gate: cold `measure:build` records and warm
   frontend-change timings, with and without the stub's `wait_for`,
   macOS.
3. Concurrent `mise run build:frontend ::: lint:server:check ::: pup:check`,
   macOS and Linux, if the gate passed.
4. README prerequisites read-through.

## Performance Considerations

- Stub-gated compiles stop waiting for the Vite build (about 16 s on a
  frontend-change run, from PP-959's record). They wait only for an
  exchange in progress, a single syscall. The saving is real only when
  a stub-gated task would otherwise be ready while Vite runs. In the
  repo's records the job queue (`mise_jobs: 8`) started the stub after
  `build:frontend` had finished anyway: at 47.6 s on a warm no-op run
  where `build:frontend` was skipped at 3.1 s, and at 118 s on a cold
  run where it ended at 84 s. The work item's first Assumption allows
  that the saving can be zero, which is why Phase 6 drops the
  `wait_for` only once measurement shows full runs get faster.
- The cost moves to the exchange. It waits until no stub-gated task
  holds the lock, and the hold covers the whole command, including time
  queued on cargo's build-directory lock (22 s for `lint:server:check`
  on the warm record, up to 120 s on the cold one). `build:frontend`,
  and the tasks that depend on it, can then finish later than today:
  `test:unit:visualiser` and, through its `wait_for`, `test:unit:frontend`;
  the e2e lanes; `types:frontend:check`; the release builds. Cargo's own
  lock serialises the `cargo` lanes among these anyway, but not the
  e2e, `tsc` or Vitest lanes. `pup:check` re-checks its units on every
  run, so it is never entirely fresh.
- While it waits, `build:frontend` holds one of mise's job slots.
- `flock` gives a waiting exchange no priority, so stub-gated tasks that
  keep starting, from this or a concurrent `mise run`, can hold it off
  for as long as they overlap. In one run that set is finite, at most the
  seven tasks.
- The waiting line makes the delay visible in every run's output.
  `measure:build` does not yet count it as lock wait; teaching its
  timeline to read the line is a follow-up, not part of this plan.
- If the gate fails, a follow-up can narrow the shared hold, for example
  to the visualiser crate's compile only, and measure again. That is not
  part of this plan.

## Migration Notes

- A checkout with an existing `dist/` needs nothing: the first run
  exchanges it out. `dist.swap/` appears after the first run and is
  ignored everywhere.
- On a checkout whose filesystem cannot exchange, `build:frontend` now
  fails on its first run, with the prerequisite named in the error and in
  `tasks/README.md`.
- Rollback is reverting the phases in reverse order. Reverting Phase 6
  alone restores today's in-run ordering. After reverting Phase 5 and
  before reverting Phase 2, delete `cli/visualiser/frontend/dist.swap/`,
  so that jj and the source walkers never see it once its ignore rules
  are gone.

## References

- Original work item: `meta/work/PP-1011-stop-the-frontend-build-racing-the-dist-assert.md`
- Related codebase research: `meta/research/codebase/2026-12-14-PP-1011-let-compiles-run-alongside-the-frontend-build.md`
- PP-959 plan: `meta/plans/2026-11-30-PP-959-stop-rebuilding-unchanged-inputs.md`
- Lock precedent: `tasks/shared/locking.py`, `tasks/dev.py:35-37`
- Seam precedent: `tests/unit/tasks/shared/shared_fixtures/test_runs.py:133-137,305-317`
- Real-mise precedent: `tests/integration/tasks/test_mise_freshness.py`

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: Exchange directories through the C library's own call, via ctypes

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - two `os.rename` calls through a third name, which leaves a gap
  - a symlink flipped with `os.replace`, which `rust-embed` and Vite
    would then have to follow
  - a compiled extension or a helper binary
- **Why**: `renamex_np(RENAME_SWAP)` on macOS and
  `renameat2(RENAME_EXCHANGE)` on Linux swap two names in one step, so
  `dist/` never goes missing; `ctypes` reaches them with no new
  dependency or build step.
- **Cost**: platform-specific constants live in Python, and only macOS
  and Linux are served.
- **Enforced at**: `tasks/shared/directory_exchange.py` — `def of_this_platform(`
- **Pinned by**: `tests/unit/tasks/shared/test_directory_exchange.py::TestTheExchangeOfThisPlatform::test_each_directory_takes_the_others_place`

### D2: Read EINVAL, ENOTSUP and ENOSYS as an unsupported exchange

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - one error type for every failure, leaving the reader to decode the
    errno
  - probe for support up front, before the first exchange
- **Why**: those are the errnos a kernel, C library or filesystem gives
  when it lacks the exchange, and the person who meets one needs to hear
  that the checkout's environment is the problem, not the build; any
  other errno is an ordinary failure and is named as it is.
- **Cost**: a filesystem that refuses the exchange with some other errno
  is reported as an ordinary failure rather than as unsupported.
- **Enforced at**: `tasks/shared/directory_exchange.py` — `_UNSUPPORTED_ERRNOS = frozenset({errno.EINVAL, errno.ENOTSUP, errno.ENOSYS})`
- **Pinned by**: `tests/unit/tasks/shared/test_directory_exchange.py::TestAFailedExchange::test_an_errno_meaning_no_support_says_the_exchange_is_unsupported`

### D3: Report a missing C library or exchange call when exchanging, not when building the exchange

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - raise from `DirectoryExchange.of_this_platform()` as soon as the
    library or call is missing
  - fall back to a non-atomic swap where the call is missing
- **Why**: the exchange then fails in one place, with the same
  `atomic directory exchange is unsupported` phrase as an errno that
  means no support, naming the missing call or the loader's error; and
  building the exchange never fails on its own.
- **Cost**: a host that can never exchange learns so only when
  `build:frontend` reaches its exchange.
- **Enforced at**: `tasks/shared/directory_exchange.py` — `raise _unsupported(self.call.reason)`
- **Pinned by**: `tests/unit/tasks/shared/test_directory_exchange.py::TestAnExchangeTheCLibraryCannotOffer::test_a_c_library_lacking_the_call_says_the_exchange_is_unsupported`

### D4: Ignore the swap directory by exact name wherever `dist` is ignored

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - widen each rule to a glob such as `dist*`, which would also hide any
    future source whose name starts with `dist`
  - stage the next build outside the frontend directory, where the
    exchange could cross a filesystem boundary and fail with `EXDEV`
- **Why**: the exchange needs `dist.swap/` beside `dist/` on the same
  filesystem, and naming it exactly in every rule that names `dist`
  keeps it out of jj, Biome and the source walkers without hiding
  anything else.
- **Cost**: a new exact-name rule for `dist` must gain its `dist.swap`
  twin by hand; the tests pin the existing ones.
- **Enforced at**:
  - `cli/visualiser/frontend/.gitignore` — `dist.swap/`
  - `cli/visualiser/frontend/biome.jsonc` — `"!**/dist.swap",`
  - `tasks/shared/sources.py` — `    "dist.swap",`
- **Pinned by**:
  - `tests/unit/tasks/test_frontend_dist.py::test_the_built_spa_is_gitignored`
  - `tests/unit/tasks/test_frontend_dist.py::test_biome_skips_both_built_spa_directories`
  - `tests/unit/tasks/shared/test_sources.py::TestWalkFiles::test_prunes_the_swapped_out_frontend_bundle_at_its_real_depth`

### D5: Derive the swap directory from `dist` and delete both in the cold state

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - spell `dist.swap` as a second literal path beside `dist`
  - leave `dist.swap/` in place for cold runs, since the next build
    deletes it anyway
- **Why**: deriving the name from `FRONTEND_DIST_DIR` keeps the swap
  directory a sibling of `dist/` by construction; and a cold run should
  start with no frontend build output at all, so the measured
  `build:frontend` pays the whole cost of staging into an absent
  directory.
- **Cost**: each cold run moves one more directory through its trash.
- **Enforced at**:
  - `tasks/shared/paths.py` — `FRONTEND_DIST_SWAP_DIR = FRONTEND_DIST_DIR.with_name(`
  - `tasks/shared/build_measurement/locations.py` — `FRONTEND_DIST_SWAP_DIR.relative_to(REPO_ROOT),`
- **Pinned by**:
  - `tests/unit/tasks/shared/build_measurement/test_cache_states.py::test_each_state_names_what_it_touches_and_deletes`
  - `tests/unit/tasks/shared/build_measurement/test_workspace.py::TestPreparation::test_cold_deletes_the_target_and_the_frontend_install_and_build`

### D6: Check and write the placeholder through one handle on `dist/`

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - keep the check and the write by path, so a stub that races an
    exchange writes its placeholder into the freshly published `dist/`
  - retry the stub when it sees `dist/` change under it
- **Why**: a handle names the directory the stub opened, wherever it is
  renamed to, so a stub that loses a race with an exchange writes into
  the swapped-out tree and never over a real build.
- **Cost**: a stub whose `dist/` is removed under it fails with `ENOENT`
  and needs a rerun.
- **Enforced at**:
  - `tasks/shared/frontend_dist.py` — `live_handle = os.open(self.live, os.O_RDONLY | os.O_DIRECTORY)`
  - `tasks/shared/files.py` — `os.replace(tmp, name, src_dir_fd=directory, dst_dir_fd=directory)`
- **Pinned by**:
  - `tests/unit/tasks/shared/test_frontend_dist.py::TestThePlaceholder::test_one_racing_an_exchange_lands_in_the_swapped_out_tree`
  - `tests/unit/tasks/shared/test_files.py::TestAtomicWriteAt::test_the_file_lands_where_the_directory_now_is`

### D7: Reach the checkout's frontend dist through one module value that unit tests replace

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - patch each path constant a task reads, test by test
  - pass a `FrontendDist` into every task as a parameter, which invoke's
    task signatures would expose on the command line
- **Why**: every task reaches the value as `frontend_dist.FRONTEND_DIST`,
  so one autouse fixture moves it under `tmp_path` for every unit test,
  and no unit test can touch the checkout's `dist/` or its locks.
- **Cost**: tasks must import the module rather than the name, or the
  fixture misses them.
- **Enforced at**:
  - `tasks/shared/frontend_dist.py` — `FRONTEND_DIST = FrontendDist.of_checkout()`
  - `tasks/build.py` — `frontend_dist.FRONTEND_DIST.ensure_placeholder()`
  - `tests/unit/tasks/conftest.py` — `monkeypatch.setattr(frontend_dist, "FRONTEND_DIST", in_tmp)`
- **Pinned by**: `tests/unit/tasks/test_build.py::TestFrontendStub::test_it_leaves_a_placeholder_index_in_the_frontend_dist`

### D8: Wait for the frontend dist's locks through `flock` alone, with no fallback

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - reuse `workspace_lock`'s `mkdir` fallback, which cannot be shared, so
    every compile would exclude every other
  - poll a non-blocking lock in a sleep loop instead of blocking in
    `flock`
- **Why**: only `flock` gives a lock that many compiles share and one
  exchange takes exclusively, released by the kernel when its holder
  dies; and the errnos a filesystem without `flock` gives are reported
  as `UnsupportedFlockError`, naming the lock file and the prerequisite,
  so the person who meets one learns the checkout's filesystem is the
  problem.
- **Cost**: a checkout on a filesystem without `flock` cannot take these
  locks at all; any other `flock` failure propagates as it is.
- **Enforced at**: `tasks/shared/locking.py` — `_FLOCK_UNSUPPORTED_ERRNOS = frozenset(`
- **Pinned by**:
  - `tests/unit/tasks/shared/test_locking.py::TestBlockingFlockHolds::test_a_waiting_acquirer_says_so_once_and_proceeds_once_free`
  - `tests/unit/tasks/shared/test_locking.py::TestAFilesystemWithoutFlock::test_says_flock_is_unsupported_naming_the_lock_file_and_errno`

### D9: Keep the frontend dist's lock files under `.accelerator/tmp/build`

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - put them inside `cli/visualiser/frontend/`, beside `dist/`, where
    they would need ignore rules of their own and could be caught up in
    the exchange or a cold deletion
  - share `tasks/dev.py`'s `.accelerator/tmp/dev/` directory
- **Why**: a lock file must outlive every exchange and deletion of
  `dist/` and `dist.swap/`, so it lies outside both; `.accelerator/tmp/`
  already ignores everything in it, and a build-owned subdirectory keeps
  the build's locks apart from the dev server's.
- **Cost**: the locks live away from the directories they guard, so a
  reader finds them only through `FrontendDist`.
- **Enforced at**: `tasks/shared/paths.py` — `BUILD_LOCKS_DIR = REPO_ROOT / ".accelerator/tmp/build"`
- **Pinned by**: `tests/unit/tasks/shared/test_frontend_dist.py::TestTheCheckoutsFrontendDist::test_its_lock_files_lie_outside_its_directories_and_are_ignored`

### D10: Compile unlocked, with a warning, where `flock` is unsupported

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - fail every stub-gated task on a filesystem without `flock`
  - compile unlocked silently
- **Why**: a filesystem without `flock` cannot publish either, since
  `build:frontend` fails there on the same error, so no exchange can
  land under the compile; failing the compile too would block lint on
  such a checkout for no protection. The warning names the lock file and
  the errno, so the gap is visible. Any other failure to lock stops the
  compile, and the error is caught around taking the lock only, never
  around the compile.
- **Cost**: on such a filesystem, a compile is unprotected against an
  exchange made by some other means than `build:frontend`.
- **Enforced at**: `tasks/shared/frontend_dist.py` — `except UnsupportedFlockError as unsupported:`
- **Pinned by**:
  - `tests/unit/tasks/shared/test_frontend_dist.py::TestCompilingAgainstTheFrontendDist::test_a_filesystem_without_flock_compiles_unlocked_with_a_warning`
  - `tests/unit/tasks/shared/test_frontend_dist.py::TestCompilingAgainstTheFrontendDist::test_any_other_failure_to_lock_stops_the_compile`
  - `tests/unit/tasks/shared/test_frontend_dist.py::TestCompilingAgainstTheFrontendDist::test_a_failure_while_compiling_propagates_unchanged`

### D11: Hold the exchange lock shared for a stub-gated task's whole command

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - hold it around the visualiser crate's compile only, which `tasks/`
    cannot see inside a single `cargo` invocation
  - take it in each task's mise `run` line through a wrapper script
- **Why**: the `rust-embed` derive runs somewhere inside the command, so
  only a hold over the whole command is sure to cover it; and every
  stub-gated task, found from `mise.toml`'s `depends`, is pinned to hold
  it, so a new one cannot slip through. Exit codes are judged after the
  block, so findings are reported once the lock is released.
- **Cost**: the hold also covers time spent queued on cargo's
  build-directory lock and compiling other crates, so an exchange can
  wait far longer than the `rust-embed` read itself.
- **Enforced at**: `tasks/shared/frontend_dist.py` — `def held_for_compiling(`
- **Pinned by**:
  - `tests/unit/tasks/test_stub_gated_tasks_hold_the_exchange_lock.py::test_every_task_gated_on_the_dist_stub_is_one_that_holds_the_lock`
  - `tests/unit/tasks/test_stub_gated_tasks_hold_the_exchange_lock.py::test_a_stub_gated_task_holds_the_exchange_lock_while_its_command_runs`

### D12: Build into `dist.swap/` and exchange it with `dist/`, stamp included

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - keep building into `dist/` and only shorten the gap Vite's
    `emptyOutDir` leaves
  - build into a fresh temporary directory per run and discard the old
    `dist/` after the exchange
  - write the stamp into `dist/` after the exchange
- **Why**: the exchange swaps two whole trees in one step, so `dist/`
  always holds one complete build; staging beside `dist/` keeps both on
  one filesystem, and keeping the swapped-out tree as the next run's
  staging directory leaves the frontend directory only ever gaining
  `dist/` and `dist.swap/`. The stamp is written into the staged tree,
  dated to the build's start, so it arrives with the build it marks and
  never before it.
- **Cost**: the swapped-out build stays on disk until the next run
  discards it.
- **Enforced at**: `tasks/shared/frontend_dist.py` — `self.swap / STAMP_NAME, lambda: build_into(self.swap)`
- **Pinned by**:
  - `tests/unit/tasks/shared/test_frontend_dist.py::TestPublishing::test_each_run_exchanges_the_staged_build_into_dist_with_one_call`
  - `tests/unit/tasks/shared/test_frontend_dist.py::TestPublishing::test_a_reader_sees_one_whole_build_or_the_other_throughout`
  - `tests/unit/tasks/shared/test_frontend_dist.py::TestPublishing::test_the_frontend_gains_only_dist_and_its_swap_directory`
  - `tests/unit/tasks/shared/test_frontend_dist.py::TestPublishing::test_the_live_stamp_is_untouched_until_the_exchange`

### D13: Make `dist/` just before the exchange, and swap out whatever made it first

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - rename `dist.swap/` to `dist/` when there is no `dist/`, a second
    code path with its own race against the stub
  - check whether `dist/` exists before making it
- **Why**: one exchange then serves every run, first or not; and a
  `dist/` that the stub or anything else made first, seen as
  `FileExistsError`, is swapped out like any earlier build rather than
  overwritten.
- **Cost**: a first run leaves an empty `dist.swap/` behind.
- **Enforced at**: `tasks/shared/frontend_dist.py` — `def _ensure_live_exists(self, create_live: Callable[[Path], None]) -> bool:`
- **Pinned by**:
  - `tests/unit/tasks/shared/test_frontend_dist.py::TestPublishing::test_a_first_run_leaves_an_empty_swap_directory`
  - `tests/unit/tasks/shared/test_frontend_dist.py::TestPublishing::test_a_stub_making_dist_alongside_has_its_placeholder_swapped_out`
  - `tests/unit/tasks/shared/test_frontend_dist.py::TestPublishing::test_a_dist_another_creator_made_first_is_swapped_out`

### D14: On any failure after staging begins, discard the staged build and leave `dist/` as it was

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - keep the staged output for inspection after a failure
  - fall back to copying the build into `dist/` when the exchange fails
  - remove a `dist/` the run made whatever it then holds
- **Why**: a failed run must never leave `dist/` holding anything but a
  whole earlier build, or nothing where there was nothing, so mise's
  freshness check, judging the live stamp, reruns the build once a
  source changes. A `dist/` the run made is removed only while it is
  still empty, so a placeholder the stub wrote into it meanwhile
  survives without a check-then-act race. A run killed outright leaves
  only `dist.swap/`, which the next run discards first.
- **Cost**: a failed build's partial output is gone, so its only trace
  is the error it printed.
- **Enforced at**: `tasks/shared/frontend_dist.py` — `_LEFT_IN_PLACE = frozenset({errno.ENOTEMPTY, errno.EEXIST, errno.ENOENT})`
- **Pinned by**:
  - `tests/unit/tasks/shared/test_frontend_dist.py::TestAFailedPublish::test_a_failed_exchange_leaves_dist_as_it_was`
  - `tests/unit/tasks/shared/test_frontend_dist.py::TestAFailedPublish::test_a_failed_exchange_keeps_a_placeholder_written_into_its_dist`
  - `tests/unit/tasks/shared/test_frontend_dist.py::TestAFailedPublish::test_a_failed_build_step_leaves_dist_as_it_was`
  - `tests/unit/tasks/shared/test_frontend_dist.py::TestAFailedPublish::test_a_killed_build_leaves_dist_as_it_was_for_the_next_run`

### D15: Hold the exchange lock exclusively from making `dist/` through the exchange only, and say when it waits

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - hold it exclusively for the whole build, so every compile would wait
    for Vite
  - wait silently
  - give up after a timeout rather than wait
- **Why**: the derive that reads `dist/` must never see an exchange land
  under it, and the exchange is a single call, so holding the lock
  around that call, and the making of a missing `dist/` before it, keeps
  compiles from ever waiting for the build itself. A single line naming
  the lock file, printed only when the lock is not granted at once,
  makes a delay visible in every run's output.
- **Cost**: the exchange waits for every stub-gated task already holding
  the lock, for as long as its whole command runs, and gets no priority
  over compiles that start meanwhile.
- **Enforced at**: `tasks/shared/frontend_dist.py` — `self.exchange_lock, on_wait=self._announce_exchange_wait`
- **Pinned by**:
  - `tests/unit/tasks/shared/test_frontend_dist.py::TestTheExchangeLock::test_the_exchange_waits_for_compiles_holding_it_saying_so_once`
  - `tests/unit/tasks/shared/test_frontend_dist.py::TestTheExchangeLock::test_an_exchange_with_the_lock_free_says_nothing_of_waiting`
  - `tests/unit/tasks/shared/test_frontend_dist.py::TestTheExchangeLock::test_compiles_never_wait_for_the_build_itself`
  - `tests/unit/tasks/shared/test_frontend_dist.py::TestTheExchangeLock::test_it_is_held_from_making_dist_until_the_exchange_is_done`

### D16: Serialise publishes in one checkout through a second lock that no compile takes

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - take the exchange lock exclusively for the whole publish, which
    would make every compile wait for the build
  - a staging directory per run, so concurrent publishes never share
    one, at the cost of a frontend directory that gains a name per run
  - leave concurrent publishes unguarded, so one run's discard can
    delete another's staged build mid-way
- **Why**: two `build:frontend` runs in one checkout would otherwise
  share `dist.swap/`; holding the publish lock from discarding it until
  the exchange and any cleanup are done makes the second run wait for
  the first and then start from its result. It is always taken before
  the exchange lock and never while holding it, and no compile takes
  it, so no wait cycle can form and compiles never wait for it. Its
  wait is announced like the exchange lock's.
- **Cost**: a second run in the same checkout builds only once the first
  has finished, even when its sources differ.
- **Enforced at**: `tasks/shared/frontend_dist.py` — `self.publish_lock, on_wait=self._announce_publish_wait`
- **Pinned by**:
  - `tests/unit/tasks/shared/test_frontend_dist.py::TestThePublishLock::test_a_second_publish_waits_for_the_first_saying_so_once`
  - `tests/unit/tasks/shared/test_frontend_dist.py::TestThePublishLock::test_a_second_publish_waits_until_the_firsts_exchange_is_over`
  - `tests/unit/tasks/shared/test_frontend_dist.py::TestThePublishLock::test_compiles_go_ahead_while_it_is_held_for_the_build`
  - `tests/unit/tasks/shared/test_frontend_dist.py::TestThePublishLock::test_it_is_released_after_a_failed_build_step`

### D17: Point Vite at `dist.swap/` from the command line, leaving `vite.config.ts` alone

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - set `build.outDir` to `dist.swap` in `vite.config.ts`, so a bare
    `vite build` outside `tasks/` would no longer refresh `dist/`
  - run `vite build` directly, skipping `package.json`'s `tsc -b`
- **Why**: `npm run build -- --outDir <swap>` reaches `vite build` only,
  since the script is `tsc -b && vite build`; `vite.config.ts` stays a
  plain `build:frontend` source, and Vite empties an `outDir` inside its
  root as it does `dist/` today.
- **Cost**: the staging directory is known only to `tasks/`, so a
  `vite build` run by hand still writes straight into `dist/`.
- **Enforced at**: `tasks/build.py` — `f"npm --prefix {FRONTEND} run build -- --outDir {swap}"`
- **Pinned by**: `tests/unit/tasks/test_build.py::TestFrontendBuild::test_vite_builds_into_the_swap_directory`

### D18: Keep the stub's `wait_for` on `build:frontend`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - drop it, the candidate Phase 6 measures
  - take the candidate cold and warm sets before deciding, as the
    gate's full procedure would
- **Why**: in every baseline run the stub, once the `wait_for` released
  it, still waited 30 to 59 s (warm) or 35 to 46 s (cold) for one of
  mise's eight job slots, and the stub-gated tasks waited 11 s or more
  for a slot after the stub had finished. On a warm frontend-change
  run, where Rust is fresh and the wait would bite if it ever did, they
  were done 115 to 225 s before the run ended on `test:unit:cli` and
  `test:unit:frontend`, so the drop could move the wall clock only by
  noise, far short of a candidate median below the baseline's fastest
  226.9 s. The user had decided in advance to stop the gate there.
  Timing cannot rule out that a stub eligible at once would reorder
  mise's queue, but what it unblocks is off the critical path.
- **Cost**: inside one run, the stub-gated compiles stay ordered after
  the Vite build, so a future task graph in which they reach the
  critical path would pay for it until this is measured again.
- **Enforced at**: `mise.toml` — `[tasks."build:frontend:stub"]`
- **Pinned by**: `tests/unit/tasks/test_mise.py::test_a_task_sharing_files_with_build_frontend_waits_for_it`
