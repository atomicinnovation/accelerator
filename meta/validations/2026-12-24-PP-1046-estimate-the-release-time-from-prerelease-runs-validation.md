---
type: "plan-validation"
id: "2026-12-24-PP-1046-estimate-the-release-time-from-prerelease-runs-validation"
title: "Validation Report: Estimate the Release Time from Prerelease Runs Implementation Plan"
date: "2026-12-24T17:42:02+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2026-12-24-PP-1046-estimate-the-release-time-from-prerelease-runs"
tags: ["build-system", "ci", "measurement", "release", "ci-timing"]
last_updated: "2026-12-24T17:42:02+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Estimate the Release Time from Prerelease Runs Implementation Plan

### Implementation Status

✓ Phase 1: Step Identity Across Commits - Fully implemented
✓ Phase 2: The Release Path Through the Job Graph - Fully implemented
✓ Phase 3: Prerelease Step Times - Fully implemented
✓ Phase 4: Release-Step Allowances and Their Evidence - Fully implemented
✓ Phase 5: The Release Estimate and Its Report - Fully implemented
✓ Phase 6: The `measure:estimate-release` Command and Its Guards - Fully
  implemented
✓ Phase 7: Save the Runs, Write the Allowances, Estimate the Real Release -
  Fully implemented

Every success-criterion box in the plan is ticked, and the branch was
validated after rebasing onto `main` at b2efb670 (PRs #335, #315 and #337).
None of those merges touches `.github/workflows/main.yml`, so criterion 3
is judged against the workflow as it will merge.

### Automated Verification Results

✓ Full local run: bare `mise run` exited 0 on the rebased branch, its
  `test:unit:tasks` lane at 11767 passed, 1 skipped, with no files changed
✓ Saved copies: `shasum -a 256 -c SHA256SUMS` passes in
  `~/.local/share/accelerator/pp-1046-release-estimate`
✓ The measure fence: `test_no_workflow_runs_a_measure_task` and its three
  synthetic catch tests pass, and no workflow names a `measure:` task

### Code Review Findings

#### Matches Plan:

- Re-run offline on the rebased branch over 51498542558/4 and
  51522550007/2: 180.7 min (10844 s), aim 10-15 min not met
- "Incomplete: none" and "Unused allowances: none"
- Both runs read as qualifying and provisional, their prerelease jobs
  succeeded
- "Prepare post-stable prerelease" is 72.0 min (4321 s), the median of
  "Prepare prerelease" over the two runs; the post-stable sign and finalise
  steps are sourced from the prerelease job
- "Withdraw mise's copy of the job token" counts 0 s, skipped by its
  condition; "Probe the runner's speed" is excluded
- `release:prepare` (5051 s), `release:sign` (13 s) and `release:finalise`
  (683 s) are release-only, each with a cited allowance that re-reads at
  its stated seconds and holds
- The left-out list names job setup, post steps, the runner queue and the
  `accelerator-release` lock wait; `API requests: 0`

#### Deviations from Plan:

- No later qualifying merge was added to the runs: the three `main` push
  runs after 51581491839 (51609594601, 51610587217, 51611409753) were still
  queued when checked again at validation, so none has a prerelease job to
  time. The plan allows the two named runs to stand alone.

#### Potential Issues:

- Both runs are provisional (still awaiting release approval), and no
  release has run on the current pipeline, so the three allowances stand in
  from the matching prerelease steps. A first real release should replace
  them with cited release measurements.

### Manual Testing Required:

1. None outstanding: the offline estimate was re-run on the rebased branch
   and matched every item of criterion 3.

### Recommendations:

- When a release runs on the current pipeline, cite its own steps in
  `tasks/shared/ci_timing/release_step_allowances.toml`.
