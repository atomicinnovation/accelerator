---
type: "pr-description"
id: "414"
title: "[PP-1108] Steady the task tests on slow runners and close the two-worker trial"
date: "2026-12-31T23:32:07+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1108"
parent: "work-item:PP-1108"
relates_to: ["work-item:PP-1141", "work-item:PP-1041", "work-item:PP-1014"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/414"
pr_number: 414
tags: ["performance", "tests", "build-system", "ci"]
revision: "d0acd736efce6a39f7c07abbc465d9a3738481a0"
repository: "accelerator"
last_updated: "2027-01-01T04:12:49+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1108] Steady the task tests on slow runners and close the two-worker trial

## Summary

This pull request first ran the lane `test:unit:tasks` on two pytest-xdist workers. The readings prove no gain, so **the lane stays in one process on both systems**. What remains is useful without the second worker: a fix for a race in one test, longer limits where a test only guards against a hang, two more tests of the log reader, and the records of the trial.

**It is the lower one of a stack of two.** The records pull request on top holds these commits too. Both merge together through that one.

## Changes

- `mac_vm/test_start_hook.py`: one test could end the hook before the hook's second kill. It failed in CI under two workers, and it can fail in the serial lane too. The test now waits for the second kill and asserts the same.
- 16 test files, that one included: limits that only guard against a hang go from 5, 10, 20 or 30 s to 25, 60 or 120 s, since a busy runner can be slow to start a process. No assertion changes. The limits that check speed or behaviour stay as they are.
- `test_runner_reports.py` and two recorded logs: the CI timing tool names tests with classes and spaces in them from serial and from parallel output. Over the parallel log it names the failing test as `test_ids.py::TestGroup::test_fails[a b]`.
- `tasks/README.md`: a short section on how long a wait that guards against a hang should be.
- PP-1108, abandoned, with its research, plan and reviews, and two closed entries in the experiment ledger.

The lane's command is the one on `main`, with `-o tmp_path_retention_policy=failed` from #413.

## What the trial showed

The time of the job `Run unit tests`, in seconds:

| Runner | One worker | Two workers | Medians |
| --- | --- | --- | --- |
| Ubuntu, fast | 517, 536, 543 | 444, 528, 541 | 536 to 528 |
| Ubuntu, slow | 719, 743 | None | No comparison |
| macOS, 3 CPUs | 801, 994, 1,004, 1,013, 1,055 | 703, 905, 907 | 1,004 to 905 |

- **Ubuntu:** no gain. The lane gets shorter and `test:unit:cli` longer.
- **macOS:** not proved. The machines with two workers were also about a fifth faster in the speed probe, which alone may explain the difference.
- Two macOS jobs do not count: 461 s on a machine with 5 CPUs, and 940 s in a job that failed a test.
- No paired experiment was pushed. Real macOS jobs and another experiment held the harness back. So a small gain on macOS stays possible.

**#413 gave the gain that PP-1108 looked for.** Over three runs of `main` before and after it, the job's median fell from 1,282 s to 719 s on Ubuntu and from 1,789 s to 1,013 s on macOS.

## Testing

- [x] With the serial command pinned first, the lane's test failed. It passed once the command followed.
- [x] `mise run fix` changes nothing, and `mise run check` and the bare `mise run` exit 0 at the top of the stack.
- [ ] CI at the top of the stack.

## Notes for Reviewers

- **The branch's history was rewritten**: it now sits on the current `main`. The commits that added two workers are still there, and a later commit takes them back.
- No test is skipped, retried, renamed or removed.

## Context

- Work item: `meta/work/PP-1108-run-the-build-system-unit-tests-across-pytest-xdist-workers.md`
- Plan: `meta/plans/2026-12-29-PP-1108-run-the-build-system-unit-tests-across-pytest-xdist-workers.md`
- Ledger: `meta/measurements/PP-1014-experiment-ledger.md`
