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
relates_to: ["work-item:PP-1022", "work-item:PP-1063", "work-item:PP-1065", "work-item:PP-1068", "work-item:PP-1076", "work-item:PP-1075", "codebase-research:2026-12-29-PP-1100-grouping-figures-for-the-runner-speed-calibration"]
tags: ["build-system", "ci", "measurement"]
last_updated: "2026-12-30T06:26:42+00:00"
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
speed classes by one task's `Finished in` figure, that of
`test:integration:release-guard`. PP-1022 removed that lane's long
compile, and no other figure in the job separates fast runners from slow
ones well enough to replace it. This task makes the grouping task a value
that a later change can swap, proves that today's `ubuntu` entry keeps
placing runs whatever that value is, and records in the ledger why no
figure qualified. PP-1076 takes over the search for a figure.

## Context

PP-1063 judges experiment arms within a measured runner speed class. Its
terms, defined in PP-1063 and in the ledger
(`meta/measurements/PP-1014-experiment-ledger.md`):

- the **probe** is a fixed CPU benchmark step in every job, made of
  **parts** (`single-core`, `all-core`, `memory`);
- a **calibration** sorts an experiment's **warm** repetitions (those
  whose Rust caches restored in full) by the **grouping task**'s figure,
  and starts a new group wherever the next figure is more than 10% above
  the one before (`SPEED_GROUP_GAP`). It then picks the probe part whose
  figures separate the groups;
- **placement** puts a later job in a class by that part's figure alone.
  It never reads the grouping task;
- a repetition lacking a figure the calibration needs is **unusable**.

The committed `ubuntu` entry, in
`tasks/shared/ci_timing/runner_speed_calibration.toml`, came from
`speed-calibration-ubuntu-2`. It classifies on `single-core` and records
`grouping_task = "test:integration:release-guard"`.

PP-1022 merged on 2026-12-28 as `d66ee540`. The research read the 37 warm
ubuntu `test-integration` jobs that had run since and that the committed
entry places: 19 fast and 18 slow. It judged the five tasks of the job
that run a cargo build. A task's **class gap** is how far its lowest slow
figure lies above its highest fast one; below means the classes overlap:

| Task | Class gap |
| --- | --- |
| `build:cli:fixture-size` | 3.5% above |
| `test:integration:release-guard` | 1.5% below |
| `build:cli:dev` | 8.6% below |
| `test:integration:visualiser` | 18.2% below |
| `build:server:dev` | 41.5% below |

The grouping rule needs more than 10% above, and no such gap within a
class. The committed classes still fit these jobs: every slow
`build:cli:fixture-size` figure is above every fast one.

### Decisions

- 2026-12-26: the user decided, for PP-1022, that the committed `ubuntu`
  classes stay in force and that the grouping figure moves to this item.
- 2026-12-30: the user decided that a figure must separate every warm,
  placed job gathered, not 4 fast and 4 slow ones chosen from them.
- 2026-12-30: the user decided that no candidate qualifies, so this item
  closes on the record. It delivers the swappable grouping task, the test
  that protects today's `ubuntu` entry, and the ledger record of the five
  figures with the method. The committed classes stay, and PP-1076 takes
  over the search for a figure. Until PP-1076 lands, `ubuntu` has no
  working way to recalibrate.
- 2026-12-30: the user decided that the fresh calibration experiment does
  not run. In 2,000 random draws of 20 for each task, no task held more
  than 17 times, and a result that does not hold is not written. The draws
  came from 39 warm jobs: the 37 and two that the committed entry places
  in no class.

These decisions close the calibration criterion this item carried from
PP-1022, which allowed the user's dated decision in place of a holding
calibration.

## Requirements

1. The code that invokes a calibration, either the
   `measure:calibrate-speed` task or a test, passes in the grouping task.
   The grouping, the reason given for a repetition without that task's
   figure, the calibration report and the entry written by `--write` all
   use that task. `measure:calibrate-speed` keeps passing
   `test:integration:release-guard`, so its output does not change.
2. A test protects today's `ubuntu` entry: a checked-in copy of it loads
   and places runs as it does today, so a later change of grouping task
   cannot break a committed entry unnoticed.
3. The ledger records the search as an entry under "Classifying measure
   searches": the calibration in force, the runs read, the rule, the five
   figures, the outcome, how to reproduce it, the reason the calibration
   experiment did not run, and PP-1076 as the follow-up. In the
   `release-guard-canary-ubuntu` iteration, the design note's bullet that
   begins "Calibration: the lane keeps its name" gains a dated line citing
   that entry. Its decision 7 is a record of 2026-12-26 and stays as it
   is.

### Out of scope

- Choosing another grouping figure, changing the grouping rule, or
  recalibrating `ubuntu`: PP-1076.
- A command-line option for the grouping task.
- Restructuring the calibration modules: PP-1065.
- A macOS calibration.

## Acceptance Criteria

- [ ] Given repetitions that report both release-guard's figure and
      another task's, and whose two figures order them differently, when
      they are calibrated with the other task as the grouping task, then
      the groups follow the other task's figures (unit test).
- [ ] Given a repetition that reports release-guard's figure but not the
      chosen grouping task's, when it is considered, then it is unusable
      and its reason names the chosen task (unit test).
- [ ] Given a holding calibration grouped on another task, when its entry
      is made and its report printed, then the entry's `grouping_task` is
      that task, and the report names that task and never release-guard
      (unit test).
- [ ] Given a calibration grouped on another task whose result is
      `fails` because a probe part orders the groups differently, when its
      report is printed, then both the order line and the result line name
      that task (unit test).
- [ ] Given `measure:calibrate-speed`, when it runs, then it groups on
      `test:integration:release-guard` and the five calibration report
      goldens, which the task's own output is compared with and which name
      the task on every usable repetition, are unchanged.
- [ ] Given a checked-in copy of today's calibration file (its sha256 is in
      the next criterion), when it is loaded and `ubuntu-latest` jobs are
      placed by it, then single-core figures 0.0519 and 0.0785 s are
      placed fast, 0.0926 and 0.1042 s slow, and 0.0855 s in neither class
      (unit test).
- [ ] This item does not change
      `tasks/shared/ci_timing/runner_speed_calibration.toml`, whose sha256
      is
      `f2f1c4dbc6fc9a0201ec8f2712ea55085f2a7618e56e4d7e44e92e2c6d046ad2`.
- [ ] The ledger's "Classifying measure searches" holds an entry for this
      item that fills in every field of its template. It gives the 10%
      rule, says that it was applied to all 37 jobs, and gives each of the
      five tasks' fast range, slow range, class gap and groups. Its
      placing figure and guard band are those in force for every
      candidate, since the search varied only the grouping task.
- [ ] That entry lists the 37 jobs by run ID and attempt under their
      class, says that each was warm and that each checkout includes
      `d66ee540`, and names the three jobs read but left out and why: one
      cold, two placed in no class.
- [ ] That entry records the user's decisions of 2026-12-30, says why no
      calibration experiment ran, and names PP-1076 as the follow-up.
- [ ] That entry's Reproduction gives a script that recomputes the five
      figures from the research's appendix, its expected output, how to
      fetch the runs again and until when. The 2,000 draws are reported,
      not reproducible.
- [ ] The design note's bullet that begins "Calibration: the lane keeps
      its name", in the `release-guard-canary-ubuntu` iteration, has a
      dated line saying that no figure qualified and that PP-1076 takes
      the search over, citing that entry.
- [ ] `mise run` exits 0.

## Open Questions

- None.

## Dependencies

- Blocked by: none. PP-1022 merged on 2026-12-28.
- Blocks: none. PP-1076 can start without this item, and gains a
  swappable grouping task if this lands first.
- PP-1076 takes over the search for a grouping figure and the next
  `ubuntu` calibration. This item is expected to merge first. If PP-1076
  replaces the `ubuntu` entry first, the checked-in copy is still the
  `speed-calibration-ubuntu-2` entry, whose file has the sha256 above.
- Until PP-1076 lands, no change that invalidates the `ubuntu` entry, such
  as a new probe checksum, can be followed by a recalibration. PP-1068,
  which sizes the probe's workload for Intel macOS, is the open item to
  watch; it already requires the `ubuntu` checksum to stay valid.
- External: GitHub keeps the 37 jobs' logs until about 2027-03-28. After
  that the research's appendix is the only copy of the figures.
- PP-1065 restructures the same modules (`calibration_file.py`, the
  repetition types). Whichever merges second rebases onto the other. Its
  criterion that the calibration report goldens stay unchanged is not
  affected, since this item leaves them unchanged.

## Assumptions

- The classes committed in the `ubuntu` entry stay valid without a
  recalibration, since placement reads only the probe and the 37 jobs
  still fit them.

## Technical Notes

**Size**: S — three modules under `tasks/shared/ci_timing/`, one call in
`tasks/measure.py`, their unit tests, one fixture and two ledger edits.

- `SPEED_GROUPING_TASK` is read when a repetition is considered
  (`tasks/shared/ci_timing/speed_calibration.py:156`), when an entry is
  made (`:639`) and at three places in the report
  (`tasks/shared/ci_timing/calibration_report.py:119`, `:197`, `:236`).
  `GroupingFigureMissing` builds its text from it at import
  (`speed_calibration.py:54`), so a test cannot swap it by patching.
- The seam: `calibrate_speed` in `tasks/measure.py` passes the task in,
  and `CalibrationRepetitions` and `CalibrationSelection` carry it. The
  missing-figure reason becomes a value that holds the task's name.
- `classification_for(...).place(job)` in
  `tasks/shared/ci_timing/speed_classes.py` is the placement to test. No
  test places the committed entry's figures today, and the fixture
  `tests/unit/tasks/fixtures/ci-timing/runner-speed-calibration.toml` is
  an all-core stand-in, so today's entry needs a copy of its own.
- Whoever later changes `SPEED_GROUPING_TASK` also changes the five files
  in `tests/unit/tasks/fixtures/ci-timing/calibration-report-golden/`, the
  "Runner speed calibration" text in `tasks/README.md`, the
  `calibrate_speed` docstring, and the ledger's Runner speed calibration
  template with its test in `tests/unit/tasks/test_experiment_ledger.py`.

## Drafting Notes

- Kind is `task`: a change to the measurement tooling and a ledger
  record, with no user-facing outcome.
- The title still names the original goal, so that links and the tracker
  issue keep their name; the Summary states what is delivered.
- The user's decision of 2026-12-30 ended four earlier requirements:
  choosing a figure, pointing `SPEED_GROUPING_TASK` at it, running a fresh
  calibration, and renaming the ledger template's "release-guard figure"
  to "grouping figure". The template keeps its wording because
  release-guard is still the grouping task.
- An earlier requirement gave PP-1065 a link and a coordination note. It
  is dropped because this item no longer changes the goldens PP-1065
  relies on. PP-1022's calibration criterion already cites this item.
- The ledger record uses the "Classifying measure searches" kind because
  its fields already hold a method, a reproduction and a follow-up, and
  PP-1075's search there also tried other groupings.

## References

- Parent: PP-1014
- Research:
  `meta/research/codebase/2026-12-29-PP-1100-grouping-figures-for-the-runner-speed-calibration.md`
  (its appendix holds each job's figures)
- Takes over the search: PP-1076
- Related: PP-1022, PP-1063, PP-1065 (same modules), PP-1075 (searched
  for a better classifying measure and found none), PP-1068
- Calibration file: `tasks/shared/ci_timing/runner_speed_calibration.toml`
- Design note: `meta/measurements/PP-1014-experiment-ledger.md`,
  iteration `release-guard-canary-ubuntu`
- Plan that raised this item:
  `meta/plans/2026-12-26-PP-1022-redesign-release-guard.md` (Phase 2)
