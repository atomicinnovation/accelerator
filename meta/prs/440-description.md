---
type: "pr-description"
id: "440"
title: "[PP-1113] Hold no daemon still in the process group of its tests"
date: "2027-01-02T14:56:17+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1113"
parent: "work-item:PP-1113"
relates_to: ["work-item:PP-1024", "pr-description:422", "pr-description:427", "pr-description:438"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/440"
pr_number: 440
tags: ["design-automation", "daemon", "tests", "flakes"]
revision: "cf3bc4b3"
repository: "accelerator"
last_updated: "2027-01-02T14:56:17+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1113] Hold no daemon still in the process group of its tests

## Summary

On macOS runners, the lane `test:unit:design-automation` sometimes ended with "killed by SIGHUP" although no test had failed. Some tests stop a daemon with SIGSTOP, and that daemon was in the same process group as the lane. Every daemon under test now leads a process group of its own, so a stopped one can no longer end the lane.

This repairs a flake that PP-1113 brought in (#422, #427). It belongs to the recurring flakes of PP-1024. Only tests, their helpers and `tasks/README.md` change.

## Changes

- **`supervised-daemon.js` and `forked-daemon.js`**, which start the daemons under test, fork them with `detached: true`. The launcher already starts the real daemon in a session of its own.
- **`holdStill`** is a new helper, and every test that stops a process now uses it. It fails the test when the stopped process shares the group of its tests, and ends that process.
- **The stopped `/bin/sleep`** in `browser-wait.test.js` also gets a group of its own.
- **`tasks/README.md`** states the rule and its reason.

## Cause

1. With several tasks to run, mise gives each one its own process group. The macOS kernel counts the processes that link such a group to the rest of its session. For this lane, the count is 1.
2. When the count falls to 0 while a member of the group is stopped, the kernel sends SIGHUP to every member.
3. On a GitHub macOS runner, everything runs in launchd's own session. A process there whose parent dies is adopted by launchd. It does not raise the count, but its end lowers it.
4. The case "a daemon forked over IPC stops when its parent dies" makes such a process. If it ends while another suite holds a daemon still, the lane dies.

**Proved** on a macOS runner, in [run 53311906783](https://github.com/atomicinnovation/accelerator/actions/runs/53311906783), with the code of `main`:

| Measured | Result |
|---|---|
| Session of the runner, mise and the lane | 1, which is launchd's |
| A small program: stopped process in the lane's group, and an adopted process ends | count 1 to 0, SIGHUP in 3 of 3 |
| The same program: stopped process in its own group | count 1 to 0, SIGHUP in 0 of 3 |
| The real lane | count 1 to 0, about 3 s after its held start-ups began |

**Inferred:**

- That the case in step 4 is what lowered the count in the real lane. The measurement saw the count fall, but not which process ended.
- That the two failed jobs died in this way. They ended at the point of the lane where daemons are held, but nobody measured their count.

The failed jobs are in run 53303982207 (#439) and run 53230036636, both on 2 January. The other five failed macOS unit jobs since 31 December do not contain SIGHUP. Failed jobs that a later re-run replaced were not searched.

## Testing

- [x] Without the new process groups, exactly the six cases that stop a process fail, each in `holdStill`. With them, all 72 cases of the three suites pass
- [x] The unit lane, 20 times in a row: 350 cases pass each time, none skipped
- [x] `mise run fix` changes nothing, and `mise run check` and the bare `mise run` exit 0
- [ ] The macOS unit job on this pull request's head

The 20 runs show that the tests still pass. They are **no evidence that the SIGHUP is gone**: 13 runs of the old code on the same Mac never had it either, because a terminal session there is not launchd's. The evidence for the fix is the table above, and `holdStill`, which refuses a stop inside the lane's group.

## Notes for Reviewers

- **Ctrl-C during a start-up:** the daemon no longer gets the Ctrl-C itself. It stops when it loses its parent, but it listens for that only after it has started. One that is interrupted earlier runs until its idle time is over, which is at most 120 s in these suites. To close that gap, `daemon.js` would have to change, and this pull request leaves product code alone.
- **An interrupted hold:** if the test process is killed while it holds a daemon still, for about 2 s at most, the stopped daemon is left behind. `tasks/README.md` says so.
- **The product:** the design daemon and the visualiser server both call `setsid` when they start, so a stop of either one cannot reach the user's shell or its other programs.
