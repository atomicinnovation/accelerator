---
type: "codebase-research"
id: "2026-12-24-PP-1046-release-time-estimate"
title: "What estimating the release time from prerelease runs (PP-1046) needs"
date: "2026-12-24T13:56:05+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1046"
parent: "work-item:PP-1046"
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed", "codebase-research:2026-12-20-PP-1020-ci-timing-tool", "codebase-research:2026-12-21-PP-1050-qualify-a-main-run-on-its-prerelease"]
topic: "What estimating the release time from prerelease runs (PP-1046) needs"
tags: ["research", "codebase", "build-system", "ci", "measurement", "release", "ci-timing"]
revision: "b935df8856085eb4032f6689e6cd8ea2fbb1dd86"
repository: "accelerator"
last_updated: "2026-12-24T13:56:05+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# What estimating the release time from prerelease runs (PP-1046) needs

**Date**: 2026-12-24 13:56 UTC
**Author**: Toby Clemson
**Git Commit**: b935df8856085eb4032f6689e6cd8ea2fbb1dd86
**Branch**: release-estimate workspace (on `main` at c9da3956)
**Repository**: accelerator

## Research Question

What does PP-1046 ("Estimate the release time from prerelease runs") need
from the code? The question covers five things:

- how the CI timing tool (`tasks/shared/ci_timing/`, `tasks/measure.py`, the
  `measure:*` tasks) reads and records `main` runs and their prerelease job's
  steps;
- how qualification works since PP-1050;
- what records of prerelease and release timing exist;
- how the baseline inventory treats the prerelease and release jobs;
- what a release-time estimate would be built from.

It also covers what the items PP-1046 blocks (PP-1019, PP-1026, PP-1042,
PP-1023, PP-1036) need from it.

A review exists: `meta/reviews/work/PP-1046-estimate-the-release-time-from-prerelease-runs-review-1.md`.
It took three passes, the last a COMMENT verdict: "No critical or major
findings remain. Ready."

## Summary

Most of what the estimate needs is already in the tool:

- The run record keeps each step's command and execution time.
- The workflow at the run's commit is saved and parsed, with each job's
  `needs`, `if` and `environment`.
- An exact median helper already averages the two middle values of an even
  count.
- The task pattern for a new offline `measure:*` command is well
  established.

Three pieces are missing: a walk *downstream* from `approve-release`,
parsing of `mise run` task names out of step text, and any notion of an
allowance for a release-only step.

The research also found facts that change the item's scope:

1. **The third acceptance criterion cannot pass against today's `main.yml`.**
   Six release-path steps match prerelease steps, but none of the 8 December
   reference records holds a time for them:
   - `Withdraw mise's copy of the job token` (skipped on every `main` run);
   - `Report the runner's CPU counts`;
   - `Probe the runner's speed`;
   - `Compute this job's cache key input`;
   - `Hand the cache state to the cargo guard`;
   - `Raise the job's annotations`.

   Under the item's rule each of these marks the estimate incomplete.
   Allowances apply only to release-only steps, so none can fix it. The
   `Withdraw` step stays incomplete for PP-1036 too, whichever runs it
   reads.
2. **None of the 8 reference prereleases has a saved copy on this machine.**
   This workspace has no `.accelerator-measure/ci/`. The sealed
   `pp-1014-baseline/copies` and `ci-copies/` hold only runs from 20–22
   December. Six of the 8 were copied while still awaiting approval. An
   offline run of criterion 3 first needs these runs fetched, before their
   logs expire in early to mid-March 2027.
3. **No release has ever run on the current pipeline.** So no measurement
   exists of `release:prepare`, `release:sign` or `release:finalise`. Their
   allowances can only cite the matching prerelease steps, or be accepted
   without evidence.
4. **The item does not say how a step defined at the estimate commit is tied
   to a record built at an older commit.** The record joins API steps to
   workflow steps by display name at the run's own commit, and keeps a
   single `command` string, either the `run` text or `uses@sha`. In practice
   the join has to be on that command text.

Only PP-1036 and PP-1042 use the estimate. PP-1036 records it; PP-1042's
criterion says "reflected in the release estimate". The other three are
blocked by PP-1046 in name only. None of the five drafts yet takes on the
allowance-upkeep duty PP-1046 assigns.

## Detailed Findings

### The release path in `main.yml` today

- `approve-release` (`.github/workflows/main.yml:1269-1301`) needs `prerelease`
  and has `environment: release`. It is a no-op ubuntu job with two steps.
- `release` (`main.yml:1303-1503`) needs `approve-release`,
  `assemble-runtime` and `smoke-runtime`. It runs in environment `publish`
  and holds the `accelerator-release` concurrency group (`queue: max`).
- `build-docs` (`main.yml:1504`) needs `release`; `deploy-docs`
  (`main.yml:1550`) needs `build-docs`.
- Today, then, the release path is just `release`. It does not branch.
  `assemble-runtime` and `smoke-runtime` come before `approve-release`, so
  they are off the path.
- The trailing "Raise the job's annotations" step sits after a top-level
  comment block (`main.yml:1493-1503`). It is still indented as a step of
  `release`, so it is on the path.

The `release` job's workflow steps, and what the item's rules would source
each one from:

| # | Release step | Command / task | Prerelease match | Has time in Dec reference records? |
|---|---|---|---|---|
| 1 | Get releaser token | `actions/create-github-app-token` | same action, **pooled** with prerelease's "Get releaser token" and "Refresh releaser token for the push" | yes |
| 2 | Checkout code | `actions/checkout` | action | yes |
| 3 | Install dependencies | `jdx/mise-action` | action | yes |
| 4 | Withdraw mise's copy of the job token | `echo MISE_GITHUB_TOKEN= >> "$GITHUB_ENV"`, `if: always() && github.ref != 'refs/heads/main'` | command | **no, skipped on every `main` run; added 23 Dec** |
| 5 | Report the runner's CPU counts | `mise run host:cpu-counts` | task | **no, added 20 Dec (PP-1045)** |
| 6 | Probe the runner's speed | `mise run host:runner-speed` | task | **no, added about 23 Dec (PP-1063)** |
| 7 | Compute this job's cache key input | `uv run … cache_pins …` | command | **no, added 18 Dec (PP-1039)** |
| 8 | Cache cargo build | `Swatinem/rust-cache` | action | yes |
| 9 | Hand the cache state to the cargo guard | `echo …` (two lines) | command | **no, added 18–19 Dec** |
| 10 | Download assembled runtime | `actions/download-artifact` | action | yes |
| 11 | Prepare stable release | `mise run release:prepare` | none, release-only | n/a, needs an allowance |
| 12 | Sign stable release | `mise run release:sign` | none, release-only | n/a, needs an allowance |
| 13 | Attest stable binary provenance | `actions/attest-build-provenance` | action | yes |
| 14 | Refresh releaser token for the stable push | `actions/create-github-app-token` | pooled (as 1) | yes |
| 15 | Finalise stable release | `mise run release:finalise` | none, release-only | n/a, needs an allowance |
| 16 | Prepare post-stable prerelease | `mise run prerelease:prepare` | task | yes (median 90.4 min) |
| 17 | Sign post-stable prerelease | `mise run prerelease:sign` | task | yes |
| 18 | Attest post-stable binary provenance | attest action | action (repeat of 13) | yes |
| 19 | Refresh releaser token for the post-stable push | app-token action | pooled (third occurrence) | yes |
| 20 | Finalise post-stable prerelease | `mise run prerelease:finalise` | task | yes |
| 21 | Raise the job's annotations | `if [ -f … ]; then cat …; fi` | command | **no, added 19 Dec** |

I checked the reference runs' prerelease steps with two read-only API reads:
jobs 153044823550 (run 49681181761, 16 Dec) and 145785349776
(run 47553420469, 5 Dec, the oldest of the 8). Both list exactly this
sequence:

1. Set up job
2. Get releaser token
3. Checkout code
4. Install dependencies
5. Cache cargo build
6. Download assembled runtime
7. Prepare prerelease
8. Sign prerelease
9. Attest binary provenance
10. Refresh releaser token for the push
11. Finalise prerelease
12. Post steps and Complete job

None of rows 4–7, 9 or 21 appears in them.

### What a run record holds (`tasks/shared/ci_timing/record.py`, `reading.py`, `workflow.py`)

**Record schema.** `CI_RUN_RECORD_VERSION = 2` (`record.py:19`).
`CiRunRecord` (`record.py:348-368`) holds the run id, attempt,
`workflow_commit`, `event`, `conclusion`, `critical_path`, `qualification`
and `jobs`.

**Job records.** `JobRecord` (`record.py:267-294`) holds:
- `name`, the API display name, such as "Create prerelease" or
  "Create release";
- `cpu_count` and `runner_speed`;
- `queue_seconds`, `queue_split` (lock wait against runner queue) and
  `execution_seconds`;
- `conclusion`, `steps` and `tasks`.

It holds neither the job key nor its `needs`; those come from the saved
workflow.

**Step records.** `StepRecord` (`record.py:160-163`) has three fields:
`name`, `command: Reading[str]` and `execution_seconds: Reading[float]`.
- It has no step number, no separate `uses`, no `with`, no conclusion and
  no timestamps.
- `command` is `run.strip()`, or `str(uses)` when the step has no `run`
  (`workflow.py:58-60`). An action is kept with its full SHA ref, so
  "ignoring its version" means stripping `@…` in PP-1046.
- PP-1046 says "PP-1020's record holds each step's `run` and `uses`". In
  fact the two share one undistinguished field. Separate `run` and `uses`
  fields exist only on the parsed `WorkflowStep` (`workflow.py:35-66`).

**Step execution time.** This is API `completed_at - started_at` in whole
seconds (`reading.py:86-97`, `_step_record`). A skipped step is still listed
but gets `NotReported(STEP_DID_NOT_RUN)`. A workflow step that did not exist
at the run's commit is simply absent from the record.

**Steps with no command.** GitHub-supplied steps ("Set up job",
"Complete job", every "Post …" step) get `command =
NotReported(GITHUB_SUPPLIED_STEP)`. An API step with no matching workflow
step gets `NO_WORKFLOW_STEP` (`workflow.py:209-225`). Neither kind has a
workflow definition, so the item's rules never put one on the release path.
Runner setup, which the research puts at about 2 minutes a job, and the
post steps are therefore left out of the estimate without being named.

**Joining API steps to workflow steps.** `Workflow.map_steps` joins them
**by display name** at the run's own commit. It takes the first unclaimed
match, so duplicate names are matched in order (`workflow.py:209-225`).

**Task names.** These come from mise's `[task]` log prefixes
(`task_records.py:23-63`), and may include dependency tasks. They are not
parsed from `run:` text. Nothing in `ci_timing` parses `mise run <task>` out
of a step. The only literal is `RUNNER_SPEED_COMMAND` in
`tasks/shared/ci_log_contract.py:24`, compared as a whole string
(`probe_step.py:9-10`). PP-1046's matching by task is therefore new code
over `WorkflowStep.run`, or over the record's `command`.

**Job execution time.** This subtracts the runner-speed probe's seconds
(`reading.py:197-206`, `probe_step.py:19-28`). PP-1046 sums step times, so
it would count the probe step unless it excludes it.

### Workflow and job graph (`workflow.py`, `job_graph.py`)

- `WorkflowJob` (`workflow.py:176-207`) keeps `key`, `needs`, `condition`
  (the job's `if`), `environment`, `steps` and `concurrency_group`.
- `Workflow` has these helpers:
  - `prerelease()` (`:266-267`), with `PRERELEASE_JOB_KEY = "prerelease"`
    at `:20`;
  - `main_run_prerelease(event)` (`:269-272`);
  - `needs_closure(job)` (`:274-284`), which walks upstream.

  There is no constant for `release` or `approve-release`.
- `JobGraph` (`job_graph.py:98-213`) keeps the `needs` edges upstream only.
  - `_chain_to` (`:173-184`) finds the longest upstream chain by summed
    execution seconds, keeping the first need on a tie.
  - `critical_path(to)` (`:193-194`) and `reported_path(to)` (`:196-202`)
    use that chain.
  - It needs API jobs that ran, and it takes times from the API, not from
    step medians.
- **Nothing walks downstream from a job.** The release path ("every job
  after `approve-release`'s approval up to and including `release`, the
  larger branch where it branches") is new. It is computed over the
  workflow definition, with an estimated total per job, not over a run's
  API jobs.
- `MainCriticalPath` (`record.py:310-314`; `job_graph.py:255-285`) stops at
  the prerelease's completion: `wall_to_gate_seconds` and
  `wall_to_prerelease_seconds`. No record field covers approval to
  publication.

### Reading records offline (`read_path.py`, `copy_source.py`, `run_copy.py`, `measure.py`)

- The default copies root is `.accelerator-measure/ci/<run>/attempt-<n>/`
  (`locations.py:8-17`). A `--copies` root is read-only:
  `CopySource(…, writable=False)` (`measure.py:4009-4030`).
- `record_for(repository, RunReference, transport, source, *, offline,
  signatures)` (`read_path.py:30-44`) rebuilds the record from the copy
  every time. `parse_record` (`record.py:375-384`) exists, but no task
  calls it.
- Two loops read a set of runs:
  - `_records_and_unread` (`measure.py:4474-4499`) collects per-run refusals
    as `UnreadRun`;
  - `compare-ci` reads its runs at `measure.py:4175-4186`.

  The estimate's "given set of PP-1020 run records" fits either.
- The copy layout (`run_copy.py:47-137`, `LAYOUT_VERSION = 1`) holds
  `copy.json`, `attempt.json`, `jobs/page-*.json`, logs (a zip, or
  `logs/job-<id>.txt` when taken awaiting approval),
  `workflow/<commit>.yml` and `concurrency/`. The sealed roots on this
  machine use the same layout.

### Medians

- `exact_arithmetic.median(values: Sequence[Fraction]) -> Fraction`
  (`exact_arithmetic.py:9-14`) averages the two middle values of an even
  count. It has no empty guard, so an empty input raises `IndexError`.
- `comparison.exact_spread` / `ExactSpread` (`comparison.py:212-229`) is
  used for every spread.
- The 8-run median of "Prepare prerelease" is already a mapped accuracy
  figure, `prerelease-median-prepare` (`reference_figures.toml:1218-1226`,
  expected 90.4, `tolerance = "duration"`). The run list there is the
  canonical set for criterion 3:
  `49681181761/1, 48971018390/1, 48501144593/1, 48501100598/1,
  48438126905/1, 48289911300/1, 47709790479/1, 47553420469/1`.
  - The sorted values are 39.0, 81.7, 82.0, 87.3, 93.5, 98.0, 101.8 and
    111.2, giving (87.3 + 93.5) / 2 = 90.4.
  - 39.0 is the probable 5-CPU outlier (run 48289911300). It is kept
    because the set is unfiltered.

### Qualification (PP-1050, `qualification.py`)

- On a `push`, `judgement_of` (`qualification.py:85-97`) returns a
  `MergeTarget`. Its judged set is the `prerelease` job's `needs_closure`
  plus the `CI passed` gate's needs.
- `Approve release`, `Create release`, the docs jobs, `CI passed` and
  `check-measure-harness` are not judged. A run still awaiting approval can
  therefore qualify, with `provisional = True` (`record.py:366-368`).
- The macOS 3-CPU rule (`macos_cpu_reason`, `:100-110`) applies only to
  judged jobs.
- Tests pin this against the real `main.yml`:
  `tests/unit/tasks/shared/ci_timing/test_qualification.py:548-586` and
  `:697-757`.
- The baseline inventory applies a stricter rule.
  `baseline_inventory/baseline_qualification.py:70-98` applies the CPU
  rule to every macOS job that ran, judged or not.
- PP-1046 takes "a given set" of records and does not filter them. Picking
  the 8 qualifying merges falls to PP-1036, which can use
  `record.qualification`.

### Records of prerelease and release timing that exist

- **The 8 reference prereleases** ("Merge to prerelease (5–16 December)",
  research appendix):
  - Six (49681181761, 48971018390, 48438126905, 48289911300, 47709790479,
    47553420469) were copied while still awaiting approval (PP-1020 D81).
    The approvals lapse 4–15 January 2027, and the logs expire early to
    mid-March 2027.
  - Not on this machine: no `.accelerator-measure/ci/` in the
    release-estimate workspace, none in `pp-1014-baseline/copies` (56
    runs, 20–22 Dec), none in `ci-copies/`. The PP-1063 plan says the
    same (`meta/plans/2026-12-23-PP-1063-…md:928-939`).
- **Successful prereleases saved locally:** 50686327383, 50708091811,
  50710528049 and 50716900970, in both `ci-copies/` (PP-1050 evidence) and
  the baseline copies.
  - Their workflow has steps 5, 7, 9 and 21 of the table above, but not 4
    or 6.
  - "Prepare prerelease" took 5012, 5125, 5281 and 5136 s; "Finalise" 466,
    524, 461 and 514 s.
  - Their saved records read `qualifying: false` ("an environment approval
    is still pending") because they predate PP-1050's rule. Re-reading
    them under the current code gives `qualifying: true`, as PP-1050
    showed.
- **Release runs:** none. Every `Create release` job in the saved copies is
  `skipped` or `cancelled`, with no steps. The research says: "No `Create
  release` job has run on the current pipeline. The last stable release was
  v1.23.0, on 23 June: prerelease 14.8 minutes, release 16.2."
- **The research's 3–4 hours** is a hand sum: "2 + (80–110) + 8.5 +
  (80–110) + 8.5 minutes". It is not derived from step medians.

### How the baseline inventory treats these jobs

- `ci_timing/baseline_inventory.py` is only the model and file format, with
  nothing specific to prerelease or release.
- The regeneration package (`tasks/shared/baseline_inventory/`) turns steps
  into checks through their commands: `MiseTaskCheck` for
  `prerelease:*`/`release:*`. `Create release` enters only as a job that
  did not run (`NotRunReason.AWAITED_APPROVAL`, via `jobs_not_run.py:91-94`
  and `checks.py:61-73`).
- Its time figures stop at the published prerelease (`figures.py:182-189`,
  "wall time to the published prerelease"). No step durations are
  inventoried.

### The command pattern a new estimate would follow (`tasks/measure.py`)

- Define an `@task(name=…, help={…})` in `tasks/measure.py`. The `measure`
  collection is registered at `tasks/__init__.py:71`.
- Add a hand-written `[tasks."measure:<name>"]` block in `mise.toml:449-543`,
  with the "Deliberately NOT in … `check`, … `default`, or any workflow"
  comment.
- In the body:
  - use `with counted_refusals() as transport:` (`measure.py:3985-3994`),
    which prints `API requests: <n>`;
  - use `_copy_source(copies)` and `_signatures`;
  - pass the result to a pure domain function and print a `*_report`
    string.
- `_measurement_path` (`measure.py:4389`) defaults committed files to
  `meta/measurements/`, the natural default home for the allowances file.
- The exclusion guard is `tests/unit/tasks/test_mise.py:243-306`:
  - `test_no_measure_reaching_task_is_in_the_ci_mirror` is parametrised
    over `check` and `default`;
  - a new task belongs in the hard-coded set in
    `test_the_measure_module_is_reached_by_at_least_one_task`
    (`:281-296`).

  No test asserts that workflows never invoke `measure:*`, so "absent from
  every workflow" needs its own check if the criterion is to be tested.
- README prose on the measure namespace is pinned by
  `tests/unit/tasks/test_measure.py:1354` onwards
  (`TestMeasureNamespaceDocs`).
- `tests/unit/tasks/shared/ci_timing/test_imports.py` enforces an import
  boundary on `ci_timing/` modules.
- **Name clash.** `accuracy.py:32-38` already defines an `Allowance` enum,
  meaning "left out" reasons for reference figures. PP-1046's allowance for
  a release-only step is a different concept and needs its own name or
  module.

### Test fixtures available (`tests/unit/tasks/shared/ci_timing/doubles.py`)

- **In-memory records:** `job_record(…, steps=[StepRecord(...)])` and
  `run_record(...)` (`doubles.py:503-638`). These are enough for the
  first criterion's matching cases.
- **Fixture workflows:** inline YAML parsed with `Workflow.parse`, as in
  `test_qualification.py:389-441`. That fixture already has
  `approve-release`, `release`, `build-docs` and `deploy-docs`. It suits
  the second criterion's job-graph fixture.
- **Saved copies, read offline:**
  `tests/unit/tasks/shared/baseline_inventory/saved_runs.py`, with
  `SavedRun`, `SavedJob`, `SavedStep`, `saved_run()` and `recorded()`.
- **Committed copies:** under `tests/unit/tasks/fixtures/ci-timing/copies/`.

### The blocked items

All five are **draft** skeletons, with no reviews and criteria left to
refinement. None mentions allowances.

- **PP-1036** (run the merge-to-release loop) is the main consumer.
  - Criterion: "The estimated release time is recorded and compared with
    the 10–15 minute aim."
  - It does not itself say which runs. The epic, PP-1050 and PP-1046 all
    say the estimate is over the loop's 8 qualifying merges.
  - Because of the `Withdraw` step (row 4), that estimate would always be
    incomplete.
  - PP-1036 is not on PP-1046's list of items that add allowances.
- **PP-1042** (decouple the version stamp). Its criterion: "The release
  reuses the prerelease build, reflected in the release estimate."
  Expected: about 3–4 h down to about the prerelease time. It will change
  `release:prepare` and the post-stable `prerelease:prepare`, so it will
  change allowances.
- **PP-1026** (per-target parallel cross-compile) moves compile work out of
  the `prerelease` job into per-target jobs. Under PP-1046's definition
  ("prerelease steps are the steps of the `prerelease` job"), the release
  job's `prerelease:prepare` could lose its match, or match a much smaller
  step. The release job would also need restructuring for the estimate to
  stay meaningful. PP-1050 adds a coupling on top: keep a `prerelease` job
  whose needs closure is the merge target.
- **PP-1023** (start the release compile at merge) and **PP-1019** (upload
  less at finalise) make no use of the estimate in their criteria. Their
  only tie to it is the blocker listing, plus PP-1046's expectation that
  they keep allowances current.
- **The lists of affected items disagree.** PP-1046 blocks PP-1026, 1023,
  1042, 1019 and 1036, but names PP-1026, 1023, 1042, 1019, 1035, 1016 and
  1033 as the items that keep allowances current. PP-1050's coupled list
  also includes PP-1030.

## Code References

- `.github/workflows/main.yml:1098-1267` - `prerelease` job ("Create prerelease")
- `.github/workflows/main.yml:1269-1301` - `approve-release`, `environment: release`
- `.github/workflows/main.yml:1303-1503` - `release`: stable prepare/sign/attest/refresh/finalise, then post-stable prerelease
- `.github/workflows/main.yml:1504-1574` - `build-docs` and `deploy-docs`, which follow `release`
- `tasks/shared/ci_timing/record.py:160-163` - `StepRecord(name, command, execution_seconds)`
- `tasks/shared/ci_timing/record.py:267-294` - `JobRecord`
- `tasks/shared/ci_timing/record.py:310-314` - `MainCriticalPath`, which ends at the prerelease
- `tasks/shared/ci_timing/reading.py:86-97` - step time from API timestamps; skipped is `STEP_DID_NOT_RUN`
- `tasks/shared/ci_timing/workflow.py:35-66` - `WorkflowStep(name, run, uses, condition)`, `command`
- `tasks/shared/ci_timing/workflow.py:209-225` - `map_steps`, joining by display name
- `tasks/shared/ci_timing/workflow.py:266-284` - `prerelease()`, `main_run_prerelease`, `needs_closure`
- `tasks/shared/ci_timing/job_graph.py:173-202` - upstream longest chain and critical path
- `tasks/shared/ci_timing/exact_arithmetic.py:9-14` - exact median, even count averaged
- `tasks/shared/ci_timing/qualification.py:85-110` - `judgement_of`, `macos_cpu_reason`
- `tasks/shared/ci_timing/read_path.py:30-44` - `record_for`
- `tasks/shared/ci_timing/accuracy.py:32-38` - the existing, unrelated `Allowance` enum
- `tasks/shared/ci_timing/reference_figures.toml:1218-1226` - `prerelease-median-prepare` and its 8 runs
- `tasks/shared/ci_timing/probe_step.py:9-28` - the probe step is excluded from job execution
- `tasks/measure.py:3982-4036`, `4389`, `4474-4499` - task helpers, measurement path, set reading
- `tasks/release.py:186-253` - the `prerelease_*` and `release_*` tasks
- `mise.toml:449-543` - `measure:*` declarations
- `mise.toml:968-992` - `prerelease:*` and `release:*` share the same `depends`
- `tests/unit/tasks/test_mise.py:243-306` - the guard keeping measure out of `check` and `default`
- `tests/unit/tasks/shared/ci_timing/doubles.py:503-638` - record builders
- `tests/unit/tasks/shared/ci_timing/test_qualification.py:389-441` - inline main-workflow fixture

## Architecture Insights

- The tool's data model is per run and API-derived. Workflow definitions
  are per commit and joined by display name. An estimate that applies
  *today's* definitions to *older* records has to join on content (task,
  action without version, command text), not on name. That works with the
  record's `command` string, but the item should say so.
- `Reading[T]` (`Reported` / `NotReported` with a reason) is the tool's way
  of never recording a gap as zero. The item's "incomplete and named" rule
  fits it.
- Commands stay offline and pure, so the domain logic sits in a module
  under `tasks/shared/`, with a thin `@task` and a `*_report` string.

## Historical Context

- `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md` - the
  release job does two full prepares; the 3–4 hour hand estimate; the 8
  reference prereleases and their medians (gate 28.0, execution 100.8,
  prepare 90.4, total 138.5).
- `meta/research/codebase/2026-12-20-PP-1020-ci-timing-tool.md` and
  `meta/plans/2026-12-20-PP-1020-build-the-ci-timing-tool.md` - the record
  format, saved-copy layout, accuracy check and D81 (provisional copies).
- `meta/research/codebase/2026-12-21-PP-1050-qualify-a-main-run-on-its-prerelease.md`
  and `meta/plans/2026-12-21-PP-1050-…` - the merge-target judgement and the
  four evidence runs in `ci-copies/`.
- `meta/plans/2026-12-21-PP-1027-record-the-ci-baseline-inventory.md` and
  `meta/measurements/PP-1014-baseline-inventory.md` - the sealed baseline
  root. `Create release` appears only as not run.
- `meta/plans/2026-12-23-PP-1063-…md` - the record moves to v2 and the probe
  is excluded from job execution; it notes no reference-run copy on the
  implementing machine.

## Related Research

- `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
- `meta/research/codebase/2026-12-20-PP-1020-ci-timing-tool.md`
- `meta/research/codebase/2026-12-21-PP-1050-qualify-a-main-run-on-its-prerelease.md`

## Open Questions

1. **Steps with no time.** How should a matched step that has no time in
   the given records be treated, when the reason is that it postdates them
   or is skipped by its `if` on `main`? The options are:
   - count a condition-skipped step as zero;
   - allow an allowance for a matched step as well as a release-only one;
   - relax criterion 3 to accept those steps as named incomplete;
   - read the reference set for criterion 3 against the workflow at a
     December commit rather than "the commit where this item merges".

   Whichever is chosen, the `Withdraw` step is skipped on every `main` run,
   so it stays a problem for PP-1036 too.
2. **The join across commits.** Should the item state that a definition at
   the estimate commit is joined to a record step by its task, versionless
   action or command text? And what happens when a step's command text
   changes between commits, such as a re-folded `run:`?
3. **The reference copies.** Who fetches the 8 reference copies before
   their logs expire in March 2027? Should PP-1046 be blocked by PP-1029,
   or fetch them itself? Six are provisional; are their step times final
   enough? Prerelease steps finish before approval, so they probably are.
4. **Steps outside the workflow.** Should the estimate count job setup
   ("Set up job", "Complete job", post steps), the runner queue for the
   macOS `release` job and the `accelerator-release` lock wait? None has a
   workflow definition, so all are excluded today without being named.
5. **The probe step.** Should "Probe the runner's speed" be counted, when
   job execution elsewhere excludes it?
6. **PP-1026.** Moving compile work out of the `prerelease` job breaks the
   "prerelease steps are the `prerelease` job's steps" definition. Should
   the definition take in jobs the prerelease needs, or should PP-1026's
   refinement carry the change?
7. **Allowance evidence.** With no release ever run, can a citation of a
   *prerelease* step's measurement be checked "within 5%" against the
   cited run's record? Criterion 3 and the assumption ("such as
   `release:prepare` by `prerelease:prepare`") need it to be. Both tasks
   share the same `depends` (`mise.toml:968-992`).
