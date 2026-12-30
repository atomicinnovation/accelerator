---
type: "pr-description"
id: "376"
title: "[PP-1112] Name a failing pytest test by its whole node ID in the CI timing tool"
date: "2026-12-30T01:41:30+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1112"
parent: "work-item:PP-1112"
relates_to: ["work-item:PP-1020"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/376"
pr_number: 376
tags: ["ci-timing", "pytest", "build-system", "testing"]
revision: "eccc15309402ec603562db16809e7c7f13e9ea97"
repository: "accelerator"
last_updated: "2026-12-30T02:08:31+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1112] Name a failing pytest test by its whole node ID in the CI timing tool

## Summary

When a pytest lane fails in CI, the CI timing tool recorded the failing test under a cut-off name if its node ID contained ` - `. For example, `test_syntax_beyond_the_feeds_subset_is_refused[1.2.3 - 1.4.0]` became `test_syntax_beyond_the_feeds_subset_is_refused[1.2.3`. The tool now names the test by its whole node ID, in serial and pytest-xdist runs alike. One limit remains: a serial test that writes past pytest's capture is named correctly only under the conditions given in the notes below.

## Changes

- **The failing test comes from its progress line.** The tool read pytest's summary line, `FAILED <node ID> - <message>`, where a ` - ` may belong to the node ID or precede the message. It now reads the `-v` progress line, where the outcome marks the end of the node ID and there is no message. All three forms of that line are read: serial, xdist, and the split form pytest leaves when a test writes past its capture. The split form is read correctly only under the conditions in the notes below.
- **One reader for pytest's output.** `_PytestReader` in `tasks/shared/ci_timing/runner_reports.py` now supplies both the lane's report and the failing test's name, in the shape the TAP reader already has. The report itself is unchanged.
- **Tests.** Two new captured fixtures, one serial and one under xdist, hold a failing test with ` - ` in both its node ID and its message. New tests cover a failure without a message, a summary line alone, which names no test, the split form, the first of several failures, and a whole failed job attributed to such a test. One more test, driven from `LANE_RUNNERS`, holds all fifteen lanes read as verbose pytest to running with `-v`.
- **Existing test data.** Two trimmed CI logs, `test-integration-deny.log` and `unmatched-pytest.log`, each regain the real progress line that trimming had removed. Two inline logs gain the progress line a `-v` run writes. What the tests expect of them has not changed.

The remaining files are the work item, research, plan, reviews and validation report.

## Context

- Work item: `meta/work/PP-1112-ci-timing-tool-cuts-a-failing-pytest-id-short-at-a-spaced.md`
- Plan: `meta/plans/2026-12-29-PP-1112-name-a-failing-pytest-test-by-its-whole-node-id.md`
- Validation: `meta/validations/2026-12-29-PP-1112-name-a-failing-pytest-test-by-its-whole-node-id-validation.md`

PP-1108, which moves `test:unit:tasks` onto pytest-xdist, relies on this reader naming xdist failures correctly.

## Testing

On this branch, with the review's changes:

- [x] `mise run fix && mise run check` exits 0, and `fix` changed nothing
- [x] `mise run test:unit:tasks`: 13249 passed, 1 skipped
- [x] The summary-line test fails when the reader falls back to the summary line, and the `-v` test fails for each of the fifteen lanes when its `-v` is removed

Before the rebase onto `main`, on the same reader code:

- [x] The bare `mise run` exits 0
- [x] The old and new readers were run side by side over all four pytest fixtures and four inline logs. The old one cut or missed the affected names, the new one gave each in full, and both built the same report every time
- [x] The two restored progress lines match the jobs' full logs on GitHub

## Notes for Reviewers

- **The reader now depends on `-v`.** A log with a summary line but no progress line names no failing test. Every pytest lane the tool reads runs with `-v`, and a test now holds them to it, so no lane is affected.
- **A serial test that writes past pytest's capture can still be misnamed or not named.** The split form is read correctly only when the output starts on a new line, ends with a newline, and holds no line shaped like a node ID (`x::y`) or like one of pytest's own outcome lines. The summary line would have named most such tests correctly, so this is a narrow regression, but no current test triggers it. Checking against the summary line would bring back the ambiguous signal this PR removes, so the limit is accepted and recorded in the plan's D1 and the work item.
- **Past records are not corrected.** Failures recorded before this change keep their cut-off names.
- **The Linear sync record is not in this PR.** `.accelerator/state/integrations/linear/last-sync.json` conflicts between any two PRs that change it, so a later PR updates it for all the open PRs together.
