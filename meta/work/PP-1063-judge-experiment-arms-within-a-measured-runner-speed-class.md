---
type: "work-item"
id: "PP-1063"
external_id: "PP-1063"
aliases: ["draft-ygtkpk"]
title: "Judge experiment arms within a measured runner speed class"
date: "2026-12-23T01:36:01+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "done"
kind: "story"
priority: "high"
parent: "work-item:PP-1014"
blocks: ["work-item:PP-1022", "work-item:PP-1038", "work-item:PP-1025", "work-item:PP-1032", "work-item:PP-1036", "work-item:PP-1024", "work-item:PP-1028", "work-item:PP-1030", "work-item:PP-1040", "work-item:PP-1016", "work-item:PP-1031", "work-item:PP-1018", "work-item:PP-1026", "work-item:PP-1042", "work-item:PP-1023", "work-item:PP-1035", "work-item:PP-1019"]
blocked_by: ["work-item:PP-1062"]
relates_to: ["work-item:PP-1043", "work-item:PP-1015", "work-item:PP-1020", "work-item:PP-1045", "work-item:PP-1027", "work-item:PP-1029", "work-item:PP-1034", "work-item:PP-1046", "work-item:PP-1049", "work-item:PP-1051", "work-item:PP-1050", "work-item:PP-1052", "work-item:PP-1017"]
source: "work-item:PP-1043"
tags: ["build-system", "ci", "measurement", "experiments"]
last_updated: "2026-12-24T00:16:43+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1063: Judge experiment arms within a measured runner speed class

**Kind**: Story
**Status**: Done
**Priority**: High
**Author**: Toby Clemson

## Summary

As the agent or contributor deciding a CI change under PP-1014's decision
rule, I want each experiment repetition's runner placed in a measured speed
class, and the candidate judged against the baseline only within the same
class, so that a verdict reflects the change rather than which arm drew
more slow runners. Every experiment repetition job, and every measured
`main.yml` job, runs a short, deterministic runner-speed probe and reports
its figures; the CI timing tool places the job in a speed class of its
stratum (its OS and, on macOS, its CPU count) against a checked-in
calibration; `measure:compare-ci` and the epic's decision rule judge each
class on its own, refusing a class too thin to judge rather than pooling
it; and `ci-experiment:push` tops up a thin class, up to a cap. The record
and the comparison document each gain a new schema version.

The ubuntu classes come from a calibration experiment run in this item,
and its outcome decides how much of the item is built. If the probe
separates the runners, or only one speed group is observed, the classes,
per-class comparison and top-up are built. If the probe cannot separate
the runners, the item closes with the probe and its figures shipped, the
failed calibration recorded, and a follow-up item owning the search for a
working probe, on which the items this one blocks then wait.

## Context

Child of PP-1014, group "Tooling and preconditions". The user chose this
option, classing runners by a speed measured in the job ("go with option
C", 23 December 2026), after E1's ubuntu perturbation check was decided
by runner draw. E1 is PP-1043's release-guard timing experiment; its
perturbation check compares a candidate arm that adds only diagnostics,
expected to cost nothing measurable, with the baseline.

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
- The record reports each job's Rust cache restores and whether each
  matched its key in full (`tasks/shared/ci_timing/rust_cache.py`).
- PP-1062, ready, makes the harness judge each repetition by its own
  job, so that a repetition GitHub cancelled without running no longer
  counts as landed. This item builds on its per-repetition outcomes.

Terms used below: a **stratum** is the set of jobs a comparison judges
together, keyed as `measure:compare-ci` keys it today, by OS and, on
macOS, by CPU count too; ubuntu is one stratum, whose runners all report
4 CPUs. A **speed group** is a set of repetitions whose release-guard
figures lie together, split from the others by Requirement 3's 10% gap
rule; E1's two groups are speed groups in this sense. A **speed class**
is a calibrated span of probe figures in which jobs are judged together.
A **judged timing** is the job, task or crate-count figure a comparison
judges, as distinct from a probe figure.

## Requirements

### 1. The runner-speed probe

- Every repetition job of an experiment workflow, and every `main.yml`
  job that runs `mise run host:cpu-counts` (18 jobs today; "measured
  `main.yml` jobs" below), runs the probe as its own step,
  straight after the CPU-count step and before any other `mise run`
  task. The generator refuses a job under test without it, as it does
  for the CPU-count step, and a workflow invariant pins this for every
  workflow with a `ci-experiment/**` push trigger and for `main.yml`.
  The three jobs that report their CPU count in the shell form, without
  mise (`ci-passed`, `approve-release`, `deploy-docs`), run no probe.
- The probe never fails its step, and so never fails a `main.yml` job, on
  a healthy runner: a probe that cannot measure prints a line that is not
  the contract line and exits 0, the job's speed is recorded as not
  reported, the run's qualification under PP-1050 is unaffected, and
  comparisons leave the job out as speed not reported.
- The probe is deterministic: it does the same fixed work on every run,
  with no input from the repository's sources, the cache or the network,
  so its time depends only on the runner. Each of its parts repeats its
  work a fixed number of times; the part's **figure** is the median of
  its repeats.
- Its workload starts as one all-core CPU-bound part, occupying every
  logical CPU at once, because E1's groups showed in parallel compile and
  test work. If the first calibration experiment (Requirement 3) fails
  with that part alone, the contributor adds both a single-core part and
  a memory-bound part, each reporting its own figure, and runs one
  second calibration experiment in full with the three-part workload.
  There is no third. The part whose figure places a job in a class is
  the **classifying part**, named in the calibration file. The workload
  never grows beyond these three parts.
- It prints one contract line, matched anywhere in a log line after
  GitHub's timestamp and any mise task prefix, in the manner of the
  CPU-count line: a fixed label; for each part, its figure and the
  lowest and highest of its repeats; and one checksum of the whole
  workload's results. The checksum's pinned value lives in the probe's
  code beside the workload and changes only when the workload does; a
  line whose checksum differs from it is read as not reported.
- It is cheap, whichever parts it runs: at most 20 s on every ubuntu
  runner, slow runners included, and at most 20 s on every macOS runner
  the live check draws.
- It runs the same way locally, as `mise run host:runner-speed`, so it
  can be developed and checked without CI, from any directory and
  without the network.
- A live check runs it on 3-CPU macOS: an experiment of at least 3
  repetitions with the shipped workload, recorded in the ledger, or
  recorded there as pending as the Acceptance Criteria allow.

### 2. The record and the figures

- The CI timing tool records each job's probe figures, each with the
  lowest and highest of its repeats, as reported or not reported, with
  the reason, as it does the CPU count. A calibration's guard band can
  therefore be computed from saved records alone.
- The record's schema version rises. Records are always rebuilt from
  saved run copies, so a copy saved before the probe rebuilds at the new
  version with every job's speed not reported; a saved `record.json` is
  not upgraded.
- The probe never counts as work under test, in experiment and measured
  `main.yml` jobs alike: it gives no task figure, and its step's duration
  is taken out of the job's execution time and out of any critical path
  the job lies on, in both arms. A job's execution time keeps today's
  span, from the job's start to its completion as GitHub's API reports
  them, less the probe step's duration; a critical path's job execution
  is taken the same way.

### 3. Speed classes and their calibration

- A calibrated stratum has one or more speed classes, set by a
  checked-in calibration file that the CI timing tool reads. A group's
  **observed span** runs from the lowest to the highest classifying
  figure of the calibration's warm repetitions in that speed group; its
  **class span** is the observed span widened on each side by the
  stratum's guard band. The calibration file records both, and placement
  reads the class span. The classes
  are fixed: the same runs are placed in the same classes whenever they
  are compared, so a verdict can be reproduced.
- In a calibrated stratum, a job's figure is placed:
  - in a class, when it lies within that class's widened span
  - nowhere, as **unclassified**, when it lies between the widened spans
    of two adjacent classes
  - nowhere, as **uncalibrated**, when it lies beyond the outermost
    widened span, or the stratum was calibrated on another probe. Such a
    job is never placed by guesswork, and the comparison reports that
    its stratum needs recalibrating.
  - nowhere, as **runner label not calibrated**, when the job's runner
    label differs from the one the stratum was calibrated on. Such a job
    asks for no recalibration: its remedy is a new slug with
    `--os <the calibrated label>`.
- A stratum with no calibration has one class covering every reported
  figure; its jobs are never unclassified or uncalibrated.
- Recalibrating is a deliberate change to the calibration file, made when
  a comparison reports a stratum needs it or when the runner image or
  label a stratum runs on changes, and carries its evidence. A label
  change shows as jobs left out as runner label not calibrated, which
  ask for no recalibration themselves; an image change is noticed by the
  contributor from GitHub's image announcements, not detected by the
  tool. The evidence is the calibration experiment's ID and run IDs and
  a ledger entry.
- `mise run measure:calibrate-speed` computes a calibration from one
  calibration experiment's saved records, by the rules below, and
  reports its outcome. On a holding outcome or one group observed it
  writes the stratum's entry in the calibration file, including why the
  classifying part was chosen, which the contributor commits as the
  deliberate change recalibrating is.
- The ubuntu stratum is calibrated in this item from a calibration
  experiment that runs the probe and `test:integration:release-guard`
  with the workload that ships, until at least 20 warm repetitions have
  landed. A calibration experiment is an A/A experiment on the existing
  harness: both arms are pushed from the same commit, and their
  repetitions are pooled.
- A repetition is **warm** when every Rust cache restore its job makes
  matches its key in full, as the record reports it, and **cold**
  otherwise. A cold release-guard figure measures the cache miss as well
  as the runner, so cold repetitions are recorded but take no part in
  the groups, the guard band or the classes. A calibration experiment
  has at most 40 repetitions; one with fewer than 20 warm repetitions
  among them is reported as **too cold**: that says nothing about the
  probe, so it is not an outcome of the calibration. The ledger records
  the attempt and its cold count, and the contributor runs the
  experiment again once `main`'s Rust cache entries are present
  (Dependencies). After two too-cold attempts, the item waits on PP-1017
  or on the user raising the Actions cache budget, and the ledger says
  which.
- A repetition's speed group is read from its release-guard figure:
  sorted, the warm repetitions' figures split into groups at every gap
  between neighbours wider than 10% of the lower one.
- Each part has its own guard band: the widest spread, highest repeat
  less lowest, of that part's repeats within any one warm repetition.
  A part **separates** the groups when, for every two groups adjacent in
  release-guard order, its figures do not interleave and the gap between
  their nearer edges is more than twice its guard band, so the widened
  spans neither meet nor overlap.
- A calibration experiment with at least 20 warm repetitions has one of
  three outcomes. A calibration experiment that PP-1062's push refuses
  for a failed repetition is restarted under a new slug and does not
  count as one of the two experiments:
  - **holds**: two or more groups are seen and at least one part
    separates them. The classifying part is the separating part whose
    narrowest adjacent-group gap is the largest multiple of twice its
    guard band, the all-core part on a tie, and the stratum's guard band
    is that part's.
  - **one group observed**: every warm repetition falls in one group.
    This passes no separation check. The all-core part is the
    classifying part and its guard band the stratum's; the stratum gets
    one class, so a later runner outside it is left out as uncalibrated and
    reported as needing recalibration. macOS strata are never
    calibrated on this outcome; until a macOS stratum's calibration
    holds, it is judged as one class, as today.
  - **fails**: two or more groups are seen and no part separates them.
    Nothing is written to the calibration file.
- The calibration **fails**, closing the item as below, when the second
  calibration experiment, with all three parts, fails; a first
  experiment that fails leads to the second (Requirement 1).
- Whatever the outcome, a ledger entry records the calibration
  experiment's ID, and for every repetition its run ID, its probe figures
  with their repeats' lowest and highest, its release-guard figure,
  whether it was warm, and its group. It also records each part's guard
  band, the outcome, and, for a calibration that holds, the classifying part and
  why it was chosen.
- When the calibration fails, the contributor closing the item creates
  the follow-up and edits the other items, and the item closes, done,
  in this state:
  - the probe, its workflow steps and the record's figures (Requirements
    1 and 2) ship, with `tasks/README.md` documenting them;
  - the ledger entry also says why the probe did not separate the
    groups: which parts were tried, and for each, how far the groups'
    figures overlapped or how far their gap fell short of twice the
    guard band;
  - a follow-up work item under PP-1014 owns finding a probe that
    separates the groups and building the classes, per-class comparison
    and top-up on it, citing the ledger entry;
  - every item in this item's `blocks` gains that follow-up in
    `blocked_by`, beside PP-1063, since the epic's rule
    still requires stratification by speed class, and the epic's child
    list names it;
  - no calibration file, classes, per-class comparison or top-up are
    built.
- macOS strata run the same probe from the start, so their figures
  accumulate within the macOS budget, but have no calibration until
  enough repetitions show more than one group. Calibrating them is not
  required to close this item.
- The calibration file names, for each calibrated stratum, the runner
  label, the outcome, the classifying part and why it was chosen, the
  classes and guard band, and the experiment and run IDs they came from.

### 4. The comparison

- `measure:compare-ci` places every job of the stratum in its speed class
  and compares the arms within each class, never across classes. It
  prints each class's runs per arm and spreads, and, per class, its
  verdict and regressions.
- Acceptance and spreads read the judged timing the comparison is asked
  to judge (its job, task or crate count), as today within the stratum;
  probe figures are only ever used to place jobs in classes.
- A class is judged when each arm has at least 5 runs in it. A class in
  which either arm has fewer than 5, zero included, while the other has
  any, is reported as too thin, naming how many more runs each arm needs,
  and is not judged; its runs are never pooled into another class,
  including when another class is judged.
- Jobs whose speed is not reported, unclassified or uncalibrated are
  listed as left out with that reason.
- The overall verdict is the first of these that holds:
  - **rejected** if any run of the candidate, in any class or left out
    for speed, has a failed task; if any candidate run's lane test count
    is below the baseline's lowest for that lane in the stratum; or if
    any judged class shows a regression
  - **too few runs** if no class is judged, naming each class's counts
    per arm
  - **accepted** if, in every judged class, the candidate's median is
    below the baseline's minimum in that class
  - **within noise** otherwise, including when one judged class accepts
    and another is within noise
- The test-count guard and the failed-task guard read every run of the
  stratum, whatever its class, since neither depends on runner speed. A
  run whose jobs are left out for speed (not reported, unclassified or
  uncalibrated) still counts toward both, and no speed reason removes a
  lane from the test-count guard.
- A regression is judged within the class, as today's rule judges it
  within the stratum, with an absolute floor of 2 s on job and task
  times: for a job, the candidate's median more than 2 s above the
  baseline's maximum in the class; for a per-task timing, a rise in its
  median in the class of both more than 5% and more than 2 s; for a
  third-party crate compile count, a rise of more than 5% in its median
  in the class; and for the critical path, which has no floor, its
  median above the baseline's maximum in the class.
- The JSON comparison document carries the classes, and its version
  rises.

### 5. Topping up a thin class

- PP-1062 decides each repetition's outcome: landed, which is settled
  or pending, or not landed with its reason; and a failed repetition
  refuses the push. This item adds the class on top and re-implements
  none of it.
- The target is `ci-experiment:push`'s `--repetitions`, 5 by default,
  the same as the 5 runs per arm a class needs to be judged.
- A repetition **lands in a class** of a stratum when PP-1062 counts it
  landed and settled and its job's probe figure on that stratum, read
  through the CI timing tool, is placed in that class. A settled
  repetition whose speed is not reported, unclassified or uncalibrated
  lands in no class, and so does every repetition PP-1062 counts as not
  landed. `ci-experiment:push` waits on pending repetitions before
  working out a push, as it waits on runs today.
- A stratum's target is met once one class of it holds the target in
  every arm.
- An arm's **shortfall** in a class is the target less its repetitions
  landed in that class, or nothing if it holds the target. While a
  stratum's target is unmet, `ci-experiment:push` tops up that
  stratum's class with the smallest sum of the arms' shortfalls, the
  faster class on a tie.
- Each repetition runs on every stratum of the experiment, so an arm's
  wanted push is its largest shortfall in the class topped up, taken
  over the strata whose target is unmet.
- An arm's **cap** is three times the target, counted against the
  repetitions PP-1062 counts as landed, whatever their class, each
  repetition number once across strata. Repetitions PP-1062 counts as
  not landed take no room under the cap. An arm's push is the smaller
  of its wanted push and its room under the cap.
- Once every arm with a shortfall in a class topped up is at its cap and
  a stratum's target is still unmet, `ci-experiment:push` pushes nothing
  more and reports too few runs with each class's counts per arm.

### 6. The epic's decision rule

PP-1014's "Stratification" and "Decision rule" bullets were amended when
this item was captured, and are kept in step with Requirements 4 and 5
and with what this item ships. In substance, the first two bullets below
are the epic's; the third is how this item applies its post-merge rule:

- **Stratification.** Comparisons are made within one stratum and,
  within it, one runner speed class, set by a speed probe that every
  experiment repetition and every measured `main.yml` job runs, against
  a checked-in calibration.
- **Decision rule.** Each speed class in which both arms have at least 5
  runs is judged on its own; a class with fewer in either arm is reported
  as too thin and never pooled. A candidate is accepted when at least one
  class is judged, in every judged class its median is below the
  baseline's minimum in that class, no lane's test count falls, no task
  fails in any of its runs, and it causes no regression in any judged
  class. Post-merge comparisons, which `measure:compare-ci` makes over
  `main.yml` runs, are judged within class in the same way.
- Post-merge comparisons need runs carrying the probe on both sides of
  the merge. For a merge with fewer than 8 qualifying probe-bearing runs
  before it, the comparison uses those it has, of the runs PP-1050's
  rule qualifies (this item only splits them by class); its ledger
  entry records
  each side's runs per class, and a class too thin to judge is recorded
  as such, not judged pooled.

### 7. Documentation

- `tasks/README.md` documents the probe's contract line, the speed
  classes, their calibration (cold repetitions included) and when to
  recalibrate, how `measure:compare-ci` reports classes, and how
  `ci-experiment:push` tops up a thin class; after a failed calibration,
  the probe, its figures and the calibration task only.

## Acceptance Criteria

### Whatever the calibration's outcome

- [x] Given an experiment generated by `ci-experiment`, then every
      repetition job runs the probe straight after its CPU-count step and
      before any other `mise run` task. The generator refuses a fixture
      job under test without the probe, and the workflow invariant fails
      on a fixture `ci-experiment/**` workflow whose repetition job lacks
      it or runs it after another `mise run` task.
- [x] Given `main.yml`, then every job that runs the CPU-count step runs
      the probe straight after it, and the workflow invariant fails on a
      fixture `main.yml` whose such job lacks the probe or runs it after
      another `mise run` task.
- [x] Given the probe run locally with `mise run`, then it prints one
      line matching the contract pattern with the pinned checksum and,
      for each part, a figure that lies between that part's lowest and
      highest repeat. Given a part whose repeats take 3, 1 and 2 units,
      then its figure is 2, its lowest 1 and its highest 3. Given the
      probe run from a directory outside the repository with the network
      unavailable, then its line carries the same pinned checksum.
- [x] Given fixture log lines carrying the contract line after GitHub's
      timestamp alone and after a timestamp and a mise task prefix, then
      each part's figure, lowest and highest are recorded as reported;
      given one whose checksum differs from the pinned value, then the
      job's speed is recorded as not reported, with that reason.
- [x] Given a run copy saved before this item, then its record rebuilds
      with every job's speed not reported; given a new record, then its
      schema version is one higher than today's.
- [x] Given a probe whose workload fails, then `mise run
      host:runner-speed` exits 0 without a contract line, the job's speed
      is recorded as not reported, and a fixture `main` run of such jobs
      still qualifies.
- [x] Given a fixture run whose job has a 12 s probe step, then the job's
      execution time is 12 s less than its span from the job's API start
      to its completion, the critical path through the job is 12 s shorter than the
      same path with the probe step counted, and no task figure names the
      probe.
- [x] Given fixture calibration records of 20 warm repetitions, then
      `measure:calibrate-speed` reports: for release-guard figures
      including 800, 820, 900, 1,000 and 1,100 s, those five split into
      {800, 820, 900} and {1,000, 1,100}; for groups whose all-core
      figures are more than twice the guard band apart, holds, with each
      class's span widened by the guard band; for a gap of exactly twice
      the guard band, or less, or interleaving figures, fails; for two
      parts that both separate, the one with the larger multiple
      classifies; for one group, one group observed with one class; and
      a cold repetition takes no part in any group or guard band. Given
      40 repetitions of which 19 are warm, then it reports too cold with
      a cold count of 21 and writes no calibration; given 20 warm among
      the first 40, then it reports an outcome. Given warm repetitions
      whose all-core repeats spread by 0.2, 0.5 and 0.3 units and a cold
      one spreading by 2.0, then the guard band is 0.5, and a group
      observed from 4.0 to 4.4 has the class span 3.5 to 4.9. Given two
      separating parts on an equal multiple, then the all-core part
      classifies; given three groups of which only one adjacent pair
      separates, then it fails; given a fails outcome, or one group
      observed on a macOS stratum, then it writes no calibration entry.
- [x] Given a too-cold calibration attempt, then the ledger records its
      experiment ID and cold count before the experiment is run again.
      (No attempt was too cold: both calibration entries record a cold
      count of 0. The entry template carries the field and
      `test_experiment_ledger.py` pins it.)
- [x] Given the ubuntu calibration experiment, run with the shipped
      workload, then every probe line matches the contract pattern with
      the pinned checksum, every probe step takes at most 20 s on runners
      of every group it observed, and its ledger entry carries every
      repetition's figures and the outcome Requirement 3 names.
- [x] Given a live experiment of at least 3 repetitions landed on 3-CPU
      macOS, then the same holds with at most 20 s. If GitHub's hosted
      macOS runners or the experiment gate do not admit them, the ledger
      records the macOS check as pending, a follow-up item under PP-1014
      owns it, and the item may close on ubuntu's evidence.
      (Passed. The ledger's `speed-calibration-ubuntu-2` entry first
      deferred the check, as hosted macOS runners are scarce and
      `e1-release-guard-macos-2` was landing probe-bearing macOS
      repetitions that could stand in for it. Read on 2026-12-25 (UTC)
      with `measure:ci-run` from
      `e1-release-guard-macos-2`'s landed repetitions, as
      `measure:calibrate-speed` refuses an experiment that is not A/A:
      runs 51706940578, 51713722233, 51762957631, 51701341666 and
      51718254100 each ran on a 3-CPU `macos-latest` runner, each probe
      line carried checksum `cd057ad050d3ab64`, and the probe steps took
      11 to 16 s, within the 20 s macOS budget (D83). The ledger's
      `e1-release-guard-macos-2` probe check entry records it as passed.)
- [x] `mise run` exits 0.

### When the calibration holds or observes one group

- [x] Given the ubuntu calibration, then the calibration file names the
      runner label, the outcome, the classifying part and why it was
      chosen, each class's observed and class span, the guard band and
      the experiment and run IDs, and these agree with the ledger entry.
      If it holds, the gap between every two adjacent groups'
      classifying figures is more than twice the guard band; if one
      group is observed, the file has one class.
- [x] Given a calibration with classes fast and slow and a guard band,
      then figures within a class's observed span, or beyond it by no
      more than the guard band, are placed in that class, on either side
      of it;
      figures between the two widened spans are left out as
      unclassified; figures beyond the outermost widened span, or from a
      stratum calibrated on another probe, are left out as uncalibrated
      with the stratum reported as needing recalibration; and jobs from a
      runner label other than the calibrated one are left out as runner
      label not calibrated, asking for no recalibration, their remedy a
      new slug with `--os <the calibrated label>`.
      Given a stratum with no calibration, then every reported figure is
      placed in its one class and no job is left out as unclassified or
      uncalibrated.
      (Pinned by `test_speed_classes.py`: placement within and beyond
      each observed span by the guard band, between the widened spans
      and beyond the outermost, with
      `test_a_job_on_another_runner_label_is_not_calibrated_for` and
      `test_only_another_probe_or_a_figure_beyond_needs_a_recalibration`
      for the label and recalibration clauses, and `TestUncalibrated`
      for the uncalibrated stratum; and by
      `test_comparison.py::test_a_job_on_another_label_asks_for_no_recalibration`.)
- [x] Given fixture arms reproducing E1's draw (baseline 6 fast and 4
      slow, candidate 3 fast and 7 slow, the medians within each class as
      E1 measured them), then the verdict is too few runs, reporting the
      fast class short by 2 candidate runs and the slow class short by 1
      baseline run, and naming no regression.
      (Pinned by
      `test_comparison.py::test_e1s_draw_is_too_few_runs_naming_what_each_class_lacks`:
      the verdict is too few runs, the fast class short by 2 candidate
      runs, the slow class short by 1 baseline run, and no regression is
      named. Each arm's release-guard median in each class is E1's:
      fast 835.5 s and 832.2 s, slow 1,096.2 s and 1,106.9 s.)
- [x] Given fixture arms with at least 5 runs per arm in both classes, in
      which each arm's release-guard figures in each class span E1's
      range for that class (fast 766–915 s, slow 1,078–1,149 s) with E1's
      medians and every other figure is equal across the arms, but with
      more slow runs in the candidate, then the verdict is within noise
      and no regression is named, although pooling the same runs would
      put release-guard's candidate median more than 5% above the
      baseline's.
      (Pinned by
      `test_comparison.py::test_equal_arms_on_an_uneven_draw_are_within_noise`:
      within noise, no regression, and `compare_arms_pooled`, judging the
      same runs pooled, rejects them on release-guard's candidate median
      being more than 5% above the baseline's. Each arm's release-guard
      figures span 766 to 915 s in the fast class and 1,078 to 1,149 s in
      the slow, with E1's medians: fast 835.5 s and 832.2 s, slow
      1,096.2 s and 1,106.9 s.)
- [x] Given fixture arms with 6 runs per arm in the fast class, the
      candidate's median below the baseline's minimum there, and 2
      baseline and 3 candidate slow runs whose figures would raise a
      pooled candidate median by more than 5%, then the verdict is
      accepted, the fast class is judged on its 6 runs per arm alone, and
      the slow class is reported too thin, short by 3 baseline and 2
      candidate runs.
      (Pinned by
      `test_comparison.py::test_one_judged_class_decides_while_the_other_is_too_thin`:
      the fast class is judged on 6 runs per arm, its candidate median
      725 s below the baseline minimum 800 s; the slow class is too thin
      by 3 baseline and 2 candidate runs; the verdict is accepted; and
      pooling the same runs puts the candidate median at 900 s against
      the baseline's 835 s, more than 5% up: `compare_arms_pooled`,
      judging the same arms pooled, rejects them on that median.)
- [x] Given fixture arms in which one judged class has a task whose
      candidate median is more than 5% above the baseline's, then the
      verdict is rejected and names the class and the task; the same
      holds for a third-party crate compile count more than 5% up in one
      judged class, and for a job whose candidate median is above the
      baseline's maximum in one judged class. Given one in which every
      judged class has the candidate's median below the baseline's
      minimum in that class, then the verdict is accepted; given one in
      which one judged class meets that and the other is within noise,
      then the verdict is within noise.
      (The rejections name the class and the figure. Since the 2 s
      floor, a task regresses per class only when its median rose by
      more than 5% and more than 2 s, and a job only when it passed the
      baseline maximum by more than 2 s; the fixtures' rises are far
      past both. Pinned by
      `test_comparison.py::test_a_regression_in_one_judged_class_rejects_naming_it`
      for the task median, the crate count and the job maximum; the
      accepted case by
      `test_comparison.py::test_every_judged_class_below_its_baseline_minimum_is_accepted`
      and the within-noise case by
      `test_comparison.py::test_one_class_below_its_baseline_minimum_and_one_within_noise`,
      each on a two-class fixture, and every combination of class
      verdicts by
      `test_comparison.py::test_the_class_verdicts_and_guards_map_to_one_verdict`.)
- [x] Given a candidate run with a failed task in a class too thin to
      judge, or left out as speed not reported, unclassified or
      uncalibrated, with no class judged, then the verdict is rejected.
      Given a fast-class candidate run whose lane test count is below
      the baseline's lowest in the stratum, which lies in the slow
      class, then the verdict is rejected; given one below the
      fast-class baseline's lowest but not below the stratum's lowest,
      then the test-count guard does not reject it. Given a candidate run
      left out as speed not reported, unclassified or uncalibrated whose
      lane test count is below the baseline's lowest in the stratum, then
      the verdict is rejected. Given a job with no
      probe line, then it is listed as left out with the reason speed
      not reported.
- [x] Given before-merge and after-merge `main.yml` records whose probe
      figures fall in two classes, one with fewer than 5 runs on one
      side, then `measure:compare-ci` judges the other class alone,
      reports that one too thin, and prints each side's runs per class.
      Given before-merge records of which some were saved before the
      probe, then those jobs are left out as speed not reported and never
      pooled into a class.
      (Pinned by `test_comparison.py::TestPostMergeComparisons`:
      `test_each_sides_runs_are_judged_per_class_and_a_thin_class_reported`
      judges the fast class on 6 runs a side and reports the slow class
      too thin with 3 before-merge runs; and
      `test_records_from_before_the_probe_are_left_out_never_pooled`
      mixes 3 unprobed and 6 probed fast before-merge records, judges
      the fast class on the 6 probed ones and lists the 3 unprobed as
      left out with the reason speed not reported. The runs per class
      each side prints are pinned by
      `test_comparison_report.py::test_each_class_names_its_runs_per_arm_and_its_verdict`.
      Through `measure:compare-ci` itself,
      `test_compare_ci_golden.py::TestPostMergeTaskLevelGolden` judges
      before-merge and after-merge `main.yml` records against the fixture
      calibration: the fast class on 6 runs a side, the slow class too
      thin with 3 before-merge runs, each class's runs per arm printed,
      and the 3 unprobed before-merge records left out as speed not
      reported.)
- [x] Given the JSON comparison document, then it carries each class with
      its runs per arm, each arm's lowest, median and highest judged
      timing, its
      verdict and regressions, and its version is one higher than
      today's.
- [x] Given a target of 5 and E1's landed draw, then `ci-experiment:push`
      tops up the slow class, pushing 1 baseline repetition and no
      candidate repetition. Given equal shortfalls in the fast and slow
      classes, then it tops up the fast class; given one class holding 5
      in every arm, then it pushes nothing. Given ubuntu short by 2 and
      3-CPU macOS short by 1 in an arm, then it pushes 2 repetitions for
      that arm.
- [x] Given an arm 2 below its cap whose shortfall in the class topped up
      is 3, then `ci-experiment:push` pushes 2 for that arm. Given every
      short arm at its cap with the target unmet, then it pushes nothing
      and reports too few runs with each class's counts per arm. Given an
      arm whose repetitions each ran on ubuntu and 3-CPU macOS, then each
      repetition number takes one place under the cap.
- [x] Given a repetition PP-1062 counts as not landed, then it lands in no
      class and takes no room under the cap. Given a settled repetition
      whose speed is not reported, or that is unclassified, then it
      lands in no class and takes room under the cap; the same holds for
      an uncalibrated one. Given an arm with 2 pending and 13 settled
      repetitions, then `ci-experiment:push` waits for the pending ones
      before working out a push; if both settle, it counts all 15
      against a cap of 15 and pushes nothing; if one is cancelled, it
      counts 14 and may push 1.
- [x] PP-1014's "Stratification" and "Decision rule" bullets agree with
      Requirements 4 to 6, and `tasks/README.md` documents the probe, the
      classes and their recalibration, the per-class report and the
      top-up.

### When the calibration fails

- [ ] Given a second calibration experiment, with all three parts, that
      fails, then its ledger entry says which parts were tried and by how
      much each fell short; a follow-up work
      item under PP-1014 owns finding a working probe and cites the
      entry; every item in this item's `blocks` lists the follow-up in
      `blocked_by`, and PP-1014's child list names it; no
      calibration file, class, per-class comparison or top-up is built;
      and `tasks/README.md` documents the probe and its figures.
      (Does not apply: the second calibration,
      `speed-calibration-ubuntu-2`, holds.)

## Open Questions

- None.

## Dependencies

- Blocked by: PP-1062, which judges each repetition by its own job, so
  that a repetition GitHub cancelled without running is not landed. The
  per-class count (Requirement 5) reads PP-1062's per-repetition outcomes
  rather than re-implementing them. The item also builds on PP-1045's
  CPU-count step, PP-1020's CI timing tool and PP-1015's harness
  generator and `ci-experiment:push`, all of which it changes.
- Blocks: PP-1022, whose option comparisons on ubuntu are exposed to the
  runner draw E1 met, and the stage and merge-to-release improvement
  loops (PP-1038, PP-1025, PP-1032, PP-1036), whose candidates are
  decided by the rule. By the user's decision of 23 December 2026
  ("option B"), every improvement under the epic is judged by this
  item's per-class rule, so it blocks them too: stage 1's PP-1024,
  PP-1028 and PP-1030; stage 2's PP-1040, PP-1016 and PP-1031; stage
  3's PP-1018; and merge to release's PP-1026, PP-1042, PP-1023,
  PP-1035 and PP-1019. PP-1021 and PP-1041 wait for it through PP-1022.
  The one exception is stage 1's PP-1017, the cache hygiene fix: this
  item's calibration may need PP-1017 to bring `main`'s Rust cache
  entries back (Calibration preconditions), so blocking it would
  deadlock the two. PP-1017's experiment is judged within the stratum by
  the epic's pooled rule from before this item, which
  `measure:compare-ci` keeps for it behind an explicit flag that is
  never the default and whose verdict says the comparison was pooled
  across speed classes; its ledger entry says so, so that a verdict a runner draw may have decided can be
  re-checked. If the calibration fails, every item this one blocks is
  also blocked by its follow-up item (Requirement 3). PP-1062's own
  `blocks`
  gains PP-1063 when PP-1062 merges, as it lives in another workspace
  until then; whoever moves this item to in progress checks the edge.
- Ordering:
  - Only the top-up (Requirement 5) reads PP-1062's per-repetition
    outcomes; it is built after PP-1062 merges, and everything else
    proceeds without it. Harness and generator changes merge to `main`
    before a live calibration experiment uses them, as the harness's
    trust boundary requires.
  - PP-1043's findings and ledger entry, which this item's fixtures and
    ledger entry build on, merge first; otherwise this item's ledger
    entry is rebased onto PP-1043's once it merges.
  - PP-1015 is still in progress; its remaining live checks either
    finish before this item changes the generator and
    `ci-experiment:push`, or are read against the harness as changed
    here.
  - The `main.yml` probe should merge early, so that probe-bearing runs
    build up before the improvements the rule gates merge; merges soon
    after it should expect thin classes before the merge.
  - The probe, its workflow steps and the record (Requirements 1 and 2)
    are delivered and merged as their own increment, ahead of the
    calibration, so probe-bearing `main.yml` runs build up early.
  - Items in flight that add a `main.yml` job running the CPU-count
    step, or move that step, inherit the probe's workflow invariant once
    this item merges. Among them, stage 1's PP-1017, PP-1024, PP-1028
    and PP-1030 change `main.yml` jobs. PP-1017, if merged before the
    probe, is judged after its merge by the pooled rule, having no
    probe-bearing runs. Any of them merged after the probe, before 5
    probe-bearing runs per class build up, has its post-merge classes
    recorded too thin, as Requirement 6 says.
  - If PP-1043's E1 is still collecting repetitions when this item's
    generator and comparison changes merge, E1's remaining repetitions
    are pushed from a workspace at E1's base, as the generator refuses a
    job under test without the probe, so every E1 repetition reads as
    speed not reported, and E1 is judged from that workspace, by the
    rule it was planned under; its ledger entry records which.
- Calibration preconditions: the calibration experiment, the macOS live
  check and any top-up are pushed by `ci-experiment:push`, which needs:
  - the experiment gate to admit the runs: its budget gate, and, for
    macOS repetitions, no real macOS jobs queued;
  - the user's `gh` login, through which the harness and the CI timing
    tool read GitHub;
  - enough of GitHub's API budget for the runs' records.
  Experiment jobs only restore caches and never save them, so the
  calibration needs no writable cache, but it needs `main`'s Rust cache
  entries to be present to run warm. The repository's Actions cache is
  over its 250 GB limit (about 266.7 GB on 2026-12-23), so GitHub may
  evict those entries. The calibration records cold repetitions but
  groups only warm ones, and a too-cold experiment is run again once the
  entries are back: after `main` next saves them, after PP-1017's cache
  hygiene brings the cache under its limit, or after the user raises the
  Actions cache budget. This item accepts that wait rather than
  depending on PP-1017.
- External: GitHub's hosted ubuntu runner fleet, whose hardware mix and
  capacity are outside the project's control. A change to the mix shows
  as unclassified or uncalibrated jobs and prompts recalibration.
- External: the macOS live check needs GitHub's hosted 3-CPU macOS
  runners to take its repetitions; runner capacity and the gate both
  held up E1's macOS arms. The item does not wait on them (Acceptance
  Criteria).
- Related: PP-1043, whose E1 findings and ledger entry are the evidence;
  PP-1015, whose generator emits the probe step and whose
  `ci-experiment:push` tops up thin classes; PP-1020, whose record and
  comparison change; PP-1045, whose CPU-count contract the probe's line
  follows; PP-1027, PP-1029, PP-1046, PP-1049 and PP-1051, which read
  saved records, which stay readable with speed not reported; PP-1034,
  whose findings on macOS runner labels may bear on how macOS strata are
  calibrated; PP-1050, which decides which `main.yml` runs qualify for
  post-merge comparisons; PP-1052, whose landed count PP-1062 refines.
- Budget: one calibration experiment is 20 to 40 ubuntu repetitions of
  13 to 19 minutes each, about 5 to 13 runner hours; at most two
  experiments, plus any too-cold re-runs, are needed. The calibration
  experiments, the live check and any top-up repetitions spend
  experiment runs and, on macOS, macOS job time within the epic's
  budget; the probe adds at most 20 s to each measured
  `main.yml` ubuntu job and at most 20 s to each macOS one.

## Assumptions

- The speed groups E1 saw belong to the runner a job is given and hold
  for the job's whole life, so a probe run at the job's start predicts
  how fast its tasks run. The calibration tests this: if it does not
  hold, the item closes on the failed calibration (Requirement 3).
- A few seconds of fixed CPU work can tell the groups apart, given that
  they are about 25% apart with nothing between in E1.
- Judging within a class is a fair test of a change: a change is assumed
  to act alike on fast and slow runners, so that a saving measured in one
  class stands for both. This is accepted untested; a candidate whose
  judged classes move in opposite directions would call it into
  question, and the contributor writing its ledger entry should say so.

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
  (speed not reported, unclassified, uncalibrated) next to the CPU-count
  ones. The calibration file can sit beside
  `tasks/shared/ci_timing/reference_figures.toml`.
- The record already holds each job's runner labels, which the
  uncalibrated check reads, and its Rust cache restores, which the warm
  check reads.
- The generator already makes experiment jobs' cache steps restore-only
  (`tasks/ci_experiment/cache_actions.py`).
- `ci-experiment:push` counts landed repetitions per arm against
  `--repetitions` (`tasks/ci_experiment/history.py`,
  `tasks/ci_experiment/push.py`); PP-1062 changes that count to
  per-repetition outcomes, and the per-class count reads them.
- E1's runs predate the probe, so they cannot be re-judged by class; the
  fixtures should be built from E1's figures and the classes the
  findings assign.

## Drafting Notes

- Chose `story`, as for the other capability changes to the epic's
  tooling (PP-1015, PP-1020, PP-1049).
- Made the classification read the probe rather than a figure the run
  already reports (such as `build:server:dev`), because a figure the
  change under test could affect would make the class depend on the
  candidate.
- Required every judged class to accept, and at least one class to be
  judged at 5 runs per arm, so the rule never needs fewer runs than
  today's, and never pools across classes. The failed-task and
  test-count guards read every run, as neither depends on speed.
- Gave macOS the probe from the start but no required calibration,
  because the macOS budget makes 20 dedicated repetitions costly and E1
  holds too few macOS repetitions to show groups.
- Took the probe's cost limits (10 s ubuntu, 15 s macOS) as about 1% of
  E1's release-guard repetitions, then raised ubuntu's to 20 s, under 3%
  of them, when the first calibration failed and the probe grew to three
  parts, and later macOS's to 20 s too, when a 3-CPU macOS probe step of
  E1's took 16 s.
- Set the speed-group gap at 10%, below E1's 18% gap between groups
  (915 s to 1,078 s) and above the steps within them.
- Delivery order: the probe and its record first, then the ubuntu
  calibration, then the per-class comparison, then the top-up, so the
  calibration decides whether the rest is built.
- Topping up the nearest class pushes the fewest repetitions that could
  meet the target; as draws are random, a push may need repeating once
  its repetitions land, which the cap bounds.
- Grouped only warm repetitions, because a cold release-guard figure
  would read a cache miss as a slow runner. A too-cold experiment is
  re-run rather than counted as a failed calibration, because it tests
  the cache, not the probe.
- Bounded the calibration at two experiments, the second adding both
  extra parts at once, so the failure path is reached at a known cost.
- Settled by the user, 23 December 2026, closing the draft's open
  questions:
  - Class boundary: fixed per stratum, calibrated once and checked in,
    rather than clustered per comparison, so verdicts are reproducible.
    Recalibration follows figures outside every class plus the guard
    band, which are refused as uncalibrated, or a runner image or label
    change, and is a deliberate change with its evidence. Settled by the
    user, 25 December 2026: a job on a runner label other than the
    calibrated one is left out as runner label not calibrated and asks
    for no recalibration; its remedy is a new slug with
    `--os <the calibrated label>`.
  - Post-merge comparisons: `main.yml`'s measured jobs run the probe in
    this item, within its time budget and left out of figures, so the
    epic's before-and-after comparisons are judged by class too.
  - Topping up: `ci-experiment:push` counts repetitions per class and
    tops up automatically, capped at three times the target per arm,
    after which it reports too few runs with the counts.
  - Classes that disagree: the stricter rule stands; accepted in one
    class but within noise in another is within noise.
  - Workload: decided at calibration from evidence, starting with the
    all-core CPU-bound part and adding a single-core or memory-bound part
    only if it fails to separate the runners; the calibration file
    records the figure chosen. Bounded after review pass 4 to adding
    both extra parts at once (Requirement 1).
- Decided by the coordinator (the agent running the epic's work for
  the user) after review pass 3, 23 December 2026:
  - A failed calibration closes the item, with the failure recorded and
    a follow-up item owning a working probe, on which the blocked items
    then wait; the item no longer stays in progress for the user's
    decision.
  - One group observed keeps one class rather than passing vacuously.
  - Counting a repetition cancelled without running is PP-1062's fix,
    which this item depends on rather than repeats.
- Decided by the coordinator when planning, 23 December 2026: the probe
  runs in exactly the `main.yml` jobs running `mise run host:cpu-counts`;
  older records are rebuilt from copies, with no upgrade of a saved
  record; execution time keeps its API span less the probe step; the
  calibration experiment is A/A on the existing harness; the probe never
  fails a `main.yml` job on a healthy runner; the test-count guard reads
  the whole stratum whatever the speed class; only the top-up waits for
  PP-1062 to merge.

## References

- Evidence: `meta/work/PP-1043-run-the-release-guard-timing-experiment-e1.md`,
  Findings, "ubuntu", and the `e1-release-guard-ubuntu` entry of
  `meta/measurements/PP-1014-experiment-ledger.md`, both on PP-1043's
  branch until it merges
- Parent: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`,
  "Measurement approach"
- Blocker: `meta/work/PP-1062-count-a-repetition-as-landed-only-when-its-job-ran.md`,
  in another workspace until it merges
- Blocks: PP-1016, PP-1018, PP-1019, PP-1022, PP-1023, PP-1024, PP-1025,
  PP-1026, PP-1028, PP-1030, PP-1031, PP-1032, PP-1035, PP-1036, PP-1038,
  PP-1040, PP-1042
- Related: PP-1015, PP-1017, PP-1020, PP-1027, PP-1029, PP-1034, PP-1043,
  PP-1045, PP-1046, PP-1049, PP-1050, PP-1051, PP-1052
- Code: `tasks/shared/ci_timing/comparison.py`,
  `tasks/shared/ci_timing/cpu_count.py`,
  `tasks/shared/ci_timing/rust_cache.py`, `tasks/ci_experiment/generator.py`,
  `tasks/ci_experiment/cache_actions.py`, `tasks/host.py`,
  `tasks/measure.py` (`measure:compare-ci`)
