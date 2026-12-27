---
type: "work-item"
id: "draft-gtwq46"
title: "Stop acquire_lock reading a just-released lock as unusable"
date: "2026-12-27T13:53:11+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "bug"
priority: "high"
parent: "work-item:PP-1024"
relates_to: ["work-item:PP-720", "work-item:PP-1022", "work-item:draft-adaz61"]
tags: ["build-system", "ci", "flakes", "bootstrap", "bash-3.2", "macos"]
last_updated: "2026-12-27T13:53:11+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# draft-gtwq46: Stop acquire_lock reading a just-released lock as unusable

**Kind**: Bug
**Status**: Draft
**Priority**: High
**Author**: Toby Clemson

## Summary

`acquire_lock` in `bin/accelerator` can fail a waiting bootstrap with
"cannot create the launcher cache lock" when the lock is healthy. It
tests the lock path twice in a row, and when the lock is removed
between the two tests, a lock that was a directory reads as a path that
is not a directory. The waiter then fails instead of retrying. On macOS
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
| Code | `main` as of 2026-12-27 (experiment head `c8e44597`) |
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

The failed repetition ruled out the PP-1022 experiment's
`release-guard-canary-macos` slug, as one failed repetition rules out a
slug. So the flake costs CI experiments as well as pull-request jobs.
PP-1024's list of recurring flakes names an "entrypoint cold cache"
flake with no log; this failure may be it.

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

Reproduction, as seen in CI: on `macos-latest`, run
`test_concurrent_cold_cache_slow_downloader_all_succeed`. In rare runs,
one bootstrap exits 1 with "cannot create the launcher cache lock".

- **Expected**: a waiter that finds the lock directory removed while it
  inspects the lock retries `mkdir`, and every bootstrap succeeds.
- **Actual**: the waiter fails with a message that says the lock path
  is unusable.

Requirements:

1. Confirm or refute the likely cause by reading `acquire_lock` and the
   test, and reproduce the race locally under bash 3.2 if possible.
   Record the outcome on this item. If the cause is different, revise
   this item before fixing.
2. A lock directory that is removed while a waiter inspects it never
   leads to "cannot create the launcher cache lock".
3. A non-directory at the lock path (a regular file or a symlink) still
   fails fast with the same message, as PP-720 requires.
4. The dead-owner reclaim, the live-owner budget reset and the
   empty-pid budget behave as before.
5. `bin/accelerator` stays within the bash 3.2 floor: no associative
   arrays, `${var,,}`, `mapfile` or other bash-4 constructs.

**Scope**: the classification check in `acquire_lock` and tests for it.
**Not** a redesign of the mkdir-plus-pid-file lock, the timeout message,
or the cold-cache probe gate.

## Acceptance Criteria

- [ ] The research document names the cause, says whether it reproduced
      locally, and gives the reproduction's failure count over a stated
      number of attempts.
- [ ] Given a regression test that recreates the case where the lock
      directory disappears between `acquire_lock`'s path checks, when it
      runs against the current `bin/accelerator`, then it fails, and when
      it runs against the fix, then it passes. If no test can recreate
      the case deterministically, a stress harness that failed at least
      once on the current code passes with zero failures over at least
      ten times as many attempts on the fix, and its counts are recorded
      on this item.
- [ ] Given a regular file at the lock path, when a cold bootstrap runs,
      then it fails fast with output containing
      `cannot create the launcher cache lock` and the lock path (PP-720's
      existing test stays green).
- [ ] `test_concurrent_cold_cache_slow_downloader_all_succeed`,
      `test_stale_lock_is_reclaimed`,
      `test_a_lock_mkdir_reports_as_made_is_never_shared_with_its_owner`
      and PP-720's other lock tests stay green.
- [ ] The bashisms lint, shfmt and ShellCheck report no findings on
      `bin/accelerator`.
- [ ] `mise run` (the bare default task) exits 0 end-to-end.

## Open Questions

- Does the race also explain earlier "entrypoint cold cache" flakes that
  PP-1024 lists without logs, and on Linux runners? The fix is the same
  either way; the answer decides whether PP-1024 drops that entry.

## Dependencies

- Blocked by: none
- Blocks: none
- Related:
  - PP-720, whose fail-fast check has the race; its behaviour for a
    real non-directory is kept.
  - PP-1022, whose `release-guard-canary-macos` experiment slug this
    failure ruled out.
  - draft-adaz61, a sibling macOS CI flake under PP-1024 found by the
    same kind of experiment repetitions.

## Assumptions

- The failed bootstrap was a waiter, not the holder: the holder never
  reaches the classification check after taking the lock.
- Nothing in the test's environment put a non-directory at the lock
  path. The test builds a fresh installation under pytest's `tmp_path`.

## Technical Notes

- `acquire_lock`, `claim_lock` and `release_lock` are in
  `bin/accelerator`. Both `release_lock` and the dead-owner arm remove
  the lock with `rm -f "${lock_dir}/pid"` then `rmdir "${lock_dir}"`.
- Any check made of two separate tests of the path has the same window
  in some order. Swapping the order (`! -d` then `-e`) instead fails when
  a competitor's `mkdir` creates the directory between the tests. Two
  directions to evaluate in research:
  - classify only by tests that are each true for a non-directory and
    false for both a directory and a missing path (`-L`, `-f`, and if
    wanted `-p`, `-S`, `-b`, `-c`), so no interleaving can make a
    directory look unusable;
  - treat a non-directory observation as transient once: retry `mkdir`,
    and fail only when the path is still a non-directory.
- Classifying by `mkdir`'s error text is ruled out: it depends on the
  locale and the `mkdir` implementation (BSD on macOS, uutils on Ubuntu
  26.04).
- The test seam `ACCELERATOR_LOCK_MAX_WAIT` caps the waiting loop's
  iterations and keeps a test fast.

## Drafting Notes

- Created as a new item, not an extension of PP-720: PP-720 is done, its
  requirements still hold, and this is a distinct defect (a race) that
  its fix introduced.
- Priority set to high, matching PP-1074 and draft-adaz61: the flake
  fails CI jobs and experiment repetitions, and it can fail a real
  session.
- No `blocks` edges, as asked. PP-1022's experiment is affected, but the
  experiment can rerun a slug, so nothing waits on this fix.
- The cause is stated as likely, not certain: only one failure was seen
  and its log holds only the final message.

## References

- CI: run 52111435318, job 161135326512 (log excerpt in Context)
- Related: PP-720, PP-1022, PP-1024, draft-adaz61, PP-1074
- Code: `bin/accelerator` (`acquire_lock`, `release_lock`, `claim_lock`)
- Test: `tests/integration/entrypoint/test_accelerator_entrypoint.py`
- Research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
  (the flake list that names "entrypoint cold cache")
