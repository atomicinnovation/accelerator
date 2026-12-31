---
type: "pr-description"
id: "398"
title: "[PP-1129] Add the programs for one-job virtual machines on a Mac"
date: "2026-12-30T18:49:23+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1129"
parent: "work-item:PP-1129"
relates_to: ["work-item:PP-1014"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/398"
pr_number: 398
tags: ["ci", "macos", "security", "github-actions"]
revision: "2fd861ff77691ff6010759ac08f8b8d75c904cdd"
repository: "accelerator"
last_updated: "2026-12-31T15:05:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1129] Add the programs for one-job virtual machines on a Mac

## Summary

This adds the programs that will run macOS test jobs on the maintainer's Mac,
each in a new virtual machine (VM) that is deleted after its one job. It also adds
one script for each set-up step. **Merging it installs nothing and starts
nothing.**

This is the second of three stacked pull requests for PP-1129: #397, **#398 (this
one)**, #399. It is based on #397.

The switch, the repository variable `ACCELERATOR_MAC_VM_UNTIL`, does not exist. No
runner is registered. No workflow changes here.

**This pull request merges as part of one stack of seven.** From the bottom up
it is #401, #397, #398, #399, #400, #403, #404. They merge together through
#404, the top one. #397 and #398 must never merge alone. The fixes for all
reviews are commits at the top of #399, and the tests of #398 without them stop
the GitHub machine that runs them. So every pull request and `main` would lose
their unit test jobs.

## Changes

All of it is in `tasks/mac_vm/`, in Python with the standard library only.

- **The keeper** (`keeper.py`, `tart.py`, `channel.py`) clones the image, starts
  the VM, waits for the job, and stops and deletes the VM. It refuses to start one
  when the image changed or is older than 60 days, on battery power, with less
  than 50 GB of free disk, or while a VPN is up.
- **The network walls** (`network_rules.py`, `network_watch.py`) close every
  private, shared and link-local range, the Mac itself, other VMs and IPv6. If the
  Mac's network changes, a running VM is stopped.
- **The image** (`image.py`, `guest/`) is built from Apple's own macOS image, with
  pinned additions.
- **The wall tests** (`walls.py`, `wall_site.py`) try each wall from inside a VM.
  A row counts only when its control succeeded. Otherwise the report says "not
  proved".
- **The set-up steps** (`steps/`) are `mise run mac-vm:u2` to `mac-vm:u8`, and
  `upgrade`, `escape` and `remove`. Each takes `--print` and `--check`. A step
  starts only at a terminal and after a yes, so an agent cannot start one.

The review's fixes are in #399. Among them: the undo of a step deletes only what
that step made, the keeper ends its VMs when it stops, a VM counts as ready only
when it has a network, and a wall is "proved" only by a control that could have
failed.

## The pinned SHA-256 sums

`tasks/mac_vm/pins.toml` holds these. Step U4 asks whether this page shows the
same sums.

| What | Version | SHA-256 |
| --- | --- | --- |
| Tart | 2.43.0 | `5816bc7d7c292bea1255a0f6a394d3765b07fe776ed899cf8e8de4459a2c1411` |
| Softnet | 0.26.0 | `8469759f9cdfaaba52a150b629877985129308461702bc074c3ad7727837db82` |
| Python for the Mac and the VM | 3.14.11+20261215 | `1484d8e95022ead98930a7adb668a33f318c23e99ac148b416d8b9c31f37fcd9` |
| Tart's guest agent | 0.16.0 | `eba1075696c9ef92fd9da6a7d66e2fcaf999f12ea313d83630dea994cfbc459d` |
| GitHub's runner | 2.339.1 | `7858ee3f0b31047857e4d2a5ab1858ac57dc585152033cc3c806434376826962` |
| Apple's macOS image | 26.6.2_25G83 | `885503b7f4b06609e9a512f2befd40f59730640a3f1233e3892d60affdd51c95` |

**The sum of our own program is in the description of #399.** #399 changes the
program, so install only from there. The sum changes with any rebase, because the
archive names its commit.

## Context

- Work item:
  `meta/work/PP-1129-serve-macos-test-jobs-from-the-maintainer-s-mac-in-one-job.md`
- Plan, phase C and stage 1:
  `meta/plans/2026-12-30-PP-1129-serve-macos-test-jobs-from-one-job-virtual-machines.md`

## Testing

- [x] `mise run fix`, `mise run check` and the bare `mise run` exit 0. They ran at
      the top of the stack, not at this one alone.
- [x] Unit tests with a stand-in for Tart cover the life of a VM, each refusal,
      the clean-up after a crash, the exact start switches, and an undo for the
      set-up steps.
- [ ] The maintainer reads the printed set-up steps.

**Not proved until the live tests (stage 1 of the plan).** No VM has been started
with this code. These are open:

- that the walls hold on a real Mac
- that Tart works in an account that is not an administrator
- that the pinned macOS image installs. The Mac gets macOS 26.7.5 first
- that a VM is gone after a crash or a restart, and how long a start takes

## Notes for Reviewers

**Security limits.**

- A flaw in Apple's virtualisation or in Softnet could let a job out of its VM. It
  would land in a separate account with no personal files, no GitHub sign-in and
  no administrator right. From there it could still reach services on the Mac and
  the home network.
- Softnet starts with root rights. Only the VM account can start it. Five public
  reports on version 0.26.0 have no fix. The maintainer accepted on 30 December
  2026 that hostile code which escapes into that account can start Softnet with
  options that keep root rights or redirect ports of the Mac.
- A VM can use the open internet for up to an hour.

**How to undo it.** Before any set-up step, revert this pull request. After one,
run that step's `--undo`, or `mise run mac-vm:remove` for everything. Do this
before the revert, because the revert deletes the scripts. `mac-vm:escape` has no
undo.
