---
type: "work-item"
id: "PP-1143"
external_id: "PP-1143"
aliases: ["draft-8ec3zj"]
title: "Run the browser integration tests last on macOS"
date: "2027-01-01T11:16:26+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "in-progress"
kind: "task"
priority: "high"
parent: "work-item:PP-1024"
relates_to: ["work-item:PP-1114", "work-item:PP-1121"]
tags: ["build-system", "ci", "flakes", "design-automation", "macos"]
last_updated: "2027-01-02T11:06:39+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1143: Run the browser integration tests last on macOS

**Kind**: Task
**Status**: In Progress
**Priority**: High
**Author**: Toby Clemson

## Summary

The macOS integration job on `main` often fails because a Chromium start hangs
for 30 s. Hosted macOS machines most probably stall once, about five minutes
into a job, and the browser lane usually runs then. Run that lane after the
other integration lanes on macOS, and make a start that does not finish show
what the browser was waiting for.

## Context

**Terms.** *Browser lane* is `test:integration:design-automation`, the one
integration lane that starts a browser. *Cold start* and its bound of 32 s are
PP-1114's. The *evidence* is what PP-1121 prints when a cold start fails.

PP-1114's study of 44 macOS integration jobs found that the machine stalls for
up to 42 s, mostly about 294 to 318 s after the job starts. Of the jobs whose
browser lane ran at that time, 13 of 26 stalled. Of the others, 0 of 18 did.

It happened again on `main` on 2027-01-01, in run 53126185927, 306 s after the
job started. That browser had a `gpu-process` child and had used 0.12 s of CPU
time, and its stderr said `Terminating current process after 15 seconds with no
connection`. So its processes could not reach each other. The evidence does not
show what the browser's own process was waiting in.

**Decision.** On 2027-01-01 the user chose to run the browser lane last on
macOS, and to add what the browser waits for to the evidence. PP-1114 leaves
job scheduling and workflow changes out of its scope, so this is an item of its
own.

## Requirements

1. On macOS, the `test-integration` job runs the browser lane after every other
   lane of `test:integration` has ended. The tests, their limits and the lane's
   own command stay the same. Linux and local runs keep their order.
2. Neither part hides the other. The browser lane runs even if an earlier lane
   failed, both results are reported, and the job fails if either part does.
3. When a cold start fails, the evidence also holds:
   - on macOS, one second of `sample` of the browser's main process, taken
     before anything stops it and cut short;
   - on Linux, what the kernel says the process waits in, if it can be read
     without root, and otherwise nothing;
   - the machine's uptime.
4. That reading never changes which failure is reported. It does not run when a
   start succeeds or a test is aborted. It is given up after 5 s, and says so in
   one line if the tool is missing or refuses. It prints no environment, no
   command line and no token, and writes the home folder as `~`.

Out of scope: finding or fixing the cause of the stall, and any change to the
cold-start bound or a timeout.

## Acceptance Criteria

- [x] On macOS the workflow runs `test:integration-without-browser` and then the
      browser lane, each in a step of its own. The browser step runs when the
      first step fails, and not when a set-up step failed. Neither step may
      fail without failing the job. Tests of the workflow hold this.
- [x] On Linux the workflow still runs `test:integration` in one step, and that
      roll-up still reaches every lane it did before.
- [x] `measure:check-coverage`, the CI timing tool and the CI experiment harness
      still read the browser lane and the other lanes from a macOS job with two
      test steps.
- [x] Given a browser whose start does not finish, when the cold start fails on
      macOS, then the failure shows the stack of the browser's main thread and
      the machine's uptime. It is shown with a stand-in and with the pinned
      Chromium held by `SIGSTOP`.
- [x] Given a `sample` that is missing, refuses or never answers, when a cold
      start fails, then the failure is the same one, with one line saying why
      there is no stack.
- [x] Given a start that succeeds or a test that is aborted, nothing is read.
- [x] After the merge, in the next macOS integration job on `main`: the step
      "Run the browser integration tests" starts after "Run the integration
      tests without a browser" has ended, and later than 318 s into the job.
      Run 53142740328, the first after the merge: the other lanes ended 606 s
      into the job, and the browser step then ran from 606 to 639 s.

On 2 January 2027, 13 macOS integration jobs on `main` have run in this order. In
each the browser step started 453 to 768 s into the job, and no browser test
failed. PP-1114 lists the runs and counts on to 20.

## Open Questions

- None.

## Dependencies

- Blocked by: none.
- Blocks: none.
- Related: PP-1114, whose count of 20 jobs without a hung start this should let
  finish; PP-1121, which added the evidence; PP-1024, the parent for recurring
  flakes.
- External: GitHub's hosted macOS machines.

## Assumptions

- The stall comes at a time after the job starts, not because of the browser
  lane. If it follows the browser, moving the lane does not help, and the new
  evidence is what will show why.

## Technical Notes

**Order.** The lanes other than the browser lane move into a roll-up of their
own, `test:integration-without-browser`, and `test:integration` depends on it
and on the browser lane. So every lane is still listed once, and a run of
`test:integration` starts the same lanes at the same time as before. The
workflow has a step for Linux and two for macOS. Three other forms were
rejected:

- mise's `wait_for` cannot depend on the system and would change the order
  everywhere. mise also stops at the first failed lane, so that failure would
  hide the browser lane.
- One step with two commands needs shell to keep both results, and the CI tools
  read a step of plain `mise run` commands only.
- A separate job needs another scarce macOS machine, and its browser lane
  could meet the stall of that machine.

In six macOS jobs that ran to the end, the other lanes ended 475 to 626 s into
the job, well after the stall. If an earlier lane fails
first, the browser step can still start during the stall. The job has failed by
then.

**Experiments.** The CI experiment harness took a job's last `mise run` step as
its one task step. It now takes every step that ran tests. The CI timing tool
named the failing tasks of the first failing step only. It now names those of
every failing step, so a failure of both parts shows both.

**Evidence.** `browser-wait.js` reads the wait, and `supervised-daemon.js`
prints it after the browser's processes. The reading blocks the test's process,
as the one of `ps` does. So it can outlast the timeout of `node --test`, and
the failure already decided is still the one reported.

## Drafting Notes

- "Browser tests" means the design-automation lane only. The end-to-end tests
  have a job of their own.
- The uptime is the machine's, not the job's. A hosted machine starts shortly
  before its job.

## References

- Related: PP-1114, PP-1121, PP-1080, PP-1024
- Run: https://github.com/atomicinnovation/accelerator/actions/runs/53126185927
