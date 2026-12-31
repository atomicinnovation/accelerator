---
type: "pr-description"
id: "412"
title: "[PP-1140] Steady two tests that failed although their code was right"
date: "2026-12-31T21:04:08+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1140"
parent: "work-item:PP-1140"
relates_to: ["work-item:PP-1121"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/412"
pr_number: 412
tags: ["design-automation", "daemon", "tests", "flakes"]
revision: "7a34585a568e3ff079bbcfebcdd17f10db94c1c3"
repository: "accelerator"
last_updated: "2026-12-31T21:04:08+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1140] Steady two tests that failed although their code was right

## Summary

**This is the top of two stacked pull requests: #411 and this one.** They merge
together through this one, which holds the commits of both and whose base is
`main`. Its list of changed files therefore shows both. The changes to `tasks/`
and `tests/unit/tasks/` belong to #411.

Two tests failed now and then and cost full gate runs. One read a log between
the child's two writes. The other worked out an idle period from two readings
of the system clock, which the operating system may slow down in between. The
product was right in both cases. This PR makes each test ask the right
question. For the second, the daemon's stop record gains one field.

## Changes

- `cli/design-adapters/tests/spawn_properties.rs`: the bootstrap log test waits
  for the line that the stub child writes last, not for any content. A failed
  wait now shows what the file held.
- `daemon.js`: `server-stopped.json` gains `since_last_activity_ms`, the time
  from the last activity to the start of shutdown on the monotonic clock. The
  code that decides when the daemon stops is unchanged.
- `daemon-lifetime.test.js`: the four idle-time cases assert on that field.
  Their lower limit is still the full budget. A new test runs a daemon whose
  system clock goes at half speed.
- `PROTOCOL.md` describes the field, and says why the two time stamps can
  disagree with it.

## Why the idle-time cases failed

The daemon measures its budget on the monotonic clock and checks it again when
its timer fires, so it cannot stop early. The test subtracted two system-clock
stamps. A clock correction shortly before the failure was slowing the system
clock, so 5000 ms of real time spanned only 4992 to 4995 ms of it. A similar
correction took 8.5 ms off the system clock in about four seconds. Load alone
does not cause the failure.

## Testing

| Stress | Runs | Failed before | Failed after |
| --- | --- | --- | --- |
| Log test under load | 40,000 | 34 | 0 |
| Four idle-time cases under load, system clock 0.2% slow | 200 | 200 | 0 |
| Four idle-time cases under load, real clock | 200 | 0 | not run |

- [x] With a pause between the stub's two writes, the old log test fails and
  the new one passes.
- [x] With a daemon changed to stop 5 ms early, the fixed cases still fail.
- [x] `mise run fix`, `mise run check` and the bare `mise run` exit 0.

## Notes for Reviewers

- PP-1113 plans injected time for the same daemon suites. This PR does none of
  that work, but both change `daemon-lifetime.test.js`.
- The rest of this pull request's own diff is the work item, its review, its
  Linear sync record and the descriptions of both pull requests.

## Context

- Work item:
  `meta/work/PP-1140-two-tests-fail-now-and-then-although-the-code-they-test-is.md`
