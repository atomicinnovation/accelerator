---
type: "work-item"
id: "draft-g3rqsw"
title: "Classify runner speed on what job time actually depends on"
date: "2026-12-26T18:09:55+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "story"
priority: "high"
parent: "work-item:PP-1014"
blocks: ["work-item:PP-1022"]
relates_to: ["work-item:PP-1063", "work-item:PP-1043", "work-item:PP-1068", "work-item:PP-1065"]
source: "work-item:PP-1043"
tags: ["build-system", "ci", "measurement", "experiments"]
last_updated: "2026-12-26T18:30:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# draft-g3rqsw: Classify runner speed on what job time actually depends on

**Kind**: Story
**Status**: Draft
**Priority**: High
**Author**: Toby Clemson

## Summary

As the agent or contributor deciding a CI change under PP-1014's decision
rule, I want a runner's speed class to reflect the speed that job and
task times actually depend on, so that two arms judged within one class
ran on runners of matching speed, and a verdict reflects the change
rather than the runner draw. PP-1063 classifies ubuntu runners on the
probe's single-core part. E1's re-run (PP-1043's release-guard timing
experiment) shows that this leaves multi-core speed differences inside a
class large enough for a diagnostics-only candidate to be rejected on
tasks it cannot affect.

This item chooses, on recorded evidence, a classification that follows
the multi-core speed the builds and tests use, keeping the separation
rule's intent that no class boundary lies inside the probe's noise;
recalibrates ubuntu on it; shows on E1's records that the false rejection
disappears while an injected regression is still rejected; and states
where 3-CPU macOS stands under the new rule. If no candidate design
qualifies, the item closes on a recorded negative result and a follow-up
takes over.

## Context

Child of PP-1014, group "Tooling and preconditions". PP-1063 (done)
places every probe-bearing job in a speed class of its stratum against
`tasks/shared/ci_timing/runner_speed_calibration.toml`, and
`measure:compare-ci` judges each class on its own. Its probe has three
parts (all-core, single-core, memory), each reporting its figure (the
median of 5 timed repeats) and its lowest and highest repeat.

**Why single-core classifies today.** In `speed-calibration-ubuntu-2`
(the ledger's "Runner speed calibrations") the all-core part failed the
separation rule: fast 0.581–0.9858 s, slow 1.0403–1.4002 s, a gap of
0.0545 s against twice its guard band, 0.6232 s. The guard band is the
widest highest-less-lowest spread of any one warm repetition's repeats,
and the all-core band (0.3116 s) came from a single stalled repeat in
baseline rep 1. Five more repetitions in both groups have a highest
repeat 0.18–0.27 s above their figure, on figures from 0.76 to 1.07 s,
which the ledger reads as stalls of a fixed length that the median
ignores and the band does not. Single-core separated (gap 0.0141 s, 1.57
times twice its guard band), so it became the classifying part: fast
class span 0.0474–0.083 s, slow 0.0881–0.1087 s.

**What E1's re-run showed.** `e1-release-guard-ubuntu-2` is a
perturbation check whose candidate adds only diagnostics to the
release-guard lane, so it cannot slow the tasks that finish before that
lane starts (`build:server:dev`, `build:cli:dev`,
`build:cli:fixture-size`). Judged within PP-1063's classes, the slow
class was within noise, but the fast class was rejected twice: over 10
runs per arm naming 16 task times more than 5% up, and over 15 per arm
naming 10, including `build:server:dev` (44.7 → 48.8 s, +9%) and
`build:cli:fixture-size` (35.9 → 38.3 s, +7%). The probe figures explain
it:

- the arms' single-core medians in the fast class are equal (0.0699 and
  0.0701 s over the first 10 per arm; 0.0694 and 0.0700 s over 15);
- the candidate's all-core median in the fast class is 7% slower
  (0.733 → 0.785 s over 15 per arm);
- all-core tracks the job better than single-core does: over the 30 fast
  runs, correlation 0.57 with the job and 0.46 with release-guard, against
  0.34 and 0.24 for single-core;
- dividing each run's times by its all-core figure, the candidate's
  rises fall from release-guard +9.6% and job +6.4% to +6% and +5%.

So within PP-1063's fast class the candidate drew runners slower at the
multi-core work cargo builds do, and that draw produced a rejection: the
failure PP-1063 exists to prevent. Every comparison judged within today's
classes is exposed to it, PP-1022's option comparisons next among them.

Whether the diagnostics cost anything on release-guard itself is not
known: PP-1043 states the fast-class release-guard rise as a cost of at
most about 24 s, and the slow class, where the arms' runners match, shows
none. This item therefore judges its fix on the tasks the candidate
cannot affect, and records the release-guard verdict without requiring
it.

**Terms.** As PP-1063 defines them: **stratum**, **speed group**, **speed
class**, **guard band**, **observed span**, **class span**, **separates**,
**warm** and **judged timing**, and a calibration's outcomes **holds**,
**one group observed**, **fails** and **too cold**. New here:

- a **placing figure** is a per-job number read from the probe that
  placement compares with a class's span: a part's figure (as today), or
  a statistic derived from one or more parts' figures, lowest and
  highest;
- the **classifying measure** is the set of placing figures a stratum's
  calibration places on, with the rule computing each one's guard band;
  it replaces PP-1063's classifying part, which is the special case of
  one part's figure with the widest-spread band;
- where a classifying measure has more than one placing figure, a job is
  placed in a class only when every placing figure lies in that class's
  span on that figure; otherwise it is left out, as **placing figures
  disagree** when they lie in different classes' spans, and as PP-1063's
  unclassified or uncalibrated otherwise;
- a **false rejection** is a rejected verdict on a candidate whose change
  cannot have caused it;
- a **pre-lane task** is one of `build:server:dev`, `build:cli:dev` and
  `build:cli:fixture-size`, which finish before release-guard's first
  cargo invocation in every E1 repetition.

## Requirements

### 1. Choosing the classifying measure (first phase)

- Before any code or probe change, the contributor judges each candidate
  classifying measure offline, on `speed-calibration-ubuntu-2`'s and
  `e1-release-guard-ubuntu-2`'s saved records, against the Acceptance
  Criteria that those records can answer, and records the results in the
  plan. `e1-release-guard-ubuntu-without-lane` is held out: it is not
  read while choosing.
- Candidates include:
  - the all-core figure, with a guard band a single stalled repeat cannot
    set (for example the largest figure-less-lowest difference of any
    warm repetition, or a median or trimmed statistic of the
    repetitions' spreads);
  - the all-core and single-core figures together, a job placed only
    when both agree;
  - classes with spans on both those figures (two-dimensional).
- A candidate whose probe change could not keep the probe step within
  20 s (Requirement 5) is ruled out before evidence is gathered.
- The chosen measure is the first that meets the criteria in this order
  of preference: no probe or record change, then a record change only,
  then a probe change. Once chosen, the plan re-sizes the rest of the
  item, since a probe change brings a new calibration experiment and
  macOS probe check.

### 2. The classification

- Whatever the measure, the separation rule's intent holds: in a
  calibration that holds, the gap between every two adjacent classes on
  every placing figure exceeds twice that figure's guard band.
- Each placing figure's guard band is no narrower than the largest
  figure-less-lowest difference of any warm repetition on that figure,
  so that ordinary noise, as opposed to an upper-side stall, still widens
  the class.
- The guard band stays computable from saved records alone. If the chosen
  band needs more of each part's repeats than the record keeps today
  (figure, lowest, highest), the probe's contract line and the record
  carry what it needs, and the record's schema version rises.
- The calibration file names each stratum's classifying measure and why
  it was chosen, and the file's version rises; a stratum entry of the old
  version is read as uncalibrated, with recalibration asked for.
- Placement keeps PP-1063's outcomes and reasons (in a class,
  unclassified, uncalibrated, runner label not calibrated, speed not
  reported), adding placing figures disagree where the measure has more
  than one figure.

### 3. Calibration

- `measure:calibrate-speed` computes the classification by the new rule
  and reports, for every candidate measure, each placing figure's guard
  band and each adjacent gap as a multiple of twice that band.
- The ubuntu stratum is recalibrated: from `speed-calibration-ubuntu-2`'s
  saved records if they carry what the measure needs, otherwise from a
  new A/A calibration experiment with the shipped probe under PP-1063's
  rules (at least 20 warm repetitions, at most 40, a too-cold attempt
  re-run).
- A ledger entry under "Runner speed calibrations" records the
  recalibration: its experiment and run IDs, every repetition's figures,
  the guard bands, the outcome, the classifying measure and why, the
  candidates rejected and the criterion each failed, and the new
  calibration file's sha256.
- 3-CPU macOS: the ledger entry and `tasks/README.md` state whether the
  new rule could calibrate it from the probe-bearing macOS repetitions on
  record and, if not, how many more warm repetitions it would need.
  PP-1063's rules stand: a macOS stratum is never calibrated on one group
  observed, and until a calibration holds it is judged as one class.

### 4. Evidence

All judgements below are made with `measure:compare-ci` against the new
calibration, by a test or task that loads the saved records; where a
regression is injected, the named figures of every candidate run are
multiplied before the comparison reads them.

- `e1-release-guard-ubuntu-2` (every landed repetition) is re-judged on
  the job figure and on each task figure.
- `speed-calibration-ubuntu-2`'s A/A arms are judged.
- `e1-release-guard-ubuntu-without-lane`, held out from the choice, is
  re-judged on the job figure, as a recorded verdict PP-1022 reads.
- Detectability: `e1-release-guard-ubuntu-2` is judged with an injected
  rise on the candidate's release-guard and job figures.
- The ledger entry records each judgement's verdict under both the old
  and the new calibration, how many runs per arm each leaves out and
  why, and the smallest injected whole-percent rise, from 1% to 10%,
  that the new calibration rejects.

### 5. The probe's step budget

- The probe step stays within PP-1063's 20 s on every ubuntu runner and
  every 3-CPU macOS runner, slow runners included.
  `speed-calibration-ubuntu-2`'s steps took 8–16 s, so the headroom is
  about 4 s.

### 6. When no candidate qualifies

- If no candidate measure meets the criteria, the calibration file is
  left unchanged, the ledger records each candidate tried and the
  criterion it failed, a follow-up item under PP-1014 owns the search and
  cites the entry, the follow-up takes over this item's Blocks edge to
  PP-1022, and this item closes as done on that negative result.

### 7. Documentation

- `tasks/README.md` documents the classifying measure, its guard band,
  why single-core alone was replaced, the macOS statement, and when to
  recalibrate.

### Out of scope

- The 5% / 2 s regression rule, the 5-runs-per-class threshold, and the
  overall verdict's rules, which PP-1014's decision rule fixes.
- Judging timings normalised by a probe figure; the probe still only
  places jobs in classes.
- The top-up in `ci-experiment:push`, except as the new classes feed it.
- Calibrating macOS, beyond the statement in Requirement 3.

## Acceptance Criteria

### Whatever the outcome

- [ ] The plan records, for each candidate measure, its offline results
      on `speed-calibration-ubuntu-2` and `e1-release-guard-ubuntu-2`
      against the criteria below that those records answer, without
      reading `e1-release-guard-ubuntu-without-lane`.
- [ ] Given fixture calibration records of 20 warm repetitions in two
      groups whose all-core figures are 0.1 s apart, each repetition's
      repeats having lowest = figure − 0.01 s and highest = figure +
      0.01 s, except two repetitions whose highest is figure + 0.29 s,
      then `measure:calibrate-speed` reports that the all-core measure
      separates the groups with an all-core guard band below 0.05 s.
- [ ] Given fixture calibration records whose groups are 0.04 s apart on
      every placing figure, each repetition's repeats having lowest =
      figure − 0.02 s and highest = figure + 0.02 s, then
      `measure:calibrate-speed` reports fails and writes no calibration
      entry.
- [ ] Given any calibration records, then `measure:calibrate-speed`
      lists every candidate measure with each placing figure's guard band
      and each adjacent gap as a multiple of twice that band.
- [ ] Given PP-1063's existing comparison and placement tests (including
      `test_comparison.py::test_a_regression_in_one_judged_class_rejects_naming_it`,
      the failed-task and test-count guard cases, and
      `test_speed_classes.py`'s placement cases), then they pass, adapted
      only to the new calibration fixtures.
- [ ] `mise run` exits 0.

### When a candidate qualifies

- [ ] Given a calibration file entry of the old version, then every job of
      that stratum is left out as uncalibrated and `measure:compare-ci`
      asks for recalibration.
- [ ] Given a classifying measure of more than one placing figure, and a
      job whose figures lie in the fast class's span on one and the slow
      class's on another, then it is left out as placing figures
      disagree.
- [ ] Given the ubuntu recalibration's records, then
      `measure:calibrate-speed` reports holds; every adjacent gap on every
      placing figure exceeds twice that figure's guard band; each guard
      band is at least the largest figure-less-lowest difference of any
      warm repetition on that figure; and the calibration file's ubuntu
      entry names the classifying measure and why, and agrees with the
      ledger entry on classes, guard bands and run IDs.
- [ ] Given every landed `e1-release-guard-ubuntu-2` repetition, then at
      least 80% of each arm's landed runs lie in judged classes, no judged
      class names a pre-lane task or the job figure as a regression, and
      the release-guard verdict per class is recorded in the ledger.
- [ ] Given `speed-calibration-ubuntu-2`'s baseline and candidate arms,
      then the verdict is not rejected.
- [ ] Given every landed `e1-release-guard-ubuntu-without-lane`
      repetition, then every judged class accepts on the job figure, as it
      did under the old calibration.
- [ ] Given every landed `e1-release-guard-ubuntu-2` repetition with each
      candidate run's release-guard and job figures raised by 10%, then
      every judged class rejects, naming release-guard.
- [ ] Given the records the recalibration was computed from, then every
      probe step took at most 20 s on runners of every group observed;
      if the probe changed, at least 3 repetitions on 3-CPU macOS each
      took at most 17 s.
- [ ] If the record changed, then a new record's schema version is one
      higher than today's, and a run copy saved before this item rebuilds
      with every job's speed not reported.
- [ ] Given the recalibration's ledger entry, then it records the new
      calibration's sha256, every repetition's figures, the guard bands,
      the outcome, the classifying measure and why, the rejected
      candidates, the verdicts and left-out counts of Requirement 4 under
      both calibrations, the smallest injected rise rejected, and the
      macOS statement.
- [ ] `tasks/README.md` documents the classifying measure, its guard
      band, why single-core alone was replaced, the macOS statement and
      when to recalibrate.

### When no candidate qualifies

- [ ] Given no qualifying candidate, then the calibration file's sha256 is
      unchanged; the ledger entry lists each candidate with the criterion
      it failed; a follow-up item under PP-1014 owns the search and cites
      the entry; PP-1022's `blocked_by` names the follow-up; and
      `tasks/README.md` is unchanged except for a pointer to the entry.

## Open Questions

- None blocking. Which candidate measure ships is decided in the first
  phase (Requirement 1) and recorded in the plan and the ledger.

## Dependencies

- Blocked by: none. PP-1063, done, built the probe, classes and per-class
  comparison this item changes.
- Blocks: PP-1022, whose option comparisons on ubuntu are judged within
  speed classes and so are exposed to the false rejection E1 met. On
  promotion from draft, PP-1022's `blocked_by` and Dependencies, and
  PP-1014's "Tooling and preconditions" children, gain this item.
- PP-1068 (draft) sizes the probe's workload for Intel macOS and requires
  the ubuntu workload, checksum and calibration to stay unchanged.
  Whichever lands second adapts: if this item lands first, PP-1068's
  "committed ubuntu calibration" is the recalibrated entry; if PP-1068
  lands first, any probe change here keeps its per-stratum workload and
  checksum scheme.
- PP-1065 (draft) restructures the same calibration and placement modules
  and names the classifying part. Preferably its value-type moves land
  first; its classifying-part requirement is updated to the classifying
  measure once this item ships.
- Ordering: PP-1043's findings and ledger entries, which this item's
  evidence and ledger entry build on, are on PP-1043's branch; they merge
  first, or this item's ledger entry is rebased onto them once they do.
- External: re-fetching saved runs relies on GitHub Actions' log
  retention (90 days by default). The runs date from 2026-12-23 to
  2026-12-26, so the saved run copies of the three experiments in
  Requirement 4 are kept before then, or the evidence needs new runs.
- Budget: a new ubuntu calibration experiment, if needed, is 20–40
  repetitions of about 13–19 minutes, about 5–13 runner hours; any macOS
  probe check spends macOS job time within the epic's budget.
- Related: PP-1063, whose classification this item replaces; PP-1043,
  whose E1 records are the evidence and test bed.

## Assumptions

- The saved run copies of `e1-release-guard-ubuntu-2`,
  `e1-release-guard-ubuntu-without-lane` and `speed-calibration-ubuntu-2`
  are available to `measure:compare-ci` and `measure:calibrate-speed`,
  or can be re-fetched within GitHub's retention.
- A runner's multi-core speed holds for the job's life, as PP-1063
  assumed of its speed group, so a probe at the job's start predicts it.
- The E1 diagnostics candidate cannot slow the pre-lane tasks, as they
  finish before the diagnostics run; the E1 criterion relies only on
  this, not on the diagnostics costing nothing on release-guard.

## Technical Notes

- The guard band is `guard_band` in
  `tasks/shared/ci_timing/speed_calibration.py`: the maximum of each warm
  repetition's `spread` (highest less lowest). The record keeps each
  part's figure, lowest and highest only, so a band read from
  figure-less-lowest, or from a statistic across repetitions, needs no
  record change; one read from the repeats themselves does.
- The probe repeats each part `REPEATS = 5` times after
  `WARM_UP_REPEATS = 1` (`tasks/shared/runner_speed_probe.py`).
- In `speed-calibration-ubuntu-2`, the all-core figure-less-lowest
  difference is at most 0.0263 s (candidate rep 4), against
  highest-less-figure differences up to 0.2936 s. Twice 0.0263 s,
  0.0526 s, sits just under the all-core gap of 0.0545 s, so that
  candidate alone would separate those groups by a thin margin.
- Placement lives in `tasks/shared/ci_timing/speed_classes.py`, the file
  in `tasks/shared/ci_timing/calibration_file.py`, and the comparison's
  pooled fallback in `comparison_pooled.py`.
- `e1-release-guard-ubuntu-2` landed 27 baseline and 23 candidate
  repetitions; PP-1063's classes judged 26 and 23 of them.

## Drafting Notes

- Chose `story` over `bug`: PP-1063 behaves as specified; the
  specification's choice of classifying part turned out not to reflect
  job time, so this is a change of capability, as PP-1063 was.
- Took the correlations from PP-1043's Findings (over the 30 fast runs).
  A reading given when the item was requested put them at 0.69 (job) and
  0.62 (release-guard) for all-core against 0.41 and 0.35 for
  single-core, over a set not recorded; either way all-core tracks job
  time markedly better.
- Kept the design search inside this item as a first phase with a
  re-sizing checkpoint rather than splitting a spike, because the search
  runs offline on saved records in a short time and its result decides
  only how much of the rest is built, as PP-1063's calibration did.
- Made the pre-lane tasks and the job figure the E1 criterion's signal,
  and only recorded release-guard's verdict, because the diagnostics
  could truly cost something on release-guard.
- Set the coverage floor at 80% of each arm's landed runs, so the false
  rejection cannot disappear by leaving the fast-class runs unjudged;
  PP-1063's classes judged 26 of 27 and 23 of 23.
- Chose a 10% injected rise as the must-reject check (double the 5% rule
  and above the 7% all-core difference behind the false rejection), and
  had the smallest rejected rise recorded rather than required, since
  sensitivity near 5% depends on the classes' sizes.
- Held `e1-release-guard-ubuntu-without-lane` out of the choice as the
  out-of-sample check; it is also the other ubuntu verdict PP-1022 reads.
- Blocks only PP-1022, as asked; the other items PP-1063 blocks are also
  judged within classes, but none runs an experiment before PP-1022's.
- Did not edit PP-1022 or PP-1014 while this item is a draft; the
  promotion step is recorded in Dependencies.

## References

- Evidence: `meta/work/PP-1043-run-the-release-guard-timing-experiment-e1.md`,
  Findings, "ubuntu (`e1-release-guard-ubuntu-2`)" and "ubuntu without
  the lane", and the `e1-release-guard-ubuntu-2`,
  `e1-release-guard-ubuntu-without-lane` and `speed-calibration-ubuntu-2`
  entries of `meta/measurements/PP-1014-experiment-ledger.md`, on
  PP-1043's branch until it merges
- Parent: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Related: PP-1063, PP-1043, PP-1068, PP-1065
- Blocks: PP-1022
- Code: `tasks/shared/ci_timing/speed_calibration.py`,
  `tasks/shared/ci_timing/speed_classes.py`,
  `tasks/shared/ci_timing/calibration_file.py`,
  `tasks/shared/ci_timing/runner_speed_calibration.toml`,
  `tasks/shared/runner_speed_probe.py`
