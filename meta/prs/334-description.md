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
revision: "c6b22bc4f862c1738c788163363d60ac2624eded"
repository: "accelerator"
last_updated: "2026-12-24T01:20:00+00:00"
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
- The probe step took 7 to 14 s, and 9 of the 20 steps went over the
  10 s budget, in both groups.

### The fails path: a three-part probe (`tasks/shared/runner_speed_probe.py`)

- `SHIPPED_WORKLOAD` is now `all-core`, `single-core`, `memory`, in that
  order (D38).
- Each part's unit is a frozen, hashable value that runs itself (D39):
  - `Sha256Chain` is the SHA-256 chain.
  - `MemorySweep` rotates a 64 MiB buffer into a second buffer, 24 passes,
    and digests one byte per page (D41).
  - `ProbeUnits.profile_of(part)` is the one place that gives a part its
    unit and its spread, on every CPU or on one. It fails for a part it
    does not know (D39).
- The all-core part runs its unit in every worker of the pool. The
  single-core and memory parts each run one unit in one lone worker, the
  same for every repeat, so the probe's deadline still covers them (D40).
- The memory part builds its two buffers once in each process, writing
  every page, and keeps them. The lone worker builds them in the discarded
  warm-up, so a timed repeat only moves memory (D46). A rotation copies
  through a view of each buffer: assigning a view into a `bytearray` slice
  would copy the view into a new `bytearray` first.
- The parent computes each distinct unit only once to check the workers'
  digests (D42).
- The all-core unit stays at 1,800,000 rounds, as the first experiment
  read it. The single-core unit is 300,000 rounds, and `MEMORY_PASSES` is
  24 (D43). For the slowest runner observed (a 14 s step at 1.4125 s
  all-core), the step is estimated at about 19.95 s: 14 s as before, plus
  at most 1.65 s of single-core and 4.3 s of memory.
- **The checksum covers each part's name and spread with its digest
  (D47), and is re-pinned to `cd057ad050d3ab64`**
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
  line. A test pins those sentences, and holds the example line to the
  line format, the part order and the pinned checksum.
- The plan gains Phase 5 implementation notes and decisions D37 to D47.
  D2, D8 and D9 are marked superseded. The notes say how to read the
  second calibration's guard bands for stalls.
- PP-1065 gains the one structural finding of this PR's review that is
  deferred: building a workload's checksum in one place.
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

- [x] Tests were written first for the unit values, each part's profile
  and a part with none, how many workers the real pool runs each spread
  on, the lone worker, the memory sweep's digest staying the same, matching
  a fresh worker's and changing with its size, a repeated sweep allocating
  no buffer, computing each distinct unit once, the checksum telling apart
  parts that share a unit, the failure paths through the last part, the
  shipped workload's order and pinned checksum, and the README section and
  example line.
- [x] `mise run build-system:check` exits 0.
- [x] `mise run test:unit:tasks --filter "runner_speed or calibration or test_runner_speed_probe_is_documented or example_probe_line"`
  passes: 180 tests.
- [x] `mise run host:runner-speed` locally (16 CPUs), five times: 5.6 to
  7.4 s, all-core 0.57 to 0.90 s, single-core 0.058 to 0.066 s and memory
  0.023 to 0.024 s, checksum `cd057ad050d3ab64`.
- [x] `mise run` exits 0.
- [ ] Still to do after merge: run `speed-calibration-ubuntu-2`, and check
  that every ubuntu probe step takes at most 20 s on the runners of every
  group the experiment draws.

## Notes for Reviewers

- **Merging makes every measured ubuntu job spend more time on the
  probe**, up to the 20 s budget. That time is still left out of
  execution time, the critical path and the task figures.
- The 19.95 s estimate for the slowest runner is unchecked, and its
  margin is small; the single-core and memory bounds in it are generous.
  If an ubuntu step goes over 20 s, the second calibration is still read
  and the step times go to the user before Phase 6.
- A single-core repeat is about 0.24 s on the slowest runner, shorter than
  the stalls that set the first experiment's guard band, so one stall can
  set that part's guard band.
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
