---
type: "work-item"
id: "PP-1105"
external_id: "PP-1105"
aliases: ["draft-szdea7"]
title: "Seed the request-limit tests' API-request ledger in one write"
date: "2026-12-29T17:28:25+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "ready"
kind: "task"
priority: "medium"
relates_to: ["work-item:PP-1022", "work-item:PP-1083", "work-item:PP-1015"]
tags: ["build-system", "tests", "performance"]
last_updated: "2026-12-29T17:42:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1105: Seed the request-limit tests' API-request ledger in one write

**Kind**: Task
**Status**: Ready
**Priority**: Medium
**Author**: Toby Clemson

## Summary

The two request-limit tests in
`tests/unit/tasks/ci_experiment/test_push.py` are the two slowest tests in
`test:unit:tasks` on Ubuntu runners of the fast speed class (21.3 s and
11.7 s, about 33 s together) and take about 11.6 s together on macOS.
Almost all of that time is arrangement, not the behaviour under test: the
tests fill the API-request ledger one reservation at a time, and each runs
its own rehearsal push. Seed the ledger in one write and share the
rehearsal, so the tests keep proving the request limits at a fraction of
the cost. The seeding change applies to every caller of the shared
`_seed_requests` helper; only the shared rehearsal is limited to the two
request-limit tests.

## Context

PP-1022's post-merge regression analysis found that the
`test:unit:tasks` lane grew by about 94 s on fast-class Ubuntu runners and
228 s on macOS. `test_push.py` contributed +37.8 s on fast Ubuntu and
+34.4 s on macOS, and the two tests below lead the slowest-test table:

- `test_reaching_the_request_limit_exactly_pushes_and_leaves_runs_pending`
- `test_one_request_past_the_limit_pushes_nothing`

The harness makes at most `API_REQUEST_LIMIT` (1000) GitHub API requests in
a rolling hour, counted in a ledger (`ApiRequestRecord`, from PP-1015).
`reserve()` refuses a request when the ledger already holds the limit
within the hour, and otherwise records one more. A refusal is transient,
so the push command exits 75.

Each test learns how many requests a first push makes (W) by running a
rehearsal push in a second `World` (`_requests_a_first_push_makes`). It
then seeds the ledger so that the push under test reaches the limit
exactly (1000 - (W - 2) requests) or goes one past it (one more). The
test's `listing = 2` is the number of run-listing requests the push skips
once it reaches the limit, so the push under test is expected to make
W - 2 requests and leave its runs pending.

`_seed_requests` seeds by calling `world.record.reserve()` once per
request. Each `reserve()` takes an exclusive flock on the ledger, then
reads, parses and atomically rewrites the whole ledger, so seeding is
quadratic in the limit. Locally (16-core Mac) one test splits as about
0.58 s seeding, 0.19 s rehearsal and 0.21 s for the push under test.

`_seed_requests` has three more callers in the same file
(`test_polling_counts_every_request_until_the_hours_limit`,
`test_a_runner_shortage_bounds_the_requests_a_push_makes`, which runs its
own rehearsal in a differently arranged `World`, and
`test_a_step_reaching_the_limit_during_its_speed_reads_pushes_nothing`).
`_limit_reached_on_push` also seeds through it from inside a push hook, on
top of requests the push has already reserved.

The analysis expects a saving of about 30 s on fast-class Ubuntu and about
10 s on macOS for this lane.

## Requirements

- Rewrite `_seed_requests` itself so it fills the ledger in one write
  rather than one `reserve()` per request. Every caller, including
  `_limit_reached_on_push`, keeps its meaning.
- Seed in the test code by default: `_seed_requests` in `test_push.py`
  writes the ledger itself. `test_api_requests.py`'s `_record_with` is left
  as it is. The production `ApiRequestRecord` stays unchanged unless
  planning finds a seeded request that `count()` or `reserve()` would treat
  differently from a reserved one (see Open Questions).
- Seeding must add to requests already in the ledger, never replace them.
- Seeded requests must count exactly as reserved ones do: they are stamped
  at the World's clock, are read back by `ApiRequestRecord.count()` and by
  the push's own reservations, and leave the rolling hour when reserved
  requests made at the same moment would.
- Run the rehearsal push once for the two request-limit tests rather than
  once per test, in a fixture that gives each test the request count only,
  never a shared `World` or ledger.
- The two tests must still prove the limit at its exact boundary: a push
  that reaches the limit exactly goes ahead and leaves runs pending, and a
  push one request past it pushes nothing and exits 75.

## Acceptance Criteria

- [ ] Given a ledger already holding M requests within the hour, when N
      requests are seeded, then `ApiRequestRecord.count()` returns M + N.
- [ ] Given N requests seeded at the World's clock, then each seeded
      request carries exactly the timestamp a `reserve()` at that clock
      records; and compared with N requests reserved at the same moment in
      another ledger, both ledgers agree at that moment, one tick before
      the hour has passed, and exactly at the hour.
- [ ] Given `API_REQUEST_LIMIT` requests seeded, when `reserve()` is called,
      then it refuses; given `API_REQUEST_LIMIT - 1` seeded, it admits one
      more.
- [ ] Given the change, when `_seed_requests` seeds any number of
      requests, then it makes no `reserve()` call and writes the ledger
      once. This counts seeding writes only, not reservations made by the
      push under test or the rehearsal.
- [ ] Given both request-limit tests run in one session, when run with
      `--setup-show`, then the rehearsal fixture is set up once.
- [ ] Given `uv run pytest tests/unit/tasks/ci_experiment/test_push.py -k
      "request_limit or past_the_limit" --durations=0 -vv` is run three times
      before and three times after on the same machine, when the medians
      are compared, then the summed setup and call time of the two tests,
      shared fixtures included, falls by at least half.
- [ ] Given `reserve()` is altered to admit the 1001st request in the hour,
      then `test_one_request_past_the_limit_pushes_nothing` fails; and
      given it is altered to refuse the 1000th, then
      `test_reaching_the_request_limit_exactly_pushes_and_leaves_runs_pending`
      fails.
- [ ] Given each request-limit test is run alone by its node ID, and both
      are run with their node IDs given in reverse order, then each
      passes.
- [ ] Given the other `_seed_requests` callers and `_limit_reached_on_push`,
      when the whole of `test_push.py` runs, then every test passes.
- [ ] `mise run` exits 0.

The seeding criteria (additive count, timestamps, `reserve()` after
seeding) are committed as tests of the helper. The single-write and
set-up-once criteria are checked once during the work, by a spy on ledger
writes and by `--setup-show`.

## Open Questions

- Should seeding go through a domain-level bulk operation on
  `ApiRequestRecord` instead of a test helper? The default is a test
  helper. A bulk operation would add production API that only tests use;
  if planning chooses it, the item grows to include that API and its own
  tests.

## Dependencies

- Blocked by: none
- Blocks: none
- The seeding helper depends on `ApiRequestRecord`'s persisted JSON
  format; a change to that format must update it.
- The before timings are taken on the unchanged code before any edit.
- Out of scope: the analysis's wider option of building one `World`
  template per session for the `test_push.py` and `test_commands.py`
  cases. If that becomes a work item, it should build on this item's
  seeding helper and rehearsal fixture.

## Assumptions

- The saving is measured locally with `--durations`; no CI experiment run
  is made to confirm the Ubuntu and macOS figures.

## Technical Notes

- `tests/unit/tasks/ci_experiment/test_api_requests.py` already has a
  `_record_with` helper that writes the ledger's JSON directly. A helper
  shared by `test_api_requests.py` and `test_push.py` would make both
  depend on the ledger's JSON format; record that if it is chosen.
- `World` builds its `ApiRequestRecord` at `tmp_path/"api-requests.json"`
  with `now=self.time.now`.
- A module-scoped fixture built from `tmp_path_factory` is one way to run
  the rehearsal once.

## Drafting Notes

- Scoped to the two tests the analysis names. Rewriting `_seed_requests`
  speeds up its other callers too; the runner-shortage test's own
  rehearsal is left as it is.
- Kind is task: the push command's behaviour does not change.
- The boundary criterion is phrased as mutations of `reserve()` so it
  checks that the tests still prove the limit rather than only that they
  pass.

## References

- Source: `/Users/tobyclemson/.local/share/accelerator/coordinator/skill-design/pp1022-regression-analysis.md`,
  section 1 ("ubuntu `test:unit:tasks`"), "Justification and
  proportionality"
- Related: PP-1022 (its post-merge analysis found the regression),
  PP-1083 (added most of the slower `test_push.py` cases), PP-1015
  (introduced the experiment harness and its API-request ledger)
