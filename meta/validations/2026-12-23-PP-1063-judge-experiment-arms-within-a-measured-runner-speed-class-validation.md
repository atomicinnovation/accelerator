---
type: "plan-validation"
id: "2026-12-23-PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class-validation"
title: "Validation Report: Judge Experiment Arms Within a Measured Runner Speed Class Implementation Plan"
date: "2026-12-24T13:30:27+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2026-12-23-PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class"
tags: ["build-system", "ci", "measurement", "experiments"]
last_updated: "2026-12-25T12:27:55+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Judge Experiment Arms Within a Measured Runner Speed Class Implementation Plan

### Implementation Status

✓ Phase 1: The Runner-Speed Probe Task - Fully implemented
✓ Phase 2: Record the Probe and Keep It Out of the Judged Timings - Fully implemented
✓ Phase 3: Run the Probe in Every Measured Job and Require It of Experiments - Fully implemented; the `macos-15-intel` budget miss is accepted and owned by PP-1068, and the generated repetition job was checked live in run 51706407896 in place of a dry-run push, after earlier `ci-experiment:generate` checks
✓ Phase 4: Compute a Calibration - Fully implemented
✓ Phase 5: Calibrate the Ubuntu Stratum and Check the Probe on macOS - Ubuntu calibration holds (`speed-calibration-ubuntu-2`); the macOS probe check, read from `e1-release-guard-macos-2`'s five 3-CPU repetitions, passes under the 20 s macOS budget (D83)
✓ Phase 6: Judge the Arms Within Speed Classes - Fully implemented, with the 2 s per-class regression floor (D76) and another runner label left out without a recalibration request (D82)
✓ Phase 7: Top Up a Thin Class - Fully implemented; the live top-up ran as `top-up-check-ubuntu-1`

### Automated Verification Results

✓ Build-system checks: `mise run build-system:check`
✓ Build-system unit tests: `mise run test:unit:tasks` (12,342 passed, 1 skipped)
✓ Corpus check: `mise run test:unit:cli --filter 'test(this_repositorys_own_corpus_is_clean)'`
✓ Ledger template test: `mise run test:unit:tasks --filter experiment_ledger`
✓ Full suite: bare `mise run`, run before the PR is raised

### Code Review Findings

#### Matches Plan:

- Every checkbox in the plan is ticked, each with its evidence or a note that it does not apply.
- The ledger's `e1-release-guard-macos-2` probe check entry lists run IDs 51706940578, 51713722233, 51762957631, 51701341666 and 51718254100, all on 3-CPU `macos-latest` runners, each probe line with checksum `cd057ad050d3ab64`, probe steps 11 to 16 s; each run's attempt commit has the design's base `6b5ce800` as its parent.
- The live top-up check pushed the slow class's shortfall and its last re-run reported the target met.
- The two pinning tests (one judged class deciding apart from the pooled median; before-probe records never pooled among probed ones) pass.

#### Deviations from Plan:

- The macOS probe budget is 20 s rather than 15 s (D83): the 15 s figure predates the single-core and memory parts. The README, the ledger template, the work item and the plan state 20 s; `timeout-minutes: 2` is unchanged.
- The macOS check reads E1's landed repetitions with `measure:ci-run` instead of a dedicated `speed-probe-macos` experiment, as `measure:calibrate-speed` refuses an experiment that is not A/A.
- A job on another runner label asks for no recalibration (D82), amending the work item's first wording.

#### Potential Issues:

- The `macos-15-intel` probe step (55 to 64 s) is over the macOS budget and near the 60 s deadline; accepted, and PP-1068 owns resizing the workload for Intel macOS.

### Manual Testing Required:

None outstanding: the live checks (main-run probe lines, ubuntu calibration, macOS probe check, live top-up) are recorded in the ledger and the plan.

### Recommendations:

- Close PP-1063 as done.
