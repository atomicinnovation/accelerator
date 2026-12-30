---
type: "codebase-research"
id: "2026-12-29-PP-1105-seed-the-request-limit-tests-ledger-in-one-write"
title: "How the request-limit tests seed the API-request ledger and rehearse a push"
date: "2026-12-29T17:37:03+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1105"
parent: "work-item:PP-1105"
topic: "How the request-limit tests seed the API-request ledger and rehearse a push"
tags: ["research", "codebase", "ci-experiment", "api-requests", "test-push", "pytest-fixtures"]
revision: "5fe96004150e"
repository: "accelerator"
last_updated: "2026-12-29T17:37:03+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# How the request-limit tests seed the API-request ledger and rehearse a push

**Date**: 2026-12-29T17:37:03+00:00
**Author**: Toby Clemson
**Git Commit**: 5fe96004150e (on main@origin c5a37b17)
**Branch**: opt-test-push workspace (unpushed)
**Repository**: accelerator

## Research Question

For PP-1105: how do the two request-limit tests in
`tests/unit/tasks/ci_experiment/test_push.py` seed the API-request ledger
and run their rehearsal push? What is `ApiRequestRecord`'s persisted
format and clock? Who else calls `_seed_requests`? What ledger-writing
helpers and fixture-scope conventions exist in `tests/unit/tasks`? What
are the options to seed in one write and share the rehearsal?

## Summary

- Seeding is the bulk of each test's cost. Measured locally (16-core
  Mac, three runs, warm): the two tests take 1.98 s summed (median of
  1.96, 1.98 and a cold 7.33 s). One test splits as about 0.58 s
  seeding, 0.19 s rehearsal and 0.21 s for the push under test, with
  0.05 s of `world` fixture setup.
- `_seed_requests` calls `ApiRequestRecord.reserve()` once per request.
  Each call takes a flock, reads, parses, prunes and atomically rewrites
  the whole ledger, so seeding about 1,000 requests is quadratic.
- The ledger is `{"requests": [<tz-aware isoformat>, ...]}`, compact JSON
  with no other keys. A reserved request is stamped with the record's
  injected `now`, which in `World` is `FakeTime.now` (`NOW` until a sleep
  moves it). `test_api_requests.py` already writes this format directly
  through `_record_with`.
- A test-side seeder that appends `count` copies of
  `world.time.now().isoformat()` to the existing list, in one atomic
  write, gives the ledger exactly the content `count` reservations at that
  moment would leave, apart from pruning entries already outside the hour
  (none exist in any caller). No production change is needed.
- The rehearsal count is deterministic: each `World` has its own
  `FakeTime` from `NOW` and in-memory fakes, and nothing on the push path
  is random or reads the wall clock. Sharing it through a module-scoped
  fixture is safe, but that fixture cannot use the function-scoped
  autouse `state_home_in_tmp`, so it must set its own `XDG_STATE_HOME`
  (the push lock lives there).

## Detailed Findings

### The two tests and their rehearsal

- `_requests_a_first_push_makes(tmp_path)` (`test_push.py:393-396`)
  builds `World(tmp_path / "rehearsal")`, runs
  `push_with(FIRST_PUSH, rehearsal.ports())` and returns
  `rehearsal.request_count()`.
- `test_reaching_the_request_limit_exactly_pushes_and_leaves_runs_pending`
  (`:404-416`) seeds `API_REQUEST_LIMIT - (whole_push - listing)` with
  `listing = 2`, pushes, and asserts one push, "pending", "leaves the hour
  at", and a free push lock.
- `test_one_request_past_the_limit_pushes_nothing` (`:419-428`) seeds one
  more and asserts exit 75, the limit message and no push.
- `FIRST_PUSH` (`:89-95`) is a module constant; `world` (`:99-100`) is a
  function-scoped `World(tmp_path)`.
- The rehearsal measured `whole_push = 7` locally.

### `_seed_requests` callers

| Line | Test | Seeds | When |
|---|---|---|---|
| 409 | reaching the limit exactly | `LIMIT - (W - 2)` | before the push, at `NOW` |
| 422 | one request past the limit | `LIMIT - (W - 2) + 1` | before the push, at `NOW` |
| 1455 | `test_polling_counts_every_request_until_the_hours_limit` | `LIMIT - 20` | before the push; the push then sleeps for polls, minutes not an hour |
| 1649-1650 | `_limit_reached_on_push` (used at 1657, 1673) | `LIMIT - world.request_count()` | inside a `repository.on_push` hook, on top of the push's own requests |
| 2435 | `test_a_runner_shortage_bounds_the_requests_a_push_makes` | `LIMIT - up_to_the_stop` | before the push; its own rehearsal in `_shortage_world` |
| 2960 | `test_a_step_reaching_the_limit_during_its_speed_reads_pushes_nothing` | `LIMIT - 2 - 1` | before the push, at `NOW` |

No caller advances `FakeTime` near an hour between seeding and its count
assertion, so no seeded entry leaves the window. `_limit_reached_on_push`
is the only caller that seeds onto a non-empty ledger, so additive
seeding matters there.

### `ApiRequestRecord` (`tasks/ci_experiment/api_requests.py`)

- `__init__` (`:74-85`): path, lock at `path.with_suffix(".lock")`,
  limit, injected `now` (default `utc_now`). No I/O.
- `reserve()` (`:92-102`): under `held_exclusive_flock`, reads the
  requests within the hour before `now`; refuses with
  `ApiRequestLimitReachedError` when there are already `limit` of them;
  otherwise writes `[*requests, now]`.
- `count()` (`:104-105`): unlocked read, counting entries with
  `now - moment < ROLLING_WINDOW` (strict, `:107-110`).
- `_read` / `_requests_in` (`:112-139`): missing file is `[]`; reads only
  the `requests` key; naive timestamps, non-lists and parse failures
  raise `ApiRequestRecordUnreadableError`.
- `_write` (`:122-129`): `json.dumps({"requests": [m.isoformat() ...]})`
  through `atomic_write_text` (`tasks/shared/files.py:10-17`, temp file
  then `replace`, no fsync).
- Production callers reserve one request at a time: `CountedGh.__call__`
  (`:142-151`) and `ReservedTransport.get`
  (`tasks/ci_experiment/repetition_records.py:55-64`). No production code
  reserves several at once, so a bulk `reserve` would be test-only API.

### `World` and `FakeTime` (`tests/unit/tasks/ci_experiment/push_world.py`)

- `FakeTime` (`:207-226`): `now()` returns `moment` (tz-aware UTC,
  starting at `NOW = 2026-12-20T12:00Z`, `:89`); only `sleep()` moves it.
- `World.__init__` (`:706-724`) builds the record at
  `tmp_path / "api-requests.json"` with `now=self.time.now`. Construction
  reads the harness package's sources (`experiment_base_files` →
  `running_harness`) and parses the candidate pipeline YAML, about 0.05 s.
- `World.ports()` (`:737-754`) wraps every gh port in `CountedGh`, so
  each counted call is one `reserve()`.
- `FakeRepetitionRecords` (`:620-660`) reserves
  `REQUESTS_PER_SPEED_READ = 4` in a loop on a run's first read.

### Existing ledger-writing helpers

- `test_api_requests.py:39-43` `_record_with(path, requests)` writes
  `{"requests": [isoformat...]}` with a plain `write_text`; `_recorded`
  (`:46-47`) reads the raw strings back. Both are private to that module.
- `concurrent_reservations.py` reserves from child processes for the
  flock test; unrelated to seeding.

### Fixture-scope conventions in `tests/unit`

- No unit test uses `scope="session"` or `"package"`. There are 31
  module-scoped fixtures, mostly under
  `tests/unit/tasks/shared/baseline_inventory/` (e.g.
  `test_assembly.py:98` builds inputs with
  `tmp_path_factory.mktemp("copies")`), and they mostly return frozen
  values. `test_gate.py:247` is a module-scoped fixture in
  `ci_experiment`.
- Autouse fixtures are function-scoped:
  `tests/unit/tasks/conftest.py:35-80` (cache env, `RUNNER_TEMP`,
  overlay stubs) and `tests/unit/tasks/ci_experiment/conftest.py:4-8`
  `state_home_in_tmp`, which sets `XDG_STATE_HOME` per test.
- On the push path, the only environment read is `XDG_STATE_HOME`
  (`api_requests.py:60`, used by `state_directory_of` for the push lock,
  `push_lock.py:16`). A module-scoped fixture is set up before the
  function-scoped autouse fixtures, so a module-scoped rehearsal would
  otherwise take the push lock under the developer's real
  `~/.local/state`.
- Test helpers with their own tests are an established pattern:
  `tests/unit/tasks/mise_task_graph.py` has `test_mise_task_graph.py`,
  likewise `task_source_scan.py`, `cargo_output_readers.py`,
  `workflow_model.py`, `task_call_graph.py`,
  `shared/baseline_inventory/saved_runs.py`. `push_world.py` has none.
- pytest runs with `--import-mode=importlib`; the unit lanes run
  serially (`tasks/test/unit.py:87`); pytest-xdist is installed but only
  the `tests/integration/dev` lane uses it; there is no pytest-randomly.

## Options

### Seeding in one write

1. **Test-side seeder in `push_world.py`** (for example a `World` method
   or a function beside it) that reads the ledger's raw `requests` list
   (or `[]`), appends `count` copies of `self.time.now().isoformat()`,
   and writes once with `atomic_write_text`. Keeps production unchanged;
   couples the test helper to the JSON format, as `_record_with` already
   is. The seeded ledger is read back through the real `count()` and
   `reserve()`, so a format drift fails loudly
   (`ApiRequestRecordUnreadableError` or a wrong count).
2. **Domain bulk operation** `ApiRequestRecord.reserve(count)` or
   `reserve_many(n)`: one flock, one read, one write; refuses when
   `len + n > limit`. Honest by construction, but no production caller
   needs it (production reserves one per request).
3. **Pre-built ledger file** written by a fixture: same coupling as 1 but
   loses additive seeding for `_limit_reached_on_push`.

Option 1 matches PP-1105's default and its "additive" requirement.

### Sharing the rehearsal

1. **Module-scoped fixture** in `test_push.py` returning only the int,
   built from `tmp_path_factory` and running inside
   `pytest.MonkeyPatch.context()` with `XDG_STATE_HOME` set to its own
   temp directory. Shows once under `--setup-show`; returns an immutable
   value, so it cannot couple tests.
2. **`functools.cache`d helper** called from each test: runs inside the
   first test's function fixtures, so no environment duplication, but the
   rehearsal lands in whichever test runs first and is invisible to
   `--setup-show`.
3. **A constant** (`whole_push = 7`): fastest but brittle and would hide a
   change in how many requests a push makes; rejected.

## Code References

- `tests/unit/tasks/ci_experiment/test_push.py:89-100` - `FIRST_PUSH`, `world` fixture
- `tests/unit/tasks/ci_experiment/test_push.py:393-428` - rehearsal, `_seed_requests`, the two tests
- `tests/unit/tasks/ci_experiment/test_push.py:1450-1464,1647-1680,2422-2442,2954-2966` - other seeding callers
- `tests/unit/tasks/ci_experiment/push_world.py:207-226,620-660,706-787` - `FakeTime`, `FakeRepetitionRecords`, `World`
- `tasks/ci_experiment/api_requests.py:16-17,59-151` - limit, window, state directory, `ApiRequestRecord`, `CountedGh`
- `tasks/shared/files.py:10-17` - `atomic_write_text`
- `tests/unit/tasks/ci_experiment/test_api_requests.py:27-47` - `NOW`, `FixedClock`, `_record_with`, `_recorded`
- `tests/unit/tasks/ci_experiment/conftest.py:4-8` - `state_home_in_tmp`
- `tasks/ci_experiment/push_lock.py:13-16` - push lock in the state directory

## Architecture Insights

- The ledger is a small value store with all behaviour in
  `ApiRequestRecord`; a seeded ledger proves the push's behaviour only if
  it is indistinguishable from a reserved one, which the JSON contents
  are, so the honesty of a test-side seeder can be checked by comparing it
  with real reservations.
- The tests' boundary arithmetic depends on the rehearsal mirroring the
  push under test exactly (same request, same fresh `World`), so the
  shared value must still come from a real push, not a constant.

## Historical Context

- `meta/plans/2026-12-20-PP-1015-ci-experiment-harness-and-ledger.md` -
  introduced the ledger and counted `gh` calls.
- `meta/plans/2026-11-18-PP-957-build-the-vcs-test-fixtures-once-per-test-run.md` -
  precedent for building shared test fixtures once.
- `meta/plans/2026-11-15-PP-956-parallelise-the-serial-test-suites.md` -
  xdist work; a module-scoped fixture would run once per worker under it.

## Related Research

- `meta/research/codebase/2026-12-20-PP-1015-ci-experiment-harness-and-ledger.md`
- `meta/research/codebase/2026-12-28-draft-scdk7m-re-run-a-repetition-that-failed-outside-the-measured-lane.md`

## Open Questions

- Whether the seeder belongs on `World` (it owns the record and clock) or
  as a free function taking an `ApiRequestRecord` path and moment; the
  plan decides.
