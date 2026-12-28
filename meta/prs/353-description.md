---
type: "pr-description"
id: "353"
title: "[draft-gtwq46] Classify the launcher lock path only by positive observations"
date: "2026-12-27T21:01:49+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "work-item:PP-1082"
parent: "work-item:PP-1082"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/353"
pr_number: 353
tags: ["build-system", "ci", "flakes", "bootstrap", "bash-3.2", "macos"]
revision: "8086f67b"
repository: "accelerator"
last_updated: "2026-12-27T23:53:52+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [draft-gtwq46] Classify the launcher lock path only by positive observations

## Summary

When a `mkdir` of the launcher cache lock fails, `acquire_lock` in
`bin/accelerator` checks whether the lock path holds something other
than a directory. It did that with `[[ -L ]] || [[ -e && ! -d ]]`. The
`-e` and `-d` tests are two separate `stat`s. If a release or a
dead-owner reclaim removes the lock directory between them, a healthy
lock reads as unusable, and the waiter exits 1 with "cannot create the
launcher cache lock". This PR makes the check use only positive
observations (`-L -f -p -S -b -c`). Each of those is false for both a
directory and a missing path, so no interleaving can misread a lock
directory.

This is the whole of draft-gtwq46: the research, the plan and its
review, the two code commits, the verification and the validation. The
item is set to done.

## The race and its evidence

- **CI failure.** `test_concurrent_cold_cache_slow_downloader_all_succeed`
  failed on macOS in run 52111435318, job 161135326512
  ("release-guard-canary-macos / baseline / macos-latest / rep 7"),
  with `accelerator: cannot create the launcher cache lock:
  …/root1/bin/.accelerator-lock-darwin-arm64`.
- **Why it is this race.** Nothing else in the repository prints that
  message, and nothing in that test can put a non-directory at the lock
  path. `release_lock` and the reclaim arm both remove the lock with
  `rm -f pid; rmdir`. An `rmdir` that lands between `-e` and `-d` gives
  exactly this failure. The window dates from PP-720, which narrowed
  an earlier `[[ -d ]]` race to the gap between two `stat`s but did not
  close it.
- **Local reproduction** (Apple M4 Max, macOS Darwin 25.3.0,
  `/bin/bash` 3.2.57, from the research): the pre-fix check, run by four
  workers against a directory that a fifth process creates and removes
  in a loop, misread it in 164 of 100,000 checks (2,835 of 2,019,365 in
  a 10 s run). The pre-fix lock loop with a 2 ms poll failed 12 of 24
  workers with the CI message. Swapping the order to `! -d` then `-e`
  only mirrors the window onto a competitor's `mkdir` (98 of 100,000).
  The real lane did not reproduce it: 21 runs of the slow-downloader
  test all passed.
- **Inferred, not observed.** The CI log holds only the final message.
  The fix's effect on that failure is inferred from the code and the
  harness, not observed on a runner.

## Changes

### The check (`bin/accelerator`)

- The check is now a named function, `lock_path_is_unusable`, of six
  single positive observations: `-L` first (because the others follow
  symlinks), then `-f`, `-p`, `-S`, `-b` and `-c`. `acquire_lock` makes
  no `-e` or `-d` test of the lock path any more.
- Every kind the old check refused is still refused. Device nodes,
  which the old check refused via `-e && ! -d`, are now refused by
  `-b` and `-c`. A device node the check missed could never be
  reclaimed and would stall every waiter for the whole budget.
- The check runs only in the lock-wait loop of the cold path, after a
  failed `mkdir`. It now makes at most six `stat`s instead of three.
  Warm invocations never reach it.

### The `ACCELERATOR_LOCK_SEAM` test hook

- When `ACCELERATOR_LOCK_SEAM` names an executable, `acquire_lock` runs
  it with `0` after each failed attempt to take the lock and with `k`
  before the check's `k`-th observation, and waits for it to exit. The
  hook never runs in the attempt that takes the lock. This is the only way a
  test can drive each interleaving deterministically: nothing can run
  between the tests of a single `[[ ]]` compound.
- **Why it is safe to ship:**
  - There is a precedent. `ACCELERATOR_BOOTSTRAP_DOWNLOADER` already
    runs an executable named by an environment variable at the same
    cold-path stage.
  - It adds no new capability. Anyone who controls the bootstrap's
    environment can already run code through `BASH_ENV`, `PATH` or the
    downloader seam. The header comment says so.
  - It is inert when unset or empty. `lock_seam` is chosen once at
    startup, like `fetch`. With the variable unset or empty it is `:`,
    so an empty value cannot print "command not found" on every poll.
  - It runs on the cold path only, inside the lock-wait loop.
  - It runs only as an external command. The bootstrap `exec`s it in a
    subshell, so the value cannot name a builtin such as `source` or a
    function of the script and run inside the bootstrap shell. The
    downloader seam now runs the same way.
  - It reads nothing from stdin and sends its stdout to stderr, so it
    cannot touch the hook payload or the streams that hooks and `!`
    preprocessor sites consume. A test pins both redirections.

### Tests (`tests/integration/`)

- `support/lock_seam.py` (new, stdlib-only) holds the scenario
  vocabulary (`Rule`, `AfterFailedAttempt`, `BeforeObservation`,
  `AttemptsAfter`, `Release`, `MakeUnclaimed`, `ClaimFor`,
  `EmptyClaim`). Decoding refuses an unknown action or trigger. Run as
  `python -S` through a `/bin/sh` stub, it is also the seam program
  that plays a scenario. A self-check at setup catches a stub that
  cannot start.
- New entrypoint tests:
  - the plain run reaches the last declared observation;
  - a waiting bootstrap is unchanged with the seam unset and with it
    set to `""` (exit 0, one sleep, empty stderr);
  - a lock removed before, and a lock created before, each of
    observations 2 to 6 waits and succeeds;
  - the live-owner reset, driven by failed attempts rather than sleeps
    (11 failed attempts with `ACCELERATOR_LOCK_MAX_WAIT=5`, derived
    from the scenario's named stretches);
  - five more non-directory kinds fail fast: regular file, FIFO,
    socket, symlink to a file, dangling symlink (the symlink to a
    directory stays covered by `test_symlink_lock_path_fails_fast`,
    which also checks that reclaim did not follow the symlink);
  - character and block device nodes read as unusable at the check
    (the block-device case skips, saying `-b` goes untested, on a host
    with no block node under `/dev`);
  - a seam value naming a builtin or a bootstrap function does not run
    in the bootstrap shell, for both the lock and the downloader seam;
  - the lock seam cannot write to the bootstrap's stdout or read its
    stdin;
  - a static guard that the check consists only of hooked positive
    observations, and that neither `acquire_lock` nor any function it
    reaches tests the lock path with `-e` or `-d` in any spelling
    (`[[ ]]`, `[ ]`, `test`, quoted or not, braced or not). Tests run
    the guard against mutated copies of the bootstrap: it refuses each
    such test and an unhooked observation, and accepts reformatting.
- The commit that adds the seam pinned the pre-fix misread as a known
  defect (removal before `-d`). The fix commit flipped it to a pass.

## Verification

### Stress harness

The harness is a scratch script, not committed. One process loops
`mkdir; rmdir` on a temporary lock path. Four checkers each run 25,000
checks (250,000 for the long run) of `lock_path_is_unusable`, extracted
from the given revision with `sed` and guarded by `declare -F`. Command:
`/bin/bash lock-stress.sh <copy of bin/accelerator> <checks per checker> 4`.
Machine: Apple M4 Max (16 cores), macOS Darwin 25.3.0,
`GNU bash, version 3.2.57(1)-release (arm64-apple-darwin25)`. There was
no load-generating command; other work kept the machine busy.

| Check | Revision | Attempts | Misreads | 1-min load |
|---|---|---|---|---|
| pre-fix (refactored) | `0b39eb38` | 100,000 | 73 | 19.50 |
| fixed | `087fd587` | 100,000 | 0 | 19.50 |
| fixed | `087fd587` | 1,000,000 | 0 | 18.02 |
| pre-fix (refactored) | `0b39eb38` | 100,000 | 271 | 31.57 |

### Local checks

- `mise run test:integration:entrypoint`: 116 passed.
- `mise run check`: exits 0.
- The slow-downloader test passed five runs out of five. It rarely
  failed before the fix either, so this shows no regression rather
  than proving the fix.
- Mutation checks: dropping each observation in turn fails exactly the
  matching fail-fast or device case.
- **Local deviation.** Bare `mise run` exits 1 on this machine only in
  `test:unit:cli`, on three hickory-resolver DNS tests
  (`fetch_web::localhost_is_rejected_on_the_address_the_real_resolver_answers`
  and two in `research-adapters::host_resolver`). They fail the same way
  on unmodified `main` here (a zoned link-local IPv6 nameserver), and
  this PR touches nothing under `cli/`. A separate work item is fixing
  them. Every other lane passed, and CI runs them.

### macOS CI timings

From this PR's first CI run (run 52171763389, `macos-latest`
integration leg, revision `ee3d0dd0`) against main's latest
(run 52162233943):

- Entrypoint lane wall time: 348.5 s for 102 tests, against 255.3 s
  for 79 tests on main.
- `test_a_live_owner_resets_the_lock_wait`: about 51 s at twenty
  live-owner attempts, against the seam tests' 60 s timeout. The user
  decided on 2026-12-27 to cut the live-owner stretch to 3, and the
  work item's acceptance criterion now says so
  (`ACCELERATOR_LOCK_MAX_WAIT=5`, 5, 3 and 3 failed attempts). The
  test still fails with "timed out" when the `waited=0` reset is
  replaced by `:`. It takes about 12 s locally and runs under the
  shared 60 s seam timeout, with no timeout of its own.

## Not in scope

- Redesigning the `mkdir`-plus-pid-file lock.
- The accepted residual that a dead-owner reclaim can remove a newer
  owner's lock.
- Post-merge monitoring of the CI flake, which belongs to PP-1024.

## References

- Work item: `meta/work/PP-1082-stop-acquire-lock-reading-a-just-released-lock-as-unusable.md`
  (draft `draft-gtwq46` when this PR was raised, promoted to PP-1082 on
  2026-12-27)
- Research: `meta/research/codebase/2026-12-27-draft-gtwq46-acquire-lock-classification-race.md`
- Plan: `meta/plans/2026-12-27-draft-gtwq46-stop-acquire-lock-misreading-a-released-lock.md`
- Validation: `meta/validations/2026-12-27-draft-gtwq46-stop-acquire-lock-misreading-a-released-lock-validation.md`
