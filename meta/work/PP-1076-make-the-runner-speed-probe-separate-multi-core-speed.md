---
type: "work-item"
id: "PP-1076"
external_id: "PP-1076"
aliases: ["draft-awnxed"]
title: "Make the runner-speed probe separate multi-core speed differences of a few percent"
date: "2026-12-26T19:09:45+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "story"
priority: "high"
parent: "work-item:PP-1014"
relates_to: ["work-item:PP-1063", "work-item:PP-1022", "work-item:PP-1068", "work-item:PP-1065", "work-item:PP-1043", "work-item:PP-1100", "codebase-research:2026-12-29-PP-1100-grouping-figures-for-the-runner-speed-calibration"]
source: "work-item:PP-1075"
tags: ["build-system", "ci", "measurement", "experiments"]
last_updated: "2026-12-30T06:26:51+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1076: Make the runner-speed probe separate multi-core speed differences of a few percent

**Kind**: Story
**Status**: Draft
**Priority**: High
**Author**: Toby Clemson

## Summary

As the agent or contributor deciding a CI change under PP-1014's decision
rule, I want ubuntu runners' speed classes to separate runners whose
multi-core speed differs by a few percent, so that two arms judged within
one class ran on runners of matching speed, and a verdict reflects the
change rather than the runner draw.

PP-1075 searched every classifying measure the probe's record
already supports and found none that stops E1's false rejection. This
item takes the search over. It may change the probe, its contract line,
the record, the grouping or the calibration experiment, but the outcome
is still a speed-class calibration.

## Context

Child of PP-1014, group "Tooling and preconditions". PP-1063 places every
probe-bearing job in a speed class against
`tasks/shared/ci_timing/runner_speed_calibration.toml`, classifying ubuntu
on the probe's single-core part. Multi-core speed is what the probe's
all-core part measures. Each part's record holds three numbers: its
figure (the median of 5 timed repeats), its lowest repeat and its highest
repeat.

**Terms.** Used as PP-1063 and PP-1075 define them: **stratum**,
**speed group**, **speed class**, **guard band**, **observed span**,
**class span**, **separates**, **warm**, **landed**, **judged class**,
**placing figure**, **classifying measure** and **false rejection**; a
calibration **holds** as PP-1063 defines it, and a judged class
**rejects** or **names** a task as a regression under PP-1014's decision
rule. Also:

- **E1** is PP-1043's release-guard timing experiment; its ubuntu
  perturbation check `e1-release-guard-ubuntu-2` has a candidate that
  only adds diagnostics to the release-guard lane;
- a **pre-lane task** is one of `build:server:dev`, `build:cli:dev` and
  `build:cli:fixture-size`, which finish before release-guard's first
  cargo invocation, so E1's candidate cannot slow them;
- an **A/A** experiment pushes both arms from one commit;
- **repeat spread** is the variation among one probe run's repeats, and
  a **runner difference** is the difference between two runners'
  figures;
- **figure-less-lowest** is a repetition's figure less its lowest
  repeat.

**What the search found.** The ledger entry "ubuntu against
speed-calibration-ubuntu-2: no candidate qualifies" in
`meta/measurements/PP-1014-experiment-ledger.md` judged eight measures on
PP-1063's grouping and three regroupings, offline, on
`speed-calibration-ubuntu-2` and `e1-release-guard-ubuntu-2`. No candidate
qualifies:

- every candidate whose calibration holds still names pre-lane tasks as
  regressions in a judged class;
- the rest fail the separation rule.

The cause is repeat spread, not the choice of measure. The smallest
all-core guard band the record allows is 0.0263 s, the largest
figure-less-lowest of any warm repetition, about 3.5% of a fast runner's
all-core figure. The calibration's all-core figures from 0.6901 to
0.8234 s have no adjacent gap above twice that band. The E1 arms'
fast-class all-core medians, 0.7328 and 0.7847 s, a runner difference of
7%, both lie among them. So no classification whose boundaries stay
outside the repeat spread separates the runners the E1 arms drew.
Upper-side stalls of a fixed length (highest repeats 0.18 to 0.29 s above
the figure) widen the widest-spread band further, and the record keeps
too little of each repeat to tell a stall from ordinary spread.

**What this leaves exposed.** Until this lands, comparisons judged within
today's ubuntu classes cannot reliably judge differences under about 10%:
under the calibration in force, the smallest rise injected on
`build:server:dev` that every judged class names is 10%. Every ubuntu
comparison under PP-1014 that expects a difference under about 10%
carries this exposure. PP-1022 does not: its expected saving is about
30%, 100–130 s per ubuntu run in `e1-release-guard-ubuntu-without-lane`
(E1's experiment without the release-guard lane), whose verdict accepted
the change in both speed classes. So PP-1022 proceeds without waiting
for this item.

**Deadline.** The saved copies of `speed-calibration-ubuntu-2`,
`e1-release-guard-ubuntu-2` and `e1-release-guard-ubuntu-without-lane` can
be re-fetched from GitHub with `mise run measure:ci-run -- <run-id>` until
about 2027-03-24, when Actions' 90-day log retention ends. After that the
search's reproduction, and any evaluation that reads those runs, needs
new runs.

## Requirements

1. **Evaluate** each direction below, within the time-box and run budget,
   stating its cost in new runs per speed class and in probe step time.
   Costs are computed from the saved records where they can be, and
   otherwise marked as estimates:
   - recording every repeat, or a count of stalled repeats, so the guard
     band can follow ordinary repeat spread rather than the widest
     spread;
   - more repeats or a longer all-core workload, within PP-1063's 20 s
     probe step budget on every ubuntu and macOS runner;
   - a larger calibration experiment, whose figures may show gaps where
     today's do not;
   - finer classes, with the runs per arm each needs to meet the
     5-runs-per-class threshold;
   - a figure or rule that groups the calibration's repetitions into speed
     groups. No task of today's `test-integration` job separates the
     committed `ubuntu` classes under the 10% grouping rule, so no other
     direction can be recalibrated without this one. Settle it before any
     calibration experiment is pushed. More repetitions do not settle it:
     the rule compares neighbouring figures, so a figure that falls between
     two groups joins them. The search is recorded in the ledger entry
     "ubuntu grouping tasks against speed-calibration-ubuntu-2: no
     candidate qualifies".

   Under today's record the E1 arms' runner difference, 0.0519 s between
   the fast-class all-core medians 0.7328 and 0.7847 s, is just under
   twice the smallest all-core guard band the recorded repeats allow
   (0.0526 s), so finer classes and a larger calibration help only with a
   direction that shrinks the repeat spread. The evaluation of those
   directions records the same comparison under the changed probe or
   record, with both numbers.
2. **Choose** the direction, or combination, that qualifies (meets every
   criterion marked **(qualifying)** below) with the fewest new runs,
   then the shortest probe step, and record the evaluation and the
   choice in the ledger. Qualifying is predicted at this step; if the
   chosen direction fails a qualifying criterion once implemented, the
   next cheapest is tried within the remaining run budget before
   Requirement 4 applies.
3. **Implement** it, recalibrate ubuntu, and judge, by the same
   selection criteria PP-1075 used, E1's saved records, or new runs
   of the same experiments where the change makes the saved records
   unjudgeable (a changed probe checksum, or a record field the saved
   copies lack). The change leaves behind:
   - a "Runner speed calibrations" ledger entry for the recalibration,
     with its run IDs, guard bands and the calibration file's sha256;
   - `tasks/README.md` documenting the changed probe, record or
     classification;
   - a calibration file whose version rises if its shape changes, with
     an old-version entry read as uncalibrated and recalibration asked
     for.
4. **Or decide**: if no direction qualifies within the run budget, record
   in the ledger each direction with the criterion it fails and the
   evidence (a measured or computed band, gap, run count or step time),
   and a decision on how comparisons proceed with the known exposure.

**Time-box and run budget.** The evaluation (Requirements 1 and 2) takes
at most five working days. All work under this item may use at most 40
new ubuntu repetitions (two experiments of 10 per arm) and one macOS probe
check of at least 3 repetitions. A direction whose design needs more does
not qualify; a repetition that fails to land, or lands cold, is
re-pushed outside the budget. The ledger lists every new run ID, on either path.

### Out of scope

- Designs beyond speed classes, such as pairing or interleaving arms on
  matched runners; if the decision in Requirement 4 points there, it is
  raised as a separate item.
- The 5% / 2 s regression rule, the 5-runs-per-class threshold and the
  overall verdict's rules, which PP-1014's decision rule fixes.
- Sizing the probe for Intel macOS (PP-1068).
- Normalising timings by a probe figure.
- Calibrating macOS beyond keeping its probe check valid.

## Acceptance Criteria

- [ ] Given the evaluation, then the ledger records each direction in
      Requirement 1 with its cost in new runs per class and probe step time,
      each marked computed or estimated; the E1 arms' 0.0519 s runner difference
      against twice the smallest all-core guard band the recorded repeats allow;
      every new run ID; and why the chosen direction was chosen.
- [ ] **(qualifying)** Given a ubuntu calibration under the chosen change, then
      `measure:calibrate-speed` holds, every adjacent gap on every placing
      figure exceeds twice its guard band, and each guard band is at least the
      largest figure-less-lowest of any warm repetition on that figure.
- [ ] **(qualifying)** Given that calibration, then in each of its classes,
      every placing figure's guard band is at most 2.5%, and the class span on
      that figure at most 5%, of the median of that figure over the
      calibration's warm repetitions in the class.
- [ ] **(qualifying)** Given every landed repetition of
      `e1-release-guard-ubuntu-2`, or of its re-run where the change makes the
      saved records unjudgeable (a changed probe checksum, or a record field the
      saved copies lack), then at least 80% of each arm's landed runs lie in
      judged classes and no judged class names a pre-lane task as a regression.
- [ ] **(qualifying)** Given the A/A arms of the recalibration experiment where
      the change makes the saved records unjudgeable, or
      `speed-calibration-ubuntu-2`'s arms otherwise, then at least one class is
      judged and the verdict is not rejected; this criterion is evaluated, never
      recorded as not evaluated.
- [ ] **(qualifying)** Given every landed repetition of
      `e1-release-guard-ubuntu-2`, or of its re-run, as judged above, with each
      candidate run's `build:server:dev` figure raised by 10%, then every judged
      class rejects, naming `build:server:dev`; and the smallest whole-percent
      rise, from 1% to 10%, that every judged class names is at most 5%, and is
      recorded in the ledger.
- [ ] **(qualifying)** Given the probe step's duration in the CI log of every
      run of the calibration and perturbation experiments and of the macOS probe
      check, then the longest is at most 20 s.
- [ ] Given the recalibration, then the ledger's "Runner speed calibrations"
      entry records its run IDs, guard bands and the calibration file's sha256,
      and `tasks/README.md` documents the changed probe, record or
      classification; and PP-1014's entry for this item, PP-1022's design
      note and the PP-1075 note point to that ledger entry.
- [ ] Or, given no direction meeting the criteria above within the run budget,
      then the ledger records each direction with the criterion it fails and the
      evidence for it, and a decision on how comparisons proceed with the known
      exposure; the calibration file's sha256 is unchanged, and no probe or
      record change ships.
- [ ] `mise run` exits 0.

## Open Questions

- Does a record of every repeat shrink the all-core band below 2.5% of the
  figure, or is the repeat spread genuine and the workload too short? The
  evaluation of the record-every-repeat direction answers it, and needs
  new runs.

## Dependencies

- Blocked by: none; PP-1075's ledger entry and evaluation script
  are a soft precondition (see Ordering).
- Blocks: none. PP-1022 proceeds without waiting for this item, by the
  user's decision of 2026-12-26: its expected saving is far larger than
  the differences the classes cannot yet judge.
- PP-1068 (Intel macOS workload sizing) requires the ubuntu workload,
  checksum and calibration to stay valid, and this item may change all
  three. Whichever lands second carries the other's change: if this item
  lands first, PP-1068's committed ubuntu calibration and checksum are
  this item's; if PP-1068 lands first, this item's probe change keeps
  its Intel sizing.
- macOS: a probe workload or repeat change alters the checksum every
  stratum's probe line carries, so the macOS probe check
  (`e1-release-guard-macos-2` in the ledger) is redone under the changed
  probe within the run budget.
- PP-1065 restructures the same calibration and placement modules; if it
  lands first, this item builds on its types; if this item lands first,
  PP-1065's classifying-part requirement and goldens criterion are
  updated to the new classification and calibration report.
- Running experiments: a probe change merges only when no PP-1014
  experiment is collecting repetitions, or with each such experiment
  named and re-based on the new probe and calibration, since a changed
  checksum leaves old-probe jobs out.
- On closing, on either path: PP-1014's entry for this item, PP-1022's
  design note and the PP-1075 note on the exposure point to the
  ledger entry that closes this item (the recalibration or the
  decision); after a recalibration they stop saying differences under
  about 10% cannot be judged.
- PP-1043 owns E1. A re-run of an E1 experiment under the changed probe
  serves this item's evaluation only; PP-1043's verdicts stay as
  recorded.
- Ordering: PP-1075's ledger entry and evaluation script merge
  first, or this item's branch rebases onto them.
- External: GitHub Actions log retention, until about 2027-03-24 for the
  saved copies; hosted ubuntu and macOS runners and the organisation's
  Actions budget for the new runs.
- Budget: at most 40 new ubuntu repetitions and one macOS probe check.
- Related: PP-1063, whose probe, classes and calibration this item may
  change; PP-1022 and every PP-1014 comparison expecting a difference
  under about 10%, which carry the exposure until this lands.
- PP-1100 (2026-12-30): the user decided that this item takes over the
  search for the calibration's grouping figure from PP-1100. No figure in
  today's `test-integration` job separates the committed `ubuntu` classes
  under the 10% grouping rule, so `ubuntu` cannot be recalibrated until
  this item finds one. Requirement 1 holds the direction. The decisions
  are in the ledger entry "ubuntu grouping tasks against
  speed-calibration-ubuntu-2: no candidate qualifies" in
  `meta/measurements/PP-1014-experiment-ledger.md`. The figures and the
  options are in the research,
  `meta/research/codebase/2026-12-29-PP-1100-grouping-figures-for-the-runner-speed-calibration.md`.

## Assumptions

- A runner's multi-core speed holds for the job's life, as PP-1063
  assumed, so a probe at the job's start predicts it.
- The E1 arms' 7% runner difference is real, not repeat spread. Today's
  record cannot show it (0.0519 s against 0.0526 s), so the directions
  that shrink the repeat spread (recording every repeat, more repeats or
  a longer workload) are evaluated first; if they cannot show it either,
  finer classes and a larger calibration cannot help, and Requirement 4
  applies.

## Technical Notes

- The probe's contract, workload and task live in
  `tasks/shared/ci_log_contract.py`, `tasks/shared/runner_speed_probe.py`
  and `host:runner-speed`; the record's per-part figures in
  `tasks/shared/ci_timing/record.py`.
- Calibration is `tasks/shared/ci_timing/speed_calibration.py`
  (`speed_groups`, `guard_band`); placement is
  `tasks/shared/ci_timing/speed_classes.py`, whose
  `RunnerSpeedClassification` protocol lets any classification be passed
  to `compare_arms`, as the search's evaluation script did.
- A change to the probe's workload changes its pinned checksum, so a
  calibration on the old probe leaves every job out and asks for
  recalibration.

## Drafting Notes

- Created autonomously while implementing PP-1075's negative path,
  from the coordinator's brief; scope, deadline and relations come from
  that brief.
- Kept PP-1022 out of `blocks`, by the user's decision of 2026-12-26,
  overriding PP-1075's plan, which moved its Blocks edge here.
- Chose 2.5% of a figure's class median as the precision bar: twice the
  band then stays under 5%, the regression rule's threshold, so a class
  boundary can fall between runners as far apart as the E1 arms'. The
  smallest-rise bar of 5% matches it. The 5% class-span bar is the
  binding one, as a class span includes the band on both sides. A
  reviewer may prefer other bars.
- Kept the title on the probe, although some directions leave it
  unchanged, since the search's finding points at the probe's repeat
  spread first.
- Set the time-box (five working days) and run budget (40 ubuntu
  repetitions, one macOS probe check) as starting values, about two
  calibration-sized experiments; a reviewer may change them.
- Kept the outcome a speed-class calibration after review, moving
  pairing and interleaving designs out of scope, so every success-path
  criterion can be judged.
- Reused PP-1075's selection criteria (80% coverage, no pre-lane task
  named, A/A not rejected, +10% rejected) so the two searches are judged
  alike, adding the bars the summary's precision needs.
- Kept kind story rather than spike: the item delivers a recalibration
  when a direction qualifies, and its negative path is bounded by the
  run budget.
- Priority high: every ubuntu comparison under PP-1014 expecting a small
  difference carries the exposure, though none is blocked.

## References

- Ledger entry: `meta/measurements/PP-1014-experiment-ledger.md`,
  "ubuntu against speed-calibration-ubuntu-2: no candidate qualifies"
- Source: `meta/work/PP-1075-classify-runner-speed-on-what-job-time-actually-depends-on.md`
- Codebase research: `meta/research/codebase/2026-12-26-draft-g3rqsw-classifying-runner-speed-on-what-job-time-depends-on.md`
- Parent: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Terms and probe: `meta/work/PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class.md`
- Related: PP-1063, PP-1022, PP-1068, PP-1065, PP-1043
