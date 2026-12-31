---
type: "pr-description"
id: "399"
title: "[PP-1129] Choose the machine of the macOS unit tests, Mac switched off"
date: "2026-12-30T18:49:23+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1129"
parent: "work-item:PP-1129"
relates_to: ["work-item:PP-1014"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/399"
pr_number: 399
tags: ["ci", "macos", "security", "github-actions"]
revision: "2fd861ff77691ff6010759ac08f8b8d75c904cdd"
repository: "accelerator"
last_updated: "2026-12-31T15:05:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1129] Choose the machine of the macOS unit tests, Mac switched off

## Summary

`main.yml` gains a small job that chooses the machine for the macOS unit tests,
and a trial job for the maintainer's Mac. **The trial job is off**: it is skipped
on every run until the switch is set. The rules that decide who may use the Mac
come with it.

This is the last of three stacked pull requests for PP-1129: #397, #398, **#399
(this one)**. It is based on #398.

The switch, the repository variable `ACCELERATOR_MAC_VM_UNTIL`, does not exist. No
runner is registered, and nothing is installed on the Mac.

**This pull request merges as part of one stack of seven.** From the bottom up
it is #401, #397, #398, #399, #400, #403, #404. They merge together through
#404, the top one. #397 and #398 must never merge alone. The fixes for all
reviews are commits at the top of #399, and the tests of #398 without them stop
the GitHub machine that runs them. So every pull request and `main` would lose
their unit test jobs.

## Changes

- `.github/workflows/main.yml`:
  - `choose-mac` runs on a GitHub-hosted Linux machine. Without the switch it only
    reports its CPU count. With it, it checks out `main`, so it never runs a pull
    request's own code.
  - `test-unit-mac-vm` has the steps of the macOS `test-unit` job, without any
    cache: it restores none and saves none (`cache-mode: none`). `CI passed` and
    `prerelease` do not need it, and the normal macOS job still runs.
- `tasks/mac_vm/rules.py`, `readers.py`, `pushers.py`: who gets in. Only pull
  requests of the maintainer, from a branch of this repository into its `main`, on
  the first attempt.
- `tasks/mac_vm/switch.py`: the switch holds an end time, at most 12 hours ahead.
  Missing, unreadable, past or later than that means off.
- `tasks/mac_vm/start_check.py`: a check inside the VM that ends the runner unless
  the job is allowed. Any error is a refusal.
- `tasks/mac_vm/choosing.py`, `watching.py`: the choice, and the code that will
  later move a late job to GitHub's machines. No job uses the watcher yet.
- `tests/unit/tasks/test_mac_vm_workflow.py`: reads every workflow file, and fails
  when another job could reach the Mac.
- The plan: decision D10 now says what is known about the pinned macOS image, and
  phase D gains two notes.

- The fixes for the reviews of #397, #398 and #399. The plan's Decision Log has
  the choices, D22 to D45. The most important one: the tests of the start hook no
  longer stop the GitHub machine that runs them.

## The SHA-256 sums

Step U4 asks whether this page shows the same four sums. The other pinned sums
are in #398.

| What | SHA-256 |
| --- | --- |
| Tart 2.43.0 | `5816bc7d7c292bea1255a0f6a394d3765b07fe776ed899cf8e8de4459a2c1411` |
| Softnet 0.26.0 | `8469759f9cdfaaba52a150b629877985129308461702bc074c3ad7727837db82` |
| Python 3.14.11+20261215 | `1484d8e95022ead98930a7adb668a33f318c23e99ac148b416d8b9c31f37fcd9` |
| Our own program, packed from commit `58f12b12` | `882ac558d5f522196201b23f192fd4d72dacf753d0d5d9c165c97e574838ce8f` |

The last one changes with any rebase, because the archive names its commit.

## Context

- Work item:
  `meta/work/PP-1129-serve-macos-test-jobs-from-the-maintainer-s-mac-in-one-job.md`
- Plan, phase B:
  `meta/plans/2026-12-30-PP-1129-serve-macos-test-jobs-from-one-job-virtual-machines.md`

## Testing

- [x] `mise run fix`, `mise run check` and the bare `mise run` exit 0 at the top
      of the stack.
- [x] Unit tests refuse a fork, a base other than `main` of this repository, a
      person who is not on the list, Dependabot, a push, a reopened or edited pull
      request, another workflow, a second attempt
      and an unknown job, each with its reason. The allowed case passes.
- [x] Broken copies of the workflow fail the workflow test, which names the job.
- [ ] In the CI of #404, which holds this change, "Run unit tests (Mac VM)" is
      skipped and `CI passed` passes.

**Not proved until the live tests (stages 1 and 2 of the plan).**

- that GitHub's runner obeys the start check, also when a changed workflow tries
  to switch it off
- that the job's token can only read, and that the job can use no cache
- that the unit tests give the same results in the VM as on GitHub's machines
- how long the job takes there

## Notes for Reviewers

**Security limits.**

- A pull request runs the workflow of its own branch, so no condition in
  `main.yml` is a wall. The start check and the VM's walls are.
- A harmful package in one of the maintainer's own pull requests would run in the
  VM. So would code that others merged into `main`.
- Whoever holds the maintainer's GitHub account passes the check.
- The program that registers runners is not written yet (phase D). Until then, no
  job can start on the Mac, even with the switch set.
- **Do not set the switch before that program serves.** A trial job that no runner
  takes waits for up to 24 hours. `CI passed` does not wait for it, but GitHub
  offers "re-run failed jobs" only once the run has ended. Cancel such a run by
  hand.
- Runs that choose at the same moment can all be sent to the Mac, although it has
  one place. The others then wait. The plan records this as a cost of the trial.

**How to undo it.** Now, revert this pull request. Later, deleting the variable
`ACCELERATOR_MAC_VM_UNTIL` on GitHub's website stops new jobs at once.
