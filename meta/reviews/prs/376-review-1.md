---
type: "pr-review"
id: "376-review-1"
title: "[PP-1112] Name a failing pytest test by its whole node ID in the CI timing tool"
date: "2026-12-30T01:45:24+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:376"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness"]
review_number: 1
pr_number: 376
tags: ["build-system", "ci-timing", "pytest"]
last_updated: "2026-12-30T01:45:24+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #376 - [PP-1112] Name a failing pytest test by its whole node ID in the CI timing tool

**Verdict:** COMMENT

The fix is sound: on a progress line the outcome bounds the node ID, so an ID holding ` - ` is read whole, serially and under xdist, and the report is built as before. The architecture, code-quality, test-coverage and correctness lenses found nothing critical or major. The main point is that the split form can still give a wrong name when a test's uncaptured output shares the node ID's line or looks like a node ID. No current test does this.

### Cross-Cutting Themes

- **The progress line shares a stream with uncaptured output** (flagged by: correctness, architecture, test coverage): in a serial run, some output shapes change or lose the name that the summary line gave correctly.
- **The dependency on `-v` is only partly pinned** (flagged by: architecture, test coverage): every lane passes `-v` today, but tests hold only ten of the fifteen to it.

### Tradeoff Analysis

- **One signal vs a cross-check**: dropping the summary line leaves one unambiguous signal for ordinary output. Checking only split-form names against it would close the remaining gap, at the cost of a second line shape to read. Accepting the gap is reasonable if the plan's D1 records it.

### Strengths

- ✅ The ambiguous signal is removed, not patched, and neither progress-line pattern can stop at a ` - `.
- ✅ `_PytestReader` gives the report and the failing test one reading of the output, in the shape `_TapReader` already has, and `lanes.py` and `failures.py` need no change.
- ✅ The new fixtures are captured from the pinned pytest and pytest-xdist, with ` - ` in both the node ID and the message.
- ✅ The tests cover the reader and `attribute_failure`, asserting both recorded fields by exact value.
- ✅ The two trimmed CI logs regain their real progress lines, and their expectations are unchanged.

## Inline Comments

### `tasks/shared/ci_timing/runner_reports.py:87-93` — Output written past capture can still change or lose the failing test's name
**Severity**: minor | **Confidence**: high | **Lens**: correctness, architecture, test coverage

The split form is read correctly only when the uncaptured output starts on a new line, ends with a newline, and holds no line shaped like `x::y`. pytest writes `<node ID> ` without a newline, so other output lands on the node ID's own line. Running the pinned pytest serially with `-v` over failing tests that write inside `capfd.disabled()`:

| The test writes | Named as |
|---|---|
| `"written on the same line\n"` | `...::test_writes[a] written on the same line` |
| `"no newline"` | nothing, as the line ends `no newlineFAILED [ 33%]` |
| `"\ncrate::module said so\n"` | `crate::module said so` |

**Impact**: For these IDs, which hold no ` - `, the summary line this PR stops reading gave the right name each time, so this is a narrow regression, and two of the three record a wrong name. No current test triggers it. The only `capsys.disabled()` in `tests/`, in `test_skill_invocation_conformance.py`, writes a newline first and last and no `::`. xdist runs are unaffected, as their outcome line carries the node ID.

**Suggestion**: Either accept this and add it to the cost of D1 in the plan, or check a split-form name against the summary lines and use it only if one equals `FAILED <name>` or starts with `FAILED <name> - `. That turns a wrong name into no name. If the reader changes, add a case for each shape beside `test_a_test_that_wrote_past_capture_is_named_whole`, whose output cannot confuse the reader.

---

### `tasks/shared/ci_timing/runner_reports.py:485` — No test pins `-v` for five of the fifteen pytest lanes
**Severity**: minor | **Confidence**: high | **Lens**: architecture, test coverage

Naming a failing pytest test now depends on its lane running with `-v`. `tests/unit/tasks/test_pytest_lanes.py` pins the exact command for ten of the fifteen lanes that `LANE_RUNNERS` maps to `PYTEST_VERBOSE`. It leaves out `test:integration:release-guard`, `:skill-invocation`, `:eval-fixtures`, `:conformance` and `:deny`.

**Impact**: All fifteen pass `-v` today, so nothing is broken. If one of those five lost it, no test would fail and the tool would report `NO_FAILING_TEST_NAMED` for its failures, where the summary line would still have named them. The lane's per-test records already depended on `-v`.

**Suggestion**: Add a test that every `LANE_RUNNERS` leaf mapped to `PYTEST_VERBOSE` runs pytest with `-v`, driven from `LANE_RUNNERS` so that a new lane is covered too.

---

### `tests/unit/tasks/shared/ci_timing/test_runner_reports.py:492` — The test's name credits the summary line, which is no longer read
**Severity**: minor | **Confidence**: high | **Lens**: code quality

`test_a_summary_line_without_a_message_names_the_whole_node_id` says the summary line names the test. The name now comes from the progress line, and the reader ignores the `FAILED <node ID>` line.

**Impact**: A maintainer could conclude that a summary line is still a failure signal.

**Suggestion**: Name the behaviour, for example `test_a_failure_without_a_message_is_named_by_its_whole_node_id`.

---

### `tests/unit/tasks/shared/ci_timing/test_runner_reports.py:496-499` — No test pins that a summary line alone names no test
**Severity**: suggestion | **Confidence**: high | **Lens**: test coverage

The plan and the PR description say that a log with a summary line but no progress line names no failing test. No test asserts it: every pytest input here with a `FAILED <node ID>` line also has a progress line.

**Impact**: A later fallback to the summary line could bring the cut-off names back for such logs with the suite still green.

**Suggestion**: Add a case that reads only `FAILED {SPACED_HYPHEN_TEST} - assert False` and expects `None`.

---

## Per-Lens Results

### Architecture

**Summary**: Structurally sound. The change stays inside `runner_reports.py`, and an unnamed test degrades to `NO_FAILING_TEST_NAMED`, not to a wrong name.

**Comments**: `-v` is not pinned for five lanes (minor), and progress lines share a stream with uncaptured output (suggestion, merged into the split-form comment).

### Code Quality

**Summary**: Small and well shaped, with the old pattern deleted and not kept as a fallback.

**Comments**: the test name that credits the summary line (minor). Two more were not posted:

- `runner_reports.py:100-113`, the reader keeps its own run count and replays its outcomes into a `_Tally` (minor). Dropped: `_TapReader.report` replays in the same way, and feeding a `_Tally` as well as `outcomes` would store each test twice.
- `runner_reports.py:424-431`, the loop that feeds a reader now appears four times (suggestion). Dropped: it is true, but the loop is two lines, it follows the TAP reader's shape, and removing it would change TAP code this PR does not touch.

### Test Coverage

**Summary**: The fix is well covered, and each new spaced-hyphen case would fail under the old pattern.

**Comments**: `-v` is not pinned for five lanes (minor), the split form is tested only with output that cannot confuse it (minor, merged), and a summary line alone is untested (suggestion).

### Correctness

**Summary**: Logically sound. The refactored report path keeps the branch order, the clearing of `started`, the de-duplication, and the difference between no summary and a count of zero.

**Comments**: some output written past capture can misname or lose the failing test (minor). Confirmed by running the pinned pytest over such tests, serially and with `-n2`.
