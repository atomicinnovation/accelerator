---
type: "plan-validation"
id: "2026-12-28-PP-1085-leave-set-aside-jobs-out-of-measure-compare-ci-validation"
title: "Validation Report: Leave Set-Aside Repetition Jobs Out of measure:compare-ci Implementation Plan"
date: "2026-12-28T18:49:57+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2026-12-28-PP-1085-leave-set-aside-jobs-out-of-measure-compare-ci"
tags: ["build-system", "ci", "measurement", "experiments", "compare-ci"]
last_updated: "2026-12-28T18:49:57+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Leave Set-Aside Repetition Jobs Out of measure:compare-ci

### Implementation Status

✓ Phase 1: The comparison leaves set-aside jobs out - Fully implemented
✓ Phase 2: `measure:compare-ci --set-aside`, and every text that tells an
agent to use it - Fully implemented

### Automated Verification Results

✓ `mise run test:unit:tasks --filter "compare_ci or comparing_ci or
set_aside or test_commands or experiment_ledger or measure or comparison
or record or set_figures"`: 4016 passed
✓ Every existing compare-ci golden unchanged: the diff against
`main@origin` touches no existing golden file; only
`set-aside-ubuntu.txt` and `set-aside-ubuntu.json` are new
✓ `mise run build-system:check` exits 0
✓ `mise run check` and the bare `mise run` were recorded green during
implementation, and are re-run before the PR is raised

### Code Review Findings

#### Matches Plan:

- `SetAsideJobs` (`tasks/shared/ci_timing/set_aside.py`) depends only on
  `record.py` and `errors.py`; it refuses repeated IDs before unknown
  ones and names every run given by `CiRunRecord.reference`.
- `job_ids_from` parses the flag's text before any record is read
  (`tasks/measure.py`), so malformed text costs no request.
- `Gathering._admitted` leaves a set-aside job of the stratum's OS out
  before any stratum reason; `compared_runs` lists set-aside jobs of a run
  left out as not qualifying; `admitted_critical_path` leaves a path
  through a set-aside job of either OS out before its CPU counts are
  asked; the summed-lane veto skips set-aside jobs while `FiguresSeen`
  still records them as lane jobs (D12).
- `failing_tasks` skips set-aside jobs in both comparisons.
- `LeftOut.job_id` is omitted when absent and tied to the set-aside reason
  by `_a_job_id_names_a_set_aside_job`, so documents without the flag are
  byte for byte as before and stay at `schema_version` 2.
- The report line names the job and its ID, or the ID alone when the
  figure is the job's own.
- The `ci-experiment:runs` label, README **Comparing runs**, **Failed
  repetitions**, the `ci-experiment:runs` description and the ledger
  template all now tell an agent to give such a run with `--set-aside`;
  none says the run is not given to `measure:compare-ci`.

#### Deviations from Plan:

- Recorded in the plan's "Deviations in implementation" sections: lane
  tests observe counts through the test-count regressions; the pooled
  task test is a parametrisation; the golden holds a second, top-up run
  per arm so the fast class is judged.

#### Potential Issues:

- None found. `figures_under_test_present` still reads every job (D7), so
  a `job:` figure whose only jobs are set aside is present but shows no
  run in any class; this is a recorded decision, not a gap.

### Manual Testing Required:

1. Already performed:
  - [x] `measure:compare-ci --help` lists `--set-aside`
  - [x] Offline refusal of an unknown job ID names the ID and every run
  - [x] `ci-experiment:runs --slug release-guard-canary-macos-3` prints
    as before (no run there holds a set-aside job; no slug yet does)
  - [x] The rewritten README sections and ledger template read as one
    rule

2. Outstanding:
  - [ ] The new `ci-experiment:runs` label can only be seen live once a
    slug holds a run with a set-aside job beside landed repetitions; it is
    pinned by `test_runs_lists_a_run_holding_a_set_aside_apart_from_those_that_count`.

### Recommendations:

- Re-run the bare `mise run` after rebasing onto `main@origin` before
  merging.
