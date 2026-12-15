---
type: "plan-validation"
id: "2026-12-14-PP-1011-let-compiles-run-alongside-the-frontend-build-validation"
title: "Validation Report: Let compiles run alongside the frontend build Implementation Plan"
date: "2026-12-15T11:00:44+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
parent: "work-item:PP-1011"
target: "plan:2026-12-14-PP-1011-let-compiles-run-alongside-the-frontend-build"
tags: ["build-system", "frontend", "reliability"]
last_updated: "2026-12-15T11:00:44+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Let compiles run alongside the frontend build Implementation Plan

Validated at `koprnrmx` (`cc0a7235b6`). The diff runs from the plan's last
revision, `yzrkssqw` (`d846a05e97`), to `koprnrmx`. The supporting documents
were the work item
`meta/work/PP-1011-stop-the-frontend-build-racing-the-dist-assert.md` and the
plan review
`meta/reviews/plans/2026-12-14-PP-1011-let-compiles-run-alongside-the-frontend-build-review-1.md`.
Pass 3 of that review gave a COMMENT verdict with no open findings.

### Implementation Status

✓ Phase 1: Atomic directory exchange primitive. Fully implemented.
✓ Phase 2: Swap directory housekeeping. Fully implemented.
✓ Phase 3: The stub writes through one handle on `dist/`. Fully implemented.
✓ Phase 4: Stub-gated tasks hold the exchange lock shared. Fully
  implemented.
✓ Phase 5: `build:frontend` publishes through the exchange. Fully
  implemented.
✓ Phase 6: Measure, then drop the `wait_for` only if it is faster.
  Implemented along the gate-failed branch. The user decided in advance
  to stop the gate early once the baseline showed the `wait_for` never
  binds. No candidate set was taken, and the `wait_for` stays (D18). The
  work item's Requirement 3 says "Outcome: not landed…". This is the
  intended, user-approved outcome, not a deviation.

### Automated Verification Results

Re-run for this validation:

✓ `mise run check` exited 0. It covers format, lint and types across all
  components, plus public-api.
✓ `mise run test:unit:tasks` passed 6350 tests in 55 s. That includes:
  - every `test_directory_exchange`, `test_frontend_dist` (shared and
    config pins), `test_locking`, `test_files` and `test_build` test;
  - `test_stub_gated_tasks_hold_the_exchange_lock`;
  - the `test_task_freshness` pins;
  - `test_mise`.
✓ `mise run test:integration:tasks --filter frontend_dist` passed all
  4 real-mise tests: unchanged rerun skipped, mid-build save reruns,
  failed exchange rebuilt, failed build rebuilt.

Reported, not re-run here:

✓ Bare `mise run` last exited 0 in 297.4 s, with the `wait_for` kept.
  This validation took no timing measurements.

### Code Review Findings

#### Matches Plan:

- `tasks/shared/directory_exchange.py`:
  - `renamex_np(RENAME_SWAP)` and `renameat2(AT_FDCWD, …,
    RENAME_EXCHANGE)` are called through `ctypes`.
  - `EINVAL`, `ENOTSUP` and `ENOSYS` raise
    `UnsupportedDirectoryExchangeError` with `atomic directory exchange
    is unsupported` and the errno name. Any other errno raises a plain
    `DirectoryExchangeError` without the phrase.
  - A library that cannot be loaded, or that lacks the call, is reported
    when the exchange runs, naming the loader error or the function (D1
    to D3).
- `tasks/shared/frontend_dist.py` models `FrontendDist` with a `live`
  directory, a derived `swap`, an `exchange_lock` and a `publish_lock`.
  - `publish` takes the publish lock first. It then discards `dist.swap/`
    and stamps the build into it.
  - Only after that does it take the exchange lock exclusively. Under
    that lock it makes sure `dist/` exists, tolerating `EEXIST`, and
    exchanges. A failed exchange is cleaned up inside the lock: the
    staged output is discarded, and a `dist/` the run made is removed
    only if it is empty.
  - Any failure after staging also discards the staged output outside
    the lock.
  - This order matches Requirements 1, 4, 9, 11 and 12, and D12 to D16.
- The stub works through one directory handle: `os.stat` and
  `atomic_write_at` both go through `dir_fd`, and so does `os.replace`
  (Requirement 5, D6).
- `held_shared_flock` and `held_exclusive_flock` call `on_wait` once
  before blocking. They import `fcntl` lazily and have no `mkdir`
  fallback. `ENOLCK`, `ENOTSUP` and `EOPNOTSUPP` raise
  `UnsupportedFlockError` naming the lock file (D8).
- `held_for_compiling` catches `UnsupportedFlockError` only around taking
  the lock. In that case it warns and compiles unlocked (D10).
- All seven stub-gated tasks wrap their command in `held_for_compiling()`
  and judge exit codes after the lock is released:
  - `lint:server:check` and `lint:server:fix`;
  - `lint:cli:check` and `lint:cli:fix`;
  - `pup:check`;
  - `test:integration:pup` and `test:integration:tracker-contract`.
- A test derives the stub-gated set from `mise.toml`'s `depends` and
  checks it equals the tasks that hold the lock. Another runs each task
  with a command that succeeds, exits non-zero or raises
  `UnexpectedExit` (D11).
- The swap directory is ignored by exact name in all four places:
  `.gitignore`, `biome.jsonc`, `_BUILD_OUTPUT` and `COLD_DELETIONS`. The
  `measure:build` help text and README name it too (Requirements 8 and
  10, D4 and D5).
- The lock files are under `.accelerator/tmp/build/`, outside `dist/` and
  `dist.swap/`. They are ignored by `.accelerator/tmp/.gitignore`, and a
  `pathspec` test pins this (D9).
- `build.frontend` runs `npm --prefix … run build -- --outDir <swap>` and
  leaves `vite.config.ts` untouched (D17).
- `mise.toml` and `test_mise.py` are as Phase 5 left them:
  - the stub's `wait_for` is kept;
  - `types:frontend:check` keeps its own `wait_for`;
  - `_NEEDS_REAL_BUILD` pins every task that reads the real output,
    including both docker e2e lanes.
- `tasks/README.md` is updated in three places:
  - the freshness contract;
  - a new "The frontend build's exchange" subsection, which covers both
    locks, both waiting lines, the trade-off, and the readers the lock
    cannot reach;
  - "System prerequisites", which names `renameat2`/`RENAME_EXCHANGE`
    with glibc 2.28+ or musl 1.2.6+, `renamex_np`/`RENAME_SWAP` on macOS
    10.12+, and every ruled-out environment. The musl floor was checked
    on musl 1.2.5 and 1.2.6, as the Phase 5 docs commit message records.
- Every work-item acceptance criterion except those for Requirement 3
  maps to a test that exists and passes:
  - exchange called once, with the swap directory and `dist/`;
  - inode carried over to the swap directory;
  - reader thread through a `dir_fd` handle;
  - no leftover assets;
  - first run, placeholder swapped out, stub racing alongside, and
    `EEXIST` from another creator;
  - swap directory lifetime;
  - stamp ordering, and the live stamp untouched until the exchange;
  - each failed-exchange errno and the missing symbol;
  - failed exchange with no `dist/`;
  - failed build step and SIGKILL;
  - the R11 lock tests and the R12 publish-lock tests;
  - the stub's three states and its race;
  - the ignore and Biome pins;
  - the real-mise reruns.
- Every Decision Log "Enforced at" anchor matches the code. Every "Pinned
  by" test exists, except the one under Potential Issues.
- Comment policy: the new production and support modules have no
  comments. The only additions are a justified `# noqa: BLE001` in a test
  thread wrapper and a section divider in `test_build.py`, which follows
  that file's existing style.
- DDD: the code names domain concepts:
  - `FrontendDist`, `publish`, `ensure_placeholder` and
    `held_for_compiling`;
  - `DirectoryExchange` and `Unavailable`;
  - the "staged output" and "swapped-out tree".
- The Phase 6 record is truthful and consistent. The work item's
  Verification Results, the plan's Phase 6 criteria and D18 agree on:
  - the gate was stopped early by the user's prior decision;
  - the cold baseline `build_2026-12-15T093201Z_engywook_cold_devtools`
    and the reference `build_2026-12-15T090042Z_engywook_cold_devtools`,
    both committed under `meta/measurements/`, as `tasks/README.md`'s
    re-measure rule describes;
  - the warm figures (262.1, 226.9 and 313.4 s);
  - the stub started 30 to 59 s (warm) or 35 to 46 s (cold) after
    `build:frontend` ended, so the `wait_for` never bound;
  - the `wait_for` is kept.

#### Deviations from Plan:

- Phase 6's first automated criterion is ticked although no candidate
  records exist. The tick is annotated "Not applicable: the gate was
  stopped early…". This is consistent with the user's decision. It is a
  recording choice, not a defect.
- The real-mise test for a failed exchange uses `EACCES` only, not each
  errno and the missing symbol. The plan specifies this. For every
  failure mode, the unit tests show the live stamp's mtime is unchanged,
  and that is what drives mise's rerun.
- The reader thread stats every file of the output its `index.html`
  matched, rather than parsing the references out of `index.html`. That
  set contains every referenced asset, so the check is at least as
  strong.

#### Potential Issues:

- **Low: stale "Pinned by" in D15.** The plan's Decision Log D15 names
  `TestTheExchangeLock::test_an_exchange_with_the_lock_free_says_nothing_of_waiting`.
  That test was renamed to
  `test_a_publish_with_both_locks_free_says_nothing_of_waiting` in
  `kmprkyrx` ("Make a second frontend publish wait for the first"), and
  D15 was not updated.
- **Low: work-item hygiene.**
  `meta/work/PP-1011-stop-the-frontend-build-racing-the-dist-assert.md`
  still has `status: "draft"`, and every acceptance criterion is still
  an unticked `- [ ]`, though the criteria are met.
- **Nit:** the retained `test_mise.py` assertion message says the stub
  stays ordered "until measurement shows compiles finish sooner alongside
  it". That still holds as a condition for the future, but measurement
  has now been done and showed no gain.
- **Nit:** D18's "Enforced at" anchor is the table header
  `[tasks."build:frontend:stub"]`, not the `wait_for` line it is about.
- **Info, TDD:** each commit lands tests and code together, so the red
  step cannot be confirmed from history. Test names describe behaviour
  and the seams are injected, which fits a test-first flow.

### Manual Testing Required:

1. CI (pending, not failed):
   - [ ] CI's `test-unit` job passes on both `ubuntu-latest` and
     `macos-latest` (Phase 1 manual criterion and the work item's CI
     criterion). It is open because no push has been authorised. Nothing
     in this validation suggests it would fail: the Linux exchange path
     was hand-checked on ext4 under glibc 2.36, and the real-exchange
     tests have no skip condition.

2. Already verified by hand and recorded in the work item:
   - [x] Real-Vite watcher, on macOS APFS (523 samples) and on Linux ext4
     in colima (728 samples).
   - [x] `tasks/README.md` prerequisites read-through.
   - [x] Phase 4 lock probe on macOS and Linux, and the Phase 5
     `dist.swap/` and release-SPA checks.
   - n/a: concurrency under `mise run`, on both platforms. It does not
     apply because the `wait_for` stays.

### Recommendations:

- Correct D15's "Pinned by" to
  `test_a_publish_with_both_locks_free_says_nothing_of_waiting`.
- Bring the work item up to date when the PR is raised: set its status,
  and tick the criteria that are met.
- Optionally reword the `test_mise.py` assertion message to say the
  `wait_for` stays because measurement found no gain.
- Push when authorised, and confirm `test-unit` is green on both legs.
