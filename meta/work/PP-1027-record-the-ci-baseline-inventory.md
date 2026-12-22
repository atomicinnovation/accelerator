---
type: "work-item"
id: "PP-1027"
external_id: "PP-1027"
aliases: ["draft-bq6fn3"]
title: "Record the CI baseline inventory"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "ready"
kind: "task"
priority: "high"
parent: "work-item:PP-1014"
blocks: ["work-item:PP-1022", "work-item:PP-1021", "work-item:PP-1041", "work-item:PP-1024", "work-item:PP-1017", "work-item:PP-1028", "work-item:PP-1030", "work-item:PP-1038", "work-item:PP-1040", "work-item:PP-1016", "work-item:PP-1031", "work-item:PP-1025", "work-item:PP-1018", "work-item:PP-1032", "work-item:PP-1026", "work-item:PP-1042", "work-item:PP-1023", "work-item:PP-1035", "work-item:PP-1019", "work-item:PP-1036", "work-item:PP-1049"]
blocked_by: ["work-item:PP-1020", "work-item:PP-1045", "work-item:PP-1050", "work-item:PP-1051"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed", "work-item:PP-1015", "work-item:PP-1029", "work-item:PP-1039", "work-item:PP-1033", "work-item:PP-1034"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "measurement", "confidence"]
last_updated: "2026-12-22T21:23:38+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1027: Record the CI baseline inventory

**Kind**: Task
**Status**: Ready
**Priority**: High
**Author**: Toby Clemson

## Summary

Record, with the CI timing tool (PP-1020) and the baseline inventory
generator (PP-1051), the baseline inventory that the PP-1014 epic judges
coverage against: every test in every lane by identity, each with a
stable reference per OS; every check every job runs, with its platforms;
the lanes each pipeline runs and each lane's test count; the per-job,
per-task and critical-path figures of the pipeline as it stands; and the
checks of the scheduled `runtime-pin-guard.yml` workflow.

It is taken from named qualifying pull-request and `main` runs. Each run
is on a commit that contains PP-1045's merge. Each run attempt started
before the first merge of any improvement other than the epic's [1] (the cargo
cache fix, PP-1039) and [2] (the prerelease race fix, PP-1033).

This item chooses and fetches the runs, records the operator's choices
about them, runs PP-1051's `measure:` task over them, and commits the two
inventory files and the recorded choices under `meta/measurements/`.
What the inventory holds, how it is derived from the runs and how it
regenerates are PP-1051's.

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
`measure:` tasks. The **baseline `main` run**, the **check source runs**,
the **lane source runs**, the **inventory** and the **operator's recorded
choices** are as PP-1051 defines them.

A **qualifying run** is one the tool records as qualifying: every **judged job**
completed successfully and every `macos-latest` job in the run that ran, judged
or not, ran on a 3-CPU runner. The Intel runner class (`macos-15-intel`, the
`macos-intel` smoke job, fixed at 4 CPUs) is outside this rule. The tool's own
qualification applies the rule to judged jobs only. The inventory generator
applies it to every `macos-latest` job and refuses a run in the set that breaks
it. For a pull-request run the judged jobs are `CI passed` and the
jobs it needs; for a `main` run they are the job that publishes the prerelease
and the jobs it needs, as PP-1050 makes the tool record them. PP-1050, which
blocks this item, makes the tool judge a `main` run that way, not on the release
approval, so PP-1049 can rely on the recorded qualification alone without
loosening it. A job outside that closure, such as the push-only
`check-measure-harness`, does not affect whether a run qualifies.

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
  record from the copy alone, and records the run's qualification with
  every reason it fails.
- PP-1051, which blocks this item, builds the shared inventory module and
  the `measure:` task that turns the copies and the recorded choices into
  the two inventory files.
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
  precondition and probe children (PP-1045, PP-1020, PP-1051, PP-1015,
  PP-1029, PP-1046, PP-1034, PP-1043, PP-1037, PP-1049, PP-1050) are not
  improvements. Nor are PP-1044, which verifies [1], and PP-1047, which
  fixes lanes that failed during concurrent builds and changes no gate;
  neither carries an improvement number in the epic. Nor is a fix to
  PP-1045's contract raised by this item.
- PP-1034, the probe of macOS runner labels and sizes [15], changes no
  runner label in `main.yml` before the cut-off, so every run in the set
  ran on the labels the baseline describes.
- A pull-request run counts only when its branch contains no PP-1014
  improvement other than [1] and [2]. Experiment runs on `ci-experiment/`
  branches are not in the set.
- If a fix to PP-1045's contract merges for a break found in a lane
  source run, only runs on commits containing that fix's merge commit are
  used, and the set, the baseline `main` run and every lane source run
  are chosen again from them. A fix for a break found only in another run
  does not reset the window.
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
- A run with a `macos-latest` job on other than 3 CPUs does not qualify.
  It is listed among the runs left out, and PP-1051's task gives it in
  its macOS sections off 3 CPUs.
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
  that runner contention behind its queue figures is visible. Those runs
  are every run on a `ci-experiment/` branch and every run of a workflow
  those items added, as the operator's listing showed them; the index
  lists them with their spans.
- The index lists every GitHub API read the operator made for the
  inventory, failed ones included: each `measure:ci-run` fetch with the
  `<run-id>/<attempt>` it fetched, and any other read, such as listing
  runs; each with its start and end times and its request count, as the
  tool's `API requests` line or GitHub's rate-limit use before and after
  reports it, so the hourly budget can be checked.
- Work outside the epic that changes workflows or tasks may merge during
  the window. It is allowed: each lane's identities come from its one
  lane source run, which is named with its commit, and each run's lane
  counts carry that run's commit.
- **The scheduled run.** The `runtime-pin-guard.yml` run recorded is its
  latest run created before the baseline `main` run, named by
  `<run-id>/<attempt>` and read with the tool, so that moving time-driven
  checks to a schedule (PP-1024) is judged against a complete list. A
  `workflow_dispatch` run of `runtime-pin-guard.yml` counts the same as a
  scheduled run of it.

### Recording

- The operator fetches every run the inventory names with
  `measure:ci-run`, records the operator's choices in PP-1051's format,
  runs PP-1051's `measure:` task, and commits under `meta/measurements/`
  the index document `PP-1014-baseline-inventory.md`, the inventory file
  `PP-1014-baseline-inventory.json` with its per-leaf test files under
  `PP-1014-baseline-inventory/tests/`, and the recorded choices, exactly
  as the task wrote them. The inventory is stored in format version 2,
  which holds each baseline test once, in a file per leaf; format version
  1 held 23,498,606 bytes, format version 2 holds 5,756,112 bytes.
- This item's reading of the runs stays within 1,000 GitHub API requests
  in any hour, the epic's budget, and costs no CI minutes, since it only
  reads runs that already happened.
- A lane whose identities the tool records as not reported, or whose
  count disagrees with its runner's summary, breaks PP-1045's contract.
  In a lane source run, the operator raises it as its own bug and adds
  that bug to this item's `blocked_by`, and it is fixed before the
  inventory is recorded, never recorded around. In any other run of the
  set, the lane's count is shown with the tool's reason and the bug the
  operator raises against PP-1045, which does not block recording, since
  that run supplies no identity.
- Changes or removes no existing test, check, workflow or gate, and adds
  no code beyond the recorded choices' format version 2, the
  generator's checks over the copies, which this item makes once PP-1051
  has merged, and the inventory's format version 2.

### Out of scope

- The inventory model, its text forms and the generator, which PP-1051
  builds, apart from the inventory's stored form, which this item changes
  to format version 2.
- Checking later runs' tests and non-test checks against the inventory
  and applying gate-change mappings to it, which PP-1049 owns.
- Recording gate changes, which each gate-change item does in the ledger.
- Preserving the raw saved copies past GitHub's log expiry, which
  PP-1029's preservation mechanism covers (see Dependencies).

## Acceptance Criteria

- [x] Given the committed inventory, then it names at least 5 qualifying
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
      re-run attempt appears as its own `<run-id>/<attempt>`; and each
      pull-request run has its no-improvement evidence recorded.
- [x] Given the index, then it records the cut-off, the first
      improvement merge or that none had merged, with the PP-1014
      children checked and when; for each run in the set, the
      experiment, probe or harness runs, by `<run-id>/<attempt>`, that
      overlapped it, or that none did; and for each pull-request run, the
      patterns its no-improvement evidence searched.
- [x] Given every attempt of every `Main` workflow run whose time falls
      from the first run on a commit containing `2022045a` up to the
      cut-off the index records, as the listing taken at the recorded
      time showed them, then each is either in the set or listed as left out
      with the tool's reasons or the window rule it breaks; and a run with
      a `macos-latest` job on other than 3 CPUs is listed as left out.
- [x] Given the baseline `main` run, then the inventory lists every lane
      with every test identity it ran; each lane's
      count equals both its number of references and its runner's reported
      count; no lane's identities are recorded as not reported; and the
      baseline `main` run is a run in the set whose `check-measure-harness`
      job succeeded.
- [x] Given `runtime-pin-guard.yml`, then the run the inventory names is
      its latest run before the baseline `main` run, scheduled or
      `workflow_dispatch` alike, read with the tool.
- [x] Given `main.yml` at the baseline commit, then no runner label in it
      differs from the labels the runs in the set ran on.
- [x] Given the index, then it records a copy digest for every run the
      inventory names, in the set, left out or the `runtime-pin-guard.yml`
      run, and the operator's recorded choices are committed beside it.
- [x] Given a clean checkout, with its git history and the committed
      operator's choices, whether or not every pull-request commit is in
      that history, and copies of every run the inventory names
      whose digests equal those the index records, from the operator, from
      PP-1029's preservation, or fetched again with `measure:ci-run`
      within GitHub's log retention, when PP-1051's `measure:` task
      runs with no network access, then it reproduces every committed
      inventory file, the index and each per-leaf test file, byte for byte,
      and reports `API requests: 0`, so every invariant
      PP-1051's task enforces holds of the real inventory. A fetched copy whose
      digest differs, as when a release approval has since resolved, is
      inconclusive, not a failure; so for `main` runs this criterion is
      verified with the operator's or PP-1029's copies.
- [x] Given the API reads the index lists, failed ones included, each
      with its start and end times and request count, then there is a
      `measure:ci-run` fetch naming every run whose copy digest the index
      records; the reads include each saved listing page, pull request and
      experiment jobs page, and PP-1050's four fetches of the runs whose
      evidence copies the inventory reuses, each counted as its copy's
      saved responses plus 2, spanning from the previous copy's save to
      its own, and marked as bounds rather than measurements; and no
      60-minute window holds more than 1,000 requests,
      counting each read in full towards every window its start-to-end
      span overlaps.
- [x] Judged against `main`, the change touches only these:
  - the inventory file, its per-leaf test files, the index and the
    operator's recorded choices under `meta/measurements/`;
  - this work item, its research, plan, reviews and the plan's
    validation, and PP-1029's work item;
  - `tasks/shared/baseline_inventory/`;
  - the rename of `_cpu_reason` to `macos_cpu_reason` in
    `tasks/shared/ci_timing/qualification.py`, and its test in
    `tests/unit/tasks/shared/ci_timing/test_qualification.py`;
  - `tasks/shared/ci_timing/baseline_inventory.py`, its tests under
    `tests/unit/tasks/shared/ci_timing/` and its example fixture under
    `tests/unit/tasks/fixtures/ci-timing/`;
  - `UnwritableBaselineInventoryError` in
    `tasks/shared/ci_timing/errors.py`;
  - the `baseline-inventory` task's help in `tasks/measure.py`;
  - `tasks/README.md`, and the tests of its prose in
    `tests/unit/tasks/test_measure.py`;
  - PP-1051's fixture under `tests/unit/tasks/fixtures/baseline-inventory/`
    and the tests under `tests/unit/tasks/shared/baseline_inventory/`;
  - PP-1049's test builders and task test under
    `tests/unit/tasks/shared/baseline_coverage/`;
  - `.gitattributes`, which keeps the inventory files' bytes;
  - `.accelerator/state/integrations/linear/last-sync.json`, the sync
    state that syncing this item and PP-1029 writes;
  - the merges of `main`.

  The updates Dependencies asks of other items are made in those items.
- [ ] `mise run` exits 0.

## Open Questions

None is open. The question found on review on 2026-12-21, how a `main`
run qualifies while its stable release awaits approval, is answered by
PP-1050, raised as a bug that blocks this item: as the tool stood, it
judged a `main` run on its whole conclusion, so a run waiting on
`Approve release` never qualified, and the 5 qualifying `main` runs could
not be gathered. PP-1050 judges a `main` run on its prerelease and the
jobs that prerelease needs, which is this item's "a `main` run with its
prerelease". Runs are recorded once it merges. PP-1049's question on the
machine-readable output is answered by PP-1051's "Where and how" and its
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

The user settled the inventory's stored form on 2026-12-22: each baseline
test is stored once, with its per-OS references derived from the lane
sources, in a small inventory file listing one test file per leaf with
each file's digest. That is inventory format version 2, and PP-1049's
answers over it are byte for byte those over format version 1.

PP-1049, as refined and accepted the same day, checks the inventory's
non-test checks as well as its tests, and lane counts, which is why the
machine-readable file holds them.

The coordinator settled three questions on 2026-12-21, found while
planning this item:

- **Facts the recorded choices hold only as free text.** Each API read's
  span and request count, each overlapping run's attempt, the listing
  time and an unmerged ancestry marker must be machine-readable so the
  generator can check them. This item extends PP-1051's recorded choices
  to a format version 2, and adds the generator's checks over the copies,
  once PP-1051 has merged; PP-1051's own plan is not changed.
- **The macOS rule.** Every `macos-latest` job in a run of the set that
  ran, judged or not, ran on 3 CPUs, and the inventory generator checks
  it. The Intel runner class, fixed at 4 CPUs, is outside the rule. The
  tool's qualification keeps PP-1050's judged-jobs rule.
- **PP-1050's evidence copies.** Its four evidence copies, `50686327383`,
  `50708091811`, `50710528049` and `50716900970`, taken while their
  release approvals waited, are used as they are, with their digests
  fixed by PP-1050's `SHA256SUMS`. Nobody approves or rejects a release
  for this item, and no online read of those runs may replace them.

## Dependencies

- Blocked by: PP-1020, the CI timing tool (PR #319, merged), which records
  the runs; PP-1045, done, whose CPU-count line and test names the
  inventory reads; PP-1051, the inventory model and generator, which
  writes the files; PP-1050, which makes the tool qualify a `main` run on
  its prerelease, without which no `main` run qualifies; and any bug
  raised here against PP-1045's contract.
- Blocks: PP-1022, PP-1021, PP-1041, PP-1024, PP-1017, PP-1028, PP-1030,
  PP-1038, PP-1040, PP-1016, PP-1031, PP-1025, PP-1018, PP-1032, PP-1026,
  PP-1042, PP-1023, PP-1035, PP-1019, PP-1036: every improvement other
  than [1] and [2], so none merges before the baseline is recorded; and
  PP-1049, whose acceptance against the real baseline reads the committed
  inventory; its build waits only on PP-1051.
- PP-1034 [15] is not blocked by this item, since it is a probe, but it
  must not change a runner label in `main.yml` before this item's
  cut-off; its work item says so.
- Improvements split out later: the epic expects some improvements to be
  split at refinement (PP-1024 into flake fixes and a gate change, and
  PP-1018 and PP-1042 possibly into child epics). Every improvement child
  created from such a split, or added to PP-1014 later, takes
  `blocked_by: work-item:PP-1027` until the inventory is recorded; the
  owners of PP-1024, PP-1018 and PP-1042 carry the edge onto their
  splits.
- PP-1049's check of the inventory against its own baseline must read
  each lane from its lane source run, and its check of the checks must
  read each pipeline's check source run and the `runtime-pin-guard.yml`
  run, count a scheduled run as a place a check still runs, and treat a
  check with a not-run marker as not expected to run. PP-1049 also
  depends on PP-1050's `main`-run qualification. These updates belong in
  PP-1049 before its build starts.
- PP-1029: the baseline runs' saved copies should be preserved by the
  same mechanism as the reference runs' copies, in PP-1020's `copy.json`
  layout, so that the inventory can be regenerated after GitHub expires
  their logs, about 90 days after each run: from about late March 2027
  for the window's runs, and earlier for the `runtime-pin-guard.yml` run
  if it is older, so the deadline is set by the oldest run the inventory
  names. PP-1029's refinement should add to its scope every run this
  inventory names, the set, the runs left out and the
  `runtime-pin-guard.yml` run; PP-1029's requirements now say so.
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
  qualifying `main` runs takes 5 merges whose `macos-latest` jobs land
  on 3-CPU runners. PP-1034 probes how macOS runner sizes are assigned. If the
  runs come slowly, the operator reports progress to the epic's owner,
  who decides whether to keep waiting.

## Assumptions

- Enough merges reach `main` in the window, with `macos-latest` jobs on
  3-CPU runners, to give 5 qualifying `main` runs without waiting long.

## Technical Notes

- Commands: `mise run measure:ci-run -- <run-id>[/<attempt>]` reads a run
  and writes its record to
  `.accelerator-measure/ci/<run-id>/attempt-<n>/record.json`;
  `--offline` rebuilds it without a request. PP-1051's `measure:` task
  then builds the inventory from the copies and the recorded choices.
- `main` run `50686327383`, the first after PP-1045's merge, is a
  candidate `main` run if it qualifies.
- The only lane `main` runs that pull-request runs do not is
  `test:integration:measure`, in the push-only `check-measure-harness`
  job. PP-1050 leaves that job unjudged, so a qualifying `main` run may
  have it fail, which is why PP-1051 takes the baseline `main` run as the
  latest one whose `check-measure-harness` job succeeded.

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
- Required byte-for-byte offline regeneration, so that the committed
  inventory is shown to come from the tool.
- Treated a lane without identities as a PP-1045 defect to fix first,
  not something to record around, so the inventory never starts with a
  coverage hole.
- Left the coverage check out of scope; the user gave it to PP-1049 and
  settled how removed or renamed baseline tests count. Asked PP-1029 to
  preserve the baseline runs' copies rather than committing raw logs here.
- Over nine review passes this item grew to hold the inventory's model,
  its text forms, the generator and its tests as well as the recording,
  and did not converge (see the review). On 2026-12-21 it was split: the
  model and generator, with their requirements and criteria, moved to
  PP-1051, which blocks this item and PP-1049; this item keeps the run
  window, the set rules, qualification's reliance on PP-1050, the
  operator's real recorded choices, the not-improvements list, the 5-CPU
  runs, the scheduled-run rule and committing the files. The criteria on
  the real inventory that PP-1051's task enforces as invariants are
  checked here by regenerating the committed files with it.
- PP-1034 [15] stays a probe and not a blocked improvement; instead it
  may not change runner labels before the cut-off, which a criterion
  checks.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
- Review: `meta/reviews/work/PP-1027-record-the-ci-baseline-inventory-review-1.md`
- Generator: PP-1051 (`meta/work/PP-1051-build-the-baseline-inventory-model-and-generator.md`)
- Related: PP-1020 (`meta/work/PP-1020-build-the-ci-timing-tool.md`, PR
  #319, and `tasks/README.md` "CI timing"), PP-1045
  (`meta/work/PP-1045-make-every-ci-job-report-its-cpu-count-and-every-test-lane.md`),
  PP-1015 (`meta/measurements/PP-1014-experiment-ledger.md`, PR #316),
  PP-1029, PP-1022, PP-1031, PP-1018, PP-1024, PP-1034, PP-1049
  (`meta/work/PP-1049-check-coverage-against-the-baseline-inventory.md`)
