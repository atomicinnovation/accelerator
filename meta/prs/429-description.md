---
type: "pr-description"
id: "429"
title: "[PP-1129] Read what macOS really answers in the Mac runner's steps"
date: "2027-01-01T18:30:41+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1129"
parent: "work-item:PP-1129"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/429"
pr_number: 429
tags: ["ci", "macos", "security"]
revision: "5997a2b899f1d07312e9963f17a86328a438330b"
repository: "accelerator"
last_updated: "2027-01-01T19:08:26+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1129] Read what macOS really answers in the Mac runner's steps

## Summary

On a real Mac, `install-programs` installed everything correctly and then said
that Softnet does not have root's right. The check read `stat` with `%Lp`, which
leaves out the set-user-id digit: `750` in place of `4750`. The tests passed
because the pretended Mac answered as we imagined it. This pull request corrects
that, and seven more faults that a look at every command of the steps found.

**This changes `tasks/mac_vm`, so our own program gets a new SHA-256 sum.** See
below for all four sums.

## If the version before is installed

Steps 1 and 2 stay as they are, with the account `ci-vm` and its volume.

1. Make the merged `main` the parent of your jj workspace.
2. Run `mise run mac-vm:install-programs --undo`. It deletes `/opt/ci-vm` only.
   Before that, it ends the background services that macOS runs for `ci-vm`.
   macOS starts them again by itself.
3. Run `mise run mac-vm:install-programs` and compare the four sums below.

Use the new code for the undo. The old undo asks for a sign-out that cannot be
done, and stops.

## Changes

| Fault | Where | What it would have stopped |
| --- | --- | --- |
| `stat` without the set-user-id digit | `facts.py` | steps 3 and 4 |
| macOS runs services for `ci-vm` although nobody signed in, so the account never counted as signed out | `facts.py` | the undo of steps 2 and 3, the upgrade, the removal |
| macOS gives the network of the machines a default route of its own, and the watch took it for a changed network | `host_state.py` | step 4, seconds after the machine starts, then steps 5 and 6 |
| The same route could count as a way out | `facts.py` | the emergency stop |
| A card without an address server gives itself an address in 169.254.0.0/16, and this counted as "address in use" | `test_walls.py` | step 6 |
| `arp` lists group addresses and the Mac itself, and they were offered as "another device" | `test_walls.py` | step 6, after a wrong choice |
| `crontab -r` asks a question at a terminal, in each of up to 30 rounds | `emergency_stop.py` | the emergency stop |
| With a lost note, the advice to delete the volume did not mention the keeper's log | `emergency_stop.py` | nothing, but the evidence was lost |

- **Signed out** now means that only programs in macOS's own folders run for
  `ci-vm`, without a sign-in window and without a virtual machine. A program can
  give itself such a name, so what is left is ended with root's right before each
  deletion. The emergency stop still goes on only when nothing is left.
- **The log** of a volume without a note is copied for root before the advice. Each
  copy goes to a new folder, and only a real folder counts as the log. If the copy
  fails, the advice first gives the command for it.
- **Tests** ask the real `stat`, `find`, `ps`, `defaults`, `ifconfig`, `netstat`,
  `cp` and `mktemp` on macOS. They need no root and write only in temporary
  folders. The pretended Mac now answers in the real forms, and the old code fails
  with it.

The network rules and the pins are unchanged.

## The four SHA-256 sums for `install-programs`

| Archive | SHA-256 | Where it is found again |
| --- | --- | --- |
| tart | `5816bc7d7c292bea1255a0f6a394d3765b07fe776ed899cf8e8de4459a2c1411` | `tasks/mac_vm/pins.toml`, unchanged |
| softnet | `8469759f9cdfaaba52a150b629877985129308461702bc074c3ad7727837db82` | `tasks/mac_vm/pins.toml`, unchanged |
| python | `1484d8e95022ead98930a7adb668a33f318c23e99ac148b416d8b9c31f37fcd9` | `tasks/mac_vm/pins.toml`, unchanged |
| program | `da191a37aeb231278541b79bee07ddd779e490d648f8e36f449dd709e135dbb2` | only here; packed from commit `c700ccba` |

The program's archive names its commit, so **its sum is right only while commit
`c700ccba` keeps its id**. Merge this pull request with a merge commit. A rebase, a
restack or a squash gives another sum, and this table must then change too.

## Context

- Work item: `meta/work/PP-1129-serve-macos-test-jobs-from-the-maintainer-s-mac-in-one-job.md`
- Plan: `meta/plans/2026-12-30-PP-1129-serve-macos-test-jobs-from-one-job-virtual-machines.md`, new decisions D62 to D64

## Testing

- [x] Each correction had a failing test first. The safety corrections after the
  review have tests as well.
- [x] The new checks of step 3 were read on a Mac with the version before
  installed. All four hold, and the account counts as signed out.
- [x] `mise run fix` changes nothing. `mise run check` and the bare
  `mise run` exit 0.
- [ ] No step and no undo has run with this code.
- [ ] Not tried on a real Mac, because it needs root, the account `ci-vm` or a
  running machine: the default route of the machines' network (taken from published
  routing tables), Tart's and Softnet's outputs (read in their sources), the
  question of `crontab` (read in Apple's source), `pwpolicy`, the deletion of the
  account and volume, and what macOS leaves running after a real sign-out.

## Notes for Reviewers

- Please read `account_is_signed_out` and its callers first. Before, any program of
  `ci-vm` held a deletion up. Now a hostile program with a name of macOS that starts
  itself again at once can outlive a removal. That case is the emergency stop's.
- **How to undo it.** Revert this pull request. The faults then come back.
