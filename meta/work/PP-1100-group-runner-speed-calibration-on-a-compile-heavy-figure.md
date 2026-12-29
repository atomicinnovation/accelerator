---
type: "work-item"
id: "PP-1100"
external_id: "PP-1100"
aliases: ["draft-pve89h"]
title: "Group runner speed calibration on a compile-heavy figure"
date: "2026-12-26T21:00:26+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "ready"
kind: "task"
priority: "medium"
parent: "work-item:PP-1014"
derived_from: ["plan:2026-12-26-PP-1022-redesign-release-guard"]
relates_to: ["work-item:PP-1022", "work-item:PP-1063", "work-item:PP-1065", "work-item:PP-1068", "work-item:PP-1017"]
tags: ["build-system", "ci", "measurement"]
last_updated: "2026-12-26T21:45:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# PP-1100: Group runner speed calibration on a compile-heavy figure

**Kind**: Task
**Status**: Ready
**Priority**: Medium
**Author**: Toby Clemson

## Summary

`measure:calibrate-speed` groups a calibration's repetitions into runner
speed classes by `test:integration:release-guard`'s `Finished in` figure
(`SPEED_GROUPING_TASK`). Once PP-1022 replaces that lane's two release
builds with a test-loopback canary, the figure no longer measures a large
compile, so a calibration grouped on it could not tell fast runners from
slow ones. This task moves the grouping onto a figure that still measures
a compile-heavy step, and then recalibrates the `ubuntu` stratum on it,
so the next calibration rests on a figure that separates runner speeds.

## Context

PP-1063 judges experiment arms within a measured runner speed class. Its
terms, defined in PP-1063 and in the ledger's Runner speed calibration
template (`meta/measurements/PP-1014-experiment-ledger.md`):

- a **stratum** is an OS (with its CPU count on macOS) that a calibration
  covers; `ubuntu` is the only stratum with a committed calibration;
- a **calibration experiment** is an A/A experiment pushed to CI, whose
  **warm repetitions** (those whose caches restored) are grouped by a
  compile-heavy task's time;
- the **probe** is a fixed CPU benchmark step in every job, made of
  **parts** (`single-core`, `all-core`, ...); the calibration picks the
  part whose figures separate the groups, the **classifying part**;
- **placement** puts a later CI run in a class by its classifying part's
  figure alone; a repetition lacking a figure the calibration needs is
  **unusable**;
- the calibration **groups** sorted warm figures by splitting wherever
  the gap between neighbours is wider than 10% of the lower one
  (`SPEED_GROUP_GAP`);
- a calibration's **Result** is `holds`, `one group observed`, `fails` or
  `too cold`, as PP-1063 defines them.

The committed entry for `ubuntu`, from the calibration experiment
`speed-calibration-ubuntu-2`, has the classifying part `single-core` and
records its grouping task in
`tasks/shared/ci_timing/runner_speed_calibration.toml` as
`grouping_task = "test:integration:release-guard"`. The file holds one
entry per stratum; writing a new entry replaces the stratum's old one.

Release-guard was chosen as the grouping task because about 95% of it
recompiled the workspace crates behind five release binaries. The user
decided on 2026-12-26, for PP-1022 (decision 7 of the design note in the
ledger's `release-guard-canary-ubuntu` iteration), that the committed
ubuntu classes stay in force, since placement reads only the probe, and
that the grouping figure moves to a sibling item. This is that item. It
does not block PP-1022: the lane keeps its name, so `SPEED_GROUPING_TASK`
still finds a figure and the committed classes keep classifying runs.

The leading candidate, `build:cli:dev`'s `Finished in` figure, depends on
what shares its runner: in `e1-release-guard-ubuntu-without-lane` its
fast-class median fell from 102.6 to 51.1 s without the release-guard
lane. A figure must therefore be judged on runs made after PP-1022's
gate change merges.

## Requirements

1. Choose the grouping figure from the `test-integration` jobs of
   `ubuntu` CI runs whose tested commit includes PP-1022's gate change,
   read with `measure:ci-run`: at least 4 jobs placed fast and 4 placed
   slow by the committed calibration, each warm by the record's
   cache-restore test, each job's tested commit recorded. A candidate
   qualifies when its figures for those jobs, sorted, split by the
   calibration's grouping rule into exactly the fast and slow sets
   placement gives, every fast job's figure below every slow job's.
   Candidates are every task of the `test-integration` job, the job the
   calibration experiment runs and whose probe placement reads, whose
   `Finished in` figure includes a cargo build, `build:cli:dev` among
   them. If 4 warm slow jobs have not appeared within ten working days of
   PP-1022's merge, the jobs may come from requirement 4's calibration
   experiment instead, placed by the committed calibration. The ledger
   records the figures per candidate, the runs read and the choice. If no
   candidate qualifies, the ledger records the figures and the item waits
   on the user's dated decision (accept the best candidate, keep
   release-guard's figure, or raise a follow-up).
2. The grouping mechanism takes its grouping task from one named
   constant, and a repetition that does not report that task's figure is
   unusable with a reason naming it; the calibration report's wording and
   the `grouping_task` that `measure:calibrate-speed --write` records
   follow the constant. Once requirement 1 has chosen the figure,
   `SPEED_GROUPING_TASK` is set to it.
3. An entry recorded with `grouping_task =
   "test:integration:release-guard"` keeps loading and placing runs as it
   does today, whatever `SPEED_GROUPING_TASK` becomes.
4. Run a fresh calibration experiment for the `ubuntu` stratum on
   `ubuntu-latest`, its base commit including PP-1022's gate change, with
   at least 20 warm repetitions (`MINIMUM_WARM_REPETITIONS`) of the
   `test-integration` job, and read it with
   `measure:calibrate-speed`. On `holds`, write it with `--write`, which
   replaces the `ubuntu` entry, so placement reads the new entry from
   then on. A `too cold` attempt is retried once, when a `main` CI run,
   read with `measure:ci-run` and cited by run ID, shows its Rust cache
   restores matching their keys in full, so at most two
   too-cold attempts are made, as PP-1063 allows; the ledger records each
   attempt's cold count and the restore evidence. On any other result,
   or a second `too cold`, record it and wait on the user's dated
   decision; the committed entry stays. Unlike PP-1063's default, a `one
   group observed` result is not written: it would replace the two
   committed `ubuntu` classes with one; nor does a `fails` result start
   PP-1063's second calibration experiment inside this item.
5. Record the calibration in the ledger's Runner speed calibrations;
   rename the Runner speed calibration template's "release-guard figure"
   in its Repetitions field to "grouping figure"; and amend the
   calibration item of the design note in the `release-guard-canary-ubuntu`
   iteration to name the chosen figure and cite that entry.
6. PP-1065 gains a `relates_to` link to this item and the coordination
   note under Dependencies below, with or before the stage-one merge, and
   PP-1022's calibration acceptance criterion cites this item as its
   carrier.
7. Out of scope: restructuring the calibration modules, which stays in
   PP-1065 (see Dependencies); a macOS calibration.

## Acceptance Criteria

Carried from PP-1022's calibration criterion, which this item takes over
so PP-1022 closes without waiting on it: a named calibration experiment
shows `measure:calibrate-speed` grouping repetitions by the chosen figure,
with its Runner speed calibration entry's Result `holds`, or the user's
dated decision accepting the Result it has.

- [ ] Given at least 4 fast and 4 slow `test-integration` jobs of `ubuntu`
      runs whose tested commit includes PP-1022's gate change, each warm
      by the record's cache-restore test, named in the ledger by run ID
      with its warm status and tested commit, and the ledger's figures
      for every candidate examined, when
      the chosen figure's values for them are sorted and split by the
      calibration's grouping rule, then the split gives exactly the fast
      and slow sets placement gives, every fast value below every slow
      value; or no candidate qualifies and the ledger records the user's
      dated decision.
- [ ] Given `SPEED_GROUPING_TASK` naming a stand-in task, and a
      calibration's repetitions whose release-guard figures and stand-in
      figures order them differently, when `measure:calibrate-speed`
      groups them, then it groups by the stand-in's figures (unit test).
- [ ] Given a repetition that does not report the figure of the task
      `SPEED_GROUPING_TASK` names, when it is considered, then it is
      unusable with a reason naming that task (unit test).
- [ ] Given a holding calibration written with `--write`, then its
      `grouping_task` is the task `SPEED_GROUPING_TASK` names and the
      calibration report names it (unit test).
- [ ] Given requirement 1's recorded choice, `SPEED_GROUPING_TASK` names
      the chosen task.
- [ ] Given a checked-in fixture copy of today's `ubuntu` entry, which
      records `grouping_task = "test:integration:release-guard"`, when it
      is loaded after `SPEED_GROUPING_TASK` changes, then single-core
      figures 0.0519 and 0.0785 s are placed fast, 0.0926 and 0.1042 s
      slow, and 0.0855 s in neither class, as today (unit test).
- [ ] Given the fresh calibration experiment of requirement 4, its base
      commit including PP-1022's gate change and recorded as the entry's
      Base commit, when it is recorded in the ledger's Runner speed
      calibrations, then its Result is `holds` and the `ubuntu` entry is
      replaced; or its Result is `fails` or `one group observed`, or
      `too cold` on both of at most two attempts, and the ledger records
      the user's dated decision and the reason. Either way the ledger
      records each attempt's cold count and, for a retry, the restore
      evidence.
- [ ] The design note's calibration item names the chosen figure and
      cites the calibration entry, and the ledger's Runner speed
      calibration template reads "grouping figure".
- [ ] PP-1065 relates to this item and carries the coordination note, and
      PP-1022's calibration criterion cites this item.
- [ ] `mise run` exits 0.

## Open Questions

- None; the figure is chosen by requirement 1's bar, and the calibration
  experiment is a fresh one by requirement 4.

## Dependencies

- Blocked by, for requirements 1, 4 and 5, for setting
  `SPEED_GROUPING_TASK` and for closure only: PP-1022's gate change
  merging to `main`. The figure-agnostic mechanism of requirement 2, all
  of requirement 3 and their unit tests do not wait, so delivery is in
  two stages: that code first, then the figure, the calibration and the
  ledger once PP-1022 has merged.
- Requirement 1 places jobs by the committed calibration, which needs
  the `ubuntu` probe's checksum unchanged; it is done before any change to
  the probe workload (such as the probe-precision follow-up of
  `draft-g3rqsw`), or draws only on jobs whose probe checksum matches the
  committed entry.
- Conditionally blocked: after two `too cold` attempts, the calibration
  waits on PP-1017 or on the user's decision to raise the Actions cache
  budget, recorded in the ledger, as PP-1063's rule provides.
- Blocks: no work item. No tracked item needs a calibration yet; a
  calibration that PP-1068's macOS probe work or the probe-precision
  follow-up of `draft-g3rqsw` starts after PP-1022 merges waits on this
  item.
- PP-1022: this item takes over PP-1022's calibration criterion; PP-1022's
  rule that a sibling delivering a replacement calibration figure merges
  before or with the part that removes or moves the lane does not apply,
  since PP-1022 neither removes nor moves the lane.
- PP-1065 restructures the same modules (`calibration_file.py`, the
  repetition types) and requires the calibration report goldens
  unchanged. Whichever of the two merges second rebases onto the other;
  if this item merges first, PP-1065's goldens criterion is measured
  against the goldens this item leaves.

## Assumptions

- Placement of a run in a class reads only the probe, so the committed
  classes stay valid until the fresh calibration replaces them.

## Technical Notes

- `SPEED_GROUPING_TASK`, `SPEED_GROUP_GAP`, `MINIMUM_WARM_REPETITIONS`
  and `_grouping_figure` are in
  `tasks/shared/ci_timing/speed_calibration.py`; the report text in
  `tasks/shared/ci_timing/calibration_report.py`; the entry field and
  `write_calibration_entry` in
  `tasks/shared/ci_timing/calibration_file.py`.

## Drafting Notes

- Kind is `task`: a change to the measurement tooling and one
  calibration experiment, with no user-facing outcome.
- Priority is `medium`: nothing waits on it until the next calibration.
- The fresh calibration experiment is in scope because the criterion
  this item carries from PP-1022 needs a named calibration on the new
  figure; splitting it out would leave that criterion with no owner.
- Related to PP-1063 (whose calibration it changes) and PP-1065
  (coordinated, same modules); under PP-1014 by PP-1022's split rule.

## References

- Parent: PP-1014
- Related: PP-1022, PP-1063, PP-1065 (coordinated, same modules),
  PP-1068, PP-1017 (conditional blocker), `draft-g3rqsw` (not in this
  workspace; probe precision; ordering constraint under Dependencies)
- Calibration file: `tasks/shared/ci_timing/runner_speed_calibration.toml`
- Design note: `meta/measurements/PP-1014-experiment-ledger.md`,
  iteration `release-guard-canary-ubuntu`
- Plan: `meta/plans/2026-12-26-PP-1022-redesign-release-guard.md` (Phase 2)
