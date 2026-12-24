---
type: "work-item"
id: "PP-1020"
external_id: "PP-1020"
aliases: ["draft-69g05w"]
title: "Build the CI timing tool"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "done"
kind: "story"
priority: "high"
parent: "work-item:PP-1014"
blocks: ["work-item:PP-1027", "work-item:PP-1043", "work-item:PP-1022", "work-item:PP-1021", "work-item:PP-1041", "work-item:PP-1024", "work-item:PP-1017", "work-item:PP-1028", "work-item:PP-1030", "work-item:PP-1034", "work-item:PP-1038", "work-item:PP-1040", "work-item:PP-1016", "work-item:PP-1031", "work-item:PP-1025", "work-item:PP-1018", "work-item:PP-1032", "work-item:PP-1026", "work-item:PP-1042", "work-item:PP-1023", "work-item:PP-1035", "work-item:PP-1019", "work-item:PP-1036", "work-item:PP-1046", "work-item:PP-1049", "work-item:PP-1051"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed", "work-item:PP-1029", "work-item:PP-1015", "work-item:PP-1039", "work-item:PP-1033"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "measurement", "github-api"]
last_updated: "2026-12-21T10:09:46+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
blocked_by: ["work-item:PP-1045"]
---
# PP-1020: Build the CI timing tool

**Kind**: Story
**Status**: Done
**Priority**: High
**Author**: Toby Clemson

## Summary

As a contributor, or an agent running the CI improvement loop, I want a
tool that turns a CI run into a record of where its time went and compares
sets of runs under the epic's decision rule, so that every CI change is
judged on measured figures rather than figures taken by hand.

The tool reads a workflow run through the GitHub API, offline and without
spending CI minutes, and records the per-run figures and comparisons the
PP-1014 targets, criteria and decisions are judged on. It leaves out
classifying full-suite against skipping runs, which PP-1018 adds; the
release estimate, which PP-1046 adds; and figures aggregated over
many runs, such as stage medians, which the loop items compute from its
records. It compares a baseline set of
runs with a candidate set within one OS and runner-size stratum, and checks
its own accuracy against the research's reference runs. It relies on
PP-1045, which makes every job report its CPU count and every lane
name each test it runs. The release estimate builds on it in PP-1046.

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
  comparisons mislead. PP-1045 makes every job report its CPU count
  and every lane name each test it runs.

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
  metadata, step timings and job logs through the GitHub API. It reads
  runs of any workflow in the repository, the `Main` workflow and PP-1015's
  experiment workflows alike, taking the job graph from that workflow's
  file at the run's commit.
- Saves what it fetched as the raw API responses and job logs, unmodified,
  in a directory per run, so that a run can be re-read, and its record
  rebuilt, with no network access and no API requests. The same reader
  builds records from copies saved in that layout by other means, such as
  PP-1029's preserved copies.
- Reports how many API requests each invocation made, so that agents stay
  within the epic's budget of 1,000 requests an hour.
- Costs no CI minutes: its commands run on a contributor's or an agent's
  machine and are not part of `check`, `default` or any workflow.
- Needs only read access to Actions and repository contents. It uses the
  same GitHub authentication as the `gh` CLI.

### What a record holds

- **Per job:** name, OS, runner labels, CPU count, queue time, execution
  time, conclusion, and each step with its name, its `run` command or
  `uses` action from the workflow file, and its execution time.
- **Per task:** the `Finished in` duration and outcome of every mise task,
  and the count of third-party crates it compiled, that is, the distinct
  crates named by its `Compiling` lines that lie outside the repository's
  Cargo workspace (`cli/`, the only one, as in the research's counts),
  counted once per job and task however many times each is compiled.
- **Per lane:** the identity of every test the lane executed and the count
  of tests executed. The attempts of a retried test are one test. A test's
  identity is its name within the lane, except in
  `test:unit:visualiser`, whose two feature-set passes PP-1045 makes
  identifiable in the output, where it is the pass and the name.
  `test:integration:fixture-size` is counted as one test named by its
  leaf, found through an explicit mapping from the leaf to its log prefix
  (`[build:cli:fixture-size]`).
- **Rust cache:** for every restore, the cache key, whether it matched in
  full, and whether the job saved the Rust cache.
- **Per failed job:** the step that failed, and within it the most
  specific failing task or test the log shows, with its cause matched
  against named signatures. A signature is an entry in a signatures file
  that declares one or more of a failing step's name, a failing task's name
  and a log-line pattern, and matches when all it declares hold; when
  several match, the first in the file is used. The first signatures are
  a rejected push to `main` (the line
  `! [rejected] HEAD -> main (fetch first)`) and a failed time-driven
  policy check (a failing `deny:check`, `test:integration:deny` or
  `docs:audit:check` task). A failure no signature matches is recorded
  as unmatched, with its last error lines. Adding a signature is an edit
  to the signatures file alone, so the epic's criteria that rest on further
  signatures, such as the research's recurring flakes, are met by adding
  entries later.
- **Critical paths**, derived from the job graph in the workflow file at
  the run's commit:
  - pull-request runs: the critical path to `CI passed`, summing execution
    times along jobs that run in sequence, and the wall time from the
    run's creation to `CI passed`
  - `main` runs: the critical path from the merge push to the published
    prerelease, by execution time, with the time queued for runners and
    the time held by the release lock (`accelerator-release`) reported
    separately, and the wall times from the run's creation to the gate's
    completion (the last of the jobs the prerelease job needs) and to the
    published prerelease
- **Qualification:** whether the run is a qualifying run under the epic's
  definition, and if not, every reason it fails. A macOS job with no
  reported CPU count is one such reason.
- A figure a run's logs do not carry, such as the CPU count of a job in a
  run made before PP-1045 merges, is recorded as not reported, with
  the reason, never as zero or omitted.

### What the tool relies on

- PP-1045 makes every job in `main.yml` and in the experiment
  workflows print the line `logical CPUs (psutil): <n>`, which the reader
  matches with `logical CPUs \(psutil\): (\d+)`, pinned by a workflow
  invariant. It also makes every lane name each test it executes once,
  under a name unique within the lane, with a single-check leaf counted as
  one test named by its leaf. It merges before this item, so the reader can
  rely on both for runs made after it.
- The tool reads the runs it is given by ID. Choosing which runs to read,
  such as the 8 qualifying runs either side of a merge or an experiment's
  arms, belongs to the caller: PP-1015's harness and ledger, and the loop
  items.

### Comparing runs

- Compares a baseline set of records with a candidate set within one
  stratum: one OS and one runner CPU count. A stratum selects jobs, not
  runs, since one run holds jobs on both OSes. A job is left out when it
  ran on the stratum's OS at another CPU count, did not complete, or has no
  reported CPU count; the comparison lists every left-out job, with its run
  and the reason.
- A critical path crosses both OSes, so a critical-path comparison names
  only a macOS CPU count: a run's critical path is admitted when every
  macOS job on it ran at that CPU count, and is otherwise listed as left
  out. Its ubuntu jobs are not filtered by CPU count.
- Qualification is not a filter by default, since experiment runs run only
  the jobs under test and never qualify. When asked, as the post-merge
  check asks, the comparison admits only qualifying runs and lists the
  rest as left out.
- Reports, for each job, task and lane in the stratum, the median, minimum
  and maximum of execution times, third-party crate compile counts and
  test counts. A task is identified by its job and its task name, since one
  task can run in several jobs.
- Applies the epic's decision rule to a figure under test, named when the
  comparison is run: a job, a task or a critical path. A run counts towards
  an arm when it contributes an admitted value of the figure under test.
  Its verdicts:
  - **too few runs:** an arm has fewer than 5 counted runs; nothing is
    judged, even if a regression is visible
  - **rejected:** a regression or a fallen lane test count, with every
    cause named
  - **accepted:** the candidate's median for the figure under test is
    below the baseline's minimum, and nothing rejects it
  - **within noise:** nothing rejects it, but the candidate's median is not
    below the baseline's minimum
- A job or a critical path regresses when the candidate's median is above
  the baseline's maximum. A per-task timing or a third-party crate compile
  count regresses when its median rises by more than 5%; a rise of exactly
  5% does not, and any rise from a median of zero does. A lane's test count
  falls when the candidate's lowest count for it is below the baseline's
  lowest, or the lane is absent from the candidate. Regressions are judged
  for every job, task and lane in the stratum, not only the figure under
  test; one with fewer than 5 values in either arm is reported as not
  judged rather than judged.
- The post-merge check reuses this comparison, with the 8 qualifying runs
  before the merge as the baseline and the next 8 as the candidate.
  Comparing a measured saving with its prediction, recording a shortfall,
  and applying gate-change test mappings belong to the experiment ledger
  (PP-1015) and the baseline inventory (PP-1027), not to this tool.

### Checking the tool's accuracy

- Holds a mapping that lists every figure in the research's "Reference
  runs" appendix, confirmed against the appendix in review, and gives each
  an identifier and either the tool output that reproduces it, with its
  run or job ID and expected value, or the reason it is left out. A tool
  output may be a record figure, or a median or sum of record figures,
  such as a step median over the 8 prereleases or the cli cross-compile
  tasks' total.
- Leaves out, by name and with a reason, only these appendix figures,
  which the tool does not produce: the "Batched" column and the median
  over the runs not batched, which depends on it; the prerelease-race
  window's 29 runs and their median; the `gh release` upload inside a
  step; and the window figures the appendix marks as not re-derivable. Any
  other figure left out fails the check.
- An accuracy check reads the reference runs, live or from preserved
  copies, and reports each figure against its expected value: durations
  within 5%; counts, cache keys, CPU counts and yes/no figures such as a
  full cache match exactly; and a range as its minimum and maximum, each
  within 5%.

## Acceptance Criteria

- [x] Given a completed `Main` workflow run ID, when the tool reads it,
      then it writes a versioned record holding every per-job, per-task,
      per-lane, cache, failure, critical-path and qualification figure
      listed under "What a record holds", with each figure the run's logs
      do not carry recorded as not reported, with the reason. Given run
      49881498629, made before PP-1045, then the CPU counts of
      its jobs that do not run `host:cpu-counts` are recorded as not
      reported, with the reason.
      *Evidence:* `test_record.py` and `test_reading.py` (every figure,
      `test_a_job_without_the_cpu_count_line_does_not_report_one`); live
      read of 49881498629: 24 jobs, 5 requests, only its integration jobs
      carry a CPU count, the rest "the job's log has no logical CPUs
      line", and every appendix crate count matches.
- [x] Given a `Main` run made after PP-1045 merges, then its record
      carries a CPU count for every job, and every
      lane's test count equals both the number of test identities it lists
      and the number of tests its test runner's summary reports as run,
      excluding skipped and ignored tests.
      *Evidence:* live read of PP-1045's run 50676436259/2 (7 requests):
      every job that ran carries a CPU count (macOS 3, ubuntu 4) and every
      lane's count equals its identities and its runner's (Vitest 2723,
      Playwright 355 and 225, `test:unit:visualiser` 741 and 739, nextest
      8847 and 8848, pytest 6880, TAP 118 and 39).
- [x] Given a fixture run of a workflow other than `Main`, then the tool
      reads it and derives its critical path from that workflow's file.
      *Evidence:* `test_reading.py::test_another_workflows_path_ends_at_its_last_job`,
      `test_job_graph.py::test_another_workflows_path_ends_at_the_job_that_completes_last`.
- [x] Given a run the tool has already read, when it rebuilds the record
      from its saved copy with the network unavailable, then the record is
      identical to the one built live and no API request is made.
      *Evidence:* `test_read_path.py::test_offline_rebuilds_the_same_record_with_no_request`,
      `test_measure.py::TestCiRunTask::test_an_offline_rebuild_writes_the_same_record_with_no_request`;
      live: 49881498629 and 45032281846/1 rebuilt offline with
      `GH_TOKEN=bogus` byte-identical, `API requests: 0`.
- [x] Given an invocation against a recorded transport, then the request
      count it reports equals the number of requests the transport
      received, and an offline rebuild reports 0.
      *Evidence:* `test_measure.py::TestCiRunTask::test_it_reports_the_requests_it_made`
      (asserts the printed count and the transport's), `test_transport.py`;
      live: a fresh read of 48501144593/1 made 28 requests and saved 28
      files.
- [x] Given the mapping of reference figures, when the accuracy check runs,
      then every appendix figure has a mapping or is one of the figures
      the Requirements allow to be left out, every duration is reproduced
      within 5%, every count exactly and every range at both ends, and the
      check fails naming any figure that misses, has no mapping, or is left
      out without being allowed to be.
      *Evidence:* `test_reference_figures.py`, `test_accuracy.py`
      (`TestTolerances`, `TestFailingFigures`); live cold check 599
      requests, 139/140 `ok` with one HTTP 502, then 140/140 on the live
      follow-up (20 requests); offline re-run 140/140, `API requests: 0`
      (confirmed again at completion).
- [x] Given fixture inputs, then the tool's figures match their expected
      values:
      - a workflow file with a known `needs` graph and job timings gives
        the expected execution-time critical path and the jobs on it
      - a fixture log for each test runner (pytest `-v`, nextest,
        `cargo test`, Playwright, Vitest, and TAP from `node --test`), each
        with a skipped test, gives the expected test identities and count
      - run 48501144593 gives a release-lock wait of 86.4 minutes and a
        runner queue time of 5.05 minutes, each within 5% and reported
        apart, whose sum is within 5% of the 91.5-minute total queue

      *Evidence:* `test_job_graph.py::TestCriticalPath`;
      `test_runner_reports.py` (one class per runner, fixtures each with
      a skipped test); `test_reading.py::TestAMainRun::test_the_prerelease_waited_on_the_previous_release`;
      live 48501144593/1: lock wait 5184 s (86.4 min), runner queue 303 s
      (5.05 min), sum 91.45 min, holder 149009682350.
- [x] Given the 7 November prerelease failures in the appendix, then each
      record attributes the failure to the step `Finalise prerelease`
      with the rejected-push signature. Given a fixture log of a job
      failed by each of `deny:check`, `test:integration:deny` and
      `docs:audit:check`, then its record names that task with the
      time-driven policy check signature. Given a failure no signature
      matches, then it is recorded as unmatched with its last error lines.
      Given a fixture log of a lane job failed by one test, then its
      record names that test. Given a signature added only to the
      signatures file, then a fixture failure it matches is attributed to
      it.
      *Evidence:* `test_failures.py` (`TestARejectedPush`,
      `test_a_time_driven_policy_check_is_matched_naming_its_task` over
      three real failed jobs, `TestAnUnmatchedFailure`,
      `TestSignaturesPassedToTheReader`); live: all 7 November prereleases
      attributed `Finalise prerelease`, `prerelease:finalise`,
      `rejected-push`.
- [x] Given a baseline set and a candidate set, when the tool compares
      them, then it reports each job's, task's and lane's figures within
      one OS and CPU-count stratum, lists the jobs it left out and why,
      and gives the decision rule's verdict. A fixture set exercises:
      - accepted with a job, a task and a critical path as the figure
        under test
      - within noise, including a candidate median equal to the
        baseline's minimum
      - a job regression; a per-task regression of more than 5%; a
        per-task rise of exactly 5% (no regression); a compile-count rise
        from zero (a regression); a fallen lane test count; a lane absent
        from the candidate; a critical path above the baseline's maximum
      - a task under test that would be accepted while another task in
        the stratum rises by more than 5%: rejected, naming that task
      - too few runs, including an arm of 4 runs that also shows a
        regression
      - a 5-CPU macOS job, an incomplete job and a job with no reported
        CPU count, each left out with its reason; a critical path with a
        5-CPU macOS job on it, left out
      - qualifying-only mode, listing each non-qualifying run as left out

      *Evidence:* `test_comparison.py` (`TestStratumSelection`,
      `TestTheVerdict`, `TestLaneCounts`, `TestTooFewRuns` with an arm of
      4 that regresses, `TestQualifyingOnly`); live: 8 macOS 3-CPU runs
      give integration median 30.66 min (appendix 30.7) and `within
      noise`, and the four 5-CPU runs' integration jobs are left out.
- [x] Given a fixture run, then the record lists every reason it does not
      qualify, and only those: a 5-CPU macOS job; a macOS job with no
      reported CPU count and nothing else wrong; a red result; a required
      job that did not complete; and all of these at once. Given a fixture
      run that is green and complete with every macOS job on 3 CPUs, then
      the record marks it qualifying. Given run 49686152022, its reasons
      include the 5-CPU macOS job; given run 49722960117, its reasons
      include the red result.
      *Evidence:* `test_qualification.py` (each reason alone, all at once,
      qualifying, and D83's missing required jobs); live: 49686152022
      lists its 5-CPU macOS integration job, 49722960117 its red result.
- [x] The tool's commands are absent from `check`, `default` and every
      workflow, and `mise run` exits 0.
      *Evidence:* `test_mise.py::test_no_measure_reaching_task_is_in_the_ci_mirror`,
      `test_workflows.py::test_no_workflow_reaches_a_ci_timing_task`; bare
      `mise run` exited 0 at validation, before and after its changes.

## Outcome

- Decisions taken while implementing: on the user's decision (option A,
  2026-12-20, D81), a run waiting only on an environment approval is read
  provisionally and refetched once it completes; a cold accuracy check's
  request bound is exactly 500 plus each provisional run's job-log
  requests and release-lock holder lookups (D82): 500 + 144 + 130 = 774,
  against which the cold check's 599 requests were judged.
- Fixed after validation (D83): a run missing a required job entirely no
  longer qualifies. Required jobs come from the gate's `needs`, listed or
  not, and each missing one is named as not completing.
- Outstanding follow-up, not an acceptance gate: once the six prereleases
  awaiting approval complete (about 4 to 15 January 2027), a cold
  `mise run measure:check-ci-accuracy` should confirm their provisional
  copies are replaced and the request count falls under 500 (about 468
  expected).

## Open Questions

- None.

## Dependencies

- Blocked by: PP-1045, the CPU-count and test-reporter changes.
- Blocks: PP-1027, PP-1043, PP-1022, PP-1021, PP-1041, PP-1024, PP-1017,
  PP-1028, PP-1030, PP-1034, PP-1038, PP-1040, PP-1016, PP-1031, PP-1025,
  PP-1018, PP-1032, PP-1026, PP-1042, PP-1023, PP-1035, PP-1019, PP-1036;
  PP-1046, the release estimate, which builds on this item's
  records and job-graph reading; PP-1049, the coverage check, which
  reads its records; and PP-1051, the baseline inventory model and
  generator, which builds the inventory from its records and comparison
  code.
- PP-1029: the saved-copy layout, raw API responses and job logs in a
  directory per run, is the contract between the two items, and PP-1029's
  refinement should adopt it. PP-1029 can archive in that layout before
  this tool exists, so archiving does not wait on it; PP-1029's criterion
  that the accuracy check runs on its copies is verified once this item's
  accuracy check lands.
- PP-1015: its experiment workflows are read by this tool and compared
  with its comparison; PP-1045 makes their jobs print the CPU-count
  line. The harness produces the labelled runs and the ledger; this tool
  computes the timings and applies the decision rule.
- PP-1018 extends this tool's record and comparison with the full-suite
  against skipping classification, which stage 3's criteria need.
- PP-1024 adds the recurring-flake signatures its attribution procedure
  needs to the signatures file, and its refinement should record this.
- PP-1039 changes the cache keys, so the Rust-cache figures are read from
  runs both before and after its change. Its references to PP-1020 adding
  CPU counts to every job now mean PP-1045, and its refinement should
  retarget them.
- PP-1033 fixes the rejected push at `Finalise prerelease`; the
  rejected-push signature is judged on the November runs before its fix.
- Timing risk: the accuracy check needs the reference runs' logs. The
  November prerelease failures' logs expire around mid-February 2027, so
  the check runs before then or against PP-1029's preserved copies.
- Access: a GitHub token that can read Actions and contents. The token the
  user provisions for the epic's agents covers it.

## Assumptions

- The GitHub jobs API keeps exposing created, started and completed times,
  runner labels and step timings for a job.
- `macos-latest` keeps assigning 3-CPU or 5-CPU runners, as the epic
  assumes.
- The `gh` CLI, pinned in `mise.toml`, keeps serving a run attempt's logs
  zip unchanged through `gh api`.
- A re-run attempt keeps listing a job carried over from an earlier attempt
  with the original `runner_name` and `started_at`, so the job it copies
  can be found in the every-attempt jobs listing.

## Technical Notes

- Commands, following the research: `measure:ci-run <run-id>` and
  `measure:compare-ci`, alongside the accuracy check, under the `measure`
  namespace that is already kept out of `check` and `default`.
- Reuse `timeline.py` for the stamped lines, task attribution, `Finished
  in` and cargo `Compiling` parsing, and `comparison.py`'s median and
  spread handling. The local record schema (`MeasuredBuild`, v1) is
  frozen, so the CI record is its own versioned schema.
- One `gh api` request returns a zip of every job's log for a run attempt.
  The pinned `gh` (2.89.0) has no `--allow-escape-sequences`, and the zip
  needs none; newer `gh` refuses only text responses holding escape
  sequences without it. `gh run view --log --job` also works, but its
  requests cannot be counted.
- A re-run attempt lists a job carried over from an earlier attempt as a
  new job, with the re-run's `run_attempt` and the original `runner_name`
  and `started_at` (earlier than its own `created_at`); its log is only in
  the zip of the attempt that ran it. `runs/{id}/jobs?filter=all` lists
  every attempt's jobs, so the tool finds each carried-over job's origin
  there, and records the log as not reported when there is no single
  match.
- A run whose only unfinished jobs are `waiting` on an environment
  approval, such as a prerelease's `Approve release`, is read rather than
  refused (the user's decision, 2026-12-20); every other unfinished run is
  still refused. GitHub serves a run's logs zip only once it completes, so
  each job that ran has its log fetched from `actions/jobs/{id}/logs`, a
  text response the pinned `gh` returns without
  `--allow-escape-sequences`. Each job awaiting approval, and the run's
  conclusion, are recorded as not reported, and the copy is marked as
  taken awaiting approval, so an online read refetches it once the run
  completes.
- Job queue time is a job's `started_at` less its `created_at`. For a job
  that ran in a concurrency group, such as `accelerator-release` (the
  release lock), the group is held until the previous holder's job
  completes; that is the job's lock wait, and the rest of its queue time is
  runner queue.
- The `host:cpu-counts` line the appendix used is `logical CPUs (psutil)`;
  its pattern is PP-1045's `tasks/shared/ci_log_contract.py`.
- A workspace crate's `Compiling` line names a path inside the checkout's
  `cli/` directory, so the third-party compile count needs no Cargo
  manifest.
- Each lane names its tests in its runner's own format: pytest `-v`,
  nextest and `cargo test` by default, TAP from `node --test` in the two
  design-automation lanes, and Playwright and Vitest through the reporters
  PP-1045 sets.

## Drafting Notes

- Kept the kind as story and the priority as high; every improvement but
  [1] and [2] waits on this item.
- Resolved the epic's refinement note: the item includes the accuracy
  check, and maps each reference figure to a tool output through a mapping
  the accuracy check reads. The release estimate, also named in that note,
  moved to PP-1046 so that it gates only the release items, and the
  CPU-count and reporter changes moved to PP-1045 so that they merge
  and are tracked first.
- Resolved the token question: the tool only reads, and the token the user
  provisions for the agents covers it, so no separate token is needed.
- Added saving fetched data and building records offline, so that the
  accuracy check can run on PP-1029's preserved copies and reading a run
  twice spends no API budget. The saved layout is raw API output so that
  PP-1029 need not wait for the tool.
- Put the epic's decision rule and qualifying-run classification in the
  tool, so that verdicts come from it rather than by hand, as the epic's
  "every figure comes from it" criterion requires. Classifying full-suite
  against skipping runs is left to PP-1018, since no suite skips yet.
- Made the decision rule judge a figure under test that the caller names,
  since an experiment targets one job, task or critical path, while
  regressions are judged across the whole stratum.
- Kept failure attribution with the core: the accuracy check covers the
  November prerelease failures, and the epic's flake and policy-check
  criteria read it from the same record.
- Made stratum selection work on jobs and kept qualification out of the
  default filter, since experiment runs run only the jobs under test.
- Kept raw logs and fetched data out of the repository; the records that
  must last, such as the baseline inventory and the preserved reference
  runs, are committed by PP-1027 and PP-1029.
- Defined the third-party crate figure as distinct crates per job and task,
  not `Compiling` lines, matching the appendix's 243 for
  `test:unit:visualiser`.
- Split run 48501144593's release-lock criterion into an 86.4-minute lock
  wait and a 5.05-minute runner queue, keeping their 91.45-minute sum as a
  cross-check against the old 91.5-minute figure within 5%.
- Added TAP from `node --test`, which the two design-automation lanes use,
  to the runner formats and the fixture criteria.
- Made the attempts of a retried test one test, and made a
  `test:unit:visualiser` test's identity its pass and name, relying on
  PP-1045 to make each feature-set pass identifiable in the output.
- Counted `test:integration:fixture-size` as one test named by its leaf,
  through an explicit mapping from the leaf to its log prefix
  `[build:cli:fixture-size]`.
- Aligned the technical notes with the plan: logs come from the run
  attempt's logs zip, whose request is countable; the release lock is
  treated as one case of a concurrency group's lock wait, so any job that
  ran in a group has its queue split; workspace crates are recognised by
  their `Compiling` path rather than by the Cargo manifests; and the
  CPU-count line is read through PP-1045's log-line contract. The
  acceptance criteria are unchanged.
- Corrected two assumptions while implementing the plan's first phase,
  against the live API. The pinned `gh` has no `--allow-escape-sequences`,
  and the logs zip needs none. A re-run attempt lists a carried-over job
  under its own `run_attempt` with its log only in the earlier attempt's
  zip (run 49856472226/2: 14 of 16 jobs that ran), so the saved copy gains
  the every-attempt jobs listing. The acceptance criteria are unchanged.
- Read runs waiting only on an environment approval, on the user's
  decision of 2026-12-20, after the accuracy check found six reference
  prereleases `waiting` on `Approve release` and so unreadable. Their
  waiting jobs are not reported, with the reason, and their copies are
  marked provisional and refetched once the runs complete. No tolerance
  changed and no figure was excluded; the acceptance criteria are
  unchanged.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
  (sections "Measurement and fast experiments", "Measurement and experiment
  approach" and "Appendix: Reference runs")
- Related: PP-1045, PP-1046, PP-1027, PP-1029, PP-1015, PP-1039,
  PP-1033
- Code: `tasks/shared/build_measurement/`, `.github/workflows/main.yml`
