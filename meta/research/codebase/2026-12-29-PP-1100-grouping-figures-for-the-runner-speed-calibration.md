---
type: "codebase-research"
id: "2026-12-29-PP-1100-grouping-figures-for-the-runner-speed-calibration"
title: "Which figure can group the runner speed calibration after PP-1022"
date: "2026-12-30T02:27:49+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1100"
parent: "work-item:PP-1100"
relates_to: ["codebase-research:2026-12-23-PP-1063-judging-experiment-arms-within-a-runner-speed-class", "codebase-research:2026-12-26-draft-g3rqsw-classifying-runner-speed-on-what-job-time-depends-on", "codebase-research:2026-12-25-PP-1022-release-guard-redesign-candidates"]
topic: "Which figure can group the runner speed calibration after PP-1022"
tags: ["research", "codebase", "runner-speed", "calibration", "ci-timing", "measurement"]
revision: "8de9e9a76e7f9b531c4a59882d413d9062bb479c"
repository: "accelerator"
last_updated: "2026-12-30T02:27:49+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Which figure can group the runner speed calibration after PP-1022

**Date**: 2026-12-30T02:27:49+00:00
**Author**: Toby Clemson
**Git Commit**: 8de9e9a76e7f9b531c4a59882d413d9062bb479c (`main@origin`)
**Branch**: none (jj workspace `speed-calibration`)
**Repository**: accelerator

## Research Question

PP-1100 moves the calibration's grouping from release-guard's `Finished in`
figure to one that still measures a large compile, then recalibrates
`ubuntu`. What groups runners today, what reads the groups, which figures
and runs exist, what does each criterion need, are new CI runs needed, and
where do the code or data contradict the item?

## Summary

1. **No candidate figure meets requirement 1's bar over the jobs that
   exist.** PP-1022 merged on 2026-12-28, and 37 warm, placed ubuntu
   `test-integration` jobs have run since (19 fast, 18 slow). In every
   candidate the figures run from fast to slow with no gap above 10%
   between the classes. The best, `build:cli:fixture-size`, orders all 37
   correctly, but its class gap is 3.5%.
2. **The criterion's wording lets the choice of jobs decide the result.**
   It asks for "at least 4 fast and 4 slow". The first 4 of each by run ID
   pass `build:cli:dev`; all 37 fail it. The user should settle this
   reading first.
3. **The fresh calibration would almost certainly not hold.** Of 2,000
   random draws of 20 of the 39 warm jobs, run through the shipped
   `calibrate`, at most 17 (under 1%) hold on any candidate. The usual
   results are `one group observed` and `fails`, which the item does not
   write.
4. **No new CI runs are needed for requirement 1.** Requirement 4 does need
   an experiment (at least 20 repetitions), but it should wait for the
   user's decision, because its likely result is known.
5. **The code change is small.** The constant already drives the grouping,
   the report and the written entry. What is missing is a seam that lets a
   test use a stand-in task, and a test of today's entry.

## Detailed Findings

### How runners are measured and grouped today

- The probe step prints three parts, `all-core`, `single-core` and
  `memory`, each with a figure (median), lowest and highest repeat.
- `calibration_repetitions` takes the experiment's repetition jobs
  (`speed_calibration.py:239`). `_considered` (`:187`) makes one usable only
  if it has both a probe reading and a grouping figure.
- `_grouping_seconds` (`:152`) finds the task named by
  `SPEED_GROUPING_TASK` (`:44`) and returns its `Finished in` seconds.
- `_coldness` (`:142`) calls a job warm when it reports a rust-cache
  restore and every restore matched in full.
- `speed_groups` (`:286`) sorts the warm figures and starts a new group when
  the next is more than `SPEED_GROUP_GAP` (10%) above the one before.
- `_judged` (`:563`) then picks the probe part whose figures separate those
  groups by more than twice the part's guard band. The result is `Holds`,
  `OneGroupObserved` or `Fails`; `calibrate` (`:594`) adds `TooCold` and
  `TooFewWarmYet`.
- `entry_of` (`:620`) records the constant as the entry's `grouping_task`.

The 10% rule compares neighbours. One job between the classes joins them,
so more repetitions make two groups less likely, not more.

### What consumes the groups

Only `measure:calibrate-speed` reads the grouping figure. Every other
consumer reads the committed file and the probe:

| Consumer | Where | Reads `grouping_task`? |
| --- | --- | --- |
| `measure:compare-ci`, including PP-1022's comparison | `tasks/measure.py:4254`, `comparison.py:840` | no |
| `ci-experiment:push` top-ups | `tasks/ci_experiment/commands.py:455`, `speed_class_counts.py` | no |
| Placement itself | `speed_classes.py:155`, `:173` | no |
| Loader and writer | `calibration_file.py:191`, `:271` | stored as text only |

So PP-1022's ubuntu result (340 s to 260 s in the fast class) does not
depend on this item. But replacing the `ubuntu` entry has two effects:

- `compare-ci` re-run on old runs places them in the new classes. Recorded
  verdicts are reproducible only with the old file, whose sha256
  (`f2f1c4db…`) the ledger cites.
- An experiment in flight changes class counts when its workspace takes
  the new file. Do not replace the entry while an ubuntu slug is being
  topped up.

### Runs that exist

The figures come from `measure:ci-run` on 40 runs created between
2026-12-28T12:28Z and 2026-12-29T23:33Z. In each, the checkout is a
descendant of `d66ee540` or a merge onto one, read from the job's checkout
log. All ran `ubuntu-latest`. They hold 19 warm fast jobs, 18 warm slow
jobs, one cold fast job (the merge run itself, 52295065038), and two warm
jobs in no class:

- 52356925128, single-core 0.0862 s, between the classes;
- 52584867065, single-core 0.1091 s, beyond the slow span's 0.1087 s. A
  comparison that includes it reports `recalibration_needed`.

The full table is in the appendix. Copies are in this workspace's
gitignored `.accelerator-measure/ci/`. GitHub keeps the logs for 90 days,
until about 2027-03-28. The copies under `~/.local/share/accelerator` all
predate the merge, so they cannot serve requirement 1.

The set is not exhaustive. It leaves out cancelled runs, runs not yet
finished, and some failed runs of other branches. More jobs could only
narrow the gaps further, so they cannot make a failing candidate pass.

### Candidate figures

The record shows cargo builds in four tasks of the job. Release-guard is
the fifth: it captures cargo's output, so the record shows no build, but it
still compiles the canary twice and checks five crates.
`test:integration:tasks` runs only small fixture builds.

Seconds over the 37 warm, placed jobs. "Class gap" is the lowest slow figure
over the highest fast one; negative means the classes overlap:

| Candidate | Fast (19) | Slow (18) | Class gap | Groups under the 10% rule | Bar |
| --- | --- | --- | --- | --- | --- |
| `build:cli:dev` | 46.3–76.68 | 70.12–98.63 | −8.6% | 1 | fails |
| `build:server:dev` | 31.74–76.87 | 44.99–106.97 | −41.5% | 3, mixed | fails |
| `build:cli:fixture-size` | 26.7–38.14 | 39.47–49.51 | +3.5% | 2 (1 fast; the rest) | fails |
| `test:integration:release-guard` | 27.44–37.64 | 37.08–46.08 | −1.5% | 1 | fails |
| `test:integration:visualiser` | 73.3–105.0 | 85.92–128.16 | −18.2% | 2, mixed | fails |

No other task of the job passes either. `test:integration:deny`, which
builds nothing, orders the classes with a 4.2% gap.

**A smaller `SPEED_GROUP_GAP` does not help.** For the two figures that
order the classes, the widest gap inside a class exceeds the class gap: 10.6%
against 3.5% for `build:cli:fixture-size`, 6.8% against 4.2% for
`test:integration:deny`. No threshold splits them only at the class line.

**Why `build:cli:dev` fails.** It shares cargo's debug build lock with
`build:server:dev`, and whichever starts first wins:

| First to build | `build:cli:dev`, fast | `build:cli:dev`, slow | Jobs |
| --- | --- | --- | --- |
| server | 56.22–76.68 | 79.4–98.63 | 30 |
| cli | 46.3–54.21 | 70.12–74.47 | 7 |

The winner also compiles the shared crates (34 workspace crates against
32). So a slow runner that wins the lock beats a fast one that loses it.
Taking the later of the two builds removes the race, but its class gap is
still only 3.3%, and it is not one task's `Finished in` figure.

**Why the others fail.** They are 27–50 s compiles beside other work, so
contention moves them by about as much as runner speed does. The fast class
is also mixed: the 7 jobs with single-core at or below 0.0645 s compile no
faster than those near 0.07 s.

### Evidence from earlier experiments

The same calculation on two experiments, re-read for this research:

- `speed-calibration-ubuntu-2` (20 warm): only release-guard holds, with a
  12.1% class gap on figures of 720–1127 s. `build:cli:fixture-size` had a
  wider gap (14.4%) but also split off one fast job, so `fails`.
  `build:cli:dev` overlapped and fails.
- The candidate arm of `e1-release-guard-ubuntu-without-lane` (14 fast, 7
  slow, all warm), the closest model of the job after PP-1022: no candidate
  holds. Release-guard's lane ran nothing there, and the other four overlap.

The figure that worked was long as well as compile-heavy. No long compile is
left in the job.

### What the fresh calibration would show

Random draws of 20 from the 39 warm jobs, 2,000 per candidate, through the
shipped `calibrate`:

| Grouping task | holds | one group observed | fails |
| --- | --- | --- | --- |
| `build:cli:dev` | 1 | 325 | 1,674 |
| `build:server:dev` | 0 | 1 | 1,999 |
| `build:cli:fixture-size` | 17 | 714 | 1,269 |
| `test:integration:release-guard` | 17 | 1,532 | 451 |
| `test:integration:visualiser` | 0 | 540 | 1,460 |

The draws overlap, so read them as a guide, not as a probability. They also
come from many commits; an A/A experiment uses one, which may narrow the
spread a little. The without-lane arm used one commit and still held on
nothing.

### What each criterion needs

| Criterion | State | Needs |
| --- | --- | --- |
| Figure choice on 4 fast and 4 slow jobs | Data exists; no candidate qualifies over all jobs | The user's reading and dated decision, then a ledger record from the appendix |
| Groups by a stand-in task (unit test) | Production code follows the constant; no such test | A seam (below) and the test |
| Missing figure unusable, reason names the task | Works; the test compares with a constant, not the text | The seam; assert the text |
| Written `grouping_task` and report follow the constant | Works; goldens and `test_calibration_file.py:275` cover it | The seam; a stand-in case |
| `SPEED_GROUPING_TASK` names the chosen task | Blocked on the choice | One line, the goldens and the README |
| Today's entry loads and places as today | Works by construction; no test | A new fixture copy of today's file and one parametrised test |
| Fresh experiment recorded | Not started | At least 20 ubuntu repetitions, or a decision not to run it |
| Design note and template | Not done | Ledger edits, plus the test below |
| PP-1065 link and note; PP-1022 cites this item | PP-1022 half is done | `/update-work-item` on PP-1065 |

**The seam.** Three places bind the constant at import, so patching it in a
test does not reach them all:

- `GroupingFigureMissing` builds its text in the class body
  (`speed_calibration.py:54`);
- `calibration_report.py:19` imports the name, and uses it at `:119`,
  `:197` and `:236`;
- `_grouping_seconds` (`:156`) and `entry_of` (`:639`) read the module
  global.

The clean form passes the grouping task in once, from `calibrate_speed` in
`tasks/measure.py`, and carries it on `CalibrationRepetitions` and
`CalibrationSelection`. The report, the unusable reason and the entry then
read it from the result. The missing-figure reason becomes a value that
holds the task name, not an enum member.

**The legacy entry test.** The existing fixture
`tests/unit/tasks/fixtures/ci-timing/runner-speed-calibration.toml` is an
all-core stand-in, not today's entry, and the comparison goldens pin its
sha256. Add a separate file. The spans 0.0474–0.083 and 0.0881–0.1087 give
the placements the criterion lists, 0.0855 falling between them.

**Files that also change:**

- `tasks/README.md:1508-1517` and the docstring at `tasks/measure.py:4354`
  say "release-guard";
- all five files in `calibration-report-golden/` print the task name, on 132
  lines, so they change with the constant but not with stage one;
- `tests/unit/tasks/test_experiment_ledger.py:245` requires the ledger
  template to say "release-guard", so the template rename must change it;
- the `release_guard` parameter of `calibration_doubles.py` should become a
  neutral name.

### Whether CI runs are needed

- **Requirement 1: no.** The saved runs decide it.
- **Requirement 4: only if the user still wants the experiment.** It is an
  A/A push of `test-integration` on `ubuntu-latest`, 10 repetitions per
  arm, under a new slug with `main` as both `--base` and `--candidate`. All
  but one of the 40 jobs restored in full, so a `too cold` result is
  unlikely on a commit whose own `main` run has saved its cache.

## Contradictions with the work item

1. **Requirement 1 assumes a candidate probably qualifies.** None does, and
   the "leading candidate", `build:cli:dev`, overlaps by 8.6%.
2. **"Could not tell fast runners from slow ones" is too strong.**
   Release-guard's new figure overlaps by only 1.5% and orders the classes
   better than `build:cli:dev`. It fails the bar like the rest.
3. **The fallback to requirement 4's jobs is moot.** 18 warm slow jobs
   appeared within two days, against a limit of ten working days.
4. **The PP-1022 blocker is cleared.** It merged as `d66ee540` at
   2026-12-28T12:28:43Z.
5. **`_grouping_figure` does not exist.** The function is
   `_grouping_seconds` (`speed_calibration.py:152`).
6. **`draft-g3rqsw` is out of date.** It is now PP-1075, which is done and
   found no better classifying measure. The probe-precision follow-up is
   PP-1076, a draft, and both are in the repository. PP-1100 links neither.
7. **PP-1065's "goldens unchanged" criterion cannot hold across stage two**,
   since the goldens print the grouping task. The item allows for this.

## Architecture Insights

- Grouping and placing are separate: the task figure is used once, to find
  classes, and only the probe is used afterwards. That is why the committed
  classes outlive release-guard's compile.
- The committed classes still match job times on the new runs: every
  slow `build:cli:fixture-size` figure is above every fast one. The classes
  are sound; it is the 10% rule that cannot rediscover them from short
  compiles.
- PP-1076 already has the grouping and the calibration experiment in scope,
  with a budget of 40 ubuntu repetitions and a recalibration of its own.

## Options once no candidate qualifies

- **A. Close on the record and hand the figure to PP-1076
  (recommended).** Deliver the seam, the legacy-entry test and the ledger
  record. Leave the constant and the committed entry alone, and run no
  experiment. PP-1076 owns the next calibration and would have to choose
  its grouping anyway.
- **B. Accept `build:cli:fixture-size` and run the experiment.** Follows the
  item, but spends at least 20 repetitions on a result that will probably
  not be written.
- **C. Add a long compile to the calibration experiment only**, for example
  an A/A push from a commit that restores the old five-binary release
  builds. Such a figure separated the classes in `speed-calibration-ubuntu-2`
  (12.1%) and in PP-1022's baseline (282.56 s to 333.6 s, 18%). Pull requests
  pay nothing. It changes requirement 1's candidate rule and requirement 4's
  base commit, and needs a design.
- **D. Change the grouping rule**, for example to group by the gap between
  class medians. This changes PP-1063's method and belongs in PP-1076.

## Code References

- `tasks/shared/ci_timing/speed_calibration.py:44` - the grouping constant
- `tasks/shared/ci_timing/speed_calibration.py:286` - the 10% grouping rule
- `tasks/shared/ci_timing/speed_calibration.py:620` - the entry's fields
- `tasks/shared/ci_timing/calibration_report.py:119` - the report's wording
- `tasks/shared/ci_timing/speed_classes.py:173` - placement by the probe
- `tasks/shared/ci_timing/runner_speed_calibration.toml:10` - today's
  `grouping_task`
- `tasks/measure.py:4354` - docstring naming release-guard
- `tests/integration/release_guard/test_release_guard.py:86` - the canary
  build
- `tests/unit/tasks/test_experiment_ledger.py:238` - the template's columns

## Historical Context

- `meta/measurements/PP-1014-experiment-ledger.md` - "Runner speed
  calibrations" (both ubuntu calibrations), "Classifying measure searches"
  (PP-1075's negative result), and decision 7 of the
  `release-guard-canary-ubuntu` design note
- `meta/work/PP-1022-redesign-or-remove-release-guard.md` - its calibration
  criterion, already ticked and citing PP-1100
- `meta/work/PP-1076-make-the-runner-speed-probe-separate-multi-core-speed.md`
  - the follow-up that may change the grouping
- `meta/reviews/work/draft-pve89h-group-runner-speed-calibration-on-a-compile-heavy-figure-review-1.md`
  - how the 4-and-4 bar was reached

## Related Research

- `meta/research/codebase/2026-12-23-PP-1063-judging-experiment-arms-within-a-runner-speed-class.md`
- `meta/research/codebase/2026-12-26-draft-g3rqsw-classifying-runner-speed-on-what-job-time-depends-on.md`
- `meta/research/codebase/2026-12-25-PP-1022-release-guard-redesign-candidates.md`

## Open Questions

For the user, with options in the item's questions file:

1. Does the bar apply to every warm, placed job gathered, or to any 4 and 4?
   Recommended: every job.
2. If no candidate qualifies, which of options A to D? Recommended: A.
3. Should requirement 4's experiment run at all? Recommended: not under A.

## Appendix: the figures

Latest attempt of each run; seconds. Every checkout includes `d66ee540`.

| Run | Class | single-core | all-core | Cache | `build:cli:dev` | `build:server:dev` | `build:cli:fixture-size` | release-guard | visualiser | deny |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 52378081926/4 | fast | 0.0535 | 0.5892 | warm | 56.22 | 31.74 | 26.7 | 27.57 | 76.32 | 41.75 |
| 52506185380/5 | fast | 0.054 | 0.578 | warm | 68.22 | 38.85 | 33.96 | 34.63 | 73.3 | 48.79 |
| 52395678104/2 | fast | 0.0564 | 0.6117 | warm | 54.21 | 73.61 | 36.9 | 36.21 | 105.0 | 55.83 |
| 52608485948/1 | fast | 0.0569 | 0.6183 | warm | 62.36 | 36.63 | 31.47 | 30.72 | 74.58 | 45.28 |
| 52367808740/1 | fast | 0.0571 | 0.6049 | warm | 66.48 | 38.69 | 34.75 | 34.53 | 78.51 | 48.13 |
| 52524441079/1 | fast | 0.0583 | 0.6335 | warm | 74.85 | 41.7 | 37.39 | 35.85 | 86.12 | 54.36 |
| 52617357164/1 | fast | 0.0645 | 0.7158 | warm | 76.52 | 44.44 | 38.14 | 35.18 | 83.76 | 54.35 |
| 52369219451/1 | fast | 0.0663 | 0.7469 | warm | 60.88 | 34.19 | 29.53 | 29.94 | 78.43 | 45.32 |
| 52629585723/1 | fast | 0.0664 | 0.8177 | warm | 46.3 | 68.38 | 31.14 | 29.45 | 91.03 | 46.26 |
| 52557103142/1 | fast | 0.068 | 0.698 | warm | 51.17 | 76.87 | 33.1 | 33.65 | 88.04 | 47.82 |
| 52582370841/3 | fast | 0.0694 | 0.7886 | warm | 67.35 | 37.94 | 31.91 | 32.14 | 79.05 | 49.21 |
| 52628450609/1 | fast | 0.0694 | 0.8016 | warm | 71.4 | 40.5 | 35.41 | 34.73 | 82.15 | 51.38 |
| 52607869967/1 | fast | 0.0696 | 0.8228 | warm | 67.04 | 38.22 | 31.55 | 29.71 | 76.32 | 48.13 |
| 52616955738/2 | fast | 0.0698 | 0.7289 | warm | 46.93 | 66.18 | 32.58 | 30.56 | 92.63 | 49.43 |
| 52533816980/1 | fast | 0.0699 | 0.7903 | warm | 66.6 | 37.75 | 30.84 | 32.27 | 77.9 | 49.99 |
| 52405734124/2 | fast | 0.0701 | 0.8009 | warm | 76.68 | 43.34 | 38.07 | 37.64 | 88.44 | 53.66 |
| 52594654357/1 | fast | 0.0702 | 0.7908 | warm | 66.9 | 38.2 | 32.44 | 29.66 | 77.53 | 49.02 |
| 52594299397/1 | fast | 0.0704 | 0.7285 | warm | 59.66 | 33.22 | 29.76 | 27.44 | 76.39 | 43.64 |
| 52377726904/3 | fast | 0.0708 | 0.7405 | warm | 61.75 | 34.55 | 30.97 | 30.07 | 76.98 | 45.57 |
| 52295065038/3 | fast | 0.0743 | 0.7559 | cold | 60.83 | 34.02 | 31.06 | 30.13 | 76.48 | 44.21 |
| 52356925128/2 | between | 0.0862 | 0.961 | warm | 93.4 | 51.57 | 43.69 | 44.0 | 103.51 | 67.71 |
| 52500706311/1 | slow | 0.0884 | 1.1325 | warm | 79.4 | 44.99 | 39.64 | 38.87 | 85.92 | 58.18 |
| 52604937610/2 | slow | 0.0898 | 1.0356 | warm | 90.95 | 51.42 | 43.7 | 42.28 | 99.53 | 66.22 |
| 52541146360/1 | slow | 0.0901 | 1.1267 | warm | 79.48 | 45.26 | 39.52 | 39.05 | 87.21 | 59.55 |
| 52624905378/1 | slow | 0.0903 | 1.0375 | warm | 70.12 | 103.7 | 47.8 | 44.17 | 122.34 | 77.58 |
| 52631415021/1 | slow | 0.0905 | 1.0236 | warm | 88.14 | 49.82 | 40.25 | 38.3 | 95.93 | 63.05 |
| 52395031255/1 | slow | 0.0907 | 1.0506 | warm | 87.76 | 48.77 | 40.38 | 41.41 | 95.47 | 65.87 |
| 52505697574/1 | slow | 0.091 | 1.0215 | warm | 74.47 | 106.97 | 49.51 | 46.08 | 128.16 | 74.29 |
| 52413245303/1 | slow | 0.0917 | 1.0123 | warm | 98.63 | 54.63 | 46.22 | 44.22 | 99.18 | 73.44 |
| 52575643413/2 | slow | 0.0924 | 1.0137 | warm | 92.51 | 52.55 | 44.84 | 41.65 | 101.29 | 66.97 |
| 52578315468/1 | slow | 0.0926 | 1.0883 | warm | 86.92 | 47.64 | 42.16 | 37.08 | 95.01 | 64.67 |
| 52402240065/1 | slow | 0.0927 | 1.0348 | warm | 91.04 | 50.21 | 43.89 | 40.72 | 106.17 | 65.57 |
| 52601969402/1 | slow | 0.0927 | 1.1501 | warm | 87.81 | 49.57 | 44.16 | 42.27 | 90.3 | 63.21 |
| 52352662113/1 | slow | 0.0929 | 1.0296 | warm | 88.68 | 49.36 | 43.81 | 41.03 | 96.22 | 64.93 |
| 52357375576/4 | slow | 0.0929 | 1.1545 | warm | 83.48 | 46.83 | 42.28 | 41.55 | 88.54 | 61.14 |
| 52539274800/1 | slow | 0.0931 | 1.0335 | warm | 89.69 | 49.19 | 43.96 | 42.8 | 96.75 | 68.74 |
| 52637549539/1 | slow | 0.0935 | 1.0494 | warm | 71.71 | 104.53 | 46.96 | 44.43 | 120.41 | 74.48 |
| 52525692518/1 | slow | 0.1041 | 1.1877 | warm | 82.07 | 46.62 | 39.47 | 38.58 | 88.89 | 59.19 |
| 52616139647/2 | slow | 0.105 | 1.4671 | warm | 92.82 | 52.77 | 46.8 | 45.01 | 108.31 | 65.06 |
| 52584867065/1 | beyond | 0.1091 | 1.4012 | warm | 67.29 | 100.96 | 44.13 | 41.64 | 117.1 | 68.21 |
