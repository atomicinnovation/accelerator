---
type: "pr-description"
id: "414"
title: "[PP-1108] Run the unit tests of the tasks on two workers"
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
revision: "d01f269699284e872d1f8afe10a3fac2fcd85aa2"
repository: "accelerator"
last_updated: "2027-01-01T01:17:14+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1108] Run the unit tests of the tasks on two workers

## Summary

The lane `test:unit:tasks` runs its 15,500 tests across two pytest-xdist
workers instead of one after the other. It is the longest part of the job
`Run unit tests`. The readings do not prove that the job gets
faster. **Do not merge until the maintainer has decided what to keep.**

## Changes

- `tasks/test/unit.py`: the lane's command gains `-n 2`.
  `test_pytest_lanes.py` pins it.
- 16 test files: limits that only guard against a hang go from 5, 10, 20 or
  30 s to 25, 60 or 120 s, since a busy runner can be slow to start a
  process. No assertion changes. The limits that check speed or behaviour
  stay as they are.
- `test_start_hook.py`: one test could end the hook before the hook's second
  kill. Two workers made that happen in CI, but it can happen in the serial
  lane too. The test now waits for the second kill and asserts the same.
- `tasks/README.md`: a section says that the lane runs in parallel and what
  that asks of a new test.
- `test_runner_reports.py` and two recorded logs: the CI timing tool reads
  test names with classes and spaces in them from parallel output too. Over the
  parallel log it names the failing test as
  `test_ids.py::TestGroup::test_fails[a b]`.
- PP-1108 with its research, plan and plan review, and the two entries in the
  experiment ledger.

## What is measured

#413 made the lane much shorter, so two workers can save less than first
planned. On Ubuntu the job cannot end before `test:unit:cli` and then
`test:unit:frontend` have run. The predictions were committed before the
first reading:

| Runner | Job with #413 alone | Predicted saving |
| --- | --- | --- |
| Ubuntu, fast | 543 s, 517 s | 40 to 95 s |
| Ubuntu, slow | 719 s | 45 to 120 s |
| macOS | 801 s, 994 s, 1,004 s | 65 s lost to 70 s saved |

The plan asked for two paired experiments. Real macOS runs held their queue all
evening, so none was pushed. The change is judged from this pull request's own
runs instead, which is weaker evidence:

- **macOS:** three readings, none with a failed unit test, each below 801 s.
- **Ubuntu:** no reading shows a loss beyond noise. This rule was set after the
  first reading. It is not a proof of a gain.

### Result

| Runner | One worker | Two workers | Medians |
| --- | --- | --- | --- |
| macOS, 3 CPUs | 801, 994, 1,004 s | 703, 905, 907 s | 994 s to 905 s |
| Ubuntu, fast | 517, 543 s | 444, 528, 541 s | 530 s to 528 s |

- **macOS: the rule is not met.** Two of the three readings are above 801 s.
  The median is 89 s lower, but the machines with two workers were also about a
  fifth faster in the all-core speed probe. That alone may explain it.
- **Ubuntu: no gain.** The lane gets shorter and `test:unit:cli` longer, so the
  job ends at about the same time.
- Two macOS jobs do not count: 461 s on a machine with 5 CPUs, and one that
  failed the test named under Changes.

The ledger holds all figures. If two workers are merged, 8 runs of `main` per
system are compared with those before it, and a regression is reverted.

## Testing

- [x] The lane passes locally with two workers: 15,533 passed, 1 skipped.
- [x] `mise run fix` changes nothing, and `mise run fix`, `mise run check`
  and the bare `mise run` exit 0.
- [x] A filter picks the same 2,515 tests as serial pytest, and a filter that
  picks none fails the lane with its usual message.
- [x] The readings above are complete.
- [x] Ten runs of the lane in a row pass locally, in 177 to 209 s each. A serial
  run took 327 s and gave the same tests the same outcomes.
- [x] `measure:check-coverage` finds no fallen lane count. The 11 tests per
  system that it lists for this lane are missing from `main`'s own runs too.

## Notes for Reviewers

- Two workers slow the lanes beside them. The ledger says when that still
  counts as a gain.
- `--dist load` gives the tests no fixed order. No test is skipped, retried,
  renamed or tied to a worker.

## Context

- Work item:
  `meta/work/PP-1108-run-the-build-system-unit-tests-across-pytest-xdist-workers.md`
- Plan:
  `meta/plans/2026-12-29-PP-1108-run-the-build-system-unit-tests-across-pytest-xdist-workers.md`
- Ledger: `meta/measurements/PP-1014-experiment-ledger.md`
