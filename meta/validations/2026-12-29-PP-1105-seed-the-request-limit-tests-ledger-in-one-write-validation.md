---
type: "plan-validation"
id: "2026-12-29-PP-1105-seed-the-request-limit-tests-ledger-in-one-write-validation"
title: "Validation Report: Seed the Request-Limit Tests' Ledger in One Write Implementation Plan"
date: "2026-12-29T20:56:55+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
parent: "plan:2026-12-29-PP-1105-seed-the-request-limit-tests-ledger-in-one-write"
target: "plan:2026-12-29-PP-1105-seed-the-request-limit-tests-ledger-in-one-write"
tags: ["build-system", "tests", "performance", "ci-experiment"]
last_updated: "2026-12-29T20:56:55+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Seed the Request-Limit Tests' Ledger in One Write Implementation Plan

### Implementation Status

✓ Phase 1: Record requests made in one write - Fully implemented
✓ Phase 2: Rehearse the first push once - Fully implemented

### Automated Verification Results

✓ Helper tests pass: `mise run test:unit:tasks --filter "test_requests_made"`
✓ State-home tests pass: `mise run test:unit:tasks --filter "test_state_home"`
✓ Every `ci_experiment` test passes (1,687 passed, 1 skipped)
✓ Each request-limit test passes alone, and both pass in reverse order
✓ Build-system checks pass: `mise run build-system:check`
✓ `mise run fix && mise run check` exit 0 after the rebase onto `main@origin`
✓ The full local CI mirror passes: `mise run`, which runs the whole
  `test:unit:tasks` lane

### Code Review Findings

#### Matches Plan:

- `requests_made.record_requests_made` appends `count` requests at
  `moment` in one atomic write; `_seed_requests` is gone and its call
  sites call `World.record_requests_made`, which refuses a count past
  `API_REQUEST_LIMIT`.
- `state_home.isolated_state_home(environment, directory)` is the one
  definition of the isolation; the autouse `state_home_in_tmp` and the
  module-scoped `requests_a_first_push_makes` both call it.
- `requests_a_first_push_makes` isolates its own state home inside a
  `pytest.MonkeyPatch.context()` and returns only an `int`; the two
  tests' assertions, `listing = 2` and seeded counts are unchanged.
- Every active Decision Log anchor (D1-D4) appears on exactly one line
  of its file.

#### Deviations from Plan:

- The Desired End State names `isolated_state_home(directory)`; the
  code takes the caller's `MonkeyPatch` too, as Phase 2's own code and
  D3 specify.

#### Potential Issues:

- None found. The module fixture's setup time is reported against
  whichever request-limit test runs first, as D4 records.

### Manual Testing Required:

1. Phase 1 (done 2026-12-29):
  - [x] The one-off spy reported 0 reservations and 1 write for 1 and
        1,000 requests.
2. Phase 2 (done 2026-12-29):
  - [x] `--setup-show` shows `SETUP    M requests_a_first_push_makes`
        once.
  - [x] Each boundary mutation of `reserve()` fails only its own test;
        `tasks/` restored unchanged.
  - [x] Before/after measurement, three runs a side after one warm-up
        each, interleaved, each started with the one-minute load average
        below 16. Before is revision 5fe96004; after is the finished
        change. Setup and call summed over both node IDs:

| Run | Before s | Load | After s | Load |
|---|---|---|---|---|
| warm-up | 1.85 | 4.88 | 0.52 | 4.97 |
| 1 | 1.82 | 4.97 | 0.55 | 4.97 |
| 2 | 1.80 | 4.97 | 0.53 | 4.89 |
| 3 | 1.87 | 4.89 | 0.55 | 4.82 |
| **Median** | **1.82** | | **0.55** | |

The after median is 30% of the before median, under the 50% target.

### Recommendations:

- Follow up on the remaining cost named in the plan: each reservation
  of the push under test parses a record of about 1,000 timestamps.
