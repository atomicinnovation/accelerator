---
type: "work-item"
id: "PP-1082"
external_id: "PP-1082"
aliases: ["draft-gtwq46"]
title: "Stop acquire_lock reading a just-released lock as unusable"
date: "2026-12-27T13:53:11+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "done"
kind: "bug"
priority: "high"
parent: "work-item:PP-1024"
relates_to: ["work-item:PP-720", "work-item:PP-1022", "work-item:PP-1080", "work-item:PP-1074", "work-item:PP-716", "work-item:PP-1047"]
tags: ["build-system", "ci", "flakes", "bootstrap", "bash-3.2", "macos"]
last_updated: "2026-12-27T23:53:52+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1082: Stop acquire_lock reading a just-released lock as unusable

**Kind**: Bug
**Status**: Done
**Priority**: High
**Author**: Toby Clemson

## Summary

`acquire_lock` in `bin/accelerator` can fail a waiting bootstrap with
"cannot create the launcher cache lock" when the lock is healthy. It
makes separate tests of the lock path, and when the lock is removed
between its existence test and its not-a-directory test, a lock that
was a directory reads as a path that is not a directory. The waiter then fails instead of retrying. On macOS
CI this failed `test_concurrent_cold_cache_slow_downloader_all_succeed`;
in use, it can fail one of several Claude Code sessions that start
together on a cold launcher cache.

## Context

**Occurrence.** One failure, on a `macos-latest` runner, in a CI
experiment that repeats `main`'s integration tests:

| Field | Value |
|---|---|
| Run | 52111435318, "release-guard-canary-macos / baseline / attempt 7" |
| Job | 161135326512, "release-guard-canary-macos / baseline / macos-latest / rep 7" |
| Code | experiment head `c8e44597`, on `main` at `35e6e833`; `bin/accelerator` and the entrypoint tests are unchanged between `35e6e833` and `f55e5565`, the *pre-fix code* the fix is measured against |
| Lane | `test:integration:entrypoint` |
| Test | `tests/integration/entrypoint/test_accelerator_entrypoint.py::test_concurrent_cold_cache_slow_downloader_all_succeed` |
| Assertion | `assert result.returncode == 0` (line 799): `assert 1 == 0` |
| Process | `/bin/bash …/root1/bin/accelerator` (bash 3.2 on macOS) |
| stderr | `accelerator: cannot create the launcher cache lock: …/test_concurrent_cold_cache_slo0/root1/bin/.accelerator-lock-darwin-arm64` |

The test starts six bootstraps at once on an empty cache, with a
downloader that sleeps 1 s, and expects all six to succeed with exactly
one download of the launcher and one of its signature. One of the six
exited 1 with the message above. The message comes from `acquire_lock`'s
check for a lock path that `mkdir` can never create; nothing in this test
puts a non-directory at that path.

PP-1022's CI experiments compare candidate configurations, each named
by a *slug*, by repeating `main`'s integration job; one failed
repetition drops (rules out) a slug. This failure ruled out the
`release-guard-canary-macos` slug, so the flake costs CI experiments as
well as pull-request jobs. It was the only failed test across the
slug's 14 repetitions launched on 2026-12-27 (seven baseline, seven
candidate); the slug's other failed runs ended in cancellation with no
failed test, so the observed rate is about one in 14 macOS integration
jobs or lower.
PP-1024's Requirements (copied from the PP-1014 research's flake list)
name an "entrypoint cold cache" flake with no log, and note it may be
the uplift-gap failure PP-1047 fixed (a lane running a dev binary from
`cli/target/debug/` while a concurrent build replaces it); this race is
a second candidate.

**Likely cause (to be confirmed by research).** After a failed `mkdir`,
the loop runs:

```bash
if [[ -L "${lock_dir}" ]] ||
	[[ -e "${lock_dir}" && ! -d "${lock_dir}" ]]; then
	fail "cannot create the launcher cache lock: ${lock_dir}"
fi
```

`-e` and `! -d` are two separate checks of the path. When the holder's
`release_lock` (`rm -f pid; rmdir`) or another waiter's dead-owner
reclaim removes the directory between them, `-e` sees the directory and
`! -d` sees no path, so the waiter fails. A holder releases the lock once
per bootstrap, and in this test all six take the lock in turn while the
others poll every 0.1 s. The window is a few microseconds, so the race
should be rare unless the runner is busy, as macOS CI runners with three
CPUs are when other integration lanes and release builds run alongside.

**Relation to PP-720.** The check came from PP-720 (done, commit
`d93a8726`, "Classify acquire_lock mkdir failures and bound the reclaim
arm"), which made `acquire_lock` fail fast when a non-directory occupies
the lock path. This item is a separate defect that PP-720's fix brought
in: a timing race between two path checks, which PP-720's tests (a
regular file planted at the lock path, with no competing bootstrap) do
not cover. PP-720 is closed and its requirements still hold, so it is not
reopened. Its fail-fast behaviour for a real non-directory must be kept.

## Requirements
### Reproduction

As seen on CI (`macos-latest`): running
`mise run test:integration:entrypoint --filter slow_downloader`
repeatedly, in rare runs (about one in 14 macOS CI integration jobs
or fewer) one bootstrap in
`test_concurrent_cold_cache_slow_downloader_all_succeed` exits 1 with
"cannot create the launcher cache lock". A local run of the filtered
lane is far less likely to hit it, so local reproduction uses the
harness in Requirement 1.

- **Expected**: a waiter that finds the lock directory removed while it
  inspects the lock retries `mkdir`, and every bootstrap succeeds.
- **Actual**: the waiter fails with a message that says the lock path
  is unusable.

### Terms

- *Non-directory*: anything at the lock path other than a real
  directory: a regular file, a FIFO, a socket, a block or character
  device node, or any symlink (including one that points at a
  directory).
- *Wait limit* and *wait counter*: `acquire_lock` counts the 0.1 s polls
  it spends without seeing a live owner, and fails with "timed out
  acquiring the launcher cache lock" when the counter passes the limit
  (300 by default, set in tests by `ACCELERATOR_LOCK_MAX_WAIT`).
- *Live-owner reset*: seeing a live owner sets the wait counter to zero.
- *Empty-pid advance*: an empty or missing pid file adds one to the wait
  counter.
- *Dead-owner reclaim*: a lock whose pid file names a dead process is
  removed and `mkdir` retried.
- *Unusable-lock check*: the condition after a
  failed `mkdir` that fails the bootstrap with "cannot create the
  launcher cache lock" when the lock path holds a non-directory.
- *Pre-fix code*: `bin/accelerator` as on `main` at `f55e5565`.
- *Seam*: the test hook named by `ACCELERATOR_LOCK_SEAM`, defined in the
  Seam test criterion.
- *Refactored pre-fix code*: the pre-fix code plus only the
  behaviour-preserving refactor that adds the seam, or the pre-fix code
  itself when no refactor is needed.
- *Path observations*: the separate shell file tests the unusable-lock
  check makes of the lock path. The pre-fix code's path observations
  are, in order, `-L` (symlink), `-e` (exists) and `-d` (directory).
  *Positive* path observations are those true for some non-directory
  and false for both a directory and a missing path (`-L`, `-f`, `-p`,
  `-S`, `-b`, `-c`).

### Required behaviour

1. Confirm or refute the likely cause by reading `acquire_lock` and
   `test_concurrent_cold_cache_slow_downloader_all_succeed`, and
   reproduce the race locally under macOS `/bin/bash` 3.2.
   Record the outcome in a research document at
   `meta/research/codebase/2026-12-27-draft-gtwq46-acquire-lock-classification-race.md`.
   The outcome is one of four:
   - *Confirmed*: reading the code shows the interleaving, and an
     unforced local harness reproduces it: concurrent workers run the
     pre-fix unusable-lock check or the pre-fix lock loop under
     `/bin/bash` 3.2, the harness and the code under test only create
     and remove directories (and pid files inside them) at the lock
     path, and within at most 100,000 attempts in total at least one
     attempt yields "cannot create the launcher cache lock". An
     *attempt* is one run of the check by one worker (for a harness of
     the check) or one `acquire_lock` and `release_lock` cycle by one
     worker (for a harness of the loop), summed across workers and
     harness runs. A forced
     (seam-driven) interleaving does not count. The fix proceeds.
   - *Revised*: a different cause in the lock code (`acquire_lock`,
     `claim_lock` or `release_lock`); this item is revised to it and
     reviewed again before any fix.
   - *Refuted elsewhere*: a cause outside the lock code; this item
     closes as refuted, with the research document as its output, and a
     new bug is opened under PP-1024.
   - *No cause found*: neither the likely cause nor a different one is
     established (no interleaving is shown by reading, or the harness
     records no failure within 100,000 attempts); the item returns for
     review. *Revised* or *refuted elsewhere* takes precedence when
     reading establishes a different cause.

   Confirmation shows the race can happen; the research document states
   that its causing the single CI failure is inferred, not observed.
2. While a waiter runs the unusable-lock check, the lock path changing
   between a directory and no path, in either direction (removed by a
   release or reclaim, or created by a competitor's `mkdir`), never
   leads to "cannot create the launcher cache lock". The creation
   direction guards against the swapped-order failure in Technical
   Notes.
3. A non-directory at the lock path still fails fast with the same
   message, as PP-720 requires.
4. The dead-owner reclaim, the live-owner reset and the empty-pid
   advance behave as before.
5. `bin/accelerator` stays within the bash 3.2 floor: no associative
   arrays, `${var,,}`, `mapfile` or other bash-4 constructs.

**Scope**: the research document, the unusable-lock check in
`acquire_lock`, the seam hook in `acquire_lock`'s wait loop, and tests
for them. **Not** a redesign of the
mkdir-plus-pid-file lock, the timeout message, the cold-path cache
probe that PP-716 added (it stays, and runs before `acquire_lock`), or
any investigation on Linux.

## Acceptance Criteria
- [x] The research document named in Requirement 1 exists, states
      which of the four outcomes applies by name, names the cause or
      states that none was found, says that the race causing the CI
      failure is inferred, not observed, and says whether the race reproduced locally. For each local
      reproduction attempt or harness run it records the command, the
      failures, the attempts, the machine, the `/bin/bash` version, the
      load-generating command (if any), the 1-minute load average from
      `uptime`, and every operation the harness makes on the lock
      path.
- [x] Which criteria apply depends on the research outcome:
      - *Confirmed*: all criteria below apply.
      - *Revised*: only the research document applies; the remaining
        criteria wait for the revised item's review.
      - *Refuted elsewhere*: only the research document applies, and it
        links the new bug under PP-1024.
      - *No cause found*: only the research document applies, and the
        item returns for review.
- [x] **Seam test.** A test drives the real `acquire_lock` through a cold
      bootstrap with a *seam*: when `ACCELERATOR_LOCK_SEAM` names an
      executable (it is unset in production), `acquire_lock` runs it at
      each hook point with the *hook index* as its only argument and waits
      for it to exit before going on. In each wait loop iteration the hook
      points are: once after `mkdir` has failed and before the
      unusable-lock check (index 0), and before each path observation of
      the check (index *k* before the *k*-th observation). The test's
      executable appends the index to a marker file under the test's
      temporary directory and performs the scenario's action for that
      hook run. `[[ ]]` path observations are shell keywords that nothing
      can run between, so a behaviour-preserving refactor is required to
      make each observation a step the hook can precede, and it lands in
      the same commit as the seam test. The check becomes its own named
      shell function.
      - A *poll* is one wait loop iteration, counted by index-0 runs.
      - A *gap* is the position between observations *k* and *k*+1; its
        hook run has index *k*+1 in the marker file. The test declares the observation count of each
        version it runs against (the pre-fix code has three observations,
        so two gaps: between `-L` and `-e`, and between `-e` and `-d`).
      - *Plain run*: starting with a lock directory held by a live owner,
        which the test releases at index 0 of the second poll, the
        bootstrap exits 0 and the highest hook index in the marker file
        equals the declared count. A version with an undeclared
        observation fails here.
      - Each scenario runs once per declared gap, and its gap action fires
        once, the first time that gap is reached.
      - *Removal*: the lock directory, with a live owner's pid file, is
        present when `mkdir` fails, and the test removes it at the gap.
        Against the refactored pre-fix code the case at the gap between
        `-e` and `-d` asserts a non-zero exit and output containing
        "cannot create the launcher cache lock"; every other gap passes or
        is not reached. Against the fix, every reached gap passes, and the
        pre-fix assertion is replaced by the passing one.
      - *Creation*: a pre-planted lock directory makes `mkdir` fail; the
        test removes it at index 0 of the first poll, creates a directory
        with an empty pid file at the gap, and removes that directory at
        index 0 of the third poll after the one in which it was created.
        Every reached gap passes against both the refactored pre-fix code
        and the fix.

      A gap is *not reached* only when its marker is absent because the
      check stopped early (for example, `-e` reporting a missing path
      skips `-d`); every scenario reaches at least one gap. A reached
      case passes when the bootstrap exits 0 holding no lock afterwards
      and its output contains neither "cannot create the launcher cache
      lock" nor "timed out". From the fix's commit on, a test reads the
      unusable-lock check from `bin/accelerator` and asserts that it consists only of single
      positive path observations (`-L`, `-f`, `-p`, `-S`, `-b`, `-c`), each preceded
      by a hook point, with no `-e`, no `-d` and no compound `[[ … && …
      ]]` in that function, and that `acquire_lock` makes no `-e` or
      `-d` test of the lock path outside it, so no observation can
      bypass the seam. With `ACCELERATOR_LOCK_SEAM` unset, and again set
      to an empty string, a cold bootstrap that waits on a lock held by
      a live owner and then released exits 0 with empty stderr. The
      refactor and the seam test land in a commit before the fix, at
      which every other entrypoint test passes.
- [x] The seam test, the fail-fast cases and the direct live-owner reset
      test pass
      on macOS with `bin/accelerator` run by `/bin/bash` 3.2, as the
      entrypoint tests run it.
      (2026-12-27: satisfied by the PR's required checks at merge: the
      merge is gated on every check passing. They pass locally under
      macOS `/bin/bash` 3.2.57.)
- [x] **Direct live-owner reset test.** Given a lock directory with an
      empty pid file, when a cold bootstrap runs with
      `ACCELERATOR_LOCK_MAX_WAIT=5` and the test, counting polls through
      `ACCELERATOR_LOCK_SEAM` (not by sleeps), writes a live owner's pid
      (a running process) at hook index 0 of the fifth poll, empties the
      pid file again at index 0 of the third poll after the one in
      which it wrote the owner, and removes the
      lock at index 0 of the third poll after the one in which it emptied
      the pid file, then the bootstrap exits 0 without "timed out".
      Live-owner polls never advance the wait counter, so with the reset
      the counter peaks at 4, and without it the four empty-pid polls
      before the owner and the four after (the last sees no pid file)
      pass the limit.
- [x] Given a regular file, a FIFO, a socket, a symlink to a directory,
      a symlink to a regular file, or a dangling symlink at the lock path, when a cold bootstrap runs
      with `ACCELERATOR_LOCK_MAX_WAIT=300`, then it exits non-zero within
      5 s with output containing `cannot create the launcher cache lock`
      and the lock path, and without "timed out". The existing
      `test_uncreatable_lock_dir_fails_fast` (regular file) and
      `test_symlink_lock_path_fails_fast` (symlink to a directory) cover
      two; FIFO, socket, symlink-to-file and dangling-symlink cases are
      added (macOS
      limits a socket path to about 104 bytes, so the socket may be bound
      by a relative name after changing into the lock's parent
      directory), since a
      fix that classifies by positive path observations changes how
      each kind is detected.
- [x] Given a character device node, or a block device node, at the
      lock path, the unusable-lock check reports the path unusable.
      Creating a device node needs root, so the test runs the check
      itself, read from `bin/accelerator`, against host device nodes:
      `/dev/null` for a character device, and a block device under
      `/dev` where the host has one (skipped where it has none).
- [x] These existing tests stay green: the dead-owner reclaim
      (`test_stale_lock_is_reclaimed`,
      `test_unremovable_dead_owner_lock_terminates_within_budget`), the
      live-owner reset
      (`test_concurrent_cold_cache_slow_downloader_all_succeed`, beside
      the new direct test above), the empty-pid advance
      (`test_empty_pid_lock_advances_budget`,
      `test_leading_zero_ceiling_is_decimal_not_octal`), and
      `test_a_lock_mkdir_reports_as_made_is_never_shared_with_its_owner`
      and `test_concurrent_warm_cache_all_succeed`.
- [x] The bashisms lint, shfmt and ShellCheck report no findings on
      `bin/accelerator`.
- [x] `mise run` (the bare default task) exits 0 end-to-end.
      (2026-12-27: satisfied by the PR's required checks at merge: the
      merge is gated on every check passing. Locally every lane passes
      except three `cli/` hickory DNS tests that fail identically on
      unmodified main on this machine, an environment deviation.)

## Open Questions
- None blocks this item. Whether this race accounts for PP-1024's
  "entrypoint cold cache" entry (beside the PP-1047 candidate PP-1024
  already notes), and whether it can occur on Linux, are PP-1024's
  questions. This item does no extra investigation for them; its
  research document records only what it observes on the way.

## Dependencies
- Blocked by: none
- Blocks: none. PP-1024 is the parent; the parent link alone carries
  the ordering, and no blocks edge is added (see Drafting Notes).
- Post-merge: watching macOS CI for any further "cannot create the
  launcher cache lock" failure after the fix belongs to PP-1024; any
  such failure reopens the question of this item's cause.
- Concurrent edits: no ready, in-progress or in-review item edits
  `bin/accelerator` or the entrypoint test file as of 2026-12-27.
- Environment: the local reproduction needs a macOS machine with
  `/bin/bash` 3.2. No CI runs are needed; the acceptance criteria do not
  depend on `macos-latest` repetitions or on PP-1022's experiment setup.
- Related:
  - PP-720, whose unusable-lock check has the race; its behaviour for a
    real non-directory is kept.
  - PP-716, whose cold-path cache probe runs before `acquire_lock` and
    is kept unchanged.
  - PP-1022, whose `release-guard-canary-macos` slug this failure ruled
    out.
  - PP-1024, the parent, whose "entrypoint cold cache" flake entry this
    race may explain.
  - PP-1047, the other candidate PP-1024 records for that entry.
  - PP-1080 (formerly draft-adaz61) and PP-1074, sibling macOS CI flakes under PP-1024
    found by the same kind of experiment repetitions.

## Assumptions

- The failed bootstrap was a waiter, not the holder: the holder never
  reaches the unusable-lock check after taking the lock.
- Nothing in the test's environment put a non-directory at the lock
  path. The test builds a fresh installation under pytest's `tmp_path`.

## Technical Notes

- `acquire_lock`, `claim_lock` and `release_lock` are in
  `bin/accelerator`. Both `release_lock` and the dead-owner reclaim remove
  the lock with `rm -f "${lock_dir}/pid"` then `rmdir "${lock_dir}"`.
- Any check made of two separate tests of the path has the same window
  in some order. Swapping the order (`! -d` then `-e`) instead fails when
  a competitor's `mkdir` creates the directory between the tests. The
  fix classifies only by tests that are each true for a non-directory
  and false for both a directory and a missing path (`-L`, `-f`, `-p`,
  `-S`, `-b` and `-c`, which keep every kind PP-720 refused failing
  fast), so no interleaving can
  make a directory look unusable, and the check stays a fixed sequence
  of observations that the seam test covers.
- Treating a non-directory observation as transient (retry `mkdir`,
  fail only if it is seen again) is ruled out: its second check has
  the same two-test window, and it adds a re-check the seam test would
  also have to cover.
- Classifying by `mkdir`'s error text is ruled out: it depends on the
  locale and the `mkdir` implementation (BSD on macOS, uutils on Ubuntu
  26.04).
- The test override `ACCELERATOR_LOCK_MAX_WAIT` caps the waiting loop's
  iterations and keeps a test fast.

## Drafting Notes
- 2026-12-27: the user cut the live-owner scenario to 3 repetitions
  after it took ~51 s on macOS CI.
- Device nodes moved into scope after the plan review (coordinator,
  2026-12-27): the check adds `-b` and `-c`, so a device node at the
  lock path keeps failing fast instead of stalling unreclaimed until the
  wait limit. The research's race-free runs already covered both.
- Created as a new item, not an extension of PP-720: PP-720 is done, its
  requirements still hold, and this is a distinct defect (a race) that
  its fix introduced.
- Priority set to high, matching the sibling flakes PP-1074 and
  PP-1080: the flake fails CI jobs and experiment repetitions, and
  it can fail a real session.
- No `blocks` edges, at the requester's instruction. PP-1022's
  experiment is affected, but the experiment can rerun a slug, so
  nothing waits on this fix.
- The cause is stated as likely, not certain: only one failure was seen
  and its log holds only the final message.
- The fail-fast bound of 5 s with a 300-poll budget separates a true
  fail-fast from a 30 s budget exhaustion with margin for a busy runner.

## References

- CI: run 52111435318, job 161135326512 (log excerpt in Context)
- Related: PP-720, PP-716, PP-1022, PP-1024, PP-1047, PP-1080,
  PP-1074
- Research (to be written):
  `meta/research/codebase/2026-12-27-draft-gtwq46-acquire-lock-classification-race.md`
- Code: `bin/accelerator` (`acquire_lock`, `release_lock`, `claim_lock`)
- Test: `tests/integration/entrypoint/test_accelerator_entrypoint.py`
- Research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
  (the flake list that names "entrypoint cold cache")
