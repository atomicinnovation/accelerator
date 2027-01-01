---
type: "pr-description"
id: "417"
title: "[PP-1121] Keep a daemon's record until its abandoned wait is diagnosed"
date: "2027-01-01T11:31:26+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1121"
parent: "work-item:PP-1121"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/417"
pr_number: 417
tags: ["design-automation", "daemon", "tests", "flakes"]
revision: "c386c651ac57a6760229a539596377b0d7a5966b"
repository: "accelerator"
last_updated: "2027-01-01T11:31:26+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1121] Keep a daemon's record until its abandoned wait is diagnosed

## Summary

This corrects a race that made a test of #409 fail on `main`. "When the test
ends with a cold start still running" expected the phase `cold-start` and got
`unrecorded` in
[a macOS unit job](https://github.com/atomicinnovation/accelerator/actions/runs/53126185927/job/164512232175).

## Cause

The daemon had written its record: the test waits for the `<launching>` line,
and the daemon logs that only after the record. The record was removed too
soon.

1. The test body ends, so the supervisor closes the command's connection and
   stops the daemon.
2. The daemon exits, and the supervisor removes its state directory.
3. The supervisor sees the closed connection and reads the record to name the
   phase.

Node handles a child's exit before a closed connection when both are waiting.
Step 2 comes before step 3 when the test process is busy for as long as the
daemon takes to exit. Then the record has gone.

## Changes

- **Supervisor**: it removes the directories only when the daemons have gone
  *and* every pending wait has settled, which is after its diagnosis.
- **New test**: it holds the event loop until the daemon has ended, so the
  losing order happens every time.

- **A second race in the same file**, found by the runs under load: "or that
  its daemon has gone" kills its daemon and reads the processes as soon as the
  connection closes. `ps` can still show the daemon then. The reading now waits
  until the daemon has ended.

No assertion changes, and the test that failed on `main` is itself unchanged.
Only the test supervisor and its tests change; the daemon that a real crawl
runs does not.

## Testing

All runs under load had 16 busy processes beside them, on macOS.

| What ran | Before | After |
|---|---|---|
| The new test | 5 of 5 failed | 5 of 5 passed, and 300 of 300 under load |
| The failed test, with the test process held for 1 s | 3 of 3 failed, with the message from `main` | 5 of 5 passed |
| "or that its daemon has gone", under load | 38 of 1500 failed | 0 of 1500 failed |
| The whole file, under load | | 0 of 240 failed |

- [x] `mise run fix` changes nothing, and `mise run check` and the bare
      `mise run` exit 0
- [ ] The unit jobs of this pull request on Ubuntu and macOS

## Notes for Reviewers

- No other case in `supervised-daemon-browser-processes.test.js` or
  `supervised-daemon.test.js` has this pattern. The others that assert a phase
  await the lost command inside the test body, before anything is removed.
- This does not explain the failures "daemon deadline of 6000ms … passed while
  waiting on unrecorded". Those are diagnosed while the directory still exists:
  there the record had not been written in time. PP-1113 covers them.
