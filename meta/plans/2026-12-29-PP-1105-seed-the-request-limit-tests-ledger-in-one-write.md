---
type: "plan"
id: "2026-12-29-PP-1105-seed-the-request-limit-tests-ledger-in-one-write"
title: "Seed the Request-Limit Tests' Ledger in One Write Implementation Plan"
date: "2026-12-29T17:39:48+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "done"
work_item_id: "work-item:PP-1105"
parent: "work-item:PP-1105"
derived_from: ["codebase-research:2026-12-29-PP-1105-seed-the-request-limit-tests-ledger-in-one-write"]
tags: ["build-system", "tests", "performance", "ci-experiment"]
revision: "fc31f8c8"
repository: "accelerator"
last_updated: "2026-12-29T18:10:18+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Seed the Request-Limit Tests' Ledger in One Write Implementation Plan

## Overview

Make the two request-limit tests in
`tests/unit/tasks/ci_experiment/test_push.py` cheap without weakening
them. Seeding the API-request ledger becomes one write of requests made
at the World's clock, through a tested test-side helper, instead of about
1,000 `reserve()` calls. The rehearsal push that tells both tests how many
requests a first push makes runs once per module instead of once per
test.

## Current State Analysis

- `_seed_requests(world, count)` (`test_push.py:399-401`) calls
  `world.record.reserve()` `count` times. Each `reserve()`
  (`tasks/ci_experiment/api_requests.py:92-102`) takes a flock, reads,
  parses, prunes and rewrites the whole ledger, so seeding is quadratic.
- `_requests_a_first_push_makes(tmp_path)` (`test_push.py:393-396`)
  runs a full push in a fresh `World` for each of the two tests.
- `_seed_requests` has four more call sites (`:1455`, `:1649-1650`
  inside `_limit_reached_on_push`, `:2435`, `:2960`). Only
  `_limit_reached_on_push` seeds onto a ledger that already holds
  requests.
- The ledger format is `{"requests": [<tz-aware isoformat>, ...]}`
  (`api_requests.py:122-139`). `World` builds its record at
  `tmp_path / "api-requests.json"` with `now=self.time.now`
  (`push_world.py:714-716`).
- The only environment the push path reads is `XDG_STATE_HOME`
  (`api_requests.py:60`; the push lock lives there, `push_lock.py:16`),
  set per test by the function-scoped autouse
  `state_home_in_tmp` (`ci_experiment/conftest.py:4-8`).

### Before measurement (taken on the unchanged code, revision 5fe96004)

`uv run pytest tests/unit/tasks/ci_experiment/test_push.py -k
"request_limit or past_the_limit" --durations=0 -vv`, three runs on a
16-core Mac, setup and call summed over both tests:

| Run | Summed s |
|---|---|
| 1 (cold) | 7.33 |
| 2 | 1.98 |
| 3 | 1.96 |
| **Median** | **1.98** |

The target is a median of at most 0.99 s. One test splits as about
0.58 s seeding, 0.19 s rehearsal, 0.21 s push and 0.05 s `world` setup.

Boundary mutations on the unchanged code: making `reserve()` admit the
1001st request fails `test_one_request_past_the_limit_pushes_nothing`;
making it refuse the 1000th fails
`test_reaching_the_request_limit_exactly_pushes_and_leaves_runs_pending`.

## Desired End State

- `tests/unit/tasks/ci_experiment/requests_made.py` holds
  `record_requests_made(record_path, moment, count)`, which appends
  `count` requests made at `moment` to the record file in one write.
  `test_requests_made.py` proves the record then counts, expires and
  admits or refuses reservations as `count` reservations at that moment
  would.
- `World.record_requests_made(count)` records requests made at the
  World's clock and refuses a count that would take the hour past
  `API_REQUEST_LIMIT`, as the old reservation loop did.
- `_seed_requests` is gone; its six call sites call
  `world.record_requests_made(...)` with unchanged arguments.
- `state_home.py` holds `isolated_state_home(directory)`, used by both
  the autouse `state_home_in_tmp` and the new module-scoped fixture
  `requests_a_first_push_makes`, which runs the rehearsal once and gives
  the two request-limit tests an `int`.
- The median summed time of the two tests is at most half the before
  median, both boundary mutations still fail their tests, and `mise run`
  exits 0.

### Key Discoveries

- Production code always reserves one request at a time
  (`CountedGh.__call__`, `api_requests.py:142-151`;
  `ReservedTransport.get`, `repetition_records.py:55-64`), so a bulk
  `reserve` on `ApiRequestRecord` would be test-only API. The seeder stays
  in test code.
- The production vocabulary is "API-request record" (`ApiRequestRecord`,
  `RECORD_NAME`, `World.record`); "ledger" already names the experiment
  ledger elsewhere in `tests/unit/tasks`. New test code uses "record".
- `test_api_requests.py:39-43` already writes the record format directly
  (`_record_with`), so a test helper coupled to the format has precedent.
  It is left as it is.
- Test helpers with their own tests are an established pattern
  (`tests/unit/tasks/mise_task_graph.py` with `test_mise_task_graph.py`,
  `task_source_scan.py`, `workflow_model.py`).
- Module-scoped fixtures are used elsewhere (`test_gate.py:247`,
  `shared/baseline_inventory/test_assembly.py:98`) and return immutable
  values. `pytest.MonkeyPatch.context()` has precedent in
  `tests/integration/hooks/conftest.py:13`.
- A module-scoped fixture is set up before function-scoped autouse
  fixtures, so the rehearsal needs its own state home, or it would take
  the push lock under the real `~/.local/state`.
- The rehearsal count is deterministic: fresh `FakeTime` from `NOW`,
  in-memory fakes, no randomness or wall clock on the push path.
- `reserve()` prunes requests older than the hour when it writes;
  `record_requests_made` keeps them. `count()` ignores them either way,
  and the helper takes no lock: it is only used in single-threaded test
  arrangement.

## What We're NOT Doing

- No change to `ApiRequestRecord` or any production code.
- No change to `test_api_requests.py` or its `_record_with`. Making it
  reuse `requests_made.py`, so one test-side writer owns the format,
  is a possible follow-up.
- No change to the runner-shortage test's own rehearsal
  (`_shortage_world`, `test_push.py:2422-2442`).
- No session-wide `World` template for `test_push.py` /
  `test_commands.py`, and no xdist for the lane.
- No committed guard on the number of record writes; the one-write
  property is checked once, since asserting call counts would tie tests
  to implementation.
- No automated check that the module fixture keeps its
  `isolated_state_home` call; the helper itself is tested, and dropping
  the call would be visible in review next to the fixture's only other
  two lines.
- No CI experiment run to confirm the Ubuntu and macOS savings.

## Implementation Approach

Two phases, each independently mergeable. Phase 1 carries most of the
saving and is driven test-first through the new helper's own tests.
Phase 2 is driven test-first through the state-home helper, then shares
the rehearsal as a refactor guarded by the request-limit tests, the
boundary mutations and `--setup-show`.

## Phase 1: Record requests made in one write

### Overview

Add a tested helper that records requests already made, give `World` a
seam that uses it at its own clock, and call that seam where
`_seed_requests` was called.

### Changes Required

#### 1. Red: tests for the helper

**File**: `tests/unit/tasks/ci_experiment/test_requests_made.py`
(new)

Write these first; they fail on import because `requests_made.py`
does not exist yet.

```python
import json
from datetime import timedelta

import pytest

from tasks.ci_experiment.api_requests import (
    API_REQUEST_LIMIT,
    RECORD_NAME,
    ROLLING_WINDOW,
    ApiRequestLimitReachedError,
    ApiRequestRecord,
)
from tests.unit.tasks.ci_experiment.requests_made import (
    record_requests_made,
)
from tests.unit.tasks.ci_experiment.push_world import NOW, FakeTime


def _record(path, time: FakeTime) -> ApiRequestRecord:
    return ApiRequestRecord(path, now=time.now)


def _reserved(path, time: FakeTime, count: int) -> None:
    record = _record(path, time)
    for _ in range(count):
        record.reserve()


def test_requests_made_add_to_those_already_reserved(tmp_path):
    path = tmp_path / RECORD_NAME
    time = FakeTime()
    _reserved(path, time, 2)

    record_requests_made(path, NOW, 3)

    assert _record(path, time).count() == 5


def test_requests_made_are_recorded_as_reservations_at_that_moment(
    tmp_path,
):
    made = tmp_path / "made" / RECORD_NAME
    reserved = tmp_path / "reserved" / RECORD_NAME
    _reserved(reserved, FakeTime(), 3)

    record_requests_made(made, NOW, 3)

    assert json.loads(made.read_text()) == json.loads(reserved.read_text())


@pytest.mark.parametrize(
    ("elapsed", "still_counted"),
    [
        (timedelta(0), 3),
        (ROLLING_WINDOW - timedelta(microseconds=1), 3),
        (ROLLING_WINDOW, 0),
    ],
)
def test_requests_made_leave_the_hour_as_reservations_do(
    tmp_path, elapsed, still_counted
):
    made = tmp_path / "made" / RECORD_NAME
    reserved = tmp_path / "reserved" / RECORD_NAME
    time = FakeTime()
    _reserved(reserved, time, 3)
    record_requests_made(made, NOW, 3)

    time.moment = NOW + elapsed

    assert _record(made, time).count() == still_counted
    assert _record(reserved, time).count() == still_counted


def test_requests_made_after_older_ones_left_the_hour_count_alone(
    tmp_path,
):
    made = tmp_path / "made" / RECORD_NAME
    reserved = tmp_path / "reserved" / RECORD_NAME
    time = FakeTime()
    _reserved(made, time, 2)
    _reserved(reserved, time, 2)
    time.moment = NOW + ROLLING_WINDOW

    record_requests_made(made, time.moment, 3)
    _reserved(reserved, time, 3)

    assert _record(made, time).count() == 3
    assert _record(reserved, time).count() == 3


def test_at_the_limit_of_requests_made_a_reservation_is_refused(tmp_path):
    path = tmp_path / RECORD_NAME
    record_requests_made(path, NOW, API_REQUEST_LIMIT)

    with pytest.raises(ApiRequestLimitReachedError):
        _record(path, FakeTime()).reserve()


def test_one_below_the_limit_of_requests_made_a_reservation_is_admitted(
    tmp_path,
):
    path = tmp_path / RECORD_NAME
    record = _record(path, FakeTime())
    record_requests_made(path, NOW, API_REQUEST_LIMIT - 1)

    record.reserve()

    assert record.count() == API_REQUEST_LIMIT
```

#### 2. Green: the helper

**File**: `tests/unit/tasks/ci_experiment/requests_made.py` (new)

```python
import json
from datetime import datetime
from pathlib import Path

from tasks.shared.files import atomic_write_text


def record_requests_made(
    record_path: Path, moment: datetime, count: int
) -> None:
    record_path.parent.mkdir(parents=True, exist_ok=True)
    requests = [*_recorded(record_path), *[moment.isoformat()] * count]
    atomic_write_text(record_path, json.dumps({"requests": requests}))


def _recorded(record_path: Path) -> list[str]:
    try:
        return json.loads(record_path.read_text())["requests"]
    except FileNotFoundError:
        return []
```

`mise run test:unit:tasks --filter "test_requests_made"` passes.

#### 3. Red: `World` records requests at its own clock, within the limit

**File**: `tests/unit/tasks/ci_experiment/test_requests_made.py`

Import `World` beside `NOW` and `FakeTime`. These tests exercise the
`World` seam of the helper, so they live with it.

```python
def test_a_world_records_requests_made_at_its_own_clock(tmp_path):
    world = World(tmp_path)
    world.time.moment = NOW + ROLLING_WINDOW

    world.record_requests_made(4)

    assert world.request_count() == 4


def test_a_world_adds_requests_made_to_those_it_reserved(tmp_path):
    world = World(tmp_path)
    world.record.reserve()

    world.record_requests_made(4)

    assert world.request_count() == 5


def test_a_world_refuses_requests_made_past_the_hours_limit(tmp_path):
    world = World(tmp_path)
    world.record.reserve()

    with pytest.raises(ValueError, match="past the limit"):
        world.record_requests_made(API_REQUEST_LIMIT)

    assert world.request_count() == 1


def test_a_world_admits_requests_made_up_to_the_hours_limit(tmp_path):
    world = World(tmp_path)
    world.record.reserve()

    world.record_requests_made(API_REQUEST_LIMIT - 1)

    assert world.request_count() == API_REQUEST_LIMIT
```

The first fails if the World records at `NOW` instead of its clock; the
third and fourth pin both sides of the guard the reservation loop gave.

#### 4. Green: `World.record_requests_made`

**File**: `tests/unit/tasks/ci_experiment/push_world.py`

In `World.__init__`:

```python
        self._record_path = tmp_path / RECORD_NAME
        self.record = ApiRequestRecord(self._record_path, now=self.time.now)
```

Beside `request_count` (`:786-787`):

```python
    def record_requests_made(self, count: int) -> None:
        if self.request_count() + count > API_REQUEST_LIMIT:
            raise ValueError(
                f"{count} more requests would take the hour past the limit "
                f"of {API_REQUEST_LIMIT}"
            )
        requests_made.record_requests_made(
            self._record_path, self.time.now(), count
        )
```

Import `API_REQUEST_LIMIT` and `RECORD_NAME` from
`tasks.ci_experiment.api_requests`, and the module
(`from tests.unit.tasks.ci_experiment import requests_made`), in sorted
order, so the method's call visibly reaches the file-level writer.

#### 5. Refactor: call the seam directly

**File**: `tests/unit/tasks/ci_experiment/test_push.py`

Delete `_seed_requests` (`:399-401`) and replace each of its six calls
(`:409`, `:422`, `:1455`, `:1649-1650`, `:2435`, `:2960`) with
`world.record_requests_made(<same count>)`. `_limit_reached_on_push`
becomes:

```python
def _limit_reached_on_push(world: World) -> None:
    world.repository.on_push.append(
        lambda attempt, commit: world.record_requests_made(
            API_REQUEST_LIMIT - world.request_count()
        )
    )
```

### Success Criteria

#### Automated Verification

- [x] Helper tests pass:
      `mise run test:unit:tasks --filter "test_requests_made"`
- [x] Every `test_push.py` test passes:
      `mise run test:unit:tasks --filter "test_push"`
- [x] Build-system checks pass: `mise run build-system:check`

#### Manual Verification

- [x] One-off spy: a scratch script that wraps
      `ApiRequestRecord.reserve` and `requests_made.atomic_write_text`
      with counters and calls `World(tmp).record_requests_made(n)` for
      `n` of 1 and 1,000 reports 0 reservations and 1 write each time.
- [x] Boundary mutations still bite: with `reserve()` changed to
      `if len(requests) > self._limit:`,
      `test_one_request_past_the_limit_pushes_nothing` fails; with
      `if len(requests) >= self._limit - 1:`,
      `test_reaching_the_request_limit_exactly_pushes_and_leaves_runs_pending`
      fails. Restore the file after each; `jj diff` shows no change to
      `tasks/`.

Phase 1 results (2026-12-29): the 12 helper tests and 274 `test_push`
tests passed; the spy reported 0 reservations and 1 write for both 1 and
1,000 requests; each boundary mutation failed only its own test. The two
request-limit tests summed 0.83 s in one run at a load average of about
44, before the Phase 2 rehearsal fixture. `mise run check` exited 0 and the full
`test:unit:tasks` lane passed 13,091 tests (1 skipped) in 1,162 s.

---

## Phase 2: Rehearse the first push once

### Overview

Give the state-home isolation one definition, then replace the
per-test rehearsal in the two request-limit tests with a module-scoped
fixture that returns only the request count.

### Changes Required

#### 1. Red: a tested state-home isolation

**File**: `tests/unit/tasks/ci_experiment/test_state_home.py` (new)

```python
import os

import pytest

from tasks.ci_experiment.api_requests import state_directory_of
from tests.unit.tasks.ci_experiment.push_world import GITHUB_REPOSITORY
from tests.unit.tasks.ci_experiment.state_home import isolated_state_home


def test_harness_state_lives_under_the_isolated_state_home(
    monkeypatch, tmp_path
):
    state_home = isolated_state_home(monkeypatch, tmp_path / "state-home")

    assert state_directory_of(GITHUB_REPOSITORY).is_relative_to(state_home)


def test_the_isolation_is_undone_with_the_environment_it_was_made_in(
    tmp_path,
):
    before = os.environ.get("XDG_STATE_HOME")

    with pytest.MonkeyPatch.context() as environment:
        isolated_state_home(environment, tmp_path / "state-home")

    assert os.environ.get("XDG_STATE_HOME") == before
```

Taking the caller's `MonkeyPatch` keeps one undo stack: the autouse
fixture and any test that changes `XDG_STATE_HOME` through `monkeypatch`
are undone together, in order.

They fail on import until `state_home.py` exists.

#### 2. Green: `isolated_state_home`

**File**: `tests/unit/tasks/ci_experiment/state_home.py` (new)

```python
from pathlib import Path

import pytest


def isolated_state_home(
    environment: pytest.MonkeyPatch, directory: Path
) -> Path:
    environment.setenv("XDG_STATE_HOME", str(directory))
    return directory
```

#### 3. Refactor: the autouse fixture uses it

**File**: `tests/unit/tasks/ci_experiment/conftest.py`

```python
@pytest.fixture(autouse=True)
def state_home_in_tmp(tmp_path_factory, monkeypatch):
    return isolated_state_home(
        monkeypatch, tmp_path_factory.mktemp("state-home")
    )
```

`test_api_requests.py:50` still receives the state home through it.

#### 4. Refactor: the module-scoped rehearsal

**File**: `tests/unit/tasks/ci_experiment/test_push.py:393-428`

Replace `_requests_a_first_push_makes` with:

```python
@pytest.fixture(scope="module")
def requests_a_first_push_makes(tmp_path_factory) -> int:
    with pytest.MonkeyPatch.context() as environment:
        isolated_state_home(
            environment, tmp_path_factory.mktemp("state-home")
        )
        rehearsal = World(tmp_path_factory.mktemp("rehearsal"))
        push_with(FIRST_PUSH, rehearsal.ports())
        return rehearsal.request_count()
```

and have both tests take `requests_a_first_push_makes` in place of
`tmp_path`, using it where `whole_push` was computed. Their assertions,
`listing = 2` and the seeded counts are unchanged.

### Success Criteria

#### Automated Verification

- [x] State-home tests pass:
      `mise run test:unit:tasks --filter "test_state_home"`
- [x] Every `ci_experiment` test passes:
      `mise run test:unit:tasks --filter "ci_experiment"`
- [x] Each request-limit test passes alone:
      `mise run test:unit:tasks --filter "test_reaching_the_request_limit_exactly_pushes_and_leaves_runs_pending"`
      and the same for `test_one_request_past_the_limit_pushes_nothing`
- [x] Both pass with their node IDs given in reverse order (one-past
      first) in one `uv run pytest` call; mise's `--filter` cannot order
      tests.
- [x] Build-system checks pass: `mise run build-system:check`
- [x] The full local CI mirror passes: `mise run`

#### Manual Verification

- [x] `uv run pytest tests/unit/tasks/ci_experiment/test_push.py -k
      "request_limit or past_the_limit" --setup-show` shows
      `SETUP    M requests_a_first_push_makes` once.
- [x] After measurement: check out the before revision (5fe96004) and
      the finished change in two jj workspaces, then run the
      `--durations=0 -vv` command of the work item three times on each,
      interleaved, after one warm-up run each, recording `uptime`'s load
      average with each run. Sum setup and call over both node IDs,
      whichever test the module fixture's setup is reported against. The
      after median is at most half the before median. Record the runs in
      the validation.
- [x] Boundary mutations from Phase 1 still fail their tests.

Phase 2 results (2026-12-29): the 2 state-home tests and 1,687
`ci_experiment` tests (1 skipped) passed; each request-limit test passed
alone and in reverse order; `--setup-show` showed the module fixture set
up once; each boundary mutation failed only its own test; `mise run`
exited 0 with 13,093 `test:unit:tasks` tests passed (1 skipped). As the
coordinator decided, the measurement took three runs a side after one
warm-up each, interleaved, each started only with the one-minute load
average below 16:

| Run | Before s | Load | After s | Load |
|---|---|---|---|---|
| warm-up | 1.85 | 4.88 | 0.52 | 4.97 |
| 1 | 1.82 | 4.97 | 0.55 | 4.97 |
| 2 | 1.80 | 4.97 | 0.53 | 4.89 |
| 3 | 1.87 | 4.89 | 0.55 | 4.82 |
| **Median** | **1.82** | | **0.55** | |

The after median is 30% of the before median, under the 50% target.

---

## Testing Strategy

### Unit Tests

- `test_requests_made.py`: additive recording; parsed contents
  equal to real reservations; expiry one tick before and exactly at the
  hour; recording after older requests left the hour; `reserve()`
  refused at the limit and admitted one below; the `World` seam at its
  own clock, adding to reservations, admitting a count up to the limit
  and refusing one past it.
- `test_state_home.py`: harness state under the isolated state home,
  and the isolation undone with the `MonkeyPatch` it was made in.
- The existing `ci_experiment` tests are the regression guard for every
  former `_seed_requests` call site and for the autouse fixture.

### Manual Testing Steps

1. Run the one-off spy for 1 and 1,000 requests.
2. Apply each boundary mutation, run the two tests, restore.
3. Run `--setup-show` and the interleaved three-run measurement.

## Performance Considerations

A throwaway prototype of both phases, built from an earlier draft of
this plan's code and then discarded, measured 0.59-0.73 s summed in five
steady runs (outliers up to 1.8 s while the machine's load average was
about 24), against 1.98 s before: module setup about 0.27 s, the two
pushes about 0.17 s and 0.14 s, the second `world` setup 0.05 s. All
212 tests of `test_push.py` and the helper module passed, both boundary
mutations failed their tests, and nothing was written under the real
state directory. A second prototype of this revision's code passed ruff,
ruff format and pyrefly, and 1,653 `ci_experiment` tests under plain
`uv run pytest` (the one failure, the actionlint test in
`test_generator.py`, needs mise's tool shims and is unrelated); making
`World.record_requests_made` record at `NOW` failed
`test_a_world_records_requests_made_at_its_own_clock`.

What remains is the push under test: each of its reservations takes a
flock and parses a record of about 1,000 timestamps. That is linear per
reservation and proportionate here; a follow-up should measure it before
anything else.

On CI the analysis expects about 30 s back on fast-class Ubuntu and
about 10 s on macOS. The other former `_seed_requests` call sites also
lose their quadratic seeding.

## References

- Work item: `meta/work/PP-1105-seed-the-request-limit-tests-api-request-ledger-in-one-write.md`
- Research: `meta/research/codebase/2026-12-29-PP-1105-seed-the-request-limit-tests-ledger-in-one-write.md`
- Record: `tasks/ci_experiment/api_requests.py:59-151`
- Existing format helper: `tests/unit/tasks/ci_experiment/test_api_requests.py:39-47`

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: Record requests made through a test helper, not a bulk `reserve(n)`

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a bulk `ApiRequestRecord.reserve(n)` in production code
- **Why**: production reserves one request at a time, so a bulk reservation
  would be production API only tests use. On 2026-12-29 the coordinator
  decided this pass-back as an implementation choice within the user's
  request: seeding goes through `requests_made.py` and
  `World.record_requests_made(count)`.
- **Cost**: the helper is coupled to the record's JSON format, and seeding
  no longer exercises `reserve()`'s flock and pruning; its tests compare
  the written record with real reservations to compensate.
- **Enforced at**: `tests/unit/tasks/ci_experiment/requests_made.py` —
  `atomic_write_text(record_path, json.dumps({"requests": requests}))`
- **Pinned by**:
  `tests/unit/tasks/ci_experiment/test_requests_made.py::test_requests_made_are_recorded_as_reservations_at_that_moment`

### D2: A World refuses requests made that would take the hour past the limit

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - record any count, leaving an over-full record to the test
  - raise `ApiRequestLimitReachedError`, as the reservation loop did
- **Why**: a seeding mistake should fail at arrangement, as the old
  reservation loop's refusal did, rather than surface as a confusing
  push outcome; a `ValueError` marks it as a test-arrangement error, not
  a harness refusal.
- **Cost**: the World's guard duplicates the limit check `reserve()` makes.
- **Enforced at**: `tests/unit/tasks/ci_experiment/push_world.py` —
  `if self.request_count() + count > API_REQUEST_LIMIT:`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_requests_made.py::test_a_world_refuses_requests_made_past_the_hours_limit`
  - `tests/unit/tasks/ci_experiment/test_requests_made.py::test_a_world_admits_requests_made_up_to_the_hours_limit`

### D3: Isolate the state home through one tested helper that takes the caller's `MonkeyPatch`

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - leave the autouse fixture's `setenv` inline and repeat it in the
    module-scoped rehearsal fixture
  - have the helper make and undo its own `MonkeyPatch`
- **Why**: the rehearsal is set up before function-scoped autouse
  fixtures, so it needs the same isolation; one definition keeps the two
  from drifting. On 2026-12-29 the coordinator decided that the conftest
  autouse calls the shared helper too. Taking the caller's `MonkeyPatch`
  keeps one undo stack, so the isolation is undone in order with any other
  change a test makes to `XDG_STATE_HOME`.
- **Cost**: a one-line helper with its own test module.
- **Enforced at**:
  - `tests/unit/tasks/ci_experiment/state_home.py` —
    `environment.setenv("XDG_STATE_HOME", str(directory))`
  - `tests/unit/tasks/ci_experiment/conftest.py` —
    `return isolated_state_home(`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_state_home.py::test_harness_state_lives_under_the_isolated_state_home`
  - `tests/unit/tasks/ci_experiment/test_state_home.py::test_the_isolation_is_undone_with_the_environment_it_was_made_in`

### D4: Rehearse the first push once per module, in its own state home, sharing only the request count

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - keep one rehearsal per test
  - a session-scoped rehearsal, or one that shares its `World`
- **Why**: the rehearsal is deterministic, so both request-limit tests can
  share its count; returning an `int` keeps them from sharing a `World` or
  a record. A module-scoped fixture is set up before the function-scoped
  autouse isolation, so it isolates its own state home rather than take
  the push lock under the real `~/.local/state`.
- **Cost**: the fixture's setup time is reported against whichever of the
  two tests runs first.
- **Enforced at**: `tests/unit/tasks/ci_experiment/test_push.py` —
  `def requests_a_first_push_makes(tmp_path_factory) -> int:`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_push.py::test_reaching_the_request_limit_exactly_pushes_and_leaves_runs_pending`
  - `tests/unit/tasks/ci_experiment/test_push.py::test_one_request_past_the_limit_pushes_nothing`
