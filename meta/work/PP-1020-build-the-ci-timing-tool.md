---
type: "work-item"
id: "PP-1020"
external_id: "PP-1020"
aliases: ["draft-69g05w"]
title: "Build the CI timing tool"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "story"
priority: "high"
parent: "work-item:PP-1014"
blocks: ["work-item:PP-1027", "work-item:PP-1043", "work-item:PP-1022", "work-item:PP-1021", "work-item:PP-1041", "work-item:PP-1024", "work-item:PP-1017", "work-item:PP-1028", "work-item:PP-1030", "work-item:PP-1034", "work-item:PP-1038", "work-item:PP-1040", "work-item:PP-1016", "work-item:PP-1031", "work-item:PP-1025", "work-item:PP-1018", "work-item:PP-1032", "work-item:PP-1026", "work-item:PP-1042", "work-item:PP-1023", "work-item:PP-1035", "work-item:PP-1019", "work-item:PP-1036"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed", "work-item:PP-1029", "work-item:PP-1015"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "measurement", "github-api"]
last_updated: "2026-12-20T16:15:21+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1020: Build the CI timing tool

**Kind**: Story
**Status**: Draft
**Priority**: High
**Author**: Toby Clemson

## Summary

As a contributor, or an agent running the CI improvement loop, I want a
tool that turns a CI run into a record of where its time went and compares
sets of runs under the epic's decision rule, so that every CI change is
judged on measured figures rather than figures taken by hand.

The tool reads a `Main` workflow run through the GitHub API, offline and
without spending CI minutes, and records the figures every PP-1014 target,
criterion and decision is judged on. It compares a baseline set of runs with
a candidate set within one OS and runner-size stratum. Its one workflow
change makes every job report its CPU count, so records can be stratified.

## Context

Child of PP-1014, group "Tooling and preconditions"; the research calls it
E0. It is built first: every improvement except the cargo cache fix [1]
(PP-1039) and the prerelease race fix [2] (PP-1033) waits on it, and the
baseline inventory (PP-1027) is recorded with it.

Today nothing in the repository pulls CI timings. PP-953 and the epic took
their figures by hand. The research found that the pieces largely exist:

- CI logs already carry mise's prefixed `[task] Finished in Ns` lines with
  ISO timestamps, which the local build-measurement parsers in
  `tasks/shared/build_measurement/timeline.py` read.
- `tasks/shared/build_measurement/comparison.py` already compares records
  by median and spread.
- The jobs API gives each job's created, started and completed times, its
  runner labels and its step timings.
- Only `test-unit` and `test-integration` run `host:cpu-counts` today, so
  only those jobs can be placed in a runner-size stratum. macOS runners
  come with 3 or 5 CPUs, and the split is bimodal, so unstratified
  comparisons mislead.

The research's "Reference runs" appendix lists the runs behind its headline
figures so that the tool can be checked against them. GitHub keeps a public
repository's logs for 90 days: the November prerelease failures' logs
expire around mid-February 2027 and the December runs' around early to
mid-March 2027. PP-1029 preserves them before then.

The epic's definitions bind this tool: execution time excludes queueing for
a runner and for the release lock; a lane is one `mise run test:*` leaf on
one OS; a qualifying run has every required job completed, every macOS job
on a 3-CPU runner, and a green result; and the decision rule sets when a
candidate is accepted and what counts as a regression.

## Requirements

### Reading a run

- Builds a record from a run ID, and optionally an attempt, reading job
  metadata, step timings and job logs through the GitHub API.
- Saves what it fetched, so that a run can be re-read, and its record
  rebuilt, with no network access and no API requests. The same reader
  builds records from the copies PP-1029 preserves.
- Reports how many API requests each invocation made, so that agents stay
  within the epic's budget of 1,000 requests an hour.
- Costs no CI minutes: its commands run on a contributor's or an agent's
  machine and are not part of `check`, `default` or any workflow.
- Needs only read access to Actions and repository contents. It uses the
  same GitHub authentication as the `gh` CLI.

### What a record holds

- **Per job:** name, OS, runner labels, CPU count, queue time, execution
  time, conclusion, and each step with its execution time.
- **Per task:** the `Finished in` duration and outcome of every mise task,
  and the count of third-party crates it compiled, that is, `Compiling`
  lines for crates outside the repository's own Cargo workspaces.
- **Per lane:** the identity of every test run and the count of tests run.
- **Rust cache:** for every restore, the cache key, whether it matched in
  full, and whether the job saved.
- **Per failed job:** the failing task or test, and its cause matched
  against named signatures. The first signatures are a rejected push to
  `main` (`! [rejected] HEAD -> main (fetch first)`) and a failed
  time-driven policy check (`deny:check`, `test:integration:deny`,
  `docs:audit:check`). A failure no signature matches is recorded as
  unmatched, with its last error lines. Adding a signature needs no change
  to the tool's logic.
- **Critical paths**, derived from the job graph in the workflow file at
  the run's commit:
  - pull-request runs: the critical path to `CI passed`, summing execution
    times along jobs that run in sequence, and the wall time from the
    run's creation to `CI passed`
  - `main` runs: the critical path from the merge push to the published
    prerelease, by execution time, with the time queued for runners and
    the time held by the release lock (`accelerator-release`) reported
    separately
- **Qualification:** whether the run is a qualifying run under the epic's
  definition, and if not, why.

### The workflow change

- Every job in `.github/workflows/main.yml` reports its CPU count in its
  log, in one form the tool reads. Jobs that set up the toolchain run
  `mise run host:cpu-counts`; the few that do not (`ci-passed`,
  `approve-release`, `deploy-docs`) print the same line without it.
- A workflow invariant in `tests/unit/tasks/test_workflows.py` fails if any
  job does not report its CPU count.
- This change merges before PP-1027 records the baseline inventory. It is
  the tool's only workflow change.

### Comparing runs

- Compares a baseline set of records with a candidate set within one
  stratum, one OS and runner CPU count, and lists runs it left out and
  why.
- Reports, for each job, task and lane in the stratum, the median, minimum
  and maximum of execution times, third-party crate compile counts and
  test counts.
- Applies the epic's decision rule and gives its verdict: accepted only
  when each arm has at least 5 runs in the stratum, the candidate's median
  is below the baseline's minimum, no lane's test count falls, and nothing
  regresses. A job regresses when the candidate's median is above the
  baseline's maximum; a per-task timing or a third-party crate compile
  count regresses when its median rises by more than 5%. With too few runs
  it says so rather than accept or reject.

### The release estimate

- Estimates the release time from approval to publication by summing,
  along the release job's critical path, the median execution time of each
  matching prerelease step over a given set of prerelease runs. A release
  step matches a prerelease step when both invoke the same task.
- Lists every release-only step with its allowance, read from a file in the
  repository in which each allowance cites its evidence, such as the
  measured time of the same command in another job. A release-only step
  with no allowance marks the estimate incomplete and is named; it is never
  counted as zero.

### Checking the tool's accuracy

- Holds a mapping from every figure in the research's "Reference runs"
  appendix to the tool output that reproduces it, with its run or job ID
  and expected value. The window figures the appendix marks as not
  re-derivable are left out.
- An accuracy check reads the reference runs, live or from preserved
  copies, and reports each figure against its expected value: durations
  within 5%, counts exact.

## Acceptance Criteria

- [ ] Given a completed `Main` workflow run ID, when the tool reads it,
      then it writes a versioned record holding every per-job, per-task,
      per-lane, cache, failure, critical-path and qualification figure
      listed under "What a record holds".
- [ ] Given a run the tool has already read, when it rebuilds the record
      from its saved copy with the network unavailable, then the record is
      identical to the one built live and no API request is made.
- [ ] Given any invocation, then it reports the number of GitHub API
      requests it made.
- [ ] Given the mapping of reference figures, when the accuracy check runs,
      then every figure in the "Reference runs" appendix other than the
      window figures has a mapping, every duration is reproduced within 5%
      and every count exactly, and the check fails naming any figure that
      misses or has no mapping.
- [ ] Given the 7 November prerelease failures in the appendix, then each
      record attributes the failure to `Finalise prerelease` with the
      rejected-push signature. Given a job failed by `deny:check`,
      `test:integration:deny` or `docs:audit:check`, then its record names
      that task with the time-driven policy check signature. Given a
      failure no signature matches, then it is recorded as unmatched with
      its last error lines.
- [ ] Given a baseline set and a candidate set, when the tool compares
      them, then it reports each job's, task's and lane's figures within
      one OS and CPU-count stratum, lists the runs it left out and why,
      and gives the decision rule's verdict; a fixture set exercises each
      outcome: accepted, within noise, a job regression, a per-task
      regression of more than 5%, a fallen lane test count, and too few
      runs.
- [ ] Given a set of prerelease runs and the release allowances file, when
      the tool estimates the release time, then it gives the sum along the
      release job's critical path, lists each release-only step with its
      allowance and cited evidence, and marks the estimate incomplete,
      naming the step, when an allowance is missing.
- [ ] Given `.github/workflows/main.yml`, then the workflow invariant fails
      when any job does not report its CPU count, and every job's record
      from a run after the change merges carries a CPU count.
- [ ] Given a run in which a macOS job ran on a 5-CPU runner, or a required
      job did not complete, then the record marks it not qualifying and
      gives the reason.
- [ ] The tool's commands are absent from `check`, `default` and every
      workflow, and `mise run` exits 0.

## Open Questions

- None.

## Dependencies

- Blocked by: none.
- Blocks: PP-1027, PP-1043, PP-1022, PP-1021, PP-1041, PP-1024, PP-1017,
  PP-1028, PP-1030, PP-1034, PP-1038, PP-1040, PP-1016, PP-1031, PP-1025,
  PP-1018, PP-1032, PP-1026, PP-1042, PP-1023, PP-1035, PP-1019, PP-1036.
- Related: PP-1029, which preserves the reference runs' logs that the
  accuracy check reads; PP-1015, whose experiments are judged with this
  tool's comparison.
- Timing risk: the accuracy check needs the reference runs' logs. The
  November prerelease failures' logs expire around mid-February 2027, so
  the check runs before then or against PP-1029's preserved copies.
- Access: a GitHub token that can read Actions and contents. The token the
  user provisions for the epic's agents covers it.

## Assumptions

- Every test lane names each test it runs in its CI log, or can be made to
  by a change to its task's reporter rather than to the workflow. If a
  lane needs a workflow change, such as an uploaded report, the epic's
  "one workflow change" no longer holds.
- The GitHub jobs API keeps exposing created, started and completed times,
  runner labels and step timings for a job.
- `macos-latest` keeps assigning 3-CPU or 5-CPU runners, as the epic
  assumes.

## Technical Notes

- Commands, following the research: `measure:ci-run <run-id>` and
  `measure:compare-ci`, alongside the release estimate and the accuracy
  check, under the `measure` namespace that is already kept out of `check`
  and `default`.
- Reuse `timeline.py` for the stamped lines, task attribution, `Finished
  in` and cargo `Compiling` parsing, and `comparison.py`'s median and
  spread handling. The local record schema (`MeasuredBuild`, v1) is
  frozen, so the CI record is its own versioned schema.
- `gh api …/jobs/{id}/logs` refuses output containing escape sequences;
  `gh run view --log --job` works.
- Job queue time is a job's `started_at` less its `created_at`. For a job
  in the `accelerator-release` concurrency group, the release lock is held
  until the previous holder's job completes; the rest of its queue time is
  runner queue.
- The `host:cpu-counts` line the appendix used is `logical CPUs (psutil)`.
- Workspace members for the third-party compile count come from the Cargo
  manifests at the run's commit.
- Playwright's default reporter on CI is `dot` and Vitest's default
  reporter does not name passing tests, so those lanes' identities need a
  reporter that names each test. pytest lanes run with `-v`, and nextest
  and `cargo test` name each test by default.

## Drafting Notes

- Kept the kind as story and the priority as high; every improvement but
  [1] and [2] waits on this item.
- Resolved the epic's refinement note: the item includes the release
  estimate and the accuracy check, and maps each reference figure to a
  tool output through a mapping the accuracy check reads.
- Resolved the token question: the tool only reads, and the token the user
  provisions for the agents covers it, so no separate token is needed.
- Added saving fetched data and building records offline, so that the
  accuracy check can run on PP-1029's preserved copies and reading a run
  twice spends no API budget.
- Put the epic's decision rule and qualifying-run classification in the
  tool, so that verdicts come from it rather than by hand, as the epic's
  "every figure comes from it" criterion requires. Classifying full-suite
  against skipping runs is left to PP-1018, since no suite skips yet.
- Decided that jobs without the toolchain report their CPU count with a
  plain shell step, and that a workflow invariant pins that every job
  reports it.
- Decided that lanes whose reporter does not name each test change their
  task's reporter rather than the workflow, keeping the epic's single
  workflow change.
- Kept raw logs and fetched data out of the repository; the records that
  must last, such as the baseline inventory and the preserved reference
  runs, are committed by PP-1027 and PP-1029.
- Release-only step allowances live in a file in the repository with cited
  evidence, and a missing allowance makes the estimate incomplete rather
  than silently low.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
  (sections "Measurement and fast experiments", "Measurement and experiment
  approach" and "Appendix: Reference runs")
- Related: PP-1027, PP-1029, PP-1015
- Code: `tasks/shared/build_measurement/`, `tasks/host.py`,
  `.github/workflows/main.yml`, `tests/unit/tasks/test_workflows.py`
