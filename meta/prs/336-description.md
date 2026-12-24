---
type: "pr-description"
id: "336"
title: "[PP-1063] Judge experiment arms within each runner speed class and top up the thinnest"
date: "2026-12-24T13:48:09+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "work-item:PP-1063"
parent: "work-item:PP-1063"
relates_to: ["work-item:PP-1014", "work-item:PP-1017", "work-item:PP-1065", "work-item:PP-1068"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/336"
pr_number: 336
tags: ["build-system", "ci", "measurement", "experiments"]
revision: "c44b791733bec355b41521acc30343b28bd6952c"
repository: "accelerator"
last_updated: "2026-12-24T15:30:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1063] Judge experiment arms within each runner speed class and top up the thinnest

## Summary

**This is the third PR for PP-1063, after #332 (phases 1 to 4) and #334
(the three-part probe).** It records the second ubuntu calibration, which
**holds** on the single-core part. It then builds what a holding
calibration unlocks: `measure:compare-ci` judges the arms within each
runner speed class, with the old pooled rule kept behind
`--pooled-stratum` for PP-1017, and `ci-experiment:push` tops up the speed
class an experiment is thinnest in. A 2 s regression floor, which the user
chose after an A/A pair was rejected on two small tasks, comes with it.
**PP-1063 stays in progress after this PR merges:** the macOS probe check
is deferred, and the live top-up check waits until this is on `main`.

## Changes

### The second ubuntu calibration holds (ledger, calibration file)

- `speed-calibration-ubuntu-2` ran 10 repetitions per arm of
  `test-integration` on `ubuntu-latest`, A/A on `9435838d` (the merge of
  #334), in runs 51554964779 and 51554964640. All 20 were warm, and every
  probe line carried the pinned checksum `cd057ad050d3ab64`.
- The release guard split the repetitions into a fast group (15) and a
  slow group (5). **Single-core is the only part whose gap between the
  groups is more than twice its guard band** (1.57 times; band 0.0045 s).
  All-core fails as it did the first time, because fixed-length stalls
  widen its guard band. Memory fails because its figures overlap.
- `tasks/shared/ci_timing/runner_speed_calibration.toml` gets the ubuntu
  entry: `fast` 0.0474 to 0.083 s and `slow` 0.0881 to 0.1087 s, each the
  observed span widened by the guard band. `test_committed_calibration.py`
  holds the committed file to the pinned checksum, the widened spans, and
  classes ordered fastest first whose spans do not meet.
- Probe steps took 8 to 16 s, within the 20 s ubuntu budget.

### Judging within speed classes (`measure:compare-ci`)

- **The stratum and the left-out reasons now live in their own modules**
  (`stratum.py`, `left_out.py`). The figure gatherers are public in
  `figure_gathering.py`.
- **Placement** (`speed_classes.py`) compares a job's classifying figure
  with each class span in exact arithmetic. A job can be:
  - placed in a class;
  - left out as unclassified, when it falls between the spans;
  - left out as beyond the spans, or calibrated on another probe; these
    two ask for recalibration;
  - left out as not calibrated, when its runner label is not the
    calibrated one;
  - left out as speed not reported, keeping the record's reason.

  A stratum with no calibration places every job in one class, and says
  so.
- **Each class is judged on its own** (`comparison.py`). The overall
  verdict rejects first, then needs at least one judged class. A class
  with fewer than 5 runs per arm is reported too thin, still with its
  spreads.
- **The guards read the whole stratum.** A failed task in any admitted
  job rejects, including one left out for its speed. The test-count guard
  compares against the lowest baseline count in the stratum.
- **The comparison document is at version 2**, with a per-class judgement.
  `fixtures/ci-timing/comparison-example.json` and the compare-ci goldens
  are regenerated, and a calibrated ubuntu golden is added.
- **`--pooled-stratum` runs the pre-speed-class rule unchanged**
  (`comparison_pooled.py`), for PP-1017's experiment only. It reads no
  calibration, and it marks its report, verdict and document as pooled.
  The pooled goldens reproduce the version 1 texts with the pooled warning
  added.
- **A 2 s floor on per-class time regressions (D76).** Per class, a task
  regresses only when its median rose by more than 5% **and** by more than
  2 s. A job regresses only when its median passes the baseline maximum by
  more than 2 s. Crate counts and the critical path keep their rules, and
  `--pooled-stratum` has no floor.
  - Why: without the floor, `speed-calibration-ubuntu-2`'s A/A pair was
    rejected in its fast class on `deps:install:python` (+0.18 s) and
    `test:integration:hooks` (+1.28 s).
  - With the floor, that pair is within noise. Pooled, it is still
    rejected on 8 task figures, among them the release guard (870.7 s
    against 949.5 s). That gap is the draw this item exists to remove.
  - PP-1014's decision-rule bullet is updated to match.

### Topping up a thin class (`ci-experiment:push`)

- `Stratum.of_runner_os` names the stratum an experiment's OS label draws
  from, and refuses a label that names no known OS.
- **`speed_class_counts.py` counts each arm's landed repetitions per class
  in each stratum.**
  - In each stratum, it tops up the class with the smallest summed
    shortfall, the faster class on a tie.
  - An arm pushes its largest shortfall across strata, up to its room
    under a cap of 3 times the target.
  - A repetition that ran in two strata takes one place under the cap.
- **`speed_records.py` reads a settled run's repetition jobs** from the
  saved copy, and fetches only a run that has none. Every request goes
  through the reserving transport. A failed read is transient when GitHub
  did not answer, and needs a change otherwise.
- **`top_up.py` chooses the target policy once per push step:**
  - `LandedCountTarget`, for an A/A experiment, counts landed repetitions
    as before and prints that it is doing so;
  - `SpeedClassTarget` is used otherwise.
- **When the named arms have nothing to push**, push reports one of:
  the target met, another arm that can push, or the cap reached with each
  class's counts. It exits 0 in each case.
- **Two refusals stop pushing:**
  - `RepetitionsCannotBePlacedError`, when an arm has at least the target
    of landed repetitions in a stratum and none was placed. It names the
    commonest reason and its remedy. For a log with no runner speed line,
    the remedy now names the slug's age first: finish from a workspace at
    the slug's base, or start a new slug. "Fix the probe" is kept for a
    probe that did not measure.
  - `RepetitionsNotLandingError`, after an arm's last 3 attempts in one
    invocation landed nothing.
- Push waits for every unsettled attempt before working out a push, on
  every OS. Alternation picks the arm with the larger push.

### Review response (`meta/reviews/prs/336-review-1.md`)

- **A critical path is never judged across speed classes silently
  (D77).** Each job on a `macos` path is placed by its own stratum's
  classification, so its ubuntu jobs by the ubuntu entry. A path through
  an unplaced job, a job that reports no OS, or two classes of one stratum
  is left out for that run. A class whose paths' ubuntu jobs fall in
  different ubuntu classes between the arms leaves all its paths out,
  under the new reason `PATH_CROSSES_ANOTHER_STRATUMS_SPEED_CLASSES`.
- **An uncalibrated stratum says so (D78).** It is still judged as one
  class, with the 2 s floor, since the floor answers small-task noise,
  which does not depend on calibration. The document gains
  `stratum_uncalibrated`, validated against the judgement, and the report
  ends its class line and verdict line with `uncalibrated: judged as one
  class of unmeasured speed`. `pooled_across_speed_classes` stays false.
- **The top-up refuses sooner and raises the cap correctly.**
  - `RepetitionsCannotBePlacedError` now counts the repetitions landed
    since the last placed one, and a repetition with no job on the
    stratum's OS is unplaced under a reason of its own (D79).
  - The raised target is the largest any short arm needs (D80).
  - A per-class target below compare-ci's 5 runs per arm is warned of,
    from `MINIMUM_RUNS_PER_ARM` (D81).
- **Smaller fixes.**
  - A class with no run of the figure under test leaves its placed jobs
    out under a named reason, instead of dropping them.
  - One label-to-OS rule (`runner_os.py`) serves records and strata.
  - The calibration loader refuses classes not fastest first, or whose
    spans meet or are inverted.
  - Push's stop messages give copyable commands. "Raise the cap" now says
    it raises `--repetitions`. A refusal whose remedy starts a new slug no
    longer says to re-run the same one.
  - The per-class report states the 2 s floor.
  - The README lists every remedy, and the docs now cover the A/A target
    line, the critical path's rule and a macOS calibration.
- **New tests** pin the floor at exactly 2 s and just over it, for tasks
  and jobs. They also pin the summed shortfall against the largest, a
  target met in only one stratum, a figure between a second and third
  class, and an unreadable speed copy.
- **Deferred to PP-1065**: the left-out list's spliced sinks, the shared
  admission preamble, the A/A decision made twice, a speed class as a
  bare `str`, test-only accessors, richer left-out and run listings, a
  thin-class advisory, the per-invocation landing count, and a job whose
  speed lacks the classifying part.
- **PP-1068** is new. It owns sizing the probe for Intel macOS runners.

### Docs and meta

- `tasks/README.md` documents judging within classes, the pooled
  exception, the floor and the top-up.
- The plan gains Phase 6 and 7 notes, decisions D48 to D76, and the
  validation report.
  `meta/validations/2026-12-23-PP-1063-…-validation.md` gives the
  result **partial**, for the live checks listed below.
- The PP-1063 work item ticks the criteria that hold. The rest carry
  notes on what is missing.
- PP-1063, PP-1014 and PP-1065 are pushed to Linear, and the sync state
  is committed. PP-1068 is pushed too. PP-1065's additions from this
  review were not pushed, because the Linear token command timed out
  twice.

## Context

- Work item: `meta/work/PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class.md`
- Plan: `meta/plans/2026-12-23-PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class.md`
  (Phases 5 to 7; D76 is the floor)
- Ledger: `meta/measurements/PP-1014-experiment-ledger.md`,
  `speed-calibration-ubuntu-2: holds`
- Earlier PRs: #332 and #334

## Testing

- [x] Bare `mise run` exits 0.
- [x] `mise run build-system:check` passes.
- [x] `mise run measure:check-ci-accuracy -- --offline` passes all 140
      figures. An online run first saved copies of the 27 reference runs.
- [x] Offline comparisons from saved copies:
  - `speed-calibration-ubuntu-2` is within noise per class, and rejected
    when pooled. After the review changes it is unchanged: fast 9 and 6
    runs, within noise; slow 1 and 4, too thin;
  - E1 leaves every job out as speed not reported, and with
    `--pooled-stratum` it is rejected as recorded. After the review
    changes, it still gives too few runs, and it is still rejected when
    pooled;
  - two `main` runs print each side's runs per class.
- [x] On `main` runs 51522550007 and 51498542558, both after #334:
  - every one of the 23 probed jobs logs one probe line with the pinned
    checksum;
  - every job reads as reported, with the probe step out of its execution
    time;
  - both runs qualify.
- [x] `ci-experiment:push --dry-run` on `speed-calibration-ubuntu-2`
      prints the A/A line and pushes nothing. On E1's copies, it refuses
      with `RepetitionsCannotBePlacedError`.
- [ ] **Deferred:** the macOS probe check on 3-CPU runners. Hosted macOS
      runners are scarce, and E1's `e1-release-guard-macos-2` is already
      landing probe-bearing macOS repetitions. The ledger records the
      deferral.
- [ ] **After merge:** a live top-up push for a new experiment's thin
      class pushes the expected arm and count, and its request counts stay
      within the hourly limit.

## Notes for Reviewers

- **PP-1063 stays in progress.** It closes after the macOS probe check
  and the live top-up check.
- **`macos-15-intel` is over budget, and that is accepted for now.** On
  `main`, the one `macos-15-intel` job (`Smoke vendored runtime
  (darwin-x64, macos-15-intel)`) takes 55 to 64 s in its probe step. That
  is over the 15 s macOS budget and near the probe's 60 s deadline.
  `macos-latest` takes 9 to 13 s. The user accepted the miss, since
  nothing depends on Intel readings today. PP-1068 owns sizing the
  workload for Intel without changing the ubuntu calibration's workload
  or checksum.
- **Some ubuntu jobs are left out.** `Run E2E tests (ubuntu-latest)` runs
  on `ubuntu-24.04`, and the arm smoke job on `ubuntu-24.04-arm`. Only
  `ubuntu-latest` is calibrated, so both are left out as not calibrated.
- **The floor is not named everywhere.** The document's regression kinds
  do not mention it. The hand-built `comparison-example.json` shows a
  +0.52 s task regression that the floor would not flag now. D76 records
  this as the floor's cost.
- **The work item has gaps, noted in place.** Some fixtures approximate
  E1's medians rather than reproduce them. One placement clause, that
  another runner label asks for recalibration, differs from the built
  behaviour: that case suggests a new slug instead, as the README says.
