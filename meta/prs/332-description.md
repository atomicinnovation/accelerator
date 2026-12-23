---
type: "pr-description"
id: "332"
title: "[PP-1063] Probe runner speed in every measured job and calibrate speed classes from an A/A experiment"
date: "2026-12-23T11:25:53+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1063"
parent: "work-item:PP-1063"
relates_to: ["work-item:PP-1014", "work-item:PP-1015", "work-item:PP-1017", "work-item:PP-1043", "work-item:PP-1062"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/332"
pr_number: 332
tags: ["build-system", "ci", "measurement", "experiments"]
revision: "9f5837fd738762d2dc64432d8794010e3a3975e3"
repository: "accelerator"
last_updated: "2026-12-23T14:30:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1063] Probe runner speed in every measured job and calibrate speed classes from an A/A experiment

## Summary

**This PR is the first part of PP-1063: phases 1 to 4 of the plan's 7.**
Phases 5 to 7 come in a later PR, so PP-1063 stays in progress when this
one merges. Phase 5 is the live A/A calibration of the ubuntu stratum,
which needs the probe from this PR to be on `main` first. Phase 6 judges
the arms within each speed class, and Phase 7 tops up a class too thin to
judge.

E1 showed that GitHub's ubuntu runners, which all report 4 CPUs, fall
into two speed groups about 25% apart. A comparison of 10 runs per arm
can then be decided by which arm drew more slow runners. This PR gives
every measured job a short, fixed runner-speed probe and records what it
reads. It also adds `measure:calibrate-speed`, which computes speed
classes from the saved records of an A/A experiment.

## Changes

### Phase 1: the probe task, `host:runner-speed`

- `mise run host:runner-speed` times a fixed workload built into the
  task. It reads nothing from the repository, a cache or the network. The
  shipped part is `all-core`: one unit of 1,800,000 SHA-256 rounds in each
  worker of a spawned pool, one worker per logical CPU. One warm-up repeat
  is thrown away, and the figure is the median of the next five.
- The task prints one contract line, for example
  `runner speed: all-core 0.5103 s (lowest 0.4471 s, highest 0.5615 s); checksum a072f0b89bc11f33`.
  The contract (`tasks/shared/ci_log_contract.py`) names three parts
  (`all-core`, `single-core`, `memory`), so the line and the record keep
  the same grammar when more of the workload ships. A pinned checksum
  catches a workload that drifts.
- The probe never fails its step. A fault, a worker whose digest
  disagrees, or the 60 s deadline over the whole measurement prints
  `not measured` and exits 0.

### Phase 2: record the probe and keep it out of the judged timings

- `JobRecord.runner_speed` reads the probe line. A line whose checksum
  differs from the pinned one, and a missing line, each read as not
  reported, with a named reason. A probe that printed
  `not measured (<why>)` reads as not reported because the probe did not
  measure, and keeps the probe's why.
- **The CI run record moves to version 2.** Saved version 1 `record.json`
  files are not upgraded: rebuild them from their copies with
  `measure:ci-run --offline`. The fixtures are rebuilt to match.
- The probe step comes out of a job's execution time and out of the
  critical path (`probe_step.py`, `job_graph.py`). Its own task transcript
  gives no task figure, and every other transcript in the job still does.

### Phase 3: the probe in `main.yml`, and required of experiments

- Each of the 18 `main.yml` jobs that runs `mise run host:cpu-counts` runs
  the probe as its very next step, in exactly one form: `name`, `run`,
  and `timeout-minutes: 2`, with no `if:` and no `continue-on-error`.
- The experiment generator refuses a job under test without that step,
  raising `RunnerSpeedNotProbedError`. The CPU-count refusal is checked
  first. For a slug whose arms were pushed before the probe existed,
  `ci-experiment:push` adds advice: finish the slug from a workspace at its
  base, or start a new slug.
- A workflow invariant (`tests/unit/tasks/runner_speed_probe_rules.py`)
  holds `main.yml` and every experiment workflow to this rule. It also
  forbids running another task before the probe.

### Phase 4: computing a calibration (offline, from saved records)

- `mise run measure:calibrate-speed --experiment <slug>` refuses any
  experiment that is not A/A. It finds the slug's settled runs through the
  harness's own read side (`tasks/ci_experiment/calibration_runs.py`) and
  rebuilds each run's record from its saved copy, the same way
  `measure:compare-ci` does. `--run` narrows the runs read. `--offline`
  makes no requests and requires `--run`.
- The domain (`tasks/shared/ci_timing/speed_calibration.py`):
  - It considers the first 40 repetitions that ran. A repetition is warm
    only when its rust-cache reading is reported, holds a restore, and
    every restore fully matched; a cold one says which of these it lacks.
  - It splits the warm repetitions into speed groups wherever the
    `test:integration:release-guard` time rises by more than 10%.
  - It picks the probe part that orders the groups the same way the
    release-guard time does, with every gap more than twice that part's
    guard band.
- There are five results: holds, one group observed, fails, too few warm
  yet (which prints the `ci-experiment:push` command that tops the
  experiment up) and too cold (which says to start a new A/A slug once
  the caches are warm). Every result exits 0, and a refusal exits 1. A
  stratum with no repetition to consider is refused, since no push could
  help it.
- `--write` records a holds result, or a one-group-observed result outside
  macOS, in `tasks/shared/ci_timing/runner_speed_calibration.toml`
  (`calibration_file.py`). A write replaces only that stratum's table. This
  PR commits no calibration file; Phase 5 writes the first one.
- The ledger (`meta/measurements/PP-1014-experiment-ledger.md`) gets two
  new entry kinds, "Runner speed calibration" and "Runner speed probe
  check", and a test pins their fields.
- `CalibrationRuns.toward_the_target` and `calibrate`'s
  `toward_the_target_per_arm` hold each arm's count of repetitions landed
  or pending. This mirrors `RepetitionTally.toward_the_target` from
  PP-1062, so the push command that a too-few-warm-yet result prints always
  pushes something.

### Meta

- The PP-1063 research, plan (with its decision log, D1 to D36) and plan
  reviews.
- The first review of this PR (`meta/reviews/prs/332-review-1.md`), and a
  draft follow-up work item for the structural findings it deferred.
- PP-1063 is marked in progress.
- PP-1063 now blocks the other CI improvement items. PP-1017 stays
  judgeable by the epic's pooled rule.
- Records of the PP-1062, PP-1063, PP-1027 and PP-1049 pushes to Linear,
  and of PP-1064's promotion to Linear.

## Response to the first review

Every inline comment was fixed:

- A probe that printed `not measured (<why>)` now reads as its own
  not-reported reason, `PROBE_DID_NOT_MEASURE`, carrying the why (D33).
- A stratum with no repetition to consider is refused with
  `NoRepetitionInTheStratumError`, not reported as too few warm yet (D34).
- The single-label-set refusal and the multi-part classifying rationale
  are tested. Pinning the rationale exposed two wording faults, now fixed.
- The live harness wiring moved to `tasks/ci_experiment/live_harness.py`,
  and `--offline` builds only the local attempt history, so
  `AttemptBranches` no longer carries `local_history` (D35).
- The README synopsis, help text and list of refusals match the task.
- A macOS one-group result says why nothing would be written.
- A cold repetition names why it is cold, too cold names a next step, and
  a cache reading with no restore counts as cold (D36).

Of the lower-priority findings, these were fixed: the duplicated stratum
text, the outcome names spelled out again, the all-core part written in
two places, the duplicated probe-step test, the double walk of a job's
setups, the macos-intel no-entry test, the offline too-few-warm-yet
README bullet and the probe check's pass criterion in the ledger. The
structural ones (the value types' module, the probe-free subtraction in
two places, the `str()` arm bridge in `tasks/measure.py`,
`RunnerSpeedNotProbedError` naming its arm and revision, and the
repetition types' repeated fields) are captured as one low-priority
follow-up work item under PP-1014.

## Context

- Work item:
  `meta/work/PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class.md`
- Research:
  `meta/research/codebase/2026-12-23-PP-1063-judging-experiment-arms-within-a-runner-speed-class.md`
- Plan:
  `meta/plans/2026-12-23-PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class.md`.
  Phases 1 to 4 are done here; Phases 5 to 7 follow in a later PR.
- Builds on PP-1062 (#331), whose landed-and-pending tally the calibration
  counts against.

## Testing

- [x] Tests were written first (red, then green) for the probe task, the
  record reading, the probe step's removal, the generator refusal and the
  push advice, the workflow invariant, the calibration domain, the
  calibration file, the report goldens (one for each of the five
  results), `calibration_runs` and the task.
- [x] `mise run build-system:check` exits 0.
- [x] `mise run test:unit:tasks --filter "ci_experiment or calibration or runner_speed or speed_calibration"`
  passes.
- [x] The bare `mise run` exits 0 end to end.
- [x] `mise run measure:calibrate-speed -- --help` gives help for every
  argument.
- [x] Run offline against E1's slug, `measure:calibrate-speed` refuses with
  `NotAnAaExperimentError` and exits 1, because E1's arms differ.
- [ ] Still to do in Phase 5, after merge: check the probe's step time on
  live runners against its budget (at most 10 s on ubuntu, 15 s on macOS)
  and run the A/A calibration.

## Notes for Reviewers

- **Merging starts probe runs on `main`.** Every measured job spends a few
  seconds more, about 4.5 s on a 16-CPU development machine. That time is
  left out of execution time, the critical path and the task figures.
- **An experiment slug that is already running is affected.** If its arms
  predate the probe, its next push is refused, with advice on how to
  finish the slug.
- **Records at version 1 are not read.** Rebuild them from their copies.
- Phase 6 and Phase 7 are built only if Phase 5's calibration holds or
  observes one group. If it fails, PP-1063 closes after Phase 5 on the
  failure path its work item names.
- Two of the three probe parts, `single-core` and `memory`, are named in
  the contract but have no workload yet (D2).
