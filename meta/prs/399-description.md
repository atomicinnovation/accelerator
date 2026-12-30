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
revision: "567d05ed83891d32c4a4f0dac4d4a9a7085eabe9"
repository: "accelerator"
last_updated: "2026-12-30T18:49:23+00:00"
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

## Changes

- `.github/workflows/main.yml`:
  - `choose-mac` runs on a GitHub-hosted Linux machine. Without the switch it only
    reports its CPU count. With it, it checks out `main`, so it never runs a pull
    request's own code.
  - `test-unit-mac-vm` has the steps of the macOS `test-unit` job, without the
    cargo cache. `CI passed` and `prerelease` do not need it, and the normal macOS
    job still runs.
- `tasks/mac_vm/rules.py`, `readers.py`, `pushers.py`: who gets in. Only pull
  requests of the maintainer, from a branch of this repository, on the first
  attempt.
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

## The program's SHA-256 sum

This pull request changes the program from #398. The sum here, packed from commit
`b887e106`, is:

```text
a62df3a5b3ded73e66f95c23275214eb8b943bf95cd35ccb550e837243652791  program
```

It changes with any rebase. The pinned sums of the other programs are the same as
in #398.

## Context

- Work item:
  `meta/work/PP-1129-serve-macos-test-jobs-from-the-maintainer-s-mac-in-one-job.md`
- Plan, phase B:
  `meta/plans/2026-12-30-PP-1129-serve-macos-test-jobs-from-one-job-virtual-machines.md`

## Testing

- [x] `mise run fix`, `mise run check` and the bare `mise run` exit 0 at the top of
      this pull request.
- [x] Unit tests refuse a fork, a person who is not on the list, Dependabot, a
      push, a reopened or edited pull request, another workflow, a second attempt
      and an unknown job, each with its reason. The allowed case passes.
- [x] Broken copies of the workflow fail the workflow test, which names the job.
- [ ] On this pull request, "Run unit tests (Mac VM)" is skipped and `CI passed`
      passes.

**Not proved until the live tests (stages 1 and 2 of the plan).**

- that GitHub's runner obeys the start check, also when a changed workflow tries
  to switch it off
- that the job's token can only read, and that the job can save no cache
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

**How to undo it.** Now, revert this pull request. Later, deleting the variable
`ACCELERATOR_MAC_VM_UNTIL` on GitHub's website stops new jobs at once.
