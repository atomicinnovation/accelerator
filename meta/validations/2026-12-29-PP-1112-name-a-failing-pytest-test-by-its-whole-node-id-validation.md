---
type: "plan-validation"
id: "2026-12-29-PP-1112-name-a-failing-pytest-test-by-its-whole-node-id-validation"
title: "Validation Report: Name a Failing Pytest Test by Its Whole Node ID Implementation Plan"
date: "2026-12-30T01:30:27+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2026-12-29-PP-1112-name-a-failing-pytest-test-by-its-whole-node-id"
tags: ["ci-timing", "pytest", "build-system", "testing"]
last_updated: "2026-12-30T01:30:27+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Name a Failing Pytest Test by Its Whole Node ID

### Implementation Status

✓ Phase 1: Name the failing test from its progress line - Fully implemented
✓ Phase 2: Read pytest's progress lines through one reader - Fully implemented

### Automated Verification Results

✓ `mise run test:unit:tasks --filter 'runner_reports or failures'`: 221 passed
✓ `mise run test:unit:tasks` unfiltered: 13219 passed, 1 skipped
✓ `mise run build-system:check` exits 0

### Code Review Findings

#### Matches Plan:

- `first_failing_test` names the first test a progress line reports `FAILED`, in the serial, xdist and split forms
- `_pytest` and `_pytest_failing` read through one `_PytestReader`, and `_PYTEST_SHORT_SUMMARY_FAILURE` is gone
- The reader before the change and the reader after it were run side by side over all four pytest fixtures and four inline logs:
  - the old one cuts each spaced-hyphen node ID in a summary line at its first ` - `, and names nothing for the split form without a summary line;
  - the new one names each whole, including an ID holding several ` - ` before a message holding ` - `;
  - both build the same `RunnerReport` from every input, so Phase 2 changed no report
- Both new fixtures name the same pytest and pytest-xdist versions as the existing ones, and their summary lines carry a message holding ` - `
- Every pytest command in `tasks/test/unit.py` and `tasks/test/integration.py` passes `-v`, which the new signal depends on

#### Deviations from Plan:

- Two trimmed failure logs, `test-integration-deny.log` and `unmatched-pytest.log`, each gained the progress line their trimming had removed. The plan's search for summary-only inputs left out fixtures, so it did not foresee this; the plan's D2 records it. Both lines were compared with the jobs' full logs on GitHub, and match line 708 of job 129161486043 and line 2370 of job 155511337851
- The tests' constant is named `SPACED_HYPHEN_TEST`, not `SPACED`

#### Potential Issues:

- A log holding a summary line but no progress line names no failing test. The plan accepts this, because no pytest lane writes such a log

### Manual Testing Required:

None. The plan's two manual checks, the messages in the fixtures and the absence of comments that restate the code, were made by reading the diff.

### Recommendations:

None.
