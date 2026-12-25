---
type: "plan-validation"
id: "2026-12-23-PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class-validation"
title: "Validation Report: Judge Experiment Arms Within a Measured Runner Speed Class Implementation Plan"
date: "2026-12-24T13:30:27+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "partial"
target: "plan:2026-12-23-PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class"
tags: ["build-system", "ci", "measurement", "experiments"]
last_updated: "2026-12-24T13:30:27+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Judge Experiment Arms Within a Measured Runner Speed Class Implementation Plan

### Implementation Status

✓ Phase 1: The Runner-Speed Probe Task - Fully implemented
✓ Phase 2: Record the Probe and Keep It Out of the Judged Timings - Fully implemented
⚠️ Phase 3: Run the Probe in Every Measured Job and Require It of Experiments - Implemented; one live budget check misses on `macos-15-intel`, and the `ci-experiment:push --dry-run` check was not run in this session
✓ Phase 4: Compute a Calibration - Fully implemented
⚠️ Phase 5: Calibrate the Ubuntu Stratum and Check the Probe on macOS - Ubuntu calibration holds (`speed-calibration-ubuntu-2`); the macOS live check is deferred
✓ Phase 6: Judge the Arms Within Speed Classes - Fully implemented, with the 2 s per-class regression floor (D76)
⚠️ Phase 7: Top Up a Thin Class - Implemented; the live top-up push and its request counts wait for the first experiment after merge

### Automated Verification Results

✓ Offline accuracy check: `mise run measure:check-ci-accuracy -- --offline` (140 figures ok, after an online run saved the 27 reference runs)
✓ Build-system checks: `mise run build-system:check`
✓ Harness and CI timing tests: `mise run test:unit:tasks --filter "speed_class_counts or top_up or refus"` among others
✓ Full suite: bare `mise run` (see the plan's Phase 7 notes and the run before this PR)

### Code Review Findings

#### Matches Plan:

- The probe step runs straight after `host:cpu-counts` in all 18 `main.yml` probe steps (23 jobs through the matrices); on main runs 51522550007 and 51498542558 every job logged one probe line with the pinned checksum `cd057ad050d3ab64`, every job's speed reads as reported, the probe step is out of the job's execution time, and both runs qualify.
- `ci-experiment:generate` from a workspace on `main@origin` puts the probe, with `timeout-minutes: 2`, straight after the repetition job's CPU-count step.
- The committed calibration agrees with the ledger's `speed-calibration-ubuntu-2` entry, and its adjacent classifying figures are more than twice the guard band apart.
- Per-class judging, `--pooled-stratum`, the per-class top-up and its refusals are pinned by unit tests.

#### Deviations from Plan:

- `RepetitionsCannotBePlacedError`'s remedy for `NO_RUNNER_SPEED_LINE` now names the slug's age first (finish from a workspace at the slug's base, or start a new slug) and keeps "fix the probe" for `PROBE_DID_NOT_MEASURE`; decision 32 is updated to match.
- D76's 2 s floor applies to job and task times per class only; the critical path and crate counts keep their rules, and the document's regression kinds do not name the floor (recorded as D76's cost).

#### Potential Issues:

- The one `macos-15-intel` job (`Smoke vendored runtime (darwin-x64, macos-15-intel)`) takes 55 to 64 s in its probe step, over the 15 s macOS budget and close to the probe's 60 s deadline; `macos-latest` steps take 9 to 13 s. The Intel macOS stratum's workload or budget needs a decision.
- The committed example comparison document (`fixtures/ci-timing/comparison-example.json`) shows a task regression of +0.52 s that the 2 s floor would not flag; it is a hand-built shape example, so its test passes.
- Some work item fixtures approximate E1's figures rather than reproduce them; the work item's criteria carry notes.

### Manual Testing Required:

1. macOS:
  - [ ] Read the probe lines and step times of `e1-release-guard-macos-2`'s 3-CPU repetitions once enough have landed, and record a "Runner speed probe check" entry.
2. After merge:
  - [ ] A live `ci-experiment:push` for a new experiment's thin class pushes the expected arm and count, and its request counts stay within the hourly limit.
  - [ ] `ci-experiment:push --dry-run` for one supported job shows the probe step.

### Recommendations:

- Decide the probe budget or workload for the `macos-15-intel` stratum.
- Create a follow-up item under PP-1014 for the deferred macOS probe check, as the work item's criterion asks.
- Keep PP-1063 in progress until the live checks above are done.
