---
type: "pr-description"
id: "373"
title: "[PP-1105] Seed the request-limit tests' API-request record in one write and rehearse once"
date: "2026-12-29T21:17:33+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1105"
parent: "work-item:PP-1105"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/373"
pr_number: 373
tags: ["build-system", "tests", "performance", "ci-experiment"]
revision: "148a70a0ac4e6ee04fff7dcd369aaf3890196386"
repository: "accelerator"
last_updated: "2026-12-29T21:17:33+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1105] Seed the request-limit tests' API-request record in one write and rehearse once

## Summary

The two request-limit tests in `tests/unit/tasks/ci_experiment/test_push.py` filled the API-request record with about 1,000 `reserve()` calls, each of which locks, reads, parses and rewrites the whole record, and each test rehearsed a full first push of its own. This PR seeds the record in one write through a tested test-side helper and rehearses the first push once per module. The two tests' median summed time falls from 1.82 s to 0.55 s, with the boundary they guard still pinned. No production code changes.

## Changes

- **`requests_made.record_requests_made(record_path, moment, count)`** (new, `tests/unit/tasks/ci_experiment/requests_made.py`): appends `count` requests made at `moment` to the record in one atomic write. `test_requests_made.py` shows the record then counts, expires and admits or refuses reservations exactly as `count` real reservations at that moment would.
- **`World.record_requests_made(count)`** (`push_world.py`): records requests at the World's own clock and refuses a count that would take the hour past `API_REQUEST_LIMIT`, as the old reservation loop did.
- **`_seed_requests` is gone**: its six call sites in `test_push.py` call `world.record_requests_made(...)` with the same arguments, so the other callers lose their quadratic seeding too.
- **`state_home.isolated_state_home(environment, directory)`** (new, tested by `test_state_home.py`): the one definition of the `XDG_STATE_HOME` isolation. It takes the caller's `MonkeyPatch`, so the isolation is undone in order with any other change a test makes. The autouse `state_home_in_tmp` in `conftest.py` now calls it.
- **`requests_a_first_push_makes`** (module-scoped fixture, `test_push.py`): runs the rehearsal once in its own isolated state home and gives both request-limit tests only an `int`, so they share no `World` or record. It has to isolate its own state home because it is set up before the function-scoped autouse fixture, and without that it would take the push lock under the real `~/.local/state`.
- **Plan, validation and work item**: the plan records Phases 1 and 2 and Decision Log entries D1 to D4, and is marked done. The validation report records the measurement. The work item's ten acceptance criteria are ticked and its status is done.

## Context

- Work item: `meta/work/PP-1105-seed-the-request-limit-tests-api-request-ledger-in-one-write.md`
- Plan: `meta/plans/2026-12-29-PP-1105-seed-the-request-limit-tests-ledger-in-one-write.md`
- Research: `meta/research/codebase/2026-12-29-PP-1105-seed-the-request-limit-tests-ledger-in-one-write.md`
- Validation: `meta/validations/2026-12-29-PP-1105-seed-the-request-limit-tests-ledger-in-one-write-validation.md`

## Testing

- [x] `mise run` exits 0 after the rebase onto `main`, with 13,093 `test:unit:tasks` tests passed (1 skipped). `mise run fix && mise run check` exit 0.
- [x] All 1,687 `ci_experiment` tests pass (1 skipped). Each request-limit test passes alone by node ID, and both pass with their node IDs given in reverse order.
- [x] Boundary mutations still bite. With `reserve()` admitting the 1001st request, only `test_one_request_past_the_limit_pushes_nothing` fails. With it refusing the 1000th, only `test_reaching_the_request_limit_exactly_pushes_and_leaves_runs_pending` fails.
- [x] A one-off spy on `World.record_requests_made` for 1 and 1,000 requests counted 0 reservations and 1 write each time.
- [x] `--setup-show` shows `SETUP    M requests_a_first_push_makes` once.
- [x] Timing used three runs a side, interleaved, after one warm-up each, with each run started only when the one-minute load average was below 16. The before side is revision 5fe96004. The figure is setup plus call, summed over both tests:

| Run | Before s | Load | After s | Load |
|---|---|---|---|---|
| 1 | 1.82 | 4.97 | 0.55 | 4.97 |
| 2 | 1.80 | 4.97 | 0.53 | 4.89 |
| 3 | 1.87 | 4.89 | 0.55 | 4.82 |
| **Median** | **1.82** | | **0.55** | |

The after median is 30% of the before median, inside the criterion's limit of half.

## Notes for Reviewers

- `record_requests_made` is coupled to the record's file format on purpose. `test_requests_made.py` checks it against real `reserve()` calls, so a format change in `api_requests.py` fails there first. Unlike `reserve()`, it does not prune requests older than the hour. `count()` ignores them either way.
- The module fixture's setup time is reported against whichever request-limit test runs first (D4).
- Most of what remains is the push under test: each of its reservations locks and parses a record of about 1,000 timestamps. The plan names measuring that as the next follow-up.
