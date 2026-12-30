---
type: "work-item"
id: "PP-1112"
external_id: "PP-1112"
aliases: ["draft-d83f57"]
title: "CI timing tool cuts a failing pytest ID short at a spaced hyphen"
date: "2026-12-29T23:19:18+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "done"
kind: "bug"
priority: "medium"
relates_to: ["work-item:PP-1020"]
tags: ["build-system", "ci", "ci-timing"]
last_updated: "2026-12-29T23:22:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1112: CI timing tool cuts a failing pytest ID short at a spaced hyphen

**Kind**: Bug
**Status**: Done
**Priority**: Medium
**Author**: Toby Clemson

## Summary

When a pytest lane fails, the CI timing tool names the failing test from
pytest's short test summary line, `FAILED <node ID> - <message>`, and
stops the node ID at the first ` - ` it meets. A failing test whose node
ID itself contains ` - ` is therefore recorded under a truncated, wrong
name, serially and under pytest-xdist alike. Five `test:unit:tasks` node
IDs contain ` - ` today.

## Context

The CI timing tool attributes each failed CI job to its failing step,
task and test (`tasks/shared/ci_timing/failures.py`,
`attribute_failure`). For a pytest lane it asks the pytest reader in
`tasks/shared/ci_timing/runner_reports.py` for the first failing test,
and that reader matches the short summary line with
`_PYTEST_SHORT_SUMMARY_FAILURE`:

```
FAILED (?P<test>\S+::\S.*?)(?: - .*)?
```

The node ID group is lazy and the ` - <message>` tail optional, so the
match ends the node ID at the first ` - ` in the line, even when that
` - ` belongs to the node ID's parametrisation and not to the separator
pytest writes before the message.

The `test:unit:tasks` node IDs containing ` - ` (from `pytest
tests/unit/tasks --collect-only -q`):

- `tests/unit/tasks/shared/test_skill_parsing.py::test_has_bare_bash[  - Bash-True]`
- `tests/unit/tasks/shared/test_skill_parsing.py::test_has_bare_bash[  - Bash -True]`
- `tests/unit/tasks/shared/test_skill_parsing.py::test_has_bare_bash[  - Bash(x)-False]`
- `tests/unit/tasks/shared/test_skill_parsing.py::test_has_bare_bash[  - BashTool-False]`
- `tests/unit/tasks/test_vendor_pin_guard_npm_ranges.py::test_syntax_beyond_the_feeds_subset_is_refused[1.2.3 - 1.4.0]`

PP-1108 moves `test:unit:tasks` onto pytest-xdist, and one of its
acceptance criteria requires this reader to name a failing test by its
serial node ID from a committed xdist fixture log. Under xdist the short
summary keeps the same `FAILED <node ID> - <message>` shape, so the
truncation applies there too.

## Requirements

Reproduction:

1. Take the `pytest -v` output of a `test:unit:tasks` run (serial or
   `-n N`) in which
   `tests/unit/tasks/test_vendor_pin_guard_npm_ranges.py::test_syntax_beyond_the_feeds_subset_is_refused[1.2.3 - 1.4.0]`
   fails.
2. Have the CI timing tool read it as a failing `test:unit:tasks` lane
   (`first_failing_test(RunnerFormat.PYTEST_VERBOSE, lines)`).

Expected: the failing test is named
`tests/unit/tasks/test_vendor_pin_guard_npm_ranges.py::test_syntax_beyond_the_feeds_subset_is_refused[1.2.3 - 1.4.0]`.

Actual: it is named
`tests/unit/tasks/test_vendor_pin_guard_npm_ranges.py::test_syntax_beyond_the_feeds_subset_is_refused[1.2.3`.

The pytest reader must name a failing test by its whole node ID, however
many ` - ` the node ID contains, both with and without a failure message
after it, serially and under xdist.

## Acceptance Criteria

- [x] Given `pytest -v` output, serial, in which a test whose node ID
      contains ` - ` fails with a message, when the CI timing tool reads
      it with `first_failing_test(RunnerFormat.PYTEST_VERBOSE, ...)`, then
      it names the test by its whole node ID.
- [x] Given the same as xdist `pytest -v -n 2` output, when the tool reads
      it, then it names the test by its whole serial node ID.
- [x] Given a failing test whose node ID contains ` - ` and whose message
      itself contains ` - `, when the tool reads the output, then the
      named test is the node ID, with none of the message.
- [x] Given a failing test whose node ID contains ` - ` and whose short
      summary line carries no message, when the tool reads the output,
      then it names the test by its whole node ID.
- [x] Given a failed CI job's log in which `test:unit:tasks` fails on a
      test whose node ID contains ` - `, when `attribute_failure` reads
      it, then the attribution's `test` and its failing task's `test` are
      both that whole node ID.
- [x] Given the existing `pytest-verbose.txt` and
      `pytest-verbose-xdist.txt` fixtures, when the tool reads them, then
      it still names `test_lane.py::test_a_failing_test`.
- [x] Given a pytest lane's output without any failing test, when the tool
      reads it, then it still names none.

## Open Questions

- None.

## Dependencies

- Blocked by: none
- Blocks: none; PP-1108's reader criterion relies on this reader naming
  xdist failures correctly

## Assumptions

- The defect is in naming only; the per-test records `runner_report`
  reads from the `PASSED`/`FAILED` progress lines already keep the whole
  node ID, since their outcome is matched at the line's end.

## Technical Notes

- Reader: `tasks/shared/ci_timing/runner_reports.py`,
  `_PYTEST_SHORT_SUMMARY_FAILURE` and its entry in `_FAILURE_SIGNALS`.
- Consumer: `tasks/shared/ci_timing/lanes.py`, `failing_test`, called
  from `tasks/shared/ci_timing/failures.py`, `attribute_failure`.
- Tests: `tests/unit/tasks/shared/ci_timing/test_runner_reports.py`,
  `TestTheFirstFailingTest`; fixtures under
  `tests/unit/tasks/fixtures/ci-timing/runner-reports/`.
- From the short summary line alone, ` - ` inside a node ID cannot always
  be told from the separator before the message; the progress lines
  (`<node ID> FAILED [ NN%]`, `[gwN] [ NN%] FAILED <node ID>`) carry the
  node ID without a message.
- Accepted limit on "whole node ID": in a serial run, a test that writes
  past pytest's capture splits its progress line, and the reader
  (`_PytestReader`, `tasks/shared/ci_timing/runner_reports.py:70`) names it
  correctly only when what it writes starts on a new line, ends with a
  newline, and holds no line shaped like a node ID (`x::y`) or like one of
  pytest's own outcome lines. Otherwise the test is misnamed or not named.
  The only test that writes past capture today,
  `tests/integration/skill-invocation/test_skill_invocation_conformance.py:172`,
  meets all three conditions. Checking the name against the short summary
  line would bring back the ambiguity described above, so the limit stands.

## Drafting Notes

- Raised as a bug against the CI timing tool rather than folded into
  PP-1108, since it affects serial runs already and PP-1108 is a test
  parallelism change.
- "Recorded under a truncated name" is read as the `test` of the
  `FailureAttribution` the tool records for a failed job.
- Priority medium: no lane fails because of it, but a failure of any of
  the five tests would be attributed to a test that does not exist.

## References

- Related: PP-1108 (run the build-system unit tests across pytest-xdist
  workers), PP-1020 (build the CI timing tool)
