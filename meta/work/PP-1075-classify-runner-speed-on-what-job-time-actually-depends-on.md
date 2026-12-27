---
type: "work-item"
id: "PP-1075"
external_id: "PP-1075"
aliases: ["draft-g3rqsw"]
title: "Classify runner speed on what job time actually depends on"
date: "2026-12-26T18:09:55+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "done"
kind: "story"
priority: "high"
parent: "work-item:PP-1014"
relates_to: ["work-item:PP-1063", "work-item:PP-1043", "work-item:PP-1068", "work-item:PP-1065", "work-item:PP-1022", "work-item:PP-1076"]
source: "work-item:PP-1043"
tags: ["build-system", "ci", "measurement", "experiments"]
last_updated: "2026-12-26T19:17:24+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1075: Classify runner speed on what job time actually depends on

**Kind**: Story
**Status**: Done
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

This item chooses, from the figures the probe and record already carry,
a classifying measure that follows the multi-core speed the builds and
tests use, keeping the separation rule's intent that no class boundary
lies inside the probe's noise. It recalibrates ubuntu on it, and shows on
E1's records that no judged class names a pre-lane task (one that
finishes before the candidate's change runs), while an injected
regression on such a task is still rejected;
and it states where 3-CPU macOS stands under the new rule. The probe
itself is unchanged. If no such measure qualifies, the item closes on a
recorded negative result and a follow-up, free to change the probe or
the record, takes over.

## Context

Child of PP-1014, group "Tooling and preconditions". PP-1063 (done)
places every probe-bearing job (one whose log carries the probe's
contract line) in a speed class of its stratum against
`tasks/shared/ci_timing/runner_speed_calibration.toml`, and
`measure:compare-ci` judges each class on its own. Its probe has three
parts (all-core, single-core, memory), each reporting its figure (the
median of 5 timed repeats) and its lowest and highest repeat; the record
keeps those three numbers per part.

**Why single-core classifies today.** In `speed-calibration-ubuntu-2`
(the ledger's "Runner speed calibrations") the all-core part failed the
separation rule: fast 0.581–0.9858 s, slow 1.0403–1.4002 s, a gap of
0.0545 s against twice its guard band, 0.6232 s. The guard band is the
widest highest-less-lowest spread of any one warm repetition's repeats,
and the all-core band (0.3116 s) came from a single stalled repeat in
baseline rep 1. Five more repetitions across the two groups have a highest
repeat 0.18–0.27 s above their figure, on figures from 0.76 to 1.07 s,
which the ledger reads as stalls of a fixed length that the median
ignores and the band does not. Single-core separated (gap 0.0141 s, 1.57
times twice its guard band), so it became the classifying part: fast
class span 0.0474–0.083 s, slow 0.0881–0.1087 s.

**What E1's re-run showed.** `e1-release-guard-ubuntu-2` is a
perturbation check whose candidate adds only diagnostics to the
release-guard lane, so it cannot slow the tasks that finish before that
lane starts. Judged within PP-1063's classes, the slow class was within
noise, but the fast class was rejected twice: over 10 runs per arm
naming 16 task times more than 5% up, and over 15 per arm naming 10,
including `build:server:dev` (44.7 → 48.8 s, +9%) and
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
  rises fall from release-guard +9.6% and job +6.4% to +6% and +5%,
  but `build:server:dev` stays +10% and `build:cli:fixture-size` +4%.

The last point means classing on all-core may not remove the pre-lane
rises either, so the negative ending (Requirement 5) is a credible
outcome, not a remote one; classing differs from dividing, as it
compares only runs inside one span, so the first phase decides it.

So within PP-1063's fast class the candidate drew runners slower at the
multi-core work cargo builds do, and that draw produced a rejection: the
failure PP-1063 exists to prevent. Every comparison judged within today's
classes is exposed to it, PP-1022's option comparisons next among them.

Whether the diagnostics cost anything on release-guard, and so on the
job, which contains it, is not known: PP-1043 states the fast-class
release-guard rise as a cost of at most about 24 s, and the slow class,
where the arms' runners match, shows none. This item therefore judges
its fix only on the pre-lane tasks, and records the release-guard, job
and overall verdicts without requiring them.

**Terms.** As PP-1063 defines them: **stratum**, **speed group**, **speed
class**, **guard band**, **observed span**, **class span**, **separates**,
**warm**, **judged timing**, and a calibration's outcomes **holds**,
**one group observed**, **fails** and **too cold**. As PP-1015 and
PP-1062 use them: an **A/A** experiment pushes both arms from one commit;
a repetition has **landed** when its job ran and its record was read.
New here:

- a **placing figure** is a per-job number read from the probe's
  recorded figure, lowest and highest of one part, which placement
  compares with a class's span;
- the **classifying measure** is the set of placing figures a stratum's
  calibration places on, with the rule computing each one's guard band;
  it replaces PP-1063's classifying part, which is the special case of
  one part's figure with the widest-spread band;
- where a classifying measure has more than one placing figure, a job is
  placed in a class only when every placing figure lies in that class's
  span on that figure; when they lie in different classes' spans it is
  left out as **placing figures disagree**, and otherwise as PP-1063's
  unclassified or uncalibrated;
- a **false rejection** is a rejected verdict on a candidate whose change
  cannot have caused it;
- a **pre-lane task** is one of `build:server:dev`, `build:cli:dev` and
  `build:cli:fixture-size`, which finish before release-guard's first
  cargo invocation in every E1 repetition.

## Requirements

### 1. Choosing the classifying measure (first phase)

- Only measures computable from what the record holds today (each part's
  figure, lowest and highest) are candidates, so every candidate can be
  judged on the saved records and the probe, its contract line, its step
  time and the record are unchanged.
- Candidates include at least:
  - the all-core figure, with a guard band a single stalled repeat cannot
    set: the largest figure-less-lowest difference of any warm
    repetition, or the median of the warm repetitions' highest-less-lowest
    spreads;
  - the all-core and single-core figures together, each with its own
    band, a job placed only when both lie in one class's span.
- The contributor judges every candidate offline against the selection
  criteria, the Acceptance Criteria marked **(selection)**, on
  `speed-calibration-ubuntu-2`'s and `e1-release-guard-ubuntu-2`'s saved
  records. `e1-release-guard-ubuntu-without-lane` is held out: the plan,
  with every candidate's results and the chosen measure, is committed
  before any commit that judges it under a new calibration.
- The plan records, for every candidate, the measured values behind each
  selection criterion and both tie-break numbers, with the command that
  reproduces them from the saved records (outside `tasks/` if no
  candidate qualifies).
- Of the candidates meeting every selection criterion, the one placing
  the most landed `e1-release-guard-ubuntu-2` runs in judged classes is
  chosen, then the one with the largest narrowest-gap multiple of twice
  its guard band.

### 2. The classification

- The separation rule's intent holds: in a calibration that holds, the
  gap between every two adjacent classes on every placing figure exceeds
  twice that figure's guard band.
- Each placing figure's guard band is no narrower than the largest
  figure-less-lowest difference of any warm repetition on that figure,
  so ordinary noise, as opposed to an upper-side stall, still widens the
  class.
- The calibration file names each stratum's classifying measure and why
  it was chosen, and the file's version rises; a stratum entry of the old
  version is read as uncalibrated, with recalibration asked for.
- Placement keeps PP-1063's outcomes and reasons (in a class,
  unclassified, uncalibrated, runner label not calibrated, speed not
  reported), adding placing figures disagree where the measure has more
  than one figure.

### 3. Calibration

- `measure:calibrate-speed` computes the classification by the new rule
  and reports each placing figure's guard band and each adjacent gap as a
  multiple of twice that band.
- The ubuntu stratum is recalibrated from `speed-calibration-ubuntu-2`'s
  saved records; no new calibration experiment is needed, as the probe is
  unchanged.
- A ledger entry under "Runner speed calibrations" records the
  recalibration: its source experiment and run IDs, the guard bands, the
  outcome, the classifying measure and why, every candidate rejected with
  the selection criterion it failed, and the new calibration file's
  sha256.
- 3-CPU macOS: the ledger entry and `tasks/README.md` state whether the
  new rule could calibrate it from the probe-bearing 3-CPU macOS
  repetitions of `e1-release-guard-macos-2` to `-5` as recorded at the
  recalibration commit. If two groups are observed among fewer than 20
  warm ones, the statement gives the number of further warm repetitions
  needed as 20 less those on record; if two groups are observed among 20
  or more, it gives the outcome the new rule reaches on them; otherwise
  it says "not determinable: one group observed".
  PP-1063's rules stand: a macOS stratum is never calibrated on one group
  observed, and until a calibration holds it is judged as one class.

### 4. Evidence

All judgements below are made with `measure:compare-ci` against the new
calibration, by a committed test or task that loads the saved run copies
(the copies themselves are not committed); where a
regression is injected, the named figure of every candidate run is
multiplied before the comparison reads it.

- `e1-release-guard-ubuntu-2` (every landed repetition) is re-judged on
  each task figure and the job figure.
- `speed-calibration-ubuntu-2`'s A/A arms are judged.
- `e1-release-guard-ubuntu-without-lane`, held out from the choice, is
  re-judged on the job figure and the pre-lane task figures; it is the
  other ubuntu verdict PP-1022 reads.
- Detectability: `e1-release-guard-ubuntu-2` is judged with an injected
  rise on the candidate's `build:server:dev` figure, a pre-lane task whose
  true change is nil.
- The ledger entry records each judgement's verdicts under both the old
  and the new calibration, including release-guard's, the job's and the
  overall verdict per class; how many runs per arm each leaves out and
  why; and the smallest injected whole-percent rise on `build:server:dev`,
  from 1% to 10%, at which every judged class names `build:server:dev`.

### 5. When no candidate qualifies

- If no candidate meets every selection criterion, no code, calibration
  or README change ships beyond a pointer: the calibration file is left
  unchanged, the ledger records each candidate and the selection
  criterion it failed, and a follow-up item under PP-1014 owns the search,
  including measures needing a probe or record change, within PP-1063's
  20 s probe step budget. The follow-up takes over the Blocks edge to
  PP-1022: this item leaves PP-1022's `blocked_by` and its own `blocks`,
  and the follow-up enters both. This item closes as done on that
  negative result.

### 6. Documentation

- `tasks/README.md` documents the classifying measure, its guard band,
  why single-core alone was replaced, the macOS statement, and when to
  recalibrate.

### Out of scope

- The 5% / 2 s regression rule, the 5-runs-per-class threshold, and the
  overall verdict's rules, which PP-1014's decision rule fixes.
- Changing the probe, its contract line or the record; on the negative
  path these belong to the follow-up.
- Judging timings normalised by a probe figure; the probe still only
  places jobs in classes.
- The top-up in `ci-experiment:push`, except as the new classes feed it.
- Calibrating macOS, beyond the statement in Requirement 3.

## Acceptance Criteria

### Whatever the outcome

- [x] The plan records, for every candidate measure, its result on each
      **(selection)** criterion below and the chosen measure, or that
      none qualified, and it is committed before any commit judging
      `e1-release-guard-ubuntu-without-lane` under a new calibration.
- [x] `mise run` exits 0.

### When a candidate qualifies

- [ ] Given fixture calibration records of 20 warm repetitions in two
      groups of 10, the figures identical within each group, whose
      all-core figures are 0.1 s apart, each repetition's all-core
      repeats having lowest = figure − 0.01 s and highest = figure +
      0.01 s, except two repetitions whose highest is figure + 0.29 s,
      and whose other placing figures are 0.03 s apart with repeats
      ±0.005 s, then `measure:calibrate-speed` reports holds, with an
      all-core guard band below 0.05 s.
- [ ] Given fixture calibration records of 20 warm repetitions in two
      groups of 10, the figures identical within each group, 0.03 s
      apart on every placing figure, each
      repetition's repeats having lowest = figure − 0.02 s and highest =
      figure + 0.02 s, then `measure:calibrate-speed` reports fails and
      writes no calibration entry.
- [ ] Given each of the two fixtures above, then `measure:calibrate-speed`
      reports each placing figure's guard band and the adjacent gap as a
      multiple of twice that band; given a fixture of one group observed,
      then it reports the guard bands and says there is no adjacent gap.
- [ ] Given a calibration file entry of the old version, then every job of
      that stratum is left out as uncalibrated and `measure:compare-ci`
      asks for recalibration.
- [ ] If the chosen measure has more than one placing figure: given a
      job whose figures lie in the fast class's span on one and the slow
      class's on another, then it is left out as placing figures
      disagree.
- [ ] Given PP-1063's existing comparison and placement tests (including
      `test_comparison.py::test_a_regression_in_one_judged_class_rejects_naming_it`,
      the failed-task and test-count guard cases, and
      `test_speed_classes.py`'s placement cases), then they pass, changed
      only to build their fixtures on the new calibration's shape.
- [ ] **(selection)** Given `speed-calibration-ubuntu-2`'s records, then
      `measure:calibrate-speed` reports holds; every adjacent gap on every
      placing figure exceeds twice that figure's guard band; and each
      guard band is at least the largest figure-less-lowest difference of
      any warm repetition on that figure.
- [ ] **(selection)** Given every landed `e1-release-guard-ubuntu-2`
      repetition (27 baseline, 23 candidate), then at least 80% of each
      arm's landed runs lie in judged classes, and no judged class names
      a pre-lane task as a regression; under the old calibration the same
      input names at least one pre-lane task in a judged class.
- [ ] **(selection)** Given `speed-calibration-ubuntu-2`'s baseline and
      candidate arms, then at least one class is judged and the verdict
      is not rejected.
- [ ] **(selection)** Given every landed `e1-release-guard-ubuntu-2`
      repetition with each candidate run's `build:server:dev` figure
      raised by 10%, then every judged class rejects, naming
      `build:server:dev`.
- [ ] Given every landed `e1-release-guard-ubuntu-without-lane`
      repetition (16 baseline, 21 candidate), then at least 80% of each
      arm's landed runs lie in judged classes, every judged class
      accepts on the job figure, as both classes did under the old
      calibration, and no judged class names a pre-lane task as a
      regression.
- [ ] Given the calibration file's ubuntu entry, then it names the
      classifying measure and why, and agrees with the ledger entry on
      classes, guard bands and run IDs.
- [ ] Given the recalibration's ledger entry, then it records the new
      calibration's sha256, the guard bands, the outcome, the classifying
      measure and why, each rejected candidate with the criterion it
      failed, the verdicts and left-out counts of Requirement 4 under
      both calibrations, the smallest injected rise rejected, and the
      macOS statement in the form Requirement 3 gives.
- [ ] `tasks/README.md` documents the classifying measure, its guard
      band, why single-core alone was replaced, the macOS statement and
      when to recalibrate.

### When no candidate qualifies

- [x] Given no qualifying candidate, then the calibration file's sha256 is
      unchanged; no file under `tasks/` other than `tasks/README.md`
      changes, and that only by a pointer to the ledger entry; the ledger
      entry lists each candidate with the selection criterion it failed;
      a follow-up item under PP-1014 owns the search and cites the entry;
      PP-1022's `blocked_by` names the follow-up and not this item; this
      item's `blocks` no longer names PP-1022; and the follow-up's
      `blocks` does. Met as amended by the user's decision of 2026-12-26:
      the follow-up does not block PP-1022 and relates to it instead, and
      PP-1022's own item is left to the workspace that owns it.

## Open Questions

- None blocking. Which candidate ships, or whether none does, is settled
  in the first phase (Requirement 1) and recorded in the plan.

## Dependencies

- Blocked by: none. PP-1063, done, built the probe, classes and per-class
  comparison this item changes.
- Blocks: none. This item blocked PP-1022, whose option comparisons on
  ubuntu are judged within speed classes and so are exposed to the false
  rejection E1 met. It closed on the negative path, and by the user's
  decision of 2026-12-26 the follow-up, PP-1076, does not take the
  edge over: PP-1022 is blocked by neither, and relates to both.
  PP-1022's expected saving, about 30% (100–130 s per ubuntu run in the
  without-lane experiment, accepted in both classes), is far larger than
  the differences today's classes cannot judge. PP-1022's own item is
  not edited here; its design note must state that ubuntu runner-speed
  classes cannot reliably judge differences under about 10% until
  PP-1076 lands, and that PP-1022's expected saving is far larger.
  PP-1014's "Tooling and preconditions" children carry this item and the
  follow-up.
- PP-1068 (draft) sizes the probe's workload for Intel macOS and requires
  the ubuntu workload, checksum and calibration to stay valid. This item
  closed on the negative path, leaving the probe, checksum and ubuntu
  calibration unchanged, so PP-1068's "committed ubuntu calibration" is
  still PP-1063's. PP-1068 gained a note saying so, naming PP-1076
  as the item that may change it.
- PP-1065 (draft) restructures the same calibration and placement modules
  and names the classifying part; its criterion keeps the calibration
  report goldens unchanged. This item closed on the negative path,
  leaving the classifying part and the goldens unchanged, so PP-1065's
  requirement and criterion stand. PP-1065 gained a note naming
  PP-1076 as the item that owns any change it must absorb.
- Ordering: PP-1043's findings and ledger entries, which this item's
  evidence and ledger entry build on, are on PP-1043's branch; they merge
  first, or this item's ledger entry is rebased onto them once they do.
  The saved run copies themselves are re-fetched from GitHub by the CI
  timing tool, so the first phase does not wait on that merge. Any
  ubuntu judgement PP-1043 still has to make is made under the
  calibration in force where it runs, and its ledger entry names that
  calibration's sha256. No recalibration landed, so no ubuntu verdict
  was re-judged; PP-1043's own verdicts stay as recorded.
- External: re-fetching relies on GitHub Actions' log retention (90 days
  by default). The runs date from 2026-12-23 to 2026-12-26, so the copies
  of the three experiments in Requirement 4 are saved before late March
  2027, or the evidence needs new runs.
- Budget: none on ubuntu, as the recalibration reuses saved records.
- Related: PP-1063, whose classification this item replaces; PP-1043,
  whose E1 records are the evidence and test bed.

## Assumptions

- The saved run copies of `e1-release-guard-ubuntu-2`,
  `e1-release-guard-ubuntu-without-lane` and `speed-calibration-ubuntu-2`
  can be read by `measure:compare-ci` and `measure:calibrate-speed`
  within GitHub's retention.
- A runner's multi-core speed holds for the job's life, as PP-1063
  assumed of its speed group, so a probe at the job's start predicts it.
- The E1 diagnostics candidate cannot slow the pre-lane tasks, as they
  finish before the diagnostics run; the E1 criteria rely only on this,
  not on the diagnostics costing nothing on release-guard or the job.

## Technical Notes

- The guard band is `guard_band` in
  `tasks/shared/ci_timing/speed_calibration.py`: the maximum of each warm
  repetition's `spread` (highest less lowest).
- In `speed-calibration-ubuntu-2`, the all-core figure-less-lowest
  difference is at most 0.0263 s (candidate rep 4), against
  highest-less-figure differences up to 0.2936 s. Twice 0.0263 s,
  0.0526 s, sits just under the all-core gap of 0.0545 s, so that
  candidate alone would separate those groups by a thin margin.
- Placement lives in `tasks/shared/ci_timing/speed_classes.py`, the file
  in `tasks/shared/ci_timing/calibration_file.py`, and the comparison's
  pooled fallback in `comparison_pooled.py`.
- PP-1063's classes judged 26 of the 27 baseline and all 23 candidate
  landed `e1-release-guard-ubuntu-2` repetitions, and all 37 landed
  `e1-release-guard-ubuntu-without-lane` repetitions.

## Drafting Notes

- Chose `story` over `bug`: PP-1063 behaves as specified; the
  specification's choice of classifying part turned out not to reflect
  job time, so this is a change of capability, as PP-1063 was.
- Took the correlations from PP-1043's Findings (over the 30 fast runs).
  A reading given when the item was requested put them at 0.69 (job) and
  0.62 (release-guard) for all-core against 0.41 and 0.35 for
  single-core, over a set not recorded; either way all-core tracks job
  time markedly better.
- Limited candidates to measures the record already supports, after
  review: a probe or record change would make the saved evidence
  unjudgeable and need new experiments, so it belongs to the negative
  path's follow-up. This also keeps the probe's step budget, the macOS
  probe check and PP-1068's checksum untouched, and keeps the design
  search inside this item, offline and bounded.
- Made the pre-lane tasks the only pass/fail signal of the false
  rejection, and the injected regression land on one of them, because
  the diagnostics could truly cost something on release-guard and so on
  the job; their verdicts are recorded, not required.
- Set the coverage floor at 80% of each arm's landed runs, so the false
  rejection cannot disappear by leaving the fast-class runs unjudged;
  for the A/A arms, whose 10 runs per arm PP-1063's classes judged only
  in one class, the floor is one judged class.
- Chose a 10% injected rise (double the 5% rule; about 4.5 s on
  `build:server:dev`, past the 2 s floor) as the must-reject check, and
  had the smallest rejected rise recorded rather than required.
- Merged the "both parts agree" and "two-dimensional" candidates of the
  first draft, which the placement rule makes the same.
- Blocks only PP-1022, as asked; the other items PP-1063 blocks are also
  judged within classes, but none runs an experiment before PP-1022's.
- Did not edit PP-1022, PP-1014, PP-1065 or PP-1068 while this item is a
  draft; the promotion steps are recorded in Dependencies.
- On closing (2026-12-26): no candidate qualified, so the item closed on
  the negative path. The user decided then that the follow-up must not
  block PP-1022, overriding Requirement 5's move of the Blocks edge and
  the matching criterion: this item's `blocks` drops PP-1022, the
  follow-up relates to PP-1022 without blocking it, and PP-1022's item is
  left to the workspace that owns it. Linear's token command timed out on
  every try, so this item and the follow-up are still drafts awaiting
  promotion by the next sync. A sync on 2026-12-27 promoted them to
  PP-1075 and PP-1076.

## References

- Evidence: `meta/work/PP-1043-run-the-release-guard-timing-experiment-e1.md`,
  Findings, "ubuntu (`e1-release-guard-ubuntu-2`)" and "ubuntu without
  the lane", and the `e1-release-guard-ubuntu-2`,
  `e1-release-guard-ubuntu-without-lane` and `speed-calibration-ubuntu-2`
  entries of `meta/measurements/PP-1014-experiment-ledger.md`, on
  PP-1043's branch until it merges
- Parent: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Related: PP-1063, PP-1043, PP-1068, PP-1065
- Related: PP-1022 (no longer blocked, by the user's decision of
  2026-12-26)
- Follow-up: PP-1076, which takes the search over
- Code: `tasks/shared/ci_timing/speed_calibration.py`,
  `tasks/shared/ci_timing/speed_classes.py`,
  `tasks/shared/ci_timing/calibration_file.py`,
  `tasks/shared/ci_timing/runner_speed_calibration.toml`,
  `tasks/shared/runner_speed_probe.py`
