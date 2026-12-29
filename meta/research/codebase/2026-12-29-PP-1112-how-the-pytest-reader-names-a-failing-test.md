---
type: "codebase-research"
id: "2026-12-29-PP-1112-how-the-pytest-reader-names-a-failing-test"
title: "How the CI timing tool's pytest reader names a failing test"
date: "2026-12-29T23:40:00+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1112"
parent: "work-item:PP-1112"
topic: "How the CI timing tool's pytest reader names a failing test"
tags: ["research", "codebase", "ci-timing", "pytest", "build-system"]
revision: "165fc5428dd2488980f079bde6a0526d544b4bcd"
repository: "accelerator"
last_updated: "2026-12-29T23:40:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# How the CI timing tool's pytest reader names a failing test

**Date**: 2026-12-29T23:40:00+00:00
**Author**: Toby Clemson
**Git Commit**: 165fc5428dd2488980f079bde6a0526d544b4bcd
**Branch**: jj workspace `pytest-failure-ids` (no bookmark)
**Repository**: accelerator

## Research Question

For PP-1112, how does the CI timing tool name the failing test of a
pytest lane, why does it cut a node ID short at its first ` - `, what
does pytest actually write, and which other signal in the same output
names the failing test whole?

## Summary

- The failing test of a pytest lane is named by
  `first_failing_test(RunnerFormat.PYTEST_VERBOSE, lines)` in
  `tasks/shared/ci_timing/runner_reports.py`, which matches the short
  summary line with `_PYTEST_SHORT_SUMMARY_FAILURE`
  (`FAILED (?P<test>\S+::\S.*?)(?: - .*)?`, fullmatch). The lazy group
  ends at the first ` - `, whether that ` - ` is pytest's separator or
  part of a parametrised node ID.
- From the short summary line alone the node ID cannot be recovered in
  general: pytest 9.0.3 writes `f"{word} {nodeid}"` then, when there is
  a crash message, `" - " + message` (untrimmed on CI, where `CI` is
  set; trimmed to terminal width otherwise, and dropped when it does not
  fit). Both the node ID and the message may contain ` - `. With an
  empty message on CI the stripped line ends `<nodeid> -`.
- Every pytest lane in `LANE_RUNNERS` runs `pytest -v`
  (`tasks/test/unit.py`, `tasks/test/integration.py`), so every failed
  test also has a progress line that carries the node ID with the
  outcome anchored outside it: serial `<nodeid> FAILED [ NN%]`, xdist
  `[gwN] [ NN%] FAILED <nodeid>`, and a split form (node ID line,
  captured output, `FAILED [ NN%]`) for a test that writes past capture.
  `_pytest` in the same module already reads all three forms
  (`_PYTEST_SERIAL`, `_PYTEST_XDIST`, `_PYTEST_STARTED` +
  `_PYTEST_FINISHED`) but keeps only names, not outcomes, in its
  `_Tally`.
- The five `test:unit:tasks` node IDs containing ` - ` (four
  `test_has_bare_bash[...]` cases in
  `tests/unit/tasks/shared/test_skill_parsing.py` and
  `test_syntax_beyond_the_feeds_subset_is_refused[1.2.3 - 1.4.0]` in
  `tests/unit/tasks/test_vendor_pin_guard_npm_ranges.py`) are each read
  whole by the progress-line patterns.

## Detailed Findings

### The reader and its consumers

- `runner_reports.py:408-410` defines `_PYTEST_SHORT_SUMMARY_FAILURE`;
  `runner_reports.py:446-470` maps `RunnerFormat.PYTEST_VERBOSE` to
  `_first_named(_PYTEST_SHORT_SUMMARY_FAILURE, ...)` in
  `_FAILURE_SIGNALS`, read by `first_failing_test`.
- `lanes.py:225-250` (`failing_test`) passes the lines mise attributes to
  the failing task to `first_failing_test` and wraps the result in
  `Reported` or `NotReported(NO_FAILING_TEST_NAMED)`.
- `failures.py:197-230` (`attribute_failure`) records each failing
  task's test in `FailingTask.test` and the first one in
  `FailureAttribution.test`. That attribution is what the tool records
  for a failed job.

### The progress-line forms

- `runner_reports.py:48-58`: `_PYTEST_SERIAL` ends the node ID at
  ` (PASSED|FAILED) +\[ *\d+%\]` at the line's end; `_PYTEST_XDIST`
  starts it after `\[gw\d+\] \[ *\d+%\] (PASSED|FAILED) `; neither stops
  at ` - `. `_PYTEST_STARTED` and `_PYTEST_FINISHED` carry the split
  form; the `started` node ID is kept until its outcome line.
- `runner_reports.py:62-90` (`_pytest`) reads these forms for
  `runner_report`. Its outcomes are `PASSED|FAILED` only, so `SKIPPED`,
  `ERROR`, `XFAIL` and `XPASS` lines are not tests it names; the short
  summary signal likewise matches only `FAILED`.

### What pytest writes

- `.venv/lib/python3.14/site-packages/_pytest/terminal.py:1519-1552`
  (`_get_line_with_reprcrash_message`): the line is `word nodeid`, then
  ` - message` when the report has a crash message; untrimmed when
  `running_on_ci()` (`CI` or `BUILD_NUMBER` set,
  `_pytest/compat.py:309-314`) or `-vv`, else trimmed to the terminal
  width by `_format_trimmed`, which may return `None` (no tail at all).
- The xdist fixture
  (`tests/unit/tasks/fixtures/ci-timing/runner-reports/pytest-verbose-xdist.txt`)
  shows the controller writing both the progress line
  `[gw0] [100%] FAILED test_lane.py::test_a_failing_test ` and the
  summary line `FAILED test_lane.py::test_a_failing_test - assert 1 == 2`,
  each with the serial node ID.

### Existing tests

- `tests/unit/tasks/shared/ci_timing/test_runner_reports.py`,
  `TestTheFirstFailingTest`: parametrised over every runner's fixture,
  including `pytest-verbose.txt` and `pytest-verbose-xdist.txt`, both
  expecting `test_lane.py::test_a_failing_test`; plus "no failure
  signal names none" for every runner.
- `tests/unit/tasks/shared/ci_timing/test_failures.py:226-262`
  (`_two_lanes_failing`, `TestEveryFailingTask`) builds a
  `test:integration:entrypoint` failure from a **summary line only**
  (`FAILED {ENTRYPOINT_TEST} - timed out`) with no progress line. A
  reader that names failures from progress lines alone would no longer
  name that test, so this input would need its progress line added.
- Test inputs are either committed fixtures read with `runner_output`
  (`doubles.py:450-452`) or inline line lists.

## Code References

- `tasks/shared/ci_timing/runner_reports.py:48-90` — progress-line
  patterns and `_pytest`
- `tasks/shared/ci_timing/runner_reports.py:408-470` — failure signals
  and `first_failing_test`
- `tasks/shared/ci_timing/lanes.py:40-67, 225-250` — pytest lanes and
  `failing_test`
- `tasks/shared/ci_timing/failures.py:197-230` — `attribute_failure`
- `tests/unit/tasks/shared/ci_timing/test_runner_reports.py` —
  `TestTheFirstFailingTest`
- `tests/unit/tasks/shared/ci_timing/test_failures.py:226-262` —
  summary-only attribution input
- `tasks/test/unit.py:81-110`, `tasks/test/integration.py:116-249` —
  every pytest lane runs `-v`

## Architecture Insights

Ways to name the whole node ID:

1. **Name the failure from the progress lines.** The pytest reader
   reports the first test whose progress line (serial, xdist or split)
   says `FAILED`, sharing the patterns `_pytest` uses. The node ID is
   bounded by the outcome, never by the message. The summary-only input
   in `test_failures.py` gains the progress line a real `-v` log has.
2. **Resolve the summary line against the progress lines.** Keep the
   summary as the signal, but take as the node ID the longest test the
   progress lines named whose ID the summary text equals or continues
   with ` - `. Two signals must agree; more moving parts, and no gain
   while every lane runs `-v`.
3. **Anchor the summary pattern on the parametrisation brackets.**
   Fragile: brackets and ` - ` can both appear inside IDs and messages.

Option 1 matches how every other runner reader is built (one signal per
runner, read from the per-test lines where the runner has them) and
keeps `runner_report` and `first_failing_test` reading the same
pytest lines.

## Historical Context

- `meta/research/codebase/2026-12-20-PP-1020-ci-timing-tool.md:443`
  recorded the pytest failure signal as "`FAILED path::test - msg` in
  the short summary"; the ` - ` in node IDs was not considered.
- PP-1108 (unmerged, commit `4cd7b301e64d`) requires the reader to name
  an xdist failure by its serial node ID from a committed fixture log.

## Related Research

- `meta/research/codebase/2026-12-20-PP-1020-ci-timing-tool.md`

## Open Questions

- None blocking. Whether `ERROR` outcomes (setup/teardown errors) should
  name a failing test is out of PP-1112's scope; neither signal names
  them today.
