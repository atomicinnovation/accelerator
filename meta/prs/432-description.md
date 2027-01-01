---
type: "pr-description"
id: "432"
title: "[PP-1151] Judge research pacing by sends and waits, not by arrivals"
date: "2027-01-01T20:14:45+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1151"
parent: "work-item:PP-1151"
relates_to: ["work-item:PP-1024", "work-item:PP-1120"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/432"
pr_number: 432
tags: ["research", "tests", "flakes", "ci"]
revision: "aaefa10c"
repository: "accelerator"
last_updated: "2027-01-01T20:14:45+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1151] Judge research pacing by sends and waits, not by arrivals

## Summary

Four tests of how `accelerator research fetch` spaces its requests failed 11
unit jobs between 20 December and 1 January, although the spacing was right.
They judged when a request arrived or how soon a call woke up, and a busy
machine changes both. They now judge what the client decides, so a red result
means a wrong change. The released binary does not change.

## Cause of each failure

| Test | Failed jobs | Cause | Now |
|---|---|---|---|
| `a_killed_calls_request_still_spaces_the_next` | 5 | The client spaces two **sends** by 3.1 s. The test measured two **arrivals**, and a late first one shortens that gap | Demands 3.1 s between the two stored sends |
| `public_pool_calls_start_without_needless_waits` | 1, on three tries in a row | It allowed 100 ms for handing over to the next call; a slow machine needs more | Checks that no call **asked** to wait past the moment its send was allowed |
| `polite_pool_calls_start_no_more_than_ten_a_second` | 3 | Joined lines in the request log, which PP-1120 cured | Also holds arrivals to the earliest possible |
| `each_pool_keeps_to_its_own_limits_when_both_are_busy` | 2 | The same | The same, and its polite limit can now be broken: it sent 10 calls against a limit of 10 |

## Is the product right?

- **After a call that ends normally, yes.** The next request waits 3 s from the
  moment the last response was read, so arXiv never sees less than 3 s.
- **After a killed call, not strictly.** Nobody knows when its request arrived,
  so the next waits 3.1 s from the send. If the lost request took over 100 ms
  longer to arrive than the next, arXiv sees a gap under 3 s. This is a known
  compromise and is not changed here.
- **Proposal:** count the 3 s from the moment the next call takes the lock that
  the killed call held. It costs at most 3 s more, and only after a killed call.

## Changes

- **A clock that logs each wait and then sleeps it**, behind the
  `test-loopback` feature, which no release carries.
- **The same correction for the neighbours**: the two "resumes promptly"
  tests, the throttled arXiv call, the killed waiter, and the polite pool's
  limit of three in flight, now counted at the server.
- **One test that missed its aim**:
  `a_second_process_waits_for_the_first_processs_response_to_finish` measured
  the first call's own retry. It now measures the second call.
- **One new test**: a call takes its turn at its next look once its pool is free.
- **Retries removed**: `nextest.toml` no longer retries four `fetch_doi` tests.

## Testing

- [x] With the first arrival made 300 ms late, the old killed-call test fails
  (2.80 s) and the new one passes. With every arrival 300 ms late, the old
  public-pool test fails and every new one passes.
- [x] 16 faults put into the pacing one at a time: each fails at least one test.
- [x] The crate's tests, 20 runs beside 200 busy processes, 10 minutes allowed
  for each: all pass, none retried.
- [x] `mise run fix` (no change), `mise run check` and `mise run` exit 0.

## Notes for Reviewers

- Start with `assert_no_needless_wait` in `tests/support/mod.rs` and
  `assert_sends_without_needless_waits` in `tests/fetch_doi.rs`: they hold the
  argument for why load cannot fail these tests.
- `arxiv_queue_stress.rs` still has real-time limits. It runs only by hand and
  is in no CI lane.
