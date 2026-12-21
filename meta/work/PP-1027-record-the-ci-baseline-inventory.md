---
type: "work-item"
id: "PP-1027"
external_id: "PP-1027"
aliases: ["draft-bq6fn3"]
title: "Record the CI baseline inventory"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "task"
priority: "high"
parent: "work-item:PP-1014"
blocks: ["work-item:PP-1022", "work-item:PP-1021", "work-item:PP-1041", "work-item:PP-1024", "work-item:PP-1017", "work-item:PP-1028", "work-item:PP-1030", "work-item:PP-1038", "work-item:PP-1040", "work-item:PP-1016", "work-item:PP-1031", "work-item:PP-1025", "work-item:PP-1018", "work-item:PP-1032", "work-item:PP-1026", "work-item:PP-1042", "work-item:PP-1023", "work-item:PP-1035", "work-item:PP-1019", "work-item:PP-1036", "work-item:PP-1049"]
blocked_by: ["work-item:PP-1020", "work-item:PP-1045"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed", "work-item:PP-1015", "work-item:PP-1029", "work-item:PP-1039", "work-item:PP-1033", "work-item:PP-1034"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "measurement", "confidence"]
last_updated: "2026-12-21T09:34:11+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1027: Record the CI baseline inventory

**Kind**: Task
**Status**: Draft
**Priority**: High
**Author**: Toby Clemson

## Summary

Record, with the CI timing tool (PP-1020), the baseline inventory that the
PP-1014 epic judges coverage against. It holds every test in every lane by
identity, each with a stable reference per OS; every check every job runs,
with its platforms; the lanes each pipeline runs and each lane's test
count; and the per-job, per-task and critical-path figures of the pipeline
as it stands. It also lists the checks of the scheduled
`runtime-pin-guard.yml` workflow.

It is taken from named qualifying pull-request and `main` runs. Each run
is on a commit that contains PP-1045's merge. Each run attempt started
before the first merge of any improvement other than the epic's [1] (the cargo
cache fix, PP-1039) and [2] (the prerelease race fix, PP-1033).

It is committed under `meta/measurements/` as an index document and a
machine-readable inventory file, beside the operator's recorded choices
they are built from. A new operator-run `measure:` task regenerates both
offline through one shared inventory module. PP-1049's coverage check
reads the machine-readable file through the same module. The module
gives references and check keys one-line text forms, by which later
gate-change entries can name baseline tests and, once the ledger is
extended for them (see Dependencies), baseline checks.

## Context

Child of PP-1014, group "Tooling and preconditions". The epic's confidence
principles make the inventory the reference for coverage:

- A **lane** is one `mise run test:*` leaf on one OS. Per-lane test counts
  do not fall except through an approved gate change.
- Coverage is judged against the baseline inventory: every test and check
  by identity, with the platforms it runs on, and per-lane test counts,
  recorded from named pull-request and `main` runs before any improvement
  other than [1] and [2] merges.
- Each approved gate change records, in the experiment ledger (PP-1015's
  "Gate change" entry), which baseline tests its replacements cover, and
  lane counts are compared after applying those mappings. The evidence case
  for path-based skipping [16] (PP-1018) and the macOS subset on pull
  requests [19] (PP-1031) maps every baseline test to where it still runs.
- Unless an approved gate change removes it, every test macOS runs in the
  baseline still runs on macOS, on pull requests or on `main`.

A **pipeline** is one of the two kinds of run of the `Main` workflow:
pull-request runs and runs on a push to `main` (**`main` runs**). The
**operator** is the person recording the inventory, who runs the
`measure:` tasks.

A **qualifying run** is one the tool records as qualifying: every **judged job**
completed successfully and every macOS job in the run, judged or not, ran on a
3-CPU runner. For a pull-request run the judged jobs are `CI passed` and the
jobs it needs; for a `main` run they are the job that publishes the prerelease
and the jobs it needs, as PP-1050 makes the tool record them. PP-1050, which
blocks this item, makes the tool judge a `main` run that way, not on the release
approval, so PP-1049 can rely on the recorded qualification alone without
loosening it. A job outside that closure, such as the push-only
`check-measure-harness`, does not affect whether a run qualifies.

Terms from the epic: the **decision rule** (PP-1014, "Decision rule") is
the epic's rule for judging a candidate set of runs against a baseline
set, and an **arm** is one of those sets; a **stratum** is a group of
jobs whose figures are compared together, and the inventory has two:
ubuntu jobs, pooling the tool's ubuntu OS and CPU-count strata, which
the new task does, and macOS jobs on 3 CPUs (macOS jobs on 5 CPUs are
reported in a separate section that is not a stratum); the
**release-lock wait** is time a job
waits on the `accelerator-release` concurrency group, the release lock;
**PP-1045's contract** is that every job prints its CPU count and every
lane names each test it runs once, with the count its runner reports.

What makes the inventory possible now:

- PP-1045 merged in PR #314 (merge commit `2022045a`, 20 December 2026).
  Every job prints `logical CPUs (psutil): <n>`, and every lane names each
  test it runs once. On the first `main` run after it, `50686327383`, all
  24 completed jobs report a CPU count, and on all 44 lanes the tests
  named equal the distinct names and the runner's summary count. Earlier
  runs cannot serve: most jobs report no CPU count, and the Playwright and
  Vitest lanes name no passing tests, so the tool records their identities
  as not reported.
- PP-1020 (PR #319, merged) provides `measure:ci-run`, which saves a run's
  raw API responses and logs as a copy under
  `.accelerator-measure/ci/<run-id>/attempt-<n>/` and builds a versioned
  record from the copy alone; `measure:compare-ci`, which compares a
  baseline and a candidate set of runs within one OS and CPU-count stratum
  under the decision rule; and `measure:check-ci-accuracy`. A record holds,
  per job, its OS, runner labels, CPU count, queue and execution times,
  conclusion and steps; per mise task, its `Finished in` time, outcome and
  third-party crates; per lane, every test identity, the count and the
  runner's reported count; the Rust-cache state; the critical path; and
  the run's qualification with every reason it fails. PP-1020 leaves
  applying gate-change test mappings to the ledger and PP-1049's coverage
  check, and expects this item to commit the records that must last.
- PP-1050, which blocks this item, fixes the tool's `main`-run
  qualification, without which no green `main` run since PP-1045
  qualifies (see Open Questions).
- The cargo cache fix [1] (PP-1039) has merged, so the baseline reflects
  the fixed cache. The prerelease race fix [2] (PP-1033) may merge before
  or during the baseline window. Every other improvement child is blocked
  by this item, which is what keeps the baseline ahead of them.
- Copies live in a gitignored directory and GitHub keeps a public
  repository's logs for 90 days, so the committed inventory is the
  artefact that lasts.

## Requirements

### The runs

- Taken from runs of the `Main` workflow on commits that contain PP-1045's
  merge commit `2022045a`, whose attempt started before the first merge
  of any PP-1014 improvement other than [1] (PP-1039) and [2] (PP-1033),
  comparing the attempt's time with the time GitHub records for that
  improvement's pull-request merge. An attempt's **time** is when
  it started, which for a first attempt is its run's creation time; the
  window, the cut-off and every "latest" and "before" in this item
  compare attempts by it. The tooling,
  precondition and probe children (PP-1045, PP-1020, PP-1015, PP-1029,
  PP-1046, PP-1034, PP-1043, PP-1037, PP-1049, PP-1050) are not
  improvements. Nor are PP-1044, which verifies [1], and PP-1047, which
  fixes lanes that failed during concurrent builds and changes no gate;
  neither carries an improvement number in the epic. Nor is a fix to
  PP-1045's contract raised by this item.
- A pull-request run counts only when its branch contains no PP-1014
  improvement other than [1] and [2]. Experiment runs on `ci-experiment/`
  branches are not in the set.
- If a fix to PP-1045's contract merges for a break found in a lane
  source run (see "Lane source runs", below), only runs on commits
  containing that fix's merge commit are used, and the set, the baseline
  `main` run and every lane source run are chosen again from them. A fix
  for a break found only in another run does not reset the window.
- The **window** is this span: from the first run on a commit containing
  `2022045a`, or the latest such contract fix, to the first improvement
  merge. Bracketed numbers such as [1] are the epic's improvement
  numbers.
- At least 5 qualifying pull-request run attempts and at least 5
  qualifying `main` run attempts, each `main` run with its published
  prerelease. Five is the decision rule's smallest arm, so the inventory's
  spreads are of the grade the rule judges. In both pipelines a re-run
  attempt counts as its own run, as the tool treats it.
- Names every run by `<run-id>/<attempt>`, with its event, commit, pull
  request where it has one, date, qualification as the tool records it,
  and, for `main` runs, whether its commit contains PP-1033's merge.
- **The set** is every qualifying attempt, up to the cut-off, that these
  rules admit; the operator does not choose among them. Every other
  attempt read is left out.
- The **cut-off** is the time of the latest attempt in the set, recorded in the
  index with the time the operator listed the runs. Every attempt of every
  `Main` workflow run, of either pipeline, whose time falls from the first run
  on a commit containing `2022045a` up to the cut-off, as that listing showed
  them, is either in the set or listed as left out, with the tool's reasons or
  the window rule it breaks. The first improvement merge bounds which runs may
  be in the set; the cut-off bounds which runs must be accounted for. The index
  records the first improvement merge, or that none had merged by the cut-off,
  with the PP-1014 children it checked and when.
- For each pull-request run, the index records the evidence, accepted as
  the proxy for "its branch holds no improvement", that its pull
  request's title and body, its branch name and its commit messages name
  no PP-1014 child other than [1], [2] and the children listed above as
  not improvements. A child is named by a case-insensitive match on its
  `PP-` ID or its bracketed number in the epic; the evidence shows the
  patterns searched.
- Each run in the set records which runs of the epic's experiment, probe
  or harness work (PP-1043, PP-1015's harness, PP-1034) overlapped it,
  comparing each run's span from creation to its last job's completion, so
  that runner contention behind its queue figures is visible.
- The index lists every GitHub API read the operator made for the
  inventory, failed ones included: each `measure:ci-run` fetch with the
  `<run-id>/<attempt>` it fetched, and any other read, such as listing
  runs; each with its start and end times and its request count, as the
  tool's `API requests` line or GitHub's rate-limit use before and after
  reports it, so the hourly budget can be checked.
- The **baseline `main` run** is the latest `main` run in the set whose
  `check-measure-harness` job succeeded, and the **baseline commit** is
  its commit. Test identities are taken from that run, except for lanes
  it did not run (see "Lane source runs", below).
- The **`main` check source run** is the baseline `main` run, and the
  **pull-request check source run** is the latest pull-request run in the
  set. Each pipeline's jobs, steps, mise tasks and baseline checks are
  taken from its check source run; a check that other runs in the set
  ran and the check source run did not is listed with those runs.
  `main.yml` defines the `Main` workflow, which both pipelines run. Each
  pipeline's job list is the jobs its check source run ran, plus every
  other job `main.yml` holds at the baseline commit, listed as not run
  in that pipeline with the reason; a job the pull-request check source
  run ran that the file at the baseline commit does not hold is listed
  with that run.
- Work outside the epic that changes workflows or tasks may merge during
  the window. It is allowed: each lane's identities come from its one
  lane source run, which is named with its commit, and each run's lane
  counts carry that run's commit.

### What the inventory holds

- **Tests.** Every lane, from its lane source run (below), with every
  test it ran by identity, under the tool's identity rule: the attempts of a
  retried test are one test; a `test:unit:visualiser` test is its
  feature-set pass and its name; a single-check leaf, such as
  `test:integration:fixture-size`, is one test named by its leaf. Each
  test is one entry, keyed by its leaf and identity, listing the OSes it
  runs on. For each leaf run on more than one OS, the identities found on
  only one of them are listed.
- **References.** Each entry carries one stable reference per OS it runs
  on, made of its leaf, that OS and its identity, by which a ledger entry
  and a later coverage mapping name the test on that platform. A test run
  on ubuntu and macOS has two references under one entry. The run a
  reference was taken from is recorded beside it, not part of it, so a
  reference stays the same whichever run supplied it.
- **Reference text form.** Each reference has one stable, unambiguous
  text form that fits on one line and can be passed as a CLI argument,
  although identities may contain spaces, `>`, `›`, `/`, quotes,
  backslashes, tabs and newlines. Parsing a reference's text form gives
  back exactly its leaf, OS and identity. The plan chooses the encoding;
  the identity must be carried in an escaped or encoded form that parses
  back, and a digest may only be added to it, never replace it.
- **Lane counts.** Each lane's **baseline count** is its test count in
  its lane source run, which equals both the number of references it
  holds and the count its runner's summary reports as run. It belongs to
  the lane, by leaf and OS, and is shared by every pipeline that runs the
  lane. Each lane's count in every other run of the set is also listed,
  with that run's commit.
- **Lanes per pipeline.** Which lanes, by leaf and OS, pull-request runs
  and `main` runs each run, with any difference between the two listed.
  A lane that some of a pipeline's runs in the set ran and others did not
  is listed with the runs that ran it. Each lane is listed with its
  baseline count and its lane source run.
- **Lane source runs.** A lane's **lane source run** is the run its tests,
  references and baseline count come from, under the same identity rule:
  - the baseline `main` run, if it ran the lane;
  - otherwise, if another `main` run in the set ran the lane, the latest
    such run;
  - otherwise, for a **pull-request-only lane**, one that no `main` run in
    the set ran but a pull-request run did, the latest such pull-request
    run.
  Each lane source run other than the baseline `main` run is named by
  `<run-id>/<attempt>`, and the same contract break applies to it as to
  the baseline `main` run (see "Where and how"). Each reference records
  its run.
- **Checks.** Every job each pipeline runs, with its OS, its steps by the
  workflow command each runs (`run:` or `uses:`, as the tool records it)
  and the mise tasks it runs, so that a check that is not a test lane,
  such as a format, lint, type, licence, audit, architecture or
  attribution check or a prerelease artefact gate, is listed by identity
  and platform. A **baseline check** is keyed at PP-1049's unit: its OS
  and either a mise task that is not a `test:*` task, leaf or aggregate,
  as a record's job `tasks` names it, or, for a step that runs no mise
  task, the step's command as the record names it. A mise task is keyed
  by its name exactly as the record lists it, an aggregate task included.
  Each is listed once per key, with the
  pipelines and scheduled workflows, by file, it ran in, and the jobs
  that ran it, which are reported but are not part of its key. A
  pipeline is named by its event, pull request or push to `main`, and a
  scheduled workflow by its file. The push-only jobs of `main` runs are
  included. A job in
  `main.yml` at the baseline commit that no run in the set ran
  (`approve-release`, `release`, `build-docs`, `deploy-docs`) is listed
  from the workflow file, marked as not run, with the reason; a job
  awaiting approval when its run was fetched counts as not run, whatever
  happens to the approval later.
- **Scheduled checks.** The scheduled `runtime-pin-guard.yml` workflow is
  listed with every job, its OS, steps and mise tasks, and its baseline
  checks under the same key, from its latest run created before the
  baseline `main` run, named by `<run-id>/<attempt>` and read with the tool; any
  job or step of the workflow that run did not execute is listed from the
  workflow file, marked as not run, with the reason. So moving
  time-driven checks to a schedule (PP-1024) is judged against a complete
  list. A `workflow_dispatch` run of `runtime-pin-guard.yml` counts the
  same as a scheduled run of it.
- **Figures.** For each pipeline, over its runs in the set, the median, minimum
  and maximum of each job's queue and execution time and each task's
  `Finished in` time and third-party crate count, per stratum. Each pipeline
  also has a critical-path section, reported under the macOS 3-CPU heading
  because only runs with every macOS job on 3 CPUs are in the set; it is not
  part of any stratum's job spreads. It holds, as the tool records them: each
  run's critical path by job; and the median, minimum and maximum over the
  pipeline's runs in the set of execution along the path, runner queue,
  release-lock wait, and wall time to `CI passed` for pull-request runs or to
  the published prerelease for `main` runs. The critical path crosses OSes; its
  ubuntu jobs' path figures are reported in that section, while those jobs still
  count in the ubuntu stratum's per-job spreads. Each job's CPU count and
  Rust-cache restore and save state are listed per run.
- **macOS 5-CPU section.** A run with a macOS job on 5 CPUs does not
  qualify. It is
  listed among the runs left out, and its macOS jobs' figures, critical
  path and wall time are given in a separate macOS 5-CPU section, never
  mixed into a 3-CPU stratum.
- Every figure comes from the tool's records or its comparison code; none
  is transcribed by hand. A figure the tool records as not reported stays
  not reported, with its reason.

### Where and how

**The inventory** means the two committed files together; each fact it
holds lives in the file this section assigns it to, and a criterion
that names one file is checked in that file.

- Committed under `meta/measurements/`, next to the experiment ledger:
  the index document `PP-1014-baseline-inventory.md`, holding the runs,
  the baseline commit, the lanes and counts, the checks and the figures;
  and `PP-1014-baseline-inventory.json`, the machine-readable inventory
  that PP-1049's coverage check and coverage mappings read.
- `PP-1014-baseline-inventory.json` is a versioned document holding:
  - the baseline commit and the baseline `main` run, every run in the
    set by `<run-id>/<attempt>` with its event and commit, and the
    `runtime-pin-guard.yml` run;
  - every baseline test entry with its leaf, identity, OSes and
    references, each reference with the run it was taken from;
  - for each pipeline, each lane it runs, by leaf and OS, with its
    baseline count and the run that count is taken from, marking any
    lane only some of that pipeline's runs in the set ran;
  - each lane source run other than the baseline `main` run, with the
    lanes it supplies, and each pipeline's check source run;
  - every baseline check by its key, with the pipelines and scheduled
    workflows, by file, it ran in, the jobs that ran it, and, for a check
    only a job no run ran holds, a not-run marker with the reason.
- One shared model of the inventory, a module under
  `tasks/shared/ci_timing/` (for example `baseline_inventory.py`), defines
  the inventory, its references and check keys and their text forms,
  and writes and reads
  `PP-1014-baseline-inventory.json`. This item's generator writes the file
  through it and PP-1049's reader reads the file through it, so the two
  cannot drift.
- The shared inventory module and the new task, with their tests on
  fixture records, may merge before the inventory files, so that PP-1049
  can build against them; the inventory files merge once the runs are
  gathered.
- A new operator-run `measure:` task assembles both files, byte for byte,
  with no network access and no API request, from exactly these inputs:
  - the saved copies of every run the inventory names, the set, the runs
    left out and the `runtime-pin-guard.yml` run;
  - the operator's recorded choices, committed beside the inventory
    under `meta/measurements/`: every fact the index holds that no copy
    supplies. These are the runs in the set; the cut-off; the first
    improvement merge, or that none had merged, with the children
    checked and when; the log of API reads, failed ones included; each
    pull-request run's no-improvement evidence; the window rule each
    left-out run breaks; each PP-1045 contract fix with the run whose
    break caused it, and each bug raised for a break in another run;
    the experiment, probe or harness runs that overlapped each run in
    the set; and each run's ancestry, whether its commit contains
    `2022045a`, a PP-1045 contract fix or PP-1033's merge, as git showed
    it when recorded.
  The task checks each recorded ancestry against the repository's git
  history wherever the commit is present, and uses the recorded value
  where it is not, as for a deleted pull-request branch.
  The index records a digest of every copy, so a copy can be shown to be
  the one the inventory was built from.
  Like the rest of the namespace it is kept out of `check`, `default` and
  every workflow, and it is documented in `tasks/README.md` beside "CI
  timing", with its inputs, that it runs offline, and that after a
  change to `tasks/shared/ci_timing/` whoever holds the copies, the
  operator or PP-1029, reruns it to confirm the committed inventory
  still regenerates. Its name, the
  recorded choices' file name and format, and its internal design are
  for the plan; the recorded choices carry a format version like the
  inventory's.
- The index document holds everything the JSON file holds except the
  test entries and references, which it summarises per lane, and, beyond
  it: the cut-off and the first improvement merge, with the children
  checked; the runs that overlapped each run in the set; the runs left out
  with their reasons; each pull-request run's evidence; the log of API
  reads; the copy digests; each lane's count in every run of the set;
  the identities found on only one OS; the figures and the macOS 5-CPU
  section; each value the tool records as not reported, with its reason;
  and, for each `main` run, whether it contains PP-1033's merge.
- This item's reading of the runs stays within 1,000 GitHub API requests
  in any hour, the epic's budget, and costs no CI minutes, since the task
  only reads runs that already happened.
- Changes or removes no existing test, check, workflow or gate; the only
  tests it adds are the new task's and the shared module's.
- A lane whose identities the tool records as not reported, or whose
  count disagrees with its runner's summary, breaks PP-1045's contract.
  In a lane source run, the operator raises it as its own bug and adds
  that bug to this item's `blocked_by`, and it is fixed before the
  inventory is recorded, never recorded around. In any other run of the
  set, the lane's count is shown with the tool's reason and the bug the
  operator raises against PP-1045, which does not block recording, since
  that run supplies no identity.

### Out of scope

- Checking later runs' tests and non-test checks against the inventory
  and applying gate-change mappings to it, which PP-1049 owns.
- Recording gate changes, which each gate-change item does in the ledger.
- Preserving the raw saved copies past GitHub's log expiry, which
  PP-1029's preservation mechanism covers (see Dependencies).

## Acceptance Criteria

- [ ] Given the committed inventory, then it names at least 5 qualifying
      pull-request run attempts and at least 5 qualifying `main` run attempts,
      each `main` run with its published prerelease; each run is named with its
      event, commit, pull request where it has one, date and qualification, and
      its record marks it qualifying; every run is on a commit that contains
      `2022045a`, and, if a fix to PP-1045's contract has merged for a break
      found in a lane source run, that fix's merge commit, the index naming each
      such fix and the run whose break caused it; every run attempt started
      before the first merge of an improvement other than [1] and [2]; no run is
      on a `ci-experiment/` branch, and each pull-request run's pull request
      title and body, branch name and commit messages name no such improvement;
      each `main` run says whether its commit contains PP-1033's merge; each
      re-run attempt appears as its own `<run-id>/<attempt>`; each pull-request
      run has its no-improvement evidence recorded; and the baseline `main` run
      is the latest `main` run in the set whose `check-measure-harness` job
      succeeded.
- [ ] Given the index, then it records the cut-off, the first
      improvement merge or that none had merged, with the PP-1014
      children checked and when; for each run in the set, the
      experiment, probe or harness runs, by `<run-id>/<attempt>`, that
      overlapped it, or that none did; and for each pull-request run, the
      patterns its no-improvement evidence searched.
- [ ] Given every attempt of every `Main` workflow run whose time falls
      from the first run on a commit containing `2022045a` up to the
      cut-off the index records, as the listing taken at the recorded
      time showed them, then each is either in the set or listed as left out
      with the tool's reasons or the window rule it breaks; and a run with
      a 5-CPU macOS job is listed as left out.
- [ ] Given the baseline `main` run, then the inventory lists every lane
      with every test identity it ran; each lane's
      count equals both its number of references and its runner's reported
      count; and no lane's identities are recorded as not reported.
- [ ] Given a lane the baseline `main` run did not run, then the
      inventory names its lane source run, the latest `main` run in the
      set that ran it or, for a pull-request-only lane, the latest
      pull-request run in the set that ran it, and lists every test
      identity that run's lane ran, with a count equal to both its number
      of references and its runner's reported count; given no such lane
      of either kind, then the inventory says there is none.
- [ ] Given a test the baseline runs on both ubuntu and macOS, then it is
      one entry listing both OSes and carrying one reference per OS; given
      a lane on one OS only, such as `test:e2e:visualiser:docker`'s, then
      its entries list only that OS and carry one reference; every
      reference is unique across the inventory and has the run it was
      taken from recorded beside it; the number of references equals the
      sum of the lanes' baseline counts, every lane source run included;
      and for each leaf run on both OSes, the identities found on only one
      OS are listed.
- [ ] Given each lane and each run in the set, then the inventory lists
      the lane's count in that run with the run's commit, equal to the
      run's record, or the record's not-reported reason with the bug
      raised against PP-1045.
- [ ] Given `main.yml` at the baseline commit, then every job in it is
      listed: each job a run in the set ran with its OS, CPU count,
      Rust-cache restore and save state per run, steps and mise tasks, and
      each job no run ran marked as not run with the reason. The lanes each
      pipeline runs are listed by leaf and OS, with any difference between
      pull-request and `main` runs named, and any lane only some of a
      pipeline's runs ran listed with those runs.
- [ ] Given each pipeline's check source run, then the inventory names
      it, and every job, step and mise task it ran is listed; and every
      check other runs in the set ran and it did not is listed with those
      runs.
- [ ] Given the jobs listed, then each baseline check is listed once per
      key, its OS and either a mise task that is not a `test:*` task or,
      for a step that runs no mise task, the step's command, as the record
      names them; a check several jobs run appears once, with those jobs
      and the pipelines and scheduled workflows it ran in; no `test:*`
      task is listed as a check; and a check held only by a job no run ran is
      marked as not run with the reason.
- [ ] Given `runtime-pin-guard.yml`, then its latest run before the
      baseline `main` run, scheduled or `workflow_dispatch` alike, is
      named, read with the tool, and every job in it is listed with its OS,
      steps and mise tasks, and its checks under the same key, marked as
      running in `runtime-pin-guard.yml`; and every job or step of the
      workflow that run did not execute is listed as not run with the
      reason.
- [ ] Given the inventory's runs, then for each pipeline it reports, per
      stratum, the median, minimum and maximum of every job's queue and
      execution time and every task's `Finished in` time and third-party
      crate count, and in the macOS 3-CPU stratum the critical path, with
      runner queue and release-lock wait as separate figures, and the wall
      time to `CI passed` for pull-request runs and to the published
      prerelease for `main` runs; every value the tool records as not
      reported is shown with its reason; and every macOS job on 5 CPUs
      appears only in the macOS 5-CPU section, in no 3-CPU spread.
- [ ] Given the new task's tests, then on a fixture of records with
      every expected figure computed by hand, the task produces those
      figures: spreads grouped by pipeline and stratum, with ubuntu jobs
      of different CPU counts in one ubuntu stratum; each run's critical
      path by job; runner queue and release-lock wait as separate
      figures; wall times; the median of an even number of runs, by the
      tool's convention; not-reported values kept out of spreads; and
      5-CPU macOS jobs in the 5-CPU section and in no 3-CPU spread.
- [ ] Given each run left out for a 5-CPU macOS job, then the macOS
      5-CPU section gives its macOS jobs' figures, its critical path and
      its wall time, each equal to its record.
- [ ] Given each check source run, then the index records, for every
      step it executed, the mise tasks the step is attributed to and the
      command key it produced, if any; a step is attributed to a task
      only when its recorded command invokes `mise run` with that task
      and the task is in its job's `tasks`, and any other command in the
      step keys a check of its own; so every step appears either as a
      command-keyed check or under its job's mise tasks, as
      the new task's tests show on a fixture holding a step that runs no
      mise task, one that runs a task that is not `test:*`, one that
      runs only `test:*` tasks and one that runs a task and another
      command; and no `test:*` task, leaf or aggregate,
      is a baseline check.
- [ ] Given `PP-1014-baseline-inventory.json`, then a program reads,
      through the shared inventory module, its format version; the
      baseline commit, the baseline `main` run, every run in the set with
      its event and commit, and the `runtime-pin-guard.yml` run; and every
      test entry's leaf, identity, OSes and references with each
      reference's run; and each lane's test entries equal the identities
      in the record of its lane source run.
- [ ] Given `PP-1014-baseline-inventory.json`, then a program reads, for
      each pipeline and OS, every lane that pipeline runs, with its
      baseline count and the run that count is taken from, and any lane
      only some of its runs ran; and each count equals the lane's number of
      references taken from that run.
- [ ] Given `PP-1014-baseline-inventory.json`, then a program reads each
      lane source run other than the baseline `main` run with the lanes it
      supplies, each pipeline's check source run, and every
      baseline check's OS, mise task or step command, pipelines and
      scheduled workflows, jobs, and any not-run marker with its reason.
- [ ] Given both committed files, then every run, baseline commit, lane
      with its baseline count, lane source run, check source run and
      baseline check
      in the JSON file appears with the same values in the index document,
      as the new task's tests show by rendering the index from the same
      inventory.
- [ ] Given every reference in `PP-1014-baseline-inventory.json`, then its
      text form, as the shared inventory module renders it, holds no line
      break, is unique across the inventory, and parses back through that
      module to exactly the same leaf, OS and identity; the module's tests
      show the same round trip for identities holding spaces, `>`, `›`,
      `/`, single and double quotes, backslashes, tabs, newlines, the
      encoding's own separator and escape characters, and leading or
      trailing spaces; a test passes a text form on a subprocess's
      command line to the module's parser and gets the same reference;
      and a test fixes the text forms of a few references literally, so
      that a change to the encoding fails it.
- [ ] Given every baseline check key in `PP-1014-baseline-inventory.json`,
      then its text form, as the shared inventory module renders it, holds
      no line break, is unique across the inventory and parses back to
      exactly the same OS and mise task or step command; and the module's
      tests show the round trip for multi-line `run:` commands holding
      quotes, backslashes and tabs.
- [ ] Given the new `measure:` task, then it writes
      `PP-1014-baseline-inventory.json` through the shared inventory module
      under `tasks/shared/ci_timing/`, and that module reads the committed
      file back to an inventory equal to the one written.
- [ ] Given the index, then it records a copy digest for every run the
      inventory names, in the set, left out or the `runtime-pin-guard.yml`
      run, and the operator's recorded choices are committed beside it.
- [ ] Given a clean checkout, with its git history and the committed
      operator's choices, whether or not every pull-request commit is in
      that history, and copies of every run the inventory names
      whose digests equal those the index records, from the operator, from
      PP-1029's preservation, or fetched again with `measure:ci-run`
      within GitHub's log retention, when the documented `measure:` task
      runs with no network access, then it reproduces both committed files
      byte for byte and reports `API requests: 0`. A fetched copy whose
      digest differs, as when a release approval has since resolved, is
      inconclusive, not a failure; so for `main` runs this criterion is
      verified with the operator's or PP-1029's copies.
- [ ] Given the API reads the index lists, failed ones included, each
      with its start and end times and request count, then there is a
      `measure:ci-run` fetch naming every run whose copy digest the index
      records, and no 60-minute window holds more than 1,000 requests,
      counting each read in full towards every window its start-to-end
      span overlaps.
- [ ] Given the new task's tests, then they hold committed fixture
      copies, operator's choices and expected output files, and in a test
      lane that the default `mise run` task runs they regenerate both
      expected files from them offline, byte for byte; a committed table
      maps each format version of the output to a digest of the
      fixture's expected files, so a test fails when the expected files
      change while the version does not, and passes after a version bump
      with a new table entry; and the task fails with a
      named error when a recorded ancestry contradicts the git history of
      a commit that is present, and uses the recorded value for a commit
      that is absent.
- [ ] Given its inputs, then the new task fails with a named error,
      shown by a fixture case for each, when a lane's count differs from
      its references or its runner's count, a lane's identities are not
      reported in a lane source run, references are not unique, or the
      references do not sum to the baseline counts; so a successful
      regeneration shows they hold on the real inventory.
- [ ] Given a change to PP-1020's comparison code, then PP-1020's
      existing comparison tests pass without their assertions edited, and
      a committed fixture of records with the `measure:compare-ci` output
      captured from it before the change gives byte-equal output after
      it.
- [ ] Given `tasks/README.md`, then it documents the new task beside "CI
      timing", with its inputs and that it runs offline.
- [ ] The change touches only the two inventory files and the operator's
      recorded choices under `meta/measurements/`, the new task and its
      registration (in `tasks/` and `mise.toml`), the shared inventory module,
      any change to PP-1020's comparison code under `tasks/shared/ci_timing/`
      the Assumptions allow, their tests, `tasks/README.md`, this work
      item and its plan and reviews; the updates Dependencies asks of
      other items are made in those items; the new task is absent from
      `check`, `default` and every
      workflow; and `mise run` exits 0.

## Open Questions

None is open. The question found on review on 2026-12-21, how a `main`
run qualifies while its stable release awaits approval, is answered by
PP-1050, raised as a bug that blocks this item: as the tool stood, it
judged a `main` run on its whole conclusion, so a run waiting on
`Approve release` never qualified, and the 5 qualifying `main` runs could
not be gathered. PP-1050 judges a `main` run on its prerelease and the
jobs that prerelease needs, which is this item's "a `main` run with its
prerelease". Runs are recorded once it merges. PP-1049's question on this
item's machine-readable output is answered by "Where and how" and the
criteria on `PP-1014-baseline-inventory.json`.

The user settled two questions on 2026-12-21:

- **Who checks later runs against the inventory.** A new child of
  PP-1014, PP-1049 "Check coverage against the baseline inventory",
  builds the check that, given this inventory, the ledger's gate-change
  mappings and a set of runs' records, lists every baseline test no longer
  running on its platforms, on pull requests or on `main`. It is blocked by
  this item and PP-1020, and blocks PP-1022, PP-1024 and the evidence
  cases of PP-1018 and PP-1031.
- **Baseline tests removed by ordinary work.** A baseline test that a
  later change that is not a CI change removes or renames counts as
  accounted for when the commit that removed or renamed it is named and is
  not a CI change. The inventory records each run's commit so the rule can
  be applied.

PP-1049, as refined and accepted the same day, checks the inventory's
non-test checks as well as its tests, and lane counts, which is why the
machine-readable file holds them.

## Dependencies

- Blocked by: PP-1020, the CI timing tool (PR #319, merged), which records
  the runs; PP-1045, done, whose CPU-count line and test names the
  inventory reads; PP-1050, which makes the tool qualify a `main` run on
  its prerelease, without which no `main` run qualifies; and any bug
  raised here against PP-1045's contract. PP-1050 and those bugs block
  gathering and recording the runs. The shared module and the new task
  can be built alongside them, with fixture records in PP-1050's record
  format before the inventory files merge.
- Blocks: PP-1022, PP-1021, PP-1041, PP-1024, PP-1017, PP-1028, PP-1030,
  PP-1038, PP-1040, PP-1016, PP-1031, PP-1025, PP-1018, PP-1032, PP-1026,
  PP-1042, PP-1023, PP-1035, PP-1019, PP-1036: every improvement other
  than [1] and [2], so none merges before the baseline is recorded; and
  PP-1049, the coverage check, which reads the machine-readable inventory
  through this item's shared inventory module to check later runs' tests,
  non-test checks and lane counts, and names tests by the references'
  text form.
- PP-1015: the ledger's "Gate change" entries name the baseline tests a
  replacement covers by this inventory's references. PP-1049 extends that
  entry for its mappings; naming a baseline check by its key there needs
  the same extension, which PP-1049's refinement should take up.
- Improvements split out later: the epic expects some improvements to be
  split at refinement (PP-1024 into flake fixes and a gate change, and
  PP-1018 and PP-1042 possibly into child epics). Every improvement child
  created from such a split, or added to PP-1014 later, takes
  `blocked_by: work-item:PP-1027` until the inventory is recorded; the
  owners of PP-1024, PP-1018 and PP-1042 carry the edge onto their
  splits.
- PP-1049 must read `PP-1014-baseline-inventory.json` only through this
  item's shared inventory module, name tests by the references' text form
  and key checks by OS and mise task or step command, with jobs reported
  but outside the key. Its text in this workspace still keys checks by
  job, OS and mise task and names no shared module, so it needs updating
  to match. PP-1049 also depends on PP-1050's `main`-run qualification,
  and its check of the inventory against its own baseline must read each
  lane from its lane source run. PP-1049's build work can start once the
  shared module and the new task merge; only its acceptance against the
  real baseline waits for the inventory files.
  PP-1049's check of the checks must also read each pipeline's check
  source run and the `runtime-pin-guard.yml` run, count a scheduled run
  as a place a check still runs, and treat a check with a not-run
  marker as not expected to run. These updates belong in PP-1049 before
  its build starts.
- Later changes to `tasks/shared/ci_timing/`, by PP-1049, PP-1046, PP-1050
  or any other item, must keep the committed inventory regenerating byte
  for byte from its recorded inputs, or bump the inventory's format
  version and regenerate it; the new task's regeneration test over a
  fixture guards this.
- PP-1029: the baseline runs' saved copies should be preserved by the
  same mechanism as the reference runs' copies, in PP-1020's `copy.json`
  layout, so that the inventory can be regenerated after GitHub expires
  their logs, about 90 days after each run: from about late March 2027
  for the window's runs, and earlier for the `runtime-pin-guard.yml` run
  if it is older, so the deadline is set by the oldest run the inventory
  names. PP-1029's refinement should add to its scope every run this
  inventory names, the set, the runs left out and the
  `runtime-pin-guard.yml` run; PP-1029's text does not yet say so.
  Recording does not wait on it. Only this baseline part of PP-1029 comes
  after this item commits the run list; its reference-run part keeps its
  own mid-February deadline. Until the baseline part is done, the
  operator keeps the copies.
- PP-1039 [1] has merged; PP-1033 [2] may merge during the window, and
  the inventory names which `main` runs come before and after it.
- The organisation's Actions budget: the epic expects it to run out
  between 22 and 28 December, which makes the Actions cache read-only.
  The repository owner increases the organisation's Actions spending
  limit so that the cache stays writable through the window. Recording
  does not wait on it: a run whose cache save failed stays in the set,
  and each run's Rust-cache save state shows whether the cache was
  writable.
- The hourly API budget is shared with the epic's other readers of the
  GitHub API, such as PP-1029, PP-1046, PP-1043 and PP-1015's harness.
  This item's criterion covers its own fetches; the operator schedules
  them away from those readers' fetches.
- Reading the runs needs a `gh` login that can read the repository's
  Actions, as the tool requires.
- Recording needs at least one `main` run in the set whose
  `check-measure-harness` job succeeded. If that job keeps failing, the
  operator raises the failure as a bug and adds it to `blocked_by`, as
  for a PP-1045 contract break.
- PP-961, outside the epic, adds CI-only tasks to `default` and may merge
  during the window; the lane source run and check source run rules
  handle any change it makes to lanes or checks.
- Timing risk: every improvement waits on this item, and gathering 5
  qualifying `main` runs takes 5 merges whose macOS jobs land on 3-CPU
  runners. PP-1034 probes how macOS runner sizes are assigned. If the
  runs come slowly, the operator reports progress to the epic's owner,
  who decides whether to keep waiting.
- PP-1050 is not yet in this corpus, so `blocked_by` cannot name it; add
  `work-item:PP-1050` there once it is.

## Assumptions

- A test's identity is the same on ubuntu and macOS, so the OSes a test
  runs on can be found by matching identities across a leaf's lanes. The
  identities found on only one OS are listed, so a break in this
  assumption shows.
- Enough merges reach `main` in the window, with macOS jobs on 3-CPU
  runners, to give 5 qualifying `main` runs without waiting long.
- PP-1020's comparison code computes one set's spreads and critical path
  without change. If it does not, exposing that is a change to it within
  this item, with its own tests, and changes none of its results.

## Technical Notes

- Commands: `mise run measure:ci-run -- <run-id>[/<attempt>]` reads a run
  and writes its record to
  `.accelerator-measure/ci/<run-id>/attempt-<n>/record.json`;
  `--offline` rebuilds it without a request. `measure:compare-ci` judges a
  candidate set against a baseline set, refuses a run given in both, and
  compares the critical path only in a `macos` stratum, so it does not
  print one set's spreads alone. The new `measure:` task computes the
  inventory's spreads with the tool's own comparison code over the
  records, so that its figures equal the tool's.
- Runner formats behind the identities: pytest `-v` node IDs, nextest and
  libtest test paths, `node --test` TAP names, Playwright `list` and
  Vitest `verbose` file and title paths.
- Size: at PP-1045's run the lanes held about 8,850 nextest, 6,880
  pytest, 2,720 Vitest, 580 Playwright, 740 visualiser and 160 TAP tests
  on each OS that runs them, so the test file lists each test once with
  its OSes and references rather than once per run.
- `main` run `50686327383`, the first after PP-1045's merge, is a
  candidate `main` run if it qualifies.
- The only lane `main` runs that pull-request runs do not is
  `test:integration:measure`, in the push-only `check-measure-harness`
  job. PP-1050 leaves that job unjudged, so a qualifying `main` run may
  have it fail; the baseline `main` run is therefore the latest one whose
  `check-measure-harness` job succeeded, so that lane's identities come
  from the same run as every other `main` lane's.
- A record lists a job's mise tasks and its steps separately; which
  steps run no mise task, and so key a check by command, is for the plan.

## Drafting Notes

- Kept the kind as task and the priority as high: every improvement but
  [1] and [2] waits on it.
- Took the window's start as runs on commits containing PP-1045's merge,
  since earlier runs lack CPU counts and Playwright and Vitest test names,
  and defined the improvements that close it as every child other than
  [1], [2] and the tooling, precondition and probe children.
- Required at least 5 qualifying runs per pipeline, the decision rule's
  smallest arm, rather than the post-merge check's 8, so that the window
  closes sooner while the spreads stay of decision-rule grade.
- Took test identities from one `main` run at a named baseline commit
  rather than a union over runs, because pull-request runs test their own
  branches' changes; other runs contribute counts and figures. A lane the
  baseline `main` run did not run is taken from its lane source run.
- Kept the test inventory and the figures in one item: both must precede
  the same improvements and come from the same runs.
- Gave each test one entry listing its OSes, with a reference per OS, so
  that the ledger and PP-1049 can name a test on one platform, as the
  macOS principle needs.
- Added stable test references, the lanes each pipeline runs, the jobs no
  baseline run started, and the scheduled workflow, so that ledger
  entries, the evidence cases for [16] and [19] and PP-1024's schedule
  move can each name what they affect.
- Required byte-for-byte offline regeneration, so that the committed
  inventory is shown to come from the tool.
- Treated a lane without identities as a PP-1045 defect to fix first,
  not something to record around, so the inventory never starts with a
  coverage hole.
- Left the coverage check out of scope; the user gave it to PP-1049 and
  settled how removed or renamed baseline tests count. Asked PP-1029 to
  preserve the baseline runs' copies rather than committing raw logs here.
- After the first review: fixed the reference shape, named the test file
  and the new task, added criteria for per-run lane counts, cache state,
  the test file, the API budget and the PP-1033 marking, and recorded the
  Actions budget and the `main` qualification question.
- Amended for PP-1049 on 2026-12-21: the machine-readable file became
  `PP-1014-baseline-inventory.json`, holding the runs, per-pipeline lane
  baseline counts, pull-request-only lanes' baseline pull-request runs and
  the baseline checks at PP-1049's unit, each with a criterion; a
  pull-request-only lane is now recorded from such a run rather than
  treated as a lane without identities; PP-1049 and PP-1050 were named
  as not improvements; and PP-1050 was recorded as answering the
  qualification question.
- Before the second review pass: made one shared inventory module under
  `tasks/shared/ci_timing/` the only writer and reader of
  `PP-1014-baseline-inventory.json`, so this item's generator and
  PP-1049's reader cannot drift; required a one-line text form for each
  reference that round-trips exactly; counted a `workflow_dispatch` run
  of `runtime-pin-guard.yml` as a scheduled one. PP-1050 stays a blocker
  in prose only: it is not in this corpus yet, so a `blocked_by` link to
  it does not validate; add the link once it is.
- After the second review pass: kept the run beside a reference rather
  than inside it; defined the judged jobs of a qualifying run and chose
  the baseline `main` run as the latest whose `check-measure-harness`
  succeeded; checked the JSON file against the records and the index only
  on what it holds; tied regeneration to recorded copy digests; gave the
  figures a hand-computed fixture; defined the population of runs left
  out and the evidence for the API budget; and widened the round-trip
  cases. Kept the shared module in this item rather than splitting it
  out: the module is the inventory's own model, and placing its writer
  and its first reader's contract in one item is what keeps them from
  drifting; PP-1049 still waits only on this item.
- After the third review pass: gave the window a recorded cut-off for
  accounting for runs; limited the blocking contract-break rule to the
  runs that supply identities; asked that improvements split out later
  carry the blocking edge; and allowed the shared module and task to
  merge before the inventory, so PP-1049 can build against them. Kept
  the kind as task: the code exists to produce this one record.
- After the fourth review pass: defined the two strata and "the set";
  named each lane's lane source run and each pipeline's check source run;
  named every input of regeneration, including the operator's recorded
  choices committed beside the inventory; gave check keys a text form
  like references'; and fixed the reference text form with literal
  tests.
- After the fifth review pass: made every lane's identities and baseline
  count come from its lane source run; left applying gate-change
  mappings to PP-1049, as Out of scope says; excluded every `test:*`
  task from the baseline checks; recorded each run's ancestry among the
  operator's choices, so regeneration works without every pull-request
  commit; and left the task's name to the plan.
- After the sixth review pass: limited AC 1's contract-fix clause to
  fixes for lane source run breaks, as Requirements say; required a
  committed regeneration fixture test; defined the window; and recorded
  the first improvement merge, the overlapping experiment runs and the
  `check-measure-harness` precondition.
- After the seventh review pass: listed every fact the index holds that
  no copy supplies among the operator's recorded choices, and gave the
  first improvement merge, the overlapping runs and the evidence's
  patterns a criterion; classified PP-1044 and PP-1047 as not
  improvements; scoped PP-1050's block to recording; and stated where
  each pipeline's job list comes from.
- After the eighth review pass: defined "the inventory" as the two files
  and an attempt's time; tied the format version to a table of fixture
  digests; and made the task check the inventory's invariants.
- After the ninth review pass: ordered every window rule by attempt
  start time; made the set every admitted qualifying attempt rather
  than a choice; froze the accounted population at a recorded listing;
  recorded how each step maps to tasks or commands; separated the
  critical-path section from the strata; and told PP-1049 where checks
  come from.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
- Review: `meta/reviews/work/PP-1027-record-the-ci-baseline-inventory-review-1.md`
- Related: PP-1020 (`meta/work/PP-1020-build-the-ci-timing-tool.md`, PR
  #319, and `tasks/README.md` "CI timing"), PP-1045
  (`meta/work/PP-1045-make-every-ci-job-report-its-cpu-count-and-every-test-lane.md`),
  PP-1015 (`meta/measurements/PP-1014-experiment-ledger.md`, PR #316),
  PP-1029, PP-1022, PP-1031, PP-1018, PP-1024, PP-1049
  (`meta/work/PP-1049-check-coverage-against-the-baseline-inventory.md`)
