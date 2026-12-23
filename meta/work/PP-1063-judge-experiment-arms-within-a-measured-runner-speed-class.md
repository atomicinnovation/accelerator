---
type: "work-item"
id: "PP-1063"
external_id: "PP-1063"
aliases: ["draft-ygtkpk"]
title: "Judge experiment arms within a measured runner speed class"
date: "2026-12-23T01:36:01+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "story"
priority: "high"
parent: "work-item:PP-1014"
blocks: ["work-item:PP-1022", "work-item:PP-1038", "work-item:PP-1025", "work-item:PP-1032", "work-item:PP-1036"]
relates_to: ["work-item:PP-1043", "work-item:PP-1015", "work-item:PP-1020", "work-item:PP-1045"]
source: "work-item:PP-1043"
tags: ["build-system", "ci", "measurement", "experiments"]
last_updated: "2026-12-23T01:36:01+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1063: Judge experiment arms within a measured runner speed class

**Kind**: Story
**Status**: Draft
**Priority**: High
**Author**: Toby Clemson

## Summary

As the agent or contributor deciding a CI change under PP-1014's decision
rule, I want each experiment repetition's runner placed in a measured speed
class, and the candidate judged against the baseline only within the same
class, so that a verdict reflects the change rather than which arm drew
more slow runners. Every experiment repetition job runs a short,
deterministic runner-speed probe and reports its figure; the CI timing tool
places the repetition in a speed class of its OS and CPU-count stratum; and
`measure:compare-ci` and the epic's decision rule judge each class on its
own, refusing a class too thin to judge rather than pooling it.

## Context

Child of PP-1014, group "Tooling and preconditions". The user chose this
option ("go with option C", 23 December 2026) after E1's ubuntu
perturbation check (PP-1043) was decided by runner draw.

E1 ran `test:integration:release-guard` 10 times per arm on ubuntu, every
runner with 4 CPUs, so one stratum under today's rule. The runners fell
into two speed groups about 25% apart, with nothing between, and every
task moved with the group, including `build:server:dev`, which builds a
different workspace and finishes within the lane's first 160 s:

| | Fast runners | Slow runners | All runs |
|---|---|---|---|
| Release-guard range | 766–915 s | 1,078–1,149 s | |
| Baseline draw, median | 6 runs, 835.5 s | 4 runs, 1,096.2 s | 885.1 s |
| Candidate draw, median | 3 runs, 832.2 s | 7 runs, 1,106.9 s | 1,095.7 s |

Within each group the arms agree to within 11 s. Pooled, the rule read the
diagnostics-only candidate as about 24% slower, with 15 other task figures
more than 5% up, and rejected it twice. The epic's stratification by OS
and CPU count cannot see this: the job logs name no CPU model, and both
groups report 4 logical CPUs. Any comparison of 5–10 repetitions per arm,
PP-1022's option comparisons first among them, can be decided the same
way. A runner's speed group therefore has to come from something measured
in the job itself.

What exists today:

- PP-1045 made every job, and every repetition job the experiment harness
  generates, run `mise run host:cpu-counts` straight after installing its
  tools, and fixed the line `logical CPUs (psutil): <n>` as the contract
  the CI timing tool reads. The harness's generator
  (`tasks/ci_experiment/generator.py`) refuses a job under test that does
  not report its CPU count.
- PP-1020's CI timing tool records each job's CPU count as reported or not
  reported (`tasks/shared/ci_timing/cpu_count.py`), and
  `measure:compare-ci` takes a stratum of `--os` and, on macOS, `--cpus`
  (`Stratum` in `tasks/shared/ci_timing/comparison.py`). Jobs off the
  stratum's CPU count, or with none reported, are listed as left out.
  The comparison needs `MINIMUM_RUNS_PER_ARM = 5` and judges tasks and
  crate counts at `TASK_REGRESSION_RATIO = 105/100`; its verdicts are
  `too few runs`, `rejected`, `accepted` and `within noise`.

## Requirements

### 1. The runner-speed probe

- Every repetition job of an experiment workflow runs the probe as its own
  step, straight after the CPU-count step and before any other `mise run`
  task. The generator refuses a job under test without it, as it does for
  the CPU-count step, and a workflow invariant pins this for every
  workflow with a `ci-experiment/**` push trigger.
- The probe is deterministic: it does the same fixed, CPU-bound work on
  every run, with no input from the repository's sources, the cache or
  the network, so its time depends only on the runner. It occupies every
  logical CPU at once, because E1's groups showed in parallel compile
  and test work, and repeats its work a fixed number of times, reporting
  a single summary (for example the median) of the repeats.
- It prints one contract line, matched anywhere in a log line after
  GitHub's timestamp and any mise task prefix, in the manner of the
  CPU-count line: a fixed label, the figure, and a checksum of the work
  done. The checksum shows that the pinned workload ran; a line whose
  checksum differs from the pinned value is read as not reported.
- It is cheap: at most 10 s on a 4-CPU ubuntu runner and at most 15 s on
  a 3-CPU macOS runner, slow runners included.
- It runs the same way locally (`mise run` with the same task name), so
  it can be developed and checked without CI.

### 2. The record and the figures

- The CI timing tool records each job's runner-speed figure as reported
  or not reported, with the reason, as it does the CPU count.
- The probe never counts as work under test: it gives no task figure,
  and its step's duration is taken out of the job's execution time and
  out of any critical path the job lies on, in both arms.

### 3. Speed classes

- Each OS and CPU-count stratum has one or more speed classes, each a
  range of the probe's figure, set by a checked-in calibration that the
  CI timing tool reads. Between adjacent classes lies a guard band; a
  figure in it, or outside every class, leaves the job unclassified.
- A stratum that has not been calibrated, or whose calibration shows a
  single group, has one class covering every figure.
- The ubuntu 4-CPU stratum is calibrated in this item from a calibration
  experiment of at least 20 repetitions that run the probe and at least
  one speed-sensitive task, recorded in the ledger. The boundary is set
  inside the gap between the groups the probe shows, and the calibration
  must show the probe separating the runners the way the tasks do: every
  repetition's class agrees with the speed group its task figures put it
  in.
- macOS strata (3 and 5 CPUs, and Intel) run the same probe from the
  start, so their figures accumulate within the macOS budget, but stay
  single-class until enough repetitions show more than one group.
  Calibrating them is not required to close this item.
- The calibration file names, for each stratum, the experiment and run
  IDs it came from, so a boundary can be traced and recalibrated.

### 4. The comparison

- `measure:compare-ci` places every job of the stratum in its speed class
  and compares the arms within each class, never across classes. It
  prints each class's runs per arm and spreads, and, per class, its
  verdict and regressions.
- A class is judged when each arm has at least 5 runs in it. A class in
  which either arm has runs but fewer than 5 is reported as too thin,
  naming how many more runs each arm needs, and is not judged; its runs
  are never pooled into another class.
- Jobs whose speed is not reported, or which fall unclassified, are
  listed as left out with that reason.
- The overall verdict:
  - **rejected** if any run of the candidate, in any class or left out
    for speed, has a failed task; if any lane's test count falls; or if
    any judged class shows a regression
  - **too few runs** if no class is judged, naming each class's counts
    per arm
  - **accepted** if, in every judged class, the candidate's median is
    below the baseline's minimum in that class, with nothing rejected
  - **within noise** otherwise
- The test-count guard and the failed-task guard read every run of the
  stratum, whatever its class, since neither depends on runner speed.
- A regression is judged within the class, as today's rule judges it
  within the stratum: for a job, the candidate's median above the
  baseline's maximum in the class; for a per-task timing or a
  third-party crate compile count, a rise of more than 5% in its median
  in the class.
- The JSON comparison document carries the classes, and its version
  rises.

### 5. The epic's decision rule

This item owns the amendment to PP-1014's "Stratification" and "Decision
rule" bullets. The epic is amended when this item is captured, and is kept
in step with what this item ships. The rule as amended:

- **Stratification.** Comparisons are made within one OS and runner-size
  stratum and, within it, one runner speed class, set by a speed probe
  every experiment repetition runs.
- **Decision rule.** Each speed class in which both arms have at least 5
  runs is judged on its own; a class with fewer in either arm is reported
  as too thin and never pooled. A candidate is accepted when at least one
  class is judged, in every judged class its median is below the
  baseline's minimum in that class, no lane's test count falls, no task
  fails in any of its runs, and it causes no regression in any judged
  class.

### 6. Documentation

- `tasks/README.md` documents the probe's contract line, the speed
  classes and their calibration, and how `measure:compare-ci` reports
  classes.

## Acceptance Criteria

- [ ] Given an experiment generated by `ci-experiment`, then every
      repetition job runs the probe straight after its CPU-count step and
      before any other `mise run` task. The generator refuses a fixture
      job under test without the probe, and the workflow invariant fails
      on a fixture `ci-experiment/**` workflow whose repetition job lacks
      it or runs it after another `mise run` task.
- [ ] Given a live experiment run, then the probe's line matches the
      contract pattern with the pinned checksum on ubuntu and on 3-CPU
      macOS, and the probe step takes at most 10 s on every ubuntu
      repetition and at most 15 s on every macOS one.
- [ ] Given a fixture log whose probe line carries a checksum other than
      the pinned one, then the job's speed is recorded as not reported,
      with that reason.
- [ ] Given a fixture run whose job has a 12 s probe step, then the job's
      execution time and the critical path through it are each 12 s less
      than the job's elapsed time from first step to last, and no task
      figure names the probe.
- [ ] Given a calibration with classes fast and slow and a guard band
      between them, then figures inside each class's range are placed in
      it, and figures in the guard band or outside every range are left
      out as unclassified; given an uncalibrated stratum, every reported
      figure is placed in its one class.
- [ ] Given fixture arms reproducing E1's draw (baseline 6 fast and 4
      slow, candidate 3 fast and 7 slow, the medians within each class as
      E1 measured them), then the verdict is too few runs, reporting the
      fast class short by 2 candidate runs and the slow class short by 1
      baseline run, and naming no regression.
- [ ] Given fixture arms with at least 5 runs per arm in both classes and
      within-class medians equal to E1's, but more slow runs in the
      candidate, then the verdict is within noise and no regression is
      named, although pooling the same runs would put release-guard's
      candidate median more than 5% above the baseline's.
- [ ] Given fixture arms in which one judged class has a task whose
      candidate median is more than 5% above the baseline's, then the
      verdict is rejected and names the class and the task; given one in
      which every judged class has the candidate's median below the
      baseline's minimum in that class, then the verdict is accepted.
- [ ] Given a candidate run with a failed task in a class too thin to
      judge, or left out as unclassified, then the verdict is rejected;
      given a candidate run in any class in which a lane's test count is
      below the baseline's lowest, then the verdict is rejected.
- [ ] Given the ubuntu calibration experiment of at least 20 repetitions,
      then the probe's figures fall into the groups the repetitions' task
      figures show, every repetition's class agrees with its task
      figures' group, and the boundary, its guard band and the run IDs are
      in the calibration file and in a ledger entry.
- [ ] PP-1014's "Stratification" and "Decision rule" bullets read as in
      Requirement 5, and `tasks/README.md` documents the probe, the
      classes and the per-class report.
- [ ] `mise run` exits 0.

## Open Questions

- **How the class boundary is set.** Proposed: a fixed boundary per
  stratum, with a guard band, calibrated once from probe figures and
  checked in, so that a verdict can be reproduced from the same runs
  later. The alternative is to cluster each comparison's own probe
  figures, which needs no calibration and follows a runner fleet that
  changes, but lets a boundary move between comparisons and can split a
  single group in two. Is the fixed boundary right, and what should
  trigger a recalibration (a runner image change, or more than some
  share of jobs left unclassified)?
- **Post-merge comparisons.** The epic compares the 8 qualifying runs
  after a merge with the 8 before, on `main.yml` runs, which would not
  run the probe under this item's scope. Should `main.yml`'s jobs run
  the probe too (in this item, or a follow-up), so that post-merge
  comparisons are stratified by speed as well? Until they are, those
  comparisons stay pooled across speed and the ledger should say so.
- **Topping up a thin class.** Draws are random, so reaching 5 runs per
  arm in a class can take more repetitions than 5 per arm in all.
  Should `ci-experiment:push` count landed repetitions per class and top
  up until a class is judged, or is the per-class shortfall that
  `measure:compare-ci` reports enough for the agent to push more
  repetitions by hand? Either way, what cap stops an experiment whose
  arms keep drawing the other class?
- **Judged classes that disagree.** Proposed: accepted only when every
  judged class accepts, and rejected when any judged class shows a
  regression. Should a candidate accepted in one class but within noise
  in another be within noise, as proposed, or accepted?
- **The probe's workload.** E1's groups moved compile, test and build
  tasks alike, which suggests a CPU-bound all-core workload will
  separate them. If calibration shows it does not, should the probe add
  a single-core or memory-bound component, and which one does the
  classification read?

## Dependencies

- Blocked by: none. It builds on PP-1045's CPU-count step, PP-1020's CI
  timing tool and PP-1015's harness generator, all of which it changes.
- Blocks: PP-1022, whose option comparisons on ubuntu are exposed to the
  runner draw E1 met, and the stage and merge-to-release improvement
  loops (PP-1038, PP-1025, PP-1032, PP-1036), whose candidates are
  decided by the rule. Any other candidate judged under the rule waits
  for it too.
- Related: PP-1043, whose E1 findings and ledger entry are the evidence;
  PP-1015, whose generator emits the probe step and whose
  `ci-experiment:push` counts repetitions; PP-1020, whose record and
  comparison change; PP-1045, whose CPU-count contract the probe's line
  follows.
- Budget: the calibration experiment and the live check spend experiment
  runs and, on macOS, macOS job time within the epic's budget.

## Assumptions

- The speed groups E1 saw belong to the runner a job is given and hold
  for the job's whole life, so a probe run at the job's start predicts
  how fast its tasks run. If speed varies within a job, for example from
  noisy neighbours, a start-of-job probe cannot classify it, and this
  approach would need rethinking.
- A few seconds of fixed CPU work can tell the groups apart, given that
  they are about 25% apart with nothing between in E1.
- Judging within a class is a fair test of a change: a change is assumed
  to act alike on fast and slow runners, so that a saving measured in one
  class stands for both.

## Technical Notes

- The probe's step can mirror the CPU-count step: a `host:` task in
  `tasks/host.py` registered in `mise.toml`, with `REPORT_CPU_COUNTS`
  in `tasks/ci_experiment/generator.py` and the
  `CpuCountsNotReportedError` refusal as the pattern for the generator's
  rule, and `tasks/shared/ci_timing/cpu_count.py` as the pattern for its
  reader.
- `Stratum` in `tasks/shared/ci_timing/comparison.py` is where a job is
  admitted to or left out of a comparison today; a speed class belongs
  beside it in the domain model, with its own left-out reasons
  (speed not reported, unclassified) next to the CPU-count ones.
- The record's schema changes, so saved copies made before the probe
  read as speed not reported. E1's runs therefore cannot be re-judged by
  class; its fixtures should be built from E1's figures and the classes
  the findings assign.

## Drafting Notes

- Chose `story`, as for the other capability changes to the epic's
  tooling (PP-1015, PP-1020, PP-1049).
- Proposed a fixed, calibrated boundary rather than clustering, because
  E1 shows two well-separated groups and a fixed boundary keeps verdicts
  reproducible. E1 itself cannot calibrate the probe, as its runs did
  not run it, so the item calls for its own calibration experiment.
- Made the classification read the probe rather than a figure the run
  already reports (such as `build:server:dev`), because a figure the
  change under test could affect would make the class depend on the
  candidate.
- Required every judged class to accept, and at least one class to be
  judged at 5 runs per arm, so the rule never needs fewer runs than
  today's, and never pools across classes. The failed-task and
  test-count guards read every run, as neither depends on speed.
- Scoped the probe to experiment repetition jobs, as asked; extending it
  to `main.yml` is left as an open question because the epic's
  post-merge comparison needs it.
- Left `ci-experiment:push`'s per-class top-up as an open question rather
  than a requirement, to keep this item to the probe, the record and the
  comparison.
- Gave macOS the probe from the start but no required calibration,
  because the macOS budget makes 20 dedicated repetitions costly and E1
  holds too few macOS repetitions to show groups.
- Took the probe's cost limits (10 s ubuntu, 15 s macOS) as about 1% of
  E1's release-guard repetitions; they are a judgement for review.

## References

- Evidence: `meta/work/PP-1043-run-the-release-guard-timing-experiment-e1.md`,
  Findings, "ubuntu", and the `e1-release-guard-ubuntu` entry of
  `meta/measurements/PP-1014-experiment-ledger.md`, both on PP-1043's
  branch until it merges
- Parent: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`,
  "Measurement approach"
- Related: PP-1015, PP-1020, PP-1022, PP-1043, PP-1045
- Code: `tasks/shared/ci_timing/comparison.py`,
  `tasks/shared/ci_timing/cpu_count.py`, `tasks/ci_experiment/generator.py`,
  `tasks/host.py`, `tasks/measure.py` (`measure:compare-ci`)
