---
type: "plan-validation"
id: "2026-12-20-PP-1020-build-the-ci-timing-tool-validation"
title: "Validation Report: Build the CI Timing Tool Implementation Plan"
date: "2026-12-21T00:19:26+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2026-12-20-PP-1020-build-the-ci-timing-tool"
tags: ["build-system", "ci", "performance", "measurement", "github-api"]
last_updated: "2026-12-21T00:19:26+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Build the CI Timing Tool Implementation Plan

All eight phases are implemented and committed on top of `main@origin`
(which contains PP-1045). The two implementation-time decisions, D81
(read a run waiting only on an environment approval, provisionally) and
D82 (the exact request bound for such runs), are implemented and pinned.
Validation strengthened two tests that could not fail for the behaviour
they claim; no production code changed.

### Implementation Status

✓ Phase 1: Transport, saved copies and the fences - Fully implemented
✓ Phase 2: The record, per job and per task - Fully implemented
✓ Phase 3: Lanes and test identities - Fully implemented
✓ Phase 4: The job graph, critical paths and concurrency wait - Fully implemented
✓ Phase 5: Rust cache and qualification - Fully implemented
✓ Phase 6: Comparison and the decision rule - Fully implemented
✓ Phase 7: Failure attribution and signatures - Fully implemented
✓ Phase 8: The accuracy check - Fully implemented (D81, D82 included)

### Automated Verification Results

✓ Bare `mise run` exits 0 before validation's changes (7595 tasks tests
  passed) and again after them
✓ `mise run measure:check-ci-accuracy -- --offline` (with `GH_TOKEN=bogus`):
  140 figures, 140 `ok`, `API requests: 0`, exit 0
✓ The live accuracy check was not re-run cold (it would exceed the
  1,000-requests-an-hour budget); Phase 8 records the cold check (599
  requests, within D82's bound of 774) and the 140/140 follow-up

### Mutation Checks

The only test the plan flags as never seen red is Phase 4's pair
(`TARGET_DID_NOT_RUN`, `NO_JOB_RAN`), already mutation-checked in Phase 5.
Validation added these:

- **Too few runs.** `test_an_arm_of_4_counted_runs_judges_nothing` used a
  candidate arm of [100, 100, 100, 500], whose median (100) equals the
  baseline's maximum, so the arm showed no regression and the work item's
  "an arm of 4 runs that also shows a regression" was not exercised. It is
  now `..._not_even_a_regression` with [100, 100, 110, 110] (median 110).
  Disabling both too-few-runs guards in `comparison.py` turns it red.
- **Range at both ends.** `test_a_range_fails_when_either_end_does` made
  only the maximum miss, so a check comparing only the maximum would pass.
  It is now parametrised over a missing minimum and a missing maximum;
  ignoring either end in `accuracy.py` turns the matching case red.
- **D81.** Counting a job awaiting approval as unfinished fails 8 of the
  `TestAwaitingApproval` tests; never keeping a still-awaiting copy fails
  `test_a_marked_copy_still_awaiting_approval_is_kept`; never refetching a
  saved copy fails the refetch, keep and refuse-and-keep tests. No change
  was needed.

Every mutation was restored, and the suites were green on restore.

### Code Review Findings

#### Matches Plan:

- `tasks/shared/ci_timing/` is pure but for `gh_api.py`, behind
  `test_imports.py`; refusals share `CiTimingRefusedError`.
- One read path: a live read fills the copy, then the record is built from
  it, as offline; `copy.json` is written last.
- Every work-item acceptance criterion maps to a test that compares exact
  values, or to a live check recorded in the phase notes. These include all
  six runner fixtures with a skipped test, each comparison case (the 5%
  boundary exactly, the rise from zero, the absent lane, the other task
  rejecting a task under test), each qualification reason alone and all at
  once, and the fences from `check`, `default` (`test_mise.py`) and every
  workflow (`test_workflows.py`).
- D81's provisional read refuses any other unfinished run, marks the copy,
  and refetches it online until the run completes.

#### Deviations from Plan:

- All recorded in the Decision Log (D1 to D82). The material ones are the
  re-run shape (D10, D11), gh 2.89.0 lacking `--allow-escape-sequences`
  (D2), and D81/D82 by the user's and coordinator's decisions.

#### Potential Issues:

- Fixed after validation (D83): a required job absent from the run
  entirely gave no "did not complete" reason, so such a run could qualify.
  Required jobs now come from the gate's `needs` whether listed or not, and
  a missing one is named as not completing. The single-reason tests now
  list every required job. Re-reading every saved copy gave the same
  qualification as before; the offline accuracy check stayed 140/140 with
  0 requests.
- Fixed after validation: `TestCiRunTask`'s request-count tests now also
  assert the count the recorded transport received, not only the printed
  number.
- The six provisional prereleases complete between 4 and 15 January 2027;
  after that a cold check should cost about 468 requests (Phase 8 notes).

### Manual Testing Required:

1. Live checks: all ticked in the phase notes (runs 49881498629,
   48501144593, 49686152022, 49722960117, the seven November prereleases,
   PP-1045's pull-request run 50676436259, and the live accuracy check).
2. Optional: after 15 January 2027, re-run a cold
   `mise run measure:check-ci-accuracy` to confirm the provisional copies
   are replaced and the cost falls under 500 requests.

### Recommendations:

- Done (D83): tests pin that a required job missing from the run does not
  qualify and is named.
