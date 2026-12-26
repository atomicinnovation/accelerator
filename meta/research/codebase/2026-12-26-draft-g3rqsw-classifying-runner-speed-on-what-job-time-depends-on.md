---
type: "codebase-research"
id: "2026-12-26-draft-g3rqsw-classifying-runner-speed-on-what-job-time-depends-on"
title: "How runner speed classes are calibrated, placed and judged, and whether a classifying measure from today's record can stop E1's false rejection"
date: "2026-12-26T18:31:32+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "draft-g3rqsw"
parent: "work-item:draft-g3rqsw"
relates_to: ["codebase-research:2026-12-23-PP-1063-judging-experiment-arms-within-a-runner-speed-class"]
topic: "How runner speed classes are calibrated, placed and judged, and whether a classifying measure from today's record can stop E1's false rejection"
tags: ["research", "codebase", "build-system", "ci", "measurement", "experiments", "ci-timing", "speed-classes"]
revision: "c2c9b54b082483b0f25166efc82380e926fa6005"
repository: "accelerator"
last_updated: "2026-12-26T18:45:00+00:00"
last_updated_note: "Added follow-up research on grouping candidates and per-run placement, and the expected output"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# How runner speed classes are calibrated, placed and judged, and whether a classifying measure from today's record can stop E1's false rejection

**Date**: 2026-12-26T18:31:32+00:00
**Author**: Toby Clemson
**Git Commit**: c2c9b54b082483b0f25166efc82380e926fa6005 (parent 207f733a)
**Branch**: none (jj workspace `speed-classes`)
**Repository**: accelerator

## Research Question

For work item draft-g3rqsw: how `measure:calibrate-speed` and the
calibration file choose the classifying part, compute guard bands and
separation, and place jobs; what each record holds per probe part; how
`measure:compare-ci` uses the classification; where the saved copies of
the E1 and calibration runs live, so candidate classifying measures can be
judged offline with no GitHub request; and what the item's candidate
measures need. The candidates were then judged offline against the
item's selection criteria.

## Summary

- **Calibration** (`tasks/shared/ci_timing/speed_calibration.py`) groups
  the warm repetitions by their `test:integration:release-guard` time,
  splitting wherever the next figure is more than 10% above the one
  before. For each probe part it takes a **guard band** (the widest
  highest-less-lowest spread of any warm repetition), builds each
  group's **observed span** of that part's figures, and the part
  **separates** when the groups keep the release-guard order and every
  adjacent gap exceeds twice the band. The classifying part is the
  separating part with the largest narrowest gap/band multiple, ties to
  probe-part order. A class span is the observed span widened by the band
  on both sides. One group observed classifies on all-core.
- **The file** (`calibration_file.py`, `strict_toml.py`) holds
  `format_version = 1` and one `[[stratum]]` table naming exactly one
  `classifying_part` and one `guard_band_seconds`, with
  `[[stratum.class]]` spans. Any other `format_version` makes the whole
  file **refused** (`UnreadableCalibrationFileError`), not read as
  uncalibrated.
- **Placement** (`speed_classes.py`) reads one figure (the classifying
  part's `figure_seconds`) and returns `Placed` or a left-out reason
  (speed not reported, another probe, runner label not calibrated,
  between classes, beyond every class); a stratum with no entry is judged
  as one class, `every runner (uncalibrated)`.
- **Comparison** (`comparison.py`) judges each class alone with the 5%
  / 2 s rule and at least 5 runs per arm; the overall verdict is rejected
  if any judged class is.
- **Records** keep, per job and per probe part, `figure_seconds` (the
  `median_low` of 5 timed repeats, so itself one of the repeats),
  `lowest_seconds` and `highest_seconds`. Nothing else about the repeats
  is kept.
- **Saved copies**: `e1-release-guard-ubuntu-2` (15 runs, 13 that ran
  repetitions) and `e1-release-guard-ubuntu-without-lane` (9 runs) are
  saved under the `e1-ubuntu-2` workspace's `.accelerator-measure/ci/`.
  **No workspace holds copies of `speed-calibration-ubuntu-2`**, but the
  ledger entry tabulates every one of its 20 repetitions' figure, lowest
  and highest for all three parts, with release-guard time and warmth:
  exactly the inputs calibration reads, so the calibration criteria can
  be judged from it. Only the A/A comparison of that experiment's task
  times needs the copies, which would have to be re-fetched.
- **Offline evaluation (key finding)**: no candidate measure qualifies.
  Every candidate that calibrates places the same 15 + 15 E1 runs in the
  fast class as single-core does today, and the fast class still names
  `build:server:dev` and `build:cli:fixture-size`. The cause is
  structural: a class covers its whole calibration group's observed
  range, and the fast group's all-core figures run from 0.581 s to
  0.9858 s, while every E1 fast run, baseline 0.5737–0.9424 s and
  candidate 0.5782–0.7975 s, lies inside it. A classifying measure
  chooses where the class boundaries fall between groups, not how wide a
  group is. A narrower class needs a finer grouping, more calibration
  repetitions per class, or more figures in the record. Each of these is
  outside the item's candidate set, and so falls to the negative path's
  follow-up.

## Detailed Findings

### Calibration: groups, guard bands, separation, the classifying part

- Inputs per repetition: `UsableRepetition`
  (`speed_calibration.py:86`) holds the run, job, number, arm,
  coldness, `grouping_seconds` (release-guard's `Finished in`), runner
  labels, one `PartReading` per part (`:75`, `figure`, `lowest`,
  `highest`, and `spread = highest - lowest`), and the probe step's time.
- Selection: the first 40 considered repetitions (`MAXIMUM_CALIBRATION_REPETITIONS`),
  by number, then baseline before candidate. At least 20 must be warm
  (`MINIMUM_WARM_REPETITIONS`), or the result is too few warm yet or too
  cold (`calibrate`, `:594`). Warm means rust-cache reported, restored and
  fully matched (`_coldness`).
- Grouping: `speed_groups` (`:286`) sorts warm repetitions by release-guard
  time and starts a new group when the gap exceeds 10% of the previous
  figure (`SPEED_GROUP_GAP`). The probe plays no part in grouping.
- Guard band: `guard_band` (`:299`) is the maximum `spread` over warm
  repetitions, per part. This is the quantity one stalled repeat inflates.
- Separation: `part_separation` (`:358`) orders the groups by their
  observed spans on the part and computes each adjacent gap
  (`_adjacent_gap`, `:351`); `Separated.multiple` is `gap / band`, and
  `PartSeparation.separates` (`:332`) needs the order to match the
  release-guard order and every multiple above `SEPARATION_IN_GUARD_BANDS`
  (2), or any positive gap when the band is 0.
- Choice: `_judged` (`:563`) tries every part present; if none separates
  the result is `Fails`. Otherwise the part with the largest narrowest
  multiple wins, ties to `ProbePart` order (all-core, single-core,
  memory), and `_why` (`:540`) words the reason. One group observed uses
  `ONE_GROUP_CLASSIFYING_PART` (all-core, `:50`).
- Classes: `_classes` (`:395`) names them `one group`, or `fast`,
  `middle n`, `slow`, and sets `class_span = observed.widened_by(band)`.
- Entry: `entry_of` (`:620`) writes an entry only for holds, or for one
  group observed outside macOS; macOS one-group is never written.
- Report: `calibration_report.py` prints every repetition, each part's
  band and gaps as "n.nn guard bands" (`_gap`, `:162`), and the result.
  Goldens: `tests/unit/tasks/fixtures/ci-timing/calibration-report-golden/`
  (`holds.txt`, `fails.txt`, `one-group-observed.txt`, `too-cold.txt`,
  `too-few-warm-yet.txt`).

### The calibration file

- `calibration_file.py`: `CALIBRATION_FORMAT_VERSION = 1` (`:26`);
  `_STRATUM_KEYS` (`:32`) fixes one `classifying_part`, one
  `why_this_part` and one `guard_band_seconds` per stratum;
  `CalibrationEntry` (`:83`) mirrors them. `_refuse_unordered_classes`
  (`:157`) requires classes fastest first with spans apart, on the one
  classifying figure.
- `load_calibration_file` (`:218`) returns an empty file when absent,
  refuses non-TOML, unknown keys, a repeated stratum, and **any
  `format_version` other than 1**, saying a file of another version is
  "regenerated, never upgraded". So today an old-version file fails every
  comparison with exit 1; the item instead wants an old-version stratum
  read as uncalibrated, with recalibration asked for.
- `write_calibration_entry` (`:281`) replaces one stratum's table in
  place with tomlkit, creating a fresh `format_version = 1` document when
  the file is empty.
- `strict_toml.py`'s `StrictTable` gives typed reads (`decimal`,
  `member`, `tables`) and refusals naming the path and location.
- `runner_speed_calibration.toml` (sha256 `f2f1c4db…46ad2`): ubuntu on
  `ubuntu-latest`, probe checksum `cd057ad050d3ab64`, holds,
  `single-core`, band `0.0045`, experiment `speed-calibration-ubuntu-2`,
  runs `51554964779/1` and `51554964640/1`; fast observed
  0.0519–0.0785 (class 0.0474–0.083), slow 0.0926–0.1042 (class
  0.0881–0.1087).

### Placement

- `classification_for` (`speed_classes.py:239`) gives
  `CalibratedClassification` (`:143`) for a stratum with an entry, else
  `UncalibratedClassification` (`:224`), which places every job that
  reports a speed in `every runner (uncalibrated)`.
- `CalibratedClassification.place` checks, in order, that speed is
  reported, that the checksum matches `PINNED_CHECKSUM`, and that the
  runner label matches; then `_placed_by_figure` (`:173`) reads the one
  classifying part's `figure_seconds` and finds its class span, or reports
  `UNCLASSIFIED` (between two spans) or `BEYOND_CLASS_SPANS`.
- `SpeedLeftOutReason` (`:31`) is a closed StrEnum, and the `NotPlaceable`
  model (`:72`) records one `classifying_part` and one
  `classifying_figure_seconds`. A multi-figure measure needs a new reason
  (placing figures disagree), and `NotPlaceable` needs to carry every
  placing figure.
  `sets_recalibration_needed` (`:44`) is true for another probe and for
  beyond the spans.
- `CalibrationSource` (`:101`), serialised into the comparison document,
  names one `classifying_part`. The comparison document is schema
  version 2, so changing it means a schema bump or a compatible field.

### How `measure:compare-ci` uses the classification

- `compare_ci` (`tasks/measure.py:4168`) loads
  `RUNNER_SPEED_CALIBRATION_FILE` and passes
  `partial(classification_for, calibration_file=…)` into `compare_arms`
  (`comparison.py:815`). `--pooled-stratum` bypasses classes
  (`comparison_pooled.py`).
- `_SpeedPlacement` (`comparison.py:549`) places every admitted job,
  records left-out jobs with their `SpeedLeftOut`, and derives
  `recalibration_needed` (`:659`) from the left-out reasons alone (critical
  path entries excluded). A stale entry has no left-out reason to raise
  it, so it needs its own path into that flag.
- Each class is judged by `_judge_class` (`:721`): too thin under 5 runs
  per arm (`MINIMUM_RUNS_PER_ARM`, `:68`); task figures regress when the
  candidate median exceeds both 1.05 × and +2 s of the baseline median,
  and the job figure when it exceeds the baseline maximum + 2 s
  (`_rise_limit`, `:342`). `overall_verdict` (`:791`) rejects on any
  rejected judged class, the test-count guard, or a failing candidate
  task.
- `--offline --copies <root>` reads a preserved copies root that is never
  written to (`_copy_source`, `measure.py:4038`; `CopySource`), and prints
  the API request count on stderr. Reproducing
  `e1-release-guard-ubuntu-2`'s judgement this way gives the ledger's
  verdicts exactly (fast 15/15 rejected, slow 11/8 within noise, baseline
  rep 25 left out beyond the slow span), in about 6 s.
- `measure:calibrate-speed --offline` (`measure.py:4321`) still resolves
  the slug's attempts through jj (`offline_calibration_runs`) and needs
  `--run`. The record it reads comes from the run copies, which are absent
  for `speed-calibration-ubuntu-2`.

### What a record holds per probe part

- `ProbePartFigure` (`record.py:238`): `part`, `figure_seconds`,
  `lowest_seconds`, `highest_seconds`; `RunnerSpeed.parts` (`:245`)
  holds the three parts; failures are `ProbeDidNotMeasure` or
  `NotReported`.
- The probe (`tasks/shared/runner_speed_probe.py`) times `REPEATS = 5`
  repeats after one warm-up, and its figure is `statistics.median_low`
  (`:199`), so the figure is the third-fastest repeat. figure − lowest
  spans the two fastest repeats, and highest − figure the two slowest. A
  single stall moves only `highest`. The second- and fourth-fastest
  repeats, and any count of stalls, are not recorded.
- Example (`e1-release-guard-ubuntu-2 / candidate / ubuntu-latest / rep
  27`): all-core 0.605 (0.5974, 0.6282), single-core 0.0557 (0.0551,
  0.056), memory 0.0748 (0.0731, 0.0791).

### Where the saved copies live

Layout: `<root>/<run_id>/attempt-<n>/` holding `copy.json` (manifest),
`attempt.json`, `jobs/page-1.json`, `logs/attempt-1.zip`, `workflow/<sha>.yml`
and `record.json` (schema 2). No index maps runs to experiments. The
ledger's "Run IDs per arm" does that, and so does `attempt.json`'s
`head_branch` (`ci-experiment/<slug>/<arm>/<attempt>`).

- `workspaces/e1-ubuntu-2/.accelerator-measure/ci/` (24 copies, all with
  `record.json`):
  - `e1-release-guard-ubuntu-2`: baseline 51798493221, 51849294360,
    51869748986, 51872390660, 51951449280, 51952797404, 51958793032,
    51963239081; candidate 51798492921, 51849294380, 51869748630,
    51958792800, 51963238524 (27 and 23 landed repetitions); plus the two
    gate-refused runs 51814576938 and 51814577268, which ran no
    repetition.
  - `e1-release-guard-ubuntu-without-lane`: baseline 51953929800,
    51956412530, 51964984038, 51968102467; candidate 51953929812,
    51956413199, 51964984190, 51968102841, 51984519499 (16 and 21).
- `workspaces/pp-1043/.accelerator-measure/ci/` (15 copies):
  `e1-release-guard-ubuntu` (4, two without `record.json`),
  `e1-release-guard-macos` (10), `e1-release-guard-macos-2` (1, run
  51545654294).
- **Not saved in either workspace**: `speed-calibration-ubuntu-1` and
  `-2`, and `e1-release-guard-macos-3` to `-5`. The
  `e1-macos-3` workspace was not inspected. The ledger
  (`workspaces/pp-1043/meta/measurements/PP-1014-experiment-ledger.md`,
  "speed-calibration-ubuntu-2: holds") tabulates all 20 repetitions'
  three parts as figure (lowest, highest), release-guard time and warmth,
  and is the offline source for the calibration side. GitHub's 90-day log
  retention puts the re-fetch deadline for the calibration runs (2026-12-24)
  at about 2027-03-24.

### What the candidate measures need

- **Stall-robust all-core band**: a new band rule beside `guard_band`,
  computed from data the record holds: largest figure − lowest, median
  spread, or trimmed widest spread. The calibration file must name the
  rule, so the entry gains a field and `format_version` rises.
- **All-core and single-core together**: `CalibrationEntry` and the file
  must hold several placing figures, each with its band and class spans.
  Classes stay ordered on every figure. `NotPlaceable` and
  `SpeedLeftOutReason` gain placing figures disagree, `CalibrationSource`
  names the measure, and the comparison document's schema changes with
  it.
- **Old-version entries**: `load_calibration_file` must read an
  old-version file's strata as stale (uncalibrated) rather than refuse
  it, and `_SpeedPlacement.recalibration_needed` must become true for a
  stale stratum.
- **Report**: `calibration_report.py` must give every placing figure's
  band and each adjacent gap as a multiple of twice the band, and the
  goldens change.

### Offline evaluation against the item's selection criteria

Method: the appendix script reads the ledger table for
`speed-calibration-ubuntu-2` and the `e1-ubuntu-2` workspace's copies,
builds each candidate's classes with the calibration's own grouping, and
runs the repository's `compare_arms` with a candidate classification.
Multi-figure candidates place a job only when every placing figure agrees.
It made no request. As a check, it reproduces today's classification (K0)
and the ledger's E1 verdicts exactly. `e1-release-guard-ubuntu-without-lane` was
**not** judged, as it is held out.

Calibration: groups of 15 (fast) and 5 (slow). All-core gap 0.0545 s;
single-core gap 0.0141 s. Largest figure − lowest: all-core 0.0263 s
(candidate rep 4), single-core 0.0013 s.

| candidate | bands (s) | holds | band ≥ largest figure−lowest | narrowest gap ÷ 2·band | E1 judged runs (b/c) | pre-lane task named | +10% `build:server:dev` rejected in every judged class | smallest rise named everywhere |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| K0 single-core, widest spread (in force) | 0.0045 | yes | yes | 1.567 | 26/27, 23/23 | yes (fast) | yes | 10% |
| K1 all-core, largest figure−lowest | 0.0263 | yes | yes | 1.036 | 26/27, 23/23 | yes (fast) | yes | 9% |
| K2 all-core, median spread | 0.0247 | yes | **no** | 1.103 | 26/27, 23/23 | yes (fast) | yes | 9% |
| K3 all-core, trimmed widest spread | 0.2996 | **no** | yes | 0.091 | not judged | — | — | — |
| K4 all-core, median spread floored at largest figure−lowest | 0.0263 | yes | yes | 1.036 | 26/27, 23/23 | yes (fast) | yes | 9% |
| K5 all-core + single-core, largest figure−lowest | 0.0263, 0.0013 | yes | yes | 1.036, 5.423 | 15/27, 15/23 (slow too thin) | yes (fast) | yes | 1% |
| K6 all-core + single-core, median floored | 0.0263, 0.0013 | yes | yes | 1.036, 5.423 | 15/27, 15/23 | yes (fast) | yes | 1% |
| K7 all-core + single-core, widest spread | 0.3116, 0.0045 | **no** | yes | 0.087 | not judged | — | — | — |

Every candidate that holds names `build:server:dev` and
`build:cli:fixture-size` in the fast class, on both the job figure and the
release-guard figure. That fails the E1 selection criterion. K5 and K6
also fall below the 80% coverage floor. The A/A selection criterion
(`speed-calibration-ubuntu-2`'s arms judged) could not be evaluated
offline, because no copy of those runs is saved. It cannot change the
outcome, as every candidate already fails the E1 criterion. **Outcome: no
candidate qualifies, so the negative path (Requirement 5) applies.**

Why: under K1 the fast class span is 0.5547–1.0121 s. The E1 fast-class
runs' all-core figures, baseline 0.5737–0.9424 s (median 0.7328 s) and
candidate 0.5782–0.7975 s (median 0.7847 s), all lie inside it, so
classing on all-core places exactly the runs single-core places. The 7%
multi-core gap between the arms sits inside one calibration group, whose
own all-core figures span 0.581 to 0.9858 s, a factor of 1.7.

## Code References

- `tasks/shared/ci_timing/speed_calibration.py:286` - `speed_groups`, release-guard 10% grouping
- `tasks/shared/ci_timing/speed_calibration.py:299` - `guard_band`, widest spread
- `tasks/shared/ci_timing/speed_calibration.py:332` - `separates`, more than twice the band
- `tasks/shared/ci_timing/speed_calibration.py:563` - `_judged`, choosing the classifying part
- `tasks/shared/ci_timing/speed_calibration.py:620` - `entry_of`
- `tasks/shared/ci_timing/calibration_file.py:26` - `CALIBRATION_FORMAT_VERSION`
- `tasks/shared/ci_timing/calibration_file.py:218` - `load_calibration_file`, refuses other versions
- `tasks/shared/ci_timing/calibration_file.py:281` - `write_calibration_entry`
- `tasks/shared/ci_timing/speed_classes.py:173` - `_placed_by_figure`, one-figure placement
- `tasks/shared/ci_timing/speed_classes.py:239` - `classification_for`
- `tasks/shared/ci_timing/comparison.py:659` - `recalibration_needed`
- `tasks/shared/ci_timing/comparison.py:815` - `compare_arms`
- `tasks/shared/ci_timing/record.py:238` - `ProbePartFigure`
- `tasks/shared/runner_speed_probe.py:199` - `median_low` figure
- `tasks/measure.py:4168`, `:4321` - `compare_ci`, `calibrate_speed`
- `tests/unit/tasks/shared/ci_timing/test_speed_calibration.py`, `test_speed_classes.py`, `test_calibration_file.py`, `test_comparison.py`; `tests/unit/tasks/test_calibrate_speed_task.py`; `tests/unit/tasks/shared/ci_timing/calibration_doubles.py` (`part_figure` gives symmetric lowest/highest)

## Architecture Insights

- The classes are calibration groups, and the groups come from
  release-guard time, not the probe. The probe only decides which part
  can tell the groups apart, and how far a class reaches past its group.
  A classifying measure therefore cannot make a class narrower than its
  group.
- Exact `Fraction` arithmetic and decimal strings throughout make
  candidate results reproducible to the digit.
- The `RunnerSpeedClassification` protocol is the seam: an alternative
  classification can be passed to `compare_arms` without touching the
  comparison, which is how the offline evaluation ran.

## Historical Context

- `meta/research/codebase/2026-12-23-PP-1063-judging-experiment-arms-within-a-runner-speed-class.md`
  and `meta/plans/2026-12-23-PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class.md`:
  the design of the probe, the grouping and the classifying part.
- PP-1043's ledger entries (on PP-1043's branch, read here from the
  `pp-1043` workspace): `speed-calibration-ubuntu-1` failed on all-core
  alone, `speed-calibration-ubuntu-2` held on single-core, and the stall
  notes show the all-core band set by a single 0.29 s outlier, with five
  more repetitions 0.18–0.27 s high.

## Related Research

- `meta/research/codebase/2026-12-23-PP-1063-judging-experiment-arms-within-a-runner-speed-class.md`

## Open Questions

- For the follow-up: would finer classes (a smaller grouping gap, or
  splitting groups on the probe figure itself) keep 5 runs per arm per
  class with affordable calibration sizes? Would a record carrying every
  repeat, or a stall count, make a narrower band defensible?
- Copies of `speed-calibration-ubuntu-2` must be re-fetched before about
  2027-03-24 if any later work needs its task times (the A/A judgement).

## Follow-up Research 2026-12-26T18:45:00+00:00

Plan review asked two more questions: whether a different grouping,
computable from today's record, could qualify, and whether all-core
really places the same E1 runs as single-core.

- **Per-run placement.** K1 and K0 place every E1 run in the same class
  except two baseline runs in the slow region. Rep 24 (all-core 1.4392 s)
  is slow under K0 but beyond the spans under K1. Rep 25 (single-core
  0.1101 s) is the reverse. Fast-class membership is identical, so the
  false rejection is unchanged. The swap in the slow class explains
  K1's 9% smallest rise against K0's 10%.
- **Grouping candidates**, evaluated with the same script:
  - G1, grouped on the all-core figure itself, splitting where the gap
    exceeds twice the 0.0263 s band, gives 5 groups (3, 11, 1, 4, 1). It
    holds. The 11-member class (0.6638–0.8497 s) still holds 9 baseline
    and 11 candidate E1 runs and still names `build:cli:dev`,
    `build:cli:fixture-size` and `build:server:dev`. Only 9/27 and
    11/23 runs lie in judged classes.
  - G2 and G3 use release-guard grouping with a 5% gap, on all-core and
    on single-core. They give groups of 1, 1, 13 and 5, and fail
    separation (multiples 0.464 and 0.111).
- **Why no grouping helps.** The calibration's all-core figures from
  0.6901 to 0.8234 s have no adjacent gap above 0.0526 s. That is twice
  the smallest band the floor admits, so it is the widest gap a class
  boundary needs. The E1 arms' all-core medians (0.7328 and 0.7847 s)
  both lie in this run of figures. So any classification whose
  boundaries stay out of the probe's noise puts most of both arms' fast
  runs in one class. Narrower classes need either a smaller noise
  estimate, which means more of each repeat recorded, or calibration
  data with gaps where the E1 arms differ. Each of these is a probe,
  record or new-experiment change.
- **Trimming, restated.** An all-core band that passes the first
  selection criterion must lie in [0.0263, 0.02725) s: at least the
  floor, and under half the 0.0545 s gap. No per-repetition spread falls
  in that interval (the spreads nearest it are 0.0215 and 0.0279 s), so
  no trimmed or quantile spread rule qualifies. Any rule landing in the
  interval gives classes essentially identical to K1's.

## Appendix: the evaluation script

Saved at this document's revision of the repository. Extract the Python
block below into a file (`<script.py>`), then run it from the repository
root, with the ledger holding the `speed-calibration-ubuntu-2` entry (this
repository's `meta/measurements/PP-1014-experiment-ledger.md`) and a
copies root holding `e1-release-guard-ubuntu-2`'s copies:

```bash
mise exec -- uv run python -I -c "import sys; sys.path.insert(0, '.'); \
  sys.argv = ['x', 'meta/measurements/PP-1014-experiment-ledger.md', \
    '<copies root>']; exec(open('<script.py>').read())" > <output.txt>
diff <output.txt> <expected output extracted from the next appendix>
```

A copies root can be refilled while GitHub keeps the logs (until about
2027-03-24 for the E1 runs) with `mise run measure:ci-run -- <run-id>`,
once for each run of `e1-release-guard-ubuntu-2` listed above. The copies
land under `.accelerator-measure/ci/`.

```python
"""Offline evaluation of candidate classifying measures (draft-g3rqsw).

Reads speed-calibration-ubuntu-2's repetitions from the ledger table and
e1-release-guard-ubuntu-2's saved run copies; makes no request.
Usage, from the repository root:
  mise exec -- uv run python -I -c "import sys; sys.path.insert(0, '.'); \
    sys.argv = ['x', '<ledger.md>', '<copies root>']; \
    exec(open('<this file>').read())"
"""

import re
import statistics
import sys
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

from tasks.shared.ci_log_contract import ProbePart
from tasks.shared.ci_timing.calibration_file import Span
from tasks.shared.ci_timing.comparison import ClassVerdict, compare_arms
from tasks.shared.ci_timing.copy_source import CopySource
from tasks.shared.ci_timing.failures import SIGNATURES_FILE, load_signatures
from tasks.shared.ci_timing.figures import FigureUnderTest
from tasks.shared.ci_timing.read_path import record_for
from tasks.shared.ci_timing.record import OperatingSystem, Reported
from tasks.shared.ci_timing.run_reference import RunReference
from tasks.shared.ci_timing.speed_classes import (
    CalibrationSource,
    LeftOutForSpeed,
    NearestSpan,
    NotPlaceable,
    Placed,
    SpeedLeftOutReason,
)
from tasks.shared.ci_timing.stratum import Stratum

UBUNTU = Stratum(os=OperatingSystem.UBUNTU, cpus=None)
PRE_LANE = ("build:server:dev", "build:cli:dev", "build:cli:fixture-size")
E1_BASELINE = (
    51798493221, 51849294360, 51869748986, 51872390660, 51951449280,
    51952797404, 51958793032, 51963239081,
)
E1_CANDIDATE = (51798492921, 51849294380, 51869748630, 51958792800,
                51963238524)
E1_JOB = "job:e1-release-guard-ubuntu-2 / ubuntu-latest"
E1_RELEASE_GUARD = (
    "task:e1-release-guard-ubuntu-2 / ubuntu-latest/"
    "test:integration:release-guard"
)
PARTS = (ProbePart.ALL_CORE, ProbePart.SINGLE_CORE, ProbePart.MEMORY)


@dataclass(frozen=True)
class Reading:
    figure: Fraction
    lowest: Fraction
    highest: Fraction


@dataclass(frozen=True)
class Repetition:
    label: str
    release_guard: Fraction
    readings: dict


def calibration_repetitions(ledger: Path) -> list[Repetition]:
    text = ledger.read_text()
    section = text.split("#### speed-calibration-ubuntu-2: holds", 1)[1]
    section = section.split("- **Cold count**", 1)[0]
    triple = re.compile(r"([0-9.]+) \(([0-9.]+), ([0-9.]+)\)")
    repetitions = []
    for line in section.splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) != 10 or not cells[0].isdigit():
            continue
        readings = {}
        for part, cell in zip(PARTS, cells[3:6], strict=True):
            figure, lowest, highest = triple.fullmatch(cell).groups()
            readings[part] = Reading(
                Fraction(figure), Fraction(lowest), Fraction(highest)
            )
        assert cells[8] == "warm"
        repetitions.append(
            Repetition(
                f"{cells[2]} rep {cells[1]}", Fraction(cells[7]), readings
            )
        )
    assert len(repetitions) == 20
    return repetitions


def speed_groups(
    warm: list[Repetition], gap_ratio=Fraction(1, 10)
) -> list[list[Repetition]]:
    groups: list[list[Repetition]] = []
    for repetition in sorted(warm, key=lambda each: each.release_guard):
        if groups:
            previous = groups[-1][-1].release_guard
            if repetition.release_guard - previous <= previous * gap_ratio:
                groups[-1].append(repetition)
                continue
        groups.append([repetition])
    return groups


def probe_figure_groups(warm, part, rule):
    band = BAND_RULES[rule](part, warm)
    groups: list[list[Repetition]] = []
    for repetition in sorted(warm, key=lambda each: each.readings[part].figure):
        if groups:
            previous = groups[-1][-1].readings[part].figure
            if repetition.readings[part].figure - previous <= 2 * band:
                groups[-1].append(repetition)
                continue
        groups.append([repetition])
    return groups


GROUPINGS = {
    "release-guard, 10% gap": lambda warm: speed_groups(warm),
    "release-guard, 5% gap": lambda warm: speed_groups(warm, Fraction(1, 20)),
    "all-core figure, gap above twice its band": lambda warm: (
        probe_figure_groups(
            warm, ProbePart.ALL_CORE, "largest figure-less-lowest"
        )
    ),
}


def widest_spread(part, warm):
    return max(r.readings[part].highest - r.readings[part].lowest for r in warm)


def lower_side(part, warm):
    return max(r.readings[part].figure - r.readings[part].lowest for r in warm)


def median_spread(part, warm):
    return statistics.median(
        r.readings[part].highest - r.readings[part].lowest for r in warm
    )


def trimmed_spread(part, warm):
    spreads = sorted(
        r.readings[part].highest - r.readings[part].lowest for r in warm
    )
    return spreads[-2]


def floored_median(part, warm):
    return max(median_spread(part, warm), lower_side(part, warm))


BAND_RULES = {
    "widest spread": widest_spread,
    "largest figure-less-lowest": lower_side,
    "median spread": median_spread,
    "trimmed widest spread": trimmed_spread,
    "median spread, floored at largest figure-less-lowest": floored_median,
}

CANDIDATES = {
    "K0 single-core, widest spread (in force)": (
        (ProbePart.SINGLE_CORE, "widest spread"),
    ),
    "K1 all-core, largest figure-less-lowest": (
        (ProbePart.ALL_CORE, "largest figure-less-lowest"),
    ),
    "K2 all-core, median spread": ((ProbePart.ALL_CORE, "median spread"),),
    "K3 all-core, trimmed widest spread": (
        (ProbePart.ALL_CORE, "trimmed widest spread"),
    ),
    "K4 all-core, median spread floored": (
        (
            ProbePart.ALL_CORE,
            "median spread, floored at largest figure-less-lowest",
        ),
    ),
    "K5 all-core + single-core, largest figure-less-lowest": (
        (ProbePart.ALL_CORE, "largest figure-less-lowest"),
        (ProbePart.SINGLE_CORE, "largest figure-less-lowest"),
    ),
    "K6 all-core + single-core, median spread floored": (
        (
            ProbePart.ALL_CORE,
            "median spread, floored at largest figure-less-lowest",
        ),
        (
            ProbePart.SINGLE_CORE,
            "median spread, floored at largest figure-less-lowest",
        ),
    ),
    "K7 all-core + single-core, widest spread": (
        (ProbePart.ALL_CORE, "widest spread"),
        (ProbePart.SINGLE_CORE, "widest spread"),
    ),
    "G1 grouped on all-core figure; all-core, largest figure-less-lowest": (
        (ProbePart.ALL_CORE, "largest figure-less-lowest"),
    ),
    "G2 release-guard 5% gap; all-core, largest figure-less-lowest": (
        (ProbePart.ALL_CORE, "largest figure-less-lowest"),
    ),
    "G3 release-guard 5% gap; single-core, widest spread": (
        (ProbePart.SINGLE_CORE, "widest spread"),
    ),
}

GROUPING_OF = {
    "G1": "all-core figure, gap above twice its band",
    "G2": "release-guard, 5% gap",
    "G3": "release-guard, 5% gap",
}


@dataclass(frozen=True)
class PlacingFigure:
    part: ProbePart
    band: Fraction
    floor: Fraction
    spans: tuple
    gaps: tuple
    order_matches: bool

    @property
    def separates(self):
        return self.order_matches and all(
            gap > 2 * self.band for gap in self.gaps
        )

    @property
    def narrowest_multiple(self):
        if self.band == 0:
            return None
        return min(gap / (2 * self.band) for gap in self.gaps)


def placing_figure(part, rule, groups, warm, order_by_figure=False):
    band = BAND_RULES[rule](part, warm)
    observed = [
        Span(
            min(r.readings[part].figure for r in group),
            max(r.readings[part].figure for r in group),
        )
        for group in groups
    ]
    order = sorted(range(len(observed)), key=lambda i: observed[i].lowest)
    gaps = tuple(
        observed[b].lowest - observed[a].highest
        for a, b in zip(order, order[1:], strict=False)
    )
    return PlacingFigure(
        part,
        band,
        lower_side(part, warm),
        tuple(each.widened_by(band) for each in observed),
        gaps,
        order_by_figure or order == list(range(len(observed))),
    )


class CandidateClassification:
    def __init__(self, figures, names):
        self.figures = figures
        self.names = names
        self.disagreed = 0

    @property
    def speed_classes(self):
        return self.names

    @property
    def calibration(self):
        return CalibrationSource(
            path="candidate",
            sha256="0" * 64,
            runner_label="ubuntu-latest",
            classifying_part=self.figures[0].part,
        )

    def place(self, job):
        speed = job.runner_speed
        if not isinstance(speed, Reported):
            raise AssertionError(job.name)
        by_part = {p.part: Fraction(str(p.figure_seconds))
                   for p in speed.value.parts}
        found = set()
        for figure in self.figures:
            value = by_part[figure.part]
            inside = [
                name
                for name, span in zip(self.names, figure.spans, strict=True)
                if span.lowest <= value <= span.highest
            ]
            found.add(inside[0] if inside else None)
        if len(found) == 1 and None not in found:
            return Placed(found.pop())
        if len(found - {None}) > 1:
            self.disagreed += 1
        return LeftOutForSpeed(
            NotPlaceable(
                reason=SpeedLeftOutReason.UNCLASSIFIED,
                classifying_part=self.figures[0].part,
                classifying_figure_seconds=0.0,
                nearest_spans=(NearestSpan(name="x", lowest_seconds=0,
                                           highest_seconds=0),),
            )
        )


def load(root: Path, run_ids):
    source = CopySource(root, writable=False)
    signatures = load_signatures(SIGNATURES_FILE)
    return [
        record_for(
            "atomicinnovation/accelerator",
            RunReference(run_id, None),
            None,
            source,
            offline=True,
            signatures=signatures,
        )
        for run_id in run_ids
    ]


def with_rise(records, task, ratio):
    risen = []
    for record in records:
        jobs = []
        for job in record.jobs:
            if isinstance(job.tasks, Reported):
                tasks = tuple(
                    each.model_copy(
                        update={
                            "finished_in_seconds": Reported(
                                value=each.finished_in_seconds.value * ratio
                            )
                        }
                    )
                    if each.name == task
                    and isinstance(each.finished_in_seconds, Reported)
                    else each
                    for each in job.tasks.value
                )
                job = job.model_copy(update={"tasks": Reported(value=tasks)})
            jobs.append(job)
        risen.append(record.model_copy(update={"jobs": tuple(jobs)}))
    return risen


def landed(records):
    return sum(
        1
        for record in records
        for job in record.jobs
        if " / rep " in job.name and job.ran
    )


def judged(classification, baseline, candidate, figure=E1_JOB):
    return compare_arms(
        baseline,
        candidate,
        UBUNTU,
        FigureUnderTest.parse(figure),
        qualifying_only=False,
        classification=lambda stratum: classification,
    )


def pre_lane_named(speed_class):
    return sorted(
        {
            task
            for regression in speed_class.regressions
            for task in PRE_LANE
            if regression.figure.endswith(f"/{task}")
        }
    )


def summary(comparison):
    lines = []
    for each in comparison.judgement.speed_classes:
        lines.append(
            f"      {each.speed_class}: {each.baseline_runs} baseline, "
            f"{each.candidate_runs} candidate; {each.verdict}; "
            f"{len(each.regressions)} regressions; pre-lane named "
            f"{pre_lane_named(each) or 'none'}"
        )
    lines.append(f"      overall: {comparison.verdict}")
    return lines


def judged_runs(comparison):
    baseline = candidate = 0
    for each in comparison.judgement.speed_classes:
        if each.verdict is not ClassVerdict.TOO_THIN:
            baseline += each.baseline_runs
            candidate += each.candidate_runs
    return baseline, candidate


def main(ledger: Path, copies: Path) -> None:
    warm = calibration_repetitions(ledger)
    baseline = load(copies, E1_BASELINE)
    candidate = load(copies, E1_CANDIDATE)
    landed_b, landed_c = landed(baseline), landed(candidate)
    print(f"e1-release-guard-ubuntu-2 landed: {landed_b} baseline, "
          f"{landed_c} candidate")
    for name, rules in CANDIDATES.items():
        print(f"\n== {name}")
        grouping = GROUPING_OF.get(name[:2], "release-guard, 10% gap")
        groups = GROUPINGS[grouping](warm)
        if grouping.startswith("all-core"):
            groups = sorted(groups, key=lambda g: g[0].readings[
                ProbePart.ALL_CORE].figure)
        names = ("fast", "slow") if len(groups) == 2 else tuple(
            f"class {i + 1}" for i in range(len(groups))
        )
        print(f"  grouping {grouping}: sizes {[len(g) for g in groups]}")
        figures = [
            placing_figure(p, r, groups, warm,
                           order_by_figure=grouping.startswith("all-core"))
            for p, r in rules
        ]
        holds = all(f.separates for f in figures)
        for f in figures:
            multiple = f.narrowest_multiple
            print(
                f"  {f.part}: band {float(f.band):.4f} (floor "
                f"{float(f.floor):.4f}, band >= floor {f.band >= f.floor}); "
                f"gaps {[float(g) for g in f.gaps]}; narrowest multiple of "
                f"twice the band "
                f"{'unbounded' if multiple is None else f'{float(multiple):.3f}'}"
                f"; order matches {f.order_matches}; separates {f.separates}"
            )
            print(
                "    class spans "
                + "; ".join(
                    f"{n} {float(s.lowest):.4f}-{float(s.highest):.4f}"
                    for n, s in zip(names, f.spans, strict=True)
                )
            )
        criterion_one = holds and all(f.band >= f.floor for f in figures)
        print(f"  (selection 1) holds {holds}; meets criterion "
              f"{criterion_one}")
        if not holds:
            print("  not judged further: the calibration does not hold")
            continue
        classification = CandidateClassification(figures, names)
        job = judged(classification, baseline, candidate)
        jb, jc = judged_runs(job)
        disagreed = classification.disagreed
        named = any(pre_lane_named(c) for c in job.judgement.speed_classes
                    if c.verdict is not ClassVerdict.TOO_THIN)
        coverage = jb >= Fraction(4, 5) * landed_b and \
            jc >= Fraction(4, 5) * landed_c
        print(
            f"  (selection 2) judged runs {jb}/{landed_b} baseline "
            f"({jb / landed_b:.0%}), {jc}/{landed_c} candidate "
            f"({jc / landed_c:.0%}); placing figures disagree "
            f"{disagreed} jobs; pre-lane named {named}; meets criterion "
            f"{coverage and not named}"
        )
        print("    job figure:")
        print("\n".join(summary(job)))
        guard = judged(CandidateClassification(figures, names), baseline,
                       candidate, E1_RELEASE_GUARD)
        print("    release-guard figure:")
        print("\n".join(summary(guard)))
        smallest = None
        for percent in range(1, 11):
            risen = with_rise(candidate, "build:server:dev",
                              1 + Fraction(percent, 100))
            injected = judged(CandidateClassification(figures, names),
                              baseline, risen)
            classes = [c for c in injected.judgement.speed_classes
                       if c.verdict is not ClassVerdict.TOO_THIN]
            every = bool(classes) and all(
                c.verdict is ClassVerdict.REJECTED
                and "build:server:dev" in pre_lane_named(c)
                for c in classes
            )
            if every and smallest is None:
                smallest = percent
            if percent == 10:
                print(f"  (selection 4) +10% on build:server:dev: every "
                      f"judged class rejects naming it {every}")
        print(f"  smallest whole-percent rise named in every judged "
              f"class: {smallest}")
        print("  E1 placement per run:")
        placement = CandidateClassification(figures, names)
        for arm, records in (("baseline", baseline), ("candidate", candidate)):
            for record in records:
                for each in record.jobs:
                    if " / rep " in each.name and each.ran:
                        placed = placement.place(each)
                        print(f"    {arm} {each.name.rsplit(' / ', 1)[-1]}: "
                              f"{getattr(placed, 'speed_class', 'left out')}")
        print(
            f"  tie-break: judged e1 runs {jb + jc}; narrowest multiple "
            f"{min(float(f.narrowest_multiple or 0) for f in figures):.3f}"
        )


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
```

## Appendix: the expected output

```text
e1-release-guard-ubuntu-2 landed: 27 baseline, 23 candidate

== K0 single-core, widest spread (in force)
  grouping release-guard, 10% gap: sizes [15, 5]
  single-core: band 0.0045 (floor 0.0013, band >= floor True); gaps [0.0141]; narrowest multiple of twice the band 1.567; order matches True; separates True
    class spans fast 0.0474-0.0830; slow 0.0881-0.1087
  (selection 1) holds True; meets criterion True
  (selection 2) judged runs 26/27 baseline (96%), 23/23 candidate (100%); placing figures disagree 0 jobs; pre-lane named True; meets criterion False
    job figure:
      fast: 15 baseline, 15 candidate; rejected; 10 regressions; pre-lane named ['build:cli:fixture-size', 'build:server:dev']
      slow: 11 baseline, 8 candidate; within noise; 0 regressions; pre-lane named none
      overall: rejected
    release-guard figure:
      fast: 15 baseline, 15 candidate; rejected; 10 regressions; pre-lane named ['build:cli:fixture-size', 'build:server:dev']
      slow: 11 baseline, 8 candidate; within noise; 0 regressions; pre-lane named none
      overall: rejected
  (selection 4) +10% on build:server:dev: every judged class rejects naming it True
  smallest whole-percent rise named in every judged class: 10
  E1 placement per run:
    baseline rep 1: fast
    baseline rep 8: fast
    baseline rep 4: fast
    baseline rep 6: fast
    baseline rep 5: fast
    baseline rep 9: slow
    baseline rep 2: fast
    baseline rep 7: slow
    baseline rep 10: slow
    baseline rep 3: slow
    baseline rep 18: slow
    baseline rep 17: fast
    baseline rep 15: slow
    baseline rep 16: fast
    baseline rep 20: slow
    baseline rep 19: fast
    baseline rep 21: slow
    baseline rep 22: slow
    baseline rep 23: fast
    baseline rep 24: slow
    baseline rep 25: left out
    baseline rep 28: fast
    baseline rep 26: slow
    baseline rep 27: fast
    baseline rep 29: fast
    baseline rep 31: fast
    baseline rep 30: fast
    candidate rep 1: slow
    candidate rep 10: slow
    candidate rep 6: fast
    candidate rep 7: fast
    candidate rep 3: fast
    candidate rep 8: slow
    candidate rep 4: slow
    candidate rep 2: slow
    candidate rep 5: fast
    candidate rep 9: slow
    candidate rep 20: fast
    candidate rep 19: fast
    candidate rep 21: fast
    candidate rep 17: slow
    candidate rep 22: fast
    candidate rep 18: fast
    candidate rep 23: fast
    candidate rep 27: fast
    candidate rep 26: fast
    candidate rep 28: fast
    candidate rep 24: slow
    candidate rep 25: fast
    candidate rep 29: fast
  tie-break: judged e1 runs 49; narrowest multiple 1.567

== K1 all-core, largest figure-less-lowest
  grouping release-guard, 10% gap: sizes [15, 5]
  all-core: band 0.0263 (floor 0.0263, band >= floor True); gaps [0.0545]; narrowest multiple of twice the band 1.036; order matches True; separates True
    class spans fast 0.5547-1.0121; slow 1.0140-1.4265
  (selection 1) holds True; meets criterion True
  (selection 2) judged runs 26/27 baseline (96%), 23/23 candidate (100%); placing figures disagree 0 jobs; pre-lane named True; meets criterion False
    job figure:
      fast: 15 baseline, 15 candidate; rejected; 10 regressions; pre-lane named ['build:cli:fixture-size', 'build:server:dev']
      slow: 11 baseline, 8 candidate; within noise; 0 regressions; pre-lane named none
      overall: rejected
    release-guard figure:
      fast: 15 baseline, 15 candidate; rejected; 10 regressions; pre-lane named ['build:cli:fixture-size', 'build:server:dev']
      slow: 11 baseline, 8 candidate; within noise; 0 regressions; pre-lane named none
      overall: rejected
  (selection 4) +10% on build:server:dev: every judged class rejects naming it True
  smallest whole-percent rise named in every judged class: 9
  E1 placement per run:
    baseline rep 1: fast
    baseline rep 8: fast
    baseline rep 4: fast
    baseline rep 6: fast
    baseline rep 5: fast
    baseline rep 9: slow
    baseline rep 2: fast
    baseline rep 7: slow
    baseline rep 10: slow
    baseline rep 3: slow
    baseline rep 18: slow
    baseline rep 17: fast
    baseline rep 15: slow
    baseline rep 16: fast
    baseline rep 20: slow
    baseline rep 19: fast
    baseline rep 21: slow
    baseline rep 22: slow
    baseline rep 23: fast
    baseline rep 24: left out
    baseline rep 25: slow
    baseline rep 28: fast
    baseline rep 26: slow
    baseline rep 27: fast
    baseline rep 29: fast
    baseline rep 31: fast
    baseline rep 30: fast
    candidate rep 1: slow
    candidate rep 10: slow
    candidate rep 6: fast
    candidate rep 7: fast
    candidate rep 3: fast
    candidate rep 8: slow
    candidate rep 4: slow
    candidate rep 2: slow
    candidate rep 5: fast
    candidate rep 9: slow
    candidate rep 20: fast
    candidate rep 19: fast
    candidate rep 21: fast
    candidate rep 17: slow
    candidate rep 22: fast
    candidate rep 18: fast
    candidate rep 23: fast
    candidate rep 27: fast
    candidate rep 26: fast
    candidate rep 28: fast
    candidate rep 24: slow
    candidate rep 25: fast
    candidate rep 29: fast
  tie-break: judged e1 runs 49; narrowest multiple 1.036

== K2 all-core, median spread
  grouping release-guard, 10% gap: sizes [15, 5]
  all-core: band 0.0247 (floor 0.0263, band >= floor False); gaps [0.0545]; narrowest multiple of twice the band 1.103; order matches True; separates True
    class spans fast 0.5563-1.0105; slow 1.0156-1.4249
  (selection 1) holds True; meets criterion False
  (selection 2) judged runs 26/27 baseline (96%), 23/23 candidate (100%); placing figures disagree 0 jobs; pre-lane named True; meets criterion False
    job figure:
      fast: 15 baseline, 15 candidate; rejected; 10 regressions; pre-lane named ['build:cli:fixture-size', 'build:server:dev']
      slow: 11 baseline, 8 candidate; within noise; 0 regressions; pre-lane named none
      overall: rejected
    release-guard figure:
      fast: 15 baseline, 15 candidate; rejected; 10 regressions; pre-lane named ['build:cli:fixture-size', 'build:server:dev']
      slow: 11 baseline, 8 candidate; within noise; 0 regressions; pre-lane named none
      overall: rejected
  (selection 4) +10% on build:server:dev: every judged class rejects naming it True
  smallest whole-percent rise named in every judged class: 9
  E1 placement per run:
    baseline rep 1: fast
    baseline rep 8: fast
    baseline rep 4: fast
    baseline rep 6: fast
    baseline rep 5: fast
    baseline rep 9: slow
    baseline rep 2: fast
    baseline rep 7: slow
    baseline rep 10: slow
    baseline rep 3: slow
    baseline rep 18: slow
    baseline rep 17: fast
    baseline rep 15: slow
    baseline rep 16: fast
    baseline rep 20: slow
    baseline rep 19: fast
    baseline rep 21: slow
    baseline rep 22: slow
    baseline rep 23: fast
    baseline rep 24: left out
    baseline rep 25: slow
    baseline rep 28: fast
    baseline rep 26: slow
    baseline rep 27: fast
    baseline rep 29: fast
    baseline rep 31: fast
    baseline rep 30: fast
    candidate rep 1: slow
    candidate rep 10: slow
    candidate rep 6: fast
    candidate rep 7: fast
    candidate rep 3: fast
    candidate rep 8: slow
    candidate rep 4: slow
    candidate rep 2: slow
    candidate rep 5: fast
    candidate rep 9: slow
    candidate rep 20: fast
    candidate rep 19: fast
    candidate rep 21: fast
    candidate rep 17: slow
    candidate rep 22: fast
    candidate rep 18: fast
    candidate rep 23: fast
    candidate rep 27: fast
    candidate rep 26: fast
    candidate rep 28: fast
    candidate rep 24: slow
    candidate rep 25: fast
    candidate rep 29: fast
  tie-break: judged e1 runs 49; narrowest multiple 1.103

== K3 all-core, trimmed widest spread
  grouping release-guard, 10% gap: sizes [15, 5]
  all-core: band 0.2996 (floor 0.0263, band >= floor True); gaps [0.0545]; narrowest multiple of twice the band 0.091; order matches True; separates False
    class spans fast 0.2814-1.2854; slow 0.7407-1.6998
  (selection 1) holds False; meets criterion False
  not judged further: the calibration does not hold

== K4 all-core, median spread floored
  grouping release-guard, 10% gap: sizes [15, 5]
  all-core: band 0.0263 (floor 0.0263, band >= floor True); gaps [0.0545]; narrowest multiple of twice the band 1.036; order matches True; separates True
    class spans fast 0.5547-1.0121; slow 1.0140-1.4265
  (selection 1) holds True; meets criterion True
  (selection 2) judged runs 26/27 baseline (96%), 23/23 candidate (100%); placing figures disagree 0 jobs; pre-lane named True; meets criterion False
    job figure:
      fast: 15 baseline, 15 candidate; rejected; 10 regressions; pre-lane named ['build:cli:fixture-size', 'build:server:dev']
      slow: 11 baseline, 8 candidate; within noise; 0 regressions; pre-lane named none
      overall: rejected
    release-guard figure:
      fast: 15 baseline, 15 candidate; rejected; 10 regressions; pre-lane named ['build:cli:fixture-size', 'build:server:dev']
      slow: 11 baseline, 8 candidate; within noise; 0 regressions; pre-lane named none
      overall: rejected
  (selection 4) +10% on build:server:dev: every judged class rejects naming it True
  smallest whole-percent rise named in every judged class: 9
  E1 placement per run:
    baseline rep 1: fast
    baseline rep 8: fast
    baseline rep 4: fast
    baseline rep 6: fast
    baseline rep 5: fast
    baseline rep 9: slow
    baseline rep 2: fast
    baseline rep 7: slow
    baseline rep 10: slow
    baseline rep 3: slow
    baseline rep 18: slow
    baseline rep 17: fast
    baseline rep 15: slow
    baseline rep 16: fast
    baseline rep 20: slow
    baseline rep 19: fast
    baseline rep 21: slow
    baseline rep 22: slow
    baseline rep 23: fast
    baseline rep 24: left out
    baseline rep 25: slow
    baseline rep 28: fast
    baseline rep 26: slow
    baseline rep 27: fast
    baseline rep 29: fast
    baseline rep 31: fast
    baseline rep 30: fast
    candidate rep 1: slow
    candidate rep 10: slow
    candidate rep 6: fast
    candidate rep 7: fast
    candidate rep 3: fast
    candidate rep 8: slow
    candidate rep 4: slow
    candidate rep 2: slow
    candidate rep 5: fast
    candidate rep 9: slow
    candidate rep 20: fast
    candidate rep 19: fast
    candidate rep 21: fast
    candidate rep 17: slow
    candidate rep 22: fast
    candidate rep 18: fast
    candidate rep 23: fast
    candidate rep 27: fast
    candidate rep 26: fast
    candidate rep 28: fast
    candidate rep 24: slow
    candidate rep 25: fast
    candidate rep 29: fast
  tie-break: judged e1 runs 49; narrowest multiple 1.036

== K5 all-core + single-core, largest figure-less-lowest
  grouping release-guard, 10% gap: sizes [15, 5]
  all-core: band 0.0263 (floor 0.0263, band >= floor True); gaps [0.0545]; narrowest multiple of twice the band 1.036; order matches True; separates True
    class spans fast 0.5547-1.0121; slow 1.0140-1.4265
  single-core: band 0.0013 (floor 0.0013, band >= floor True); gaps [0.0141]; narrowest multiple of twice the band 5.423; order matches True; separates True
    class spans fast 0.0506-0.0798; slow 0.0913-0.1055
  (selection 1) holds True; meets criterion True
  (selection 2) judged runs 15/27 baseline (56%), 15/23 candidate (65%); placing figures disagree 0 jobs; pre-lane named True; meets criterion False
    job figure:
      fast: 15 baseline, 15 candidate; rejected; 10 regressions; pre-lane named ['build:cli:fixture-size', 'build:server:dev']
      slow: 9 baseline, 4 candidate; too thin; 0 regressions; pre-lane named none
      overall: rejected
    release-guard figure:
      fast: 15 baseline, 15 candidate; rejected; 10 regressions; pre-lane named ['build:cli:fixture-size', 'build:server:dev']
      slow: 9 baseline, 4 candidate; too thin; 0 regressions; pre-lane named none
      overall: rejected
  (selection 4) +10% on build:server:dev: every judged class rejects naming it True
  smallest whole-percent rise named in every judged class: 1
  E1 placement per run:
    baseline rep 1: fast
    baseline rep 8: fast
    baseline rep 4: fast
    baseline rep 6: fast
    baseline rep 5: fast
    baseline rep 9: left out
    baseline rep 2: fast
    baseline rep 7: slow
    baseline rep 10: slow
    baseline rep 3: slow
    baseline rep 18: slow
    baseline rep 17: fast
    baseline rep 15: slow
    baseline rep 16: fast
    baseline rep 20: slow
    baseline rep 19: fast
    baseline rep 21: slow
    baseline rep 22: slow
    baseline rep 23: fast
    baseline rep 24: left out
    baseline rep 25: left out
    baseline rep 28: fast
    baseline rep 26: slow
    baseline rep 27: fast
    baseline rep 29: fast
    baseline rep 31: fast
    baseline rep 30: fast
    candidate rep 1: left out
    candidate rep 10: slow
    candidate rep 6: fast
    candidate rep 7: fast
    candidate rep 3: fast
    candidate rep 8: slow
    candidate rep 4: left out
    candidate rep 2: left out
    candidate rep 5: fast
    candidate rep 9: slow
    candidate rep 20: fast
    candidate rep 19: fast
    candidate rep 21: fast
    candidate rep 17: left out
    candidate rep 22: fast
    candidate rep 18: fast
    candidate rep 23: fast
    candidate rep 27: fast
    candidate rep 26: fast
    candidate rep 28: fast
    candidate rep 24: slow
    candidate rep 25: fast
    candidate rep 29: fast
  tie-break: judged e1 runs 30; narrowest multiple 1.036

== K6 all-core + single-core, median spread floored
  grouping release-guard, 10% gap: sizes [15, 5]
  all-core: band 0.0263 (floor 0.0263, band >= floor True); gaps [0.0545]; narrowest multiple of twice the band 1.036; order matches True; separates True
    class spans fast 0.5547-1.0121; slow 1.0140-1.4265
  single-core: band 0.0013 (floor 0.0013, band >= floor True); gaps [0.0141]; narrowest multiple of twice the band 5.423; order matches True; separates True
    class spans fast 0.0506-0.0798; slow 0.0913-0.1055
  (selection 1) holds True; meets criterion True
  (selection 2) judged runs 15/27 baseline (56%), 15/23 candidate (65%); placing figures disagree 0 jobs; pre-lane named True; meets criterion False
    job figure:
      fast: 15 baseline, 15 candidate; rejected; 10 regressions; pre-lane named ['build:cli:fixture-size', 'build:server:dev']
      slow: 9 baseline, 4 candidate; too thin; 0 regressions; pre-lane named none
      overall: rejected
    release-guard figure:
      fast: 15 baseline, 15 candidate; rejected; 10 regressions; pre-lane named ['build:cli:fixture-size', 'build:server:dev']
      slow: 9 baseline, 4 candidate; too thin; 0 regressions; pre-lane named none
      overall: rejected
  (selection 4) +10% on build:server:dev: every judged class rejects naming it True
  smallest whole-percent rise named in every judged class: 1
  E1 placement per run:
    baseline rep 1: fast
    baseline rep 8: fast
    baseline rep 4: fast
    baseline rep 6: fast
    baseline rep 5: fast
    baseline rep 9: left out
    baseline rep 2: fast
    baseline rep 7: slow
    baseline rep 10: slow
    baseline rep 3: slow
    baseline rep 18: slow
    baseline rep 17: fast
    baseline rep 15: slow
    baseline rep 16: fast
    baseline rep 20: slow
    baseline rep 19: fast
    baseline rep 21: slow
    baseline rep 22: slow
    baseline rep 23: fast
    baseline rep 24: left out
    baseline rep 25: left out
    baseline rep 28: fast
    baseline rep 26: slow
    baseline rep 27: fast
    baseline rep 29: fast
    baseline rep 31: fast
    baseline rep 30: fast
    candidate rep 1: left out
    candidate rep 10: slow
    candidate rep 6: fast
    candidate rep 7: fast
    candidate rep 3: fast
    candidate rep 8: slow
    candidate rep 4: left out
    candidate rep 2: left out
    candidate rep 5: fast
    candidate rep 9: slow
    candidate rep 20: fast
    candidate rep 19: fast
    candidate rep 21: fast
    candidate rep 17: left out
    candidate rep 22: fast
    candidate rep 18: fast
    candidate rep 23: fast
    candidate rep 27: fast
    candidate rep 26: fast
    candidate rep 28: fast
    candidate rep 24: slow
    candidate rep 25: fast
    candidate rep 29: fast
  tie-break: judged e1 runs 30; narrowest multiple 1.036

== K7 all-core + single-core, widest spread
  grouping release-guard, 10% gap: sizes [15, 5]
  all-core: band 0.3116 (floor 0.0263, band >= floor True); gaps [0.0545]; narrowest multiple of twice the band 0.087; order matches True; separates False
    class spans fast 0.2694-1.2974; slow 0.7287-1.7118
  single-core: band 0.0045 (floor 0.0013, band >= floor True); gaps [0.0141]; narrowest multiple of twice the band 1.567; order matches True; separates True
    class spans fast 0.0474-0.0830; slow 0.0881-0.1087
  (selection 1) holds False; meets criterion False
  not judged further: the calibration does not hold

== G1 grouped on all-core figure; all-core, largest figure-less-lowest
  grouping all-core figure, gap above twice its band: sizes [3, 11, 1, 4, 1]
  all-core: band 0.0263 (floor 0.0263, band >= floor True); gaps [0.058, 0.1624, 0.0545, 0.3303]; narrowest multiple of twice the band 1.036; order matches True; separates True
    class spans class 1 0.5547-0.6584; class 2 0.6638-0.8497; class 3 0.9595-1.0121; class 4 1.0140-1.0962; class 5 1.3739-1.4265
  (selection 1) holds True; meets criterion True
  (selection 2) judged runs 9/27 baseline (33%), 11/23 candidate (48%); placing figures disagree 0 jobs; pre-lane named True; meets criterion False
    job figure:
      class 1: 5 baseline, 4 candidate; too thin; 0 regressions; pre-lane named none
      class 2: 9 baseline, 11 candidate; rejected; 15 regressions; pre-lane named ['build:cli:dev', 'build:cli:fixture-size', 'build:server:dev']
      class 4: 8 baseline, 4 candidate; too thin; 0 regressions; pre-lane named none
      class 5: 1 baseline, 0 candidate; too thin; 0 regressions; pre-lane named none
      overall: rejected
    release-guard figure:
      class 1: 5 baseline, 4 candidate; too thin; 0 regressions; pre-lane named none
      class 2: 9 baseline, 11 candidate; rejected; 15 regressions; pre-lane named ['build:cli:dev', 'build:cli:fixture-size', 'build:server:dev']
      class 4: 8 baseline, 4 candidate; too thin; 0 regressions; pre-lane named none
      class 5: 1 baseline, 0 candidate; too thin; 0 regressions; pre-lane named none
      overall: rejected
  (selection 4) +10% on build:server:dev: every judged class rejects naming it True
  smallest whole-percent rise named in every judged class: 1
  E1 placement per run:
    baseline rep 1: class 2
    baseline rep 8: class 2
    baseline rep 4: class 2
    baseline rep 6: class 1
    baseline rep 5: class 2
    baseline rep 9: left out
    baseline rep 2: left out
    baseline rep 7: class 4
    baseline rep 10: class 4
    baseline rep 3: class 4
    baseline rep 18: class 4
    baseline rep 17: class 1
    baseline rep 15: class 4
    baseline rep 16: class 2
    baseline rep 20: class 4
    baseline rep 19: class 2
    baseline rep 21: class 4
    baseline rep 22: class 4
    baseline rep 23: class 2
    baseline rep 24: left out
    baseline rep 25: class 5
    baseline rep 28: class 1
    baseline rep 26: left out
    baseline rep 27: class 2
    baseline rep 29: class 1
    baseline rep 31: class 1
    baseline rep 30: class 2
    candidate rep 1: class 4
    candidate rep 10: left out
    candidate rep 6: class 2
    candidate rep 7: class 2
    candidate rep 3: class 2
    candidate rep 8: class 4
    candidate rep 4: left out
    candidate rep 2: class 4
    candidate rep 5: class 2
    candidate rep 9: left out
    candidate rep 20: class 2
    candidate rep 19: class 2
    candidate rep 21: class 2
    candidate rep 17: class 4
    candidate rep 22: class 1
    candidate rep 18: class 2
    candidate rep 23: class 1
    candidate rep 27: class 1
    candidate rep 26: class 1
    candidate rep 28: class 2
    candidate rep 24: left out
    candidate rep 25: class 2
    candidate rep 29: class 2
  tie-break: judged e1 runs 20; narrowest multiple 1.036

== G2 release-guard 5% gap; all-core, largest figure-less-lowest
  grouping release-guard, 5% gap: sizes [1, 1, 13, 5]
  all-core: band 0.0263 (floor 0.0263, band >= floor True); gaps [0.0267, 0.0244, 0.0545]; narrowest multiple of twice the band 0.464; order matches True; separates False
    class spans class 1 0.5547-0.6073; class 2 0.5814-0.6340; class 3 0.6058-1.0121; class 4 1.0140-1.4265
  (selection 1) holds False; meets criterion False
  not judged further: the calibration does not hold

== G3 release-guard 5% gap; single-core, widest spread
  grouping release-guard, 5% gap: sizes [1, 1, 13, 5]
  single-core: band 0.0045 (floor 0.0013, band >= floor True); gaps [0.001, 0.0023, 0.0141]; narrowest multiple of twice the band 0.111; order matches True; separates False
    class spans class 1 0.0474-0.0564; class 2 0.0484-0.0574; class 3 0.0507-0.0830; class 4 0.0881-0.1087
  (selection 1) holds False; meets criterion False
  not judged further: the calibration does not hold
```
