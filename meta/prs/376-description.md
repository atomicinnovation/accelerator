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
revision: "7852b06ae176f84c2ba650703e817bf62e386394"
repository: "accelerator"
last_updated: "2026-12-30T01:41:30+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1112] Name a failing pytest test by its whole node ID in the CI timing tool

## Summary

When a pytest lane fails in CI, the CI timing tool recorded the failing test under a cut-off name if its node ID contained ` - `. For example, `test_syntax_beyond_the_feeds_subset_is_refused[1.2.3 - 1.4.0]` became `test_syntax_beyond_the_feeds_subset_is_refused[1.2.3`. The tool now names the test by its whole node ID, in serial and pytest-xdist runs alike.

## Changes

- **The failing test comes from its progress line.** The tool read pytest's summary line, `FAILED <node ID> - <message>`, where a ` - ` may belong to the node ID or precede the message. It now reads the `-v` progress line, where the outcome marks the end of the node ID and there is no message. All three forms of that line are covered: serial, xdist, and the split form pytest leaves when a test writes past its capture.
- **One reader for pytest's output.** `_PytestReader` in `tasks/shared/ci_timing/runner_reports.py` now supplies both the lane's report and the failing test's name, in the shape the TAP reader already has. The report itself is unchanged.
- **Tests.** Two new captured fixtures, one serial and one under xdist, hold a failing test with ` - ` in both its node ID and its message. New tests cover a summary line without a message, the split form, the first of several failures, and a whole failed job attributed to such a test.
- **Existing test data.** Two trimmed CI logs, `test-integration-deny.log` and `unmatched-pytest.log`, each regain the real progress line that trimming had removed. Two inline logs gain the progress line a `-v` run writes. What the tests expect of them has not changed.

The remaining files are the work item, research, plan, reviews and validation report.

## Context

- Work item: `meta/work/PP-1112-ci-timing-tool-cuts-a-failing-pytest-id-short-at-a-spaced.md`
- Plan: `meta/plans/2026-12-29-PP-1112-name-a-failing-pytest-test-by-its-whole-node-id.md`
- Validation: `meta/validations/2026-12-29-PP-1112-name-a-failing-pytest-test-by-its-whole-node-id-validation.md`

PP-1108, which moves `test:unit:tasks` onto pytest-xdist, relies on this reader naming xdist failures correctly.

## Testing

On the branch rebased onto `main`:

- [x] `mise run fix && mise run check` exits 0, and `fix` changed nothing
- [x] `mise run test:unit:tasks --filter 'runner_reports or failures'`: 221 passed

On the same code before the rebase:

- [x] The bare `mise run` exits 0
- [x] `mise run test:unit:tasks`: 13219 passed, 1 skipped
- [x] The old and new readers were run side by side over all four pytest fixtures and four inline logs. The old one cut or missed the affected names, the new one gave each in full, and both built the same report every time
- [x] The two restored progress lines match the jobs' full logs on GitHub

## Notes for Reviewers

- **The reader now depends on `-v`.** A log with a summary line but no progress line names no failing test. Every pytest lane the tool reads runs with `-v`, so no lane is affected.
- **Past records are not corrected.** Failures recorded before this change keep their cut-off names.
- **The Linear sync record is not in this PR.** `.accelerator/state/integrations/linear/last-sync.json` conflicts between any two PRs that change it, so a later PR updates it for all the open PRs together.
