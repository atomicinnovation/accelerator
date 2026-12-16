---
type: "work-item"
id: "PP-1011"
external_id: "PP-1011"
aliases: ["draft-4h880w"]
title: "Let compiles run alongside the frontend build"
date: "2026-11-29T23:49:13+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "done"
kind: "task"
priority: "medium"
parent: "work-item:PP-953"
blocked_by: ["work-item:PP-959"]
relates_to: ["work-item:PP-958", "work-item:PP-960", "work-item:PP-962"]
source: "codebase-research:2026-10-28-full-build-duration-contention-and-slowness"
tags: ["build-system", "frontend", "reliability"]
last_updated: "2026-12-15T11:18:36+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1011: Let compiles run alongside the frontend build

**Kind**: Task
**Status**: Done
**Priority**: Medium
**Author**: Toby Clemson

## Summary

On a run with a frontend change, every stub-gated compile (the clippy,
cargo-pup and integration-test compiles listed in Technical Notes) now
waits for the Vite build, about 16 s. PP-959 made the stub wait for
`build:frontend` because a real build empties `dist/` before writing
the new one. This item has the build write beside `dist/` and swap the
result in atomically, so `dist/index.html` never goes missing and the
wait can go. A shared lock keeps the swap itself from landing while a
stub-gated compile is reading `dist/`; the Vite build runs outside it.
The wait is dropped only if measured full runs get faster without it.
If they do, that gives back the wait inside a run. Either way the swap
protects readers outside the run, such as rust-analyzer's `build.rs`
assert or a second `mise run`, which no task ordering can reach. In exchange, frontend builds are no
longer supported on filesystems that cannot swap atomically (see
Assumptions). Measured, the wait never held the compiles back: mise's
job queue started them well after the Vite build had finished, so the
`wait_for` stays (see Verification Results).

## Context

In this item, `dist/`, `src/` and the swap directory are relative to
`cli/visualiser/frontend/`. Every other path is relative to the
repository root.

This item serves PP-953, which speeds up the full build without
weakening any check.

The visualiser's `embed-dist` feature is on by default. Its `build.rs`
asserts that `dist/index.html` exists. The crate's `rust-embed` derive
walks `dist/` and reads every file in it, by path, whenever the crate
compiles, in every profile: the debug builds, which cover clippy and
pup, compile the embedding code out but still run the walk and the
reads. A release build embeds what it read and watches `dist/`; a
debug build serves `dist/` from disk at runtime. A file that vanishes
between the walk listing it and the read panics the compile with "File
should be readable".

Stub-gated compiles depend on `build:frontend:stub`, not on
`build:frontend`. The stub writes a placeholder `dist/index.html` only
when none exists.

Vite's default `emptyOutDir` deletes the contents of `dist/` when a build
starts. Until Vite writes the new `index.html`, the assert fails for any
compile that checks it. This item calls that window the gap, and calls
any process that checks or reads `dist/` a reader.

PP-959 closed that race inside a single `mise run`. It gave
`build:frontend:stub` `wait_for = ["build:frontend"]`, so a stub-gated
compile waits for a real build in the same run. That ordering is the cost
this item removes: on frontend-change runs, stub-gated compiles sit idle
behind Vite. The gap itself still hurts readers outside the run, such as
a second `mise run`, a direct `cargo` call, or rust-analyzer running
`build.rs`.

After PP-959, the change "Judge the frontend build by a stamp dated to
when it started" (`d4ccd7d9ae04`) dropped Vite's manifest.
`build:frontend` is now judged by `dist/.build-complete`, a stamp written
only once a build succeeds and dated to when it started.

`emptyOutDir: false` is not an option. Vite would then never delete old
hashed assets, so they would collect in `dist/` and be embedded in the
binary.

## Requirements

In this item, `build:frontend` is the task, the build step is the
`npm run build` it runs (or a test's fake stand-in), and an output is
the tree of files a build step writes. A run is one `build:frontend`
execution that runs its build step; an invocation mise skips as up to
date is not a run. A whole invocation of mise is a `mise run`.

1. `build:frontend` has its build step write into the swap directory,
   one fixed directory beside `dist/`. The swap directory's contents
   before the exchange are the staged output. Once the build step has
   succeeded, and immediately before the exchange, `build:frontend`
   makes sure `dist/` exists, creating it empty if it is missing. It
   then exchanges the two in one atomic exchange, on every run. Afterwards
   the swap directory holds the swapped-out tree: whatever `dist/` held
   at the moment of the exchange, whether a previous output, the stub's
   placeholder or an empty directory. No run makes `dist/index.html`
   absent: once it exists, it stays present, and at each moment it
   belongs wholly to either the tree `dist/` held before the exchange or
   the new output. Only a deliberate delete, such as `measure:build`'s
   cold state, removes it.
2. After a run, `dist/` holds only that run's output. No hashed asset
   from an earlier output stays behind.
3. Stub-gated compiles no longer wait for `build:frontend` in the same
   run, if that makes full runs faster: `build:frontend:stub` drops
   `build:frontend` from its `wait_for` only once full runs have been
   measured with and without it, both cold (`measure:build
   --cache-state cold`) and warm with a change under `src/`, and both
   are faster without it. If either is not, the `wait_for` stays, the
   measurements are recorded under Verification Results, and the
   implementer stops and reports back rather than landing the drop.
   Outcome: not landed. The baseline measurements showed the
   `wait_for` never held the stub back, so the gate was stopped early
   and the `wait_for` stays (see Verification Results).
   Tasks that read the real output keep depending on `build:frontend`
   directly. `types:frontend:check` keeps its own `wait_for` on
   `build:frontend`, because `npm run build` also runs `tsc -b`, and two
   `tsc -b` runs sharing build info must not overlap.
4. The exchange works on macOS (APFS) and on Linux under the CI runners'
   filesystems. Where the exchange fails, `build:frontend` fails, and:
   - when the exchange is unsupported, whether the filesystem refuses it
     (`EINVAL`, `ENOTSUP`, `ENOSYS`) or the C library lacks the call,
     the error contains `atomic directory exchange is unsupported` and
     names the errno or the missing function. Any other exchange error
     is reported with its errno name, without that phrase;
   - it removes the staged output;
   - if `build:frontend` created `dist/`, it removes it if it is empty,
     and keeps it if the stub has written its placeholder there;
   - if it did not create `dist/`, because one existed or appeared
     before it could create it, it leaves that `dist/` intact,
     `.build-complete` included;
   - a failed exchange never makes mise treat `build:frontend` as up to
     date: the old stamp predates the sources that triggered the run,
     and no new stamp reaches `dist/`.

   Because every run exchanges, an unsupported checkout fails on its
   first `build:frontend` run, whether or not `dist/` exists.
   `tasks/README.md` names the prerequisite and the environments it
   rules out.
5. Keep the freshness design: `dist/.build-complete` stays the only
   `outputs` entry of `build:frontend`, dated to the run's start. The
   new stamp is written into the staged output, so the live `dist/`
   keeps its stamp until the exchange replaces the whole tree.
   `build:frontend:stub` keeps what it writes and when: a placeholder
   `dist/index.html` only when none exists, treating a zero-byte file as
   absent. It opens `dist/` once and makes its check, its temporary
   write and its replace all through that one handle, so a stub that
   checks before an exchange and writes after it writes into the
   swapped-out tree, never over the new output's `index.html`.
6. Whatever `dist/` holds when `build:frontend` exchanges, an empty
   directory it created, the stub's placeholder or a previous output, is
   swapped out the same way. A stub that runs after `build:frontend`
   created an empty `dist/` writes its placeholder there, and the
   exchange swaps it out.
7. The swapped-out tree stays in the swap directory until the next
   `build:frontend` run starts, which deletes it. Only a reader that
   holds a handle on the old tree, such as the watcher in the
   criteria, keeps reading it under its new name. Readers that look up
   each file by a path through `dist/`, such as `rust-embed`, the
   dev-frontend server and a browser it serves, follow `dist/` to the
   new output; Requirement 11 protects the stub-gated compiles among
   them.
8. `measure:build`'s cold state deletes the swap directory along with
   `dist/`, so a cold run starts with neither.
9. If the build step fails, `build:frontend` fails without exchanging.
   It has not yet created `dist/`, so it removes the staged output and
   leaves any `dist/` intact, `.build-complete` included. If the run is
   interrupted instead, the staged output may stay in the swap
   directory, and the next run deletes it as Requirement 7 says.
   Either way no new stamp reaches `dist/`, so the next `mise run`
   still runs the build step.
10. git (through `cli/visualiser/frontend/.gitignore`) and Biome
    (through `cli/visualiser/frontend/biome.jsonc`) both ignore the swap
    directory.
11. The exchange never lands while a stub-gated compile may be walking
    `dist/`. Every stub-gated task holds a shared lock on one lock file,
    the exchange lock, for as long as its command runs; `build:frontend` holds the same
    lock exclusively only from making sure `dist/` exists until the
    exchange and any cleanup after a failed exchange are done. The build
    step runs outside the lock, so a stub-gated compile waits at most
    for an exchange in progress, never for the build step. The exchange
    in turn waits until no stub-gated task holds the lock, in this
    `mise run` or any other in the same checkout. The lock file lives
    outside `dist/` and the swap directory, in a directory git already
    ignores. The lock reaches only tasks run through `tasks/`: a direct
    `cargo` call or rust-analyzer expanding `rust-embed` takes no lock
    (see Assumptions).
12. Two `build:frontend` runs in one checkout never overlap from
    deleting the swap directory until the exchange and any cleanup are
    done. `build:frontend` holds a second lock, the publish lock,
    exclusively for that whole span, so a second run waits for the
    first to finish before it starts its build step. No stub-gated task
    takes the publish lock, so compiles never wait for it. It is always
    taken before the exchange lock, and never while holding it. Its file
    lives beside the exchange lock's.

## Acceptance Criteria

Unless marked as verified by hand, each criterion is met by an
automated test in `test:unit:tasks`, or in the lane it names, running
`build:frontend` over a fake build step. The parts of a criterion that
call a real `mise run build:frontend` are met in
`test:integration:tasks`, beside the existing real-mise freshness tests
in `tests/integration/tasks/test_mise_freshness.py`; that lane runs on
`ubuntu-latest` and `macos-latest` too. The fake build step names each
asset by a hash of the sources it was built from, as Vite does, so a
change under `src/` changes the asset names.

- [x] Verified by hand once on each platform, with real Vite: given a
      completed run and a change to a file under `src/`, when
      `mise run build:frontend` runs, then a watcher sampling every
      10 ms, during the run and for 1 s after it exits, never finds
      `dist/index.html` absent. On every sample it opens `dist/` once
      and, through that handle, reads an `index.html` that matches the
      previous or the new output byte for byte, and finds every asset
      that `index.html` references. At least one sample matches the
      previous output and at least one the new output. Afterwards
      `dist/assets/` holds exactly the files that a real build of the
      same sources into an empty directory produces. The results go
      under Verification Results.
- [x] Verified by hand once on each platform: given a change to a file
      under `src/`, and the other dependencies of `lint:server:check`
      and `pup:check` already satisfied by an earlier run, when
      `mise run build:frontend lint:server:check pup:check` runs with
      mise's default job count, then in its task-prefixed output a line
      from each of `lint:server:check` and `pup:check` appears before
      the last line from `build:frontend`, and no compile fails on the
      `dist/index.html` assert. Neither task declares `sources`, so both
      run every time. This criterion applies only if the measurement
      below passed and the `wait_for` was dropped. The results go under
      Verification Results.
      Outcome: not applicable, since the `wait_for` stays.
- [x] Verified by hand once, on macOS: given the change up to but not
      including the `wait_for` drop, when full runs are measured cold,
      with `measure:build --cache-state cold --runs 3 --keep`, and warm,
      as the median of three bare `mise run`s each after a change under
      `src/`, both with and without `build:frontend` in
      `build:frontend:stub`'s `wait_for`, then the measurements count
      only if every timed run succeeded and `measure:compare-builds`
      finds the cold records' conditions matching; a run without the
      `wait_for` that fails on the `dist/index.html` assert or on "File
      should be readable" keeps the `wait_for`. The `wait_for` is
      dropped only if the cold wall clock is faster beyond noise, and
      the warm median without the `wait_for` is below the fastest warm
      run with it. Otherwise the `wait_for` stays and the implementer
      reports the results back. The records, the figures and the outcome go under
      Verification Results (Requirement 3).
      Outcome: the gate stopped early and the `wait_for` stays.
- [x] Verified by hand once: the "System prerequisites" section of
      `tasks/README.md` names the exchange requirement (`renameat2` with
      `RENAME_EXCHANGE`, or `renamex_np` with `RENAME_SWAP`) and the
      environments that Assumptions rules out.
- [x] Given this item's change, when CI's `test-unit` job runs
      `mise run test:unit`, which includes `test:unit:tasks`, on
      `ubuntu-latest` and `macos-latest`, then the criteria for
      Requirements 1, 2, 6 and 7 run on both legs with the real exchange
      call. They have no skip condition: an unavailable exchange makes
      them fail, not skip. A test wraps the platform's exchange function
      (`renameat2` or `renamex_np`), still calling through to it, and
      confirms each run calls it exactly once, with the swap directory
      and `dist/` as its two paths. A swap made of two renames would
      fail this test, though it would pass the inode test below.
- [x] Given a completed run whose `dist/` directory inode is recorded,
      and a change to a file under `src/`, when `build:frontend` runs,
      then afterwards the swap directory has that inode and still holds
      the previous output (Requirement 1).
- [x] Given a completed run and a change under `src/`, when
      `build:frontend` runs while a reader thread samples `dist/`, the
      fake build step waiting mid-build until the reader has recorded a
      sample of the previous output, and the reader sampling until after
      the run, then on every sample, which opens `dist/` afresh, the
      reader reads through that handle an `index.html` matching the
      previous or the new output byte for byte, and finds every asset it
      references. At least one sample matches each output
      (Requirement 1).
- [x] Given a completed run, followed by a change under `src/` and a
      second run, when `dist/` is listed recursively, then no asset
      named by the first run's sources remains, and apart from
      `.build-complete` it holds exactly what the fake build step writes
      into an empty directory from the same sources (Requirement 2).
- [x] Given this item's change, when `tests/unit/tasks/test_mise.py` and
      `tests/unit/tasks/test_frontend_dist.py` run, then they assert that
      `types:frontend:check` keeps its own `wait_for`, that each task
      listed in Technical Notes as reading the real output still has
      `build:frontend` in its `depends`, and, if the measurement passed,
      that `build:frontend:stub` has no `wait_for` on `build:frontend`
      (Requirement 3).
- [x] Given a completed run, a change under `src/`, and a test that
      substitutes the exchange call so it reports, in turn, `EINVAL`, `ENOTSUP`, `ENOSYS`, a
      missing symbol and `EACCES`, when `build:frontend` runs, then each
      time it fails with an error naming that errno or the missing
      function (`renameat2` or `renamex_np`). Every error but the
      `EACCES` one contains `atomic directory exchange is unsupported`,
      and the `EACCES` one does not. The staged output is gone, and
      `dist/` holds the same files with the same contents and the same
      `.build-complete` mtime as before. A following
      `mise run build:frontend`, with the exchange no longer substituted
      and no further source change, runs the build step rather than
      skipping it (Requirement 4).
- [x] Given no `dist/` and a substituted exchange that fails, when
      `build:frontend` runs, then `dist/` is absent afterwards; and when
      the test, imitating a stub running alongside, writes the stub's
      placeholder into the `dist/` that `build:frontend` created, after
      it creates it and before it calls the exchange, then that `dist/`
      and its placeholder remain afterwards (Requirement 4).
- [x] Given no `dist/`, a substituted creation of `dist/` that writes
      `dist/` with a marker file and reports `EEXIST`, and a substituted
      exchange that fails, when `build:frontend` runs, then `dist/` and
      its marker remain unchanged and the staged output is gone
      (Requirement 4).
- [x] Given no `dist/` and no swap directory, when `build:frontend` runs,
      then `dist/` holds the new output and the swap directory holds an
      empty directory (Requirements 1 and 6).
- [x] Given `dist/` holding only the stub's placeholder before the run,
      when `build:frontend` runs, then `dist/` holds the new output and
      the swap directory holds the placeholder (Requirement 6).
- [x] Given no `dist/`, when the test, imitating a stub running
      alongside, writes the stub's placeholder into the `dist/` that
      `build:frontend` created, after it creates it and before it calls
      the exchange, then afterwards `dist/` holds the new output and the swap
      directory holds the placeholder (Requirement 6).
- [x] Given no `dist/` and a test that substitutes the creation of
      `dist/` so it first creates `dist/` holding a marker file and then
      reports `EEXIST`, when `build:frontend` runs, then afterwards
      `dist/` holds the new output and the swap directory holds the
      marker (Requirement 6).
- [x] Given a completed run, followed by a distinct change under `src/`
      before each of two further runs, when the entries of
      `cli/visualiser/frontend/` are compared with those before the
      first run, then the only additions are `dist/` and the swap
      directory, and the swap directory holds exactly the first further
      run's assets and none of the original run's (Requirement 7).
- [x] Given `cache_state` cold, when `measure:build` prepares a timed
      run, then neither `dist/` nor the swap directory exists before the
      run starts (Requirement 8).
- [x] Given a completed run, when `dist/.build-complete` is checked,
      then its mtime is no later than the earliest mtime of any other
      file in `dist/`, and `mise run build:frontend` with no source
      change skips the build step (Requirement 5).
- [x] Given a file under `src/` touched after a run starts and before it
      finishes, when `mise run build:frontend` follows, then it runs the
      build step (Requirement 5).
- [x] Given a completed run and a change under `src/`, when the fake
      build step writes part of an output and then exits non-zero, then
      `build:frontend` fails without calling the exchange; the staged
      output is gone; `dist/` holds the same files, contents and
      `.build-complete` mtime as before; and a following
      `mise run build:frontend` with no further source change runs the
      build step (Requirement 9).
- [x] Given a completed run and a change under `src/`, when the
      `build:frontend` process is sent `SIGKILL` while the fake build
      step is writing, then the partial staged output is still in the
      swap directory, and `dist/` holds the same files, contents and
      `.build-complete` mtime as before. The next run succeeds, and
      afterwards `dist/`, apart from `.build-complete`, holds exactly
      what the fake build step writes into an empty directory from the
      same sources (Requirement 9).
- [x] Given this item's change, when the patterns of
      `cli/visualiser/frontend/.gitignore` are matched against a file
      under the swap directory with `pathspec`'s git-ignore rules, as
      the repo's other ignore tests do (`git check-ignore` sees nothing
      in a jj workspace), then the file is ignored; and the
      `files.includes` of `cli/visualiser/frontend/biome.jsonc`, read
      as JSONC, exclude the swap directory (Requirement 10).
- [x] Given no `dist/`, when `build:frontend:stub` runs, then
      `dist/index.html` exists and is non-empty, which satisfies the
      `embed-dist` assert (Requirement 5).
- [x] Given a zero-byte `dist/index.html`, when `build:frontend:stub`
      runs, then it replaces the file with its placeholder
      (Requirement 5).
- [x] Given no `dist/index.html`, when the stub has found it absent and
      the test then exchanges `dist/` with a directory holding a real
      output before the stub writes, then afterwards `dist/index.html`
      is the real output's, byte for byte, and the placeholder is in the
      swapped-out tree (Requirement 5).
- [x] Given a test holding the shared lock as a stub-gated task does,
      when `build:frontend` runs and its fake build step finishes, then
      the exchange is not called and `dist/` keeps the same files and
      contents until the test releases the lock, after which the run
      calls the exchange once and `dist/` holds the new output
      (Requirement 11).
- [x] Given `build:frontend`'s fake build step paused mid-build, when the
      test takes the shared lock as a stub-gated task does, then it is
      granted without waiting (Requirement 11).
- [x] Given a substituted exchange that still calls through, when the
      test tries the shared lock without waiting from inside that
      exchange, then it is refused; and once the run has finished, it is
      granted (Requirement 11).
- [x] Given each task whose `depends` in `mise.toml` names
      `build:frontend:stub`, when it runs with its command substituted,
      then throughout the command an exclusive attempt on the lock
      without waiting is refused, and once the task has finished,
      whether its command succeeded or failed, the attempt is granted.
      The tasks that hold the lock are exactly those tasks
      (Requirement 11).
- [x] Given this item's change, then both lock files lie outside `dist/`
      and the swap directory, and the ignore rules of the directory that
      holds them, matched with `pathspec`, ignore them (Requirements 11
      and 12).
- [x] Given a `build:frontend` run whose fake build step is paused
      mid-build, when a second run starts after a change under `src/`,
      then the second run's build step does not start until the first
      run has finished, and afterwards `dist/`, apart from
      `.build-complete`, holds exactly what the fake build step writes
      from the changed sources, and the swap directory holds the first
      run's output (Requirement 12).
- [x] Given `build:frontend`'s fake build step paused mid-build, which is
      inside the publish lock, when the test takes the exchange lock
      shared as a stub-gated task does, then it is granted without
      waiting (Requirement 12).
- [x] Given a run whose build step fails, and one whose exchange fails,
      when each has finished, then an exclusive attempt on the publish
      lock without waiting is granted (Requirement 12).
- [x] Given this item's change, when the `build:frontend` freshness tests
      in `tests/unit/tasks/test_task_freshness.py` run, then they still
      pass.

## Verification Results

Hand-verified criteria, one entry per platform: date, platform and
filesystem, outcome.

- Real-Vite watcher, macOS: 2026-12-15, `engywook` (Mac16,5, macOS
  26.3, APFS), on the tree Phases 1 to 5 left with the `wait_for` kept.
  Outcome: **passed.** From a completed build, a throwaway
  `console.debug` line was appended to `src/main.tsx` and
  `mise run build:frontend` run under a watcher that opened `dist/`
  once per sample, every 10 ms, from 0.2 s before the build until 1 s
  after it, and through that handle read `index.html` and stat-ed every
  `assets/` and `fonts/` file it names. The build exited 0 at 5.3 s.
  All 523 samples read an `index.html` byte-identical to the previous
  output (440, the last at 5.292 s) or the new one (83, the first at
  5.305 s), every referenced asset present; none found `dist/` or
  `index.html` absent, an asset missing, or a third `index.html`.
  Afterwards `dist/assets/` held exactly `index-DTWGnXtl.css` and
  `index-F8BXiNKq.js`, the same names and SHA-256s as
  `vite build --outDir <empty dir> --emptyOutDir` of the same sources,
  whose `index.html` and `fonts/` matched too. The line was then
  removed and the frontend rebuilt, leaving `dist/index.html` as it was
  before the check.
- Real-Vite watcher, Linux: 2026-12-15, colima's VM on `engywook`
  (Virtualization.Framework, aarch64, kernel 6.8.0-117-generic), the
  checkout on a Docker volume (ext4), in
  `ghcr.io/astral-sh/uv:python3.14-bookworm` (glibc 2.36, CPython
  3.14.2, uv 0.9.30) with Node 22.23.4's official linux-arm64 build,
  the version `mise.toml` pins. The cached Playwright image is
  amd64-only, so it would have run emulated. After `uv sync --all-groups
  --frozen`, `npm ci` and one build, the same check ran around
  `uv run invoke build.frontend`, the command `mise run build:frontend`
  runs. Outcome: **passed.** The build exited 0 at 6.8 s; all 728
  samples read the previous output (645, the last at 6.747 s) or the
  new one (83, the first at 6.758 s), every referenced asset present,
  and nothing absent or mismatched. Afterwards `dist/assets/` held the
  same two files, names and SHA-256s, as a fresh
  `vite build --outDir <empty dir> --emptyOutDir`, whose `index.html`
  and `fonts/` matched too; both platforms built byte-identical
  output.
- Full-run measurement and the `wait_for` decision, macOS: 2026-12-15,
  `engywook` (Mac16,5, macOS 26.3, APFS), host settings `devtools`,
  mise jobs 8, on AC power. Each session ran under `caffeinate -dimsu`,
  and only after the one-minute load had fallen below the 16 cores and
  no build process from another workspace was running; both checks were
  repeated every 10 s during the session. Outcome: **the gate failed,
  stopped early by the user's prior decision, and the `wait_for`
  stays.** Requirement 3's drop did not land.
  - Cold baseline, on the tree Phases 1 to 5 left (`9ef62df3`):
    `build_2026-12-15T093201Z_engywook_cold_devtools`. Wall clock
    480.2, 499.3 and 469.2 s, median 480.2 s; no task failed; idle load
    30.8%; syspolicyd, the IDE and fsnotifier all measured.
  - Warm baseline, three bare `mise run`s, each after touching
    `src/main.tsx`, after one priming run (259.2 s): 262.1 s (load
    14.73 before), 226.9 s (12.73) and 313.4 s (15.28), each exiting 0.
    Median 262.1 s, fastest 226.9 s. No run printed a waiting line or
    failed on the `dist/index.html` assert or "File should be
    readable". The spread is the `test:unit:cli` nextest phase, 188 to
    227 s.
  - The `wait_for` never held the stub back. Warm: `build:frontend`
    ran from about 1 s to 8.2–8.7 s, and the stub started 30 to 59 s
    after it ended, with all eight job slots busy. The stub-gated tasks,
    whose other dependencies were done by 15 s, started 11 to 33 s
    after the stub finished and were done by 88 to 111 s, while each
    run ended at 227 to 313 s on `test:unit:cli` and then
    `test:unit:frontend`. Cold: the stub started 35 to 46 s after
    `build:frontend` ended, and the stub-gated tasks started at 168 to
    348 s, long after the stub, and ended before the run's last tasks.
    Without the `wait_for` the stub would become eligible at once
    rather than at about 8.5 s, and mise could then order its queue
    differently; timing cannot rule that reshuffle out, but the tasks
    it unblocks are off the critical path, so the wall clock could move
    only by noise. The warm gate needed a candidate median below
    226.9 s.
  - The candidate sets were not taken: the user had decided in advance
    to stop the gate if the warm baseline showed the wait never binds.
  - Cost of the exchange, the locks and the stub change, cold: the
    reference was re-measured at the commit before the change
    (`d846a05e9741`), because the latest earlier cold record
    (`build_2026-12-10T173440Z_engywook_cold_devtools`) has one run and
    predates build-input changes. Reference
    `build_2026-12-15T090042Z_engywook_cold_devtools`: 524.0, 485.9 and
    510.8 s, median 510.8 s, idle load 38.2%. `measure:compare-builds`
    from it to the cold baseline says `conditions match` and
    `wall-clock: 510.8 s → 480.2 s, -30.5 s (×0.940), beyond noise`: no
    slowdown. Two caveats: the reference's run 2 failed one unrelated
    test and nextest cancelled the rest of `test:unit:cli`, which
    shortened that run; and the IDE's CPU fell from 550.4 s to 452.2 s
    between the records.
  - Discarded: a first reference attempt on 2026-12-14, taken while the
    host slept on battery and another workspace was building; and a
    first warm baseline whose run 3 failed on the binary race below.
  - Two flaky failures, both older than this item, were seen:
    `design-adapters::spawn_properties::the_child_s_streams_are_redirected_to_the_bootstrap_log`
    panicking on `out-marker`, and `test:integration:research` finding
    `cli/target/debug/accelerator-research` missing while another cargo
    invocation in the same run replaced it.
- Concurrency under `mise run`, macOS: not applicable, since the
  `wait_for` stays.
- Concurrency under `mise run`, Linux: not applicable, since the
  `wait_for` stays.
- `tasks/README.md` prerequisite: 2026-12-15. Outcome: **met.**
  "System prerequisites" names `renameat2` with `RENAME_EXCHANGE`
  (glibc 2.28+ or musl 1.2.6+) and `renamex_np` with `RENAME_SWAP`
  (macOS 10.12+), the filesystems that support the exchange and
  `flock`, and rules out network mounts (NFS, SMB), Docker Desktop bind
  mounts (virtiofs, gRPC-FUSE), WSL2 checkouts under `/mnt/<drive>`
  (drvfs), eCryptfs, a `dist/` inherited from a lower overlayfs layer
  (`EXDEV`), and distributions whose C library is older (Ubuntu 18.04,
  Amazon Linux 2, RHEL 7). No wording change was needed.
- CI's `test-unit` job: 2026-12-16, PR #297's last run before merge.
  Outcome: **passed** on `ubuntu-latest` (11m17s) and `macos-latest`
  (19m19s). The exchange tests in
  `tests/unit/tasks/shared/test_frontend_dist.py` and
  `tests/unit/tasks/shared/test_directory_exchange.py` have no skip
  or xfail marker. The test
  `test_each_run_exchanges_the_staged_build_into_dist_with_one_call`
  wraps the real `renameat2` or `renamex_np` through
  `LibcRecordingTheExchangeCall`, and asserts one call per run with
  the swap directory and `dist/` as its paths.
- Requirement 3 assertions: 2026-12-16. Outcome: **met.**
  `test_a_task_sharing_files_with_build_frontend_waits_for_it` in
  `tests/unit/tasks/test_mise.py` asserts the `wait_for` on
  `build:frontend` of both `types:frontend:check` and
  `build:frontend:stub`, because the measurement kept it.
  `test_embedding_tasks_build_the_frontend_first` in
  `tests/unit/tasks/test_built_spa_stays_generated.py` asserts that
  every task Technical Notes lists as reading the real output depends
  on `build:frontend`. The criterion named
  `tests/unit/tasks/test_frontend_dist.py`; the file is at
  `tests/unit/tasks/shared/test_frontend_dist.py`.

## Open Questions

- None at present.

## Dependencies

- Blocked by: PP-959 (done), which added the `wait_for` ordering, the
  `sources` and the freshness setup this item builds on.
- Builds on: the change "Judge the frontend build by a stamp dated to
  when it started" (`d4ccd7d9ae04`, landed), which introduced
  `dist/.build-complete` and `stamped_build`.
- Consumers: the CI `prerelease` and `release` jobs, which run
  `build:server:release` and `build:server:cross-compile` and so
  `build:frontend`. Both run on `macos-latest` (APFS), which supports the
  exchange, so Requirement 4's failure cannot reach a release from
  there.
- Consumers: the CI jobs that reach `build:frontend` through the Linux
  exchange path: `test-unit` (`test:unit:visualiser`, on
  `ubuntu-latest`), `test-e2e` (`test:e2e`, on `ubuntu-24.04`) and
  `test-visual-regression` (`test:e2e:visualiser:docker`, which builds
  on the `ubuntu-latest` host). A runner image that drops
  `RENAME_EXCHANGE` fails these first. The `macos-latest` legs of
  `test-unit` and `test-e2e` use `renamex_np`, as the release jobs do.
- External: GitHub-hosted runner images (`ubuntu-latest` and
  `ubuntu-24.04` on ext4 with glibc 2.28+, `macos-latest` on APFS),
  which must keep supporting
  `renameat2` with `RENAME_EXCHANGE` or `renamex_np` with `RENAME_SWAP`.
  A runner image change that drops it fails CI on the first
  frontend-change run.
- Related: PP-958 (done), which changed the clippy feature passes that
  wait. The stub-gated compiles in Technical Notes are the tasks as they
  stand after it.
- Related: PP-962, which does not wait for this item. Its records are all
  warm no-op runs, repeat runs with every task's sources unchanged, which
  skip `build:frontend`, so this item changes nothing they measure.
- Related: PP-960 (done), whose `measure:build` deletes `dist/` for a
  cold run. It must also delete the swap directory (Requirement 8).
- No other open child of PP-953 touches the tasks listed in Technical
  Notes. PP-962, the only other open child, only measures.

## Assumptions

- The wait for Vite may not be on the slowest chain of a frontend-change
  `mise run`: in the existing measurement records mise's job queue
  started the stub after `build:frontend` had finished anyway. The
  exchange's wait for stub-gated tasks can also delay the tasks that
  depend on `build:frontend`. Requirement 3 therefore drops the
  `wait_for` only on a measured gain. Without one, the item still
  protects readers outside the run, but saves no wall-clock time. The
  measurement under Verification Results bore this out, so the
  `wait_for` stays.
- The environments the project supports for frontend builds all support
  the exchange: the CI runners named in Dependencies and developers'
  macOS (APFS) and Linux (kernel 3.15+; ext4, btrfs, xfs or tmpfs; glibc
  2.28+ or musl 1.2.6+) machines.
  Frontend builds on a filesystem that cannot exchange, such as a
  network mount, a Docker Desktop bind mount, eCryptfs or a `dist/`
  inherited from a lower overlayfs layer, or with a C library older
  than glibc 2.28 or musl 1.2.6, are knowingly no longer supported.
- A direct `cargo` call, or rust-analyzer, that compiles the visualiser
  crate while a `build:frontend` exchange lands can fail once with
  `rust-embed`'s "File should be readable" panic, and a release build
  outside `mise` can embed a mix of the two trees. The lock cannot reach
  them. Both windows last the few milliseconds of `rust-embed`'s reads,
  against today's gap of most of the Vite build, and a rerun clears
  them. The lock does not reach the tasks that depend on `build:frontend`
  directly either (`build:server:release`, `build:server:cross-compile`,
  `test:unit:visualiser` and the `test:e2e:visualiser` tasks) when an
  exchange from a second, concurrent `mise run` lands while they compile
  or, for the e2e lanes, at any point while their server serves `dist/`
  for the suite; inside one `mise run` they start only after the
  exchange. This is knowingly accepted.
- Holding the shared lock for a stub-gated task's whole command, rather
  than only while `rust-embed` expands, delays the exchange, and the
  tasks that depend on `build:frontend`, until the stub-gated tasks
  running at that moment finish. On a frontend-only change their
  compiles are mostly fresh, since debug builds do not watch `dist/`.
  The lock gives a waiting exchange no priority, so stub-gated tasks
  that keep starting can hold it off for as long as they overlap.

## Technical Notes

- `build:frontend`: `mise.toml:212` and `tasks/build.py:276-281`, which
  wraps the Vite build in `stamped_build` from
  `tasks/shared/build_stamp.py`.
- `build:frontend:stub`: `mise.toml:715` (its `wait_for` at `:718`) and
  `tasks/build.py:285`. It treats a zero-byte `index.html` as absent.
- `tests/unit/tasks/test_mise.py:425` pins the `wait_for` on the stub and
  on `types:frontend:check`. Only the stub's `wait_for` could change,
  and measurement kept it; `types:frontend:check` keeps its own.
- Stub-gated compiles: `test:integration:pup` (`mise.toml:495`),
  `test:integration:tracker-contract` (`:503`), `lint:server:check`
  (`:722`), `lint:server:fix` (`:727`), `lint:cli:check` (`:736`),
  `lint:cli:fix` (`:741`) and `pup:check` (`:794`).
- Tasks that read the real output depend on `build:frontend` directly, so
  Requirement 3 cannot reorder them: `build:server:release`
  (`mise.toml:237`), `build:server:cross-compile` (`:242`),
  `test:unit:visualiser` (`:291`) and the `test:e2e:visualiser` tasks
  (`:573`, `:581`, `:589`).
- `build:server:dev`, and `dev`, `dev:server` and
  `test:integration:visualiser` that use it, depend on neither
  `build:frontend` nor the stub, so Requirement 3 does not change their
  ordering.
- CI's `test-unit` job runs `mise run test:unit` on both
  `ubuntu-latest` and `macos-latest`, and `test:unit` includes
  `test:unit:tasks`, so the swap tests need no CI change.
- `stamped_build` deletes the stamp before building and writes it after.
  It must now be given the staged output's stamp path, so the live
  `dist/` keeps its stamp until the exchange (Requirement 5).
- `npm run build` is `tsc -b && vite build`. Vite's `outDir` must point
  at the swap directory when `build:frontend` runs it.
- `measure:build`'s cold delete is in `tasks/measure.py` (`cache_state`
  cold).
- The assert is in `cli/visualiser/server/build.rs`; the
  `rerun-if-changed` and the release-only embedding choice are in
  `cli/visualiser/server/build/frontend_dist.rs`. `rust-embed` excludes
  `.build-complete` (`cli/visualiser/server/src/assets.rs:85-87`).
- Exchange: `renameat2(AT_FDCWD, new, AT_FDCWD, dist, RENAME_EXCHANGE)`
  on Linux (glibc 2.28+, musl 1.2.6+; `RENAME_EXCHANGE = 2`) and
  `renamex_np(new, dist, RENAME_SWAP)` on macOS 10.12+
  (`RENAME_SWAP = 0x2`). Python's standard library exposes neither, so
  this goes through `ctypes`. `EINVAL`, `ENOTSUP` and `ENOSYS`, or a
  missing symbol, mean the exchange is unsupported.
- Creating `dist/` if missing tolerates `EEXIST`, so a stub that got
  there first is simply swapped out.
- Only a reader holding a handle on the old tree keeps reading it under
  its new name after an exchange. Every real reader of `dist/` resolves
  it by path: the `build.rs` assert, `rust-embed`
  (`rust-embed-impl` 8.12 walks with `walkdir`, canonicalises each
  entry, then reads it with `.expect("File should be readable")`), the
  dev-frontend `ServeDir`, the Vitest suite and the stub. Requirement 7
  therefore buys little beyond a well-defined moment to delete the old
  tree; Requirement 11 is what protects the stub-gated compiles.
- The lock reuses the `fcntl.flock` mechanism of
  `tasks/shared/locking.py`, held blocking: shared by each stub-gated
  task around its `context.run`, exclusive by `build:frontend` around
  the exchange. `flock` is released when its holder exits, however it
  exits, so a killed task leaves no stale lock. The stub-gated tasks
  are in `tasks/lint/server.py`, `tasks/lint/cli.py`, `tasks/pup.py`
  and `tasks/test/integration.py` (`pup`, `tracker_contract`).
- The swap directory sits under `cli/visualiser/frontend/`, where
  `cli/visualiser/frontend/.gitignore` (`dist/`) and
  `cli/visualiser/frontend/biome.jsonc` (`!**/dist`) ignore only `dist`.
  So do two more exact-name lists: `_BUILD_OUTPUT` in
  `tasks/shared/sources.py`, which prunes the format and lint walkers,
  and `COLD_DELETIONS` in `tasks/shared/build_measurement/locations.py`.
  A sibling swap directory is added to all four.
- Requirement 4's prerequisite and the unsupported environments go in
  the "System prerequisites" section of `tasks/README.md`, so a
  contributor can learn of them before the error.
- The Linux hand checks run on a local ext4 machine with glibc 2.28+.
  Failing one, a temporary `workflow_dispatch` workflow on
  `ubuntu-latest` runs them. GitHub dispatches only workflows present on
  the default branch, so this means landing it on `main`, dispatching it
  against the change's ref, and removing it once the results are
  recorded.
- An exchange keeps file times, so mise's view of the stamp's freshness
  does not change.
- The publish lock exists because the swap directory is fixed: without
  it, a second `build:frontend` could delete or write into the first's
  staged output, or follow the swap directory's name into the
  swapped-out tree, and exchange a torn tree into `dist/` with a fresh
  stamp that mise would keep.
- `measure:build`'s cache states do not change the frontend
  (`warm-no-op` skips `build:frontend`, `incremental` touches a Rust
  file), so the warm measurement for Requirement 3 is timed by hand.

## Drafting Notes

- Reframed from "stop the race" to "let compiles run alongside the
  build". PP-959's `wait_for` already stops the race inside a run, so the
  item's value is giving back the wait. Agreed in conversation.
- Dropped this item's block on PP-962. PP-962 measures only warm no-op
  runs, where `build:frontend` is skipped and nothing here runs, so it
  owes those records nothing. Agreed in conversation.
- Chose an atomic exchange over a symlink swap so `dist/` stays a plain
  directory, and the stub and the stamp need no change.
  `cli/visualiser/frontend/.gitignore`,
  `cli/visualiser/frontend/biome.jsonc` and `measure:build`'s cold
  delete each gain only the swap directory. Agreed in conversation.
- Chose to make sure `dist/` exists and always exchange, rather than
  rename into place on a first build. One path instead of two, no
  narrow race between the stub and a first build to reproduce in a
  test, and an unsupported filesystem fails on its first build. Agreed
  in review.
- Chose to create `dist/` immediately before the exchange, not before
  the build step. No reader needs it earlier, since the stub creates
  `dist/` itself, and a failed build step then has no `dist/` of its
  own to clean up. Agreed in review.
- Chose to guard the swap step with automated tests over a fake build
  step, and to verify the real-Vite watcher and the concurrency under
  `mise run` by hand once per platform. The property protected belongs
  to the swap step, not to Vite, so a fake build tests it in
  milliseconds on every change. A real-Vite lane would be slow and need
  `node_modules`. Agreed in review.
- Chose to fail loudly where the exchange is unsupported. Falling back
  to delete-then-rename would bring the gap back inside the run, where a
  stub-gated compile no longer waits. Falling back to PP-959's ordering
  is not possible as such, because `wait_for` is fixed config and cannot
  switch on the filesystem. Agreed in review.
- Added a lock shared by the exchange and the stub-gated tasks
  (Requirement 11), reversing the earlier choice to do without one.
  Planning found that `rust-embed` walks and reads `dist/` in debug
  compiles too, so dropping the stub's `wait_for` would let an exchange
  panic a stub-gated compile inside a run. The lock is held exclusively
  only around the exchange, so the compiles still never wait for the
  build step. Agreed in planning.
- Chose to have the stub check and write through one handle on `dist/`
  (Requirement 5). Without it, a stub that found `index.html` absent
  before an exchange and wrote after it would replace the new output's
  `index.html` with its placeholder, and the fresh stamp would keep
  that state. Agreed in planning.
- Made the `wait_for` drop conditional on a measured gain in full runs,
  cold and warm (Requirement 3). Plan review found that mise's job
  queue, not the `wait_for`, held the stub back in the existing
  records, and that the exchange's wait can delay `build:frontend`'s
  dependants. Agreed in plan review.
- Added the publish lock (Requirement 12) rather than assuming one
  `build:frontend` per checkout. Plan review showed two concurrent runs
  sharing the fixed swap directory could leave a torn `dist/` that mise
  keeps as fresh. Readers never take it, so Requirement 11 is
  unchanged. Agreed in plan review.
- The leftover-file criteria compare against a build of the same
  sources into an empty directory, because Vite's hashes are
  deterministic for the same sources and the manifest they used to
  compare against no longer exists. The fake build step names assets by
  a source hash for the same reason, so the automated check can fail.
- The watcher criterion makes today's gap, which lasts most of the Vite
  build, checkable without luck. A run
  that merely does not fail can pass by chance. It cannot tell an
  exchange from a fast delete-then-rename, whose gap is far shorter than
  10 ms. The inode criterion rules out delete-then-rename, and the
  wrapped exchange call rules out a swap made of two renames, which
  keeps the old inode yet leaves `dist/` missing between them.
- The watcher reads through a handle opened on `dist/` because, after an
  exchange, the previous build's assets live in the swap directory. A
  reader that looked each path up afresh could read the old `index.html`
  and then miss its assets, though the swap was atomic.

## References

- Source: `meta/research/codebase/2026-10-28-full-build-duration-contention-and-slowness.md`
- Related: PP-953, PP-958, PP-959, PP-960, PP-962
- rename(2), `RENAME_EXCHANGE`: https://man7.org/linux/man-pages/man2/rename.2.html
- renamex_np(2), `RENAME_SWAP`: https://keith.github.io/xcode-man-pages/rename.2.html
- Stalled CPython proposal for a swapping rename: https://discuss.python.org/t/extending-os-rename-to-support-file-swapping-and-whiteout/22257
