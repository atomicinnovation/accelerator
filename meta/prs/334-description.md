---
type: "pr-description"
id: "334"
title: "[PP-1063] Add single-core and memory parts to the runner speed probe after a failed first calibration"
date: "2026-12-24T00:38:47+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1063"
parent: "work-item:PP-1063"
relates_to: ["work-item:PP-1014", "work-item:PP-1065"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/334"
pr_number: 334
tags: ["build-system", "ci", "measurement", "experiments"]
revision: "b82aada58fc6da9a44fc2b7481546852e25d37f4"
repository: "accelerator"
last_updated: "2026-12-24T00:38:47+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1063] Add single-core and memory parts to the runner speed probe after a failed first calibration

## Summary

**This is the second PR for PP-1063. The first was #332, which did
phases 1 to 4 of the plan.** PP-1063 stays in progress after this PR
merges. Phases 6 and 7, and the second calibration, come in a later PR.

The first A/A calibration of the ubuntu stratum,
`speed-calibration-ubuntu-1`, **fails**. This PR records that result in
the ledger. It then takes the plan's fails path: the probe gains its
single-core and memory parts, and its ubuntu budget rises from 10 s to
20 s. The user approved this as plan decisions D38, D44 and D45. A second
calibration, `speed-calibration-ubuntu-2`, can run once this PR is on
`main`.

## Changes

### The first calibration result (ledger)

- `meta/measurements/PP-1014-experiment-ledger.md` gets the
  `speed-calibration-ubuntu-1: fails` entry. The experiment ran 10 warm
  repetitions per arm of `test-integration` on `ubuntu-latest`, on base
  `1258340c`, the merge of #332 (D37). The entry gives every repetition's
  figures.
- The release-guard times fell into two groups: 12 repetitions from
  734.93 s to 950.09 s, and 8 from 1100.7 s to 1206.81 s. The all-core
  figures put the groups in the same order and do not overlap. But the gap
  between the groups is 0.049 s, which is only 0.17 of the 0.2905 s guard
  band. Holding needs a gap of more than twice the guard band. Nothing was
  written to the calibration file.
- The probe step took 7 to 14 s, and 8 of the 20 steps went over the
  10 s budget.

### The fails path: a three-part probe (`tasks/shared/runner_speed_probe.py`)

- `SHIPPED_WORKLOAD` is now `all-core`, `single-core`, `memory`, in that
  order (D38).
- Each part's unit is a frozen, hashable value that runs itself (D39):
  - `Sha256Chain` is the SHA-256 chain.
  - `MemorySweep` rotates a 64 MiB buffer into a second buffer, 24 passes,
    and digests one byte per page (D41).
  - `ProbeUnits.unit_of(part)` maps each part to its unit.
- The all-core part runs its unit in every worker. The single-core and
  memory parts each run one unit in one pool worker, so the probe's
  deadline still covers them (D40).
- The parent computes each distinct unit only once to check the workers'
  digests (D42). The all-core and single-core parts share a unit.
- `UNIT_ROUNDS` drops from 1,800,000 to 1,000,000, and `MEMORY_PASSES` is
  24 (D43). On the slowest group this should keep the whole step at about
  16 s.
- **The checksum is re-pinned to `482fc653ee1595d1`**
  (`tasks/shared/ci_log_contract.py`). A probe line that still carries the
  old all-core-only checksum `a072f0b89bc11f33` reads as not reported.

### The 20 s ubuntu budget

- The probe's ubuntu budget is 20 s. That is still under 3% of the fastest
  release-guard repetition. The macOS budget stays at 15 s, and the step's
  `timeout-minutes: 2` is unchanged (D44). The budget is updated in the
  work item, the plan and `tasks/README.md`.
- The separation rule is unchanged: a part's gap must be more than twice
  its guard band (D45).

### Docs and meta

- `tasks/README.md` describes the three parts and shows the new example
  line. A test pins those sentences in the docs.
- The plan gains Phase 5 implementation notes and decisions D37 to D45.
  D2, D8 and D9 are marked superseded.
- The draft follow-up work item is promoted to PP-1065. This PR also
  carries the records of PP-1063's status pushes to Linear.

## Context

- Work item:
  `meta/work/PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class.md`
- Plan:
  `meta/plans/2026-12-23-PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class.md`.
  Phase 5's first experiment and its fails path are done here.
- First PR: #332 (phases 1 to 4).

## Testing

- [x] Tests were written first for the unit values, how each part runs
  (on every CPU or on one), the memory sweep's digest staying the same and
  changing with its size, computing each distinct unit once, the shipped
  workload's order and pinned checksum, and the README section.
- [x] `mise run build-system:check` exits 0.
- [x] `mise run test:unit:tasks --filter "runner_speed or calibration or test_runner_speed_probe_is_documented"`
  passes: 170 tests.
- [x] `mise run host:runner-speed` locally (16 CPUs) prints a three-part
  line with checksum `482fc653ee1595d1`.
- [ ] Still to do after merge: run `speed-calibration-ubuntu-2`, and check
  that every ubuntu probe step takes at most 20 s on the runners of every
  group the experiment draws.

## Notes for Reviewers

- **Merging makes every measured ubuntu job spend more time on the
  probe**, up to the 20 s budget. That time is still left out of
  execution time, the critical path and the task figures.
- The 16 s estimate for the slowest group is unchecked, and the memory
  part's share is the least certain. The second calibration checks the
  estimate.
- A record whose probe line carries the old checksum reads as not
  reported. So the probe figures from the first experiment cannot be used
  against a calibration of this probe.
- If the second calibration also fails, PP-1063 closes on the plan's
  failure path, not by loosening the separation rule (D45).
- The `_VALID` example in
  `tests/unit/tasks/shared/ci_timing/test_calibration_file.py` still has
  the old checksum, on purpose. It is a made-up fixture for parsing the
  file format: its "holds" outcome for `speed-calibration-ubuntu-1` never
  happened, and the loader never compares the stored checksum with the
  pin.
