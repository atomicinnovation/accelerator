---
type: "plan"
id: "2026-12-29-PP-1105-seed-the-request-limit-tests-ledger-in-one-write"
title: "Seed the Request-Limit Tests' Ledger in One Write Implementation Plan"
date: "2026-12-29T17:39:48+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:PP-1105"
parent: "work-item:PP-1105"
derived_from: ["codebase-research:2026-12-29-PP-1105-seed-the-request-limit-tests-ledger-in-one-write"]
tags: ["build-system", "tests", "performance", "ci-experiment"]
revision: "fc31f8c8"
repository: "accelerator"
last_updated: "2026-12-29T17:39:48+00:00"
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

- `tests/unit/tasks/ci_experiment/request_ledger.py` holds
  `record_requests_made(ledger, moment, count)`, which appends `count`
  requests made at `moment` to the ledger file in one write, and
  `test_request_ledger.py` proves it leaves the ledger as `count`
  reservations at that moment would.
- `World` exposes its ledger path and `World.made_requests(count)`.
- `_seed_requests` delegates to `world.made_requests`; every caller keeps
  its meaning.
- A module-scoped fixture `requests_a_first_push_makes` runs the
  rehearsal once and gives the two tests an `int`.
- The median summed time of the two tests is at most half the before
  median, both boundary mutations still fail their tests, and `mise run`
  exits 0.

### Key Discoveries

- Production code always reserves one request at a time
  (`CountedGh.__call__`, `api_requests.py:142-151`;
  `ReservedTransport.get`, `repetition_records.py:55-64`), so a bulk
  `reserve` on `ApiRequestRecord` would be test-only API. The seeder stays
  in test code.
- `test_api_requests.py:39-43` already writes the ledger format directly
  (`_record_with`), so a test helper coupled to the format has precedent.
  It is left as it is.
- Test helpers with their own tests are an established pattern
  (`tests/unit/tasks/mise_task_graph.py` with `test_mise_task_graph.py`,
  `task_source_scan.py`, `workflow_model.py`).
- Module-scoped fixtures are used elsewhere in `tests/unit` (for example
  `shared/baseline_inventory/test_assembly.py:98`, with
  `tmp_path_factory`), and return immutable values. No unit test uses
  `scope="session"`.
- A module-scoped fixture is set up before function-scoped autouse
  fixtures, so the rehearsal must set its own `XDG_STATE_HOME`, or it
  would take the push lock under the real `~/.local/state`.
- The rehearsal count is deterministic: fresh `FakeTime` from `NOW`,
  in-memory fakes, no randomness or wall clock on the push path.

## What We're NOT Doing

- No change to `ApiRequestRecord` or any production code.
- No change to `test_api_requests.py` or its `_record_with`.
- No change to the runner-shortage test's own rehearsal
  (`_shortage_world`, `test_push.py:2422-2442`).
- No session-wide `World` template for `test_push.py` /
  `test_commands.py`, and no xdist for the lane.
- No CI experiment run to confirm the Ubuntu and macOS savings.

## Implementation Approach

Two phases, each independently mergeable. Phase 1 carries most of the
saving and is driven test-first through the new helper's own tests. Phase
2 is a behaviour-preserving refactor of the two tests, guarded by the
tests themselves, the boundary mutations and `--setup-show`.

## Phase 1: Seed the ledger in one write

### Overview

Add a tested helper that records requests already made, give `World` a
way to use it, and route `_seed_requests` through it.

### Changes Required

#### 1. Red: tests for the helper

**File**: `tests/unit/tasks/ci_experiment/test_request_ledger.py` (new)

Write these tests first; they fail on import because
`request_ledger.py` does not exist yet. Each builds an
`ApiRequestRecord` on a `tmp_path` ledger with `now=time.now` from a
`FakeTime` (`push_world.py:207-226`).

```python
from datetime import timedelta

import pytest

from tasks.ci_experiment.api_requests import (
    API_REQUEST_LIMIT,
    ROLLING_WINDOW,
    ApiRequestLimitReachedError,
    ApiRequestRecord,
)
from tests.unit.tasks.ci_experiment.push_world import NOW, FakeTime
from tests.unit.tasks.ci_experiment.request_ledger import (
    record_requests_made,
)


def _record(ledger, time: FakeTime) -> ApiRequestRecord:
    return ApiRequestRecord(ledger, now=time.now)


def test_requests_made_add_to_those_already_reserved(tmp_path):
    ledger = tmp_path / "api-requests.json"
    time = FakeTime()
    record = _record(ledger, time)
    record.reserve()
    record.reserve()

    record_requests_made(ledger, NOW, 3)

    assert record.count() == 5


def test_requests_made_read_back_as_reservations_at_that_moment(tmp_path):
    made = tmp_path / "made" / "api-requests.json"
    reserved = tmp_path / "reserved" / "api-requests.json"
    time = FakeTime()
    for _ in range(3):
        _record(reserved, time).reserve()

    record_requests_made(made, NOW, 3)

    assert made.read_text() == reserved.read_text()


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
    made = tmp_path / "made" / "api-requests.json"
    reserved = tmp_path / "reserved" / "api-requests.json"
    time = FakeTime()
    for _ in range(3):
        _record(reserved, time).reserve()
    record_requests_made(made, NOW, 3)

    time.moment = NOW + elapsed

    assert _record(made, time).count() == still_counted
    assert _record(reserved, time).count() == still_counted


def test_at_the_limit_of_requests_made_a_reservation_is_refused(tmp_path):
    ledger = tmp_path / "api-requests.json"
    record_requests_made(ledger, NOW, API_REQUEST_LIMIT)

    with pytest.raises(ApiRequestLimitReachedError):
        _record(ledger, FakeTime()).reserve()


def test_one_below_the_limit_of_requests_made_a_reservation_is_admitted(
    tmp_path,
):
    ledger = tmp_path / "api-requests.json"
    record = _record(ledger, FakeTime())
    record_requests_made(ledger, NOW, API_REQUEST_LIMIT - 1)

    record.reserve()

    assert record.count() == API_REQUEST_LIMIT
```

The byte-equality test pins the format and timestamps against what
`reserve()` writes, so any drift in the production format fails here
first. It relies on `reserve()` writing compact JSON with no other keys;
`record_requests_made` writes it with the same `json.dumps` call shape.

#### 2. Green: the helper

**File**: `tests/unit/tasks/ci_experiment/request_ledger.py` (new)

```python
import json
from datetime import datetime
from pathlib import Path

from tasks.shared.files import atomic_write_text


def record_requests_made(ledger: Path, moment: datetime, count: int) -> None:
    ledger.parent.mkdir(parents=True, exist_ok=True)
    made = _recorded(ledger) + [moment.isoformat()] * count
    atomic_write_text(ledger, json.dumps({"requests": made}))


def _recorded(ledger: Path) -> list[str]:
    try:
        return json.loads(ledger.read_text())["requests"]
    except FileNotFoundError:
        return []
```

Run `mise run test:unit:tasks --filter "request_ledger"`: all pass.

#### 3. Red: `World` records requests already made

**File**: `tests/unit/tasks/ci_experiment/test_request_ledger.py`

Import `World` beside `NOW` and `FakeTime` at the top of the module.

```python
def test_a_world_counts_the_requests_it_has_made(tmp_path):
    world = World(tmp_path)
    world.record.reserve()

    world.made_requests(4)

    assert world.request_count() == 5
```

Fails with `AttributeError` until `World` has the method.

#### 4. Green: `World.made_requests`

**File**: `tests/unit/tasks/ci_experiment/push_world.py`

In `World.__init__`, keep the ledger path and build the record from it;
add the method beside `request_count` (`:786-787`):

```python
        self.request_ledger = tmp_path / "api-requests.json"
        self.record = ApiRequestRecord(self.request_ledger, now=self.time.now)
```

```python
    def made_requests(self, count: int) -> None:
        record_requests_made(self.request_ledger, self.time.now(), count)
```

with `from tests.unit.tasks.ci_experiment.request_ledger import
record_requests_made` placed in sorted order among the `tests.unit`
imports (before `tests.unit.tasks.shared...`).

#### 5. Refactor: `_seed_requests` delegates

**File**: `tests/unit/tasks/ci_experiment/test_push.py:399-401`

```python
def _seed_requests(world: World, count: int) -> None:
    world.made_requests(count)
```

All six call sites keep calling `_seed_requests`; their arguments are
unchanged. `_limit_reached_on_push` seeds at the push moment on top of
the push's requests, which the additive test covers.

### Success Criteria

#### Automated Verification

- [ ] New helper tests pass:
      `mise run test:unit:tasks --filter "request_ledger"`
- [ ] Every `test_push.py` test passes:
      `mise run test:unit:tasks --filter "test_push"`
- [ ] Build-system checks pass: `mise run build-system:check`

#### Manual Verification

- [ ] One-off spy: a scratch script that wraps
      `ApiRequestRecord.reserve` and `request_ledger.atomic_write_text`
      with counters and calls `_seed_requests(World(tmp), 1000)` reports
      0 reservations and 1 write; the same for a count of 1.
- [ ] Boundary mutations still bite: with `reserve()` changed to
      `if len(requests) > self._limit:`,
      `test_one_request_past_the_limit_pushes_nothing` fails; with
      `if len(requests) >= self._limit - 1:`,
      `test_reaching_the_request_limit_exactly_pushes_and_leaves_runs_pending`
      fails. Restore the file after each (`jj diff` shows no change to
      `tasks/`).

---

## Phase 2: Rehearse the first push once

### Overview

Replace the per-test rehearsal in the two request-limit tests with a
module-scoped fixture that returns only the request count.

### Changes Required

#### 1. Refactor: the module-scoped rehearsal

**File**: `tests/unit/tasks/ci_experiment/test_push.py:393-428`

Replace `_requests_a_first_push_makes` with a fixture. It sets its own
`XDG_STATE_HOME` because module-scoped fixtures are set up before the
function-scoped `state_home_in_tmp`:

```python
@pytest.fixture(scope="module")
def requests_a_first_push_makes(tmp_path_factory) -> int:
    with pytest.MonkeyPatch.context() as environment:
        environment.setenv(
            "XDG_STATE_HOME", str(tmp_path_factory.mktemp("state-home"))
        )
        rehearsal = World(tmp_path_factory.mktemp("rehearsal"))
        push_with(FIRST_PUSH, rehearsal.ports())
        return rehearsal.request_count()


def test_reaching_the_request_limit_exactly_pushes_and_leaves_runs_pending(
    world, requests_a_first_push_makes
):
    listing = 2
    _seed_requests(
        world, API_REQUEST_LIMIT - (requests_a_first_push_makes - listing)
    )
    ...


def test_one_request_past_the_limit_pushes_nothing(
    world, requests_a_first_push_makes
):
    listing = 2
    _seed_requests(
        world, API_REQUEST_LIMIT - (requests_a_first_push_makes - listing) + 1
    )
    ...
```

The assertions of both tests are unchanged. The fixture returns an
`int`, so no `World`, ledger or lock is shared between tests.

### Success Criteria

#### Automated Verification

- [ ] Every `test_push.py` test passes:
      `mise run test:unit:tasks --filter "test_push"`
- [ ] Each request-limit test passes alone:
      `uv run pytest "tests/unit/tasks/ci_experiment/test_push.py::test_reaching_the_request_limit_exactly_pushes_and_leaves_runs_pending"`
      and the same for
      `test_one_request_past_the_limit_pushes_nothing`
- [ ] Both pass with their node IDs given in reverse order (one-past
      first) in one `uv run pytest` call.
- [ ] Build-system checks pass: `mise run build-system:check`
- [ ] The full local CI mirror passes: `mise run`

#### Manual Verification

- [ ] `uv run pytest tests/unit/tasks/ci_experiment/test_push.py -k
      "request_limit or past_the_limit" --setup-show` shows
      `SETUP    M requests_a_first_push_makes` once.
- [ ] After measurement: the same `--durations=0 -vv` command as the
      before measurement, three runs, setup and call summed over both
      node IDs (whichever test the module fixture's setup is reported
      against); the median is at most 0.99 s. Record the three runs and
      the median in the plan's validation.
- [ ] Boundary mutations from Phase 1 still fail their tests.
- [ ] No rehearsal state is written under the real
      `~/.local/state/accelerator/ci-experiment` during the run.

---

## Testing Strategy

### Unit Tests

- `test_request_ledger.py`: additive seeding; byte-identical content to
  real reservations; expiry one tick before and exactly at the hour;
  `reserve()` refused at the limit and admitted one below; `World`
  counting the requests it made.
- The existing `test_push.py` tests are the regression guard for every
  `_seed_requests` caller.

### Manual Testing Steps

1. Run the one-off spy for 1 and 1,000 requests.
2. Apply each boundary mutation, run the two tests, restore.
3. Run `--setup-show` and the three-run `--durations` measurement.

## Performance Considerations

A throwaway prototype of both phases, built from this plan's code and
then discarded, measured 0.59-0.73 s summed in five steady runs (a few
outliers up to 1.8 s while the machine's load average was about 24),
against 1.98 s before: module setup about 0.27 s, the two pushes about
0.17 s and 0.14 s, the second `world` setup 0.05 s. All 212 tests of
`test_push.py` and the new module passed, both boundary mutations failed
their tests, and nothing was written under the real state directory.
Take the before and after runs under similar load; if the median is
skewed by load, rerun both sides back to back. On CI the analysis expects about 30 s back on fast-class
Ubuntu and about 10 s on macOS. The other `_seed_requests` callers also
lose their quadratic seeding.

## References

- Work item: `meta/work/PP-1105-seed-the-request-limit-tests-api-request-ledger-in-one-write.md`
- Research: `meta/research/codebase/2026-12-29-PP-1105-seed-the-request-limit-tests-ledger-in-one-write.md`
- Ledger: `tasks/ci_experiment/api_requests.py:59-151`
- Existing format helper: `tests/unit/tasks/ci_experiment/test_api_requests.py:39-47`
