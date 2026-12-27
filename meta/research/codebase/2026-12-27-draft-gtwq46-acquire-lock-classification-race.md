---
type: "codebase-research"
id: "2026-12-27-draft-gtwq46-acquire-lock-classification-race"
title: "Does acquire_lock's unusable-lock check misread a just-released lock as unusable?"
date: "2026-12-27T16:17:44+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "draft-gtwq46"
parent: "work-item:draft-gtwq46"
topic: "Does acquire_lock's unusable-lock check misread a just-released lock as unusable?"
tags: ["research", "codebase", "bootstrap", "bin-accelerator", "acquire-lock", "flakes", "bash-3.2", "macos"]
revision: "1977890bad57b909602db2380703e6729f15dea6"
repository: "accelerator"
last_updated: "2026-12-27T16:17:44+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Does acquire_lock's unusable-lock check misread a just-released lock as unusable?

**Date**: 2026-12-27T16:17:44+00:00
**Author**: Toby Clemson
**Git Commit**: `1977890b` (code identical to `main` at `f55e5565`, the
pre-fix code)
**Branch**: none (jj workspace `launcher-lock`, on `main@origin`)
**Repository**: accelerator

## Research Question

Does `acquire_lock`'s unusable-lock check in `bin/accelerator`
(`[[ -L ]] || [[ -e && ! -d ]]`) misread a lock directory that another
process removes between the `-e` and `-d` tests as a non-directory? And
is that what failed
`test_concurrent_cold_cache_slow_downloader_all_succeed` on macOS CI
(run 52111435318, job 161135326512) with "cannot create the launcher
cache lock"?

## Summary

**Outcome: Confirmed** (in the sense of draft-gtwq46's Requirement 1).

- **Reading the code shows the interleaving.** The check after a failed
  `mkdir` makes two separate `stat`s of the lock path (`-e`, then `-d`).
  `release_lock` and the dead-owner reclaim both remove the lock with
  `rm -f pid; rmdir`. When the `rmdir` lands between the two `stat`s,
  `-e` is true, `! -d` is true, and the waiter calls `fail`, which exits
  1 with exactly the CI message. Nothing else in the repository prints
  that message, and nothing in the test can put a non-directory at the
  lock path.
- **An unforced local harness reproduces it under `/bin/bash` 3.2.** The
  pre-fix check, run verbatim by 4 workers against a directory that a
  fifth process creates and removes in a loop, misclassified the
  directory as unusable in 164 of 100,000 checks (the earliest first hit
  came at check 286 for one worker). The pre-fix lock loop, run by 8
  concurrent workers taking and releasing the lock, failed 12 of 24
  workers with "cannot create the launcher cache lock" in at most 7,200
  attempts (with the poll sleep shortened to 2 ms). The harnesses only
  create and remove directories, and pid files inside them, at the lock
  path.
- **Causation of the single CI failure is inferred, not observed.** The
  CI log holds only the final message. No other cause can print it in
  this test, but no trace shows the interleaving on the runner.
- **The window is a PP-720 leftover.** PP-720's plan used plain
  `[[ -d ]]`. Its plan review spotted that a released competitor would
  read as fatal and replaced it with `-e && ! -d`, which narrowed the
  race to the gap between two `stat`s but did not close it, and no
  later review noticed.
- **Candidate fix.** Classify only by tests that are each true for a
  non-directory and false for both a directory and a missing path (`-L`,
  `-f`, `-p`, `-S`). In the same harness it misclassified 0 of 100,000
  checks (0 of 1,148,395 in a longer run), and the earlier agent's
  stress run of the lock loop with it had 0 failures in 24,000 attempts.
  Swapping the order to `! -d` then `-e` is not a fix: it misclassified
  98 of 100,000 checks, the mirrored race (a competitor's `mkdir` landing
  between the tests). The candidate is recorded here only; it is not
  applied to `bin/accelerator`.
- **The real lane did not reproduce it locally.** 21 runs of
  `mise run test:integration:entrypoint --filter slow_downloader`, all
  passing, which fits a race measured in microseconds that hits only
  about one in 14 busy macOS CI jobs.

## Detailed Findings

### The check and its two-stat window

`acquire_lock` (`bin/accelerator:376-411`) loops:

```bash
if mkdir "${lock_dir}" 2>/dev/null && claim_lock; then
	lock_held=1
	trap release_lock EXIT INT TERM
	return 0
fi
if [[ -L "${lock_dir}" ]] ||
	[[ -e "${lock_dir}" && ! -d "${lock_dir}" ]]; then
	fail "cannot create the launcher cache lock: ${lock_dir}"
fi
```

- `[[ -e … && ! -d … ]]` evaluates two file tests, each a separate
  `stat(2)` of the path. Bash 3.2 does nothing to make them one
  observation.
- Two code paths remove a lock directory while others poll:
  - `release_lock` (`bin/accelerator:359-364`): `rm -f "${lock_dir}/pid"`
    then `rmdir "${lock_dir}"`.
  - The dead-owner reclaim (`bin/accelerator:400-402`): the same two
    steps, when the pid file names a process that `kill -0` reports dead.
- Interleaving: the waiter's `mkdir` fails because the lock exists; its
  `-e` sees the directory; the holder's `rmdir` removes it; the waiter's
  `-d` sees no path, so `! -d` is true and the waiter fails.
- `fail` (`bin/accelerator:51-54`) prints `accelerator: <msg>` to stderr
  and exits with `abort_status`, which is 1 unless `--fail-safe` is
  passed; the test passes no arguments. The EXIT trap is installed only
  once the lock is held, so a failing waiter removes nothing.
- The `-L` test is separate and is not affected by a directory
  disappearing.

### Nothing else can produce the CI message

- The message appears once in the repository's code, at
  `bin/accelerator:391`. The `cli/` Rust launcher never prints it, and
  this test serves the Python stub launcher anyway
  (`tests/integration/support/installation.py:57-73, 174-190`).
- `lock_dir` is `${cache_dir}/.accelerator-lock-${platform}`
  (`bin/accelerator:356`). The test sets no `ACCELERATOR_CACHE_DIR`, so
  `cache_dir` is `<root>/bin`, matching the CI path
  `…/root1/bin/.accelerator-lock-darwin-arm64`.
- `bin/accelerator` only `mkdir`s, `rmdir`s and `rm -f`s the lock path,
  and writes `pid` inside it (`claim_lock`, `bin/accelerator:369-374`).
  Its other writes go to other names (the probe, the verify shim
  staging, the temporary launcher and signature). The test's fixtures
  (`make_installation`, `new_installation`, `slow_downloader`) create
  nothing at the lock path. So the check can only see a "non-directory"
  there transiently.

### How often the window opens in the test

The test (`tests/integration/entrypoint/test_accelerator_entrypoint.py:784-802`)
starts six bootstraps at once on an empty cache with a downloader that
sleeps 1 s per fetch.

1. All six fail the warm check (`bin/accelerator:445`) and call
   `acquire_lock`.
2. The first holder fetches the launcher and signature (about 2 s), then
   releases.
3. Each of the other five then takes the lock in turn, passes the
   re-check under the lock without fetching (hence exactly two download
   lines), and releases.

So there are up to six releases, five of them back to back, while the
remaining waiters poll every 0.1 s. Each poll forks `mkdir` and `cat`,
which takes far longer than the gap between the two `stat`s, so a
waiter's check rarely coincides with a release. That only happens often
when the runner is busy. The failing CI job ran the entrypoint lane (79
tests, 242 s) alongside the deny, dev, evals, tasks, release-guard,
skill-invocation and conformance lanes on a three-CPU `macos-latest`
runner.

A second removal source exists in this test. The holder's process
`exec`s the stub launcher after releasing, and the launcher exits
quickly. A waiter that read the old pid before the release can find that
process dead and take the reclaim arm, whose `rmdir` can also land in
another waiter's window (see Open Questions for the separate hazard this
arm carries).

### CI evidence

From the job log of run 52111435318, job 161135326512
("release-guard-canary-macos / baseline / macos-latest / rep 7"):

```text
tests/integration/entrypoint/test_accelerator_entrypoint.py:799: AssertionError
E  AssertionError: accelerator: cannot create the launcher cache lock: /private/var/folders/td/…/pytest-9/test_concurrent_cold_cache_slo0/root1/bin/.accelerator-lock-darwin-arm64
E  assert 1 == 0
E   +  where 1 = CompletedProcess(args=['/bin/bash', '…/root1/bin/accelerator'], returncode=1, stdout='', stderr='accelerator: cannot create the launcher cache lock: …')
=================== 1 failed, 78 passed in 242.50s (0:04:02) ===================
```

The assertion loops over the six results and stops at the first
failure, so at least one bootstrap failed; whether others did is not
recorded. The download-count assertion (line 802) was never reached.

### Local reproduction

All runs on one machine: Apple M4 Max, 16 cores, macOS (Darwin 25.3.0),
`/bin/bash` "GNU bash, version 3.2.57(1)-release (arm64-apple-darwin25)".
No load-generating command was used; the machine was already busy with
other work, shown by the 1-minute load averages. The harness scripts are
scratch files, not committed.

Operations on the lock path:

- *Check harnesses* (`micro*.sh`): one flipper process loops
  `mkdir "$lock_dir"; rmdir "$lock_dir"`; the checker processes only run
  the file tests. Nothing else touches the path.
- *Loop harness* (`stress.sh` with `worker.sh`/`worker_fast.sh`): each
  worker sources a copy of `release_lock`, `claim_lock` and
  `acquire_lock` identical to `bin/accelerator` apart from comments
  (checked with `diff`), and loops `acquire_lock; release_lock`. On the
  lock path that is `mkdir`, the `pid` write inside it, `cat pid`,
  `rm -f pid` and `rmdir` (in release and reclaim). `worker_fast.sh`
  replaces `sleep` with `sleep $POLL`.

An *attempt* is one run of the check by one worker (check harnesses) or
one `acquire_lock` and `release_lock` cycle by one worker (loop
harness), summed across workers.

| # | Harness and command | Code | Attempts | Failures | 1-min load (before → after) |
|---|---|---|---|---|---|
| 1 | `micro.sh 10 4` (10 s, 4 checkers) | pre-fix check | 2,019,365 | 2,835 | 22.34 → 25.41 |
| 2 | `micro_swapped.sh 10 4` | `! -d` before `-e` | 1,249,665 | 1,249 | 22.34 → 25.41 |
| 3 | `micro_fixed.sh 10 4` | positive tests (`-L -f -p -S -b -c`) | 1,148,395 | 0 | 22.34 → 25.41 |
| 4 | `micro_bounded.sh 25000 4 prefix` | pre-fix check | 100,000 | 164 (earliest first hit: check 286) | 27.50 → 27.50 |
| 5 | `micro_bounded.sh 25000 4 swapped` | `! -d` before `-e` | 100,000 | 98 | 27.50 → 27.50 |
| 6 | `micro_bounded.sh 25000 4 positive` | positive tests (`-L -f -p -S`) | 100,000 | 0 | 27.50 → 27.50 |
| 7 | `WORKER=worker_fast.sh POLL=0.002 stress.sh lockfns.sh 3 8 300` | pre-fix loop | ≤ 7,200 | 12 of 24 workers failed with "cannot create" | 21.89 → 22.15 |
| 8 | `stress.sh lockfns.sh 1 8 100` (real 0.1 s poll) | pre-fix loop | 800 | 0 (8 of 8 workers OK; 4.5 s) | 27.50 → 25.46 |
| 9 | `WORKER=worker_fast.sh POLL=0.002 stress.sh lockfns_fixed.sh 10 8 300` (earlier agent) | positive tests (`-L -f -p -S -b -c`) | 24,000 | 0 (80 of 80 workers OK; 3 min 36 s) | not recorded |
| 10 | `mise run test:integration:entrypoint --filter slow_downloader`, 21 runs | pre-fix, real lane | 21 lane runs (126 bootstraps) | 0 | 18.11 → 12.62 |

Rows 1-3 and 4-6 show the two-stat window directly: a directory that
only ever exists or does not exist is reported as unusable by the
pre-fix check and by the swapped order, never by the positive tests.
Row 7 shows the window failing whole `acquire_lock` calls. Row 8, with
the real 0.1 s poll and holds that last no time, finished in 4.5 s with
little contention and no failure. Like row 10, it shows that the window
needs many waiters polling across many releases before it is hit. Row 9 was run
by the earlier agent before a network outage cut it off. Its fix was
only ever in the scratch copy `lockfns_fixed.sh` and was never applied
to `bin/accelerator`. It is recorded here as evidence for the candidate,
not as verification of a committed fix.

## Code References

- `bin/accelerator:51-54` - `fail`: prints to stderr, exits
  `abort_status` (1)
- `bin/accelerator:356` - `lock_dir` under `cache_dir`
- `bin/accelerator:359-364` - `release_lock`: `rm -f pid; rmdir`
- `bin/accelerator:369-374` - `claim_lock`: noclobber `pid` write
- `bin/accelerator:376-411` - `acquire_lock`
- `bin/accelerator:389-392` - the unusable-lock check (the race)
- `bin/accelerator:393-408` - live-owner reset, dead-owner reclaim,
  empty-pid advance
- `bin/accelerator:444-464` - `ensure_launcher`: warm check, lock,
  re-check, fetch, release
- `tests/integration/entrypoint/test_accelerator_entrypoint.py:784-802` -
  the failing test
- `tests/integration/entrypoint/test_accelerator_entrypoint.py:261-395` -
  existing lock tests (stale reclaim, regular-file and symlink
  fail-fast, unremovable dead owner, empty-pid advance, decimal ceiling)
- `tests/integration/entrypoint/test_accelerator_entrypoint.py:805-868` -
  the racing-`mkdir` PATH shim and the claim test

## Architecture Insights

- The lock is a `mkdir` lock owned by whoever creates its `pid` file
  under `noclobber`. Every other observation of it (`-e`, `-d`, `cat
  pid`, `kill -0`) is a separate system call that a competitor can
  interleave with. Any decision made from two observations has a window.
- A classification that is safe under interleaving needs each test to be
  decisive on its own: true only for a kind of path that never comes and
  goes in normal use. Positive kind tests (`-L`, `-f`, `-p`, `-S`) have
  that property, because the lock path only ever holds a directory or
  nothing. `-e` and `-d` do not, because their meaning depends on each
  other.
- Tests can drive interleavings deterministically only between steps
  the shell runs separately; nothing can run between the file tests of
  one `[[ ]]` expression. A test seam therefore needs each observation
  as its own step, as draft-gtwq46's Seam test requires. Existing
  precedents for test hooks are the `ACCELERATOR_*` overrides documented
  at `bin/accelerator:19-27` and the PATH `mkdir` shim in the entrypoint
  tests.
- All candidate classifications use only `[[ ]]` file tests that bash
  3.2 supports, so the bash 3.2 floor is not at risk.

## Historical Context

- `meta/work/PP-720-acquire-lock-cannot-classify-mkdir-failures.md`,
  `meta/research/codebase/2026-08-21-PP-720-acquire-lock-mkdir-classification.md`,
  `meta/plans/2026-08-21-PP-720-classify-lock-mkdir-failures.md` -
  PP-720 proposed `[[ -d ]]` after the failed `mkdir` ("directory
  presence is the only portable discriminator"). Its plan's "What We're
  NOT Doing" already records that reclaim is not single-winner and can
  destroy a live holder's directory.
- `meta/reviews/plans/2026-08-21-PP-720-classify-lock-mkdir-failures-review-1.md`
  (lines 46-48, 247) - a major finding, "TOCTOU — classifier misreads a
  released competitor as a fatal 'cannot create' error", led to
  `[[ -e && ! -d ]]`, and the re-review confirmed "the ordering and
  short-circuit are sound". It did not notice that the fix still makes
  two `stat`s.
- `meta/prs/216-description.md` (lines 138-154, 279-283) - introduced
  `claim_lock` for uutils `mkdir` on Ubuntu 26.04, and notes the residual
  "a waiter that reads the pid of an owner who then releases and exits
  can treat it as dead and remove the next owner's lock".
- `meta/work/PP-1024-fix-recurring-flakes-and-schedule-time-driven-checks.md`
  (lines 51-62) and
  `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
  (lines 582-592) - "entrypoint cold cache" is on the flake list with no
  log, marked as possibly PP-1047's uplift-gap failure.
- `meta/work/PP-1047-lanes-that-run-dev-binaries-from-cargo-s-output-path-fail.md` -
  the uplift gap concerns binaries under `cli/target/debug/`, which this
  test does not run (it runs `bin/accelerator` and a Python stub
  launcher), so it cannot explain this failure's message.

## Related Research

- `meta/research/codebase/2026-08-21-PP-720-acquire-lock-mkdir-classification.md`
- `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`

## Open Questions

- **Reclaim can remove a newer owner's lock** (not this item). A waiter
  that reads the pid of a holder that then releases, `exec`s the
  launcher and exits sees that pid as dead. Its reclaim
  `rm -f pid; rmdir` then removes whichever lock is there now, possibly
  a newer owner's. The re-check under the lock prevents a second fetch,
  so the visible effect is extra downloads (the test's download-count
  assertion), not "cannot create". PP-720's plan and PR #216 record it as
  an accepted residual. It is a candidate for a separate item under
  PP-1024 if a download-count failure is ever seen.
- **Whether this race is PP-1024's "entrypoint cold cache" flake.** It
  is the only cause found that prints this test's failure message, and
  PP-1047's uplift gap cannot, but the flake list entry has no log to
  compare. This belongs to PP-1024.
- **Linux.** The window is in the shell, not in macOS, so it can exist on
  Linux too; it was not investigated (out of scope).
