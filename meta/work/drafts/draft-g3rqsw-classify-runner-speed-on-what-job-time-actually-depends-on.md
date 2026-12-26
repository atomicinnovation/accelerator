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
relates_to: ["work-item:PP-1063", "work-item:PP-1043"]
source: "work-item:PP-1043"
tags: ["build-system", "ci", "measurement", "experiments"]
last_updated: "2026-12-26T18:09:55+00:00"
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
probe's single-core part, which E1's re-run shows leaves multi-core speed
differences inside a class large enough for an A/A-like candidate to be
rejected. This item changes how a class is calibrated and placed so that
it follows the multi-core speed the builds and tests use, keeps the
separation rule's intent that no class boundary lies inside noise,
recalibrates ubuntu, and shows on E1's records that the false rejection
disappears while a real regression is still rejected.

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
widest highest-less-lowest spread of any one repetition's repeats, and
the all-core band (0.3116 s) came from a single stalled repeat in
baseline rep 1; five more repetitions in both groups carry excesses of
0.18–0.27 s on figures from 0.76 to 1.07 s, which the ledger reads as
stalls of a fixed length that the median ignores and the band does not.
Single-core separated (gap 0.0141 s, 3.13 guard bands), so it became the
classifying part: fast class span 0.0474–0.083 s, slow 0.0881–0.1087 s.

**What E1's re-run showed.** `e1-release-guard-ubuntu-2` (PP-1043) is a
perturbation check whose candidate adds only diagnostics to the
release-guard lane, so it cannot slow tasks that finish before that lane
starts. Judged within PP-1063's classes, the slow class was within noise,
but the fast class was rejected twice: over 10 runs per arm with 16 task
times more than 5% up, and over 15 per arm with 10, including
`build:server:dev` (44.7 → 48.8 s, +9%) and `build:cli:fixture-size`
(35.9 → 38.3 s, +7%), which finish before release-guard starts. The
probe figures explain it:

- the arms' single-core medians in the fast class are equal (0.0699 and
  0.0701 s over the first 10 per arm; 0.0694 and 0.0700 s over 15);
- the candidate's all-core median in the fast class is 7% slower
  (0.733 → 0.785 s over 15 per arm);
- all-core tracks the job better than single-core does: over the 30 fast
  runs, correlation 0.57 with the job and 0.46 with release-guard, against
  0.34 and 0.24 for single-core;
- per unit of the all-core figure the rises halve (release-guard +6%,
  job +5%).

So within PP-1063's fast class the candidate drew runners slower at the
multi-core work cargo builds do, and that draw produced a rejection: the
failure PP-1063 exists to prevent. Every comparison judged within today's
classes is exposed to it, PP-1022's option comparisons next among them.

Terms, as PP-1063 defines them: **stratum**, **speed group**, **speed
class**, **classifying part**, **guard band**, **observed span**, **class
span**, **separates**, **warm** and **judged timing**. A **false
rejection** below is a rejected verdict on a candidate whose change
cannot have caused it.

## Requirements

### 1. A classification that follows job time

- A runner's speed class is placed on a measure of the probe that tracks
  the multi-core speed job and task times depend on. Candidate designs,
  to be chosen between on the evidence in Requirement 3, include:
  - classifying on the all-core part, with a guard band that a single
    stalled repeat cannot set (for example one read from the repeats'
    lowest-to-median spread, or a median or trimmed statistic of the
    repetitions' spreads, rather than the single widest spread);
  - classifying on both all-core and single-core, a job placed in a class
    only when both parts agree;
  - a two-dimensional class, with spans on both parts.
- Whatever the design, the separation rule's intent holds: in a
  calibration that holds, the gap between every two adjacent classes, on
  every figure that places a job, exceeds twice that figure's guard band,
  so no class boundary lies inside the probe's own noise.
- The guard band stays computable from saved records alone, as PP-1063
  requires. If the chosen guard band needs more of each part's repeats
  than the record keeps today (figure, lowest, highest), the probe's
  contract line and the record carry what it needs, and the record's
  schema version rises.
- The calibration file names the classifying measure and why it was
  chosen, as it names the classifying part today; its version rises, and
  a stratum calibrated under the old shape is read as uncalibrated, with
  recalibration asked for, rather than silently re-read.
- Placement keeps PP-1063's outcomes and reasons: in a class,
  unclassified, uncalibrated, runner label not calibrated, speed not
  reported.

### 2. Calibration

- `measure:calibrate-speed` computes the new classification by the new
  rule and reports, for every measure tried, its guard band and each
  adjacent gap as a multiple of twice the band, as it does per part
  today.
- The ubuntu stratum is recalibrated: from `speed-calibration-ubuntu-2`'s
  saved records if they carry what the rule needs, otherwise from a new
  A/A calibration experiment of at least 20 warm repetitions with the
  shipped probe, under PP-1063's calibration rules (warm repetitions
  only, at most 40 repetitions, too cold re-run).
- A ledger entry under "Runner speed calibrations" records the
  recalibration: its experiment and run IDs, every repetition's figures,
  the guard bands, the outcome, the classifying measure and why, and the
  new calibration file's sha256.
- macOS strata: the item states, in the ledger and `tasks/README.md`,
  whether the new rule could calibrate 3-CPU macOS from the
  probe-bearing macOS repetitions on record, and if not, how many more
  warm repetitions it would need. A macOS stratum is never calibrated on
  one group observed (PP-1063's rule stands); until it holds, it is
  judged as one class.

### 3. Evidence that it fixes the failure without hiding a regression

- E1's ubuntu records (`e1-release-guard-ubuntu-2`, every landed
  repetition) are re-judged with `measure:compare-ci` against the new
  calibration, on the release-guard task figure and on the job figure.
- `speed-calibration-ubuntu-2`'s A/A arms are judged against the new
  calibration with `measure:compare-ci`.
- A real regression stays detectable: the same E1 records, with a
  regression injected into the candidate arm's figures, are judged
  against the new calibration.
- The results, and the old classification's verdicts on the same records
  beside them, are recorded in the recalibration's ledger entry.
- If no design meets the Acceptance Criteria, the calibration file is
  left unchanged, the ledger entry records each design tried and which
  criterion it failed, and a follow-up item under PP-1014 owns the search.

### 4. The probe's step budget

- The probe step stays within PP-1063's budget of 20 s on every ubuntu
  runner and every 3-CPU macOS runner, slow runners included, whatever
  repeats or parts the new rule needs. `speed-calibration-ubuntu-2`'s
  steps took 8–16 s, so the headroom is about 4 s.

### 5. Documentation

- `tasks/README.md` documents the classifying measure, its guard band,
  why single-core alone was replaced, and when to recalibrate.

### Out of scope

- The 5% / 2 s regression rule, the 5-runs-per-class threshold, and the
  overall verdict's rules, which PP-1014's decision rule fixes.
- Judging timings normalised by a probe figure (per probe-second); the
  probe still only places jobs in classes.
- The top-up in `ci-experiment:push`, except as the new classes feed it.

## Acceptance Criteria

- [ ] Given fixture calibration records whose all-core repeats carry one
      stalled repeat each of 0.29 s in two repetitions and spreads under
      0.02 s elsewhere, and two groups whose all-core figures are 0.1 s
      apart, then `measure:calibrate-speed` reports that the all-core
      measure separates the groups, with a guard band below 0.05 s.
- [ ] Given fixture calibration records whose groups are 0.04 s apart on
      every placing figure, with stall-free spreads of 0.03 s, then it
      reports fails and writes no calibration entry.
- [ ] Given a job whose figures place it in the fast class on one placing
      figure and outside every class on another, then it is left out with
      a reason naming the disagreement (if the design places on more than
      one figure); given a calibration file of the old version, then every
      job of that stratum is left out as uncalibrated and the comparison
      asks for recalibration.
- [ ] Given `speed-calibration-ubuntu-2`'s records (or the new
      calibration experiment's, whichever the calibration is computed
      from), then `measure:calibrate-speed` reports holds, and every gap
      between adjacent classes on every placing figure exceeds twice that
      figure's guard band; the calibration file's ubuntu entry and the
      ledger entry agree on the classes, guard bands, classifying measure
      and run IDs.
- [ ] Given every landed `e1-release-guard-ubuntu-2` repetition judged
      against the new calibration, then no judged class is rejected, on
      either the release-guard task figure or the job figure, and at least
      one class is judged; in particular no judged class names
      `build:server:dev` or `build:cli:fixture-size` as a regression.
- [ ] Given `speed-calibration-ubuntu-2`'s baseline and candidate arms
      judged against the new calibration, then the verdict is not
      rejected.
- [ ] Given every landed `e1-release-guard-ubuntu-2` repetition with each
      candidate run's `test:integration:release-guard` figure and job
      figure raised by 10% of the run's own value, then the verdict is
      rejected, naming release-guard in every judged class.
- [ ] Given the PP-1063 comparison tests that must reject
      (`test_comparison.py::test_a_regression_in_one_judged_class_rejects_naming_it`
      and the failed-task and test-count guard cases), then they still
      pass against the new classification's fixtures.
- [ ] Given the ubuntu calibration's repetitions and, if a probe change
      was needed, at least 3 repetitions on 3-CPU macOS, then every probe
      step took at most 20 s.
- [ ] Given the recalibration's ledger entry, then it records the new
      calibration's sha256, every repetition's figures, the guard bands,
      the outcome, the classifying measure and why, the verdicts of the
      three judgements above under both the old and the new calibration,
      and the macOS statement of Requirement 2.
- [ ] `tasks/README.md` documents the classifying measure, its guard
      band and when to recalibrate, and `mise run` exits 0.

## Open Questions

- None blocking. Which design of Requirement 1 ships is decided on the
  evidence of Requirement 3, during planning or implementation.

## Dependencies

- Blocked by: none. PP-1063, done, built the probe, classes and per-class
  comparison this item changes.
- Blocks: PP-1022, whose option comparisons on ubuntu are judged within
  speed classes and so are exposed to the false rejection E1 met.
- Ordering: PP-1043's findings and ledger entries, which this item's
  evidence and ledger entry build on, are on PP-1043's branch; they merge
  first, or this item's ledger entry is rebased onto them once they do.
- Budget: a new ubuntu calibration experiment, if needed, is 20–40
  repetitions of about 13–19 minutes, about 5–13 runner hours; any macOS
  probe check spends macOS job time within the epic's budget.
- Related: PP-1063, whose classification this item replaces; PP-1043,
  whose E1 records are the evidence and the test bed.

## Assumptions

- The saved run copies of `e1-release-guard-ubuntu-2` and
  `speed-calibration-ubuntu-2` are available to `measure:compare-ci`
  and `measure:calibrate-speed`, or can be re-fetched, so both can be
  re-judged without new runs.
- A runner's multi-core speed holds for the job's life, as PP-1063
  assumed of its speed group, so a probe at the job's start predicts it.
- The diagnostics candidate in `e1-release-guard-ubuntu-2` has no cost
  in the fast class beyond noise, as the slow class's verdict and the
  rises of tasks that finish before it run indicate; the acceptance
  criteria that read its records rely on this.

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
  excess is at most 0.0263 s (candidate rep 4), against
  highest-less-figure excesses up to 0.2936 s. A band read from the
  lower side would be far narrower than today's, but twice it, 0.0526 s,
  sits just under the all-core gap of 0.0545 s, so that design alone
  would separate those groups by a thin margin.
- Placement lives in `tasks/shared/ci_timing/speed_classes.py`, the file
  in `tasks/shared/ci_timing/calibration_file.py`, and the comparison's
  pooled fallback in `comparison_pooled.py`.

## Drafting Notes

- Chose `story` over `bug`: PP-1063 behaves as specified; the
  specification's choice of classifying part turned out not to reflect
  job time, so this is a change of capability, as PP-1063 was.
- Took the correlations from PP-1043's Findings (over the 30 fast runs).
  A reading given when the item was requested put them at 0.69 (job) and
  0.62 (release-guard) for all-core against 0.41 and 0.35 for
  single-core, over a set not recorded; either way all-core tracks job
  time markedly better.
- Left the design open among the candidates in Requirement 1 and made
  the acceptance criteria outcome-based, because which design works is an
  empirical question the recorded figures can answer.
- Required at least one judged class on E1's records, so the false
  rejection cannot "disappear" only by making every class too thin.
- Chose a 10% injected regression for the detectability check: double
  the 5% rule, and above the 7% all-core difference that produced the
  false rejection, so it must be caught.
- Blocks only PP-1022, as asked; the other items PP-1063 blocks are also
  judged within classes, but none runs an experiment before PP-1022's.
- Did not edit PP-1022's `blocked_by` or PP-1014's child list here; the
  inverse edge is written on this item's `blocks`.

## References

- Evidence: `meta/work/PP-1043-run-the-release-guard-timing-experiment-e1.md`,
  Findings, "ubuntu (`e1-release-guard-ubuntu-2`)", and the
  `e1-release-guard-ubuntu-2` and `speed-calibration-ubuntu-2` entries of
  `meta/measurements/PP-1014-experiment-ledger.md`, on PP-1043's branch
  until it merges
- Parent: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Related: PP-1063, PP-1043
- Blocks: PP-1022
- Code: `tasks/shared/ci_timing/speed_calibration.py`,
  `tasks/shared/ci_timing/speed_classes.py`,
  `tasks/shared/ci_timing/calibration_file.py`,
  `tasks/shared/ci_timing/runner_speed_calibration.toml`,
  `tasks/shared/runner_speed_probe.py`
