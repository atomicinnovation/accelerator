---
type: "pr-description"
id: "297"
title: "[PP-1011] Publish the frontend build by exchanging it into dist/ atomically"
date: "2026-12-15T11:21:46+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "work-item:PP-1011"
parent: "work-item:PP-1011"
relates_to: ["work-item:PP-953", "work-item:PP-959", "work-item:PP-958", "work-item:PP-960", "work-item:PP-962"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/297"
pr_number: 297
tags: ["build-system", "frontend", "reliability", "locking"]
revision: "40c275a4d325282a28c28b8b75fbc06f383fc1d2"
repository: "accelerator"
last_updated: "2026-12-15T21:43:45+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1011] Publish the frontend build by exchanging it into dist/ atomically

## Summary

A real `build:frontend` used to empty `cli/visualiser/frontend/dist/`
before Vite wrote the new build, so for a moment `dist/index.html` was
missing and anything reading `dist/` could fail. That included the
`embed-dist` `build.rs` assert, rust-analyzer and a second
`mise run`. Now the build writes into `dist.swap/` beside
`dist/` and swaps the two directories in one atomic exchange. `dist/`
always holds one whole build. Two `flock`s keep the swap from landing
while a stub-gated compile is reading `dist/`, and stop two publishes
from overlapping.

**The stub's `wait_for` on `build:frontend` stays.** The work item
allowed dropping it only if measured full runs got faster without it.
The baseline runs showed the wait never held a compile back, so the
measurement gate was stopped early, as the user had decided in advance
(see Notes for Reviewers). This PR therefore adds protection for
readers of `dist/` and saves no wall-clock time.

## Changes

### The atomic exchange (`tasks/shared/directory_exchange.py`)

- `DirectoryExchange.of_this_platform()` calls
  `renameat2(AT_FDCWD, …, RENAME_EXCHANGE)` on Linux and
  `renamex_np(…, RENAME_SWAP)` on macOS through `ctypes`.
- `EINVAL`, `ENOTSUP` and `ENOSYS` raise
  `UnsupportedDirectoryExchangeError`. So does `EXDEV`: `dist.swap/`
  always sits beside `dist/`, so `EXDEV` can only mean they lie on
  different sides of a mount or overlayfs layer, and the message says
  so. The same error is raised when the C library cannot be loaded or
  lacks the function; `Unavailable` is itself an exchange call that
  raises it, so it is reported only when an exchange runs.
- Every unsupported message reads `atomic directory exchange is
  unsupported: cannot exchange <swap> and <dist>: <reason>` and ends by
  pointing to "System prerequisites" in `tasks/README.md`. Any other
  errno raises a plain `DirectoryExchangeError` naming it.

### The frontend dist model (`tasks/shared/frontend_dist.py`)

- `FrontendDist` names `live` (`dist/`), `swap` (`dist.swap/`, derived
  from `live`, and the only place that naming rule lives), and the two
  lock files under `.accelerator/tmp/build/`.
- **`publish(build_into)`**:
  - takes the **publish lock** exclusively, discards `dist.swap/`, and
    runs the build into it with the stamp written there (so the live
    `dist/.build-complete` is untouched until the exchange);
  - refuses, with `IncompleteStagedBuildError`, to publish a staged
    tree with no non-empty `index.html`. Vite reaches `dist.swap/` only
    because `--outDir` lands on the last command of the npm `build`
    script, so a trailing step added there would otherwise publish a
    fresh stamp over no build;
  - then takes the **exchange lock** exclusively, makes sure `dist/`
    exists (tolerating `EEXIST`), and exchanges;
  - on any failure discards the staged output, and `publish` alone owns
    that cleanup. After a failed exchange it removes a `dist/` it
    created only if that `dist/` is still empty, so a stub placeholder
    written meanwhile survives. A failure never leaves a new stamp in
    `dist/`, so mise reruns the build.
  - The Vite build runs outside the exchange lock, so a compile waits at
    most for an exchange in progress, never for Vite.
- **`ensure_placeholder()`** is the stub. It opens `dist/` once and
  checks for a non-empty `index.html`, writes the temp file and replaces
  it all through that one handle (`atomic_write_at` in
  `tasks/shared/files.py`). A stub that checks before an exchange and
  writes after it therefore writes into the swapped-out tree, never
  over the new build's `index.html`. Each write stages through its own
  `<name>.<pid>.<uuid>.tmp`, created with `O_EXCL`, so two stubs racing
  to write the placeholder never share a temp file.
- **`held_for_compiling()`** holds the exchange lock shared for a
  compile. Where `flock` is unsupported it warns and compiles unlocked.

### Locks (`tasks/shared/locking.py`)

- New `held_shared_flock` and `held_exclusive_flock` wait for the lock
  and call `on_wait` once before blocking. They have no `mkdir`
  fallback, since a `mkdir` lock cannot be shared. A Python without
  `fcntl`, and `ENOLCK`, `ENOTSUP` and `EOPNOTSUPP`, raise
  `UnsupportedFlockError` naming the lock file.
- The exchange's waiting line reads `build:frontend: waiting for
  stub-gated tasks to release …` and ends `the wait has no time limit,
  so if it does not end, stop the other mise run in this checkout`.
  The wait is deliberately unbounded (see Notes for Reviewers).

### Wiring

- `build.frontend` publishes through `FrontendDist.publish`, running
  `npm --prefix … run build -- --outDir <dist.swap>`. `vite.config.ts`
  is unchanged.
- `build.frontend-stub` calls `ensure_placeholder()`.
- All seven stub-gated tasks wrap their command in
  `held_for_compiling()` and judge the exit code after releasing the
  lock: `lint:server:check`, `lint:server:fix`, `lint:cli:check`,
  `lint:cli:fix`, `pup:check`, `test:integration:pup` and
  `test:integration:tracker-contract`.
- `dist.swap/` is ignored everywhere `dist/` is: the frontend
  `.gitignore`, `biome.jsonc`, the sources walk's `_BUILD_OUTPUT`, and
  `measure:build`'s cold-state deletions (which read
  `FrontendDist.of_checkout().swap`) and help text.
- `mise.toml` task descriptions now say the build swaps into `dist/`.
  No dependency or `wait_for` changed.

### Documentation

- `tasks/README.md` gains the subsection "The frontend build's
  exchange": both locks, their waiting lines, the trade-off, that the
  wait has no upper bound and why, and what the locks do not reach,
  including a direct `npm run build`.
- "System prerequisites" names `renameat2`/`RENAME_EXCHANGE` (glibc
  2.28+ or musl 1.2.6+) and `renamex_np`/`RENAME_SWAP` (macOS 10.12+),
  the local filesystems needed, and what is ruled out: network mounts,
  Docker Desktop bind mounts, WSL2 `/mnt/<drive>`, eCryptfs, a `dist/`
  from a lower overlayfs layer, and older C libraries. It records that
  `build:frontend`, and so the bare `mise run`, cannot finish there, and
  that there is no non-atomic fallback by design.
- The freshness contract describes the stamp arriving with the
  exchange, that a failed build is built again on the next run, and the
  new real-mise freshness tests.
- `cli/visualiser/frontend/README.md` now builds with
  `mise run build:frontend` and says a plain `npm run build` bypasses
  the exchange.

### Tests

- Unit:
  - `test_directory_exchange`, `shared/test_frontend_dist` (the model),
    `test_locking`, `test_files` and `test_build`;
  - `test_built_spa_stays_generated` (renamed from the older
    `tests/unit/tasks/test_frontend_dist.py`, so two modules no longer
    share a name), which now also pins that `dist.swap/` is ignored;
  - `test_stub_gated_tasks_hold_the_exchange_lock`, which derives the
    stub-gated set from `mise.toml`'s `depends`, checks it equals the
    tasks that hold the lock, and checks that each task judging its
    command still fails when the command fails;
  - pins in `test_mise`, `test_sources`, `test_task_freshness` and the
    cold-state tests.
- The exchange tests run on both platforms with the real exchange call
  and no skip condition. One wraps the platform function and asserts a
  single call with the swap directory and `dist/`, which a two-rename
  swap would fail.
- Shared test support: `c_library_doubles.py`, `fake_frontend_build.py`
  (the fake Vite build names assets by a hash of their sources),
  `flock_probes.py` (one non-blocking probe in place of three copies)
  and `stub_gated_tasks.py` (one list in place of two).
- Integration: `tests/integration/tasks/test_frontend_dist_freshness.py`
  runs real mise over the publish. It checks that an unchanged rerun is
  skipped, a source saved mid-build reruns the next one, and a change
  whose exchange or build failed is built again.

### Since the first review

The review (`meta/reviews/prs/297-review-1.md`, verdict COMMENT, no
critical findings) led to 22 commits, each answered on its thread or in
the reply to the review body:

- **Behaviour:** the staged-build `index.html` guard, the per-writer
  temp file in `atomic_write_at`, `EXDEV` reported as unsupported, and
  unsupported messages that name both directories and the
  prerequisites.
- **Structure:** one owner for discarding the staged output, one home
  for the swap name, `Unavailable` as a raising exchange call, one
  stub-gated task list and one flock probe.
- **Tests:** a failing command fails each task that judges it, the two
  untested cleanup branches of `_remove_if_empty`, and the no-`fcntl`
  branch of the blocking holds. Each was confirmed by a mutation that
  made it fail.
- **Docs:** the unbounded wait, a direct `npm run build`, a failed build
  being built again, the ruled-out environments, and several wording
  fixes.

### Planning documents

The first seven commits add the research, plan and plan-review
documents. The plan's Decision Log (D1–D18) records the choices the code
enforces. Later commits record each phase's progress, the
measurements, the validation, the work item update (status
`in-progress`, every criterion ticked except the three tied to
Requirement 3 and the CI criterion), and the PR review.

## Context

- Work item: `meta/work/PP-1011-stop-the-frontend-build-racing-the-dist-assert.md`
  (refined in #295, now merged)
- Plan: `meta/plans/2026-12-14-PP-1011-let-compiles-run-alongside-the-frontend-build.md`
  (status `done`)
- Research: `meta/research/codebase/2026-12-14-PP-1011-let-compiles-run-alongside-the-frontend-build.md`
- Plan review: `meta/reviews/plans/2026-12-14-PP-1011-let-compiles-run-alongside-the-frontend-build-review-1.md`
  (pass 3: COMMENT, no open findings)
- Validation: `meta/validations/2026-12-14-PP-1011-let-compiles-run-alongside-the-frontend-build-validation.md`
  (result: pass)
- PR review: `meta/reviews/prs/297-review-1.md`
- Measurement records:
  `meta/measurements/build_2026-12-15T090042Z_engywook_cold_devtools.json`
  (reference, before the change) and
  `meta/measurements/build_2026-12-15T093201Z_engywook_cold_devtools.json`
  (cold baseline, after Phases 1–5)
- Parent: PP-953. Builds on PP-959, which added the stub's `wait_for`
  and the `dist/.build-complete` freshness setup.

## Testing

- [x] `mise run test:unit:tasks` passes on this branch's tip (6366
  tests).
- [x] `mise run check` passes on this branch's tip.
- [x] `mise run test:integration:tasks` passes on this branch's tip (88
  tests, including the 4 real-mise frontend freshness tests).
- [x] Bare `mise run` exits 0 end to end on this branch's tip (250.6 s),
  with the `wait_for` kept.
- [x] Real-Vite watcher, by hand, on macOS (APFS) and on Linux (ext4,
  glibc 2.36, in colima), before the review response. A watcher opened
  `dist/` every 10 ms during the build and for 1 s after it: 523
  samples on macOS and 728 on Linux. Every sample read an `index.html`
  byte-identical to the previous or the new build, with every
  referenced asset present, and none found `dist/` or `index.html`
  missing. Afterwards `dist/assets/` matched a fresh build into an empty
  directory, and both platforms built byte-identical output.
- [x] `tasks/README.md` "System prerequisites" read through by hand.
- [x] No cold-run cost: `measure:compare-builds` from the reference
  (median 510.8 s) to the cold baseline (median 480.2 s) reports
  `conditions match` and `-30.5 s (×0.940), beyond noise`. Two caveats:
  one reference run failed an unrelated test and nextest cancelled the
  rest of `test:unit:cli`, which shortened that run; and the IDE's CPU
  time fell between the records. So read this as "no slowdown", not as
  a speed-up.
- [ ] CI `test-unit` passes on `ubuntu-latest` and `macos-latest`,
  which runs the exchange tests with the real `renameat2` and
  `renamex_np`. This is the work item's one remaining open criterion,
  and it waits on this PR's CI.

## Notes for Reviewers

- **Why the `wait_for` stays (D18).** In the warm runs (three bare
  `mise run`s after touching `src/main.tsx`: 262.1, 226.9 and 313.4 s),
  the stub started 30–59 s after `build:frontend` ended, because it was
  waiting for one of mise's eight job slots. In the cold runs it started
  35–46 s after. The stub-gated compiles then queued for slots of their
  own and finished well before the run ended on `test:unit:cli`. So
  dropping the wait could move the wall clock only by noise. The user
  had decided before measuring to stop the gate if the baseline showed
  this, so no candidate runs were taken. The three criteria tied to
  Requirement 3 stay unticked on purpose.
- **What the change still buys.** No reader ever finds
  `dist/index.html` missing. That covers readers no task ordering can
  reach: rust-analyzer's `build.rs` assert, a direct `cargo` build, the
  dev-frontend server and a second concurrent `mise run`. A stub from
  another run that races the build can no longer overwrite the real
  `index.html`. One gap remains outside `tasks/`: a `rust-embed` walk
  can still fail once with "File should be readable" if an exchange
  lands mid-walk. The work item's Assumptions record this.
- **The trade-off, and why the wait has no deadline.** The exchange
  waits for every stub-gated task already holding the lock, for its
  whole command, and `flock` gives it no priority. A hung reader in a
  concurrent `mise run` therefore stalls `build:frontend` until it ends.
  A deadline was rejected: a healthy reader (the contract suite against
  the live tracker, or clippy queued on cargo's build-directory lock)
  can hold the lock for minutes, so a deadline short enough to end a
  hang would also fail a slow but healthy run. The waiting line says
  how to end the wait. The locks do not reach readers outside `tasks/`,
  a direct `npm run build`, or, across concurrent `mise run`s, the tasks
  that depend on `build:frontend` directly. The README lists each gap.
- **Platform support narrows.** Frontend builds on a filesystem or C
  library without the exchange now fail with a clear message rather
  than racing, and there is no fallback. Every CI runner and release
  job (`macos-latest`, APFS) supports it.
- **Two flaky tests, both older than this PR**, were seen during the
  measurement runs:
  `design-adapters::spawn_properties::the_child_s_streams_are_redirected_to_the_bootstrap_log`
  (panics on `out-marker`), and a race in `test:integration:research`
  where `cli/target/debug/accelerator-research` went missing while
  another cargo invocation replaced it. If either shows up in CI, it is
  not this change.
- **Validation's remaining nits** are left as they are. D18's "Enforced
  at" anchor points at the `[tasks."build:frontend:stub"]` table
  header, not the `wait_for` line. And each commit lands tests with
  code, so the red step cannot be seen in history.

https://claude.ai/code/session_01HEhrwWEkmiFwNJz1ywBP7s
