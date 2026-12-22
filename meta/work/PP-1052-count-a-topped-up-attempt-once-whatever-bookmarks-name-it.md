---
type: "work-item"
id: "PP-1052"
external_id: "PP-1052"
aliases: ["draft-hpz865"]
title: "Count a topped-up attempt once whatever bookmarks name it"
date: "2026-12-21T23:39:32+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "done"
kind: "bug"
priority: "high"
parent: "work-item:PP-1014"
blocks: ["work-item:PP-1043"]
relates_to: ["work-item:PP-1015"]
tags: ["build-system", "ci", "experiments"]
last_updated: "2026-12-22T00:13:42+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1052: Count a topped-up attempt once whatever bookmarks name it

**Kind**: Bug
**Status**: Done
**Priority**: High
**Author**: Toby Clemson

## Summary

After a top-up, `ci-experiment:runs` lists the attempt
`ci-experiment/<slug>/candidate/2` twice and counts 7 landed candidate
repetitions where 6 have landed. The harness's history read counts an
attempt once for each remote bookmark that names its commit, and the
top-up's commit was named both `…/candidate/2@origin` and
`…/candidate/2@git`. Since
`ci-experiment:push` reads the same history to decide how many
repetitions a top-up still owes, an over-count makes a later top-up push
too few, and an experiment can fall short of the epic PP-1014's decision
rule, which needs at least 5 repetitions per arm (the epic calls them
runs), while the harness believes it has enough.

A repetition counts as landed, here as in the harness
(`ArmHistory.landed_repetitions`), when its attempt's run passed its gate
or is still in flight, or when the attempt was pushed too recently for its
run to be listed; an attempt whose gate failed, or that never got a run,
does not count. In this item "run" always means the GitHub workflow run
of an attempt, which holds its gate and its repetitions.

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

The repository's jj operation log shows how the `@git` bookmark arose.
While the top-up's `jj git push` (operation `a31d2ad466c1`, 18:46:26.674
to 18:46:30.403 UTC) was still running, a `jj log` from another process
in the `default` workspace, an editor's jj integration, began at
18:46:30.371 and imported git's refs (operation `1e916f1cab95`). The push
had already written `refs/heads/…/candidate/2` to git but had not yet
recorded its operation, so the import adopted the ref as a local bookmark
and set its `@git` bookmark. jj reconciled the two operations, and the
harness's `jj bookmark forget` then removed the local bookmark but left
`candidate/2@git` in place: `jj bookmark list --all-remotes` still shows
`candidate/2 (deleted)` with `@git` and `@origin` on commit `2165cfae`.
The first push, of `candidate/1` and `baseline/1` at 18:26, overlapped
only working-copy snapshots, which import nothing, so neither attempt kept
an `@git` bookmark. The `@git` bookmark is therefore left by a race with
a concurrent jj process that imports git's refs during the push, not by
every push. This account replaces the ledger entry's, which attributes
the bookmark to every push ("the `@git` bookmark jj keeps after the push
forgets the local one"); the ledger itself is corrected in PP-1015's
change (see Out of scope).

The experiment ledger's comparisons were not affected: they were run
against explicit run IDs. The harm is in the harness's own bookkeeping,
which the top-ups of the E1 release-guard timing experiment (PP-1043)
rely on. The harness's vocabulary (experiment, arm, attempt, gate,
repetition, top-up) is that of PP-1015, which built it.

## Requirements

### Reproduction

Either path reaches the state; the tests use the local recipe.

Live path, in the operator's colocated repository against GitHub (it
reaches the state only if the race in Context occurs):

1. Push an experiment of 5 repetitions per arm with
   `ci-experiment:push`, and let the candidate attempt's gate pass.
2. Top the candidate arm up to 6 repetitions with
   `ci-experiment:push -- --slug <slug> --arm candidate --repetitions 6`,
   which pushes `ci-experiment/<slug>/candidate/2` carrying repetition 6,
   and let its gate pass.

Local recipe, in a non-colocated repository whose `origin` is a local
bare repository (a non-colocated repository exports to git only when
asked; in a colocated one jj exports after every command and would delete
the `@git` bookmark again):

1. Push attempts 1 and 2 of the candidate arm to `origin`, as the
   existing history tests do.
2. Run `jj bookmark create <name> -r <commit>`, `jj git export` and
   `jj bookmark delete exact:<name>` for attempt 2's branch. This leaves
   `ci-experiment/<slug>/candidate/2@git` on the same commit as
   `…/candidate/2@origin` with no local bookmark: the state the live run
   reached. The recipe uses `delete` where the harness uses `forget`
   because `forget` also removes the `@git` bookmark. The same three
   commands, without a push to `origin`, give a name a bookmark on `git`
   only.

Then, on either path, run `ci-experiment:runs -- --slug <slug>`.

### Actual behaviour

- `ci-experiment/<slug>/candidate/2` appears on two lines, each with the
  same run.
- The summary reads `candidate: 7 landed repetitions`.
- A further `ci-experiment:push ... --repetitions 7 --dry-run` for the
  same arm believes repetition 7 has already landed and plans nothing (or,
  for a larger target, plans one repetition too few).

### Expected behaviour

- Each pushed attempt appears exactly once in the history of its arm,
  however many remote bookmarks of its name — on `origin`, `git` or any
  other remote — sit on its commit.
- Only the attempt's presence on `origin` decides whether it is part of
  the history; a bookmark on another remote (including jj's `@git`
  remote-tracking bookmark) neither adds the attempt nor repeats it.
- `ci-experiment:runs` lists each attempt once and reports the landed
  repetitions as the sum over distinct attempts (6 in the reproduction).
- `ci-experiment:push` plans a top-up from the same deduplicated history,
  so it pushes every repetition still owed.

### Out of scope

- Changing how `ci-experiment:push` forgets its bookmarks, or trying to
  stop `@git` bookmarks from arising: the race comes from other jj
  processes importing git's refs, which the harness does not control.
- Removing the stray `ci-experiment/aa3-check-cli/candidate/2@git`
  bookmark from the live repository.
- Correcting the ledger entry's account of the cause. The entry belongs
  to PP-1015's unmerged change `swkltvus`, so the correction belongs there
  too, before that change lands on `main`.

## Acceptance Criteria

The tests below call the state the local recipe's step 2 recreates "the
live run's state". Each test that builds a bookmark state asserts it
is present before reading the history, so that a change in jj's behaviour
fails the test rather than emptying it.

- [x] Given a repository in which an attempt has been pushed and its
      commit then carries both an `@origin` and an `@git` bookmark of the
      same name with no local bookmark (the live run's state), when the
      history of that arm is read, then the attempt appears exactly once.
      This test fails on the current code.
- [x] Given a pushed attempt whose name is also bookmarked on `git` (as in
      the live run's state) and on a third remote (a second bare
      repository added as a remote, to which the attempt is also pushed),
      when the history is read, then the attempt appears exactly once.
      This test fails on the current code.
- [x] Given a commit carrying `ci-experiment/<slug>/candidate/2@origin`
      and also `ci-experiment/<slug>/candidate/3@git` (made with the local
      recipe's commands and no push of `candidate/3`), with no
      `candidate/3` on `origin`, when the history is read, then it holds
      `candidate/2` once and no `candidate/3`. This test fails on the
      current code.
- [x] Given the live run's state for the candidate arm, with attempt 1
      carrying repetitions 1–5 and attempt 2 carrying repetition 6, and
      recorded workflow runs in which both attempts' gates passed, when
      `ci-experiment:runs` reports the arm, then it lists `candidate/2` on
      exactly one line and reports 6 landed candidate repetitions. The
      history comes from a real `JjExperimentRepository` over the local
      recipe's repository and the workflow runs from the `FakeGitHub` in
      `tests/unit/tasks/ci_experiment/push_world.py`; the existing `runs`
      and `push` tests pair that fake with a fake repository, which cannot
      show the bug. This test fails on the
      current code.
- [x] Given the same state as the previous criterion, when a top-up to 7
      repetitions is planned for the candidate arm (dry run), then it
      plans attempt 3 carrying repetition 7 only. This test fails on the
      current code.
- [x] Given a commit that carries a bookmark of an attempt's name on
      `git` only (made with the local recipe's commands and no push), and
      another commit whose attempt name is pushed to the third remote only,
      when the history is read, then neither attempt is in it. This guards
      behaviour the current code already has, and passes before and after
      the fix.
- [x] Every existing test in `tests/unit/tasks/ci_experiment/test_vcs.py`
      still passes unchanged.
- [x] A manual check against the live state: first confirm that
      `jj bookmark list --all-remotes
      'glob:ci-experiment/aa3-check-cli/*'` still shows `candidate/2
      (deleted)` with `@git` and `@origin` on `2165cfae`; then, after the
      fix, `ci-experiment:runs -- --slug aa3-check-cli` lists
      `candidate/2` once and reports 6 landed candidate repetitions. If
      that state no longer holds, record the check as not applicable
      rather than passed.
      Done at about 01:48 UTC on 2026-12-22, before the stray
      `candidate/2@git` bookmark was erased: the state held, and
      `candidate/2` was listed once with `candidate: 6 landed
      repetitions`.
- [x] `mise run` exits 0.

## Open Questions

- None. Why `candidate/1` was not listed twice is answered in Context:
  only the top-up's push overlapped a concurrent import of git's refs.

## Dependencies

- Blocked by: none. The fix is independent of PP-1015 and can land on
  `main` before it; only the ledger entry cited as the source waits on
  PP-1015's change `swkltvus`.
- Blocks: PP-1043 (the E1 experiment tops experiments up and needs the
  counts to be right)
- PP-1015 owes one action: before its change `swkltvus` lands on
  `main`, its ledger entry's account of the `@git` bookmark is corrected
  to this item's. PP-1015's remaining Phase 9 steps (8 and 10) are live
  checks, not changes to the history read, so the fix does not overlap
  them.
- The manual acceptance check needs the live `aa3-check-cli` state
  (`candidate/2@git`, the experiment's branches on `origin` and run
  50872900408) until the fix lands; it is not applicable if that state has
  gone, and does not block closing the item.
- The reproduction is coupled to the jj version pinned in `mise.toml`
  (0.43); a pin bump before this fix lands should recheck step 2 of the
  reproduction's local recipe.

## Assumptions

- The double count comes from the history read alone, not from GitHub:
  run 50872900408 is a single run, and both listed lines carry it.
- An attempt's identity is (slug, arm, attempt number), which its branch
  name encodes, and only a bookmark on `origin` may supply it. Two
  different commits claiming the same attempt name on `origin` cannot
  arise, since a branch names one commit on a remote.
- The reproduction and the fix rely on jj's `@git` remote bookmarks and
  its template's `b.remote()`, as in the jj version pinned in `mise.toml`
  (0.43); a later pin could change how the `@git` state is recreated.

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
- jj records git's own refs as bookmarks on the `git` remote. In a
  colocated repository a plain push followed by `jj bookmark forget`
  leaves no `@git` bookmark (checked with jj 0.43 in a scratch
  repository); one survives only when another jj process imports git's
  refs during the push, as in Context. The harness cannot prevent that
  race, so the history read must tolerate the bookmark rather than the
  push avoid it.
- The existing history tests in
  `tests/unit/tasks/ci_experiment/test_vcs.py` build a non-colocated
  repository and never create an `@git` bookmark, which is why the suite
  did not catch this. In such a repository, `jj bookmark create`,
  `jj git export` and `jj bookmark delete` recreate the live state
  exactly: `jj bookmark list --all-remotes` shows the name as
  `(deleted)` with `@git` and `@origin`
  on the attempt's commit (checked in a scratch repository).
- The same template also repeats any other bookmark on a selected commit,
  for example `main` if an attempt's commit were also `main`; the
  existing filter on the attempt pattern's parent drops those, so only
  the attempt's own name can repeat.
- The difference between candidate fixes is which bookmarks are read,
  not how attempts are keyed. Restricting the template to bookmarks on the
  `origin` remote (for example filtering on `b.remote()`) meets both of
  the first two expected behaviours. Deduplicating the parsed names would
  remove the repeat but not meet the second expected behaviour (a
  bookmark on another remote neither adds nor repeats an attempt): a
  commit selected for its `origin` bookmark that also carries a
  differently named `@git` attempt bookmark would still add that attempt.
  The fix should express that an attempt is identified by its branch on
  `origin`.

## Drafting Notes

- Treated the defect as the history read's, not `runs`' presentation, so
  the fix is expected to correct the top-up planning as well as the
  listing; the acceptance criteria test both.
- Described the live path and the observed counts from the ledger's
  evidence rather than a live re-run; the run ID and slug are those
  recorded there. The local recipe, and the claim that a plain push and
  forget leave no `@git` bookmark, were checked in scratch repositories
  with jj 0.43.
- Took the epic PP-1014's decision rule (at least 5 repetitions per arm)
  as the business consequence; the over-count can only ever cause too
  few repetitions, never too many.

## References

- Source: `meta/measurements/PP-1014-experiment-ledger.md` (experiment
  `aa3-check-cli`, step 5; candidate/2 run 50872900408). The entry is
  recorded on PP-1015's line of work (change `swkltvus`, "Record Phase 9
  steps 1–7 and 9 of the A/A run") and is not yet on `main`.
- Evidence: jj operations `a31d2ad466c1` (the top-up's push),
  `1e916f1cab95` (the concurrent import of git's refs), `770e1f3500f8`
  (their reconciliation) and `47050bbfb40e` (the harness's forget)
- Parent: PP-1014
- Related: PP-1015
- Blocks: PP-1043
- Code: `tasks/ci_experiment/vcs.py`, `tasks/ci_experiment/commands.py`,
  `tasks/ci_experiment/push.py`, `tasks/ci_experiment/history.py`,
  `tests/unit/tasks/ci_experiment/test_vcs.py`
