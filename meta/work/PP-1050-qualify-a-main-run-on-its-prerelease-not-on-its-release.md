---
type: "work-item"
id: "PP-1050"
external_id: "PP-1050"
aliases: ["draft-3an5ra"]
title: "Qualify a main run on its prerelease, not on its release approval"
date: "2026-12-21T09:07:17+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "done"
kind: "bug"
priority: "high"
parent: "work-item:PP-1014"
blocks: ["work-item:PP-1027"]
relates_to: ["work-item:PP-1020", "work-item:PP-1045", "work-item:PP-1019", "work-item:PP-1023", "work-item:PP-1026", "work-item:PP-1033", "work-item:PP-1035", "work-item:PP-1036", "work-item:PP-1046"]
tags: ["build-system", "ci", "measurement"]
last_updated: "2026-12-21T09:17:13+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1050: Qualify a main run on its prerelease, not on its release approval

**Kind**: Bug
**Status**: Done
**Priority**: High
**Author**: Toby Clemson

## Summary

The CI timing tool judges a `main` run's qualification on the whole run's
conclusion. Every `main` run whose prerelease and the jobs it needs
succeeded, and which then waits on the `Approve release` environment
approval, is therefore marked non-qualifying ("an environment
approval is still pending"), and it can never qualify. A `main` run should
be judged on the merge target the epic defines, "a `main` run with its
prerelease": on its prerelease and the jobs the prerelease needs, not on
its release.

## Context

PP-1014 defines a qualifying run as one "whose required jobs all
completed, whose macOS jobs all ran on 3-CPU runners, and which ended
green", and for the merge target as "a `main` run with its prerelease".
PP-1020 built `tasks/shared/ci_timing/`, whose `qualification.py` derives
a non-qualifying reason from the run's conclusion and from every job in
the run.

Since PP-1045 merged, every green `main` run sits `waiting` on the
`Approve release` job (environment `release`), with `Create prerelease`
and every job it needs green: for example runs 50686327383, 50708091811,
50710528049 and 50716900970. Such a run's conclusion reads as awaiting
approval today. Rejecting the approval, or GitHub failing it after 30
days, turns the run red. Either way it never qualifies.

Approving releases is not an option: the user does not release from
these runs. So PP-1027 cannot gather the qualifying `main` runs its
baseline inventory is recorded from, and the epic's merge-to-release
criteria over 8 qualifying merges, and its post-merge comparisons of the
next 8 qualifying `main` runs, can never be met.

PP-1020's D81 ("a run waiting only on an environment approval is read,
provisionally") saves a copy of such a run, the files the tool reads a
record from. An online read of that copy (one that may make requests;
an offline read makes none) fetches the attempt again
and, once the run has completed, replaces the copy whole. The replacement
carries the run's final conclusion and the gated jobs' outcomes, so
anything in a record derived from them can change after the approval
resolves.

## Requirements

Reproduction:

1. While run 50686327383 (or any evidence run) still awaits approval,
   read it with `mise run measure:ci-run`, which saves its provisional
   copy under `.accelerator-measure/ci/`.
2. Preserve that copy: copy its run directory into a copies root of its
   own, which the tool never writes to.
3. Read it with `--offline --copies <that root>` and inspect the
   record's `qualification`.

Expected: `qualifying: true`, with no reasons, because the prerelease and
every job it needs completed green, with each macOS job among them on a
3-CPU runner.

Actual: `qualifying: false`, with the reason "an environment approval is
still pending".

Terms:

- A **`main` run** is a `push` run whose workflow defines a `prerelease`
  job, whether or not that job appears in the run's job listing.
- Its **judged jobs** are the `prerelease` job and every job it needs,
  directly or transitively, by the workflow's `needs`, together with every
  job the required-checks gate (`CI passed`) needs. In `main.yml` today
  the gate's needs all sit inside the prerelease's closure, so they add
  no job.
- Every other job of a `main` run is **unjudged**. In `main.yml` today
  these are the approval-gated jobs (`approve-release`, `release`, and
  `build-docs` and `deploy-docs`, which need `release`) and the two jobs
  the prerelease does not need: `ci-passed` (`CI passed`) and both lanes
  of `check-measure-harness`, macOS included.
- In `main.yml` today the judged jobs are `prerelease`, every job it
  lists in `needs`, and `smoke-runtime`'s own need `assemble-runtime`.
  The `macos-15-intel` leg of `smoke-runtime` is read as Intel macOS,
  which the 3-CPU rule does not cover, today as after this fix.
- A judged job is **green** when its conclusion is `success`. Any other
  conclusion, including `skipped`, or a judged job missing from the run's
  job listing, is not green.

The fix, for a `main` run:

- The run-level result reason ("the run's result is not green") is given
  when any judged job is not green, in place of judging the run's
  conclusion. A `main` run therefore never gets the "an environment
  approval is still pending" reason, because no judged job waits on an
  approval.
- The macOS CPU reasons (off 3 CPUs, or no reported CPU count) are given
  only for judged jobs.
- Unjudged jobs give no result or CPU reason, whatever their
  conclusion or CPU count.
- The required-job reason ("a required job did not complete", including
  D83's required job missing from the listing) and the "no required-checks
  gate" reason are unchanged: they still range over the jobs the
  required-checks gate (`CI passed`) needs. Each of those is a judged
  job, so a required job that did not complete is also not green, and
  the run gets both reasons.
- The evidence runs' provisional copies are saved and preserved, as in
  the reproduction, before GitHub fails their approvals, and before any
  other work on this item, so the first criterion stays checkable.
- The fix is recorded as a new decision in the Decision Log of this
  item's plan, refining D81 for qualification, and D81's entry in the
  PP-1020 plan points to it.

Unchanged:

- A run that is not a `main` run (pull-request and other workflow
  records), and a `push` run whose workflow defines no `prerelease` job,
  keeps today's qualification.
- The main critical path, which already follows only the prerelease and
  its needs, must not change with the gated jobs' outcomes.
- The record schema: the run-level `conclusion` field keeps reporting the
  run's actual conclusion, and no reason kind is added or reworded.
- Records stay readable offline: a record rebuilt from a saved copy is
  byte-for-byte identical to the record built when the copy was taken.

## Acceptance Criteria

- [x] Given the preserved provisional copy of each evidence run (50686327383,
      50708091811, 50710528049, 50716900970), when the tool reads it
      offline from its preserved copies root, then its qualification is `qualifying: true` with no
      reasons.
      Evidence: all four read offline from `~/.local/share/accelerator/ci-copies/` give `{"qualifying": true, "reasons": []}`, `API requests: 0`, the `Provisional:` line, and the conclusion still "an environment approval is still pending"; `SHA256SUMS` verifies (129 files OK).
- [x] Given a `main` run whose prerelease failed, was skipped, or is
      missing from the job listing, whose required jobs all completed,
      and whose judged macOS jobs that ran all reported 3 CPUs, when the tool reads it, then its reasons are exactly
      ["the run's result is not green"].
      Evidence: `test_qualification.py::TestAMainRun::test_a_red_skipped_or_missing_prerelease_gives_only_the_red_result`.
- [x] Given a `main` run whose prerelease is green but one job it needs,
      directly or transitively, failed, was cancelled, was skipped, or
      is missing from the listing (such as `smoke-runtime`, which no
      required job covers), when the tool reads it, then it does not qualify, and its reasons
      include "the run's result is not green". The transitive case uses a
      workflow fixture in which that job is reachable only through
      another need, since every job in `main.yml`'s closure is also a
      direct need.
      Evidence: `test_a_judged_need_that_is_not_green_gives_the_red_result`; transitive case `test_a_failed_job_judged_only_through_another_need_gives_a_red_result`.
- [x] Given a `main` run whose judged jobs are all green and on 3-CPU
      macOS runners, but whose `approve-release`, `release`,
      `build-docs`, `deploy-docs`, `ci-passed` or `check-measure-harness`
      job failed, was rejected, timed out, is waiting, or ran on a macOS
      runner off 3 CPUs or with no reported CPU count, when the tool
      reads it, then it qualifies. Each listed job appears in at least
      one fixture, and the CPU outcomes use the macOS lane of
      `check-measure-harness`. One fixture per outcome otherwise suffices:
      since an unjudged job gives no reason whatever its conclusion, the
      exact conclusion GitHub reports for a rejection or timeout does
      not change the expected result.
      Evidence: `test_an_unjudged_job_gives_no_reason_whatever_its_outcome` (8 cases covering every listed job and the macOS `check-measure-harness` CPU outcomes).
- [x] Given a `main` run whose judged jobs are all green except that one
      judged macOS job ran off 3 CPUs, or reported no CPU count, when the
      tool reads it, then it does not qualify, with the same reason and
      job it gives today.
      Evidence: `test_a_judged_macos_job_off_three_cpus_gives_the_same_reason_as_today`.
- [x] Given a `main` run whose judged jobs are green except one required
      Linux job that was cancelled or is missing from the listing, and
      whose judged macOS jobs that ran all reported 3 CPUs, when the
      tool reads it, then its reasons are exactly ["the run's result is
      not green", "a required job did not complete" naming that job].
      Evidence: `test_an_incomplete_required_linux_job_gives_red_then_required_reason`.
- [x] Given a `main` run whose judged jobs are all green and on 3-CPU
      macOS runners, but whose workflow has no required-checks gate,
      when the tool reads it, then its reasons are exactly ["no
      required-checks gate"].
      Evidence: `test_a_main_run_with_no_gate_gives_only_the_gate_reason`.
- [x] Given a `push` run whose workflow defines no `prerelease` job and
      whose conclusion is not green, when the tool reads it, then it does
      not qualify, with the reason "the run's result is not green".
      Evidence: `test_a_push_run_with_no_prerelease_that_is_not_green_gives_red_result`.
- [x] Given one `main` run's provisional copy and fixture copies of it
      after the approval was rejected, timed out, or approved (with
      `release` then succeeding or failing), when the tool reads each,
      then every record's `qualification` and `critical_path` are equal,
      while each record's run-level `conclusion` reports that copy's own
      run conclusion.
      Evidence: `test_reading.py::TestAMainRunAwaitingItsReleaseApproval::test_the_approval_outcome_changes_neither_qualification_nor_main_path`.
- [x] Given every pull-request and workflow-kind run fixture in the
      existing tests, then its qualification is unchanged.
      Evidence: existing qualification tests pass unchanged; the golden `7` and `48501144593` records are unchanged since the base.
- [x] Given the reference runs, when the accuracy check runs offline,
      then it reports 140/140 with `API requests: 0`.
      Evidence: `measure:check-ci-accuracy -- --offline --copies .accelerator-measure/ci` reports 140/140, `API requests: 0` (validation report).
- [x] Given a saved copy of a `main` run read online by the fixed tool,
      when its record is rebuilt offline by the same tool, then it is
      byte-for-byte identical to the record built online.
      Evidence: `test_reading.py::test_an_online_read_of_a_main_run_rebuilds_byte_for_byte_offline`.

## Outstanding Follow-ups

- The full evidence copies of runs 50686327383, 50708091811, 50710528049
  and 50716900970 live only at `~/.local/share/accelerator/ci-copies/`
  on the operator's machine (only a trimmed golden copy of 50686327383 is
  committed) until PP-1029 adopts them. This is not an acceptance gate,
  but PP-1029 should adopt them before the approvals fail in January 2027.

## Dependencies

- Blocked by: none (PP-1020 and PP-1045 are done)
- Blocks: PP-1027, which records the baseline inventory from qualifying
  `main` runs, and through it the epic PP-1014's merge-to-release
  criteria and post-merge comparisons over 8 qualifying `main` runs
- Consumers: PP-1036 (the merge-to-release loop, judged over 8
  qualifying merges, including the epic's release estimate over them)
  reads `main`-run qualification as this item defines it. PP-1046's
  reference-run criterion deliberately does not filter by
  qualification, so PP-1046 is not blocked by this item.
- Coupled: any item that renames `prerelease` or changes what it needs,
  such as PP-1026, PP-1023, PP-1019, PP-1033, PP-1042, PP-1016 and
  PP-1030, which restructure the prerelease and release jobs. Renaming or splitting the `prerelease`
  job drops `main` runs to the whole-run fallback (today's judgement on
  the run's conclusion), where every run
  awaiting approval stops qualifying again; a job the prerelease newly
  needs becomes judged. PP-1035 stops re-running suites on `main`: a
  judged job it skips is not green, so every such run would stop
  qualifying. Each must keep a `prerelease` job whose needs closure is
  the merge target and runs green on `main`, or change qualification
  with it. A check added to `ci-passed` must also be added to
  `prerelease`: a unit test fails while the gate needs a job outside the
  prerelease's closure.
- External: GitHub fails a pending approval after 30 days, so the
  evidence runs can be read provisionally only until mid-to-late January
  2027. Their provisional copies must be saved before then and kept
  wherever PP-1029 keeps the reference runs, so they outlive the
  approvals as those runs outlive their logs.

## Assumptions

- The judged jobs come from the workflow file's `needs`, the same source
  the job graph uses for the main critical path, so a job missing from
  the run's listing is still judged.
- The epic's "ended green" is read, for the merge target, as "its
  prerelease and every job it needs ended green". The epic's definition
  already names the merge target as "a `main` run with its prerelease",
  so its wording needs no change.

## Technical Notes

- `tasks/shared/ci_timing/qualification.py`: `_result_reason` judges
  the run's `conclusion`, and `_reasons` checks every job for its CPU
  reason. For a `main` run both need to be scoped to the judged jobs;
  the required-job loop keeps ranging over every required job.
- `tasks/shared/ci_timing/reading.py`: `read_run` calls `qualify(...)`
  with the run's conclusion and jobs, and already builds the
  `JobGraph`.
- `tasks/shared/ci_timing/job_graph.py`: `JobGraph.prerelease()` and
  `needs_of` already find the prerelease and its direct needs for the
  main critical path. `critical_path_record` selects the main path by a
  similar test, but on the listed prerelease job rather than the
  workflow's.
- `tasks/shared/ci_timing/record.py`: `NonQualifyingKind`, and
  `CiRunRecord.provisional`.
- `tasks/shared/ci_timing/run_copy.py`: D81's re-fetch, which replaces a
  marked copy whole once its run completes.
- D83's required-job rule is left as it is.
- `Workflow.main_run_prerelease` decides whether a run is a `main` run
  for both qualification and `critical_path_record`; the critical path
  still needs the prerelease in the listing to report a main path, and a
  `main` run missing its prerelease never qualifies, whichever path its
  record reports.

## Drafting Notes

- Coordinator's decision: judge a `main` run on its prerelease and
  everything it needs; ignore the approval-gated jobs. Rejected
  alternatives were approving releases (forbidden) and judging every job
  except `approve-release` (which would still fail on a rejected or
  timed-out approval through the run's conclusion).
- Defining the judged jobs by the needs closure, rather than by
  excluding a named list, also leaves `ci-passed` and
  `check-measure-harness` unjudged on a `main` run. The macOS lane of
  `check-measure-harness` is the one CPU reason this drops. That job is
  `continue-on-error`, push-only and not on the merge target. `ci-passed`
  dropping out loses nothing, because every job it needs is judged.
- D81 interaction: qualification and the main critical path depend only
  on the judged jobs, which have all finished before the approval waits.
  A re-fetch after the approval resolves therefore changes only the
  run-level `conclusion` and the gated jobs' entries, never whether the
  run qualifies. An online read replaces a provisional copy once its run
  completes, so PP-1027 records its baseline from the copies it saved,
  read offline, which rebuild byte-for-byte.
- The red-result reason keeps its wording ("the run's result is not
  green"), now meaning the judged jobs' result for a `main` run, rather
  than adding a new reason kind.
- Priority high: it blocks PP-1027, which blocks every improvement.

## References

- Parent: PP-1014 (the qualifying-run definition; the ordering note for
  PP-1050)
- Related: PP-1020 (the CI timing tool; D81 and D83 in
  `meta/plans/2026-12-20-PP-1020-build-the-ci-timing-tool.md`), PP-1045
- Blocks: PP-1027
- Workflow: `.github/workflows/main.yml` (`prerelease`, `approve-release`,
  `release`, `build-docs`, `deploy-docs`, `ci-passed`,
  `check-measure-harness`)
- Evidence runs: 50686327383, 50708091811, 50710528049, 50716900970
