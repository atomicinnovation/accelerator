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
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed", "work-item:PP-1015", "work-item:PP-1029", "work-item:PP-1039", "work-item:PP-1033"]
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
as it stands. It is taken from named qualifying pull-request and `main`
runs made after PP-1045 merged and before any improvement merges other
than the epic's [1], the cargo cache fix (PP-1039), and [2], the
prerelease race fix (PP-1033). It is committed under `meta/measurements/`
as an index document and a machine-readable inventory file, with a new
operator-run `measure:` task that regenerates both offline. PP-1049's
coverage check reads the machine-readable file to judge later runs' tests
and non-test checks, and each gate-change entry in the experiment ledger
names baseline tests by their references and baseline checks by their
keys.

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
a 3-CPU runner, and a green result; for `main` it is a run with its
prerelease. PP-1050, which blocks this item, makes the tool's
qualification of a `main` run match that condition: it judges the
prerelease and the jobs it needs, not the release approval. So a run the
tool records as qualifying meets this item's condition, and PP-1049 can
rely on the recorded qualification alone without loosening it.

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
  applying gate-change test mappings to the ledger and this inventory, and
  expects this item to commit the records that must last.
- PP-1050, which blocks this item, fixes the tool's `main`-run qualification, without which no
  green `main` run since PP-1045 qualifies (see Open Questions).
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
  improvement other than [1] (PP-1039) and [2] (PP-1033). The tooling,
  precondition and probe children (PP-1045, PP-1020, PP-1015, PP-1029,
  PP-1046, PP-1034, PP-1043, PP-1037, PP-1049, PP-1050) are not
  improvements;
  neither is a fix to PP-1045's contract raised by this item.
- A pull-request run counts only when its branch contains no PP-1014
  improvement other than [1] and [2]. Experiment runs on `ci-experiment/`
  branches are not in the set.
- If a fix to PP-1045's contract merges, only runs on commits containing
  that fix's merge commit are used.
- At least 5 qualifying pull-request run attempts and at least 5
  qualifying `main` run attempts, each `main` run with its published
  prerelease. Five is the decision rule's smallest arm, so the inventory's
  spreads are of the grade the rule judges. In both pipelines a re-run
  attempt counts as its own run, as the tool treats it.
- Names every run by `<run-id>/<attempt>`, with its event, commit, pull
  request where it has one, date, qualification as the tool records it,
  and, for `main` runs, whether its commit contains PP-1033's merge. Runs
  read but left out are listed with the tool's reasons.
- The **baseline commit** is the commit of the latest `main` run in the
  set. Test identities are taken from that run.

### What the inventory holds

- **Tests.** Every lane of the baseline commit's `main` run, with every
  test it ran by identity, under the tool's identity rule: the attempts of
  a retried test are one test; a `test:unit:visualiser` test is its
  feature-set pass and its name; a single-check leaf, such as
  `test:integration:fixture-size`, is one test named by its leaf. Each
  test is one entry, keyed by its leaf and identity, listing the OSes it
  runs on. For each leaf run on more than one OS, the identities found on
  only one of them are listed.
- **References.** Each entry carries one stable reference per OS it runs
  on, made of its leaf, that OS and its identity, by which a ledger entry
  and a later coverage mapping name the test on that platform. A test run
  on ubuntu and macOS has two references under one entry.
- **Lane counts.** Each lane's test count at the baseline commit, which
  equals both the number of references it holds and the count its
  runner's summary reports as run; and each lane's count in every other
  run of the set, with that run's commit.
- **Lanes per pipeline.** Which lanes, by leaf and OS, pull-request runs
  and `main` runs each run, with any difference between the two listed,
  and any lane only some of a pipeline's runs in the set ran listed with
  those runs. Each lane each pipeline runs carries its **baseline count**
  and the run that count is taken from: the baseline commit's `main` run
  where that run ran the lane, and otherwise the lane's baseline
  pull-request run.
- **Pull-request-only lanes.** For a lane that pull-request runs in the set
  ran and the baseline commit's `main` run did not, the inventory names its
  **baseline pull-request run**, one per such lane: the latest qualifying
  pull-request run in the set that ran it, by `<run-id>/<attempt>`. That
  run gives the lane's tests, references and baseline count, under the
  same identity rule, and the same contract break applies to it as to a
  `main` lane (see "Where and how"). Each such reference names its run.
- **Checks.** Every job each pipeline runs, with its OS, its steps by the
  workflow command each runs (`run:` or `uses:`, as the tool records it)
  and the mise tasks it runs, so that a check that is not a test lane,
  such as a format, lint, type, licence, audit, architecture or
  attribution check or a prerelease artefact gate, is listed by identity
  and platform. A **baseline check** is keyed at PP-1049's unit: its OS
  and either a mise task that is not a `test:*` leaf, as a record's job
  `tasks` names it, or, for a step that runs no mise task, the step's
  command as the record names it. Each is listed once per key, with the
  pipelines and scheduled workflows, by file, it ran in, and the jobs
  that ran it, which are reported but are not part of its key. The push-only jobs of `main` runs are included. A job in
  `main.yml` at the baseline commit that no run in the set ran
  (`approve-release`, `release`, `build-docs`, `deploy-docs`) is listed
  from the workflow file, marked as not run, with the reason.
- **Scheduled checks.** The scheduled `runtime-pin-guard.yml` workflow is
  listed with every job, its OS, steps and mise tasks, and its baseline
  checks under the same key, from its latest run
  before the baseline commit's `main` run, named by `<run-id>/<attempt>`
  and read with the tool, so that moving time-driven checks to a schedule
  (PP-1024) is judged against a complete list.
- **Figures.** For each pipeline, over its qualifying runs, the median,
  minimum and maximum of each job's queue and execution time and each
  task's `Finished in` time and third-party crate count, per stratum
  (ubuntu, and macOS on 3 CPUs). The critical path, which crosses OSes, is
  given in the macOS 3-CPU stratum as the tool records it: execution along
  the path, with runner queue and release-lock wait as separate figures,
  and the wall time to `CI passed` for pull-request runs, and to the
  published prerelease for `main` runs. Each job's CPU count and
  Rust-cache restore and save state are listed per run.
- **Bonus data.** A run with a macOS job on 5 CPUs does not qualify. It is
  listed among the runs left out, and its macOS jobs' figures are given in
  a separate macOS 5-CPU section, never mixed into a 3-CPU stratum.
- Every figure comes from the tool's records or its comparison code; none
  is transcribed by hand. A figure the tool records as not reported stays
  not reported, with its reason.

### Where and how

- Committed under `meta/measurements/`, next to the experiment ledger:
  the index document `PP-1014-baseline-inventory.md`, holding the runs,
  the baseline commit, the lanes and counts, the checks and the figures;
  and `PP-1014-baseline-inventory.json`, the machine-readable inventory
  that PP-1049's coverage check and coverage mappings read.
- `PP-1014-baseline-inventory.json` is a versioned document holding:
  - the baseline commit and the baseline `main` run, and every run in the
    set by `<run-id>/<attempt>` with its event and commit;
  - every baseline test entry with its leaf, identity, OSes and
    references, each reference naming the run it was taken from;
  - for each pipeline, each lane it runs, by leaf and OS, with its
    baseline count and the run that count is taken from, marking any
    lane only some of that pipeline's runs in the set ran;
  - each pull-request-only lane's baseline pull-request run;
  - every baseline check by its key, with the pipelines and scheduled
    workflows, by file, it ran in, the jobs that ran it, and, for a check
    only a job no run ran holds, a not-run marker with the reason.
- A new operator-run `measure:` task assembles both files from the runs'
  saved copies, with no network access and no API request, byte for byte.
  Like the rest of the namespace it is kept out of `check`, `default` and
  every workflow, and it is documented in `tasks/README.md` beside "CI
  timing". Its internal design is for the plan.
- Reading the runs stays within the epic's budget of 1,000 GitHub API
  requests an hour, and costs no CI minutes.
- Changes no test, check, workflow or gate.
- A lane whose identities the tool records as not reported, or whose
  count disagrees with its runner's summary, breaks PP-1045's contract.
  It is raised as its own bug, which blocks this item, and fixed before
  the inventory is recorded, never recorded around.

### Out of scope

- Checking later runs' tests and non-test checks against the inventory
  and applying gate-change mappings to it, which PP-1049 owns.
- Recording gate changes, which each gate-change item does in the ledger.
- Preserving the raw saved copies past GitHub's log expiry, which
  PP-1029's preservation mechanism covers (see Dependencies).

## Acceptance Criteria

- [ ] Given the committed inventory, then it names at least 5 qualifying
      pull-request run attempts and at least 5 qualifying `main` run
      attempts, each `main` run with its published prerelease; each run is
      named with its event, commit, pull request where it has one, date and
      qualification, and its record marks it qualifying; every run is on a
      commit that contains `2022045a`, was made before the first merge of
      an improvement other than [1] and [2], and for a pull-request run is
      on a branch with no such improvement; each `main` run says whether
      its commit contains PP-1033's merge; the baseline commit is the
      commit of the latest `main` run in the set; and every run read but
      left out is listed with the tool's reasons.
- [ ] Given the baseline commit's `main` run, then the inventory lists
      every lane with every test identity it ran; each lane's count equals
      both its number of references and its runner's reported count; and
      no lane's identities are recorded as not reported.
- [ ] Given a lane that pull-request runs in the set ran and the baseline
      commit's `main` run did not, then the inventory names its baseline
      pull-request run, the latest qualifying pull-request run in the set
      that ran it, and lists every test identity that run's lane ran, with
      a count equal to both its number of references and its runner's
      reported count; given no such lane, then the inventory says there is
      none.
- [ ] Given a test the baseline runs on both ubuntu and macOS, then it is
      one entry listing both OSes and carrying one reference per OS; given
      a lane on one OS only, such as `test:e2e:visualiser:docker`'s, then
      its entries list only that OS and carry one reference; every
      reference is unique across the inventory and names the run it was
      taken from; the number of references equals the sum of the lanes'
      baseline counts, pull-request-only lanes included; and for each leaf
      run on both OSes, the identities found on only one OS are listed.
- [ ] Given each lane and each run in the set, then the inventory lists
      the lane's count in that run with the run's commit, equal to the
      run's record, or the record's not-reported reason.
- [ ] Given `main.yml` at the baseline commit, then every job in it is
      listed: each job a run in the set ran with its OS, CPU count,
      Rust-cache restore and save state per run, steps and mise tasks, and
      each job no run ran marked as not run with the reason. The lanes each
      pipeline runs are listed by leaf and OS, with any difference between
      pull-request and `main` runs named.
- [ ] Given each job listed, then each of its checks is listed once per
      key, OS and either a mise task that is not a `test:*` leaf or, for a
      step that runs no mise task, the step's command, as the record names
      them, with the pipelines and scheduled workflows it ran in and the
      jobs that ran it; no `test:*` leaf is listed as a check; and a check
      held only by a job no run ran is marked as not run with the reason.
- [ ] Given `runtime-pin-guard.yml`, then its latest run before the
      baseline commit's `main` run is named, read with the tool, and every
      job in it is listed with its OS, steps and mise tasks, and its checks
      under the same key, marked as running in `runtime-pin-guard.yml`.
- [ ] Given the inventory's runs, then for each pipeline it reports, per
      stratum, the median, minimum and maximum of every job's queue and
      execution time and every task's `Finished in` time and third-party
      crate count, and in the macOS 3-CPU stratum the critical path, with
      runner queue and release-lock wait as separate figures, each equal to
      what the tool computes for the same runs; every value the tool
      records as not reported is shown with its reason; and runs with a
      5-CPU macOS job are listed apart.
- [ ] Given `PP-1014-baseline-inventory.json`, then a program reads its
      format version; the baseline commit, the baseline `main` run and
      every run in the set with its event and commit; and every test
      entry's leaf, identity, OSes and references with each reference's
      run; and they equal those in `PP-1014-baseline-inventory.md`.
- [ ] Given `PP-1014-baseline-inventory.json`, then a program reads, for
      each pipeline and OS, every lane that pipeline runs, with its
      baseline count and the run that count is taken from, and any lane
      only some of its runs ran; each count equals the lane's number of
      references taken from that run, and they equal those in the index
      document.
- [ ] Given `PP-1014-baseline-inventory.json`, then a program reads each
      pull-request-only lane's baseline pull-request run, and every
      baseline check's OS, mise task or step command, pipelines and
      scheduled workflows, jobs, and any not-run marker with its reason;
      and they equal those in the index document.
- [ ] Given a clean checkout and, within GitHub's log retention, the
      named runs fetched with `measure:ci-run` (or, after it, the copies
      PP-1029 preserves), when the documented `measure:` task runs with no
      network access, then it reproduces both committed files byte for
      byte and reports `API requests: 0`.
- [ ] Given the tool's request counts for reading the runs, then no hour
      exceeds 1,000 API requests.
- [ ] The change touches no file under `.github/workflows/` and no test
      other than the new task's own; the new task is absent from `check`,
      `default` and every workflow; and `mise run` exits 0.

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
  raised here against PP-1045's contract.
- Blocks: PP-1022, PP-1021, PP-1041, PP-1024, PP-1017, PP-1028, PP-1030,
  PP-1038, PP-1040, PP-1016, PP-1031, PP-1025, PP-1018, PP-1032, PP-1026,
  PP-1042, PP-1023, PP-1035, PP-1019, PP-1036: every improvement other
  than [1] and [2], so none merges before the baseline is recorded; and
  PP-1049, the coverage check, which reads the machine-readable inventory
  to check later runs' tests, non-test checks and lane counts.
- PP-1015: the ledger's "Gate change" entries name the baseline tests a
  replacement covers by this inventory's references.
- PP-1029: the baseline runs' saved copies should be preserved by the
  same mechanism as the reference runs' copies, in PP-1020's `copy.json`
  layout, so that the inventory can be regenerated after GitHub expires
  their logs, about 90 days after each run. PP-1029's refinement should
  add the baseline runs to its scope. Recording does not wait on it.
- PP-1039 [1] has merged; PP-1033 [2] may merge during the window, and
  the inventory names which `main` runs come before and after it.
- The organisation's Actions budget: the epic expects it to run out
  between 22 and 28 December, which makes the Actions cache read-only.
  The user raises it so that the cache stays writable through the window;
  each run's Rust-cache save state shows whether it did.
- Reading the runs needs a `gh` login that can read the repository's
  Actions, as the tool requires.
- Timing risk: every improvement waits on this item, and gathering 5
  qualifying `main` runs takes 5 merges whose macOS jobs land on 3-CPU
  runners.

## Assumptions

- A test's identity is the same on ubuntu and macOS, so the OSes a test
  runs on can be found by matching identities across a leaf's lanes. The
  identities found on only one OS are listed, so a break in this
  assumption shows.
- Enough merges reach `main` in the window, with macOS jobs on 3-CPU
  runners, to give 5 qualifying `main` runs without waiting long.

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
  have it fail; the baseline `main` run still needs that lane's
  identities, as the second criterion requires.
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
  branches' changes; other runs contribute counts and figures.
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
