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
blocks: ["work-item:PP-1022", "work-item:PP-1021", "work-item:PP-1041", "work-item:PP-1024", "work-item:PP-1017", "work-item:PP-1028", "work-item:PP-1030", "work-item:PP-1038", "work-item:PP-1040", "work-item:PP-1016", "work-item:PP-1031", "work-item:PP-1025", "work-item:PP-1018", "work-item:PP-1032", "work-item:PP-1026", "work-item:PP-1042", "work-item:PP-1023", "work-item:PP-1035", "work-item:PP-1019", "work-item:PP-1036"]
blocked_by: ["work-item:PP-1020", "work-item:PP-1045"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed", "work-item:PP-1015", "work-item:PP-1029", "work-item:PP-1039", "work-item:PP-1033"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "measurement", "confidence"]
last_updated: "2026-12-21T01:49:11+00:00"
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
PP-1014 epic judges coverage against: every test in every lane by identity,
every check every job runs, the platforms each runs on, and each lane's
test count, together with the per-job, per-task and critical-path figures
of the pipeline as it stands. It is taken from named qualifying
pull-request and `main` runs made after PP-1045 merged and before any
improvement other than [1] and [2] merges, and committed under
`meta/measurements/`. Gate-change decisions, starting with PP-1022, and the
epic's coverage criterion then map every baseline test to where it still
runs, and judge lane counts against it.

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

A **qualifying run** has every required job completed, every macOS job on
a 3-CPU runner, and a green result; for `main` it includes the run's
prerelease.

What makes the inventory possible now:

- PP-1045 merged in PR #314 (merge commit `2022045a`, 20 December 2026).
  Every job prints `logical CPUs (psutil): <n>`, and every lane names each
  test it runs once. On the first `main` run after it, `50686327383`, all
  24 completed jobs report a CPU count, and on all 44 lane instances the
  tests named equal the distinct names and the runner's summary count.
  Earlier runs cannot serve: most jobs report no CPU count, and the
  Playwright and Vitest lanes name no passing tests, so the tool records
  their identities as not reported.
- PP-1020 (PR #319) provides `measure:ci-run`, which saves a run's raw API
  responses and logs as a copy under
  `.accelerator-measure/ci/<run-id>/attempt-<n>/` and builds a versioned
  record from the copy alone; `measure:compare-ci`, which reports each
  job's, task's and lane's median, minimum and maximum within one OS and
  CPU-count stratum and applies the decision rule; and
  `measure:check-ci-accuracy`. A record holds, per job, its OS, runner
  labels, CPU count, queue and execution times, conclusion and steps; per
  mise task, its `Finished in` time, outcome and third-party crates; per
  lane, every test identity, the count and the runner's reported count;
  the Rust-cache state; the critical paths; and the run's qualification
  with every reason it fails. PP-1020 leaves applying gate-change test
  mappings to the ledger and this inventory, and expects this item to
  commit the records that must last.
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
  merge commit `2022045a`, and made before the first merge of any PP-1014
  improvement other than [1] (PP-1039) and [2] (PP-1033). The tooling and
  precondition children (PP-1045, PP-1020, PP-1015, PP-1029, PP-1046) are
  not improvements.
- At least 5 qualifying pull-request run attempts and at least 5
  qualifying `main` runs, each `main` run with its published prerelease.
  Five is the decision rule's smallest arm, so the inventory's spreads are
  of the grade the rule judges. A re-run attempt of a pull-request run
  counts as its own run.
- Names every run by `<run-id>/<attempt>`, with its event, commit, pull
  request where it has one, date and qualification as the tool records
  it. Runs read but left out are listed with the tool's reasons.
- The **baseline commit** is the commit of the latest `main` run in the
  set. Test identities are taken from that run.

### What the inventory holds

- **Tests.** Every lane of the baseline commit's `main` run, on each OS,
  with every test it ran by identity, under the tool's identity rule: the
  attempts of a retried test are one test; a `test:unit:visualiser` test
  is its feature-set pass and its name; a single-check leaf, such as
  `test:integration:fixture-size`, is one test named by its leaf. Each
  test is listed once, with the OSes it runs on.
- **References.** Each baseline test has a stable reference, made of its
  leaf, its OS and its identity, by which a ledger entry and a later
  coverage mapping name it.
- **Lane counts.** Each lane's test count at the baseline commit, which
  equals both the number of identities it lists and the count its
  runner's summary reports as run, and each lane's count in every other
  run of the set, with that run's commit.
- **Lanes per pipeline.** Which lanes pull-request runs and `main` runs
  each run, on which OS, with any difference between the two listed.
- **Checks.** Every job each pipeline runs, with its OS, its steps by
  workflow command and the mise tasks it runs, so that a check that is
  not a test lane, such as a format, lint, type, licence, audit,
  architecture or attribution check or a prerelease artefact gate, is
  listed by identity and platform. The push-only jobs of `main` runs are
  included. A job in `main.yml` at the baseline commit that no run in the
  set started (`approve-release`, `release`, `build-docs`, `deploy-docs`)
  is listed from the workflow file, marked as not run, with the reason.
- **Scheduled checks.** The scheduled `runtime-pin-guard.yml` workflow is
  listed with its checks, from its latest run read with the tool, so that
  moving time-driven checks to a schedule (PP-1024) is judged against a
  complete list.
- **Figures.** For each pipeline and stratum (ubuntu, and macOS on 3
  CPUs), the median, minimum and maximum over the qualifying runs of each
  job's queue and execution time, each task's `Finished in` time and
  third-party crate count, and the critical path: to `CI passed` for
  pull-request runs, and from the merge push to the published prerelease
  for `main` runs, with runner queue and release-lock wait reported
  apart. Each job's CPU count and Rust-cache restore and save state are
  listed per run. Runs with a macOS job on 5 CPUs are listed apart as
  bonus data and never mixed into a 3-CPU stratum.
- Every figure comes from the tool's records or comparisons; none is
  transcribed by hand. A figure the tool records as not reported stays
  not reported, with its reason.

### Where and how

- Committed under `meta/measurements/`, next to the experiment ledger: an
  index document, `PP-1014-baseline-inventory.md`, holding the runs, the
  baseline commit, the lanes and counts per OS, the checks and the
  figures; and a machine-readable file of the baseline tests, each with
  its reference and OSes, for coverage mappings to read.
- A documented command regenerates the committed inventory from the runs'
  saved copies with no network access, byte for byte, making no API
  request.
- Reading the runs stays within the epic's budget of 1,000 GitHub API
  requests an hour, and costs no CI minutes.
- Changes no test, check, workflow or gate.
- A lane whose identities the tool records as not reported, or whose
  count disagrees with its runner's summary, breaks PP-1045's contract.
  It is raised as its own bug and fixed before the inventory is recorded,
  never recorded around.

### Out of scope

- Checking later runs against the inventory and applying gate-change
  mappings to it (see Open Questions).
- Recording gate changes, which each gate-change item does in the ledger.
- Preserving the raw saved copies past GitHub's log expiry, which
  PP-1029's preservation mechanism covers (see Dependencies).

## Acceptance Criteria

- [ ] Given the committed inventory, then it names at least 5 qualifying
      pull-request run attempts and at least 5 qualifying `main` runs,
      each with its published prerelease; each run's record marks it
      qualifying; every run is on a commit that contains `2022045a` and
      was made before the first merge of an improvement other than [1]
      and [2]; and every run read but left out is listed with the tool's
      reasons.
- [ ] Given the baseline commit's `main` run, then the inventory lists
      every lane on every OS with every test identity it ran; each lane's
      count equals both its number of identities and its runner's
      reported count; and no lane's identities are recorded as not
      reported.
- [ ] Given a test the baseline runs on both ubuntu and macOS, then it is
      listed once with both OSes; given a lane that runs on one OS only,
      such as `test:e2e:visualiser:docker`, then its tests list only that
      OS; and every test carries a reference made of its leaf, OS and
      identity, unique across the inventory.
- [ ] Given `main.yml` at the baseline commit, then every job in it is
      listed: each job a run in the set started with its OS, CPU count,
      steps and mise tasks, and each job no run started marked as not run
      with the reason. The lanes each pipeline runs are listed per OS, with
      any difference between pull-request and `main` runs named.
- [ ] Given the scheduled `runtime-pin-guard.yml` workflow, then its
      latest run is read with the tool and its checks are listed.
- [ ] Given the inventory's runs, then for each pipeline it reports, per
      stratum, the median, minimum and maximum of every job's queue and
      execution time, every task's `Finished in` time and third-party
      crate count, and the critical path, with runner queue and
      release-lock wait apart for `main` runs, each equal to what the
      tool reports for the same runs; and runs with a 5-CPU macOS job are
      listed apart.
- [ ] Given the runs' saved copies and no network access, when the
      documented regeneration command runs, then it reproduces the
      committed inventory byte for byte and reports `API requests: 0`.
- [ ] No test, check, workflow or gate is changed, and `mise run` exits 0.

## Open Questions

- Who checks later runs against the inventory? PP-1020 leaves applying
  gate-change test mappings to the ledger and this inventory, but no item
  builds the check that, given the inventory, the ledger's gate-change
  mappings and a set of runs, lists every baseline test no longer running
  on its platforms. The options:
  1. A new child, "Check coverage against the baseline inventory",
     blocking the first gate change to merge (PP-1022, PP-1024) and the
     evidence cases of PP-1018 and PP-1031. Recommended: it keeps this
     item small, so the twenty items it blocks are released sooner.
  2. Build the check in this item. It widens the item that every
     improvement waits on.
  3. Leave each gate-change item to map by hand. It conflicts with the
     epic's rule that every figure comes from the tool.
- How is a baseline test that later disappears through ordinary work,
  removed or renamed by a change that is not a gate change, accounted
  for? The epic's criterion reads as if it must still run. Paired
  experiment arms share a base commit, so they are unaffected; the
  epic-close check is not. A possible rule: such a test is accounted for
  when the commit that removed or renamed it is named and is not a CI
  change. This is for the epic and the coverage check to settle; the
  inventory records each run's commit so either rule can be applied.

## Dependencies

- Blocked by: PP-1020, the CI timing tool (PR #319), which records the
  runs; PP-1045, done, whose CPU-count line and test names the inventory
  reads.
- Blocks: PP-1022, PP-1021, PP-1041, PP-1024, PP-1017, PP-1028, PP-1030,
  PP-1038, PP-1040, PP-1016, PP-1031, PP-1025, PP-1018, PP-1032, PP-1026,
  PP-1042, PP-1023, PP-1035, PP-1019, PP-1036: every improvement other
  than [1] and [2], so none merges before the baseline is recorded.
- PP-1015: the ledger's "Gate change" entries name the baseline tests a
  replacement covers by this inventory's references.
- PP-1029: the baseline runs' saved copies should be preserved by the
  same mechanism as the reference runs' copies, in PP-1020's `copy.json`
  layout, so that the inventory can be regenerated after GitHub expires
  their logs, about 90 days after each run. PP-1029's refinement should
  add the baseline runs to its scope. Recording does not wait on it.
- PP-1039 [1] has merged; PP-1033 [2] may merge during the window, and
  the inventory names which `main` runs come before and after it.
- Timing risk: every improvement waits on this item, and gathering 5
  qualifying `main` runs takes 5 merges whose macOS jobs land on 3-CPU
  runners.

## Assumptions

- A test's identity is the same on ubuntu and macOS, so the OSes a test
  runs on can be found by matching identities across a lane's OS legs.
- Enough merges reach `main` in the window, with macOS jobs on 3-CPU
  runners, to give 5 qualifying `main` runs without waiting long.

## Technical Notes

- Commands: `mise run measure:ci-run -- <run-id>[/<attempt>]` reads a run
  and writes its record to
  `.accelerator-measure/ci/<run-id>/attempt-<n>/record.json`;
  `--offline` rebuilds it without a request. `measure:compare-ci` with
  `--os ubuntu`, or `--os macos --cpus 3`, and `--qualifying-only` gives
  per-arm spreads for every `job:`, `task:`, `crates:` and `lane:` figure
  and the critical path; `--json` prints them as a versioned document.
  Whether the inventory is assembled from those outputs by a small new
  `measure:` task, kept out of `check`, `default` and every workflow like
  the rest of the namespace, is for the plan.
- Runner formats behind the identities: pytest `-v` node IDs, nextest and
  libtest test paths, `node --test` TAP names, Playwright `list` and
  Vitest `verbose` file and title paths.
- Size: at PP-1045's run the lanes held about 8,850 nextest, 6,880
  pytest, 2,720 Vitest, 580 Playwright, 740 visualiser and 160 TAP tests
  on each OS that runs them, so the test file lists each test once with
  its OSes rather than once per run.
- `main` run `50686327383`, the first after PP-1045's merge, is a
  candidate `main` run if it qualifies.

## Drafting Notes

- Kept the kind as task and the priority as high: every improvement but
  [1] and [2] waits on it.
- Took the window's start as runs on commits containing PP-1045's merge,
  since earlier runs lack CPU counts and Playwright and Vitest test names,
  and defined the improvements that close it as every child other than
  [1], [2] and the tooling and precondition children.
- Required at least 5 qualifying runs per pipeline, the decision rule's
  smallest arm, rather than the post-merge check's 8, so that the window
  closes sooner while the spreads stay of decision-rule grade.
- Took test identities from one `main` run at a named baseline commit
  rather than a union over runs, because pull-request runs test their own
  branches' changes; other runs contribute counts and figures.
- Added stable test references, the lanes each pipeline runs, the jobs no
  baseline run started, and the scheduled workflow, so that ledger
  entries, the evidence cases for [16] and [19] and PP-1024's schedule
  move can each name what they affect.
- Required byte-for-byte offline regeneration, so that the committed
  inventory is shown to come from the tool.
- Treated a lane without identities as a PP-1045 defect to fix first,
  not something to record around, so the inventory never starts with a
  coverage hole.
- Left the coverage check out of scope and raised its owner as an open
  question, and asked PP-1029 to preserve the baseline runs' copies rather
  than committing raw logs here.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
- Related: PP-1020 (`meta/work/PP-1020-build-the-ci-timing-tool.md`, PR
  #319, and `tasks/README.md` "CI timing" on its branch), PP-1045
  (`meta/work/PP-1045-make-every-ci-job-report-its-cpu-count-and-every-test-lane.md`),
  PP-1015 (`meta/measurements/PP-1014-experiment-ledger.md`, PR #316),
  PP-1029, PP-1022, PP-1031, PP-1018, PP-1024
