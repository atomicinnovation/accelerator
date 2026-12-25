---
type: "work-item"
id: "PP-1071"
external_id: "PP-1071"
aliases: ["draft-2nxrgt"]
title: "Tidy the release estimate's structural seams"
date: "2026-12-24T18:23:14+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "task"
priority: "low"
parent: "work-item:PP-1014"
relates_to: ["work-item:PP-1046"]
tags: ["build-system", "ci", "measurement"]
last_updated: "2026-12-24T18:23:14+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1071: Tidy the release estimate's structural seams

**Kind**: Task
**Status**: Draft
**Priority**: Low
**Author**: Toby Clemson

## Summary

The first review of PR #340 (PP-1046's `measure:estimate-release`) raised
structural findings that were deferred rather than folded into the PR. None
changes an estimate's figure; each makes the estimate harder to reuse from
another caller, such as PP-1036's merge-to-release loop, or leaves one idea
spelled two ways.

## Context

PR #340's review response fixed the contained findings: a citation now
holds only for a green job, a condition skip counts only under each run's
own `if:`, the headline counts over one step set, allowances print their
`why`, the aim is a ceiling, and the strict TOML table reader is shared
with the calibration file. These items were deferred because each crosses
modules or touches readers outside the estimate.

## Requirements

- Read "which tasks does this step run" one way. Today
  `step_identity._tasks_run` (new lines and `&&` only, flags kept),
  `baseline_inventory`'s shlex reader and the workflow fence's
  `tasks_named_by_step` each split a step's commands differently (`;`,
  `|`, `||`, line continuations, flags).
- Expose `runs_cited_by(allowances)` beside `load_release_step_allowances`,
  and have `resolved_allowance` give `CitedRunUnavailable` for a cited run
  missing from `cited_runs` rather than raising `KeyError`.
- Rename `allowed_steps` in `estimate_release` to say it holds every
  release-only identity, allowance or not.
- State the "`None` means incomplete" contract of the step sources with a
  small `Protocol` rather than matching property names.
- Offer an acceptance stanza beside the citation stanza for a missing
  allowance.
- Stop calling `_job_keyed(workflow, APPROVE_RELEASE_JOB_KEY)` only for its
  raise in `ReleasePath.of`.
- Parse a workflow file's YAML once in `read_workflow_file`.
- Finish moving `accuracy._job`'s by-id lookup into `record_lookup`, with a
  message that does not read "jobs named 123".
- Name one idea once: `UnreadableRun` and `baseline_coverage`'s `UnreadRun`
  with their two read helpers; `NoRunsNamedError`'s home in
  `baseline_coverage/errors.py` against the command's other refusals in
  `ci_timing/errors.py`; `_STEP_DID_NOT_RUN` in both
  `prerelease_step_times.py` and `baseline_inventory.py`.

## Acceptance Criteria

- [ ] Given a workflow step whose `run` uses `;`, `||` or a line
      continuation between `mise run` invocations, when the estimate and the
      workflow fence each read its tasks, then both name the same tasks.
- [ ] Given allowances citing a run that `cited_runs` does not hold, when
      the estimate resolves them, then the step's check is
      `CitedRunUnavailable` and nothing raises.
- [ ] Given a release-only step with no allowance, when the report lists it,
      then it offers both a citation and an acceptance stanza, and each
      loads back through `load_release_step_allowances` to that step.
- [ ] Given the code after the change, when searched, then
      `NotReported(reason=NotReportedReason.STEP_DID_NOT_RUN)` is defined
      once, one type names an unreadable run, and `NoRunsNamedError` lives in
      `ci_timing/errors.py`.
- [ ] `mise run measure:estimate-release` over the saved PP-1046 copies
      prints the same figures before and after.

## Dependencies

- Blocked by: PP-1046 (PR #340) merging.

## Assumptions

- The three task readers can share one parser without changing which
  workflow steps the fence refuses; if not, the fence's reading wins and the
  estimate follows it.

## Drafting Notes

- Grouped as one low-priority task, because each item is small and none
  changes a figure the epic reads.

## References

- Review: `meta/reviews/prs/340-review-1.md`
- Plan: `meta/plans/2026-12-24-PP-1046-estimate-the-release-time-from-prerelease-runs.md`
- Related: PP-1046, PP-1065
