---
type: "pr-description"
id: "419"
title: "[PP-1129] Correct and rename the set-up steps of the Mac runner"
date: "2027-01-01T12:28:35+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1129"
parent: "work-item:PP-1129"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/419"
pr_number: 419
tags: ["ci", "macos", "security", "usability"]
revision: "fa05d2eabd210e3bc0e1a46267e53f9c3381853d"
repository: "accelerator"
last_updated: "2027-01-01T13:24:30+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1129] Correct and rename the set-up steps of the Mac runner

## Summary

A review of the set-up steps for the Mac's virtual machines found eight faults
before anybody ran a step. This pull request corrects them. It also gives each
step a name that says what it does, in place of `u2` to `u8`.

**This changes `tasks/mac_vm`, so our own program gets a new SHA-256 sum.** See
below for all four sums that `install-programs` asks about.

Nothing is installed, no runner is registered and the switch on GitHub is not
set. No step has been run.

## Changes

**New names.** `mise run mac-vm:setup` shows the order as "step 3 of 7: install
the programs". There are no second names.

| Old | New |
| --- | --- |
| `mac-vm:u2` | `mac-vm:accept-licences` |
| `mac-vm:u3` | `mac-vm:create-account` |
| `mac-vm:u4` | `mac-vm:install-programs` |
| `/opt/ci-vm/u5` | `/opt/ci-vm/make-base-image` |
| `/opt/ci-vm/u6` | `/opt/ci-vm/make-job-image` |
| `mac-vm:u7` | `mac-vm:test-walls` |
| `mac-vm:u8` | `mac-vm:decide` |
| `mac-vm:upgrade` | `mac-vm:upgrade-programs` |
| `mac-vm:escape` | `mac-vm:emergency-stop` |
| `mac-vm:remove` | `mac-vm:remove-everything` |

**Corrections.**

- `create-account` needs Full Disk Access for the terminal app, because its last
  command, `tmutil addexclusion -v`, does. It now says so, checks it before its
  first change, and reminds the person at every end to take it back.
- `install-programs` asked whether one description shows four sums, and the newest
  one showed one. It now prints the page of each sum: `pins.toml` at the commit to
  install, and the merged pull request that brought the commit.
- `make-base-image` asked for Return "when this is done" before there was a
  window. Return now starts the download.
- `make-base-image` deleted the old job image during an upgrade, although the plan
  keeps it for the way back. An image stays as long as the old program is there.
- `make-base-image` said that it changes "nothing else". It now names the lease
  time that Softnet writes for the whole Mac, and the two commands that delete it.
- A "no" in `decide` counted as done. Only a yes does now, and only for the program,
  the job image and the run of the wall tests that were judged. After a new image or
  newer wall tests, `mac-vm:setup` shows "open again". The step names the file with the
  table of the walls, which the run after the restart no longer overwrites.
- The undo of `create-account`, `remove-everything` and `emergency-stop` deleted
  whatever volume a plain file named. They now show its name, UUID, size, used space
  and mount point. They never delete a volume with a role, one that macOS starts
  from, one on another disk, or the one with the home folder. The first two ask for
  the volume's name, and `emergency-stop` asks one short question. A note that
  names such a volume can be forgotten, so that no step is stuck on it.
- `make-base-image` checks for macOS 26.7.5 or a later macOS 26.
- `remove-everything` stops when GitHub does not say whether the switch is set.
- `emergency-stop` ended nothing when its note was lost. It now ends every program
  of the account `ci-vm` and switches its sign-in off before it compares any note.
  The notes guard the deletions alone. It asks once when the account has no note, and
  says at the end what was ended, what stays and how to delete it. `remove-everything`
  also ends the service first.
- `install-programs` stops in a plain git clone. See below.
- Each step ends with the next one and its account. `test-walls` asks for the
  restart only when its machine is ready. `mac-vm:setup` shows an upgrade that is
  half done.

The network rules, the pins and the keeper are unchanged. The plan has the new
names, the new texts and the decisions D49 to D61.

## The four SHA-256 sums for `install-programs`

| Archive | SHA-256 | Where it is found again |
| --- | --- | --- |
| tart | `5816bc7d7c292bea1255a0f6a394d3765b07fe776ed899cf8e8de4459a2c1411` | `tasks/mac_vm/pins.toml`, unchanged |
| softnet | `8469759f9cdfaaba52a150b629877985129308461702bc074c3ad7727837db82` | `tasks/mac_vm/pins.toml`, unchanged |
| python | `1484d8e95022ead98930a7adb668a33f318c23e99ac148b416d8b9c31f37fcd9` | `tasks/mac_vm/pins.toml`, unchanged |
| program | `50657454e133f6984af878debc226cbef945756ef00cb10f4d3160e4dd6b4e65` | only here; packed from commit `f0add1f2` |

The program's archive names its commit, so **its sum is right only while commit
`f0add1f2` keeps its id**. Merge this pull request with a merge commit. A
rebase or a squash gives another sum. `mise run mac-vm:fetch` prints all four and
installs nothing.

**Run these steps in a jj workspace with the merged `main` as its parent.** jj
packs the program from its commit, so `install-programs` and `mac-vm:fetch` stop in
a plain git clone.

## Context

- Work item:
  `meta/work/PP-1129-serve-macos-test-jobs-from-the-maintainer-s-mac-in-one-job.md`
- Plan:
  `meta/plans/2026-12-30-PP-1129-serve-macos-test-jobs-from-one-job-virtual-machines.md`

## Testing

- [x] Each correction had a failing test first. All use the repository's stand-ins
      for the Mac and for Tart.
- [x] The look at a volume ran once against a real Mac, and it only read. It
      refused all twelve volumes that macOS made, the one with the home folder among
      them.
- [x] `mise run fix` changes nothing. `mise run check` and the bare `mise run` exit
      0.
- [ ] No step has run on a Mac. The refusal without Full Disk Access was tried
      with a stand-in only, and so was the command that switches the sign-in off.

## Notes for Reviewers

- `tasks/mac_vm/steps/volume_to_delete.py` is new and decides about a deletion.
  Please read it first.
- A plain volume without a role, on the same disk, is told apart only by the
  person who reads its name.
- **How to undo it.** Revert this pull request. The old names and faults then come
  back. Nothing on a Mac has to be undone.
