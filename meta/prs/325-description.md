---
type: "pr-description"
id: "325"
title: "[PP-1052] Count a topped-up attempt once by naming it only from origin"
date: "2026-12-22T09:42:25+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1052"
parent: "work-item:PP-1052"
relates_to: ["work-item:PP-1014", "work-item:PP-1015", "work-item:PP-1043"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/325"
pr_number: 325
tags: ["build-system", "ci", "experiments"]
revision: "cc5cef3218f82476669e0b156ee14d522f9d4915"
repository: "accelerator"
last_updated: "2026-12-22T09:42:25+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1052] Count a topped-up attempt once by naming it only from origin

## Summary

The CI experiment harness counted an attempt once for every remote
bookmark that named its commit. After a top-up, the attempt
`ci-experiment/aa3-check-cli/candidate/2` was bookmarked on both `origin`
and jj's `git` remote, so `ci-experiment:runs` listed it twice and
reported 7 landed candidate repetitions where 6 had landed. This PR makes
the history read name an attempt only from its bookmark on `origin`, so
each attempt is counted once and a top-up pushes every repetition it
still owes.

## The bug

`JjExperimentRepository.history` selected the right commits (those with a
matching bookmark on `origin`) but then named each one from **every**
remote bookmark on it, `remote_bookmarks.map(|b| b.name())`, and
`b.name()` drops the remote. Two consequences:

- **Double counting.** A commit named `…/candidate/2@origin` and
  `…/candidate/2@git` yielded the name twice, so the attempt appeared
  twice in the history. `ci-experiment:runs` over-counted, and since
  `ci-experiment:push` plans a top-up from the same history, a later
  top-up would plan one repetition short (to 7, it planned nothing at
  all). An experiment could then fall below the epic PP-1014's rule of at
  least 5 repetitions per arm while the harness believed it had enough.
- **Phantom attempts.** A *different* attempt's name on `git`, sitting on
  a commit selected for its `origin` bookmark, added an attempt that was
  never pushed.

## How the live state arose

A plain push followed by `jj bookmark forget` leaves no `@git` bookmark.
This one came from a race: while the top-up's `jj git push` was running,
an editor's jj integration ran `jj log` in another workspace and imported
git's refs. The push had already written the ref to git but not yet
recorded its operation, so the import adopted it and set `@git`; the
harness's later `forget` removed the local bookmark but left `@git` in
place. The harness cannot prevent other jj processes importing git's
refs, so the history read must tolerate the bookmark rather than the push
avoid it.

## Changes

- `tasks/ci_experiment/vcs.py`: the history template names attempts only
  from bookmarks on `origin`
  (`remote_bookmarks.filter(|b| b.remote() == "origin")`). The selecting
  revset is now one shared "on origin" rule, `_bookmarked_on_origin`,
  used by both `history()` and `_is_on_origin`, so "is this attempt on
  origin" means the same thing everywhere.
- `tests/unit/tasks/ci_experiment/jj_experiment.py` (new): the real-jj
  `Experiment` fixture moved out of `test_vcs.py` so `test_vcs.py`,
  `test_commands.py` and `test_push.py` share it, with helpers that build
  bookmark states (`leave_on_git`, `add_remote`, `push_to`,
  `bookmarks_on`) and a topped-up arm (`a_top_up_also_named_on_git`).
- `tests/unit/tasks/ci_experiment/push_world.py`: the experiment's base
  and candidate files and generated workflow are shared helpers, so
  `test_commands.py` no longer imports from `test_push.py`.

## Testing

All new tests run against a real jj repository whose `origin` is a local
bare repository. The `@git` state is recreated with `jj bookmark create`,
`jj git export` and `jj bookmark delete` in a non-colocated repository,
and each test asserts the bookmark state it built before and after the
read, so a change in jj's behaviour fails the test rather than emptying
it.

- [x] `test_an_attempt_also_named_on_git_is_read_once`: `@origin` +
      `@git` on one commit reads attempt 2 once (was `[1, 2, 2]`)
- [x] `test_an_attempt_named_on_every_remote_is_read_once`: also pushed
      to a third remote, still once (was `[1, 2, 2, 2]`)
- [x] `test_another_attempts_name_on_git_adds_no_attempt`: `candidate/3`
      on `git` only, on attempt 2's commit, adds nothing (was
      `[1, 2, 3]`)
- [x] `test_attempts_off_origin_are_not_in_the_history`: guard, passes
      before and after the fix
- [x] `test_runs_lists_a_top_up_also_named_on_git_once`:
      `ci-experiment:runs` over the real repository and the fake GitHub
      lists `candidate/2` once with `candidate: 6 landed repetitions`
      (was two lines and 7)
- [x] `test_a_top_up_also_named_on_git_is_counted_once_in_planning`: a
      dry-run top-up to 7 plans attempt 3 with repetition 7 only (was
      `NothingToPush`)
- [x] Red before the fix (5 failed, 1 guard passed, each for the stated
      reason), green after
- [x] Every existing `test_vcs.py` test passes unchanged
- [x] Live check against the real `aa3-check-cli` state, while
      `candidate/2 (deleted)` still carried `@git` and `@origin` on
      `2165cfae`: `ci-experiment:runs -- --slug aa3-check-cli` listed
      `candidate/2` once and reported `candidate: 6 landed repetitions`
- [x] `mise run` exits 0 end to end (after merging `main` with PR #323's
      parse5 fix)

## Context

- Work item: `meta/work/PP-1052-count-a-topped-up-attempt-once-whatever-bookmarks-name-it.md`
- Research: `meta/research/codebase/2026-12-22-PP-1052-count-a-topped-up-attempt-once.md`
- Plan and review: `meta/plans/2026-12-22-PP-1052-count-a-topped-up-attempt-once.md`
- Validation: `meta/validations/2026-12-22-PP-1052-count-a-topped-up-attempt-once-validation.md`
- Parent epic PP-1014; blocks PP-1043 (the E1 experiment's top-ups need
  correct counts)

## Notes for Reviewers

- The fix is a few lines in `vcs.py`; most of the diff is the real-jj
  test fixture moving into `jj_experiment.py` and the `meta/` artefacts.
- The fix relies on jj's `b.remote()` template method (jj 0.43, pinned
  in `mise.toml`); a jj pin bump should rerun the real-jj tests.
- The stack includes a merge of `main` after PR #323 merged, which the
  final `mise run` needed for `docs:audit:check`.
- Out of scope: how `ci-experiment:push` forgets its bookmarks, removing
  the live stray `@git` bookmark (since erased by another session's
  import of git refs), and correcting the PP-1014 ledger's account of
  the cause, which belongs to PP-1015's change.
