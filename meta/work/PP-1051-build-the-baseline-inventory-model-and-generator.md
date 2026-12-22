---
type: "work-item"
id: "PP-1051"
external_id: "PP-1051"
aliases: ["draft-b54zmv"]
title: "Build the baseline inventory model and generator"
date: "2026-12-21T10:09:21+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "ready"
kind: "story"
priority: "high"
parent: "work-item:PP-1014"
blocks: ["work-item:PP-1027", "work-item:PP-1049"]
blocked_by: ["work-item:PP-1020"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed", "work-item:PP-1015", "work-item:PP-1029"]
source: "work-item:PP-1027"
tags: ["build-system", "ci", "performance", "measurement", "confidence"]
last_updated: "2026-12-22T09:32:22+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1051: Build the baseline inventory model and generator

**Kind**: Story
**Status**: Ready
**Priority**: High
**Author**: Toby Clemson

## Summary

As the operator recording the PP-1014 baseline, I want one shared model of
the baseline inventory and an offline generator that builds it from saved
run copies and my recorded choices, so that PP-1027 can record the
baseline with it and PP-1049 can read it through the same code, without
the two drifting.

This item builds, with the CI timing tool's records (PP-1020), the single
shared module under `tasks/shared/ci_timing/` that writes and reads
`PP-1014-baseline-inventory.json` and renders the index document
`PP-1014-baseline-inventory.md`; the one-line text forms of test
references and check keys that round-trip; and a new operator-run
`measure:` task that regenerates both files offline, byte for byte, from
saved copies plus the operator's recorded choices. It proves all of this
on committed fixtures. It records no real baseline: PP-1027 does that
with this generator.

## Context

Child of PP-1014, group "Tooling and preconditions", split out of PP-1027
so that the generator can be built, reviewed and merged on its own and
PP-1049 can build against it while PP-1027 waits for its runs.

The epic's confidence principles make the inventory the reference for
coverage:

- A **lane** is one `mise run test:*` leaf on one OS. Per-lane test counts
  do not fall except through an approved gate change.
- Coverage is judged against the baseline inventory: every test and check
  by identity, with the platforms it runs on, and per-lane test counts.
- Each approved gate change records, in the experiment ledger (PP-1015's
  "Gate change" entry), which baseline tests its replacements cover, so a
  baseline test needs a stable name the ledger can carry.

A **pipeline** is one of the two kinds of run of the `Main` workflow:
pull-request runs and runs on a push to `main` (**`main` runs**). The
**operator** is the person recording the inventory, who runs the
`measure:` tasks. **The set** is the qualifying runs the inventory is
taken from, and **runs left out** are the other runs it accounts for;
PP-1027 defines which runs those are and records them among the
operator's recorded choices. A **qualifying run** is one the tool records
as qualifying.

Terms from the epic: a **stratum** is a group of jobs whose figures are
compared together, and the inventory has two: ubuntu jobs, the tool's
ubuntu stratum, which it does not split by CPU count, and macOS jobs on 3
CPUs (a `macos-latest` job that ran on other than 3 CPUs is reported in
a macOS section off 3 CPUs, one per CPU count, that is not a stratum; the
Intel runner class, `macos-intel`, is outside this rule and has its own
listed section); the **release-lock wait** is time a job waits on
the `accelerator-release` concurrency group, the release lock;
**PP-1045's contract** is that every job prints its CPU count and every
lane names each test it runs once, with the count its runner reports.

What the generator builds on: PP-1020 (PR #319, merged) provides
`measure:ci-run`, which saves a run's raw API responses and logs as a
copy under `.accelerator-measure/ci/<run-id>/attempt-<n>/` and builds a
versioned record from the copy alone; and `measure:compare-ci`, whose
comparison code computes spreads and critical paths. A record holds, per
job, its OS, runner labels, CPU count, queue and execution times,
conclusion and steps; per mise task, its `Finished in` time, outcome and
third-party crates; per lane, every test identity, the count and the
runner's reported count; the Rust-cache state; the critical path; and the
run's qualification with every reason it fails.

## Requirements

### Runs the generator derives

Given the set and the runs left out, as the operator's recorded choices
name them, the task derives these runs itself:

- The **baseline `main` run** is the latest `main` run in the set whose
  `check-measure-harness` job succeeded, and the **baseline commit** is
  its commit. Test identities are taken from that run, except for lanes
  it did not run (see "Lane source runs", below). An attempt's **time**
  is when it started, which for a first attempt is its run's creation
  time; every "latest" and "before" in this item compares attempts by it.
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
  references and baseline count come from:
  - the baseline `main` run, if it ran the lane;
  - otherwise, if another `main` run in the set ran the lane, the latest
    such run;
  - otherwise, for a **pull-request-only lane**, one that no `main` run in
    the set ran but a pull-request run did, the latest such pull-request
    run.
  Each lane source run other than the baseline `main` run is named by
  `<run-id>/<attempt>`. Each reference records its run.
- **Checks.** Every job each pipeline runs, with its OS, its steps by the
  workflow command each runs (`run:` or `uses:`, as the tool records it)
  and the mise tasks it runs, so that a check that is not a test lane,
  such as a format, lint, type, licence, audit, architecture or
  attribution check or a prerelease artefact gate, is listed by identity
  and platform. A **baseline check** is keyed at PP-1049's unit: its OS
  and either a mise task that is not a `test:*` task, leaf or aggregate,
  as a record's job `tasks` names it, or, for a step whose command does
  anything other than `mise run` tasks in its job's `tasks`, the step's
  command as the record names it. A mise task is keyed
  by its name exactly as the record lists it, an aggregate task included.
  Each is listed once per key, with the pipelines and scheduled
  workflows, by file, it ran in, and the jobs that ran it, which are
  reported but are not part of its key. A pipeline is named by its event,
  pull request or push to `main`, and a scheduled workflow by its file.
  The push-only jobs of `main` runs are included. A job in `main.yml` at
  the baseline commit that no run in the set ran (such as
  `approve-release`, `release`, `build-docs`, `deploy-docs`) is listed
  from the workflow file, marked as not run, with the reason: its `if:`
  condition, or that it awaited approval; a job awaiting approval when its
  run was fetched counts as not run, whatever happens to the approval
  later.
- **Check key text form.** Each baseline check key has a one-line text
  form, like a reference's, that parses back to exactly its OS and mise
  task or step command.
- **Scheduled checks.** The `runtime-pin-guard.yml` run named in the
  operator's recorded choices is listed with every job, its OS, steps and
  mise tasks, and its baseline checks under the same key, read with the
  tool; any job or step of the workflow that run did not execute is
  listed from the workflow file, marked as not run, with the reason.
- **Figures.** For each pipeline, over its runs in the set, the median, minimum
  and maximum of each job's queue and execution time and each task's
  `Finished in` time and third-party crate count, per stratum. Each pipeline
  also has a critical-path section, reported under the macOS 3-CPU heading
  because only runs whose every `macos-latest` job that ran did so on 3
  CPUs are in the set; it is not
  part of any stratum's job spreads. It holds, as the tool records them: each
  run's critical path by job; and the median, minimum and maximum over the
  pipeline's runs in the set of execution along the path, runner queue,
  release-lock wait, and wall time to `CI passed` for pull-request runs or to
  the published prerelease for `main` runs. The critical path crosses OSes; its
  ubuntu jobs' path figures are reported in that section, while those jobs still
  count in the ubuntu stratum's per-job spreads. Each job's CPU count and
  Rust-cache restore and save state are listed per run.
- **macOS sections off 3 CPUs.** Each run left out for a `macos-latest`
  job that ran on other than 3 CPUs has its macOS jobs' figures, critical
  path and wall time given in a macOS section for that CPU count, one
  section per count, never mixed into a 3-CPU stratum. The Intel runner
  class is outside this rule.
- Every figure comes from the tool's records or its comparison code; none
  is transcribed by hand. A figure the tool records as not reported stays
  not reported, with its reason.

### Where and how

**The inventory** means the two files together; each fact it holds lives
in the file this section assigns it to, and a criterion that names one
file is checked in that file.

- The files are written under `meta/measurements/`, next to the
  experiment ledger: the index document `PP-1014-baseline-inventory.md`,
  holding the runs, the baseline commit, the lanes and counts, the checks
  and the figures; and `PP-1014-baseline-inventory.json`, the
  machine-readable inventory that PP-1049's coverage check and coverage
  mappings read.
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
  and writes and reads `PP-1014-baseline-inventory.json`. The generator
  writes the file through it and PP-1049's reader reads the file through
  it, so the two cannot drift.
- The shared inventory module and the new task, with their tests on
  fixture records, merge on their own, before PP-1027's inventory files,
  so that PP-1049 can build against them.
- A new operator-run `measure:` task assembles both files, byte for byte,
  with no network access and no API request, from exactly these inputs:
  - the saved copies of every run the inventory names, the set, the runs
    left out and the `runtime-pin-guard.yml` run, each holding the
    workflow file at its run's commit;
  - the operator's recorded choices, committed beside the inventory
    under `meta/measurements/`: every fact the index holds that no copy
    supplies, in PP-1027's terms. These are the runs in the set; the runs left out; the
    `runtime-pin-guard.yml` run; the cut-off; the first improvement
    merge, or that none had merged, with the children checked and when;
    the log of API reads, failed ones included; each pull-request run's
    no-improvement evidence; the window rule each left-out run breaks;
    each PP-1045 contract fix with the run whose break caused it, and
    each bug raised for a break in another run; the experiment, probe or
    harness runs that overlapped each run in the set; and each run's
    ancestry, whether its commit contains `2022045a`, a PP-1045 contract
    fix or PP-1033's merge, as git showed it when recorded.
  The task checks each recorded ancestry against the repository's git
  history wherever the commit is present, and uses the recorded value
  where it is not, as for a deleted pull-request branch, so the output
  never depends on which commits are present.
  The index records a digest of every copy, so a copy can be shown to be
  the one the inventory was built from.
  Like the rest of the namespace it is kept out of `check`, `default` and
  every workflow, and it is documented in `tasks/README.md` beside "CI
  timing", with its inputs, that it runs offline, and that after a
  change to `tasks/shared/ci_timing/` whoever holds the copies, the
  operator or PP-1029, reruns it to confirm the committed inventory
  still regenerates. Its name, the recorded choices' file name and
  format, and its internal design are for the plan; the recorded choices
  carry a format version like the inventory's.
- The index document holds everything the JSON file holds except the
  test entries and references, which it summarises per lane, and, beyond
  it: the cut-off and the first improvement merge, with the children
  checked; the runs that overlapped each run in the set; the runs left out
  with their reasons; each pull-request run's evidence; the log of API
  reads; the copy digests; each lane's count in every run of the set;
  the identities found on only one OS; the figures and the macOS
  sections off 3 CPUs; each value the tool records as not reported, with its reason;
  each PP-1045 contract bug the recorded choices name, beside the lane
  count it explains; and each run's recorded ancestry.
- The task refuses, with a named error, to write an inventory that breaks
  its invariants: a lane whose count differs from its references or its
  runner's count, a lane whose identities its lane source run's record
  marks as not reported, references that are not unique, or references that do not
  sum to the baseline counts.
- Makes no API request and costs no CI minutes: it reads only saved
  copies.
- Changes or removes no existing test, check, workflow or gate; the only
  tests it adds are the new task's and the shared module's.

### Out of scope

- Choosing and fetching the real baseline runs, recording the operator's
  real choices and committing the real inventory files, which PP-1027
  does with this generator.
- Checking later runs' tests and non-test checks against the inventory
  and applying gate-change mappings to it, which PP-1049 owns.
- Recording gate changes, which each gate-change item does in the ledger.

## Acceptance Criteria

Each criterion below that names "the inventory" is shown by the new
task's tests on committed fixture records built to exercise it, and holds
of every inventory the task writes; PP-1027 checks the real one.

- [x] Given a lane the baseline `main` run did not run, then the
      inventory names its lane source run, the latest `main` run in the
      set that ran it or, for a pull-request-only lane, the latest
      pull-request run in the set that ran it, and lists every test
      identity that run's lane ran, with a count equal to both its number
      of references and its runner's reported count; given no such lane
      of either kind, then the inventory says there is none. The tests
      show this on a fixture holding both kinds of lane and a
      pull-request run later than the `main` run that supplies a lane.
- [x] Given the set, then the baseline `main` run the inventory names is
      the latest `main` run in it whose `check-measure-harness` job
      succeeded, the `main` check source run is that run, and the
      pull-request check source run is the latest pull-request run in it,
      as the tests show on a set whose latest `main` run's
      `check-measure-harness` job failed and in which a retried attempt's
      start, not its run's creation, decides which run is latest.
- [x] Given a test the baseline runs on both ubuntu and macOS, then it is
      one entry listing both OSes and carrying one reference per OS; given
      a lane on one OS only, such as `test:e2e:visualiser:docker`'s, then
      its entries list only that OS and carry one reference; every
      reference is unique across the inventory and has the run it was
      taken from recorded beside it; the number of references equals the
      sum of the lanes' baseline counts, every lane source run included;
      and for each leaf run on both OSes, the identities found on only one
      OS are listed.
- [x] Given each lane and each run in the set, then the inventory lists
      the lane's count in that run with the run's commit, equal to the
      run's record, or the record's not-reported reason with the bug
      the recorded choices name against PP-1045.
- [x] Given `main.yml` at the baseline commit, then every job in it is
      listed: each job a run in the set ran with its OS, CPU count,
      Rust-cache restore and save state per run, steps and mise tasks, and
      each job no run ran marked as not run with the reason. The lanes each
      pipeline runs are listed by leaf and OS, with any difference between
      pull-request and `main` runs named, and any lane only some of a
      pipeline's runs ran listed with those runs.
- [x] Given each pipeline's check source run, then the inventory names
      it, and every job, step and mise task it ran is listed; and every
      check other runs in the set ran and it did not is listed with those
      runs.
- [x] Given the jobs listed, then each baseline check is listed once per
      key, its OS and either a mise task that is not a `test:*` task or a
      step's command, under the rule in "Checks", as the record names
      them; a check several jobs run appears once, with those jobs
      and the pipelines and scheduled workflows it ran in; no `test:*`
      task is listed as a check; and a check held only by a job no run ran is
      marked as not run with the reason.
- [x] Given the `runtime-pin-guard.yml` run the recorded choices name,
      then it is named, and every job in it is listed with its OS, steps
      and mise tasks, and its checks under the same key, marked as
      running in `runtime-pin-guard.yml`; and every job or step of the
      workflow that run did not execute is listed as not run with the
      reason.
- [ ] Given the inventory's runs, then for each pipeline it reports, per
      stratum, the median, minimum and maximum of every job's queue and
      execution time and every task's `Finished in` time and third-party
      crate count, and under the macOS 3-CPU heading the critical path, with
      runner queue and release-lock wait as separate figures, and the wall
      time to `CI passed` for pull-request runs and to the published
      prerelease for `main` runs; every value the tool records as not
      reported is shown with its reason; and every `macos-latest` job that
      ran on other than 3 CPUs appears only in the macOS section for its
      CPU count, in no 3-CPU spread.
- [x] Given the new task's tests, then on a fixture of records with
      every expected figure computed by hand, the task produces those
      figures: spreads grouped by pipeline and stratum, with ubuntu jobs
      of different CPU counts in one ubuntu stratum; each run's critical
      path by job; runner queue and release-lock wait as separate
      figures; wall times; the median of an even number of runs, by the
      tool's convention; not-reported values kept out of spreads; and
      `macos-latest` jobs off 3 CPUs in the macOS section for their CPU
      count and in no 3-CPU spread.
- [x] Given each run left out for a `macos-latest` job that ran on
      other than 3 CPUs, then the macOS section for that CPU count gives its macOS jobs' figures, its critical path and
      its wall time, each equal to its record.
- [x] Given each check source run, then the index records, for every
      step it executed, the mise tasks the step is attributed to and the
      command key it produced, if any; a step is attributed to a task
      only when its recorded command invokes `mise run` with that task
      and the task is in its job's `tasks`, and a step whose command does
      anything else also keys a check by that command; so every step appears either as a
      command-keyed check or under its job's mise tasks, as
      the new task's tests show on a fixture holding a step that runs no
      mise task, one that runs a task that is not `test:*`, one that
      runs only `test:*` tasks and one that runs a task and another
      command; and no `test:*` task, leaf or aggregate,
      is a baseline check.
- [x] Given `PP-1014-baseline-inventory.json`, then a program reads,
      through the shared inventory module, its format version; the
      baseline commit, the baseline `main` run, every run in the set with
      its event and commit, and the `runtime-pin-guard.yml` run; and every
      test entry's leaf, identity, OSes and references with each
      reference's run; and each lane's test entries equal the identities
      in the record of its lane source run.
- [x] Given `PP-1014-baseline-inventory.json`, then a program reads, for
      each pipeline and OS, every lane that pipeline runs, with its
      baseline count and the run that count is taken from, and any lane
      only some of its runs ran; and each count equals the lane's number of
      references taken from that run.
- [x] Given `PP-1014-baseline-inventory.json`, then a program reads each
      lane source run other than the baseline `main` run with the lanes it
      supplies, each pipeline's check source run, and every
      baseline check's OS, mise task or step command, pipelines and
      scheduled workflows, jobs, and any not-run marker with its reason.
- [x] Given both files, then every run, baseline commit, lane with its
      baseline count, lane source run, check source run and baseline
      check in the JSON file appears with the same values in the index
      document, as the new task's tests show by rendering the index from
      the same inventory.
- [x] Given every reference in `PP-1014-baseline-inventory.json`, then its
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
- [x] Given every baseline check key in `PP-1014-baseline-inventory.json`,
      then its text form, as the shared inventory module renders it, holds
      no line break, is unique across the inventory and parses back to
      exactly the same OS and mise task or step command; and the module's
      tests show the round trip for multi-line `run:` commands holding
      quotes, backslashes and tabs.
- [x] Given the new `measure:` task, then it writes
      `PP-1014-baseline-inventory.json` through the shared inventory module
      under `tasks/shared/ci_timing/`, and that module reads the written
      file back to an inventory equal to the one written.
- [x] Given its inputs, then the index records a copy digest for every
      run the inventory names, in the set, left out or the
      `runtime-pin-guard.yml` run.
- [x] Given the recorded choices, then the index shows each fact they
      supply as they give it, as the new task's tests show on a fixture
      holding at least one of each, a failed API read and a `main` run
      without PP-1033's merge included.
- [x] Given the new task's tests, then they hold committed fixture
      copies, operator's choices and expected output files, and in a test
      lane that the default `mise run` task runs they regenerate both
      expected files from them offline, byte for byte, reporting
      `API requests: 0`; a committed table maps each format version of
      the output to a digest of the fixture's expected files, so a test
      fails when the expected files change while the version does not,
      and passes after a version bump with a new table entry; and the
      task fails with a named error when a recorded ancestry contradicts
      the git history of a commit that is present, and uses the recorded
      value for a commit that is absent.
- [x] Given its inputs, then the new task fails with a named error,
      shown by a fixture case for each, when a lane's count differs from
      its references or its runner's count, a lane's identities are
      marked as not reported in its lane source run's record, references are not unique, or the
      references do not sum to the baseline counts; so a successful
      regeneration shows they hold on a real inventory.
- [x] Given a change to PP-1020's comparison code, then PP-1020's
      existing comparison tests pass without their assertions edited, and
      a committed fixture of records with the `measure:compare-ci` output
      captured from it before the change gives byte-equal output after
      it.
- [x] Given `tasks/README.md`, then it documents the new task beside "CI
      timing", with its inputs, that it runs offline, and that after a
      change to `tasks/shared/ci_timing/` whoever holds the copies reruns
      it to confirm the committed inventory still regenerates.
- [ ] Against `main`, the change touches only: the new task and its
      registration, `tasks/measure.py` and `mise.toml`; the inventory
      generator under `tasks/shared/baseline_inventory/`; the shared
      inventory module `tasks/shared/ci_timing/baseline_inventory.py`;
      the CI timing modules the comparison changes the Assumptions allow
      touched, `tasks/shared/ci_timing/comparison.py`, `errors.py`,
      `reading.py` and `workflow.py`;
      `tasks/shared/build_measurement/history.py`, changed under the
      plan's D17; their tests and fixtures under `tests/unit/tasks/`;
      `tasks/README.md`; this work item, its plan, research, reviews and
      validation; the related work items edited while planning and
      validating (PP-1014, PP-1018, PP-1020, PP-1022, PP-1024, PP-1027,
      PP-1031, PP-1034 and PP-1049) and PP-1027's review; and
      `.accelerator/state/integrations/linear/last-sync.json`, from
      syncing those work items. It writes no file under
      `meta/measurements/`; the new task is absent from `check`,
      `default` and every workflow; and `mise run` exits 0.

## Open Questions

None.

## Dependencies

- Blocked by: PP-1020, the CI timing tool (PR #319, merged), whose
  records, saved-copy layout and comparison code this item builds on.
- Blocks: PP-1027, which records the baseline with this item's task; and
  PP-1049, the coverage check, which reads
  `PP-1014-baseline-inventory.json` only through this item's shared
  inventory module, names tests by the references' text form and keys
  checks by OS and mise task or step command, with jobs reported but
  outside the key. PP-1049's build can start once this item merges; only
  its acceptance against the real baseline waits for PP-1027.
- PP-1050, which changes how the tool qualifies a `main` run, does not
  block this item: the task reads the qualification each record carries
  and does not compute it. If PP-1050 changes the record format, it keeps
  this item's fixture regenerating under the rule below.
- Later changes to `tasks/shared/ci_timing/`, by PP-1049, PP-1046, PP-1050
  or any other item, must keep the committed inventory regenerating byte
  for byte from its recorded inputs, or bump the inventory's format
  version and regenerate it; the new task's regeneration test over a
  fixture guards this.
- PP-1015: the ledger's "Gate change" entries name the baseline tests a
  replacement covers by the references' text form. PP-1049 extends that
  entry for its mappings; naming a baseline check by its key there needs
  the same extension, which PP-1049's refinement should take up.

## Assumptions

- A test's identity is the same on ubuntu and macOS, so the OSes a test
  runs on can be found by matching identities across a leaf's lanes. The
  identities found on only one OS are listed, so a break in this
  assumption shows.
- PP-1020's comparison code computes one set's spreads and critical path
  without change. If it does not, exposing that is a change to it within
  this item, with its own tests, and changes none of its results.

## Technical Notes

- `measure:compare-ci` judges a candidate set against a baseline set,
  refuses a run given in both, and compares the critical path only in a
  `macos` stratum, so it does not print one set's spreads alone. The new
  task computes the inventory's spreads with the tool's own comparison
  code over the records, so that its figures equal the tool's.
- Runner formats behind the identities: pytest `-v` node IDs, nextest and
  libtest test paths, `node --test` TAP names, Playwright `list` and
  Vitest `verbose` file and title paths.
- Size: at PP-1045's run the lanes held about 8,850 nextest, 6,880
  pytest, 2,720 Vitest, 580 Playwright, 740 visualiser and 160 TAP tests
  on each OS that runs them, so the test file lists each test once with
  its OSes and references rather than once per run.
- The only lane `main` runs that pull-request runs do not is
  `test:integration:measure`, in the push-only `check-measure-harness`
  job, which is why the baseline `main` run is the latest whose
  `check-measure-harness` job succeeded: that lane's identities then come
  from the same run as every other `main` lane's.

## Drafting Notes

- Split out of PP-1027 on 2026-12-21 after nine review passes failed to
  converge on an item that both built the generator and recorded the
  baseline. The requirements and criteria on the model, the generator,
  the text forms, the invariants, the format version and the fixture
  regeneration test moved here, worded as in PP-1027 where they could be;
  PP-1027 keeps the run window, the set rules, the real recorded choices
  and committing the real files.
- Moved the derivation of the baseline `main` run, the check source runs
  and the lane source runs here, since the task computes them from the
  set; PP-1027 decides which runs are in the set.
- Added the `runtime-pin-guard.yml` run and the runs left out to the
  recorded choices, since the task cannot find them in the copies alone;
  PP-1027 says which `runtime-pin-guard.yml` run to record.
- Added a criterion for the derived runs, so the fixture shows the
  baseline `main` run and check source run rules, which PP-1027 had
  checked only on the real runs.
- Blocked by PP-1020 only: the task reads the qualification records
  carry, so PP-1050's change to it does not block building against
  fixtures.

## References

- Source: `meta/work/PP-1027-record-the-ci-baseline-inventory.md`
- Review of the combined item: `meta/reviews/work/PP-1027-record-the-ci-baseline-inventory-review-1.md`
- Epic: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Related: PP-1020 (`meta/work/PP-1020-build-the-ci-timing-tool.md`, PR
  #319, and `tasks/README.md` "CI timing"), PP-1015
  (`meta/measurements/PP-1014-experiment-ledger.md`), PP-1029, PP-1049
  (`meta/work/PP-1049-check-coverage-against-the-baseline-inventory.md`)
