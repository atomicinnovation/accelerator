---
type: "work-item"
id: "PP-1052"
external_id: "PP-1052"
aliases: ["draft-hpz865"]
title: "Count a topped-up attempt once whatever bookmarks name it"
date: "2026-12-21T23:39:32+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "bug"
priority: "high"
parent: "work-item:PP-1014"
blocks: ["work-item:PP-1043"]
relates_to: ["work-item:PP-1015"]
tags: ["build-system", "ci", "experiments"]
last_updated: "2026-12-21T23:39:32+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1052: Count a topped-up attempt once whatever bookmarks name it

**Kind**: Bug
**Status**: Draft
**Priority**: High
**Author**: Toby Clemson

## Summary

After a top-up, `ci-experiment:runs` lists the attempt
`ci-experiment/<slug>/candidate/2` twice and counts 7 landed candidate
repetitions where 6 have landed. The harness's history read counts an
attempt once for each bookmark that names its commit, and in a colocated
repository jj names a pushed attempt both `@origin` and `@git`. Since
`ci-experiment:push` reads the same history to decide how many
repetitions a top-up still owes, an over-count makes a later top-up push
too few, and an experiment can fall short of the epic PP-1014's rule of 5
landed runs per arm while the harness believes it has enough.

## Context

Found in PP-1015's phase 9 live checks and recorded in the PP-1014
experiment ledger (`meta/measurements/PP-1014-experiment-ledger.md`,
experiment `aa3-check-cli`, step 5). The top-up
`ci-experiment:push -- --slug aa3-check-cli --arm candidate
--repetitions 6` pushed `ci-experiment/aa3-check-cli/candidate/2` with
repetition 6 only (run 50872900408; gate and repetition 6 succeeded).
Afterwards `ci-experiment:runs -- --slug aa3-check-cli` listed
`candidate/2` twice and reported 7 landed candidate repetitions, and the
same push's dry run agreed with that count.

The experiment ledger's comparisons were not affected: they were run
against explicit run IDs. The harm is in the harness's own bookkeeping,
which the top-ups of the E1 spike (PP-1043) rely on.

## Requirements

### Reproduction

1. In a colocated jj repository whose `origin` is GitHub, push an
   experiment of 5 repetitions per arm with `ci-experiment:push`.
2. Top the candidate arm up to 6 repetitions with
   `ci-experiment:push -- --slug <slug> --arm candidate --repetitions 6`,
   which pushes `ci-experiment/<slug>/candidate/2` carrying repetition 6.
3. Run `ci-experiment:runs -- --slug <slug>`.

### Actual behaviour

- `ci-experiment/<slug>/candidate/2` appears on two lines, each with the
  same run.
- The summary reads `candidate: 7 landed repetitions`.
- A further `ci-experiment:push ... --repetitions 7 --dry-run` for the
  same arm believes repetition 7 has already landed and plans nothing (or,
  for a larger target, plans one repetition too few).

### Expected behaviour

- Each pushed attempt appears exactly once in the history of its arm,
  however many bookmarks — `@origin`, `@git` or any other remote — name
  its commit.
- Only the attempt's presence on `origin` decides whether it is part of
  the history; a bookmark on another remote (including jj's `@git`
  remote-tracking bookmark) neither adds the attempt nor repeats it.
- `ci-experiment:runs` lists each attempt once and reports the landed
  repetitions as the sum over distinct attempts (6 in the reproduction).
- `ci-experiment:push` plans a top-up from the same deduplicated history,
  so it pushes every repetition still owed.

## Acceptance Criteria

- [ ] Given a colocated repository in which an attempt has been pushed so
      that its commit carries both an `@origin` and an `@git` bookmark of
      the same name, when the history of that arm is read, then the
      attempt appears exactly once. This test fails on the current code.
- [ ] Given that same repository with attempt 1 carrying repetitions 1–5
      and attempt 2 carrying repetition 6, both landed, when
      `ci-experiment:runs` reports the arm, then it lists
      `candidate/2` on exactly one line and reports 6 landed candidate
      repetitions.
- [ ] Given that same repository, when a top-up to 7 repetitions is
      planned for the candidate arm (dry run), then it plans attempt 3
      carrying repetition 7 only.
- [ ] Given a commit that carries a bookmark of the attempt's name on a
      remote other than `origin` but none on `origin`, when the history is
      read, then that attempt is not in it.
- [ ] Given a non-colocated repository (as the existing history tests
      use), when the history is read, then every existing history test
      still passes unchanged.
- [ ] `mise run` exits 0.

## Open Questions

- Why did `candidate/1` of `aa3-check-cli` not appear twice in the same
  listing? Both attempts were pushed by the same code, so either the
  first push's `@git` ref was later removed (for example by an export
  after the push) or only some sequences of push and forget leave the
  `@git` bookmark behind. The fix must not depend on the answer, but the
  reproducing test should create the state the live run reached rather
  than one that only happens to look like it.

## Dependencies

- Blocked by: none
- Blocks: PP-1043 (the E1 spike tops experiments up and needs the counts
  to be right)

## Assumptions

- The double count comes from the history read alone, not from GitHub:
  run 50872900408 is a single run, and both listed lines carry it.
- Counting by distinct attempt (slug, arm, attempt number) is the right
  identity. Two different commits claiming the same attempt name on
  `origin` cannot arise, since a branch names one commit on a remote.

## Technical Notes

- The history read is `JjExperimentRepository.history` in
  `tasks/ci_experiment/vcs.py`. Its revset,
  `remote_bookmarks(glob:"<pattern>", remote=exact:"origin")`, selects
  the right commits, but its template then lists every remote bookmark on
  each selected commit, `remote_bookmarks.map(|b| b.name())`, and
  `b.name()` drops the remote. A commit named by both
  `…/candidate/2@origin` and `…/candidate/2@git` therefore yields the
  name twice, and the comprehension builds one `PushedAttempt` per name.
- Both `ci-experiment:runs` (`runs_with` in
  `tasks/ci_experiment/commands.py`) and the top-up planning
  (`_history_of` in `tasks/ci_experiment/push.py`) read this history, and
  `ArmHistory.landed_repetitions` in `tasks/ci_experiment/history.py`
  sums over its attempts, so both inherit the double count.
- The `@git` bookmark exists because the working repository is colocated:
  jj mirrors git's refs as the `git` remote. `push_attempts` forgets the
  local bookmark after pushing, but the `@git` remote-tracking bookmark
  can survive.
- The existing history tests in
  `tests/unit/tasks/ci_experiment/test_vcs.py` build a non-colocated
  repository (`jj git init --no-colocate`), so no `@git` bookmark ever
  appears there; that is why the suite did not catch this. The
  reproducing test needs a colocated repository, or one in which an `@git`
  bookmark of the attempt's name is otherwise present.
- Restricting the template to the `origin` remote (for example filtering
  on `b.remote()`), or keying the parsed attempts by branch, would each
  remove the duplicate; the fix should express that an attempt is
  identified by its branch on `origin`.

## Drafting Notes

- Treated the defect as the history read's, not `runs`' presentation, so
  the fix is expected to correct the top-up planning as well as the
  listing; the acceptance criteria test both.
- Described the reproduction from the ledger's live evidence rather than a
  local re-run; the run ID and slug are those recorded there.
- Took "the 5-runs-per-arm rule" from the epic PP-1014 as the business
  consequence; the over-count can only ever cause too few repetitions,
  never too many.

## References

- Source: `meta/measurements/PP-1014-experiment-ledger.md` (experiment
  `aa3-check-cli`, step 5; candidate/2 run 50872900408)
- Parent: PP-1014
- Related: PP-1015
- Blocks: PP-1043
- Code: `tasks/ci_experiment/vcs.py`, `tasks/ci_experiment/commands.py`,
  `tasks/ci_experiment/push.py`, `tasks/ci_experiment/history.py`,
  `tests/unit/tasks/ci_experiment/test_vcs.py`
