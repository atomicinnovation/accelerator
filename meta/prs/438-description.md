---
type: "pr-description"
id: "438"
title: "[PP-1113] Finish taking real waits out of the daemon tests"
date: "2027-01-02T11:34:18+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1113"
parent: "work-item:PP-1113"
relates_to: ["pr-description:422", "pr-description:427"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/438"
pr_number: 438
tags: ["design-automation", "daemon", "tests", "test-timing"]
revision: "aac51ad1"
repository: "accelerator"
last_updated: "2027-01-02T11:34:18+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1113] Finish taking real waits out of the daemon tests

## Summary

This is phases 7 to 9 of PP-1113's plan, the last ones. The remaining tests of the design daemon that slept for longer than they needed no longer do, and the whole unit lane has passed 20 times in a row. Only tests, their fixtures and the lane's floor change, and no production code does.

Phases 1 to 6 merged in #422 and #427.

## Changes

- **`daemon.test.js`**: each of its 13 cases that start a daemon slept for 300 ms before it deleted the daemon's folder. They now wait until the daemon has exited, and assert that it has gone. A daemon that does not leave within 8 s is killed, and its case fails. A daemon may take 10 s to start, as in the other suites, in place of 6 s.
- **The launch-timeout case** of the same file waits for a load of 200 ms in place of 1 s.
- **The declared-test suite** waited 5 s for the kill of a daemon that never finishes closing its browser. It now asks for that kill after 1 s. Its hung command still meets its 6 s deadline in real time.
- **A nested test run that hangs** is ended after 30 or 90 s, before its case times out. The case then shows what the run had printed and ends the daemons that are left.
- **"a warm-up does not spare the following test its own daemon's load of playwright-core"** no longer counts a daemon's start towards its 7 s deadline.
- **The lane's floor** rises from 348 to 350 cases, which is what it runs today.

## Results

| Run alone | Before PP-1113 | Now |
|---|---|---|
| `supervised-daemon` | 23.1 s | 10.7 s |
| `daemon` | 11.5 s | 6.2 s |
| `daemon-lifetime` | 12.3 s | 11.5 s |
| `daemon-test-declaration` | 11.5 s | 21.4 s |
| its case changed here | 11.4 s | 7.6 s |
| the whole unit lane | 23.2 s | 21.8 s |

The plan expected about 18 s for the lane. Since the first measurement, #418 gave another case of `daemon-test-declaration` a third nested test. That case now takes 21.3 s and sets the time of its suite and of the lane. The other four suites that the plan measured take as long as before.

## Testing

- [x] The unit lane, 20 times in a row on the final code: 350 cases pass each time, none skipped
- [x] `mise run fix` changes nothing, and `mise run check` and the bare `mise run` exit 0
- [x] Each changed behaviour was broken on purpose, and tests failed. Without the wait for the daemon's exit, 11 of the 13 cases of `daemon.test.js` fail; in the other two the daemon was already leaving
- [x] With every daemon held for 6.2 s as it starts, all cases of `daemon.test.js` and `browser-warm-up.test.js` pass. With the earlier limits they fail
- [x] Two unit jobs on Ubuntu and two on macOS, on this pull request's head

## Notes for Reviewers

- Start with `withForkedDaemons` in `lib/daemon.test.js`. Most of that file's diff is indentation, because the cases no longer stop their own daemons. Hide whitespace to read it.
- **A kill after 1 s is shorter than the daemon's own forced exit of 3 s.** That is safe in the declared-test suite only because none of its daemons gets that far. Two leave within 5 ms, and the third is the one that has to be killed.
- **Two cases can still fail when a daemon takes more than 6 s to start**: the two in `browser-warm-up-slow-first-launch.test.js`. PP-1113 keeps them wholly in real time. Changing that needs a change to the work item first.
- **One case can still fail on a very busy machine**: "those of its own daemon, each with its state and CPU time" needs 1 s of processor time within 12 s. It failed once in 30 loaded runs during #427 and never in these 20.
- #427 raised the time a daemon may take to start from 6 s to 10 s. PP-1113 did not allow that for the converted cases until the user did, on 2 January 2027. All its criteria now hold.
- A later change could move the cases of `daemon.test.js` onto `withDaemon`, which now does nearly the same as their own helper.
