---
type: "work-item"
id: "PP-1050"
external_id: "PP-1050"
aliases: ["draft-3an5ra"]
title: "Qualify a main run on its prerelease, not on its release approval"
date: "2026-12-21T09:07:17+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "bug"
priority: "high"
parent: "work-item:PP-1014"
blocks: ["work-item:PP-1027"]
relates_to: ["work-item:PP-1020", "work-item:PP-1045"]
tags: ["build-system", "ci", "measurement"]
last_updated: "2026-12-21T09:07:17+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1050: Qualify a main run on its prerelease, not on its release approval

**Kind**: Bug
**Status**: Draft
**Priority**: High
**Author**: Toby Clemson

## Summary

The CI timing tool judges a `main` run's qualification on the whole run's
conclusion, so every green `main` run waiting on the `Approve release`
environment approval is marked non-qualifying ("an environment approval is
still pending"), and it can never qualify. A `main` run should be judged
on the merge target the epic defines: the run with its prerelease, not
its release.

## Context

PP-1014 defines a qualifying run for the merge target as "a `main` run
with its prerelease". PP-1020 built `tasks/shared/ci_timing/`, whose
`qualification.py` derives a non-qualifying reason from the run's
conclusion. Since PP-1045 merged, every green `main` run sits `waiting` on
the `Approve release` job (environment `release`), with every job up to
and including `Create prerelease` green: for example runs 50686327383,
50708091811, 50710528049 and 50716900970. Such a run reads as
`AWAITING_APPROVAL` today; rejecting the approval, or GitHub failing it
after 30 days, turns the run red. Either way it never qualifies.

Approving releases is not an option: the user does not release from
these runs. So PP-1027 cannot gather the five qualifying `main` runs its
baseline needs, and the epic's merge-to-release criteria, judged over 8
qualifying merges, and its post-merge comparisons of the next 8
qualifying `main` runs can never be met.

PP-1020's D81 reads a run waiting only on an environment approval
provisionally, and re-fetches its copy once the run completes. A
re-fetched copy carries the run's final conclusion and the approval
job's outcome, so anything in a record derived from them can change
after the approval resolves.

## Requirements

Reproduction:

1. Read run 50686327383 (or any of the evidence runs) with the CI timing
   tool.
2. Inspect the record's `qualification`.

Expected: `qualifying: true`, with no reasons, because every job up to
and including the prerelease, and everything it needs, completed green on
3-CPU macOS runners.

Actual: `qualifying: false`, with the reason "an environment approval is
still pending".

The fix:

- A `main` run's qualification is judged on its **judged jobs**: the
  prerelease job and every job it needs, directly or transitively.
- The approval-gated jobs, `approve-release`, `release`, and the docs
  jobs that need `release` (`build-docs`, `deploy-docs`), are never
  judged: their conclusions, completion and CPU counts give no
  non-qualifying reason.
- Every other reason stays exactly as it is, applied to the judged jobs:
  a judged job that did not end green is a red result; a required job
  that did not complete; a macOS job off 3 CPUs or with no reported CPU
  count; no required-checks gate.
- A `main` run whose prerelease did not run, failed, or was skipped does
  not qualify.
- Pull-request qualification is unchanged.
- Records stay record-only and an offline rebuild from a saved copy stays
  byte-for-byte identical.

## Acceptance Criteria

- [ ] Given a green `main` run waiting on `Approve release` (such as
      50686327383), when the tool reads it, then its qualification is
      `qualifying: true` with no reasons.
- [ ] Given a `main` run whose prerelease job failed, was skipped or did
      not run, when the tool reads it, then it does not qualify, and the
      reason names the run's result as not green.
- [ ] Given a `main` run whose judged jobs are all green but whose
      `approve-release`, `release`, `build-docs` or `deploy-docs` job
      failed, was rejected, timed out, is waiting, or ran on a macOS
      runner off 3 CPUs, when the tool reads it, then it qualifies.
- [ ] Given a `main` run whose judged jobs are all green except one macOS
      job off 3 CPUs, or one required job that did not complete, then it
      does not qualify, with the same reason it gives today.
- [ ] Given the same `main` run read from its provisional copy (awaiting
      approval) and from its copy after the approval was rejected or
      timed out, then the two records' `qualification` and
      `critical_path` are equal.
- [ ] Given every pull-request run fixture in the existing tests, then
      its qualification is unchanged.
- [ ] Given the reference runs, when the accuracy check runs offline,
      then it reports 140/140 with `API requests: 0`.
- [ ] Given a saved copy of a `main` run, when its record is rebuilt
      offline, then it is byte-for-byte identical to the record built
      live.

## Dependencies

- Blocked by: none
- Blocks: PP-1027 (its five qualifying `main` runs), and through it the
  epic PP-1014's merge-to-release criteria and post-merge comparisons
  over 8 qualifying `main` runs

## Assumptions

- The job graph's prerelease job (`prerelease`, named `Create
  prerelease`) and its `needs` closure identify the judged jobs; a `main`
  run with no prerelease job in its workflow keeps today's whole-run
  judgement.
- Workflow-kind records (neither pull request nor `main`) keep today's
  qualification.

## Technical Notes

- `tasks/shared/ci_timing/qualification.py` — `_result_reason` judges
  the run's `conclusion`; `_reasons` iterates every job for CPU and
  required-job reasons. Both need to be scoped to the judged jobs for a
  `main` run.
- `tasks/shared/ci_timing/reading.py` calls `qualify(...)` with the run's
  conclusion and jobs.
- `tasks/shared/ci_timing/job_graph.py` already finds the prerelease
  (`JobGraph.prerelease()`) and its needs (`needs_of`) for the main
  critical path.
- `tasks/shared/ci_timing/record.py` — `NonQualifyingKind`,
  `CiRunRecord.provisional`.
- D81 (PP-1020 plan) re-fetches a provisional copy once the run
  completes.

## Drafting Notes

- Coordinator's decision (option A): judge a `main` run on its
  prerelease and everything it needs; ignore the approval-gated jobs.
  Rejected alternatives were approving releases (forbidden) and judging
  every job except `approve-release` alone (which would still fail on a
  rejected or timed-out approval through the run's conclusion).
- D81 interaction, decided here: the record's run-level `conclusion`
  field keeps reporting the run's actual conclusion, so the record schema
  does not change. Because qualification and the critical path depend
  only on the judged jobs, which have all finished before the approval
  waits, a re-fetch after the approval resolves can change only the
  run-level conclusion and the gated jobs' entries, never whether the run
  qualifies. PP-1027 keeps its baseline records stable by recording them
  from the copies it saved, which rebuild byte-for-byte offline; a later
  re-fetch is not part of its baseline.
- The red-result reason keeps its wording ("the run's result is not
  green"), now meaning the judged jobs' result for a `main` run, rather
  than adding a new reason kind.
- Priority high: it blocks PP-1027, which blocks every improvement.

## References

- Parent: PP-1014
- Related: PP-1020 (the CI timing tool; D81 and D83 in
  `meta/plans/2026-12-20-PP-1020-build-the-ci-timing-tool.md`), PP-1045
- Blocks: PP-1027
- Evidence runs: 50686327383, 50708091811, 50710528049, 50716900970
