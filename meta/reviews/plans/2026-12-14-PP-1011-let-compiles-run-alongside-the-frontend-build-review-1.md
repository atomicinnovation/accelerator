---
type: "plan-review"
id: "2026-12-14-PP-1011-let-compiles-run-alongside-the-frontend-build-review-1"
title: "Plan Review: Let compiles run alongside the frontend build Implementation Plan"
date: "2026-12-14T16:30:19+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-14-PP-1011-let-compiles-run-alongside-the-frontend-build"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "portability", "safety", "performance", "standards"]
review_number: 1
review_pass: 3
tags: ["build-system", "frontend", "reliability"]
last_updated: "2026-12-14T17:24:09+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Let compiles run alongside the frontend build Implementation Plan

**Verdict:** REVISE

The plan models the domain well. One `FrontendDist` value publishes, stubs
and guards compiles; the ctypes exchange sits behind its own primitive with
injectable seams; and the phases put the `wait_for` drop last, so every
intermediate state keeps today's ordering. Every lens confirmed the core
interleavings are sound and the ctypes constants and errno handling are
right. The gaps are at the edges. Two concurrent `build:frontend` runs share
`dist.swap/` unlocked. The plan's own performance claims are not backed by
the repo's measurement records. `FRONTEND_DIST` names two things. The lock's
failure handling is uneven. A few test details would flake or leave clauses
unpinned.

### Cross-Cutting Themes

- **Concurrent publishers share `dist.swap/`** (flagged by: safety,
  correctness, architecture). `publish` deletes and builds into the fixed
  `dist.swap/` outside any lock. A second `mise run`'s `build:frontend` can
  tear the staged tree and leave a broken `dist/` with a fresh stamp that
  mise keeps skipping. The hazard exists today too, since two Vite builds
  into `dist/` tear it, but the plan leaves it unstated.
- **`FRONTEND_DIST` names both a `Path` and the domain value** (flagged
  by: code-quality, architecture, standards).
- **The lock's failure handling is uneven** (flagged by: code-quality,
  portability, correctness, architecture). The reader falls back to
  running unlocked on any `OSError` and says nothing. The writer lets a
  raw `flock` error escape and skips the cleanup of the staged output.
  `locking.py`'s docstring goes stale.
- **The exclusive wait is silent and has no bound** (flagged by: safety,
  architecture, performance). A deliberate wait looks like a hang, and
  `measure:build` cannot see it.
- **Other `rust-embed` readers in `tasks/` take no lock** (flagged by:
  safety, architecture, correctness). `build:server:release`,
  `build:server:cross-compile` and `test:unit:visualiser` are unprotected
  across concurrent runs, and the plan does not say so.
- **Patch points and hermeticity of the lock tests** (flagged by:
  code-quality, test-coverage, correctness). If the singleton is imported
  by name, each module needs its own patch. The existing unit tests would
  start taking the real repository lock.
- **The lock file's location** (flagged by: architecture, standards). It
  sits at the root of `.accelerator/tmp/` instead of in a
  build-owned subdirectory.

### Tradeoff Analysis

- **Performance vs the agreed lock scope**: the performance lens argues
  that holding the shared lock for each stub-gated task's whole command
  can delay `build:frontend`'s dependants by minutes on cold runs. It
  proposes narrowing the hold or gating Phase 6 on measurement. Both the
  whole-command hold (Requirement 11) and the `wait_for` drop
  (Requirement 3) are settled decisions, and the work item's Assumptions
  already accept the delay and a possibly zero saving. Recommendation:
  correct the plan's inaccurate claims and record a before/after
  full-run measurement in Phase 6's hand checks, without reopening the
  design.

### Findings

#### Critical

- 🔴 **Performance**: Whole-command shared hold can delay `build:frontend`'s
  dependants by minutes and lengthen the full run
  **Location**: Performance Considerations; Phase 4; Phase 6
  Each stub-gated task holds the shared lock for its whole cargo command,
  including cargo build-directory lock waits (22 s warm, up to 120 s cold in
  the repo's records). The exchange, and `test:unit:visualiser` →
  `test:unit:frontend`, `test:e2e:visualiser` and `types:frontend:check`,
  wait behind it.

#### Major

- 🟡 **Safety / Correctness / Architecture**: Concurrent `build:frontend`
  runs share `dist.swap/` without mutual exclusion and can publish a broken
  tree that mise treats as fresh
  **Location**: Phase 5, Section 4 (`FrontendDist.publish`)
  B's `rmtree` or Vite writes land in A's staged tree, or follow
  `dist.swap/` into the swapped-out tree after A exchanges. B then
  exchanges a stale or mixed tree back with a fresh stamp.
- 🟡 **Performance**: The ~16 s saving assumes the `wait_for` is what holds
  back stub-gated tasks; the records say the job queue is
  **Location**: Performance Considerations; Overview
  In the warm record the stub started at 47.6 s even though
  `build:frontend` was skipped at 3.1 s. In the cold record it started at
  118 s, though `build:frontend` ended at 84 s.
- 🟡 **Code Quality / Standards / Architecture**: `FRONTEND_DIST` names both
  a `Path` and the `FrontendDist` instance
  **Location**: Phase 2 §2, Phase 3 §2
  `tasks/build.py` needs both, and the repo imports paths by name.
- 🟡 **Standards**: `DirectoryExchangeUnsupported` breaks the enforced
  `...Error` suffix (ruff N818)
  **Location**: Phase 1 §2
  `build-system:check` would fail.
- 🟡 **Code Quality**: Reader lock silently runs unlocked on any `OSError`
  from entry
  **Location**: Phase 4 §2 (`held_for_compiling`)
  It also swallows `EACCES` and `EROFS` from `mkdir` and `open`, which
  the stated reason does not cover.
- 🟡 **Correctness**: The stamp-not-later-than-every-file assertion will
  flake on Linux's coarse file timestamps
  **Location**: Phase 5 §2 (Stamp, R5)
  File mtimes come from the coarse clock and can lag `time.time()`.

#### Minor

- 🔵 **Correctness / Portability / Architecture**: Failures acquiring the
  lock or creating `dist/` skip the staged-output cleanup, and the
  writer's `flock` error names no prerequisite
  **Location**: Phase 5 §4
- 🔵 **Safety / Architecture**: The exclusive wait has no bound and prints
  nothing
  **Location**: Phase 5 §4
- 🔵 **Safety / Architecture / Correctness**: Non-stub-gated `rust-embed`
  readers in `tasks/` take no lock across concurrent runs
  **Location**: Phase 4 §2; What We're NOT Doing
- 🔵 **Code Quality**: `publish` repeats cleanup, uses an undefined
  `Exchange`, and blurs the naming of `make_live`
  **Location**: Phase 5 §4
- 🔵 **Code Quality / Correctness / Test Coverage**: A module-level
  singleton imported by name forces patching in each module; existing
  tests would take the real lock
  **Location**: Phase 4 §1, Phase 5 §2
- 🔵 **Code Quality / Standards / Architecture**: `held_flock`'s flag
  argument makes `locking.py`'s docstring false and leaves the module
  with two failure contracts
  **Location**: Phase 4 §2
- 🔵 **Code Quality**: `FakeViteBuild` collects test-specific switches and
  assertions
  **Location**: Phase 5 §1
- 🔵 **Standards**: Type aliases and annotations in the sketches depart from
  the module style
  **Location**: Phases 1, 3, 5
- 🔵 **Standards**: The stub-gated and real-build task sets get second,
  parallel pins
  **Location**: Phase 4 §1, Phase 6 §1
- 🔵 **Standards / Architecture**: The lock file sits at the root of
  `.accelerator/tmp/`
  **Location**: Phase 3 §2
- 🔵 **Test Coverage**: No test pins `dist/` creation or the
  failed-exchange cleanup inside the exclusive lock
  **Location**: Phase 5 §2
- 🔵 **Test Coverage**: The `build:frontend:stub` task's wiring has no test
  **Location**: Phase 3
- 🔵 **Test Coverage**: The exchange spy and the missing-symbol test
  bypass the libc binding layer
  **Location**: Phase 1 §1, Phase 5
- 🔵 **Test Coverage**: The hand-written task-to-callable table is not
  checked against `mise.toml`'s `run` line
  **Location**: Phase 4 §1
- 🔵 **Test Coverage**: The failure variant and the `OSError` fallback are
  under-specified
  **Location**: Phase 4 §1
- 🔵 **Test Coverage**: Thread and event handshakes need bounded waits
  **Location**: Phase 5
- 🔵 **Test Coverage**: The SIGKILL test leaves out its precondition and
  the stamp-mtime check
  **Location**: Phase 5 §2
- 🔵 **Correctness**: `atomic_write_at`'s error path can hide the original
  failure, and its open and write semantics are unstated
  **Location**: Phase 3 §2
- 🔵 **Portability**: Only a missing symbol counts as unsupported; a
  failure to load libc does not
  **Location**: Phase 1
- 🔵 **Portability**: Overlayfs lower-layer directories return `EXDEV`,
  and nothing names that case
  **Location**: Phase 5 README
- 🔵 **Portability**: The prerequisites stress libc, but the kernel and
  filesystem decide support
  **Location**: Phase 5 README
- 🔵 **Performance**: A blocked exchange holds one of mise's job slots
  while doing nothing
  **Location**: Phase 5

#### Suggestions

- 🔵 **Architecture**: The lock policy is a parallel registry spread across
  seven call sites
- 🔵 **Code Quality**: `DirectoryExchange` errors are built inconsistently
- 🔵 **Test Coverage**: The stub race test proves the write goes through
  the handle, but not the check
- 🔵 **Safety**: Nothing checks the `swap` path before it is
  `rmtree`'d
- 🔵 **Portability**: The macOS lock check relies on `lsof` showing
  `flock` state
- 🔵 **Performance**: The exchange wait is invisible to `measure:build`
- 🔵 **Standards**: Two `test_frontend_dist.py` files with different
  subjects

### Strengths

- ✅ One cohesive `FrontendDist` value (publish, ensure_placeholder,
  held_for_compiling), named in the work item's vocabulary, with the OS
  primitive behind its own `DirectoryExchange`.
- ✅ The seams are injected parameters (`write=`, `exchange=`,
  `make_live=`, `call`), following the `FixtureRuns.open(link=…)`
  precedent.
- ✅ The exclusive hold covers only making `dist/`, the exchange and the
  cleanup, and Vite runs outside it. No lock cycle can form inside a run
  or across runs.
- ✅ The stub's single directory handle closes the clobber race. Every
  interleaving leaves either the new output or the placeholder.
- ✅ `_remove_if_empty` relies on `rmdir`'s own `ENOTEMPTY`, with no
  check-then-act race.
- ✅ The ctypes constants, `use_errno` and errno classification are
  correct on both platforms, and the real-exchange tests run on both CI
  legs with no skip.
- ✅ The stamp travels inside the staged tree through an unchanged
  `stamped_build`, so failed and killed runs leave the live stamp of a
  whole earlier build.
- ✅ The phase order keeps every intermediate state on today's ordering,
  and the fitness test ties the lock holders to the stub dependants.
- ✅ A source-hashed fake build and an inode check plus a wrapped call
  make the R1/R2 tests able to fail.

### Recommended Changes

1. **State the single-writer boundary, or serialise whole publishes**
   (addresses: concurrent publishers). At minimum, name it in What We're
   NOT Doing and in the README. A separate exclusive publish lock would
   close it without touching Requirement 11.
2. **Correct the performance claims and measure before and after**
   (addresses: performance critical and major, job slot). Say that
   `pup:check` re-checks every run, that cargo's lock does not cover the
   e2e, tsc and Vitest lanes, and that mise's job queue may already start
   the stub-gated tasks after Vite. Add a before/after full `mise run`
   timing on a frontend-change run to Phase 6's hand checks.
3. **Rename the path constants** to `FRONTEND_DIST_DIR` and
   `FRONTEND_DIST_LOCK`, and derive the swap path from `live` (addresses:
   the `FRONTEND_DIST` collision, the unchecked `swap` path).
4. **Rename the exception to `UnsupportedDirectoryExchangeError`**, use
   PEP 695 `type` aliases and define `Exchange`/`WriteAt` (addresses:
   N818, type aliases).
5. **Rework the lock helpers**: `held_shared_flock` and
   `held_exclusive_flock(on_wait=…)`, a docstring update, a reader
   fallback only for the unsupported-`flock` errnos with a warning, and
   a writer that announces its wait (addresses: lock failure handling,
   silent wait, docstring).
6. **Put everything after the build step inside one cleanup** in
   `publish`, and extract `_discard_staged_output` and
   `_ensure_live_exists` (addresses: skipped cleanup, `publish`
   readability).
7. **Make the singleton patchable at one point** through module-qualified
   access plus an autouse fixture (addresses: patch points,
   hermeticity).
8. **Tighten the tests**: the lock held during `dist/` creation and
   released after a failed exchange, a stub wiring test, an injectable
   `libc`, the `run` line checked, both failure variants, bounded waits,
   the SIGKILL precondition, a fake build that waits past one coarse
   tick, and one generic hook on `FakeViteBuild` (addresses: test-coverage
   findings, stamp flake).
9. **Expand the README prerequisites**: kernel 3.15+, the named
   filesystems, overlayfs lower layers and the distros the libc floor
   drops (addresses: portability findings).

## Per-Lens Results

### Architecture

**Summary**: Structurally sound. A cohesive `FrontendDist`, a separate
`DirectoryExchange` strategy, safe phase order and no lock cycle. The gaps:
an unstated single-writer assumption, a reader set that follows the stub
dependency rather than "compiles embed-dist", a lock policy spread across
call sites, and a silent, unbounded exclusive wait.

**Strengths**: the primitive is separate from the domain; `publish`
injects the build step, exchange and creation; the lock scope fits the
force it answers; the phase order allows rollback; the freshness contract
is moved, not rewritten; a fitness test ties holders to stub dependants;
the trade-offs are named.

**Findings**:
- minor (medium), Phase 5 §4. Single-writer assumption on `dist.swap/`
  is unstated. Name it, or serialise publishes with a separate lock.
- minor (medium), Phase 4. The reader set follows the stub dependency,
  so `build:server:release`, `build:server:cross-compile` and
  `test:unit:visualiser` are unprotected across runs. List them or wrap
  them.
- suggestion (high), Phase 4. The lock policy is a parallel registry.
  Derive callables from `run` strings and consider a decorator.
- minor (medium), Phase 5 §4. The exclusive acquisition blocks
  indefinitely with no diagnostic. Try `LOCK_NB` first and print on
  refusal.
- minor (high), Phases 2/3. `FRONTEND_DIST` names two things. Rename the
  paths.
- minor (medium), Phase 4 §2. The flock-unavailable policy is split
  between layers, and the writer's error names no prerequisite. Update
  the docstring and translate the writer's error.
- suggestion (medium), Phase 3 §2. The lock file belongs in a
  build-owned subdirectory of `.accelerator/tmp/`.

### Code Quality

**Summary**: The domain naming is clear and the seams are injected. Risks:
the `FRONTEND_DIST` collision, the silent `OSError` bypass, and readability
in `publish` and `locking.py`.

**Strengths**: the domain model fits; the primitive is separate from the
policy and its errors are typed; the seams make the race and errno paths
testable; `_remove_if_empty` suppresses only specific errnos; a
table-driven drift test; no comments in the sketches.

**Findings**:
- major (high), Phases 2/3. `FRONTEND_DIST` names a `Path` and the
  instance. Rename the paths to `*_DIR`/`*_FILE`.
- major (medium), Phase 4 §2. The reader runs unlocked on any `OSError`.
  Narrow it to the unsupported-`flock` errnos and warn.
- minor (high), Phase 5 §4. `rmtree` is repeated three times, `Exchange`
  is undefined, and `_make_live(make_live)` blurs which creates `dist/`.
  Extract the helpers and rename.
- minor (medium), Phases 4/5. A singleton imported by name forces
  patching in each module. Pick one patch point.
- minor (high), Phase 4 §2. `held_flock`'s boolean flag, and the module
  docstring goes stale. Use two intention-revealing context managers.
- minor (medium), Phase 5 §1. `FakeViteBuild` collects switches and
  assertions. Use one generic hook and a named `FakeBuildFailed`.
- suggestion (low), Phase 1 §2. The three errors are built in different
  shapes. Route them through one factory.

### Test Coverage

**Summary**: Nearly every automated criterion maps to a named, test-first
case built on behaviour-level seams. Gaps: clauses no mutation would fail
(the lock around creation and cleanup, the stub wiring, libc binding),
plus isolation and hang safety.

**Strengths**: requirement-cited tests; the spy, inode and fresh-handle
reader together rule out non-atomic swaps; a source-hashed fake; thorough
failure paths; the set-equality fitness test; real-mise freshness in the
right lane; test-first phases.

**Findings**:
- minor (high), Phase 5 §2. Nothing pins `dist/` creation or the failed
  cleanup inside the exclusive lock. Probe from the `make_live` seam and
  after a failure.
- minor (high), Phase 3. The `frontend_stub` task's wiring is untested.
  Add a `test_build.py` test.
- minor (medium), Phases 1/5. The spy and the missing-symbol test bypass
  the libc binding. Inject `libc`.
- minor (medium), Phase 4 §1. The table is not checked against
  `mise.toml`'s `run`. Follow the `_PYTEST_LANES` precedent.
- minor (medium), Phase 4 §1. The failure variant and the `OSError`
  fallback are under-specified. Parametrise both failure kinds, name a
  seam, and test that a body `OSError` propagates.
- minor (medium), Phase 4 §2. Existing tests would take the real
  repository lock. Add an autouse fixture.
- minor (medium), Phase 5. Handshakes need bounded waits and one shared
  timeout.
- minor (medium), Phase 5 §2. The SIGKILL test needs a prior run, a
  source change and a stamp-mtime snapshot.
- suggestion (low), Phase 3 §1. The race test exchanges only after the
  open. Add a check-ordering case, or record it as review-only.

### Correctness

**Summary**: The core design holds. No interleaving leaves a stub-gated
compile without `index.html` or lets the stub clobber a real build. The
ctypes details are right. One real gap: concurrent publishers share
`dist.swap/`. Smaller: a flaky mtime assertion, an over-broad fallback,
error paths, patch targets.

**Strengths**: the exclusive scope means no in-run cycle; the single
handle covers every interleaving; `rmdir` relies on `ENOTEMPTY`; the
ctypes constants and errno are correct; the stamp travels with the tree;
the lock cannot be inherited by children.

**Findings**:
- major (medium), Phase 5 §4. Concurrent publishers can leave a stale
  `dist/` with a fresh stamp. Use a second exclusive publish lock.
- major (medium), Phase 5 §2. The stamp mtime assertion flakes on coarse
  Linux timestamps. Have the fake sleep past one tick.
- minor (medium), Phase 4 §2. The fallback catches every `OSError` on
  entry. Fall back only on the unsupported `flock` errnos.
- minor (medium), Phase 4 §1. One patch does not reach names imported by
  each module. Patch per module or use module access.
- minor (medium), Phase 3 §2. `atomic_write_at`'s cleanup can mask the
  original error. Use `O_TRUNC`, `fdopen` and close, and a cleanup that
  suppresses `FileNotFoundError`.
- minor (medium), Phase 5 §4. Failures in lock acquisition and
  `make_live` skip the cleanup. Wrap everything after the build.
- minor (low), Phase 4. Tasks that depend on `build:frontend` expand
  `rust-embed` unlocked. Wrap them or list them.

### Portability

**Summary**: The macOS/Linux split is handled well, through the
`platform.system()` idiom, `errno`-module codes and `dir_fd` calls that
work on both, and both CI legs run the real exchange. The gaps are at
the edges: uneven lock failure handling, the libc load, overlayfs `EXDEV`,
and a libc-only prerequisite framing.

**Strengths**: correct per-OS constants; errno by name; no skip
condition; `dir_fd` is supported on both; the lock is scoped to the
workspace; the dropped environments are named deliberately.

**Findings**:
- minor (medium), Phases 4/5. The writer's `flock` failure skips the
  prerequisite message and the cleanup, and an `ImportError` of `fcntl`
  is uncaught.
- minor (medium), Phase 1. A `CDLL(None)` failure is not classed as
  unsupported.
- minor (medium), Phase 5 README. Overlayfs lower-layer `EXDEV` is not
  named.
- minor (medium), Phase 5 README and Phase 1. The kernel (3.15+) and
  filesystem decide support. Name the filesystems and the dropped
  distros, and check the musl floor.
- suggestion (low), Phase 4 manual. `lsof` on macOS does not show
  `flock`. Use a Python `LOCK_NB` probe.

### Safety

**Summary**: Deletion is sound within one run. The gap: nothing
serialises two `build:frontend` runs. Smaller: an unbounded silent wait,
and the other `rust-embed` readers across runs.

**Strengths**: `dist/` is never removed recursively; an interrupt after a
successful exchange is safe; the stamp travels with the tree; there are
no stale locks; there is no deadlock; the build fails loudly where
unsupported; the ignores land before the first write.

**Findings**:
- major (medium), Phase 5 §4. Concurrent runs share `dist.swap/`. Use a
  second exclusive publish lock and a threaded test.
- minor (medium), Phase 5 §4. The exclusive wait is unbounded and
  silent. Try non-blocking first and print.
- minor (medium), Phase 4 §2. Non-stub-gated readers can embed a mixed
  tree across runs. Wrap them or list them.
- suggestion (low), Phases 3/5. Nothing validates `swap` before
  `rmtree`. Add a `__post_init__` check.

### Performance

**Summary**: The publish path itself is cheap. The headline goal is not
backed by the repo's records. The job queue, not the `wait_for`, holds
back the stub-gated tasks, and the whole-command hold can delay the
exchange and its dependants by minutes on cold runs. No measured gate
comes before Phase 6.

**Strengths**: the exclusive hold covers one O(1) syscall; there are no
stale locks; the stub adds no I/O; the trade-offs are named honestly.

**Findings**:
- critical (medium), Performance Considerations, Phases 4/6. The
  whole-command hold can delay dependants by minutes. Gate Phase 6 on a
  before/after measurement, or narrow the hold.
- major (high), Performance Considerations. The 16 s saving is unlikely
  given the job queue. Measure the full default run before and after.
- minor (medium), Phase 5. A blocked exchange holds a mise job slot.
- suggestion (high), Phase 6. The exchange wait is invisible to
  `measure:build`. Print a line, and teach the timeline to read it.

### Standards

**Summary**: The plan mostly follows conventions: mirrored test
placement, `tests/support/`, `atomic_write_at` beside its sibling,
`platform.system()`, updated descriptions and README sections. Two
concrete deviations: N818, and `FRONTEND_DIST` meaning two things.

**Strengths**: mirrored layout; a shared fake in `tests/support/`;
consistent vocabulary; injected seams; the `tb.*` patch precedent;
sentence-style test names; no comments; descriptions updated.

**Findings**:
- major (high), Phase 1 §2. `DirectoryExchangeUnsupported` violates N818.
  Rename it to `UnsupportedDirectoryExchangeError`.
- major (high), Phases 2/3. `FRONTEND_DIST` names two things. Use
  `FRONTEND_DIST_DIR` and similar for the paths.
- minor (high), Phases 1/3/5. Use PEP 695 `type` aliases and an
  unquoted self-annotation, and define `Exchange` and `WriteAt`.
- minor (high), Phases 4/6. Parallel pins of the task sets. Extend the
  existing lists.
- minor (medium), Phase 4 §2. `locking.py`'s contract goes stale.
- minor (medium), Phase 3 §2. Put the lock in a build-owned
  subdirectory.
- suggestion (medium), Phases 3/4. Two `test_frontend_dist.py` files.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-14T17:17:01+00:00

**Verdict:** COMMENT

Between the passes the user decided two findings. The concurrent
publishers get a second, exclusive publish lock (new Requirement 12).
The `wait_for` drop in Phase 6 is gated on measured cold and warm full
runs getting faster (Requirement 3 made conditional).

### Previously Identified Issues
- 🔴 **Performance**: Whole-command shared hold can delay dependants by
  minutes — Resolved. Phase 6 drops the `wait_for` only on a measured
  gain; the hold itself is settled.
- 🟡 **Performance**: The ~16 s saving is unlikely given the job queue —
  Resolved. The plan cites the records and says the saving can be zero.
- 🟡 **Safety / Correctness / Architecture**: Concurrent publishers share
  `dist.swap/` — Resolved by the publish lock.
- 🟡 **Code Quality / Standards / Architecture**: `FRONTEND_DIST` names
  two things — Resolved.
- 🟡 **Standards**: N818 exception name — Resolved.
- 🟡 **Code Quality**: Silent unlocked fallback on any `OSError` —
  Resolved.
- 🟡 **Correctness**: Stamp mtime flake — Resolved (20 ms wait in the
  fake build).
- 🔵 Minor and suggestion findings: all resolved, except as noted below.
  - Partly resolved: the stub-gated and real-build pins are still
    listed twice (standards).
  - Still present: the race test does not prove the stub's check goes
    through its handle (test-coverage suggestion).
  - Partly resolved: the exchange wait is not counted by
    `measure:build` (deferred as a follow-up).

### New Issues Introduced
- 🟡 **Performance**: The gate does not require every timed run to
  succeed, so a failed, shortened candidate run could pass it.
- 🔵 **Architecture / Safety**: The publish-lock wait is silent.
- 🔵 **Test Coverage / Correctness**: The autouse fixture shadows the
  real `FRONTEND_DIST` that two tests pin.
- 🔵 **Test Coverage / Correctness**: The R12 test's ordering assertion
  races the thread's return, and the publish lock's span through the
  exchange and its cleanup is unpinned.
- 🔵 **Test Coverage / Standards**: The real-output `depends` pins sit
  inside the step Phase 6 reverts.
- 🔵 **Test Coverage / Code Quality / Portability**: The
  unsupported-`flock` errno set is duplicated and only partly exercised;
  `fcntl` would be imported at module level.
- 🔵 **Code Quality / Standards**: `TakeExclusiveLock` cannot be a plain
  alias; the names `take_lock`, `_exclusively` and `live` blur meaning;
  `_LOCK_FILE` suffix; the test file is named for the "dist lock";
  `atomic_write_at`'s tests are outside `test_files.py`; R-tags could
  leak into test code.
- 🔵 **Performance**: The warm leg lacks controls; Phases 1 to 5 have
  no regression check against earlier records; a failed-gate report
  lacks the exchange wait.
- 🔵 **Test Coverage**: The fake build's source-hash timing is
  unspecified.
- 🔵 **Architecture**: The e2e lanes are unnamed runtime readers.
- 🔵 **Portability**: The load-failure message, the musl floor via the
  provisioned Python, WSL drvfs and per-filesystem kernel floors.
- 🔵 **Correctness**: Incomparable cold records should void the pair,
  not fail the gate. The stub can hit `ENOENT` if `dist/` is removed
  under it.

### Assessment
One major and a set of minors, below the REVISE threshold. All were
fixed after this pass except the following:
- The `_NEEDS_DIST_STUB` duplication was kept.
- The stub race test's check ordering is enforced by review only.
- The cleanup's place inside the exchange lock is pinned by review only.
- `EOPNOTSUPP` was not added to the exchange's unsupported set, which
  Requirement 4 enumerates.
- The stub's `ENOENT` edge case is documented and accepted.
- An early stop when the baseline shows the `wait_for` never bound was
  not added, because the user specified before-and-after measurement.

## Re-Review (Pass 3) — 2026-12-14T17:24:09+00:00

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Performance**: The gate counted failed runs — Resolved. Every
  timed run must succeed, and differing conditions void the pair.
- 🔵 All pass-2 minor findings — Resolved. These covered the
  publish-lock announcement, `FrontendDist.of_checkout()`, the R12
  assertions, the moved `depends` pins, the typed
  `UnsupportedFlockError`, the `TakeLock` protocol, the lazy `fcntl`
  import, renames, the fake build's hash timing, the e2e readers, the
  README prerequisites and the warm-leg controls.

### New Issues Introduced
All minor, and all fixed after this pass:
- 🔵 **Code Quality / Portability / Architecture / Test Coverage /
  Correctness**: Phase 5's failed-exchange test still used
  `call=None`. It now uses a stand-in C library through `load_libc`.
- 🔵 **Correctness**: The errno tests named a `flock` seam that no
  signature had. A `flock=` keyword was added to both holds.
- 🔵 **Test Coverage**: The waiting-line checks relied on a fixed sleep.
  The line is now the handshake. The R11 wait test also asserts the new
  output.
- 🔵 **Performance**: The warm logs had no timestamps; they are now
  stamped as `measure:build`'s are. `contains_failure` is checked per
  run. The Phases 1 to 5 reference falls back to a re-measure from the
  commit before Phase 1.
- 🔵 **Standards**: The stub's `mise.toml` description and the retained
  pin's message are now corrected in Phase 5. Calls that ruff's `PTH`
  rules would flag now go through `Path`.
- 🔵 **Safety**: Rollback now deletes `dist.swap/` before the ignore
  rules are reverted.

### Assessment
Every lens reports the plan ready to implement, with no critical or
major findings. The minors above are fixed. The items noted in the pass-2
Assessment remain deliberately not acted on.
