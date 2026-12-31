---
type: "pr-description"
id: "397"
title: "[PP-1129] Leave Mac VM jobs out of the CI timing tools"
date: "2026-12-30T18:49:23+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1129"
parent: "work-item:PP-1129"
relates_to: ["work-item:PP-1014"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/397"
pr_number: 397
tags: ["ci", "macos", "security", "github-actions"]
revision: "2fd861ff77691ff6010759ac08f8b8d75c904cdd"
repository: "accelerator"
last_updated: "2026-12-31T15:05:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1129] Leave Mac VM jobs out of the CI timing tools

## Summary

The CI timing and experiment tools now leave out any job that runs in a virtual
machine (VM) on the maintainer's Mac. No such job exists yet. This is the first
of three stacked pull requests for PP-1129, and it also holds the item's
documents.

| Pull request | Holds | Based on |
| --- | --- | --- |
| **#397 (this one)** | The documents, and phase A: the timing tools | #401 |
| #398 | Phase C: the programs that run on the Mac | #397 |
| #399 | Phase B: the choice of the machine in CI, and a trial job that is off | #398 |

**Nothing is switched on or installed.** The switch, the repository variable
`ACCELERATOR_MAC_VM_UNTIL`, does not exist. No runner is registered. No workflow
changes here.

**This pull request merges as part of one stack of seven.** From the bottom up
it is #401, #397, #398, #399, #400, #403, #404. They merge together through
#404, the top one. #397 and #398 must never merge alone. The fixes for all
reviews are commits at the top of #399, and the tests of #398 without them stop
the GitHub machine that runs them. So every pull request and `main` would lose
their unit test jobs.

## Changes

- `tasks/ci_experiment/mac_vm_label.py`: one module names the beginning of the
  label, `accelerator-mac-vm-`. The label alone decides. A job's name, CPU count
  and speed do not.
- `tasks/shared/ci_timing/`: such a job is in no job time, queue time, speed
  class or calibration. The reports count it under a reason of its own. A run in
  which one ran does not qualify as a sample, and its critical path is "not
  reported".
- `tasks/shared/baseline_inventory/` and `baseline_coverage/`: the tools can read
  a workflow that holds such a job, and the job cannot hide a lane or a check.
- `tasks/ci_experiment/`: an experiment that asks for the label is refused. Such a
  job does not count towards the limits on GitHub's machines. Its run still counts
  as a run in progress, also when it waits for that job alone.
- Fixed in #399 after the review: a comparison gives the result of each job that
  it leaves out, the label is known in a matrix, beside a group and in any case,
  and a line of the baseline index that could never appear is gone.
- `meta/`: the work item, the research, the plan and both reviews.

## Context

- Work item:
  `meta/work/PP-1129-serve-macos-test-jobs-from-the-maintainer-s-mac-in-one-job.md`
- Plan:
  `meta/plans/2026-12-30-PP-1129-serve-macos-test-jobs-from-one-job-virtual-machines.md`

## Testing

- [x] `mise run fix`, `mise run check` and the bare `mise run` exit 0. They ran at
      the top of the stack, not at this one alone.
- [x] The reports over these 14 stored CI runs were byte-identical before and
      after the change. They were compared before the review's fixes and the
      rebases. The number after the slash is the run's attempt.

  | | | |
  | --- | --- | --- |
  | 50624496037/1 | 50686327383/1 | 50689280246/1 |
  | 50704395322/1 | 50708091811/1 | 50710528049/1 |
  | 50716900970/1 | 50769643014/1 | 50811313535/1 |
  | 51554964640/1 | 51554964779/1 | 52723465741/1 |
  | 52732758112/2 | 52755491610/3 | |

**Not proved until the live tests:** that the tools treat a real Mac VM job in the
same way. The tests use runs made by hand.

## Notes for Reviewers

**Security limits.** This pull request gives no job a new right and lets nothing
reach the Mac. The plan's section "The risk that remains" lists what stays open
once the Mac serves jobs. GitHub advises against self-hosted runners for public
repositories. The plan lowers that risk and does not remove it.

**Eight commits fail one test on their own.** In each of them,
`test_every_refusal_class_is_exercised_by_the_exit_code_test` fails, because the
new refusal is not in its list yet. Commit `e4c881cd` adds it. This matters only
for a bisect:

- `e5b71911` Refuse experiments that ask for a Mac VM
- `8e48677e` Disqualify a run in which a job ran in a Mac VM
- `b5bc17ec` Report no critical path for a run with a Mac VM job
- `8fbe7e5f` Leave Mac VM jobs out of comparisons and count them
- `7cca7710` Leave Mac VM repetitions out of the speed calibration
- `59f451bc` List Mac VM jobs once per pipeline in the baseline index
- `8fd0aa84` Read baseline workflows that hold a Mac VM job
- `a281047c` Keep Mac VM jobs from hiding a lane or a check

**How to undo it.** Revert this pull request, after the two above it. No setting
and no machine needs a change.
