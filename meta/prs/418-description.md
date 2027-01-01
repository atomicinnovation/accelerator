---
type: "pr-description"
id: "418"
title: "[PP-1143] Run the browser integration tests last on macOS"
date: "2027-01-01T12:04:14+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1143"
parent: "work-item:PP-1143"
relates_to: ["work-item:PP-1114", "work-item:PP-1121"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/418"
pr_number: 418
tags: ["build-system", "ci", "flakes", "macos"]
revision: "9c9860bdda37006da0f1c1598932d33e552a1671"
repository: "accelerator"
last_updated: "2027-01-01T12:04:14+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1143] Run the browser integration tests last on macOS

## Summary

The macOS integration job on `main` often fails because a Chromium start hangs
for 30 s. Hosted macOS machines most probably stall once, about five minutes
into a job, and the browser lane usually runs then. This PR runs that lane after
the other integration lanes on macOS. It also makes a start that does not finish
show what the browser was waiting for, since the cause of the stall is not
known.

## Evidence for the order

In 44 macOS integration jobs, most stalls began 294 to 318 s after the job's
start. 13 of the 26 jobs whose browser lane ran at that time stalled, and 0 of
the other 18. In six jobs that ran to the end, the other lanes ended 475 to
626 s into the job, so the browser lane now starts well after the stall.

## Changes

**Order**

- `mise.toml`: the lanes other than `test:integration:design-automation` move
  into a roll-up, `test:integration-without-browser`. `test:integration` depends
  on that roll-up and on the browser lane, so it starts the same lanes at the
  same time as before.
- `main.yml`: on macOS, `test-integration` runs the new roll-up in one step and
  the browser lane in the next. The browser step runs when the first step fails,
  but not when a set-up step did. The job fails if either does. On Linux the job
  still runs `test:integration` in one step.
- `tasks/ci_experiment/failed_repetitions.py`: the experiment harness took a
  job's last `mise run` step as its one task step. It now takes every step that
  ran tests, and leaves out steps that did not run.
- `tasks/shared/ci_timing/failures.py`: a failed job's record names the failing
  tasks of every failing step, not only of the first. So a job in which both
  parts fail shows both.

**Evidence**

- `browser-wait.js`: on macOS, one second of `sample` of the browser's main
  process, cut to 60 lines of stacks and 15 of their ends. On Linux,
  `/proc/<pid>/wchan`, and the kernel stack where it can be read without root.
- `supervised-daemon.js`: a cold start that fails prints that after the list of
  the browser's processes, and then the machine's uptime. The reading comes
  before anything stops the browser and is given up after 5 s. A reading that
  fails takes one line.

## What a failure now shows

The pinned Chromium, stopped with `SIGSTOP` during its start. The middle of the
stack is cut here:

```text
cold start outlasted its bound of 8000ms while waiting on cold-start:
request … (navigate) began launching Chromium 7792ms ago and has not finished
server-stopped.json: none
browser processes (pid, state, CPU time, elapsed time, name, Chromium type):
  63232  Ts (stopped)  CPU 0:00.01  elapsed 00:08  chrome-headless-  -
browser 63232 sampled for 1 s, each thread down to what it waits in:
  807 Thread_45045902   DispatchQueue_1: com.apple.main-thread  (serial)
  + 807 start  (in dyld) + 6992
  …
  + 807 +[NSApplication sharedApplication]  (in AppKit) + 128
  …
  + 807 SLSMainConnectionID  (in SkyLight) + 28
  …
  + 807 _LSCopyApplicationInformation  (in LaunchServices) + 1188
  + 807 LSClientToServerConnection::sendWithReply(void*)  (in LaunchServices) + 68
  + 807 xpc_connection_send_message_with_reply_sync  (in libxpc.dylib) + 284
  …
  + 807 mach_msg2_trap  (in libsystem_kernel.dylib) + 8
  …
machine uptime: … s
```

It names the wait: the browser had asked LaunchServices for something and had no
answer yet.

## Testing

- [x] Tests of the workflow and the task graph hold the order, the conditions of
  the steps, and that `test:integration` still reaches every lane.
- [x] A saved macOS log, read by the CI timing tool with the browser lane's lines
  moved to the end, gives the same 14 lanes and the same 40 browser tests.
  `measure:check-coverage` reads its lanes from the same place.
- [x] The evidence is shown with a stand-in browser, with a stopped process and
  with the pinned Chromium.
- [x] A missing, refusing or silent `sample` leaves the same failure with one
  line more. A start that succeeds and an aborted test read nothing.
- [x] A reading that outlasts the timeout of `node --test` does not change the
  failure that is reported.
- [x] `mise run fix` changes nothing, and `mise run fix`, `mise run check` and
  the bare `mise run` exit 0.
- [ ] After the merge, on `main`: see below.

## Notes for Reviewers

- **Only `main` can prove the order.** A pull request has no macOS integration
  job. In the first `Run integration tests (macos-latest)` after the merge, check
  that "Run the browser integration tests" starts after "Run the integration
  tests without a browser" has ended and later than 318 s into the job, and that
  both report their tests. Then count the jobs without a hung start, for
  PP-1114.
- The macOS job takes longer, by at most the time of the browser lane. That
  took 50 to 125 s in most of the jobs studied.
- If an earlier lane fails before the stall, the browser lane can still meet it.
  The job has failed by then.
- If the stall follows the browser and not the time, the new order does not help.
  The new evidence would then show what the browser waits for.
- Chromium's own frames carry wrong names in the sample, because the pinned
  browser has no symbols. The names of the system's calls are right.

## Context

- Work item: `meta/work/PP-1143-run-the-browser-integration-tests-last-on-macos.md`
- PP-1114 made the lane tolerate slow starts and holds the study of the stall.
  PP-1121 added the evidence that this PR extends.
