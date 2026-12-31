---
type: "pr-description"
id: "407"
title: "[PP-1125] Merge only the commit that the user approved"
date: "2026-12-31T16:29:39+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1125"
parent: "work-item:PP-1125"
relates_to: ["work-item:PP-1109", "work-item:PP-1103"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/407"
pr_number: 407
tags: ["skills", "orchestration", "land-pr", "approval"]
revision: "38ac0cd3537b6c35a05d3fd2a3e53958afbf021a"
repository: "accelerator"
last_updated: "2026-12-31T19:04:15+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1125] Merge only the commit that the user approved

## Summary

**This is the second of four stacked pull requests: #410, this one, #408 and
#409.** They merge together through the top one, #409, which holds the commits
of all four and whose base is `main`. Do not merge this one by itself.

In an orchestration run, the user approves an item's pull request, and a watch
merges it when its checks pass. Until now the approval was just `true`. When
somebody else pushed to the branch after the approval, the watch merged that
push too, and nobody had seen it.

An approval now names one commit, and the watch merges no other. When the head
is another commit, the watch stops, nothing is merged, and the user is asked
again and told what is new.

The run itself also moves a branch, by a rebase or by a commit that only updates
the tracker's sync record. A script then compares the two diffs. If they are the
same, the approval moves to the new commit without a question.

This changes the local skills in `.claude/skills/` only. Nothing in the shipped
plugin changes.

## Changes

- **`watch_pr.py`** ends with the new exit status 9 when the head is not the
  approved commit. It gives GitHub the approved commit as the one to match, so a
  push between the last check and the merge is refused too. It merges only while
  it holds the run's record. The merge command holds it too, so a withdrawal
  waits for GitHub's answer, also when the watch was killed.
- **`approval.py`** is the only writer of an approval. Its commands:
  - `question` prints what the user is told, with the commit in question.
  - `give` records the approval of that commit.
  - `lapse` ends an approval after status 9.
  - `withdraw` ends it before the run changes the pull request itself, or when
    the user takes it back.
  - `carry-over` moves it to a commit that the run pushed, if the diff is the
    same.
  - `status` says whether an approval is needed.
- **What "the same diff" means** (`diff_fingerprint.py`): each added, removed
  and unchanged line shown, each path and each mode. Only what a rebase alone
  changes is left out, such as line numbers, and the content of the tracker's
  sync record. A diff that cannot be compared, for example one with a binary file,
  leads to a question.
- **The question to the user** is in plain, short sentences. It names the version
  that they approved, why that approval ended, each new commit and each changed
  file, and whether anybody has reviewed the new part.
- **`run_state.py`**: a tick replaces an old `approved: true`, so the user is
  asked once more, and a watch that an older version started ends. `set` refuses
  every hand-written approval. The lock now ends with its process, so none can
  be left behind.
- **The documents** say the same as the scripts. The coordinator's rules about
  landing are now in `orchestrate-work/reference/landing.md`.
- **`meta/` and the Linear sync record**: the work item, research, plan, reviews
  and validation.

## Context

- Work item:
  `meta/work/PP-1125-a-merge-approval-covers-only-the-commit-that-the-user-saw.md`
- Plan, with a log of 44 decisions:
  `meta/plans/2026-12-30-PP-1125-merge-approval-covers-the-commit-the-user-saw.md`
- Validation:
  `meta/validations/2026-12-30-PP-1125-merge-approval-covers-the-commit-the-user-saw-validation.md`
- Reviews: `meta/reviews/prs/407-review-1.md` and `407-review-2.md`

## Testing

- [x] The skills' tests: 902 pass. CI does not run them
- [x] `mise run fix`, `mise run check` and the bare `mise run` exit 0
- [x] `question` and `give` ran against the merged #396 and only read from
      GitHub. With the base from before the merge, the recorded diff names the
      same 35 files as GitHub
- [x] The whole way with a stand-in for `gh`: approval, outside push, lapse, new
      question and approval, rebase, carry-over, a repair by the run, merge
- [x] Without `--match-head-commit`, the new test of the merge command fails
- [ ] A person reads the question after a lapse and finds it clear
- [ ] Phase 5 of the plan: the full rehearsal, fourteen cases
- [ ] This pull request's CI

## Notes for Reviewers

- **Where to start:** `merge_when_allowed` in `watch_pr.py`, then `carry_over`
  in `approval.py`. These two decide what can be merged.
- **The review found four larger gaps**, all closed here: no test on the merge
  flag, approvals that a step could write by hand, a withdrawal that a left-over
  lock could stop, and a question that said nothing after a repair.
- **The second review found one larger gap**, closed here: when the watch was
  stopped during its merge, a withdrawal could succeed while the merge went on.
- **The work item changed with the review**: a withdrawn approval is now kept for
  the next question.
- **The validation found two faults in the question**, both fixed here. It
  failed when the program `accelerator` could not be started. After a lapse, it did not
  say when the run's own last commit is not known.
- **A run that is under way** should take this version and tick at once. Until
  that tick, an old watch can still merge on `true`.
- **Not covered:** items that need no approval, and the pull requests of the
  journal and of deferred items. Their watches work as before.
- **A changed line right beside the item's own change** ends the approval at a
  rebase, even if the base made that change. The user then sees one more
  question.
