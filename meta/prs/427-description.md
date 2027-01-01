---
type: "pr-description"
id: "427"
title: "[PP-1113] Stop slow daemon starts from failing the forked-daemon tests"
date: "2027-01-01T17:57:49+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1113"
parent: "work-item:PP-1113"
relates_to: ["pr-description:422"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/427"
pr_number: 427
tags: ["design-automation", "daemon", "tests", "flakes"]
revision: "5cd4e0b6"
repository: "accelerator"
last_updated: "2027-01-01T17:57:49+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1113] Stop slow daemon starts from failing the forked-daemon tests

## Summary

On 1 January 2027 the macOS unit job of `main`
([run 53164650989](https://github.com/atomicinnovation/accelerator/actions/runs/53164650989))
failed 13 design-automation cases, and a failed run on `main` makes no
prerelease. Every one failed because a daemon took more than 6 s to start. #422
had cured this for the cases it covered. These 13 were not among them.

None of the 13 is about how fast a daemon starts, and a slow start no longer
fails them. This is phases 5 and 6 of PP-1113's plan, which also shorten the
waits of 17 cases. **PP-1113 stays open** for phases 7 to 9.

One commit corrects a separate failure, seen in the Ubuntu unit job of #425.

## The 13 failures

| Cases | Why they failed | Now |
|---|---|---|
| 11 that start a daemon without the supervisor | `server-info.json did not appear within 6000ms` | a start may take 10 s, as in #422, and the case's own waits begin after it |
| "a warm-up whose launch never returns…" | its 6 s deadline passed during the start | its deadline stands still while the daemon starts |
| "a daemon that exits during start-up…" | its 6 s deadline passed before the daemon could exit | as above |

**One limit does rise, from 6 s to 10 s:** how long a daemon without the
supervisor may take to start. It measures nothing that a case tests. A daemon
that exits before it has started now fails its case at once, with its stderr.

## The failure on #425

[Job 164650397822](https://github.com/atomicinnovation/accelerator/actions/runs/53167104418/job/164650397822)
failed "is read by this system's own means from a process held still". The case
sends SIGSTOP and then reads twice what the process waits for. The signal takes
effect a little later, and the process stopped between the two readings. The
case now waits until `ps` shows the process as stopped.

## Changes

- **`withDaemon`** (test fixture): the start-up limit, and the early failure
  above. Two new cases cover it.
- **`warmUpBrowser`**: takes an optional `supervise` function. Only a test passes
  one, so a real warm-up behaves as before.
- **Eleven cases** of `daemon-lifetime` and `daemon-browser-acquisition` wait
  only as long as what they test needs. Their idle and acquisition budgets do not
  change.
- **Six cases** of `supervised-daemon` and `supervised-daemon-phases` move a
  clock forward by hand. They check that nothing happens one millisecond before
  the limit, and that it happens at the limit.
- **Three cases about a daemon stuck in its shutdown** passed when their daemon
  never started. They now fail then.
- **PP-1113**: its rule about cases that keep real time names the two changes
  that touch them.

## Testing

| Trial | Before | After |
|---|---|---|
| Every daemon is held for 6.2 s as it starts, in six suites | 41 of 89 cases fail, all 13 among them | 2 of 91 fail, see below |
| The case of #425, in a Linux container with busy processors | 2 of 45 runs fail | 0 of 37 |
| The two readings of that case, in the same container | differ 20 times in 1,147 | 0 in 189 |
| The whole unit lane beside 16 busy processes | | 29 of 30 runs pass |

- Each of the 17 shortened cases fails when the behaviour it covers is broken on
  purpose. So do the two cases whose clock now stands still.
- `supervised-daemon` takes 10.7 s alone, before 23.1 s. The unit lane takes
  22 s.

- [x] Unit lane: 350 pass, before 348. Runtime lane: 40 pass.
- [x] `mise run fix` changes nothing, and `mise run check` and the bare
      `mise run` exit 0
- [ ] The unit jobs of this pull request on Ubuntu and macOS

## Notes for Reviewers

- A review of this change found one real fault, now corrected: a daemon that hung
  in its start-up could keep the three stuck-shutdown cases, and with them the
  lane, from ever ending.
- Start with `withDaemon` in `lib/__fixtures__/forked-daemon.js`, then
  `assertAWedgedDaemonEndsExactlyAtItsSigkillGrace` in
  `lib/supervised-daemon.test.js`.
- **Two cases still fail when every daemon starts 6.2 s late.** One sets its own
  limit of 1 s, so the trial must fail it. The other, "a warm-up does not spare
  the following test its own daemon's load of playwright-core", has a real
  deadline of 7 s. It did not fail in the run above, and is left for a later
  phase, as is `daemon.test.js`, which still allows 6 s.
- **The one failed run under load** was "those of its own daemon, each with its
  state and CPU time". Its helper process got 0.84 s of processor time in 12 s
  and needs 1 s. This pull request does not touch that case; it is noted in the
  plan.
- Two cases of the set that must keep real time are affected, by the start alone.
  Everything they measure after it is still in real time.
