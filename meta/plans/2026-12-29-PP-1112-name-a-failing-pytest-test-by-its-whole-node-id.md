---
type: "plan"
id: "2026-12-29-PP-1112-name-a-failing-pytest-test-by-its-whole-node-id"
title: "Name a Failing Pytest Test by Its Whole Node ID Implementation Plan"
date: "2026-12-29T23:50:00+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "done"
work_item_id: "work-item:PP-1112"
parent: "work-item:PP-1112"
derived_from: ["codebase-research:2026-12-29-PP-1112-how-the-pytest-reader-names-a-failing-test"]
tags: ["ci-timing", "pytest", "build-system", "testing"]
revision: "165fc5428dd2488980f079bde6a0526d544b4bcd"
repository: "accelerator"
last_updated: "2026-12-30T01:47:09+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Name a Failing Pytest Test by Its Whole Node ID Implementation Plan

## Overview

The CI timing tool names a failing pytest lane's test from pytest's
short summary line and cuts the node ID at its first ` - `. This plan
makes the pytest reader name the failing test from the per-test progress
line instead, where the node ID is bounded by the outcome and never by a
message, serially, under xdist, and in the split form. It is written
test first: each behaviour starts as a failing test.

## Current State Analysis

- `tasks/shared/ci_timing/runner_reports.py` maps
  `RunnerFormat.PYTEST_VERBOSE` to
  `_first_named(_PYTEST_SHORT_SUMMARY_FAILURE, ...)`; the pattern
  `FAILED (?P<test>\S+::\S.*?)(?: - .*)?` ends the node ID at the first
  ` - `.
- pytest 9.0.3 writes the summary as `FAILED <nodeid>` plus
  ` - <message>` when it has a message (untrimmed on CI, trimmed or
  dropped locally), so the summary line alone cannot separate a node ID
  holding ` - ` from the message.
- Every lane in `LANE_RUNNERS` with `RunnerFormat.PYTEST_VERBOSE` runs
  `pytest -v`, so each failed test also has a progress line, in one of
  three forms `_pytest` already reads for `runner_report`:
  `<nodeid> FAILED [ NN%]`, `[gwN] [ NN%] FAILED <nodeid>`, and a node
  ID line followed later by `FAILED [ NN%]`.
- `tests/unit/tasks/shared/ci_timing/test_failures.py`
  (`_two_lanes_failing`) builds a `test:integration:entrypoint` failure
  from a summary line alone, with no progress line, which a real `-v`
  log never is.

## Desired End State

`first_failing_test(RunnerFormat.PYTEST_VERBOSE, lines)` names the first
test a progress line reports `FAILED`, whole, in each of the three
forms. `attribute_failure` records that whole node ID for a failed
`test:unit:tasks` job. `_pytest` and the failure signal read the same
progress lines through one reader, and `_PYTEST_SHORT_SUMMARY_FAILURE`
is gone.

Verify with:

- `mise run test:unit:tasks --filter 'runner_reports or failures'`
- `mise run build-system:check`

### Key Discoveries:

- `runner_reports.py:48-90`: the three progress-line patterns and
  `_pytest`; outcomes are `PASSED|FAILED` only.
- `runner_reports.py:226-280`: `_TapReader` and `_tap_failing` are the
  existing shape for a runner whose report and failure signal read the
  same lines through one reader.
- `tests/unit/tasks/shared/ci_timing/test_runner_reports.py`,
  `TestTheFirstFailingTest`: committed fixtures read with
  `runner_output`; the module docstring lists how each fixture was
  captured.
- `test_failures.py:409-410` (`_task_prefix`) and `_failing` build
  mise-prefixed lane lines inline.

## What We're NOT Doing

- Naming `ERROR` (setup or teardown) outcomes as failing tests; neither
  signal names them today.
- Changing the merge watch's failed-test reader, which lives outside
  this repository.
- Changing PP-1108, its criteria or its fixtures.
- Changing any lane's pytest flags.

## Implementation Approach

Outside in. Phase 1 adds the failing tests (an attribution test, then
reader tests over captured fixtures and inline lines) and the least
code that passes them: a pytest failure signal that reads the progress
lines. Phase 2 refactors under that green suite so `_pytest` and the
signal share one reader, and removes the summary pattern.

Alternatives weighed in the research: resolving the summary line
against the progress lines (two signals to keep in step, no gain while
every lane runs `-v`), and anchoring the summary pattern on the
parametrisation brackets (brackets and ` - ` can both appear in IDs and
messages).

## Phase 1: Name the failing test from its progress line

### Overview

Red tests for each acceptance criterion, then the progress-line signal.

### Changes Required:

#### 1. Capture two fixtures

Under a scratch directory, write `test_lane.py`:

```python
import pytest


def test_a_passing_test():
    pass


@pytest.mark.parametrize("given", ["1.2.3 - 1.4.0"])
def test_a_failing_test(given):
    assert given == "1.2.3", "a range - not a version"
```

Run `CI=true uv run --project <repo-root> pytest <scratch>/test_lane.py -v --color=no`
and the same with `-n 2`, so the repository's pinned pytest and
pytest-xdist run it; check each header names the same pytest and xdist
versions as the existing fixtures, and save the outputs, with
the rootdir and interpreter paths replaced as in the existing fixtures,
as
`tests/unit/tasks/fixtures/ci-timing/runner-reports/pytest-verbose-spaced-hyphen.txt`
and `pytest-verbose-xdist-spaced-hyphen.txt`. Each must hold the
progress line for `test_lane.py::test_a_failing_test[1.2.3 - 1.4.0]` and
the summary line
`FAILED test_lane.py::test_a_failing_test[1.2.3 - 1.4.0] - AssertionError: a range - not a version`
(the message's exact text is whatever pytest writes; it must contain
` - `). Add both to the module docstring's fixture list, saying they were
captured with `CI=true`, which keeps pytest from trimming the summary
line's message to the terminal width.

#### 2. Tests first

In `tests/unit/tasks/shared/ci_timing/test_failures.py`, a test that a
failed job whose `test:unit:tasks` lane fails on
`tests/unit/tasks/test_vendor_pin_guard_npm_ranges.py::test_syntax_beyond_the_feeds_subset_is_refused[1.2.3 - 1.4.0]`
is attributed to that whole node ID, both as `failure.test` and as its
`FailingTask.test`:

```python
SPACED_HYPHEN_TEST = (
    "tests/unit/tasks/test_vendor_pin_guard_npm_ranges.py"
    "::test_syntax_beyond_the_feeds_subset_is_refused[1.2.3 - 1.4.0]"
)


class TestAFailingTestWhoseNodeIdHoldsASpacedHyphen:
    def test_is_attributed_by_its_whole_node_id(self):
        failure = attribute_failure(
            [
                _step(
                    "Run unit tests",
                    *_failing(
                        "test:unit:tasks",
                        f"{SPACED_HYPHEN_TEST} FAILED [100%]",
                        f"FAILED {SPACED_HYPHEN_TEST} - assert False",
                    ),
                    failed=True,
                )
            ],
            COMMITTED,
        )

        assert failure.test == Reported(value=SPACED_HYPHEN_TEST)
        assert failure.failing_tasks == (
            FailingTask(
                task="test:unit:tasks",
                test=Reported(value=SPACED_HYPHEN_TEST),
            ),
        )
```

In `tests/unit/tasks/shared/ci_timing/test_runner_reports.py`,
`TestTheFirstFailingTest`:

- add the two new fixtures to the parametrised
  `test_is_named_from_its_runners_failure_signal` cases, each expecting
  `test_lane.py::test_a_failing_test[1.2.3 - 1.4.0]`;
- a test that a summary line with no message tail still names the whole
  node ID, from inline lines:

with a module constant
`SPACED = "test_lane.py::test_a_failing_test[1.2.3 - 1.4.0]"`:

```python
    def test_a_failure_without_a_message_is_named_by_its_whole_node_id(
        self,
    ):
        assert (
            first_failing_test(
                RunnerFormat.PYTEST_VERBOSE,
                [f"{SPACED} FAILED [100%]", f"FAILED {SPACED}"],
            )
            == SPACED
        )
```

- a test that the split form names the whole node ID:

```python
    def test_a_test_that_wrote_past_capture_is_named_whole(self):
        assert (
            first_failing_test(
                RunnerFormat.PYTEST_VERBOSE,
                [SPACED, "written - past capture", "FAILED [100%]"],
            )
            == SPACED
        )
```

- a test that of two failing tests, a serial one then an xdist one, the
  first is named;
- a test that a split-form test ending `PASSED [ 50%]` followed by a
  failing test names the later one, so the split form's outcome is read.

These two pass today (they hold no ` - ` in a node ID) and guard the
Phase 2 refactor.

Run `mise run test:unit:tasks --filter 'runner_reports or failures'`
and confirm the new tests fail by naming `...[1.2.3` (or, for the split
form, naming nothing), and that the existing cases pass.

#### 3. The least code that passes

In `runner_reports.py`, a `_pytest_failing(lines)` that walks the lines
with the three progress-line patterns, as `_pytest` does, and returns
the first test whose outcome is `FAILED`, else `None`; map
`RunnerFormat.PYTEST_VERBOSE` to it in `_FAILURE_SIGNALS`.

Two test inputs then name no entrypoint test, because each holds only a
summary line: `_two_lanes_failing` in `test_failures.py`, and
`lines_run_past_a_failure` in `tests/unit/tasks/shared/ci_timing/doubles.py`,
which `test_failures.py`, `ci_experiment/test_failed_repetitions.py` and
`ci_experiment/test_failed_repetition_records.py` use. Give each the
progress line a `-v` log carries before its summary line
(`f"{ENTRYPOINT_TEST} FAILED [100%]"`, and in the double
`f"{entrypoint} {ENTRYPOINT_TEST} FAILED [100%]"`), so each is a real `-v`
log; their expectations are unchanged. A search of `tests/unit/tasks` for
`FAILED <name>` outside fixtures finds no other summary-only input.

Delete `_PYTEST_SHORT_SUMMARY_FAILURE` here, where it becomes unused.

A log holding a summary line but no progress line now names no failing
test. Every pytest lane runs `-v`, so CI logs always carry the progress
line; the new reader depends on that.

### Success Criteria:

#### Automated Verification:

- [x] `mise run test:unit:tasks --filter 'runner_reports or failures'`
      passes, including every new test (the inner loop).
- [x] `mise run test:unit:tasks` passes unfiltered, including the
      `ci_experiment` tests that read `lines_run_past_a_failure`.
- [x] The existing `pytest-verbose.txt` and `pytest-verbose-xdist.txt`
      cases still name `test_lane.py::test_a_failing_test`, and
      "output without a failure signal names none" still passes for
      every runner.
- [x] `mise run build-system:check` exits 0.

#### Manual Verification:

- [x] Each new fixture's summary line carries a message containing
      ` - `, so the fixtures exercise the case the old pattern got wrong.

---

## Phase 2: Read pytest's progress lines through one reader

### Overview

Refactor under the green suite: `_pytest` and `_pytest_failing` stop
duplicating the progress-line walk, and the summary pattern goes.

### Changes Required:

#### 1. One reader of pytest's progress lines

Introduce `_PytestReader`, in the shape of `_TapReader`: `read(line)`
records each test's outcome (`test`, `passed`) from the three forms and
the run count from the session summary. Each outcome is a frozen
`_PytestOutcome(test, passed)` dataclass, as `_TapPoint` is for TAP, and
the split-form state and its docstring about tests writing past capture
move onto the reader. `_pytest` builds its `RunnerReport` from the
reader's outcomes and count; `_pytest_failing` returns the first outcome
that did not pass.

No test changes in this phase.

### Success Criteria:

#### Automated Verification:

- [x] `mise run test:unit:tasks --filter 'runner_reports or failures'`
      passes unchanged.
- [x] `mise run test:unit:tasks` passes.
- [x] `mise run build-system:check` exits 0.

#### Manual Verification:

- [x] No comment was added that restates the code.

---

## Testing Strategy

### Unit Tests:

- Reader: serial and xdist fixtures with a ` - ` in both the node ID and
  the message; a summary line without a message; the split form; the
  existing fixtures and the no-failure case for regression.
- Attribution: a `test:unit:tasks` failure on a real node ID holding
  ` - ` recorded whole as `FailureAttribution.test` and
  `FailingTask.test`.

### Integration Tests:

- None; the reader is pure and fully covered by unit tests over
  captured output.

## Performance Considerations

None: the reader still makes one pass over the lane's lines.

## Migration Notes

None: no stored record format changes. Failures recorded before the fix
keep their truncated names.

## References

- Work item: `meta/work/PP-1112-ci-timing-tool-cuts-a-failing-pytest-id-short-at-a-spaced.md`
- Research: `meta/research/codebase/2026-12-29-PP-1112-how-the-pytest-reader-names-a-failing-test.md`

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: Name a failing pytest test from its progress line

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - resolve the summary line against the progress lines
  - end the node ID at its parametrisation brackets in the summary line
- **Why**: the outcome bounds the node ID on a progress line, whereas a
  spaced hyphen on the summary line may belong to the node ID or precede the
  message.
- **Cost**: a log that holds a summary line but no progress line names no
  failing test.
  - 2026-12-30, the coordinator decided to accept a further limit rather than
    check the name against the summary line, which would bring back the
    ambiguous signal. In a serial run, a failing test that writes past
    pytest's capture is named correctly only when what it writes:
    - starts on a new line; otherwise its first line is read as part of the
      name;
    - ends with a newline; otherwise the test is not named, or is misnamed
      if the output ends in a space;
    - holds no line shaped like a node ID, `x::y`, or like one of pytest's
      own outcome lines; otherwise that line is read in the test's place.

    No current test breaks these conditions. Under pytest-xdist the outcome
    line carries the node ID, so the two are never split.
- **Enforced at**: `tasks/shared/ci_timing/runner_reports.py` — `def _pytest_failing(lines: Iterable[str]) -> str | None:`
- **Pinned by**: `tests/unit/tasks/shared/ci_timing/test_failures.py::TestAFailingTestWhoseNodeIdHoldsASpacedHyphen::test_is_attributed_by_its_whole_node_id`

### D2: Restore the real progress line to the two trimmed failure logs

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: fall back to the summary line when a log has no progress
  line
- **Why**: the jobs' full logs hold the progress line, and only the trimming
  removed it. A fallback would keep the ambiguous signal for a log that no
  pytest lane writes.
- **Cost**: each excerpt is one line longer.
- **Enforced at**:
  - `tests/unit/tasks/fixtures/ci-timing/failures/test-integration-deny.log` — `test_no_ignore_entry_is_past_its_review_by_date FAILED [  2%]`
  - `tests/unit/tasks/fixtures/ci-timing/failures/unmatched-pytest.log` — `test_keeps_a_run_whose_process_is_alive FAILED [ 14%]`
- **Pinned by**:
  - `tests/unit/tasks/shared/ci_timing/test_failures.py::test_a_time_driven_policy_check_is_matched_naming_its_task`
  - `tests/unit/tasks/shared/ci_timing/test_failures.py::TestAnUnmatchedFailure::test_a_failing_pytest_lane_names_its_test_and_its_last_lines`

### D3: Read the report and the failing test through one pytest reader

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep a separate walk that stops at the first failing test
- **Why**: two walks over the same three line forms can drift apart, so that
  the report and the failure disagree about a test. The TAP reader already has
  this shape.
- **Cost**: naming the failing test reads the whole of the lane's output
  rather than stopping at the first failure.
- **Enforced at**: `tasks/shared/ci_timing/runner_reports.py` — `class _PytestReader:`
- **Pinned by**: none; the choice changes no behaviour
