---
type: "pr-description"
id: "434"
title: "[PP-1129] Let the Mac runner fetch its jobs: registrar, start and stop"
date: "2027-01-02T01:39:52+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1129"
parent: "work-item:PP-1129"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/434"
pr_number: 434
tags: ["ci", "macos", "security"]
revision: "2a12bddbe591abc605888a28c5085c4357635ae1"
repository: "accelerator"
last_updated: "2027-01-02T01:39:52+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1129] Let the Mac runner fetch its jobs: registrar, start and stop

## Summary

Phase D of the plan: the part that fetches jobs from GitHub. `mise run
mac-vm:start -- --hours 8` serves the macOS unit test job of the maintainer's
own pull requests, each in a one-job virtual machine. `mise run mac-vm:stop`
ends that, and `-- --now` deletes the running machine too. Merging this starts
nothing: the switch stays off until the maintainer starts the service at a
terminal.

**This changes `tasks/mac_vm`, so our own program gets a new SHA-256 sum**,
below.

## Changes

- **Who gets in** (`waiting_jobs.py`). A job gets a machine only when its run,
  its one open pull request, each change of its branch and its label pass the
  rules. While the machine starts, all of it can change, so everything is asked
  anew just before the registration. Any doubt, error, slow or odd answer means
  no runner.
- **Runners** (`runners.py`). One runner for one job, with one label. Each name
  is noted before GitHub hears it, so a lost answer leaves no runner behind. An
  unknown runner stops the service.
- **The service** (`registrar.py`, `serving.py`). The switch is set last. It is
  cleared first at each kind of end, and tried until the end time, also after
  the window closes. Three refusals in an hour, ten minutes without GitHub, or a
  keeper that is gone end the service.
- **The secret.** The runner's configuration passes from `gh` through memory to
  the keeper's socket. It is in no argument, file, log or error text, and tests
  look.
- **What is left** (`keeper.py`, `runners.py`). The stop also counts a machine
  that the keeper is still to make, and a registration whose answer was lost.
- `channel.py` bounds the whole time of a read, where it bounded each byte.
- `tart create` names the raw disk format. That is Tart's default as well, and
  it does not leak kernel memory (openai/tart issue 1427).
- `tasks/README.md` has the section "The Mac's virtual machines".

## The four SHA-256 sums for `install-programs`

| Archive | SHA-256 | Where it is found again |
| --- | --- | --- |
| tart | `5816bc7d7c292bea1255a0f6a394d3765b07fe776ed899cf8e8de4459a2c1411` | `tasks/mac_vm/pins.toml`, unchanged |
| softnet | `8469759f9cdfaaba52a150b629877985129308461702bc074c3ad7727837db82` | `tasks/mac_vm/pins.toml`, unchanged |
| python | `1484d8e95022ead98930a7adb668a33f318c23e99ac148b416d8b9c31f37fcd9` | `tasks/mac_vm/pins.toml`, unchanged |
| program | `155d880125e88dd4b39e1cd83c75cf97e31d647d83bf91857730d026f0316c4d` | only here; packed from commit `2a12bddb` |

The sum is right only while commit `2a12bddb` keeps its id. Merge with a merge
commit. After a rebase, a restack or a squash, compute it again.

## If the version before is installed

The base image and its clicks are kept. The cheapest moment is after step 4
(make-base-image) and before step 5. The full list is under "Update" in the new
section of `tasks/README.md`. After an upgrade, step 7 asks for a new answer.

## Context

- Work item:
  `meta/work/PP-1129-serve-macos-test-jobs-from-the-maintainer-s-mac-in-one-job.md`
- Plan:
  `meta/plans/2026-12-30-PP-1129-serve-macos-test-jobs-from-one-job-virtual-machines.md`,
  decisions D65 to D74

## Testing

- [x] Every limit of "The host program's own limits" has a test. About 40 single
  guards were taken out one by one, and a test failed for each.
- [x] The registrar and the real keeper talk over a real socket, with stand-ins
  for Tart and GitHub.
- [x] 500 random mixtures of lost answers, pushes, sleeps and stops left no
  switch, runner or secret behind without a word.
- [x] Read-only questions to the real GitHub: real runs of this repository are
  admitted, closed and pushed-over ones are not.
- [x] `mise run fix` changes nothing. `mise run check` and the bare `mise run`
  exit 0.
- [ ] **Not tried, because it changes something:** a registration, its labels,
  the removal of a runner, and setting or clearing the variable. They follow
  GitHub's documentation. If GitHub gives the runner one more label, the service
  stops.
- [ ] Not tried on the Mac: start and stop with the installed program.

## Notes for Reviewers

- Please read `waiting_jobs.py`, `Registrar._register` and `Service` first.
- Until the watcher of phase E exists, a job that nobody serves waits up to 24
  hours. Cancel such a run by hand.
- **How to undo it.** Run `mise run mac-vm:stop -- --now`, then revert.
