---
type: "pr-description"
id: "342"
title: "[PP-1063] Close the runner speed work with the macOS probe check and the live top-up"
date: "2026-12-25T12:51:36+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "work-item:PP-1063"
parent: "work-item:PP-1063"
relates_to: ["work-item:PP-1014", "work-item:PP-1068"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/342"
pr_number: 342
tags: ["build-system", "ci", "measurement", "experiments"]
revision: "a5aa3151b9fb81de7090fa73b0add48a42e8f20d"
repository: "accelerator"
last_updated: "2026-12-25T12:51:36+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1063] Close the runner speed work with the macOS probe check and the live top-up

## Summary

**This is the fourth and last PR for PP-1063, after #332, #334 and #336.
Merging it closes the item.** It records the two live checks that had to
wait for #336 to reach `main`: the per-class top-up, and the probe on 3-CPU
macOS. It raises the probe step's macOS budget from 15 s to 20 s, the same
as ubuntu's, settles how a job on another runner label is handled, and
makes two comparison tests able to fail. Apart from those two tests and one
README sentence, every change is to the work item, the plan, the ledger and
the validation report.

## Changes

### The probe step's macOS budget is 20 s (D83)

- The 15 s macOS figure was set for the one-part probe, before the
  single-core and memory parts were added. E1's five 3-CPU `macos-latest`
  probe steps took 11, 15, 13, 16 and 11 s. The user raised the budget to
  20 s, the ubuntu figure (D44). `timeout-minutes: 2` does not change.
- `tasks/README.md`, the ledger's "Runner speed probe check" template, the
  work item and the plan now say 20 s. The README sentence is pinned by
  `test_runner_speed_probe_is_documented`, which was made to fail on the old
  wording before the README changed.

### The macOS probe check passes, read from E1's runs (ledger)

- A new "Runner speed probe checks" entry, `e1-release-guard-macos-2`,
  reads E1's landed repetitions with `measure:ci-run` (runs 51706940578,
  51713722233, 51762957631, 51701341666 and 51718254100), because
  `measure:calibrate-speed` refuses an experiment that is not A/A. All five
  ran on 3-CPU runners. Each probe line carried checksum `cd057ad050d3ab64`,
  and the probe steps took 11 to 16 s. That meets the 20 s budget, so the
  entry's status is **passed**.
- The base, `6b5ce800`, comes from the experiment's design. Each run's
  attempt commit has it as its parent (read with `gh api`).

### The live top-up check (plan, Phase 7)

- `top-up-check-ubuntu-1` ran `check-build-system` on `ubuntu-latest` with
  a target of 3 per class. After the first 3 repetitions per arm, it topped
  up the slow class with 1 baseline and 1 candidate repetition. Two more
  re-runs each pushed 1 candidate repetition. The last re-run reported the
  target met and pushed nothing.
- Requests stayed well within the hourly limit: about 16 to 18 per push,
  and at most 298 in the hour against a limit of 1,000.

### A job on another runner label asks for no recalibration (D82)

- The user chose to keep the behaviour as built. Such a job is left out as
  "runner label not calibrated" and does not ask for a recalibration. The
  fix is a new slug run with `--os <the calibrated label>`. A figure beyond
  the outermost class span, or a calibration made on another probe, still
  asks for a recalibration. Requirement 3 and its criterion in the work
  item are amended to match.

### Two comparison tests that could not fail now can (`test_comparison.py`)

- `test_one_judged_class_decides_while_the_other_is_too_thin`: pooling its
  arms raised the candidate's median by less than 5%, so the test passed
  whether the arms were judged per class or pooled. Two of the candidate's
  fast figures are now higher. Pooled, the candidate's median (900 s) is
  more than 5% above the baseline's (835 s), while its fast-class median
  stays below the baseline's lowest figure. The test also checks that the fast class is
  judged on 6 runs per arm.
- `test_records_from_before_the_probe_are_left_out_never_pooled`: every
  record saved before the probe was unprobed, so the test could not show
  that probed records are judged while unprobed ones are left out. It now
  mixes 3 unprobed records with 6 probed fast ones. It checks that the fast
  class is judged on the 6, and that the 3 are left out as "speed not
  reported".

### Closing the item

- The remaining criteria in the work item and the plan are ticked, each with
  its evidence: the E1 draw, the uneven draw, per-class rejection, the probe
  budget and the generated probe step. The Intel macOS budget miss was
  accepted on 2026-12-24 and is owned by PP-1068.
- The validation report is now **pass**, the plan's status is `done`, and
  PP-1063's status is `done`.

## Context

- Work item: `meta/work/PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class.md`
- Plan: `meta/plans/2026-12-23-PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class.md`
  (decisions D82 and D83)
- Ledger: `meta/measurements/PP-1014-experiment-ledger.md`
- Validation: `meta/validations/2026-12-23-PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class-validation.md`

## Testing

- [x] `mise run build-system:check`
- [x] `mise run test:unit:tasks` (12,338 passed, 1 skipped)
- [x] Ledger template test: `mise run test:unit:tasks --filter experiment_ledger`
- [x] Corpus check: `mise run test:unit:cli --filter 'test(this_repositorys_own_corpus_is_clean)'`
- [x] Bare `mise run` exits 0
- [x] The live checks are recorded with their run IDs in the ledger and the
      plan.

## Notes for Reviewers

- The probe workload and its checksum do not change. Only the stated macOS
  budget does, so no probe line or calibration entry is affected.
- The `macos-15-intel` probe step (55 to 64 s) is still over the macOS
  budget. PP-1068 owns that.
